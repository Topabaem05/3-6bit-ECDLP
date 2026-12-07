"""a2_kfg_exact.py -- PART A numbers for section (A4): KF-G is an e-value under every i.i.d. product law.

Usage:  python -I -B a2_kfg_exact.py out/a2_kfg_exact.json

Own implementation (not the producer's kfg_v41.py) of the KF-G statistic on a small A x B grid, with the registered
smoothing generalised to the grid:  Emp = (c0 + 1/2)/(n0 + AB/2),  pa = (c0_u + 1/2)/(n0 + A/2),
pb = (c0_v + 1/2)/(n0 + B/2),  Qhat_l = l Emp + (1 - l) pa x pb,  l in {0.1, 0.3, 0.5, 0.8},
E = mean_l prod_{D1} Qhat_l(x) / prod_{D1} phat_a(u) phat_b(v)  (D1 marginal MLEs).
Exact enumeration (no Monte Carlo): c0 ~ Mult(n0, p) and c1 ~ Mult(n1, p) independent (i.i.d. rows, index split).
Checks for each product law p:
  (i)   sum_x Qhat_l = 1 and Qhat_l > 0 for every c0;
  (ii)  the Gibbs step: denominator >= prod_{D1} p(x_t) for every table (pointwise);
  (iii) E[Etilde | c0] = (sum_{p>0} Qhat)^{n1} <= 1, Etilde = mean_l prod Qhat_l / p  (closed form vs enumeration);
  (iv)  max_{c0} E[E | c0] <= 1 and E[E] <= 1;  P(E >= 1/a) <= a for a in {0.5, 0.2, 0.1}.
Negative control: the same statistic with Qhat fitted on D1 itself (no split) -- E[E] > 1 is expected.
"""
from __future__ import annotations

import itertools
import json
import math
import os
import sys

import numpy as np

LAMS = (0.1, 0.3, 0.5, 0.8)


def compositions(n, k):
    for c in itertools.combinations(range(n + k - 1), k - 1):
        prev, out = -1, []
        for x in c:
            out.append(x - prev - 1)
            prev = x
        out.append(n + k - 1 - prev - 1)
        yield np.array(out, dtype=float)


def log_mult(c, p):
    n = c.sum()
    if np.any((p == 0) & (c > 0)):
        return -math.inf
    m = c > 0
    return math.lgamma(n + 1) - sum(math.lgamma(x + 1) for x in c) + float((c[m] * np.log(p[m])).sum())


def qhat(c0, A, B):
    n0 = c0.sum()
    C = c0.reshape(A, B)
    emp = (c0 + 0.5) / (n0 + A * B / 2)
    pa = (C.sum(1) + 0.5) / (n0 + A / 2)
    pb = (C.sum(0) + 0.5) / (n0 + B / 2)
    prod = np.outer(pa, pb).ravel()
    return [l * emp + (1 - l) * prod for l in LAMS]


def log_den(c1, A, B):
    n1 = c1.sum()
    C = c1.reshape(A, B)
    out = 0.0
    for m in (C.sum(1), C.sum(0)):
        k = m > 0
        out += float((m[k] * np.log(m[k] / n1)).sum())
    return out


def log_e(Qs, c1, A, B):
    nums = [float((c1 * np.log(Q)).sum()) for Q in Qs]
    mx = max(nums)
    return mx + math.log(sum(math.exp(x - mx) for x in nums) / len(nums)) - log_den(c1, A, B)


def run(name, pa, pb, n0, n1, fit_on_d1=False):
    A, B = len(pa), len(pb)
    p = np.outer(pa, pb).ravel()
    c0s = list(compositions(n0, A * B))
    c1s = list(compositions(n1, A * B))
    lw1 = np.array([log_mult(c, p) for c in c1s])
    E_mean, max_cond, max_cond_tilde, closed_gap, gibbs_gap, min_q, sum_err = 0.0, 0.0, 0.0, 0.0, -math.inf, 1.0, 0.0
    rej = {a: 0.0 for a in (0.5, 0.2, 0.1)}
    for c0 in c0s:
        lw0 = log_mult(c0, p)
        if lw0 == -math.inf:
            continue
        w0 = math.exp(lw0)
        cond, cond_t = 0.0, 0.0
        Qs = None if fit_on_d1 else qhat(c0, A, B)
        if Qs is not None:
            min_q = min(min_q, min(float(Q.min()) for Q in Qs))
            sum_err = max(sum_err, max(abs(float(Q.sum()) - 1) for Q in Qs))
        for c1, lw in zip(c1s, lw1):
            if lw == -math.inf:
                continue
            Qc = qhat(c1, A, B) if fit_on_d1 else Qs
            le = log_e(Qc, c1, A, B)
            e = math.exp(le)
            cond += math.exp(lw) * e
            for a in rej:
                if le >= math.log(1 / a) - 1e-12:
                    rej[a] += w0 * math.exp(lw)
            if not fit_on_d1:
                m = c1 > 0
                lpd = float((c1[m] * np.log(p[m])).sum())          # log prod_{D1} p(x_t)
                gibbs_gap = max(gibbs_gap, lpd - log_den(c1, A, B))   # must be <= 0
                et = np.mean([math.exp(float((c1[m] * (np.log(Q[m]) - np.log(p[m]))).sum())) for Q in Qs])
                cond_t += math.exp(lw) * et
        E_mean += w0 * cond
        max_cond = max(max_cond, cond)
        if not fit_on_d1:
            closed = float(np.mean([(Q[p > 0].sum()) ** n1 for Q in Qs]))
            closed_gap = max(closed_gap, abs(closed - cond_t))
            max_cond_tilde = max(max_cond_tilde, cond_t)
    return dict(law=name, grid=[A, B], n0=n0, n1=n1, fit_on_d1=fit_on_d1, n_c0=len(c0s), n_c1=len(c1s),
                E_mean=E_mean, max_cond_E_given_c0=max_cond, max_cond_Etilde=max_cond_tilde,
                closed_vs_enum_Etilde_maxgap=closed_gap, gibbs_max_gap=gibbs_gap,
                min_qhat=min_q, max_abs_sum_minus_1=sum_err,
                P_reject_over_a={str(a): rej[a] / a for a in rej})


def main(out):
    laws = [("2x2 uniform", [0.5, 0.5], [0.5, 0.5]),
            ("2x2 skew", [0.7, 0.3], [0.2, 0.8]),
            ("2x2 u-degenerate", [1.0, 0.0], [0.4, 0.6]),
            ("2x3 skew", [0.6, 0.4], [0.5, 0.3, 0.2])]
    rows = []
    for name, pa, pb in laws:
        sizes = [(2, 6), (4, 12), (6, 18)] if len(pb) == 2 else [(2, 6), (3, 9)]
        for n0, n1 in sizes:
            rows.append(run(name, np.array(pa), np.array(pb), n0, n1))
    neg = []
    for n1 in (4, 8, 16, 24):
        neg.append(run("2x2 uniform", np.array([0.5, 0.5]), np.array([0.5, 0.5]), 2, n1, fit_on_d1=True))
    summ = dict(
        correct_max_E_mean=max(r["E_mean"] for r in rows),
        correct_max_cond_E=max(r["max_cond_E_given_c0"] for r in rows),
        correct_max_cond_Etilde=max(r["max_cond_Etilde"] for r in rows),
        correct_max_closed_gap=max(r["closed_vs_enum_Etilde_maxgap"] for r in rows),
        correct_max_gibbs_gap=max(r["gibbs_max_gap"] for r in rows),
        correct_max_sum_err=max(r["max_abs_sum_minus_1"] for r in rows),
        correct_min_qhat=min(r["min_qhat"] for r in rows),
        correct_max_P_reject_over_a=max(max(r["P_reject_over_a"].values()) for r in rows),
        negative_E_mean_by_n1={str(r["n1"]): r["E_mean"] for r in neg},
    )
    res = dict(rows=rows, negative_control=neg, summary=summ)
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with open(out, "w") as f:
        json.dump(res, f, indent=1)
    print(json.dumps(summ, indent=1))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "out",
                                                           "a2_kfg_exact.json"))
