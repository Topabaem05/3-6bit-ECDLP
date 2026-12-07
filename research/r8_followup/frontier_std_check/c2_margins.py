"""c2_margins.py -- class (ii) margins of ALL r-1 keys, weakest-pair growth of every key, KF margins / MI, for every
design (r, (m,m), setting, B) at the factors x1, x1.5, x2 (where simulated).  Visibilities: per-key KL fits
(rule_g.fit_vis, own code, W6a / FR-C objective) to the x1 laws of all keys, averaged over keys; the same V are used
at x1.5 and x2 (as the r = 11 registration).  r = 11 anchor: the delivered dmsim laws (w8_hdirect/out/laws_dmsim.npz,
identified IN MEMORY by TVD to the ideal laws; no ID -> key mapping is written) with the registered H-direct V.
Output: out/c2_margins.json  (key-ordered aggregates only)
"""
import json
import math
import os
import sys
import time

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ck_lib as CL  # noqa: E402
import numpy as np  # noqa: E402
import rule_g as G  # noqa: E402

LAWDIR = os.path.join(CL.OUT, "laws")


def load_group(name):
    z = np.load(os.path.join(LAWDIR, name + ".npz"))
    return {(k if k == "KF" else int(k[1:])): np.asarray(z[k], float) for k in z.files}


def delivered_r11():
    """{setting: {key: law, 'KF': law}} identified in memory by TVD to the ideal laws."""
    z = np.load(os.path.join(CL.R6, "w8_hdirect", "out", "laws_dmsim.npz"))
    Pid = {d: G.ideal_law(d, 11, 4, 4).ravel() for d in range(1, 11)}
    out = {}
    for st in ("K-median", "K-median-x1.5", "K-median-x2"):
        laws = {}
        for name in z.files:
            fid, s = name.rsplit("|", 1)
            if s != st or fid.startswith("CAL"):
                continue
            Q = np.asarray(z[name], float).ravel()
            tv = {d: 0.5 * np.abs(Q - Pd).sum() for d, Pd in Pid.items()}
            best = min(tv, key=tv.get)
            Qm = Q.reshape(16, 16)
            mi = float((Q * np.log(np.clip(Q, 1e-300, None) / np.outer(Qm.sum(1), Qm.sum(0)).ravel())).sum())
            if mi < 1e-3:          # key-free control (product-like law)
                assert "KF" not in laws
                laws["KF"] = Q
            else:
                laws.setdefault(best, []).append(Q)
        # targets and KATs of the same key have the same circuit family; keep one law per key and record the spread
        agg = {}
        spread = 0.0
        for d in range(1, 11):
            L = laws[d]
            spread = max(spread, max(0.5 * np.abs(a - L[0]).sum() for a in L))
            agg[d] = L[0]
        agg["KF"] = laws["KF"]
        agg["_n_files_per_key"] = {d: len(laws[d]) for d in range(1, 11)}
        agg["_max_tvd_within_key"] = spread
        out[st] = agg
    return out


def growth_any(rule, Q, d):
    """weakest pair of key d with theta free in [1e-6, 0.95] (concave in theta): min_i max_theta E_Q log(1 + theta Y_di)."""
    from scipy.optimize import minimize_scalar
    Q = np.asarray(Q, float).ravel()
    best = math.inf
    for p in range((d - 1) * (rule.K - 1), d * (rule.K - 1)):
        y = rule.Y[p]
        res = minimize_scalar(lambda t: -float(Q @ np.log1p(t * np.maximum(y, -1.0))), bounds=(1e-6, 0.95),
                              method="bounded", options=dict(xatol=1e-10))
        best = min(best, -res.fun)
    return best


def analyse(rule, laws, keys):
    Ef = {d: rule.margins_all(laws[d]) for d in keys}
    marg, comp, grow, gcomp = {}, {}, {}, {}
    for d in keys:
        m, j = rule.margin(laws[d], d)
        marg[d], comp[d] = float(m), int(j)
        g, i = rule.growth(laws[d], d)
        grow[d], gcomp[d] = float(g), int(i)
    EK = rule.margins_all(laws["KF"])
    kf_adv = max(min(EK[j] - EK[i] for i in range(rule.K) if i != j) for j in range(rule.K))
    QK = laws["KF"].reshape(rule.Ma, rule.Mb)
    mi = float((QK * np.log(np.clip(QK, 1e-300, None) / np.outer(QK.sum(1), QK.sum(0)))).sum())
    kmin = min(marg, key=marg.get)
    kg = min(grow, key=grow.get)
    gany = growth_any(rule, laws[kg], kg)
    return dict(margin=marg, margin_comp=comp, growth=grow, growth_comp=gcomp,
                min_margin=marg[kmin], min_margin_key=kmin, n_negative=int(sum(v < 0 for v in marg.values())),
                min_growth=grow[kg], min_growth_key=kg, thr1_over_min_growth=(rule.thr1 / grow[kg] if grow[kg] > 0 else None),
                growth_any_theta_weakest=gany, thr1_over_growth_any=(rule.thr1 / gany if gany > 0 else None), n_nonpos_growth=int(sum(v <= 0 for v in grow.values())),
                kf_max_pair_margin=float(kf_adv), kf_MI=mi)


def main():
    t0 = time.time()
    idx = json.load(open(os.path.join(CL.OUT, "c1_index.json")))
    designs = {}
    for name, info in idx.items():
        key = (info["r"], info["m"], info["setting"], info["B"])
        designs.setdefault(key, {})[info["factor"]] = name
    out = dict(designs={}, r11_delivered={})
    for (r, m, st, B), fac in sorted(designs.items()):
        if 1.0 not in fac:
            continue
        L1 = load_group(fac[1.0])
        keys = list(range(1, r))
        fits = [G.fit_vis(L1[d], d, r, m, m) for d in keys]
        Va = np.mean([f[0] for f in fits], axis=0)
        Vb = np.mean([f[1] for f in fits], axis=0)
        rule = G.RuleG(r, m, m, Va, Vb)
        row = dict(r=r, m=m, setting=st, B=B, Va=Va.tolist(), Vb=Vb.tolist(), eta_fit=[f[2] for f in fits],
                   alpha1=rule.alpha1, thr1=rule.thr1, factors={})
        for f, name in sorted(fac.items()):
            laws = L1 if f == 1.0 else load_group(name)
            row["factors"][f"x{f:g}"] = analyse(rule, laws, keys)
            a = row["factors"][f"x{f:g}"]
            print(f"r{r} m{m}{m} {st} B{B:g} x{f:g}: min margin {a['min_margin']:.3g} (key {a['min_margin_key']}), "
                  f"neg {a['n_negative']}, min growth {a['min_growth']:.3g} (key {a['min_growth_key']}), "
                  f"KF adv {a['kf_max_pair_margin']:.2g} MI {a['kf_MI']:.2g}", flush=True)
        out["designs"][f"r{r}_m{m}{m}_{st}_B{B:g}"] = row
    # r = 11 delivered anchor with the registered visibilities
    pre = json.load(open(os.path.join(CL.R6, "w9_rules3", "prereg_rule_s_v3.json")))["rule"]["designs"]["H-direct/T5/(4,4)"]
    rule = G.RuleG(11, 4, 4, pre["Va"], pre["Vb"])
    dl = delivered_r11()
    for st, laws in dl.items():
        a = analyse(rule, laws, list(range(1, 11)))
        a["n_files_per_key"] = laws["_n_files_per_key"]
        a["max_tvd_within_key"] = laws["_max_tvd_within_key"]
        out["r11_delivered"][st] = a
        print("r11 delivered", st, a["min_margin"], a["min_margin_key"], a["min_growth"], a["kf_max_pair_margin"], flush=True)
    out["sec"] = time.time() - t0
    json.dump(out, open(os.path.join(CL.OUT, "c2_margins.json"), "w"), indent=1)
    print("done", out["sec"])


if __name__ == "__main__":
    main()
