"""cklib.py -- INDEPENDENT CHECKER of V-H7+ (v_h7plus).  Own code; the producer's code (v_h7plus/*, vendor/h7lib.py)
is never imported.  Reference implementations imported read-only: R1 dmsim.BranchDM (the dmsim law, the thing H7
compares AGAINST), W8 compile_hdirect.compile_public (pinned table-keyed public compiler, keyed by Q only), W9
rule_s_v3.RuleS (the pinned decision rule), and, for the pre-job part, kf_gap/physics physlib (exact PhysBranchDM).

Own pieces:
  * EC arithmetic, Q = [d]G (checker side; the compiler only receives Q's coordinates)
  * QASM3 line parser (for the KF file, identified by its manifest ROLE, and for in-memory identity checks)
  * noise settings (SPEC 6/8; K-median-x1.5 = W5 degradation: e1, e2, e_ro x1.5, T1, T2 / 1.5) -- cross-checked
  * Aer construction "ck" (differs from W8 / V-eval2 / H7 constructions):
      - every noisy gate = native gate + ONE Kraus instruction whose Kraus set is derived here from the Choi matrix
        of the composed channel (relaxation o depolarizing); no qiskit-aer error constructors
      - readout = coherent ancilla coin read OUT on the ancilla: reset(anc); ry(2 asin sqrt(e_ro)) anc; CX(q -> anc);
        measure anc -> record; full Z-dephasing Kraus on q.  P(record, true) = P_true * flip-matrix and the
        post-measurement state of the system is the TRUE-outcome projection (SPEC 6 semantics).
      - conditionals with if_test / else (else = idle relaxation for the body duration, as dmsim)
  * eta profile-ML decoder (SPEC 5), law tests, delta-method shot-noise SD for P(cert), Newcombe interval
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
import sys

import numpy as np

ROOT = "/Users/topamini/code/양자연구/research"
R6 = os.path.join(ROOT, "r6_m4_redesign")
HERE = os.path.dirname(os.path.abspath(__file__))
W8 = os.path.join(R6, "w8_hdirect")
PY = "/Users/topamini/code/양자연구/.venv/bin/python"
PHYS = [2, 3, 4, 16, 23]
CONTROL = 1

for p in (os.path.join(ROOT, "r1_qasm_audit"), W8, os.path.join(R6, "w9_rules3")):
    if p not in sys.path:
        sys.path.append(p)


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        h.update(fh.read())
    return h.hexdigest()


def dumpj(obj, path):
    def conv(o):
        if isinstance(o, (np.integer,)):
            return int(o)
        if isinstance(o, (np.floating,)):
            return float(o)
        if isinstance(o, np.ndarray):
            return o.tolist()
        if isinstance(o, (np.bool_,)):
            return bool(o)
        raise TypeError(type(o))
    tmp = path + ".tmp"
    with open(tmp, "w") as fh:
        json.dump(obj, fh, indent=1, default=conv, ensure_ascii=False)
    os.replace(tmp, path)


# ------------------------------------------------------------------ settings (SPEC 6 / 8)
_KM = dict(e2=2.0e-3, e1=2.5e-4, e_ro=1.5e-2, T1=265e-6, T2=136e-6, t2q=68e-9, t1q=32e-9, t_meas=0.6e-6, t_ff=0.6e-6)
SETTINGS = {"K-median": dict(_KM), "K-layered": dict(_KM, e2=3.35e-3),
            "K-median-x1.5": dict(_KM, e1=_KM["e1"] * 1.5, e2=_KM["e2"] * 1.5, e_ro=_KM["e_ro"] * 1.5,
                                  T1=_KM["T1"] / 1.5, T2=_KM["T2"] / 1.5)}
SETS3 = ["K-median", "K-layered", "K-median-x1.5"]
LABELS = ["kat_k2", "kat_k3"] + [f"target_k{k}" for k in range(1, 11)]


# ------------------------------------------------------------------ EC (checker side)
P_MOD, A_C, B_C, G = 7, 2, 6, (1, 3)


def ec_add(P, Q):
    if P is None:
        return Q
    if Q is None:
        return P
    (x1, y1), (x2, y2) = P, Q
    if x1 == x2 and (y1 + y2) % P_MOD == 0:
        return None
    if P == Q:
        lam = (3 * x1 * x1 + A_C) * pow(2 * y1, -1, P_MOD) % P_MOD
    else:
        lam = (y2 - y1) * pow(x2 - x1, -1, P_MOD) % P_MOD
    x3 = (lam * lam - x1 - x2) % P_MOD
    return (x3, (lam * (x1 - x3) - y1) % P_MOD)


def ec_mul(k, P):
    R = None
    for _ in range(k):
        R = ec_add(R, P)
    return R


SPEC_MULT = {1: (1, 3), 2: (2, 2), 3: (5, 1), 4: (3, 5), 5: (4, 1), 6: (4, 6), 7: (3, 2), 8: (5, 6), 9: (2, 5), 10: (1, 4)}
assert all(ec_mul(k, G) == SPEC_MULT[k] for k in range(1, 11)) and ec_mul(11, G) is None


def compile_key(d):
    """ops of the H-direct circuit for key d, from the pinned public compiler (it only sees Q's coordinates)."""
    import compile_hdirect as C
    assert C.sha256_file(C.LIB_PATH) == C.LIB_SHA256 if hasattr(C, "sha256_file") else True
    Q = ec_mul(d, G)
    res = C.compile_public(7, 2, 6, (1, 3), Q)
    return [tuple(o) if o[0] != "if" else ("if", tuple(o[1]), [tuple(x) for x in o[2]]) for o in res["ops"]]


# ------------------------------------------------------------------ own QASM3 line parser
_RX = {
    "rz": re.compile(r"^rz\(([^)]+)\)\s+\$(\d+);$"),
    "g1": re.compile(r"^(sx|x)\s+\$(\d+);$"),
    "cz": re.compile(r"^cz\s+\$(\d+),\s*\$(\d+);$"),
    "ms": re.compile(r"^measure\s+\$(\d+)\s*->\s*(ca|cb)\[(\d)\];$"),
    "if": re.compile(r"^if\s*\((ca|cb)\[(\d)\](?:\s*==\s*true)?\)\s*\{$"),
}


def parse_qasm(path):
    loc = {p: i for i, p in enumerate(PHYS)}
    ops, stack = [], None
    with open(path) as fh:
        for raw in fh:
            s = raw.strip()
            if not s or s.startswith("//") or s.startswith("OPENQASM") or s.startswith("include") or s.startswith("bit["):
                continue
            if s == "}":
                assert stack is not None
                ops.append(("if", stack[0], stack[1]))
                stack = None
                continue
            m = _RX["if"].match(s)
            if m:
                stack = ((m.group(1), int(m.group(2))), [])
                continue
            tgt = stack[1] if stack is not None else ops
            m = _RX["rz"].match(s)
            if m:
                tgt.append(("rz", loc[int(m.group(2))], float(m.group(1))))
                continue
            m = _RX["g1"].match(s)
            if m:
                tgt.append((m.group(1), loc[int(m.group(2))]))
                continue
            m = _RX["cz"].match(s)
            if m:
                tgt.append(("cz", loc[int(m.group(1))], loc[int(m.group(2))]))
                continue
            m = _RX["ms"].match(s)
            if m:
                tgt.append(("measure", loc[int(m.group(1))], (m.group(2), int(m.group(3)))))
                continue
            raise ValueError("unparsed line: " + s)
    assert stack is None
    return ops


def ops_equal(a, b, tol=1e-12):
    if len(a) != len(b):
        return False
    for x, y in zip(a, b):
        if x[0] != y[0]:
            return False
        if x[0] == "rz":
            if x[1] != y[1] or abs(math.remainder(x[2] - y[2], 4 * math.pi)) > tol:
                return False
        elif x[0] == "if":
            if tuple(x[1]) != tuple(y[1]) or not ops_equal(x[2], y[2], tol):
                return False
        elif x[0] == "measure":
            if x[1] != y[1] or tuple(x[2]) != tuple(y[2]):
                return False
        elif tuple(x) != tuple(y):
            return False
    return True


def manifest():
    with open(os.path.join(W8, "qasm", "manifest.json")) as fh:
        return json.load(fh)


def kf_ops():
    """KF ops: the delivered file whose manifest ROLE is 'kf' (role is public; no key involved)."""
    m = manifest()
    c = [c for c in m["circuits"] if c["role"] == "kf"]
    assert len(c) == 1
    p = os.path.join(W8, c[0]["file"])
    assert sha256_file(p) == c[0]["sha256"]
    return parse_qasm(p)


def bitpos(reg_i):
    return reg_i[1] + (4 if reg_i[0] == "cb" else 0)


# ------------------------------------------------------------------ dmsim law (reference)
def dmsim_law(ops, setting):
    import dmsim
    s = SETTINGS[setting] if isinstance(setting, str) else setting
    nz = dmsim.Noise(e1=s["e1"], e2=s["e2"], e_ro=s["e_ro"], T1=s["T1"], T2=s["T2"], t1q=s["t1q"], t2q=s["t2q"],
                     t_meas=s["t_meas"], t_ff=s["t_ff"])
    p256 = dmsim.BranchDM(nz).run_ops(ops).probs256()
    P = np.zeros((16, 16))
    for r in range(256):
        P[r & 15, r >> 4] += p256[r]
    return P


def ideal_law(d):
    """SPEC 0 Fejer law P[u, v | d] (own code)."""
    def F(M, x):
        f = x - np.round(x)
        out = np.ones_like(f)
        nz = np.abs(f) > 1e-13
        out[nz] = (np.sin(np.pi * M * f[nz]) / (M * np.sin(np.pi * f[nz]))) ** 2
        return out
    k = np.arange(11)[:, None]
    fu = F(16, k / 11 - np.arange(16)[None, :] / 16)
    fv = F(16, ((k * d) % 11) / 11 - np.arange(16)[None, :] / 16)
    return fu.T @ fv / 11


# ------------------------------------------------------------------ own channels -> Kraus via Choi
PX = np.array([[0, 1], [1, 0]], complex)
PY_ = np.array([[0, -1j], [1j, 0]], complex)
PZ = np.array([[1, 0], [0, -1]], complex)
I2 = np.eye(2, dtype=complex)
PAULIS = [I2, PX, PY_, PZ]


def relax_fn(t, T1, T2):
    g = 1.0 - math.exp(-t / T1)
    c = math.exp(-t / T2)

    def f(r):
        o = np.empty_like(r)
        o[0, 0] = r[0, 0] + g * r[1, 1]
        o[1, 1] = (1 - g) * r[1, 1]
        o[0, 1] = c * r[0, 1]
        o[1, 0] = c * r[1, 0]
        return o
    return f


def dep1_fn(p):
    def f(r):
        return (1 - p) * r + (p / 3) * sum(P @ r @ P.conj().T for P in PAULIS[1:])
    return f


def dep2_fn(p):
    P2 = [np.kron(a, b) for a in PAULIS for b in PAULIS][1:]

    def f(r):
        return (1 - p) * r + (p / 15) * sum(P @ r @ P.conj().T for P in P2)
    return f


def kron_fn(fa, fb):
    """channel fa (x) fb on 2 qubits, matrix index = 2*i_b + i_a?  We use index = 2*x1 + x0 with x0 = FIRST qarg
    (qiskit little-endian).  fa acts on qarg 0 (x0), fb on qarg 1 (x1)."""
    def f(r):
        out = np.zeros_like(r)
        for i1 in range(2):
            for j1 in range(2):
                for i0 in range(2):
                    for j0 in range(2):
                        E = np.zeros((4, 4), complex)
                        E[2 * i1 + i0, 2 * j1 + j0] = 1.0
                        # coefficient of |i1 i0><j1 j0| in r
                        cf = r[2 * i1 + i0, 2 * j1 + j0]
                        if cf == 0:
                            continue
                        e1 = np.zeros((2, 2), complex)
                        e1[i1, j1] = 1
                        e0 = np.zeros((2, 2), complex)
                        e0[i0, j0] = 1
                        out += cf * np.kron(fb(e1), fa(e0))
        return out
    return f


def compose(*fs):
    """compose(f_last, ..., f_first)"""
    def f(r):
        for g in reversed(fs):
            r = g(r)
        return r
    return f


def kraus_of(fn, dim):
    J = np.zeros((dim * dim, dim * dim), complex)
    for i in range(dim):
        for j in range(dim):
            E = np.zeros((dim, dim), complex)
            E[i, j] = 1.0
            out = fn(E)                       # out[a, b]
            for a in range(dim):
                for b in range(dim):
                    J[a * dim + i, b * dim + j] = out[a, b]
    w, V = np.linalg.eigh(0.5 * (J + J.conj().T))
    Ks = [math.sqrt(x) * V[:, k].reshape(dim, dim) for k, x in enumerate(w) if x > 1e-15]
    S = sum(K.conj().T @ K for K in Ks)
    assert np.allclose(S, np.eye(dim), atol=1e-12), "not trace preserving"
    return Ks


def kraus_instruction(Ks):
    from qiskit.quantum_info import Kraus
    from qiskit_aer.noise import QuantumError
    return QuantumError(Kraus(Ks))


# ------------------------------------------------------------------ own Aer construction
def build_aer(ops, prm, variant="ok"):
    """6 qubits (0..4 system, 5 = readout ancilla), 8-bit record.  variant:
       'ok'          SPEC 6 semantics
       'wrong_post'  NEGATIVE CONTROL: post-measurement system state = RECORD (q flipped together with the record)
       'no_ff'       NEGATIVE CONTROL: no feed-forward latency t_ff (fresh conditionals start immediately)"""
    from qiskit import ClassicalRegister, QuantumCircuit, QuantumRegister
    qr = QuantumRegister(6, "q")
    rec = ClassicalRegister(8, "rec")
    qc = QuantumCircuit(qr, rec)
    T1, T2 = prm["T1"], prm["T2"]
    k1 = kraus_instruction(kraus_of(compose(relax_fn(prm["t1q"], T1, T2), dep1_fn(1.5 * prm["e1"])), 2))
    rl2 = relax_fn(prm["t2q"], T1, T2)
    k2 = kraus_instruction(kraus_of(compose(kron_fn(rl2, rl2), dep2_fn(1.25 * prm["e2"])), 4))
    deph = kraus_instruction([np.diag([1, 0]).astype(complex), np.diag([0, 1]).astype(complex)])
    theta = 2.0 * math.asin(math.sqrt(prm["e_ro"]))
    cache = {}

    def idle(q, dt):
        if dt > 1e-15:
            key = round(dt * 1e15)
            if key not in cache:
                cache[key] = kraus_instruction(kraus_of(relax_fn(dt, T1, T2), 2))
            qc.append(cache[key], [q])

    def gate(o):
        if o[0] == "rz":
            qc.rz(o[2], o[1])
        elif o[0] == "sx":
            qc.sx(o[1])
            qc.append(k1, [o[1]])
        elif o[0] == "x":
            qc.x(o[1])
            qc.append(k1, [o[1]])
        else:
            raise ValueError(o)

    clk = [0.0] * 5
    bt = {}
    for o in ops:
        k = o[0]
        if k == "rz":
            gate(o)
        elif k in ("sx", "x"):
            gate(o)
            clk[o[1]] += prm["t1q"]
        elif k == "cz":
            a, b = o[1], o[2]
            t0 = max(clk[a], clk[b])
            idle(a, t0 - clk[a])
            idle(b, t0 - clk[b])
            qc.cz(a, b)
            qc.append(k2, [a, b])
            clk[a] = clk[b] = t0 + prm["t2q"]
        elif k == "measure":
            q, b = o[1], bitpos(o[2])
            qc.reset(5)
            if theta > 0:
                qc.ry(theta, 5)
            qc.cx(q, 5)
            qc.measure(5, rec[b])
            qc.append(deph, [q])
            if variant == "wrong_post":
                with qc.if_test((rec[b], 1)):
                    qc.x(q)
                qc.measure(q, rec[b])     # overwrite record with the (flipped) system bit -> record == post state
            clk[q] += prm["t_meas"]
            bt[b] = clk[q]
        elif k == "if":
            b, body = bitpos(o[1]), o[2]
            qs = {g[1] for g in body}
            assert len(qs) == 1
            q = qs.pop()
            fresh = abs(bt[b] - clk[q]) < 1e-15
            tff = 0.0 if variant == "no_ff" else prm["t_ff"]
            t0 = max(clk[q], bt[b] + tff) if fresh else clk[q]
            idle(q, t0 - clk[q])
            dur = prm["t1q"] * sum(1 for g in body if g[0] != "rz")
            with qc.if_test((rec[b], 1)) as other:
                for g in body:
                    gate(g)
            if dur > 0:
                with other:
                    idle(q, dur)
            clk[q] = t0 + dur
        else:
            raise ValueError(o)
    return qc


def aer_counts(qc, shots, seed, threads=1):
    from qiskit_aer import AerSimulator
    sim = AerSimulator(method="density_matrix", shot_branching_enable=True, seed_simulator=int(seed),
                       max_parallel_threads=threads, max_parallel_experiments=1, max_parallel_shots=1)
    res = sim.run(qc, shots=int(shots)).result()
    T = np.zeros((16, 16), np.int64)
    for s, n in res.get_counts().items():
        r = int(s.replace(" ", ""), 2)
        T[r & 15, r >> 4] += n
    return T, res.results[0].metadata


# ------------------------------------------------------------------ statistics
def tvd(a, b):
    a = np.asarray(a, float).ravel()
    b = np.asarray(b, float).ravel()
    return 0.5 * np.abs(a / a.sum() - b / b.sum()).sum()


def chi2_pooled(counts, P, min_exp=5.0):
    """Pearson chi^2 of counts against law P, cells with expected < min_exp pooled into one cell."""
    from scipy.stats import chi2
    n = np.asarray(counts, float).ravel()
    p = np.clip(np.asarray(P, float).ravel(), 0, None)
    p = p / p.sum()
    N = n.sum()
    e = N * p
    big = e >= min_exp
    ob = list(n[big])
    eb = list(e[big])
    if (~big).any() and e[~big].sum() > 0:
        ob.append(n[~big].sum())
        eb.append(e[~big].sum())
    ob, eb = np.array(ob), np.array(eb)
    x2 = float(((ob - eb) ** 2 / eb).sum())
    df = len(ob) - 1
    return x2, df, float(chi2.sf(x2, df))


def tvd_null_p(counts, P, R=400, seed=0):
    rng = np.random.default_rng(seed)
    n = np.asarray(counts).ravel()
    N = int(n.sum())
    p = np.clip(np.asarray(P, float).ravel(), 0, None)
    p = p / p.sum()
    obs = tvd(n, p)
    X = rng.multinomial(N, p, size=R) / N
    null = 0.5 * np.abs(X - p[None, :]).sum(1)
    return obs, float(np.quantile(null, 0.99)), float((1 + (null >= obs).sum()) / (R + 1))


def eta_profile(w, d):
    """SPEC 5 profile ML: maximise sum_x w_x log(eta P_d(x) + (1-eta) B(x)), B = product of the marginals of w.
    w = counts or a law.  Own solver: bisection on the concave score (60 steps, then 3 Newton polish steps)."""
    w = np.asarray(w, float).reshape(16, 16)
    W = w.sum()
    B = np.outer(w.sum(1) / W, w.sum(0) / W).ravel()
    Pd = ideal_law(d).ravel()
    m = w.ravel() > 0
    wv, Bv, Dv = w.ravel()[m], B[m], (Pd - B)[m]

    def sc(e):
        return float((wv * Dv / (Bv + e * Dv)).sum())

    def ll(e):
        return float((wv * np.log(Bv + e * Dv)).sum())
    if sc(0.0) <= 0:
        return 0.0, ll(0.0)
    if sc(1.0) >= 0:
        return 1.0, ll(1.0)
    lo, hi = 0.0, 1.0
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        if sc(mid) > 0:
            lo = mid
        else:
            hi = mid
    e = 0.5 * (lo + hi)
    for _ in range(3):
        r = Dv / (Bv + e * Dv)
        g, h = (wv * r).sum(), -(wv * r * r).sum()
        e2 = e - g / h
        if lo - 1e-9 <= e2 <= hi + 1e-9:
            e = e2
    return float(e), ll(e)


def blind_key(w):
    """argmax_d of the profile log-likelihood (blind decode)."""
    lls = [eta_profile(w, d)[1] for d in range(1, 11)]
    return int(np.argmax(lls)) + 1


def newcombe(k1, n1, k2, n2, z=1.959963984540054):
    """Newcombe (hybrid Wilson score) 95 % interval for p1 - p2."""
    def wil(k, n):
        p = k / n
        den = 1 + z * z / n
        c = (p + z * z / (2 * n)) / den
        h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
        return c - h, c + h
    p1, p2 = k1 / n1, k2 / n2
    l1, u1 = wil(k1, n1)
    l2, u2 = wil(k2, n2)
    d = p1 - p2
    lo = d - math.sqrt((p1 - l1) ** 2 + (u2 - p2) ** 2)
    hi = d + math.sqrt((u1 - p1) ** 2 + (p2 - l2) ** 2)
    return d, lo, hi


def rule():
    import rule_s_v3 as RS
    return RS.RuleS(design="H-direct/T5/(4,4)")


def split_sizes(N, num=None, den=None):
    R = rule_cached()
    return R.split_sizes(N)


_RULE = None


def rule_cached():
    global _RULE
    if _RULE is None:
        _RULE = rule()
    return _RULE


def sample_tables(Q, N, T, rng):
    """T tables of N i.i.d. shots from law Q with the pre-registered index split: D0 ~ Mult(n0, Q), D1 ~ Mult(n1, Q)
    independent (own sampler; i.i.d. shots make the index split equivalent to two independent multinomials)."""
    Rr = rule_cached()
    n0, n1 = Rr.split_sizes(N)
    q = np.clip(np.asarray(Q, float).ravel(), 0, None)
    q = q / q.sum()
    d0 = rng.multinomial(n0, q, size=T)
    d1 = rng.multinomial(n1, q, size=T)
    return d0, d1


def decide(d0, d1, chunk=1000):
    """rule S v3 decisions on tables: returns (cert_key array, d_hat, log_EI, n_pass)."""
    Rr = rule_cached()
    out = []
    for s in range(0, d0.shape[0], chunk):
        a, b = d0[s:s + chunk], d1[s:s + chunk]
        r = Rr.decide_batch(a + b, a, b, return_pairs=False)
        out.append(np.stack([r["cert_key"], r["d_hat"], r["n_pass"], r["log_EI"]], axis=1))
    return np.concatenate(out, axis=0)
