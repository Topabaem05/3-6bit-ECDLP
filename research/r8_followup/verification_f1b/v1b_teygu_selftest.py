"""V-F1b: self-test of the key-2 style LP bound (correct case + deliberately wrong bounds).

usage: python -I v1b_teygu_selftest.py <out.json> [tables=400]
For random laws we sample decoder counts, keep tables whose decoder output is the true key, compute the
realised rule-S pair log e-value E^{d,i*} on the TEYGU template statistic, and compare it with the LP bound
computed only from (n_f, rounded margin).  A valid bound is never exceeded; two mutated bounds must fail.
"""
import json
import math
import sys

import numpy as np
from scipy.optimize import linprog

sys.path.insert(0, __file__.rsplit("/", 1)[0])
import vrs  # noqa: E402
import v1_teygu as T  # noqa: E402


def lp_bound(f15, d, nmax, m_hi):
    best = -np.inf
    for i in range(1, 7):
        if i == d:
            continue
        delta = f15[d - 1] - f15[i - 1]
        b = float(np.max(-delta))
        for th in vrs.THETAS:
            g = np.log1p(th * delta / b)
            r = linprog(-g, A_ub=np.ones((1, 15)), b_ub=[nmax], A_eq=(delta - m_hi)[None, :], b_eq=[0.0],
                        bounds=[(0, None)] * 15, method="highs")
            if r.status == 0:
                best = max(best, -r.fun)
    return best


def main(out, tables=400):
    pts = T.enumerate_points()
    G = pts[1]
    laws = {d: T.ideal_law(pts, G, T.ec_mul(d, G)).sum(axis=2).ravel() for d in range(1, 7)}
    F = T.score_table(T.template_formula())
    f15 = F[:, T.CELLS15]
    rng = np.random.default_rng(99)
    n_ok = viol = viol_half_n = viol_noround = 0
    ratios = []
    while n_ok < tables:
        d = int(rng.integers(1, 7))
        mu = rng.uniform(0.3, 0.97)
        noise = rng.dirichlet(np.ones(16) * rng.uniform(0.5, 5))
        q = (1 - mu) * laws[d] + mu * noise
        N = int(rng.integers(500, 4000))
        cnt = rng.multinomial(N, q).astype(float)
        c15 = cnt[T.CELLS15]
        nf = c15.sum()
        S = f15 @ c15 / nf
        order = np.argsort(-S)
        if order[0] + 1 != d:
            continue
        istar = order[1] + 1
        margin = S[d - 1] - S[istar - 1]
        m_hi = math.floor(margin * 1e5 + 0.5) / 1e5 + 0.5e-5
        delta = f15[d - 1] - f15[istar - 1]
        b = float(np.max(-delta))
        realised = vrs.logsumexp(np.log(1 / 12) + np.array([float(c15 @ np.log1p(th * delta / b)) for th in vrs.THETAS]))
        bd = lp_bound(f15, d, nf, m_hi)
        n_ok += 1
        ratios.append(realised / bd if bd > 0 else 0.0)
        if realised > bd + 1e-9:
            viol += 1
        # mutated bound 1: half the shot count
        if realised > lp_bound(f15, d, nf / 2, m_hi) + 1e-9:
            viol_half_n += 1
        # mutated bound 2: margin taken 30% too small
        if realised > lp_bound(f15, d, nf, 0.7 * margin) + 1e-9:
            viol_noround += 1
    res = {"tables": n_ok, "violations_valid_bound": viol, "max_realised_over_bound": float(max(ratios)),
           "violations_mutated_half_n": viol_half_n, "violations_mutated_margin_x0.7": viol_noround}
    json.dump(res, open(out, "w"), indent=1)
    print(res)


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 400)
