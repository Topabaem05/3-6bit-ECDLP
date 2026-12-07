"""e11_margins.py -- V-eval3 H5 support: class-(ii) margins of the frozen statistic for the own exact laws.
margin(d, law) = min_{j != d} E_law[f_d - f_j]  (> 0 means the true key is the strict f-maximiser: class (ii) holds
for i.i.d. shots of that law).  KF: max over j of min_i E[f_j - f_i] (a positive value would let key j pass the pair
tests for large N; only the independence test would then block).  Key-ordered output only.
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import v3lib as L


def main():
    rule = L.MyRuleS(os.path.join(L.W9, "prereg_rule_s_v3.json"))
    f = rule.f
    z = np.load(os.path.join(L.V3, "out", "e3_laws.npz"))
    out = dict(settings={})
    for s in L.SETTING_ORDER:
        tm = []
        for d in L.KEYS:
            p = L.cell_law(z[f"target_k{d}|{s}"])
            Ef = f @ p
            tm.append(float(min(Ef[d - 1] - Ef[j] for j in range(10) if j != d - 1)))
        km = []
        for d in (2, 3):
            p = L.cell_law(z[f"kat_k{d}|{s}"])
            Ef = f @ p
            km.append(float(min(Ef[d - 1] - Ef[j] for j in range(10) if j != d - 1)))
        p = L.cell_law(z[f"kf|{s}"])
        Ef = f @ p
        kfm = max(min(Ef[j] - Ef[i] for i in range(10) if i != j) for j in range(10))
        P = z[f"kf|{s}"]
        out["settings"][s] = dict(target_margin_by_key=tm, min_target_margin=min(tm), kat_margins_k2_k3=km,
                                  kf_max_pair_margin=float(kfm), kf_mutual_information=L.mutual_info(P),
                                  kf_tvd_to_product=L.tvd(P / P.sum(), np.outer(P.sum(1), P.sum(0)) / P.sum() ** 2))
        print(s, round(min(tm), 5), [round(x, 5) for x in km], f"{kfm:.2e}", f"{L.mutual_info(P):.2e}")
    out["all_target_margins_positive"] = all(v["min_target_margin"] > 0 for v in out["settings"].values())
    L.dumpj(out, os.path.join(L.V3, "out", "e11_margins.json"))


if __name__ == "__main__":
    main()
