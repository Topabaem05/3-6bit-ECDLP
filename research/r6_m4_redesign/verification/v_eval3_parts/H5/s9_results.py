"""s9_results.py -- H5: verdict table -> results.json (aggregated / key-order values only; no file IDs)."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h5lib as H


def main():
    L = lambda n: json.load(open(os.path.join(H.OUT, n)))
    a0, s1, s2, s4, s5 = L("s0_audit.json"), L("s1_laws.json"), L("s2_rule_check.json"), L("s4_nulls.json"), \
        L("s5_alpha_checks.json")
    sm = s4["summary"]
    g = s4["groups"]
    c_end = H.sha256_file(H.CAMPAIGN)
    verdict_groups = {k: v for k, v in g.items() if v["family"] in ("U", "PM", "OK", "KF")}
    need = ["U|uniform", "PM|K-median", "PM|K-layered"] + ["OK|" + s for s in H.SETTING_ORDER] + \
           ["KF|" + s for s in H.SETTING_ORDER]
    have_all = all(k in verdict_groups and verdict_groups[k]["tables"] >= 100000 for k in need)
    mc_ok = have_all and sm["verdict_false_cert"] == 0 and sm["missing_chunks"] == 0
    analytic_ok = (a0["per_key_bound"] <= 1e-6 and a0["second_attempt_registered"] is False and
                   a0["paths"] == [["A"], ["A", "B"]] and a0["jobs_with_targets"] == ["B"] and
                   a0["target_shots_values"] == [8192] and a0["pins_all_ok"] and
                   s2["invariants"]["Y_min"] >= -1 - 1e-12 and s2["invariants"]["min_1_plus_theta_Y"] > 0 and
                   s2["qhat"]["min"] > 0 and not s5["any_violation"])
    class_ok = all(v["min"] > 0 for v in s2["class_ii_margins_targets"].values())
    verdict = "MET" if (mc_ok and analytic_ok and class_ok) else "NOT MET"
    res = dict(
        part="H5", criterion="H5 false-certification control (MILESTONE_H)", verdict=verdict,
        campaign_sha256_start="a3252589b412947c14eb1d624a4f99db7285000b29f1a44564991358e27a18d2",
        campaign_sha256_end=c_end, campaign_revision=a0["campaign_revision"],
        analytic=dict(per_key_bound=a0["per_key_bound"], formula="max(alpha2, 9 alpha1), alpha1 = alpha2 = 1e-7",
                      campaign_union_bound_10_targets=a0["campaign_union_bound"],
                      second_attempt_registered=a0["second_attempt_registered"], paths=a0["paths"],
                      jobs_with_targets=a0["jobs_with_targets"], N_T=a0["N_T"], pins_all_ok=a0["pins_all_ok"],
                      static_code_facts=a0["static_code_facts"], invariants=s2["invariants"], qhat=s2["qhat"],
                      alpha_level_mc_any_violation=s5["any_violation"], assumption="(C_tau) of THEOREM_v4 section 0.3"),
        laws=dict(own_dm_vs_producer_maxabs=s1["own_dm_vs_producer_dmsim_maxabs"],
                  noiseless=s1["noiseless"], kf_noisy=s1["kf_noisy_law"]),
        rule_crosscheck={k: v for k, v in s2["vs_producer_rule"].items() if k != "by_N"},
        class_ii_margin_min_by_setting={k: v["min"] for k, v in s2["class_ii_margins_targets"].items()},
        kf_class=s2["kf_class"],
        nulls_summary=sm,
        nulls={k: {kk: v[kk] for kk in ("tables", "false_cert", "any_cert", "true_cert", "indep_reject",
                                         "wrong_key_passes_all_pairs", "max_log_EI", "max_wrong_key_min_logE",
                                         "false_cert_rate_wilson95_upper")} for k, v in g.items()},
        alpha_checks=dict(pair_boundary=[{k: r[k] for k in ("setting", "true_key", "wrong_key", "p_fixed", "p_anytime",
                                                             "mean_E_fixed")} for r in s5["pair_boundary"]],
                          indep_product=[{k: r[k] for k in ("law", "N", "p", "mean_E_I", "max_log_EI")}
                                         for r in s5["indep_product"]]),
        reproduce=["cd " + H.HERE, "P=/Users/topamini/code/양자연구/.venv/bin/python",
                   "$P -I s0_audit.py", "$P -I s1_laws.py", "$P -I s2_rule_check.py",
                   "OMP_NUM_THREADS=1 $P -I s3_nulls.py run 6", "$P -I s4_collect.py", "$P -I s5_alpha_checks.py",
                   "$P -I s9_results.py"])
    json.dump(res, open(os.path.join(H.HERE, "results.json"), "w"), indent=1)
    print(verdict, "campaign end sha", c_end)


if __name__ == "__main__":
    main()
