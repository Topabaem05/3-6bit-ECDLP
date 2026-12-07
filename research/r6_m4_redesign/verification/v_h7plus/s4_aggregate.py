"""s4_aggregate -- V-H7+ verdict tables: out/s2/config/*.json, out/s2/point/*.json, out/s3_prejob.json,
out/s0_validate.json, out/p0_pilot.json -> results.json (labels role_k<key> only; no file ID anywhere).
Usage: python -I s4_aggregate.py
"""
import glob
import json
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hplib as L  # noqa: E402

TOL_ETA, TOL_P, TARGET_MC = 0.005, 0.05, 0.01


def loadall(pat):
    return [json.load(open(p)) for p in sorted(glob.glob(pat))]


def main():
    res = dict(part="V-H7+ (producer)", criterion="MILESTONE_H H7 at high resolution: Aer (own circuits) vs dmsim, "
               "H-direct / T5 / (4,4), K-median, K-layered, K-median-x1.5; |d eta| <= 0.005, |dP(cert)| <= 0.05 at "
               "the campaign N and in the steep region (dmsim P in [0.2, 0.9]); + calibration pre-job circuits")
    res["inputs_sha256"] = {k: L.sha256_file(os.path.join(L.ROOT, k)) for k in (
        "w8_hdirect/out/laws_dmsim.npz", "w8_hdirect/qasm/manifest.json", "w9_rules3/prereg_rule_s_v3.json",
        "w9_rules3/rule_s_v3.py", "w13_campaign_v4_1/campaign_v4_1.json", "w13_campaign_v4_1/protocol/kfg_v41.py",
        "w13_campaign_v4_1/protocol/prejob_v41.py", "kf_gap/physics/physlib.py",
        "verification/v_eval3/out/e8_h7_aer.json", "verification/v_eval3_parts/H7/h7lib.py")}
    res["own_code_sha256"] = {os.path.basename(p): L.sha256_file(p) for p in sorted(
        glob.glob(os.path.join(L.HERE, "*.py")) + [os.path.join(L.HERE, "vendor", "h7lib.py")])}
    s0p = os.path.join(L.OUT, "s0_validate.json")
    res["s0_validate"] = json.load(open(s0p)) if os.path.exists(s0p) else None
    s5 = sorted(glob.glob(os.path.join(L.OUT, "s5_check*.json")))
    res["s5_check"] = {os.path.basename(f): json.load(open(f)) for f in s5} or None
    if s5:
        pts5 = [p for f in s5 for p in json.load(open(f))["points"]]
        st = sum(p["chi2_stat"] for p in pts5)
        df = sum(p["chi2_df"] for p in pts5)
        from scipy.stats import chi2 as _C2
        res["s5_combined"] = dict(n_points=len(pts5), draws=int(sum(p["R"] for p in pts5)), chi2=st, df=df,
                                  ratio_obs_to_pred_pooled=math.sqrt(st / df),
                                  ratio_ci95=[math.sqrt(st / _C2.ppf(0.975, df)), math.sqrt(st / _C2.ppf(0.025, df))],
                                  p_two_sided=float(2 * min(_C2.cdf(st, df), _C2.sf(st, df))))
    s6 = os.path.join(L.OUT, "s6_replicate.json")
    res["s6_replicate"] = json.load(open(s6)) if os.path.exists(s6) else None
    s8 = os.path.join(L.OUT, "s8_prejob_replicate.json")
    res["s8_prejob_replicate"] = json.load(open(s8)) if os.path.exists(s8) else None
    pp = os.path.join(L.OUT, "p0_pilot.json")
    res["p0_pilot"] = json.load(open(pp)) if os.path.exists(pp) else None
    pl = os.path.join(L.HERE, "logs", "p0_pilot.log")
    res["p0_pilot_log"] = open(pl).read().splitlines() if os.path.exists(pl) else None

    # ---------------- configs
    cfg = loadall(os.path.join(L.OUT, "s2", "config", "*.json"))
    keyed = [c for c in cfg if c["role"] != "kf"]
    kf = [c for c in cfg if c["role"] == "kf"]
    from scipy.stats import chi2 as C2, kstest
    if cfg:
        pn = np.array([c["tvd"]["p_null"] for c in cfg])
        pc = np.array([c["tvd"]["p_chi2"] for c in cfg])
        ph = np.array([c["tvd"]["chunk_homogeneity_p"] for c in cfg])
        res["configs"] = dict(
            n=len(cfg), n_keyed=len(keyed), n_kf=len(kf),
            aer_shots_min=min(c["aer_shots"] for c in cfg), aer_shots_max=max(c["aer_shots"] for c in cfg),
            aer_shots_total=int(sum(c["aer_shots"] for c in cfg)),
            own_exact_vs_dmsim_max_abs=max(c["own_exact_vs_dmsim_max_abs"] for c in cfg),
            tvd=dict(max_ratio_to_null_q99=max(c["tvd"]["ratio_to_q99"] for c in cfg),
                     n_above_q99=int(sum(c["tvd"]["ratio_to_q99"] > 1 for c in cfg)),
                     min_p_null=float(pn.min()), bonferroni_min_p_null=float(min(1, pn.min() * len(pn))),
                     min_p_chi2=float(pc.min()), bonferroni_min_p_chi2=float(min(1, pc.min() * len(pc))),
                     fisher_chi2_p=float(C2.sf(-2 * np.log(pc).sum(), 2 * len(pc))),
                     ks_uniform_p_chi2=float(kstest(pc, "uniform").pvalue),
                     min_chunk_homogeneity_p=float(ph.min()),
                     bonferroni_min_chunk_homogeneity_p=float(min(1, ph.min() * len(ph))),
                     fisher_chunk_homogeneity_p=float(C2.sf(-2 * np.log(ph).sum(), 2 * len(ph)))),
            eta=dict(max_abs_d_eta=max(abs(c["eta"]["d_eta"]) for c in keyed),
                     max_abs_d_eta_bias_corrected=max(abs(c["eta"]["d_eta_bias_corrected"]) for c in keyed),
                     max_abs_ci95_bound=max(max(abs(x) for x in c["eta"]["ci95"]) for c in keyed),
                     max_pseudo_sd=max(c["eta"]["pseudo_sd"] for c in keyed),
                     max_abs_z=max(abs(c["eta"]["z"]) for c in keyed),
                     n_abs_z_gt_1_96=int(sum(abs(c["eta"]["z"]) > 1.96 for c in keyed)),
                     blind_key_ok=f"{sum(c['eta']['blind_key_dmsim_ok'] and c['eta']['blind_key_aer_ok'] for c in keyed)}"
                                  f"/{len(keyed)}"),
            campaign_N8192=dict(
                P_dmsim_min=min(c["campaign_N8192"]["P_cert_dmsim"] for c in keyed),
                P_aer_rs_min=min(c["campaign_N8192"]["P_cert_aer_rs"] for c in keyed),
                P_aer_direct_min=min(c["campaign_N8192"]["P_cert_aer_direct"] for c in keyed),
                max_abs_dP_rs=max(abs(c["campaign_N8192"]["dP_rs"]) for c in keyed),
                max_abs_dP_direct=max(abs(c["campaign_N8192"]["dP_direct"]) for c in keyed),
                max_abs_newcombe_bound=max(max(abs(x) for x in c["campaign_N8192"]["dP_direct_newcombe95"])
                                           for c in keyed),
                direct_tables_per_config=min(c["campaign_N8192"]["T_direct"] for c in keyed),
                false_cert=int(sum(c["campaign_N8192"][f"false_cert_{t}"] for c in keyed
                                   for t in ("dmsim", "aer_rs", "aer_direct")))),
            per_config=[dict(setting=c["setting"], label=c["label"], shots=c["aer_shots"],
                             tvd_ratio=round(c["tvd"]["ratio_to_q99"], 4), p_null=round(c["tvd"]["p_null"], 4),
                             p_chi2=round(c["tvd"]["p_chi2"], 4), p_hom=round(c["tvd"]["chunk_homogeneity_p"], 4),
                             **({k: c["eta"][k] for k in ("eta_star", "eta_hat", "d_eta", "d_eta_bias_corrected",
                                                          "ci95", "z")} if c["role"] != "kf" else {}))
                        for c in sorted(cfg, key=lambda c: (L.H7_SETTINGS.index(c["setting"]), c["label"]))])
        if kf:
            res["KF"] = {c["setting"]: c["campaign_N8192"] | dict(mi_dmsim=c["eta"]["mi_dmsim"], mi_aer=c["eta"]["mi_aer"],
                                                                   mi_aer_expected_bias=c["eta"]["mi_aer_expected_bias"])
                         for c in kf}

    # ---------------- points
    pts = loadall(os.path.join(L.OUT, "s2", "point", "*.json"))
    if pts:
        rows = []
        for p in pts:
            rs, di = p["resampled"], p["direct"]
            lo, hi = rs["ci95"]
            rows.append(dict(setting=p["setting"], label=p["label"], N=p["N"], set=p["set"], P_dmsim=p["P_dmsim"],
                             in_steep=L.STEEP[0] <= p["P_dmsim"] <= L.STEEP[1], aer_shots=p["aer_shots"],
                             P_aer_rs=rs["P_aer"], dP_rs=rs["dP"], sd_shot_delta=rs["shot_sd_delta"],
                             bias2=rs.get("finite_M_bias_2nd_order"),
                             se_table=rs["paired_table_se"], se_total=rs["se_total"], ci95_rs=rs["ci95"],
                             halfwidth_rs=(hi - lo) / 2, max_abs_bound_rs=max(abs(lo), abs(hi)), z_rs=rs["z_vs_null"],
                             p_rs=rs["p_vs_null"], T_direct=di["T"], P_aer_direct=di["P_aer"], dP_direct=di["dP"],
                             ci95_direct=di["newcombe95"],
                             halfwidth_direct=(di["newcombe95"][1] - di["newcombe95"][0]) / 2,
                             max_abs_bound_direct=max(abs(x) for x in di["newcombe95"]), fisher_p_direct=di["fisher_p"],
                             false_cert=p["false_cert"]["dmsim"] + p["false_cert"]["aer_rs"] + p["false_cert"]["pseudo"]
                             + di["false_cert"], producer_tables=di["producer_rule_tables"],
                             producer_mismatch=di["producer_rule_mismatch"], calibration=p["calibration_point"],
                             **({k: rs[k] for k in ("pseudo_R", "pseudo_dP", "pseudo_bias", "pseudo_sd",
                                                    "pseudo_paired_se")} if p["calibration_point"] else {})))
        rows.sort(key=lambda r: (L.H7_SETTINGS.index(r["setting"]), r["N"], r["label"]))
        st = [r for r in rows if r["set"] == "steep57"]
        bi = [r for r in rows if r["set"] == "boundary_in"]
        allp = st + bi

        def summ(rr):
            if not rr:
                return None
            zs = np.array([r["z_rs"] for r in rr])
            ps = np.array([r["p_rs"] for r in rr])
            pf = np.array([r["fisher_p_direct"] for r in rr])
            return dict(
                n=len(rr), max_abs_dP_rs=max(abs(r["dP_rs"]) for r in rr),
                mean_abs_dP_rs=float(np.mean([abs(r["dP_rs"]) for r in rr])),
                max_abs_ci95_bound_rs=max(r["max_abs_bound_rs"] for r in rr),
                max_halfwidth_rs=max(r["halfwidth_rs"] for r in rr),
                median_halfwidth_rs=float(np.median([r["halfwidth_rs"] for r in rr])),
                n_halfwidth_rs_below_0_01=int(sum(r["halfwidth_rs"] < TARGET_MC for r in rr)),
                max_sd_shot_delta=max(r["sd_shot_delta"] for r in rr), max_se_table=max(r["se_table"] for r in rr),
                max_se_total=max(r["se_total"] for r in rr),
                max_abs_bias2=max(abs(r["bias2"]) for r in rr if r["bias2"] is not None),
                n_ci_rs_excludes_0=int(sum(r["ci95_rs"][0] > 0 or r["ci95_rs"][1] < 0 for r in rr)),
                max_abs_z_rs=float(np.abs(zs).max()), min_p_rs=float(ps.min()),
                bonferroni_min_p_rs=float(min(1, ps.min() * len(ps))),
                sum_z2=float((zs ** 2).sum()), sum_z2_chi2_p=float(C2.sf((zs ** 2).sum(), len(zs))),
                mean_z_rs=float(zs.mean()), n_z_positive=int((zs > 0).sum()),
                max_abs_dP_direct=max(abs(r["dP_direct"]) for r in rr),
                max_abs_ci95_bound_direct=max(r["max_abs_bound_direct"] for r in rr),
                max_halfwidth_direct=max(r["halfwidth_direct"] for r in rr),
                min_T_direct=min(r["T_direct"] for r in rr),
                min_fisher_p_direct=float(pf.min()), bonferroni_min_fisher_p_direct=float(min(1, pf.min() * len(pf))),
                n_fisher_p_below_0_05=int((pf < 0.05).sum()),
                false_cert=int(sum(r["false_cert"] for r in rr)),
                producer_rule_tables=int(sum(r["producer_tables"] for r in rr)),
                producer_rule_mismatch=int(sum(r["producer_mismatch"] for r in rr)),
                n_in_steep_at_20000=int(sum(r["in_steep"] for r in rr)))
        cal = [r for r in rows if r["calibration"]]
        # KAT k and target k are the same circuit (s0 B): two independent Aer runs of one law at the same (setting, N)
        rk = {(r["setting"], r["label"], r["N"]): r for r in rows}
        pairs = []
        for (s_, l_, n_), a in rk.items():
            if l_.startswith("kat_"):
                b = rk.get((s_, "target_" + l_.split("_")[1], n_))
                if b:
                    d_ = a["dP_rs"] - b["dP_rs"]
                    se_ = math.sqrt(a["se_total"] ** 2 + b["se_total"] ** 2)
                    pairs.append(dict(setting=s_, key=int(l_.split("_k")[1]), N=n_, dP_kat=a["dP_rs"], dP_target=b["dP_rs"],
                                      diff=d_, z=d_ / se_))
        zp = np.array([q["z"] for q in pairs]) if pairs else np.zeros(0)
        res["points"] = dict(T=pts[0]["T"], steep57=summ(st), boundary_in=summ(bi), all=summ(allp), rows=rows)
        res["points"]["by_setting"] = {s: summ([r for r in allp if r["setting"] == s]) for s in L.H7_SETTINGS}
        res["points"]["kat_target_same_circuit_pairs"] = dict(
            n=len(pairs), sum_z2=float((zp ** 2).sum()), p=float(C2.sf((zp ** 2).sum(), len(zp))) if len(zp) else None,
            max_abs_z=float(np.abs(zp).max()) if len(zp) else None, pairs=pairs)
        res["points"]["calibration"] = [dict(
            setting=r["setting"], label=r["label"], N=r["N"], R=r["pseudo_R"], pseudo_bias=r["pseudo_bias"],
            pseudo_bias_se=r["pseudo_sd"] / math.sqrt(r["pseudo_R"]), pseudo_sd=r["pseudo_sd"],
            predicted_pseudo_sd=math.sqrt(r["sd_shot_delta"] ** 2 + float(np.mean(np.square(r["pseudo_paired_se"])))),
            sd_shot_delta=r["sd_shot_delta"]) for r in cal]

    # ---------------- prejob
    pj = os.path.join(L.OUT, "s3_prejob.json")
    if os.path.exists(pj):
        d = json.load(open(pj))
        cf = d["configs"]
        tv = np.array([v["tvd_p_null"] for v in cf.values()])
        pc = np.array([v["p_chi2"] for v in cf.values()])
        rz = [(k, r, v2) for k, v in cf.items() for r, v2 in v["rules"].items()]
        res["prejob"] = dict(
            n_configs=len(cf), aer_shots_min=min(v["aer_shots"] for v in cf.values()),
            tvd_max_ratio=max(v["tvd_ratio_to_q99"] for v in cf.values()),
            tvd_n_above_q99=int(sum(v["tvd_ratio_to_q99"] > 1 for v in cf.values())),
            tvd_min_p=float(tv.min()), tvd_bonferroni_min_p=float(min(1, tv.min() * len(tv))),
            chi2_min_p=float(pc.min()), chi2_bonferroni_min_p=float(min(1, pc.min() * len(pc))),
            chi2_fisher_p=float(C2.sf(-2 * np.log(np.maximum(pc, 1e-300)).sum(), 2 * len(pc))),
            modal_ok=f"{sum(v['modal_ok'] for v in cf.values())}/{len(cf)}",
            direct_modal_fail=int(sum(v["direct_modal_fail"] for v in cf.values())),
            rule_stats=dict(max_abs_z_mean=max(abs(v2["z_mean"]) for _, _, v2 in rz),
                            n_abs_z_gt_1_96=int(sum(abs(v2["z_mean"]) > 1.96 for _, _, v2 in rz)), n=len(rz),
                            max_abs_d_P_exceed=max(abs(v2["d_P_exceed"]) for _, _, v2 in rz),
                            sum_z2_mean=float(sum(v2["z_mean"] ** 2 for _, _, v2 in rz)),
                            sum_z2_mean_p=float(C2.sf(sum(v2["z_mean"] ** 2 for _, _, v2 in rz), len(rz))),
                            n_P_exceed_exact_above_1e_9=int(sum(v2["P_exceed_exact"] > 1e-9 for _, _, v2 in rz)),
                            note_P_exceed="coverage counted only where P_exceed(exact) > 1e-9; below that both values "
                                          "are at the floating-point floor of 1 - sum(pmf)",
                            n_P_exceed_exact_outside_aer_boot95=int(sum(
                                not (v2["P_exceed_aer_boot95"][0] <= v2["P_exceed_exact"] <= v2["P_exceed_aer_boot95"][1])
                                for _, _, v2 in rz if v2["P_exceed_exact"] > 1e-9)),
                            n_P_exceed_aer_outside_null95=int(sum(
                                not (v2["P_exceed_null95_under_exact"][0] <= v2["P_exceed_aer"] <=
                                     v2["P_exceed_null95_under_exact"][1]) for _, _, v2 in rz
                                if v2["P_exceed_exact"] > 1e-9))),
            corner_rules={k: {r: dict(P_exceed_aer=v2["P_exceed_aer"], P_exceed_exact=v2["P_exceed_exact"],
                                      boot95=v2["P_exceed_aer_boot95"], z_mean=v2["z_mean"],
                                      direct_exceed=v2["direct_exceed"], direct_expected=v2["direct_expected"],
                                      direct_prejobs=cf[k]["direct_prejobs"]) for r, v2 in cf[k]["rules"].items()}
                          for k in cf if k.startswith("corner|")},
            P_dns_rules=d["P_dns_rules"], threshold_rederivation=d["threshold_rederivation"],
            negative_controls={k: dict(what=v["what_is_wrong"], tvd_ratio=v["tvd_ratio_to_q99"], p_null=v["tvd_p_null"],
                                       p_chi2=v["p_chi2"], rules={r: dict(z_mean=v2["z_mean"], d_P_exceed=v2["d_P_exceed"])
                                                                  for r, v2 in v["rules"].items()})
                               for k, v in d["negative_controls"].items()},
            report_only_max_abs_diff={k2: max(abs((v["report_aer"].get(k2) or 0) - (v["report_exact"].get(k2) or 0))
                                              for v in cf.values() if k2 in v["report_aer"])
                                      for k2 in sorted({k3 for v in cf.values() for k3 in v["report_aer"]})},
            physlib_sha256=d["physlib_sha256"])

    # ---------------- verdict
    chk = {}
    if cfg:
        c = res["configs"]
        chk["eta_ci_within_0_005"] = c["eta"]["max_abs_ci95_bound"] <= TOL_ETA
        chk["campaign_N_dP_within_0_05"] = (c["campaign_N8192"]["max_abs_dP_rs"] <= TOL_P and
                                            c["campaign_N8192"]["max_abs_newcombe_bound"] <= TOL_P)
        chk["aer_law_consistent_with_dmsim_tvd"] = (c["tvd"]["bonferroni_min_p_null"] >= 0.01 and
                                                    c["tvd"]["fisher_chi2_p"] >= 0.01)
        if kf:
            chk["kf_no_alarm_difference"] = all(abs(v["P_stop_rule_s_aer_direct"] - v["P_stop_rule_s_dmsim"]) <= TOL_P and
                                                abs(v["P_kfg_alarm_aer_direct"] - v["P_kfg_alarm_dmsim"]) <= TOL_P
                                                for v in res["KF"].values())
    if pts and res["points"]["all"]:
        a = res["points"]["all"]
        chk["steep_dP_ci_within_0_05"] = a["max_abs_ci95_bound_rs"] <= TOL_P
        chk["steep_mc_halfwidth_below_0_01"] = a["max_halfwidth_rs"] < TARGET_MC
        chk["steep_direct_ci_within_0_05"] = a["max_abs_ci95_bound_direct"] <= TOL_P
        chk["no_false_certification"] = a["false_cert"] == 0
    res["checks"] = chk
    res["verdict_H7_high_res"] = "MET" if chk and all(v for k, v in chk.items()
                                                      if k != "steep_mc_halfwidth_below_0_01") else "NOT MET / INCOMPLETE"
    L.dumpj(res, os.path.join(L.HERE, "results.json"))
    print(json.dumps(chk), res["verdict_H7_high_res"])


if __name__ == "__main__":
    main()
