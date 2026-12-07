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
    res = {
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
    }
    json.dump(res, open(out, "w"), indent=1, default=str)
    print("wrote", out, "runs:", len(runs))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3])
