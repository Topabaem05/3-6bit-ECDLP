"""t3_margins.py -- class (ii) margins on ALL r-1 keys (and the KF control) for every design group.

Per design group (r, (m_a, m_b), setting, B):
  * visibilities Va, Vb of rule S-g v3 are fitted on the NOMINAL (x1) laws of all r-1 keys (per-key KL fit as W6a /
    FR-C, then averaged) -- the r = 11 analogue: the registered H-direct visibilities were fitted at K-median and are
    applied unchanged at x1.5 and x2.  In-sample at x1, out-of-sample at x1.5 / x2.
  * for every scale (x1, x1.5, x2 where simulated) and every key d: class (ii) margin
        m_d = min_{j != d} E_Q[f_d - f_j]   (> 0  <=> the true key is the strict f-maximiser; THEOREM.md class (ii)),
    the weakest competitor, the expected per-shot log-growth of the weakest pair test (best theta) and I(u;v).
  * KF: I(u;v), TVD to the product of its marginals, and max_j min_{i != j} E_KF[f_j - f_i] (> 0 would mean some key
    passes all its pair tests on KF for large N; only the independence test and KF-G would then block).
r = 11 anchor: also the delivered r = 11 H-direct dmsim laws (w8_hdirect/out/laws_dmsim.npz) with the REGISTERED
visibilities; files are identified in memory by TVD to the ideal laws (KF by TVD to its ideal law); only key-ordered
aggregates are written (no file-ID -> key mapping).
Output: out/t3_margins.json (design groups, per-key arrays in key order, the fitted visibilities)
Run: /Users/topamini/code/양자연구/.venv/bin/python -I t3_margins.py
"""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fs_lib as FS  # noqa: E402

FS.limit_threads(2)
import json  # noqa: E402

import numpy as np  # noqa: E402

import fs_sim as SS  # noqa: E402
import rule_sg_v3 as RG  # noqa: E402

SCALES = (1.0, 1.5, 2.0)


def mi_uv(Q, ma, mb):
    Q = np.asarray(Q, float).reshape(1 << ma, 1 << mb)
    Q = Q / Q.sum()
    P = np.outer(Q.sum(1), Q.sum(0))
    m = Q > 0
    return float((Q[m] * np.log(Q[m] / P[m])).sum()), float(0.5 * np.abs(Q - P).sum())


def design_groups(index):
    out = {}
    for name, g in index.items():
        key = (g["r"], tuple(g["cfg"]), g["setting"], g["B"])
        out.setdefault(key, {})[g["scale"]] = name
    return out


def load_group(name):
    z = np.load(os.path.join(FS.LAWS, name + ".npz"))
    return {k: z[k] for k in z.files}


def analyse(rule, laws, r, ma, mb):
    per = dict(margin=[], competitor=[], growth=[], growth_competitor=[], mi=[])
    for d in range(1, r):
        Q = laws[f"d{d}"]
        m, j = rule.margin(Q, d)
        g, jg = rule.growth(Q, d)
        per["margin"].append(m)
        per["competitor"].append(j)
        per["growth"].append(g)
        per["growth_competitor"].append(jg)
        per["mi"].append(mi_uv(Q, ma, mb)[0])
    kf = laws["KF"]
    Ef = rule.margins_all(kf)
    kf_best = max(min(Ef[j] - Ef[i] for i in range(r - 1) if i != j) for j in range(r - 1))
    mi, tvd = mi_uv(kf, ma, mb)
    imin = int(np.argmin(per["margin"]))
    return dict(per_key_in_key_order=per, min_margin=float(min(per["margin"])), argmin_key=imin + 1,
                n_negative_margin=int(sum(m <= 0 for m in per["margin"])),
                min_growth=float(min(per["growth"])), argmin_growth_key=int(np.argmin(per["growth"])) + 1,
                min_mi=float(min(per["mi"])),
                kf=dict(mi=mi, tvd_to_product=tvd, max_pair_margin=float(kf_best)))


def r11_delivered():
    """r = 11 anchor on the delivered dmsim laws with the registered visibilities (identification in memory)."""
    pre = json.load(open(FS.UPSTREAM["prereg_rule_s_v3"]))
    dv = pre["rule"]["designs"]["H-direct/T5/(4,4)"]
    rule = RG.RuleSgV3(11, 4, 4, dv["Va"], dv["Vb"])
    z = np.load(FS.UPSTREAM["laws_dmsim_r11"])
    Pid = RG.ideal_models(11, 4, 4)
    kfid = SS.kf_ideal(4, 4).ravel()
    out = {}
    laws_by_setting = {}
    for st in ("K-median", "K-median-x1.5", "K-median-x2", "K-good", "K-layered"):
        laws = {}
        gaps = []
        for k in z.files:
            if not k.endswith("|" + st):
                continue
            Q = np.asarray(z[k], float).ravel()
            Q = Q / Q.sum()
            tv = 0.5 * np.abs(Pid - Q[None, :]).sum(1)
            tkf = 0.5 * np.abs(kfid - Q).sum()
            s = np.sort(tv)
            if tkf < s[0]:
                laws.setdefault("KF", Q)
                continue
            d = int(np.argmin(tv)) + 1
            gaps.append(float(s[1] - s[0]))
            laws.setdefault(f"d{d}", Q)          # KAT files of keys 2, 3 have the same design; first kept
        assert all(f"d{d}" in laws for d in range(1, 11)) and "KF" in laws, st
        laws_by_setting[st] = laws
        res = analyse(rule, laws, 11, 4, 4)
        res["identification_min_tvd_gap"] = float(min(gaps))
        out[st] = res
    return dict(visibilities=dict(Va=dv["Va"], Vb=dv["Vb"]), alpha1=rule.alpha1, settings=out), laws_by_setting


def main():
    index = FS.loadj(os.path.join(FS.OUT, "t2_laws_index.json"))
    groups = design_groups(index)
    out = dict(groups={}, note="per-key arrays are in key order d = 1..r-1")
    for (r, cfg, st, B), names in sorted(groups.items()):
        if 1.0 not in names:
            continue
        ma, mb = cfg
        nom = load_group(names[1.0])
        Va, Vb, etas = RG.fit_vis_pooled({d: nom[f"d{d}"] for d in range(1, r)}, r, ma, mb)
        rule = RG.RuleSgV3(r, ma, mb, Va, Vb)
        gk = f"r{r}|{ma},{mb}|{st}|B{B:g}"
        rec = dict(r=r, cfg=[ma, mb], setting=st, B=B, Va=Va.tolist(), Vb=Vb.tolist(), eta_fit_x1=etas,
                   alpha1=rule.alpha1, thr1=rule.thr1, scales={})
        for sc in SCALES:
            if sc in names:
                rec["scales"][f"x{sc:g}"] = analyse(rule, load_group(names[sc]), r, ma, mb)
                rec["scales"][f"x{sc:g}"]["law_group"] = names[sc]
        out["groups"][gk] = rec
        print(gk, {k: (round(v["min_margin"], 5), v["argmin_key"], v["n_negative_margin"], round(v["kf"]["max_pair_margin"], 5))
                   for k, v in rec["scales"].items()}, flush=True)
    anchor, _ = r11_delivered()
    out["r11_delivered_dmsim"] = anchor
    print("r11 delivered", {k: (round(v["min_margin"], 5), v["argmin_key"]) for k, v in anchor["settings"].items()})
    FS.dumpj(out, os.path.join(FS.OUT, "t3_margins.json"))


if __name__ == "__main__":
    main()
