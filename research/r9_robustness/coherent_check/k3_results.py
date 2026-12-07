"""k3_results.py -- checker aggregation: curves, thresholds (same linear-interpolation rule as the producer AND on my
finer grids), comparison with the producer's headline numbers, pooled false certifications, attribution.
Reads out/points/*.json (mine) and, ONLY for the comparison columns, ../coherent/results.json (producer).
Output: results.json, out/k3_tables.md
"""
import glob
import json
import math
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402

import cklib as K  # noqa: E402

E50, P50, T50 = 0.07742, 0.09378, 0.52542


def load():
    pts = []
    for f in glob.glob(os.path.join(HERE, "out", "points", "*.json")):
        pts.append(json.load(open(f)))
    return pts


def xval(sp):
    g = sp["grp"]
    if g in ("baseline",):
        return sp["f"]
    if g.startswith("ctl"):
        return list(sp["over"].values())[0]
    if sp["fam"] in ("ALL", "ORCP"):
        return abs(sp["eps"]) / E50
    if sp["fam"] == "OR":
        return abs(sp["eps"])
    if sp["fam"] == "CP":
        return abs(sp["phi"])
    if sp["fam"] in ("RB", "RBx"):
        return abs(sp["theta"])
    return None


def crossings(x, p, anchor=None):
    """Producer-style: last grid value with p >= 0.99 then linear interpolation to the next grid value;
    same for 0.90 and 0.50; first grid value with p == 0."""
    x = np.asarray(x, float)
    p = np.asarray(p, float)
    o = np.argsort(x)
    x, p = x[o], p[o]
    if anchor is not None:
        x = np.concatenate([[anchor[0]], x])
        p = np.concatenate([[anchor[1]], p])
    res = {}
    for lvl in (0.99, 0.90, 0.50):
        ok = np.where(p >= lvl)[0]
        if len(ok) == 0:
            res[f"x{int(lvl * 100)}"] = None
            continue
        i = ok[-1]
        if i == len(x) - 1:
            res[f"x{int(lvl * 100)}"] = None
            continue
        x0, x1, p0, p1 = x[i], x[i + 1], p[i], p[i + 1]
        res[f"x{int(lvl * 100)}"] = float(x0 + (x1 - x0) * (p0 - lvl) / (p0 - p1)) if p0 != p1 else float(x0)
    z = np.where(p == 0)[0]
    res["first_zero"] = float(x[z[0]]) if len(z) else None
    res["grid"] = [float(v) for v in x]
    res["p"] = [float(v) for v in p]
    return res


def main():
    pts = load()
    camp = [p for p in pts if "campaign" in p]
    groups = {}
    for p in camp:
        groups.setdefault(p["spec"]["grp"], []).append(p)
    curves = {}
    anchors = {"OR+": (0.0, 1.0), "OR-": (0.0, 1.0), "CP+": (0.0, 1.0), "CP-": (0.0, 1.0), "RB": (0.0, 1.0),
               "ALL": (0.0, 1.0), "pure OR+": (0.0, 1.0), "pure OR-": (0.0, 1.0), "pure CP+": (0.0, 1.0),
               "pure CP-": (0.0, 1.0), "pure RB": (0.0, 1.0)}
    exact_ctl = []
    for g, L in groups.items():
        if g == "control exact":
            for p in L:
                c = p["campaign"]
                exact_ctl.append(dict(tag=p["spec"]["tag"], p_success=c["p_success"],
                                      p_success_product=c["p_success_product"], og_target_flags=c["og_target_flags"],
                                      stop_flags_A=c["stop_flags_A"], invalid_flags_B=c["invalid_flags_B_counterfactual"]))
            continue
        x = [xval(p["spec"]) for p in L]
        pc = [p["campaign"]["p_success"] for p in L]
        pp = [p["campaign"]["p_success_product"] for p in L]
        o = np.argsort(x)
        rows = []
        for i in o:
            c = L[i]["campaign"]
            rows.append(dict(x=x[i], tag=L[i]["spec"]["tag"], p_success=c["p_success"],
                             p_success_product=c["p_success_product"], wilson95=c["wilson95_success"],
                             p_run_b=c["p_run_b"], p_jobB_valid_and_run=c["p_jobB_valid_and_run"],
                             p_valid_given_run=c["p_valid_given_run"],
                             expected_correct_reported=c["expected_correct_reported"],
                             expected_correct_product=c["expected_correct_product"],
                             false_cert_campaigns=c["false_cert_campaigns"],
                             false_cert_upper95_per_campaign=c["false_cert_upper95_per_campaign"],
                             raw_wrong_key_target_tables=c["raw_wrong_key_target_tables"],
                             attribution=c["attribution"], p_do_not_start=L[i]["prejob"]["p_do_not_start"],
                             all_class_ii=L[i]["class_ii"]["all_class_ii"],
                             min_class_ii_margin=L[i]["class_ii"]["min_margin"],
                             n_keys_wrong_gmax=int(sum(L[i]["class_ii"]["wrong_key_strict_gmax"])),
                             infidelity=L[i]["infidelity"]))
        curves[g] = dict(rows=rows, thr_campaign=crossings(x, pc, anchors.get(g)),
                         thr_product=crossings(x, pp, anchors.get(g)))
    # pre-job DNS curves (campaign points + pre-only points), by family on K-median
    pre = {}
    for p in pts:
        sp = p["spec"]
        if sp["base"] != "K-median" or sp["over"] or sp["f"] != 1.0:
            continue
        key = sp["fam"] + ("-" if (sp["eps"] < 0 or sp["phi"] < 0) and sp["fam"] in ("OR", "CP") else "")
        if sp["fam"] == "ALL" and sp["eps"] < 0:
            key = "ALL mixed"
        pre.setdefault(key, []).append((xval(sp), p["prejob"]["p_do_not_start"],
                                        {k: v for k, v in p["prejob"].items() if k.startswith("S_")}))
    pre_out = {}
    for k, L in pre.items():
        L.sort(key=lambda t: t[0])
        x = [t[0] for t in L]
        d = [t[1] for t in L]
        # DNS 50 % crossing (first increase through 0.5)
        x50 = None
        for i in range(len(x) - 1):
            if d[i] < 0.5 <= d[i + 1]:
                x50 = x[i] + (x[i + 1] - x[i]) * (0.5 - d[i]) / (d[i + 1] - d[i])
                break
        if x50 is None and d and d[0] >= 0.5:
            x50 = f"<= {x[0]}"
        pre_out[k] = dict(x=x, p_do_not_start=d, x50=x50,
                          rules=[dict(x=t[0], **{r: dict(p_exceed=v["p_exceed"], mean=v["mean_count"])
                                                 for r, v in t[2].items()}) for t in L])
    # matched incoherent controls: 50 % increments
    def ctl50(g, base_val):
        if g not in groups:
            return None
        L = sorted(groups[g], key=lambda p: xval(p["spec"]))
        x = [base_val] + [xval(p["spec"]) for p in L]
        pc = [1.0] + [p["campaign"]["p_success"] for p in L]
        c = crossings(x, pc)
        return dict(x50=c["x50"], increment50=(c["x50"] - base_val) if c["x50"] else None, grid=x, p=pc)
    ctl = dict(e2=ctl50("ctl e2", 2.0e-3), e1=ctl50("ctl e1", 2.5e-4), e_ro=ctl50("ctl e_ro", 1.5e-2))
    damage = {}
    for g, par, q in (("OR+", "e1", "r_sx"), ("OR-", "e1", "r_sx"), ("CP+", "e2", "r_cz"), ("CP-", "e2", "r_cz"),
                      ("RB", "e_ro", "p_ro")):
        if g not in curves or ctl.get(par) is None or ctl[par]["increment50"] is None:
            continue
        x50 = curves[g]["thr_campaign"]["x50"]
        if x50 is None:
            continue
        if q == "r_sx":
            coh = K.avg_infid_1q(K.rxm(x50) @ K.SXM, K.SXM)
        elif q == "r_cz":
            coh = 0.3 * (1 - math.cos(x50))
        else:
            coh = math.sin(x50 / 2) ** 2
        damage[g] = dict(x50=x50, coherent_equiv=coh, matched_param=par, matched_increment=ctl[par]["increment50"],
                         ratio=ctl[par]["increment50"] / coh)
    # pooled false certifications
    coh_pts = [p for p in camp if p["spec"]["fam"] not in ("none",)]
    n_c = sum(p["campaign"]["T"] for p in coh_pts)
    fc = sum(p["campaign"]["false_cert_campaigns"] for p in coh_pts)
    raw = sum(p["campaign"]["raw_wrong_key_target_tables"] for p in coh_pts)
    raw_all = sum(p["campaign"]["raw_wrong_key_target_tables"] for p in camp)
    pooled = dict(coherent_points=len(coh_pts), coherent_campaigns=n_c, false_cert_campaigns=fc,
                  upper95_per_campaign=(1 - 0.05 ** (1 / n_c)) if fc == 0 else None,
                  counterfactual_wrong_key_target_tables=raw, target_tables=10 * n_c,
                  all_points=len(camp), all_campaigns=sum(p["campaign"]["T"] for p in camp),
                  all_false_cert_campaigns=sum(p["campaign"]["false_cert_campaigns"] for p in camp),
                  all_counterfactual_wrong_key_tables=raw_all,
                  dhat_wrong_and_all9pass_tables=sum(p["campaign"]["dhat_wrong_and_all9pass"] for p in camp),
                  points_with_wrong_gmax=sum(1 for p in camp if sum(p["class_ii"]["wrong_key_strict_gmax"]) > 0),
                  transition_points_all_class_ii=all(p["class_ii"]["all_class_ii"] for p in camp
                                                     if 0 < p["campaign"]["p_success"] < 1))
    attr = {}
    for p in camp:
        for k, v in p["campaign"]["attribution"].items():
            attr[k] = attr.get(k, 0) + v
    flags = {}
    for p in camp:
        for k, v in p["campaign"]["stop_flags_A"].items():
            flags["A_" + k] = flags.get("A_" + k, 0) + v
        for k, v in p["campaign"]["invalid_flags_B_in_run"].items():
            flags["B_" + k] = flags.get("B_" + k, 0) + v
    kfg_max = max(max(p["campaign"]["kfg_logE_max"].values()) for p in camp)
    # producer comparison
    prod = json.load(open(os.path.join(K.R9, "coherent", "results.json")))
    pf = prod["families"]
    cmp_rows = []

    def add(q, mine, theirs, tol):
        ok = None if (mine is None or theirs is None) else abs(mine - theirs) <= tol
        cmp_rows.append(dict(quantity=q, mine=mine, producer=theirs, tol=tol, agree=ok))
    for g, pk in (("OR+", "K-median|OR|+"), ("OR-", "K-median|OR|-"), ("CP+", "K-median|CP|+"),
                  ("CP-", "K-median|CP|-"), ("RB", "K-median|RB|+"), ("pure OR+", "none|OR|+"),
                  ("pure OR-", "none|OR|-"), ("pure CP+", "none|CP|+"), ("pure CP-", "none|CP|-"),
                  ("pure RB", "none|RB|+")):
        if g not in curves:
            continue
        s = pf[pk]["summary"]
        add(f"{g} x50", curves[g]["thr_campaign"]["x50"], s["x50"], 0.004 if "RB" not in g else 0.012)
        add(f"{g} x99", curves[g]["thr_campaign"]["x99"], s["x99"], 0.006 if "RB" not in g else 0.02)
    if "baseline" in curves:
        b = {r["x"]: r["p_success"] for r in curves["baseline"]["rows"]}
        for f, v in ((1.0, 1.0), (1.5, 0.9995), (1.6, 0.9835), (1.7, 0.6515), (1.8, 0.0375), (2.0, 0.0)):
            if f in b:
                se = math.sqrt(max(v * (1 - v), 1e-4) / 2000) + math.sqrt(max(b[f] * (1 - b[f]), 1e-4) / 2000)
                add(f"baseline x{f:g} P(success)", b[f], v, 3 * se)
        th = crossings(list(b.keys()), list(b.values()))
        add("baseline f99", th["x99"], 1.56, 0.03)
        add("baseline f50", th["x50"], 1.72, 0.03)
    if "ALL" in curves:
        add("combined s99", curves["ALL"]["thr_campaign"]["x99"], 0.512, 0.03)
        add("combined s50", curves["ALL"]["thr_campaign"]["x50"], 0.645, 0.03)
    out = dict(exact_mode_controls=exact_ctl, curves=curves, prejob=pre_out, matched_controls=ctl, damage_ratio=damage, pooled=pooled,
               attribution_exclusive_total=attr, flags_total=flags, kfg_logE_max_all=kfg_max,
               producer_comparison=cmp_rows,
               note="x99/x90/x50: producer rule (last grid value with P >= level, linear interpolation to the next grid "
                    "value) on MY grid; anchors P = 1 at zero error; s = scale of (0.07742, 0.09378, 0.52542)")
    K.dumpj(out, os.path.join(HERE, "results_raw.json"))
    for r in cmp_rows:
        print(f"{r['quantity']:32s} mine={r['mine']} producer={r['producer']} agree={r['agree']}")
    print("pooled", pooled)
    print("damage", json.dumps(damage, indent=0))
    print("attribution", attr)
    print("flags", flags, "kfg max", kfg_max)
    for k, v in pre_out.items():
        print("prejob", k, v["x50"], list(zip(v["x"], v["p_do_not_start"])))


if __name__ == "__main__":
    main()
