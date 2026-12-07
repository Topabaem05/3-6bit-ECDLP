"""v3lib.py -- V-eval3 (independent final verifier of MILESTONE_H / M4H), own code.

Everything here was written for this verification.  Producer code is NOT imported by this module.
Contents:
  * paths, sha256, JSON helpers, deterministic seeds
  * E(F_7) arithmetic (referee-side only: used to build the EXPECTED block actions and the expected laws)
  * own ideal law (Fejer product formula, written from SPEC section 0)
  * own OpenQASM 3 walker on top of qiskit.qasm3.loads -> op list in local qubits 0..4
  * own branch state-vector simulator (noiseless) and own branch density-matrix simulator implementing the SPEC
    section 6 noise semantics (additive model: 1q gate -> depolarising -> relaxation; CZ -> 2q depolarising ->
    relaxation on both; idle relaxation before a CZ and before a conditional body; MCM readout flips the record only;
    rz virtual).  Written from the SPEC text and the semantics reported by the producers, not from their code.
  * own implementation of rule S v3 from prereg_rule_s_v3.json (pair e-values, independence e-value with the D0 fit,
    v3 tie rule) -- different numerical route (separate eta solver with early exit, per-key tensors).
  * order guard and canary as registered in campaign_v4.json.
Leak rule: nothing in this module writes files; callers must never write an ID->key relation.
"""
from __future__ import annotations

import hashlib
import json
import math
import os

import numpy as np

V3 = os.path.dirname(os.path.abspath(__file__))
R6 = os.path.dirname(os.path.dirname(V3))
W8 = os.path.join(R6, "w8_hdirect")
W9 = os.path.join(R6, "w9_rules3")
W10 = os.path.join(R6, "w10_tools")
W11 = os.path.join(R6, "w11_campaign_v4")
W7 = os.path.join(R6, "w7_campaign")
PY = "/Users/topamini/code/양자연구/.venv/bin/python"
PHYS = [2, 3, 4, 16, 23]
CONTROL = 1
T5_EDGES = {(0, 1), (1, 2), (1, 3), (3, 4)}
P_, A_, B_ = 7, 2, 6
G = (1, 3)
R = 11
KEYS = list(range(1, 11))
INV = {k: pow(k, -1, R) for k in KEYS}


# ------------------------------------------------------------------ helpers
def sha256_file(p):
    with open(p, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def _conv(o):
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, (set, tuple)):
        return list(o)
    raise TypeError(type(o))


def dumpj(obj, path):
    with open(path, "w") as fh:
        json.dump(obj, fh, indent=1, default=_conv, ensure_ascii=False)
        fh.write("\n")


def loadj(path):
    with open(path) as fh:
        return json.load(fh)


def seed_of(tag):
    return int.from_bytes(hashlib.sha256(("v_eval3|" + tag).encode()).digest()[:8], "little")


def wilson(k, n, z=1.959963984540054):
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, c - h), min(1.0, c + h))


# ------------------------------------------------------------------ E(F_7) (referee side)
def ec_points():
    pts = sorted((x, y) for x in range(P_) for y in range(P_) if (y * y - x ** 3 - A_ * x - B_) % P_ == 0)
    return [None] + pts


POINTS = ec_points()
LABEL = {P: i for i, P in enumerate(POINTS)}


def ec_add(P, Q):
    if P is None:
        return Q
    if Q is None:
        return P
    (x1, y1), (x2, y2) = P, Q
    if x1 == x2 and (y1 + y2) % P_ == 0:
        return None
    if P == Q:
        lam = (3 * x1 * x1 + A_) * pow(2 * y1, -1, P_) % P_
    else:
        lam = (y2 - y1) * pow(x2 - x1, -1, P_) % P_
    x3 = (lam * lam - x1 - x2) % P_
    return (x3, (lam * (x1 - x3) - y1) % P_)


def ec_mul(k, P):
    out = None
    for _ in range(k % R):
        out = ec_add(out, P)
    return out


def trans_table(C):
    """label l -> label(P_l + C), l = 0..10."""
    return [LABEL[ec_add(POINTS[l], C)] for l in range(11)]


def stage_constants(Qpt):
    a = [ec_mul(2 ** (3 - s), G) for s in range(4)]
    b = [ec_mul(2 ** (3 - s), Qpt) for s in range(4)]
    return a, b


def reachable(ma=4):
    """D_k for a-stage k: labels of {[j 2^(ma-k)]G : j = 0..2^k-1}."""
    out = []
    for k in range(ma):
        out.append(sorted({LABEL[ec_mul(j * 2 ** (ma - k), G)] for j in range(2 ** k)}))
    return out


# ------------------------------------------------------------------ ideal laws (own formula)
def fejer(M, x):
    x = np.asarray(x, float)
    f = x - np.round(x)
    out = np.ones_like(f)
    nz = np.abs(f) > 1e-14
    out[nz] = (np.sin(math.pi * M * f[nz]) / (M * np.sin(math.pi * f[nz]))) ** 2
    return out


def ideal_law(d, ma=4, mb=4):
    """P[u, v | d] (16 x 16) = (1/r) sum_k F_Ma(k/r - u/Ma) F_Mb(k d/r - v/Mb)."""
    Ma, Mb = 2 ** ma, 2 ** mb
    P = np.zeros((Ma, Mb))
    u = np.arange(Ma)
    v = np.arange(Mb)
    for k in range(R):
        P += np.outer(fejer(Ma, k / R - u / Ma), fejer(Mb, (k * d % R) / R - v / Mb))
    return P / R


IDEAL = {d: ideal_law(d) for d in KEYS}


def kf_ideal():
    """KF ideal law claimed by X1: delta(u=0) x F16(1/32 - v/16).  (Checked independently by simulation.)"""
    P = np.zeros((16, 16))
    P[0, :] = fejer(16, 1.0 / 32 - np.arange(16) / 16)
    return P


def tvd(a, b):
    return 0.5 * float(np.abs(np.asarray(a) - np.asarray(b)).sum())


def mutual_info(P):
    P = np.asarray(P, float)
    P = P / P.sum()
    pa, pb = P.sum(1), P.sum(0)
    m = P > 0
    return float((P[m] * np.log(P[m] / np.outer(pa, pb)[m])).sum())


# ------------------------------------------------------------------ QASM walker (own)
def qasm_ops(text):
    """qiskit.qasm3.loads -> ops in local qubits: ('rz',q,th) ('sx',q) ('x',q) ('cz',a,b)
    ('measure',q,(reg,i)) ('if',(reg,i),[ops]).  Raises on anything else."""
    import qiskit.qasm3 as q3
    qc = q3.loads(text)
    regs = {}
    for cr in qc.cregs:
        for i, c in enumerate(cr):
            regs[c] = (cr.name, i)

    def loc(qc_, q):
        n = qc_.find_bit(q).index
        return PHYS.index(n)

    def conv(qc_, data, outer=None):
        out = []
        for ins in data:
            op = ins.operation
            nm = op.name
            if nm == "if_else":
                cond = op.condition
                if not (isinstance(cond, tuple) and cond[1] in (1, True)):
                    raise ValueError("unsupported condition " + repr(cond))
                if len(op.blocks) != 1 and op.blocks[1] is not None and len(op.blocks[1].data):
                    raise ValueError("else branch not supported")
                blk = op.blocks[0]
                # map block qubits to outer qubits
                qmap = {bq: oq for bq, oq in zip(blk.qubits, ins.qubits)}
                body = []
                for bi in blk.data:
                    bn = bi.operation.name
                    qs = [PHYS.index(qc_.find_bit(qmap[q]).index) for q in bi.qubits]
                    if bn == "rz":
                        body.append(("rz", qs[0], float(bi.operation.params[0])))
                    elif bn in ("sx", "x"):
                        body.append((bn, qs[0]))
                    else:
                        raise ValueError("unsupported op in if body: " + bn)
                out.append(("if", regs[cond[0]], body))
                continue
            qs = [loc(qc_, q) for q in ins.qubits]
            if nm == "rz":
                out.append(("rz", qs[0], float(op.params[0])))
            elif nm in ("sx", "x"):
                out.append((nm, qs[0]))
            elif nm == "cz":
                out.append(("cz", qs[0], qs[1]))
            elif nm == "measure":
                out.append(("measure", qs[0], regs[ins.clbits[0]]))
            elif nm == "barrier":
                continue
            else:
                raise ValueError("unsupported op " + nm)
        return out

    return conv(qc, qc.data)


def ops_from_json(lst):
    out = []
    for o in lst:
        if o[0] == "rz":
            out.append(("rz", int(o[1]), float(o[2])))
        elif o[0] in ("sx", "x"):
            out.append((o[0], int(o[1])))
        elif o[0] == "cz":
            out.append(("cz", int(o[1]), int(o[2])))
        elif o[0] == "measure":
            out.append(("measure", int(o[1]), (o[2][0], int(o[2][1]))))
        elif o[0] == "if":
            out.append(("if", (o[1][0], int(o[1][1])), ops_from_json(o[2])))
        else:
            raise ValueError(o)
    return out


def bitpos(regi):
    reg, i = regi
    return i if reg == "ca" else 4 + i


def cz_count(ops):
    return sum(1 for o in ops if o[0] == "cz")


# ------------------------------------------------------------------ gate matrices
SQ2 = math.sqrt(0.5)
MAT_SX = 0.5 * np.array([[1 + 1j, 1 - 1j], [1 - 1j, 1 + 1j]])
MAT_X = np.array([[0, 1], [1, 0]], complex)


def mat_rz(th):
    return np.array([[np.exp(-0.5j * th), 0], [0, np.exp(0.5j * th)]])


def mat1(o):
    if o[0] == "rz":
        return mat_rz(o[2])
    if o[0] == "sx":
        return MAT_SX
    if o[0] == "x":
        return MAT_X
    raise ValueError(o)


def apply1_vec(psi, U, q, n=5):
    """psi (..., 2^n) little-endian; apply U on qubit q."""
    sh = psi.shape[:-1]
    t = psi.reshape(sh + (2 ** (n - 1 - q), 2, 2 ** q))
    t = np.einsum("ab,...xbz->...xaz", U, t)
    return t.reshape(sh + (2 ** n,))


def apply_cz_vec(psi, a, b, n=5):
    idx = np.arange(2 ** n)
    sign = np.where(((idx >> a) & 1) & ((idx >> b) & 1), -1.0, 1.0)
    return psi * sign


def block_unitary(ops, n=5):
    """Own 2^n x 2^n unitary of a gate list (columns = images of basis states)."""
    U = np.eye(2 ** n, dtype=complex)        # rows = amplitude index, act on columns as states
    psi = U.T.copy()                          # psi[col] = state vector of column
    for o in ops:
        if o[0] == "cz":
            psi = apply_cz_vec(psi, o[1], o[2], n)
        else:
            psi = apply1_vec(psi, mat1(o), o[1], n)
    return psi.T


# ------------------------------------------------------------------ noiseless branch state vector
def sv_law(ops):
    """Exact noiseless record law P[u, v] by branching on every measurement (ideal readout)."""
    br = [(np.eye(32, dtype=complex)[0], 0, 1.0)]   # (normalised psi, record, prob)

    def run(seq, br):
        for o in seq:
            k = o[0]
            if k == "cz":
                br = [(apply_cz_vec(p, o[1], o[2]), r, w) for p, r, w in br]
            elif k in ("rz", "sx", "x"):
                U = mat1(o)
                br = [(apply1_vec(p, U, o[1]), r, w) for p, r, w in br]
            elif k == "measure":
                q, b = o[1], bitpos(o[2])
                nb = []
                idx = np.arange(32)
                m1 = ((idx >> q) & 1) == 1
                for p, r, w in br:
                    p1 = float(np.sum(np.abs(p[m1]) ** 2))
                    for bit, pr in ((0, 1 - p1), (1, p1)):
                        if pr > 1e-15:
                            pp = np.where(m1 if bit else ~m1, p, 0)
                            nb.append((pp / math.sqrt(pr), r | (bit << b), w * pr))
                br = nb
            elif k == "if":
                b = bitpos(o[1])
                nb = []
                for p, r, w in br:
                    if (r >> b) & 1:
                        for oo in o[2]:
                            p = apply1_vec(p, mat1(oo), oo[1])
                    nb.append((p, r, w))
                br = nb
            else:
                raise ValueError(o)
        return br

    br = run(ops, br)
    P = np.zeros(256)
    for p, r, w in br:
        P[r] += w
    return rec_to_uv(P)


def rec_to_uv(P256):
    """record r (bit i = ca[i], bit 4+i = cb[i]) -> P[u, v]."""
    out = np.zeros((16, 16))
    for r in range(256):
        out[r & 15, r >> 4] += P256[r]
    return out


# ------------------------------------------------------------------ noise settings (SPEC 6/8; x_f as in the shared definition)
_KM = dict(e2=2.0e-3, e1=2.5e-4, e_ro=1.5e-2, T1=265e-6, T2=136e-6, t2q=68e-9, t1q=32e-9, t_meas=0.6e-6, t_ff=0.6e-6)
SETTINGS = {
    "K-median": dict(_KM),
    "K-layered": dict(_KM, e2=3.35e-3),
    "K-good": dict(e2=1.0e-3, e1=2.0e-4, e_ro=1.0e-2, T1=300e-6, T2=200e-6, t2q=68e-9, t1q=32e-9, t_meas=0.6e-6,
                   t_ff=0.6e-6),
    "K-slow": dict(_KM, t_meas=1.6e-6, t_ff=2.0e-6),
    "K-mcm3": dict(_KM, e_ro=3e-2),
    "K-mcm5": dict(_KM, e_ro=5e-2),
}
for _f in (1.5, 2.0, 2.5):
    SETTINGS[f"K-median-x{_f:g}"] = dict(_KM, e1=_KM["e1"] * _f, e2=_KM["e2"] * _f, e_ro=min(0.5, _KM["e_ro"] * _f),
                                         T1=_KM["T1"] / _f, T2=_KM["T2"] / _f)
SETTING_ORDER = ["K-median", "K-layered", "K-good", "K-slow", "K-mcm3", "K-mcm5",
                 "K-median-x1.5", "K-median-x2", "K-median-x2.5"]


# ------------------------------------------------------------------ own branch density-matrix simulator
PAULI = {"I": np.eye(2, dtype=complex), "X": MAT_X, "Y": np.array([[0, -1j], [1j, 0]]),
         "Z": np.diag([1.0, -1.0]).astype(complex)}


def sop(K):
    """superoperator of a Kraus list on row-major vec(rho)."""
    return sum(np.kron(k, k.conj()) for k in K)


def sop_relax(t, T1, T2):
    S = np.zeros((4, 4), complex)
    if t <= 0:
        return np.eye(4, dtype=complex)
    g = 1 - math.exp(-t / T1)
    c = math.exp(-t / T2)
    # vec index r*2+c
    S[0, 0] = 1.0
    S[0, 3] = g
    S[3, 3] = 1 - g
    S[1, 1] = c
    S[2, 2] = c
    return S


def sop_dep1(p):
    return sop([math.sqrt(1 - p) * PAULI["I"]] + [math.sqrt(p / 3) * PAULI[s] for s in "XYZ"])


def sop_dep2(p):
    K = []
    for a in "IXYZ":
        for b in "IXYZ":
            w = 1 - p if a + b == "II" else p / 15
            K.append(math.sqrt(w) * np.kron(PAULI[a], PAULI[b]))
    return sop(K)


def sop_kron(Sa, Sb):
    """two 1q superops (4x4, vec r*2+c) -> 2q superop on vec ((ra*2+rb)*4 + ca*2+cb)."""
    A = Sa.reshape(2, 2, 2, 2)
    B = Sb.reshape(2, 2, 2, 2)
    return np.einsum("ACac,BDbd->ABCDabcd", A, B).reshape(16, 16)


class NoisyDM:
    """Branch density matrix over the 8-bit record.  R: (Bn, 32, 32), rec: (Bn,)."""

    def __init__(self, prm, n=5):
        self.p = prm
        self.n = n
        self.R = np.zeros((1, 32, 32), complex)
        self.R[0, 0, 0] = 1.0
        self.rec = np.zeros(1, np.int64)
        self.t = [0.0] * n
        self.pend = [np.eye(4, dtype=complex) for _ in range(n)]
        self.bit_t = {}
        noisy = prm is not None
        self.noisy = noisy
        if noisy:
            self.D1 = sop_dep1(1.5 * prm["e1"])
            self.RL1 = sop_relax(prm["t1q"], prm["T1"], prm["T2"])
            RL2 = sop_relax(prm["t2q"], prm["T1"], prm["T2"])
            CZ = np.diag([1, 1, 1, -1]).astype(complex)
            self.CZN = sop_kron(RL2, RL2) @ sop_dep2(1.25 * prm["e2"]) @ sop([CZ])
        else:
            self.CZN = sop([np.diag([1, 1, 1, -1]).astype(complex)])
        self._rc = {}

    def relax(self, dt):
        if not self.noisy or dt <= 1e-15:
            return np.eye(4, dtype=complex)
        k = round(dt * 1e13)
        if k not in self._rc:
            self._rc[k] = sop_relax(dt, self.p["T1"], self.p["T2"])
        return self._rc[k]

    # -- tensor application
    def _app1(self, R, S, q):
        Bn = R.shape[0]
        H, L = 2 ** (self.n - 1 - q), 2 ** q
        T = R.reshape(Bn, H, 2, L, H, 2, L)
        T = np.einsum("PQrc,xhrlicm->xhPliQm", S.reshape(2, 2, 2, 2), T, optimize=False)
        return T.reshape(Bn, 32, 32)

    def _app2(self, R, S, a, b):
        Bn = R.shape[0]
        T = R.reshape((Bn,) + (2,) * 10)
        ra, rb = 1 + (self.n - 1 - a), 1 + (self.n - 1 - b)
        ca, cb = ra + self.n, rb + self.n
        S8 = S.reshape((2,) * 8)            # [ra',rb',ca',cb', ra,rb,ca,cb]
        T = np.tensordot(S8, T, axes=([4, 5, 6, 7], [ra, rb, ca, cb]))
        T = np.moveaxis(T, [0, 1, 2, 3], [ra, rb, ca, cb])
        return np.ascontiguousarray(T).reshape(Bn, 32, 32)

    def flush(self, q):
        S = self.pend[q]
        if not np.array_equal(S, np.eye(4)):
            self.R = self._app1(self.R, S, q)
        self.pend[q] = np.eye(4, dtype=complex)

    def idle(self, q, t0):
        dt = t0 - self.t[q]
        if dt > 1e-15:
            self.pend[q] = self.relax(dt) @ self.pend[q]
            self.t[q] = t0

    def g1(self, o):
        q = o[1]
        U = sop([mat1(o)])
        if o[0] == "rz" or not self.noisy:
            self.pend[q] = U @ self.pend[q]
            if o[0] != "rz" and self.noisy is False:
                pass
            return
        self.pend[q] = self.RL1 @ self.D1 @ U @ self.pend[q]
        self.t[q] += self.p["t1q"]

    def cz(self, a, b):
        if self.noisy:
            t0 = max(self.t[a], self.t[b])
            self.idle(a, t0)
            self.idle(b, t0)
        S = self.CZN @ sop_kron(self.pend[a], self.pend[b])
        self.R = self._app2(self.R, S, a, b)
        self.pend[a] = np.eye(4, dtype=complex)
        self.pend[b] = np.eye(4, dtype=complex)
        if self.noisy:
            self.t[a] = self.t[b] = t0 + self.p["t2q"]

    def measure(self, q, bit):
        self.flush(q)
        idx = np.arange(32)
        m1 = ((idx >> q) & 1) == 1
        M1 = np.outer(m1, m1)
        M0 = np.outer(~m1, ~m1)
        R0 = self.R * M0
        R1 = self.R * M1
        e = self.p["e_ro"] if self.noisy else 0.0
        self.R = np.concatenate([(1 - e) * R0 + e * R1, e * R0 + (1 - e) * R1], axis=0)
        self.rec = np.concatenate([self.rec, self.rec | (1 << bit)])
        if self.noisy:
            self.t[q] += self.p["t_meas"]
        self.bit_t[bit] = self.t[q]

    def cond(self, bit, body):
        qs = {o[1] for o in body}
        assert len(qs) == 1
        q = qs.pop()
        self.flush(q)
        if self.noisy:
            fresh = abs(self.bit_t[bit] - self.t[q]) < 1e-15
            t0 = max(self.t[q], self.bit_t[bit] + self.p["t_ff"]) if fresh else self.t[q]
            self.idle(q, t0)
            self.flush(q)
        Sb = np.eye(4, dtype=complex)
        dur = 0.0
        for o in body:
            U = sop([mat1(o)])
            if o[0] != "rz" and self.noisy:
                U = self.RL1 @ self.D1 @ U
                dur += self.p["t1q"]
            Sb = U @ Sb
        m = ((self.rec >> bit) & 1) == 1
        if m.any():
            self.R[m] = self._app1(self.R[m], Sb, q)
        if self.noisy and dur > 0 and (~m).any():
            self.R[~m] = self._app1(self.R[~m], self.relax(dur), q)
        if self.noisy:
            self.t[q] = self.t[q] + dur

    def run(self, ops):
        for o in ops:
            k = o[0]
            if k == "cz":
                self.cz(o[1], o[2])
            elif k in ("rz", "sx", "x"):
                self.g1(o)
            elif k == "measure":
                self.measure(o[1], bitpos(o[2]))
            elif k == "if":
                self.cond(bitpos(o[1]), o[2])
            else:
                raise ValueError(o)
        for q in range(self.n):
            self.flush(q)
        return self

    def law(self):
        tr = np.real(np.einsum("bii->b", self.R))
        P = np.zeros(256)
        np.add.at(P, self.rec, tr)
        return rec_to_uv(P)

    def duration(self):
        return max(self.t)


def dm_law(ops, setting):
    prm = SETTINGS[setting] if setting else None
    s = NoisyDM(prm).run(ops)
    return s.law(), s.duration()


# ------------------------------------------------------------------ rule S v3 (own implementation from the prereg)
def _lse(a, axis):
    m = np.max(a, axis=axis, keepdims=True)
    return np.squeeze(m, axis=axis) + np.log(np.sum(np.exp(a - m), axis=axis))


class MyRuleS:
    """Rule S v3 written from prereg_rule_s_v3.json (H-direct/T5/(4,4) visibilities)."""

    def __init__(self, prereg_path=None, design="H-direct/T5/(4,4)"):
        prereg_path = prereg_path or os.path.join(W9, "prereg_rule_s_v3.json")
        with open(prereg_path, "rb") as fh:
            raw = fh.read()
        self.prereg_sha256 = sha256_bytes(raw)
        cfg = json.loads(raw)["rule"]
        self.cfg = cfg
        Va = cfg["designs"][design]["Va"]
        Vb = cfg["designs"][design]["Vb"]
        st = cfg["statistic"]
        assert st["family"] == "llr_etamix" and st["center"] == "uniform" and st["model"] == "vis"
        self.eta0 = float(st["eta0"])
        self.thr1 = math.log(1 / float(cfg["alpha1"]))
        self.thr2 = math.log(1 / float(cfg["alpha2"]))
        tg = cfg["theta_grid"]
        assert tg["kind"] == "geometric"
        K = int(tg["K"])
        self.theta = np.array([tg["lo"] * (tg["hi"] / tg["lo"]) ** (k / (K - 1)) for k in range(K)])
        self.logw = np.full(K, -math.log(K))
        # visibility-model laws m_j (own construction)
        self.m = np.array([self._vis_law(j, Va, Vb).ravel() for j in KEYS])     # (10, 256)
        F = np.log(self.eta0 * self.m + (1 - self.eta0) / 256.0).reshape(10, 16, 16)
        F = F - F.mean(axis=2, keepdims=True) - F.mean(axis=1, keepdims=True) + F.mean(axis=(1, 2), keepdims=True)
        self.f = F.reshape(10, 256)
        # per candidate j: (9, K, 256) log(1 + theta Y_ji)
        self.LG = np.zeros((10, 9, K, 256))
        self.others = []
        for j in range(10):
            oth = [i for i in range(10) if i != j]
            self.others.append(oth)
            for n_, i in enumerate(oth):
                D = self.f[j] - self.f[i]
                b = max(float(np.max(self.f[i] - self.f[j])), 1e-300)
                Y = D / b
                assert Y.min() >= -1 - 1e-12
                self.LG[j, n_] = np.log1p(self.theta[:, None] * np.maximum(Y[None, :], -1.0))
        ind = cfg["independence"]
        self.num, self.den = int(ind["split"]["num"]), int(ind["split"]["den"])
        self.tie = float(ind["d0_key_selection"]["tie_rel_tol"])
        self.comps = ind["components"]
        for c in self.comps:
            assert c["kind"] == "fitted_single" and c["model"] == "vis"
            assert c["Va"] == "design" and c["smooth_reference"] == "ideal_marginals"
        P1 = IDEAL[1]
        self.ra, self.rb = P1.sum(1), P1.sum(0)

    @staticmethod
    def _vis_law(j, Va, Vb):
        u = np.arange(16)
        out = np.zeros((16, 16))
        for k in range(R):
            A = np.ones(16)
            Bv = np.ones(16)
            for s in range(4):
                A *= 0.5 * (1 + Va[s] * np.cos(2 * math.pi * 2 ** (3 - s) * (k / R - u / 16)))
                Bv *= 0.5 * (1 + Vb[s] * np.cos(2 * math.pi * 2 ** (3 - s) * ((k * j % R) / R - u / 16)))
            out += np.outer(A, Bv)
        return out / R

    def split_sizes(self, N):
        q, r = divmod(N, self.den)
        n0 = q * self.num + min(r, self.num)
        return n0, N - n0

    # ---- pair tests
    def pair_min(self, full):
        """full (T, 256) -> min_i log E_ji (T, 10)."""
        full = np.asarray(full, float)
        out = np.empty((full.shape[0], 10))
        K = len(self.theta)
        for j in range(10):
            S = (full @ self.LG[j].reshape(9 * K, 256).T).reshape(-1, 9, K) + self.logw[None, None, :]
            out[:, j] = _lse(S, axis=2).min(axis=1)
        return out

    # ---- independence test
    @staticmethod
    def _eta_profile(c0, B, M, iters=60):
        """maximise sum_x c0 log(B + eta (M_j - B)) over eta in [0, 1], all candidates: (T,10) eta, ll."""
        T = c0.shape[0]
        Dm = M[None, :, :] - B[:, None, :]                          # (T,10,256)
        Bb = B[:, None, :]
        c = c0[:, None, :]

        def sc(e):
            den = Bb + e[:, :, None] * Dm
            r = Dm / den
            return (c * r).sum(2), (c * r * r).sum(2)

        g0, _ = sc(np.zeros((T, 10)))
        g1, _ = sc(np.ones((T, 10)))
        lo = np.zeros((T, 10))
        hi = np.ones((T, 10))
        e = np.full((T, 10), 0.3)
        for it in range(iters):
            g, h = sc(e)
            lo = np.where(g > 0, e, lo)
            hi = np.where(g <= 0, e, hi)
            step = np.where(h > 0, g / np.where(h > 0, h, 1.0), 0.0)
            new = e + step
            bad = ~((new > lo) & (new < hi)) | (h <= 0)
            new = np.where(bad, 0.5 * (lo + hi), new)
            done = np.abs(new - e) < 1e-15
            e = new
            if np.all(done):
                break
        e = np.where(g0 <= 0, 0.0, np.where(g1 >= 0, 1.0, e))
        ll = (c * np.log(Bb + e[:, :, None] * Dm)).sum(2)
        return e, ll

    def log_e_indep(self, d0, d1, return_keys=False):
        d0 = np.asarray(d0, float)
        d1 = np.asarray(d1, float)
        T = d0.shape[0]
        n0 = d0.sum(1)
        n1 = d1.sum(1)
        logs = []
        keys = []
        for c in self.comps:
            if c["background"] == "uniform":
                B = np.full((T, 256), 1 / 256.0)
            elif c["background"] == "product_d0":
                s = float(c["smooth_pseudocounts"])
                C = d0.reshape(T, 16, 16)
                pa = (C.sum(2) + s * self.ra[None, :]) / (n0 + s)[:, None]
                pb = (C.sum(1) + s * self.rb[None, :]) / (n0 + s)[:, None]
                B = (pa[:, :, None] * pb[:, None, :]).reshape(T, 256)
            else:
                raise ValueError(c["background"])
            eta, ll = self._eta_profile(d0, B, self.m)
            Lm = ll.max(1, keepdims=True)
            tol = self.tie * np.maximum(1.0, np.abs(Lm))
            tied = ll >= Lm - tol
            kk = np.argmax(tied, axis=1)                 # smallest tied key (0-based)
            e = eta[np.arange(T), kk]
            eps = float(c["eps"])
            Q = (1 - eps) * (B + e[:, None] * (self.m[kk] - B)) + eps / 256.0
            logs.append((d1 * np.log(Q)).sum(1))
            keys.append(kk + 1)
        num = _lse(np.stack(logs, 1) + math.log(0.5), axis=1)
        C1 = d1.reshape(T, 16, 16)

        def xl(c, n):
            with np.errstate(divide="ignore", invalid="ignore"):
                return np.where(c > 0, c * np.log(np.where(c > 0, c, 1) / n[:, None]), 0.0).sum(1)

        den = xl(C1.sum(2), n1) + xl(C1.sum(1), n1)
        LI = num - den
        return (LI, np.stack(keys, 1)) if return_keys else LI

    def decide(self, full, d0, d1):
        Lm = self.pair_min(full)
        LI = self.log_e_indep(d0, d1)
        passes = Lm >= self.thr1
        npass = passes.sum(1)
        dhat = np.argmax(Lm, axis=1) + 1
        indep = LI >= self.thr2
        cert = (npass == 1) & passes[np.arange(len(dhat)), dhat - 1] & indep
        return dict(cert_key=np.where(cert, dhat, 0), certified=cert, d_hat=dhat, npass=npass, indep=indep, LI=LI,
                    pair_min=Lm)


# ------------------------------------------------------------------ sampling, order guard, canary
def cell_law(P):
    """P[u, v] -> law over x = 16 u + v."""
    p = np.asarray(P, float).ravel()
    p = np.clip(p, 0, None)
    return p / p.sum()


def sample_rows(rng, p, N, n_rep):
    """(n_rep, N) uint8 cells, i.i.d. from p (inverse CDF)."""
    cdf = np.cumsum(p)
    cdf[-1] = 1.0
    U = rng.random((n_rep, N))
    x = np.searchsorted(cdf, U, side="right")
    return np.minimum(x, 255).astype(np.uint8)


def split_counts(rows, num=2, den=8):
    """rows (T, N) -> full, d0, d1 counts (T, 256); D0 = rows t mod den < num."""
    T, N = rows.shape
    t = np.arange(N)
    m0 = (t % den) < num
    full = np.zeros((T, 256), np.int64)
    d0 = np.zeros((T, 256), np.int64)
    for i in range(T):
        full[i] = np.bincount(rows[i], minlength=256)
        d0[i] = np.bincount(rows[i][m0], minlength=256)
    return full, d0, full - d0


def order_guard_flags(rows, z=8.0, frac=0.01):
    """registered order guard for each row sequence: flag iff A > E + z sqrt(E+1) + frac N for x, u or v."""
    rows = np.asarray(rows).astype(np.int64)
    T, N = rows.shape
    flags = np.zeros(T, bool)
    for arr in (rows, rows >> 4, rows & 15):
        A = (arr[:, 1:] == arr[:, :-1]).sum(1)
        E = np.zeros(T)
        for i in range(T):
            c = np.bincount(arr[i]).astype(float)
            E[i] = (c * (c - 1)).sum() / N
        flags |= A > E + z * np.sqrt(E + 1) + frac * N
    return flags


def pattern_cell(bits):
    u = sum(int(bits[i]) << i for i in range(4))
    v = sum(int(bits[4 + i]) << i for i in range(4))
    return 16 * u + v


CAL_PATTERNS = {"CALA": "01001101", "CALB": "10110010", "CALC": "00011011", "CALD": "00100111"}
CAL_FILES = {"CALA": os.path.join(W7, "circuits", "CALA.qasm"), "CALB": os.path.join(W7, "circuits", "CALB.qasm"),
             "CALC": os.path.join(W11, "circuits", "CALC.qasm"), "CALD": os.path.join(W11, "circuits", "CALD.qasm")}
