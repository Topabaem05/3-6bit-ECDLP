"""s9_results.py -- collect the H3/H5 verdicts and deciding numbers into results.json (no ID, no key per ID)."""
import glob
import hashlib
import json
import math
import os
import sys
import time
from fractions import Fraction

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h3h5lib as L  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
N10 = math.factorial(10)


def J(p):
    return json.load(open(os.path.join(HERE, p)))


def p_of(r, M):
    c = list(range(1, r + 1)) + [0] * (10 - r)
    N = L.null_counts_rook(c)
    return Fraction(sum(N[M:]), N10)


def main():
    s1, s2, s2b = J("out/s1_laws.json"), J("out/s2_compare.json"), J("out/s2b_probe_check.json")
    s4, s5, s6 = J("out/s4_nulls.json"), J("out/s5_perm.json"), J("out/s6_code_check.json")
    h3 = {}
    for f in sorted(glob.glob(os.path.join(HERE, "out", "s3_*.json"))):
        d = json.load(open(f))
        a = d["aggregate"]
        pdist = {}
        for k, n in d["r_M_counts"].items():
            r, M = (int(x.split("=")[1]) for x in k.split(","))
            p = p_of(r, M)
            pdist[str(p)] = pdist.get(str(p), 0) + n
        h3[f"{d['family']}|{d['scenario']}"] = dict(
            n=d["n_trials"], success=a["n_success"], P=d["P_success"], wilson95=d["P_success_wilson95"],
            outcomes=a["outcomes"], reported_false=a["reported_false"], ruleS_false_targets=a["ruleS_false_vs_datakey"],
            raw_false_kat=a["raw_false_kat_A"] + a["raw_false_kat_B"], raw_kf_cert=a["raw_kf_cert_A"] + a["raw_kf_cert_B"],
            dup=a["dup_campaigns"], J=a["J"], J_and_DUP=a["J_and_DUP"], p_not_computed=a["p_not_computed"],
            v41_v42_diff_without_dup=a["v41_v42_decision_diff_without_dup"],
            probe_F8_fail=a["probe_fail_F8"], probe_max_F8_e_hat=a["probe_max_F8_e_hat"],
            pre_max=dict(S_leak=a["pre_max_S_leak"], S_q0=a["pre_max_S_q0"], S_q1=a["pre_max_S_q1"]),
            min_true_key_pair_margin=a["min_true_key_pair_margin"], max_wrong_key_minlogE=a["max_wrong_key_minlogE"],
            kfg_max=[a["kfg_max_A"], a["kfg_max_B"]], gate_stop=a["gate_stop"], jobB_invalid=a["jobB_invalid"],
            exact_p_distribution=pdist, registration_sha_unchanged=d["registration_sha256_start"] ==
            d["registration_sha256_end"],
            budget_all_within_caps=None if not d.get("budget_r5") else all(
                v["within_cap"] for k, v in d["budget_r5"].items() if k != "own_durations_us"))
    tot_campaigns = sum(v["n"] for v in h3.values())
    tot_false = sum(v["reported_false"] + v["ruleS_false_targets"] + v["raw_false_kat"] + v["raw_kf_cert"]
                    for v in h3.values())
    # rencontres check of the H0-perm M distribution (exact law of M for a complete-permutation C')
    ok = s4["families"]["otherkey"]["total"]
    rm = ok["r_M_counts"]
    n10 = sum(v for k, v in rm.items() if k.startswith("r=10"))
    Nfull = L.null_counts_rook(list(range(1, 11)))
    chi2 = 0.0
    df = 0
    for M in range(0, 11):
        e = n10 * Nfull[M] / N10
        if e <= 0:
            continue
        o = rm.get(f"r=10,M={M}", 0)
        if e >= 5:
            chi2 += (o - e) ** 2 / e
            df += 1
    df -= 1                     # degrees of freedom = cells used - 1
    sha_end = L.sha256_file(L.REG)
    verdicts = [
        dict(criterion="H3 K-median P(success) >= 0.99 (registered v4.2 procedure incl. mandatory P1 probe)",
             verdict="MET", deciding=f"{h3['honest|K-median']['success']}/{h3['honest|K-median']['n']} = "
                                     f"{h3['honest|K-median']['P']:.4f}, Wilson95 "
                                     f"[{h3['honest|K-median']['wilson95'][0]:.4f}, {h3['honest|K-median']['wilson95'][1]:.4f}]"),
        dict(criterion="H3 K-layered P(success) >= 0.95", verdict="MET",
             deciding=f"{h3['honest|K-layered']['success']}/{h3['honest|K-layered']['n']} = "
                      f"{h3['honest|K-layered']['P']:.4f}, Wilson95 [{h3['honest|K-layered']['wilson95'][0]:.4f}, "
                      f"{h3['honest|K-layered']['wilson95'][1]:.4f}]"),
        dict(criterion="H3 K-median x1.5 P(success) >= 0.90", verdict="NOT MET",
             deciding=f"{h3['honest|K-median-x1.5']['success']}/{h3['honest|K-median-x1.5']['n']} = "
                      f"{h3['honest|K-median-x1.5']['P']:.4f}, Wilson95 [{h3['honest|K-median-x1.5']['wilson95'][0]:.4f}, "
                      f"{h3['honest|K-median-x1.5']['wilson95'][1]:.4f}]; 6,408 P1-probe DO_NOT_START (rule F8)"),
        dict(criterion="H3 zero false certifications in every scenario", verdict="MET",
             deciding=f"{tot_campaigns} campaigns (9 scenarios x 2 chain variants): reported false 0, wrong-key "
                      f"certifications at the rule-S stage 0 (targets, KATs, KF)"),
        dict(criterion="H5 every v4.2 element only blocks; per-key bound 9e-7 (campaign 9e-6) under C_tau and INT",
             verdict="MET", deciding="b = max(alpha2, 9 alpha1) = 9.0e-7; B1.5/B1.6/B1.8-B1.11 violations 0 in 933,120 "
                                     "exhaustive n=5 pairs + 54,601 n=10 producer outputs; v4.1/v4.2 decision diff "
                                     "without duplicate 0; referee_v42 new constants only STOP/INVALID/no-conclusion"),
        dict(criterion="H5 nulls >= 1e5 tables each (uniform, product, other-key, KF law), 0 false certifications",
             verdict="MET", deciding="135,000 tables per family at the rule-S stage, 0 false (Wilson95 upper 2.85e-5 "
                                     "per family); reported stage >= 105,010 tables per family, 0 false"),
        dict(criterion="randomisation p-value recomputed exactly by two (three) independent methods", verdict="MET",
             deciding="139 multiplicity classes: rook numbers = Ryser permanent = full 10! enumeration, sum 10!; "
                      "tables B2.1/B2.2 reproduced; producer module agrees (139 classes, 3,000 p-values)"),
        dict(criterion="stated null of the randomisation p-value", verdict="MET",
             deciding="exact P_sigma(p <= a | c) <= a for 139 classes x 11 levels (max ratio 1.0); H0-perm Monte Carlo "
                      "10,501 reported campaigns: P(p<=1e-3)=4.8e-4, P(p<=1e-2)=3.5e-3, P(p<=0.05)=0.0187, "
                      f"P(p<=0.1)=0.0787, P(p<=0.5)=0.262; M ~ rencontres chi2={chi2:.2f} (df {df})"),
        dict(criterion="decision code matches THEOREM_v4_2 (B0, B1.x, B2, B2.1, p<=1e-6 equivalence)", verdict="MET",
             deciding="0 status/outcome/count/p differences in 54,601 cases; p<=1e-6 <=> (F'=0 and r>=8): 0 "
                      "violations over 65 reachable (r,M) and 54,601 producer outputs; B2.2 exhaustive 4,601 vectors "
                      "(J 146, J&DUP 90), 0 violations"),
        dict(criterion="p computation failure -> p = NOT COMPUTED, verdict not aborted", verdict="MET",
             deciding="registered failure modes (methods disagree, sum != 10!) and ArithmeticError subclasses: 5/5 "
                      "campaigns NOT COMPUTED with identical statuses/outcome, also through referee_v42.unseal (stub "
                      "v4.1 layer); caveat: RuntimeError/TypeError/MemoryError/RecursionError abort the verdict"),
    ]
    out = dict(
        part="V-eval5 H3/H5 (independent verifier, campaign v4.2)", date="2026-12-08",
        registration=dict(file="w14_campaign_v4_2/campaign_v4_2.json",
                          sha256_start=open(os.path.join(HERE, "logs", "sha_start.txt")).read().split()[1],
                          sha256_end=sha_end),
        overall=dict(H3="NOT MET (K-median x1.5 under the full registered procedure: P1 probe rule F8)",
                     H3_without_probe_rule="all three thresholds met (diagnostic variant, not the registered procedure)",
                     H5="MET (under C_tau and INT; Monte Carlo cannot show the 1e-7 level itself)"),
        verdicts=verdicts,
        laws=dict(n_circuits=s1["n_circuits"], max_abs_diff_vs_producer_dmsim=s1["comparison_with_producer_dmsim"][
            "max_abs_diff"], n_laws_compared=s1["comparison_with_producer_dmsim"]["n_compared"],
                  probe_laws_vs_dmsim=s2b["probe_laws_vs_dmsim_max_abs_diff"], checks=s1["checks"],
                  class_ii_margin=s1["class_ii_margin_own_statistic"]),
        component_comparison=s2, probe_F8=dict(per_setting={k: dict(P_DO_NOT_START=v["P_DO_NOT_START"],
                                                                     P_other_placement_advised=v[
                                                                         "P_other_placement_advised"],
                                                                     means=v["mean_first_cycle_pooled0_pooled1"],
                                                                     e_ro=v["e_ro_model"])
                                                            for k, v in s2b["per_setting_100k"].items()},
                                               e_ro_sweep=s2b["e_ro_sweep_20k"], thresholds=s2b["thresholds"]),
        H3=h3, H5_nulls={k: v["total"] for k, v in s4["families"].items()},
        H0perm_rencontres=dict(chi2=chi2, df=df, n=n10),
        perm=s5, code_check={k: v for k, v in s6.items()},
        issues=[
            "MAJOR (H3): P1 probe rule F8 (pinned s3_probe.py) compares max(first-cycle, pooled cycles 1-7) error of "
            "PRB_PAT/PRB_PATC from analyst.cal_check with sim_region.readout_error_max = 0.05; the pooled rate contains "
            "the reset carry of a misread (about 2 x e_ro).  Under the SPEC model P(P1 DO_NOT_START) = 0.0015 "
            "(K-median), 0.0015 (K-layered), 0.639 (x1.5), 0.0078 (K-slow), ~1 (K-mcm3, K-mcm5, x2, x2.5), so H3 x1.5 "
            "= 0.3591 under the registered procedure; the producer e2e and V-eval4 ran the probes noiseless / not at all.",
            "MINOR: worst e_hat > readout_error_max_control = 0.03 ('choose another placement') in 96 % of K-median P1 "
            "runs under the model.",
            "MINOR: perm_pvalue_or_not_computed catches only (ValueError, ArithmeticError) and referee_v42.unseal has no "
            "try around target_statuses_v42: other exceptions in the p computation abort the final verdict "
            "(fail closed, no false claim).",
            "DOC: THEOREM_v4_2 PART B header (rule_v42_extras 62f4793d...) and section B3 item 3 describe the v1 code "
            "(ValueError aborts the verdict); the pinned v2 (d955b7a2...) does what B3 item 3 requires.  Acknowledged in "
            "registration theory.supplement.review_state; not re-reviewed.",
            "OBS: sim_region t1_min_us 176.7 / t2_min_us 90.7 exceed the x1.5 values 176.67 / 90.67 us by rounding.",
            "OBS: x1.5 thin margin (min true-key pair margin 1.05-1.41 nats over 10,000 trials; 1 Job B INVALID by the "
            "strict replica rule); cliff to x2 unchanged (0/2,000).",
        ],
        not_done=["hardware-level laws (crosstalk, leakage, coherent errors, drift, slot-dependent noise)",
                  "P1b / P2 probe data rules and timing (F12), C1 / C2 / C3 / F13 integrity steps (assumed passing on "
                  "an honest pipeline)", "the 1e-7 level itself (Monte Carlo cannot show it)",
                  "unprojected-null statement (registration-derived digests depend on sigma): reading only"],
        rules=dict(simulation_only=True, ibm_calls=0, credentials=False, git=False, sealed_maps_read=False,
                   id_key_mapping_written=False, llm_wiki_hindsight="unavailable (task instruction)",
                   safety_classifier_refusals=0),
        files={os.path.relpath(p, HERE): L.sha256_file(p) for p in sorted(
            glob.glob(os.path.join(HERE, "*.py")) + glob.glob(os.path.join(HERE, "out", "*.json")) +
            glob.glob(os.path.join(HERE, "laws", "*.npz")))})
    json.dump(out, open(os.path.join(HERE, "results.json"), "w"), indent=1, default=str)
    open(os.path.join(HERE, "logs", "sha_end.txt"), "w").write(
        time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()) + "\n" + sha_end + "  w14_campaign_v4_2/campaign_v4_2.json\n")
    print(json.dumps(dict(overall=out["overall"], verdicts=verdicts, rencontres=out["H0perm_rencontres"],
                          sha_end=sha_end), indent=1))


if __name__ == "__main__":
    main()
