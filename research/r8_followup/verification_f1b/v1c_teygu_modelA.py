"""V-F1b: TEYGU model A check (interpretation): global depolarising over 128 outcomes, lambda = 8 * |111> fraction.
usage: python -I v1c_teygu_modelA.py <LIVE_QPU_RESULTS.json> <out.json>
"""
import json
import sys

import numpy as np

sys.path.insert(0, __file__.rsplit("/", 1)[0])
import v1_teygu as T  # noqa: E402


def main(path, out):
    J = json.load(open(path))
    rows = J["exp1_live_q_only_ef13_blind"]["rows"]
    pts = T.enumerate_points()
    G = pts[1]
    F = T.score_table(T.template_formula())
    f15 = F[:, T.CELLS15]
    res = {}
    for r in rows:
        d = r["true_d"]
        law = T.ideal_law(pts, G, T.ec_mul(d, G))          # (4,4,8)
        lam = 8 * r["forbidden_111_filtered_pct"] / 100
        q = (1 - lam) * law + lam / 128
        q = q[:, :, :7].sum(axis=2).ravel()                # keep st < 7
        q15 = q[T.CELLS15] / q[T.CELLS15].sum()
        marg = min(float(q15 @ (f15[d - 1] - f15[j - 1])) for j in range(1, 7) if j != d)
        res[d] = {"lambda": lam, "model_A_margin": marg, "published_margin": r["ml_margin_top1_vs_top2"]}
    json.dump(res, open(out, "w"), indent=1)
    print(res)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
