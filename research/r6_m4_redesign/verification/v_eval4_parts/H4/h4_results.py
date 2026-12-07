"""h4_results.py -- assemble results.json of verifier part H4 (hard budget) from out/h4_budget.json (independent),
out/h4_duration.json (independent, report-only) and out/h4_compare.json (producer comparison), plus a rev-1 vs v4.1 job
list comparison.  Re-hashes the registration at the end.  No producer code is imported here.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
REG_REL = "w13_campaign_v4_1/campaign_v4_1.json"
REV1_REL = "w11_campaign_v4/campaign_v4.json"


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def main(argv):
    exp = argv[1]
    reg_p, rev1_p = os.path.join(ROOT, REG_REL), os.path.join(ROOT, REV1_REL)
    if sha(reg_p) != exp:
        raise SystemExit("registration sha256 mismatch")
    reg, rev1 = json.load(open(reg_p)), json.load(open(rev1_p))
    b = json.load(open(os.path.join(HERE, "out", "h4_budget.json")))
    d = json.load(open(os.path.join(HERE, "out", "h4_duration.json")))
    c = json.load(open(os.path.join(HERE, "out", "h4_compare.json")))
    for x in (b, d, c):
        if x["registration_sha256"] != exp:
            raise SystemExit("an input was computed on another registration")
    # rev 1 vs v4.1: same jobs (names, caps, PUB ids / roles / shots, order), same budget models / durations
    jobs_same = [dict(name=j["name"], cap=j["max_execution_time_s"], pubs=j["pubs"], after=j.get("after"))
                 for j in reg["jobs"]] == [dict(name=j["name"], cap=j["max_execution_time_s"], pubs=j["pubs"],
                                                after=j.get("after")) for j in rev1["jobs"]]
    budget_same = all(reg["budget"][k] == rev1["budget"][k] for k in ("limit_s", "models", "durations_us", "c_star_ms"))
    rev1_sha = sha(rev1_p)

    # ---------------- verdict
    core = {
        "every_path_cap_sum_le_480": b["checks"]["B_every_path_cap_sum_le_480"],
        "every_job_R5_cost_le_cap_4_variants": b["checks"]["C_every_job_cost_le_cap_all_4_variants"],
        "every_path_R5_cost_le_480_4_variants": b["checks"]["C_every_path_cost_le_480_all_4_variants"],
        "caps_follow_registered_rule": b["checks"]["D_caps_equal_caps_rule"],
        "rolling_cap_worst_total_le_480": b["checks"]["F_rolling_worst_total_le_480"],
        "cut_job_is_no_conclusion_registered": all(b["checks"][k] for k in b["checks"] if k.startswith("H_")),
        "cut_job_behaviour_pinned_referee_and_prejob": all(c["checks"][k] for k in c["checks"]
                                                           if k.startswith(("C4_", "C5_"))),
        "paths_complete": b["checks"]["A_paths_graph_equals_registered"] and b["checks"]["A_second_attempt_not_registered"],
        "producer_numbers_reproduced": all(c["checks"][k] for k in c["checks"] if k.startswith(("C1_", "C2_"))),
        "prejob_outside_480_by_registration": b["checks"]["G_prejob_outside_480"],
    }
    verdict = "MET" if all(core.values()) else "NOT MET"
    bj, be = b["jobs"], b["break_even"]
    deciding = dict(
        allowed_paths=b["allowed_paths"], cap_sums_s=b["cap_sums_s"], worst_cap_sum_s=b["worst_cap_sum_s"],
        limit_s=480, margin_s=b["worst_cap_sum_margin_s"], caps_s={n: bj[n]["cap_s"] for n in bj},
        path_costs_s=b["path_costs_s"], job_costs_s=b["job_costs_s"], job_cost_over_cap=b["job_cost_over_cap"],
        rolling=b["rolling_cap"], c_star=b["caps_rule"],
        break_even_binding_ms=be["binding_ms"], break_even_binding_job=be["binding_job"],
        break_even_per_job_ms=be["per_job_ms"], break_even_path_limit_ms=be["per_path_limit_ms"],
        r5_model_per_shot_ms=be["r5_model_per_shot_ms"], multiplier_to_cap=be["multiplier_on_r5_per_shot_cost_to_reach_cap"],
        prejob=dict(cap_s=b["prejob"]["cap_s"], cost_s=b["prejob"]["cost_s"], cost_over_cap=b["prejob"]["cost_over_cap"],
                    break_even_ms=b["prejob"]["break_even_ms"],
                    break_even_all_inclusive_ms=b["prejob"]["break_even_all_inclusive_ms"],
                    r5_recorded_range_vs_cap=b["prejob"]["r5_recorded_range_vs_cap"],
                    pess_per_pub_break_even_in_r5_recorded_range=b["prejob"]["pess_per_pub_break_even_in_r5_recorded_range"]),
        allowance=b["allowance"], cap_sum_if_prejob_counted_in_480_s=b["cap_sum_if_prejob_were_counted_in_480_s"])
    issues = []
    issues.append("PRE-JOB outside the 480 s budget (H-D6 item 3, registered 'counted against the 600 s allowance'): "
                  f"if it were counted, the worst cap sum would be {b['cap_sum_if_prejob_were_counted_in_480_s']} s > 480 s. "
                  f"Allowance: needs {b['allowance']['need_before_prejob_s']} s before the pre-job "
                  f"({b['allowance']['total_with_probes_s']} s with the listed probe items) <= 600 s; worst honoured "
                  f"PRE + A + B = {b['allowance']['worst_honoured_chain_PRE_A_B_s']} s "
                  f"({b['allowance']['worst_chain_with_B_overrun_tolerance_s']} s with B's 5 s tolerance).")
    pbe = b["prejob"]["break_even_ms"]["5s_per_pub"]
    issues.append(f"PRE-JOB break-even under the pessimistic 5 s/PUB overhead is {pbe} ms/shot, inside the R5 recorded "
                  "range 1.03-1.28 ms -- the criterion H-D6 used to reject F-C (break-even 1.24 ms).  At 1.28 ms/shot + "
                  f"5 s/PUB the pre-job costs {b['prejob']['r5_recorded_range_vs_cap']['PRE@1.28ms:5s_per_pub']['usage_s']} s "
                  "> 30 s cap -> cut -> DO_NOT_START (safe: no campaign, no overspend; an availability risk only).")
    issues.append(f"Effective campaign break-even (5 s/PUB) is {be['binding_ms']['5s_per_pub']} ms/shot (Job {be['binding_job']['5s_per_pub']}, "
                  f"after the floor of the caps rule), {be['effective_minus_registered_c_star_ms']} ms below the registered "
                  f"c_star_ms {be['registered_c_star_ms']} (the pre-floor value); wording only.")
    if not c["checks"]["C3_hw_tool_runs_on_frozen_v41"]:
        e = c["details"]["C3_on_frozen_registration"]["error"]
        issues.append("Hardened package budget tool package/tools/budget/budget_hw.py (fix-1 file pinned in "
                      f"hardware_package.fix_files_sha256) refuses the FROZEN v4.1 registration: {e}.  f3_freeze added "
                      "amendment keys decision/fragment/items after p8 had tested the hook (protocol RESULTS: "
                      "'amendment_config() -> None').  Fails closed (no overspend).  The registered operator chain R "
                      "(guide/ref s4d_submit + s4g_referee + pinned budget.py) does not call it and implements the "
                      "registered sentence (pinned budget.next_job_cap = sentence on a grid; s4d refuses a cap above the "
                      "registered one).  On a schema-reduced DIAGNOSTIC copy the tool's budget logic is correct (never "
                      "above the sentence cap, worst U_A + cap_B 474 s, fix-1 cases stop).  package/tools/referee/"
                      "referee_hw.py also calls amendment_config (not run here).  Fix before hardware if chain T or "
                      "budget_hw is to be used.")
    issues.append("The pre-job PUB role 'prejob' has no registered duration; the registered pre-job costs use KF0 = "
                  "H-direct, CAL* = CAL durations.  Own ASAP: KF0 " +
                  f"{d['prejob_and_cal']['KF0']['duration_us']['base']} us base (KF {d['role_aggregates']['kf']['base_max']} us), "
                  f"CALZ/CALT/CALZXT {d['prejob_and_cal']['CALZ']['duration_us']['base']}-"
                  f"{d['prejob_and_cal']['CALT']['duration_us']['base']} us; all-H-direct pess bound "
                  f"{b['prejob']['cost_s']['pess']['per_pub_total_all_hdirect_duration']} s <= 30 s.")
    issues.append("Allowance dead zone: 'remaining >= 509 s before the pre-job' ignores the pre-job's 5 s overrun "
                  "margin; with remaining in [509, 514) s a pre-job using up to 35 s leaves < 479 s and the before-A "
                  "rule stops the campaign (safe side).")
    issues.append("Wording: calibration_prejob.timing says 'after the probes' and budget.allowance_600s lists probe "
                  "items P1/P1b/P2 (43.7 s), while probes.registered = false (conservative in the allowance only).")
    issues.append(f"Own ASAP target duration max {d['role_aggregates']['target']['base_max']} us exceeds the registered "
                  "42.7 us by 0.016 us (about 1.3 ms on Job B); negligible.")
    issues.append("Hard caps assume the platform honours max_execution_time (registered assumption); the 'cap not "
                  "honoured' rule only stops the NEXT job.")
    res = dict(part="H4", criterion="M4H H4 hard budget (campaign v4.1)", verdict=verdict, core_checks=core,
               registration=REG_REL, registration_sha256_start=b["registration_sha256"],
               registration_sha256_end=sha(reg_p), rev1=dict(file=REV1_REL, sha256=rev1_sha, jobs_identical=jobs_same,
                                                             budget_block_core_identical=budget_same),
               deciding_numbers=deciding, issues=issues,
               independent_checks=b["checks"], comparison_checks=c["checks"],
               duration_crosscheck=dict(role_aggregates=d["role_aggregates"], prejob_and_cal=d["prejob_and_cal"]),
               comparison_details=dict(C1=c["details"]["C1"], C3_frozen=c["details"]["C3_on_frozen_registration"],
                                       C3_diag=c["details"]["C3_diag_copy"], C3=c["details"]["C3"],
                                       C4=c["details"]["C4"]),
               inputs_sha256={k: sha(os.path.join(HERE, "out", k)) for k in ("h4_budget.json", "h4_duration.json",
                                                                            "h4_compare.json")},
               scripts_sha256={k: sha(os.path.join(HERE, k)) for k in ("h4_budget.py", "h4_duration.py", "h4_compare.py",
                                                                      "h4_results.py")},
               simulation_only=True, nothing_submitted=True, no_sealed_file_read=True)
    json.dump(res, open(os.path.join(HERE, "results.json"), "w"), indent=1, sort_keys=True, ensure_ascii=False)
    print("verdict", verdict, core)
    print("rev1 jobs identical", jobs_same, "budget core identical", budget_same)
    print("start/end sha", res["registration_sha256_start"], res["registration_sha256_end"])
    for i in issues:
        print("-", i)


if __name__ == "__main__":
    main(sys.argv)
