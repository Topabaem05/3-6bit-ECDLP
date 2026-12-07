"""ck_lib.py -- INDEPENDENT CHECKER for r9_robustness/hetero (campaign v4.1 under device heterogeneity).

Simulation only (nothing to IBM, no credentials, no git).  Written from scratch by the checker; the producer's code
(r9_robustness/hetero/*.py) is NOT imported here.  Upstream code used read-only (python -I -B, no bytecode written):
  * w8_hdirect/compile_hdirect.py  pinned table-keyed compiler (input: public point Q = [d]G computed below)
  * w8_hdirect/kf_build.py         delivered key-free control KF (build_kf())
  * w9_rules3/rule_s_v3.py (+ prereg v3)    registered rule S v3 (decide_batch) -- the rule itself, not re-implemented
  * w13_campaign_v4_1/protocol/kfg_v41.py   registered KF-G statistic (kfg_log_e)
Own code: QASM parser, EC arithmetic, heterogeneous branch density-matrix simulator, eta* projection, campaign decision
path (KAT gate, KF alarm, KF-G, canaries, order guard, strict replica, outcome table), pre-job rules P1-P4, device draws.
No delivered file ID is used anywhere; referee_sealed/ is never opened.  Circuits are named by KEY (d1..d10).
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
import sys

sys.dont_write_bytecode = True
import numpy as np  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
RESEARCH = os.path.dirname(os.path.dirname(HERE))
R6 = os.path.join(RESEARCH, "r6_m4_redesign")
W8 = os.path.join(R6, "w8_hdirect")
W9 = os.path.join(R6, "w9_rules3")
W13 = os.path.join(R6, "w13_campaign_v4_1")
PROTO = os.path.join(W13, "protocol")
CAMPAIGN = os.path.join(W13, "campaign_v4_1.json")
CAMPAIGN_SHA = "ef50bd3bdf0bb0cd68f60a208567c87181887bc99ba0879d20271517f4a56487"

PHYS = {2: 0, 3: 1, 4: 2, 16: 3, 23: 4}        # T5 physical -> local
EDGES = [(0, 1), (1, 2), (1, 3), (3, 4)]
NQ = 5
CTRL = 1
KEYS = list(range(1, 11))
KM = dict(T1=265e-6, T2=136e-6, e1=2.5e-4, e2=2.0e-3, ero=1.5e-2, t1q=32e-9, t2q=68e-9, tm=0.6e-6, tff=0.6e-6)


def sha256_file(p):
    with open(p, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def seed_of(tag):
    return int(hashlib.sha256(("hetero_check|" + tag).encode()).hexdigest()[:15], 16)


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
        json.dump(obj, fh, default=conv, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


def load_campaign():
    got = sha256_file(CAMPAIGN)
    if got != CAMPAIGN_SHA:
        raise RuntimeError("campaign_v4_1.json changed")
    with open(CAMPAIGN) as fh:
        c = json.load(fh)
    return c


# ============================================================================== EC arithmetic (own)
P_MOD, A_CO, B_CO = 7, 2, 6
G = (1, 3)


def ec_add(P, Q):
    if P is None:
        return Q
    if Q is None:
        return P
    (x1, y1), (x2, y2) = P, Q
    if x1 == x2 and (y1 + y2) % P_MOD == 0:
        return None
    if P == Q:
        lam = (3 * x1 * x1 + A_CO) * pow(2 * y1, -1, P_MOD) % P_MOD
    else:
        lam = (y2 - y1) * pow(x2 - x1, -1, P_MOD) % P_MOD
    x3 = (lam * lam - x1 - x2) % P_MOD
    return (x3, (lam * (x1 - x3) - y1) % P_MOD)


def ec_mul(k, P):
    R = None
    for _ in range(k):
        R = ec_add(R, P)
    return R


SPEC_TABLE = {1: (1, 3), 2: (2, 2), 3: (5, 1), 4: (3, 5), 5: (4, 1), 6: (4, 6), 7: (3, 2), 8: (5, 6), 9: (2, 5),
              10: (1, 4)}


# ============================================================================== circuits
_RX = dict(
    gate1=re.compile(r"^(x|sx)\s+\$(\d+)\s*;$"),
    rz=re.compile(r"^rz\(([-0-9.eE+]+)\)\s+\$(\d+)\s*;$"),
    cz=re.compile(r"^cz\s+\$(\d+)\s*,\s*\$(\d+)\s*;$"),
    meas=re.compile(r"^measure\s+\$(\d+)\s*->\s*(ca|cb)\[(\d)\]\s*;$"),
    ifo=re.compile(r"^if\s*\(\s*(ca|cb)\[(\d)\]\s*(==\s*true)?\s*\)\s*\{$"),
)


def parse_qasm(path):
    """Own minimal parser for the registered T5 QASM files (x, sx, rz, cz, measure, if-blocks of 1Q gates)."""
    ops, stack = [], None
    with open(path) as fh:
        for raw in fh:
            s = raw.strip()
            if not s or s.startswith("//") or s.startswith("OPENQASM") or s.startswith("include") or s.startswith("bit["):
                continue
            if s == "}":
                ops.append(("if", stack[0], stack[1]))
                stack = None
                continue
            m = _RX["ifo"].match(s)
            if m:
                stack = ((m.group(1), int(m.group(2))), [])
                continue
            tgt = stack[1] if stack is not None else ops
            m = _RX["gate1"].match(s)
            if m:
                tgt.append((m.group(1), PHYS[int(m.group(2))]))
                continue
            m = _RX["rz"].match(s)
            if m:
                tgt.append(("rz", PHYS[int(m.group(2))], float(m.group(1))))
                continue
            m = _RX["cz"].match(s)
            if m:
                tgt.append(("cz", PHYS[int(m.group(1))], PHYS[int(m.group(2))]))
                continue
            m = _RX["meas"].match(s)
            if m:
                tgt.append(("measure", PHYS[int(m.group(1))], (m.group(2), int(m.group(3)))))
                continue
            raise ValueError(f"unparsed line in {path}: {s}")
    return ops


_CIRC = {}


def circuits():
    """name -> ops.  d1..d10 compiled here (pinned compiler, Q = [d]G); KF = build_kf(); CAL*, pre-job from QASM."""
    if _CIRC:
        return _CIRC
    if W8 not in sys.path:
        sys.path.insert(0, W8)
    import compile_hdirect as CH  # noqa: E402
    import kf_build as KB  # noqa: E402
    for d in KEYS:
        Q = ec_mul(d, G)
        assert Q == SPEC_TABLE[d]
        _CIRC[f"d{d}"] = [tuple(o) if o[0] != "if" else ("if", tuple(o[1]), [tuple(g) for g in o[2]])
                          for o in CH.compile_public(7, 2, 6, (1, 3), Q)["ops"]]
    _CIRC["KF"] = [tuple(o) if o[0] != "if" else ("if", tuple(o[1]), [tuple(g) for g in o[2]])
                   for o in KB.build_kf()[0]]
    c = load_campaign()
    for nm, rel in c["calibration"]["circuits"].items():
        _CIRC[nm] = parse_qasm(os.path.join(R6, rel))
    for p in c["calibration_prejob"]["pubs"]:
        path = os.path.join(R6, p["circuit"])
        assert sha256_file(path) == p["sha256"], p["id"]
        _CIRC[p["id"]] = parse_qasm(path)
    return _CIRC


CAMP_CIRCS = [f"d{d}" for d in KEYS] + ["KF", "CALA", "CALB", "CALC", "CALD"]
PRE_CIRCS = ["KF0", "CALZ", "CALT", "CALZXT"]


# ============================================================================== heterogeneous branch DM (own)
_PX = np.array([[0, 1], [1, 0]], complex)
_PY = np.array([[0, -1j], [1j, 0]], complex)
_PZ = np.array([[1, 0], [0, -1]], complex)
_PI = np.eye(2, dtype=complex)


def u1(op):
    k = op[0]
    if k == "x":
        return _PX
    if k == "sx":
        return 0.5 * np.array([[1 + 1j, 1 - 1j], [1 - 1j, 1 + 1j]])
    if k == "rz":
        t = op[2]
        return np.array([[np.exp(-0.5j * t), 0], [0, np.exp(0.5j * t)]])
    raise ValueError(op)


def sup1(U):
    """4x4 superoperator on vec(rho) = rho[r, c] -> index 2 r + c."""
    return np.kron(U, U.conj())


ID4 = np.eye(4, dtype=complex)


def dep1(p):
    return (1 - p) * ID4 + (p / 3) * sum(sup1(P) for P in (_PX, _PY, _PZ))


def relax(t, T1, T2):
    if t <= 0:
        return ID4
    g = 1.0 - math.exp(-t / T1)
    c = math.exp(-t / T2)
    S = np.zeros((4, 4), complex)
    S[0, 0] = 1.0          # rho00 <- rho00 + g rho11
    S[0, 3] = g
    S[3, 3] = 1.0 - g
    S[1, 1] = c
    S[2, 2] = c
    return S


def _pair_kron(A, B):
    """1Q superops of a and b -> 16x16 pair superop with index order (ra, rb, ca, cb)."""
    A4 = A.reshape(2, 2, 2, 2)
    B4 = B.reshape(2, 2, 2, 2)
    return np.einsum("ikmo,jlnp->ijklmnop", A4, B4).reshape(16, 16)


def _pair_unitary(U):
    """4x4 unitary on (a, b), a = MSB -> 16x16 superop, index order (ra, rb, ca, cb)."""
    return np.kron(U, U.conj())


_CZ_S = _pair_unitary(np.diag([1, 1, 1, -1]).astype(complex))
_DEP2_SUM = sum(_pair_unitary(np.kron(P, Q)) for P in (_PI, _PX, _PY, _PZ) for Q in (_PI, _PX, _PY, _PZ))


def dep2(p):
    I16 = np.eye(16, dtype=complex)
    return (1 - p) * I16 + (p / 15) * (_DEP2_SUM - I16)


class Dev:
    """Per-qubit / per-edge noise.  T1, T2 seconds; e1 avg 1Q infidelity; e01 = P(rec 1|0), e10 = P(rec 0|1);
    e2 per edge (avg CZ infidelity)."""

    def __init__(self, T1, T2, e1, e01, e10, e2, t1q=KM["t1q"], t2q=KM["t2q"], tm=KM["tm"], tff=KM["tff"]):
        self.T1 = [float(x) for x in T1]
        self.T2 = [float(x) for x in T2]
        self.e1 = [float(x) for x in e1]
        self.e01 = [float(x) for x in e01]
        self.e10 = [float(x) for x in e10]
        self.e2 = {tuple(sorted(k)): float(v) for k, v in dict(e2).items()}
        self.t1q, self.t2q, self.tm, self.tff = t1q, t2q, tm, tff

    @staticmethod
    def uniform(e1, e2, ero, T1, T2, **kw):
        return Dev([T1] * 5, [T2] * 5, [e1] * 5, [ero] * 5, [ero] * 5, {e: e2 for e in EDGES}, **kw)

    def to_dict(self):
        return dict(T1_us=[x * 1e6 for x in self.T1], T2_us=[x * 1e6 for x in self.T2], e1=self.e1, e01=self.e01,
                    e10=self.e10, e2={f"{a}{b}": v for (a, b), v in self.e2.items()})


def uniform_setting(name):
    f = {"K-median": 1.0, "K-median-x1.5": 1.5, "K-median-x2": 2.0}[name]
    return Dev.uniform(KM["e1"] * f, KM["e2"] * f, min(0.5, KM["ero"] * f), KM["T1"] / f, KM["T2"] / f)


class Sim:
    """Exact branch density matrix (one 32x32 DM per classical record), SPEC section 6 additive model with
    per-qubit / per-edge parameters: depolarizing after sx/x/cz, T1/T2 during gates and idles (ASAP per qubit),
    rz virtual, record flipped with asymmetric probabilities while the state collapses to the true outcome,
    conditionals act on the record, feed-forward latency t_ff on a freshly measured bit."""

    def __init__(self, dev: Dev):
        self.d = dev
        self.R = np.zeros((1, 32, 32), complex)
        self.R[0, 0, 0] = 1.0
        self.rec = np.zeros(1, np.int64)
        self.pend = [ID4.copy() for _ in range(NQ)]
        self.pend_id = [True] * NQ
        self.t = [0.0] * NQ
        self.bt = {}
        self.D1 = [dep1(1.5 * e) for e in dev.e1]
        self.RL1 = [relax(dev.t1q, dev.T1[q], dev.T2[q]) for q in range(NQ)]
        self.G1 = {}
        self.CZN = {}
        for (a, b), e in dev.e2.items():
            RL = _pair_kron(relax(dev.t2q, dev.T1[a], dev.T2[a]), relax(dev.t2q, dev.T1[b], dev.T2[b]))
            self.CZN[(a, b)] = RL @ dep2(1.25 * e) @ _CZ_S

    # --------------------------------------------------------------- tensor helpers
    def _app1(self, R, S, q):
        B = R.shape[0]
        H, L = 1 << (4 - q), 1 << q
        T = R.reshape(B, H, 2, L, H, 2, L)
        T = np.einsum("pqrs,bhrlgsk->bhplgqk", S.reshape(2, 2, 2, 2), T, optimize=False)
        return T.reshape(B, 32, 32)

    def _app2(self, S, a, b):
        B = self.R.shape[0]
        T = self.R.reshape((B,) + (2,) * 10)
        ax = [1 + (4 - a), 1 + (4 - b), 6 + (4 - a), 6 + (4 - b)]
        out = np.tensordot(T, S.reshape((2,) * 8), axes=(ax, [4, 5, 6, 7]))
        out = np.moveaxis(out, [7, 8, 9, 10], ax)
        self.R = np.ascontiguousarray(out).reshape(B, 32, 32)

    def _gate_sup(self, op):
        k = (op[0], op[1], op[2] if op[0] == "rz" else None)
        S = self.G1.get(k)
        if S is None:
            S = sup1(u1(op))
            if op[0] != "rz":
                q = op[1]
                S = self.RL1[q] @ self.D1[q] @ S
            self.G1[k] = S
        return S

    def _addpend(self, q, S):
        self.pend[q] = S @ self.pend[q]
        self.pend_id[q] = False

    def idle(self, q, t):
        dt = t - self.t[q]
        if dt > 1e-15:
            self._addpend(q, relax(dt, self.d.T1[q], self.d.T2[q]))
            self.t[q] = t

    def flush(self, q):
        if not self.pend_id[q]:
            self.R = self._app1(self.R, self.pend[q], q)
        self.pend[q] = ID4.copy()
        self.pend_id[q] = True

    # --------------------------------------------------------------- ops
    def op1(self, op):
        q = op[1]
        self._addpend(q, self._gate_sup(op))
        if op[0] != "rz":
            self.t[q] += self.d.t1q

    def cz(self, a, b):
        t0 = max(self.t[a], self.t[b])
        self.idle(a, t0)
        self.idle(b, t0)
        key = (min(a, b), max(a, b))
        S = self.CZN[key] @ _pair_kron(self.pend[key[0]], self.pend[key[1]])
        self._app2(S, key[0], key[1])
        for q in key:
            self.pend[q] = ID4.copy()
            self.pend_id[q] = True
            self.t[q] = t0 + self.d.t2q

    def measure(self, q, bit):
        self.flush(q)
        B = self.R.shape[0]
        H, L = 1 << (4 - q), 1 << q
        T = self.R.reshape(B, H, 2, L, H, 2, L)
        R0 = np.zeros_like(T)
        R1 = np.zeros_like(T)
        R0[:, :, 0, :, :, 0, :] = T[:, :, 0, :, :, 0, :]
        R1[:, :, 1, :, :, 1, :] = T[:, :, 1, :, :, 1, :]
        e01, e10 = self.d.e01[q], self.d.e10[q]
        rec0 = (1 - e01) * R0 + e10 * R1      # record 0: true 0 kept, or true 1 misread
        rec1 = e01 * R0 + (1 - e10) * R1
        self.R = np.concatenate([rec0.reshape(B, 32, 32), rec1.reshape(B, 32, 32)], 0)
        self.rec = np.concatenate([self.rec, self.rec | (1 << bit)])
        self.t[q] += self.d.tm
        self.bt[bit] = self.t[q]

    def cond(self, bit, body):
        qs = {o[1] for o in body}
        assert len(qs) == 1
        q = qs.pop()
        self.flush(q)
        fresh = abs(self.bt[bit] - self.t[q]) < 1e-15
        t0 = max(self.t[q], self.bt[bit] + self.d.tff) if fresh else self.t[q]
        self.idle(q, t0)
        self.flush(q)
        Sb = ID4.copy()
        dur = 0.0
        for o in body:
            Sb = self._gate_sup(o) @ Sb
            if o[0] != "rz":
                dur += self.d.t1q
        m = ((self.rec >> bit) & 1) == 1
        if m.any():
            self.R[m] = self._app1(self.R[m], Sb, q)
        if (~m).any() and dur > 0:
            self.R[~m] = self._app1(self.R[~m], relax(dur, self.d.T1[q], self.d.T2[q]), q)
        self.t[q] = t0 + dur

    def run(self, ops):
        for o in ops:
            k = o[0]
            if k == "cz":
                self.cz(o[1], o[2])
            elif k in ("rz", "sx", "x"):
                self.op1(o)
            elif k == "measure":
                self.measure(o[1], o[2][1] + (4 if o[2][0] == "cb" else 0))
            elif k == "if":
                self.cond(o[1][1] + (4 if o[1][0] == "cb" else 0), o[2])
            else:
                raise ValueError(o)
        for q in range(NQ):
            self.flush(q)
        return self

    def p256(self):
        tr = np.real(np.einsum("bii->b", self.R))
        P = np.zeros(256)
        np.add.at(P, self.rec, tr)
        return P


REC2CELL = np.array([16 * (r & 15) + (r >> 4) for r in range(256)])


def cell_law(p_rec):
    """record-indexed probabilities -> cell-indexed (x = 16 u + v) law, clipped and normalised."""
    P = np.zeros(256)
    P[REC2CELL] = p_rec
    P = np.clip(P, 0, None)
    return P / P.sum()


def law(ops, dev):
    return cell_law(Sim(dev).run(ops).p256())


def device_laws(dev, names):
    C = circuits()
    return {nm: law(C[nm], dev) for nm in names}


# ============================================================================== ideal laws and eta* (own)
def fejer(M, x):
    x = np.asarray(x, float)
    s = np.sin(np.pi * x)
    with np.errstate(divide="ignore", invalid="ignore"):
        v = (np.sin(np.pi * M * x) / (M * s)) ** 2
    return np.where(np.abs(s) < 1e-12, 1.0, v)


def ideal(d, M=16, r=11):
    u = np.arange(M)[:, None]
    v = np.arange(M)[None, :]
    P = np.zeros((M, M))
    for k in range(r):
        P += fejer(M, k / r - u / M) * fejer(M, k * d / r - v / M)
    P /= r
    return P.ravel()


IDEAL = {d: ideal(d) for d in KEYS}


def eta_star(Q, d):
    """argmax_eta in [0,1] of E_Q log(eta P_d + (1 - eta) B), B = product of Q's marginals (own bisection)."""
    Q = np.asarray(Q, float).reshape(16, 16)
    Q = Q / Q.sum()
    B = np.outer(Q.sum(1), Q.sum(0)).ravel()
    q = Q.ravel()
    P = IDEAL[d]
    m = q > 0

    def g(eta):
        return float(np.sum(q[m] * (P[m] - B[m]) / (eta * P[m] + (1 - eta) * B[m])))
    if g(0.0) <= 0:
        return 0.0
    if g(1.0 - 1e-12) >= 0:
        return 1.0
    lo, hi = 0.0, 1.0 - 1e-12
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        if g(mid) > 0:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def kf_mi(P):
    Q = np.asarray(P, float).reshape(16, 16)
    a, b = Q.sum(1), Q.sum(0)
    B = np.outer(a, b)
    m = Q > 0
    return float(np.sum(Q[m] * np.log(Q[m] / B[m])))


# ============================================================================== campaign decision path (own)
_RS = {}


def rule():
    if not _RS:
        import importlib.util
        spec = importlib.util.spec_from_file_location("rule_s_v3", os.path.join(W9, "rule_s_v3.py"))
        S = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(S)
        c = load_campaign()
        assert sha256_file(os.path.join(W9, "rule_s_v3.py")) == c["rule"]["module_sha256"]
        _RS["rs"] = S.RuleS(os.path.join(W9, "prereg_rule_s_v3.json"), design="H-direct/T5/(4,4)",
                            expected_sha256=c["rule"]["prereg_sha256"])
        spec2 = importlib.util.spec_from_file_location("kfg_v41", os.path.join(PROTO, "kfg_v41.py"))
        K = importlib.util.module_from_spec(spec2)
        spec2.loader.exec_module(K)
        assert sha256_file(os.path.join(PROTO, "kfg_v41.py")) == c["kf_g"]["module_sha256"]
        _RS["kfg"] = K
        _RS["c"] = c
    return _RS["rs"], _RS["kfg"], _RS["c"]


def pattern_cell(bits):
    b = [int(ch) for ch in bits]
    return 16 * sum(b[i] << i for i in range(4)) + sum(b[4 + i] << i for i in range(4))


def draw_rows(P, n, T, rng):
    cdf = np.cumsum(P)
    cdf /= cdf[-1]
    x = np.searchsorted(cdf, rng.random((T, n)), side="right")
    return np.minimum(x, 255).astype(np.int64)


def counts(rows, nc=256):
    T = rows.shape[0]
    off = (np.arange(T)[:, None] * nc + rows).ravel()
    return np.bincount(off, minlength=T * nc).reshape(T, nc)


def order_guard(rows, z=8.0, frac=0.01):
    T, N = rows.shape
    flag = np.zeros(T, bool)
    for arr, nc in ((rows, 256), (rows >> 4, 16), (rows & 15, 16)):
        A = (arr[:, 1:] == arr[:, :-1]).sum(1)
        c = counts(arr, nc).astype(float)
        E = (c * (c - 1)).sum(1) / N
        flag |= A > E + z * np.sqrt(E + 1.0) + frac * N
    return flag


def analyse(rows, role, pc=None):
    rs, kfg, c = rule()
    T, N = rows.shape
    og = order_guard(rows, float(c["order_guard"]["z"]), float(c["order_guard"]["frac"]))
    full = counts(rows)
    if role == "cal":
        return dict(og=og, canary_ok=np.argmax(full, 1) == pc)
    m0 = (np.arange(N) % 8) < 2
    d0 = counts(rows[:, m0])
    r = rs.decide_batch(full, d0, full - d0, return_pairs=False)
    cert_s = np.asarray(r["certified"], bool)
    out = dict(og=og, cert_s=cert_s, cert_key=np.where(cert_s & ~og, r["d_hat"], 0).astype(int),
               indep=np.asarray(r["indep_reject"], bool))
    if role == "kf":
        out["kfg"] = kfg.kfg_log_e(d0, full - d0)
    return out


def kat_verdict(cert_key, k):
    kinv = pow(k, -1, 11)
    v = np.full(cert_key.shape, "NOT", dtype=object)
    v[cert_key == k] = "PASS"
    v[(cert_key != 0) & (cert_key != k) & (cert_key == kinv)] = "SWAP"
    v[(cert_key != 0) & (cert_key != k) & (cert_key != kinv)] = "PIPE"
    return v


def job_pubs(c, name):
    """Registered PUB list of a job with roles and shots; KAT PUBs mapped to keys by the registered KAT key set ORDER
    is NOT assumed: we only need 'one KAT for k = 2 and one for k = 3' (kat_key_set), so the i-th kat PUB gets the
    i-th key of kat_key_set (roles and shot counts are what matter for the decision path)."""
    J = {j["name"]: j for j in c["jobs"]}[name]
    out, ki = [], 0
    ks = list(c["kat_key_set"])
    ti = 0
    for p in J["pubs"]:
        role, n = p["role"], int(p["shots"])
        if role == "kat":
            out.append(("kat", f"d{ks[ki]}", n, ks[ki]))
            ki += 1
        elif role == "target":
            out.append(("target", f"d{KEYS[ti]}", n, KEYS[ti]))
            ti += 1
        elif role == "kf":
            out.append(("kf", "KF", n, None))
        else:
            out.append(("cal", p["id"], n, None))
    return out


def run_campaigns(lawsA, lawsB, T, rng, chunk=20):
    """T campaigns A -> gate -> (counterfactual) B.  Returns per-trial arrays (key-indexed only)."""
    outs = [_run_campaigns(lawsA, lawsB, min(chunk, T - i), rng) for i in range(0, T, chunk)]
    res = {}
    for k in outs[0]:
        res[k] = np.concatenate([o[k] for o in outs])
    return res


def _run_campaigns(lawsA, lawsB, T, rng):
    rs, kfg, c = rule()
    thr = kfg.threshold(float(c["kf_g"]["alpha_KF"]))
    pats = c["calibration"]["patterns"]
    # ---------------- Job A
    canary_ok = np.ones(T, bool)
    any_og = np.zeros(T, bool)
    kf_alarm = np.zeros(T, bool)
    kfgA = np.zeros(T, bool)
    swap = np.zeros(T, bool)
    pipe = np.zeros(T, bool)
    allpass = np.ones(T, bool)
    kfA_logE = np.full(T, np.nan)
    for role, nm, n, k in job_pubs(c, "A"):
        rows = draw_rows(lawsA[nm], n, T, rng)
        r = analyse(rows, role, pattern_cell(pats[nm]) if role == "cal" else None)
        any_og |= r["og"]
        if role == "cal":
            canary_ok &= r["canary_ok"]
        elif role == "kf":
            kf_alarm |= r["cert_s"] | r["indep"] | r["og"]
            kfgA |= r["kfg"] >= thr
            kfA_logE = r["kfg"]
        elif role == "kat":
            v = kat_verdict(r["cert_key"], k)
            swap |= v == "SWAP"
            pipe |= v == "PIPE"
            allpass &= v == "PASS"
    stop_alarm = ~canary_ok | swap | pipe | kf_alarm | any_og | kfgA
    run_b = ~stop_alarm & allpass
    # ---------------- Job B (drawn for every trial: counterfactual; reported outcomes only use run_b)
    canB = np.ones(T, bool)
    rep_wrong = np.zeros(T, bool)
    rep_nc = np.zeros(T, bool)
    kfB = np.zeros(T, bool)
    kfgB = np.zeros(T, bool)
    ogB = np.zeros(T, bool)
    n_ok = np.zeros(T, int)
    n_false = np.zeros(T, int)
    for role, nm, n, k in job_pubs(c, "B"):
        rows = draw_rows(lawsB[nm], n, T, rng)
        r = analyse(rows, role, pattern_cell(pats[nm]) if role == "cal" else None)
        if role != "target":
            ogB |= r["og"]
        if role == "cal":
            canB &= r["canary_ok"]
        elif role == "kf":
            kfB |= r["cert_s"] | r["indep"] | r["og"]
            kfgB |= r["kfg"] >= thr
        elif role == "kat":
            v = kat_verdict(r["cert_key"], k)
            rep_wrong |= (v == "SWAP") | (v == "PIPE")
            rep_nc |= v == "NOT"
        elif role == "target":
            n_ok += r["cert_key"] == k
            n_false += (r["cert_key"] != 0) & (r["cert_key"] != k)
    invalid = ~canB | rep_wrong | rep_nc | kfB | kfgB | ogB
    valid_rep = run_b & ~invalid
    success = valid_rep & (n_false == 0) & (n_ok == 10)
    return dict(run_b=run_b, canaryA=~canary_ok, swapA=swap, pipeA=pipe, kfA=kf_alarm, ogA=any_og, kfgA=kfgA,
                kat_nc_only=~stop_alarm & ~allpass, kfA_logE=kfA_logE,
                validB=~invalid, canB=~canB, rep_wrong=rep_wrong, rep_nc=rep_nc, kfB=kfB, kfgB=kfgB, ogB=ogB,
                n_ok=n_ok, n_false_raw=n_false, valid_rep=valid_rep, success=success,
                reported_false=valid_rep & (n_false > 0),
                n_ok_reported=np.where(valid_rep, n_ok, 0))


# ============================================================================== pre-job (own statistics)
def _bits():
    x = np.arange(256)
    u, v = x >> 4, x & 15
    return np.stack([(u >> i) & 1 for i in range(4)] + [(v >> i) & 1 for i in range(4)], 1)


BITS = _bits()


def h_iso(pattern, positions):
    e = BITS ^ np.array([int(ch) for ch in pattern])
    return sum(((e[:, i] == 1) & (e[:, i - 1] == 0) & (e[:, i + 1] == 0)).astype(int) for i in positions)


H_LEAK = (np.isin(np.arange(256) >> 4, (8, 12, 14, 15)) & ((np.arange(256) & 15) == 15)).astype(int)
H_Q0 = h_iso("00000000", range(1, 7))
H_Q1 = h_iso("10101010", (1, 3, 5))


def prejob_sample(laws, M, rng):
    """M independent pre-job verdicts (P1-P4; P0 integrity and P5 budget assumed to pass).  Returns dict of bool
    arrays: dns, p1, p2, p3, p4 and the counts."""
    c = load_campaign()
    blk = c["calibration_prejob"]
    exp = {p["id"]: int(p["expected_cell"]) for p in blk["pubs"]}
    n = {p["id"]: int(p["shots"]) for p in blk["pubs"]}
    cnt = {}
    for nm in PRE_CIRCS:
        P = np.asarray(laws[nm], float)
        cnt[nm] = rng.multinomial(n[nm], P / P.sum(), size=M)
    p1 = np.zeros(M, bool)
    for nm in PRE_CIRCS:
        p1 |= np.argmax(cnt[nm], 1) != exp[nm]
    th = {k: int(v["count_threshold"]) for k, v in blk["rules"].items()}
    s2 = cnt["KF0"] @ H_LEAK
    s3 = cnt["CALZ"] @ H_Q0
    s4 = cnt["CALT"] @ H_Q1
    p2, p3, p4 = s2 > th["S_leak"], s3 > th["S_q0"], s4 > th["S_q1"]
    return dict(dns=p1 | p2 | p3 | p4, p1=p1, p2=p2, p3=p3, p4=p4, kf0_cell0=cnt["KF0"][:, 0] / n["KF0"],
                mean_s2=float(laws["KF0"] @ H_LEAK * n["KF0"]), mean_s3=float(laws["CALZ"] @ H_Q0 * n["CALZ"]),
                mean_s4=float(laws["CALT"] @ H_Q1 * n["CALT"]))


# ============================================================================== device draws (own implementation
# of the scenario definitions in r9_robustness/hetero/RESULTS.md section 1.4)
SC = {
    "H2": dict(sig=dict(T1=0.4, T2=0.4, e1=0.4, e2=0.4, ro=0.4)),
    "H3": dict(sig=dict(T1=0.6, T2=0.6, e1=0.6, e2=0.6, ro=0.6)),
    "H5": dict(sig=dict(T1=0.4, T2=0.4, e1=0.4, e2=0.4, ro=0.4), asym=(1, 4), pbq=0.05, pbe=0.05),
    "H6": dict(sig=dict(T1=0.4, T2=0.4, e1=0.4, e2=0.4, ro=0.4), asym=(1, 4), pbq=0.15, pbe=0.15),
    "H8": dict(sig=dict(T1=0.3, T2=0.4, e1=0.5, e2=0.5, ro=0.6), asym=(1, 4), pbq=0.05, pbe=0.05, day=0.2),
    "H9": dict(sig=dict(T1=0.3, T2=0.4, e1=0.5, e2=0.5, ro=0.6), asym=(1, 4), pbq=0.05, pbe=0.05, day=0.2,
               select=dict(K=10, drift=0.3, pswitch=0.05, shared_day=False)),
    "H9s": dict(sig=dict(T1=0.3, T2=0.4, e1=0.5, e2=0.5, ro=0.6), asym=(1, 4), pbq=0.05, pbe=0.05, day=0.2,
                select=dict(K=10, drift=0.3, pswitch=0.05, shared_day=True)),
    "H10": dict(sig=dict(T1=0.3, T2=0.4, e1=0.5, e2=0.5, ro=0.6), asym=(1, 4), pbq=0.05, pbe=0.05, day=0.2,
                driftAB=dict(sigma=0.15, pswitch=0.05)),
    "H12": dict(sig=dict(T1=0.6, T2=0.6, e1=0.6, e2=0.6, ro=0.6), asym=(1, 4), pbq=0.15, pbe=0.15, day=0.3),
}


def draw_raw(sc, rng, day=None):
    s = sc["sig"]
    p = dict(T1=KM["T1"] * np.exp(s["T1"] * rng.standard_normal(5)),
             T2=KM["T2"] * np.exp(s["T2"] * rng.standard_normal(5)),
             e1=KM["e1"] * np.exp(s["e1"] * rng.standard_normal(5)),
             ero=KM["ero"] * np.exp(s["ro"] * rng.standard_normal(5)),
             e2=KM["e2"] * np.exp(s["e2"] * rng.standard_normal(4)))
    a = sc.get("asym")
    p["r"] = np.exp(rng.uniform(math.log(a[0]), math.log(a[1]), 5)) if a else np.ones(5)
    p["tls"] = np.zeros(5, bool)
    p["badro"] = np.zeros(5, bool)
    p["badcz"] = np.zeros(4, bool)
    for q in range(5):
        if rng.random() < sc.get("pbq", 0.0):
            if rng.random() < 0.5:
                p["T1"][q] = rng.uniform(20, 80) * 1e-6
                p["tls"][q] = True
            else:
                p["ero"][q] *= rng.uniform(4, 10)
                p["badro"][q] = True
    for i in range(4):
        if rng.random() < sc.get("pbe", 0.0):
            p["e2"][i] *= rng.uniform(4, 10)
            p["badcz"][i] = True
    if day is None:
        day = math.exp(sc["day"] * rng.standard_normal()) if sc.get("day") else 1.0
    p["day"] = day
    return p


def realise(p):
    """raw draw -> Dev with day factor applied and caps (T2 <= 2 T1, e01, e10 <= 0.45, e2 <= 0.3, e1 <= 0.05)."""
    f = p["day"]
    T1 = p["T1"] / f
    T2 = np.minimum(p["T2"] / f, 2 * T1)
    e1 = np.minimum(p["e1"] * f, 0.05)
    ero = np.minimum(p["ero"] * f, 0.45)
    r = p["r"]
    e01 = np.minimum(2 * ero / (1 + r), 0.45)
    e10 = np.minimum(2 * ero * r / (1 + r), 0.45)
    e2 = np.minimum(p["e2"] * f, 0.3)
    return Dev(T1, T2, e1, e01, e10, {e: e2[i] for i, e in enumerate(EDGES)})


def drift(p, sigma, pswitch, sc, rng):
    q = {k: (v.copy() if isinstance(v, np.ndarray) else v) for k, v in p.items()}
    for k in ("T1", "T2", "e1", "ero", "e2"):
        q[k] = q[k] * np.exp(sigma * rng.standard_normal(len(q[k])))
    for i in range(5):
        if rng.random() < pswitch:
            if q["tls"][i]:
                q["T1"][i] = KM["T1"] * math.exp(sc["sig"]["T1"] * rng.standard_normal())
                q["tls"][i] = False
            else:
                q["T1"][i] = rng.uniform(20, 80) * 1e-6
                q["tls"][i] = True
    for i in range(4):
        if rng.random() < pswitch:
            if q["badcz"][i]:
                q["e2"][i] /= rng.uniform(4, 10)
                q["badcz"][i] = False
            else:
                q["e2"][i] *= rng.uniform(4, 10)
                q["badcz"][i] = True
    return q


_W = {}


def score_weights():
    """key-averaged CZ count per edge, 1Q gate count per qubit, duration (own ASAP schedule at K-median)."""
    if _W:
        return _W
    C = circuits()
    ncz = np.zeros(4)
    n1 = np.zeros(5)
    dur = 0.0
    for d in KEYS:
        t = [0.0] * 5
        bt = {}
        for o in C[f"d{d}"]:
            if o[0] == "cz":
                ncz[EDGES.index(tuple(sorted(o[1:])))] += 1
                t0 = max(t[o[1]], t[o[2]]) + KM["t2q"]
                t[o[1]] = t[o[2]] = t0
            elif o[0] in ("sx", "x"):
                n1[o[1]] += 1
                t[o[1]] += KM["t1q"]
            elif o[0] == "measure":
                t[o[1]] += KM["tm"]
                bt[o[2]] = t[o[1]]
            elif o[0] == "if":
                q = o[2][0][1]
                if abs(bt[o[1]] - t[q]) < 1e-15:
                    t[q] = bt[o[1]] + KM["tff"]
                ng = sum(1 for g in o[2] if g[0] != "rz")
                n1[q] += 0.5 * ng
                t[q] += ng * KM["t1q"]
        dur += max(t)
    _W.update(ncz=ncz / 10, n1=n1 / 10, dur=dur / 10)
    return _W


def score(dev: Dev):
    w = score_weights()
    s = float(w["ncz"] @ np.array([dev.e2[e] for e in EDGES])) + float(w["n1"] @ np.array(dev.e1))
    s += float(np.sum(w["dur"] / np.array(dev.T2) + 0.5 * w["dur"] / np.array(dev.T1)))
    s += 8 * 0.5 * (dev.e01[CTRL] + dev.e10[CTRL])
    return s


def draw_device(name, rng):
    sc = SC[name]
    sel = sc.get("select")
    info = {}
    if sel:
        day = math.exp(sc["day"] * rng.standard_normal()) if sel["shared_day"] else None
        cands = [draw_raw(sc, rng, day=day) for _ in range(sel["K"])]
        sc_ = [score(realise(cp)) for cp in cands]
        i = int(np.argmin(sc_))
        pA = drift(cands[i], sel["drift"], sel["pswitch"], sc, rng)
        info.update(sel_score=sc_[i], med_score=float(np.median(sc_)))
    else:
        pA = draw_raw(sc, rng)
    dr = sc.get("driftAB")
    pB = drift(pA, dr["sigma"], dr["pswitch"], sc, rng) if dr else None
    bad = bool(pA["tls"].any() or pA["badro"].any() or pA["badcz"].any())
    info.update(day=pA["day"], bad=bad, n_bad=int(pA["tls"].sum() + pA["badro"].sum() + pA["badcz"].sum()),
                tls=pA["tls"].tolist(), badro=pA["badro"].tolist(), badcz=pA["badcz"].tolist())
    return realise(pA), (realise(pB) if pB is not None else None), info


# ============================================================================== stats helpers
def wilson(k, n, z=1.959963984540054):
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, c - h), min(1.0, c + h))


def ub95_zero(n):
    return 1 - 0.05 ** (1.0 / n) if n else float("nan")


def auc(score_good, score_bad):
    """P(score of a random good day > score of a random bad day), ties count 1/2."""
    g = np.asarray(score_good, float)
    b = np.asarray(score_bad, float)
    if len(g) == 0 or len(b) == 0:
        return float("nan")
    allv = np.concatenate([g, b])
    order = np.argsort(allv, kind="mergesort")
    ranks = np.empty(len(allv))
    sv = allv[order]
    i = 0
    while i < len(sv):
        j = i
        while j + 1 < len(sv) and sv[j + 1] == sv[i]:
            j += 1
        ranks[order[i:j + 1]] = 0.5 * (i + j) + 1
        i = j + 1
    rg = ranks[:len(g)].sum()
    return float((rg - len(g) * (len(g) + 1) / 2) / (len(g) * len(b)))
