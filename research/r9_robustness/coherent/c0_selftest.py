"""c0_selftest.py -- r9 / coherent: checks of the coherent-error simulator and of the circuits (simulation only).

T1  zero coherent error: CohBranchDM == dmsim.BranchDM (max |dP|) for all 19 circuits, settings none / K-median /
    K-median-x1.5 / K-median-x2.
T2  own circuits vs the delivered laws (IN MEMORY, aggregated): for every delivered target/KAT law (role from the
    registration) the minimum TVD to our 10 key laws and the number of distinct keys attaining the minimum over the
    12 files (a bijection on 10 keys + 2 KATs is expected); KF vs the delivered KF law; CALA/CALB (w8), CALC/CALD (w11),
    KF0 (w8 kf0 diagnostic laws) at K-median, x1.5, x2.  No ID -> key pairing is kept or written.
T3  independent path for the PURE coherent channels: own branch STATE-VECTOR simulator (own gate matrices, own
    measurement with tilted projectors) vs CohBranchDM with no incoherent noise, for OR / ORe / CP / RB / RBx / ALL.
T4  analytic checks: average gate infidelity of each coherent error (closed forms vs numeric process fidelity),
    the tilted-measurement assignment error sin^2(theta/2) on |0> (CALZ cycle-0 bit, pure RB).
T5  sign / reach: every coherent parameter changes at least one law (TVD > 1e-6) -> the hooks are live.
Output: out/c0_selftest.json.  Run: OMP_NUM_THREADS=2 python -I -B c0_selftest.py
"""
import math
import os
import sys
import time

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402

import cohlib as C  # noqa: E402
import dmsim  # noqa: E402


# ------------------------------------------------------------------ own branch state-vector simulator (T3)
def _m_rz(t):
    return np.array([[np.exp(-0.5j * t), 0], [0, np.exp(0.5j * t)]])


_M_SX = 0.5 * np.array([[1 + 1j, 1 - 1j], [1 - 1j, 1 + 1j]])
_M_X = np.array([[0, 1], [1, 0]], dtype=complex)


def _rot(axis, t):
    P = np.array([[0, -1j], [1j, 0]]) if axis == "y" else np.array([[0, 1], [1, 0]], dtype=complex)
    return math.cos(t / 2) * np.eye(2) - 1j * math.sin(t / 2) * P


def _ap1(psi, M, q):
    T = psi.reshape((2,) * 5)
    ax = 4 - q
    T = np.moveaxis(np.tensordot(M, T, axes=([1], [ax])), 0, ax)
    return T.reshape(32)


def sv_law(ops, kw):
    es, ex, ph, th, axis = kw["eps_sx"], kw["eps_x"], kw["phi_cz"], kw["theta_ro"], kw["ro_axis"]
    idx = np.arange(32)

    def m1(op):
        if op[0] == "rz":
            return _m_rz(op[2])
        if op[0] == "sx":
            return _rot("x", es) @ _M_SX
        return _rot("x", ex) @ _M_X

    def apply(psi, op):
        if op[0] == "cz":
            a, b = op[1], op[2]
            m = ((idx >> a) & 1) & ((idx >> b) & 1)
            out = psi.copy()
            out[m == 1] *= -np.exp(1j * ph)
            return out
        return _ap1(psi, m1(op), op[1])

    psi0 = np.zeros(32, complex)
    psi0[0] = 1
    br = {0: psi0}
    R = _rot(axis, th)
    for op in ops:
        k = op[0]
        if k in ("rz", "sx", "x", "cz"):
            br = {r: apply(p, op) for r, p in br.items()}
        elif k == "measure":
            q = op[1]
            reg, i = op[2]
            bit = i + (4 if reg == "cb" else 0)
            nb = {}
            for r, p in br.items():
                p2 = _ap1(p, R.conj().T, q)
                sel = (idx >> q) & 1
                for o in (0, 1):
                    po = np.where(sel == o, p2, 0)
                    nb[r | (o << bit)] = _ap1(po, R, q)
            br = nb
        elif k == "if":
            reg, i = op[1]
            bit = i + (4 if reg == "cb" else 0)
            for r in list(br):
                if (r >> bit) & 1:
                    p = br[r]
                    for g in op[2]:
                        p = apply(p, g)
                    br[r] = p
        else:
            raise ValueError(op)
    p256 = np.zeros(256)
    for r, p in br.items():
        p256[r] += float(np.sum(np.abs(p) ** 2))
    return C.W8L.p256_to_uv(p256).ravel()


# ------------------------------------------------------------------ analytic infidelities (T4)
def avg_infid(U, V):
    d = U.shape[0]
    Fp = abs(np.trace(U.conj().T @ V) / d) ** 2
    return 1 - (d * Fp + 1) / (d + 1)


def main():
    t0 = time.time()
    circ = C.circuits()
    out = dict(upstream_sha256=C.UPSTREAM)
    # T1
    t1 = {}
    for base in ("none", "K-median", "K-median-x1.5", "K-median-x2"):
        mx = 0.0
        for n in C.CIRCUIT_NAMES:
            a = dmsim.BranchDM(C.noise_of(base)).run_ops(circ[n]).probs256()
            b = C.CohBranchDM(C.noise_of(base)).run_ops(circ[n]).probs256()
            mx = max(mx, float(np.abs(a - b).max()))
        t1[base] = mx
    out["T1_zero_coherent_max_abs_diff"] = t1
    out["T1_pass"] = all(v == 0.0 for v in t1.values())
    print("T1", t1, flush=True)
    # T2
    c0 = C.loadj(C.CAMPAIGN)
    roles = {}
    for j in c0["jobs"]:
        for p in j["pubs"]:
            roles[p["id"]] = p["role"]
    z8 = np.load(os.path.join(C.W8, "out", "laws_dmsim.npz"))
    z8k = np.load(os.path.join(C.W8, "out", "kf0_laws_dmsim.npz"))
    zx4 = np.load(os.path.join(C.R6, "w11_campaign_v4", "out", "cal_laws_x4.npz"))
    t2 = {}
    for s in ("K-median", "K-median-x1.5", "K-median-x2"):
        mine = C.get_laws(dict(base=s))
        keyed = [mine[f"d{d}"] for d in C.KEYS]
        mins, argset = [], set()
        n_target, n_kat = 0, 0
        for cid, role in roles.items():
            if role not in ("target", "kat"):
                continue
            P = C.norm(z8[f"{cid}|{s}"])
            tv = [C.tvd(P, Q) for Q in keyed]
            mins.append(min(tv))
            if role == "target":
                argset.add(int(np.argmin(tv)))
                n_target += 1
            else:
                n_kat += 1
            del tv
        kf_id = [c for c, r in roles.items() if r == "kf"][0]
        r = dict(n_target_files=n_target, n_kat_files=n_kat, max_min_tvd_target_kat=max(mins),
                 distinct_keys_matched_by_targets=len(argset),
                 kf_tvd=C.tvd(z8[f"{kf_id}|{s}"], mine["KF"]),
                 cal_tvd={"CALA": C.tvd(z8[f"CALA|{s}"], mine["CALA"]), "CALB": C.tvd(z8[f"CALB|{s}"], mine["CALB"]),
                          "CALC": C.tvd(zx4[f"CALC|{s}"], mine["CALC"]), "CALD": C.tvd(zx4[f"CALD|{s}"], mine["CALD"])},
                 kf0_tvd_vs_w8_diagnostic=C.tvd(z8k[f"KF0|{s}"], mine["KF0"]))
        del argset, mins
        t2[s] = r
        print("T2", s, r, flush=True)
    out["T2_delivered_match"] = t2
    out["T2_pass"] = all(v["max_min_tvd_target_kat"] < 1e-9 and v["distinct_keys_matched_by_targets"] == 10 and
                         v["kf_tvd"] < 1e-9 and max(v["cal_tvd"].values()) < 1e-9 and v["kf0_tvd_vs_w8_diagnostic"] < 1e-9
                         for v in t2.values())
    # T3
    pts = [dict(base="none", kind="OR", eps=0.07), dict(base="none", kind="ORe", eps=-0.05),
           dict(base="none", kind="CP", phi=0.3), dict(base="none", kind="RB", theta=0.4),
           dict(base="none", kind="RBx", theta=-0.35), dict(base="none", kind="ALL", eps=0.03, phi=-0.2, theta=0.25)]
    t3 = []
    for sp in pts:
        kw = C.coh_params(sp)
        mx = 0.0
        for n in C.CIRCUIT_NAMES:
            a = sv_law(circ[n], kw)
            b, _ = C.law(circ[n], sp)
            mx = max(mx, C.tvd(a, b))
        t3.append(dict(spec=C.spec_tag(sp), max_tvd_sv_vs_dm=mx))
        print("T3", C.spec_tag(sp), mx, flush=True)
    out["T3_pure_coherent_sv_vs_dm"] = t3
    out["T3_pass"] = all(r["max_tvd_sv_vs_dm"] < 1e-10 for r in t3)
    # T4
    SXm = C.r1lib.op_matrix_1q(("sx", 0))
    Xm = C.r1lib.op_matrix_1q(("x", 0))
    CZm = np.diag([1, 1, 1, -1]).astype(complex)
    t4 = []
    for e in (0.01, 0.05, 0.1):
        t4.append(dict(kind="OR sx", eps=e, numeric=avg_infid(SXm, C.rx(e) @ SXm), closed=(2 / 3) * math.sin(e / 2) ** 2))
        t4.append(dict(kind="OR x", eps=e, numeric=avg_infid(Xm, C.rx(e) @ Xm), closed=(2 / 3) * math.sin(e / 2) ** 2))
    for p in (0.05, 0.1, 0.3):
        V = np.diag([1, 1, 1, -np.exp(1j * p)])
        Fp = abs((3 + np.exp(1j * p)) / 4) ** 2
        t4.append(dict(kind="CP", phi=p, numeric=avg_infid(CZm, V), closed=1 - (4 * Fp + 1) / 5))
    for th in (0.1, 0.3):
        P, _ = C.law(circ["CALZ"], dict(base="none", kind="RB", theta=th))
        p_bit0 = float(sum(P[x] for x in range(256) if ((x >> 4) & 1)))       # ca[0] = 1 on pattern 0
        t4.append(dict(kind="RB assignment on |0> (CALZ ca[0])", theta=th, numeric=p_bit0, closed=math.sin(th / 2) ** 2))
    out["T4_analytic"] = t4
    out["T4_pass"] = all(abs(r["numeric"] - r["closed"]) < 1e-12 for r in t4)
    print("T4", out["T4_pass"], flush=True)
    # T5
    base = C.get_laws(dict(base="K-median"))
    t5 = {}
    for sp in (dict(base="K-median", kind="OR", eps=0.01), dict(base="K-median", kind="CP", phi=0.05),
               dict(base="K-median", kind="RB", theta=0.05)):
        L = C.get_laws(sp)
        t5[C.spec_tag(sp)] = max(C.tvd(L[n], base[n]) for n in C.CIRCUIT_NAMES)
    out["T5_hooks_live_max_tvd"] = t5
    out["T5_pass"] = all(v > 1e-6 for v in t5.values())
    out["all_pass"] = all(out[k] for k in ("T1_pass", "T2_pass", "T3_pass", "T4_pass", "T5_pass"))
    out["sec"] = round(time.time() - t0, 1)
    C.dumpj(out, os.path.join(C.OUT, "c0_selftest.json"))
    print("all_pass", out["all_pass"], "sec", out["sec"])


if __name__ == "__main__":
    main()
