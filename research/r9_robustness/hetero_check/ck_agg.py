"""ck_agg.py -- aggregate the checker runs and compare with the producer's numbers (out/ck_summary.json).
Producer files are READ ONLY for comparison: r9_robustness/hetero/out/s2_summary.json and its per-device chunk files
(used only to recompute a device-clustered confidence interval of the producer's own P(success))."""
import glob
import json
import math
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402

import ck_lib as K  # noqa: E402

PROD = os.path.join(os.path.dirname(HERE), "hetero")
PMAP = {"H2": "H2_ln0.4", "H3": "H3_ln0.6", "H5": "H5_ln0.4_asym_bad5", "H6": "H6_ln0.4_asym_bad15",
        "H8": "H8_heron_mix", "H9": "H9_heron_select10", "H9s": None, "H10": "H10_heron_driftAB",
        "H12": "H12_pessimistic"}
FIXED = ["B_Kmedian", "B_x1.5", "B_x2", "D2_tls_q1", "D2_tls_q4", "D2_cz_12", "D2_cz_34", "D2_ro_ctrl20_r3",
         "D_ro_ctrl10_r3"]
GOOD = 0.9
X15, X2 = 0.0716383913813142, 0.03308198701009134


def loadj(p):
    with open(p) as fh:
        return json.load(fh)


def add(a, b):
    if isinstance(a, dict):
        return {k: add(a[k], b[k]) for k in a}
    return a + b


def cluster_ci(p_dev):
    p = np.asarray(p_dev, float)
    n = len(p)
    m = float(p.mean())
    se = float(p.std(ddof=1) / math.sqrt(n)) if n > 1 else float("nan")
    return [m - 1.96 * se, m + 1.96 * se], se


def rates(tot):
    T = tot["T"]
    rb = tot["run_b"]
    return dict(campaigns=T, p_start=tot["start"] / T, p_run_b=rb / T, p_b_valid=tot["b_valid"] / T,
                p_success=tot["success"] / T, p_success_wilson=K.wilson(tot["success"], T),
                p_start_and_success=tot["start_and_success"] / T, e_correct=tot["n_ok_reported"] / T,
                pre_dns=tot["pre"]["dns"] / T, pre_reasons={k: tot["pre"][k] / T for k in ("p1", "p2", "p3", "p4")},
                stopA={k: v / T for k, v in tot["stopA"].items()},
                invalidB_frac_of_run_b={k: (v / rb if rb else None) for k, v in tot["invalidB_among_runb"].items()},
                twobytwo=tot["twobytwo"])


def scenario_random(name):
    files = sorted(glob.glob(os.path.join(HERE, "runs", name, "dev_*.json")))
    recs = [loadj(p) for p in files]
    if not recs:
        return None, []
    s1 = recs[0]["stages"][0]
    tot = json.loads(json.dumps(s1))
    for r in recs[1:]:
        tot = add(tot, r["stages"][0])
    allst = [s for r in recs for s in r["stages"]]
    n_all = sum(s["T"] for s in allst)
    rep_false = sum(s["reported_false"] for s in allst)
    raw_false = sum(s["raw_false_tables"] for s in allst)
    p1dev = [r["stages"][0]["success"] / r["stages"][0]["T"] for r in recs]
    pdev = [sum(s["success"] for s in r["stages"]) / sum(s["T"] for s in r["stages"]) for r in recs]
    good = np.array([p >= GOOD for p in pdev])
    eta = np.array([r["eta_min"] for r in recs])
    pst = np.array([r["p_start_mc"] for r in recs])
    kf0 = np.array([r["kf0_cell0"] for r in recs])
    sco = np.array([r["score_A"] for r in recs])
    out = rates(tot)
    ci, se = cluster_ci(p1dev)
    hist = np.histogram(pdev, bins=[0, 0.01, 0.1, 0.5, 0.9, 0.99, 1.0000001])[0].tolist()
    out.update(devices=len(recs), p_success_cluster_ci=ci, p_success_cluster_se=se,
               p_good_day=float(good.mean()), p_good_day_wilson=K.wilson(int(good.sum()), len(good)),
               device_p_hist=hist,
               false_cert=dict(campaigns_all_stages=n_all, reported_false_campaigns=rep_false,
                               ub95_per_campaign=K.ub95_zero(n_all) if rep_false == 0 else None,
                               raw_false_tables=raw_false, tables=10 * n_all,
                               ub95_per_table=K.ub95_zero(10 * n_all) if raw_false == 0 else None),
               eta_min_q=[float(np.quantile(eta, q)) for q in (0.05, 0.5, 0.95)],
               frac_eta_below_x15=float((eta < X15).mean()), frac_eta_below_x2=float((eta < X2).mean()),
               p_start_device_mean=float(pst.mean()), p_start_device_min=float(pst.min()),
               dev2x2=dict(bad_days=int((~good).sum()), dns_bad=float((1 - pst[~good]).sum()),
                           good_days=int(good.sum()), dns_good=float((1 - pst[good]).sum())),
               auc=dict(p_start=K.auc(pst[good], pst[~good]), kf0_cell0=K.auc(kf0[good], kf0[~good]),
                        neg_score=K.auc(-sco[good], -sco[~good]), eta_min=K.auc(eta[good], eta[~good])),
               kf_mi_max=float(max(r["kf_mi"] for r in recs)),
               kfgA_logE_max=float(max(s["kfgA_logE_max"] for s in allst)),
               frac_bad_element=float(np.mean([r["info"]["bad"] for r in recs])),
               p_good_given_bad=float(good[[r["info"]["bad"] for r in recs]].mean()) if any(r["info"]["bad"] for r in recs) else None,
               p_good_given_nobad=float(good[[not r["info"]["bad"] for r in recs]].mean()))
    return out, [dict(eta=float(e), good=bool(g), p=float(p), pst=float(s), kf0=float(k), sc=name, info=r["info"],
                      devA=r["devA"], pdev=float(p))
                 for e, g, p, s, k, r in zip(eta, good, pdev, pst, kf0, recs)]


def scenario_fixed(name):
    files = sorted(glob.glob(os.path.join(HERE, "runs", name, "chunk_*.json")))
    recs = [loadj(p) for p in files]
    if not recs:
        return None
    tot = recs[0]["summary"]
    for r in recs[1:]:
        tot = add(tot, r["summary"])
    out = rates(tot)
    out.update(info=recs[0]["info"], false_cert=dict(reported_false_campaigns=tot["reported_false"],
                                                     raw_false_tables=tot["raw_false_tables"], tables=10 * tot["T"]))
    return out


def producer_cluster_ci(pname):
    """device-clustered 95 % CI of the producer's stage-1 P(success), from the producer's per-device chunk files."""
    files = sorted(glob.glob(os.path.join(PROD, "out", "runs", pname, "chunk_*.json")))
    p = []
    for f in files:
        for it in loadj(f)["items"]:
            s = it["stage1"]
            p.append(s["n_success"] / s["T"])
    if not p:
        return None
    ci, se = cluster_ci(p)
    return dict(devices=len(p), mean=float(np.mean(p)), cluster_ci=ci, se=se)


def main():
    prod = loadj(os.path.join(PROD, "out", "s2_summary.json"))
    res = dict(fixed={}, random={}, producer={}, producer_cluster_ci={})
    for nm in FIXED:
        r = scenario_fixed(nm)
        if r:
            res["fixed"][nm] = r
            ps = prod["scenarios"].get(nm)
            if ps:
                res["producer"][nm] = {k: ps.get(k) for k in ("campaigns", "p_start_sampled", "p_run_b", "p_job_b_valid",
                                                            "p_success", "expected_correct_certifications",
                                                            "stop_at_A_fraction", "job_b_invalid_fraction_of_run_b",
                                                            "prejob_dns_reasons_fraction")}
    pooled = []
    for nm, pn in PMAP.items():
        r, devs = scenario_random(nm)
        if r:
            res["random"][nm] = r
            pooled += devs
            if pn:
                ps = prod["scenarios"][pn]
                res["producer"][nm] = {k: ps.get(k) for k in (
                    "devices", "campaigns", "p_start_sampled", "p_run_b", "p_job_b_valid", "p_success", "p_success_wilson",
                    "p_start_and_success", "expected_correct_certifications", "p_good_day", "p_good_day_wilson",
                    "auc_good_day", "prejob_2x2_devices_expected", "frac_devices_eta_below", "kf_mi_max",
                    "stop_at_A_fraction", "job_b_invalid_fraction_of_run_b", "prejob_dns_reasons_fraction",
                    "p_success_device_hist")}
                res["producer_cluster_ci"][nm] = producer_cluster_ci(pn)
    # pooled over the checker's random devices
    if pooled:
        eta = np.array([d["eta"] for d in pooled])
        good = np.array([d["good"] for d in pooled])
        p = np.array([d["p"] for d in pooled])
        pst = np.array([d["pst"] for d in pooled])
        kf0 = np.array([d["kf0"] for d in pooled])
        edges = [0, 0.02, 0.03, 0.035, 0.04, 0.045, 0.05, 0.055, 0.06, 0.07, 0.08, 0.1, 1]
        bins = []
        for lo, hi in zip(edges[:-1], edges[1:]):
            m = (eta >= lo) & (eta < hi)
            bins.append(dict(range=[lo, hi], devices=int(m.sum()), mean_p=float(p[m].mean()) if m.any() else None,
                             frac_good=float(good[m].mean()) if m.any() else None))
        # single-bad-element devices (exclude drift A->B scenario, like the producer)
        single = {}
        for d in pooled:
            if d["sc"] == "H10":
                continue
            inf = d["info"]
            tags = [f"tls@q{q}" for q, b in enumerate(inf["tls"]) if b] + \
                   [f"ro@q{q}" for q, b in enumerate(inf["badro"]) if b] + \
                   [f"cz@{K.EDGES[i][0]}{K.EDGES[i][1]}" for i, b in enumerate(inf["badcz"]) if b]
            key = tags[0] if len(tags) == 1 else ("none" if not tags else "multiple")
            single.setdefault(key, []).append(d["good"])
        thr = {}
        for t in (0.30, 0.35, 0.40):
            thr[f"{t:.2f}"] = dict(flag_bad=float((kf0[~good] < t).mean()), flag_good=float((kf0[good] < t).mean()))
        res["pooled"] = dict(devices=len(pooled), scenarios=list(res["random"]), cliff=bins,
                             auc=dict(p_start=K.auc(pst[good], pst[~good]), kf0=K.auc(kf0[good], kf0[~good]),
                                      eta_min=K.auc(eta[good], eta[~good])),
                             bad_days=int((~good).sum()), dns_bad=float((1 - pst[~good]).sum()),
                             good_days=int(good.sum()), dns_good=float((1 - pst[good]).sum()),
                             single_bad=dict(sorted((k, dict(devices=len(v), frac_good=float(np.mean(v))))
                                                    for k, v in single.items())),
                             kf0_threshold_rule=thr,
                             canary_devices=None)
        # pooled restricted to the producer's scenarios that the checker also ran (exclude H9s)
        m = np.array([d["sc"] != "H9s" for d in pooled])
        res["pooled"]["auc_excl_H9s"] = dict(p_start=K.auc(pst[m & good], pst[m & ~good]),
                                             kf0=K.auc(kf0[m & good], kf0[m & ~good]),
                                             eta_min=K.auc(eta[m & good], eta[m & ~good]))
    # totals of false certifications over every checker campaign
    tc = sum(r["false_cert"]["campaigns_all_stages"] for r in res["random"].values()) + \
        sum(r["campaigns"] for r in res["fixed"].values())
    rf = sum(r["false_cert"]["reported_false_campaigns"] for r in res["random"].values()) + \
        sum(r["false_cert"]["reported_false_campaigns"] for r in res["fixed"].values())
    tf = sum(r["false_cert"]["raw_false_tables"] for r in res["random"].values()) + \
        sum(r["false_cert"]["raw_false_tables"] for r in res["fixed"].values())
    res["false_cert_total"] = dict(campaigns=tc, reported_false=rf, ub95_per_campaign=K.ub95_zero(tc) if rf == 0 else None,
                                   raw_false_tables=tf, tables=10 * tc,
                                   ub95_per_table=K.ub95_zero(10 * tc) if tf == 0 else None)
    res["producer_arith"] = dict(campaigns=161680, ub95_campaign=K.ub95_zero(161680), ub95_table=K.ub95_zero(1616800))
    K.dumpj(res, os.path.join(HERE, "out", "ck_summary.json"))
    return res


if __name__ == "__main__":
    r = main()
    for nm, v in r["fixed"].items():
        print(nm, {k: (round(v[k], 4) if isinstance(v[k], float) else v[k]) for k in
                   ("campaigns", "p_start", "p_run_b", "p_b_valid", "p_success", "e_correct")}, v["stopA"]["kat_not_cert_only"],
              v["invalidB_frac_of_run_b"]["any"], v["info"])
    for nm, v in r["random"].items():
        print(nm, v["devices"], {k: (round(v[k], 4) if isinstance(v[k], float) else v[k]) for k in
                                 ("p_start", "p_run_b", "p_b_valid", "p_success", "p_start_and_success", "e_correct",
                                  "p_good_day")}, [round(x, 3) for x in v["p_success_cluster_ci"]], v["auc"])
    print(json.dumps(r.get("pooled", {}), indent=0)[:3000])
    print(r["false_cert_total"], r["producer_cluster_ci"])
