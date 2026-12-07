"""h4_compare.py -- COMPARISON of the independent H4 numbers (out/h4_budget.json) with the producer's outputs and tools.

Producer code is imported here ONLY for comparison / behaviour tests, from its original location, after a sha256 check
against the v4.1 registration pins (or the registered fix-file sha256), with bytecode writing disabled (no file is
written outside this directory).  Nothing is submitted; no sealed file is read; synthetic inputs only.

  C1  producer budget output w13_campaign_v4_1/protocol/out/p6_budget.json vs mine
  C2  pinned w10_tools/budget/budget.py (allowed_paths, hard_cap_table, expected_costs, path_costs, break_even,
      next_job_cap) run on the v4.1 registration vs mine
  C3  hardened package tool package/tools/budget/budget_hw.py next_job_cap over a dense grid of measured U_A (+ the
      fix-1 cases: submitted cap above / below the registered cap) vs my reading of the registered rolling-cap sentence
  C4  pinned prejob_v41.evaluate on synthetic pre-job exports: clean / truncated PUB / usage at and above cap + 5 s /
      remaining allowance below 479 s / usage not reported
  C5  pinned referee gate_decision / job_b_validity on a synthetic decode of a CUT (incomplete) job -> STOP / INVALID
Output: out/h4_compare.json
"""
from __future__ import annotations

import base64
import hashlib
import importlib.util
import json
import math
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
REG_REL = "w13_campaign_v4_1/campaign_v4_1.json"


def sha_file(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def load_pinned(rel, expected_sha, name):
    p = os.path.join(ROOT, rel)
    got = sha_file(p)
    if got != expected_sha:
        raise SystemExit(f"{rel}: sha256 {got} != pin {expected_sha}")
    spec = importlib.util.spec_from_file_location(name, p)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def close(a, b, tol=1e-6):
    return abs(float(a) - float(b)) <= tol


def main(argv):
    exp_sha = argv[1]
    reg_path = os.path.join(ROOT, REG_REL)
    raw = open(reg_path, "rb").read()
    if hashlib.sha256(raw).hexdigest() != exp_sha:
        raise SystemExit("registration sha256 mismatch")
    reg = json.loads(raw)
    mine = json.load(open(os.path.join(HERE, "out", "h4_budget.json")))
    if mine["registration_sha256"] != exp_sha:
        raise SystemExit("h4_budget.json was computed on another registration")
    res = dict(registration_sha256=exp_sha, checks={}, details={})
    ck, dt = res["checks"], res["details"]

    # ------------------------------------------------------------------ C1 producer output p6_budget.json
    p6_rel = "w13_campaign_v4_1/protocol/out/p6_budget.json"
    p6_sha = sha_file(os.path.join(ROOT, p6_rel))
    ck["C1_p6_sha_equals_design_screen_pin"] = p6_sha == reg["design_screens"][p6_rel]
    p6 = json.load(open(os.path.join(ROOT, p6_rel)))
    d1 = {}
    for n in ("A", "B"):
        for k in ("base_per_job", "base_per_pub", "pess_per_job", "pess_per_pub"):
            d1[f"{n}:{k}"] = (mine["job_costs_s"][n][k], p6["jobs"][n]["cost_s"][k])
        d1[f"{n}:cap"] = (mine["jobs"][n]["cap_s"], p6["jobs"][n]["cap_s"])
        d1[f"{n}:shots"] = (mine["jobs"][n]["shots"], p6["jobs"][n]["shots"])
        d1[f"{n}:n_pubs"] = (mine["jobs"][n]["n_pubs"], p6["jobs"][n]["n_pubs"])
    for k in ("A", "A->B"):
        d1[f"path {k}:cap_sum"] = (mine["cap_sums_s"][k], p6["paths"][k]["cap_sum_s"])
        for kk in ("base_per_job", "base_per_pub", "pess_per_job", "pess_per_pub"):
            d1[f"path {k}:{kk}"] = (mine["path_costs_s"][k][kk], p6["paths"][k][f"{kk}_s"])
    d1["c_star_ms"] = (mine["caps_rule"]["c_star_ms"], p6["c_star_ms"])
    for v in ("base", "pess"):
        for k in ("per_pub_total", "per_job_total"):
            d1[f"prejob {v}:{k}"] = (mine["prejob"]["cost_s"][v][k], p6["prejob"]["cost_s"][v][k])
    d1["prejob cap"] = (mine["prejob"]["cap_s"], p6["prejob"]["cap_s"])
    d1["allowance before pre-job"] = (mine["allowance"]["need_before_prejob_s"], p6["allowance"]["total_without_probes_s"])
    d1["allowance with probes"] = (mine["allowance"]["total_with_probes_s"], p6["allowance"]["total_worst_s"])
    dt["C1"] = {k: dict(mine=a, producer=b, abs_diff=abs(float(a) - float(b))) for k, (a, b) in d1.items()}
    # producer rounded job/path costs to 3 decimals
    ck["C1_all_numbers_agree_to_1ms"] = all(v["abs_diff"] <= 1e-3 for v in dt["C1"].values())
    ck["C1_hard_budget_ok_both"] = bool(p6["hard_budget_ok"]) and mine["checks"]["B_every_path_cap_sum_le_480"]

    # ------------------------------------------------------------------ C2 pinned budget.py
    B = load_pinned("w10_tools/budget/budget.py", reg["pins"]["w10_tools/budget/budget.py"], "h4cmp_budget_pinned")
    ap = [list(p) for p in B.allowed_paths(reg)]
    hc = B.hard_cap_table(reg)
    ec = B.expected_costs(reg)
    pc = B.path_costs(reg)
    be = B.break_even(reg)
    d2 = {}
    d2["allowed_paths"] = dict(mine=mine["allowed_paths"], pinned=["->".join(p) for p in ap])
    d2["worst_sum_caps"] = dict(mine=mine["worst_cap_sum_s"], pinned=hc["worst_sum_caps_s"], pinned_ok=hc["ok"])
    cost_diff = max(abs(ec[n]["cost_s"][k] - mine["job_costs_s"][n][k]) for n in ec for k in ec[n]["cost_s"])
    d2["max_abs_job_cost_diff_s"] = cost_diff
    d2["pinned_cap_covers_all_variants"] = {n: ec[n]["cap_covers_all_variants"] for n in ec}
    pdiff = max(abs(r["cost_s"][k] - mine["path_costs_s"]["->".join(r["path"])][k]) for r in pc["rows"] for k in r["cost_s"])
    d2["max_abs_path_cost_diff_s"] = pdiff
    bediff = {}
    for n, r in be["jobs"].items():
        for v, o in (("base", 2), ("pess", 5)):
            for m in ("per_job", "per_pub"):
                bediff[f"{n}:{o}s_{m}"] = abs(r[f"c_star_ms_{v}_overhead_{m}"] - mine["break_even"]["per_job_ms"][n][f"{o}s_{m}"])
    for r in be["paths"]:
        k = "->".join(r["path"])
        for v, o in (("base", 2), ("pess", 5)):
            for m in ("per_job", "per_pub"):
                bediff[f"path {k}:{o}s_{m}"] = abs(r[f"c_star_ms_{v}_overhead_{m}"]
                                                   - mine["break_even"]["per_path_limit_ms"][k][f"{o}s_{m}"])
    d2["max_abs_break_even_diff_ms"] = max(bediff.values())
    nj = {}
    for ua in (0.0, 14.518, 30.244, 60.244, 100.0, 133.0, 138.0, 139.0, 145.0, 200.0):
        r = B.next_job_cap(reg, "B", ua, 5.0)
        mine_cap = max(0, min(336, math.floor(480 - ua - 5)))
        nj[str(ua)] = dict(pinned_cap=r["cap_s"], pinned_stop=r["stop"], my_cap_sentence=mine_cap)
    d2["frozen_next_job_cap_B"] = nj
    dt["C2"] = d2
    ck["C2_paths_equal"] = d2["allowed_paths"]["mine"] == d2["allowed_paths"]["pinned"]
    ck["C2_worst_cap_sum_equal_and_ok"] = close(mine["worst_cap_sum_s"], hc["worst_sum_caps_s"]) and hc["ok"]
    ck["C2_job_costs_equal_1e-9"] = cost_diff <= 1e-9
    ck["C2_path_costs_equal_1e-9"] = pdiff <= 1e-9
    ck["C2_break_even_equal_1e-6ms"] = max(bediff.values()) <= 1e-6   # mine is rounded to 1e-6 ms
    ck["C2_frozen_rolling_cap_equals_sentence"] = all(v["pinned_cap"] == v["my_cap_sentence"] for v in nj.values())

    # ------------------------------------------------------------------ C3 hardened budget_hw.py (fix 1)
    hw_rel = "w13_campaign_v4_1/package/tools/budget/budget_hw.py"
    hw_pin = reg["hardware_package"]["fix_files_sha256"]["1"][hw_rel]
    HW = load_pinned(hw_rel, hw_pin, "h4cmp_budget_hw")
    pc_obj = HW.P.load_campaign(reg_path, exp_sha)
    # (a) the frozen registration as it is
    try:
        HW.next_job_cap(pc_obj, "B", {"A": 60.0})
        dt["C3_on_frozen_registration"] = dict(runs=True)
    except Exception as e:                                  # record, do not hide
        dt["C3_on_frozen_registration"] = dict(runs=False, error=f"{type(e).__name__}: {e}",
                                               amendment_keys=sorted(reg["amendment"]),
                                               package_amendment_schema_keys=sorted(HW.AM._TOP))
    ck["C3_hw_tool_runs_on_frozen_v41"] = dt["C3_on_frozen_registration"]["runs"]
    # (b) DIAGNOSTIC: the same registration with the amendment block reduced to the package schema keys (a copy in
    #     this directory, clearly named; NOT a registration).  Tests the budget logic of the hardened tool on the v4.1
    #     jobs and caps.
    diag_dir = os.path.join(HERE, "out", "diag")
    os.makedirs(diag_dir, exist_ok=True)
    red = json.loads(raw)
    red["amendment"] = {k: v for k, v in red["amendment"].items() if k in HW.AM._TOP}
    red_path = os.path.join(diag_dir, "DIAGNOSTIC_NOT_A_REGISTRATION_v4_1_amendment_schema_reduced.json")
    with open(red_path, "w") as fh:
        json.dump(red, fh, indent=1)
    red_sha = sha_file(red_path)
    dt["C3_diag_copy"] = dict(path=os.path.relpath(red_path, HERE), sha256=red_sha,
                              removed_amendment_keys=sorted(set(reg["amendment"]) - set(HW.AM._TOP)),
                              amendment_config=HW.AM.amendment_config(red))
    pc_obj = HW.P.load_campaign(red_path, red_sha)
    grid = [k / 4 for k in range(0, 4 * 160 + 1)]          # U_A = 0 .. 160 s in 0.25 s steps
    viol, mism, worst_tot, stop_set = [], [], 0.0, []
    for ua in grid:
        r = HW.next_job_cap(pc_obj, "B", {"A": ua})
        should_stop_sentence = ua > 133 + 5
        sentence_cap = max(0, min(336, math.floor(480 - ua - 5)))
        if r["stop"] != should_stop_sentence:
            # the hardened tool may STOP more often (forecast / certain-usage rules); never less
            mism.append(dict(U_A=ua, hw_stop=r["stop"], sentence_stop=should_stop_sentence, reasons=r["reasons"]))
        if not r["stop"]:
            if r["cap_s"] > sentence_cap:
                viol.append(dict(U_A=ua, hw_cap=r["cap_s"], sentence_cap=sentence_cap))
            worst_tot = max(worst_tot, ua + r["cap_s"])
        else:
            stop_set.append(ua)
    fewer_stops = [m for m in mism if (not m["hw_stop"]) and m["sentence_stop"]]
    extra_stops = [m for m in mism if m["hw_stop"] and not m["sentence_stop"]]
    # fix-1 cases
    f1 = {}
    r = HW.next_job_cap(pc_obj, "B", {"A": 60.0}, submitted_caps={"A": 200})
    f1["submitted_cap_above_registered"] = dict(stop=r["stop"], reasons=r["reasons"])
    r = HW.next_job_cap(pc_obj, "B", {"A": 106.0}, submitted_caps={"A": 100})
    f1["submitted_100_used_106"] = dict(stop=r["stop"], reasons=r["reasons"])          # 106 > 100 + 5 -> STOP
    r = HW.next_job_cap(pc_obj, "B", {"A": 104.0}, submitted_caps={"A": 100})
    f1["submitted_100_used_104"] = dict(stop=r["stop"], reasons=r["reasons"], cap_s=r["cap_s"])
    r = HW.next_job_cap(pc_obj, "A", {})
    f1["before_A"] = dict(stop=r["stop"], cap_s=r["cap_s"], worst_total_if_submitted_s=r["worst_total_if_submitted_s"])
    uw = {str(x): HW.usage_window_check(pc_obj, x)["ok"] for x in (478.9, 479.0, 509.0)}
    dt["C3"] = dict(grid=f"U_A 0..160 s step 0.25 ({len(grid)} points)", cap_above_sentence=viol[:5],
                    n_cap_above_sentence=len(viol), n_fewer_stops_than_sentence=len(fewer_stops),
                    n_extra_stops=len(extra_stops), extra_stops_sample=extra_stops[:3],
                    stop_range=[min(stop_set), max(stop_set)] if stop_set else None,
                    worst_U_A_plus_cap_B_s=worst_tot, fix1=f1, usage_window_check_before_A=uw)
    ck["C3_hw_cap_never_above_sentence"] = not viol
    ck["C3_hw_never_fewer_stops"] = not fewer_stops
    ck["C3_hw_worst_total_le_480"] = worst_tot <= 480
    ck["C3_fix1_cap_above_registered_stops"] = (f1["submitted_cap_above_registered"]["stop"]
                                                and any("SUBMITTED_CAP_ABOVE_REGISTERED" in x for x in f1["submitted_cap_above_registered"]["reasons"]))
    ck["C3_fix1_threshold_uses_submitted_cap"] = f1["submitted_100_used_106"]["stop"] and not f1["submitted_100_used_104"]["stop"]
    ck["C3_before_A_cap_133"] = f1["before_A"]["cap_s"] == 133 and not f1["before_A"]["stop"]
    ck["C3_usage_window_479"] = uw == {"478.9": False, "479.0": True, "509.0": True}

    # ------------------------------------------------------------------ C4 pre-job evaluate (synthetic exports)
    pre_blk = reg["calibration_prejob"]
    PJ = load_pinned(pre_blk["module_file"], pre_blk["module_sha256"], "h4cmp_prejob")
    exporter_pin = reg["pins"]["w10_tools/operator/export_shots.py"]

    def rec(pid, cell, n):
        b = bytes([cell]) * n
        return dict(id=pid, n=n, cells_b64=base64.b64encode(b).decode(), cells_sha256=hashlib.sha256(b).hexdigest(),
                    metadata_id_checked=True)

    def export(short=None):
        pubs = []
        for p in pre_blk["pubs"]:
            n = int(p["shots"]) if p["id"] != short else int(p["shots"]) // 2
            pubs.append(rec(p["id"], int(p["expected_cell"]), n))
        return dict(job=pre_blk["job_name"], exporter_sha256=exporter_pin, pubs=pubs)

    cases = {
        "clean_usage_24.45_remaining_560": (export(), 24.45, 560.0),
        "clean_usage_35.0_remaining_560": (export(), 35.0, 560.0),
        "clean_usage_35.01_remaining_560": (export(), 35.01, 560.0),
        "clean_usage_20_remaining_478.9": (export(), 20.0, 478.9),
        "clean_usage_not_reported": (export(), None, 560.0),
        "cut_KF0_half_shots": (export(short="KF0"), 30.0, 560.0),
    }
    c4 = {}
    for k, (ex, u, rem) in cases.items():
        r = PJ.evaluate(ex, reg, usage_s=u, remaining_after_s=rem)
        c4[k] = dict(verdict=r["verdict"], reasons=r["reasons"])
    dt["C4"] = c4
    ck["C4_clean_starts"] = c4["clean_usage_24.45_remaining_560"]["verdict"] == "START" and c4["clean_usage_35.0_remaining_560"]["verdict"] == "START"
    ck["C4_over_cap_plus_5_dns"] = c4["clean_usage_35.01_remaining_560"]["reasons"] == ["P5_CAP_NOT_HONOURED"]
    ck["C4_remaining_below_479_dns"] = c4["clean_usage_20_remaining_478.9"]["reasons"] == ["P5_USAGE_WINDOW"]
    ck["C4_usage_not_reported_dns"] = c4["clean_usage_not_reported"]["reasons"] == ["P5_USAGE_NOT_REPORTED"]
    ck["C4_cut_pub_dns"] = (c4["cut_KF0_half_shots"]["verdict"] == "DO_NOT_START"
                            and "P0_SHOTS_MISMATCH" in c4["cut_KF0_half_shots"]["reasons"])

    # ------------------------------------------------------------------ C5 cut campaign job -> STOP / INVALID
    R = load_pinned("w10_tools/referee/referee.py", reg["pins"]["w10_tools/referee/referee.py"], "h4cmp_referee")
    flags = dict(complete=False, missing_ids=[], short_ids=["(role:target)"], unknown_ids=[], duplicate_ids=[],
                 pub_order_as_registered=True, canary_present=True, canary_ok=True, kf_present=True, kf_alarm=False,
                 kf_reasons=[], order_guard_flagged_roles=[], n_order_guard_flags=0)
    kat_ids = [p["id"] for p in reg["jobs"][0]["pubs"] if p["role"] == "kat"]
    kat_rows = {i: dict(verdict="PASS") for i in kat_ids}
    gA = R.gate_decision(dict(job="A", job_flags=flags), kat_rows, reg)
    vB = R.job_b_validity(dict(job="B", job_flags=flags), kat_rows, reg)
    flags_ok = dict(flags, complete=True, short_ids=[])
    gA_ok = R.gate_decision(dict(job="A", job_flags=flags_ok), kat_rows, reg)
    vB_ok = R.job_b_validity(dict(job="B", job_flags=flags_ok), kat_rows, reg)
    dt["C5"] = dict(gate_cut=gA, validity_cut=vB, gate_complete_control=gA_ok, validity_complete_control=vB_ok)
    ck["C5_cut_A_stops"] = gA["action"] == "STOP" and "INCOMPLETE_OR_MALFORMED_JOB" in gA["reasons"]
    ck["C5_cut_B_invalid"] = vB["validity"] == "INVALID" and "INCOMPLETE_OR_MALFORMED_JOB" in vB["reasons"]
    ck["C5_control_complete_runs"] = gA_ok["action"] == "RUN_B" and vB_ok["validity"] == "VALID"

    res["all_checks_true"] = all(ck.values())
    res["failed_checks"] = sorted(k for k, v in ck.items() if not v)
    res["registration_sha256_end"] = sha_file(reg_path)
    json.dump(res, open(os.path.join(HERE, "out", "h4_compare.json"), "w"), indent=1, sort_keys=True, default=str)
    print(json.dumps(ck, indent=1))
    print("C3", json.dumps({k: v for k, v in dt["C3"].items() if k != "fix1"}, default=str))
    print("C3 fix1", dt["C3"]["fix1"])
    print("C4", dt["C4"])
    print("C5", gA, vB)
    print("failed:", res["failed_checks"], "end sha", res["registration_sha256_end"])


if __name__ == "__main__":
    main(sys.argv)
