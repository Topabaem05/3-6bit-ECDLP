"""v5_consolidate.py -- Consolidate out/v1..v4 JSON artifacts into top-level H3H5/results.json."""
from __future__ import annotations

import hashlib
import json
import os
import time
from scipy.stats import beta as beta_dist

H3H5_DIR = "/Users/topamini/code/양자연구/research/r6_m4_redesign/verification/v_eval6_parts/H3H5"
OUT_DIR = os.path.join(H3H5_DIR, "out")


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        h.update(fh.read())
    return h.hexdigest()


def load_j(name: str) -> dict:
    with open(os.path.join(OUT_DIR, name), "r", encoding="utf-8") as fh:
        return json.load(fh)


def main():
    v1 = load_j("v1_laws_and_f8.json")
    v2 = load_j("v2_h3_full_oc.json")
    v3 = load_j("v3_h5_analytic_and_not_computed.json")
    v4 = load_j("v4_h5_nulls_mc.json")

    assert v1["campaign_sha256"] == v2["campaign_sha256"] == v3["campaign_sha256"] == v4["campaign_sha256"]
    csha = v1["campaign_sha256"]

    # H3 verdict check
    h3_ok = (
        v1["dns_counts_match_frozen"] is True
        and v1["adv_counts_match_frozen"] is True
        and v1["f8_s3_probe_mismatches"] == 0
        and v1["f8_analyst_cal_check_mismatches"] == 0
        and v1["f8_evaluation"]["sim_corner_slow"]["exact_ub_dns"] <= 0.01
        and v2["h3_verdict"] == "MET"
        and v2["total_campaigns"] >= 90_000
        and v2["total_false_reported_campaigns"] == 0
        and v2["total_false_raw_targets"] == 0
        and v2["total_false_raw_kats"] == 0
        and v2["total_kf_certified_any"] == 0
    )

    # H5 verdict check
    nc_u = v3["not_computed_verification"]["unit"]
    nc_r = v3["not_computed_verification"]["referee_v42_unseal"]
    h5_ok = (
        v3["analytic_bounds"]["per_key_bound_le_1e6"] is True
        and abs(v3["analytic_bounds"]["per_key_bound"] - 9.0e-7) < 1e-18
        and abs(v3["analytic_bounds"]["campaign_bound"] - 9.0e-6) < 1e-18
        and v3["independent_vs_frozen_crosscheck"]["decision_mismatches"] == 0
        and v3["dup_key_block_and_randomisation"]["dp_vs_rook_vs_perm_mismatches"] == 0
        and v3["dup_key_block_and_randomisation"]["p_le_1e6_iff_F0_r_ge_8"] is True
        and v3["dup_key_block_and_randomisation"]["max_P_p_le_1e6"] == "1/1814400"
        and v3["dup_key_block_and_randomisation"]["corollary_B2_2_exhaustive"]["violations"] == 0
        and all(v3["static_blocking_audit"].values())
        and v3["class_ii_and_kf_margins"]["all_90_setting_key_pairs_class_ii"] is True
        and nc_u["status_mismatches"] == 0
        and nc_u["secret_message_leaks"] == 0
        and all(nc_u["base_exceptions_propagated"].values())
        and all(
            s["layer1_passed"] == 5
            and s["layer2_fallback_passed"] == 3
            and s["layer2b_double_fallback_ok"] is True
            and s["negative_control_fail_closed"] is True
            for s in nc_r.values()
        )
        and v4["h5_mc_verdict"] == "PASS"
        and v4["grand_total_null_trials"] >= 400_000
        and v4["grand_total_false_certifications"] == 0
    )

    # Combined KF tables across H3 (Job A + Job B) + H5 Null 4
    h3_kf_tables = sum(
        s["counts"]["jobA_run"] + s["counts"]["jobB_run"]
        for s in v2["scenarios"].values()
    )
    combined_kf_tables = h3_kf_tables + v4["null_4_kf_noisy_combined"]["n_trials"]
    combined_kf_kfg_alarms = (
        sum(s["counts"]["jobA_stop_kfg"] + s["counts"]["jobB_inv_kfg"] for s in v2["scenarios"].values())
        + v4["null_4_kf_noisy_combined"]["kfg_alarm_count"]
    )
    combined_kf_cp95_1s = float(beta_dist.ppf(0.95, 1, combined_kf_tables))
    combined_kf_cp95_2s = float(beta_dist.ppf(0.975, 1, combined_kf_tables))

    consolidated = dict(
        verifier="V-eval6 Independent Verifier (H3 & H5)",
        date="2026-12-08",
        scope="Simulation only (SPEC §6/§8 additive ibm_kingston noise assumptions); no IBM submission, no credentials, no git, no referee_sealed/ reads.",
        targets_verified=dict(
            campaign_v4_3_json="w15_campaign_v4_3/campaign_v4_3.json",
            campaign_v4_3_sha256=csha,
            theorem_v4_3_md="w15_campaign_v4_3/theory/THEOREM_v4_3.md",
            theorem_v4_3_sha256=v3["theorem_v4_3_sha256"],
            rule_v42_extras_py="w15_campaign_v4_3/USER_PACKAGE/rule/rule_v42_extras.py",
            rule_v42_extras_sha256=v3["rule_v42_extras_sha256"],
            referee_v42_py="w15_campaign_v4_3/USER_PACKAGE/protocol42/referee_v42.py",
            referee_v42_sha256=v3["referee_v42_sha256"],
        ),
        verdicts=dict(
            H3="MET" if h3_ok else "NOT MET",
            H5="MET" if h5_ok else "NOT MET",
            H5_scope_note="H5 analytic bound (<= 9.0e-7/key, <= 9.0e-6/campaign) holds under (C_tau) and (INT); randomisation bound (<= 2/10!) holds under (U_sigma) and (H_C); delivered noisy KF null (d_tau != 1) and KF-G honest false-STOP rate are supported by Monte Carlo only (THEOREM_v4_3 §A1.4, §A4.4).",
        ),
        H3=dict(
            verdict="MET" if h3_ok else "NOT MET",
            required_targets={
                s: dict(
                    threshold=v2["scenarios"][s]["h3_required_target"],
                    p_success=v2["scenarios"][s]["p_success_without_layout_block"],
                    p_success_with_full_layout_block=v2["scenarios"][s]["p_success_with_full_layout_block"],
                    wilson95=v2["scenarios"][s]["p_success_wilson95"],
                    cp95_two_sided=v2["scenarios"][s]["p_success_cp95"]["two_sided"],
                    met=v2["scenarios"][s]["h3_target_met"],
                    n_campaigns=v2["scenarios"][s]["counts"]["n_campaigns"],
                    p1_dns=v2["scenarios"][s]["counts"]["p1_dns"],
                    p1_adv=v2["scenarios"][s]["counts"]["p1_f8_other_placement_adv"],
                    pre_dns=v2["scenarios"][s]["counts"]["pre_dns"],
                    gateA_stop=v2["scenarios"][s]["counts"]["jobA_stop"],
                    jobB_invalid=v2["scenarios"][s]["counts"]["jobB_invalid"],
                    false_reported=v2["scenarios"][s]["counts"]["false_reported_campaigns"],
                    false_raw_targets=v2["scenarios"][s]["counts"]["false_raw_targets"],
                )
                for s in ("K-median", "K-layered", "K-median-x1.5")
            },
            all_scenarios_summary={
                s: dict(
                    n_campaigns=v2["scenarios"][s]["counts"]["n_campaigns"],
                    layout_ok=v2["scenarios"][s]["layout_check"]["ok"],
                    inside_simulated_region=v2["scenarios"][s]["layout_check"]["inside_simulated_region"],
                    s4a_layout_passes=v2["scenarios"][s]["layout_check"]["s4a_layout_passes"],
                    p_success_without_layout_block=v2["scenarios"][s]["p_success_without_layout_block"],
                    p_success_with_sim_region_block=v2["scenarios"][s]["p_success_with_sim_region_block"],
                    p_success_with_full_layout_block=v2["scenarios"][s]["p_success_with_full_layout_block"],
                    wilson95=v2["scenarios"][s]["p_success_wilson95"],
                    p1_dns=v2["scenarios"][s]["counts"]["p1_dns"],
                    p1_adv=v2["scenarios"][s]["counts"]["p1_f8_other_placement_adv"],
                    pre_dns=v2["scenarios"][s]["counts"]["pre_dns"],
                    gateA_stop=v2["scenarios"][s]["counts"]["jobA_stop"],
                    jobB_invalid=v2["scenarios"][s]["counts"]["jobB_invalid"],
                    outcome_partial=v2["scenarios"][s]["counts"]["outcome_partial"],
                    false_reported=v2["scenarios"][s]["counts"]["false_reported_campaigns"],
                    false_raw_targets=v2["scenarios"][s]["counts"]["false_raw_targets"],
                    min_true_pair_margin=v2["scenarios"][s]["counts"]["min_true_pair_margin"],
                    max_wrong_pair_min_log_e=v2["scenarios"][s]["counts"]["max_wrong_pair_min_log_e"],
                    max_kfg_log_e=v2["scenarios"][s]["counts"]["max_kfg_log_e"],
                )
                for s in ("K-median", "K-layered", "K-median-x1.5", "K-good", "K-slow",
                          "K-mcm3", "K-mcm5", "K-median-x2", "K-median-x2.5")
            },
            totals=dict(
                total_campaigns=v2["total_campaigns"],
                total_pub_order_verified=v2["total_pub_order_verified"],
                total_false_reported_campaigns=v2["total_false_reported_campaigns"],
                total_false_raw_targets=v2["total_false_raw_targets"],
                total_false_raw_kats=v2["total_false_raw_kats"],
                total_kf_certified_any=v2["total_kf_certified_any"],
                false_cert_cp95=v2["false_cert_cp95_all_campaigns"],
            ),
            f8_probe_verification=dict(
                max_1q_kraus_vs_dmsim_diff=v1["max_1q_kraus_vs_dmsim_diff"],
                f8_cross_check_draws=v1["f8_cross_check_draws"],
                f8_s3_probe_mismatches=v1["f8_s3_probe_mismatches"],
                f8_analyst_cal_check_mismatches=v1["f8_analyst_cal_check_mismatches"],
                recalibrated_dns_counts=v1["recalibrated_dns_counts"],
                recalibrated_adv_counts=v1["recalibrated_adv_counts"],
                dns_counts_match_frozen=v1["dns_counts_match_frozen"],
                adv_counts_match_frozen=v1["adv_counts_match_frozen"],
                sim_corner_slow=v1["f8_evaluation"]["sim_corner_slow"],
                ctrl_corner_slow=v1["f8_evaluation"]["ctrl_corner_slow"],
                out_ero_0_070=v1["f8_evaluation"]["out_ero_0.070"],
                out_reset_fail_0_10=v1["f8_evaluation"]["out_reset_fail_0.10"],
                out_ero_0_060=v1["f8_evaluation"]["out_ero_0.060"],
                out_ero_0_065=v1["f8_evaluation"]["out_ero_0.065"],
                out_reset_fail_0_08=v1["f8_evaluation"]["out_reset_fail_0.08"],
                out_asym_e10_0_080=v1["f8_evaluation"]["out_asym_e10_0.080"],
                out_asym_e01_0_080=v1["f8_evaluation"]["out_asym_e01_0.080"],
                out_pinit_0_10=v1["f8_evaluation"]["out_pinit_0.10"],
            ),
            row_sampler_verification=v2["row_sampler_verification"],
        ),
        H5=dict(
            verdict="MET" if h5_ok else "NOT MET",
            analytic_bounds=v3["analytic_bounds"],
            independent_vs_frozen_crosscheck=v3["independent_vs_frozen_crosscheck"],
            small_grid_exact=v3["small_grid_exact"],
            dup_key_block_and_randomisation=dict(
                exhaustive_dup_block=v3["dup_key_block_and_randomisation"]["exhaustive_dup_block"],
                random_n10_trials=v3["dup_key_block_and_randomisation"]["random_n10_trials"],
                random_n10_with_dup=v3["dup_key_block_and_randomisation"]["random_n10_with_dup"],
                random_n10_violations=v3["dup_key_block_and_randomisation"]["random_n10_violations"],
                dp_vs_rook_vs_perm_mismatches=v3["dup_key_block_and_randomisation"]["dp_vs_rook_vs_perm_mismatches"],
                p_le_1e6_iff_F0_r_ge_8=v3["dup_key_block_and_randomisation"]["p_le_1e6_iff_F0_r_ge_8"],
                max_P_p_le_1e6=v3["dup_key_block_and_randomisation"]["max_P_p_le_1e6"],
                max_P_p_le_1e6_float=v3["dup_key_block_and_randomisation"]["max_P_p_le_1e6_float"],
                min_p_with_false=v3["dup_key_block_and_randomisation"]["min_p_with_false"],
                min_p_with_false_float=v3["dup_key_block_and_randomisation"]["min_p_with_false_float"],
                superuniformity_all_alphas_ok=v3["dup_key_block_and_randomisation"]["superuniformity_all_alphas_ok"],
                corollary_B2_2_exhaustive=v3["dup_key_block_and_randomisation"]["corollary_B2_2_exhaustive"],
            ),
            static_blocking_audit=v3["static_blocking_audit"],
            class_ii_summary=dict(
                all_90_setting_key_pairs_class_ii=v3["class_ii_and_kf_margins"]["all_90_setting_key_pairs_class_ii"],
                min_margin_by_setting={
                    s: d["min_margin"] for s, d in v3["class_ii_and_kf_margins"]["by_setting"].items()
                },
                kf_analysis=v3["class_ii_and_kf_margins"]["kf"],
            ),
            four_null_families_mc=dict(
                grand_total_null_trials=v4["grand_total_null_trials"],
                grand_total_false_certifications=v4["grand_total_false_certifications"],
                grand_total_cp95=v4["grand_total_cp95"],
                grand_total_wilson95_upper=v4["grand_total_wilson95_upper"],
                null_1_uniform=v4["null_1_uniform"],
                null_2_product_of_marginals=v4["null_2_product_of_marginals"],
                null_3_wrong_key_noisy_circuit=v4["null_3_wrong_key_noisy_circuit"],
                null_4_kf_noisy_primary_3settings=v4["null_4_kf_noisy_primary_3settings"],
                null_4_kf_noisy_extra_6settings=v4["null_4_kf_noisy_extra_6settings"],
                null_4_kf_noisy_combined=v4["null_4_kf_noisy_combined"],
                combined_kf_tables_h3_plus_h5=dict(
                    n_tables=combined_kf_tables,
                    kfg_alarms=combined_kf_kfg_alarms,
                    cp95_one_sided_upper=combined_kf_cp95_1s,
                    cp95_two_sided_upper=combined_kf_cp95_2s,
                ),
            ),
            not_computed_verification=v3["not_computed_verification"],
        ),
        part_files={
            nm: sha256_file(os.path.join(OUT_DIR, nm))
            for nm in ("v1_laws_and_f8.json", "v2_h3_full_oc.json",
                       "v3_h5_analytic_and_not_computed.json", "v4_h5_nulls_mc.json",
                       "laws_independent.npz")
        },
    )

    out_path = os.path.join(H3H5_DIR, "results.json")
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(consolidated, fh, indent=2, sort_keys=True)
    print(f"[DONE] Consolidated {out_path} | H3={consolidated['verdicts']['H3']} | H5={consolidated['verdicts']['H5']}", flush=True)


if __name__ == "__main__":
    main()
