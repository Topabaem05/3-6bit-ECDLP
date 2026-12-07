"""driftlib.py -- r9_robustness / drift: shared library for the drift and non-stationarity track.

Simulation only.  Nothing is submitted to IBM; no credentials; no git.

What this module provides
  * frozen decision code, loaded READ-ONLY with sha256 checks (no bytecode written anywhere):
      rule S v3   (w9_rules3/rule_s_v3.py + prereg_rule_s_v3.json, the registered decision rule)
      analyst.py  (w10_tools/analyst/analyst.py: order_guard, cal_check, analyze_table)
      kfg_v41.py  (w13_campaign_v4_1/protocol/kfg_v41.py: KF-G)
  * circuits compiled by THIS track, keyed by KEY (never by a delivered file ID):
      target / KAT circuit of key d = compile_hdirect.compile_public(p, a, b, G, Q = [d]G)   (pinned compiler)
      KF = kf_build.build_kf() (delivered KF construction), CALA..CALD from the registered QASM files
    Delivered circuit files and referee_sealed/ directories are never opened.
  * DriftDM: a subclass of R1 dmsim.BranchDM (read-only import) with PER-QUBIT T1 / T2, an optional coherent
    detuning (Z phase 2 pi Delta t during every gate and idle period of a qubit), and asymmetric assignment error
    (e01 = P(rec 1 | true 0), e10 = P(rec 0 | true 1)).  With per-qubit values equal to the dmsim values, no
    detuning and e01 = e10 = e_ro it reproduces dmsim exactly (checked in d0_selftest.py).
  * a vectorised campaign-v4.1 simulator whose per-shot law may change from row to row (drift), with the
    registered analyst / gate / Job-B-validity logic re-implemented from campaign_v4_1.json and cross-checked
    table by table against analyst.analyze_table / order_guard / cal_check and kfg_v41 (d0_selftest.py).

ALL noise parameters are ASSUMPTIONS (SPEC section 6 / 8 settings and drift magnitudes chosen by this track).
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
LOGS = os.path.join(HERE, "logs")
RESEARCH = "/Users/topamini/code/양자연구/research"
R6 = os.path.join(RESEARCH, "r6_m4_redesign")
R1 = os.path.join(RESEARCH, "r1_qasm_audit")
W8 = os.path.join(R6, "w8_hdirect")
W9 = os.path.join(R6, "w9_rules3")
W10A = os.path.join(R6, "w10_tools", "analyst")
W13 = os.path.join(R6, "w13_campaign_v4_1")
PY = "/Users/topamini/code/양자연구/.venv/bin/python"

PINS = {
    os.path.join(W9, "rule_s_v3.py"): "b1f699dd1fc60b7bbaa7f4c7d4dc9dab6710a6f695962893c754b7a385672fc9",
    os.path.join(W9, "prereg_rule_s_v3.json"): "f579e5e86a787014c5846b6491b0872a82f5faac54503eede167866f5a7d297d",
    os.path.join(W10A, "analyst.py"): "08e870bb4ed45db521185d19e4e69b1c9ffecfaf544ad7d4c1ef2f69bb74f191",
    os.path.join(W13, "protocol", "kfg_v41.py"): "e4ecfae1323be93f14a5a6fd6ff7c09e3f59ed3bb15d6ede5c091351c2dd14f4",
    os.path.join(W13, "campaign_v4_1.json"): "ef50bd3bdf0bb0cd68f60a208567c87181887bc99ba0879d20271517f4a56487",
    os.path.join(W8, "compile_hdirect.py"): "cd6daf6692be397b71c4104124d8cca394c96e843267c25d2b7f8283d55cb3f2",
    os.path.join(W8, "kf_build.py"): "096eb0d75ecf2c293a2715c32675b57253318fd58e23c31965745b01bc121aaf",
    os.path.join(W8, "w8lib.py"): "7477eabecb19e8948592c23764bf2c3d9a7a4201a037179137dfd60af7f0b761",
    os.path.join(R1, "dmsim.py"): "8ce076c57239a6b0b045bc7e56ce9b433fb05ea4c90fb39a7ee9363ecdeee7c2",
    os.path.join(R1, "r1lib.py"): "fb84744f15ae14ac04980cc27abe78b216c7b259fafb68da4287c14849efff01",
    os.path.join(R6, "w7_campaign", "circuits", "CALA.qasm"): "0e3149d546b6ba02225bb5852d28d2888329136abd5a17b0ac42784116e9f98a",
    os.path.join(R6, "w7_campaign", "circuits", "CALB.qasm"): "870f936b7e769a0e880b8e11ad02fd8ded751bffa75f9617909495a9f6470d19",
    os.path.join(R6, "w11_campaign_v4", "circuits", "CALC.qasm"): "c67f45d719c075c0f040a5738782130b8fa1684e979b1633447b3b389bb258a8",
    os.path.join(R6, "w11_campaign_v4", "circuits", "CALD.qasm"): "fa68b67bc6baaad35fc7c0c255640d253919e873ce22cb4845e4be3ec67ab21a",
}
CAL_FILES = {"CALA": os.path.join(R6, "w7_campaign", "circuits", "CALA.qasm"),
             "CALB": os.path.join(R6, "w7_campaign", "circuits", "CALB.qasm"),
             "CALC": os.path.join(R6, "w11_campaign_v4", "circuits", "CALC.qasm"),
             "CALD": os.path.join(R6, "w11_campaign_v4", "circuits", "CALD.qasm")}
KEYS = list(range(1, 11))
KAT_KEYS = (2, 3)
P_MOD, A_COEF, B_COEF, G_PT, R_ORD = 7, 2, 6, (1, 3), 11
N_T = 8192
CONTROL = 1


def sha256_file(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def check_pins():
    bad = {p: sha256_file(p) for p, s in PINS.items() if sha256_file(p) != s}
    if bad:
        raise RuntimeError(f"pinned upstream file changed: {sorted(bad)}")
    return {os.path.relpath(p, RESEARCH): s for p, s in PINS.items()}


PIN_REPORT = check_pins()
for _p in (R1, W8):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import dmsim  # noqa: E402  (read-only)
import w8lib as W8L  # noqa: E402  (read-only; dm settings and QASM loader)


def _load_module(name, path):
    with open(path, "rb") as fh:
        raw = fh.read()
    if hashlib.sha256(raw).hexdigest() != PINS[path]:
        raise RuntimeError(f"{path} sha256 mismatch")
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    exec(compile(raw, path, "exec"), mod.__dict__)
    return mod


AN = _load_module("analyst_pinned", os.path.join(W10A, "analyst.py"))
KG = _load_module("kfg_v41_pinned", os.path.join(W13, "protocol", "kfg_v41.py"))
RSM = _load_module("rule_s_v3_pinned", os.path.join(W9, "rule_s_v3.py"))
_RS = None


def rule():
    """Frozen rule S v3, design H-direct/T5/(4,4), prereg pinned (sha256 checked inside RuleS)."""
    global _RS
    if _RS is None:
        _RS = RSM.RuleS(os.path.join(W9, "prereg_rule_s_v3.json"), design="H-direct/T5/(4,4)",
                        expected_sha256=PINS[os.path.join(W9, "prereg_rule_s_v3.json")])
        assert _RS.pinned
    return _RS


def campaign():
    with open(os.path.join(W13, "campaign_v4_1.json")) as fh:
        return json.load(fh)


# ============================================================================================ io
def _jd(o):
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.floating):
        return float(o)
    if isinstance(o, np.bool_):
        return bool(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, (set, tuple)):
        return list(o)
    raise TypeError(type(o).__name__)


def dumpj(obj, path):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w") as fh:
        json.dump(obj, fh, indent=1, default=_jd, ensure_ascii=False)


def loadj(path):
    with open(path) as fh:
        return json.load(fh)


def seed_of(tag):
    return int(hashlib.sha256(("r9-drift|" + tag).encode()).hexdigest()[:15], 16)


def wilson(k, n, z=1.959963984540054):
    if n == 0:
        return [0.0, 1.0]
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return [max(0.0, c - h), min(1.0, c + h)]


def upper95_zero(n):
    return 1.0 - 0.05 ** (1.0 / n) if n > 0 else 1.0


# ============================================================================================ EC (own, tiny)
def ec_add(P, Q):
    p, a = P_MOD, A_COEF
    if P is None:
        return Q
    if Q is None:
        return P
    if P[0] == Q[0] and (P[1] + Q[1]) % p == 0:
        return None
    if P == Q:
        lam = (3 * P[0] * P[0] + a) * pow(2 * P[1], -1, p) % p
    else:
        lam = (Q[1] - P[1]) * pow(Q[0] - P[0], -1, p) % p
    x = (lam * lam - P[0] - Q[0]) % p
    return (x, (lam * (P[0] - x) - P[1]) % p)


def ec_mul(k, P=G_PT):
    R = None
    for _ in range(k):
        R = ec_add(R, P)
    return R


def inv_mod(k):
    return pow(int(k), -1, R_ORD)


# ============================================================================================ circuits (keyed by key)
_CIRC = None


def circuits():
    """{name: ops}: 'd1'..'d10' (targets / KATs of key d, compiled by the pinned coordinate-only compiler from
    Q = [d]G), 'KF' (kf_build.build_kf(), delivered construction), 'CALA'..'CALD' (registered QASM)."""
    global _CIRC
    if _CIRC is None:
        import compile_hdirect as C
        import kf_build as K
        out = {}
        for d in KEYS:
            Q = ec_mul(d)
            res = C.compile_public(P_MOD, A_COEF, B_COEF, G_PT, Q)
            out[f"d{d}"] = [tuple(o) if o[0] != "if" else o for o in res["ops"]]
        out["KF"] = K.build_kf()[0]
        for nm, path in CAL_FILES.items():
            out[nm] = W8L.load_qasm_ops(path)[0]
        _CIRC = out
    return _CIRC


def ideal_law(d):
    return RSM.ideal_joint(d, 4, 4).ravel()


# ============================================================================================ noise model
BASE = dict(W8L.SETTINGS["K-median"])          # SPEC section 6 K-median (ASSUMPTION)


def scaled(f, base=None):
    """SPEC 'x_f' degradation: e1, e2, e_ro times f (e_ro capped at 0.5); T1, T2 divided by f."""
    b = dict(BASE if base is None else base)
    return dict(b, e1=b["e1"] * f, e2=b["e2"] * f, e_ro=min(0.5, b["e_ro"] * f), T1=b["T1"] / f, T2=b["T2"] / f)


class DriftDM(dmsim.BranchDM):
    """dmsim.BranchDM with per-qubit T1/T2, optional coherent detuning and asymmetric assignment error.
    prm: dict with e1, e2, e_ro, T1, T2, t1q, t2q, t_meas, t_ff (dmsim) and optional
         T1q / T2q: {qubit: seconds} overrides, det: {qubit: Hz} (Z phase 2 pi det t accumulated during every gate
         and idle interval of that qubit), e01 / e10 (default e_ro)."""

    def __init__(self, prm):
        nz = dmsim.Noise(e1=prm["e1"], e2=prm["e2"], e_ro=prm["e_ro"], T1=prm["T1"], T2=prm["T2"],
                         t1q=prm["t1q"], t2q=prm["t2q"], t_meas=prm["t_meas"], t_ff=prm["t_ff"])
        self.T1q = [float(prm.get("T1q", {}).get(q, prm["T1"])) for q in range(5)]
        self.T2q = [float(prm.get("T2q", {}).get(q, prm["T2"])) for q in range(5)]
        for q in range(5):                           # physical constraint T2 <= 2 T1
            self.T2q[q] = min(self.T2q[q], 2.0 * self.T1q[q])
        self.det = [float(prm.get("det", {}).get(q, 0.0)) for q in range(5)]
        self.e01 = float(prm.get("e01", prm["e_ro"]))
        self.e10 = float(prm.get("e10", prm["e_ro"]))
        self._rq = {}
        super().__init__(nz)
        self.RL1q = [self.relax_q(nz.t1q, q) for q in range(5)]
        self.RL2q = [self.relax_q(nz.t2q, q) for q in range(5)]
        self._czn = {}
        init = int(prm.get("init_basis", 0))        # computational basis state at t = 0 (bit q = qubit q)
        if init:
            self.R = np.zeros_like(self.R)
            idx = [0] * 11
            for q in range(5):
                b = (init >> q) & 1
                ar, ac = self._ax(q)
                idx[ar] = b
                idx[ac] = b
            self.R[tuple(idx)] = 1.0

    def relax_q(self, t, q):
        if t <= 0:
            return dmsim.ID1
        key = (q, round(t * 1e12))
        S = self._rq.get(key)
        if S is None:
            S = dmsim.relax_sop(t, self.T1q[q], self.T2q[q])
            if self.det[q] != 0.0:
                ph = 2 * math.pi * self.det[q] * t
                U = np.diag([1.0, np.exp(1j * ph)]).astype(complex)
                S = dmsim.compose1(dmsim.unitary_sop_1q(U), S)
            self._rq[key] = S
        return S

    def idle_to(self, q, t):
        dt = t - self.time[q]
        if dt > 1e-15:
            self.pend[q] = dmsim.compose1(self.relax_q(dt, q), self.pend[q])
            self.stats["idle_time"][q] += dt
            self.time[q] = t

    def gate1(self, op):
        q = op[1]
        U = dmsim.L.op_matrix_1q(op)
        S = dmsim.unitary_sop_1q(U)
        if op[0] == "rz":
            self.pend[q] = dmsim.compose1(S, self.pend[q])
            return
        S = dmsim.compose1(self.RL1q[q], dmsim.compose1(self.D1, S))
        self.pend[q] = dmsim.compose1(S, self.pend[q])
        self.time[q] += self.nz.t1q
        self.stats["n1q"] += 1

    def cz(self, a, b):
        t0 = max(self.time[a], self.time[b])
        self.idle_to(a, t0)
        self.idle_to(b, t0)
        czn = self._czn.get((a, b))
        if czn is None:
            czn = dmsim.compose2(dmsim.compose2(dmsim.kron_sop(self.RL2q[a], self.RL2q[b]), self.D2), dmsim.CZ_SOP)
            self._czn[(a, b)] = czn
        S = dmsim.compose2(czn, dmsim.kron_sop(self.pend[a], self.pend[b]))
        self.R = self._apply2(self.R, S, a, b)
        self.pend[a] = dmsim.ID1.copy()
        self.pend[b] = dmsim.ID1.copy()
        self.time[a] = self.time[b] = t0 + self.nz.t2q
        self.stats["n2q"] += 1

    def measure(self, q, b):
        self.flush(q)
        t0 = self.time[q]
        ar, ac = self._ax(q)
        idx0 = [slice(None)] * 11
        R0 = np.zeros_like(self.R)
        R1 = np.zeros_like(self.R)
        sl0 = list(idx0)
        sl0[ar] = 0
        sl0[ac] = 0
        sl1 = list(idx0)
        sl1[ar] = 1
        sl1[ac] = 1
        R0[tuple(sl0)] = self.R[tuple(sl0)]
        R1[tuple(sl1)] = self.R[tuple(sl1)]
        e01, e10 = self.e01, self.e10
        rec0 = (1 - e01) * R0 + e10 * R1
        rec1 = e01 * R0 + (1 - e10) * R1
        self.R = np.concatenate([rec0, rec1], axis=0)
        self.rec = np.concatenate([self.rec, self.rec | (1 << b)])
        self.time[q] = t0 + self.nz.t_meas
        self.bit_time[b] = self.time[q]

    def cond(self, b, body):
        qs = {op[1] for op in body}
        assert len(qs) == 1 and all(op[0] in ("rz", "sx", "x") for op in body)
        q = qs.pop()
        self.flush(q)
        bt = self.bit_time[b]
        fresh = abs(bt - self.time[q]) < 1e-15
        t0 = max(self.time[q], bt + self.nz.t_ff) if fresh else self.time[q] + self.nz.t_if_old
        self.idle_to(q, t0)
        self.flush(q)
        S_body = dmsim.ID1
        dur = 0.0
        for op in body:
            S = dmsim.unitary_sop_1q(dmsim.L.op_matrix_1q(op))
            if op[0] != "rz":
                S = dmsim.compose1(self.RL1q[q], dmsim.compose1(self.D1, S))
                dur += self.nz.t1q
            S_body = dmsim.compose1(S, S_body)
        S_idle = self.relax_q(dur, q)
        m = ((self.rec >> b) & 1) == 1
        if m.any():
            self.R[m] = self._apply1(self.R[m], S_body, q)
        if (~m).any() and dur > 0:
            self.R[~m] = self._apply1(self.R[~m], S_idle, q)
        self.time[q] = t0 + dur


def law(ops, prm):
    """Exact 256-cell law (x = 16 u + v) of one circuit under prm (DriftDM).  Returns (law (256,), duration_s)."""
    sim = DriftDM(prm).run_ops(ops)
    P = W8L.p256_to_uv(sim.probs256()).ravel()
    P = np.clip(P, 0.0, None)
    return P / P.sum(), max(sim.time)


def joint_final(ops, prm):
    """J[x, z] = P(record cell x = 16 u + v, final computational basis state z of the 5 qubits) (diagonal of the
    branch density matrices at the end of the shot; bit q of z = qubit q)."""
    sim = DriftDM(prm).run_ops(ops)
    B = sim.R.shape[0]
    R = sim.R.reshape(B, 32, 32)
    diag = np.real(np.einsum("bii->bi", R))                # (B, 32), index = sum_q bit_q 2^q (axis order q4..q0)
    J = np.zeros((256, 32))
    rec = sim.rec
    cell = 16 * (rec & 15) + (rec >> 4)
    np.add.at(J, cell, diag)
    J = np.clip(J, 0, None)
    return J / J.sum()


def law_dmsim(ops, prm):
    """Reference: unmodified dmsim.BranchDM (uniform qubits, symmetric readout)."""
    nz = dmsim.Noise(e1=prm["e1"], e2=prm["e2"], e_ro=prm["e_ro"], T1=prm["T1"], T2=prm["T2"], t1q=prm["t1q"],
                     t2q=prm["t2q"], t_meas=prm["t_meas"], t_ff=prm["t_ff"])
    sim = dmsim.BranchDM(nz).run_ops(ops)
    P = W8L.p256_to_uv(sim.probs256()).ravel()
    return P / P.sum()


CIRC_ORDER = [f"d{d}" for d in KEYS] + ["KF", "CALA", "CALB", "CALC", "CALD"]


def law_set(prm, names=None):
    """{name: law} for every circuit in names (default all 15)."""
    C = circuits()
    names = CIRC_ORDER if names is None else names
    return {n: law(C[n], prm)[0] for n in names}


def _law_set_worker(args):
    prm, names = args
    return law_set(prm, names)


def law_grid(prms, names=None, procs=2):
    """List of law sets for a list of parameter dicts (multiprocessing, at most 2 workers)."""
    if procs <= 1 or len(prms) <= 1:
        return [law_set(p, names) for p in prms]
    import multiprocessing as mp
    ctx = mp.get_context("spawn")
    with ctx.Pool(min(procs, 2)) as pool:
        return pool.map(_law_set_worker, [(p, names) for p in prms], chunksize=1)


# ============================================================================================ class-(ii) quantities
def margins_all(laws):
    """laws: {'d<k>': law}.  Returns per-key min_j E[f_d - f_j] (class-(ii) margin) and argmin j."""
    rs = rule()
    out = {}
    for d in KEYS:
        P = laws[f"d{d}"]
        m, j = rs.margins(P, d)
        out[d] = (m, j)
    return out


def mu_matrix(P):
    """mu[j, i] = E_P[Y_ji] (normalised pair increment, 0-based keys), nan on the diagonal."""
    rs = rule()
    mu = np.full((10, 10), np.nan)
    v = rs.Y @ np.asarray(P, float).ravel()
    mu[rs.jj, rs.ii] = v
    return mu


def log_mean_e(mu_rows, counts=None):
    """log E[E^{ji}_N] = log sum_l w_l prod_t (1 + theta_l mu_t) for independent (non-adaptive) rows with per-row
    mean increments mu_rows (array, one per row) or distinct values mu_rows with multiplicities counts."""
    rs = rule()
    mu = np.asarray(mu_rows, float)
    c = np.ones_like(mu) if counts is None else np.asarray(counts, float)
    s = np.array([(c * np.log1p(th * mu)).sum() for th in rs.theta]) + rs.logw
    m = s.max()
    return float(m + math.log(np.exp(s - m).sum()))


# ============================================================================================ sampling with drift
def cdfs(laws):
    """(K, 256) cumulative laws for inverse-CDF sampling."""
    L = np.asarray(laws, float).reshape(len(laws), 256)
    L = np.clip(L, 0, None)
    L = L / L.sum(1, keepdims=True)
    C = np.cumsum(L, axis=1)
    C[:, -1] = 1.0
    return C


def draw_rows(C, k0, w, T, rng):
    """Rows of T tables.  Row t of table s has law (1 - w[s, t]) L[k0[s, t]] + w[s, t] L[k0[s, t] + 1]
    (k0, w of shape (T, n) or (n,)).  Exact sampling of the mixture: pick the component, then inverse CDF.
    Returns int16 cells (T, n)."""
    k0 = np.broadcast_to(np.asarray(k0, np.int64), (T,) + np.shape(k0)[-1:])
    w = np.broadcast_to(np.asarray(w, float), k0.shape)
    n = k0.shape[1]
    comp = k0 + (rng.random((T, n)) < w)
    comp = np.minimum(comp, C.shape[0] - 1)
    U = rng.random((T, n))
    cells = np.empty((T, n), np.int16)
    for k in np.unique(comp):
        m = comp == k
        cells[m] = np.searchsorted(C[k], U[m], side="right")
    np.clip(cells, 0, 255, out=cells)
    return cells


def sev_to_kw(s, grid):
    """Severity values s (any shape) -> (k0, w) for linear interpolation between the grid laws at grid[k0] and
    grid[k0 + 1] (grid increasing).  Values outside the grid are clipped."""
    g = np.asarray(grid, float)
    s = np.clip(np.asarray(s, float), g[0], g[-1])
    k0 = np.clip(np.searchsorted(g, s, side="right") - 1, 0, len(g) - 2) if len(g) > 1 else np.zeros_like(s, int)
    if len(g) == 1:
        return np.zeros(np.shape(s), int), np.zeros(np.shape(s))
    w = (s - g[k0]) / (g[k0 + 1] - g[k0])
    return k0.astype(np.int64), np.clip(w, 0.0, 1.0)


# ============================================================================================ analysis (vectorised)
def counts_split(cells):
    """cells (T, N) -> full, d0, d1 count arrays (T, 256), registered split t mod 8 < 2 -> D0."""
    cells = np.asarray(cells, np.int64)
    T, N = cells.shape
    off = (np.arange(T) * 256)[:, None]
    full = np.bincount((cells + off).ravel(), minlength=T * 256).reshape(T, 256)
    m0 = (np.arange(N) % 8) < 2
    d0 = np.bincount((cells[:, m0] + off).ravel(), minlength=T * 256).reshape(T, 256)
    return full, d0, full - d0


def order_guard_vec(cells, z=8.0, frac=0.01):
    """Vectorised analyst.order_guard: (T, N) -> flag (T,) and the max standardised excess over x, u, v."""
    cells = np.asarray(cells, np.int64)
    T, N = cells.shape
    flag = np.zeros(T, bool)
    excess = np.full(T, -np.inf)
    for arr, M in ((cells, 256), (cells >> 4, 16), (cells & 15, 16)):
        A = (arr[:, 1:] == arr[:, :-1]).sum(1)
        off = (np.arange(T) * M)[:, None]
        c = np.bincount((arr + off).ravel(), minlength=T * M).reshape(T, M).astype(float)
        E = (c * (c - 1)).sum(1) / N
        thr = E + z * np.sqrt(E + 1.0) + frac * N
        flag |= A > thr
        excess = np.maximum(excess, (A - E) / np.sqrt(E + 1.0))
    return flag, excess


def analyse_tables(cells, role, pattern_cell=None, rs=None):
    """Vectorised per-table analysis of T tables of one PUB.  Returns dict of arrays."""
    rs = rule() if rs is None else rs
    T, N = cells.shape
    og, ogx = order_guard_vec(cells)
    out = dict(og=og, og_excess=ogx)
    full, d0, d1 = counts_split(cells)
    if role == "cal":
        modal = np.argmax(full, axis=1)
        out["canary_ok"] = modal == pattern_cell
        return out
    r = rs.decide_batch(full, d0, d1, return_pairs=False)
    cert_s = r["certified"]
    out.update(cert_s=cert_s, cert=cert_s & ~og, d_hat=r["d_hat"], log_EI=r["log_EI"],
               indep=r["indep_reject"], pair_min=r["pair_min_log_e"], n_pass=r["n_pass"])
    out["key"] = np.where(out["cert"], r["d_hat"], 0)
    out["key_s"] = np.where(cert_s, r["d_hat"], 0)
    if role == "kf":
        out["kfg"] = KG.kfg_log_e(d0, d1)
    return out


def pattern_cell(name):
    pats = campaign()["calibration"]["patterns"]
    bits = [int(ch) for ch in pats[name]]
    return AN.pattern_cell(bits)


# ============================================================================================ campaign structure
# Job A / Job B as registered (roles and shots from campaign_v4_1.json).  PUBs are identified here by the circuit
# this track compiled (key-labelled), never by a delivered file ID.  Job A KAT order (k = 2 first) is an assumption;
# only the time position of the two KAT PUBs inside Job A depends on it.
JOB_A = [("kat2", "d2", "kat", 8192), ("kat3", "d3", "kat", 8192), ("KF", "KF", "kf", 8192),
         ("CALA", "CALA", "cal", 8192), ("CALB", "CALB", "cal", 8192), ("CALC", "CALC", "cal", 2048),
         ("CALD", "CALD", "cal", 2048)]
JOB_B = ([(f"t{d}", f"d{d}", "target", 8192) for d in KEYS] +
         [("rkat2", "d2", "kat", 8192), ("rkat3", "d3", "kat", 8192), ("KFr", "KF", "kf", 8192)] +
         [(c, c, "cal", 2048) for c in ("CALA", "CALB", "CALC", "CALD")])


def check_structure():
    c = campaign()
    J = {j["name"]: j for j in c["jobs"]}
    for nm, mine in (("A", JOB_A), ("B", JOB_B)):
        reg = sorted((p["role"], int(p["shots"])) for p in J[nm]["pubs"])
        own = sorted((r, n) for _, _, r, n in mine)
        if reg != own:
            raise RuntimeError(f"job {nm} structure differs from the registration")
    og = c["order_guard"]
    assert float(og["z"]) == 8.0 and float(og["frac"]) == 0.01
    assert float(c["kf_g"]["alpha_KF"]) == 1e-3 and list(c["kf_g"]["split"]) == [2, 8]
    assert int(c["N_T"]) == N_T if "N_T" in c and not isinstance(c["N_T"], dict) else True
    return True


def job_times(job, order, mode):
    """Normalised time tau in [0, 1) of every row of every PUB of a job.
    order: list of PUB indices in submission order.  mode 'seq': PUBs run one after another (all shots of a PUB
    contiguous, equal time per shot); 'inter': shot-major interleaving (row t of every PUB at tau = t / n_pub).
    Both are ASSUMPTIONS: the Runtime execution order of shots across PUBs is not documented in API_FACTS.md."""
    sizes = [job[i][3] for i in range(len(job))]
    tot = float(sum(sizes))
    taus = {}
    if mode == "seq":
        off = 0
        for i in order:
            n = sizes[i]
            taus[i] = (off + np.arange(n)) / tot
            off += n
    elif mode == "inter":
        for i in range(len(job)):
            taus[i] = np.arange(sizes[i]) / float(sizes[i])
    else:
        raise ValueError(mode)
    return taus
