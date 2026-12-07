"""p2_kfg.py -- independent check of PART A section A4 (KF-G) and Lemma A1 (A1.12).

Usage: /Users/topamini/code/양자연구/.venv/bin/python -I -B p2_kfg.py out/p2_kfg.json

(1) own KF-G from (A4.1)-(A4.4) vs the pinned kfg_v41.kfg_log_e on random and degenerate 256-cell tables;
    floor (A4.8) and a table that attains it.
(2) exact enumeration on small grids (own enumerator; generalised smoothing +1/2 per cell / per marginal value):
    validity under product laws (E[E] <= 1, max_c0 E[E|c0] <= 1, P(E >= 1/a) <= a), Gibbs step pointwise,
    and the negative control (numerator fitted on D1) at n1 = 4, 8, 16, 24 (2x2 uniform).
(3) Lemma A1: exact E[E | c0] <= rho^{n1} and P(E >= 1/a) <= a rho^{n1} for a near-product 2x2 law.
(4) KF-G at full size (n0 = 2048, n1 = 6144) under an exact product law (K-median KF marginals are NOT used;
    a generic skewed product law): Monte Carlo of mean E and P(log E >= ln(1/a)) for loose a.
"""
from __future__ import annotations

import importlib.util
import itertools
import json
import math
import os
import sys

import numpy as np

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
LAMS = (0.1, 0.3, 0.5, 0.8)


def own_kfg(d0, d1, A=16, B=16, lams=LAMS):
    d0 = np.asarray(d0, float).reshape(A, B)
    d1 = np.asarray(d1, float).reshape(A, B)
    n0, n1 = d0.sum(), d1.sum()
    emp = (d0 + 0.5) / (n0 + A * B / 2)
    pa = (d0.sum(1) + 0.5) / (n0 + A / 2)
    pb = (d0.sum(0) + 0.5) / (n0 + B / 2)
    prod = np.outer(pa, pb)
    nums = []
    for l in lams:
        Q = l * emp + (1 - l) * prod
        nums.append(float((d1 * np.log(Q)).sum()))
    a1, b1 = d1.sum(1), d1.sum(0)
    den = sum(float((m[m > 0] * np.log(m[m > 0] / n1)).sum()) for m in (a1, b1))
    mx = max(nums)
    return mx + math.log(sum(math.exp(x - mx) for x in nums) / len(nums)) - den, [l * emp + (1 - l) * prod for l in lams]


def comps(n, k):
    if k == 1:
        yield (n,)
        return
    for i in range(n + 1):
        for rest in comps(n - i, k - 1):
            yield (i,) + rest


def logmult(c, p):
    n = sum(c)
    s = math.lgamma(n + 1)
    for ci, pi in zip(c, p):
        if ci:
            if pi == 0:
                return -math.inf
            s += ci * math.log(pi) - math.lgamma(ci + 1)
    return s


def exact_grid(pa, pb, n0, n1, fit_d1=False, alphas=(0.5, 0.2, 0.1)):
    A, B = len(pa), len(pb)
    p = np.outer(pa, pb).ravel()
    C1 = [np.array(c, float) for c in comps(n1, A * B)]
    W1 = np.array([logmult(c, p) for c in C1])
    keep = W1 > -math.inf
    C1 = [c for c, k in zip(C1, keep) if k]
    W1 = np.exp(W1[keep])
    EE, maxc, gib, rej = 0.0, 0.0, -math.inf, {a: 0.0 for a in alphas}
    for c0 in comps(n0, A * B):
        w0 = logmult(c0, p)
        if w0 == -math.inf:
            continue
        w0 = math.exp(w0)
        cond = 0.0
        for c1, w1 in zip(C1, W1):
            le, Qs = own_kfg(c1 if fit_d1 else np.array(c0, float), c1, A, B)
            cond += w1 * math.exp(le)
            for a in alphas:
                if le >= math.log(1 / a) - 1e-12:
                    rej[a] += w0 * w1
            m = c1 > 0
            lpd = float((c1[m] * np.log(p[m])).sum())
            a1, b1 = c1.reshape(A, B).sum(1), c1.reshape(A, B).sum(0)
            den = sum(float((x[x > 0] * np.log(x[x > 0] / n1)).sum()) for x in (a1, b1))
            gib = max(gib, lpd - den)
        EE += w0 * cond
        maxc = max(maxc, cond)
    return dict(pa=list(pa), pb=list(pb), n0=n0, n1=n1, fit_d1=fit_d1, E_mean=EE, max_E_given_c0=maxc,
                gibbs_max=gib, P_rej_over_a={str(a): rej[a] / a for a in alphas})


def rho_star_2x2(P, grid=4001):
    """brute force over product laws on a 2x2 grid (pa, pb in (0,1)), refined twice."""
    best = (math.inf, None)
    lo_a, hi_a, lo_b, hi_b = 1e-6, 1 - 1e-6, 1e-6, 1 - 1e-6
    for _ in range(4):
        A = np.linspace(lo_a, hi_a, 401)
        Bv = np.linspace(lo_b, hi_b, 401)
        pa = np.stack([A, 1 - A], 1)
        pb = np.stack([Bv, 1 - Bv], 1)
        R = np.max(P[None, None, :, :] / (pa[:, None, :, None] * pb[None, :, None, :]), axis=(2, 3))
        i, j = np.unravel_index(np.argmin(R), R.shape)
        if R[i, j] < best[0]:
            best = (float(R[i, j]), (float(A[i]), float(Bv[j])))
        da, db = (hi_a - lo_a) / 40, (hi_b - lo_b) / 40
        lo_a, hi_a = max(1e-9, A[i] - da), min(1 - 1e-9, A[i] + da)
        lo_b, hi_b = max(1e-9, Bv[j] - db), min(1 - 1e-9, Bv[j] + db)
    return best


def lemma_A1(P, n0, n1, alphas=(0.5, 0.2, 0.1)):
    A, B = P.shape
    rho, arg = rho_star_2x2(P)
    p = P.ravel()
    C1 = [np.array(c, float) for c in comps(n1, A * B)]
    W1 = np.exp(np.array([logmult(c, p) for c in C1]))
    maxc, EE, rej = 0.0, 0.0, {a: 0.0 for a in alphas}
    for c0 in comps(n0, A * B):
        w0 = math.exp(logmult(c0, p))
        cond = 0.0
        for c1, w1 in zip(C1, W1):
            le, _ = own_kfg(np.array(c0, float), c1, A, B)
            cond += w1 * math.exp(le)
            for a in alphas:
                if le >= math.log(1 / a) - 1e-12:
                    rej[a] += w0 * w1
        maxc = max(maxc, cond)
        EE += w0 * cond
    return dict(P=P.tolist(), mi=float((P * np.log(P / np.outer(P.sum(1), P.sum(0)))).sum()), rho_star=rho,
                rho_pow_n1=rho ** n1, n0=n0, n1=n1, max_E_given_c0=maxc, E_mean=EE,
                bound_ok=bool(maxc <= rho ** n1 * (1 + 1e-12)),
                P_rej={str(a): rej[a] for a in alphas},
                P_rej_bound={str(a): a * rho ** n1 for a in alphas},
                P_rej_ok=bool(all(rej[a] <= a * rho ** n1 * (1 + 1e-12) for a in alphas)))


def main(out):
    res = {}
    spec = importlib.util.spec_from_file_location("kfg_v41_cmp", os.path.join(ROOT, "w13_campaign_v4_1", "protocol",
                                                                              "kfg_v41.py"))
    K = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(K)
    rng = np.random.default_rng(20261207)
    # (1) frozen vs own
    diffs = []
    for t in range(300):
        P = rng.dirichlet(np.full(256, 0.3 if t % 3 else 5.0))
        x = rng.choice(256, size=8192, p=P)
        d0, d1 = K.split_counts(x)
        lf = float(K.kfg_log_e(d0, d1)[0])
        lo, _ = own_kfg(d0, d1)
        diffs.append(abs(lf - lo))
    # degenerate tables
    deg = []
    for cell in (0, 17, 255):
        x = np.full(8192, cell)
        d0, d1 = K.split_counts(x)
        lf = float(K.kfg_log_e(d0, d1)[0])
        lo, Qs = own_kfg(d0, d1)
        deg.append(dict(cell=cell, frozen=lf, own=lo, min_Q_lambda01=float(Qs[0].min())))
    floor = 0.1 / (2 * (2048 + 128)) + 0.9 / (4 * (2048 + 8) ** 2)
    res["kfg_impl"] = dict(n_tables=300, max_abs_logE_diff=max(diffs), degenerate=deg, floor_A4_8=floor,
                           floor_attained=bool(abs(deg[0]["min_Q_lambda01"] - floor) < 1e-15),
                           threshold=K.threshold(), split=[K.SPLIT_NUM, K.SPLIT_DEN])
    # (2) exact small grids
    laws = [([0.5, 0.5], [0.5, 0.5]), ([0.7, 0.3], [0.2, 0.8]), ([1.0, 0.0], [0.4, 0.6]),
            ([0.6, 0.4], [0.5, 0.3, 0.2]), ([0.9, 0.1], [0.05, 0.95]), ([0.5, 0.3, 0.2], [0.6, 0.4])]
    rows = []
    for pa, pb in laws:
        sizes = [(2, 6), (4, 12), (6, 18)] if len(pa) * len(pb) == 4 else [(2, 6), (3, 9)]
        for n0, n1 in sizes:
            rows.append(exact_grid(np.array(pa), np.array(pb), n0, n1))
    neg = [exact_grid(np.array([0.5, 0.5]), np.array([0.5, 0.5]), 0, n1, fit_d1=True) for n1 in (4, 8, 16, 24)]
    res["exact_correct"] = rows
    res["exact_negative"] = neg
    res["exact_summary"] = dict(
        max_E_mean=max(r["E_mean"] for r in rows), max_E_given_c0=max(r["max_E_given_c0"] for r in rows),
        max_gibbs=max(r["gibbs_max"] for r in rows),
        max_P_rej_over_a=max(max(r["P_rej_over_a"].values()) for r in rows),
        negative_E_mean={str(r["n1"]): r["E_mean"] for r in neg})
    # (3) Lemma A1 exact
    base = np.outer([0.6, 0.4], [0.3, 0.7])
    lemma = []
    for d in (0.002, 0.01, 0.03):
        P = base + d * np.array([[1, -1], [-1, 1]])
        lemma.append(lemma_A1(P, 3, 12))
    res["lemma_A1_exact"] = lemma
    # (4) full-size MC under an exact product law
    pa = rng.dirichlet(np.full(16, 2.0)); pb = rng.dirichlet(np.full(16, 2.0))
    p = np.outer(pa, pb).ravel()
    T = 20000
    d0 = rng.multinomial(2048, p, size=T).astype(float)
    d1 = rng.multinomial(6144, p, size=T).astype(float)
    le = K.kfg_log_e(d0, d1)
    res["full_size_product_mc"] = dict(T=T, mean_E=float(np.exp(le).mean()), max_logE=float(le.max()),
                                       P_logE_ge_ln2=float((le >= math.log(2)).mean()),
                                       P_logE_ge_ln10=float((le >= math.log(10)).mean()))
    json.dump(res, open(out, "w"), indent=1)
    print(json.dumps(dict(kfg_impl=res["kfg_impl"], exact_summary=res["exact_summary"],
                          lemma=[{k: v for k, v in r.items() if k != "P"} for r in lemma],
                          full=res["full_size_product_mc"]), indent=1))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "out", "p2_kfg.json"))
