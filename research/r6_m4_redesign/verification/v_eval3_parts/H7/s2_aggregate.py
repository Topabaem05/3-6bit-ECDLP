"""s2_aggregate -- H7 verdict table from out/runs/*.json (role-labelled, no IDs, no keys) + out/s0_validate.json.
-> results.json (aggregated by role only)."""
import glob
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import h7lib as H  # noqa: E402

STEEP = (0.2, 0.9)
TOL_ETA, TOL_P = 0.005, 0.05


def main():
    runs = [json.load(open(p)) for p in sorted(glob.glob(os.path.join(HERE, "out", "runs", "run_*.json")))]
    s0 = json.load(open(os.path.join(HERE, "out", "s0_validate.json")))
    by = {}
    for r in runs:
        by.setdefault(r["role"], []).append(r)
    res = dict(part="H7", criterion="H7 independent re-simulation (Aer, own circuits) vs w8_hdirect dmsim laws, K-median",
               n_runs=len(runs), n_by_role={k: len(v) for k, v in by.items()})
    res["campaign_sha256_seen_by_runs"] = sorted({r["campaign_sha256_at_run"] for r in runs} |
                                                 {r["campaign_sha256_at_end"] for r in runs})
    res["campaign_sha256_now"] = H.sha256_file(os.path.join(H.W11, "campaign_v4.json"))
    res["campaign_sha256_at_start_of_H7"] = dict(
        sha256="a3252589b412947c14eb1d624a4f99db7285000b29f1a44564991358e27a18d2", observed="2026-12-07 13:36:25 KST",
        note="X4 re-froze campaign_v4.json as revision 1 at 13:45:08 (w11_campaign_v4/campaign_v4_revisions.json: "
             "strict replica rule + audit before each job). Fields H7 uses are the same in both versions: N_T = 8192, "
             "rule module b1f699dd..., prereg f579e5e8..., circuit manifest pin 6071e3fc..., PUB ids and roles.")
    res["inputs_sha256"] = {k: H.sha256_file(os.path.join(H.ROOT, k)) for k in
                            ("w8_hdirect/out/laws_dmsim.npz", "w8_hdirect/qasm/manifest.json",
                             "w9_rules3/prereg_rule_s_v3.json", "w9_rules3/rule_s_v3.py")}
    res["own_code_sha256"] = {k: H.sha256_file(os.path.join(HERE, k)) for k in
                              ("h7lib.py", "s0_validate.py", "s1_run.py", "s2_aggregate.py")}
    res["wall_seconds_per_worker"] = [min(r["seconds_total"] for r in runs), max(r["seconds_total"] for r in runs)]
    res["shots_min"] = min(r["aer_shots"] for r in runs)
    res["qasm_sha256_ok"] = all(r["qasm_sha256_matches_manifest"] for r in runs)
    res["own_exact_vs_dmsim_max_abs"] = max(r["own_exact_vs_dmsim_max_abs"] for r in runs)
    res["aer_seconds_total"] = sum(r["aer_seconds"] for r in runs)

    # TVD
    ps = np.array([r["tvd"]["p_null"] for r in runs])
    pchi = np.array([r["tvd"]["p_chi2"] for r in runs])
    pG = np.array([r["tvd"]["p_G"] for r in runs])
    from scipy.stats import kstest, chi2 as C
    fisher = float(-2 * np.log(pchi).sum())
    res["tvd"] = dict(
        max_ratio_to_null_q99=max(r["tvd"]["ratio_to_q99"] for r in runs),
        max_tvd=max(r["tvd"]["obs"] for r in runs),
        min_p_null=float(ps.min()), bonferroni_min_p_null=float(min(1.0, ps.min() * len(ps))),
        min_p_chi2=float(pchi.min()), min_p_G=float(pG.min()),
        fisher_chi2_p=float(C.sf(fisher, 2 * len(pchi))),
        ks_uniformity_p_chi2=float(kstest(pchi, "uniform").pvalue),
        min_chunk_homogeneity_p=min(r["tvd"]["chunk_homogeneity_p"] for r in runs),
        by_role={k: dict(max_ratio=max(r["tvd"]["ratio_to_q99"] for r in v), min_p=min(r["tvd"]["p_null"] for r in v),
                         sorted_p_null=sorted(round(r["tvd"]["p_null"], 3) for r in v)) for k, v in by.items()})

    # eta
    keyed = [r for r in runs if r["role"] in ("target", "kat")]
    res["eta"] = dict(
        max_abs_diff_targets_kats=max(r["eta"]["abs_diff"] for r in keyed),
        by_role={k: dict(max_abs_diff=max(r["eta"]["abs_diff"] for r in v),
                         eta_star_range=[min(r["eta"]["eta_star"] for r in v), max(r["eta"]["eta_star"] for r in v)],
                         eta_hat_range=[min(r["eta"]["eta_hat"] for r in v), max(r["eta"]["eta_hat"] for r in v)])
                 for k, v in by.items()},
        blind_key_agreement=f"{sum(r['eta']['blind_key_aer_equals_dmsim'] for r in keyed)}/{len(keyed)}",
        kat_keys_in_registered_set=all(r["eta"].get("kat_key_in_registered_set", True) for r in by.get("kat", [])),
        w2_side_by_side_max_abs_diff_eta_star=max(r["eta"]["w2_side_by_side"]["abs_diff_eta_star"] for r in runs
                                                  if isinstance(r["eta"]["w2_side_by_side"], dict)),
        w2_side_by_side_max_abs_diff_eta_hat=max(r["eta"]["w2_side_by_side"]["abs_diff_eta_hat"] for r in runs
                                                 if isinstance(r["eta"]["w2_side_by_side"], dict)))

    # P_cert (rule S v3)
    Ns = sorted(int(n) for n in runs[0]["paired"])
    curve = {}
    for k, v in by.items():
        curve[k] = {}
        for N in Ns:
            pa = [r["paired"][str(N)] for r in v]
            di = [r["direct"][str(N)] for r in v]
            curve[k][str(N)] = dict(P_dmsim_min=min(x["P_cert_dmsim"] for x in pa), P_dmsim_max=max(x["P_cert_dmsim"] for x in pa),
                                    max_abs_dP_paired=max(abs(x["dP"]) for x in pa),
                                    max_abs_dP_direct=max(abs(x["dP_vs_dmsim"]) for x in di),
                                    max_abs_z_direct=max(abs(x["z"]) for x in di),
                                    direct_tables=min(x["tables"] for x in di))
    res["P_cert_curve_by_role"] = curve
    steep_pts = []
    for r in keyed:
        for N in Ns:
            pd = r["paired"][str(N)]["P_cert_dmsim"]
            if STEEP[0] <= pd <= STEEP[1]:
                steep_pts.append(dict(role=r["role"], N=N, P_dmsim=pd, dP_paired=r["paired"][str(N)]["dP"],
                                      dP_direct=r["direct"][str(N)]["dP_vs_dmsim"], z_direct=r["direct"][str(N)]["z"],
                                      tables_direct=r["direct"][str(N)]["tables"]))
    files_with_steep = sum(any(STEEP[0] <= r["paired"][str(N)]["P_cert_dmsim"] <= STEEP[1] for N in Ns) for r in keyed)
    camp = [r["paired"]["8192"] for r in keyed]
    campd = [r["direct"]["8192"] for r in keyed]
    kf = by.get("kf", [])
    res["P_cert"] = dict(
        rule="own MyRuleS3 (prereg v3 constants, sha256 f579e5e8...); producer rule_s_v3 applied side by side to the direct tables",
        T_paired=runs[0]["paired"]["8192"]["T"], N_grid=Ns,
        campaign_N8192=dict(P_dmsim_min=min(x["P_cert_dmsim"] for x in camp), P_aer_min=min(x["P_cert_aer"] for x in camp),
                            max_abs_dP_paired=max(abs(x["dP"]) for x in camp),
                            P_direct_min=min(x["P_cert"] for x in campd),
                            max_abs_dP_direct=max(abs(x["dP_vs_dmsim"]) for x in campd),
                            direct_tables_per_file=min(x["tables"] for x in campd)),
        steep_region=dict(n_points=len(steep_pts), files_with_steep_point=f"{files_with_steep}/{len(keyed)}",
                          max_abs_dP_paired=max(abs(p["dP_paired"]) for p in steep_pts) if steep_pts else None,
                          max_abs_dP_direct=max(abs(p["dP_direct"]) for p in steep_pts) if steep_pts else None,
                          max_abs_z_direct=max(abs(p["z_direct"]) for p in steep_pts) if steep_pts else None,
                          n_direct_abs_dP_gt_tol=sum(abs(p["dP_direct"]) > TOL_P for p in steep_pts),
                          points_sorted_by_N=sorted([{k2: (round(v2, 4) if isinstance(v2, float) else v2) for k2, v2 in p.items()}
                                                     for p in steep_pts], key=lambda p: (p["N"], p["P_dmsim"]))),
        false_certifications=dict(paired_aer=sum(r["paired"][str(N)]["false_cert_aer"] for r in keyed for N in Ns),
                                  paired_dmsim=sum(r["paired"][str(N)]["false_cert_dmsim"] for r in keyed for N in Ns),
                                  direct=sum(r["direct"][str(N)]["false_cert"] for r in keyed for N in Ns)),
        producer_rule_decision_mismatch_direct=sum(r["direct"][str(N)]["producer_rule_decision_mismatch"] for r in runs for N in Ns),
        tables_evaluated=dict(paired=2 * len(runs) * len(Ns) * runs[0]["paired"]["8192"]["T"],
                              direct=sum(r["direct"][str(N)]["tables"] for r in runs for N in Ns)))
    # exact two-sample test (Fisher) of direct Aer tables vs dmsim tables, every (file, N) of targets and KATs
    from scipy.stats import fisher_exact
    fp, fp_steep = [], []
    for r in keyed:
        for N in Ns:
            b, a = r["direct"][str(N)], r["paired"][str(N)]
            k, nt = round(b["P_cert"] * b["tables"]), b["tables"]
            kd, T = round(a["P_cert_dmsim"] * a["T"]), a["T"]
            pv = float(fisher_exact([[k, nt - k], [kd, T - kd]])[1])
            fp.append(pv)
            if STEEP[0] <= a["P_cert_dmsim"] <= STEEP[1]:
                fp_steep.append(pv)
    res["P_cert"]["direct_vs_dmsim_fisher"] = dict(
        n_tests=len(fp), min_p=min(fp), bonferroni_min_p=min(1.0, min(fp) * len(fp)),
        n_p_below_0_05=sum(x < 0.05 for x in fp), expected_below_0_05_if_null_at_most=0.05 * len(fp),
        steep_n=len(fp_steep), steep_min_p=min(fp_steep) if fp_steep else None,
        steep_bonferroni_min_p=min(1.0, min(fp_steep) * len(fp_steep)) if fp_steep else None,
        note="Wald z of the direct tables is anti-conservative when P is near 0 or 1 (e.g. 1562/1562 vs 0.9983 gives "
             "z = 4.1 but Fisher p = 0.15); the exact test is the reference.")
    if kf:
        r = kf[0]
        res["KF"] = dict(
            P_by_N={str(N): dict(paired_aer_stop=r["paired"][str(N)]["P_stop_aer"], paired_dmsim_stop=r["paired"][str(N)]["P_stop_dmsim"],
                                 direct_stop=r["direct"][str(N)]["P_stop"], direct_tables=r["direct"][str(N)]["tables"])
                    for N in Ns},
            max_abs_dP_stop_paired=max(abs(r["paired"][str(N)]["P_stop_aer"] - r["paired"][str(N)]["P_stop_dmsim"]) for N in Ns),
            max_abs_dP_stop_direct=max(abs(r["direct"][str(N)]["P_stop"] - r["paired"][str(N)]["P_stop_dmsim"]) for N in Ns),
            stat_distributions_N8192=r["stat_distributions_N8192"],
            eta_star_best_key=r["eta"]["eta_star"], eta_hat_best_key=r["eta"]["eta_hat"])
    res["raw_order_diagnostic_N8192"] = dict(
        adjacent_same_raw_max=max(r["adjacent_same_raw_order"] for r in runs),
        adjacent_same_iid_max=max(r["adjacent_same_iid_expect"] for r in runs),
        P_indep_reject_raw_by_role={k: [min(r["raw_order_diagnostic_N8192"]["P_indep_reject"] for r in v),
                                        max(r["raw_order_diagnostic_N8192"]["P_indep_reject"] for r in v)] for k, v in by.items()},
        P_cert_correct_raw_keyed=[min(r["raw_order_diagnostic_N8192"]["P_cert_correct"] for r in keyed),
                                  max(r["raw_order_diagnostic_N8192"]["P_cert_correct"] for r in keyed)],
        false_cert_raw=sum(r["raw_order_diagnostic_N8192"]["false_cert"] for r in keyed))
    res["s0_validate"] = dict(
        rule_crosscheck=s0["A_rule_crosscheck"],
        exact_vs_dmsim=s0["B_exact_vs_dmsim"],
        aer_construction=s0["C_aer_validation"])

    # verdict
    c_cov = (len(by.get("target", [])) >= 3 and len(by.get("kat", [])) == 2 and len(kf) == 1 and res["shots_min"] >= 1_000_000)
    c_tvd = res["tvd"]["bonferroni_min_p_null"] >= 0.01 and res["tvd"]["fisher_chi2_p"] >= 0.01
    c_eta = res["eta"]["max_abs_diff_targets_kats"] <= TOL_ETA
    c_camp = (res["P_cert"]["campaign_N8192"]["max_abs_dP_paired"] <= TOL_P and
              res["P_cert"]["campaign_N8192"]["max_abs_dP_direct"] <= TOL_P and
              (not kf or (res["KF"]["max_abs_dP_stop_paired"] <= TOL_P and res["KF"]["max_abs_dP_stop_direct"] <= TOL_P)))
    st = res["P_cert"]["steep_region"]
    c_steep = (st["n_points"] > 0 and st["max_abs_dP_paired"] <= TOL_P and
               (st["max_abs_dP_direct"] <= TOL_P or res["P_cert"]["direct_vs_dmsim_fisher"]["steep_bonferroni_min_p"] >= 0.01))
    c_false = (res["P_cert"]["false_certifications"]["paired_aer"] == 0 and res["P_cert"]["false_certifications"]["direct"] == 0)
    res["checks"] = dict(coverage=c_cov, tvd_consistent_with_multinomial=c_tvd, eta_within_0_005=c_eta,
                         dP_campaign_N_within_0_05=c_camp, dP_steep_region_within_0_05=c_steep, no_false_certification=c_false)
    res["verdict"] = "MET" if all(res["checks"].values()) else "NOT MET"
    json.dump(res, open(os.path.join(HERE, "results.json"), "w"), indent=1, default=float)
    print(json.dumps(res["checks"]), res["verdict"])


if __name__ == "__main__":
    main()
