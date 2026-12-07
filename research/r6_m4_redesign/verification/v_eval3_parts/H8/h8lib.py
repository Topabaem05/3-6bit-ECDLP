"""h8lib.py -- own code of verifier part H8 (M4H criterion H8: tools and pipeline errors).

Written for this verification only.  It imports no producer module.  It reads, as DATA, the frozen
campaign_v4.json, the prereg v3 constants file, the pinned block library (for the mini-compiler of erroneous
circuits) and the delivered OpenQASM 3 texts.

Contents
  * curve / labels / ideal law (Fejer)                                   -> ec_*, ideal_law
  * own exact branch density-matrix simulator, SPEC section 6 semantics   -> DMSim, law_of_ops
  * own OpenQASM 3 text parser for the restricted campaign format          -> parse_qasm_text
  * own mini-compiler (stage tables -> library blocks -> W4 template)       -> MiniCompiler
  * own rule S v3 (from THEOREM.md section 0 / prereg v3 constants)          -> MyRuleS
  * own order guard, canary, referee (campaign_v4 rule text)                 -> order_guard_batch, ...
No file-ID -> key mapping is ever written by this module.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import re

import numpy as np

ROOT = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
HERE = os.path.dirname(os.path.abspath(__file__))
CAMPAIGN = os.path.join(ROOT, "w11_campaign_v4", "campaign_v4.json")
PREREG = os.path.join(ROOT, "w9_rules3", "prereg_rule_s_v3.json")
LIB = os.path.join(ROOT, "w8_hdirect", "lib", "lib_hdirect_T5_by_table.json")
QASM_DIR = os.path.join(ROOT, "w8_hdirect", "qasm")

P_MOD, A_COEF, B_COEF = 7, 2, 6
G_PT = (1, 3)
R_ORD = 11
MA = MB = 4


def sha256_file(p):
    with open(p, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


# ===================================================================================== curve
def ec_points():
    pts = sorted((x, y) for x in range(P_MOD) for y in range(P_MOD)
                 if (y * y - (x ** 3 + A_COEF * x + B_COEF)) % P_MOD == 0)
    return [None] + pts                       # label 0 = O, then lexicographic


def ec_add(P, Q):
    if P is None:
        return Q
    if Q is None:
        return P
    (x1, y1), (x2, y2) = P, Q
    if x1 == x2 and (y1 + y2) % P_MOD == 0:
        return None
    if P == Q:
        lam = (3 * x1 * x1 + A_COEF) * pow(2 * y1, -1, P_MOD) % P_MOD
    else:
        lam = (y2 - y1) * pow(x2 - x1, -1, P_MOD) % P_MOD
    x3 = (lam * lam - x1 - x2) % P_MOD
    return (x3, (lam * (x1 - x3) - y1) % P_MOD)


def ec_mul(k, P):
    R = None
    for _ in range(int(k) % R_ORD):
        R = ec_add(R, P)
    return R


PTS = ec_points()
LABEL = {P: i for i, P in enumerate(PTS)}


def table_of(C):
    """translation table label -> label(P_label + C)"""
    return [LABEL[ec_add(PTS[l], C)] for l in range(11)]


# ===================================================================================== ideal law
def fejer(M, x):
    x = np.asarray(x, dtype=float)
    s = np.sin(np.pi * x)
    out = np.ones_like(x)
    nz = np.abs(s) > 1e-12
    out[nz] = (np.sin(np.pi * M * x[nz]) / (M * s[nz])) ** 2
    return out


def ideal_law(d, ma=MA, mb=MB, r=R_ORD):
    """P(u, v | d) as a 256 vector indexed x = 16 u + v."""
    Ma, Mb = 2 ** ma, 2 ** mb
    u = np.arange(Ma)[:, None]
    v = np.arange(Mb)[None, :]
    P = np.zeros((Ma, Mb))
    for k in range(r):
        P += fejer(Ma, k / r - u / Ma) * fejer(Mb, k * d / r - v / Mb)
    P /= r
    return P.reshape(-1)


def product_law(P):
    M = P.reshape(16, 16)
    return np.outer(M.sum(1), M.sum(0)).reshape(-1)


def tvd(p, q):
    return 0.5 * float(np.abs(np.asarray(p) - np.asarray(q)).sum())


# ===================================================================================== simulator
SETTINGS = {}
_KM = dict(e2=2.0e-3, e1=2.5e-4, e_ro=1.5e-2, T1=265e-6, T2=136e-6, t2q=68e-9, t1q=32e-9, t_meas=0.6e-6, t_ff=0.6e-6)
SETTINGS["K-median"] = dict(_KM)
SETTINGS["K-layered"] = dict(_KM, e2=3.35e-3)
SETTINGS["K-good"] = dict(e2=1.0e-3, e1=2.0e-4, e_ro=1.0e-2, T1=300e-6, T2=200e-6, t2q=68e-9, t1q=32e-9,
                          t_meas=0.6e-6, t_ff=0.6e-6)
SETTINGS["K-slow"] = dict(_KM, t_meas=1.6e-6, t_ff=2.0e-6)
SETTINGS["K-mcm3"] = dict(_KM, e_ro=3e-2)
SETTINGS["K-mcm5"] = dict(_KM, e_ro=5e-2)
for _f in (1.5, 2.0, 2.5):
    SETTINGS[f"K-median-x{_f:g}"] = dict(_KM, e1=_KM["e1"] * _f, e2=_KM["e2"] * _f, e_ro=min(0.5, _KM["e_ro"] * _f),
                                         T1=_KM["T1"] / _f, T2=_KM["T2"] / _f)
SETTINGS["noiseless"] = dict(e2=0.0, e1=0.0, e_ro=0.0, T1=None, T2=None, t2q=68e-9, t1q=32e-9, t_meas=0.6e-6,
                             t_ff=0.6e-6)

_PX = np.array([[0, 1], [1, 0]], complex)
_PY = np.array([[0, -1j], [1j, 0]], complex)
_PZ = np.array([[1, 0], [0, -1]], complex)
_PI = np.eye(2, dtype=complex)
_PAULIS = [_PI, _PX, _PY, _PZ]


def u1(op):
    if op[0] == "rz":
        t = float(op[2])
        return np.diag([np.exp(-0.5j * t), np.exp(0.5j * t)])
    if op[0] == "sx":
        return 0.5 * np.array([[1 + 1j, 1 - 1j], [1 - 1j, 1 + 1j]])
    if op[0] == "x":
        return _PX.copy()
    raise ValueError(op)


def so1(U):
    """1-qubit superoperator as 4x4 on vec index (row, col) -> 2 row + col."""
    return np.kron(U, U.conj())


def so1_kraus(Ks):
    return sum(np.kron(K, K.conj()) for K in Ks)


def so_relax(t, T1, T2):
    if T1 is None or t <= 0:
        return np.eye(4, dtype=complex)
    g = 1.0 - math.exp(-t / T1)
    c = math.exp(-t / T2)
    S = np.zeros((4, 4), complex)
    S[0, 0] = 1.0           # |0><0| <- |0><0|
    S[0, 3] = g             # |0><0| <- |1><1|
    S[3, 3] = 1.0 - g
    S[1, 1] = c
    S[2, 2] = c
    return S


def so_dep1(p):
    return so1_kraus([math.sqrt(1 - p) * _PI] + [math.sqrt(p / 3) * P for P in _PAULIS[1:]])


def so2_kraus(Ks):
    """2-qubit superop as 16x16 on vec index (ra rb, ca cb): ((ra*2+rb)*4 + (ca*2+cb)).  K acts on |a b> with a = MSB."""
    return sum(np.kron(K, K.conj()) for K in Ks)


def so_dep2(p):
    Ks = []
    for i, A in enumerate(_PAULIS):
        for j, B in enumerate(_PAULIS):
            w = (1 - p) if (i == 0 and j == 0) else p / 15
            Ks.append(math.sqrt(w) * np.kron(A, B))
    return so2_kraus(Ks)


def kron_so(Sa, Sb):
    """two 1q superops (4x4, index (r,c)) -> 2q superop in the (ra rb, ca cb) layout."""
    Sa4 = Sa.reshape(2, 2, 2, 2)    # [ra_o, ca_o, ra_i, ca_i]
    Sb4 = Sb.reshape(2, 2, 2, 2)
    S = np.einsum("aceg,bdfh->abcdefgh", Sa4, Sb4)    # [ra_o, rb_o, ca_o, cb_o, ra_i, rb_i, ca_i, cb_i]
    return S.reshape(16, 16)


CZ_U = np.diag([1, 1, 1, -1]).astype(complex)


class DMSim:
    """Exact branch density matrix of 5 qubits (little-endian: basis bit q = qubit q), one branch per record value.
    Semantics (SPEC section 6, additive model):
      sx/x: U, then 1q depolarizing with uniform Pauli prob 1.5 e1, then T1/T2 relaxation for t1q; rz virtual.
      cz: both qubits wait (relaxation) until the later clock, CZ, 2q depolarizing (Pauli prob 1.25 e2), T1/T2 for t2q.
      measure: projective, record flipped with prob e_ro, state keeps the true outcome, qubit busy t_meas.
      if(bit){body}: on the bit just measured on that qubit waits until t_meas end + t_ff; older bits: no latency;
                     sx/x in the body noisy in the executed branch, relaxation for the body duration in both."""

    def __init__(self, s):
        self.s = s
        self.R = np.zeros((1, 32, 32), complex)
        self.R[0, 0, 0] = 1.0
        self.rec = np.zeros(1, np.int64)
        self.time = [0.0] * 5
        self.pend = [np.eye(4, dtype=complex) for _ in range(5)]
        self.bit_time = {}
        self.D1 = so_dep1(1.5 * s["e1"])
        self.D2 = so_dep2(1.25 * s["e2"])
        self.RL1 = so_relax(s["t1q"], s["T1"], s["T2"])
        RL2 = so_relax(s["t2q"], s["T1"], s["T2"])
        self.CZN = kron_so(RL2, RL2) @ self.D2 @ so2_kraus([CZ_U])

    # tensor helpers -----------------------------------------------------------------------------
    @staticmethod
    def _axes(q):
        return 1 + (4 - q), 6 + (4 - q)

    def _app1(self, R, S, q):
        B = R.shape[0]
        T = R.reshape((B,) + (2,) * 10)
        ar, ac = self._axes(q)
        S4 = S.reshape(2, 2, 2, 2)
        T = np.tensordot(S4, T, axes=([2, 3], [ar, ac]))
        T = np.moveaxis(T, [0, 1], [ar, ac])
        return T.reshape(B, 32, 32)

    def _app2(self, S, a, b):
        B = self.R.shape[0]
        T = self.R.reshape((B,) + (2,) * 10)
        ara, aca = self._axes(a)
        arb, acb = self._axes(b)
        S8 = S.reshape((2,) * 8)
        T = np.tensordot(S8, T, axes=([4, 5, 6, 7], [ara, arb, aca, acb]))
        T = np.moveaxis(T, [0, 1, 2, 3], [ara, arb, aca, acb])
        self.R = T.reshape(B, 32, 32)

    def _relax(self, dt):
        return so_relax(dt, self.s["T1"], self.s["T2"])

    def _idle(self, q, t):
        dt = t - self.time[q]
        if dt > 1e-15:
            self.pend[q] = self._relax(dt) @ self.pend[q]
            self.time[q] = t

    def _flush(self, q):
        if not np.array_equal(self.pend[q], np.eye(4)):
            self.R = self._app1(self.R, self.pend[q], q)
        self.pend[q] = np.eye(4, dtype=complex)

    # ops -------------------------------------------------------------------------------------------
    def g1(self, op):
        q = op[1]
        S = so1(u1(op))
        if op[0] == "rz":
            self.pend[q] = S @ self.pend[q]
            return
        self.pend[q] = self.RL1 @ self.D1 @ S @ self.pend[q]
        self.time[q] += self.s["t1q"]

    def cz(self, a, b):
        t0 = max(self.time[a], self.time[b])
        self._idle(a, t0)
        self._idle(b, t0)
        S = self.CZN @ kron_so(self.pend[a], self.pend[b])
        self._app2(S, a, b)
        self.pend[a] = np.eye(4, dtype=complex)
        self.pend[b] = np.eye(4, dtype=complex)
        self.time[a] = self.time[b] = t0 + self.s["t2q"]

    def measure(self, q, bit):
        self._flush(q)
        B = self.R.shape[0]
        T = self.R.reshape((B,) + (2,) * 10)
        ar, ac = self._axes(q)
        idx0 = [slice(None)] * 11
        idx1 = [slice(None)] * 11
        idx0[ar] = 0
        idx0[ac] = 0
        idx1[ar] = 1
        idx1[ac] = 1
        R0 = np.zeros_like(T)
        R1 = np.zeros_like(T)
        R0[tuple(idx0)] = T[tuple(idx0)]
        R1[tuple(idx1)] = T[tuple(idx1)]
        e = self.s["e_ro"]
        rec0 = ((1 - e) * R0 + e * R1).reshape(B, 32, 32)
        rec1 = (e * R0 + (1 - e) * R1).reshape(B, 32, 32)
        self.R = np.concatenate([rec0, rec1], 0)
        self.rec = np.concatenate([self.rec, self.rec | (1 << bit)])
        self.time[q] += self.s["t_meas"]
        self.bit_time[bit] = self.time[q]

    def cond(self, bit, body):
        qs = {o[1] for o in body}
        assert len(qs) == 1
        q = qs.pop()
        self._flush(q)
        bt = self.bit_time[bit]
        if abs(bt - self.time[q]) < 1e-15:
            t0 = max(self.time[q], bt + self.s["t_ff"])
        else:
            t0 = self.time[q]
        self._idle(q, t0)
        self._flush(q)
        Sb = np.eye(4, dtype=complex)
        dur = 0.0
        for o in body:
            S = so1(u1(o))
            if o[0] != "rz":
                S = self.RL1 @ self.D1 @ S
                dur += self.s["t1q"]
            Sb = S @ Sb
        m = ((self.rec >> bit) & 1) == 1
        if m.any():
            self.R[m] = self._app1(self.R[m], Sb, q)
        if (~m).any() and dur > 0:
            self.R[~m] = self._app1(self.R[~m], self._relax(dur), q)
        self.time[q] = t0 + dur

    def run(self, ops):
        for o in ops:
            k = o[0]
            if k == "cz":
                self.cz(o[1], o[2])
            elif k in ("rz", "sx", "x"):
                self.g1(o)
            elif k == "measure":
                self.measure(o[1], recbit(o[2]))
            elif k == "if":
                self.cond(recbit(o[1]), o[2])
            else:
                raise ValueError(o)
        for q in range(5):
            self._flush(q)
        return self

    def law_cells(self):
        tr = np.real(np.einsum("bii->b", self.R))
        P = np.zeros(256)
        np.add.at(P, self.rec, tr)          # P indexed by record r (bit i = ca[i], bit 4+i = cb[i])
        r = np.arange(256)
        cells = 16 * (r & 15) + (r >> 4)
        out = np.zeros(256)
        out[cells] = P
        return out


def recbit(regi):
    reg, i = regi
    return int(i) if reg == "ca" else 4 + int(i)


def law_of_ops(ops, setting):
    s = SETTINGS[setting] if isinstance(setting, str) else setting
    sim = DMSim(s).run(ops)
    P = sim.law_cells()
    P = np.clip(P, 0.0, None)
    return P / P.sum(), max(sim.time)


# ===================================================================================== QASM text parser
PHYS = [2, 3, 4, 16, 23]
_PMAP = {p: i for i, p in enumerate(PHYS)}
_re_rz = re.compile(r"^rz\(([^)]*)\)\s+\$(\d+);$")
_re_1q = re.compile(r"^(sx|x)\s+\$(\d+);$")
_re_cz = re.compile(r"^cz\s+\$(\d+),\s*\$(\d+);$")
_re_me = re.compile(r"^measure\s+\$(\d+)\s*->\s*(ca|cb)\[(\d)\];$")
_re_if = re.compile(r"^if\s*\(\s*(ca|cb)\[(\d)\]\s*(==\s*true)?\s*\)\s*\{$")


def parse_qasm_text(txt):
    ops = []
    stack = [ops]
    for line in txt.splitlines():
        line = line.strip()
        if not line or line.startswith("//") or line.startswith("OPENQASM") or line.startswith("include") \
                or line.startswith("bit["):
            continue
        cur = stack[-1]
        m = _re_rz.match(line)
        if m:
            cur.append(("rz", _PMAP[int(m.group(2))], float(m.group(1))))
            continue
        m = _re_1q.match(line)
        if m:
            cur.append((m.group(1), _PMAP[int(m.group(2))]))
            continue
        m = _re_cz.match(line)
        if m:
            cur.append(("cz", _PMAP[int(m.group(1))], _PMAP[int(m.group(2))]))
            continue
        m = _re_me.match(line)
        if m:
            cur.append(("measure", _PMAP[int(m.group(1))], (m.group(2), int(m.group(3)))))
            continue
        m = _re_if.match(line)
        if m:
            body = []
            cur.append(("if", (m.group(1), int(m.group(2))), body))
            stack.append(body)
            continue
        if line == "}":
            stack.pop()
            continue
        raise ValueError("unparsed line: " + line)
    assert len(stack) == 1
    return ops


def load_qasm_ops(path):
    with open(path) as fh:
        return parse_qasm_text(fh.read())


# ===================================================================================== mini-compiler
CONTROL = 1


def H_ops(q):
    return [("rz", q, math.pi / 2), ("sx", q), ("rz", q, math.pi / 2)]


def assemble(blocks_a, blocks_b, b_phase_sign=+1.0):
    ops = []
    for reg, blocks, sg in (("ca", blocks_a, 1.0), ("cb", blocks_b, b_phase_sign)):
        for i, blk in enumerate(blocks):
            ops += H_ops(CONTROL)
            ops += blk
            for t in range(i):
                ops.append(("if", (reg, t), [("rz", CONTROL, -sg * math.pi / 2 ** (i - t))]))
            ops += H_ops(CONTROL)
            ops.append(("measure", CONTROL, (reg, i)))
            ops.append(("if", (reg, i), [("x", CONTROL)]))
    return ops


class MiniCompiler:
    """Own reimplementation of the public compilation recipe, used ONLY to build ERRONEOUS circuits (and the correct
    ones for comparison): stage constants a = [8,4,2,1]*Pa, b = [8,4,2,1]*Pb (or any list of points given
    explicitly), translation tables by own EC arithmetic, reachable domains from the a-tables, library lookup by
    (table, domain, placement) with full-block fallback, one placement per circuit chosen by the a-stage
    (sum CZ, sum depth) rule, W4 stage template."""

    def __init__(self, lib_path=LIB):
        with open(lib_path, "rb") as fh:
            raw = fh.read()
        self.lib_sha = hashlib.sha256(raw).hexdigest()
        self.lib = json.loads(raw.decode())

    @staticmethod
    def _key(lst):
        return ",".join(str(int(t)) for t in lst)

    def compile_points(self, consts_a, consts_b, b_phase_sign=1.0, placement=None):
        ta = [table_of(C) for C in consts_a]
        tb = [table_of(C) for C in consts_b]
        doms = []
        cur = [0]
        for t in ta:
            doms.append(sorted(cur))
            cur = sorted(set(cur) | {t[x] for x in cur})
        E = self.lib["entries"]
        ent_a = []
        for t, D in zip(ta, doms):
            slot = E[self._key(t)]
            e = {pk: ("full", v) for pk, v in slot["full"].items()}
            dk = self._key(D)
            if dk in slot:
                e.update({pk: (dk, v) for pk, v in slot[dk].items()})
            ent_a.append(e)
        ent_b = [{pk: ("full", v) for pk, v in E[self._key(t)]["full"].items()} for t in tb]
        if placement is None:
            common = set.intersection(*[set(e) for e in ent_a]) & set.intersection(*[set(e) for e in ent_b])
            cands = sorted(((sum(e[pk][1]["cz"] for e in ent_a), sum(e[pk][1]["cz_depth"] for e in ent_a)),
                            tuple(int(q) for q in pk.split(",")), pk) for pk in common)
            placement = cands[0][2]
        blocks = []
        info = []
        for e in ent_a + ent_b:
            dk, blk = e[placement]
            ops = []
            for o in blk["ops"]:
                if o[0] == "rz":
                    ops.append(("rz", int(o[1]), float(o[2])))
                elif o[0] == "cz":
                    ops.append(("cz", int(o[1]), int(o[2])))
                else:
                    ops.append((o[0], int(o[1])))
            blocks.append(ops)
            info.append(dict(domain=dk, cz=blk["cz"]))
        return assemble(blocks[:4], blocks[4:], b_phase_sign), dict(placement=placement, stages=info)

    def compile_GQ(self, Pa, Pb, **kw):
        ca = [ec_mul(2 ** (3 - s), Pa) for s in range(4)]
        cb = [ec_mul(2 ** (3 - s), Pb) for s in range(4)]
        return self.compile_points(ca, cb, **kw)


# ===================================================================================== rule S v3 (own)
def _logsumexp(a, axis):
    m = np.max(a, axis=axis, keepdims=True)
    m = np.where(np.isfinite(m), m, 0.0)
    return np.squeeze(m, axis) + np.log(np.sum(np.exp(a - m), axis=axis))


class MyRuleS:
    """Own implementation of rule S v3 from w6_rigorous/THEOREM.md sections 0, 0.0, 0.1 and the constants in
    prereg_rule_s_v3.json (read here; sha256 checked)."""

    PREREG_SHA = "f579e5e86a787014c5846b6491b0872a82f5faac54503eede167866f5a7d297d"

    def __init__(self, prereg_path=PREREG, design="H-direct/T5/(4,4)", early_stop=False):
        self.early_stop = early_stop
        if sha256_file(prereg_path) != self.PREREG_SHA:
            raise RuntimeError("prereg sha256 mismatch")
        with open(prereg_path) as fh:
            pr = json.load(fh)
        r = pr["rule"]
        self.alpha1, self.alpha2 = float(r["alpha1"]), float(r["alpha2"])
        self.thr1, self.thr2 = math.log(1 / self.alpha1), math.log(1 / self.alpha2)
        tg = r["theta_grid"]
        assert tg["kind"] == "geometric"
        self.theta = np.geomspace(tg["lo"], tg["hi"], int(tg["K"]))
        st = r["statistic"]
        assert st["family"] == "llr_etamix" and st["model"] == "vis" and st["center"] == "uniform"
        eta0 = float(st["eta0"])
        V = r["designs"][design]
        self.Va, self.Vb = np.array(V["Va"], float), np.array(V["Vb"], float)
        ind = r["independence"]
        self.split_num, self.split_den = int(ind["split"]["num"]), int(ind["split"]["den"])
        self.comps = ind["components"]
        self.tie_tol = float(ind["d0_key_selection"]["tie_rel_tol"])
        self.eta_iters = int(ind["eta_solver"]["iters"])
        self.keys = list(range(1, 11))
        # visibility model m^vis_j
        self.m = np.array([self.mvis(j) for j in self.keys])           # (10, 256)
        assert np.allclose(self.m.sum(1), 1.0, atol=1e-12) and self.m.min() > 0
        P1 = ideal_law(1).reshape(16, 16)
        self.ref_a, self.ref_b = P1.sum(1), P1.sum(0)
        # statistic: double-centred log(eta0 m + (1 - eta0)/256)
        F = np.log(eta0 * self.m + (1 - eta0) / 256.0).reshape(10, 16, 16)
        F = F - F.mean(2, keepdims=True) - F.mean(1, keepdims=True) + F.mean((1, 2), keepdims=True)
        self.f = F.reshape(10, 256)
        self.pairs = [(j, i) for j in range(10) for i in range(10) if i != j]
        Y = np.zeros((len(self.pairs), 256))
        self.b = np.zeros(len(self.pairs))
        for p, (j, i) in enumerate(self.pairs):
            b = float(np.max(self.f[i] - self.f[j]))
            assert b > 0
            self.b[p] = b
            Y[p] = (self.f[j] - self.f[i]) / b
        self.Y = Y
        assert Y.min() >= -1 - 1e-12
        self.LT = np.log1p(self.theta[:, None, None] * Y[None, :, :])   # (K, 90, 256)
        self.LTm = self.LT.reshape(-1, 256).T                           # (256, K*90)

    def A_V(self, V, phi, M=16):
        u = np.arange(M)
        out = np.ones(M)
        m = len(V)
        for s in range(m):
            out *= 0.5 * (1 + V[s] * np.cos(2 * np.pi * 2 ** (m - 1 - s) * (phi - u / M)))
        return out

    def mvis(self, j):
        M = np.zeros((16, 16))
        for k in range(R_ORD):
            M += np.outer(self.A_V(self.Va, k / R_ORD), self.A_V(self.Vb, k * j / R_ORD))
        return (M / R_ORD).reshape(-1)

    # -------------------------------------------------------------------------------------------
    def split_counts(self, rows):
        """rows: (T, N) int array (row order) -> full, d0, d1 counts (T, 256)."""
        rows = np.asarray(rows)
        T, N = rows.shape
        t = np.arange(N)
        in0 = (t % self.split_den) < self.split_num
        full = bincount2d(rows, 256).astype(float)
        d0 = bincount2d(rows[:, in0], 256).astype(float)
        return full, d0, full - d0

    def _profile(self, n0, Bk):
        """n0 (T,256); Bk (T,256) background. Returns L (T,10), eta (T,10)."""
        T = n0.shape[0]
        D = self.m[None, :, :] - Bk[:, None, :]                     # (T,10,256)
        Bb = Bk[:, None, :]
        n = n0[:, None, :]

        def score(eta):
            den = Bb + eta[..., None] * D
            return np.sum(n * D / den, -1), -np.sum(n * D * D / (den * den), -1)

        s0, _ = score(np.zeros((T, 10)))
        s1, _ = score(np.ones((T, 10)))
        lo = np.zeros((T, 10))
        hi = np.ones((T, 10))
        eta = np.full((T, 10), 0.5)
        for _ in range(self.eta_iters):
            s, h = score(eta)
            lo = np.where(s > 0, eta, lo)
            hi = np.where(s <= 0, eta, hi)
            with np.errstate(divide="ignore", invalid="ignore"):
                newt = eta - s / h
            ok = np.isfinite(newt) & (newt > lo) & (newt < hi)
            new_eta = np.where(ok, newt, 0.5 * (lo + hi))
            done = np.max(np.abs(new_eta - eta)) < 1e-15 if self.early_stop else False
            eta = new_eta
            if done:
                break
        eta = np.where(s0 <= 0, 0.0, eta)
        eta = np.where(s1 >= 0, 1.0, eta)
        L = np.sum(n * np.log(Bb + eta[..., None] * D), -1)
        return L, eta

    def decide(self, full, d0, d1):
        full = np.atleast_2d(full).astype(float)
        d0 = np.atleast_2d(d0).astype(float)
        d1 = np.atleast_2d(d1).astype(float)
        T = full.shape[0]
        K = len(self.theta)
        S = (full @ self.LTm).reshape(T, K, len(self.pairs))
        logE = _logsumexp(S - math.log(K), 1)                       # (T, 90)
        minlog = np.full((T, 10), np.inf)
        for p, (j, i) in enumerate(self.pairs):
            minlog[:, j] = np.minimum(minlog[:, j], logE[:, p])
        A = minlog >= self.thr1
        d_hat = np.argmax(minlog, 1) + 1
        # independence
        n0 = d0.sum(1)
        n1 = d1.sum(1)
        lq = []
        d0key = []
        for comp in self.comps:
            assert comp["kind"] == "fitted_single" and comp["model"] == "vis"
            if comp["background"] == "uniform":
                Bk = np.full((T, 256), 1 / 256.0)
            elif comp["background"] == "product_d0":
                assert comp["smooth_reference"] == "ideal_marginals"
                ps = float(comp["smooth_pseudocounts"])
                M0 = d0.reshape(T, 16, 16)
                pa = (M0.sum(2) + ps * self.ref_a[None, :]) / (n0[:, None] + ps)
                pb = (M0.sum(1) + ps * self.ref_b[None, :]) / (n0[:, None] + ps)
                Bk = (pa[:, :, None] * pb[:, None, :]).reshape(T, 256)
            else:
                raise ValueError(comp["background"])
            L, eta = self._profile(d0, Bk)
            Lmax = L.max(1, keepdims=True)
            tol = self.tie_tol * np.maximum(1.0, np.abs(Lmax))
            tied = L >= Lmax - tol
            k0 = np.argmax(tied, 1)                                     # smallest tied key
            e0 = eta[np.arange(T), k0]
            eps = float(comp["eps"])
            Q = (1 - eps) * (e0[:, None] * self.m[k0] + (1 - e0[:, None]) * Bk) + eps / 256.0
            lq.append(np.sum(d1 * np.log(Q), 1))
            d0key.append(k0 + 1)
        lq = np.array(lq).T                                             # (T, C)
        w = 1.0 / len(self.comps)
        M1 = d1.reshape(T, 16, 16)
        ca, cb = M1.sum(2), M1.sum(1)
        with np.errstate(divide="ignore", invalid="ignore"):
            la = np.where(ca > 0, ca * np.log(ca / n1[:, None]), 0.0).sum(1)
            lb = np.where(cb > 0, cb * np.log(cb / n1[:, None]), 0.0).sum(1)
        log_EI = _logsumexp(lq + math.log(w), 1) - (la + lb)
        indep = log_EI >= self.thr2
        nA = A.sum(1)
        cert = (nA == 1) & indep & A[np.arange(T), d_hat - 1]
        cert_key = np.where(cert, d_hat, 0)
        return dict(certified=cert, cert_key=cert_key, d_hat=d_hat, minlog=minlog, log_EI=log_EI,
                    indep_reject=indep, nA=nA, d0_key=np.array(d0key).T)

    def decide_rows(self, rows):
        full, d0, d1 = self.split_counts(rows)
        return self.decide(full, d0, d1)


# ===================================================================================== guard / canary
def bincount2d(rows, nb):
    rows = np.asarray(rows, dtype=np.int64)
    T = rows.shape[0]
    idx = rows + nb * np.arange(T, dtype=np.int64)[:, None]
    return np.bincount(idx.ravel(), minlength=nb * T).reshape(T, nb)


def order_guard_rows(rows, z=8.0, frac=0.01):
    """rows (T, N) -> flag (T,) bool. For x, u, v: A = #adjacent equal rows, E = sum c (c-1)/N; flag iff
    A > E + z sqrt(E + 1) + frac N for any of the three."""
    rows = np.asarray(rows, dtype=np.int64)
    T, N = rows.shape
    flag = np.zeros(T, bool)
    for arr, nb in ((rows, 256), (rows >> 4, 16), (rows & 15, 16)):
        A = np.count_nonzero(arr[:, 1:] == arr[:, :-1], axis=1)
        c = bincount2d(arr, nb).astype(float)
        E = (c * (c - 1)).sum(1) / N
        flag |= A > E + z * np.sqrt(E + 1.0) + frac * N
    return flag


def pattern_cell(s):
    b = [int(ch) for ch in s]
    return 16 * sum(b[i] << i for i in range(4)) + sum(b[4 + i] << i for i in range(4))


def canary_ok_rows(rows, pattern):
    exp = pattern_cell(pattern)
    return np.argmax(bincount2d(rows, 256), axis=1) == exp


# ===================================================================================== record transforms
def cell_to_rec(x):
    x = np.asarray(x, dtype=np.int64)
    u, v = x >> 4, x & 15
    return u | (v << 4)               # record bit i = ca[i] (u bit i), bit 4+i = cb[i] (v bit i)


def rec_to_cell(r):
    r = np.asarray(r, dtype=np.int64)
    return 16 * (r & 15) + (r >> 4)


def perm_cell_map(sigma):
    """sigma: tuple of 8 source positions; exported record bit j = true record bit sigma[j].  Returns map cell->cell."""
    out = np.zeros(256, np.int64)
    for x in range(256):
        r = int(cell_to_rec(x))
        r2 = 0
        for j in range(8):
            r2 |= ((r >> sigma[j]) & 1) << j
        out[x] = int(rec_to_cell(r2))
    return out


SIG_TRANSPOSE = (4, 5, 6, 7, 0, 1, 2, 3)          # ca <-> cb
SIG_MSB_FIRST = (3, 2, 1, 0, 7, 6, 5, 4)          # each register read MSB first
SIG_STRING_REV = (7, 6, 5, 4, 3, 2, 1, 0)         # concatenated 8-bit string reversed
SIG_REV_A_ONLY = (3, 2, 1, 0, 4, 5, 6, 7)
SIG_REV_B_ONLY = (0, 1, 2, 3, 7, 6, 5, 4)
SIG_ROT_P1 = tuple((j + 1) % 8 for j in range(8))
SIG_ROT_M1 = tuple((j - 1) % 8 for j in range(8))


def inv_mod(k):
    return pow(int(k), -1, R_ORD)


# ===================================================================================== referee (own)
def kat_verdict(cert_key, k):
    if cert_key == k:
        return "PASS"
    if cert_key and cert_key == inv_mod(k):
        return "SWAP_ALARM"
    if cert_key:
        return "PIPELINE_ERROR"
    return "NOT_CERTIFIED"
