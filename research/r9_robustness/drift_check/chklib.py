"""chklib.py -- r9_robustness / drift_check: INDEPENDENT checker library for the drift / non-stationarity track.

Simulation only.  Nothing is submitted to IBM; no credentials; no git.  No bytecode is written.

Independence from the producer (r9_robustness/drift):
  * my own branch density-matrix simulator (`law`): state array (B, 2^5, 2^5) with channels applied EAGERLY as
    closed-form slice updates (relaxation, depolarizing as "contract to identity", CZ as a sign, rz as phases,
    sx/x as 2x2 row/column mixing).  The producer subclasses R1 dmsim.BranchDM (superoperator tensordot with lazy
    per-qubit composition).  I use dmsim only as an EXTERNAL REFERENCE in c0_selftest.py.
  * my own EC arithmetic for Q = [d]G (the pinned compiler only receives coordinates).
  * my own samplers, campaign simulator, exact order-guard / Markov / KF-G quantities.
Shared, pinned upstream files (sha256 checked, read-only):
  rule_s_v3.py + prereg v3 (decision rule), analyst.py (order_guard / analyze_table, used in a witness cross-check),
  kfg_v41.py (KF-G), compile_hdirect.py (per-key circuits, keyed by key), kf_build.py (KF), w8lib.py (QASM loader of
  the CAL circuits only), campaign_v4_1.json (registration).
Never opened: any referee_sealed/ directory, delivered circuit files.  No file-ID -> key map is written anywhere.
ALL noise parameters are ASSUMPTIONS (SPEC section 6 K-median and the producer's scenario values, re-stated here).
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import math
import os
import sys

sys.dont_write_bytecode = True
import numpy as np  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
RESEARCH = "/Users/topamini/code/양자연구/research"
R6 = os.path.join(RESEARCH, "r6_m4_redesign")
W8 = os.path.join(R6, "w8_hdirect")
W9 = os.path.join(R6, "w9_rules3")
W13 = os.path.join(R6, "w13_campaign_v4_1")
PINS = {
    os.path.join(W9, "rule_s_v3.py"): "b1f699dd1fc60b7bbaa7f4c7d4dc9dab6710a6f695962893c754b7a385672fc9",
    os.path.join(W9, "prereg_rule_s_v3.json"): "f579e5e86a787014c5846b6491b0872a82f5faac54503eede167866f5a7d297d",
    os.path.join(R6, "w10_tools", "analyst", "analyst.py"):
        "08e870bb4ed45db521185d19e4e69b1c9ffecfaf544ad7d4c1ef2f69bb74f191",
    os.path.join(W13, "protocol", "kfg_v41.py"): "e4ecfae1323be93f14a5a6fd6ff7c09e3f59ed3bb15d6ede5c091351c2dd14f4",
    os.path.join(W13, "campaign_v4_1.json"): "ef50bd3bdf0bb0cd68f60a208567c87181887bc99ba0879d20271517f4a56487",
    os.path.join(W8, "compile_hdirect.py"): "cd6daf6692be397b71c4104124d8cca394c96e843267c25d2b7f8283d55cb3f2",
    os.path.join(W8, "kf_build.py"): "096eb0d75ecf2c293a2715c32675b57253318fd58e23c31965745b01bc121aaf",
    os.path.join(W8, "w8lib.py"): "7477eabecb19e8948592c23764bf2c3d9a7a4201a037179137dfd60af7f0b761",
}
CAL_QASM = {"CALA": os.path.join(R6, "w7_campaign", "circuits", "CALA.qasm"),
            "CALB": os.path.join(R6, "w7_campaign", "circuits", "CALB.qasm"),
            "CALC": os.path.join(R6, "w11_campaign_v4", "circuits", "CALC.qasm"),
            "CALD": os.path.join(R6, "w11_campaign_v4", "circuits", "CALD.qasm")}
KEYS = list(range(1, 11))
N_T = 8192
US = 1e-6


def sha256_file(p):
    with open(p, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def check_pins():
    bad = [p for p, s in PINS.items() if sha256_file(p) != s]
    if bad:
        raise RuntimeError(f"pinned upstream file changed: {bad}")
    return {os.path.relpath(p, RESEARCH): s for p, s in PINS.items()}


PIN_REPORT = check_pins()


def _load(name, path):
    raw = open(path, "rb").read()
    if hashlib.sha256(raw).hexdigest() != PINS[path]:
        raise RuntimeError(path)
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    exec(compile(raw, path, "exec"), mod.__dict__)
    return mod


RSM = _load("chk_rule_s_v3", os.path.join(W9, "rule_s_v3.py"))
AN = _load("chk_analyst", os.path.join(R6, "w10_tools", "analyst", "analyst.py"))
KG = _load("chk_kfg", os.path.join(W13, "protocol", "kfg_v41.py"))
_RS = None


def rule():
    global _RS
    if _RS is None:
        _RS = RSM.RuleS(os.path.join(W9, "prereg_rule_s_v3.json"), design="H-direct/T5/(4,4)",
                        expected_sha256=PINS[os.path.join(W9, "prereg_rule_s_v3.json")])
        assert _RS.pinned
    return _RS


def campaign():
    return json.load(open(os.path.join(W13, "campaign_v4_1.json")))


# ================================================================== io
def _jd(o):
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.floating):
        v = float(o)
        return v
    if isinstance(o, np.bool_):
        return bool(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, (set, tuple)):
        return list(o)
    raise TypeError(type(o).__name__)


def _finite(o):
    if isinstance(o, float):
        if math.isinf(o):
            return "inf" if o > 0 else "-inf"
        if math.isnan(o):
            return "nan"
        return o
    if isinstance(o, dict):
        return {str(k): _finite(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_finite(v) for v in o]
    return o


def dumpj(obj, path):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    s = json.dumps(obj, default=_jd)
    obj2 = _finite(json.loads(s))
    with open(path, "w") as fh:
        json.dump(obj2, fh, indent=1, ensure_ascii=False, allow_nan=False)


def seed_of(tag):
    return int(hashlib.sha256(("r9-drift-CHECK|" + tag).encode()).hexdigest()[:15], 16)


def wilson(k, n, z=1.959963984540054):
    if n == 0:
        return [0.0, 1.0]
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return [max(0.0, c - h), min(1.0, c + h)]


# ================================================================== own EC arithmetic (Q = [d]G on y^2 = x^3+2x+6 / F_7)
P_MOD, A_C, B_C, G_PT = 7, 2, 6, (1, 3)


def ec_add(P, Q):
    p = P_MOD
    if P is None:
        return Q
    if Q is None:
        return P
    (x1, y1), (x2, y2) = P, Q
    if x1 == x2 and (y1 + y2) % p == 0:
        return None
    if P == Q:
        lam = (3 * x1 * x1 + A_C) * pow(2 * y1, -1, p) % p
    else:
        lam = (y2 - y1) * pow(x2 - x1, -1, p) % p
    x3 = (lam * lam - x1 - x2) % p
    return (x3, (lam * (x1 - x3) - y1) % p)


def ec_mul(k, P):
    R = None
    for _ in range(k):
        R = ec_add(R, P)
    return R


# ================================================================== circuits (keyed by key; compiled here)
_CIRC = {}


def _upstream_path():
    for p in (W8,):
        if p not in sys.path:
            sys.path.insert(0, p)


def target_ops(d):
    """Per-key target / KAT circuit compiled by the pinned compiler from public coordinates Q = [d]G."""
    k = ("t", d)
    if k not in _CIRC:
        _upstream_path()
        import compile_hdirect as C
        Q = ec_mul(d, G_PT)
        _CIRC[k] = C.compile_public(P_MOD, A_C, B_C, G_PT, Q)["ops"]
    return _CIRC[k]


def kf_ops():
    if "KF" not in _CIRC:
        _upstream_path()
        import kf_build as K
        _CIRC["KF"] = K.build_kf()[0]
    return _CIRC["KF"]


def cal_ops(name):
    if name not in _CIRC:
        _upstream_path()
        import w8lib as W
        _CIRC[name] = W.load_qasm_ops(CAL_QASM[name])[0]
    return _CIRC[name]


# ================================================================== noise parameters (ASSUMPTIONS)
KM = dict(e2=2.0e-3, e1=2.5e-4, e_ro=1.5e-2, T1=265e-6, T2=136e-6, t2q=68e-9, t1q=32e-9, t_meas=0.6e-6, t_ff=0.6e-6)


def scaled(f, base=KM):
    """SPEC x_f: e1, e2, e_ro times f (e_ro capped at 0.5), T1, T2 divided by f."""
    return dict(base, e1=base["e1"] * f, e2=base["e2"] * f, e_ro=min(0.5, base["e_ro"] * f),
                T1=base["T1"] / f, T2=base["T2"] / f)


def tls_control(T1c, base=KM):
    """Producer's (assumed) TLS-on-control coupling, re-stated from its RESULTS.md section 1:
    T1c on the control (local 1), T2c = min(T2, 2 T1c), e10 = e_ro + (1-e_ro)(exp(-0.3us/265us) - exp(-0.3us/T1c))."""
    e_ro = base["e_ro"]
    e10 = e_ro + (1 - e_ro) * (math.exp(-0.3e-6 / 265e-6) - math.exp(-0.3e-6 / T1c))
    return dict(base, T1q={1: T1c}, T2q={1: min(base["T2"], 2 * T1c)}, e01=e_ro, e10=e10)


def ro_fail(e01, base=KM):
    """readout-discriminator-failure state: e01 = P(rec 1 | true 0), e10 = 0.015, rest K-median."""
    return dict(base, e01=e01, e10=base["e_ro"])


# ================================================================== own branch density-matrix simulator
_SX = 0.5 * np.array([[1 + 1j, 1 - 1j], [1 - 1j, 1 + 1j]])
_X = np.array([[0, 1], [1, 0]], dtype=complex)


class DM:
    """Branch density matrix, 5 qubits, local qubit q = bit q of the basis index (little endian).
    rho shape (B, 2,2,2,2,2, 2,2,2,2,2): row axes 1..5 = bits 4..0, column axes 6..10 = bits 4..0.
    Single-qubit channels are kept as a pending 4x4 Liouville matrix per qubit (vec index 2 r + c) and applied
    when the qubit meets a CZ, a measurement, a conditional, or the end.
    Noise semantics (SPEC section 6 / R1 dmsim documentation, re-implemented):
      sx/x: U, then uniform Pauli channel p1 = 1.5 e1, then relaxation for t1q;  rz: virtual (no error, no time)
      cz:  both qubits relax idle up to the later clock; CZ, 2Q uniform Pauli p2 = 1.25 e2, relaxation t2q on both
      measure: projective; record flipped with P(rec 1|0) = e01, P(rec 0|1) = e10; state keeps the true outcome;
               no relaxation during t_meas on the measured qubit (clock advances by t_meas)
      if (bit, body): a fresh bit (the conditioned qubit was just measured) waits until meas_end + t_ff (idle
               relaxation); body (with its gate errors) in the branches whose RECORD bit is 1, relaxation for the
               body duration in the other branches."""

    def __init__(self, prm, init_index=0, init_diag=None):
        self.p = prm
        n = 5
        T1 = [prm["T1"]] * n
        T2 = [prm["T2"]] * n
        for q, v in (prm.get("T1q") or {}).items():
            T1[int(q)] = v
        for q, v in (prm.get("T2q") or {}).items():
            T2[int(q)] = v
        for q in range(n):
            if T2[q] > 2 * T1[q] * (1 + 1e-12):
                raise ValueError("T2 > 2 T1")
        self.T1, self.T2 = T1, T2
        self.e01 = prm.get("e01", prm["e_ro"])
        self.e10 = prm.get("e10", prm["e_ro"])
        p1 = 1.5 * prm["e1"]
        self.p2 = 1.25 * prm["e2"]
        D = (1.0 - 4.0 * p1 / 3.0) * np.eye(4, dtype=complex)
        for i in (0, 3):
            for j in (0, 3):
                D[i, j] += 2.0 * p1 / 3.0
        self.Dep1 = D
        R = np.zeros((1, 32, 32), dtype=complex)
        if init_diag is not None:
            R[0] = np.diag(np.asarray(init_diag, dtype=complex))
        else:
            R[0, init_index, init_index] = 1.0
        self.R = R.reshape((1,) + (2,) * 10)
        self.rec = np.zeros(1, dtype=np.int64)
        self.clock = [0.0] * n
        self.bit_t = {}
        self.pend = [np.eye(4, dtype=complex) for _ in range(n)]
        self.I4 = np.eye(4, dtype=complex)

    @staticmethod
    def ax(q):
        return 1 + (4 - q), 6 + (4 - q)

    # ---- 4x4 Liouville matrices
    def S_relax(self, q, dt):
        S = np.eye(4, dtype=complex)
        if dt <= 0:
            return S
        g = 1.0 - math.exp(-dt / self.T1[q])
        c = math.exp(-dt / self.T2[q])
        S[0, 3] = g
        S[3, 3] = 1.0 - g
        S[1, 1] = c
        S[2, 2] = c
        return S

    @staticmethod
    def S_unitary(U):
        return np.kron(U, U.conj())

    def S_gate(self, op):
        k, q = op[0], op[1]
        if k == "rz":
            th = op[2]
            return np.diag([1.0, np.exp(-1j * th), np.exp(1j * th), 1.0]).astype(complex), 0.0
        U = _SX if k == "sx" else _X
        return self.S_relax(q, self.p["t1q"]) @ self.Dep1 @ self.S_unitary(U), self.p["t1q"]

    def apply_S(self, q, S, R=None):
        R = self.R if R is None else R
        ar, ac = self.ax(q)
        V = np.moveaxis(R, (ar, ac), (-2, -1))
        sh = V.shape
        W = V.reshape(sh[:-2] + (4,)) @ S.T
        V[...] = W.reshape(sh)

    def flush(self, q):
        if not np.array_equal(self.pend[q], self.I4):
            self.apply_S(q, self.pend[q])
            self.pend[q] = self.I4.copy()

    def idle(self, q, t0):
        dt = t0 - self.clock[q]
        if dt > 1e-15:
            self.pend[q] = self.S_relax(q, dt) @ self.pend[q]
            self.clock[q] = t0

    def gate1(self, op):
        S, dt = self.S_gate(op)
        q = op[1]
        self.pend[q] = S @ self.pend[q]
        self.clock[q] += dt

    def cz(self, a, b):
        t0 = max(self.clock[a], self.clock[b])
        self.idle(a, t0)
        self.idle(b, t0)
        self.flush(a)
        self.flush(b)
        ara, aca = self.ax(a)
        arb, acb = self.ax(b)
        V = np.moveaxis(self.R, (ara, arb, aca, acb), (-4, -3, -2, -1))
        V[..., 1, 1, :, :] *= -1.0
        V[..., :, :, 1, 1] *= -1.0
        p = self.p2
        if p > 0:
            tr = V[..., 0, 0, 0, 0] + V[..., 0, 1, 0, 1] + V[..., 1, 0, 1, 0] + V[..., 1, 1, 1, 1]
            V *= (1.0 - 16.0 * p / 15.0)
            for i in (0, 1):
                for j in (0, 1):
                    V[..., i, j, i, j] += (4.0 * p / 15.0) * tr
        self.pend[a] = self.S_relax(a, self.p["t2q"])
        self.pend[b] = self.S_relax(b, self.p["t2q"])
        self.clock[a] = self.clock[b] = t0 + self.p["t2q"]

    def measure(self, q, bit):
        self.flush(q)
        ar, ac = self.ax(q)
        V = np.moveaxis(self.R, (ar, ac), (-2, -1))
        R0 = np.zeros_like(self.R)
        R1 = np.zeros_like(self.R)
        np.moveaxis(R0, (ar, ac), (-2, -1))[..., 0, 0] = V[..., 0, 0]
        np.moveaxis(R1, (ar, ac), (-2, -1))[..., 1, 1] = V[..., 1, 1]
        e01, e10 = self.e01, self.e10
        self.R = np.concatenate([(1 - e01) * R0 + e10 * R1, e01 * R0 + (1 - e10) * R1], axis=0)
        self.rec = np.concatenate([self.rec, self.rec | (1 << bit)])
        self.clock[q] += self.p["t_meas"]
        self.bit_t[bit] = self.clock[q]

    def cond(self, bit, body):
        qs = {o[1] for o in body}
        assert len(qs) == 1
        q = qs.pop()
        bt = self.bit_t[bit]
        fresh = abs(bt - self.clock[q]) < 1e-15
        t0 = max(self.clock[q], bt + self.p["t_ff"]) if fresh else self.clock[q]
        self.idle(q, t0)
        self.flush(q)
        Sb = np.eye(4, dtype=complex)
        dur = 0.0
        for o in body:
            S, dt = self.S_gate(o)
            Sb = S @ Sb
            dur += dt
        m = ((self.rec >> bit) & 1) == 1
        if m.any():
            Rm = self.R[m]
            self.apply_S(q, Sb, Rm)
            self.R[m] = Rm
        if dur > 0 and (~m).any():
            Rn = self.R[~m]
            self.apply_S(q, self.S_relax(q, dur), Rn)
            self.R[~m] = Rn
        self.clock[q] = t0 + dur

    def run(self, ops):
        for o in ops:
            k = o[0]
            if k == "cz":
                self.cz(o[1], o[2])
            elif k in ("rz", "sx", "x"):
                self.gate1(o)
            elif k == "measure":
                self.measure(o[1], o[2][1] + (4 if o[2][0] == "cb" else 0))
            elif k == "if":
                self.cond(o[1][1] + (4 if o[1][0] == "cb" else 0), o[2])
            else:
                raise ValueError(o)
        for q in range(5):
            self.flush(q)
        return self

    def law(self):
        """(256,) law over cells x = 16 u + v (u = record bits 0..3, v = record bits 4..7)."""
        B = self.R.shape[0]
        tr = np.real(np.einsum("bii->b", self.R.reshape(B, 32, 32)))
        P = np.zeros(256)
        rec = self.rec
        x = 16 * (rec & 15) + (rec >> 4)
        np.add.at(P, x, tr)
        return P


def law(ops, prm, init_index=0, init_diag=None):
    P = DM(prm, init_index, init_diag).run(ops).law()
    P = np.clip(P, 0, None)
    return P / P.sum()


_LAWC = {}


def _pkey(prm):
    return json.dumps(prm, sort_keys=True, default=str)


def circ_ops(name):
    if isinstance(name, int):
        return target_ops(name)
    if name == "KF":
        return kf_ops()
    return cal_ops(name)


def law_of(name, prm):
    """cached law of circuit `name` (key 1..10, 'KF', 'CALA'..'CALD') under prm."""
    k = (name, _pkey(prm))
    if k not in _LAWC:
        _LAWC[k] = law(circ_ops(name), prm)
    return _LAWC[k]


# ================================================================== ideal laws
def fejer(M, x):
    x = np.asarray(x, float)
    f = x - np.round(x)
    out = np.ones_like(f)
    nz = np.abs(f) > 1e-13
    out[nz] = (np.sin(np.pi * M * f[nz]) / (M * np.sin(np.pi * f[nz]))) ** 2
    return out


def ideal(d):
    k = np.arange(11)
    fu = fejer(16, k[:, None] / 11 - np.arange(16)[None, :] / 16)
    fv = fejer(16, ((k * d) % 11)[:, None] / 11 - np.arange(16)[None, :] / 16)
    return (fu.T @ fv / 11).ravel()


# ================================================================== rule-S quantities
def margins_all(Q, d):
    """(E_Q[f_d - f_j], j = 1..10) with f the frozen double-centred statistic."""
    rs = rule()
    Ef = rs.f @ np.asarray(Q, float)
    return np.array([Ef[d - 1] - Ef[j] for j in range(10)])


def margin(Q, d):
    m = margins_all(Q, d)
    m[d - 1] = np.inf
    j = int(np.argmin(m))
    return float(m[j]), j + 1


def mu_pair(Q, j, d):
    """E_Q[Y_jd] for the normalised increment of pair (j, d) (test of candidate j against d)."""
    rs = rule()
    idx = rs.pairs.index((j - 1, d - 1))
    return float(rs.Y[idx] @ np.asarray(Q, float))


def log_markov_iid(Q, d, N=N_T):
    """exact log E[E^{jd}_N] under i.i.d. Q for every j != d (non-adaptive Markov quantity)."""
    rs = rule()
    out = {}
    for j in KEYS:
        if j == d:
            continue
        mu = mu_pair(Q, j, d)
        terms = rs.logw + N * np.log1p(rs.theta * mu)
        m = terms.max()
        out[j] = float(m + np.log(np.exp(terms - m).sum()))
    return out


def log_markov_rows(Qrows, d):
    """exact log E[E^{jd}_N] for independent rows with laws Qrows (N, 256)."""
    rs = rule()
    out = {}
    for j in KEYS:
        if j == d:
            continue
        idx = rs.pairs.index((j - 1, d - 1))
        mu = Qrows @ rs.Y[idx]
        terms = rs.logw + np.log1p(rs.theta[:, None] * mu[None, :]).sum(1)
        m = terms.max()
        out[j] = float(m + np.log(np.exp(terms - m).sum()))
    return out


# ================================================================== samplers
def split_sizes(N=N_T):
    return rule().split_sizes(N)


def tables_mult(Q0, Q1, T, rng, N=N_T):
    """count tables: D0 ~ Mult(n0, Q0), D1 ~ Mult(n1, Q1) (exact for independent rows with constant law per split)."""
    n0, n1 = split_sizes(N)
    Q0 = np.clip(Q0, 0, None) / np.clip(Q0, 0, None).sum()
    Q1 = np.clip(Q1, 0, None) / np.clip(Q1, 0, None).sum()
    d0 = rng.multinomial(n0, Q0, size=T)
    d1 = rng.multinomial(n1, Q1, size=T)
    return d0 + d1, d0, d1


def decide(full, d0, d1):
    return rule().decide_batch(full, d0, d1, return_pairs=False)


def sample_rows(Qrows_idx, laws, rng):
    """per-row sampling: Qrows_idx (N,) integer law index per row into laws (L, 256) -> cells (N,)."""
    N = len(Qrows_idx)
    cells = np.empty(N, dtype=np.int64)
    for li in np.unique(Qrows_idx):
        m = Qrows_idx == li
        cells[m] = rng.choice(256, size=int(m.sum()), p=laws[li])
    return cells


def order_guard_stats(cells, z=8.0, frac=0.01):
    """own re-implementation of (A0.1) for x, u, v; returns (flag, max standardised excess)."""
    cells = np.asarray(cells, np.int64)
    N = len(cells)
    flag = False
    for arr in (cells, cells >> 4, cells & 15):
        A = int(np.count_nonzero(arr[1:] == arr[:-1]))
        c = np.bincount(arr).astype(float)
        E = float((c * (c - 1)).sum() / N)
        if A > E + z * math.sqrt(E + 1) + frac * N:
            flag = True
    return flag
