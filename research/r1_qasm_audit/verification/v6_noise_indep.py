"""V6 (independent check of R1-G6a): re-implementation of the R1 noise model with a
different code path, then comparison with r1's saved noisy distributions
(../data_noise_P256.npz) and an independent re-analysis of the decoding metrics.

Model (re-implemented from the R1 description; ALL parameters are ASSUMPTIONS):
  * after every sx/x: 1Q uniform Pauli channel, total prob 1.5*e1, then T1/T2 relaxation
    for the gate time; after every cz: 2Q uniform Pauli channel, total prob 1.25*e2, then
    relaxation of both qubits for the gate time; rz virtual and noiseless
  * ASAP per-qubit clocks; idle relaxation before a cz (sync) and before a conditional
    (feed-forward latency t_ff after a fresh measurement; 0 for old bits)
  * measurement of the control: projective collapse; the RECORD is wrong w.p. e_ro;
    conditional reset / rz corrections act on the record
Implementation differences from dmsim.py: density matrices (B,32,32) in qiskit little-endian
order with local 0 = control; unitaries applied as U rho U^dagger via reshaped einsum;
depolarizing via the partial-trace replacement identity
    D_p(rho) = (1 - 4^n p/(4^n-1)) rho + 4^n p/(4^n-1) * (I/2^n (x) Tr_S rho);
relaxation by direct element updates.
"""
import json
import math
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
import vlib as V  # noqa: E402

fp = os.path.join(V.HERE, "flat_items.json")
items = json.load(open(fp)) if os.path.exists(fp) else V.flatten(V.load_qiskit())
BIT = {f"ca[{i}]": i for i in range(4)}
BIT.update({f"cb[{i}]": 4 + i for i in range(4)})
SX = 0.5 * np.array([[1 + 1j, 1 - 1j], [1 - 1j, 1 + 1j]])
XG = np.array([[0, 1], [1, 0]], complex)


def RZ(t):
    return np.diag([np.exp(-0.5j * t), np.exp(0.5j * t)])


def view(R, q):
    """(B,32,32) -> (B, hi, 2, lo, hi, 2, lo) for qubit q (little-endian)."""
    B = R.shape[0]
    hi, lo = 2 ** (4 - q), 2 ** q
    return R.reshape(B, hi, 2, lo, hi, 2, lo)


def u1(R, g, q):
    T = view(R, q)
    T = np.einsum("ij,bajcdke->baicdke", g, T)
    T = np.einsum("bajcdke,lk->bajcdle", T, g.conj())
    return T.reshape(R.shape)


def full_dep(R, q):
    """rho -> I/2 (x) Tr_q rho."""
    T = view(R, q)
    tr = T[:, :, 0, :, :, 0, :] + T[:, :, 1, :, :, 1, :]
    out = np.zeros_like(T)
    out[:, :, 0, :, :, 0, :] = tr / 2
    out[:, :, 1, :, :, 1, :] = tr / 2
    return out.reshape(R.shape)


def dep1(R, q, p):
    if p <= 0:
        return R
    lam = 4 * p / 3
    return (1 - lam) * R + lam * full_dep(R, q)


def dep2(R, a, b, p):
    if p <= 0:
        return R
    lam = 16 * p / 15
    return (1 - lam) * R + lam * full_dep(full_dep(R, a), b)


def relax(R, q, t, T1, T2):
    if T1 is None or t <= 0:
        return R
    g = 1 - math.exp(-t / T1)
    c = math.exp(-t / T2)
    T = view(R, q).copy()
    T[:, :, 0, :, :, 0, :] += g * T[:, :, 1, :, :, 1, :]
    T[:, :, 1, :, :, 1, :] *= (1 - g)
    T[:, :, 0, :, :, 1, :] *= c
    T[:, :, 1, :, :, 0, :] *= c
    return T.reshape(R.shape)


IDX = np.arange(32)


def run(e1, e2, e_ro, T1, T2, t1q, t2q, t_meas, t_ff, idle=True):
    p1, p2 = 1.5 * e1, 1.25 * e2
    R = np.zeros((1, 32, 32), complex)
    R[0, 0, 0] = 1
    rec = np.zeros(1, np.int64)
    pend = [np.eye(2, dtype=complex) for _ in range(5)]
    clk = [0.0] * 5
    bit_t = {}

    def idle_to(R, q, t):
        dt = t - clk[q]
        if dt > 1e-15:
            if idle:
                R = relax(R, q, dt, T1, T2)
            clk[q] = t
        return R

    def flush(R, q):
        if not np.allclose(pend[q], np.eye(2), atol=0):
            R = u1(R, pend[q], q)
        pend[q] = np.eye(2, dtype=complex)
        return R

    for it in items:
        if it[0] == "u":
            name, prm, qs = it[1], it[2], it[3]
            if name == "rz":
                pend[qs[0]] = RZ(prm[0]) @ pend[qs[0]]
            elif name in ("sx", "x"):
                q = qs[0]
                g = (SX if name == "sx" else XG) @ pend[q]
                pend[q] = np.eye(2, dtype=complex)
                R = u1(R, g, q)
                R = dep1(R, q, p1)
                R = relax(R, q, t1q, T1, T2)
                clk[q] += t1q
            elif name == "cz":
                a, b = qs
                st = max(clk[a], clk[b])
                # pending rz first (they happened before), then idle (rz commutes with relaxation)
                R = flush(R, a)
                R = flush(R, b)
                R = idle_to(R, a, st)
                R = idle_to(R, b, st)
                s = 1 - 2 * (((IDX >> a) & 1) & ((IDX >> b) & 1))
                R = R * s[None, :, None] * s[None, None, :]
                R = dep2(R, a, b, p2)
                R = relax(R, a, t2q, T1, T2)
                R = relax(R, b, t2q, T1, T2)
                clk[a] = clk[b] = st + t2q
            else:
                raise ValueError(name)
        elif it[0] == "m":
            q, bpos = it[1], BIT[it[2]]
            R = flush(R, q)
            m1 = ((IDX >> q) & 1).astype(bool)
            P0 = np.where(np.outer(~m1, ~m1)[None], R, 0)
            P1 = np.where(np.outer(m1, m1)[None], R, 0)
            R = np.concatenate([(1 - e_ro) * P0 + e_ro * P1, e_ro * P0 + (1 - e_ro) * P1])
            rec = np.concatenate([rec, rec | (1 << bpos)])
            clk[q] += t_meas
            bit_t[bpos] = clk[q]
        else:
            bpos = BIT[it[1]]
            body = it[2]
            q = body[0][3][0]
            assert all(b[3][0] == q for b in body)
            R = flush(R, q)
            fresh = abs(bit_t[bpos] - clk[q]) < 1e-15
            st = max(clk[q], bit_t[bpos] + t_ff) if fresh else clk[q]
            R = idle_to(R, q, st)
            sel = ((rec >> bpos) & 1) == 1
            dur = 0.0
            Rs = R[sel]
            for b in body:
                if b[1] == "rz":
                    Rs = u1(Rs, RZ(b[2][0]), q)
                else:
                    Rs = u1(Rs, XG if b[1] == "x" else SX, q)
                    Rs = dep1(Rs, q, p1)
                    Rs = relax(Rs, q, t1q, T1, T2)
                    dur += t1q
            R[sel] = Rs
            if dur > 0:
                R[~sel] = relax(R[~sel], q, dur, T1, T2)
            clk[q] = st + dur
    pr = np.zeros(256)
    np.add.at(pr, rec, np.real(np.einsum("bii->b", R)))
    return pr


def to_uv(pr):
    P = np.zeros((16, 16))
    for r in range(256):
        P[r & 15, r >> 4] += pr[r]
    return P


FAST = dict(t1q=32e-9, t2q=68e-9, t_meas=0.5e-6, t_ff=0.5e-6)
SLOW = dict(t1q=36e-9, t2q=84e-9, t_meas=1.6e-6, t_ff=2.0e-6)
SETTINGS = {
    # key in r1's npz                                           parameters
    "additive__fast__e2=0.001__ro=0.01__T1=300__T2=200": dict(e1=2e-4, e2=1e-3, e_ro=0.01, T1=300e-6, T2=200e-6, **FAST),
    "additive__slow__e2=0.003__ro=0.02__T1=150__T2=100": dict(e1=2e-4, e2=3e-3, e_ro=0.02, T1=150e-6, T2=100e-6, **SLOW),
}
if __name__ == "__main__":
    which = sys.argv[1:] or list(SETTINGS)
    r1 = np.load(os.path.join(os.path.dirname(V.HERE), "data_noise_P256.npz"))
    out = {}
    # noiseless sanity: must equal v3
    t0 = time.time()
    p0 = run(0, 0, 0, None, None, **FAST)
    out["noiseless_max_diff_vs_v3"] = float(np.abs(p0 - np.load(os.path.join(V.HERE, "v3_noiseless_P256.npy"))).max())
    out["noiseless_seconds"] = round(time.time() - t0, 1)
    for key in which:
        t0 = time.time()
        pr = run(**SETTINGS[key])
        np.save(os.path.join(V.HERE, f"v6_{key}.npy"), pr)
        ref = r1[key] if key in r1.files else None
        o = dict(seconds=round(time.time() - t0, 1), total_prob=float(pr.sum()))
        if ref is not None:
            o["max_abs_diff_vs_r1"] = float(np.abs(pr - ref).max())
            o["tvd_vs_r1"] = V.tvd(pr, ref)
        Q = to_uv(pr)
        o["tvd_uniform"] = V.tvd(Q, np.full((16, 16), 1 / 256))
        o["tvd_ideal7"] = V.tvd(Q, V.ideal(7))
        out[key] = o
        print(key, o, flush=True)
    print(json.dumps(out, indent=1))
    tag = "_".join(sorted(k.split("__")[1] + k.split("__")[2] for k in which))
    json.dump(out, open(os.path.join(V.HERE, f"out_v6_noise_indep_{tag}.json"), "w"), indent=1)
