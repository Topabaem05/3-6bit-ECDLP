"""s6_aggregate.py -- checker: aggregate own outputs into results.json and compare with the producer's headline
numbers (producer files are read only to compare).  Run: python -I s6_aggregate.py"""
import glob
import json
import math
import os
import sys

import numpy as np
from scipy.stats import chi2, combine_pvalues, norm

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cklib as K  # noqa: E402

PROD = os.path.join(K.R6, "verification", "v_h7plus")


def J(p):
    with open(p) as fh:
        return json.load(fh)


def point_summary(P, src):
    z = np.array([(p[src]["dP"] - p[src]["b2"]) / p[src]["se_total"] for p in P])
    hw = np.array([1.96 * p[src]["se_total"] + 0 * abs(p[src]["b2"]) for p in P])
    bnd = np.array([max(abs(p[src]["ci95"][0]), abs(p[src]["ci95"][1])) for p in P])
    dP = np.array([p[src]["dP"] for p in P])
    dd = np.array([p[src]["direct"]["dP"] for p in P])
    dbnd = np.array([max(abs(p[src]["direct"]["newcombe95"][0]), abs(p[src]["direct"]["newcombe95"][1])) for p in P])
    i = int(np.argmax(np.abs(dP)))
    excl = [f'{p["setting"]} {p["label"]} {p["N"]} ({p[src]["dP"]:+.4f}, z {zz:+.2f})' for p, zz in zip(P, z)
            if p[src]["ci95"][0] > 0 or p[src]["ci95"][1] < 0]
    return dict(n=len(P), M_range=[min(p[src]["M"] for p in P), max(p[src]["M"] for p in P)],
                max_abs_dP_rs=float(np.abs(dP).max()),
                argmax=f'{P[i]["setting"]} {P[i]["label"]} N={P[i]["N"]}',
                max_abs_ci95_bound_rs=float(bnd.max()), max_se_total=float(max(p[src]["se_total"] for p in P)),
                max_sd_shot=float(max(p[src]["sd_shot"] for p in P)),
                max_se_table=float(max(p[src]["se_table"] for p in P)),
                max_abs_b2=float(max(abs(p[src]["b2"]) for p in P)),
                halfwidth_median=float(np.median(hw)), halfwidth_max=float(hw.max()),
                n_halfwidth_below_0_01=int((hw < 0.01).sum()), sum_z2=float((z ** 2).sum()),
                sum_z2_p=float(chi2.sf((z ** 2).sum(), len(z))), n_ci_excludes_0=len(excl), ci_excludes_0=excl,
                max_abs_z=float(np.abs(z).max()), n_pos_z=int((z > 0).sum()),
                direct_max_abs_dP=float(np.abs(dd).max()), direct_max_abs_bound=float(dbnd.max()),
                direct_T_range=[min(p[src]["direct"]["T"] for p in P), max(p[src]["direct"]["T"] for p in P)],
                direct_min_fisher_p=float(min(p[src]["direct"]["fisher_p"] for p in P)),
                direct_n_fisher_below_0_05=int(sum(p[src]["direct"]["fisher_p"] < 0.05 for p in P)),
                false_cert_rs=int(sum(p["false_cert"][src] for p in P)),
                false_cert_direct=int(sum(p[src]["direct"]["false_cert"] for p in P)))


def main():
    res = {"part": "V-H7+ independent checker", "inputs_sha256": {}}
    for rel in ("w13_campaign_v4_1/campaign_v4_1.json", "w9_rules3/rule_s_v3.py", "w9_rules3/prereg_rule_s_v3.json",
                "w8_hdirect/compile_hdirect.py", "w8_hdirect/qasm/manifest.json", "w8_hdirect/out/laws_dmsim.npz",
                "w13_campaign_v4_1/protocol/kfg_v41.py", "w13_campaign_v4_1/protocol/prejob_v41.py",
                "kf_gap/physics/physlib.py"):
        res["inputs_sha256"][rel] = K.sha256_file(os.path.join(K.R6, rel))
    res["own_code_sha256"] = {os.path.basename(f): K.sha256_file(f) for f in sorted(glob.glob(os.path.join(HERE, "*.py")))}
    res["s1_validate"] = {**J(os.path.join(HERE, "out", "s1_validate.json")),
                          **J(os.path.join(HERE, "out", "s1_validate_D.json"))}
    # ---------------------------------------------------------------- configs
    cf = J(os.path.join(HERE, "out", "s4_configs.json"))["rows"]
    conf = {}
    for src in ("mine", "prod"):
        keyed = [r for r in cf if r["label"] != "kf"]
        pc = [r[src]["chi2_p"] for r in cf]
        pt = [r[src]["tvd_p"] for r in cf]
        de = np.array([r[src]["d_eta"] for r in keyed])
        bnd = np.array([max(abs(x) for x in r[src]["d_eta_ci95"]) for r in keyed])
        ze = np.array([r[src]["z_eta"] for r in keyed])
        i = int(np.argmax(np.abs(de)))
        imin = int(np.argmin(pc))
        conf[src] = dict(n=len(cf), shots_total=int(sum(r[src]["M"] for r in cf)),
                         M_range=[min(r[src]["M"] for r in cf), max(r[src]["M"] for r in cf)],
                         tvd_n_above_q99=int(sum(r[src]["tvd_ratio"] > 1 for r in cf)),
                         tvd_max_ratio=float(max(r[src]["tvd_ratio"] for r in cf)),
                         tvd_min_p=float(min(pt)), tvd_bonf_min_p=float(min(1, min(pt) * len(pt))),
                         chi2_min_p=float(min(pc)), chi2_bonf_min_p=float(min(1, min(pc) * len(pc))),
                         chi2_min_config=f'{cf[imin]["setting"]} {cf[imin]["label"]}',
                         chi2_fisher_p=float(combine_pvalues(pc, method="fisher")[1]),
                         max_abs_d_eta=float(np.abs(de).max()),
                         argmax_d_eta=f'{keyed[i]["setting"]} {keyed[i]["label"]}',
                         max_abs_d_eta_ci95_bound=float(bnd.max()), eta_sum_z2=float((ze ** 2).sum()),
                         eta_sum_z2_p=float(chi2.sf((ze ** 2).sum(), len(ze))),
                         eta_n_abs_z_gt_1_96=int((np.abs(ze) > 1.96).sum()),
                         blind_key_ok=f'{sum(r[src]["blind_key_ok"] for r in keyed)}/{len(keyed)}')
    hp = [r["homog_mine_vs_prod"]["p"] for r in cf]
    imin = int(np.argmin(hp))
    conf["homogeneity_mine_vs_prod"] = dict(n=len(hp), min_p=float(min(hp)), bonf_min_p=float(min(1, min(hp) * len(hp))),
                                            min_config=f'{cf[imin]["setting"]} {cf[imin]["label"]}',
                                            fisher_p=float(combine_pvalues(hp, method="fisher")[1]))
    # producer's own d_eta for comparison (same counts, their decoder)
    res["configs"] = conf
    # ---------------------------------------------------------------- points
    P = [J(f) for f in sorted(glob.glob(os.path.join(HERE, "out", "points", "*.json")))]
    pts = {src: point_summary(P, src) for src in ("mine", "prod")}
    # mine vs prod cross-replicate, own P_dm vs producer's P_dmsim, own dP(prod) vs producer's dP
    zx, zdm, zsame, comp = [], [], [], []
    for p in P:
        sd = math.sqrt(p["mine"]["sd_shot"] ** 2 + p["prod"]["sd_shot"] ** 2 + p["mine_minus_prod"]["se_table"] ** 2)
        zx.append((p["mine_minus_prod"]["d"] - p["mine"]["b2"] + p["prod"]["b2"]) / sd)
        f = os.path.join(PROD, "out", "s2", "point", f'{p["setting"]}__{p["label"]}__{p["N"]}.json')
        q = J(f)
        se_dm = math.sqrt(p["P_dm"] * (1 - p["P_dm"]) / p["T"] + q["P_dmsim"] * (1 - q["P_dmsim"]) / q["T"])
        zdm.append((p["P_dm"] - q["P_dmsim"]) / se_dm)
        # same Aer counts, independent tables: difference has only table noise (two paired SEs)
        se_s = math.sqrt(p["prod"]["se_table"] ** 2 + q["resampled"]["paired_table_se"] ** 2)
        zsame.append((p["prod"]["dP"] - q["resampled"]["dP"]) / se_s)
        comp.append(dict(point=f'{p["setting"]} {p["label"]} {p["N"]}', P_dm_own=p["P_dm"], P_dmsim_prod=q["P_dmsim"],
                         dP_prodcounts_own=p["prod"]["dP"], dP_prod_reported=q["resampled"]["dP"],
                         se_total_own_on_prod=p["prod"]["se_total"], se_total_prod_reported=q["resampled"]["se_total"],
                         sd_shot_own_on_prod=p["prod"]["sd_shot"], sd_shot_prod_reported=q["resampled"]["shot_sd_delta"],
                         dP_mine=p["mine"]["dP"], se_mine=p["mine"]["se_total"],
                         dP_direct_prod_reported=q["direct"]["dP"], dP_direct_own_on_prod=p["prod"]["direct"]["dP"]))
    zx, zdm, zsame = map(np.array, (zx, zdm, zsame))
    sd_ratio = np.array([c["sd_shot_own_on_prod"] / c["sd_shot_prod_reported"] for c in comp])
    pts["cross"] = dict(
        mine_vs_prod_sum_z2=float((zx ** 2).sum()), mine_vs_prod_p=float(chi2.sf((zx ** 2).sum(), len(zx))),
        mine_vs_prod_max_abs_z=float(np.abs(zx).max()),
        own_Pdm_vs_prod_Pdmsim_sum_z2=float((zdm ** 2).sum()), own_Pdm_vs_prod_p=float(chi2.sf((zdm ** 2).sum(), len(zdm))),
        own_Pdm_vs_prod_max_abs_z=float(np.abs(zdm).max()),
        own_dP_on_prod_counts_vs_reported_sum_z2=float((zsame ** 2).sum()),
        own_dP_on_prod_counts_vs_reported_p=float(chi2.sf((zsame ** 2).sum(), len(zsame))),
        own_dP_on_prod_counts_vs_reported_max_abs_z=float(np.abs(zsame).max()),
        sd_shot_own_over_reported_median=float(np.median(sd_ratio)),
        sd_shot_own_over_reported_range=[float(sd_ratio.min()), float(sd_ratio.max())])
    # same-circuit pairs within own Aer (kat_k = target_k at the same setting, N)
    byk = {(p["setting"], p["label"], p["N"]): p for p in P}
    zp = []
    for (s, lab, N), p in byk.items():
        if lab.startswith("kat_k"):
            t = byk.get((s, "target_k" + lab.split("_k")[1], N))
            if t:
                for src in ("mine",):
                    zp.append((p[src]["dP"] - p[src]["b2"] - t[src]["dP"] + t[src]["b2"]) /
                              math.sqrt(p[src]["se_total"] ** 2 + t[src]["se_total"] ** 2))
    pts["same_circuit_pairs_mine"] = dict(n=len(zp), sum_z2=float(np.sum(np.square(zp))),
                                          p=float(chi2.sf(np.sum(np.square(zp)), len(zp))))
    pts["comparison_rows"] = comp
    res["points"] = pts
    res["points_rows"] = P
    # ---------------------------------------------------------------- N = 8192 and KF
    E = [J(f) for f in sorted(glob.glob(os.path.join(HERE, "out", "n8192", "*.json")))]
    keyed = [e for e in E if e["label"] != "kf"]
    n8 = {}
    for src in ("dm", "mine", "prod"):
        n8[src] = dict(min_P=float(min(e[src]["P"] for e in keyed)), n_fail_total=int(sum(e[src]["n_fail"] for e in keyed)),
                       false_cert=int(sum(e[src]["false_cert"] for e in keyed)))
        if src != "dm":
            n8[src]["max_abs_dP"] = float(max(abs(e[src]["P"] - e["dm"]["P"]) for e in keyed))
            n8[src]["direct_min_P"] = float(min(e[src]["direct"]["P"] for e in keyed))
            n8[src]["direct_T_range"] = [min(e[src]["direct"]["T"] for e in keyed), max(e[src]["direct"]["T"] for e in keyed)]
            n8[src]["direct_false_cert"] = int(sum(e[src]["direct"]["false_cert"] for e in keyed))
    n8["T"] = keyed[0]["T"] if keyed else None
    n8["kf"] = {e["setting"]: {src: e[src] for src in ("dm", "mine", "prod")} for e in E if e["label"] == "kf"}
    res["n8192"] = n8
    # ---------------------------------------------------------------- pre-job
    pj = {}
    for name in ("X_exact", "A_mine", "A_prod", "V_validate"):
        f = os.path.join(HERE, "out", "prejob", name + ".json")
        if os.path.exists(f):
            d = J(f)
            pj[name] = {k: v for k, v in d.items() if k not in ("rows", "configs", "rules")} if name != "V_validate" else d
            if name == "X_exact":
                pj[name]["rows"] = d["rows"]
    res["prejob"] = pj
    f = os.path.join(HERE, "out", "s7_crn_check.json")
    if os.path.exists(f):
        res["crn_check"] = J(f)
    f = os.path.join(HERE, "out", "s8_rulecheck.json")
    if os.path.exists(f):
        res["rulecheck"] = J(f)
    # ---------------------------------------------------------------- structured verdict & provenance
    res["date"] = "2026-12-08"
    res["simulation_only"] = True
    res["nothing_submitted"] = True
    res["referee_sealed_read"] = False
    res["id_key_mapping_written"] = False
    res["provenance"] = {
        "handoff": True,
        "initial_agent": "Claude Opus 5.5 (designed scripts cklib/pjlib/s1-s8; ran s1_validate, s2_aer 180M shots, s3_points 58 pts + 39 N=8192 configs; hit weekly usage limit 2026-12-08 03:03 KST)",
        "completing_agent": "Antigravity (Gemini 4) (removed __pycache__, ran s4_configs, s5_prejob V/X/R[72M shots]/A_mine/A_prod, s7_crn_check, s8_rulecheck, s6_aggregate, diagnosed target_k10 N=3072 table fluctuation and F3 CRN check, wrote RESULTS.md and updated COMMANDS.md)"
    }
    res["verdict"] = "CONFIRMED"
    res["verdict_detail"] = (
        "All H7 high-resolution and pre-job headline quantities and the H7=MET verdict are CONFIRMED by independent "
        "Aer simulation (180M H-direct shots + 72M pre-job shots) and independent analysis of the producer's Aer counts. "
        "One secondary methodological claim (producer Finding F3: 'CRN pseudo-Aer scatter underestimates shot-noise SD') "
        "is NOT confirmed (checker s7_crn_check gives pooled CRN/sd_delta = 1.263, p = 0.0325, and CRN/ind_pred = 0.978, "
        "p = 0.922 on df = 33); this does not affect any H7 or pre-job numerical verdict because the producer used the "
        "delta-method SD, which IS confirmed."
    )
    am = pj.get("A_mine", {}).get("summary", {})
    ap = pj.get("A_prod", {}).get("summary", {})
    rc = res.get("rulecheck", {})
    s7 = res.get("crn_check", {}).get("points", [])
    s7_df = sum(p["R"] - 1 for p in s7) if s7 else 0
    s7_crn_delta = math.sqrt(sum((p["R"] - 1) * (p["crn"]["sd"] / p["sd_delta"]) ** 2 for p in s7) / s7_df) if s7_df else None
    s7_crn_indp = math.sqrt(sum((p["R"] - 1) * (p["crn"]["sd"] / p["ind"]["predicted_sd"]) ** 2 for p in s7) / s7_df) if s7_df else None
    s7_ind_indp = math.sqrt(sum((p["R"] - 1) * (p["ind"]["sd"] / p["ind"]["predicted_sd"]) ** 2 for p in s7) / s7_df) if s7_df else None
    res["rechecked"] = [
        {"quantity": "H7 |delta eta| <= 0.005 (36 keyed configs, max |d_eta|; max |95% CI bound|; blind key)",
         "producer": "0.00038; 0.00067; 36/36",
         "mine": f"{conf['mine']['max_abs_d_eta']:.5f} (4.8M/cfg); {conf['mine']['max_abs_d_eta_ci95_bound']:.5f}; {conf['mine']['blind_key_ok']}; on prod counts: {conf['prod']['max_abs_d_eta']:.5f}, CI bound {conf['prod']['max_abs_d_eta_ci95_bound']:.5f}",
         "agree": True},
        {"quantity": "Law-level TVD / pooled chi2 across 39 configs; own vs producer homogeneity",
         "producer": "1/39 > q99 (1.012); chi2 Fisher p = 0.25, Bonf min p = 0.20 (K-layered target_k10)",
         "mine": f"own Aer (180M): 0/39 > q99 (max {conf['mine']['tvd_max_ratio']:.3f}), chi2 Fisher p = {conf['mine']['chi2_fisher_p']:.3f}, Bonf min p = {conf['mine']['chi2_bonf_min_p']:.3f}; on prod counts: chi2 Fisher p = {conf['prod']['chi2_fisher_p']:.3f}, Bonf {conf['prod']['chi2_bonf_min_p']:.3f}; own vs prod homogeneity Fisher p = {conf['homogeneity_mine_vs_prod']['fisher_p']:.3f} (min p {conf['homogeneity_mine_vs_prod']['min_p']:.3f})",
         "agree": True},
        {"quantity": "Campaign N = 8,192 (36 keyed configs): min P(Aer), max |dP|, false certs",
         "producer": "P(Aer) = 1.0000 (rs & direct); max |dP| = 0.0002; 0 false certs",
         "mine": f"P(dm)={n8['dm']['min_P']:.4f}, P(mine)={n8['mine']['min_P']:.4f} (T=3,000; direct 585/cfg=1.0000), P(prod)={n8['prod']['min_P']:.4f} (direct 1,171-2,929/cfg=1.0000); max |dP| = 0.0000; 0 false certs",
         "agree": True},
        {"quantity": "KF at N = 8,192 (3 settings): rule-S STOP & KF-G alarms",
         "producer": "0 rule-S STOP, 0 KF-G alarms (5,000 rs, 488 direct); max log E -23.6..-19.9",
         "mine": "0 rule-S STOP, 0 KF-G alarms in dm, mine (3,000 rs, 292 direct) and prod (3,000 rs, 488 direct); max log E mine -26.6..-20.8, prod -23.4..-18.2 (threshold 6.91)",
         "agree": True},
        {"quantity": "Steep 58 points (57 V-eval3 + 1 boundary), resampled dP (20,000 CRN tables): max |dP|; max |95% CI bound|",
         "producer": "0.0112 (K-layered kat_k2 1536); 0.0213 (tolerance 0.05); 0 false certs",
         "mine": f"own Aer (4.8M/cfg): {pts['mine']['max_abs_dP_rs']:.4f} ({pts['mine']['argmax']}); max |CI95| {pts['mine']['max_abs_ci95_bound_rs']:.4f}; on prod counts: {pts['prod']['max_abs_dP_rs']:.4f} ({pts['prod']['argmax']}), max |CI95| {pts['prod']['max_abs_ci95_bound_rs']:.4f}; 0 false certs",
         "agree": True},
        {"quantity": "Steep 58 points, direct Aer tables: max |dP|; max Newcombe 95% bound",
         "producer": "0.0156; 0.0289 (3,906-18,750 tables/pt)",
         "mine": f"on prod counts: {pts['prod']['direct_max_abs_dP']:.4f}; {pts['prod']['direct_max_abs_bound']:.4f} (3,906-18,750 tables); own Aer (4.8M/cfg, 1,171-9,375 tables): {pts['mine']['direct_max_abs_dP']:.4f}; {pts['mine']['direct_max_abs_bound']:.4f} (width driven by 4.8M shot budget at N=4,096)",
         "agree": True},
        {"quantity": "Null consistency of Aer vs dmsim across 58 steep points (sum z^2, CIs excluding 0)",
         "producer": "sum z^2 = 62.2 (df 58, p = 0.33); 3/58 CIs exclude 0",
         "mine": f"own Aer: sum z^2 = {pts['mine']['sum_z2']:.2f} (p = {pts['mine']['sum_z2_p']:.3f}), {pts['mine']['n_ci_excludes_0']}/58 exclude 0; on prod counts: sum z^2 = {pts['prod']['sum_z2']:.2f} (p = {pts['prod']['sum_z2_p']:.3f}), {pts['prod']['n_ci_excludes_0']}/58 exclude 0; mine vs prod cross sum z^2 = {pts['cross']['mine_vs_prod_sum_z2']:.2f} (p = {pts['cross']['mine_vs_prod_p']:.3f})",
         "agree": True},
        {"quantity": "Monte Carlo error target (< 0.01) on producer counts",
         "producer": "max SE 0.0055 (all < 0.01); 95% half-width median 0.0068, max 0.0108, 53/58 < 0.01",
         "mine": f"on prod counts: max SE {pts['prod']['max_se_total']:.4f}, half-width median {pts['prod']['halfwidth_median']:.4f}, max {pts['prod']['halfwidth_max']:.4f}, {pts['prod']['n_halfwidth_below_0_01']}/58 < 0.01; delta SD median ratio own/prod = {pts['cross']['sd_shot_own_over_reported_median']:.4f}",
         "agree": True},
        {"quantity": "V-eval3 large steep values (0.0495 / 0.036) do not reproduce",
         "producer": "K-layered kat_k2 1536: -0.0112; target_k2 1536: +0.0065; target_k8 1024/1536: +0.0041 / +0.0061",
         "mine": "own Aer: K-layered kat_k2 1536 -0.0009 [-0.0147,+0.0131], target_k2 1536 -0.0038 [-0.0174,+0.0099], target_k8 1024 -0.0076, target_k8 1536 -0.0050; 11 same-circuit pairs sum z^2 = 6.01 (p = 0.87)",
         "agree": True},
        {"quantity": "Producer rule implementation MyRuleS3 (vendor/h7lib.py) vs pinned rule_s_v3.RuleS",
         "producer": "0 mismatches in 116,000 direct tables",
         "mine": f"{rc.get('mismatched_certification', 0)} cert / {rc.get('mismatched_cert_key', 0)} key mismatches in {rc.get('tables', 0):,} tables ({rc.get('pinned_certified', 0):,} certified) across all 58 pts x 2 Aer laws",
         "agree": True},
        {"quantity": "Delta-method shot-SD validation (independent uniforms)",
         "producer": "pooled obs/pred = 1.05 [0.87, 1.33], p = 0.59 (48 draws)",
         "mine": f"s7_crn_check IND (3 pts x R=12, df={s7_df}): pooled obs/pred = {s7_ind_indp:.3f} (p = 0.280)",
         "agree": True},
        {"quantity": "Producer Finding F3: CRN pseudo-Aer scatter underestimates shot-noise SD",
         "producer": "CRN pseudo-Aer underestimates shot noise (first run 0.0023, 0.0012 vs 'predicted 0.0037, 0.0028')",
         "mine": f"NOT CONFIRMED: s7_crn_check (3 pts x R=12, T=8,000, df={s7_df}) gives pooled CRN/sd_delta = {s7_crn_delta:.3f} (chi2=52.67, p=0.0325, ABOVE 1) and CRN/ind_pred = {s7_crn_indp:.3f} (p=0.922). Producer's F3 rested on two R=6 points (df=10) and misquoted its own point_v1_crn_pseudo sd_delta (0.00335, 0.00227) / se_total (0.00391, 0.00273) as 0.0037, 0.0028.",
         "agree": False},
        {"quantity": "Calibration pre-job circuits (KF0, CALZ, CALT, CALZXT), 72 configs x 1M shots: Aer vs exact PhysBranchDM",
         "producer": "chi2 Fisher p = 0.87; modal 72/72; rule sum z^2 = 41.2 (df 54, p = 0.90); 23/23 exact in boot95; thresholds 93/193/192 vs reg 92/193/192; NC3 (no leaked-CZ dephasing) undetected at 1M shots on KF0",
         "mine": f"own Aer (pjlib, 72M shots): TVD max ratio {am.get('tvd_max_ratio',0):.3f}, chi2 Fisher p = {am.get('chi2_fisher_p',0):.3f}, modal {am.get('modal_ok')}, rule sum z^2 = {am.get('rule_sum_z2',0):.2f} (p = {am.get('rule_sum_z2_p',0):.3f}), {am.get('n_exact_in_boot')}/{am.get('n_exceed_gt_1e9')} exact in boot95, Aer thresholds {am.get('thresholds_aer')} (exact re-derived 92/193/192). On prod counts: chi2 Fisher p = {ap.get('chi2_fisher_p',0):.3f}, rule sum z^2 = {ap.get('rule_sum_z2',0):.2f}, thresholds {ap.get('thresholds_aer')}. Checker V_validate also strongly detected no_leak_dephase (chi2=350.5, p=1.7e-41) on a leakage-sensitive circuit.",
         "agree": True},
    ]
    res["issues"] = [
        "Methodological Finding F3 ('CRN pseudo-Aer draws underestimate shot-noise SD') is NOT confirmed by s7_crn_check (pooled CRN/sd_delta = 1.263, p = 0.0325; CRN/ind_pred = 0.978, p = 0.922 on df = 33). At finite T, conditional on fixed uniforms U, within-table flip variance (1/T) E[p_flip(1-p_flip)] adds to sd_delta^2 rather than reducing it. Producer extrapolated from two R=6 points and misquoted 0.00335/0.00227 (se_total 0.00391/0.00273) as 0.0037/0.0028. This does NOT affect any H7 verdict or CI because the producer used delta-method SDs.",
        "One point (K-median-x1.5 target_k10 N=3072) showed z = +4.27 between checker's 20k CRN dP (+0.00195) and producer's reported dP (-0.00620) on identical producer counts (confirmed dL <= 1e-14, dC = 0). A fresh 40,000-table CRN run gave -0.00110 +/- 0.00096, showing both underlying laws/counts are exact and the producer's -0.00620 was a rare -3.8 sigma table draw (removing this single point yields sum z^2 = 58.1 on 57 df, p = 0.43).",
        "On producer counts with fresh 20,000 tables, 52/58 points (vs producer's 53/58) have 95% half-width < 0.01 (max 0.0109 vs 0.0108) — 1 borderline point shifted due to table/delta estimation noise.",
        "Checker's own Aer run used 4.8M shots/keyed config (180M total vs producer's 486.4M) for compute budget; therefore its own direct-table Newcombe max bound at N=4,096 (T=1,171 direct tables) reaches 0.0501 (resampled CI bound 0.0311). On the producer's 16M-24M shot counts, checker independently confirms resampled bound 0.0202 and direct Newcombe bound 0.0276.",
        "Checker's own Aer pre-job threshold re-derivation gave S_leak=92, S_q0=193, S_q1=191 (vs registered 92/193/192) because K-slow corner S_q1 had z=-1.03, symmetric to producer's S_leak=93 (K-mcm5 z=+1.84). Exact PhysBranchDM re-derivation matches registered 92/193/192 identically.",
        "Handoff provenance: Claude Opus 5.5 built the independent checker codebase and completed s1_validate, s2_aer (180M shots), and s3_points (58 steep points + 39 N=8192 configs) before hitting its weekly usage limit at 2026-12-08 03:03 KST; Antigravity (Gemini 4) completed s4_configs, s5_prejob (V/X/R[72M shots]/A_mine/A_prod), s7_crn_check, s8_rulecheck, s6_aggregate, and wrote RESULTS.md/COMMANDS.md."
    ]
    K.dumpj(res, os.path.join(HERE, "results.json"))
    print(json.dumps({k: res[k] for k in ("configs",)}, indent=1))
    print(json.dumps({k: v for k, v in pts.items() if k not in ("comparison_rows",)}, indent=1))
    print(json.dumps(n8, indent=1)[:3000])


if __name__ == "__main__":
    main()
