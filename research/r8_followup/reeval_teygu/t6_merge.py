"""T6: merge t1..t5 outputs into results.json (machine-readable summary for RE-TEYGU).

usage: python -I t6_merge.py <out_dir> <LIVE_QPU_RESULTS.json> <results.json>
"""
from __future__ import annotations

import hashlib
import json
import os
import sys


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def main(out_dir, live_path, res_path):
    t1 = json.load(open(os.path.join(out_dir, "t1_reconstruct.json")))
    t2 = json.load(open(os.path.join(out_dir, "t2_bounds_nulls.json")))
    t3 = json.load(open(os.path.join(out_dir, "t3_product_law.json")))
    t4 = json.load(open(os.path.join(out_dir, "t4_rules_model_mc.json")))
    t5 = json.load(open(os.path.join(out_dir, "t5_selftest.json")))
    live = json.load(open(live_path))
    rows = live["exp1_live_q_only_ef13_blind"]["rows"]

    per_key = []
    c_rows = {r["true_d"]: r for r in t2["C_summary_bound"]["rows"]}
    d_rows = {r["true_d"]: r for r in t2["D_model_interpretation"]["rows"]}
    t4_rows = {r["true_d"]: r for r in t4["rows"]}
    uni = t2["B_noise_only_mc"]["uniform_128"]["P_decoded_key"]
    for r in rows:
        d = r["true_d"]
        per_key.append({
            "blind_idx": r["blind_idx"], "true_d": d, "Q": r["public_Q"],
            "published": {"pred_d": r["filtered_pred_d"], "unfiltered_pred_d": r["unfiltered_pred_d"],
                          "margin": r["ml_margin_top1_vs_top2"], "single_shot_pct": r["single_shot_hit_rate_pct"],
                          "forbidden_111_pct": r["forbidden_111_filtered_pct"]},
            "ideal_noiseless": {"single_shot_hit": t1["ideal_per_key"][str(d)]["ideal_single_shot_hit"],
                                "expected_margin": t1["ideal_per_key"][str(d)]["ideal_expected_margin_min"],
                                "runner_up": t1["ideal_per_key"][str(d)]["ideal_runner_up"]},
            "uniform_null_pass_prob": uni[str(d)],
            "permutation_null_pass_prob": 1.0 / 6.0,
            "template_LLR_upper_nats_NOT_e_value": c_rows[d]["template_LLR_upper_nats_not_an_e_value"],
            "rule_s_teygu_stat_log_e_upper_rigorous": c_rows[d]["rule_s_min_pair_log_e_upper"],
            "rule_s_excluded_at_alpha1_1e-7": c_rows[d]["below_log_1e7"],
            "product_law_V": t3["keys"][str(d)]["V_max_min_over_product_laws"],
            "model_B_mu": d_rows[d]["modelB_uv_depol"]["mu_fit_margin"],
            "model_B_mu_2se": d_rows[d]["modelB_uv_depol"]["mu_2se_interval"],
            "model_B_P_decoder_correct": d_rows[d]["modelB_uv_depol"]["P_decoder_correct_at_n"],
            "model_B_P_certify_rule_s": {k: v["P_certify_true"] for k, v in t4_rows[d]["results"].items()},
            "certified_under_our_standard": False,
        })
    out = {
        "track": "RE-TEYGU (F1 / F-A)",
        "date": "2026-12-07",
        "source": {"repo": "github.com/teygu/teygu-secp256k1-quantum-research", "commit": "8e8210f59fecf52690fddc400d157cbb72c987af",
                   "results_file_sha256": sha(live_path), "ibm_job_id": live["job_ids"], "backend": live["backend"]},
        "data_availability": {"raw_counts_published": False,
                              "what_is_published": "per-circuit summary only: predicted key, true key, |111> fraction, 200-draw single-shot rate, top1-top2 margin (mean per-shot template log-score)",
                              "consequence": "independence test, rule-S e-values and independent recomputation of the decoder outputs cannot be computed from published data"},
        "problem": {"curve": t1["curve"], "group_order": t1["group_order"], "G": t1["G"], "keys": [1, 2, 3, 4, 5, 6],
                    "registers": t1["registers"], "labels_equal_group_index": t1["labels_equal_group_index"],
                    "label_to_group_index": t1["label_to_group_index"],
                    "published_Q_equals_dG": all(c["Q_equals_dG"] for c in t1["published_Q_checks"]),
                    "own_sim_vs_teygu_template_max_dev": t1["max_abs_dev_own_sim_vs_teygu_template"],
                    "single_cell_decode_counts": t1["cells_decoding_to_each_key"],
                    "mutual_information_nats": t1["mutual_information_nats"]},
        "code_findings": {
            "circuit_uses_d_or_index": False,
            "basis": "build_exp1_q_only_ef13(pts13, G13, Q_pub, name) takes Q only; U_{+Q}, U_{+2Q} are permutation matrices of the enumerated 7-point table; state prep uses [a]G for a=0..3; labels are enumeration order (not group index)",
            "secret_in_same_process": True,
            "blind_meaning": "CSPRNG shuffle of key order only; same script holds d and judges; true_d published next to Q; no KAT, no sealed map, no role separation",
            "ibm_marrakesh_string": "hard-coded print label (text line 405); backend chosen by least pending jobs and recorded as ibm_fez",
            "verification_json": "contains the same summary values only; no counts and no generating script published",
            "filter_irrelevant": "unfiltered decoding also 6/6 (published)",
        },
        "a_independence": {"computable": False, "summary_substitute": "every key, incl. decoded ones, is the expected winner of the TEYGU decoder under some product (u independent of v) law: V(d) = 0.207 (keys 2-5), 0.635 (keys 1,6) > 0, so per-circuit outputs and margins carry no summary-only evidence of u-v dependence"},
        "b_per_key": {"per_claim_target": 1e-6, "alpha1": 1e-7, "alpha2": 1e-7, "rule_s_bound_N7": 5e-7,
                      "permutation_null_per_key_p": 1 / 6,
                      "joint_randomisation_p_6of6": t2["A_exact_nulls"]["permutation_null_P_6of6"],
                      "joint_iid_circuit_independent_sup_p": t2["A_exact_nulls"]["iid_circuit_independent_null_sup_P_6of6"]},
        "c_noise_only_pass_rates": {k: {"P_decoded_key": v["P_decoded_key"], "P_6of6": v["P_6of6"], "reps": v["reps"]}
                                    for k, v in t2["B_noise_only_mc"].items() if isinstance(v, dict) and "P_6of6" in v},
        "d_certified_keys_under_our_standard": [],
        "per_key": per_key,
        "self_tests": t5,
        "labels": {"fact": "read from TEYGU data/code text", "computed": "rigorous computation from published numbers",
                   "interpretation": "model-based (depolarising fits), keys model_B_*"},
    }
    with open(res_path, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2, ensure_ascii=False)
    print("written", res_path)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3])
