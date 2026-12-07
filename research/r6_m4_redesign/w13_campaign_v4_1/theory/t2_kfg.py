"""t2_kfg.py -- checks of Proposition 2' (KF-G is an e-value under i.i.d. product laws) in THEOREM_v4_1.md.

Usage: python -I -B t2_kfg.py out/t2_kfg.json [T_mc]
 (a) structure: every Qhat_l is a probability law, strictly positive, >= the analytic floor, for extreme D0 tables;
 (b) equivalence of this file's KF-G (written from the formula in THEOREM_v4_1 eq. 2.7-2.10) with the producer's
     kfg() (byte copy in ./sources, AST-loaded);
 (c) EXACT enumeration on small grids (alphabet A x B, same formula with constants AB/2, A/2, B/2):
     correct case  : i.i.d. product laws -> E[E] <= 1, max_D0 E[E | D0] <= 1, P(E >= 1/a) <= a, E <= E~ pointwise;
     incorrect case: numerator fitted on D1 itself (no split) -> E[E] > 1 under a product law;
     alternative   : a dependent (copy-type) law -> E[E] > 1 (power, not a validity statement);
 (d) Monte Carlo at N = 8,192 with the registered split: alarm counts at loose alpha under exact product laws
     (uniform, products of the KF / KF0 marginals), under the noisy KF laws, and power under KF + copy noise.
"""
from __future__ import annotations

import math
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tlib as T  # noqa: E402

ALPHAS_MC = (0.5, 0.1, 0.01, 1e-3)


def part_a():
    rng = np.random.default_rng(T.seed_of("t2a"))
    tabs = []
    for n0 in (1, 7, 2048):
        tabs.append(np.eye(256)[[0, 17, 255]] * n0)                         # all mass in one cell
        tabs.append(rng.multinomial(n0, np.full(256, 1 / 256), size=50))
        p = rng.dirichlet(np.full(256, 0.05))
        tabs.append(rng.multinomial(n0, p, size=50))
    c0 = np.vstack(tabs).astype(float)
    Q = T.kfg_qhat(c0)
    n0 = c0.sum(1)
    floor = np.array([[l * 0.5 / (n + 128) + (1 - l) * (0.5 / (n + 8)) ** 2 for l in T.LAMBDAS] for n in n0])
    return dict(n_tables=int(c0.shape[0]), max_abs_sum_minus_1=float(np.abs(Q.sum(2) - 1).max()),
                min_qhat=float(Q.min()), min_qhat_over_floor=float((Q.min(2) / floor).min()),
                all_positive=bool((Q > 0).all()))


def stress_copy(P, eps):
    """N1 record-level copy: with probability eps, v <- u."""
    pa = P.sum(1)
    C = np.zeros_like(P)
    C[np.arange(16), np.arange(16)] = pa
    return (1 - eps) * P + eps * C


def draw(P, n, size, rng):
    return rng.multinomial(n, P.ravel() / P.sum(), size=size).astype(float)


def part_b(kf):
    rng = np.random.default_rng(T.seed_of("t2b"))
    prod = T.producer_kfg()
    worst = 0.0
    n = 0
    for s in ("K-median", "K-mcm5", "K-median-x2.5"):
        for P in (kf[s], stress_copy(kf[s], 0.2), np.full((16, 16), 1 / 256)):
            d0, d1 = draw(P, T.N0, 500, rng), draw(P, T.N1, 500, rng)
            a = T.kfg_log_e(d0, d1)
            b = prod(d0, d1)
            worst = max(worst, float(np.abs(a - b).max()))
            n += len(a)
    return dict(n_tables=n, max_abs_diff_logE=worst)


def exact_case(A, B, n0, n1, P, fit_on_d1=False, alphas=(0.5, 0.2, 0.1)):
    """Exact E[E], max_D0 E[E | D0], P(E >= 1/a), and the pointwise Gibbs check, by full enumeration."""
    p = P.ravel()
    C1 = T.compositions(n1, A * B).astype(float)
    lp1 = T.log_multinomial_pmf(C1, p)
    w1 = np.exp(lp1)
    den = T.kfg_den(C1, A, B)
    if fit_on_d1:                                     # incorrect: numerator fitted on the same data (no split)
        Q = T.kfg_qhat(C1, A, B)                      # (n_tables, L, AB)
        nums = np.einsum("tx,tlx->tl", C1, np.log(Q))
        le = T.logmeanexp(nums, 1) - den
        E = np.exp(le)
        return dict(grid=[A, B], n1=n1, fit_on_d1=True, E_mean=float((w1 * E).sum()),
                    P_reject={str(a): float(w1[le >= math.log(1 / a)].sum()) for a in alphas})
    C0 = T.compositions(n0, A * B).astype(float)
    w0 = np.exp(T.log_multinomial_pmf(C0, p))
    keep0 = w0 > 0
    C0, w0 = C0[keep0], w0[keep0]
    keep1 = w1 > 0
    C1, w1, den = C1[keep1], w1[keep1], den[keep1]
    Q = T.kfg_qhat(C0, A, B)                          # (n0tab, L, AB)
    logQ = np.log(Q)
    nums = np.einsum("sx,tlx->tsl", C1, logQ)          # (n0tab, n1tab, L)
    le = T.logmeanexp(nums, 2) - den[None, :]
    E = np.exp(le)
    cond = (E * w1[None, :]).sum(1)                   # E[E | D0]
    # Gibbs step: denominator >= prod p(x_t) for the true product law (where p > 0)
    with np.errstate(divide="ignore"):
        lpx = np.where(C1 > 0, C1 * np.log(np.where(p > 0, p, 1.0))[None, :], 0).sum(1)
    gibbs_gap = float((lpx - den).max())              # must be <= 0 (up to rounding)
    tilde = np.exp(T.logmeanexp(nums - lpx[None, :, None], 2))
    pointwise = float((le - np.log(tilde)).max())     # E <= E~ pointwise  -> <= 0
    supp = p > 0
    cond_tilde_formula = np.mean([(Q[:, l, :][:, supp].sum(1)) ** n1 for l in range(len(T.LAMBDAS))], axis=0)
    cond_tilde_enum = (tilde * w1[None, :]).sum(1)
    return dict(grid=[A, B], n0=n0, n1=n1, fit_on_d1=False, n_tables=[int(C0.shape[0]), int(C1.shape[0])],
                E_mean=float((w0 * cond).sum()), max_cond_E_given_D0=float(cond.max()),
                P_reject={str(a): float((w0[:, None] * w1[None, :] * (le >= math.log(1 / a))).sum()) for a in alphas},
                gibbs_max_gap=gibbs_gap, pointwise_E_minus_Etilde_max=pointwise,
                cond_Etilde_formula_vs_enum_maxdiff=float(np.abs(cond_tilde_formula - cond_tilde_enum).max()),
                max_cond_Etilde=float(cond_tilde_enum.max()))


def part_c():
    rows = []
    prods = {
        "2x2 uniform": (2, 2, np.outer([0.5, 0.5], [0.5, 0.5])),
        "2x2 skew": (2, 2, np.outer([0.7, 0.3], [0.2, 0.8])),
        "2x2 u-degenerate": (2, 2, np.outer([1.0, 0.0], [0.4, 0.6])),
        "2x3 skew": (2, 3, np.outer([0.6, 0.4], [0.5, 0.3, 0.2])),
        "3x3 skew": (3, 3, np.outer([0.5, 0.3, 0.2], [0.1, 0.6, 0.3])),
    }
    sizes = {(2, 2): [(2, 4), (4, 8), (6, 12)], (2, 3): [(3, 6), (4, 8)], (3, 3): [(3, 5), (4, 6)]}
    for name, (A, B, P) in prods.items():
        for n0, n1 in sizes[(A, B)]:
            r = exact_case(A, B, n0, n1, P)
            r.update(law=name, kind="product (correct case)")
            rows.append(r)
    for name, (A, B, P) in [("2x2 uniform", prods["2x2 uniform"]), ("2x2 skew", prods["2x2 skew"]),
                            ("3x3 skew", prods["3x3 skew"])]:
        for n1 in (4, 8, 12, 24, 48) if A * B == 4 else (5, 6, 9):
            r = exact_case(A, B, 0, n1, P, fit_on_d1=True)
            r.update(law=name, kind="product, numerator fitted on D1 (incorrect: no split)")
            rows.append(r)
    for eps in (0.3, 0.6):
        P = (1 - eps) * np.outer([0.5, 0.5], [0.5, 0.5]) + eps * np.diag([0.5, 0.5])
        for n0, n1 in [(4, 8), (6, 12)]:
            r = exact_case(2, 2, n0, n1, P)
            r.update(law=f"2x2 copy eps={eps}", kind="dependent law (alternative; power)")
            rows.append(r)
    corr = [r for r in rows if r["kind"].startswith("product (correct")]
    inc = [r for r in rows if "incorrect" in r["kind"]]
    alt = [r for r in rows if "alternative" in r["kind"]]
    summ = dict(
        correct_max_E_mean=max(r["E_mean"] for r in corr),
        correct_max_cond_E=max(r["max_cond_E_given_D0"] for r in corr),
        correct_max_P_reject_over_alpha=max(v / float(a) for r in corr for a, v in r["P_reject"].items()),
        correct_max_gibbs_gap=max(r["gibbs_max_gap"] for r in corr),
        correct_max_pointwise=max(r["pointwise_E_minus_Etilde_max"] for r in corr),
        correct_max_cond_Etilde=max(r["max_cond_Etilde"] for r in corr),
        incorrect_min_E_mean=min(r["E_mean"] for r in inc),
        incorrect_max_E_mean=max(r["E_mean"] for r in inc),
        incorrect_max_P_reject_over_alpha=max(v / float(a) for r in inc for a, v in r["P_reject"].items()),
        alternative_max_E_mean=max(r["E_mean"] for r in alt),
    )
    return dict(rows=rows, summary=summ)


def part_d(kf, kf0, Tmc):
    rng = np.random.default_rng(T.seed_of("t2d"))
    laws = {"uniform (product)": np.full((16, 16), 1 / 256)}
    for s in T.SETTINGS:
        laws[f"KF {s} marginal product"] = np.outer(kf[s].sum(1), kf[s].sum(0))
    laws["KF0 K-median marginal product"] = np.outer(kf0["K-median"].sum(1), kf0["K-median"].sum(0))
    noisy = {f"KF {s} noisy (not exact product)": kf[s] for s in T.SETTINGS}
    power = {f"KF K-median + copy eps={e}": stress_copy(kf["K-median"], e) for e in (0.05, 0.1, 0.2)}
    out = {}
    t0 = time.time()
    for group, dct in (("product", laws), ("noisy_KF", noisy), ("power", power)):
        for name, P in dct.items():
            le = np.empty(0)
            for _ in range(Tmc // 5000):
                d0, d1 = draw(P, T.N0, 5000, rng), draw(P, T.N1, 5000, rng)
                le = np.concatenate([le, T.kfg_log_e(d0, d1)])
            out[name] = dict(group=group, T=int(le.size), max_logE=float(le.max()), median_logE=float(np.median(le)),
                             alarms={str(a): int((le >= math.log(1 / a)).sum()) for a in ALPHAS_MC},
                             mean_E=float(np.exp(le).mean()))
    prod_rows = [v for v in out.values() if v["group"] == "product"]
    summ = dict(
        product_laws=len(prod_rows), tables_per_law=Tmc,
        product_any_violation=any(v["alarms"][str(a)] > a * v["T"] + 3 * math.sqrt(a * v["T"]) + 1
                                  for v in prod_rows for a in ALPHAS_MC),
        product_alarms_alphaKF=sum(v["alarms"][str(1e-3)] for v in prod_rows),
        product_max_logE=max(v["max_logE"] for v in prod_rows),
        noisy_alarms_alphaKF=sum(v["alarms"][str(1e-3)] for v in out.values() if v["group"] == "noisy_KF"),
        noisy_alarms_alpha_0_1=sum(v["alarms"][str(0.1)] for v in out.values() if v["group"] == "noisy_KF"),
        noisy_max_logE=max(v["max_logE"] for v in out.values() if v["group"] == "noisy_KF"),
        power_alarm_rate_alphaKF={k: v["alarms"][str(1e-3)] / v["T"] for k, v in out.items() if v["group"] == "power"},
        threshold_ln_1e3=math.log(1e3), seconds=round(time.time() - t0, 1))
    return dict(laws=out, summary=summ)


def main(out, Tmc):
    t0 = time.time()
    kf, kf0 = T.kf_laws(), T.kf0_laws()
    a = part_a(); print("a", a)
    b = part_b(kf); print("b", b)
    c = part_c(); print("c", c["summary"])
    d = part_d(kf, kf0, Tmc); print("d", d["summary"])
    T.dump(dict(structure=a, equivalence_with_producer=b, exact_small_grids=c, mc_N8192=d,
                seconds=round(time.time() - t0, 1)), out)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(T.OUT, "t2_kfg.json"),
         int(sys.argv[2]) if len(sys.argv) > 2 else 20000)
