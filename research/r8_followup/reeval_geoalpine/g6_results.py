"""G6 - assemble results.json from out/*.json and record script/data hashes.

Usage:
  python -I g6_results.py <reeval_dir> <external_repo_dir> <out_results_json>
"""
from __future__ import annotations

import datetime
import glob
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import geo_lib as L  # noqa: E402


def J(d, name):
    return json.load(open(os.path.join(d, "out", name)))


def main(rd, repo, out):
    g1, g2, g3 = J(rd, "g1_reconstruct.json"), J(rd, "g2_their_tests.json"), J(rd, "g3_independence.json")
    g3b, g4, g4b, g5 = J(rd, "g3b_large_keyaligned.json"), J(rd, "g4_rule_s.json"), J(rd, "g4b_rule_s_index.json"), J(rd, "g5_null.json")
    g0 = J(rd, "g0_selftest.json")
    if os.path.exists(os.path.join(rd, "out", "g3c_large22.json")):
        g3b["runs"].update(J(rd, "g3c_large22.json"))  # 22-bit key-aligned test (parallel chunks, same statistic)
    g5b, g5c = J(rd, "g5b_kf_gate.json"), J(rd, "g5c_target_vs_kf.json")
    scripts = {os.path.basename(p): L.sha256_file(p) for p in sorted(glob.glob(os.path.join(rd, "*.py")) + glob.glob(os.path.join(rd, "*.sh")))}
    runs = {}
    for r in g1["runs"]:
        lab = r["label"]
        x = {k: r[k] for k in ("file", "sha256", "platform", "backend", "job_id", "p", "n", "d", "G", "Q", "t", "m", "oracle",
                               "qubits_from_code", "shots_parsed", "k_register_add_constants", "k0_constant_equals_d",
                               "Q_equals_minus_G", "success_flag_in_file", "recovered_d_in_file")}
        if lab in g3["runs"]:
            x["independence"] = g3["runs"][lab]
        if lab in g3["large"]:
            x["independence"] = g3["large"][lab]
        if lab in g3b["runs"]:
            x["key_aligned_test"] = g3b["runs"][lab]
        if lab in g2["per_run"]:
            x["upstream_tests_reproduced"] = g2["per_run"][lab]
        if lab in g4["runs"]:
            y = g4["runs"][lab]
            x["perkey_llr_uv"] = y["llr_uv"]
            x["best_llr_key"] = y["best_llr_key"]
            x["llr_true_minus_best_other"] = y["llr_true_minus_best_other"]
            x["eta_true_key"] = y["eta_true_key"]
            x["rule_s_A_fullwidth"] = {k: y["decision"][k] for k in ("certified", "certified_key", "d_hat", "log_EI", "thr_pair", "thr_indep")}
            x["rule_s_A_fullwidth"]["true_key_min_pair_log_e"] = y["true_key_min_pair_log_e"]
            x["rule_s_A_fullwidth"]["per_claim_bound"] = y["per_claim_bound"]
        if lab in g4b["runs"]:
            y = g4b["runs"][lab]
            x["rule_s_B_index"] = {k: y["decision"][k] for k in ("certified", "certified_key", "d_hat", "log_EI", "thr_pair", "thr_indep")}
            x["rule_s_B_index"]["true_key_min_pair_log_e"] = y["true_key_min_pair_log_e"]
            x["rule_s_B_index"]["per_claim_bound_total_A_plus_B"] = y["bound_total_per_claim"]
        runs[lab] = x
    rep = g2["reported"]
    ours = g2["pooled"]
    repro = {
        "IBM_pooled_S1_p_LR": [rep["IBM_pooled_S1_p_LR"], ours["IBM"]["S1_p_LR"]],
        "IBM_pooled_S1_p_sq": [rep["IBM_pooled_S1_p_sq"], ours["IBM"]["S1_p_sq"]],
        "H2_pooled_S1_p_LR": [rep["H2_pooled_S1_p_LR"], ours["H2"]["S1_p_LR"]],
        "H2_pooled_S1_p_sq": [rep["H2_pooled_S1_p_sq"], ours["H2"]["S1_p_sq"]],
        "H2_230_S1_p_LR": [rep["H2_230_S1_p_LR"], g2["per_run"]["H2E-230"]["S1_p_LR"]],
        "H2_230_S1_p_sq": [rep["H2_230_S1_p_sq"], g2["per_run"]["H2E-230"]["S1_p_sq"]],
        "H2_pooled_S2_p": [rep["H2_pooled_S2"]["p"], ours["H2"]["S2_p"]],
        "IBM_pooled_S2_p": [rep["IBM_pooled_S2"]["p"], ours["IBM"]["S2_p"]],
    }
    summary = {
        "circuit_constants_contain_d_all_runs": all(r["k0_constant_equals_d"] for r in g1["runs"]),
        "upstream_statistics_read_expected_d": "yes (code: dc = {d_true, anti_d}; dclass_frac(votes, n, d_true))",
        "upstream_numbers_reproduced_reported_vs_ours": repro,
        # equal after rounding to the number of decimals the upstream document reports
        "upstream_numbers_reproduced_at_reported_precision": all(
            abs(a - b) <= 0.5 * 10 ** (-len(repr(a).split(".")[1])) + 1e-12 for a, b in repro.values()),
        "certified_A_fullwidth": [k for k, v in g4["runs"].items() if v["decision"]["certified"]] +
                                 [k for k, v in g4["pooled"].items() if v["decision_product_EI"]["certified"]],
        "certified_B_index_posthoc": {k: v["decision"]["certified_key"] for k, v in g4b["runs"].items() if v["decision"]["certified"]} |
                                     {k: v["decision_product_EI"]["certified_key"] for k, v in g4b["pooled"].items() if v["decision_product_EI"]["certified"]},
        "hnp_top10_success_noise_pass_rate_n7": "1 (deterministic; top_k >= n)",
        "prereg_primary_gate_pass_rates_keyfree": {k: g5["their_gates"][k]["S1_LR"]["rate"] for k in g5["their_gates"]},
        "rule_s_B_cert_rates_keyfree": {k: g5["rule_s_index"][k]["certified_any"]["rate"] for k in g5["rule_s_index"]},
    }
    res = {
        "summary": summary,
        "track": "F1 / F-A RE-GEO (re-evaluation of geoAlpine / Aoki, ai-quantum-cryptanalysis)",
        "date": datetime.date.today().isoformat(),
        "source": {"repo": "https://github.com/geoAlpine/ai-quantum-cryptanalysis", "commit": "5bfcf78f865963549fe85a66b5b1edddcdab5a9c",
                   "zenodo_concept_doi": "10.5281/zenodo.20636286", "zenodo_tag_commit": "8403a8e205aa6f0f5ec8b90ec842019f478c1cb6",
                   "local_copy": repo},
        "scripts_sha256": scripts,
        "code_evidence": g1["code_evidence"],
        "runs": runs,
        "upstream_reproduction": {"reported": g2["reported"], "ours_pooled": g2["pooled"], "ours_stratified_pooled": g2["stratified_pooled"],
                                  "ours_negative_control": g2["negative_control"], "S2_rev_used": g2["S2_rev_used"],
                                  "min_attainable_p_3000_perms": g2["min_attainable_p_3000_perms"]},
        "independence_pooled": g3["pooled"],
        "rule_s_A_fullwidth_pooled": g4["pooled"],
        "rule_s_B_index_pooled": g4b["pooled"],
        "rule_s_B_selftest": g4b["selftest"],
        "selftest_g0": g0,
        "null_passrates": g5,
        "kf_gate_illustration": g5b,
        "target_vs_kf_illustration": g5c,
    }
    json.dump(res, open(out, "w"), indent=1, default=str)
    print("wrote", out, "runs:", len(runs))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3])
