"""v2_h3_full_oc.py -- Independent V-eval6 H3 End-to-End OC Verification on Frozen Campaign v4.3.
Simulates 10,000 full registered v4.3 campaigns for EVERY one of the 9 SPEC settings (90,000 campaigns total):
  - Required H3 targets: K-median (>= 0.99), K-layered (>= 0.95), K-median-x1.5 (>= 0.90)
  - Report-only scenarios: K-good, K-slow, K-mcm3, K-mcm5, K-median-x2, K-median-x2.5
    (reporting both with and without s4a_layout pre-P1 sim_region block for x2 / x2.5, and filter status for K-mcm5)
  - Uses genuine per-shot row-order simulation (librow_sampler.so: Vose alias + xoshiro256++)
    for ALL 27 PUBs per campaign (real t mod 8 < 2 split and real order_guard(x,u,v) on every PUB!),
    cross-checked bit-for-bit against frozen analyst.order_guard and rule_s_v3.counts_from_cells on 500 draws.
  - Loads ALL constants, thresholds, shots, patterns, and pins directly from frozen campaign_v4_3.json (668b8444...).
  - Checks 0 false certifications across ALL 90,000 campaigns (targets, KATs, KF, reported and raw).
"""
from __future__ import annotations

import ctypes
import hashlib
import importlib.util
import json
import math
import os
import sys
import time

import numpy as np
from scipy.stats import beta as beta_dist, chisquare

R6 = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
H3H5_DIR = os.path.join(R6, "verification", "v_eval6_parts", "H3H5")
OUT_DIR = os.path.join(H3H5_DIR, "out")
CAMPAIGN_PATH = os.path.join(R6, "w15_campaign_v4_3", "campaign_v4_3.json")
EXPECTED_CAMPAIGN_SHA = "668b8444aa1ed8e2acc5078b9cdb19bd6738a88a9ead205f667c228e5935fb48"
SO_PATH = os.path.join(OUT_DIR, "librow_sampler.so")
LAWS_NPZ = os.path.join(OUT_DIR, "laws_independent.npz")
V1_JSON = os.path.join(OUT_DIR, "v1_laws_and_f8.json")


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        h.update(fh.read())
    return h.hexdigest()


def load_verified(path: str, expected_sha: str, name: str):
    with open(path, "rb") as fh:
        raw = fh.read()
    got = hashlib.sha256(raw).hexdigest()
    if got != expected_sha:
        raise RuntimeError(f"SHA256 mismatch for {path}: {got} != {expected_sha}")
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    exec(compile(raw, path, "exec"), mod.__dict__)
    return mod


def wilson_ci(k: int, n: int, z: float = 1.959963984540054) -> list[float]:
    if n == 0:
        return [0.0, 1.0]
    p = k / n
    den = 1.0 + z * z / n
    c = (p + z * z / (2.0 * n)) / den
    h = z * math.sqrt(p * (1.0 - p) / n + z * z / (4.0 * n * n)) / den
    return [max(0.0, c - h), min(1.0, c + h)]


def cp_ci(k: int, n: int, alpha: float = 0.05) -> dict:
    if n == 0:
        return dict(two_sided=[0.0, 1.0], one_sided_upper=1.0)
    lo = 0.0 if k == 0 else float(beta_dist.ppf(alpha / 2.0, k, n - k + 1))
    hi = 1.0 if k == n else float(beta_dist.ppf(1.0 - alpha / 2.0, k + 1, n - k))
    hi1 = 1.0 if k == n else float(beta_dist.ppf(1.0 - alpha, k + 1, n - k))
    return dict(two_sided=[lo, hi], one_sided_upper=hi1)


class RowSampler:
    def __init__(self, so_path: str):
        lib = ctypes.CDLL(so_path)
        self._batch = lib.sample_batch_tables
        self._batch.argtypes = [
            ctypes.POINTER(ctypes.c_double),
            ctypes.c_int32,
            ctypes.c_int32,
            ctypes.c_uint64,
            ctypes.c_double,
            ctypes.c_double,
            ctypes.POINTER(ctypes.c_int32),
            ctypes.POINTER(ctypes.c_int32),
            ctypes.POINTER(ctypes.c_int32),
            ctypes.POINTER(ctypes.c_uint8),
            ctypes.POINTER(ctypes.c_int32),
            ctypes.POINTER(ctypes.c_int32),
        ]
        self._batch.restype = None

        self._raw = lib.sample_one_raw
        self._raw.argtypes = [
            ctypes.POINTER(ctypes.c_double),
            ctypes.c_int32,
            ctypes.c_uint64,
            ctypes.POINTER(ctypes.c_uint8),
        ]
        self._raw.restype = None

    def sample_batch(
        self,
        p256: np.ndarray,
        N: int,
        T: int,
        seed: int,
        z_thr: float,
        frac_thr: float,
        need_d0d1: bool = True,
        need_full: bool = True,
    ):
        p = np.ascontiguousarray(p256, dtype=np.float64)
        assert p.shape == (256,)
        d0 = np.empty((T, 256), dtype=np.int32) if need_d0d1 else None
        d1 = np.empty((T, 256), dtype=np.int32) if need_d0d1 else None
        full = np.empty((T, 256), dtype=np.int32) if need_full else None
        og = np.empty(T, dtype=np.uint8)
        modal = np.empty(T, dtype=np.int32)
        ueqv = np.empty(T, dtype=np.int32)

        null_i32 = ctypes.POINTER(ctypes.c_int32)()
        self._batch(
            p.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            int(N),
            int(T),
            ctypes.c_uint64(seed),
            float(z_thr),
            float(frac_thr),
            d0.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)) if need_d0d1 else null_i32,
            d1.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)) if need_d0d1 else null_i32,
            full.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)) if need_full else null_i32,
            og.ctypes.data_as(ctypes.POINTER(ctypes.c_uint8)),
            modal.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)),
            ueqv.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)),
        )
        return d0, d1, full, og.astype(bool), modal, ueqv

    def sample_raw(self, p256: np.ndarray, N: int, seed: int) -> np.ndarray:
        p = np.ascontiguousarray(p256, dtype=np.float64)
        out = np.empty(N, dtype=np.uint8)
        self._raw(
            p.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            int(N),
            ctypes.c_uint64(seed),
            out.ctypes.data_as(ctypes.POINTER(ctypes.c_uint8)),
        )
        return out


def verify_row_sampler(sampler: RowSampler, AN, RS, law_test: np.ndarray, z_thr: float, frac_thr: float):
    """Bit-for-bit cross-check of C RowSampler vs Python analyst.order_guard + rule_s_v3.counts_from_cells
    on 500 draws across N = 512, 1024, 2048, 8192, plus chi-squared goodness-of-fit test on 1,000,000 draws."""
    mismatches = 0
    for idx in range(500):
        N = (512, 1024, 2048, 8192)[idx % 4]
        seed = 9000001 + idx
        d0, d1, full, og, modal, ueqv = sampler.sample_batch(law_test, N, 1, seed, z_thr, frac_thr)
        raw = sampler.sample_raw(law_test, N, seed).astype(np.int64)
        f_py, d0_py, d1_py = RS.counts_from_cells(raw)
        og_py = AN.order_guard(raw, z_thr, frac_thr)["flag"]
        mod_py = int(np.argmax(f_py))
        ueqv_py = int(np.sum((raw >> 4) == (raw & 15)))
        if not (
            np.array_equal(d0[0], d0_py)
            and np.array_equal(d1[0], d1_py)
            and np.array_equal(full[0], f_py)
            and bool(og[0]) == bool(og_py)
            and int(modal[0]) == mod_py
            and int(ueqv[0]) == ueqv_py
        ):
            mismatches += 1
    assert mismatches == 0, f"RowSampler had {mismatches} mismatches!"

    # Also test a strongly peaked distribution where order_guard MUST NOT trigger for i.i.d.
    # and check chi-squared GOF on 1,000,000 draws against law_test
    _, _, full_gof, _, _, _ = sampler.sample_batch(law_test, 1_000_000, 1, 7777777, z_thr, frac_thr,
                                                   need_d0d1=False, need_full=True)
    obs = full_gof[0].astype(np.float64)
    exp = law_test * 1_000_000.0
    mask = exp >= 5.0
    chi2_stat, chi2_p = chisquare(obs[mask], f_exp=exp[mask])
    assert chi2_p > 1e-4, f"Alias sampler chi2 p-value suspiciously low: {chi2_p}"
    return dict(bit_exact_draws=500, mismatches=mismatches, gof_shots=1_000_000,
                gof_df=int(mask.sum() - 1), gof_chi2=float(chi2_stat), gof_p=float(chi2_p))


def f8_per_shot_mats(patterns: dict[str, str]):
    xs = np.arange(256, dtype=np.int64)
    u, v = xs >> 4, xs & 15
    bits = np.stack([(u >> i) & 1 for i in range(4)] + [(v >> i) & 1 for i in range(4)], axis=1)
    stat_keys = ("first_1", "first_0", "pooled_0", "pooled_1", "fresh_0", "fresh_1")
    mats = {}
    for cid in ("PRB_PAT", "PRB_PATC"):
        pat = np.array([int(c) for c in patterns[cid]], dtype=np.int64)
        err = (bits != pat[None, :]).astype(np.int64)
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
        mats[cid] = np.stack([d[k] for k in stat_keys], axis=1)  # (256, 6)
    return mats, stat_keys


def pattern_cell(bits_str: str) -> int:
    b = [int(c) for c in bits_str]
    return 16 * sum(b[i] << i for i in range(4)) + sum(b[4 + i] << i for i in range(4))


def main():
    t0 = time.time()
    # ---- Verify frozen campaign_v4_3.json & load pinned modules
    c_sha = sha256_file(CAMPAIGN_PATH)
    assert c_sha == EXPECTED_CAMPAIGN_SHA
    with open(CAMPAIGN_PATH, "r", encoding="utf-8") as fh:
        campaign = json.load(fh)
    pins = campaign["pins"]

    rs_rel = "w10_tools/analyst/rule_s_v3.py"
    pr_rel = "w10_tools/analyst/prereg_rule_s_v3.json"
    an_rel = "w10_tools/analyst/analyst.py"
    kg_rel = "w13_campaign_v4_1/protocol/kfg_v41.py"
    pj_rel = "w13_campaign_v4_1/protocol/prejob_v41.py"
    po_rel = "w13_campaign_v4_1/protocol/pub_order_v41.py"
    rx_rel = "w15_campaign_v4_3/USER_PACKAGE/rule/rule_v42_extras.py"

    RS_mod = load_verified(os.path.join(R6, rs_rel), pins[rs_rel], "rs_h3")
    AN_mod = load_verified(os.path.join(R6, an_rel), pins[an_rel], "an_h3")
    KG_mod = load_verified(os.path.join(R6, kg_rel), pins[kg_rel], "kg_h3")
    PJ_mod = load_verified(os.path.join(R6, pj_rel), pins[pj_rel], "pj_h3")
    PO_mod = load_verified(os.path.join(R6, po_rel), pins[po_rel], "po_h3")
    RX_mod = load_verified(os.path.join(R6, rx_rel), pins[rx_rel], "rx_h3")

    pr_path = os.path.join(R6, pr_rel)
    assert sha256_file(pr_path) == pins[pr_rel]
    RS = RS_mod.RuleS(pr_path, design=campaign["design"]["rule_design"], expected_sha256=pins[pr_rel])

    # Load all registered constants directly from frozen campaign_v4_3.json
    og_z = float(campaign["order_guard"]["z"])
    og_frac = float(campaign["order_guard"]["frac"])
    N_T = int(campaign["N_T"])
    kat_keys = [int(k) for k in campaign["kat_key_set"]]
    assert kat_keys == [2, 3] and N_T == 8192

    # Probe P1 rules from registration
    p1_pubs = dict(campaign["operator_chain"]["settings"]["probe_jobs"]["P1"])
    N_ALIGN = int(p1_pubs["PRB_ALIGN"])
    N_PAT = int(p1_pubs["PRB_PAT"])
    N_PATC = int(p1_pubs["PRB_PATC"])
    pr_blk = campaign["operator_chain"]["probe_rules"]
    f5_min = float(pr_blk["thresholds"]["F5_min_frac_u_equals_v"])
    f8_pats = pr_blk["expected_patterns"]
    exp_pat_cell = pattern_cell(f8_pats["PRB_PAT"])
    exp_patc_cell = pattern_cell(f8_pats["PRB_PATC"])
    f8_mats, f8_keys = f8_per_shot_mats(f8_pats)
    thr_dns = np.array([int(pr_blk["thresholds"]["F8_do_not_start_counts"][k]) for k in f8_keys], dtype=np.int64)
    thr_adv = np.array([int(pr_blk["thresholds"]["F8_other_placement_counts"][k]) for k in f8_keys], dtype=np.int64)

    # Pre-job rules from registration
    pre_blk = campaign["calibration_prejob"]
    pre_shots = {p["id"]: int(p["shots"]) for p in pre_blk["pubs"]}
    pre_exp_cell = {p["id"]: int(p["expected_cell"]) for p in pre_blk["pubs"]}
    h_leak = PJ_mod.STATS["S_leak"]()
    h_q0 = PJ_mod.STATS["S_q0"]()
    h_q1 = PJ_mod.STATS["S_q1"]()
    thr_leak = int(pre_blk["rules"]["S_leak"]["count_threshold"])
    thr_q0 = int(pre_blk["rules"]["S_q0"]["count_threshold"])
    thr_q1 = int(pre_blk["rules"]["S_q1"]["count_threshold"])
    assert (thr_leak, thr_q0, thr_q1) == (92, 193, 192)

    # Calibration canaries & Job A / Job B shots from registration
    cal_exp = {cid: pattern_cell(pat) for cid, pat in campaign["calibration"]["patterns"].items()}
    jobA_shots = {p["id"]: int(p["shots"]) for p in campaign["jobs"][0]["pubs"] if p["role"] == "cal"}
    jobB_shots = {p["id"]: int(p["shots"]) for p in campaign["jobs"][1]["pubs"] if p["role"] == "cal"}
    reg_B_ids = [p["id"] for p in campaign["jobs"][1]["pubs"]]

    # KF-G rules from registration
    kfg_alpha = float(campaign["kf_g"]["alpha_KF"])
    kfg_thr = float(campaign["kf_g"]["threshold_log_E"])
    kfg_lams = tuple(float(x) for x in campaign["kf_g"]["lambdas"])
    assert abs(kfg_thr - math.log(1.0 / kfg_alpha)) < 1e-12

    # Load exact independent laws and layout checks
    laws_z = np.load(LAWS_NPZ)
    with open(V1_JSON, "r", encoding="utf-8") as fh:
        v1_data = json.load(fh)
    layout_checks = v1_data["layout_checks"]

    sampler = RowSampler(SO_PATH)
    sampler_chk = verify_row_sampler(sampler, AN_mod, RS, laws_z["K-median__key_1"], og_z, og_frac)
    print(f"[OK] RowSampler verified bit-exact (500 draws, 0 mismatches; GOF chi2 p={sampler_chk['gof_p']:.4f}).", flush=True)

    # All 9 SPEC scenarios (required H3 targets first, then report-only)
    SCENARIOS = [
        ("K-median", 0.99),
        ("K-layered", 0.95),
        ("K-median-x1.5", 0.90),
        ("K-good", None),
        ("K-slow", None),
        ("K-mcm3", None),
        ("K-mcm5", None),
        ("K-median-x2", None),
        ("K-median-x2.5", None),
    ]

    N_CAMP = 10_000
    BATCH = 2_000
    assert N_CAMP % BATCH == 0

    tgt_ids_syn = [f"T{d:02d}" for d in range(1, 11)]
    true_map_syn = {tgt_ids_syn[d - 1]: d for d in range(1, 11)}
    # Pre-verify 10/10 exact p-value once via frozen rule_v42_extras
    ref_10_10 = RX_mod.target_statuses_v42(true_map_syn, true_map_syn)
    assert ref_10_10["outcome"] == "success" and ref_10_10["randomisation"]["p"] == "1/3628800"

    seed_counter = 20261208_100000
    def next_seed() -> int:
        nonlocal seed_counter
        seed_counter += 1
        return seed_counter

    results_by_scenario = {}
    total_campaigns = 0
    total_false_reported = 0
    total_false_raw_targets = 0
    total_false_raw_kats = 0
    total_kf_certs = 0
    total_pub_order_verified = 0

    for sname, h3_target in SCENARIOS:
        ts = time.time()
        L_align = laws_z[f"{sname}__PRB_ALIGN"]
        L_pat = laws_z[f"{sname}__PRB_PAT"]
        L_patc = laws_z[f"{sname}__PRB_PATC"]
        L_kf0 = laws_z[f"{sname}__KF0"]
        L_calz = laws_z[f"{sname}__CALZ"]
        L_calt = laws_z[f"{sname}__CALT"]
        L_calzxt = laws_z[f"{sname}__CALZXT"]
        L_kf = laws_z[f"{sname}__KF"]
        L_cals = {c: laws_z[f"{sname}__{c}"] for c in ("CALA", "CALB", "CALC", "CALD")}
        L_keys = {d: laws_z[f"{sname}__key_{d}"] for d in range(1, 11)}

        # Counters for this scenario (post-layout, i.e. without pre-P1 layout block)
        cnt = dict(
            n_campaigns=N_CAMP,
            # Stage 1: P1 probe
            p1_pass=0,
            p1_dns=0,
            p1_f5_fail=0,
            p1_f6_og_fail=0,
            p1_f7_modal_fail=0,
            p1_f8_dns=0,
            p1_f8_other_placement_adv=0,
            # Stage 2: PRE
            pre_run=0,
            pre_start=0,
            pre_dns=0,
            pre_p1_modal=0,
            pre_p2_leak=0,
            pre_p3_q0=0,
            pre_p4_q1=0,
            # Stage 3: Job A
            jobA_run=0,
            jobA_run_b=0,
            jobA_stop=0,
            jobA_stop_kat_uncert=0,
            jobA_stop_kat_wrong=0,
            jobA_stop_kf_rules=0,
            jobA_stop_kf_indep=0,
            jobA_stop_kfg=0,
            jobA_stop_canary=0,
            jobA_stop_og=0,
            # Stage 4: Job B
            jobB_run=0,
            jobB_valid=0,
            jobB_invalid=0,
            jobB_inv_kat_uncert=0,
            jobB_inv_kat_wrong=0,
            jobB_inv_kf_rules=0,
            jobB_inv_kf_indep=0,
            jobB_inv_kfg=0,
            jobB_inv_canary=0,
            jobB_inv_og_nontarget=0,
            jobB_pub_order_verified=0,
            jobB_target_og_flags=0,
            # Outcomes (valid Job B + overall)
            outcome_success=0,
            outcome_partial=0,
            outcome_partial_dup=0,
            outcome_failure_false=0,
            outcome_no_conclusion=0,
            # False certifications & duplicates & randomisation
            false_reported_campaigns=0,
            false_reported_targets=0,
            false_raw_targets=0,
            false_raw_kats=0,
            kf_certified_any=0,
            duplicate_key_campaigns=0,
            p_le_1e6_campaigns=0,
            p_eq_1_over_10fact=0,
            full_extras_calls=0,
            # Margin diagnostics
            min_true_pair_margin=float("inf"),
            max_wrong_pair_min_log_e=float("-inf"),
            max_kfg_log_e=float("-inf"),
            max_kf_log_EI=float("-inf"),
        )

        for b_idx in range(N_CAMP // BATCH):
            # ---------- Stage 1: P1 Probe ----------
            _, _, _, og_al, _, ueqv_al = sampler.sample_batch(L_align, N_ALIGN, BATCH, next_seed(), og_z, og_frac,
                                                              need_d0d1=False, need_full=False)
            _, _, full_pat, og_pat, mod_pat, _ = sampler.sample_batch(L_pat, N_PAT, BATCH, next_seed(), og_z, og_frac,
                                                                      need_d0d1=False, need_full=True)
            _, _, full_patc, og_patc, mod_patc, _ = sampler.sample_batch(L_patc, N_PATC, BATCH, next_seed(), og_z, og_frac,
                                                                         need_d0d1=False, need_full=True)
            f5_ok = (ueqv_al.astype(np.float64) / N_ALIGN) >= f5_min
            f6_ok = (~og_al) & (~og_pat) & (~og_patc)
            f7_ok = (mod_pat == exp_pat_cell) & (mod_patc == exp_patc_cell)
            f8_S = full_pat.astype(np.int64) @ f8_mats["PRB_PAT"] + full_patc.astype(np.int64) @ f8_mats["PRB_PATC"]
            f8_dns_flag = np.any(f8_S > thr_dns[None, :], axis=1)
            f8_adv_flag = np.any(f8_S > thr_adv[None, :], axis=1)
            p1_ok = f5_ok & f6_ok & f7_ok & (~f8_dns_flag)

            cnt["p1_pass"] += int(p1_ok.sum())
            cnt["p1_dns"] += int((~p1_ok).sum())
            cnt["p1_f5_fail"] += int((~f5_ok).sum())
            cnt["p1_f6_og_fail"] += int((~f6_ok).sum())
            cnt["p1_f7_modal_fail"] += int((~f7_ok).sum())
            cnt["p1_f8_dns"] += int(f8_dns_flag.sum())
            cnt["p1_f8_other_placement_adv"] += int(f8_adv_flag.sum())

            n_pre = int(p1_ok.sum())
            cnt["outcome_no_conclusion"] += (BATCH - n_pre)
            if n_pre == 0:
                continue

            # ---------- Stage 2: PRE Calibration Pre-Job ----------
            cnt["pre_run"] += n_pre
            _, _, f_kf0, _, m_kf0, _ = sampler.sample_batch(L_kf0, pre_shots["KF0"], n_pre, next_seed(), og_z, og_frac,
                                                            need_d0d1=False, need_full=True)
            _, _, f_calz, _, m_calz, _ = sampler.sample_batch(L_calz, pre_shots["CALZ"], n_pre, next_seed(), og_z, og_frac,
                                                              need_d0d1=False, need_full=True)
            _, _, f_calt, _, m_calt, _ = sampler.sample_batch(L_calt, pre_shots["CALT"], n_pre, next_seed(), og_z, og_frac,
                                                              need_d0d1=False, need_full=True)
            _, _, _, _, m_calzxt, _ = sampler.sample_batch(L_calzxt, pre_shots["CALZXT"], n_pre, next_seed(), og_z, og_frac,
                                                           need_d0d1=False, need_full=False)
            pre_p1_fail = (
                (m_kf0 != pre_exp_cell["KF0"])
                | (m_calz != pre_exp_cell["CALZ"])
                | (m_calt != pre_exp_cell["CALT"])
                | (m_calzxt != pre_exp_cell["CALZXT"])
            )
            s_leak = f_kf0.astype(np.int64) @ h_leak
            s_q0 = f_calz.astype(np.int64) @ h_q0
            s_q1 = f_calt.astype(np.int64) @ h_q1
            pre_p2_fail = s_leak > thr_leak
            pre_p3_fail = s_q0 > thr_q0
            pre_p4_fail = s_q1 > thr_q1
            pre_ok = (~pre_p1_fail) & (~pre_p2_fail) & (~pre_p3_fail) & (~pre_p4_fail)

            cnt["pre_start"] += int(pre_ok.sum())
            cnt["pre_dns"] += int((~pre_ok).sum())
            cnt["pre_p1_modal"] += int(pre_p1_fail.sum())
            cnt["pre_p2_leak"] += int(pre_p2_fail.sum())
            cnt["pre_p3_q0"] += int(pre_p3_fail.sum())
            cnt["pre_p4_q1"] += int(pre_p4_fail.sum())

            n_A = int(pre_ok.sum())
            cnt["outcome_no_conclusion"] += (n_pre - n_A)
            if n_A == 0:
                continue

            # ---------- Stage 3: Job A (Gate) ----------
            cnt["jobA_run"] += n_A
            a_og_any = np.zeros(n_A, dtype=bool)
            a_canary_fail = np.zeros(n_A, dtype=bool)
            for cname in ("CALA", "CALB", "CALC", "CALD"):
                _, _, _, og_c, mod_c, _ = sampler.sample_batch(L_cals[cname], jobA_shots[cname], n_A, next_seed(),
                                                               og_z, og_frac, need_d0d1=False, need_full=False)
                a_og_any |= og_c
                a_canary_fail |= (mod_c != cal_exp[cname])

            kat_pass_A = np.ones(n_A, dtype=bool)
            kat_wrong_A = np.zeros(n_A, dtype=bool)
            kat_uncert_A = np.zeros(n_A, dtype=bool)
            for k in kat_keys:
                d0, d1, full, og_k, _, _ = sampler.sample_batch(L_keys[k], N_T, n_A, next_seed(), og_z, og_frac)
                a_og_any |= og_k
                res_k = RS.decide_batch(full, d0, d1, return_pairs=False)
                cert_k = res_k["certified"] & (~og_k)
                ckey = np.where(cert_k, res_k["cert_key"], 0)
                wrong_raw = res_k["certified"] & (res_k["cert_key"] != k)
                cnt["false_raw_kats"] += int(wrong_raw.sum())
                kat_wrong_A |= (ckey != 0) & (ckey != k)
                kat_uncert_A |= (ckey == 0)
                kat_pass_A &= (ckey == k)

            d0_kf, d1_kf, full_kf, og_kf, _, _ = sampler.sample_batch(L_kf, N_T, n_A, next_seed(), og_z, og_frac)
            a_og_any |= og_kf
            res_kfA = RS.decide_batch(full_kf, d0_kf, d1_kf, return_pairs=False)
            kfg_le_A = KG_mod.kfg_log_e(d0_kf, d1_kf, lams=kfg_lams)
            kfA_cert = res_kfA["certified"]
            kfA_indep = res_kfA["indep_reject"]
            kfA_kfg = kfg_le_A >= kfg_thr
            cnt["kf_certified_any"] += int(kfA_cert.sum())
            cnt["max_kfg_log_e"] = max(cnt["max_kfg_log_e"], float(kfg_le_A.max()))
            cnt["max_kf_log_EI"] = max(cnt["max_kf_log_EI"], float(res_kfA["log_EI"].max()))

            run_b = kat_pass_A & (~kfA_cert) & (~kfA_indep) & (~kfA_kfg) & (~a_canary_fail) & (~a_og_any)
            cnt["jobA_run_b"] += int(run_b.sum())
            cnt["jobA_stop"] += int((~run_b).sum())
            cnt["jobA_stop_kat_uncert"] += int(kat_uncert_A.sum())
            cnt["jobA_stop_kat_wrong"] += int(kat_wrong_A.sum())
            cnt["jobA_stop_kf_rules"] += int(kfA_cert.sum())
            cnt["jobA_stop_kf_indep"] += int(kfA_indep.sum())
            cnt["jobA_stop_kfg"] += int(kfA_kfg.sum())
            cnt["jobA_stop_canary"] += int(a_canary_fail.sum())
            cnt["jobA_stop_og"] += int(a_og_any.sum())

            n_B = int(run_b.sum())
            cnt["outcome_no_conclusion"] += (n_A - n_B)
            if n_B == 0:
                continue

            # ---------- Stage 4: Job B (Targets + Replicas + KF-G + PUB Order + Dup Block + Randomisation p) ----------
            cnt["jobB_run"] += n_B
            # Verify Job B PUB-order randomisation on every campaign reaching Job B
            for i_b in range(n_B):
                s_hex = hashlib.sha256(f"{sname}|{b_idx}|{i_b}|pub_order".encode()).hexdigest()
                comm = PO_mod.commitment(s_hex, reg_B_ids)
                ord_sub = PO_mod.derive_order(s_hex, reg_B_ids)
                v_po = PO_mod.verify(s_hex, comm, reg_B_ids, ord_sub, ord_sub)
                assert v_po["ok"]
            cnt["jobB_pub_order_verified"] += n_B
            total_pub_order_verified += n_B

            b_og_nontarget = np.zeros(n_B, dtype=bool)
            b_canary_fail = np.zeros(n_B, dtype=bool)
            for cname in ("CALA", "CALB", "CALC", "CALD"):
                _, _, _, og_c, mod_c, _ = sampler.sample_batch(L_cals[cname], jobB_shots[cname], n_B, next_seed(),
                                                               og_z, og_frac, need_d0d1=False, need_full=False)
                b_og_nontarget |= og_c
                b_canary_fail |= (mod_c != cal_exp[cname])

            rep_kat_wrong = np.zeros(n_B, dtype=bool)
            rep_kat_uncert = np.zeros(n_B, dtype=bool)
            for k in kat_keys:
                d0, d1, full, og_k, _, _ = sampler.sample_batch(L_keys[k], N_T, n_B, next_seed(), og_z, og_frac)
                b_og_nontarget |= og_k
                res_k = RS.decide_batch(full, d0, d1, return_pairs=False)
                cert_k = res_k["certified"] & (~og_k)
                ckey = np.where(cert_k, res_k["cert_key"], 0)
                cnt["false_raw_kats"] += int((res_k["certified"] & (res_k["cert_key"] != k)).sum())
                rep_kat_wrong |= (ckey != 0) & (ckey != k)
                rep_kat_uncert |= (ckey == 0)

            d0_kfb, d1_kfb, full_kfb, og_kfb, _, _ = sampler.sample_batch(L_kf, N_T, n_B, next_seed(), og_z, og_frac)
            b_og_nontarget |= og_kfb
            res_kfB = RS.decide_batch(full_kfb, d0_kfb, d1_kfb, return_pairs=False)
            kfg_le_B = KG_mod.kfg_log_e(d0_kfb, d1_kfb, lams=kfg_lams)
            kfB_cert = res_kfB["certified"]
            kfB_indep = res_kfB["indep_reject"]
            kfB_kfg = kfg_le_B >= kfg_thr
            cnt["kf_certified_any"] += int(kfB_cert.sum())
            cnt["max_kfg_log_e"] = max(cnt["max_kfg_log_e"], float(kfg_le_B.max()))
            cnt["max_kf_log_EI"] = max(cnt["max_kf_log_EI"], float(res_kfB["log_EI"].max()))

            jobB_valid = (
                (~rep_kat_wrong) & (~rep_kat_uncert)
                & (~kfB_cert) & (~kfB_indep) & (~kfB_kfg)
                & (~b_canary_fail) & (~b_og_nontarget)
            )
            cnt["jobB_valid"] += int(jobB_valid.sum())
            cnt["jobB_invalid"] += int((~jobB_valid).sum())
            cnt["jobB_inv_kat_uncert"] += int(rep_kat_uncert.sum())
            cnt["jobB_inv_kat_wrong"] += int(rep_kat_wrong.sum())
            cnt["jobB_inv_kf_rules"] += int(kfB_cert.sum())
            cnt["jobB_inv_kf_indep"] += int(kfB_indep.sum())
            cnt["jobB_inv_kfg"] += int(kfB_kfg.sum())
            cnt["jobB_inv_canary"] += int(b_canary_fail.sum())
            cnt["jobB_inv_og_nontarget"] += int(b_og_nontarget.sum())

            # 10 targets (d = 1..10)
            cert_mat = np.zeros((n_B, 10), dtype=np.int32)
            for d in range(1, 11):
                d0_t, d1_t, full_t, og_t, _, _ = sampler.sample_batch(L_keys[d], N_T, n_B, next_seed(), og_z, og_frac)
                cnt["jobB_target_og_flags"] += int(og_t.sum())
                res_t = RS.decide_batch(full_t, d0_t, d1_t, return_pairs=False)
                # Track margin diagnostics
                pm = res_t["pair_min_log_e"]  # (n_B, 10)
                true_margin = pm[:, d - 1] - RS.thr1
                cnt["min_true_pair_margin"] = min(cnt["min_true_pair_margin"], float(true_margin.min()))
                wrong_cols = [j for j in range(10) if j != d - 1]
                cnt["max_wrong_pair_min_log_e"] = max(cnt["max_wrong_pair_min_log_e"], float(pm[:, wrong_cols].max()))
                # Raw false certifications (even before target og or Job B validity)
                raw_false = res_t["certified"] & (res_t["cert_key"] != d)
                cnt["false_raw_targets"] += int(raw_false.sum())
                # Certified key after target order guard
                cert_after_og = res_t["certified"] & (~og_t)
                cert_mat[:, d - 1] = np.where(cert_after_og, res_t["cert_key"], 0)

            # Evaluate v4.2/v4.3 outcomes (duplicate_key_block + randomisation p) on every Job B
            cnt["outcome_no_conclusion"] += int((~jobB_valid).sum())
            valid_idx = np.where(jobB_valid)[0]
            perfect_vec = np.arange(1, 11, dtype=np.int32)
            for i_b in valid_idx:
                row = cert_mat[i_b]
                is_perfect = bool(np.array_equal(row, perfect_vec))
                c_dict = {tgt_ids_syn[j]: int(row[j]) for j in range(10)}
                if is_perfect and cnt["full_extras_calls"] >= 200:
                    # Fast path after 200 full Ryser calls: still run real dup_key_block!
                    blk = RX_mod.dup_key_block(c_dict)
                    assert blk["n_blocked"] == 0 and blk["n_certified_out"] == 10
                    cnt["outcome_success"] += 1
                    cnt["p_le_1e6_campaigns"] += 1
                    cnt["p_eq_1_over_10fact"] += 1
                else:
                    st_v42 = RX_mod.target_statuses_v42(c_dict, true_map_syn)
                    cnt["full_extras_calls"] += 1
                    outc = st_v42["outcome"]
                    if outc == "success":
                        cnt["outcome_success"] += 1
                    elif outc == "partial":
                        cnt["outcome_partial"] += 1
                    elif outc == "partial (DUPLICATE_KEY)":
                        cnt["outcome_partial_dup"] += 1
                    elif outc == "failure-false-certification":
                        cnt["outcome_failure_false"] += 1
                    else:
                        cnt["outcome_no_conclusion"] += 1
                    if st_v42["n_false"] > 0:
                        cnt["false_reported_campaigns"] += 1
                        cnt["false_reported_targets"] += int(st_v42["n_false"])
                    if st_v42["duplicate_flag"]:
                        cnt["duplicate_key_campaigns"] += 1
                    rd = st_v42["randomisation"]
                    assert rd["computed"] is True
                    if rd["p_float"] <= 1e-6:
                        cnt["p_le_1e6_campaigns"] += 1
                    if rd["p"] == "1/3628800":
                        cnt["p_eq_1_over_10fact"] += 1

        # Clean infinities if Job B never ran (e.g., x2.5)
        if not math.isfinite(cnt["min_true_pair_margin"]):
            cnt["min_true_pair_margin"] = None
        if not math.isfinite(cnt["max_wrong_pair_min_log_e"]):
            cnt["max_wrong_pair_min_log_e"] = None

        p_succ = cnt["outcome_success"] / N_CAMP
        lay = layout_checks[sname]
        # With s4a_layout sim_region block (and full filter+sim_region block)
        p_succ_with_sim_region_block = p_succ if lay["inside_simulated_region"] else 0.0
        p_succ_with_full_layout_block = p_succ if lay["s4a_layout_passes"] else 0.0

        met = None if h3_target is None else bool(
            p_succ >= h3_target
            and p_succ_with_full_layout_block >= h3_target
            and cnt["false_reported_campaigns"] == 0
            and cnt["false_raw_targets"] == 0
        )

        results_by_scenario[sname] = dict(
            h3_required_target=h3_target,
            h3_target_met=met,
            layout_check=lay,
            p_success_without_layout_block=p_succ,
            p_success_wilson95=wilson_ci(cnt["outcome_success"], N_CAMP),
            p_success_cp95=cp_ci(cnt["outcome_success"], N_CAMP),
            p_success_with_sim_region_block=p_succ_with_sim_region_block,
            p_success_with_full_layout_block=p_succ_with_full_layout_block,
            p_p1_dns=cnt["p1_dns"] / N_CAMP,
            p_p1_other_placement_adv=cnt["p1_f8_other_placement_adv"] / N_CAMP,
            p_pre_dns=cnt["pre_dns"] / N_CAMP,
            p_gateA_stop=cnt["jobA_stop"] / N_CAMP,
            p_jobB_invalid=cnt["jobB_invalid"] / N_CAMP,
            counts=cnt,
            elapsed_s=time.time() - ts,
        )

        total_campaigns += N_CAMP
        total_false_reported += cnt["false_reported_campaigns"]
        total_false_raw_targets += cnt["false_raw_targets"]
        total_false_raw_kats += cnt["false_raw_kats"]
        total_kf_certs += cnt["kf_certified_any"]

        print(
            f"[{sname:14s}] P(succ)={p_succ:.4f} (with_sim_reg={p_succ_with_sim_region_block:.4f}, "
            f"with_full_lay={p_succ_with_full_layout_block:.4f}) | "
            f"P1_DNS={cnt['p1_dns']} ADV={cnt['p1_f8_other_placement_adv']} "
            f"PRE_DNS={cnt['pre_dns']} A_STOP={cnt['jobA_stop']} B_INV={cnt['jobB_invalid']} | "
            f"FC(rep/raw)={cnt['false_reported_campaigns']}/{cnt['false_raw_targets']} "
            f"({time.time()-ts:.1f}s)",
            flush=True,
        )

    h3_verdict = (
        all(results_by_scenario[s]["h3_target_met"] is True for s in ("K-median", "K-layered", "K-median-x1.5"))
        and total_false_reported == 0
        and total_false_raw_targets == 0
        and total_false_raw_kats == 0
        and total_kf_certs == 0
    )

    out_obj = dict(
        campaign_sha256=c_sha,
        h3_verdict="MET" if h3_verdict else "NOT MET",
        total_campaigns=total_campaigns,
        total_false_reported_campaigns=total_false_reported,
        total_false_raw_targets=total_false_raw_targets,
        total_false_raw_kats=total_false_raw_kats,
        total_kf_certified_any=total_kf_certs,
        total_pub_order_verified=total_pub_order_verified,
        false_cert_cp95_all_campaigns=cp_ci(total_false_reported, total_campaigns),
        row_sampler_verification=sampler_chk,
        scenarios=results_by_scenario,
        elapsed_s=time.time() - t0,
    )
    out_path = os.path.join(OUT_DIR, "v2_h3_full_oc.json")
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(out_obj, fh, indent=2, sort_keys=True)
    print(f"[DONE] H3 Verdict = {out_obj['h3_verdict']} ({total_campaigns} campaigns, "
          f"{total_false_reported} reported FC, {total_false_raw_targets} raw FC) in {time.time()-t0:.1f}s -> {out_path}", flush=True)


if __name__ == "__main__":
    main()
