"""e3_margins.py -- R6 / X2: class-(ii) margins of rule S v3 for H-direct / T5 / (4,4) laws (frozen H-direct visibilities).

Margin of a law Q of the key-d circuit: min_{j != d} E_Q[f_d - f_j] (THEOREM.md Theorem 2 needs >= 0).  The statistic f is
identical in v2 and v3 (the tie rule does not touch it).
Laws (all exact dmsim branch density-matrix laws under the ASSUMED noise model; keyed by true key, no file IDs):
  * W4 out/s2_noise.npz: H-direct T5 (4,4), 6 SPEC settings;
  * K-median x f degradations (W5 definition: e1, e2, e_ro times f, T1, T2 divided by f), f in {1.25, 1.5, 2, 2.5, 3, 4, 6},
    rebuilt here with W4's assembler + dmsim (w4lib.build / w4lib.noisy) and checked bitwise against W5
    out/s2_dists.npz (f = 1.5 .. 3, the laws W6a used) and W4 (f = 1);
  * readout-bias stress: W2 bitflip_channel on the K-median law, (p01, p10) in {(0.005, 0.03), (0.01, 0.06), (0.02, 0.10)}
    (classical record bias only; a stress test, not a device model).
Also the L-direct W6a laws as a cross-check of the margin code against V-proof section 4.
Per setting: min margin (key, competitor), normalised margin (/ range of f), number of keys with negative margin,
min true-key weakest-pair growth, max wrong-key weakest-pair growth (must be < 0 when the margin is > 0), MI(u;v).
Output: out/e3_margins.json, out/e3_hdirect_laws.npz (rebuilt laws, keyed by key).
Run: OMP_NUM_THREADS=2 /Users/topamini/code/양자연구/.venv/bin/python -I e3_margins.py
"""
import json
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import x2lib as X  # noqa: E402

sys.path.insert(0, os.path.join(X.R6, "w4_eval"))
import w4lib as W  # noqa: E402  (read-only import: assembler + dmsim)
import decoder as D  # noqa: E402  (W2, via w4lib's path: bitflip_channel)

S3 = X.import_v3()
FS = [1.0, 1.25, 1.5, 2.0, 2.5, 3.0, 4.0, 6.0]
BIAS = [(0.005, 0.03), (0.01, 0.06), (0.02, 0.10)]


def override(f):
    s = W.SETTINGS["K-median"]
    if f == 1.0:
        return {}
    return dict(e1=s["e1"] * f, e2=s["e2"] * f, e_ro=min(0.5, s["e_ro"] * f), T1=s["T1"] / f, T2=s["T2"] / f)


def mi(Q):
    Qm = Q.reshape(16, 16)
    B = np.outer(Qm.sum(1), Qm.sum(0)).ravel()
    m = Q > 0
    return float((Q[m] * np.log(Q[m] / B[m])).sum())


def wrong_growth(rs, Q, d):
    G = rs.LF.reshape(len(rs.pairs), rs.K, rs.ncell) @ Q
    best = -np.inf
    for j in range(1, 11):
        if j == d:
            continue
        rows = [p for p, (a, b) in enumerate(rs.pairs) if a == j - 1]
        best = max(best, float(G[rows].max(1).min()))
    return best


def summarise(rs, laws):
    """laws: list of 10 laws in key order 1..10."""
    rng_f = float(rs.f.max() - rs.f.min())
    per = []
    for d in range(1, 11):
        Q = laws[d - 1]
        m, j = rs.margins(Q, d)
        per.append(dict(key=d, margin=m, competitor=j, growth_true=rs.growth(Q, d), growth_wrong_max=wrong_growth(rs, Q, d),
                        MI=mi(Q)))
    w = min(per, key=lambda r: r["margin"])
    return dict(min_margin=w["margin"], min_margin_key=w["key"], min_margin_competitor=w["competitor"],
                min_margin_normalised=w["margin"] / rng_f, n_keys_negative=int(sum(r["margin"] < 0 for r in per)),
                min_growth_true=min(r["growth_true"] for r in per),
                max_growth_wrong=max(r["growth_wrong_max"] for r in per),
                MI_min=min(r["MI"] for r in per), MI_max=max(r["MI"] for r in per),
                per_key_in_key_order=per)


def main():
    t0 = time.time()
    rsH = S3.RuleS(design=X.HD)
    rsL = S3.RuleS(design=X.LD)
    out = dict(prereg_v3_sha256=rsH.prereg_sha256, statistic_range_H=float(rsH.f.max() - rsH.f.min()),
               H_direct={}, H_direct_checks={}, L_direct_crosscheck={}, notes=[])
    # ---- 6 SPEC settings (W4)
    for s in X.SPEC6:
        out["H_direct"][s] = summarise(rsH, [X.h_law(s, d) for d in range(1, 11)])
    # ---- degradations rebuilt with dmsim; equality checks against W4 / W5
    built = {}
    maxdiff_w5 = 0.0
    maxdiff_w4 = 0.0
    for d in range(1, 11):
        b = W.build("H-direct", "T5", d, 4, 4)
        for f in FS:
            Q, _, _ = W.noisy(b["ops"], 4, 4, "K-median", **override(f))
            Q = X.norm(Q)
            built[(f, d)] = Q
            if f == 1.0:
                maxdiff_w4 = max(maxdiff_w4, float(np.abs(Q - X.h_law("K-median", d)).max()))
            tag = {1.5: "x1.5", 2.0: "x2", 2.5: "x2.5", 3.0: "x3"}.get(f)
            if tag:
                maxdiff_w5 = max(maxdiff_w5, float(np.abs(Q - X.h_law(f"K-median-{tag}", d)).max()))
    out["H_direct_checks"] = dict(rebuilt_vs_W4_Kmedian_maxabs=maxdiff_w4, rebuilt_vs_W5_x1p5_to_x3_maxabs=maxdiff_w5)
    for f in FS[1:]:
        out["H_direct"][f"K-median-x{f:g}"] = summarise(rsH, [built[(f, d)] for d in range(1, 11)])
    np.savez_compressed(os.path.join(X.HERE, "out", "e3_hdirect_laws.npz"),
                        **{f"H-direct|T5|4,4|{d}|K-median-x{f:g}": built[(f, d)].reshape(16, 16)
                           for f in FS for d in range(1, 11)})
    # ---- readout-bias stress on the K-median law
    for p01, p10 in BIAS:
        laws = [X.norm(D.bitflip_channel(X.h_law("K-median", d).reshape(16, 16), 4, 4, p01, p10)) for d in range(1, 11)]
        out["H_direct"][f"K-median+readout_bias({p01},{p10})"] = summarise(rsH, laws)
    # ---- L-direct cross-check (V-proof section 4 values)
    for s in X.L_SETTINGS:
        r = summarise(rsL, [X.l_law(s, d) for d in range(1, 11)])
        r.pop("per_key_in_key_order")
        out["L_direct_crosscheck"][s] = r
    neg = [k for k, v in out["H_direct"].items() if v["n_keys_negative"] > 0]
    out["H_direct_negative_margin_settings"] = neg
    out["seconds"] = time.time() - t0
    with open(os.path.join(X.HERE, "out", "e3_margins.json"), "w") as fh:
        json.dump(out, fh, indent=1, sort_keys=True)
    print(f"checks: {out['H_direct_checks']}")
    print(f"{'setting':34s} {'min margin':>11s} {'key':>3s} {'comp':>4s} {'norm':>9s} {'neg':>3s} {'g_true':>9s} "
          f"{'g_wrong':>10s} {'MI min':>9s}")
    for k, v in out["H_direct"].items():
        print(f"{k:34s} {v['min_margin']:11.6f} {v['min_margin_key']:3d} {v['min_margin_competitor']:4d} "
              f"{v['min_margin_normalised']:9.6f} {v['n_keys_negative']:3d} {v['min_growth_true']:9.5f} "
              f"{v['max_growth_wrong']:10.6f} {v['MI_min']:9.2e}")
    print("L-direct cross-check")
    for k, v in out["L_direct_crosscheck"].items():
        print(f"{k:34s} {v['min_margin']:11.6f} {v['min_margin_key']:3d} neg {v['n_keys_negative']}")
    print("negative-margin H-direct settings:", neg, f"({out['seconds']:.0f} s)")


if __name__ == "__main__":
    main()
