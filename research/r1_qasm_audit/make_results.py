"""Aggregate out_s*.json into results.json (machine-readable summary of track R1)."""
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import r1lib as L  # noqa: E402

H = L.HERE


def load(n):
    p = os.path.join(H, n)
    return json.load(open(p)) if os.path.exists(p) else None


s1, s2, s3, s4, s5, s6, s6b, s7 = (load(f) for f in (
    "out_s1_parse.json", "out_s2_oracle.json", "out_s3_noiseless.json", "out_s4_blind_ml.json",
    "out_s5_resources.json", "out_s6_noise.json", "out_s6b_aer_crosscheck.json", "out_s7_claimed_level.json"))

R = {"track": "R1 QASM audit (M2/M4)", "date": "2026-12-06",
     "inputs": {"qasm": L.ORIG_QASM, "patched_copy": L.PATCHED_QASM, "patched_5q_copy": L.PATCHED_5Q_QASM,
                "qasm_sha256": __import__("hashlib").sha256(open(L.ORIG_QASM, "rb").read()).hexdigest()}}

R["goal1_parsing"] = dict(orig_loads=s1["orig_loads"], orig_error=s1.get("orig_error"),
                          n_if_conditions=s1["n_if_conditions_total"], n_replacements=s1["n_replacements"],
                          only_if_heads_changed=s1["all_changed_lines_are_if_heads"],
                          patched_loads=s1["patched_loads"], qiskit_num_qubits=s1["patched_num_qubits_qiskit"],
                          counts=s1["own_parser_counts_incl_if_bodies"], own_vs_qiskit_counts_agree=s1["own_vs_qiskit_counts_agree"],
                          lines_wc_l=s1["orig_newline_count_wc_l"])

R["goal2_oracles"] = dict(
    encoding=s2["encoding"], matching_bit_orders=s2["matching_bit_orders"],
    header_points_equal_public_multiples=all(r["header_matches_expected"] for r in s2["stage_points"]),
    header_labels_lexicographic=all(r["label_is_lexicographic"] for r in s2["stage_points"]),
    d_of_header_Q_3_2=s2["d_for_header_Q"], d_of_roadmap_Q_5_6=s2["d_for_roadmap_Q_5_6"],
    per_stage=[{k: r[k] for k in ("stage", "C", "n_cz", "max_abs_dev_valid_subspace", "max_rel_phase_valid_rad",
                                  "max_abs_dev_full32_vs_observed_invalid_map", "invalid_labels_closed",
                                  "invalid_identity_c1", "invalid_map_c1")} for r in s2["stages"]],
    max_dev_over_stages=max(r["max_abs_dev_valid_subspace"] for r in s2["stages"]),
    swap_restoration_identity_layout=s2["swap_restoration_identity_layout_all_stages"],
    qcec=[{"stage": q["stage"], "vs_ideal+observed_invalid": q["ideal_valid+observed_invalid"]["equivalence"],
           "vs_ideal+identity_invalid": q["ideal_valid+identity_invalid"]["equivalence"]} for q in s2.get("qcec", [])],
    pillar2_logical_oracles=s2["aside_pillar2_logical_oracles"])

R["goal3_noiseless"] = dict(
    exact_branch_vs_ideal_d7_tvd=s3["TVD_exact_vs_ideal_d7_lsbfirst"], max_abs_diff=s3["max_abs_diff_exact_vs_ideal_d7"],
    package_claimed_tvd=2.43e-15, ordering="u = sum_i ca[i] 2^i, v = sum_i cb[i] 2^i (ca[0], cb[0] = LSB)",
    msb_first_tvd=s3["TVD_exact_vs_ideal_d7_msbfirst"], min_tvd_other_d=s3["TVD_vs_ideal_other_d_min"],
    branchDM_vs_statevector_maxdiff=s3["A_vs_B_max_abs_diff"],
    aer=dict(shots=s3.get("C_aer_shots"), tvd_vs_exact=s3.get("C_tvd_aer_vs_exact"), null_mean=s3.get("C_null_tvd_mean"),
             null_q95=s3.get("C_null_tvd_q95"), chi2_p=s3.get("C_chi2_pvalue")),
    canary=s3.get("canary_eigenstate_inputs"), public_data_ok=s3["public_data_ok"])

R["goal4_blind_ml_ideal"] = dict(
    tau_cert=s4["tau_cert"], d7=[r for r in s4["per_key"] if r["d_star"] == 7][0],
    worst_key=min(s4["per_key"], key=lambda r: r["KL_min_nats_per_shot"]),
    shots_99pct_certified_d7=s4["shots_for_99pct_certified_d7"],
    mc_d7={r["shots"]: (r["p_ml_correct"], r["p_certified"]) for r in s4["monte_carlo_d7"]})

R["goal5_resources"] = dict(
    cz=s5["cz_total"], cz_per_stage=s5["cz_per_stage"], depth_2q=s5["depth_2q"], qiskit_depth_2q=s5.get("qiskit_depth_2q_filter"),
    depth_2q_plus_dyn_layers=s5["depth_2q_plus_measure_and_if_layers"], sx=s5["sx_total"], measurements=s5["measure_total"],
    mcm=s5["mid_circuit_measurements"], if_blocks=s5["if_blocks"], cz_per_coupler=s5["cz_per_coupler"],
    critical_path_us={k: v["critical_path_us"] for k, v in s5["durations"].items()},
    claims=s5["claims_comparison"], claim_28_2x=s5["claim_28_2x"])

if s6:
    add = [r for r in s6["rows"] if r["variant"] == "additive"]
    bud = [r for r in s6["rows"] if r["variant"] == "budgeted"]

    def summ(rows):
        return dict(n_settings=len(rows),
                    eta_range=[min(r["eta_fit"] for r in rows), max(r["eta_fit"] for r in rows)],
                    tvd_uniform_range=[min(r["tvd_uniform"] for r in rows), max(r["tvd_uniform"] for r in rows)],
                    tvd_ideal_range=[min(r["tvd_ideal"] for r in rows), max(r["tvd_ideal"] for r in rows)],
                    eta_dec_shots_tau_min=min(r["dec_eta"]["shots_for_expected_gap_tau"] for r in rows),
                    eta_dec_p_ml_max=max(r["dec_eta"]["p_ml_correct"] for r in rows),
                    eta_dec_p_cert_max=max(r["dec_eta"]["p_certified"] for r in rows),
                    ideal_dec_p_false_cert_range=[min(r["dec_ideal"]["p_false_certified"] for r in rows),
                                                  max(r["dec_ideal"]["p_false_certified"] for r in rows)],
                    best_setting=max(rows, key=lambda r: r["eta_fit"]) and {k: v for k, v in max(rows, key=lambda r: r["eta_fit"]).items()
                                                                           if k in ("timing", "e2", "e_ro", "T1_us", "T2_us", "eta_fit", "duration_us")})
    R["goal6_noise_actual"] = dict(additive=summ(add), budgeted=summ(bud), ablations=s6["ablations"],
                                   table=[{k: r[k] for k in ("variant", "timing", "e2", "e_ro", "T1_us", "T2_us", "duration_us",
                                                             "tvd_uniform", "tvd_ideal", "eta_fit")} |
                                          {"eta_dec": {k: r["dec_eta"][k] for k in ("min_expected_gap_per_shot", "shots_for_expected_gap_tau", "p_ml_correct", "p_certified")},
                                           "ideal_dec": {k: r["dec_ideal"][k] for k in ("p_ml_correct", "p_certified", "p_false_certified")}}
                                          for r in s6["rows"]],
                                   pure_noise_baseline=s6["pure_noise_decoder_baseline"])
if s6b:
    R["goal6_aer_crosscheck"] = {k: s6b[k] for k in s6b if k != "assumptions"} | {"assumptions": s6b["assumptions"]}
if s7:
    rows = s7["rows"]
    R["goal6_claimed_level"] = dict(
        eta_star_for_8192=s7["eta_star_for_expected_gap_tau_at_8192"], model_b_noiseless_tvd=s7["model_b_noiseless_tvd_vs_ideal"],
        calibration_actual=[dict(timing=r["timing"], e2=r["e2"], e_ro=r["e_ro"], T1_us=r["T1_us"], T2_us=r["T2_us"],
                                 exact_eta=r.get("exact_actual", {}).get("eta_fit"), model_a_eta=r["actual_model_a"]["eta_fit"],
                                 model_b_eta=r["actual_model_b"]["eta_fit"]) for r in rows],
        claimed=[dict(timing=r["timing"], e2=r["e2"], e_ro=r["e_ro"], T1_us=r["T1_us"], T2_us=r["T2_us"],
                      a_F=r["claimed_model_a"]["F"], a_eta=r["claimed_model_a"]["eta_fit"],
                      a_shots_tau_aware=r["claimed_model_a"]["dec_noise_aware"]["shots_for_expected_gap_tau"],
                      a_p_cert_aware=r["claimed_model_a"]["dec_noise_aware"]["p_certified"],
                      b_eta=r["claimed_model_b"]["eta_fit"],
                      b_shots_tau_aware=r["claimed_model_b"]["dec_noise_aware"]["shots_for_expected_gap_tau"],
                      b_p_cert_aware=r["claimed_model_b"]["dec_noise_aware"]["p_certified"],
                      b_shots_tau_eta=r["claimed_model_b"]["dec_eta"]["shots_for_expected_gap_tau"]) for r in rows])
s8 = load("out_s8_breakeven.json")
if s8:
    R["goal6_breakeven_actual_file"] = s8
s0 = os.path.join(H, "log_s0_selftest.txt")
if os.path.exists(s0):
    R["selftest_all_pass"] = "ALL PASS" in open(s0).read()
json.dump(R, open(os.path.join(H, "results.json"), "w"), indent=1, default=float, ensure_ascii=False)
print("wrote results.json")
