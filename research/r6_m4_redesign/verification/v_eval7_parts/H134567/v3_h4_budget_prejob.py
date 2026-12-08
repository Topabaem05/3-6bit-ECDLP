"""Independent V-eval7 verifier script 3: H4 Hard Budget + H4-F1 Closure + prejob_v431.py Verification.

- Enumerates all 18 allowed paths directly from frozen campaign_v4_3_1.json and independently recomputes
  caps, reserves, R5 costs, derived limits, and internal consistency.
- Runs a 50,000-trial adversarial Monte Carlo directly calling frozen w16 budget_v42.py (including multi-attempt
  rolling windows, unreported/NaN/inf/negative/bool/string usages, and cap overruns) -> asserts 0 hard-budget
  violations (> 480 s under HONOUR) and 0 allowance violations (> 600 s).
- Compares frozen w16 budget_v42.py vs untouched w15 budget_v42.py on 10,000 random finite in-cap inputs -> 0 diffs.
- Attacks frozen w16 budget_v42.py for H4-F1 across all 6 jobs (forged cap > reg, NaN, +/-inf, negative, bool, None,
  string, U2 threshold clamping) with negative control against w15 budget_v42.py.
- Independently verifies frozen w16 prejob_v431.py:
    * exact CALZXT_minus_CALZ_err report key (including CALZ 1%, CALZXT 3% -> 0.02 within 1e-12),
    * non-finite/bool/string guards on remaining_after_s (P5_REMAINING_INVALID) and usage_s (P5_USAGE_MALFORMED),
    * exact threshold boundaries (92/193/192, usage 40.0, remaining 399.0),
    * 10,000 random multinomial draws comparing w16 prejob_v431.py vs untouched w13 prejob_v41.py -> 0 diffs in
      verdict, reasons, and statistics, with CALZXT_minus_CALZ_err present in 10,000/10,000 v4.3.1 and 0/10,000 v4.1.

Strictly read-only on repository files; writes output only to out/v3_h4_budget_prejob.json.
"""
from __future__ import annotations

import base64
import hashlib
import importlib.util
import json
import math
import os
import sys
import time

import numpy as np

R6 = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
OUT_DIR = os.path.join(R6, "verification/v_eval7_parts/H134567/out")

CAMPAIGN_431_REL = "w16_campaign_v4_3_1/campaign_v4_3_1.json"
CAMPAIGN_431_SHA = "17bec9b8f0bd15da5ff024048c465088f31202ac4cad0969d4d8fc54f93fe4c8"
CAMPAIGN_43_REL = "w15_campaign_v4_3/campaign_v4_3.json"
CAMPAIGN_43_SHA = "668b8444aa1ed8e2acc5078b9cdb19bd6738a88a9ead205f667c228e5935fb48"
PREJOB_41_REL = "w13_campaign_v4_1/protocol/prejob_v41.py"
PREJOB_41_SHA = "d015a0e3f9e457e6f5e230f85dfd96757e2db9b7ec84498d32bd28d7c37365d1"


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def load_verified_mod(rel_path: str, expected_sha: str, mod_name: str):
    path = os.path.join(R6, rel_path)
    with open(path, "rb") as fh:
        raw = fh.read()
    got = hashlib.sha256(raw).hexdigest()
    if got != expected_sha:
        raise RuntimeError(f"SHA mismatch for {rel_path}: {got} != {expected_sha}")
    spec = importlib.util.spec_from_file_location(mod_name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod
    exec(compile(raw, path, "exec"), mod.__dict__)
    return mod


def indep_job_pubs(c: dict, name: str) -> list[tuple[str, str, int]]:
    if name in ("P1", "P1b", "P2"):
        return [(cid, "probe", int(sh)) for cid, sh in c["operator_chain"]["settings"]["probe_jobs"][name]]
    if name == "PRE":
        return [(p["id"], "prejob", int(p["shots"])) for p in c["calibration_prejob"]["pubs"]]
    for j in c["jobs"]:
        if j["name"] == name:
            return [(p["id"], p["role"], int(p["shots"])) for p in j["pubs"]]
    raise ValueError(f"Unknown job {name}")


def indep_r5_cost(c: dict, name: str) -> dict[str, float]:
    b = c["budget"]
    pubs = indep_job_pubs(c, name)
    by_id = b["durations_us_by_id"]
    by_role = b["durations_us"]
    out = {}
    for variant in ("base", "pess"):
        m = b["models"][variant]
        ov = float(m["overhead_s"])
        rd = float(m["rep_delay_s"])
        shot_time = 0.0
        for cid, role, shots in pubs:
            dur_us = float(by_id[cid][variant]) if cid in by_id else float(by_role[role][variant])
            shot_time += shots * (rd + dur_us * 1e-6)
        out[f"{variant}_per_job"] = ov + shot_time
        out[f"{variant}_per_pub"] = len(pubs) * ov + shot_time
    return out


def make_prejob_export(counts_map: dict[str, np.ndarray], c: dict, rng: np.random.Generator | None = None) -> dict:
    blk = c["calibration_prejob"]
    pubs = []
    for p in blk["pubs"]:
        cid = p["id"]
        cnt = np.asarray(counts_map[cid], dtype=np.int64)
        cells = np.repeat(np.arange(256, dtype=np.uint8), cnt)
        if rng is not None:
            rng.shuffle(cells)
        raw = cells.tobytes()
        pubs.append({
            "id": cid,
            "n": int(len(cells)),
            "cells_b64": base64.b64encode(raw).decode("ascii"),
            "cells_sha256": hashlib.sha256(raw).hexdigest(),
            "metadata_id_checked": True,
        })
    return {
        "job": blk["job_name"],
        "exporter_sha256": c["pins"]["w10_tools/operator/export_shots.py"],
        "pubs": pubs,
    }


def make_single_bit_error_counts(pattern: str, n_shots: int, bit_err_rate: float) -> np.ndarray:
    """Construct exact count vector (256,) with exact average bit error rate = bit_err_rate
    (each shot has either 0 errors or 1 error at bit 0, so exact mean bit error per shot = k / (8 * n_shots))."""
    bits = [int(ch) for ch in pattern]
    base_cell = 16 * sum(bits[i] << i for i in range(4)) + sum(bits[4 + i] << i for i in range(4))
    # Flip all 8 bits in m shots -> each flipped shot has mean bit error = 1.0, unflipped = 0.0
    # So total err_rate = m / n_shots! Clean and exact.
    inv_bits = [1 - b for b in bits]
    inv_cell = 16 * sum(inv_bits[i] << i for i in range(4)) + sum(inv_bits[4 + i] << i for i in range(4))
    m = int(round(bit_err_rate * n_shots))
    c = np.zeros(256, dtype=np.int64)
    c[base_cell] = n_shots - m
    c[inv_cell] = m
    return c


def main() -> int:
    t0 = time.time()
    os.makedirs(OUT_DIR, exist_ok=True)

    c431_path = os.path.join(R6, CAMPAIGN_431_REL)
    c43_path = os.path.join(R6, CAMPAIGN_43_REL)
    assert sha256_file(c431_path) == CAMPAIGN_431_SHA
    assert sha256_file(c43_path) == CAMPAIGN_43_SHA
    with open(c431_path, "r", encoding="utf-8") as fh:
        c431 = json.load(fh)
    with open(c43_path, "r", encoding="utf-8") as fh:
        c43 = json.load(fh)

    bv431_rel = c431["operator_chain"]["modules"]["budget_v42"]["file"]
    bv431_sha = c431["pins"][bv431_rel]
    bv431 = load_verified_mod(bv431_rel, bv431_sha, "budget_v42_v431")

    bv43_rel = c43["operator_chain"]["modules"]["budget_v42"]["file"]
    bv43_sha = c43["pins"][bv43_rel]
    bv43 = load_verified_mod(bv43_rel, bv43_sha, "budget_v42_v43")

    pj431_rel = c431["calibration_prejob"]["module_file"]
    pj431_sha = c431["pins"][pj431_rel]
    pj431 = load_verified_mod(pj431_rel, pj431_sha, "prejob_v431_test")

    pj41 = load_verified_mod(PREJOB_41_REL, PREJOB_41_SHA, "prejob_v41_untouched")

    R431 = bv431.rules(c431)
    R43 = bv43.rules(c43)

    # =========================================================================
    # 1. Enumerate ALL 18 allowed paths & check budget consistency
    # =========================================================================
    b = c431["budget"]
    limit_s = float(b["limit_s"])
    safety_s = float(b["safety_s"])
    allowance_s = float(b["allowance_s"])

    # Build all unique allowed paths: prefixes of the 4 declared probe chains + campaign["paths"]
    full_chains = [
        ["P1", "PRE", "A", "B"],
        ["P1", "P1b", "PRE", "A", "B"],
        ["P1", "P2", "PRE", "A", "B"],
        ["P1", "P1b", "P2", "PRE", "A", "B"],
    ]
    path_set = set()
    for ch in full_chains:
        for L in range(1, len(ch) + 1):
            path_set.add(tuple(ch[:L]))
    for ch in c431["paths"]:
        path_set.add(tuple(ch))
    all_paths = sorted(path_set, key=lambda x: (len(x), x))

    job_r5 = {nm: indep_r5_cost(c431, nm) for nm in ("P1", "P1b", "P2", "PRE", "A", "B")}
    path_rows = []
    for p in all_paths:
        cap_sum = sum(int(b["jobs"][nm]["max_execution_time_s"]) for nm in p)
        res_sum = sum(int(b["jobs"][nm]["reserve_s"]) for nm in p)
        r5 = {k: sum(job_r5[nm][k] for nm in p) for k in ("base_per_job", "base_per_pub", "pess_per_job", "pess_per_pub")}
        path_rows.append({
            "path": list(p),
            "path_str": "->".join(p),
            "cap_sum_s": cap_sum,
            "reserve_sum_s": res_sum,
            "reserve_plus_safety_s": res_sum + safety_s,
            "r5_cost_s": r5,
            "cap_ok": cap_sum <= limit_s,
            "reserve_plus_safety_ok": res_sum + safety_s <= limit_s,
            "r5_pess_per_pub_ok": r5["pess_per_pub"] <= limit_s,
        })

    worst_cap_sum = max(r["cap_sum_s"] for r in path_rows)
    worst_res_sum = max(r["reserve_sum_s"] for r in path_rows)
    worst_res_plus_safety = max(r["reserve_plus_safety_s"] for r in path_rows)
    worst_r5_pess_per_pub = max(r["r5_cost_s"]["pess_per_pub"] for r in path_rows)

    # Check consistency across budget.jobs, jobs, calibration_prejob.budget, probe_jobs, minimum_remaining_allowance_s
    consistency = {}
    consistency["n_paths_eq_18"] = len(all_paths) == 18
    consistency["limit_s_eq_480"] = limit_s == 480.0
    consistency["allowance_s_eq_600"] = allowance_s == 600.0
    consistency["safety_s_eq_10"] = safety_s == 10.0
    consistency["pre_outside_campaign_false"] = c431["calibration_prejob"]["outside_campaign"] is False
    consistency["all_6_jobs_counted_in_480"] = all(b["jobs"][nm]["counted_in_480"] is True for nm in ("P1", "P1b", "P2", "PRE", "A", "B"))
    consistency["worst_cap_sum_458_le_480"] = worst_cap_sum == 458 and worst_cap_sum <= 480
    consistency["worst_reserve_plus_safety_479_le_480"] = worst_res_plus_safety == 479.0 and worst_res_plus_safety <= 480.0
    consistency["worst_r5_pess_per_pub_273_128_le_480"] = abs(worst_r5_pess_per_pub - 273.1280512) < 1e-6 and worst_r5_pess_per_pub <= 480.0
    consistency["jobs_caps_match"] = (
        c431["jobs"][0]["max_execution_time_s"] == b["jobs"]["A"]["max_execution_time_s"] == b["caps"]["A"] == 111
        and c431["jobs"][1]["max_execution_time_s"] == b["jobs"]["B"]["max_execution_time_s"] == b["caps"]["B"] == 278
    )
    consistency["prejob_budget_matches"] = (
        c431["calibration_prejob"]["budget"]["cap_s"] == b["jobs"]["PRE"]["max_execution_time_s"] == b["caps"]["PRE"] == 35
        and c431["calibration_prejob"]["budget"]["remaining_needed_before_prejob_s"] == 439.0
        and c431["calibration_prejob"]["budget"]["remaining_needed_after_prejob_s"] == 399.0
        and abs(c431["calibration_prejob"]["budget"]["cost_s"]["pess"]["per_pub_total"] - job_r5["PRE"]["pess_per_pub"]) < 1e-9
    )
    # Pub counts and shots consistency across all 6 jobs
    pubs_shots_ok = True
    for nm in ("P1", "P1b", "P2", "PRE", "A", "B"):
        ps = indep_job_pubs(c431, nm)
        if len(ps) != b["jobs"][nm]["n_pubs"] or sum(s for _, _, s in ps) != b["jobs"][nm]["shots"]:
            pubs_shots_ok = False
        for ck, cv in job_r5[nm].items():
            if abs(cv - b["jobs"][nm]["r5_cost_s"][ck]) > 1e-3:
                pubs_shots_ok = False
    consistency["pub_counts_shots_and_r5_match"] = pubs_shots_ok

    # Verify min_remaining_table matches registration minimum_remaining_allowance_s for all 4 declared probe sets
    min_rem_ok = True
    for label, opt in (("P1", ()), ("P1+P1b", ("P1b",)), ("P1+P2", ("P2",)), ("P1+P1b+P2", ("P1b", "P2"))):
        pl = bv431.plan(R431, opt)
        tbl = bv431.min_remaining_table(R431, pl)
        if tbl != b["minimum_remaining_allowance_s"]["by_declared_probe_set"][label]:
            min_rem_ok = False
    consistency["min_remaining_table_matches_reg"] = min_rem_ok

    # =========================================================================
    # 2. 50,000-trial adversarial Monte Carlo on frozen w16 budget_v42.py
    # =========================================================================
    rng = np.random.default_rng(202612084314)
    N_MC = 50000
    opt_choices = [(), ("P1b",), ("P2",), ("P1b", "P2")]

    mc_hard_violations_honour = 0
    mc_allowance_violations_honour = 0
    mc_max_actual_total_honour = 0.0
    mc_max_window_total_honour = 0.0
    mc_submitted_B_count = 0
    mc_stopped_by_u2 = 0
    mc_stopped_by_u1_pre_or_p2 = 0
    mc_stopped_by_before = 0
    mc_multi_attempt_trials = 0
    mc_duplicate_job_trials = 0
    mc_bad_usage_injected = 0

    bad_usage_pool = [None, float("nan"), float("inf"), float("-inf"), -1.0, -50.0, True, False, "15.0", "bad"]

    for t in range(N_MC):
        # 25% of trials simulate a 2-attempt rolling 28-day window; 15% include duplicate accepted job usage in prior_S_L
        n_attempts = 2 if (t % 4 == 0) else 1
        if n_attempts == 2:
            mc_multi_attempt_trials += 1

        # Initial rolling-window prior usage (true physical usage == counted when reported, or <= counted when unreported)
        mode_prior = t % 5
        if mode_prior == 0:
            prior_true = 0.0
            prior_counted = 0.0
        elif mode_prior == 1:
            prior_true = float(rng.uniform(0.0, 25.0))
            prior_counted = prior_true
        elif mode_prior == 2:
            # Borderline / large prior usage (includes duplicate accepted job)
            mc_duplicate_job_trials += 1
            prior_true = float(rng.uniform(0.0, 120.0))
            prior_counted = prior_true + float(rng.uniform(0.0, 40.0))  # counted >= true under HONOUR
        elif mode_prior == 3:
            # Invalid prior_S_L -> before() must refuse
            prior_true = 0.0
            prior_counted = bad_usage_pool[int(rng.integers(0, len(bad_usage_pool)))]
        else:
            prior_true = 0.0
            prior_counted = 0.0

        # Remaining allowance in 600 s window (physical allowance left = 600 - prior_true, capped by user R_start)
        R_phys_init = max(0.0, 600.0 - prior_true)
        if t % 17 == 0:
            # Inject invalid R_start or R_reported
            R_start_init = bad_usage_pool[int(rng.integers(0, len(bad_usage_pool)))]
        else:
            R_start_init = float(rng.uniform(max(0.0, R_phys_init - 150.0), R_phys_init))

        window_true_usage = prior_true
        window_counted_S_L = prior_counted

        for att in range(n_attempts):
            opt = opt_choices[int(rng.integers(0, 4))]
            the_plan = bv431.plan(R431, opt)
            executed = []
            att_true_usage = 0.0
            att_counted_usage = 0.0
            R_start = R_start_init if att == 0 else (
                max(0.0, R_start_init - (window_true_usage - prior_true))
                if isinstance(R_start_init, (int, float)) and not isinstance(R_start_init, bool) and math.isfinite(R_start_init)
                else R_start_init
            )

            for j in the_plan:
                jname = j["name"]
                # Lagging or accurate reported remaining allowance
                if isinstance(R_start, (int, float)) and not isinstance(R_start, bool) and math.isfinite(R_start):
                    lag = float(rng.uniform(-5.0, 20.0))  # positive lag = dashboard lagging behind actual usage!
                    R_rep = max(0.0, min(600.0, R_start - att_true_usage + lag))
                    if rng.random() < 0.02:
                        R_rep = bad_usage_pool[int(rng.integers(0, len(bad_usage_pool)))]
                else:
                    R_rep = R_start

                dec = bv431.before(R431, the_plan, jname, executed, window_counted_S_L, R_start, R_rep)
                if not dec["submit"]:
                    mc_stopped_by_before += 1
                    break

                cap_sub = int(dec["cap_s"])
                assert cap_sub <= j["cap_s"]
                if jname == "B":
                    mc_submitted_B_count += 1

                # Simulate IBM physical execution under HONOUR (plus adversarial non-honour overruns & bad reports)
                draw_kind = rng.random()
                honour_holds_this_job = True
                if jname == "P2":
                    if draw_kind < 0.70:
                        # P2 cut cleanly within cap + p2tol (= 4 s)
                        actual_u = float(rng.uniform(0.5, cap_sub + j["tol_s"]))
                        cut = True
                        reported_u = actual_u
                    elif draw_kind < 0.85:
                        # P2 unreported/malformed usage -> U1 stops attempt; actual physical cost <= reserve_s + tol
                        mc_bad_usage_injected += 1
                        actual_u = float(rng.uniform(1.0, j["reserve_s"]))
                        cut = True
                        reported_u = bad_usage_pool[int(rng.integers(0, len(bad_usage_pool)))]
                    else:
                        # P2 not cut or overran cap + 1s (F12 failure -> U2 stops attempt; actual <= reserve_s)
                        actual_u = float(rng.uniform(cap_sub + j["tol_s"] + 0.01, j["reserve_s"]))
                        cut = False
                        reported_u = actual_u
                else:
                    cut = None
                    if draw_kind < 0.65:
                        # Normal in-cap usage (including near cap + tol boundary)
                        if rng.random() < 0.35:
                            actual_u = float(cap_sub) + float(rng.uniform(0.0, j["tol_s"]))
                        else:
                            actual_u = float(rng.uniform(0.1, cap_sub))
                        reported_u = actual_u
                    elif draw_kind < 0.85:
                        # Unreported / NaN / inf / negative / bool / string usage; under HONOUR actual <= cap + tol
                        mc_bad_usage_injected += 1
                        actual_u = float(rng.uniform(0.1, cap_sub + j["tol_s"]))
                        reported_u = bad_usage_pool[int(rng.integers(0, len(bad_usage_pool)))]
                    else:
                        # Adversarial cap overrun (> cap + tol): IBM violated HONOUR on THIS job -> U2 MUST stop
                        honour_holds_this_job = False
                        actual_u = float(cap_sub) + j["tol_s"] + float(rng.uniform(0.01, 30.0))
                        reported_u = actual_u

                att_true_usage += actual_u
                cnt_u, _ = bv431.counted_usage(j, cap_sub, reported_u)
                att_counted_usage += cnt_u
                executed.append((jname, cap_sub, reported_u))

                aft = bv431.after(R431, jname, cap_sub, reported_u, cut=cut)
                if not honour_holds_this_job:
                    # U2 must refuse to continue after an overrun
                    assert aft != "continue", f"Overrun not caught: {jname} cap={cap_sub} u={reported_u}"
                    mc_stopped_by_u2 += 1
                    break

                # Under HONOUR, check hard budget (480 s) & allowance (600 s)
                tot_w = window_true_usage + att_true_usage
                if tot_w > mc_max_window_total_honour:
                    mc_max_window_total_honour = tot_w
                if att_true_usage > mc_max_actual_total_honour:
                    mc_max_actual_total_honour = att_true_usage
                if tot_w > 480.0 + 1e-9:
                    mc_hard_violations_honour += 1
                if tot_w > 600.0 + 1e-9:
                    mc_allowance_violations_honour += 1

                if aft != "continue":
                    if aft in ("P5_USAGE_NOT_REPORTED", "P2_USAGE_NOT_REPORTED"):
                        mc_stopped_by_u1_pre_or_p2 += 1
                    else:
                        mc_stopped_by_u2 += 1
                    break

            # Advance rolling window accounting for attempt 2
            window_true_usage += att_true_usage
            if isinstance(window_counted_S_L, (int, float)) and not isinstance(window_counted_S_L, bool) and math.isfinite(window_counted_S_L):
                window_counted_S_L += att_counted_usage

    # =========================================================================
    # 3. 10,000-input finite in-cap parity: w16 budget_v42 vs w15 budget_v42
    # =========================================================================
    N_PARITY_B = 10000
    parity_diffs_budget = 0
    job_names = ("P1", "P1b", "P2", "PRE", "A", "B")
    for i in range(N_PARITY_B):
        jname = job_names[i % 6]
        j431 = R431["jobs"][jname]
        j43 = R43["jobs"][jname]
        cap_sub = int(rng.integers(0, j431["cap_s"] + 1)) if (i % 3 == 0) else j431["cap_s"]
        if i % 5 == 0:
            u_in = None
        elif i % 5 == 1:
            u_in = float(rng.uniform(0.0, cap_sub + j431["tol_s"] + 10.0))
        elif i % 5 == 2:
            u_in = float(cap_sub + j431["tol_s"])
        elif i % 5 == 3:
            u_in = float("nan")
        else:
            u_in = float(rng.uniform(0.0, cap_sub))
        cut = None if jname != "P2" else [True, False, None][i % 3]

        if bv431.counted_usage(j431, cap_sub, u_in) != bv43.counted_usage(j43, cap_sub, u_in):
            parity_diffs_budget += 1
        if bv431.honoured(j431, cap_sub, u_in, cut=cut) != bv43.honoured(j43, cap_sub, u_in, cut=cut):
            parity_diffs_budget += 1
        if bv431.after(R431, jname, cap_sub, u_in, cut=cut) != bv43.after(R43, jname, cap_sub, u_in, cut=cut):
            parity_diffs_budget += 1

        # Also compare before() on valid executed prefix
        opt = opt_choices[i % 4]
        pl431 = bv431.plan(R431, opt)
        pl43 = bv43.plan(R43, opt)
        idx_j = int(rng.integers(0, len(pl431)))
        exec_list = []
        for jj in pl431[:idx_j]:
            c_e = jj["cap_s"] if (i % 4 != 0) else int(rng.integers(0, jj["cap_s"] + 1))
            u_e = None if (rng.random() < 0.2) else float(rng.uniform(0.0, c_e + jj["tol_s"]))
            exec_list.append((jj["name"], c_e, u_e))
        p_sl = float(rng.uniform(0.0, 50.0))
        r_st = float(rng.uniform(300.0, 600.0))
        r_rp = float(rng.uniform(250.0, 600.0))
        d431 = bv431.before(R431, pl431, pl431[idx_j]["name"], exec_list, p_sl, r_st, r_rp)
        d43 = bv43.before(R43, pl43, pl43[idx_j]["name"], exec_list, p_sl, r_st, r_rp)
        if d431 != d43:
            parity_diffs_budget += 1

    # Also check derived functions parity
    if bv431.rep_delay_max_s(c431, R431) != bv43.rep_delay_max_s(c43, R43):
        parity_diffs_budget += 1
    if bv431.f9_ratio_max(c431, R431) != bv43.f9_ratio_max(c43, R43):
        parity_diffs_budget += 1

    # =========================================================================
    # 4. H4-F1 Independent Adversarial Attack on frozen w16 budget_v42.py
    # =========================================================================
    h4f1_cases = []
    h4f1_failures = 0

    # (a) Forged submitted_cap > registered_cap on all 6 jobs
    for jname in job_names:
        j = R431["jobs"][jname]
        rcap = j["cap_s"]
        for forged in (rcap + 0.001, rcap + 1, 500, 1e9):
            u_in_reg = 1.0  # tiny valid usage
            u_over_reg = rcap + j["tol_s"] + 1.0  # above reg+tol but below forged+tol
            for u_val in (u_in_reg, u_over_reg, None):
                h_res = bv431.honoured(j, forged, u_val, cut=(True if jname == "P2" else None))
                a_res = bv431.after(R431, jname, forged, u_val, cut=(True if jname == "P2" else None))
                ok = (h_res is False) and (a_res == "SUBMITTED_CAP_ABOVE_REGISTERED")
                if not ok:
                    h4f1_failures += 1
                h4f1_cases.append({"kind": "forged_above_reg", "job": jname, "cap": forged, "usage": u_val,
                                   "honoured": h_res, "after": a_res, "ok": ok})
        # Also test before() when executed contains forged submitted_cap > registered_cap
        pl_full = bv431.plan(R431, ("P1b", "P2"))
        names_full = [x["name"] for x in pl_full]
        idx = names_full.index(jname)
        if idx + 1 < len(pl_full):
            exec_bad = [(x["name"], x["cap_s"], 1.0) for x in pl_full[:idx]] + [(jname, rcap + 1, 1.0)]
            b_res = bv431.before(R431, pl_full, pl_full[idx + 1]["name"], exec_bad, 0.0, 600.0, 590.0)
            ok = (b_res["submit"] is False) and (b_res["reason"] == "SUBMITTED_CAP_ABOVE_REGISTERED")
            if not ok:
                h4f1_failures += 1
            h4f1_cases.append({"kind": "before_forged_above_reg", "job": jname, "cap": rcap + 1,
                               "submit": b_res["submit"], "reason": b_res["reason"], "ok": ok})

    # (b) Invalid submitted_cap: NaN, +inf, -inf, -1, True, False, None, "111"
    invalid_caps = [
        ("nan", float("nan")),
        ("pos_inf", float("inf")),
        ("neg_inf", float("-inf")),
        ("neg_1", -1),
        ("neg_100", -100.0),
        ("bool_True", True),
        ("bool_False", False),
        ("None", None),
        ("str_111", "111"),
    ]
    pl_simple = bv431.plan(R431, ())
    for label, bad_cap in invalid_caps:
        jA = R431["jobs"]["A"]
        # counted_usage must raise BudgetError
        cu_raised = False
        try:
            bv431.counted_usage(jA, bad_cap, None)
        except bv431.BudgetError:
            cu_raised = True
        except Exception:
            cu_raised = False
        h_res = bv431.honoured(jA, bad_cap, 10.0)
        a_res = bv431.after(R431, "A", bad_cap, 10.0)
        # before() with bad_cap in executed[0] (P1)
        b_res = bv431.before(R431, pl_simple, "PRE", [("P1", bad_cap, None)], 0.0, 600.0, 580.0)
        ok = (
            cu_raised
            and (h_res is False)
            and (a_res == "SUBMITTED_CAP_INVALID")
            and (b_res["submit"] is False)
            and (b_res["reason"] == "SUBMITTED_CAP_INVALID")
        )
        if not ok:
            h4f1_failures += 1
        h4f1_cases.append({
            "kind": "invalid_cap", "label": label, "cu_raised_BudgetError": cu_raised,
            "honoured": h_res, "after": a_res, "before_submit": b_res["submit"],
            "before_reason": b_res["reason"], "ok": ok,
        })

    # (c) U2 threshold clamping: min(submitted_cap, registered_cap) + tol
    clamp_ok = True
    for jname, sub_c in (("A", 100), ("B", 274), ("PRE", 20), ("P1", 15), ("P2", 2)):
        j = R431["jobs"][jname]
        thr = min(sub_c, j["cap_s"]) + j["tol_s"]
        cut = True if jname == "P2" else None
        h_le = bv431.honoured(j, sub_c, thr, cut=cut)
        h_gt = bv431.honoured(j, sub_c, thr + 1e-6, cut=cut)
        a_le = bv431.after(R431, jname, sub_c, thr, cut=cut)
        a_gt = bv431.after(R431, jname, sub_c, thr + 1e-6, cut=cut)
        if not (h_le is True and h_gt is False and a_le == "continue" and a_gt != "continue"):
            clamp_ok = False
            h4f1_failures += 1

    # Negative control: confirm untouched w15 budget_v42.py STILL has H4-F1 vulnerability (returns continue on cap=200, U=150)
    neg_ctrl_v43_vulnerable = (
        bv43.honoured(R43["jobs"]["A"], 200, 150.0) is True
        and bv43.after(R43, "A", 200, 150.0) == "continue"
    )

    # =========================================================================
    # 5. prejob_v431.py Independent Verification
    # =========================================================================
    # (a) Synthetic report() CALZXT_minus_CALZ_err exact check
    synth_report_checks = []
    synth_report_ok = True
    for calz_r, calzxt_r in ((0.01, 0.03), (0.025, 0.005), (0.0, 0.04), (0.015, 0.015)):
        n_sh = 2000  # 0.01*2000=20, 0.03*2000=60, 0.025*2000=50, 0.005*2000=10 -> exact integers!
        cnts = {
            "CALZ": make_single_bit_error_counts("00000000", n_sh, calz_r),
            "CALZXT": make_single_bit_error_counts("00000000", n_sh, calzxt_r),
            "CALT": make_single_bit_error_counts("10101010", n_sh, 0.01),
            "KF0": make_single_bit_error_counts("00000000", n_sh, 0.0),
        }
        r431 = pj431.report(cnts)
        r41 = pj41.report(cnts)
        want_diff = calzxt_r - calz_r
        got_diff = r431.get("CALZXT_minus_CALZ_err")
        exact_match = (
            got_diff is not None
            and abs(got_diff - want_diff) < 1e-12
            and abs(got_diff - (r431["CALZXT_err_rate"] - r431["CALZ_err_rate"])) < 1e-15
            and ("CALZXT_minus_CALZ_err" not in r41)
        )
        synth_report_ok = synth_report_ok and exact_match
        synth_report_checks.append({
            "calz_err": calz_r, "calzxt_err": calzxt_r, "expected_diff": want_diff,
            "v431_diff": got_diff, "v41_present": "CALZXT_minus_CALZ_err" in r41, "ok": exact_match,
        })

    # (b) Guard checks on remaining_after_s and usage_s + exact boundary tests (92/193/192)
    # Build clean 2048-shot nominal PRE export
    clean_cnts = {
        "KF0": np.zeros(256, dtype=np.int64),
        "CALZ": np.zeros(256, dtype=np.int64),
        "CALT": np.zeros(256, dtype=np.int64),
        "CALZXT": np.zeros(256, dtype=np.int64),
    }
    clean_cnts["KF0"][0] = 2048
    clean_cnts["CALZ"][0] = 2048
    clean_cnts["CALT"][85] = 2048
    clean_cnts["CALZXT"][0] = 2048
    clean_export = make_prejob_export(clean_cnts, c431)

    guard_checks = []
    guard_ok = True
    # Invalid remaining_after_s -> DO_NOT_START, P5_REMAINING_INVALID
    for label, val in (("nan", float("nan")), ("pos_inf", float("inf")), ("neg_inf", float("-inf")),
                       ("bool_True", True), ("bool_False", False), ("str_450", "450")):
        ev = pj431.evaluate(clean_export, c431, usage_s=10.0, remaining_after_s=val)
        ok = (ev["verdict"] == "DO_NOT_START") and ("P5_REMAINING_INVALID" in ev["reasons"])
        guard_ok = guard_ok and ok
        guard_checks.append({"field": "remaining_after_s", "label": label, "verdict": ev["verdict"],
                             "reasons": ev["reasons"], "ok": ok})
    # None remaining_after_s -> P5_REMAINING_NOT_GIVEN
    ev_none_r = pj431.evaluate(clean_export, c431, usage_s=10.0, remaining_after_s=None)
    ok_nr = (ev_none_r["verdict"] == "DO_NOT_START") and ("P5_REMAINING_NOT_GIVEN" in ev_none_r["reasons"])
    guard_ok = guard_ok and ok_nr
    guard_checks.append({"field": "remaining_after_s", "label": "None", "verdict": ev_none_r["verdict"],
                         "reasons": ev_none_r["reasons"], "ok": ok_nr})

    # Invalid usage_s -> DO_NOT_START, P5_USAGE_MALFORMED
    for label, val in (("nan", float("nan")), ("pos_inf", float("inf")), ("neg_inf", float("-inf")),
                       ("neg_1", -1.0), ("bool_True", True), ("bool_False", False), ("str_10", "10")):
        ev = pj431.evaluate(clean_export, c431, usage_s=val, remaining_after_s=450.0)
        ok = (ev["verdict"] == "DO_NOT_START") and ("P5_USAGE_MALFORMED" in ev["reasons"])
        guard_ok = guard_ok and ok
        guard_checks.append({"field": "usage_s", "label": label, "verdict": ev["verdict"],
                             "reasons": ev["reasons"], "ok": ok})
    # None usage_s -> P5_USAGE_NOT_REPORTED
    ev_none_u = pj431.evaluate(clean_export, c431, usage_s=None, remaining_after_s=450.0)
    ok_nu = (ev_none_u["verdict"] == "DO_NOT_START") and ("P5_USAGE_NOT_REPORTED" in ev_none_u["reasons"])
    guard_ok = guard_ok and ok_nu
    guard_checks.append({"field": "usage_s", "label": "None", "verdict": ev_none_u["verdict"],
                         "reasons": ev_none_u["reasons"], "ok": ok_nu})

    # Negative control: untouched w13 prejob_v41.py lets remaining_after_s=NaN pass as START!
    ev41_nan_rem = pj41.evaluate(clean_export, c431, usage_s=10.0, remaining_after_s=float("nan"))
    ev41_nan_rem_bypassed = (ev41_nan_rem["verdict"] == "START")

    # Exact threshold boundaries: S_leak (92/93), S_q0 (193/194), S_q1 (192/193), usage_s (40.0/40.0001), remaining (399.0/398.9999)
    # Find one cell with weight 1 for each stat:
    h_leak = pj431.STATS["S_leak"]()
    h_q0 = pj431.STATS["S_q0"]()
    h_q1 = pj431.STATS["S_q1"]()
    cell_leak1 = int(np.where(h_leak == 1)[0][0])
    cell_q0_1 = int(np.where(h_q0 == 1)[0][0])
    cell_q1_1 = int(np.where(h_q1 == 1)[0][0])

    boundary_checks = {}
    for name, cid, exp_cell, trig_cell, thr, reason in (
        ("S_leak", "KF0", 0, cell_leak1, 92, "P2_LEAKAGE"),
        ("S_q0", "CALZ", 0, cell_q0_1, 193, "P3_NONQND_Q0"),
        ("S_q1", "CALT", 85, cell_q1_1, 192, "P4_NONQND_Q1"),
    ):
        c_at = {k: v.copy() for k, v in clean_cnts.items()}
        c_at[cid][exp_cell] = 2048 - thr
        c_at[cid][trig_cell] = thr
        ev_at = pj431.evaluate(make_prejob_export(c_at, c431), c431, usage_s=10.0, remaining_after_s=450.0)
        c_over = {k: v.copy() for k, v in clean_cnts.items()}
        c_over[cid][exp_cell] = 2048 - (thr + 1)
        c_over[cid][trig_cell] = thr + 1
        ev_over = pj431.evaluate(make_prejob_export(c_over, c431), c431, usage_s=10.0, remaining_after_s=450.0)
        boundary_checks[name] = {
            "threshold": thr,
            "at_thr_verdict": ev_at["verdict"],
            "over_thr_verdict": ev_over["verdict"],
            "over_thr_reasons": ev_over["reasons"],
            "ok": (ev_at["verdict"] == "START" and ev_over["verdict"] == "DO_NOT_START" and reason in ev_over["reasons"]),
        }
    ev_u40 = pj431.evaluate(clean_export, c431, usage_s=40.0, remaining_after_s=399.0)
    ev_u40p = pj431.evaluate(clean_export, c431, usage_s=40.0001, remaining_after_s=399.0)
    ev_r398 = pj431.evaluate(clean_export, c431, usage_s=40.0, remaining_after_s=398.9999)
    boundary_checks["P5_budget"] = {
        "at_40_399_START": ev_u40["verdict"] == "START",
        "over_40_CAP_NOT_HONOURED": ev_u40p["verdict"] == "DO_NOT_START" and "P5_CAP_NOT_HONOURED" in ev_u40p["reasons"],
        "below_399_USAGE_WINDOW": ev_r398["verdict"] == "DO_NOT_START" and "P5_USAGE_WINDOW" in ev_r398["reasons"],
        "ok": (
            ev_u40["verdict"] == "START"
            and ev_u40p["verdict"] == "DO_NOT_START" and "P5_CAP_NOT_HONOURED" in ev_u40p["reasons"]
            and ev_r398["verdict"] == "DO_NOT_START" and "P5_USAGE_WINDOW" in ev_r398["reasons"]
        ),
    }

    # (c) 10,000 random multinomial draws comparing prejob_v431.py vs untouched w13 prejob_v41.py
    ind_laws = np.load(os.path.join(R6, "verification/v_eval6_parts/H3H5/out/laws_independent.npz"))
    N_PRE_MC = 10000
    pre_parity_diffs = 0
    v431_has_diff_key = 0
    v41_has_diff_key = 0
    v431_diff_max_err = 0.0
    n_start_draws = 0
    n_dns_draws = 0
    reason_counts: dict[str, int] = {}

    # Mix nominal laws (K-median-x1.5) with perturbed higher-error mixtures so both START and DO_NOT_START occur!
    p_base = {cid: ind_laws[f"K-median-x1.5__{cid}"].ravel().copy() for cid in ("KF0", "CALZ", "CALT", "CALZXT")}
    p_stress = {}
    for cid, trig_cell in (("KF0", cell_leak1), ("CALZ", cell_q0_1), ("CALT", cell_q1_1), ("CALZXT", cell_q0_1)):
        ps = p_base[cid].copy()
        w = 0.048 if cid == "KF0" else 0.095
        ps = (1.0 - w) * ps
        ps[trig_cell] += w
        p_stress[cid] = ps / ps.sum()

    for i in range(N_PRE_MC):
        use_stress = (i % 3 == 0)
        p_map = p_stress if use_stress else p_base
        cnts = {cid: rng.multinomial(2048, p_map[cid]) for cid in ("KF0", "CALZ", "CALT", "CALZXT")}
        exp_d = make_prejob_export(cnts, c431)  # counts-only stats are order-invariant
        u_val = float(rng.uniform(5.0, 42.0)) if (i % 10 == 0) else float(rng.uniform(5.0, 38.0))
        r_val = float(rng.uniform(390.0, 460.0)) if (i % 10 == 1) else float(rng.uniform(400.0, 480.0))
        ev431 = pj431.evaluate(exp_d, c431, usage_s=u_val, remaining_after_s=r_val)
        ev41 = pj41.evaluate(exp_d, c431, usage_s=u_val, remaining_after_s=r_val)

        if ev431["verdict"] == "START":
            n_start_draws += 1
        else:
            n_dns_draws += 1
            for rr in ev431["reasons"]:
                reason_counts[rr] = reason_counts.get(rr, 0) + 1

        if (
            ev431["verdict"] != ev41["verdict"]
            or ev431["reasons"] != ev41["reasons"]
            or ev431["statistics"] != ev41["statistics"]
        ):
            pre_parity_diffs += 1
        # Check report_only keys other than CALZXT_minus_CALZ_err are identical
        rep431_no_diff = {k: v for k, v in ev431["report_only"].items() if k != "CALZXT_minus_CALZ_err"}
        if rep431_no_diff != ev41["report_only"]:
            pre_parity_diffs += 1
        if "CALZXT_minus_CALZ_err" in ev431["report_only"]:
            v431_has_diff_key += 1
            err = abs(ev431["report_only"]["CALZXT_minus_CALZ_err"]
                      - (ev431["report_only"]["CALZXT_err_rate"] - ev431["report_only"]["CALZ_err_rate"]))
            if err > v431_diff_max_err:
                v431_diff_max_err = err
        if "CALZXT_minus_CALZ_err" in ev41["report_only"]:
            v41_has_diff_key += 1

    all_consistency_ok = all(consistency.values())
    all_mc_ok = (mc_hard_violations_honour == 0 and mc_allowance_violations_honour == 0 and parity_diffs_budget == 0)
    all_h4f1_ok = (h4f1_failures == 0 and clamp_ok and neg_ctrl_v43_vulnerable)
    all_prejob_ok = (
        synth_report_ok
        and guard_ok
        and ev41_nan_rem_bypassed
        and all(v["ok"] for v in boundary_checks.values())
        and pre_parity_diffs == 0
        and v431_has_diff_key == N_PRE_MC
        and v41_has_diff_key == 0
        and v431_diff_max_err < 1e-15
    )

    h4_met = all_consistency_ok and all_mc_ok and all_h4f1_ok and all_prejob_ok

    out = {
        "part": "V-eval7 H4 Hard Budget + H4-F1 + prejob_v431 Verification",
        "campaign_sha256": CAMPAIGN_431_SHA,
        "budget_v42_v431_sha256": bv431_sha,
        "budget_v42_v43_sha256": bv43_sha,
        "prejob_v431_sha256": pj431_sha,
        "prejob_v41_sha256": PREJOB_41_SHA,
        "paths_enumeration": {
            "n_paths": len(path_rows),
            "worst_cap_sum_s": worst_cap_sum,
            "worst_reserve_sum_s": worst_res_sum,
            "worst_reserve_plus_safety_s": worst_res_plus_safety,
            "worst_r5_pess_per_pub_s": worst_r5_pess_per_pub,
            "all_paths": path_rows,
            "consistency": consistency,
            "all_ok": all_consistency_ok,
        },
        "adversarial_mc_50k": {
            "n_trials": N_MC,
            "multi_attempt_trials": mc_multi_attempt_trials,
            "duplicate_job_trials": mc_duplicate_job_trials,
            "bad_usage_injected": mc_bad_usage_injected,
            "submitted_B_count": mc_submitted_B_count,
            "stopped_by_before": mc_stopped_by_before,
            "stopped_by_u1_pre_or_p2": mc_stopped_by_u1_pre_or_p2,
            "stopped_by_u2": mc_stopped_by_u2,
            "hard_budget_violations_gt_480s_under_honour": mc_hard_violations_honour,
            "allowance_violations_gt_600s_under_honour": mc_allowance_violations_honour,
            "max_attempt_actual_usage_s": mc_max_actual_total_honour,
            "max_window_actual_usage_s": mc_max_window_total_honour,
            "parity_vs_v43_n_inputs": N_PARITY_B,
            "parity_vs_v43_diffs": parity_diffs_budget,
            "all_ok": all_mc_ok,
        },
        "h4_f1_attack": {
            "n_cases": len(h4f1_cases),
            "failures": h4f1_failures,
            "u2_threshold_clamping_ok": clamp_ok,
            "negative_control_v43_vulnerable": neg_ctrl_v43_vulnerable,
            "sample_cases": h4f1_cases[:15] + [c for c in h4f1_cases if c["kind"] == "invalid_cap"],
            "all_ok": all_h4f1_ok,
        },
        "prejob_v431_verification": {
            "synthetic_report_checks": synth_report_checks,
            "synthetic_report_ok": synth_report_ok,
            "guard_checks": guard_checks,
            "guard_ok": guard_ok,
            "negative_control_v41_nan_remaining_bypassed": ev41_nan_rem_bypassed,
            "boundary_checks": boundary_checks,
            "mc_parity_n_draws": N_PRE_MC,
            "mc_parity_diffs": pre_parity_diffs,
            "mc_start_draws": n_start_draws,
            "mc_dns_draws": n_dns_draws,
            "mc_dns_reason_counts": reason_counts,
            "v431_has_CALZXT_minus_CALZ_err": v431_has_diff_key,
            "v41_has_CALZXT_minus_CALZ_err": v41_has_diff_key,
            "v431_diff_max_err": v431_diff_max_err,
            "all_ok": all_prejob_ok,
        },
        "verdict": "MET" if h4_met else "NOT_MET",
        "elapsed_seconds": round(time.time() - t0, 2),
    }

    with open(os.path.join(OUT_DIR, "v3_h4_budget_prejob.json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2, sort_keys=True)

    print(f"H4={out['verdict']}  paths={len(path_rows)} worst_cap={worst_cap_sum} worst_res+saf={worst_res_plus_safety} "
          f"worst_r5={worst_r5_pess_per_pub:.3f}")
    print(f"MC 50k: violations_480={mc_hard_violations_honour} violations_600={mc_allowance_violations_honour} "
          f"max_window_s={mc_max_window_total_honour:.3f} parity_10k_diffs={parity_diffs_budget}")
    print(f"H4-F1: cases={len(h4f1_cases)} failures={h4f1_failures} clamp_ok={clamp_ok} v43_neg_ctrl_vuln={neg_ctrl_v43_vulnerable}")
    print(f"prejob_v431: synth_ok={synth_report_ok} guard_ok={guard_ok} v41_nan_bypass={ev41_nan_rem_bypassed} "
          f"parity_10k_diffs={pre_parity_diffs} v431_key={v431_has_diff_key}/{N_PRE_MC} v41_key={v41_has_diff_key}/{N_PRE_MC} "
          f"START={n_start_draws} DNS={n_dns_draws} elapsed={out['elapsed_seconds']}s")
    return 0 if h4_met else 1


if __name__ == "__main__":
    sys.exit(main())
