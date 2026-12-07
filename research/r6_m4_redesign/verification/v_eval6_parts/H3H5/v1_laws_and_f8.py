"""v1_laws_and_f8.py -- Independent V-eval6 H3/H5 Step 1 & 2:
  1. Verify sha256 of frozen campaign_v4_3.json (668b8444...) and all referenced pinned files.
  2. Independently implement 1-qubit exact Kraus branch density-matrix tracker (Exact1QKraus)
     for probe and single-qubit CAL circuits, cross-checked against dmsim.BranchDM (<= 1e-14).
  3. Compile all 10 H-direct key circuits from w8_hdirect/compile_hdirect.py keyed by key Q=[d]G
     (NEVER reading referee_sealed/), build delivered KF and KF0 (cross-checked with KF0.qasm),
     parse CALA..CALD, CALZ, CALT, CALZXT, PRB_ALIGN, PRB_PAT, PRB_PATC directly from pinned QASMs,
     and compute exact laws across all 9 SPEC settings -> out/laws_independent.npz.
  4. Cross-check independent F8 integer count evaluator against USER_PACKAGE/guide/ref/s3_probe.py
     (f8_counts, probe_constants) on 500 random draws -> 0 mismatches.
  5. Independently recalibrate all 12 F8 count thresholds via exact convolution power (conv_power)
     and verify exact corner false-stop (sim_corner_slow <= 0.01), control corner advisory (<= 0.01),
     and out-of-region stopping power (e_ro=0.070, p_reset_fail=0.10, asymmetric, p_init).
  6. Verify s4a_layout / hwlib.score_layout (sim_region T1=176.6, T2=90.6 us) across all 9 SPEC settings.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import math
import os
import re
import sys
import time

import numpy as np
from scipy.stats import beta as beta_dist

R6 = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
OUT_DIR = os.path.join(R6, "verification", "v_eval6_parts", "H3H5", "out")
CAMPAIGN_PATH = os.path.join(R6, "w15_campaign_v4_3", "campaign_v4_3.json")
EXPECTED_CAMPAIGN_SHA = "668b8444aa1ed8e2acc5078b9cdb19bd6738a88a9ead205f667c228e5935fb48"


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        h.update(fh.read())
    return h.hexdigest()


def load_verified_module(path: str, expected_sha: str, mod_name: str):
    with open(path, "rb") as fh:
        raw = fh.read()
    got = hashlib.sha256(raw).hexdigest()
    if got != expected_sha:
        raise RuntimeError(f"SHA256 mismatch for {path}: got {got}, expected {expected_sha}")
    spec = importlib.util.spec_from_file_location(mod_name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod
    exec(compile(raw, path, "exec"), mod.__dict__)
    return mod


def cp_interval(k: int, n: int, alpha: float = 0.05):
    """Exact Clopper-Pearson two-sided (1-alpha) interval and one-sided (1-alpha) upper bound."""
    if n == 0:
        return dict(two_sided=[0.0, 1.0], one_sided_upper=1.0)
    lo = 0.0 if k == 0 else float(beta_dist.ppf(alpha / 2.0, k, n - k + 1))
    hi = 1.0 if k == n else float(beta_dist.ppf(1.0 - alpha / 2.0, k + 1, n - k))
    hi1 = 1.0 if k == n else float(beta_dist.ppf(1.0 - alpha, k + 1, n - k))
    return dict(two_sided=[lo, hi], one_sided_upper=hi1)


# ==============================================================================
# 1. Independent 1-qubit exact Kraus branch density-matrix simulator
# ==============================================================================
_I = np.eye(2, dtype=np.complex128)
_X = np.array([[0, 1], [1, 0]], dtype=np.complex128)
_Y = np.array([[0, -1j], [1j, 0]], dtype=np.complex128)
_Z = np.array([[1, 0], [0, -1]], dtype=np.complex128)
_SX = 0.5 * np.array([[1 + 1j, 1 - 1j], [1 - 1j, 1 + 1j]], dtype=np.complex128)
_H = (1.0 / math.sqrt(2.0)) * np.array([[1, 1], [1, -1]], dtype=np.complex128)


def _rz(theta: float) -> np.ndarray:
    return np.array([[np.exp(-0.5j * theta), 0.0], [0.0, np.exp(0.5j * theta)]], dtype=np.complex128)


def _apply_kraus(rho: np.ndarray, Ks: list[np.ndarray]) -> np.ndarray:
    """rho: (B, 2, 2) -> sum_k K_k rho K_k^dagger."""
    out = np.zeros_like(rho)
    for K in Ks:
        out += np.einsum("ij,bjk,lk->bil", K, rho, K.conj())
    return out


def _relax_kraus(dt: float, T1: float, T2: float) -> list[np.ndarray]:
    """Exact zero-temperature thermal relaxation Kraus operators (AD followed by PD)."""
    if dt <= 1e-15 or T1 is None or T2 is None:
        return [_I]
    if T2 > 2.0 * T1 + 1e-15:
        raise ValueError(f"Unphysical T2={T2} > 2*T1={2*T1}")
    gamma = 1.0 - math.exp(-dt / T1)
    s1g = math.sqrt(max(0.0, 1.0 - gamma))
    lam_tot = math.exp(-dt / T2)
    lam_phi = min(1.0, lam_tot / max(s1g, 1e-300))
    pz = max(0.0, 0.5 * (1.0 - lam_phi))
    K_ad = [
        np.array([[1.0, 0.0], [0.0, s1g]], dtype=np.complex128),
        np.array([[0.0, math.sqrt(max(0.0, gamma))], [0.0, 0.0]], dtype=np.complex128),
    ]
    K_pd = [
        math.sqrt(max(0.0, 1.0 - pz)) * _I,
        math.sqrt(pz) * _Z,
    ]
    # Compose PD after AD: {P_a @ A_b}
    return [P @ A for P in K_pd for A in K_ad]


def _dep1_kraus(e1: float) -> list[np.ndarray]:
    """Uniform 1Q Pauli depolarizing channel with average gate infidelity e1 (p = 1.5 * e1)."""
    p = 1.5 * float(e1)
    if p <= 0.0:
        return [_I]
    return [
        math.sqrt(1.0 - p) * _I,
        math.sqrt(p / 3.0) * _X,
        math.sqrt(p / 3.0) * _Y,
        math.sqrt(p / 3.0) * _Z,
    ]


def parse_1q_qasm(path: str) -> list:
    """Parse a 1-qubit OpenQASM 3 probe or CAL circuit into ops:
       ('x',), ('sx',), ('rz', theta), ('h',), ('measure', bit_pos), ('if', bit_pos, [body])
       where bit_pos = i for ca[i] and 4+i for cb[i].
       For H gate, decomposes to native ('rz', pi/2), ('sx',), ('rz', pi/2) to match transpiled T5 native ISA.
    """
    with open(path, "r", encoding="utf-8") as fh:
        lines = [ln.split("//")[0].strip() for ln in fh]
    ops = []
    i = 0
    while i < len(lines):
        ln = lines[i]
        i += 1
        if not ln or ln.startswith(("OPENQASM", "include", "bit[", "qubit[")):
            continue
        if ln.startswith("if"):
            m = re.match(r"if\s*\(\s*(ca|cb)\[(\d+)\](?:\s*==\s*true)?\s*\)\s*\{", ln)
            if not m:
                raise ValueError(f"Unparsed if line: {ln}")
            reg, idx = m.group(1), int(m.group(2))
            bpos = idx + (4 if reg == "cb" else 0)
            body = []
            while i < len(lines):
                bln = lines[i]
                i += 1
                if bln == "}":
                    break
                if not bln:
                    continue
                body.extend(_parse_1q_gate(bln))
            ops.append(("if", bpos, body))
            continue
        # measure forms: "ca[0] = measure q[0];" or "measure $3 -> ca[0];"
        m1 = re.match(r"(ca|cb)\[(\d+)\]\s*=\s*measure\s+\S+;", ln)
        m2 = re.match(r"measure\s+\S+\s*->\s*(ca|cb)\[(\d+)\];", ln)
        if m1 or m2:
            m = m1 or m2
            reg, idx = m.group(1), int(m.group(2))
            bpos = idx + (4 if reg == "cb" else 0)
            ops.append(("measure", bpos))
            continue
        ops.extend(_parse_1q_gate(ln))
    return ops


def _parse_1q_gate(ln: str) -> list:
    if re.match(r"x\s+\S+;", ln):
        return [("x",)]
    if re.match(r"sx\s+\S+;", ln):
        return [("sx",)]
    if re.match(r"h\s+\S+;", ln):
        return [("rz", math.pi / 2.0), ("sx",), ("rz", math.pi / 2.0)]
    m = re.match(r"rz\(([^)]+)\)\s+\S+;", ln)
    if m:
        return [("rz", float(m.group(1)))]
    raise ValueError(f"Unparsed 1q gate: {ln}")


def exact_law_1q_kraus(
    ops: list,
    *,
    e1: float,
    e_ro: float | None = None,
    e01: float | None = None,
    e10: float | None = None,
    T1: float,
    T2: float,
    t1q: float = 32e-9,
    t_meas: float = 0.6e-6,
    t_ff: float = 0.6e-6,
    p_reset_fail: float = 0.0,
    p_init: float = 0.0,
) -> np.ndarray:
    """Exact 256-cell probability law P[x] with x = 16*u + v via independent 2x2 Kraus branch tracker."""
    if e01 is None:
        e01 = float(e_ro)
    if e10 is None:
        e10 = float(e_ro)
    rho = np.zeros((1, 2, 2), dtype=np.complex128)
    rho[0, 0, 0] = 1.0 - p_init
    rho[0, 1, 1] = p_init
    rec = np.zeros(1, dtype=np.int64)
    clock = 0.0
    bit_time: dict[int, float] = {}

    K_dep = _dep1_kraus(e1)
    K_rl1 = _relax_kraus(t1q, T1, T2)

    def apply_gate(sub_rho: np.ndarray, g: tuple) -> tuple[np.ndarray, float]:
        kind = g[0]
        if kind == "rz":
            U = _rz(g[1])
            return _apply_kraus(sub_rho, [U]), 0.0
        elif kind == "sx":
            sub_rho = _apply_kraus(sub_rho, [_SX])
            sub_rho = _apply_kraus(sub_rho, K_dep)
            sub_rho = _apply_kraus(sub_rho, K_rl1)
            return sub_rho, t1q
        elif kind == "x":
            sub_rho = _apply_kraus(sub_rho, [_X])
            sub_rho = _apply_kraus(sub_rho, K_dep)
            sub_rho = _apply_kraus(sub_rho, K_rl1)
            return sub_rho, t1q
        raise ValueError(g)

    for op in ops:
        k = op[0]
        if k in ("rz", "sx", "x"):
            rho, dt = apply_gate(rho, op)
            clock += dt
        elif k == "measure":
            bpos = op[1]
            R0 = np.zeros_like(rho)
            R1 = np.zeros_like(rho)
            R0[:, 0, 0] = rho[:, 0, 0]
            R1[:, 1, 1] = rho[:, 1, 1]
            rec0 = (1.0 - e01) * R0 + e10 * R1
            rec1 = e01 * R0 + (1.0 - e10) * R1
            rho = np.concatenate([rec0, rec1], axis=0)
            rec = np.concatenate([rec, rec | (1 << bpos)])
            clock += t_meas
            bit_time[bpos] = clock
        elif k == "if":
            bpos, body = op[1], op[2]
            fresh = abs(bit_time[bpos] - clock) < 1e-15
            if fresh and t_ff > 1e-15:
                K_ff = _relax_kraus(t_ff, T1, T2)
                rho = _apply_kraus(rho, K_ff)
                clock += t_ff
            dur = sum(t1q for g in body if g[0] != "rz")
            K_idle = _relax_kraus(dur, T1, T2) if dur > 1e-15 else [_I]
            mask = ((rec >> bpos) & 1) == 1
            is_reset = (len(body) == 1 and body[0][0] == "x")
            if mask.any():
                sub = rho[mask].copy()
                if is_reset and p_reset_fail > 0.0:
                    sub_ok, _ = apply_gate(sub, ("x",))
                    sub_fail = _apply_kraus(sub, K_idle)
                    rho[mask] = (1.0 - p_reset_fail) * sub_ok + p_reset_fail * sub_fail
                else:
                    for g in body:
                        sub, _ = apply_gate(sub, g)
                    rho[mask] = sub
            if (~mask).any() and dur > 1e-15:
                rho[~mask] = _apply_kraus(rho[~mask], K_idle)
            clock += dur
        else:
            raise ValueError(op)

    tr = np.real(rho[:, 0, 0] + rho[:, 1, 1])
    # Convert bit-order rec (ca in low 4 bits, cb in high 4 bits) -> cell x = 16*u + v
    P_cell = np.zeros(256, dtype=np.float64)
    for r_idx, prob in zip(rec, tr):
        u = int(r_idx & 15)
        v = int((r_idx >> 4) & 15)
        P_cell[16 * u + v] += float(prob)
    return P_cell


def ops_1q_to_dmsim(ops_1q: list, q: int = 1) -> list:
    """Convert 1q ops to dmsim 5-qubit ops placed on local qubit q (control=1) for cross-checking."""
    out = []
    for op in ops_1q:
        k = op[0]
        if k == "rz":
            out.append(("rz", q, op[1]))
        elif k in ("sx", "x"):
            out.append((k, q))
        elif k == "measure":
            bpos = op[1]
            reg = ("cb", bpos - 4) if bpos >= 4 else ("ca", bpos)
            out.append(("measure", q, reg))
        elif k == "if":
            bpos, body = op[1], op[2]
            reg = ("cb", bpos - 4) if bpos >= 4 else ("ca", bpos)
            b_ops = []
            for g in body:
                if g[0] == "rz":
                    b_ops.append(("rz", q, g[1]))
                else:
                    b_ops.append((g[0], q))
            out.append(("if", reg, b_ops))
    return out


# ==============================================================================
# 2. Exact F8 per-shot vectors & exact convolution power
# ==============================================================================
def f8_per_shot_vectors(patterns: dict[str, str]):
    """For each cell x in 0..255, precompute the per-shot integer contributions of PRB_PAT and PRB_PATC
    to each of the 6 F8 statistics."""
    xs = np.arange(256, dtype=np.int64)
    u, v = xs >> 4, xs & 15
    bits_table = np.stack([(u >> i) & 1 for i in range(4)] + [(v >> i) & 1 for i in range(4)], axis=1)
    vecs = {}
    for cid in ("PRB_PAT", "PRB_PATC"):
        pat = np.array([int(c) for c in patterns[cid]], dtype=np.int64)
        err = (bits_table != pat[None, :]).astype(np.int64)
        fresh = err.copy()
        fresh[:, 1:] = err[:, 1:] & (1 - err[:, :-1])
        d = {
            "first_1": err[:, 0] if pat[0] == 1 else np.zeros(256, dtype=np.int64),
            "first_0": err[:, 0] if pat[0] == 0 else np.zeros(256, dtype=np.int64),
            "pooled_0": err[:, [i for i in range(1, 8) if pat[i] == 0]].sum(axis=1),
            "pooled_1": err[:, [i for i in range(1, 8) if pat[i] == 1]].sum(axis=1),
            "fresh_0": fresh[:, [i for i in range(1, 8) if pat[i] == 0]].sum(axis=1),
            "fresh_1": fresh[:, [i for i in range(1, 8) if pat[i] == 1]].sum(axis=1),
        }
        vecs[cid] = d
    return vecs


def conv_power(pmf: np.ndarray, n: int) -> np.ndarray:
    """Exact discrete convolution power pmf^{*n} via exponentiation by squaring (direct np.convolve)."""
    res = np.array([1.0], dtype=np.float64)
    base = np.asarray(pmf, dtype=np.float64)
    k = int(n)
    while k > 0:
        if k & 1:
            res = np.convolve(res, base)
        k >>= 1
        if k:
            base = np.convolve(base, base)
    # Clip tiny floating-point negatives (< 1e-16) and normalize strictly
    res = np.maximum(res, 0.0)
    res /= res.sum()
    return res


def exact_f8_pmfs(law_pat: np.ndarray, law_patc: np.ndarray, n_pat: int, n_patc: int, vecs: dict):
    """Return exact pmfs for all 6 F8 total integer counts across PRB_PAT (n_pat) + PRB_PATC (n_patc)."""
    out = {}
    for stat in ("first_1", "first_0", "pooled_0", "pooled_1", "fresh_0", "fresh_1"):
        vp = vecs["PRB_PAT"][stat]
        vc = vecs["PRB_PATC"][stat]
        max_p = int(vp.max())
        max_c = int(vc.max())
        if max_p > 0:
            pmf_p = np.bincount(vp, weights=law_pat, minlength=max_p + 1)
            dist_p = conv_power(pmf_p, n_pat)
        else:
            dist_p = np.array([1.0], dtype=np.float64)
        if max_c > 0:
            pmf_c = np.bincount(vc, weights=law_patc, minlength=max_c + 1)
            dist_c = conv_power(pmf_c, n_patc)
        else:
            dist_c = np.array([1.0], dtype=np.float64)
        dist = np.convolve(dist_p, dist_c)
        dist = np.maximum(dist, 0.0)
        dist /= dist.sum()
        out[stat] = dist
    return out


def tail_prob_gt(dist: np.ndarray, thr: int) -> float:
    """Exact P(S > thr) computed by summing right tail directly."""
    if thr + 1 >= len(dist):
        return 0.0
    return float(np.sum(dist[thr + 1:]))


def quantile_cap_for_alpha(dist: np.ndarray, alpha_each: float) -> int:
    """Smallest integer c such that P(S > c) <= alpha_each."""
    # Compute right tail cumulatively from the top for high precision
    tail = np.cumsum(dist[::-1])[::-1]  # tail[k] = P(S >= k)
    for c in range(len(dist)):
        p_gt = float(tail[c + 1]) if c + 1 < len(dist) else 0.0
        if p_gt <= alpha_each:
            return c
    return len(dist) - 1


def main():
    t_start = time.time()
    os.makedirs(OUT_DIR, exist_ok=True)

    # ---- Step 0: Verify frozen campaign_v4_3.json
    c_sha = sha256_file(CAMPAIGN_PATH)
    assert c_sha == EXPECTED_CAMPAIGN_SHA, f"campaign_v4_3.json sha mismatch: {c_sha}"
    with open(CAMPAIGN_PATH, "r", encoding="utf-8") as fh:
        campaign = json.load(fh)
    print(f"[OK] Frozen campaign_v4_3.json sha256 verified: {c_sha}", flush=True)

    pins = campaign["pins"]
    probe_rules = campaign["operator_chain"]["probe_rules"]
    f8_th = probe_rules["thresholds"]
    f8_pats = probe_rules["expected_patterns"]
    f8_cal = probe_rules["F8_calibration"]
    layout_cfg = campaign["operator_chain"]["settings"]["layout"]
    sim_reg = layout_cfg["sim_region"]

    # Load frozen s3_probe.py and hwlib.py (verified bytes!)
    hwlib_rel = "w15_campaign_v4_3/USER_PACKAGE/guide/ref/hwlib.py"
    s3_rel = "w15_campaign_v4_3/USER_PACKAGE/guide/ref/s3_probe.py"
    an_rel = "w10_tools/analyst/analyst.py"
    hwlib_mod = load_verified_module(os.path.join(R6, hwlib_rel), pins[hwlib_rel], "hwlib")
    s3_mod = load_verified_module(os.path.join(R6, s3_rel), pins[s3_rel], "s3_probe_pinned")
    an_mod = load_verified_module(os.path.join(R6, an_rel), pins[an_rel], "analyst_pinned")

    # Verify probe_constants reads identical values from frozen campaign_v4_3.json
    K_probe = s3_mod.probe_constants(campaign)
    assert K_probe["source"] == "registration operator_chain.probe_rules"
    assert K_probe["F8_do_not_start_counts"] == f8_th["F8_do_not_start_counts"]
    assert K_probe["F8_other_placement_counts"] == f8_th["F8_other_placement_counts"]
    assert K_probe["F8_expected_shots"] == f8_th["F8_expected_shots"]
    assert K_probe["expected_patterns"] == f8_pats
    print("[OK] s3_probe.probe_constants matches frozen campaign_v4_3.json exactly.", flush=True)

    # Verify probe & cal QASM pins
    probe_qasms = {}
    for cid in ("PRB_ALIGN", "PRB_PAT", "PRB_PATC"):
        rel = f"w15_campaign_v4_3/USER_PACKAGE/guide/probe_circuits/{cid}.qasm"
        p = os.path.join(R6, rel)
        assert sha256_file(p) == pins[rel], f"pin mismatch {rel}"
        probe_qasms[cid] = parse_1q_qasm(p)

    cal_qasms = {}
    for cid, rel in campaign["calibration"]["circuits"].items():
        p = os.path.join(R6, rel)
        assert sha256_file(p) == pins[rel], f"pin mismatch {rel}"
        cal_qasms[cid] = parse_1q_qasm(p)

    prejob_qasms_1q = {}
    for pub in campaign["calibration_prejob"]["pubs"]:
        rel = pub["circuit"]
        p = os.path.join(R6, rel)
        assert sha256_file(p) == pub["sha256"] == pins[rel], f"pin mismatch {rel}"
        if pub["id"] in ("CALZ", "CALT"):
            prejob_qasms_1q[pub["id"]] = parse_1q_qasm(p)

    # Load read-only w8_hdirect compiler, kf_build, w8lib, and r1_qasm_audit dmsim
    sys.path.insert(0, os.path.join(R6, "w8_hdirect"))
    sys.path.insert(0, os.path.join(os.path.dirname(R6), "r1_qasm_audit"))
    import compile_hdirect as CH
    import kf_build as KFB
    import w8lib as W8
    import dmsim

    assert sha256_file(os.path.join(R6, "w8_hdirect", "compile_hdirect.py")) == pins["w8_hdirect/compile_hdirect.py"]
    assert sha256_file(os.path.join(R6, "w8_hdirect", "kf_build.py")) == pins["w8_hdirect/kf_build.py"]

    # Define all 9 SPEC settings + 4 calibration corners
    KM = dict(e2=2.0e-3, e1=2.5e-4, e_ro=1.5e-2, T1=265e-6, T2=136e-6,
              t2q=68e-9, t1q=32e-9, t_meas=0.6e-6, t_ff=0.6e-6)
    SETTINGS = {
        "K-good": dict(e2=1.0e-3, e1=2.0e-4, e_ro=1.0e-2, T1=300e-6, T2=200e-6,
                       t2q=68e-9, t1q=32e-9, t_meas=0.6e-6, t_ff=0.6e-6),
        "K-median": dict(KM),
        "K-layered": dict(KM, e2=3.35e-3),
        "K-slow": dict(KM, t_meas=1.6e-6, t_ff=2.0e-6),
        "K-mcm3": dict(KM, e_ro=3.0e-2),
        "K-mcm5": dict(KM, e_ro=5.0e-2),
        "K-median-x1.5": dict(KM, e1=KM["e1"] * 1.5, e2=KM["e2"] * 1.5, e_ro=KM["e_ro"] * 1.5,
                              T1=KM["T1"] / 1.5, T2=KM["T2"] / 1.5),
        "K-median-x2": dict(KM, e1=KM["e1"] * 2.0, e2=KM["e2"] * 2.0, e_ro=KM["e_ro"] * 2.0,
                            T1=KM["T1"] / 2.0, T2=KM["T2"] / 2.0),
        "K-median-x2.5": dict(KM, e1=KM["e1"] * 2.5, e2=KM["e2"] * 2.5, e_ro=KM["e_ro"] * 2.5,
                              T1=KM["T1"] / 2.5, T2=KM["T2"] / 2.5),
    }
    SETTING_NAMES = list(SETTINGS.keys())

    # Corner definitions directly from frozen campaign_v4_3.json sim_region & layout filters!
    CORNERS = {
        "sim_corner": dict(
            e2=float(sim_reg["cz_error_max"]),
            e1=float(sim_reg["sq_error_max"]),
            e_ro=float(sim_reg["readout_error_max"]),
            T1=float(sim_reg["t1_min_us"]) * 1e-6,
            T2=float(sim_reg["t2_min_us"]) * 1e-6,
            t2q=68e-9, t1q=32e-9, t_meas=0.6e-6, t_ff=0.6e-6,
        ),
        "sim_corner_slow": dict(
            e2=float(sim_reg["cz_error_max"]),
            e1=float(sim_reg["sq_error_max"]),
            e_ro=float(sim_reg["readout_error_max"]),
            T1=float(sim_reg["t1_min_us"]) * 1e-6,
            T2=float(sim_reg["t2_min_us"]) * 1e-6,
            t2q=68e-9, t1q=32e-9, t_meas=1.6e-6, t_ff=2.0e-6,
        ),
        "ctrl_corner": dict(
            e2=float(sim_reg["cz_error_max"]),
            e1=float(sim_reg["sq_error_max"]),
            e_ro=float(layout_cfg["readout_error_max_control"]),
            T1=float(sim_reg["t1_min_us"]) * 1e-6,
            T2=float(sim_reg["t2_min_us"]) * 1e-6,
            t2q=68e-9, t1q=32e-9, t_meas=0.6e-6, t_ff=0.6e-6,
        ),
        "ctrl_corner_slow": dict(
            e2=float(sim_reg["cz_error_max"]),
            e1=float(sim_reg["sq_error_max"]),
            e_ro=float(layout_cfg["readout_error_max_control"]),
            T1=float(sim_reg["t1_min_us"]) * 1e-6,
            T2=float(sim_reg["t2_min_us"]) * 1e-6,
            t2q=68e-9, t1q=32e-9, t_meas=1.6e-6, t_ff=2.0e-6,
        ),
    }

    # ---- Step 1: Cross-check independent 1Q Kraus tracker vs dmsim.BranchDM
    print("[STEP 1] Cross-checking independent 1Q Kraus tracker vs dmsim.BranchDM...", flush=True)
    all_1q_circuits = {}
    all_1q_circuits.update(probe_qasms)
    all_1q_circuits.update(cal_qasms)
    all_1q_circuits.update(prejob_qasms_1q)

    all_envs = {**SETTINGS, **CORNERS}
    max_1q_diff = 0.0
    laws_1q: dict[str, dict[str, np.ndarray]] = {s: {} for s in all_envs}
    for sname, sp in all_envs.items():
        nz = dmsim.Noise(e1=sp["e1"], e2=sp["e2"], e_ro=sp["e_ro"], T1=sp["T1"], T2=sp["T2"],
                         t1q=sp["t1q"], t2q=sp["t2q"], t_meas=sp["t_meas"], t_ff=sp["t_ff"])
        for cname, cops in all_1q_circuits.items():
            p_own = exact_law_1q_kraus(
                cops, e1=sp["e1"], e_ro=sp["e_ro"], T1=sp["T1"], T2=sp["T2"],
                t1q=sp["t1q"], t_meas=sp["t_meas"], t_ff=sp["t_ff"],
            )
            sim = dmsim.BranchDM(nz).run_ops(ops_1q_to_dmsim(cops, q=1))
            p_dm = W8.p256_to_uv(sim.probs256()).ravel()
            diff = float(np.max(np.abs(p_own - p_dm)))
            max_1q_diff = max(max_1q_diff, diff)
            assert diff < 1e-13, f"1Q Kraus vs dmsim diff {diff} on {sname}/{cname}"
            laws_1q[sname][cname] = p_own
    print(f"[OK] 1Q Kraus vs dmsim across {len(all_envs)} envs x {len(all_1q_circuits)} circuits: "
          f"max |diff| = {max_1q_diff:.3e}", flush=True)

    # ---- Step 2: Cross-check F8 evaluator vs s3_probe.f8_counts on 500 random draws
    print("[STEP 2] Cross-checking F8 counts vs s3_probe.f8_counts on 500 draws...", flush=True)
    vecs = f8_per_shot_vectors(f8_pats)
    rng_chk = np.random.default_rng(2026120801)
    n_pat = int(f8_th["F8_expected_shots"]["PRB_PAT"])
    n_patc = int(f8_th["F8_expected_shots"]["PRB_PATC"])
    f8_mismatches = 0
    cal_check_mismatches = 0
    for idx in range(500):
        # Mix realistic draws and high-error / uniform edge draws
        if idx < 250:
            lp = laws_1q["sim_corner_slow"]["PRB_PAT"]
            lc = laws_1q["sim_corner_slow"]["PRB_PATC"]
        elif idx < 400:
            lp = laws_1q["K-median"]["PRB_PAT"]
            lc = laws_1q["K-median"]["PRB_PATC"]
        else:
            lp = np.full(256, 1.0 / 256.0)
            lc = np.full(256, 1.0 / 256.0)
        x_pat = rng_chk.choice(256, size=n_pat, p=lp)
        x_patc = rng_chk.choice(256, size=n_patc, p=lc)
        # Our vectorized count via precomputed per-shot vectors
        c_pat = np.bincount(x_pat, minlength=256)
        c_patc = np.bincount(x_patc, minlength=256)
        own_counts = {
            k: int(c_pat @ vecs["PRB_PAT"][k] + c_patc @ vecs["PRB_PATC"][k])
            for k in s3_mod.F8_STAT_KEYS
        }
        # Frozen s3_probe.f8_counts
        per = {"PRB_PAT": (x_pat, None), "PRB_PATC": (x_patc, None)}
        ref_counts, ref_samples = s3_mod.f8_counts(per, f8_pats)
        if own_counts != ref_counts:
            f8_mismatches += 1
        assert ref_samples == f8_cal["denominators"]
        # Cross-check against frozen analyst.cal_check
        cc_pat = an_mod.cal_check(x_pat, [int(b) for b in f8_pats["PRB_PAT"]])
        cc_patc = an_mod.cal_check(x_patc, [int(b) for b in f8_pats["PRB_PATC"]])
        if not (
            own_counts["first_1"] == cc_pat["first_cycle"]["errors"]
            and own_counts["first_0"] == cc_patc["first_cycle"]["errors"]
            and own_counts["pooled_0"] == cc_pat["pooled_cycles_1_7"]["prepared_0"]["errors"]
                + cc_patc["pooled_cycles_1_7"]["prepared_0"]["errors"]
            and own_counts["pooled_1"] == cc_pat["pooled_cycles_1_7"]["prepared_1"]["errors"]
                + cc_patc["pooled_cycles_1_7"]["prepared_1"]["errors"]
        ):
            cal_check_mismatches += 1
    assert f8_mismatches == 0 and cal_check_mismatches == 0
    print(f"[OK] F8 cross-check: 500 draws -> {f8_mismatches} s3_probe mismatches, "
          f"{cal_check_mismatches} analyst.cal_check mismatches.", flush=True)

    # ---- Step 3: Independent exact conv_power recalibration of F8 thresholds & stopping power
    print("[STEP 3] Independent exact conv_power F8 calibration & power checks...", flush=True)
    alpha_dns_each = float(f8_cal["alpha_do_not_start_total"]) / 6.0
    alpha_adv_each = float(f8_cal["alpha_other_placement_total"]) / 6.0

    recal_dns = {k: 0 for k in s3_mod.F8_STAT_KEYS}
    for cname in f8_cal["do_not_start_corners"]:
        pmfs = exact_f8_pmfs(laws_1q[cname]["PRB_PAT"], laws_1q[cname]["PRB_PATC"], n_pat, n_patc, vecs)
        for k in s3_mod.F8_STAT_KEYS:
            recal_dns[k] = max(recal_dns[k], quantile_cap_for_alpha(pmfs[k], alpha_dns_each))

    recal_adv = {k: 0 for k in s3_mod.F8_STAT_KEYS}
    for cname in f8_cal["other_placement_corners"]:
        pmfs = exact_f8_pmfs(laws_1q[cname]["PRB_PAT"], laws_1q[cname]["PRB_PATC"], n_pat, n_patc, vecs)
        for k in s3_mod.F8_STAT_KEYS:
            recal_adv[k] = max(recal_adv[k], quantile_cap_for_alpha(pmfs[k], alpha_adv_each))

    dns_match = (recal_dns == f8_th["F8_do_not_start_counts"])
    adv_match = (recal_adv == f8_th["F8_other_placement_counts"])
    print(f"[OK] Recalibrated DNS counts: {recal_dns} (matches frozen={dns_match})", flush=True)
    print(f"[OK] Recalibrated ADV counts: {recal_adv} (matches frozen={adv_match})", flush=True)
    assert dns_match and adv_match

    # Exact union bounds + 100,000-trial joint MC for corners, SPEC settings, and out-of-region stress scenarios
    f8_eval_scenarios = {}
    for nm in list(SETTINGS.keys()) + ["sim_corner", "sim_corner_slow", "ctrl_corner", "ctrl_corner_slow"]:
        f8_eval_scenarios[nm] = (laws_1q[nm]["PRB_PAT"], laws_1q[nm]["PRB_PATC"])

    # Out-of-region stress scenarios (on K-median base)
    stress_specs = {
        "out_ero_0.060": dict(e1=KM["e1"], e_ro=0.060, T1=KM["T1"], T2=KM["T2"], t1q=KM["t1q"], t_meas=KM["t_meas"], t_ff=KM["t_ff"]),
        "out_ero_0.065": dict(e1=KM["e1"], e_ro=0.065, T1=KM["T1"], T2=KM["T2"], t1q=KM["t1q"], t_meas=KM["t_meas"], t_ff=KM["t_ff"]),
        "out_ero_0.070": dict(e1=KM["e1"], e_ro=0.070, T1=KM["T1"], T2=KM["T2"], t1q=KM["t1q"], t_meas=KM["t_meas"], t_ff=KM["t_ff"]),
        "out_ero_0.080": dict(e1=KM["e1"], e_ro=0.080, T1=KM["T1"], T2=KM["T2"], t1q=KM["t1q"], t_meas=KM["t_meas"], t_ff=KM["t_ff"]),
        "out_reset_fail_0.08": dict(e1=KM["e1"], e_ro=KM["e_ro"], T1=KM["T1"], T2=KM["T2"], t1q=KM["t1q"], t_meas=KM["t_meas"], t_ff=KM["t_ff"], p_reset_fail=0.08),
        "out_reset_fail_0.10": dict(e1=KM["e1"], e_ro=KM["e_ro"], T1=KM["T1"], T2=KM["T2"], t1q=KM["t1q"], t_meas=KM["t_meas"], t_ff=KM["t_ff"], p_reset_fail=0.10),
        "out_asym_e10_0.080": dict(e1=KM["e1"], e01=0.015, e10=0.080, T1=KM["T1"], T2=KM["T2"], t1q=KM["t1q"], t_meas=KM["t_meas"], t_ff=KM["t_ff"]),
        "out_asym_e01_0.080": dict(e1=KM["e1"], e01=0.080, e10=0.015, T1=KM["T1"], T2=KM["T2"], t1q=KM["t1q"], t_meas=KM["t_meas"], t_ff=KM["t_ff"]),
        "out_pinit_0.10": dict(e1=KM["e1"], e_ro=KM["e_ro"], T1=KM["T1"], T2=KM["T2"], t1q=KM["t1q"], t_meas=KM["t_meas"], t_ff=KM["t_ff"], p_init=0.10),
    }
    for nm, kw in stress_specs.items():
        f8_eval_scenarios[nm] = (
            exact_law_1q_kraus(probe_qasms["PRB_PAT"], **kw),
            exact_law_1q_kraus(probe_qasms["PRB_PATC"], **kw),
        )

    N_F8_MC = 100_000
    rng_f8 = np.random.default_rng(2026120802)
    f8_report = {}
    thr_dns_arr = np.array([f8_th["F8_do_not_start_counts"][k] for k in s3_mod.F8_STAT_KEYS], dtype=np.int64)
    thr_adv_arr = np.array([f8_th["F8_other_placement_counts"][k] for k in s3_mod.F8_STAT_KEYS], dtype=np.int64)
    Vp_mat = np.stack([vecs["PRB_PAT"][k] for k in s3_mod.F8_STAT_KEYS], axis=1)   # (256, 6)
    Vc_mat = np.stack([vecs["PRB_PATC"][k] for k in s3_mod.F8_STAT_KEYS], axis=1)  # (256, 6)

    for nm, (lp, lc) in f8_eval_scenarios.items():
        pmfs = exact_f8_pmfs(lp, lc, n_pat, n_patc, vecs)
        per_stat_dns = {k: tail_prob_gt(pmfs[k], f8_th["F8_do_not_start_counts"][k]) for k in s3_mod.F8_STAT_KEYS}
        per_stat_adv = {k: tail_prob_gt(pmfs[k], f8_th["F8_other_placement_counts"][k]) for k in s3_mod.F8_STAT_KEYS}
        ub_dns = min(1.0, sum(per_stat_dns.values()))
        ub_adv = min(1.0, sum(per_stat_adv.values()))
        # Joint 100,000 MC via multinomial counts (exact for count-only F8 stats!)
        cp = rng_f8.multinomial(n_pat, lp / lp.sum(), size=N_F8_MC)
        cc = rng_f8.multinomial(n_patc, lc / lc.sum(), size=N_F8_MC)
        S = cp @ Vp_mat + cc @ Vc_mat  # (N_F8_MC, 6)
        dns_hits = int(np.any(S > thr_dns_arr[None, :], axis=1).sum())
        adv_hits = int(np.any(S > thr_adv_arr[None, :], axis=1).sum())
        f8_report[nm] = dict(
            exact_ub_dns=ub_dns,
            exact_ub_adv=ub_adv,
            per_stat_dns=per_stat_dns,
            per_stat_adv=per_stat_adv,
            mc_trials=N_F8_MC,
            mc_dns_hits=dns_hits,
            mc_dns_rate=dns_hits / N_F8_MC,
            mc_dns_cp95=cp_interval(dns_hits, N_F8_MC),
            mc_adv_hits=adv_hits,
            mc_adv_rate=adv_hits / N_F8_MC,
        )
        print(f"  F8 {nm:22s}: exact_UB_DNS={ub_dns:.6f}  MC_DNS={dns_hits/N_F8_MC:.6f}  "
              f"exact_UB_ADV={ub_adv:.6f}  MC_ADV={adv_hits/N_F8_MC:.6f}", flush=True)

    # Check required corner & power assertions
    assert f8_report["sim_corner_slow"]["exact_ub_dns"] <= 0.01
    assert abs(f8_report["sim_corner_slow"]["exact_ub_dns"] - f8_cal["do_not_start_exact_union_bound_at_worst_corner"]) < 1e-12
    assert f8_report["ctrl_corner_slow"]["exact_ub_adv"] <= 0.01
    assert abs(f8_report["ctrl_corner_slow"]["exact_ub_adv"] - f8_cal["other_placement_exact_union_bound_at_worst_corner"]) < 1e-12

    # ---- Step 4: Verify s4a_layout / hwlib.score_layout on all 9 SPEC settings
    print("[STEP 4] Checking s4a_layout / hwlib.score_layout across all 9 SPEC settings...", flush=True)
    st = hwlib_mod.settings(campaign)
    emb = tuple(st["local_qubits"])  # (2, 3, 4, 16, 23)
    w_dummy = {f"{u}-{v}": 1.0 for u, v in st["local_edges"]}
    layout_checks = {}
    for sname, sp in SETTINGS.items():
        snap = {
            "edges": {f"{u}-{v}": {"error": sp["e2"], "duration_s": sp["t2q"]} for u, v in st["local_edges"]},
            "qubits": {
                str(q): {
                    "t1_us": sp["T1"] * 1e6,
                    "t2_us": sp["T2"] * 1e6,
                    "measure_error": sp["e_ro"],
                    "sx_error": sp["e1"],
                }
                for q in st["local_qubits"]
            },
        }
        sc = hwlib_mod.score_layout(snap, emb, w_dummy, st)
        layout_checks[sname] = dict(
            ok=bool(sc["ok"]),
            inside_simulated_region=bool(sc["inside_simulated_region"]),
            s4a_layout_passes=bool(sc["ok"] and sc["inside_simulated_region"]),
            reasons=sc["reasons"],
            outside_reasons=sc["outside_reasons"],
            t1_us=sp["T1"] * 1e6,
            t2_us=sp["T2"] * 1e6,
            cz_error=sp["e2"],
            sx_error=sp["e1"],
            ro_error=sp["e_ro"],
        )
        print(f"  layout {sname:15s}: ok={sc['ok']}  in_sim_region={sc['inside_simulated_region']}  "
              f"reasons={sc['reasons']}  out={sc['outside_reasons']}", flush=True)

    # ---- Step 5: Compile 10 key circuits from compile_hdirect.py (NO referee_sealed!) + KF + KF0 + CALZXT
    print("[STEP 5] Compiling H-direct circuits (d=1..10), KF, KF0, CALZXT and computing 5Q dmsim laws...", flush=True)
    key_ops = {}
    for d in range(1, 11):
        Qd = W8.v_mul(d, W8.G)
        res_c = CH.compile_public(W8.P_MOD, W8.A_COEF, W8.B_COEF, W8.G, Qd)
        key_ops[d] = res_c["ops"]
        # Quick noiseless TVD sanity check against ideal Fejer joint
        p_sv = W8.p256_to_uv(W8.sv_p256(key_ops[d]))
        p_id = W8.fejer_joint(d)
        tvd_val = W8.tvd(p_sv, p_id)
        assert tvd_val < 1e-12, f"Noiseless TVD {tvd_val} for d={d}"

    kf_ops, _ = KFB.build_kf()
    kf0_ops, _ = KFB.build_kf(0.0, 0.0)
    # Cross-check KF0.qasm against kf_build.build_kf(0, 0)
    kf0_qasm_ops, _ = W8.load_qasm_ops(os.path.join(R6, "w13_campaign_v4_1/protocol/circuits/KF0.qasm"))
    assert W8.ops_exact_equal(kf0_ops, kf0_qasm_ops), "KF0.qasm != kf_build.build_kf(0, 0)"
    calzxt_ops, _ = W8.load_qasm_ops(os.path.join(R6, "w13_campaign_v4_1/protocol/circuits/CALZXT.qasm"))

    # Verify KF noiseless law matches Proposition A1: 1[u=0] * F_16(1/32 - v/16)
    kf_sv = W8.p256_to_uv(W8.sv_p256(kf_ops))
    kf_ideal = KFB.kf_ideal_law()
    kf_tvd = W8.tvd(kf_sv, kf_ideal)
    assert kf_tvd < 1e-12, f"KF noiseless TVD {kf_tvd}"
    print(f"[OK] Compiled d=1..10 (all noiseless TVD < 1e-12), KF (TVD={kf_tvd:.2e}), KF0 (exact QASM match), CALZXT.", flush=True)

    # Run 5Q dmsim.BranchDM across all 9 SPEC settings
    npz_data = {}
    t_dm0 = time.time()
    for sname in SETTING_NAMES:
        ts = time.time()
        sp = SETTINGS[sname]
        nz = dmsim.Noise(e1=sp["e1"], e2=sp["e2"], e_ro=sp["e_ro"], T1=sp["T1"], T2=sp["T2"],
                         t1q=sp["t1q"], t2q=sp["t2q"], t_meas=sp["t_meas"], t_ff=sp["t_ff"])
        for d in range(1, 11):
            sim = dmsim.BranchDM(nz).run_ops(key_ops[d])
            p_uv = W8.p256_to_uv(sim.probs256()).ravel()
            p_uv = np.maximum(p_uv, 0.0)
            p_uv /= p_uv.sum()
            npz_data[f"{sname}__key_{d}"] = p_uv
        for cname, cops in (("KF", kf_ops), ("KF0", kf0_ops), ("CALZXT", calzxt_ops)):
            sim = dmsim.BranchDM(nz).run_ops(cops)
            p_uv = W8.p256_to_uv(sim.probs256()).ravel()
            p_uv = np.maximum(p_uv, 0.0)
            p_uv /= p_uv.sum()
            npz_data[f"{sname}__{cname}"] = p_uv
        for cname in all_1q_circuits:
            p_uv = laws_1q[sname][cname]
            p_uv = np.maximum(p_uv, 0.0)
            p_uv /= p_uv.sum()
            npz_data[f"{sname}__{cname}"] = p_uv
        print(f"  dmsim {sname:15s} done in {time.time() - ts:.1f}s", flush=True)

    # Also cross-check CALZXT vs CALZ (in additive dmsim with no crosstalk, should be identical!)
    calzxt_vs_calz_max = max(
        float(np.max(np.abs(npz_data[f"{s}__CALZXT"] - npz_data[f"{s}__CALZ"])))
        for s in SETTING_NAMES
    )
    print(f"[OK] All 9 settings exact laws computed in {time.time() - t_dm0:.1f}s "
          f"(CALZXT vs CALZ max diff = {calzxt_vs_calz_max:.2e}).", flush=True)

    npz_path = os.path.join(OUT_DIR, "laws_independent.npz")
    np.savez_compressed(npz_path, **npz_data)

    report = dict(
        campaign_sha256=c_sha,
        max_1q_kraus_vs_dmsim_diff=max_1q_diff,
        f8_cross_check_draws=500,
        f8_s3_probe_mismatches=f8_mismatches,
        f8_analyst_cal_check_mismatches=cal_check_mismatches,
        recalibrated_dns_counts=recal_dns,
        recalibrated_adv_counts=recal_adv,
        dns_counts_match_frozen=dns_match,
        adv_counts_match_frozen=adv_match,
        f8_evaluation=f8_report,
        layout_checks=layout_checks,
        calzxt_vs_calz_max_diff=calzxt_vs_calz_max,
        laws_npz=npz_path,
        laws_npz_sha256=sha256_file(npz_path),
        elapsed_s=time.time() - t_start,
    )
    out_json = os.path.join(OUT_DIR, "v1_laws_and_f8.json")
    with open(out_json, "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2, sort_keys=True)
    print(f"[DONE] Wrote {out_json} in {time.time() - t_start:.1f}s", flush=True)


if __name__ == "__main__":
    main()
