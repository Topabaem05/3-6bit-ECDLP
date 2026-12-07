"""v4_h5_nulls_mc.py -- Independent V-eval6 H5 4-Null-Family Monte Carlo Verification (>= 100,000 each; 418,000 total).
Runs 4 independent null families through FROZEN rule_s_v3.py (b1f699dd...), kfg_v41.py (e4ecfae1...),
and rule_v42_extras.py v3 (19da1351...) using genuine row-order sampling (librow_sampler.so + order_guard):
  1. Uniform null: 100,000 tables (N = 8,192)
  2. Product-of-marginals null: 100,000 tables (25k ideal Shor marginals, 25k KF noiseless product,
     25k asymmetric bit-biased product, 25k random Dirichlet alpha=0.25 peaked products)
  3. Wrong-key noisy circuit null: 100,000 tables across all 10 keys & all 9 SPEC settings
     (20k K-median, 20k K-layered, 20k x1.5, 5k each K-good/K-slow/K-mcm3/K-mcm5, 10k x2, 10k x2.5)
  4. KF noisy circuit null: 100,000 tables across K-median (34k), K-layered (33k), K-median-x1.5 (33k)
     PLUS 18,000 extra tables across the remaining 6 SPEC settings (3k each) -> 118,000 total KF null tables,
     checking BOTH Rule S certification/indep rate AND KF-G alarm rate!
Verifies 0 false certifications across ALL 418,000 null tables and reports exact 95% Clopper-Pearson upper bounds.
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
from scipy.stats import beta as beta_dist

R6 = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
H3H5_DIR = os.path.join(R6, "verification", "v_eval6_parts", "H3H5")
OUT_DIR = os.path.join(H3H5_DIR, "out")
CAMPAIGN_PATH = os.path.join(R6, "w15_campaign_v4_3", "campaign_v4_3.json")
EXPECTED_CAMPAIGN_SHA = "668b8444aa1ed8e2acc5078b9cdb19bd6738a88a9ead205f667c228e5935fb48"
SO_PATH = os.path.join(OUT_DIR, "librow_sampler.so")
LAWS_NPZ = os.path.join(OUT_DIR, "laws_independent.npz")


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


def cp_bounds(k: int, n: int, alpha: float = 0.05) -> dict:
    """Exact Clopper-Pearson 95% bounds: one-sided upper (1-alpha) and two-sided [lo, hi]."""
    if n == 0:
        return dict(one_sided_95_upper=1.0, two_sided_95=[0.0, 1.0])
    lo2 = 0.0 if k == 0 else float(beta_dist.ppf(alpha / 2.0, k, n - k + 1))
    hi2 = 1.0 if k == n else float(beta_dist.ppf(1.0 - alpha / 2.0, k + 1, n - k))
    hi1 = 1.0 if k == n else float(beta_dist.ppf(1.0 - alpha, k + 1, n - k))
    return dict(one_sided_95_upper=hi1, two_sided_95=[lo2, hi2])


def wilson_upper(k: int, n: int, z: float = 1.959963984540054) -> float:
    if n == 0:
        return 1.0
    p = k / n
    den = 1.0 + z * z / n
    c = (p + z * z / (2.0 * n)) / den
    h = z * math.sqrt(p * (1.0 - p) / n + z * z / (4.0 * n * n)) / den
    return min(1.0, c + h)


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

    def sample_batch(self, p256: np.ndarray, N: int, T: int, seed: int, z_thr: float, frac_thr: float):
        p = np.ascontiguousarray(p256, dtype=np.float64)
        d0 = np.empty((T, 256), dtype=np.int32)
        d1 = np.empty((T, 256), dtype=np.int32)
        full = np.empty((T, 256), dtype=np.int32)
        og = np.empty(T, dtype=np.uint8)
        modal = np.empty(T, dtype=np.int32)
        ueqv = np.empty(T, dtype=np.int32)
        self._batch(
            p.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            int(N),
            int(T),
            ctypes.c_uint64(seed),
            float(z_thr),
            float(frac_thr),
            d0.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)),
            d1.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)),
            full.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)),
            og.ctypes.data_as(ctypes.POINTER(ctypes.c_uint8)),
            modal.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)),
            ueqv.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)),
        )
        return d0, d1, full, og.astype(bool)


def make_bit_biased_marginal(p1: float) -> np.ndarray:
    """4-bit marginal where each bit independently equals 1 with prob p1."""
    out = np.zeros(16, dtype=np.float64)
    for x in range(16):
        k = bin(x).count("1")
        out[x] = (p1 ** k) * ((1.0 - p1) ** (4 - k))
    out /= out.sum()
    return out


def eval_null_stream(
    sampler: RowSampler,
    RS,
    KG,
    RX,
    law_chunks: list[tuple[str, np.ndarray, int, int | None]],
    N_T: int,
    og_z: float,
    og_frac: float,
    kfg_thr: float,
    kfg_lams: tuple[float, ...],
    seed_start: int,
    batch_size: int = 5000,
    run_dup_block_campaigns: bool = True,
):
    """Evaluate a list of (label, p256, n_trials, true_key_or_None) through frozen Rule S v3, KF-G,
    order_guard, and rule_v42_extras (dup_key_block).
    If true_key_or_None is None: ANY certification (cert_key != 0) is a false certification.
    If true_key_or_None is d in 1..10: certification of any key j != d (cert_key != 0 and cert_key != d) is false.
    """
    seed = seed_start
    total_n = 0
    false_rule_s = 0
    false_after_og = 0
    cert_any_rule_s = 0
    cert_correct_rule_s = 0
    indep_reject = 0
    pair_pass_any = 0
    pair_pass_wrong = 0
    kfg_alarm = 0
    og_flags = 0
    max_log_EI = float("-inf")
    max_pair_min = float("-inf")
    max_wrong_pair_min = float("-inf")
    max_kfg_log_e = float("-inf")

    by_label = {}
    cert_stream_for_dup = []  # collect cert keys (after og) for grouped 10-target dup_key_block check

    for label, p256, n_trials, true_d in law_chunks:
        sub = by_label.setdefault(label, dict(
            n=0, false_rule_s=0, false_after_og=0, cert_any=0, cert_correct=0,
            indep_reject=0, kfg_alarm=0, og_flags=0,
            max_log_EI=float("-inf"), max_pair_min=float("-inf"),
            max_wrong_pair_min=float("-inf"), max_kfg_log_e=float("-inf"),
        ))
        rem = n_trials
        while rem > 0:
            bs = min(batch_size, rem)
            seed += 1
            d0, d1, full, og = sampler.sample_batch(p256, N_T, bs, seed, og_z, og_frac)
            res = RS.decide_batch(full, d0, d1, return_pairs=False)
            kfg_le = KG.kfg_log_e(d0, d1, lams=kfg_lams)

            cert = res["certified"]
            ckey = res["cert_key"]
            cert_og = cert & (~og)
            ckey_og = np.where(cert_og, ckey, 0)
            pm = res["pair_min_log_e"]  # (bs, 10)
            lei = res["log_EI"]

            if true_d is None:
                fl_rs = cert
                fl_og = cert_og
                wrong_pm_max = float(pm.max())
                n_corr = 0
                pw = int(np.any(res["passes"], axis=1).sum())
            else:
                fl_rs = cert & (ckey != true_d)
                fl_og = cert_og & (ckey_og != true_d)
                wcols = [j for j in range(10) if j != true_d - 1]
                wrong_pm_max = float(pm[:, wcols].max())
                n_corr = int((cert & (ckey == true_d)).sum())
                pw = int(np.any(res["passes"][:, wcols], axis=1).sum())

            n_fl_rs = int(fl_rs.sum())
            n_fl_og = int(fl_og.sum())
            n_ca = int(cert.sum())
            n_ir = int(res["indep_reject"].sum())
            n_ka = int((kfg_le >= kfg_thr).sum())
            n_og = int(og.sum())

            total_n += bs
            false_rule_s += n_fl_rs
            false_after_og += n_fl_og
            cert_any_rule_s += n_ca
            cert_correct_rule_s += n_corr
            indep_reject += n_ir
            pair_pass_any += int(np.any(res["passes"], axis=1).sum())
            pair_pass_wrong += pw
            kfg_alarm += n_ka
            og_flags += n_og
            max_log_EI = max(max_log_EI, float(lei.max()))
            max_pair_min = max(max_pair_min, float(pm.max()))
            max_wrong_pair_min = max(max_wrong_pair_min, wrong_pm_max)
            max_kfg_log_e = max(max_kfg_log_e, float(kfg_le.max()))

            sub["n"] += bs
            sub["false_rule_s"] += n_fl_rs
            sub["false_after_og"] += n_fl_og
            sub["cert_any"] += n_ca
            sub["cert_correct"] += n_corr
            sub["indep_reject"] += n_ir
            sub["kfg_alarm"] += n_ka
            sub["og_flags"] += n_og
            sub["max_log_EI"] = max(sub["max_log_EI"], float(lei.max()))
            sub["max_pair_min"] = max(sub["max_pair_min"], float(pm.max()))
            sub["max_wrong_pair_min"] = max(sub["max_wrong_pair_min"], wrong_pm_max)
            sub["max_kfg_log_e"] = max(sub["max_kfg_log_e"], float(kfg_le.max()))

            if run_dup_block_campaigns and len(cert_stream_for_dup) < 10_000:
                # Store (ckey_og, true_d) for grouped 10-target campaign check
                for val in ckey_og[:min(bs, 10_000 - len(cert_stream_for_dup))]:
                    cert_stream_for_dup.append((int(val), true_d))

            rem -= bs

    # Run frozen rule_v42_extras.dup_key_block on grouped 10-target campaigns (1,000 campaigns = 10,000 tables)
    dup_campaigns = 0
    dup_false_after_block = 0
    dup_p_verified = 0
    ids10 = [f"T{i:02d}" for i in range(1, 11)]
    tm_default = {ids10[i]: i + 1 for i in range(10)}
    if run_dup_block_campaigns and len(cert_stream_for_dup) >= 10:
        n_grp = len(cert_stream_for_dup) // 10
        for g in range(n_grp):
            chunk = cert_stream_for_dup[10 * g: 10 * (g + 1)]
            c_map = {ids10[i]: chunk[i][0] for i in range(10)}
            blk = RX.dup_key_block(c_map)
            dup_campaigns += 1
            for i in range(10):
                k_out = blk["cert"][ids10[i]]
                td = chunk[i][1]
                if k_out != 0 and (td is None or k_out != td):
                    dup_false_after_block += 1
            # Run full target_statuses_v42 on first 20 null campaigns (confirms p=1.0 when r=0)
            if g < 20 and all(chunk[i][1] is None for i in range(10)):
                st = RX.target_statuses_v42(c_map, tm_default)
                assert st["n_false"] == 0 and st["randomisation"]["computed"] is True
                dup_p_verified += 1

    return dict(
        n_trials=total_n,
        false_cert_rule_s=false_rule_s,
        false_cert_after_og=false_after_og,
        cert_any_rule_s=cert_any_rule_s,
        cert_correct_rule_s=cert_correct_rule_s,
        indep_reject_count=indep_reject,
        pair_pass_any_count=pair_pass_any,
        pair_pass_wrong_count=pair_pass_wrong,
        kfg_alarm_count=kfg_alarm,
        kfg_alarm_rate=kfg_alarm / max(1, total_n),
        og_flag_count=og_flags,
        max_log_EI=max_log_EI,
        max_pair_min_log_e=max_pair_min,
        max_wrong_pair_min_log_e=max_wrong_pair_min,
        max_kfg_log_e=max_kfg_log_e,
        false_cert_cp95=cp_bounds(false_rule_s, total_n),
        false_cert_wilson95_upper=wilson_upper(false_rule_s, total_n),
        kfg_alarm_cp95=cp_bounds(kfg_alarm, total_n),
        dup_block_spot_check=dict(
            campaigns_checked=dup_campaigns,
            false_after_dup_block=dup_false_after_block,
            full_target_statuses_verified=dup_p_verified,
        ),
        by_sublabel=by_label,
    ), seed


def main():
    t0 = time.time()
    c_sha = sha256_file(CAMPAIGN_PATH)
    assert c_sha == EXPECTED_CAMPAIGN_SHA
    with open(CAMPAIGN_PATH, "r", encoding="utf-8") as fh:
        campaign = json.load(fh)
    pins = campaign["pins"]

    rs_rel = "w10_tools/analyst/rule_s_v3.py"
    pr_rel = "w10_tools/analyst/prereg_rule_s_v3.json"
    kg_rel = "w13_campaign_v4_1/protocol/kfg_v41.py"
    rx_rel = "w15_campaign_v4_3/USER_PACKAGE/rule/rule_v42_extras.py"

    RS_mod = load_verified(os.path.join(R6, rs_rel), pins[rs_rel], "rs_h5")
    KG_mod = load_verified(os.path.join(R6, kg_rel), pins[kg_rel], "kg_h5")
    RX_mod = load_verified(os.path.join(R6, rx_rel), pins[rx_rel], "rx_h5")
    pr_path = os.path.join(R6, pr_rel)
    assert sha256_file(pr_path) == pins[pr_rel]
    RS = RS_mod.RuleS(pr_path, design=campaign["design"]["rule_design"], expected_sha256=pins[pr_rel])

    og_z = float(campaign["order_guard"]["z"])
    og_frac = float(campaign["order_guard"]["frac"])
    N_T = int(campaign["N_T"])
    kfg_thr = float(campaign["kf_g"]["threshold_log_E"])
    kfg_lams = tuple(float(x) for x in campaign["kf_g"]["lambdas"])

    laws_z = np.load(LAWS_NPZ)
    sampler = RowSampler(SO_PATH)
    seed = 20261208_500000

    # ---- Null 1: Uniform null (100,000 tables)
    t1 = time.time()
    p_unif = np.full(256, 1.0 / 256.0, dtype=np.float64)
    res_n1, seed = eval_null_stream(
        sampler, RS, KG_mod, RX_mod,
        [("uniform", p_unif, 100_000, None)],
        N_T, og_z, og_frac, kfg_thr, kfg_lams, seed,
    )
    print(f"[Null 1 Uniform       ] n={res_n1['n_trials']:,} | FC={res_n1['false_cert_rule_s']} | "
          f"indep_rej={res_n1['indep_reject_count']} | KFG_alarm={res_n1['kfg_alarm_count']} | "
          f"max_EI={res_n1['max_log_EI']:.2f} max_pair={res_n1['max_pair_min_log_e']:.2f} "
          f"max_KFG={res_n1['max_kfg_log_e']:.2f} ({time.time()-t1:.1f}s)", flush=True)

    # ---- Null 2: Product-of-marginals null (100,000 tables across 4 diverse sub-families)
    t2 = time.time()
    p_shor_prod = np.outer(RS.pa_ref, RS.pb_ref).ravel()
    p_shor_prod /= p_shor_prod.sum()

    # Delivered KF noiseless product law: delta(u=0) x F_16(1/32 - v/16)
    v_arr = np.arange(16, dtype=np.float64)
    pb_kf0 = RS_mod.fejer(16, 1.0 / 32.0 - v_arr / 16.0)
    pb_kf0 /= pb_kf0.sum()
    pa_kf0 = np.zeros(16, dtype=np.float64)
    pa_kf0[0] = 1.0
    p_kf_ideal_prod = np.outer(pa_kf0, pb_kf0).ravel()

    # Strongly asymmetric bit-biased product law
    p_asym_prod = np.outer(make_bit_biased_marginal(0.20), make_bit_biased_marginal(0.80)).ravel()

    # 25 random Dirichlet alpha=0.25 peaked product laws x 1,000 trials each = 25,000
    rng_dir = np.random.default_rng(2026120899)
    prod_chunks = [
        ("ideal_shor_marginals", p_shor_prod, 25_000, None),
        ("kf_noiseless_product", p_kf_ideal_prod, 25_000, None),
        ("asym_bit_biased_0.2_0.8", p_asym_prod, 25_000, None),
    ]
    for idx_d in range(25):
        pa = rng_dir.dirichlet(np.full(16, 0.25))
        pb = rng_dir.dirichlet(np.full(16, 0.25))
        pp = np.outer(pa, pb).ravel()
        pp /= pp.sum()
        prod_chunks.append(("dirichlet_peaked_0.25", pp, 1_000, None))

    res_n2, seed = eval_null_stream(
        sampler, RS, KG_mod, RX_mod, prod_chunks,
        N_T, og_z, og_frac, kfg_thr, kfg_lams, seed,
    )
    print(f"[Null 2 Product-Marg  ] n={res_n2['n_trials']:,} | FC={res_n2['false_cert_rule_s']} | "
          f"indep_rej={res_n2['indep_reject_count']} | KFG_alarm={res_n2['kfg_alarm_count']} | "
          f"max_EI={res_n2['max_log_EI']:.2f} max_pair={res_n2['max_pair_min_log_e']:.2f} "
          f"max_KFG={res_n2['max_kfg_log_e']:.2f} ({time.time()-t2:.1f}s)", flush=True)

    # ---- Null 3: Wrong-key noisy circuit null (100,000 tables across all 10 keys & all 9 SPEC settings)
    t3 = time.time()
    wk_schedule = [
        ("K-median", 2000),
        ("K-layered", 2000),
        ("K-median-x1.5", 2000),
        ("K-good", 500),
        ("K-slow", 500),
        ("K-mcm3", 500),
        ("K-mcm5", 500),
        ("K-median-x2", 1000),
        ("K-median-x2.5", 1000),
    ]  # sum(per_key) * 10 = 10,000 * 10 = 100,000 tables!
    wk_chunks = []
    for sname, n_per_key in wk_schedule:
        for d in range(1, 11):
            wk_chunks.append((sname, laws_z[f"{sname}__key_{d}"], n_per_key, d))
    res_n3, seed = eval_null_stream(
        sampler, RS, KG_mod, RX_mod, wk_chunks,
        N_T, og_z, og_frac, kfg_thr, kfg_lams, seed,
    )
    print(f"[Null 3 Wrong-Key Circ] n={res_n3['n_trials']:,} | wrong_FC={res_n3['false_cert_rule_s']} | "
          f"true_cert={res_n3['cert_correct_rule_s']:,} | wrong_pair_pass={res_n3['pair_pass_wrong_count']} | "
          f"max_wrong_pair={res_n3['max_wrong_pair_min_log_e']:.2f} ({time.time()-t3:.1f}s)", flush=True)

    # ---- Null 4: KF noisy circuit null (100,000 across K-median/K-layered/x1.5 + 18,000 across other 6 = 118,000)
    t4 = time.time()
    kf_primary_chunks = [
        ("K-median", laws_z["K-median__KF"], 34_000, None),
        ("K-layered", laws_z["K-layered__KF"], 33_000, None),
        ("K-median-x1.5", laws_z["K-median-x1.5__KF"], 33_000, None),
    ]
    res_n4_primary, seed = eval_null_stream(
        sampler, RS, KG_mod, RX_mod, kf_primary_chunks,
        N_T, og_z, og_frac, kfg_thr, kfg_lams, seed,
    )
    kf_extra_chunks = [
        (sname, laws_z[f"{sname}__KF"], 3_000, None)
        for sname in ("K-good", "K-slow", "K-mcm3", "K-mcm5", "K-median-x2", "K-median-x2.5")
    ]
    res_n4_extra, seed = eval_null_stream(
        sampler, RS, KG_mod, RX_mod, kf_extra_chunks,
        N_T, og_z, og_frac, kfg_thr, kfg_lams, seed,
    )
    n4_tot_n = res_n4_primary["n_trials"] + res_n4_extra["n_trials"]
    n4_tot_fc = res_n4_primary["false_cert_rule_s"] + res_n4_extra["false_cert_rule_s"]
    n4_tot_kfg = res_n4_primary["kfg_alarm_count"] + res_n4_extra["kfg_alarm_count"]
    n4_tot_ir = res_n4_primary["indep_reject_count"] + res_n4_extra["indep_reject_count"]
    print(f"[Null 4 KF Noisy (3)  ] n={res_n4_primary['n_trials']:,} | FC={res_n4_primary['false_cert_rule_s']} | "
          f"indep_rej={res_n4_primary['indep_reject_count']} | KFG_alarm={res_n4_primary['kfg_alarm_count']} | "
          f"max_EI={res_n4_primary['max_log_EI']:.2f} max_pair={res_n4_primary['max_pair_min_log_e']:.2f} "
          f"max_KFG={res_n4_primary['max_kfg_log_e']:.2f} ({time.time()-t4:.1f}s)", flush=True)
    print(f"[Null 4 KF Extra (6)  ] n={res_n4_extra['n_trials']:,} | FC={res_n4_extra['false_cert_rule_s']} | "
          f"KFG_alarm={res_n4_extra['kfg_alarm_count']} | max_KFG={res_n4_extra['max_kfg_log_e']:.2f}", flush=True)

    grand_total_n = res_n1["n_trials"] + res_n2["n_trials"] + res_n3["n_trials"] + n4_tot_n
    grand_total_fc = (
        res_n1["false_cert_rule_s"]
        + res_n2["false_cert_rule_s"]
        + res_n3["false_cert_rule_s"]
        + n4_tot_fc
    )
    h5_mc_pass = (
        res_n1["n_trials"] >= 100_000
        and res_n2["n_trials"] >= 100_000
        and res_n3["n_trials"] >= 100_000
        and res_n4_primary["n_trials"] >= 100_000
        and grand_total_fc == 0
    )

    out_obj = dict(
        campaign_sha256=c_sha,
        h5_mc_verdict="PASS" if h5_mc_pass else "FAIL",
        grand_total_null_trials=grand_total_n,
        grand_total_false_certifications=grand_total_fc,
        grand_total_cp95=cp_bounds(grand_total_fc, grand_total_n),
        grand_total_wilson95_upper=wilson_upper(grand_total_fc, grand_total_n),
        null_1_uniform=res_n1,
        null_2_product_of_marginals=res_n2,
        null_3_wrong_key_noisy_circuit=res_n3,
        null_4_kf_noisy_primary_3settings=res_n4_primary,
        null_4_kf_noisy_extra_6settings=res_n4_extra,
        null_4_kf_noisy_combined=dict(
            n_trials=n4_tot_n,
            false_cert_rule_s=n4_tot_fc,
            indep_reject_count=n4_tot_ir,
            kfg_alarm_count=n4_tot_kfg,
            false_cert_cp95=cp_bounds(n4_tot_fc, n4_tot_n),
            kfg_alarm_cp95=cp_bounds(n4_tot_kfg, n4_tot_n),
            max_log_EI=max(res_n4_primary["max_log_EI"], res_n4_extra["max_log_EI"]),
            max_pair_min_log_e=max(res_n4_primary["max_pair_min_log_e"], res_n4_extra["max_pair_min_log_e"]),
            max_kfg_log_e=max(res_n4_primary["max_kfg_log_e"], res_n4_extra["max_kfg_log_e"]),
        ),
        elapsed_s=time.time() - t0,
    )
    out_path = os.path.join(OUT_DIR, "v4_h5_nulls_mc.json")
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(out_obj, fh, indent=2, sort_keys=True)
    print(f"[DONE] H5 4-Null MC = {out_obj['h5_mc_verdict']} ({grand_total_n:,} trials, {grand_total_fc} false certs, "
          f"95% CP 1-sided UB = {out_obj['grand_total_cp95']['one_sided_95_upper']:.3e}) in {time.time()-t0:.1f}s -> {out_path}", flush=True)


if __name__ == "__main__":
    main()
