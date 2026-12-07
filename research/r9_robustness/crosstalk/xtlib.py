"""xtlib.py -- r9 robustness / crosstalk track: exact branch density-matrix laws of the H-direct / T5 / (4,4) campaign
circuits with CROSSTALK mechanisms that SPEC section 6 / dmsim / kf_gap physlib do not contain.  Simulation only.

Upstream code is imported READ-ONLY (bytecode writing disabled, sha256 recorded in UPSTREAM):
  kf_gap/physics/physlib.py   PhysBranchDM (subclass of R1 dmsim.BranchDM), settings, per-key circuits via the pinned
                              coordinate-only compiler w8_hdirect/compile_hdirect.compile_public (keyed by key d; no
                              delivered file, no file ID), KF / KF0 via w8_hdirect/kf_build
  w8_hdirect/w8lib.py         T5 placement (physical $2,$3,$4,$16,$23, local edges, control = local 1), QASM loader
  w12_hw_package/audit_tests/hwmodel.py   156-qubit Heron-r2-like heavy-hex graph (own construction of that tool,
                              NOT ibm_kingston calibration data) -> the spectators of the pinned T5 placement

Mechanisms added here (every magnitude is an ASSUMPTION supplied by the caller; with all of them at 0 the laws equal
physlib / dmsim exactly up to float rounding -- x0_selftest.py T1):
  * always-on ZZ:  H/hbar = 2 pi zeta |11><11| on every T5 edge, all the time (idles, 1Q gates, measurements,
    feed-forward waits, CZs on OTHER edges), except during a CZ on the same edge (calibrated into the gate).
    Convention: each qubit's frequency is calibrated with its neighbours in |0>, so a neighbour in |1> shifts it by zeta.
    Implementation: the dmsim ASAP schedule is recomputed (same rules as BranchDM), the op list is put in time order
    (a valid topological order: same per-qubit sequences, same schedule), and the accumulated ZZ phase of an edge is
    applied exactly (diagonal phase on the branch density matrices) just before every non-diagonal op (sx, x,
    conditional x) on one of its qubits, at the op's midpoint.  ZZ commutes with rz, cz, Z-basis measurement and
    dephasing, so nothing else needs a split.  Approximations: the ZZ during a 32 ns 1Q gate is split half before /
    half after the gate; its order with amplitude damping inside an idle gap is not resolved (second order).
  * spectators outside T5 (heavy-hex neighbours of the T5 qubits: $1-$2, $5-$4, $22-$23, $24-$23 for the pinned
    placement): idle in |0> -> no effect in this convention; excited with prob p_th each (residual thermal / previous-
    shot excitation, independent, static for the whole shot) -> a frequency shift zeta_spec on the T5 neighbour.
    Exact mixture over the excitation configurations.
  * measurement-induced dephasing of spectators: at every control measurement each register qubit in md_targets gets
    a phase flip with prob p_md (default: the control's three T5 neighbours; md_far for local 4).
  * control-error spillover ("leakage of control errors to neighbours"), two forms:
      spill_c: incoherent -- every sx / x (also the conditional reset x, in the branches where it acts) on qubit q
               depolarises each T5 neighbour of q with Pauli prob spill_c * p1; every CZ on (a, b) depolarises each T5
               neighbour of a or b (outside the pair) with Pauli prob spill_c * p2 (p1 = 1.5 e1, p2 = 1.25 e2: the
               gate's own Pauli error probabilities in dmsim).
      drive_phase (delta, rad): coherent crosstalk-induced phase -- every sx on q gives rz(delta) on each T5 neighbour
               of q, every x rz(4 delta) (AC-Stark ~ amplitude^2), every CZ on (a, b) rz(delta) on the neighbours of
               a, b outside the pair.  (An off-resonant drive on a detuned neighbour mainly shifts its phase.)
Classical record (dmsim): ca[i] -> bit i, cb[i] -> bit 4+i.  P[u, v] with u = rec & 15, v = rec >> 4, cell = 16u + v.
"""
from __future__ import annotations

import hashlib
import itertools
import json
import math
import os
import sys
from dataclasses import asdict, dataclass, field

sys.dont_write_bytecode = True

import numpy as np  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
LOGS = os.path.join(HERE, "logs")
ROOT = "/Users/topamini/code/양자연구/research"
R6 = os.path.join(ROOT, "r6_m4_redesign")
PHYS_DIR = os.path.join(R6, "kf_gap", "physics")
W8 = os.path.join(R6, "w8_hdirect")
W12AT = os.path.join(R6, "w12_hw_package", "audit_tests")
W13 = os.path.join(R6, "w13_campaign_v4_1")
PY = "/Users/topamini/code/양자연구/.venv/bin/python"

for _p in (PHYS_DIR, W12AT):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import physlib as P  # noqa: E402  (read-only; puts r1_qasm_audit, w8_hdirect, w9_rules3 on sys.path)
import dmsim  # noqa: E402
import w8lib as W8L  # noqa: E402
import hwmodel as HW  # noqa: E402


def sha256_file(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


UPSTREAM_FILES = [
    "kf_gap/physics/physlib.py", "w8_hdirect/compile_hdirect.py", "w8_hdirect/kf_build.py", "w8_hdirect/w8lib.py",
    "w8_hdirect/lib/lib_hdirect_T5_by_table.json", "w12_hw_package/audit_tests/hwmodel.py",
    "w13_campaign_v4_1/campaign_v4_1.json", "w13_campaign_v4_1/protocol/prejob_v41.py",
    "w13_campaign_v4_1/protocol/kfg_v41.py", "w13_campaign_v4_1/protocol/v41sim.py",
    "w13_campaign_v4_1/protocol/v41lib.py", "w9_rules3/rule_s_v3.py", "w9_rules3/prereg_rule_s_v3.json",
]
DMSIM_FILE = os.path.join(ROOT, "r1_qasm_audit", "dmsim.py")


def upstream_hashes():
    h = {rel: sha256_file(os.path.join(R6, rel)) for rel in UPSTREAM_FILES}
    h["../r1_qasm_audit/dmsim.py"] = sha256_file(DMSIM_FILE)
    return h


CAMPAIGN_PATH = os.path.join(W13, "campaign_v4_1.json")
CAMPAIGN_SHA = "ef50bd3bdf0bb0cd68f60a208567c87181887bc99ba0879d20271517f4a56487"


def load_campaign():
    got = sha256_file(CAMPAIGN_PATH)
    if got != CAMPAIGN_SHA:
        raise RuntimeError(f"campaign_v4_1.json sha256 {got} != registered {CAMPAIGN_SHA}")
    with open(CAMPAIGN_PATH) as fh:
        c = json.load(fh)
    for rel in ("w8_hdirect/compile_hdirect.py", "w8_hdirect/kf_build.py", "w8_hdirect/lib/lib_hdirect_T5_by_table.json",
                "w9_rules3/rule_s_v3.py", "w9_rules3/prereg_rule_s_v3.json",
                "w13_campaign_v4_1/protocol/kfg_v41.py", "w13_campaign_v4_1/protocol/prejob_v41.py"):
        if sha256_file(os.path.join(R6, rel)) != c["pins"][rel]:
            raise RuntimeError(f"pinned file changed: {rel}")
    return c, got


# ============================================================================================ layout (T5 on heavy-hex)
N = 5
T5_PHYS = list(W8L.T5_PHYS)              # [2, 3, 4, 16, 23]
CONTROL = int(W8L.CONTROL)               # local 1 = $3
T5_EDGES = sorted(tuple(sorted(e)) for e in W8L.T5_EDGES)   # [(0,1), (1,2), (1,3), (3,4)]
assert T5_PHYS == list(HW.PINNED_PHYS) and CONTROL == HW.CONTROL
NEIGH = {q: sorted({b for a, b in T5_EDGES if a == q} | {a for a, b in T5_EDGES if b == q}) for q in range(N)}


def heavy_hex_spectators(phys=T5_PHYS):
    """External heavy-hex neighbours of each placed qubit (hwmodel.heavy_hex_156, Heron-r2-like construction)."""
    E = HW.heavy_hex_156()
    adj = {}
    for a, b in E:
        adj.setdefault(a, set()).add(b)
        adj.setdefault(b, set()).add(a)
    sp = {}
    for i, p in enumerate(phys):
        sp[i] = sorted(adj[p] - set(phys))
    extra_edges = [(a, b) for a, b in E if a in phys and b in phys and
                   tuple(sorted((phys.index(a), phys.index(b)))) not in T5_EDGES]
    return sp, extra_edges


SPECTATORS, EXTRA_INTERNAL_EDGES = heavy_hex_spectators()
assert not EXTRA_INTERNAL_EDGES, "T5 placement has an unused internal coupler"
N_SPEC = {q: len(v) for q, v in SPECTATORS.items()}   # pinned: {0: 1, 1: 0, 2: 1, 3: 0, 4: 2}


# ============================================================================================ settings
SETTINGS = dict(P.SETTINGS)
for _f in (1.25, 1.75):
    _k = P.SETTINGS["K-median"]
    SETTINGS[f"K-median-x{_f:g}"] = dict(_k, e1=_k["e1"] * _f, e2=_k["e2"] * _f, e_ro=min(0.5, _k["e_ro"] * _f),
                                         T1=_k["T1"] / _f, T2=_k["T2"] / _f)


def noise(setting):
    s = SETTINGS[setting]
    return dmsim.Noise(e1=s["e1"], e2=s["e2"], e_ro=s["e_ro"], T1=s["T1"], T2=s["T2"], t1q=s["t1q"], t2q=s["t2q"],
                       t_meas=s["t_meas"], t_ff=s["t_ff"])


# ============================================================================================ crosstalk parameters
@dataclass
class XT:
    zz_khz: float = 0.0                 # uniform ZZ rate on the 4 internal T5 edges (kHz, signed)
    zz_edges_khz: dict | None = None    # per-edge override {"0-1": kHz, ...}; missing edges -> 0
    zz_spec_khz: float = 0.0            # ZZ rate to each external spectator (kHz)
    p_th: float = 0.0                   # P(external spectator excited for the whole shot), independent
    p_md: float = 0.0                   # phase-flip prob per control measurement on md_targets
    md_targets: tuple = (0, 2, 3)       # the control's T5 neighbours
    p_md_far: float = 0.0               # same for local 4 (not adjacent to the control)
    spill_c: float = 0.0                # incoherent spillover fraction
    drive_phase: float = 0.0            # coherent neighbour phase per sx (rad); x -> 4x, cz -> 1x

    def edge_rates_hz(self):
        r = {}
        for e in T5_EDGES:
            if self.zz_edges_khz is not None:
                r[e] = 1e3 * float(self.zz_edges_khz.get(f"{e[0]}-{e[1]}", 0.0))
            else:
                r[e] = 1e3 * float(self.zz_khz)
        return r

    @property
    def any_dm_extra(self):
        return self.p_md > 0 or self.p_md_far > 0 or self.spill_c > 0 or self.drive_phase != 0

    def to_dict(self):
        return asdict(self)


# ============================================================================================ schedule + ZZ insertion
def _nondiag_qubit(op):
    k = op[0]
    if k in ("sx", "x"):
        return op[1]
    if k == "if" and any(b[0] in ("sx", "x") for b in op[2]):
        return op[2][0][1]
    return None


def schedule(ops, nz):
    """(start, duration) of every op with the dmsim.BranchDM timing rules (per-qubit clocks, CZ syncs its pair,
    measure at the qubit clock, conditional on a fresh bit waits t_ff after the measurement)."""
    time = [0.0] * N
    bit_time = {}
    out = []
    for op in ops:
        k = op[0]
        if k == "rz":
            out.append((time[op[1]], 0.0))
        elif k in ("sx", "x"):
            q = op[1]
            out.append((time[q], nz.t1q))
            time[q] += nz.t1q
        elif k == "cz":
            a, b = op[1], op[2]
            s = max(time[a], time[b])
            out.append((s, nz.t2q))
            time[a] = time[b] = s + nz.t2q
        elif k == "measure":
            q, b = op[1], dmsim.bitpos(op[2])
            s = time[q]
            out.append((s, nz.t_meas))
            time[q] = s + nz.t_meas
            bit_time[b] = time[q]
        elif k == "if":
            b = dmsim.bitpos(op[1])
            qs = {o[1] for o in op[2]}
            assert len(qs) == 1
            q = qs.pop()
            bt = bit_time[b]
            fresh = abs(bt - time[q]) < 1e-15
            s = max(time[q], bt + nz.t_ff) if fresh else time[q] + nz.t_if_old
            d = sum(1 for o in op[2] if o[0] != "rz") * nz.t1q
            out.append((s, d))
            time[q] = s + d
        else:
            raise ValueError(op)
    return out


def time_order(ops, nz):
    sch = schedule(ops, nz)
    order = sorted(range(len(ops)), key=lambda i: (sch[i][0], i))
    return [ops[i] for i in order], [sch[i] for i in order]


def insert_xt(ops, nz, xt: XT, spec_shift_hz=None):
    """Time-ordered op list with ('zz', a, b, phi) and ('zs', q, theta) inserted (phases in rad, applied to |11>
    resp. |1>).  spec_shift_hz: {local q: Hz} static frequency shift from excited external spectators."""
    rates = xt.edge_rates_hz() if xt is not None else {e: 0.0 for e in T5_EDGES}
    shift = {q: float(v) for q, v in (spec_shift_hz or {}).items() if v}
    ops_t, sch_t = time_order(ops, nz)
    if not any(rates.values()) and not shift:
        return ops_t
    cz_iv = {e: [] for e in T5_EDGES}
    for op, (s, d) in zip(ops_t, sch_t):
        if op[0] == "cz":
            cz_iv[tuple(sorted(op[1:3]))].append((s, s + d))
    s_e = {e: 0.0 for e in T5_EDGES}
    s_q = {q: 0.0 for q in shift}
    out = []
    for op, (s, d) in zip(ops_t, sch_t):
        q = _nondiag_qubit(op)
        if q is not None:
            tm = s + 0.5 * d
            for e in T5_EDGES:
                if q in e and rates[e] != 0.0:
                    t0 = s_e[e]
                    if tm > t0:
                        excl = sum(max(0.0, min(b, tm) - max(a, t0)) for a, b in cz_iv[e])
                        dt = (tm - t0) - excl
                        if dt > 0:
                            out.append(("zz", e[0], e[1], 2 * math.pi * rates[e] * dt))
                        s_e[e] = tm
            if q in shift and tm > s_q[q]:
                out.append(("zs", q, 2 * math.pi * shift[q] * (tm - s_q[q])))
                s_q[q] = tm
        out.append(op)
    return out


# ============================================================================================ simulator
IDX32 = np.arange(32)


def _rz_sop(theta):
    return dmsim.unitary_sop_1q(np.diag([1.0, np.exp(1j * theta)]).astype(complex))


def _zflip_sop(p):
    return P._sop1([math.sqrt(1 - p) * np.eye(2), math.sqrt(p) * np.diag([1.0, -1.0])])


class XtBranchDM(P.PhysBranchDM):
    """PhysBranchDM + ZZ / spectator ops ('zz', 'zs') + md dephasing + control-error spillover.  Feed it the output
    of insert_xt (time-ordered).  Leakage (physlib pL_*) is not combined with the crosstalk mechanisms here."""

    def __init__(self, noise, extra=None, xt: XT | None = None):
        super().__init__(noise, extra)
        self.xt = xt or XT()
        if self.x.leak_on and (self.xt.any_dm_extra or any(self.xt.edge_rates_hz().values())):
            raise NotImplementedError("leakage + crosstalk not combined in this track")
        xt = self.xt
        self.SP1 = dmsim.dep1_sop(min(1.0, xt.spill_c * self.p1)) if xt.spill_c > 0 else None
        self.SP2 = dmsim.dep1_sop(min(1.0, xt.spill_c * self.p2)) if xt.spill_c > 0 else None
        self.DSX = _rz_sop(xt.drive_phase) if xt.drive_phase != 0 else None
        self.DX = _rz_sop(4 * xt.drive_phase) if xt.drive_phase != 0 else None
        self.DCZ = _rz_sop(xt.drive_phase) if xt.drive_phase != 0 else None
        self.MD = _zflip_sop(xt.p_md) if xt.p_md > 0 else None
        self.MDF = _zflip_sop(xt.p_md_far) if xt.p_md_far > 0 else None
        self.stats.update(n_zz=0, zz_phase=0.0)

    # -------------------------------------------------------------- neighbour channels
    def _nb_channels(self, kind):
        S = dmsim.ID1
        if kind == "sx":
            if self.SP1 is not None:
                S = dmsim.compose1(self.SP1, S)
            if self.DSX is not None:
                S = dmsim.compose1(self.DSX, S)
        elif kind == "x":
            if self.SP1 is not None:
                S = dmsim.compose1(self.SP1, S)
            if self.DX is not None:
                S = dmsim.compose1(self.DX, S)
        elif kind == "cz":
            if self.SP2 is not None:
                S = dmsim.compose1(self.SP2, S)
            if self.DCZ is not None:
                S = dmsim.compose1(self.DCZ, S)
        return None if S is dmsim.ID1 else S

    def gate1(self, op):
        super().gate1(op)
        if op[0] in ("sx", "x"):
            S = self._nb_channels(op[0])
            if S is not None:
                for r in NEIGH[op[1]]:
                    self.pend[r] = dmsim.compose1(S, self.pend[r])

    def cz(self, a, b):
        super().cz(a, b)
        S = self._nb_channels("cz")
        if S is not None:
            for r in sorted((set(NEIGH[a]) | set(NEIGH[b])) - {a, b}):
                self.pend[r] = dmsim.compose1(S, self.pend[r])

    def measure(self, q, b):
        super().measure(q, b)
        if self.MD is not None:
            for r in self.xt.md_targets:
                self.pend[r] = dmsim.compose1(self.MD, self.pend[r])
        if self.MDF is not None:
            for r in range(N):
                if r != q and r not in self.xt.md_targets:
                    self.pend[r] = dmsim.compose1(self.MDF, self.pend[r])

    def cond(self, b, body):
        super().cond(b, body)
        kinds = [o[0] for o in body if o[0] in ("sx", "x")]
        if not kinds:
            return
        q = body[0][1]
        S = None
        for k in kinds:
            Sk = self._nb_channels(k)
            if Sk is not None:
                S = Sk if S is None else dmsim.compose1(Sk, S)
        if S is None:
            return
        m = ((self.rec >> b) & 1) == 1
        if not m.any():
            return
        for r in NEIGH[q]:
            self.flush(r)
            self.R[m] = self._apply1(self.R[m], S, r)

    # -------------------------------------------------------------- ZZ
    def zz(self, a, b, phi):
        self.flush(a)
        self.flush(b)
        n = ((IDX32 >> a) & 1) & ((IDX32 >> b) & 1)
        ph = np.exp(-1j * phi * n)
        M = ph[:, None] * ph.conj()[None, :]
        B = self.R.shape[0]
        self.R = (self.R.reshape(B, 32, 32) * M[None]).reshape(self.R.shape)
        self.stats["n_zz"] += 1
        self.stats["zz_phase"] += abs(phi)

    def zs(self, q, theta):
        # spectator-induced frequency shift: phase exp(-i theta) on |1>_q (same sign convention as zz)
        self.pend[q] = dmsim.compose1(_rz_sop(-theta), self.pend[q])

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
            elif k == "zz":
                self.zz(op[1], op[2], op[3])
            elif k == "zs":
                self.zs(op[1], op[2])
            else:
                raise ValueError(op)
        for q in range(N):
            self.flush(q)
        return self


# ============================================================================================ laws
def spectator_configs(xt: XT, tol=0.0):
    """[(weight, {local q: Hz})] over excitation configurations of the external spectators."""
    if xt is None or xt.p_th <= 0 or xt.zz_spec_khz == 0:
        return [(1.0, {})]
    qs = [q for q in range(N) if N_SPEC[q] > 0]
    out = []
    for ns in itertools.product(*[range(N_SPEC[q] + 1) for q in qs]):
        w = 1.0
        for q, n in zip(qs, ns):
            w *= math.comb(N_SPEC[q], n) * xt.p_th ** n * (1 - xt.p_th) ** (N_SPEC[q] - n)
        if w > tol:
            out.append((w, {q: n * 1e3 * xt.zz_spec_khz for q, n in zip(qs, ns) if n}))
    return out


def law256(ops, setting, xt: XT | None = None, extra=None, nz=None):
    nz = nz or noise(setting)
    tot = np.zeros(256)
    for w, sh in spectator_configs(xt):
        ops2 = insert_xt(ops, nz, xt, sh)
        sim = XtBranchDM(nz, extra, xt).run_ops(ops2)
        tot += w * sim.probs256()
    return tot


def law(ops, setting, xt=None, extra=None):
    return P.p256_to_uv(law256(ops, setting, xt, extra))


# ============================================================================================ circuits (key-indexed)
KEYS = list(range(1, 11))
CAL_IDS = ["CALA", "CALB", "CALC", "CALD"]
PRE_IDS = ["KF0", "CALZ", "CALT", "CALZXT"]


def circuits(c=None):
    """Key-indexed circuits: 'd1'..'d10' (targets = KAT circuits for d = 2, 3; compiled from Q = [d]G by the pinned
    coordinate-only compiler), 'KF', CAL canaries (pinned QASM), pre-job circuits (pinned QASM)."""
    if c is None:
        c, _ = load_campaign()
    out = {f"d{d}": P.target_ops(d) for d in KEYS}
    out["KF"] = P.kf_ops("KF")
    for cid in CAL_IDS:
        rel = c["calibration"]["circuits"][cid]
        path = os.path.join(R6, rel)
        if sha256_file(path) != c["pins"][rel]:
            raise RuntimeError("CAL circuit hash")
        out[cid] = W8L.load_qasm_ops(path)[0]
    for p in c["calibration_prejob"]["pubs"]:
        path = os.path.join(R6, p["circuit"])
        if sha256_file(path) != p["sha256"]:
            raise RuntimeError("pre-job circuit hash")
        out[p["id"]] = W8L.load_qasm_ops(path)[0]
    return out


# ============================================================================================ rule S quantities
_RS = {}


def rule():
    if "rs" not in _RS:
        rs, S3 = P.import_rule()
        _RS["rs"] = rs
    return _RS["rs"]


def ideal_law(d):
    import rule_s_v3 as S3
    return np.asarray(S3.ideal_joint(d, 4, 4), float).ravel()


def margins(law_by_key):
    """class (ii) margin of every target key: min_{j != d} E_Q[f_d - f_j]; f-maximiser; wrong-key advantage."""
    rs = rule()
    out = {}
    for d in KEYS:
        Pd = np.asarray(law_by_key[f"d{d}"], float).ravel()
        Pd = Pd / Pd.sum()
        Ef = rs.f @ Pd
        m = min(Ef[d - 1] - Ef[j - 1] for j in KEYS if j != d)
        jmin = min((j for j in KEYS if j != d), key=lambda j: Ef[d - 1] - Ef[j - 1])
        adv, kadv = P.key_advantage(rs, Pd)
        out[d] = dict(margin=float(m), closest_competitor=int(jmin), f_maximiser=int(np.argmax(Ef)) + 1,
                      best_key_advantage=float(adv), best_key=int(kadv),
                      tvd_ideal=float(0.5 * np.abs(Pd - ideal_law(d)).sum()))
    return out


def mi(P2):
    return P.mi(P2)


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
