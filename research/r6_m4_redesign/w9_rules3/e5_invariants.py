"""e5_invariants.py -- R6 / X2: numerical invariants of rule_s_v3.py used by THEOREM_v4.md (both designs).

Checks: thresholds = log(1/alpha) from the prereg; theta grid in [0, 1) with weights summing to 1; b_ji > 0; Y_ji >= -1;
1 + theta*Y >= 1 - theta_max > 0; every Qhat_c > 0 and |sum Qhat_c - 1| (on the e2 table set, both components, the v3
key choice); the D0 key choice is a function of D0 alone (recomputed from D0 only, with D1 replaced by zeros and by a
different D1: identical choice); statistic double-centring (row/column means ~ 0); constants equal to v2.
Output: out/e5_invariants.json.  Run: /Users/topamini/code/양자연구/.venv/bin/python -I e5_invariants.py
(needs out/e2_tables.npz from e2_determinism.py)
"""
import json
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import x2lib as X  # noqa: E402

S2 = X.import_v2()
S3 = X.import_v3()


def main():
    z = np.load(os.path.join(X.HERE, "out", "e2_tables.npz"))
    out = {}
    for tag, design in (("H", X.HD), ("L", X.LD)):
        rs = S3.RuleS(design=design)
        r2 = S2.RuleS(design=design)
        w = np.exp(rs.logw)
        F = rs.f.reshape(10, 16, 16)
        res = dict(thr1=rs.thr1, thr2=rs.thr2, thr_expected=math.log(1e7), theta_min=float(rs.theta.min()),
                   theta_max=float(rs.theta.max()), weights_sum=float(w.sum()), b_min=float(rs.b.min()),
                   Y_min=float(rs.Y.min()), Y_max=float(rs.Y.max()),
                   one_plus_thetaY_min=float((1 + rs.theta[None, :, None] * rs.Y[:, None, :]).min()),
                   row_mean_max=float(np.abs(F.mean(2)).max()), col_mean_max=float(np.abs(F.mean(1)).max()),
                   constants_equal_v2=bool(np.array_equal(rs.f, r2.f) and np.array_equal(rs.b, r2.b)
                                           and np.array_equal(rs.theta, r2.theta) and rs.thr1 == r2.thr1
                                           and rs.thr2 == r2.thr2 and rs.split_num == r2.split_num
                                           and rs.split_den == r2.split_den),
                   tie_rel_tol=rs.tie_rel_tol, eta_iters=rs.eta_iters)
        qmin, qdev, choice_dep = np.inf, 0.0, 0
        rng = np.random.default_rng(X.seed(f"e5 {tag}"))
        for N in np.unique(z["N"]):
            sel = z["N"] == N
            d0 = z["d0"][sel].astype(float)
            d1 = z["d1"][sel].astype(float)
            d1b = d1[rng.permutation(len(d1))]
            for comp in rs.components:
                fit = rs.d0_fit(comp, d0)
                T = len(d0)
                e = fit["eta_sel"]
                B = fit["B"]
                eps = float(comp.get("eps", 0.01))
                Q = (1.0 - eps) * (B + e[:, None] * (comp["_laws"][fit["key0"]] - B)) + eps / rs.ncell
                qmin = min(qmin, float(Q.min()))
                qdev = max(qdev, float(np.abs(Q.sum(1) - 1).max()))
            # key choice through the public path must not change when only D1 changes
            _, f1 = rs.log_e_indep(d0, d1, return_fit=True)
            _, f2 = rs.log_e_indep(d0, d1b, return_fit=True)
            _, f3 = rs.log_e_indep(d0, np.zeros_like(d1), return_fit=True)
            choice_dep += int(np.sum(np.any(f1["d0_key"] != f2["d0_key"], 1) | np.any(f1["d0_key"] != f3["d0_key"], 1)))
        res.update(Qhat_min=qmin, Qhat_sum_max_abs_dev=qdev, d0_choice_changed_by_D1=choice_dep, n_tables=int(len(z["N"])))
        n1_max = 49152
        res["E_I_bound_inflation_factor_at_n1_49152"] = float((1 + qdev) ** n1_max)
        out[tag] = res
        print(tag, json.dumps(res, indent=1))
    with open(os.path.join(X.HERE, "out", "e5_invariants.json"), "w") as fh:
        json.dump(out, fh, indent=1, sort_keys=True)


if __name__ == "__main__":
    main()
