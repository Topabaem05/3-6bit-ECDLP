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
    K.dumpj(res, os.path.join(HERE, "results.json"))
    print(json.dumps({k: res[k] for k in ("configs",)}, indent=1))
    print(json.dumps({k: v for k, v in pts.items() if k not in ("comparison_rows",)}, indent=1))
    print(json.dumps(n8, indent=1)[:3000])


if __name__ == "__main__":
    main()
