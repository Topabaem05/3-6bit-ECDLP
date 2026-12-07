"""V-F1b: merge stage outputs into results.json (machine-readable summary).
usage: python -I v7_merge.py <out_dir> <results.json>
"""
import json
import os
import sys


def ld(d, f):
    p = os.path.join(d, f)
    return json.load(open(p)) if os.path.exists(p) else None


def main(d, out):
    t = ld(d, "v1_teygu.json")
    ts = ld(d, "v1b_teygu_selftest.json")
    ta = ld(d, "v1c_teygu_modelA.json")
    g2 = ld(d, "v2_geo_core.json")
    g3 = ld(d, "v3_geo_indep_rules.json")
    g4 = ld(d, "v4_geo_large.json")
    g5 = ld(d, "v5_geo_nulls.json")
    g6 = ld(d, "v6_geo_phase0.json")
    R = {"track": "V-F1b", "date": "2026-12-07", "simulation_only": True, "git_used": False, "ibm_submitted": False}
    R["RE-TEYGU"] = {
        "labels_equal_group_index": t["labels_equal_group_index"],
        "label_to_group_index": t["label_to_group_index"],
        "Q_equals_dG_all_rows": t["Q_equals_dG_all_rows"],
        "template_vs_own_statevector_maxabs": t["max_abs_template_vs_statevector"],
        "I_key_nats": {"full": t["I_key_full_nats"], "uv": t["I_key_uv_nats"], "point": t["I_key_point_nats"]},
        "single_cell_count_per_key": t["single_cell_count_per_key"],
        "ideal_single_shot_hit_rate": t["ideal_single_shot_hit_rate"],
        "ideal_single_shot_mean_miss": t["ideal_single_shot_mean_miss"],
        "p_joint_randomization": t["p_joint_6of6_randomization"], "p_joint_iid_bound": t["p_joint_6of6_iid_bound"],
        "p_single_key": t["p_single_key_randomization"],
        "noise_pass_rates": t["noise_pass_rates"],
        "key_bounds_lp_max_theta": {k: v["bound_log_e_lp_maxtheta"] for k, v in t["rule_s_pair_bound_their_statistic"].items()},
        "key2_bound_below_log1e7": t["rule_s_pair_bound_their_statistic"]["2"]["below_log1e7"],
        "lp_bound_selftest": ts,
        "product_law_V": {k: v["V_max_min_margin_product_law"] for k, v in t["product_law_check"].items()},
        "model_A": ta, "model_B": t["model_B"], "model_B_rule_s": t["model_B_rule_s_double_centred"],
        "verdict": "CONFIRMED",
        "notes": ["key-2 bound tighter than producer: LP 14.92 vs reported 15.47 (both < log 1e7 = 16.12); "
                  "14.92 < 15.42 so key 2 is also excluded at alpha1 = 2e-7",
                  "other-key LP bounds smaller than producer values but all > 16.12",
                  "model-B runner-up labels for keys 1 and 6 are exact ties"],
    }
    R["RE-GEO"] = {
        "reconstruction": g2["reconstruction"] if g2 else None,
        "S1_pooled": g2["S1_pooled"] if g2 else None, "S1_per_run": g2["S1_per_run"] if g2 else None,
        "S2": {k: g2["S2"][k] for k in ("calibration_dclass_frac", "rev_chosen", "pooled", "per_run")} if g2 else None,
        "syntax_checker": g2["syntax_checker_file"] if g2 else None,
        "success_flag_uniform": g2["success_flag_uniform_noise"] if g2 else None,
        "independence_and_rule_s": g3, "large_runs_exact_law": g4, "null_pass_rates": g5, "phase0_t3": g6,
        "verdict": "CONFIRMED",
        "notes": ["all S1/S2 p-values reproduced exactly with their seeds",
                  "rule-S(B) wrong-key-1 rate under N4 eps=0.2: 36.5% (ours) vs 25.5% (producer)",
                  "target+KF overlap: 12.5% [8.6, 17.8] (ours) vs 9.5% (producer); KAT gate not simulated, n=7 index "
                  "geometry, not the r=11 design - summary sentence omits these conditions",
                  "Phase-0 t=3: 'no key information' means no evidence toward the true key; the registers are dependent",
                  "paper abstract 'never reads the recovered key' is literally true; section 3.2 'never reads d_true' "
                  "and section 6 'compiled blind to d' are contradicted by the code"],
    }
    json.dump(R, open(out, "w"), indent=1)
    print("written", out)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
