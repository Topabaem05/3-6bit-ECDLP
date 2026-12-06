"""s8_results.py -- results.json of R6/W7 (campaign v3) from out/*.json and campaign_v3.json.
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s8_results.py
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import w7lib as L  # noqa: E402


def J(n):
    return json.load(open(os.path.join(L.OUT, n)))


s0, s1, s2, s3, s3b, s3c, s4, s5, s6 = (J("s0_inputs.json"), J("s1_bitarray.json"), J("s2_budget.json"), J("s3_oc.json"),
                                        J("s3b_nulls.json"), J("s3c_aer_check.json"), J("s4_kat_errors.json"),
                                        J("s5_hdirect.json"), J("s6_user_tools_test.json"))
camp_sha = L.sha256_file(os.path.join(HERE, "campaign_v3.json"))
prot = {r["scenario"]: r for r in s3["protocol_rows"]}
res = dict(
    track="R6 / W7 campaign v3", date="2026-12-07", design=L.DESIGN, rule="S (frozen prereg v2, sha256 d1dcf0c4...)",
    nothing_submitted=True, campaign_v3_sha256=camp_sha,
    inputs=dict(hashes_ok=all([s0["hashes"]["prereg_ok"], s0["hashes"]["rule_s_py_ok"], s0["hashes"]["decoder_ok"],
                               s0["hashes"]["all_delivered_ok"]]),
                delivered_noiseless_max_tvd=s0["noiseless"]["max_tvd_true"],
                laws_max_diff_vs_W6a=s0["laws"]["max_diff_vs_W6a_keyed"], laws_max_diff_vs_W4=s0["laws"]["max_diff_vs_W4_keyed"],
                class_ii_margin_min_by_scenario={r["scenario"]: r["ruleS_margin_min"] for r in s0["laws"]["rows"]},
                w6a_table_reproduced=s0["w6a_table_reproduction"]["all_same"]),
    protocol=dict(N_KAT=L.N_KAT, N_A2=L.N_A2, N_CAL_A=L.N_CAL_A, N_CAL_B=L.N_CAL_B, cap=L.N_CAP_STATIC, eta_agg=L.ETA_AGG,
                  probes=L.N_PROBE, job_C="diagnostic only"),
    criterion_E=s2["criterion_E"], per_shot_cost_threshold=s2["per_shot_cost_threshold"]["rows"],
    cap_selection=s2["cap_selection"]["rows"],
    oc_protocol={sc: dict(trials=r["trials"], p_proceed=r["p_proceed"], p_A2=r["p_A2"], N_T_hist=r["N_T_hist"],
                          p_all10=r["p_all10"], p_all10_wilson=r["p_all10_wilson"], min_p_cert_key=r["min_p_cert_key"],
                          false_targets=r["false_cert_targets"], false_kat=r["false_cert_kat_A"] + r["false_cert_kat_A2"]
                          + r["false_cert_kat_replicas_B"], canary_false_alarms=r["canary_false_alarms_A"] + r["canary_false_alarms_B"],
                          qpu_mean_base_one=r["qpu_s"]["base_one"]["mean"], qpu_max_base_one=r["qpu_s"]["base_one"]["max"],
                          qpu_max_pess_per_pub=r["qpu_s"]["pess_per_pub"]["max"], ruleR_diag_p_all10=r["ruleR_diag"]["p_all10"])
                 for sc, r in prot.items()},
    oc_fixed_N=[{k: r[k] for k in ("scenario", "N", "p_all10", "min_p_key", "false_cert")} for r in s3["fixed_rows"]],
    oc_sensitivity=[{k: r[k] for k in ("scenario", "eta_agg", "cap", "p_proceed", "p_all10", "N_T_hist")} for r in s3["sensitivity_rows"]],
    false_certifications=dict(oc_tables=s3["tables_total"], oc_false=s3["false_certifications_total"],
                              nulls_trials=s3b["trials_total"], nulls_false=s3b["false_cert_total"],
                              nulls_summary=s3b["summary"]),
    kat_errors=dict(missed_kat_only=s4["missed_errors_total_kat_only"], missed_with_canary=s4["missed_errors_total_with_canary"],
                    gate=[{k: g[k] for k in ("scenario", "error", "outcomes_kat_only", "outcomes_with_canary")} for g in s4["gate_rows"]],
                    target_consequences=s4["target_consequences"], swapped_circuits=s4["swapped_circuits"]),
    canary=s0["canary"], calibration=dict(halfwidth_at_8192=s0["calibration"]["halfwidth_at_N_CAL_A"],
                                          circuits={k: dict(pattern=v["pattern"], expected_cell=v["expected_cell"],
                                                            p_expected={sc: e["p_expected_cell"] for sc, e in v["exact_noisy"].items()})
                                                    for k, v in s0["calibration"]["circuits"].items()}),
    bitarray=dict(aer_ok=s1["a_b_c_aer_samplerv2"]["all_ok"], guard=s1["d_order_guard"],
                  decide_cells_consistent=s1["e_decide_cells_consistency"]["same_decisions"],
                  how=s1["how_the_tool_gets_per_shot_data"], unverified=s1["unverified"]),
    user_tools=dict(prepare=s6["a_layout_prepare"]["prepare_summary"], aer_noiseless_B=s6["b_aer_noiseless"]["jobB"]["n_certified_correct"],
                    analyst_isolation_ok=s6["e_analyst_isolation"]["ok"],
                    dry_runs={k: [p[0] + ":" + p[1]["action"] if isinstance(p[1], dict) and "action" in p[1] else str(p[0])
                                  for p in v] for k, v in s6["c_noisy_per_shot_runs"].items()}),
    G_input_aer=s3c["summary"],
    alternative_H_direct=dict(margins=s5["class_ii_margins"], rows=[{k: r[k] for k in ("scenario", "N", "p_all10", "min_p_key", "false_cert")}
                                                                     for r in s5["rows"]], budget=s5["budget_fixed_N"]),
)
L.dumpj(res, os.path.join(HERE, "results.json"))
print("results.json written")
