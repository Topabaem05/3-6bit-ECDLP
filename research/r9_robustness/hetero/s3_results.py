"""s3_results.py -- results.json of the hetero track (from out/s2_summary.json, out/v0_validate.json, out/v1_aer.json).
Run: python -I -B s3_results.py
"""
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hlib as H  # noqa: E402
import scenarios as SC  # noqa: E402

KEYS_ROW = ("campaigns", "p_start_sampled", "p_run_b", "p_job_b_valid", "p_success", "p_success_wilson",
            "p_start_and_success", "expected_correct_certifications", "false_cert_reported_campaigns",
            "false_cert_reported_upper95_per_campaign", "false_cert_raw_target_tables", "target_tables_raw",
            "false_cert_raw_upper95_per_table", "stop_at_A_fraction", "job_b_invalid_fraction_of_run_b",
            "prejob_dns_reasons_fraction", "prejob_2x2_campaigns")
RAND_ROW = ("devices", "p_success_device_mean", "p_success_device_quantiles", "p_success_device_hist", "p_good_day",
            "p_good_day_wilson", "good_day_uncertain_devices", "p_good_day_bounds_from_uncertain",
            "p_start_exact_device_mean", "p_start_exact_device_min", "frac_devices_eta_below", "prejob_2x2_devices_expected", "auc_good_day",
            "frac_devices_with_bad_element", "frac_bad_days_with_bad_element", "p_good_day_given_bad_element",
            "p_good_day_given_no_bad_element", "eta_star_min_quantiles", "eta_bins", "false_cert_all_stages",
            "selection_info")
FIX_ROW = ("prejob_exact_p_start", "prejob_exact_rules", "prejob_p1_max_fail", "eta_star_min", "eta_star_max", "kf_mi",
           "kf0_p_expected")


def main():
    s2 = H.loadj(os.path.join(H.OUT, "s2_summary.json"))
    v0 = H.loadj(os.path.join(H.OUT, "v0_validate.json"))
    v1p = os.path.join(H.OUT, "v1_aer.json")
    v1 = H.loadj(v1p) if os.path.exists(v1p) else None
    sc = {}
    for name, r in s2["scenarios"].items():
        row = {k: r.get(k) for k in KEYS_ROW}
        row.update({k: r.get(k) for k in (RAND_ROW if r["type"] == "random" else FIX_ROW)})
        row["definition"] = SC.ALL[name]
        sc[name] = row
    fc_rep = sum(r["false_cert_all_stages"]["reported_campaigns"] if r["type"] == "random"
                 else r["false_cert_reported_campaigns"] for r in s2["scenarios"].values())
    camp = sum(r["false_cert_all_stages"]["campaigns"] if r["type"] == "random" else r["campaigns"]
               for r in s2["scenarios"].values())
    fc_raw = sum(r["false_cert_all_stages"]["raw_false"] if r["type"] == "random" else r["false_cert_raw_target_tables"]
                 for r in s2["scenarios"].values())
    tabs = sum(r["false_cert_all_stages"]["raw_target_tables"] if r["type"] == "random" else r["target_tables_raw"]
               for r in s2["scenarios"].values())
    out = dict(
        track="r9_robustness/hetero (PRODUCER): device heterogeneity and calibration-day variation",
        date="2026-12-07", simulation_only=True, submitted_to_ibm=False, credentials=False, git=False,
        campaign=dict(file="r6_m4_redesign/w13_campaign_v4_1/campaign_v4_1.json", sha256=H.CAMPAIGN_SHA),
        upstream_sha256=H.UPSTREAM,
        model=("SPEC section 6 additive model with PER-QUBIT T1, T2, 1Q error, PER-EDGE CZ error, PER-QUBIT asymmetric "
               "readout (hlib.HBranchDM, exact branch density matrix); crosstalk, leakage, coherent errors, non-QND "
               "readout, within-job drift are NOT modelled"),
        validation=dict(v0=dict(ideal_max_tvd=v0["ideal"]["max_tvd"],
                                homogeneous_vs_dmsim_max_abs=max(v0["homogeneous_vs_dmsim_max_abs"].values()),
                                delivered_match=v0["delivered_match"],
                                asym_readout_vs_chain_max_abs=v0["asym_readout_vs_chain_max_abs"],
                                placement_sensitivity_expected_zeros_ok=v0["placement_sensitivity_expected_zeros_ok"],
                                prejob_nominal_vs_p1_max_rel=v0["prejob_nominal_vs_p1"]["max_rel_diff_mean_rate"]),
                        v1_aer=(dict(pass_=v1["pass"], rows=v1["rows"], shots=v1["shots"]) if v1 else "not run")),
        false_certifications_total=dict(reported_campaigns=fc_rep, campaigns=camp,
                                        upper95_per_campaign=H.upper95(fc_rep, camp), raw_target_tables=tabs,
                                        raw_false=fc_raw, raw_upper95_per_table=H.upper95(fc_raw, tabs)),
        good_threshold=s2["good_threshold"], scenarios=sc,
        notes=["per-key values only in key order; no file ID appears; referee_sealed/ was not read",
               "campaign-level rates use 40 stage-1 campaigns per device (equal device weight); per-device "
               "P(success) adds 160 refinement campaigns when 0 < successes < 40",
               "pre-job: rules P1-P4 evaluated (P0 integrity and P5 budget assumed to pass); exact P(START) per device "
               "plus one sampled verdict per campaign",
               "Job B is simulated for every campaign (counterfactual) so raw target outcomes exist for all trials; "
               "reported outcomes use only RUN_B trials"])
    H.dumpj(out, os.path.join(HERE, "results.json"))
    print("results.json written; scenarios", len(sc), "FC reported", fc_rep, "/", camp, "raw", fc_raw, "/", tabs)


if __name__ == "__main__":
    main()
