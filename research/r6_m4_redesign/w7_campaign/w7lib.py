"""w7lib.py -- R6/W7: campaign v3 helpers (single source of the pre-registered protocol constants and decision logic).

Design (MILESTONE decision): L-direct / T5 / (4,4), the 12 files delivered by W6b (w6_ldirect/qasm, ops; 10 targets
L01..L10 + 2 KATs LK1, LK2).  Certification: rule S (W6a, frozen prereg_rule_s.json v2, sha256 d1dcf0c4...).
Rule R (W2) is computed as a diagnostic only.

Everything here is read-only use of other tracks (sys.path imports; no file of another track is written):
  W6a rule_s.py (RuleS, sample_split), W2 decoder.py (ideal_joint, decode_batch eta, inverse_mod, decode),
  R1 dmsim.py (exact branch DM), W6b compile_strict.py (emit_qasm3 / compile_public), w6lib.py (settings, to_ops).

Nothing here submits anything to IBM or needs credentials.
"""
from __future__ import annotations

import base64
import hashlib
import json
import math
import os
import sys

import numpy as np

ROOT = "/Users/topamini/code/양자연구/research"
R6 = os.path.join(ROOT, "r6_m4_redesign")
HERE = os.path.join(R6, "w7_campaign")
W6A = os.path.join(R6, "w6_rigorous")
W6B = os.path.join(R6, "w6_ldirect")
W5 = os.path.join(R6, "w5_campaign")
W4 = os.path.join(R6, "w4_eval")
W2 = os.path.join(R6, "w2_decoder")
R1 = os.path.join(ROOT, "r1_qasm_audit")
OUT = os.path.join(HERE, "out")
for _p in (W6A, W2, R1, W6B):
    if _p not in sys.path:
        sys.path.append(_p)
import rule_s as S  # noqa: E402  (W6a, read-only)
import decoder as D  # noqa: E402  (W2, read-only)
import dmsim  # noqa: E402  (R1, read-only)

# ===================================================================================== frozen inputs (hashes)
PREREG_PATH = os.path.join(W6A, "prereg_rule_s.json")
PREREG_SHA256 = "d1dcf0c489c1d350adbe31343c98b2a3766078413db82e9d5dd5a7a2c4b06e23"
RULE_S_PY = os.path.join(W6A, "rule_s.py")
DECODER_PY = os.path.join(W2, "decoder.py")
DECODER_SHA256 = "55ac402a61a0b7f0be34cde0ab0d1beeab1404d94a107c193f313069505dad96"
W6A_S7 = os.path.join(W6A, "out", "s7_recommend.json")
W6B_MANIFEST = os.path.join(W6B, "qasm", "manifest.json")
W6B_ANALYST_VIEW = os.path.join(W6B, "analyst_view.json")
W6B_SEALED_DEFAULT = os.path.join(W6B, "referee_sealed", "sealed_manifest.json")   # referee only; never opened here
W6B_LAWS = os.path.join(W6B, "out", "laws_dmsim.npz")
W6B_LAWS_META = os.path.join(W6B, "out", "s4_laws.json")
SIM_TRUTH = os.path.join(HERE, "referee_sim", "sim_truth.json")   # derived by s0 from NOISELESS simulation (referee side)

DESIGN = "L-direct/T5/(4,4)"
MA = MB = 4
NCELL = 256
T5_PHYS = [2, 3, 4, 16, 23]
T5_EDGES = [(0, 1), (1, 2), (1, 3), (3, 4)]
CONTROL_LOCAL = 1
SCENARIOS = ["K-median", "K-layered", "K-good", "K-slow", "K-mcm3", "K-mcm5",
             "K-median-x1.5", "K-median-x2", "K-median-x2.5"]

# ===================================================================================== pre-registered protocol v3
N_PROBE = {"P1": 100, "P2": 8192, "P3": 100}
N_KAT = 8192                # Job A: per KAT (W6a eta_hat table was built for N_KAT = 8,192)
N_A2 = 16384                # Job A': per KAT, fresh data, once, only if a KAT is NOT_CERTIFIED without alarm
N_CAL_A = 8192              # Job A: MCM readout calibration + bit-order canary, per circuit (CALA, CALB)
N_CAL_B = 2048              # Job B: drift monitor + canary, per circuit (CALA, CALB)
CAL_CYCLES = 8              # MCM + conditional-X reset cycles per calibration shot (same pattern as the campaign)
NT_GRID = [4096, 6144, 8192, 10240, 12288, 16384, 20480, 24576, 32768, 40960, 49152, 65536]   # W6a grid
NT_FACTOR = 1.15            # W6a: N_T >= 1.15 * N99_fit(eta_hat - 2 sd)
NT_SD_MULT = 2.0
N_CAP_STATIC = 40960        # largest N_T allowed by criterion E in all four budget variants (s2_budget.py)
C_MAX_NT = 8192             # Job C (diagnostic only) is allowed only if N_T <= 8,192 and the budget guard allows it
ETA_AGG = "mean"            # eta_hat fed to the table = mean of the two KAT eta_hat (matches W6a's power-law fit)
BUDGET_S = 600.0
E_LIMIT_S = 480.0
BUDGET_SAFETY = 1.15        # dynamic guard: projected remaining worst-case cost x 1.15 must fit
BASE = dict(rep=250e-6, ovh=2.0, dur="base")       # R5 model (ASSUMPTION)
PESS = dict(rep=500e-6, ovh=5.0, dur="pess")       # pessimistic: K-slow + branch latency on every old-bit conditional


def _w6a_table():
    s7 = json.load(open(W6A_S7))
    rows = sorted((r["eta_kat_mean"], r["eta_kat_sd"]) for r in s7["scenario_rows"])
    return float(s7["powerlaw"]["p"]), float(s7["powerlaw"]["A"]), [e for e, _ in rows], [s for _, s in rows], s7["table"]


NT_P, NT_A, SD_ETA, SD_VAL, W6A_TABLE = _w6a_table()


def rule_NT(eta_hat, cap=N_CAP_STATIC):
    """W6a eta_hat -> N table (pre-registered there, before any data): smallest grid value >= 1.15 * A * lcb^p,
    lcb = eta_hat - 2 sd(eta_hat), sd interpolated over W6a's scenario rows (N_KAT = 8,192).  Returns (N_T or None,
    info).  None = STOP (lcb <= 0, beyond the grid, or above the budget cap)."""
    eta_hat = float(eta_hat)
    sd = float(np.interp(eta_hat, SD_ETA, SD_VAL))
    lcb = eta_hat - NT_SD_MULT * sd
    info = dict(eta_hat=eta_hat, sd=sd, eta_lcb=lcb)
    if not (lcb > 0 and math.isfinite(lcb)):
        return None, dict(info, reason="eta_lcb <= 0")
    need = NT_FACTOR * NT_A * lcb ** NT_P
    info["N99_fit_x1.15"] = need
    n = next((g for g in NT_GRID if g >= need), None)
    if n is None:
        return None, dict(info, reason="needs N_T > 65,536 (W6a table STOP)")
    if n > cap:
        return None, dict(info, reason=f"needs N_T = {n} > budget cap {cap}", N_T_uncapped=n)
    return n, info


# ===================================================================================== rule S (frozen)
_RS = None


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        h.update(fh.read())
    return h.hexdigest()


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def dumpj(obj, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as fh:
        json.dump(obj, fh, indent=1, default=_jdefault, ensure_ascii=False)


def _jdefault(o):
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, (set, tuple)):
        return list(o)
    return str(o)


def rule_s():
    """The frozen rule S for the milestone design.  Refuses to run if the pre-registration file changed."""
    global _RS
    if _RS is None:
        sha = sha256_file(PREREG_PATH)
        if sha != PREREG_SHA256:
            raise RuntimeError(f"prereg_rule_s.json sha256 {sha} != frozen {PREREG_SHA256}: rule changed, re-register")
        _RS = S.RuleS(PREREG_PATH, MA, MB, design=DESIGN)
    return _RS


def eta_hat_batch(counts, keys):
    """W2 profile eta (product-of-marginals background) of candidate `keys` (T,) for tables counts (T,16,16).
    This is the eta_hat that W6a's table was built on (D.decode_batch 'eta')."""
    c = np.asarray(counts).reshape(-1, 1 << MA, 1 << MB)
    dec = D.decode_batch(c, MA, MB)
    keys = np.asarray(keys).reshape(-1)
    eta = np.asarray(dec["eta"])[np.arange(len(c)), keys - 1]
    return eta, dec


# ===================================================================================== per-shot data handling
def cells_from_registers(ca_vals, cb_vals):
    """Per-shot join by register NAME: cell x = 16 u + v with u = ca integer (LSB = ca[0]), v = cb integer."""
    a = np.asarray(ca_vals, dtype=np.int64)
    b = np.asarray(cb_vals, dtype=np.int64)
    if a.shape != b.shape:
        raise ValueError("ca and cb have different shot counts: shots must be joined per shot")
    if (a >> MA).any() or (b >> MB).any():
        raise ValueError("record value outside (m_a, m_b): register-mapping error")
    return a * (1 << MB) + b


def bitarray_ints(ba):
    """qiskit BitArray (shape (), num_shots rows) -> per-shot integers in ROW order.  BitArray packs bits big-endian
    over the last axis (first byte most significant); the integer equals int(get_bitstrings()[t], 2), i.e.
    sum_i reg[i] 2^i (LSB = reg[0])."""
    arr = np.asarray(ba.array)
    if arr.ndim != 2:
        raise ValueError(f"expected a 0-d PUB (array shape (shots, bytes)); got {arr.shape}")
    vals = np.zeros(arr.shape[0], dtype=np.int64)
    for j in range(arr.shape[1]):
        vals = (vals << 8) | arr[:, j].astype(np.int64)
    return vals


def cells_to_b64(cells):
    c = np.asarray(cells, dtype=np.int64)
    if c.min() < 0 or c.max() > 255:
        raise ValueError("cells must be 0..255")
    raw = c.astype(np.uint8).tobytes()
    return base64.b64encode(raw).decode("ascii"), sha256_bytes(raw)


def cells_from_b64(s, sha=None):
    raw = base64.b64decode(s.encode("ascii"))
    if sha is not None and sha256_bytes(raw) != sha:
        raise ValueError("per-shot data sha256 mismatch")
    return np.frombuffer(raw, dtype=np.uint8).astype(np.int64)


def order_guard(cells, z_thr=8.0, frac=0.01):
    """Pre-registered guard on the row order (rule S needs the D0/D1 index split to be independent of the outcomes).
    For x (cell), u and v: A = #adjacent equal pairs; under any outcome-independent order of i.i.d. shots (indeed under
    a uniformly random order of the observed multiset) E[A | counts] = sum_c c (c - 1) / N exactly.  Flag if
    A > E + 8 sqrt(E + 1) + 0.01 N.  A flag only BLOCKS certification (it can never cause one).  Sorted/grouped rows
    (e.g. a BitArray rebuilt from counts) give A ~ N and are always flagged."""
    x = np.asarray(cells, dtype=np.int64)
    N = len(x)
    out = dict(N=N)
    flag = False
    for name, arr in (("x", x), ("u", x >> MB), ("v", x & ((1 << MB) - 1))):
        A = int(np.count_nonzero(arr[1:] == arr[:-1])) if N > 1 else 0
        c = np.bincount(arr).astype(float)
        E = float((c * (c - 1)).sum() / N) if N > 0 else 0.0
        thr = E + z_thr * math.sqrt(E + 1.0) + frac * N
        out[name] = dict(A=A, E=E, threshold=thr, flag=bool(A > thr))
        flag = flag or A > thr
    out["flag"] = bool(flag)
    return out


def analyze_cells(cells, with_rule_r=True):
    """Blind analysis of ONE table from per-shot cells in row order (rule S + order guard + eta_hat of d_hat;
    rule R diagnostic).  Inputs: cells only.  Never sees Q, d, k, the sealed manifest or circuit files."""
    rs = rule_s()
    cells = np.asarray(cells, dtype=np.int64)
    full, d0, d1 = rs.counts_from_cells(cells)
    dec = rs.decide(full, d0, d1)
    og = order_guard(cells)
    cert = bool(dec["certified"] and not og["flag"])
    eta, decR = eta_hat_batch(full.reshape(1, 16, 16), [dec["d_hat"]])
    out = dict(N=int(len(cells)), d_hat=int(dec["d_hat"]), certified=cert, cert_key=int(dec["d_hat"]) if cert else 0,
               ruleS_certified_before_guard=bool(dec["certified"]), order_guard=og, n_pass=dec["n_pass"],
               passes=dec["passes"], log_EI=dec["log_EI"], indep_reject=dec["indep_reject"],
               pair_margin=dec["pair_margin"], indep_margin=dec["indep_margin"], n0=dec["n0"], n1=dec["n1"],
               eta_hat_dhat=float(eta[0]), counts=full.reshape(16, 16).tolist(), pair_log_e=dec["pair_log_e"])
    if with_rule_r:
        out["ruleR_diagnostic"] = dict(d_hat=int(decR["d_hat"][0]), certified_R=bool(decR["certified_R"][0]),
                                       gap=float(decR["gap"][0]), z_min=float(decR["z_min"][0]))
    return out


# ===================================================================================== referee decisions (pure)
def kat_verdict(cert_key, k):
    kinv = D.inverse_mod(int(k))
    if cert_key == k:
        return "PASS"
    if cert_key == kinv:
        return "SWAP_ALARM"
    if cert_key:
        return "PIPELINE_ERROR"
    return "NOT_CERTIFIED"


def eta_aggregate(etas):
    etas = [float(e) for e in etas]
    return float(np.mean(etas)) if ETA_AGG == "mean" else float(np.min(etas))


def gate_decision(stage, verdicts, eta_hats, cap=N_CAP_STATIC, canary=True):
    """Pre-registered Job A / A' decision.  verdicts, eta_hats: the two KATs (eta_hat of the certified key).
    canary: result of the bit-order canary of the calibration circuits in the same job (Job A only; A' has none)."""
    if not canary:
        return dict(action="STOP", reason="canary alarm: calibration modal record != expected pattern (record mapping "
                                          "error): fix the pipeline; no target shots")
    if any(v in ("SWAP_ALARM", "PIPELINE_ERROR") for v in verdicts):
        return dict(action="STOP", reason="KAT alarm " + ",".join(verdicts) + ": fix the pipeline; no target shots")
    if len(verdicts) == 2 and all(v == "PASS" for v in verdicts):
        eta = eta_aggregate(eta_hats)
        nt, info = rule_NT(eta, cap)
        if nt is not None and stage == "A2":
            nt = max(nt, N_A2) if N_A2 <= cap else None
        if nt is None:
            return dict(action="STOP", reason=info.get("reason", "beyond table"), eta_hat=eta, info=info)
        return dict(action="RUN_B", N_T=int(nt), eta_hat=eta, info=info)
    if stage == "A":
        return dict(action="RUN_A2", N=N_A2, reason="a KAT was not certified at 8,192 (no alarm): one escalation, fresh data")
    return dict(action="STOP", reason="a KAT was not certified at 16,384: visibility below plan")


def job_b_validity(replica_verdicts, canary=True):
    if not canary:
        return "TARGETS_INVALID"
    if any(v in ("SWAP_ALARM", "PIPELINE_ERROR") for v in replica_verdicts):
        return "TARGETS_INVALID"
    if any(v == "NOT_CERTIFIED" for v in replica_verdicts):
        return "TARGETS_VALID_WITH_WARNING"
    return "TARGETS_VALID"


# ===================================================================================== circuits
def delivered_ids():
    av = json.load(open(W6B_ANALYST_VIEW))
    return list(av["targets"]), list(av["kats"])


def load_ops(cid):
    import w6lib as L6  # noqa: E402
    return L6.to_ops(json.load(open(os.path.join(W6B, "ops", f"{cid}.json")))["ops"])


# Calibration + bit-order canary circuits.  Cycle i prepares bit p_i on the control (x if p_i = 1), measures it
# mid-circuit into record bit i (ca[i], i < 4; cb[i-4], i >= 4) and resets it with the campaign's conditional X.
# CALA starts with 0 (clean first-cycle e01), CALB = complement starts with 1 (clean first-cycle e10).  The patterns
# are asymmetric, so every structured record-mapping error (ca<->cb transposition, MSB-first registers, joined string
# reversed, one-register reversal, 8-bit rotations) moves the modal record away from the public expected pattern.
CAL_PATTERNS = {"CALA": (0, 1, 0, 0, 1, 1, 0, 1), "CALB": (1, 0, 1, 1, 0, 0, 1, 0)}
CAL_IDS = list(CAL_PATTERNS)


def pattern_cell(p):
    u = sum(p[i] << i for i in range(4))
    v = sum(p[4 + i] << i for i in range(4))
    return 16 * u + v


def cal_ops(name, cycles=CAL_CYCLES, control=CONTROL_LOCAL):
    p = CAL_PATTERNS[name]
    ops = []
    for i in range(cycles):
        reg, idx = ("ca", i) if i < 4 else ("cb", i - 4)
        if p[i]:
            ops.append(("x", control))
        ops.append(("measure", control, (reg, idx)))
        ops.append(("if", (reg, idx), [("x", control)]))
    return ops


def cal_qasm(name):
    import compile_strict as CS  # noqa: E402  (W6b emitter, read-only)
    p = CAL_PATTERNS[name]
    hdr = [f"R6/W7 campaign v3 MCM readout calibration + bit-order canary {name}: control qubit only.",
           f"cycle i: x if p_i = 1; measure -> record bit i; if (bit) x (reset).  p = {''.join(map(str, p))} "
           f"(ca[0..3], cb[0..3]); expected noiseless cell x = 16u+v = {pattern_cell(p)}."]
    return CS.emit_qasm3(cal_ops(name), hdr)


def noise_of(setting, t_if_old=None):
    import w6lib as L6  # noqa: E402
    p = L6.SETTINGS[setting]
    nz = dmsim.Noise(e1=p["e1"], e2=p["e2"], e_ro=p["e_ro"], T1=p["T1"], T2=p["T2"], t1q=p["t1q"], t2q=p["t2q"],
                     t_meas=p["t_meas"], t_ff=p["t_ff"])
    if t_if_old is not None:
        nz.t_if_old = t_if_old
    return nz


def record_bits(P256):
    """(256,) record probabilities -> (8, 2) marginal P(bit i = b), bit i = record bit i (ca[i] -> i, cb[i] -> 4+i)."""
    P = np.asarray(P256, float).ravel()
    rec = np.arange(256)
    return np.array([[P[((rec >> i) & 1) == b].sum() for b in (0, 1)] for i in range(8)])


# ===================================================================================== calibration statistics
def wilson(k, n, z=1.959963984540054):
    return S.wilson(k, n, z)


def cal_estimates(cells, name):
    """MCM calibration + canary from per-shot records of CALA / CALB.
    first_cycle: clean estimate (state |p_0> prepared from the initialised |0>): CALA -> e01 = P(1 | 0), CALB -> e10.
    pooled cycles 1..7, split by prepared value: composite (MCM error + propagated conditional-reset error; samples are
    correlated within a shot).  canary: the modal record must equal the public expected pattern cell."""
    p = np.array(CAL_PATTERNS[name])
    x = np.asarray(cells, dtype=np.int64)
    u, v = x >> 4, x & 15
    bits = np.stack([(u >> i) & 1 for i in range(4)] + [(v >> i) & 1 for i in range(4)], axis=1)   # (N, 8)
    err = bits != p[None, :]
    n = len(x)
    k0 = int(err[:, 0].sum())
    lo, hi = wilson(k0, n)
    pooled = {}
    for b in (0, 1):
        cols = [i for i in range(1, CAL_CYCLES) if p[i] == b]
        kp = int(err[:, cols].sum())
        m = n * len(cols)
        lo2, hi2 = wilson(kp, m)
        pooled[f"prepared_{b}"] = dict(errors=kp, samples=m, e_hat=kp / max(1, m), wilson95=[lo2, hi2])
    cnt = np.bincount(x, minlength=256)
    exp_cell = pattern_cell(CAL_PATTERNS[name])
    modal = int(np.argmax(cnt))
    return dict(name=name, pattern="".join(map(str, p)), shots=n,
                first_cycle=dict(prepared=int(p[0]), quantity="e01" if p[0] == 0 else "e10", errors=k0,
                                 e_hat=k0 / n if n else float("nan"), wilson95=[lo, hi], half_width=(hi - lo) / 2),
                pooled_cycles_1_7=dict(pooled, note="composite: MCM error + propagated conditional-reset error"),
                per_cycle_error=[float(e) for e in err.mean(0)],
                canary=dict(expected_cell=exp_cell, modal_cell=modal, ok=bool(modal == exp_cell),
                            frac_expected=float(cnt[exp_cell] / max(1, n)),
                            frac_modal_other=float(np.sort(cnt)[-2] / max(1, n)) if modal == exp_cell else float(cnt[modal] / max(1, n))))


def canary_ok(cal):
    """Pre-registered canary decision for a job: every calibration circuit present must have modal == expected."""
    return all(v["canary"]["ok"] for v in cal.values()) if cal else True


# ===================================================================================== budget model (R5, ASSUMPTION)
def durations():
    """Circuit durations (s) per circuit ID: base = K-median ASAP (W6b dmsim), pess = K-slow with a t_ff latency on
    every old-bit conditional and stage barriers (W4 s7 'both' schedule), computed by s0_inputs.py."""
    z = json.load(open(os.path.join(OUT, "s0_inputs.json")))
    return {k: v * 1e-6 for k, v in z["durations_us"]["base"].items()}, {k: v * 1e-6 for k, v in z["durations_us"]["pess"].items()}


def job_cost(pubs, durs, per_pub, rep, ovh):
    """pubs: list of (circuit_id, shots).  usage = n_subjobs * overhead + sum shots * (rep_delay + duration)."""
    n_sub = len(pubs) if per_pub else 1
    return n_sub * ovh + sum(s * (rep + durs[c]) for c, s in pubs)


def jobs_for_path(N_T, with_A2, with_C=False, with_probes=True, targets=None, kats=None):
    """Job list of the campaign v3 (each job: dict(name, pubs=[(id, shots)])).  N_T=None: stops after A / A'."""
    if targets is None or kats is None:
        targets, kats = delivered_ids()
    K1, K2 = kats
    jobs = []
    if with_probes:
        jobs += [dict(name="P1 usage probe", pubs=[(K1, N_PROBE["P1"])]),
                 dict(name="P2 usage probe", pubs=[(K1, N_PROBE["P2"])]),
                 dict(name="P3 sub-job split probe", pubs=[(K1, 100), (K2, 100), ("CALA", 100), ("CALB", 100)])]
    jobs.append(dict(name="A KAT gate + MCM calibration",
                     pubs=[(K1, N_KAT), (K2, N_KAT), ("CALA", N_CAL_A), ("CALB", N_CAL_A)]))
    if with_A2:
        jobs.append(dict(name="A' KAT escalation (fresh data)", pubs=[(K1, N_A2), (K2, N_A2)]))
    if N_T:
        bp = [(c, N_T) for c in targets] + [(K1, N_T), (K2, N_T), ("CALA", N_CAL_B), ("CALB", N_CAL_B)]
        jobs.append(dict(name=f"B targets + KAT replicas x {N_T} + calibration", pubs=bp))
        if with_C:
            jobs.append(dict(name=f"C replicate (diagnostic only) x {N_T}", pubs=list(bp)))
    return jobs


def path_cost(jobs, variant, per_pub, dur_base=None, dur_pess=None, per_shot_override=None):
    if dur_base is None:
        dur_base, dur_pess = durations()
    durs = dur_base if variant["dur"] == "base" else dur_pess
    if per_shot_override is not None:            # usage = n_sub * ovh + shots * c (c = measured per-shot cost)
        return sum((len(j["pubs"]) if per_pub else 1) * variant["ovh"] + sum(s for _, s in j["pubs"]) * per_shot_override
                   for j in jobs)
    return sum(job_cost(j["pubs"], durs, per_pub, variant["rep"], variant["ovh"]) for j in jobs)


def n_shots(jobs):
    return sum(s for j in jobs for _, s in j["pubs"])


def n_subjobs(jobs, per_pub):
    return sum(len(j["pubs"]) if per_pub else 1 for j in jobs)


def dynamic_cap(spent_s, a_hat, c_hat, per_pub, stage="A", safety=BUDGET_SAFETY, limit=E_LIMIT_S):
    """Budget guard (pre-registered; depends only on MEASURED USAGE, never on KAT/target outcomes, so it cannot affect
    the validity of rule S).  stage "A": before Job A, remaining worst case = A + A' + B(N_T); stage "A2": before A',
    remaining = A' + B(N_T); stage "B": before B, remaining = B(N_T).  Returns the largest grid N_T such that
    spent + safety * remaining <= 480 s with the measured per-sub-job overhead a_hat and per-shot cost c_hat (upper
    estimates; the same c_hat is charged to the short calibration circuits, which is conservative).  Returns 0 if
    even N_T = 4,096 does not fit (then STOP)."""
    best = 0
    for n in NT_GRID:
        jobs = jobs_for_path(n, True, with_probes=False)        # [A, A', B]
        rest = {"A": jobs, "A2": jobs[1:], "B": jobs[2:]}[stage]
        cost = sum((len(j["pubs"]) if per_pub else 1) * a_hat + sum(s for _, s in j["pubs"]) * c_hat for j in rest)
        if spent_s + safety * cost <= limit:
            best = n
    return best


def probe_fit(u1, u2, u3, integer_seconds=False):
    """Usage probes: P1 = a + 100 c, P2 = a + 8192 c, P3 = n_sub a + 400 c.  Returns upper estimates
    (a_hat, c_hat) and the inferred sub-jobs of the 4-PUB probe.  With integer-second usage reports, the rounding is
    covered by U2 + 1, U1 - 1 (c upper) and U1 + 1 (a upper)."""
    r = 1.0 if integer_seconds else 0.0
    c_hat = ((u2 + r) - (u1 - r)) / (N_PROBE["P2"] - N_PROBE["P1"])
    a_hat = max(0.0, (u1 + r) - N_PROBE["P1"] * max(c_hat, 0.0))
    nsub = (u3 - 400 * c_hat) / a_hat if a_hat > 0 else float("nan")
    # conservative: anything that does not look like ONE sub-job is treated as one sub-job per PUB
    return dict(a_hat=a_hat, c_hat=c_hat, p3_subjobs_estimate=nsub, per_pub=bool(nsub > 1.5) if math.isfinite(nsub) else True)


# ===================================================================================== misc
def seed_of(s):
    return int(hashlib.sha256(s.encode()).hexdigest()[:12], 16)


def sim_truth():
    """Referee-side SIMULATION truth (ID -> key) derived by s0 from the noiseless simulation of the delivered files
    (the W6b sealed manifest is not opened by this track)."""
    z = json.load(open(SIM_TRUTH))
    return {cid: int(v["key"]) for cid, v in z["circuits"].items()}


def laws(setting):
    """Exact dmsim laws (W6b out/laws_dmsim.npz) of the 12 delivered files for one setting: {id: (256,) law}."""
    z = np.load(W6B_LAWS)
    t, k = delivered_ids()
    out = {}
    for cid in t + k:
        Q = np.asarray(z[f"{cid}|{setting}"], float).ravel()
        out[cid] = Q / Q.sum()
    return out
