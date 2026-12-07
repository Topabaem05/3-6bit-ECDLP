"""h7lib -- independent re-simulation library of verifier part H7 (MILESTONE_H criterion H7).

Own code (no producer import):
  * load_qasm_ops     : qiskit.qasm3.loads + own walker -> local ops (T5 physical $2,$3,$4,$16,$23 -> 0..4)
  * schedule          : own ASAP event list with the SPEC section 6 noise semantics (same model definition as dmsim:
                        1Q depolarizing + T1/T2 relaxation after sx/x, 2Q depolarizing + relaxation after cz, idle
                        relaxation inserted at synchronisation points (cz, conditional), measured qubit busy t_meas
                        without relaxation, symmetric assignment error, feed-forward latency t_ff before a conditional
                        on a just-measured bit; rz virtual)
  * exact_law         : own exact branch density-matrix simulator of the event list (numpy)
  * aer_circuit       : own Aer circuit of the same event list: explicit channel instructions at the scheduled
                        positions, readout error as a noiseless ancilla coin + CX (record = truth xor coin, state = truth),
                        conditionals as IfElseOp on the record bits (density_matrix method)
  * ideal laws, eta profile MLE (SPEC section 5 decoder model), own rule S v3 implementation (MyRuleS3)
Nothing here knows a file-ID -> key map.  Keys are only ever computed in memory from laws (blind decode).
"""
from __future__ import annotations

import hashlib
import json
import math
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))          # research/r6_m4_redesign
W8 = os.path.join(ROOT, "w8_hdirect")
W9 = os.path.join(ROOT, "w9_rules3")
W11 = os.path.join(ROOT, "w11_campaign_v4")
PHYS = [2, 3, 4, 16, 23]
R = 11
KEYS = list(range(1, 11))

K_MEDIAN = dict(e2=2.0e-3, e1=2.5e-4, e_ro=1.5e-2, T1=265e-6, T2=136e-6, t2q=68e-9, t1q=32e-9,
                t_meas=0.6e-6, t_ff=0.6e-6)


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


# ------------------------------------------------------------------ QASM -> ops
def load_qasm_ops(path):
    """Own walker over qiskit.qasm3.loads output.  ops: ('rz', q, th) ('sx', q) ('x', q) ('cz', a, b)
    ('measure', q, bit) ('if', bit, [ops]) ; bit = i for ca[i], 4 + i for cb[i]."""
    import qiskit.qasm3 as q3
    qc = q3.loads(open(path).read())
    pmap = {p: i for i, p in enumerate(PHYS)}

    def bitidx(cl):
        regs = qc.find_bit(cl).registers
        assert len(regs) == 1, regs
        reg, i = regs[0]
        assert reg.name in ("ca", "cb") and 0 <= i < 4
        return i + (4 if reg.name == "cb" else 0)

    def walk(data, qmap):
        out = []
        for ins in data:
            op = ins.operation
            qs = [qmap(q) for q in ins.qubits]
            n = op.name
            if n == "rz":
                out.append(("rz", qs[0], float(op.params[0])))
            elif n in ("sx", "x"):
                out.append((n, qs[0]))
            elif n == "cz":
                out.append(("cz", qs[0], qs[1]))
            elif n == "measure":
                out.append(("measure", qs[0], bitidx(ins.clbits[0])))
            elif n == "if_else":
                cond = op.condition
                assert len(op.blocks) == 1, "else branch not expected"
                cl, val = cond
                assert val in (True, 1)
                blk = op.blocks[0]
                inner = {bq: qs[k] for k, bq in enumerate(blk.qubits)}
                out.append(("if", bitidx(cl), walk(blk.data, lambda q: inner[q])))
            elif n == "barrier":
                continue
            else:
                raise ValueError(f"unexpected op {n}")
        return out

    def outer(q):
        p = qc.find_bit(q).index
        return pmap[p]

    return walk(qc.data, outer)


# ------------------------------------------------------------------ schedule (own ASAP semantics)
def schedule(ops, prm, nq=5):
    """Event list.  Events: ('g', q, name, th) ideal 1Q gate; ('cz', a, b) ideal; ('dep1', q, p); ('dep2', a, b, p);
    ('relax', q, dt); ('meas', q, bit, e_ro); ('if', bit, true_events, false_events).
    Pauli probabilities: p1 = 1.5 e1 (1Q average infidelity -> uniform Pauli), p2 = 1.25 e2."""
    p1, p2 = 1.5 * prm["e1"], 1.25 * prm["e2"]
    t = [0.0] * nq
    bit_time = {}
    ev = []
    eps = 1e-15

    def gate1(dst, op, q):
        if op[0] == "rz":
            dst.append(("g", q, "rz", op[2]))
            return 0.0
        dst.append(("g", q, op[0], 0.0))
        if p1 > 0:
            dst.append(("dep1", q, p1))
        dst.append(("relax", q, prm["t1q"]))
        return prm["t1q"]

    for op in ops:
        k = op[0]
        if k in ("rz", "sx", "x"):
            t[op[1]] += gate1(ev, op, op[1])
        elif k == "cz":
            a, b = op[1], op[2]
            t0 = max(t[a], t[b])
            for q in (a, b):
                if t0 - t[q] > eps:
                    ev.append(("relax", q, t0 - t[q]))
                t[q] = t0
            ev.append(("cz", a, b))
            if p2 > 0:
                ev.append(("dep2", a, b, p2))
            ev.append(("relax", a, prm["t2q"]))
            ev.append(("relax", b, prm["t2q"]))
            t[a] = t[b] = t0 + prm["t2q"]
        elif k == "measure":
            q, b = op[1], op[2]
            ev.append(("meas", q, b, prm["e_ro"]))
            t[q] += prm["t_meas"]
            bit_time[b] = t[q]
        elif k == "if":
            b, body = op[1], op[2]
            qs = {o[1] for o in body}
            assert len(qs) == 1 and all(o[0] in ("rz", "sx", "x") for o in body)
            q = qs.pop()
            fresh = abs(bit_time[b] - t[q]) < eps
            t0 = max(t[q], bit_time[b] + prm["t_ff"]) if fresh else t[q]
            if t0 - t[q] > eps:
                ev.append(("relax", q, t0 - t[q]))
            tru, dur = [], 0.0
            for o in body:
                dur += gate1(tru, o, q)
            fal = [("relax", q, dur)] if dur > 0 else []
            ev.append(("if", b, tru, fal))
            t[q] = t0 + dur
        else:
            raise ValueError(op)
    return ev, max(t)


def relax_kraus(dt, T1, T2):
    """Zero-temperature T1/T2 channel: rho00 += g rho11, rho11 *= (1-g), rho01 *= exp(-dt/T2).
    Built as amplitude damping (g) followed by a phase flip with prob pz, (1 - 2 pz) sqrt(1-g) = exp(-dt/T2)."""
    g = 1.0 - math.exp(-dt / T1)
    coh = math.exp(-dt / T2)
    s = coh / math.sqrt(1.0 - g)
    assert s <= 1.0 + 1e-12, "T2 > 2 T1"
    pz = 0.5 * (1.0 - min(1.0, s))
    A0 = np.array([[1, 0], [0, math.sqrt(1 - g)]], dtype=complex)
    A1 = np.array([[0, math.sqrt(g)], [0, 0]], dtype=complex)
    Z = np.diag([1.0, -1.0]).astype(complex)
    Ks = [math.sqrt(1 - pz) * A0, math.sqrt(1 - pz) * A1]
    if pz > 0:
        Ks += [math.sqrt(pz) * Z @ A0, math.sqrt(pz) * Z @ A1]
    return Ks


PAULI = {"I": np.eye(2, dtype=complex), "X": np.array([[0, 1], [1, 0]], dtype=complex),
         "Y": np.array([[0, -1j], [1j, 0]], dtype=complex), "Z": np.diag([1.0, -1.0]).astype(complex)}


def u1(name, th):
    if name == "rz":
        return np.diag([np.exp(-0.5j * th), np.exp(0.5j * th)])
    if name == "sx":
        return 0.5 * np.array([[1 + 1j, 1 - 1j], [1 - 1j, 1 + 1j]])
    if name == "x":
        return PAULI["X"].copy()
    raise ValueError(name)


# ------------------------------------------------------------------ own exact branch DM simulator
class ExactDM:
    """rho per classical record: array (B, 2,...,2 [row q4..q0], 2,...,2 [col q4..q0]); little-endian qubit q is
    row axis 1 + (n-1-q), col axis 1 + n + (n-1-q)."""

    def __init__(self, n=5, nbits=8):
        self.n = n
        self.R = np.zeros((1,) + (2,) * (2 * n), dtype=complex)
        self.R[(0,) * (2 * n + 1)] = 1.0
        self.rec = np.zeros(1, dtype=np.int64)
        self.nbits = nbits
        self._rk = {}

    def ax(self, q):
        return 1 + (self.n - 1 - q), 1 + self.n + (self.n - 1 - q)

    def kraus1(self, R, Ks, q):
        ar, ac = self.ax(q)
        out = 0
        for K in Ks:
            T = np.tensordot(K, R, axes=([1], [ar]))           # new axis 0 = row
            T = np.moveaxis(T, 0, ar)
            T = np.tensordot(K.conj(), T, axes=([1], [ac]))
            T = np.moveaxis(T, 0, ac)
            out = out + T
        return out

    def unitary2(self, R, U4, a, b):
        """U4 acts on (a, b) with a as the MSB of the 4x4 index."""
        U = U4.reshape(2, 2, 2, 2)
        ara, aca = self.ax(a)
        arb, acb = self.ax(b)
        T = np.tensordot(U, R, axes=([2, 3], [ara, arb]))
        T = np.moveaxis(T, [0, 1], [ara, arb])
        T = np.tensordot(U.conj(), T, axes=([2, 3], [aca, acb]))
        T = np.moveaxis(T, [0, 1], [aca, acb])
        return T

    def apply(self, R, rec, e, prm):
        k = e[0]
        if k == "g":
            return self.kraus1(R, [u1(e[2], e[3])], e[1]), rec
        if k == "dep1":
            p = e[2]
            Ks = [math.sqrt(1 - p) * PAULI["I"]] + [math.sqrt(p / 3) * PAULI[s] for s in "XYZ"]
            return self.kraus1(R, Ks, e[1]), rec
        if k == "relax":
            key = round(e[2] * 1e15)
            Ks = self._rk.get(key)
            if Ks is None:
                Ks = relax_kraus(e[2], prm["T1"], prm["T2"])
                self._rk[key] = Ks
            return self.kraus1(R, Ks, e[1]), rec
        if k == "cz":
            return self.unitary2(R, np.diag([1, 1, 1, -1]).astype(complex), e[1], e[2]), rec
        if k == "dep2":
            p = e[3]
            out = (1 - p) * R
            for s1 in "IXYZ":
                for s2 in "IXYZ":
                    if s1 + s2 == "II":
                        continue
                    out = out + (p / 15) * self.unitary2(R, np.kron(PAULI[s1], PAULI[s2]), e[1], e[2])
            return out, rec
        if k == "meas":
            q, b, er = e[1], e[2], e[3]
            ar, ac = self.ax(q)
            R0 = np.zeros_like(R)
            R1 = np.zeros_like(R)
            s0 = [slice(None)] * R.ndim
            s1 = [slice(None)] * R.ndim
            s0[ar] = s0[ac] = 0
            s1[ar] = s1[ac] = 1
            R0[tuple(s0)] = R[tuple(s0)]
            R1[tuple(s1)] = R[tuple(s1)]
            Rn = np.concatenate([(1 - er) * R0 + er * R1, er * R0 + (1 - er) * R1], axis=0)
            return Rn, np.concatenate([rec, rec | (1 << b)])
        if k == "if":
            b, tru, fal = e[1], e[2], e[3]
            m = ((rec >> b) & 1) == 1
            Rn = R.copy()
            if m.any():
                Rt = R[m]
                for ee in tru:
                    Rt, _ = self.apply(Rt, rec[m], ee, prm)
                Rn[m] = Rt
            if (~m).any() and fal:
                Rf = R[~m]
                for ee in fal:
                    Rf, _ = self.apply(Rf, rec[~m], ee, prm)
                Rn[~m] = Rf
            return Rn, rec
        raise ValueError(e)

    def run(self, events, prm):
        R, rec = self.R, self.rec
        for e in events:
            R, rec = self.apply(R, rec, e, prm)
        B = R.shape[0]
        d = 1 << self.n
        tr = np.real(np.einsum("bii->b", R.reshape(B, d, d)))
        P = np.zeros(1 << self.nbits)
        np.add.at(P, rec, tr)
        return P


def rec256_to_cells(P256):
    """record index (bit i = ca[i], bit 4+i = cb[i]) -> cell x = 16 u + v."""
    rec = np.arange(256)
    u, v = rec & 15, rec >> 4
    out = np.zeros(256)
    np.add.at(out, 16 * u + v, P256)
    return out


def rec_to_cell(rec):
    rec = np.asarray(rec, dtype=np.int64)
    return 16 * (rec & 15) + (rec >> 4)


# ------------------------------------------------------------------ own Aer circuit
def aer_circuit(events, prm, readout="coin", nq=5, nbits=8):
    """readout = 'coin' : reset(anc); X on anc with prob e_ro; CX(anc->q); measure q; CX(anc->q)
                          (record = truth xor coin, post-measurement state = truth)  -- the SPEC model
       readout = 'wrong': negative control, post-measurement state = record (no second CX)."""
    from qiskit import QuantumCircuit, ClassicalRegister, QuantumRegister
    from qiskit_aer.noise import pauli_error, kraus_error
    qr = QuantumRegister(nq + 1, "q")
    cr = ClassicalRegister(nbits, "rec")
    qc = QuantumCircuit(qr, cr)
    anc = nq
    cache = {}

    def dep1(p):
        key = ("d1", p)
        if key not in cache:
            cache[key] = pauli_error([("I", 1 - p), ("X", p / 3), ("Y", p / 3), ("Z", p / 3)]).to_instruction()
        return cache[key]

    def dep2(p):
        key = ("d2", p)
        if key not in cache:
            lst = [("II", 1 - p)] + [(a + b, p / 15) for a in "IXYZ" for b in "IXYZ" if a + b != "II"]
            cache[key] = pauli_error(lst).to_instruction()
        return cache[key]

    def relax(dt):
        key = ("r", round(dt * 1e15))
        if key not in cache:
            cache[key] = kraus_error(relax_kraus(dt, prm["T1"], prm["T2"])).to_instruction()
        return cache[key]

    def coin(e):
        key = ("c", e)
        if key not in cache:
            cache[key] = pauli_error([("X", e), ("I", 1 - e)]).to_instruction()
        return cache[key]

    def emit(c, e):
        k = e[0]
        if k == "g":
            if e[2] == "rz":
                c.rz(e[3], qr[e[1]])
            elif e[2] == "sx":
                c.sx(qr[e[1]])
            else:
                c.x(qr[e[1]])
        elif k == "dep1":
            c.append(dep1(e[2]), [qr[e[1]]])
        elif k == "dep2":
            c.append(dep2(e[3]), [qr[e[1]], qr[e[2]]])
        elif k == "relax":
            c.append(relax(e[2]), [qr[e[1]]])
        elif k == "cz":
            c.cz(qr[e[1]], qr[e[2]])
        elif k == "meas":
            q, b, er = e[1], e[2], e[3]
            if er > 0:
                c.reset(qr[anc])
                c.append(coin(er), [qr[anc]])
                c.cx(qr[anc], qr[q])
                c.measure(qr[q], cr[b])
                if readout == "coin":
                    c.cx(qr[anc], qr[q])
            else:
                c.measure(qr[q], cr[b])
        elif k == "if":
            b, tru, fal = e[1], e[2], e[3]
            if fal:
                with c.if_test((cr[b], 1)) as else_:
                    for ee in tru:
                        emit(c, ee)
                with else_:
                    for ee in fal:
                        emit(c, ee)
            else:
                with c.if_test((cr[b], 1)):
                    for ee in tru:
                        emit(c, ee)
        else:
            raise ValueError(e)

    for e in events:
        emit(qc, e)
    return qc


def run_aer(qc, shots, seed, threads=2, branching=True):
    """Returns per-shot record integers (bit i = clbit i) in the order Aer returns them."""
    from qiskit_aer import AerSimulator
    sim = AerSimulator(method="density_matrix", seed_simulator=int(seed), max_parallel_threads=threads,
                       shot_branching_enable=bool(branching))
    res = sim.run(qc, shots=int(shots), memory=True).result()
    mem = res.get_memory(0)
    return np.fromiter((int(s, 2) for s in mem), dtype=np.int64, count=len(mem))


# ------------------------------------------------------------------ ideal laws, eta
def fejer(M, x):
    x = np.asarray(x, float)
    s = np.sin(np.pi * x)
    out = np.empty_like(x)
    small = np.abs(s) < 1e-12
    out[small] = 1.0
    out[~small] = (np.sin(np.pi * M * x[~small]) / (M * s[~small])) ** 2
    return out


def ideal_cells(d, ma=4, mb=4, r=R):
    """P(u, v | d) flattened to x = 16 u + v (own Fejer formula, SPEC header)."""
    Ma, Mb = 1 << ma, 1 << mb
    u = np.arange(Ma)[:, None, None]
    v = np.arange(Mb)[None, :, None]
    k = np.arange(r)[None, None, :]
    P = (fejer(Ma, k / r - u / Ma) * fejer(Mb, (k * d % r) / r - v / Mb)).sum(-1) / r
    return P.ravel()


IDEAL = np.array([ideal_cells(d) for d in KEYS])


def product_marg(q):
    Q = np.asarray(q, float).reshape(-1, 16, 16)
    Q = Q / Q.sum((1, 2), keepdims=True)
    return (Q.sum(2)[:, :, None] * Q.sum(1)[:, None, :]).reshape(-1, 256)


def profile_eta(w, B, P, iters=100, tol=1e-14):
    """maximise f(eta) = sum_x w_x log(B_x + eta (P_x - B_x)) over eta in [0, 1] (f concave).
    Own solver: bracketed Newton on the score f'(eta) (decreasing), bisection when the Newton step leaves the bracket.
    w, B: (T, 256); P: (D, 256) -> eta (T, D), L (T, D)."""
    w = np.asarray(w, float)[:, None, :]
    Bs = np.asarray(B, float)[:, None, :]
    Dl = P[None, :, :] - Bs
    msk = w > 0
    T, D = w.shape[0], P.shape[0]

    def score(e, second=False):
        den = Bs + e[..., None] * Dl
        with np.errstate(divide="ignore", invalid="ignore"):
            r = np.where(msk, Dl / den, 0.0)
        s1 = (w * r).sum(-1)
        if second:
            return s1, -(w * r * r).sum(-1)
        return s1

    s0 = score(np.zeros((T, D)))
    s1 = score(np.ones((T, D)))
    lo = np.zeros((T, D))
    hi = np.ones((T, D))
    eta = np.full((T, D), 0.5)
    act = (s0 > 0) & (s1 < 0)
    for _ in range(iters):
        if not act.any():
            break
        f1, f2 = score(eta, second=True)
        pos = f1 > 0
        lo = np.where(act & pos, eta, lo)
        hi = np.where(act & ~pos, eta, hi)
        with np.errstate(divide="ignore", invalid="ignore"):
            en = eta - f1 / f2
        bad = ~np.isfinite(en) | (en <= lo) | (en >= hi)
        en = np.where(bad, 0.5 * (lo + hi), en)
        step = np.abs(en - eta)
        eta = np.where(act, en, eta)
        act = act & (step > tol) & ((hi - lo) > tol)
    eta = np.where(s0 <= 0, 0.0, eta)
    eta = np.where(s1 >= 0, 1.0, eta)
    with np.errstate(divide="ignore"):
        L = np.where(msk, w * np.log(np.maximum(Bs + eta[..., None] * Dl, 1e-300)), 0.0).sum(-1)
    return eta, L


def eta_decode(counts_or_law):
    """SPEC section 5 model with B = product of the (empirical or law) marginals: returns (eta (10,), L (10,))."""
    q = np.asarray(counts_or_law, float).ravel()[None]
    B = product_marg(q)
    eta, L = profile_eta(q, B, IDEAL)
    return eta[0], L[0]


# ------------------------------------------------------------------ statistics helpers
def tvd(p, q):
    return 0.5 * float(np.abs(np.asarray(p, float) - np.asarray(q, float)).sum())


def multinomial_tvd_null(law, n, R_, rng):
    law = np.asarray(law, float)
    law = law / law.sum()
    out = np.empty(R_)
    for i in range(R_):
        c = rng.multinomial(int(n), law)
        out[i] = tvd(c / n, law)
    return out


def wilson(k, n, z=1.959963984540054):
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, c - h), min(1.0, c + h))


# ------------------------------------------------------------------ own rule S v3
PREREG_SHA = "f579e5e86a787014c5846b6491b0872a82f5faac54503eede167866f5a7d297d"


class MyRuleS3:
    """Own implementation from THEOREM.md sections 0, 0.0, 0.1 + THEOREM_v4.md section 1 + prereg v3 constants.
    Constants are read from the prereg file (sha256 checked)."""

    def __init__(self, prereg_path=None, design="H-direct/T5/(4,4)"):
        prereg_path = prereg_path or os.path.join(W9, "prereg_rule_s_v3.json")
        sh = sha256_file(prereg_path)
        if sh != PREREG_SHA:
            raise RuntimeError(f"prereg sha256 mismatch {sh}")
        self.prereg_sha256 = sh
        cfg = json.load(open(prereg_path))["rule"]
        g = cfg["geometry"]
        assert g["ma"] == 4 and g["mb"] == 4 and g["r"] == 11
        self.Va = np.array(cfg["designs"][design]["Va"], float)
        self.Vb = np.array(cfg["designs"][design]["Vb"], float)
        st = cfg["statistic"]
        assert st["family"] == "llr_etamix" and st["model"] == "vis" and st["center"] == "uniform"
        eta0 = float(st["eta0"])
        self.M = self.vis_models(self.Va, self.Vb)                        # (10, 256)
        F = np.log(eta0 * self.M + (1 - eta0) / 256.0)
        A = F.reshape(10, 16, 16)
        A = A - A.mean(2, keepdims=True) - A.mean(1, keepdims=True) + A.mean((1, 2), keepdims=True)
        self.f = A.reshape(10, 256)
        tg = cfg["theta_grid"]
        assert tg["kind"] == "geometric"
        K = int(tg["K"])
        self.theta = np.array([tg["lo"] * (tg["hi"] / tg["lo"]) ** (k / (K - 1)) for k in range(K)])
        self.logw = np.full(K, -math.log(K))
        # pair columns: (j, i) j != i ; Y = (f_j - f_i) / b_ji, b_ji = max_x (f_i - f_j)
        self.pairs = [(j, i) for j in range(10) for i in range(10) if i != j]
        cols = []
        for (j, i) in self.pairs:
            b = float(np.max(self.f[i] - self.f[j]))
            assert b > 0
            Y = (self.f[j] - self.f[i]) / b
            assert Y.min() >= -1 - 1e-12
            for th in self.theta:
                cols.append(np.log1p(th * np.maximum(Y, -1.0)))
        self.LF = np.array(cols).T                                         # (256, 90*K)
        self.K = K
        self.alpha1, self.alpha2 = float(cfg["alpha1"]), float(cfg["alpha2"])
        self.thr1, self.thr2 = math.log(1 / self.alpha1), math.log(1 / self.alpha2)
        ind = cfg["independence"]
        self.num, self.den = int(ind["split"]["num"]), int(ind["split"]["den"])
        self.comps = ind["components"]
        assert len(self.comps) == 2
        self.tie_tol = float(ind["d0_key_selection"]["tie_rel_tol"])
        ref = ideal_cells(1).reshape(16, 16)
        self.ra, self.rb = ref.sum(1), ref.sum(0)

    @staticmethod
    def vis_models(Va, Vb):
        k = np.arange(R)

        def A(V, phi):
            u = np.arange(16)
            out = np.ones((len(phi), 16))
            for s in range(4):
                out *= 0.5 * (1 + V[s] * np.cos(2 * np.pi * 2 ** (3 - s) * (phi[:, None] - u[None, :] / 16)))
            return out
        Aa = A(Va, k / R)
        return np.array([(Aa.T @ A(Vb, (k * j % R) / R) / R).ravel() for j in KEYS])

    # -------- counts
    def split_mask(self, N):
        t = np.arange(N)
        return (t % self.den) < self.num

    def counts_from_cells_batch(self, cells):
        """cells (T, N) in row order -> full, d0, d1 (T, 256)."""
        T, N = cells.shape
        m = self.split_mask(N)
        off = (np.arange(T) * 256)[:, None]
        d0 = np.bincount((cells[:, m] + off).ravel(), minlength=T * 256).reshape(T, 256)
        d1 = np.bincount((cells[:, ~m] + off).ravel(), minlength=T * 256).reshape(T, 256)
        return d0 + d1, d0, d1

    # -------- pair tests
    def pair_minlog(self, full):
        S = np.asarray(full, float) @ self.LF                             # (T, 90K)
        T = S.shape[0]
        S = S.reshape(T, 90, self.K) + self.logw[None, None, :]
        mx = S.max(-1, keepdims=True)
        LE = (mx + np.log(np.exp(S - mx).sum(-1, keepdims=True)))[..., 0]  # (T, 90)
        out = np.full((T, 10, 10), np.inf)
        for c, (j, i) in enumerate(self.pairs):
            out[:, j, i] = LE[:, c]
        return out.min(2)                                                 # (T, 10) min_i log E_ji

    # -------- independence
    def log_EI(self, d0, d1):
        d0 = np.asarray(d0, float)
        d1 = np.asarray(d1, float)
        T = d0.shape[0]
        n0 = d0.sum(1)
        n1 = d1.sum(1)
        C0 = d0.reshape(T, 16, 16)
        terms = []
        for comp in self.comps:
            assert comp["model"] == "vis" and comp["kind"] == "fitted_single"
            if comp["background"] == "uniform":
                B = np.full((T, 256), 1.0 / 256)
            elif comp["background"] == "product_d0":
                s = float(comp["smooth_pseudocounts"])
                assert comp["smooth_reference"] == "ideal_marginals"
                pa = (C0.sum(2) + s * self.ra[None]) / (n0 + s)[:, None]
                pb = (C0.sum(1) + s * self.rb[None]) / (n0 + s)[:, None]
                B = (pa[:, :, None] * pb[:, None, :]).reshape(T, 256)
            else:
                raise ValueError(comp)
            eta, L = profile_eta(d0, B, self.M)                           # (T, 10)
            Lmax = L.max(1)
            tol = self.tie_tol * np.maximum(1.0, np.abs(Lmax))
            tied = L >= (Lmax - tol)[:, None]
            d0k = np.argmax(tied, axis=1)                                 # smallest tied key (0-based)
            e = eta[np.arange(T), d0k]
            epsm = float(comp["eps"])
            Q = (1 - epsm) * (e[:, None] * self.M[d0k] + (1 - e[:, None]) * B) + epsm / 256
            terms.append(math.log(0.5) + (d1 * np.log(Q)).sum(1))
        num = np.logaddexp(terms[0], terms[1])
        C1 = d1.reshape(T, 16, 16)
        a, b = C1.sum(2), C1.sum(1)
        with np.errstate(divide="ignore", invalid="ignore"):
            den = np.where(a > 0, a * np.log(a / n1[:, None]), 0).sum(1) + np.where(b > 0, b * np.log(b / n1[:, None]), 0).sum(1)
        return num - den

    def decide_chunked(self, full, d0, d1, chunk=2000):
        outs = [self.decide(full[i:i + chunk], d0[i:i + chunk], d1[i:i + chunk]) for i in range(0, len(full), chunk)]
        return {k: np.concatenate([o[k] for o in outs]) for k in outs[0]}

    def decide(self, full, d0, d1):
        Lm = self.pair_minlog(full)
        LI = self.log_EI(d0, d1)
        passes = Lm >= self.thr1
        npass = passes.sum(1)
        dhat = np.argmax(Lm, axis=1) + 1
        indep = LI >= self.thr2
        cert = (npass == 1) & passes[np.arange(len(dhat)), dhat - 1] & indep
        return dict(dhat=dhat, cert=cert, cert_key=np.where(cert, dhat, 0), npass=npass, LI=LI, indep=indep,
                    Lm=Lm)


# ------------------------------------------------------------------ table generation
def paired_tables(law_a, law_b, N, T, rng, rule, chunk=None):
    """T tables of N i.i.d. shots from each law with COMMON uniforms (inverse CDF), row split t mod den < num.
    Returns (decA, decB) dicts of concatenated arrays."""
    ca_ = np.cumsum(np.asarray(law_a, float) / np.sum(law_a))
    cb_ = np.cumsum(np.asarray(law_b, float) / np.sum(law_b))
    ca_[-1] = cb_[-1] = 1.0
    chunk = chunk or min(2000, max(1, int(2_000_000 // N)))
    outA, outB = [], []
    done = 0
    while done < T:
        t = min(chunk, T - done)
        U = rng.random((t, N))
        xa = np.minimum(np.searchsorted(ca_, U, side="right"), 255)
        xb = np.minimum(np.searchsorted(cb_, U, side="right"), 255)
        outA.append(rule.decide(*rule.counts_from_cells_batch(xa)))
        outB.append(rule.decide(*rule.counts_from_cells_batch(xb)))
        done += t
    cat = lambda L: {k: np.concatenate([d[k] for d in L]) for k in L[0]}
    return cat(outA), cat(outB)


def law_tables(law, N, T, rng, rule, chunk=None):
    c = np.cumsum(np.asarray(law, float) / np.sum(law))
    c[-1] = 1.0
    chunk = chunk or min(2000, max(1, int(2_000_000 // N)))
    out = []
    done = 0
    while done < T:
        t = min(chunk, T - done)
        x = np.minimum(np.searchsorted(c, rng.random((t, N)), side="right"), 255)
        out.append(rule.decide(*rule.counts_from_cells_batch(x)))
        done += t
    return {k: np.concatenate([d[k] for d in out]) for k in out[0]}
