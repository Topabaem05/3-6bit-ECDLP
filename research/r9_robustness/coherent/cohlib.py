"""cohlib.py -- r9 robustness / TRACK coherent: shared library (simulation only; nothing is submitted anywhere).

Coherent (unitary) error channels added to the R1 exact branch density-matrix simulator dmsim.BranchDM (read-only
import, sha256 pinned below), on top of (or without) the SPEC section 6 incoherent model:

  OR  systematic over/under-rotation of every physical 1Q pulse, in the pulse's own (virtual-Z) frame:
        sx -> Rx(eps_sx) . SX,  x -> Rx(eps_x) . X   (Rx rotations about the same axis commute, so this is
        Rx(pi/2 + eps_sx) and Rx(pi + eps_x) up to a global phase).  Main model 'amplitude': eps_x = 2 eps_sx (one
        amplitude miscalibration scales both pulses); variant 'equal': eps_x = eps_sx.  Applies to every qubit and
        to the pulses inside conditional bodies (the conditional reset X).  rz stays virtual and exact.
  CP  coherent CZ conditional-phase error: CZ -> diag(1, 1, 1, -e^{i phi}) on every CZ (all edges).
  RB  readout-basis misalignment: every measurement projects onto the tilted basis R|0>, R|1> with
        R = exp(-i theta/2 n.sigma), n = y (main) or x (variant), i.e.  rho -> R P_m R^dag rho R P_m R^dag:
        apply R^dag, project in Z (+ the SPEC assignment flip of the RECORD with prob e_ro), apply R.  The
        post-measurement state is the tilted eigenstate, so the conditional reset leaves sin^2(theta/2) residue.
The incoherent part (depolarising after sx/x/cz, T1/T2 during gates and idles, record flips, feed-forward
latency) is exactly dmsim's.  With all coherent parameters 0 the class reproduces dmsim.BranchDM bit for bit
(c0_selftest.py).

Circuits (all built here, keyed by key, never by a delivered file ID):
  targets / KATs  compile_hdirect.compile_public(7, 2, 6, G, Q = [d]G) for d = 1..10 (the KAT for k uses the target
                  ops of key k: w8 s1 reports kat_ops_equal_target_of_same_key = True)
  KF              kf_build.build_kf()  (delivered variant phi_a = 0, phi_b = 1/32)
  CALA..CALD      registered QASM files (w7 / w11 circuits)
  pre-job         KF0, CALZ, CALT, CALZXT registered QASM files (w13 protocol/circuits)
This module never reads a referee_sealed/ directory and never writes a file-ID -> key pairing.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import sys

sys.dont_write_bytecode = True

import numpy as np  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
RESEARCH = os.path.dirname(os.path.dirname(HERE))
R6 = os.path.join(RESEARCH, "r6_m4_redesign")
R1 = os.path.join(RESEARCH, "r1_qasm_audit")
W8 = os.path.join(R6, "w8_hdirect")
W13 = os.path.join(R6, "w13_campaign_v4_1")
W13P = os.path.join(W13, "protocol")
OUT = os.path.join(HERE, "out")
LAWS = os.path.join(HERE, "laws")
LOGS = os.path.join(HERE, "logs")
PY = "/Users/topamini/code/양자연구/.venv/bin/python"

CAMPAIGN = os.path.join(W13, "campaign_v4_1.json")
CAMPAIGN_SHA = "ef50bd3bdf0bb0cd68f60a208567c87181887bc99ba0879d20271517f4a56487"

# every upstream file this track reads or imports (read-only), sha256 checked at import
PINS = {
    "r1_qasm_audit/dmsim.py": None,
    "r1_qasm_audit/r1lib.py": None,
    "r6_m4_redesign/w8_hdirect/compile_hdirect.py": None,
    "r6_m4_redesign/w8_hdirect/lib/lib_hdirect_T5_by_table.json":
        "0b67e786543747f25f43b86ca943d74587df5860f6bf220a226db80a925687ae",
    "r6_m4_redesign/w8_hdirect/kf_build.py": None,
    "r6_m4_redesign/w8_hdirect/w8lib.py": None,
    "r6_m4_redesign/w13_campaign_v4_1/campaign_v4_1.json": CAMPAIGN_SHA,
    "r6_m4_redesign/w13_campaign_v4_1/protocol/kfg_v41.py":
        "e4ecfae1323be93f14a5a6fd6ff7c09e3f59ed3bb15d6ede5c091351c2dd14f4",
    "r6_m4_redesign/w13_campaign_v4_1/protocol/prejob_v41.py":
        "d015a0e3f9e457e6f5e230f85dfd96757e2db9b7ec84498d32bd28d7c37365d1",
    "r6_m4_redesign/w13_campaign_v4_1/protocol/v41sim.py": None,
    "r6_m4_redesign/w13_campaign_v4_1/protocol/v41lib.py": None,
    "r6_m4_redesign/w11_campaign_v4/w11sim.py": "0cfbbbbfc5c53286e877ff6464f3d4ad042f4051cfa6938050277ba4957dc65f",
    "r6_m4_redesign/w11_campaign_v4/w11lib.py": "5ef77289c6686f3fc391c01cd8d1174872683e01f4c00a652b3376b4ab8ca7a7",
    "r6_m4_redesign/w9_rules3/rule_s_v3.py": "b1f699dd1fc60b7bbaa7f4c7d4dc9dab6710a6f695962893c754b7a385672fc9",
    "r6_m4_redesign/w9_rules3/prereg_rule_s_v3.json":
        "f579e5e86a787014c5846b6491b0872a82f5faac54503eede167866f5a7d297d",
    "r6_m4_redesign/w7_campaign/circuits/CALA.qasm": None,
    "r6_m4_redesign/w7_campaign/circuits/CALB.qasm": None,
    "r6_m4_redesign/w11_campaign_v4/circuits/CALC.qasm": None,
    "r6_m4_redesign/w11_campaign_v4/circuits/CALD.qasm": None,
    "r6_m4_redesign/w13_campaign_v4_1/protocol/circuits/KF0.qasm":
        "f7249580f8330e9380267aad2c32c7f6871c05567e095587826d4aeab4444670",
    "r6_m4_redesign/w13_campaign_v4_1/protocol/circuits/CALZ.qasm":
        "3d92ebffd26174add3a323e06a60f9bdcb24b8a92e3979360d77b69d8bded0a3",
    "r6_m4_redesign/w13_campaign_v4_1/protocol/circuits/CALT.qasm":
        "cc67fc256fce2c7c8a4ce0fba3c471392c541910ec4c13727fe12e3d8b5c3dd4",
    "r6_m4_redesign/w13_campaign_v4_1/protocol/circuits/CALZXT.qasm":
        "06512821a17daa5e83cac49b5e3e58a022981c7b5c06de550eb4bfc6903b41a0",
}


def sha256_file(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def upstream_hashes():
    """sha256 of every upstream file used; raises if a file with a registered hash differs."""
    got = {}
    for rel, want in PINS.items():
        s = sha256_file(os.path.join(RESEARCH, rel))
        if want is not None and s != want:
            raise RuntimeError(f"upstream file changed: {rel} {s} != {want}")
        got[rel] = s
    return got


UPSTREAM = upstream_hashes()
for _p in (R1, W8):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import dmsim  # noqa: E402
import r1lib  # noqa: E402
import compile_hdirect as CH  # noqa: E402
import kf_build as KB  # noqa: E402
import w8lib as W8L  # noqa: E402

KEYS = list(range(1, 11))
KAT_KEYS = [2, 3]
CAL_IDS = ["CALA", "CALB", "CALC", "CALD"]
PRE_IDS = ["KF0", "CALZ", "CALT", "CALZXT"]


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


# ============================================================================================ 1Q / 2Q matrices
def rx(t):
    c, s = math.cos(t / 2), math.sin(t / 2)
    return np.array([[c, -1j * s], [-1j * s, c]], dtype=complex)


def ry(t):
    c, s = math.cos(t / 2), math.sin(t / 2)
    return np.array([[c, -s], [s, c]], dtype=complex)


def cp_sop(phi):
    return dmsim.sop_from_kraus_2q([np.diag([1, 1, 1, -np.exp(1j * phi)]).astype(complex)])


# ============================================================================================ coherent dmsim
class CohBranchDM(dmsim.BranchDM):
    """dmsim.BranchDM + coherent errors (module docstring).  eps_sx, eps_x, phi_cz, theta_ro in radians."""

    def __init__(self, noise, eps_sx=0.0, eps_x=0.0, phi_cz=0.0, theta_ro=0.0, ro_axis="y"):
        super().__init__(noise)
        self.eps_sx, self.eps_x, self.phi_cz, self.theta_ro = float(eps_sx), float(eps_x), float(phi_cz), float(theta_ro)
        if self.phi_cz != 0.0:
            self.CZN = dmsim.compose2(dmsim.compose2(dmsim.kron_sop(self.RL2, self.RL2), self.D2), cp_sop(self.phi_cz))
        if self.theta_ro != 0.0:
            R = ry(self.theta_ro) if ro_axis == "y" else rx(self.theta_ro)
            self.RO_PRE = dmsim.unitary_sop_1q(R.conj().T)
            self.RO_POST = dmsim.unitary_sop_1q(R)

    def _U(self, op):
        U = r1lib.op_matrix_1q(op)
        if op[0] == "sx" and self.eps_sx != 0.0:
            U = rx(self.eps_sx) @ U
        elif op[0] == "x" and self.eps_x != 0.0:
            U = rx(self.eps_x) @ U
        return U

    def gate1(self, op):                                   # = dmsim.BranchDM.gate1 with the erroneous matrix
        q = op[1]
        S = dmsim.unitary_sop_1q(self._U(op))
        if op[0] == "rz":
            self.pend[q] = dmsim.compose1(S, self.pend[q])
            return
        S = dmsim.compose1(self.RL1, dmsim.compose1(self.D1, S))
        self.pend[q] = dmsim.compose1(S, self.pend[q])
        self.time[q] += self.nz.t1q
        self.stats["n1q"] += 1

    def cond(self, b, body):                               # = dmsim.BranchDM.cond with the erroneous matrices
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
            S = dmsim.unitary_sop_1q(self._U(op))
            if op[0] != "rz":
                S = dmsim.compose1(self.RL1, dmsim.compose1(self.D1, S))
                dur += self.nz.t1q
            S_body = dmsim.compose1(S, S_body)
        S_idle = self.relax(dur)
        m = ((self.rec >> b) & 1) == 1
        if m.any():
            self.R[m] = self._apply1(self.R[m], S_body, q)
        if (~m).any() and dur > 0:
            self.R[~m] = self._apply1(self.R[~m], S_idle, q)
        self.time[q] = t0 + dur

    def measure(self, q, b):
        if self.theta_ro != 0.0:
            self.pend[q] = dmsim.compose1(self.RO_PRE, self.pend[q])
        super().measure(q, b)                               # flushes pend[q] first, then projects (+ record flip)
        if self.theta_ro != 0.0:
            self.pend[q] = self.RO_POST.copy()


# ============================================================================================ noise settings
ZERO = dict(e1=0.0, e2=0.0, e_ro=0.0, T1=None, T2=None, t1q=32e-9, t2q=68e-9, t_meas=0.6e-6, t_ff=0.6e-6)


def noise_of(base):
    """base: 'none' (pure coherent) or a SPEC setting name of w8lib.SETTINGS (K-median, K-median-x1.5, ...)."""
    if base == "none":
        return dmsim.Noise(**ZERO)
    if ":" in base:                                         # '<setting>:k=v,k=v' single-parameter overrides
        name, mods = base.split(":", 1)
        nz = noise_of(name)
        for kv in mods.split(","):
            k, v = kv.split("=")
            if k not in ("e1", "e2", "e_ro"):
                raise ValueError(base)
            setattr(nz, k, float(v))
        return nz
    if base in W8L.SETTINGS:
        return W8L.dm_noise(base)
    if base.startswith("K-median-x"):                      # same rule as w8lib: e1, e2, e_ro x f (e_ro <= 0.5), T / f
        f = float(base[len("K-median-x"):])
        s = dict(W8L.SETTINGS["K-median"])
        return dmsim.Noise(e1=s["e1"] * f, e2=s["e2"] * f, e_ro=min(0.5, s["e_ro"] * f), T1=s["T1"] / f,
                           T2=s["T2"] / f, t1q=s["t1q"], t2q=s["t2q"], t_meas=s["t_meas"], t_ff=s["t_ff"])
    raise ValueError(base)


def coh_params(spec):
    """spec: dict(base, kind in {none, OR, ORe, CP, RB, RBx, ALL}, ...).  Returns CohBranchDM keyword arguments."""
    k = spec.get("kind", "none")
    kw = dict(eps_sx=0.0, eps_x=0.0, phi_cz=0.0, theta_ro=0.0, ro_axis="y")
    if k in ("OR", "ALL"):
        kw["eps_sx"] = float(spec["eps"])
        kw["eps_x"] = 2.0 * float(spec["eps"])
    if k == "ORe":
        kw["eps_sx"] = kw["eps_x"] = float(spec["eps"])
    if k in ("CP", "ALL"):
        kw["phi_cz"] = float(spec["phi"])
    if k in ("RB", "RBx", "ALL"):
        kw["theta_ro"] = float(spec["theta"])
        kw["ro_axis"] = "x" if k == "RBx" else "y"
    return kw


def spec_tag(spec):
    k = spec.get("kind", "none")
    parts = [spec["base"], k]
    for f in ("eps", "phi", "theta"):
        if f in spec:
            parts.append(f"{f}={float(spec[f]):+.5f}")
    return "|".join(parts)


# ============================================================================================ circuits
_CIRC = {}


def qasm_ops(rel):
    ops, _ = W8L.load_qasm_ops(os.path.join(R6, rel))
    return ops


CAL_FILES = {"CALA": "w7_campaign/circuits/CALA.qasm", "CALB": "w7_campaign/circuits/CALB.qasm",
             "CALC": "w11_campaign_v4/circuits/CALC.qasm", "CALD": "w11_campaign_v4/circuits/CALD.qasm"}
PRE_FILES = {p: f"w13_campaign_v4_1/protocol/circuits/{p}.qasm" for p in PRE_IDS}


def circuits():
    """name -> ops.  Names: 'd1'..'d10' (target / KAT ops of that key), 'KF', CALA..CALD, KF0, CALZ, CALT, CALZXT."""
    if not _CIRC:
        G = W8L.G
        for d in KEYS:
            Q = W8L.v_mul(d, G)                              # referee-side EC arithmetic (simulation)
            _CIRC[f"d{d}"] = CH.compile_public(W8L.P_MOD, W8L.A_COEF, W8L.B_COEF, G, Q)["ops"]
        _CIRC["KF"] = KB.build_kf()[0]
        for nm, rel in CAL_FILES.items():
            _CIRC[nm] = qasm_ops(rel)
        for nm, rel in PRE_FILES.items():
            _CIRC[nm] = qasm_ops(rel)
    return _CIRC


CIRCUIT_NAMES = [f"d{d}" for d in KEYS] + ["KF"] + CAL_IDS + PRE_IDS


def law(ops, spec):
    """Exact 256-cell law (index x = 16 u + v) of ops under spec (CohBranchDM)."""
    sim = CohBranchDM(noise_of(spec["base"]), **coh_params(spec)).run_ops(ops)
    P = W8L.p256_to_uv(sim.probs256()).ravel()
    return P, max(sim.time)


def law_file(spec):
    return os.path.join(LAWS, hashlib.sha256(spec_tag(spec).encode()).hexdigest()[:20] + ".npz")


def load_laws(spec):
    """dict name -> 256 law for all circuits of a scenario point (cached in laws/<hash>.npz with its tag)."""
    z = np.load(law_file(spec))
    if str(z["tag"]) != spec_tag(spec):
        raise RuntimeError("law file tag mismatch")
    return {n: np.asarray(z[n], float) for n in CIRCUIT_NAMES}


def get_laws(spec, recompute=False):
    """Compute (or load) the 19 exact laws of a scenario point; also returns per-circuit durations (s)."""
    f = law_file(spec)
    if os.path.exists(f) and not recompute:
        return load_laws(spec)
    circ = circuits()
    laws, durs = {}, {}
    for n in CIRCUIT_NAMES:
        P, dur = law(circ[n], spec)
        if abs(P.sum() - 1) > 1e-9 or P.min() < -1e-12:
            raise RuntimeError(f"law not normalised: {n} {spec_tag(spec)}")
        laws[n] = P
        durs[n] = dur
    os.makedirs(LAWS, exist_ok=True)
    tmp = f + ".tmp.npz"
    np.savez_compressed(tmp, tag=np.array(spec_tag(spec)), **laws)
    os.replace(tmp, f)
    return laws


def norm(P):
    P = np.clip(np.asarray(P, float).ravel(), 0, None)
    return P / P.sum()


def tvd(a, b):
    return 0.5 * float(np.abs(norm(a) - norm(b)).sum())


def ideal_law(d):
    return norm(W8L.fejer_joint(d))


# ============================================================================================ statistics
def clopper_pearson(k, n, conf=0.95):
    from scipy.stats import beta
    a = 1 - conf
    lo = 0.0 if k == 0 else float(beta.ppf(a / 2, k, n - k + 1))
    hi = 1.0 if k == n else float(beta.ppf(1 - a / 2, k + 1, n - k))
    return [lo, hi]


def upper95_one_sided(k, n):
    """One-sided 95 % Clopper-Pearson upper bound (k = 0: 1 - 0.05^(1/n))."""
    from scipy.stats import beta
    if k >= n:
        return 1.0
    return float(beta.ppf(0.95, k + 1, n - k))


def poisson_upper95(k):
    """One-sided 95 % upper bound of a Poisson mean given k events (Garwood)."""
    from scipy.stats import chi2
    return float(chi2.ppf(0.95, 2 * (k + 1)) / 2.0)
