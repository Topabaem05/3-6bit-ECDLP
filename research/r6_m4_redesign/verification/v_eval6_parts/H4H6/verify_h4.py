"""Independent V-eval6 H4 (Budget Hard Caps) Verifier for Frozen Campaign v4.3.

Read-only on frozen registration and USER_PACKAGE; writes no files inside w8-w15.
Never touches IBM, never reads credentials, never submits anything.
"""
from __future__ import annotations

from fractions import Fraction
import hashlib
import importlib.util
import json
import math
import os
import random
import sys

R6_DIR = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
REG_PATH = os.path.join(R6_DIR, "w15_campaign_v4_3/campaign_v4_3.json")
EXPECTED_REG_SHA256 = "668b8444aa1ed8e2acc5078b9cdb19bd6738a88a9ead205f667c228e5935fb48"
BUDGET_V42_PATH = os.path.join(R6_DIR, "w15_campaign_v4_3/USER_PACKAGE/protocol42/budget_v42.py")
BUDGET_W10_PATH = os.path.join(R6_DIR, "w10_tools/budget/budget.py")
OUT_JSON = os.path.join(R6_DIR, "verification/v_eval6_parts/H4H6/h4_raw.json")


def sha256_file(path: str) -> str:
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def load_mod(path: str, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def r5_job_cost(pubs, models, dur_by_role, dur_by_id, variant: str, mode: str) -> float:
    m = models[variant]
    overhead = float(m["overhead_s"])
    rep_delay = float(m["rep_delay_s"])
    n_sub = 1 if mode == "per_job" else len(pubs)
    total = n_sub * overhead
    for cid, role, shots in pubs:
        if cid in dur_by_id:
            d_us = float(dur_by_id[cid][variant])
        else:
            d_us = float(dur_by_role[role][variant])
        total += int(shots) * (rep_delay + d_us * 1e-6)
    return total


def main() -> int:
    reg_sha = sha256_file(REG_PATH)
    assert reg_sha == EXPECTED_REG_SHA256, f"Registration sha256 mismatch: {reg_sha}"

    with open(REG_PATH, "rb") as fh:
        reg = json.loads(fh.read().decode("utf-8"))

    # Verify module pins
    bv_rel = "w15_campaign_v4_3/USER_PACKAGE/protocol42/budget_v42.py"
    bw_rel = "w10_tools/budget/budget.py"
    bv_sha = sha256_file(BUDGET_V42_PATH)
    bw_sha = sha256_file(BUDGET_W10_PATH)
    pin_checks = {
        "campaign_v4_3.json": {"sha256": reg_sha, "expected": EXPECTED_REG_SHA256, "ok": reg_sha == EXPECTED_REG_SHA256},
        bv_rel: {
            "sha256": bv_sha,
            "pin": reg["pins"][bv_rel],
            "operator_chain_sha": reg["operator_chain"]["modules"]["budget_v42"]["sha256"],
            "ok": bv_sha == reg["pins"][bv_rel] == reg["operator_chain"]["modules"]["budget_v42"]["sha256"],
        },
        bw_rel: {
            "sha256": bw_sha,
            "pin": reg["pins"][bw_rel],
            "ok": bw_sha == reg["pins"][bw_rel],
        },
    }

    b = reg["budget"]
    pre_blk = reg["calibration_prejob"]
    probe_jobs_cfg = reg["operator_chain"]["settings"]["probe_jobs"]

    # 1. Parse raw PUB lists directly from their authoritative registration sections
    raw_pubs = {}
    for pname in ("P1", "P1b", "P2"):
        raw_pubs[pname] = [(str(cid), "probe", int(shots)) for cid, shots in probe_jobs_cfg[pname]]
    raw_pubs["PRE"] = [(str(p["id"]), "prejob", int(p["shots"])) for p in pre_blk["pubs"]]
    for j in reg["jobs"]:
        raw_pubs[j["name"]] = [(str(p["id"]), str(p["role"]), int(p["shots"])) for p in j["pubs"]]

    # 2. Cross-check registration consistency
    limit_s = float(b["limit_s"])
    allowance_s = float(b["allowance_s"])
    allowance_window_days = b["allowance_window_days"]
    safety_s = float(b["safety_s"])
    tol_s = float(b["tolerance_s"])
    p2_tol_s = float(b["p2_tolerance_s"])

    jobs_by_name_top = {j["name"]: j for j in reg["jobs"]}
    consistency = {
        "limit_s_eq_480": limit_s == 480.0,
        "allowance_s_le_600": allowance_s <= 600.0 and allowance_s == 600.0,
        "allowance_window_days_eq_28": allowance_window_days == 28,
        "safety_s_eq_10": safety_s == 10.0,
        "tol_s_eq_5": tol_s == 5.0,
        "p2_tol_s_eq_1": p2_tol_s == 1.0,
        "pre_outside_campaign_false": pre_blk["outside_campaign"] is False,
        "pre_counted_in_480_true": b["jobs"]["PRE"]["counted_in_480"] is True,
        "all_6_jobs_counted_in_480": all(b["jobs"][n]["counted_in_480"] is True for n in ("P1", "P1b", "P2", "PRE", "A", "B")),
        "pre_cap_matches_everywhere": (
            int(pre_blk["budget"]["cap_s"]) == int(b["caps"]["PRE"]) == int(b["jobs"]["PRE"]["max_execution_time_s"])
            == int(reg["constants"]["v4_1"]["prejob_cap_s"]) == int(reg["constants"]["v4_2"]["prejob_cap_s"]) == 35
        ),
        "A_cap_matches_everywhere": (
            int(jobs_by_name_top["A"]["max_execution_time_s"]) == int(b["caps"]["A"])
            == int(b["jobs"]["A"]["max_execution_time_s"]) == int(reg["constants"]["v4_2"]["caps_s"]["A"]) == 111
        ),
        "B_cap_matches_everywhere": (
            int(jobs_by_name_top["B"]["max_execution_time_s"]) == int(b["caps"]["B"])
            == int(b["jobs"]["B"]["max_execution_time_s"]) == int(reg["constants"]["v4_2"]["caps_s"]["B"]) == 278
        ),
        "all_caps_match_budget_jobs_and_constants": all(
            int(b["caps"][n]) == int(b["jobs"][n]["max_execution_time_s"]) == int(reg["constants"]["v4_2"]["caps_s"][n])
            for n in ("P1", "P1b", "P2", "PRE", "A", "B")
        ),
        "all_reserves_match": all(
            int(b["reserves"][n]) == int(b["jobs"][n]["reserve_s"])
            for n in ("P1", "P1b", "P2", "PRE", "A", "B")
        ),
        "pub_counts_and_shots_match_budget_jobs": all(
            len(raw_pubs[n]) == int(b["jobs"][n]["n_pubs"])
            and sum(s for _, _, s in raw_pubs[n]) == int(b["jobs"][n]["shots"])
            for n in ("P1", "P1b", "P2", "PRE", "A", "B")
        ),
        "variant_S_chosen": b["variant"]["chosen"] == "S",
        "second_attempt_not_registered": reg["second_attempt"]["registered"] is False,
    }

    # 3. Independent recomputation of per-job R5 costs, reserves, continue bounds, break-even, c* rule
    models = b["models"]
    dur_role = b["durations_us"]
    dur_id = b["durations_us_by_id"]

    per_job = {}
    for name in ("P1", "P1b", "P2", "PRE", "A", "B"):
        pubs = raw_pubs[name]
        shots = sum(s for _, _, s in pubs)
        n_pubs = len(pubs)
        cap = int(b["caps"][name])
        costs = {
            f"{v}_{m}": r5_job_cost(pubs, models, dur_role, dur_id, v, m)
            for v in ("base", "pess")
            for m in ("per_job", "per_pub")
        }
        reserve_calc = max(cap, int(math.ceil(costs["pess_per_pub"])))
        jtol = p2_tol_s if name == "P2" else tol_s
        cont_calc = cap + jtol

        # Break-even ms per shot
        be_calc = {
            "pess_5s_per_pub": 1e3 * (cap - 5.0 * n_pubs) / shots,
            "pess_5s_per_job": 1e3 * (cap - 5.0 * 1) / shots,
            "base_2s_per_pub": 1e3 * (cap - 2.0 * n_pubs) / shots,
            "base_2s_per_job": 1e3 * (cap - 2.0 * 1) / shots,
            "all_in_no_overhead": 1e3 * cap / shots,
        }
        reg_costs = b["jobs"][name]["r5_cost_s"]
        max_cost_diff = max(abs(costs[k] - float(reg_costs[k])) for k in costs)
        reg_be = b["jobs"][name]["break_even_ms"]
        max_be_diff = max(abs(be_calc[k] - float(reg_be[k])) for k in be_calc)

        per_job[name] = {
            "n_pubs": n_pubs,
            "shots": shots,
            "cap_s": cap,
            "reserve_calc_s": reserve_calc,
            "reserve_reg_s": int(b["jobs"][name]["reserve_s"]),
            "reserve_match": reserve_calc == int(b["jobs"][name]["reserve_s"]),
            "continue_bound_calc_s": cont_calc,
            "continue_bound_reg_s": float(b["jobs"][name]["continue_bound_s"]),
            "continue_bound_match": abs(cont_calc - float(b["jobs"][name]["continue_bound_s"])) < 1e-12,
            "r5_cost_calc_s": costs,
            "r5_cost_reg_s": reg_costs,
            "r5_cost_max_abs_diff_s": max_cost_diff,
            "r5_cost_match_1e_4": max_cost_diff < 1e-4,
            "break_even_calc_ms": be_calc,
            "break_even_max_abs_diff_ms": max_be_diff,
            "break_even_match_1e_6": max_be_diff < 1e-6,
            "cap_covers_pess_per_pub": cap >= costs["pess_per_pub"],
        }

    # Check calibration_prejob.budget.cost_s exact match
    pre_cost_base_pub_diff = abs(per_job["PRE"]["r5_cost_calc_s"]["base_per_pub"] - float(pre_blk["budget"]["cost_s"]["base"]["per_pub_total"]))
    pre_cost_pess_pub_diff = abs(per_job["PRE"]["r5_cost_calc_s"]["pess_per_pub"] - float(pre_blk["budget"]["cost_s"]["pess"]["per_pub_total"]))

    # Recompute caps_rule formula exactly using rational arithmetic
    fixed_reserves_sum = sum(per_job[n]["reserve_calc_s"] for n in ("P1", "P1b", "P2", "PRE"))
    ab_n_pubs = per_job["A"]["n_pubs"] + per_job["B"]["n_pubs"]
    ab_shots = per_job["A"]["shots"] + per_job["B"]["shots"]
    c_star_exact = Fraction(int(limit_s) - int(safety_s) - fixed_reserves_sum - 5 * ab_n_pubs, ab_shots)
    cap_A_from_rule = int(math.floor(5 * per_job["A"]["n_pubs"] + per_job["A"]["shots"] * c_star_exact))
    cap_B_from_rule = int(math.floor(5 * per_job["B"]["n_pubs"] + per_job["B"]["shots"] * c_star_exact))
    cont_before_B_full = sum(per_job[n]["continue_bound_calc_s"] for n in ("P1", "P1b", "P2", "PRE", "A"))
    capB_min_calc = int(math.floor(limit_s - tol_s - cont_before_B_full))

    formula_checks = {
        "fixed_reserves_sum_s": fixed_reserves_sum,
        "ab_n_pubs": ab_n_pubs,
        "ab_shots": ab_shots,
        "c_star_exact": str(c_star_exact),
        "c_star_ms": float(c_star_exact) * 1e3,
        "c_star_matches_reg": str(c_star_exact) == b["c_star_rule_s_per_shot"],
        "cap_A_from_rule": cap_A_from_rule,
        "cap_B_from_rule": cap_B_from_rule,
        "caps_AB_match_rule": cap_A_from_rule == 111 and cap_B_from_rule == 278,
        "cont_before_B_full_s": cont_before_B_full,
        "capB_min_calc_s": capB_min_calc,
        "capB_min_reg_s": int(b["capB_min_s"]),
        "capB_min_matches_reg": capB_min_calc == int(b["capB_min_s"]) == 274,
        "pre_cost_exact_match": pre_cost_base_pub_diff < 1e-12 and pre_cost_pess_pub_diff < 1e-12,
    }

    # 4. Enumerate EVERY allowed path (all 4 declared probe sets + all non-empty prefixes + campaign-only paths)
    full_chains = {
        "P1": ["P1", "PRE", "A", "B"],
        "P1+P1b": ["P1", "P1b", "PRE", "A", "B"],
        "P1+P2": ["P1", "P2", "PRE", "A", "B"],
        "P1+P1b+P2": ["P1", "P1b", "P2", "PRE", "A", "B"],
    }
    all_paths_set = set()
    for ch in full_chains.values():
        for i in range(1, len(ch) + 1):
            all_paths_set.add(tuple(ch[:i]))
    # Also include campaign["paths"] ([A], [A, B]) explicitly
    for p in reg["paths"]:
        for i in range(1, len(p) + 1):
            all_paths_set.add(tuple(p[:i]))

    all_paths = sorted(all_paths_set, key=lambda p: (len(p), p))
    path_rows = []
    for p in all_paths:
        cap_sum = sum(per_job[n]["cap_s"] for n in p)
        res_sum = sum(per_job[n]["reserve_calc_s"] for n in p)
        costs = {
            k: sum(per_job[n]["r5_cost_calc_s"][k] for n in p)
            for k in ("base_per_job", "base_per_pub", "pess_per_job", "pess_per_pub")
        }
        path_rows.append({
            "path": list(p),
            "path_str": "->".join(p),
            "cap_sum_s": cap_sum,
            "reserve_sum_s": res_sum,
            "reserve_plus_safety_s": res_sum + safety_s,
            "cap_within_480": cap_sum <= limit_s,
            "reserve_within_480": res_sum <= limit_s,
            "reserve_plus_safety_within_480": (res_sum + safety_s) <= limit_s,
            "r5_cost_s": costs,
            "all_r5_within_480": all(v <= limit_s for v in costs.values()),
        })

    worst_cap_row = max(path_rows, key=lambda r: r["cap_sum_s"])
    worst_res_row = max(path_rows, key=lambda r: r["reserve_sum_s"])
    worst_pess_row = max(path_rows, key=lambda r: r["r5_cost_s"]["pess_per_pub"])

    # Check minimum_remaining_allowance_s table against registration
    min_rem_calc = {}
    for label, ch in full_chains.items():
        tbl = {}
        for i, n in enumerate(ch):
            own = per_job[n]["cap_s"] if n == "B" else per_job[n]["reserve_calc_s"]
            tbl[n] = float(own + tol_s + sum(per_job[k]["reserve_calc_s"] + tol_s for k in ch[i + 1:]))
        min_rem_calc[label] = tbl
    min_rem_reg = b["minimum_remaining_allowance_s"]["by_declared_probe_set"]
    min_rem_exact_match = (min_rem_calc == min_rem_reg)
    min_rem_max_s = max(v for tbl in min_rem_calc.values() for v in tbl.values())
    min_rem_all_le_600 = min_rem_max_s <= allowance_s

    # Verify reg["budget"]["paths"]["table"]
    full_path_compare = []
    for row in b["paths"]["table"]:
        p = tuple(row["path"].split("->"))
        calc_row = next(r for r in path_rows if tuple(r["path"]) == p)
        full_path_compare.append({
            "path": row["path"],
            "cap_sum_match": calc_row["cap_sum_s"] == row["cap_sum_s"],
            "reserve_sum_match": calc_row["reserve_sum_s"] == row["reserve_sum_s"],
            "pess_per_pub_diff_s": abs(calc_row["r5_cost_s"]["pess_per_pub"] - float(row["pess_per_pub_cost_s"])),
            "ok": (
                calc_row["cap_sum_s"] == row["cap_sum_s"]
                and calc_row["reserve_sum_s"] == row["reserve_sum_s"]
                and abs(calc_row["r5_cost_s"]["pess_per_pub"] - float(row["pess_per_pub_cost_s"])) < 1e-3
            ),
        })

    # 5. Direct testing of USER_PACKAGE/protocol42/budget_v42.py and w10_tools/budget/budget.py
    BV = load_mod(BUDGET_V42_PATH, "verify_budget_v42")
    BW = load_mod(BUDGET_W10_PATH, "verify_budget_w10")

    R = BV.rules(reg)
    full_plan = BV.plan(R, ("P1b", "P2"))
    p1_plan = BV.plan(R, ())

    bw_hc = BW.hard_cap_table(reg)
    bw_pc = BW.path_costs(reg)

    edge_tests = {}

    # 5a. rules() tamper checks
    tamper_results = {}
    for label, mut in (
        ("caps_A_mismatch", lambda c: c["budget"]["caps"].__setitem__("A", 112)),
        ("jobs_A_mismatch", lambda c: c["jobs"][0].__setitem__("max_execution_time_s", 112)),
        ("pre_cap_mismatch", lambda c: c["calibration_prejob"]["budget"].__setitem__("cap_s", 36)),
        ("nan_limit", lambda c: c["budget"].__setitem__("limit_s", float("nan"))),
        ("missing_order_job", lambda c: c["budget"]["order"].pop()),
    ):
        c2 = json.loads(json.dumps(reg))
        mut(c2)
        try:
            BV.rules(c2)
            tamper_results[label] = {"raised": False}
        except BV.BudgetError as exc:
            tamper_results[label] = {"raised": True, "error": str(exc)}
    edge_tests["rules_validation"] = tamper_results

    # 5b. NaN / inf / -inf / negative / bool / str / None usage in counted_usage, honoured, after, before
    bad_usages = [
        ("None", None),
        ("nan", float("nan")),
        ("pos_inf", float("inf")),
        ("neg_inf", float("-inf")),
        ("negative", -0.001),
        ("bool_True", True),
        ("bool_False", False),
        ("str_10", "10"),
        ("dict", {}),
    ]
    bad_usage_results = {}
    for label, val in bad_usages:
        c_A, rep_A = BV.counted_usage(R["jobs"]["A"], 111, val)
        c_P2, rep_P2 = BV.counted_usage(R["jobs"]["P2"], 3, val)
        h_A = BV.honoured(R["jobs"]["A"], 111, val)
        aft_PRE = BV.after(R, "PRE", 35, val)
        aft_P2 = BV.after(R, "P2", 3, val, cut=True)
        aft_A = BV.after(R, "A", 111, val)
        bef_rem = BV.before(R, full_plan, "P1", [], 0.0, 600.0, val)
        bef_rstart = BV.before(R, full_plan, "P1", [], 0.0, val, 600.0)
        bef_prior = BV.before(R, full_plan, "P1", [], val, 600.0, 600.0)
        bad_usage_results[label] = {
            "counted_A": c_A,
            "reported_A": rep_A,
            "counted_P2": c_P2,
            "honoured_A": h_A,
            "after_PRE": aft_PRE,
            "after_P2": aft_P2,
            "after_A": aft_A,
            "before_bad_R_reported": bef_rem,
            "before_bad_R_start": bef_rstart,
            "before_bad_prior_S_L": bef_prior,
            "ok": (
                c_A == 116.0 and rep_A is False
                and c_P2 == 19.0 and rep_P2 is False  # max(3, reserve=14) + 5 = 19
                and h_A is None
                and aft_PRE == "P5_USAGE_NOT_REPORTED"
                and aft_P2 == "P2_USAGE_NOT_REPORTED"
                and aft_A == "continue"
                and bef_rem["submit"] is False and bef_rem["reason"] == "REMAINING_NOT_GIVEN"
                and bef_rstart["submit"] is False and bef_rstart["reason"] == "REMAINING_NOT_GIVEN"
                and bef_prior["submit"] is False and bef_prior["reason"] == "REMAINING_NOT_GIVEN"
            ),
        }
    edge_tests["invalid_usage_and_remaining"] = bad_usage_results

    # 5c. Cap-not-honoured exact boundaries (registered cap & lowered cap)
    cap_honour_tests = {
        "A_exact_116": {"res": BV.after(R, "A", 111, 116.0), "expect": "continue"},
        "A_over_116_001": {"res": BV.after(R, "A", 111, 116.001), "expect": "CAP_NOT_HONOURED"},
        "A_lowered_100_exact_105": {"res": BV.after(R, "A", 100, 105.0), "expect": "continue"},
        "A_lowered_100_over_105_001": {"res": BV.after(R, "A", 100, 105.001), "expect": "CAP_NOT_HONOURED"},
        "PRE_exact_40": {"res": BV.after(R, "PRE", 35, 40.0), "expect": "continue"},
        "PRE_over_40_001": {"res": BV.after(R, "PRE", 35, 40.001), "expect": "P5_CAP_NOT_HONOURED"},
        "P1_exact_26": {"res": BV.after(R, "P1", 21, 26.0), "expect": "continue"},
        "P1_over_26_001": {"res": BV.after(R, "P1", 21, 26.001), "expect": "CAP_NOT_HONOURED"},
        "P1b_exact_15": {"res": BV.after(R, "P1b", 10, 15.0), "expect": "continue"},
        "P1b_over_15_001": {"res": BV.after(R, "P1b", 10, 15.001), "expect": "CAP_NOT_HONOURED"},
        "P2_cut_exact_4": {"res": BV.after(R, "P2", 3, 4.0, cut=True), "expect": "continue"},
        "P2_cut_over_4_001": {"res": BV.after(R, "P2", 3, 4.001, cut=True), "expect": "P2_F12_CAP_NOT_HONOURED"},
        "P2_not_cut_3": {"res": BV.after(R, "P2", 3, 3.0, cut=False), "expect": "P2_F12_CAP_NOT_HONOURED"},
        "B_rolled_274_exact_279": {"res": BV.after(R, "B", 274, 279.0), "expect": "continue"},
        "B_rolled_274_over_279_001": {"res": BV.after(R, "B", 274, 279.001), "expect": "CAP_NOT_HONOURED"},
    }
    for k, v in cap_honour_tests.items():
        v["ok"] = (v["res"] == v["expect"])
    edge_tests["cap_honour_boundaries"] = cap_honour_tests

    # 5d. Exact capB_min boundary (274 s) and rolled cap B tests
    exec_before_B_base = [("P1", 21, 26.0), ("P1b", 10, 15.0), ("P2", 3, 4.0), ("PRE", 35, 40.0), ("A", 111, 116.0)]
    # Sum = 201.0 -> floor(480 - 201 - 5) = 274
    capB_tests = {}
    for label, uA, prior_SL, R_rep, exp_submit, exp_cap, exp_reason in [
        ("exact_capB_min_274_SL201", 116.0, 0.0, 600.0, True, 274, "OK"),
        ("below_capB_min_273_SL201_001", 116.001, 0.0, 600.0, False, 273, "B_CAP_BELOW_MIN"),
        ("full_capB_278_SL197", 112.0, 0.0, 600.0, True, 278, "OK"),
        ("rolled_capB_277_SL197_1", 112.1, 0.0, 600.0, True, 277, "OK"),
        ("capB_274_exact_allowance_279", 116.0, 0.0, 279.0, True, 274, "OK"),
        ("capB_274_below_allowance_278_999", 116.0, 0.0, 278.999, False, 274, "ALLOWANCE"),
        ("capB_278_exact_allowance_283", 100.0, 0.0, 283.0, True, 278, "OK"),
        ("capB_278_below_allowance_282_999", 100.0, 0.0, 282.999, False, 278, "ALLOWANCE"),
        ("prior_SL_pushes_below_capB_min", 100.0, 16.001, 600.0, False, 273, "B_CAP_BELOW_MIN"),
        ("unreported_A_usage_counts_116", None, 0.0, 600.0, True, 274, "OK"),
        ("unreported_A_plus_prior_0_01_refuses_B", None, 0.01, 600.0, False, 273, "B_CAP_BELOW_MIN"),
    ]:
        ex = exec_before_B_base[:-1] + [("A", 111, uA)]
        res = BV.before(R, full_plan, "B", ex, prior_SL, 600.0, R_rep)
        capB_tests[label] = {
            "result": res,
            "ok": res["submit"] == exp_submit and res["cap_s"] == exp_cap and res["reason"] == exp_reason,
        }
    edge_tests["capB_min_and_rolling"] = capB_tests

    # 5e. Allowance depletion & HARD_BUDGET before earlier jobs + duplicate / out-of-order
    depletion_tests = {}
    # Full plan before P1: need_s = 499.0, prior_SL max = 0.0
    for label, plan_obj, jname, ex, prior_SL, R_start, R_rep, exp_sub, exp_reason in [
        ("full_P1_exact_499", full_plan, "P1", [], 0.0, 499.0, 499.0, True, "OK"),
        ("full_P1_below_498_999", full_plan, "P1", [], 0.0, 498.999, 498.999, False, "ALLOWANCE"),
        ("full_P1_prior_SL_0_001_HARD_BUDGET", full_plan, "P1", [], 0.001, 600.0, 600.0, False, "HARD_BUDGET"),
        ("p1only_P1_exact_465", p1_plan, "P1", [], 0.0, 465.0, 465.0, True, "OK"),
        ("p1only_P1_below_464_999", p1_plan, "P1", [], 0.0, 464.999, 464.999, False, "ALLOWANCE"),
        ("p1only_P1_prior_SL_19_0_OK", p1_plan, "P1", [], 19.0, 600.0, 600.0, True, "OK"),
        ("p1only_P1_prior_SL_19_001_HARD_BUDGET", p1_plan, "P1", [], 19.001, 600.0, 600.0, False, "HARD_BUDGET"),
        ("PRE_exact_439", full_plan, "PRE", [("P1", 21, 5.0), ("P1b", 10, 3.0), ("P2", 3, 3.5)], 0.0, 600.0, 439.0, True, "OK"),
        ("PRE_below_438_999", full_plan, "PRE", [("P1", 21, 5.0), ("P1b", 10, 3.0), ("P2", 3, 3.5)], 0.0, 600.0, 438.999, False, "ALLOWANCE"),
        ("PRE_lagging_reported_caught_by_R_start_minus_cnt", full_plan, "PRE", [("P1", 21, 20.0), ("P1b", 10, 10.0), ("P2", 3, 3.5)], 0.0, 470.0, 470.0, False, "ALLOWANCE"),
        ("A_exact_399", full_plan, "A", [("P1", 21, 5.0), ("P1b", 10, 3.0), ("P2", 3, 3.5), ("PRE", 35, 10.0)], 0.0, 600.0, 399.0, True, "OK"),
        ("A_below_398_999", full_plan, "A", [("P1", 21, 5.0), ("P1b", 10, 3.0), ("P2", 3, 3.5), ("PRE", 35, 10.0)], 0.0, 600.0, 398.999, False, "ALLOWANCE"),
        ("undeclared_P2_refused", p1_plan, "P2", [("P1", 21, 5.0)], 0.0, 600.0, 600.0, False, "JOB_NOT_IN_DECLARED_PLAN"),
        ("out_of_order_skip_PRE", p1_plan, "A", [("P1", 21, 5.0)], 0.0, 600.0, 600.0, False, "OUT_OF_ORDER"),
        ("duplicate_A_in_executed_refused", p1_plan, "B", [("P1", 21, 5.0), ("PRE", 35, 10.0), ("A", 111, 20.0), ("A", 111, 20.0)], 0.0, 600.0, 600.0, False, "OUT_OF_ORDER"),
    ]:
        res = BV.before(R, plan_obj, jname, ex, prior_SL, R_start, R_rep)
        depletion_tests[label] = {
            "result": res,
            "ok": res["submit"] == exp_sub and res["reason"] == exp_reason,
        }
    edge_tests["allowance_and_hard_budget_boundaries"] = depletion_tests

    # 5f. CRITICAL ADVERSARIAL CHECKS on budget_v42.py:
    #     (i) submitted_cap > registered_cap (SUBMITTED_CAP_ABOVE_REGISTERED & min(submitted, registered) + 5 s)
    #     (ii) invalid submitted_cap (NaN, inf, negative, bool, str) in counted_usage / honoured / after / before
    adv_submitted_cap = {}
    adv_submitted_cap["honoured_A_cap200_U150"] = {
        "returned": BV.honoured(R["jobs"]["A"], 200, 150.0),
        "expected_if_min_sub_reg": False,
        "uses_min_sub_reg": BV.honoured(R["jobs"]["A"], 200, 150.0) is False,
        "note": "registered cap_A=111, tol=5 -> min(200,111)+5=116 < 150, but budget_v42.honoured compares usage <= submitted_cap + tol (205)",
    }
    adv_submitted_cap["after_A_cap200_U150"] = {
        "returned": BV.after(R, "A", 200, 150.0),
        "refused_above_registered_or_overrun": BV.after(R, "A", 200, 150.0) != "continue",
    }
    adv_submitted_cap["after_A_cap200_U30"] = {
        "returned": BV.after(R, "A", 200, 30.0),
        "refused_above_registered": BV.after(R, "A", 200, 30.0) != "continue",
    }
    adv_submitted_cap["before_B_after_A_cap200_U30"] = {
        "returned": BV.before(R, p1_plan, "B", [("P1", 21, 5.0), ("PRE", 35, 10.0), ("A", 200, 30.0)], 0.0, 600.0, 555.0),
        "refused_above_registered": BV.before(R, p1_plan, "B", [("P1", 21, 5.0), ("PRE", 35, 10.0), ("A", 200, 30.0)], 0.0, 600.0, 555.0)["submit"] is False,
    }
    # Check invalid submitted_cap = NaN / inf / negative with usage=None in before() for BOTH B and non-B (A)!
    for sc_label, sc_val in [("nan", float("nan")), ("pos_inf", float("inf")), ("neg_100", -100.0)]:
        try:
            cu_val = BV.counted_usage(R["jobs"]["A"], sc_val, None)
            cu_str = repr(cu_val)
        except Exception as exc:
            cu_str = f"RAISED:{type(exc).__name__}:{exc}"
        try:
            hn_val = BV.honoured(R["jobs"]["A"], sc_val, 500.0)
            hn_str = repr(hn_val)
        except Exception as exc:
            hn_str = f"RAISED:{type(exc).__name__}:{exc}"
        try:
            bf_B = BV.before(R, p1_plan, "B", [("P1", 21, 5.0), ("PRE", 35, 10.0), ("A", sc_val, None)], 0.0, 600.0, 600.0)
        except Exception as exc:
            bf_B = f"RAISED:{type(exc).__name__}:{exc}"
        try:
            bf_A = BV.before(R, p1_plan, "A", [("P1", sc_val, None), ("PRE", 35, 10.0)], 0.0, 600.0, 600.0)
        except Exception as exc:
            bf_A = f"RAISED:{type(exc).__name__}:{exc}"
        adv_submitted_cap[f"invalid_submitted_cap_{sc_label}"] = {
            "counted_usage_when_usage_None": cu_str,
            "honoured_when_usage_500": hn_str,
            "before_B_when_A_usage_None": bf_B,
            "before_A_when_P1_usage_None": bf_A,
        }
    edge_tests["adversarial_submitted_cap_on_budget_v42"] = adv_submitted_cap

    # Also cross-check legacy Chain T w13_campaign_v4_1/package/tools/budget/budget_hw.py (referenced by hardware_package.fix_files_sha256["1"], NOT in USER_PACKAGE)
    bhw_rel = "w13_campaign_v4_1/package/tools/budget/budget_hw.py"
    bhw_path = os.path.join(R6_DIR, bhw_rel)
    bhw_sha = sha256_file(bhw_path)
    BHW = load_mod(bhw_path, "verify_budget_hw_legacy")
    pin_camp = BHW.P.load_campaign(REG_PATH, EXPECTED_REG_SHA256)
    try:
        legacy_cap200_u150 = BHW.next_job_cap(pin_camp, "B", {"A": 150.0}, submitted_caps={"A": 200})
        legacy_call_res = {"ok": True, "stop": legacy_cap200_u150["stop"], "reasons": legacy_cap200_u150["reasons"]}
    except Exception as exc:
        legacy_call_res = {"ok": False, "error": f"{type(exc).__name__}: {exc}"}
    edge_tests["legacy_chain_T_budget_hw_comparison"] = {
        "file": bhw_rel,
        "sha256": bhw_sha,
        "matches_fix_files_sha256_1": bhw_sha == reg["hardware_package"]["fix_files_sha256"]["1"][bhw_rel],
        "in_USER_PACKAGE": False,
        "in_registration_pins": bhw_rel in reg["pins"],
        "v43_call_result": legacy_call_res,
        "note": "Legacy Chain T budget_hw.py (explicitly unregistered in hardware_package.operator_chain) cannot parse v4.3 amendment keys; Chain R uses USER_PACKAGE/protocol42/budget_v42.py exclusively.",
    }

    # Also test pinned prejob_v41.py P5 budget checks (cap=35, overrun_margin=5 -> 40 s, remaining_needed_after=399 s)
    pj_rel = "w13_campaign_v4_1/protocol/prejob_v41.py"
    PJ = load_mod(os.path.join(R6_DIR, pj_rel), "verify_prejob_v41")
    # Build minimal valid export dict with expected cells
    import base64 as _b64
    exp_sha = reg["pins"]["w10_tools/operator/export_shots.py"]
    pj_pubs = []
    for idx, p in enumerate(pre_blk["pubs"]):
        raw = bytes([int(p["expected_cell"])] * int(p["shots"]))
        pj_pubs.append({
            "index": idx, "id": p["id"], "n": int(p["shots"]),
            "cells_b64": _b64.b64encode(raw).decode("ascii"),
            "cells_sha256": hashlib.sha256(raw).hexdigest(),
            "metadata_id_checked": True,
        })
    pj_export = {"job": "PRE", "exporter_sha256": exp_sha, "pubs": pj_pubs}
    prejob_p5_tests = {}
    for lbl, u, rem, exp_v, exp_r in [
        ("ok_u40_rem399", 40.0, 399.0, "START", []),
        ("overrun_u40_001", 40.001, 500.0, "DO_NOT_START", ["P5_CAP_NOT_HONOURED"]),
        ("low_rem_398_999", 10.0, 398.999, "DO_NOT_START", ["P5_USAGE_WINDOW"]),
        ("usage_None", None, 500.0, "DO_NOT_START", ["P5_USAGE_NOT_REPORTED"]),
        ("usage_nan", float("nan"), 500.0, "DO_NOT_START", ["P5_USAGE_MALFORMED"]),
        ("usage_inf", float("inf"), 500.0, "DO_NOT_START", ["P5_CAP_NOT_HONOURED"]),
        ("usage_neg", -1.0, 500.0, "DO_NOT_START", ["P5_USAGE_MALFORMED"]),
        ("usage_bool", True, 500.0, "DO_NOT_START", ["P5_USAGE_MALFORMED"]),
        ("rem_None", 10.0, None, "DO_NOT_START", ["P5_REMAINING_NOT_GIVEN"]),
        ("rem_bool", 10.0, True, "DO_NOT_START", ["P5_REMAINING_NOT_GIVEN"]),
        ("rem_nan_direct_prejob_v41", 10.0, float("nan"), "START", []),  # known nuance: s3c_calib sanitizes via valid_number before calling prejob_v41!
    ]:
        r_pj = PJ.evaluate(pj_export, reg, u, rem)
        prejob_p5_tests[lbl] = {
            "verdict": r_pj["verdict"],
            "reasons": r_pj["reasons"],
            "matches_expected": r_pj["verdict"] == exp_v and r_pj["reasons"] == exp_r,
        }
    edge_tests["prejob_v41_P5_budget"] = prejob_p5_tests

    # Also test derived limits (rep_delay_max_s, f9_ratio_max)
    rd_max = BV.rep_delay_max_s(reg, R)
    f9_max = BV.f9_ratio_max(reg, R)
    # Cross-check independent calculation
    rd_indep = {}
    f9_indep = {}
    for name in ("PRE", "A", "B"):
        pubs = raw_pubs[name]
        shots = sum(s for _, _, s in pubs)
        mean_d_s = sum(s * (float(dur_id[c]["pess"]) if c in dur_id else float(dur_role[r]["pess"])) for c, r, s in pubs) / shots * 1e-6
        rd_indep[name] = (per_job[name]["cap_s"] - 5.0 * len(pubs)) / shots - mean_d_s
        f9_indep[name] = per_job[name]["cap_s"] / per_job[name]["r5_cost_calc_s"]["pess_per_pub"]
    derived_limits = {
        "rep_delay_max_s": rd_max,
        "rep_delay_max_indep_diff": max(abs(rd_max["per_job_s"][k] - rd_indep[k]) for k in rd_indep),
        "f9_ratio_max": f9_max,
        "f9_ratio_max_indep_diff": max(abs(f9_max["per_job"][k] - f9_indep[k]) for k in f9_indep),
    }

    # 6. Randomised adversarial simulation (50,000 attempts) under IBM cap-honour assumption
    rng = random.Random(20261208)
    n_trials = 50000
    max_total_480_honoured = 0.0
    max_total_allow_honoured = 0.0
    n_violations_480 = 0
    n_violations_allow = 0
    n_completed_B = 0
    n_stopped_U2 = 0
    n_stopped_H_or_W = 0
    opt_choices = [(), ("P1b",), ("P2",), ("P1b", "P2")]
    for _ in range(n_trials):
        opt = rng.choice(opt_choices)
        pl = BV.plan(R, opt)
        prior_SL = rng.choice([0.0, 0.0, 0.0, rng.uniform(0.0, 60.0)])
        R_start = rng.uniform(250.0, 600.0)
        true_rem = R_start
        executed = []
        actual_480 = prior_SL
        actual_spent_attempt = 0.0
        stopped = False
        for j in pl:
            jname = j["name"]
            # Service reported remaining can lag (up to R_start) or be slightly lower (other jobs on instance)
            R_rep = min(R_start, max(0.0, true_rem + rng.choice([0.0, 0.0, rng.uniform(0.0, 50.0), -rng.uniform(0.0, 30.0)])))
            dec = BV.before(R, pl, jname, executed, prior_SL, R_start, R_rep)
            if not dec["submit"]:
                n_stopped_H_or_W += 1
                stopped = True
                break
            cap = dec["cap_s"]
            assert cap <= j["cap_s"], f"before() returned cap {cap} > registered {j['cap_s']}"
            # Under IBM cap-honour assumption: actual usage <= cap + tol_j (with P2 cut=True)
            jtol = p2_tol_s if jname == "P2" else tol_s
            u_true = rng.choice([
                rng.uniform(0.0, cap + jtol),
                cap + jtol,  # adversarial exact upper bound
                0.0,
            ])
            # Sometimes usage is unreported (None/NaN)
            reported = rng.random() > 0.15
            u_rep = u_true if reported else rng.choice([None, float("nan")])
            actual_480 += u_true
            actual_spent_attempt += u_true
            true_rem -= u_true
            executed.append((jname, cap, u_rep))
            aft = BV.after(R, jname, cap, u_rep, cut=True if jname == "P2" else None)
            if aft != "continue":
                n_stopped_U2 += 1
                stopped = True
                break
            if jname == "B":
                n_completed_B += 1
        if actual_480 > max_total_480_honoured:
            max_total_480_honoured = actual_480
        if actual_spent_attempt > max_total_allow_honoured:
            max_total_allow_honoured = actual_spent_attempt
        if actual_480 > limit_s + 1e-9:
            n_violations_480 += 1
        if actual_spent_attempt > R_start + 1e-9:
            n_violations_allow += 1

    mc_summary = {
        "n_trials": n_trials,
        "assumption": "IBM honours max_execution_time within registered tolerance (5 s; P2 1 s)",
        "max_total_480_window_s": max_total_480_honoured,
        "max_attempt_spend_s": max_total_allow_honoured,
        "n_violations_480": n_violations_480,
        "n_violations_allowance": n_violations_allow,
        "n_completed_B": n_completed_B,
        "n_stopped_before_job": n_stopped_H_or_W,
        "n_stopped_after_job": n_stopped_U2,
        "ok": n_violations_480 == 0 and n_violations_allow == 0,
    }

    report = {
        "pin_checks": pin_checks,
        "consistency": consistency,
        "per_job": per_job,
        "formula_checks": formula_checks,
        "all_paths_count": len(path_rows),
        "all_paths": path_rows,
        "worst_cap_path": worst_cap_row,
        "worst_reserve_path": worst_res_row,
        "worst_pess_per_pub_path": worst_pess_row,
        "full_path_table_compare": full_path_compare,
        "min_remaining_allowance_calc": min_rem_calc,
        "min_remaining_exact_match": min_rem_exact_match,
        "min_remaining_max_s": min_rem_max_s,
        "min_remaining_all_le_600": min_rem_all_le_600,
        "w10_budget_cross_check": {"hard_cap": bw_hc, "path_costs": bw_pc},
        "derived_limits": derived_limits,
        "edge_tests": edge_tests,
        "mc_sweep": mc_summary,
    }

    with open(OUT_JSON, "w") as fh:
        json.dump(report, fh, indent=2, sort_keys=True)

    print("H4 verification complete. Summary:")
    print("  All pins ok:", all(v["ok"] for v in pin_checks.values()))
    print("  All consistency ok:", all(consistency.values()))
    print("  Worst cap sum:", worst_cap_row["path_str"], worst_cap_row["cap_sum_s"], "s <= 480:", worst_cap_row["cap_within_480"])
    print("  Worst reserve sum:", worst_res_row["path_str"], worst_res_row["reserve_sum_s"], "+ safety 10 =", worst_res_row["reserve_plus_safety_s"], "s <= 480:", worst_res_row["reserve_plus_safety_within_480"])
    print("  Worst R5 pess_per_pub:", worst_pess_row["path_str"], round(worst_pess_row["r5_cost_s"]["pess_per_pub"], 4), "s <= 480:", worst_pess_row["all_r5_within_480"])
    print("  min_remaining exact match:", min_rem_exact_match, "max:", min_rem_max_s, "s <= 600")
    print("  invalid_usage ok:", all(v["ok"] for v in bad_usage_results.values()))
    print("  cap_honour ok:", all(v["ok"] for v in cap_honour_tests.values()))
    print("  capB_min ok:", all(v["ok"] for v in capB_tests.values()))
    print("  depletion ok:", all(v["ok"] for v in depletion_tests.values()))
    print("  MC sweep (50k) violations 480 / allow:", n_violations_480, "/", n_violations_allow, "max_480:", round(max_total_480_honoured, 6))
    print("  Adversarial submitted_cap findings:")
    for k, v in adv_submitted_cap.items():
        print("   ", k, "->", v)
    return 0


if __name__ == "__main__":
    sys.exit(main())
