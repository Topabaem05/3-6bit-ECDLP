"""hlib.py -- r9 robustness / hetero track: device heterogeneity and calibration-day variation for campaign v4.1.

Simulation only.  Nothing is submitted to IBM; no credentials; no git.

What this module provides
  * circuits()            the campaign circuits KEYED BY KEY, compiled here with the pinned table-keyed compiler
                          w8_hdirect/compile_hdirect.py (input Q = [d]G computed here, referee side), the delivered
                          KF (w8_hdirect/kf_build.build_kf()), the canaries CALA..CALD and the pre-job circuits
                          KF0, CALZ, CALT, CALZXT (QASM files pinned in campaign_v4_1.json).  No delivered file ID is
                          used; nothing reads referee_sealed/.
  * HNoise / HBranchDM    exact branch density-matrix simulator with PER-QUBIT T1, T2, 1Q error, PER-EDGE CZ error
                          and PER-QUBIT ASYMMETRIC readout (P(1|0) = e01, P(0|1) = e10).  Same semantics as
                          r1_qasm_audit/dmsim.BranchDM (SPEC section 6 additive model: depolarizing after gates,
                          T1/T2 during gates and idles, ASAP schedule, record flipped / state kept, feed-forward on the
                          record, t_ff latency); with homogeneous parameters it reproduces dmsim (checked in v0).
  * sample_device()       random device/day draw from a scenario (log-normal spreads around K-median, bad qubits,
                          bad couplers, readout asymmetry, day factor, A->B drift, operator placement selection).
  * campaign simulation   the pinned vectorised v4.1 decision path w13_campaign_v4_1/protocol/v41sim.run_batch
                          (rule S v3, order guard, canaries, KF alarm, KAT gate, strict replica, KF-G at A and B,
                          random Job B order) on a SYNTHETIC copy of the frozen registration whose PUB IDs are
                          replaced by key-named labels of this track's own circuits (T1..T10, KAT2, KAT3, KF,
                          CALA..CALD).  Roles, shots, constants and rules are those of campaign_v4_1.json.
  * pre-job               exact P(START) of the registered pre-job rules P1-P4 (P0 integrity and P5 budget assumed
                          to pass) and per-campaign sampled verdicts with the registered statistics (prejob_v41.STATS).
All noise parameters are ASSUMPTIONS (SPEC sections 6 and 8 medians; spreads chosen here, see RESULTS.md).
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
import os
import sys
from dataclasses import dataclass, field

sys.dont_write_bytecode = True

import numpy as np  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
LOGS = os.path.join(HERE, "logs")
RESEARCH = os.path.dirname(os.path.dirname(HERE))
R6 = os.path.join(RESEARCH, "r6_m4_redesign")
W8 = os.path.join(R6, "w8_hdirect")
W11 = os.path.join(R6, "w11_campaign_v4")
W13 = os.path.join(R6, "w13_campaign_v4_1")
PROTO = os.path.join(W13, "protocol")
R1 = os.path.join(RESEARCH, "r1_qasm_audit")
W2 = os.path.join(R6, "w2_decoder")

CAMPAIGN = os.path.join(W13, "campaign_v4_1.json")
CAMPAIGN_SHA = "ef50bd3bdf0bb0cd68f60a208567c87181887bc99ba0879d20271517f4a56487"

# upstream files used read-only (sha256 checked before import / use)
PINS = {
    "w8_hdirect/compile_hdirect.py": None,
    "w8_hdirect/w8lib.py": None,
    "w8_hdirect/kf_build.py": None,
    "w13_campaign_v4_1/protocol/v41sim.py": None,
    "w13_campaign_v4_1/protocol/v41lib.py": None,
    "w13_campaign_v4_1/protocol/kfg_v41.py": "e4ecfae1323be93f14a5a6fd6ff7c09e3f59ed3bb15d6ede5c091351c2dd14f4",
    "w13_campaign_v4_1/protocol/prejob_v41.py": None,
    "w11_campaign_v4/w11sim.py": "0cfbbbbfc5c53286e877ff6464f3d4ad042f4051cfa6938050277ba4957dc65f",
    "w11_campaign_v4/w11lib.py": "5ef77289c6686f3fc391c01cd8d1174872683e01f4c00a652b3376b4ab8ca7a7",
    "w9_rules3/rule_s_v3.py": "b1f699dd1fc60b7bbaa7f4c7d4dc9dab6710a6f695962893c754b7a385672fc9",
    "w9_rules3/prereg_rule_s_v3.json": "f579e5e86a787014c5846b6491b0872a82f5faac54503eede167866f5a7d297d",
}
PIN_R1 = "dmsim.py"


def sha256_file(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def load_campaign():
    got = sha256_file(CAMPAIGN)
    if got != CAMPAIGN_SHA:
        raise RuntimeError(f"campaign_v4_1.json sha256 {got} != {CAMPAIGN_SHA}")
    with open(CAMPAIGN) as fh:
        c = json.load(fh)
    # pinned files of the registration that this track reads
    for rel in ("w8_hdirect/compile_hdirect.py", "w8_hdirect/kf_build.py", "w8_hdirect/lib/lib_hdirect_T5_by_table.json",
                "w13_campaign_v4_1/protocol/kfg_v41.py", "w13_campaign_v4_1/protocol/prejob_v41.py",
                "w9_rules3/rule_s_v3.py", "w9_rules3/prereg_rule_s_v3.json", "w7_campaign/circuits/CALA.qasm",
                "w7_campaign/circuits/CALB.qasm", "w11_campaign_v4/circuits/CALC.qasm",
                "w11_campaign_v4/circuits/CALD.qasm", "w13_campaign_v4_1/protocol/circuits/KF0.qasm",
                "w13_campaign_v4_1/protocol/circuits/CALZ.qasm", "w13_campaign_v4_1/protocol/circuits/CALT.qasm",
                "w13_campaign_v4_1/protocol/circuits/CALZXT.qasm"):
        if sha256_file(os.path.join(R6, rel)) != c["pins"][rel]:
            raise RuntimeError(f"pinned file changed: {rel}")
    return c, got


def upstream_hashes():
    out = {rel: sha256_file(os.path.join(R6, rel)) for rel in PINS}
    out["r1_qasm_audit/dmsim.py"] = sha256_file(os.path.join(R1, PIN_R1))
    for rel, want in PINS.items():
        if want is not None and out[rel] != want:
            raise RuntimeError(f"upstream file changed: {rel}")
    return out


UPSTREAM = upstream_hashes()

for _p in (W8, R1, PROTO, W11, W2):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import compile_hdirect as CH  # noqa: E402
import dmsim  # noqa: E402
import kf_build as KB  # noqa: E402
import w8lib as L8  # noqa: E402

KEYS = list(range(1, 11))
NQ = 5
EDGES = [(0, 1), (1, 2), (1, 3), (3, 4)]      # T5 (local), control = 1 ($3)
PHYS = [2, 3, 4, 16, 23]

# K-median (SPEC section 6) medians
KM = dict(e2=2.0e-3, e1=2.5e-4, e_ro=1.5e-2, T1=265e-6, T2=136e-6, t2q=68e-9, t1q=32e-9, t_meas=0.6e-6, t_ff=0.6e-6)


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
    tmp = path + ".tmp"
    with open(tmp, "w") as fh:
        json.dump(obj, fh, indent=1, default=_jd, ensure_ascii=False)
    os.replace(tmp, path)


def loadj(path):
    with open(path) as fh:
        return json.load(fh)


def seed_of(tag):
    return int(hashlib.sha256(tag.encode()).hexdigest()[:15], 16)


def wilson(k, n, z=1.959963984540054):
    if n == 0:
        return [0.0, 1.0]
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return [max(0.0, c - h), min(1.0, c + h)]


def upper95_zero(n):
    """one-sided 95 % upper bound for a probability with 0 events in n trials (exact binomial)."""
    return 1.0 - 0.05 ** (1.0 / n) if n > 0 else 1.0


def upper95(k, n):
    """exact one-sided 95 % Clopper-Pearson upper bound."""
    if n == 0:
        return 1.0
    if k == 0:
        return upper95_zero(n)
    from scipy.stats import beta
    return float(beta.ppf(0.95, k + 1, n - k))


# ============================================================================================ circuits (keyed by key)
_CIRC = {}


def circuits():
    """name -> ops.  'd1'..'d10' (compiled here from Q = [d]G), 'KF', 'CALA'..'CALD', 'KF0', 'CALZ', 'CALT', 'CALZXT'."""
    if _CIRC:
        return _CIRC
    for d in KEYS:
        Q = L8.v_mul(d, L8.G)                     # referee-side key -> public point (this track plays the referee)
        res = CH.compile_public(7, 2, 6, (1, 3), Q)
        _CIRC[f"d{d}"] = res["ops"]
    _CIRC["KF"] = KB.build_kf()[0]
    for nm, rel in (("CALA", "w7_campaign/circuits/CALA.qasm"), ("CALB", "w7_campaign/circuits/CALB.qasm"),
                    ("CALC", "w11_campaign_v4/circuits/CALC.qasm"), ("CALD", "w11_campaign_v4/circuits/CALD.qasm"),
                    ("KF0", "w13_campaign_v4_1/protocol/circuits/KF0.qasm"),
                    ("CALZ", "w13_campaign_v4_1/protocol/circuits/CALZ.qasm"),
                    ("CALT", "w13_campaign_v4_1/protocol/circuits/CALT.qasm"),
                    ("CALZXT", "w13_campaign_v4_1/protocol/circuits/CALZXT.qasm")):
        _CIRC[nm] = L8.load_qasm_ops(os.path.join(R6, rel))[0]
    return _CIRC


CAMPAIGN_CIRCS = [f"d{d}" for d in KEYS] + ["KF", "CALA", "CALB", "CALC", "CALD"]
PREJOB_CIRCS = ["KF0", "CALZ", "CALT", "CALZXT"]


# ============================================================================================ heterogeneous noise
@dataclass
class HNoise:
    """Per-qubit / per-edge parameters (local qubits 0..4, control = 1).  Seconds and probabilities."""
    T1: list
    T2: list
    e1: list
    e01: list                      # P(record 1 | true 0)
    e10: list                      # P(record 0 | true 1)
    e2: dict                       # (a, b) sorted local edge -> CZ average gate infidelity
    t1q: float = 32e-9
    t2q: float = 68e-9
    t_meas: float = 0.6e-6
    t_ff: float = 0.6e-6
    t_if_old: float = 0.0
    idle_relax: bool = True

    @staticmethod
    def homogeneous(e1, e2, e_ro, T1, T2, **tm):
        return HNoise(T1=[T1] * NQ, T2=[T2] * NQ, e1=[e1] * NQ, e01=[e_ro] * NQ, e10=[e_ro] * NQ,
                      e2={e: e2 for e in EDGES}, **tm)

    def as_dict(self):
        return dict(T1_us=[t * 1e6 for t in self.T1], T2_us=[t * 1e6 for t in self.T2], e1=list(self.e1),
                    e01=list(self.e01), e10=list(self.e10), e2={f"{a}-{b}": v for (a, b), v in self.e2.items()},
                    t1q=self.t1q, t2q=self.t2q, t_meas=self.t_meas, t_ff=self.t_ff)


def setting_noise(name):
    """The SPEC named settings (w8lib.SETTINGS) as homogeneous HNoise."""
    s = L8.SETTINGS[name]
    return HNoise.homogeneous(s["e1"], s["e2"], s["e_ro"], s["T1"], s["T2"], t1q=s["t1q"], t2q=s["t2q"],
                              t_meas=s["t_meas"], t_ff=s["t_ff"])


class HBranchDM:
    """dmsim.BranchDM with per-qubit / per-edge parameters and asymmetric readout (own subclass-free rewrite; the
    superoperator helpers are dmsim's)."""

    def __init__(self, nz: HNoise):
        self.nz = nz
        self.R = np.zeros((1,) + (2,) * 10, dtype=complex)
        self.R[(0,) * 11] = 1.0
        self.rec = np.zeros(1, dtype=np.int64)
        self.pend = [dmsim.ID1.copy() for _ in range(NQ)]
        self.time = [0.0] * NQ
        self.bit_time = {}
        self._rc = {}
        self.D1 = [dmsim.dep1_sop(1.5 * float(nz.e1[q])) for q in range(NQ)]
        self.RL1 = [self.relax(nz.t1q, q) for q in range(NQ)]
        self.RL2 = [self.relax(nz.t2q, q) for q in range(NQ)]
        self._czn = {}

    def relax(self, t, q):
        if t <= 0 or self.nz.T1[q] is None or self.nz.T2[q] is None:
            return dmsim.ID1
        k = (q, round(t * 1e12))
        S = self._rc.get(k)
        if S is None:
            S = dmsim.relax_sop(t, self.nz.T1[q], self.nz.T2[q])
            self._rc[k] = S
        return S

    def czn(self, a, b):
        k = (a, b)
        S = self._czn.get(k)
        if S is None:
            e = self.nz.e2[tuple(sorted((a, b)))]
            D2 = dmsim.dep2_sop(1.25 * float(e))
            S = dmsim.compose2(dmsim.compose2(dmsim.kron_sop(self.RL2[a], self.RL2[b]), D2), dmsim.CZ_SOP)
            self._czn[k] = S
        return S

    _ax = staticmethod(dmsim.BranchDM._ax)
    _apply1 = dmsim.BranchDM._apply1
    _apply2 = dmsim.BranchDM._apply2

    def idle_to(self, q, t):
        dt = t - self.time[q]
        if dt > 1e-15:
            if self.nz.idle_relax:
                self.pend[q] = dmsim.compose1(self.relax(dt, q), self.pend[q])
            self.time[q] = t

    def flush(self, q):
        if not np.allclose(self.pend[q], dmsim.ID1, atol=0, rtol=0):
            self.R = self._apply1(self.R, self.pend[q], q)
        self.pend[q] = dmsim.ID1.copy()

    def gate1(self, op):
        q = op[1]
        S = dmsim.unitary_sop_1q(dmsim.L.op_matrix_1q(op))
        if op[0] == "rz":
            self.pend[q] = dmsim.compose1(S, self.pend[q])
            return
        S = dmsim.compose1(self.RL1[q], dmsim.compose1(self.D1[q], S))
        self.pend[q] = dmsim.compose1(S, self.pend[q])
        self.time[q] += self.nz.t1q

    def cz(self, a, b):
        t0 = max(self.time[a], self.time[b])
        self.idle_to(a, t0)
        self.idle_to(b, t0)
        S = dmsim.compose2(self.czn(a, b), dmsim.kron_sop(self.pend[a], self.pend[b]))
        self.R = self._apply2(self.R, S, a, b)
        self.pend[a] = dmsim.ID1.copy()
        self.pend[b] = dmsim.ID1.copy()
        self.time[a] = self.time[b] = t0 + self.nz.t2q

    def measure(self, q, b):
        self.flush(q)
        t0 = self.time[q]
        ar, ac = self._ax(q)
        sl0 = [slice(None)] * 11
        sl0[ar] = 0
        sl0[ac] = 0
        sl1 = [slice(None)] * 11
        sl1[ar] = 1
        sl1[ac] = 1
        R0 = np.zeros_like(self.R)
        R1 = np.zeros_like(self.R)
        R0[tuple(sl0)] = self.R[tuple(sl0)]
        R1[tuple(sl1)] = self.R[tuple(sl1)]
        e01, e10 = float(self.nz.e01[q]), float(self.nz.e10[q])
        rec0 = (1 - e01) * R0 + e10 * R1          # record 0: true 0 read right, or true 1 read wrong
        rec1 = e01 * R0 + (1 - e10) * R1          # record 1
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
                S = dmsim.compose1(self.RL1[q], dmsim.compose1(self.D1[q], S))
                dur += self.nz.t1q
            S_body = dmsim.compose1(S, S_body)
        S_idle = self.relax(dur, q)
        m = ((self.rec >> b) & 1) == 1
        if m.any():
            self.R[m] = self._apply1(self.R[m], S_body, q)
        if (~m).any() and dur > 0:
            self.R[~m] = self._apply1(self.R[~m], S_idle, q)
        self.time[q] = t0 + dur

    def run_ops(self, ops):
        for op in ops:
            k = op[0]
            if k == "cz":
                self.cz(op[1], op[2])
            elif k in ("rz", "sx", "x"):
                self.gate1(op)
            elif k == "measure":
                self.measure(op[1], dmsim.bitpos(op[2]))
            elif k == "if":
                self.cond(dmsim.bitpos(op[1]), op[2])
            else:
                raise ValueError(op)
        for q in range(NQ):
            self.flush(q)
        return self

    def probs256(self):
        B = self.R.shape[0]
        tr = np.real(np.einsum("bii->b", self.R.reshape(B, 32, 32)))
        P = np.zeros(256)
        np.add.at(P, self.rec, tr)
        return P


def cell_law(p256):
    """dmsim record index r = u | v << 4  ->  campaign cell vector x = 16 u + v (256,)."""
    return L8.p256_to_uv(p256).ravel()


def h_law(ops, nz: HNoise):
    sim = HBranchDM(nz).run_ops(ops)
    P = np.clip(cell_law(sim.probs256()), 0, None)
    return P / P.sum(), max(sim.time)


def device_laws(nz: HNoise, names=None):
    C = circuits()
    names = names or (CAMPAIGN_CIRCS + PREJOB_CIRCS)
    return {nm: h_law(C[nm], nz)[0] for nm in names}


# ============================================================================================ scenarios / device draws
def _ln(rng, med, sigma, n):
    return med * np.exp(sigma * rng.standard_normal(n)) if sigma > 0 else np.full(n, float(med))


def draw_params(sc, rng):
    """One device-day placement (5 qubits + 4 edges) from scenario sc.  Returns plain dict of arrays (actual values)."""
    base = dict(KM, **sc.get("base", {}))
    sg = dict(dict(T1=0.0, T2=0.0, e1=0.0, e2=0.0, ro=0.0), **sc.get("sigma", {}))
    T1 = _ln(rng, base["T1"], sg["T1"], NQ)
    T2 = _ln(rng, base["T2"], sg["T2"], NQ)
    e1 = _ln(rng, base["e1"], sg["e1"], NQ)
    ero = _ln(rng, base["e_ro"], sg["ro"], NQ)
    e2 = _ln(rng, base["e2"], sg["e2"], len(EDGES))
    a = sc.get("asym")
    if a is None:
        r = np.ones(NQ)
    elif isinstance(a, (int, float)):
        r = np.full(NQ, float(a))
    else:
        r = np.exp(rng.uniform(math.log(a[0]), math.log(a[1]), NQ))
    tags = [[] for _ in range(NQ)]
    etags = [[] for _ in EDGES]
    pb = float(sc.get("p_bad_qubit", 0.0))
    if pb > 0:
        bad = rng.random(NQ) < pb
        modes = sc.get("bad_modes", {"tls": 0.5, "ro": 0.5})
        names = list(modes)
        w = np.array([modes[k] for k in names], float)
        w = w / w.sum()
        for q in np.where(bad)[0]:
            m = names[int(rng.choice(len(names), p=w))]
            if m == "tls":
                lo, hi = sc.get("tls_T1_us", (20.0, 80.0))
                T1[q] = rng.uniform(lo, hi) * 1e-6
            elif m == "ro":
                lo, hi = sc.get("ro_factor", (4.0, 10.0))
                ero[q] *= rng.uniform(lo, hi)
            elif m == "e1":
                e1[q] *= 10.0
            tags[q].append(m)
    pe = float(sc.get("p_bad_edge", 0.0))
    if pe > 0:
        bad = rng.random(len(EDGES)) < pe
        lo, hi = sc.get("edge_factor", (4.0, 10.0))
        for i in np.where(bad)[0]:
            e2[i] *= rng.uniform(lo, hi)
            etags[i].append("bad_cz")
    f = float(np.exp(sc.get("sigma_day", 0.0) * rng.standard_normal())) if sc.get("sigma_day", 0.0) > 0 else 1.0
    f *= float(sc.get("factor", 1.0))
    p = dict(T1=T1 / f, T2=T2 / f, e1=e1 * f, ero=ero * f, r=r, e2=e2 * f, day_factor=f, tags=tags, etags=etags)
    return finalize(p)


def finalize(p):
    """caps: T2 <= 2 T1; e01, e10 <= 0.45; e2 <= 0.3; e1 <= 0.05."""
    p = dict(p)
    p["T2"] = np.minimum(p["T2"], 2.0 * p["T1"])
    ero = np.minimum(p["ero"], 0.45)
    r = p["r"]
    p["e01"] = np.minimum(2 * ero / (1 + r), 0.45)
    p["e10"] = np.minimum(2 * ero * r / (1 + r), 0.45)
    p["e2"] = np.minimum(p["e2"], 0.3)
    p["e1"] = np.minimum(p["e1"], 0.05)
    p["ero"] = ero
    return p


def drift_params(p, sigma, rng, p_switch=0.0, sc=None):
    """Same placement after a drift: every rate / time multiplied by an independent log-normal factor; TLS / bad
    readout / bad coupler states can switch (appear or vanish) with probability p_switch each."""
    q = {k: (np.array(v, float).copy() if isinstance(v, np.ndarray) else copy.deepcopy(v)) for k, v in p.items()}
    for k in ("T1", "T2", "e1", "ero", "e2"):
        q[k] = q[k] * np.exp(sigma * rng.standard_normal(len(q[k])))
    if p_switch > 0 and sc is not None:
        for i in range(NQ):
            if rng.random() < p_switch:
                if "tls" in q["tags"][i]:
                    q["T1"][i] = KM["T1"] * math.exp(sc.get("sigma", {}).get("T1", 0.0) * rng.standard_normal())
                    q["tags"][i] = [t for t in q["tags"][i] if t != "tls"] + ["tls_gone"]
                else:
                    lo, hi = sc.get("tls_T1_us", (20.0, 80.0))
                    q["T1"][i] = rng.uniform(lo, hi) * 1e-6
                    q["tags"][i] = q["tags"][i] + ["tls_new"]
        for i in range(len(EDGES)):
            if rng.random() < p_switch:
                lo, hi = sc.get("edge_factor", (4.0, 10.0))
                if "bad_cz" in q["etags"][i]:
                    q["e2"][i] /= rng.uniform(lo, hi)
                    q["etags"][i] = ["bad_cz_gone"]
                else:
                    q["e2"][i] *= rng.uniform(lo, hi)
                    q["etags"][i] = q["etags"][i] + ["bad_cz_new"]
    return finalize(q)


def to_noise(p, sc=None):
    tm = dict(t1q=KM["t1q"], t2q=KM["t2q"], t_meas=KM["t_meas"], t_ff=KM["t_ff"])
    if sc is not None:
        tm.update({k: v for k, v in sc.get("base", {}).items() if k in tm})
    return HNoise(T1=[float(x) for x in p["T1"]], T2=[float(x) for x in p["T2"]], e1=[float(x) for x in p["e1"]],
                  e01=[float(x) for x in p["e01"]], e10=[float(x) for x in p["e10"]],
                  e2={e: float(p["e2"][i]) for i, e in enumerate(EDGES)}, **tm)


# ---- placement score for the operator-selection scenario (first-order error budget, public schedule only) -------
_SCORE_W = {}


def score_weights():
    """Key-averaged usage of every qubit / edge by the 10 target circuits (CZ counts per edge, 1Q gate counts per
    qubit, circuit duration) under the K-median schedule.  A public function of the circuits (the operator has them)."""
    if _SCORE_W:
        return _SCORE_W
    C = circuits()
    ncz = np.zeros(len(EDGES))
    n1 = np.zeros(NQ)
    dur = 0.0
    for d in KEYS:
        ops = C[f"d{d}"]
        for o in ops:
            if o[0] == "cz":
                ncz[EDGES.index(tuple(sorted(o[1:])))] += 1
            elif o[0] in ("sx", "x"):
                n1[o[1]] += 1
            elif o[0] == "if":
                n1[o[2][0][1]] += sum(1 for g in o[2] if g[0] != "rz") * 0.5
        _, du = L8.schedule(ops, KM)
        dur += du
    _SCORE_W.update(ncz=ncz / 10, n1=n1 / 10, dur=dur / 10, nmeas=8)
    return _SCORE_W


def placement_score(p):
    """Expected number of error events per shot (first order): CZ + 1Q depolarizing, T1/T2 decay of every qubit over
    the circuit duration (T2 counts the register's phase memory), readout of the control (8 measurements)."""
    w = score_weights()
    s = float(w["ncz"] @ np.asarray(p["e2"])) + float(w["n1"] @ np.asarray(p["e1"]))
    s += float(np.sum(w["dur"] / np.asarray(p["T2"]) + 0.5 * w["dur"] / np.asarray(p["T1"])))
    s += w["nmeas"] * 0.5 * float(p["e01"][1] + p["e10"][1])
    return s


def draw_device(sc, rng):
    """Returns dict(pA=params during the pre-job and Job A, pB=params during Job B, info)."""
    sel = sc.get("select")
    if sel:
        K = int(sel["K"])
        cands = [draw_params(sc, rng) for _ in range(K)]
        reported = [drift_params(c, sel.get("sigma_report", 0.0), rng, 0.0) for c in cands]   # calibration report
        scores = [placement_score(r) for r in reported]
        i = int(np.argmin(scores))
        # run-time actual = the candidate's state at calibration time drifted to the run time
        pA = drift_params(cands[i], sel.get("sigma_drift", 0.0), rng, sel.get("p_switch", 0.0), sc)
        info = dict(selected=i, K=K, reported_score=scores[i], reported_score_median=float(np.median(scores)),
                    actual_score_at_calibration=placement_score(cands[i]))
    else:
        pA = draw_params(sc, rng)
        info = {}
    dr = sc.get("drift_AB")
    pB = drift_params(pA, dr["sigma"], rng, dr.get("p_switch", 0.0), sc) if dr else pA
    info.update(score_A=placement_score(pA), score_B=placement_score(pB))
    return dict(pA=pA, pB=pB, info=info)


def params_summary(p):
    return dict(T1_us=[float(x) * 1e6 for x in p["T1"]], T2_us=[float(x) * 1e6 for x in p["T2"]],
                e1=[float(x) for x in p["e1"]], e01=[float(x) for x in p["e01"]], e10=[float(x) for x in p["e10"]],
                e2=[float(x) for x in p["e2"]], day_factor=float(p.get("day_factor", 1.0)),
                tags=p.get("tags"), etags=p.get("etags"))


# ============================================================================================ campaign (v41sim)
_CTX = {}


def ctx():
    """Frozen registration + synthetic key-labelled copy + pinned rule S v3 + v41sim."""
    if not _CTX:
        c, sha = load_campaign()
        import v41sim as S          # noqa: E402  (imports v41lib: pins of w11 / w8 files checked; no sealed read)
        import prejob_v41 as PJ      # noqa: E402
        rs = S.V.WL.rule()[1]
        _CTX.update(c=c, sha=sha, S=S, PJ=PJ, rs=rs, cs=synthetic_campaign(c), thr=S.KG.threshold())
    return _CTX


def synthetic_campaign(c):
    """Copy of the frozen registration with the PUB IDs of jobs A and B replaced by this track's key labels.
    Roles, shots and all rule constants are unchanged.  The labels name this track's own circuits (T<d> = target of
    key d, KAT<k> = replica of key k); they are not delivered file IDs."""
    cs = copy.deepcopy(c)
    for j in cs["jobs"]:
        roles = [p["role"] for p in j["pubs"]]
        shots = {p["role"]: [] for p in j["pubs"]}
        for p in j["pubs"]:
            shots[p["role"]].append((p["id"], int(p["shots"])))
        new = []
        nt = sum(r == "target" for r in roles)
        nk = sum(r == "kat" for r in roles)
        assert nt in (0, 10) and nk == 2 and roles.count("kf") == 1
        for d in (KEYS if nt else []):
            new.append(dict(id=f"T{d}", role="target", shots=shots["target"][d - 1][1]))
        for i, k in enumerate(c["kat_key_set"]):
            new.append(dict(id=f"KAT{k}", role="kat", shots=shots["kat"][i][1]))
        new.append(dict(id="KF", role="kf", shots=shots["kf"][0][1]))
        for cid, n in shots["cal"]:
            new.append(dict(id=cid, role="cal", shots=n))
        assert sorted(p["role"] for p in new) == sorted(roles)
        assert sorted(p["shots"] for p in new) == sorted(int(p["shots"]) for p in j["pubs"])
        j["pubs"] = new
    return cs


class _Truth:
    def key(self, cid):
        if cid.startswith("T"):
            return int(cid[1:])
        if cid.startswith("KAT"):
            return int(cid[3:])
        raise KeyError(cid)


class HSource:
    """v41sim law source: job -> laws keyed by circuit name."""
    spec = None

    def __init__(self, lawsA, lawsB=None):
        self.truth = _Truth()
        self.L = {"A": lawsA, "B": lawsB or lawsA}

    def law(self, cid, role, job, noisy=None):
        if role == "target":
            nm = f"d{int(cid[1:])}"
        elif role == "kat":
            nm = f"d{int(cid[3:])}"
        elif role == "kf":
            nm = "KF"
        else:
            nm = cid
        return self.L[job][nm]

    def noisy(self, cid, role, job):
        return False


def run_campaigns(lawsA, lawsB, T, tag):
    """T campaigns (Job B simulated for every trial = counterfactual; reported outcomes use RUN_B trials only)."""
    X = ctx()
    b = X["S"].run_batch(X["cs"], HSource(lawsA, lawsB), T, tag, X["rs"], counterfactual_B=True)
    for k in ("cellsA", "cellsB", "resA"):
        b.pop(k, None)
    return b


def campaign_arrays(b):
    """Per-trial arrays (v4.1 protocol) needed by this track."""
    p = b["per"]["v41"]
    g = b["gate"]
    run = b["run_b_v41"]
    kat_gate = g["swap"] | g["pipe"] | g["kat_not_cert"]
    out = dict(
        run_b=run, valid=p["valid"] & p["ran"], success=(p["outcome"] == "success"),
        fc_reported=(p["outcome"] == "failure-false-certification"), partial=(p["outcome"] == "partial"),
        n_ok_reported=np.where(run & p["valid"], p["n_ok"], 0), n_false_reported=p["reported_false"],
        n_ok_raw=p["n_ok"], n_false_raw=p["n_false"],
        stopA_canary=g["canary"], stopA_kat=kat_gate, stopA_swap=g["swap"], stopA_pipe=g["pipe"],
        stopA_kat_not_cert=g["kat_not_cert"], stopA_kf=g["kf_frozen"], stopA_og=g["og"], stopA_kfg=b["kfgA"],
        invB_canary=p["canaryB"], invB_replica=p["rep_fail"], invB_kf=p["kf_frozenB"], invB_og=p["ogB"],
        invB_kfg=p["kfgB"],
        per_key_ok_raw=np.stack([p["per_key_ok"][d] for d in KEYS], 1),
        per_key_false_raw=np.stack([p["per_key_false"][d] for d in KEYS], 1))
    return out


# ============================================================================================ pre-job
def prejob_spec():
    X = ctx()
    blk = X["c"]["calibration_prejob"]
    rules = {r: dict(circuit=v["circuit"], thr=int(v["count_threshold"]), reason=v["reason"])
             for r, v in blk["rules"].items()}
    exp = {p["id"]: int(p["expected_cell"]) for p in blk["pubs"]}
    shots = {p["id"]: int(p["shots"]) for p in blk["pubs"]}
    return rules, exp, shots


def _conv_power(pmf, n):
    """pmf of the sum of n i.i.d. copies (exact, repeated squaring with truncation of < 1e-300 tails)."""
    res = np.array([1.0])
    base = np.asarray(pmf, float)
    while n:
        if n & 1:
            res = np.convolve(res, base)
        n >>= 1
        if n:
            base = np.convolve(base, base)
    return res


def prejob_exact(laws):
    """Exact P(count > threshold) for P2-P4 and a normal-approximation union bound for P1 (modal cell)."""
    from scipy.stats import norm
    X = ctx()
    PJ = X["PJ"]
    rules, exp, shots = prejob_spec()
    out = {}
    p_ok = 1.0
    for r, v in rules.items():
        h = PJ.STATS[r]()
        P = laws[v["circuit"]]
        pmf = np.bincount(h, weights=P, minlength=int(h.max()) + 1)
        dist = _conv_power(pmf, shots[v["circuit"]])
        p_ex = float(min(1.0, max(0.0, dist[v["thr"] + 1:].sum())))
        out[r] = dict(p_exceed=p_ex, mean_count=float(shots[v["circuit"]] * (pmf @ np.arange(len(pmf)))),
                      thr=v["thr"])
        p_ok *= 1.0 - p_ex
    p1 = {}
    p1_ok = 1.0
    for cid, e in exp.items():
        P = laws[cid]
        N = shots[cid]
        pe = P[e]
        others = np.delete(np.arange(256), e)
        pc = P[others]
        mu = N * (pe - pc)
        var = N * (pe + pc - (pe - pc) ** 2)
        pf = float(np.minimum(1.0, norm.sf(mu / np.sqrt(np.maximum(var, 1e-300)))).sum())
        p1[cid] = dict(p_expected=float(pe), p_second=float(pc.max()), p_fail_union_bound=min(1.0, pf))
        p1_ok *= 1.0 - min(1.0, pf)
    return dict(p_start=p_ok * p1_ok, p_start_P2_P4=p_ok, p1=p1, rules=out)


def prejob_sample(laws, T, rng):
    """T sampled pre-job verdicts (registered statistics, thresholds and modal rule).  Returns dict of bool arrays."""
    X = ctx()
    PJ = X["PJ"]
    WS = X["S"].WS
    rules, exp, shots = prejob_spec()
    counts = {cid: WS.counts_rows(WS.draw_cells(laws[cid], shots[cid], T, rng)) for cid in exp}
    dns = np.zeros(T, bool)
    by = {}
    for r, v in rules.items():
        h = PJ.STATS[r]()
        f = counts[v["circuit"]] @ h > v["thr"]
        by[v["reason"]] = f
        dns |= f
    p1 = np.zeros(T, bool)
    for cid, e in exp.items():
        p1 |= np.argmax(counts[cid], axis=1) != e
    by["P1_MODAL_CELL_MISMATCH"] = p1
    dns |= p1
    # report-only statistics (not used by the verdict): KF0 fraction of the expected cell, CALZ error rate
    rep = dict(KF0_frac_expected=counts["KF0"][:, exp["KF0"]] / shots["KF0"],
               CALZ_err_rate=(counts["CALZ"] @ PJ.BITS.mean(1)) / shots["CALZ"])
    return dict(start=~dns, by=by, report=rep)


# ============================================================================================ diagnostics
_DEC = {}


def eta_star(P, d):
    if not _DEC:
        import decoder as D  # noqa: E402
        _DEC["D"] = D
    pr = _DEC["D"].projection(np.asarray(P).reshape(16, 16), 4, 4)
    return float(pr["eta_star"][d]), int(pr["limit_decision"])
