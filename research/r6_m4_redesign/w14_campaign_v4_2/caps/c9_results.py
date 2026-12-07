"""c9_results.py -- PART caps: collect the decision numbers, checks and file hashes into results.json.
Also checks that no target / KAT / KF PUB ID of the registration appears in any file of this directory (this PART
needs no ID at all).  Run: python -I -B c9_results.py -> results.json
"""
import datetime
import json
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import caps_common as C  # noqa: E402


def main():
    reg, sha = C.load_registration()
    c1 = json.load(open(os.path.join(C.OUT, "c1_caps.json")))
    c2 = json.load(open(os.path.join(C.OUT, "c2_sweep.json")))
    fr = json.load(open(os.path.join(C.OUT, "campaign_v4_2_budget_fragment_DRAFT.json")))
    ids = sorted({p["id"] for j in reg["jobs"] for p in j["pubs"] if p["role"] in ("target", "kat", "kf")})
    hits = []
    for root, _, fs in os.walk(C.HERE):
        for f in fs:
            if f == "results.json" or not f.endswith((".json", ".py", ".md", ".log", ".txt")):
                continue
            t = open(os.path.join(root, f), errors="replace").read()
            hits += [(os.path.relpath(os.path.join(root, f), C.HERE), i) for i in ids if i in t]
    S = c1["configs"][f"S_P1cap{C.P1_CAP_S}_P1+P1b+P2"]
    P = c1["configs"][f"P_P1cap{C.P1_CAP_S}_P1+P1b+P2"]
    nc = c2["negative_controls"]
    checks = {
        "registration_sha256_ok": sha == C.REG_SHA,
        "S_cap_sum_le_480_every_path": S["cap_sum_ok"], "S_reserve_sum_le_470": S["reserve_sum_ok"],
        "P_cap_sum_le_480_every_path": P["cap_sum_ok"], "P_reserve_sum_le_470": P["reserve_sum_ok"],
        "pinned_hard_cap_table_ok_S": S["hard_cap_pinned"]["ok"], "pinned_hard_cap_table_ok_P": P["hard_cap_pinned"]["ok"],
        "exact_vs_pinned_cost_agree_1e-9": all(abs(j["r5_pess_per_pub_pinned_minus_exact"]) < 1e-9
                                               for cfg in c1["configs"].values() for j in cfg["jobs"].values()),
        "pess_per_pub_cost_within_cap_all_jobs_except_P2": all(j["pess_per_pub_within_cap"] for cfg in
                                                              (S, P) for j in cfg["jobs"].values()),
        "S_meets_1_5ms": S["selection"]["meets_threshold"] and S["selection"]["meets_threshold_with_worst_rolled_B"],
        "P_meets_1_5ms": P["selection"]["meets_threshold"] and P["selection"]["meets_threshold_with_worst_rolled_B"],
        "sweep_H_ok_all": all(v["H_ok"] for var in c2["variants"].values() for k, v in var.items()
                              if k != "repeat_in_window"),
        "sweep_W_ok_all": all(v["W_ok"] for var in c2["variants"].values() for k, v in var.items()
                              if k != "repeat_in_window"),
        "sweep_no_dead_zone_all": all(v["D_no_dead_zone"]["ok"] for var in c2["variants"].values()
                                      for k, v in var.items() if k != "repeat_in_window"),
        "sweep_allowance_rule_binds_all": all(v["R_binds"] for var in c2["variants"].values()
                                              for k, v in var.items() if k != "repeat_in_window"),
        "N1_detected": nc["N1_missing_usage_counted_as_literal_cap"]["detected"],
        "N2_detected": nc["N2_no_rolling_cap_for_B"]["detected"],
        "N3_pinned_raises_on_nan_inf_none": all(nc["N3_invalid_usage_values"][k]["pinned_next_job_cap"].startswith("raised")
                                                for k in ("nan", "inf", "None")),
        "N3_v42_rejects_all_invalid": all(not v["v42_valid_number"] for v in nc["N3_invalid_usage_values"].values()),
        "N4_detected": nc["N4_v41_style_need_without_per_job_tolerance"]["detected"],
        "N5_detected": nc["N5_draft1_reserve_full_B_before_earlier_jobs"]["detected"],
        "N6_detected": nc["N6_P2_missing_usage_not_stopping"]["detected"],
        "no_pub_id_in_this_directory": not hits,
        "fragment_rule_sha_matches_sweep": fr["verification"]["reference_implementation_sha256"] ==
        c2["rule_module_sha256"],
    }
    files = {}
    for root, _, fs in os.walk(C.HERE):
        for f in sorted(fs):
            p = os.path.join(root, f)
            rel = os.path.relpath(p, C.HERE)
            if rel == "results.json":
                continue
            files[rel] = C.sha(p)
    out = dict(
        part="caps", milestone="M4H", milestone_decision="H-D7 item (2)", date=datetime.datetime.now().astimezone().isoformat(
            timespec="seconds"),
        scope="simulation and arithmetic only; nothing submitted to IBM; no credentials; no sealed file read",
        registration=dict(file=C.REG, sha256=sha),
        chosen_variant=c1["decision"]["choice"],
        decision=c1["decision"],
        variants={k: dict(caps=v["caps"], reserves=v["reserves"], c_star_rule_ms=v["selection"]["c_star_rule_ms"],
                          binding_c_star_ms=v["selection"]["binding_c_star_ms"], binding_job=v["selection"]["binding_job"],
                          per_job_binding_ms=v["selection"]["per_job_binding_ms"],
                          capB_min_s=v["selection"]["capB_min_s"],
                          with_minimum_B_cap_ms=v["selection"]["B_worst_rolled_c_star_ms"],
                          probe_binding_ms=v["selection"]["probe_binding_ms"],
                          worst_cap_sum_480_s=v["worst_cap_sum_480_s"], worst_reserve_sum_480_s=v["worst_reserve_sum_480_s"],
                          need_before_first_s=v["allowance_600"]["need_before_first_s"],
                          worst_attempt_total_s=v["allowance_600"]["worst_actual_continuing_all_jobs_s"],
                          r5_cost_s={n: j["r5_cost_s"] for n, j in v["jobs"].items()},
                          label=v["label"])
                  for k, v in c1["configs"].items()},
        sweep={var: {k: (dict(capB_min_s=v["capB_min_s"], need_before_first_s=v["need_before_first_s"],
                              n=v["sweep_R_600"]["n"], H_violations=v["sweep_R_600"]["H_violations"] +
                              v["sweep_R_need"]["H_violations"], W_violations=v["sweep_R_600"]["W_violations"] +
                              v["sweep_R_need"]["W_violations"], worst_L=v["sweep_R_600"]["worst_L"],
                              worst_all=v["sweep_R_600"]["worst_all"], no_dead_zone=v["D_no_dead_zone"],
                              allowance_rule_binds=v["R_binds"]) if k != "repeat_in_window" else v)
                     for k, v in d.items()} for var, d in c2["variants"].items()},
        negative_controls={k: {kk: vv for kk, vv in v.items() if kk not in ("example",)} if isinstance(v, dict) else v
                           for k, v in nc.items()},
        fragment="out/campaign_v4_2_budget_fragment_DRAFT.json",
        checks=checks, all_checks_true=all(checks.values()), pub_id_hits=hits,
        classifier_events=[dict(time="about 20:38 +0900 (before c0)",
                                what="one assistant turn of this PART was stopped by the Claude Code safety classifier "
                                     "while I was reading the package's probe / pre-job usage code (read-only greps "
                                     "that had already returned).  Not retried and not worked around; the work "
                                     "continued with the data already read, and probe definitions were later checked "
                                     "by exact string match in c1 (caps_common.check_probe_source).")],
        limitations=[
            "R5 cost model is an assumption (SPEC section 6); IBM billing, sub-job splitting and cap honouring are "
            "not verified here (PART 5).",
            "The 1.5 ms per-shot test compares with the R5 record 1.03-1.28 ms, whose source is unknown.",
            "The hard bound on actual usage assumes max_execution_time is honoured within 5 s; P2 tests this only "
            "for a 3 s cap.",
            "budget_rules_v42.py is a draft reference, not the operator chain; chain R alignment is PART 1.",
            "All producers and checkers are the same model (Claude); the checks here are code-level, not independent "
            "judgement."],
        files_sha256=files)
    C.dumpj(out, os.path.join(C.HERE, "results.json"))
    print(json.dumps(dict(chosen=out["chosen_variant"], all_checks_true=out["all_checks_true"],
                          false=[k for k, v in checks.items() if not v]), indent=1))


if __name__ == "__main__":
    main()
