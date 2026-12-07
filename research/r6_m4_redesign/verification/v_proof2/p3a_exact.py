"""p3a_exact.py -- V-proof2 task 3 (exact part): loose-alpha calibration of rule S v3 (alpha in {0.1, 0.01}).

Exact computations (no Monte Carlo) with the independent implementation vp2lib.Rule (constants from prereg v3):

 X1  pair test (j, d) on two-point laws that sit EXACTLY on the class-(ii) boundary E[f_j - f_d] = 0.
     (a) every realizable two-point boundary law (all 90 ordered pairs x all (positive cell, negative cell)), exact
         binomial, N in NSMALL;  (b) a continuous grid of normalised increments (y-, y+) covering every realizable
         law, exact binomial, N in NGRID.  Theorem 1/2: P(E^{jd}_N >= 1/alpha) <= alpha.
 X2  FULL v3 decision (pair tests + uniqueness + independence with the v3 D0 tie rule) on two-point laws, exact by
     enumerating (k0, k1) = (D0 count, D1 count) of the first cell:  (a) class-(ii) boundary laws where d and j are
     tied weak maximisers (both labels checked), (b) two-point PRODUCT laws (same row or same column; class (i)).
 X3  FULL v3 decision on small-support PRODUCT laws at small N, exact enumeration of all (D0, D1) count tables,
     including supports that create exact D0 key ties (rows u in {0, 8} and mirror pairs): E[E_I], P(E_I >= 1/alpha),
     P(any certification), max_D0 E[E_I | D0] (the conditional e-value property that Theorem 3 uses).
Output: out/p3a_exact.json (aggregates; laws are described by cells/keys, no file IDs).
usage: python -I p3a_exact.py [H|L|both]
"""
import itertools
import json
import math
import os
import sys
import time

import numpy as np
from scipy.special import gammaln

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vp2lib as V

HERE = os.path.dirname(os.path.abspath(__file__))
ALPHAS = [0.1, 0.01]
NSMALL = [1, 2, 3, 4, 5, 6, 7, 8, 10, 12, 16, 24, 32, 64, 128, 256]
NGRID = [1, 2, 3, 4, 5, 6, 8, 12, 16, 32, 64, 128, 256, 512, 1024, 2048, 4096, 8192]


def binom_pmf(n, p):
    """(n+1,) exact binomial pmf via log-gamma (p in (0, 1))."""
    k = np.arange(n + 1)
    lp = gammaln(n + 1) - gammaln(k + 1) - gammaln(n - k + 1) + k * math.log(p) + (n - k) * math.log1p(-p)
    return np.exp(lp)


def binom_pmf_vec(n, p):
    """(len(p), n+1) binomial pmfs."""
    k = np.arange(n + 1)[None, :]
    p = np.asarray(p, float)[:, None]
    lp = gammaln(n + 1) - gammaln(k + 1) - gammaln(n - k + 1) + k * np.log(p) + (n - k) * np.log1p(-p)
    return np.exp(lp)


def lse_last(a):
    m = a.max(axis=-1, keepdims=True)
    return (m + np.log(np.exp(a - m).sum(axis=-1, keepdims=True)))[..., 0]


# ------------------------------------------------------------------------------------------------ X1 pair test
def pair_reject_prob(y1, y2, N, theta, thr_list, chunk=4000):
    """exact P(log E_N >= thr) for i.i.d. increments Y in {y1 (>0), y2 (<0)} with E[Y] = 0, for arrays y1, y2.
    log E_N(K) = log mean_k prod (1 + theta_k Y)  with K = number of y1 shots ~ Binom(N, w), w = -y2/(y1 - y2).
    Returns (len(y1), len(thr_list))."""
    y1 = np.asarray(y1, float)
    y2 = np.asarray(y2, float)
    out = np.zeros((y1.size, len(thr_list)))
    K = np.arange(N + 1, dtype=float)
    lK = math.log(len(theta))
    for s in range(0, y1.size, chunk):
        a1 = np.log1p(theta[None, :] * y1[s:s + chunk, None])            # (c, 12)
        a2 = np.log1p(theta[None, :] * np.maximum(y2[s:s + chunk, None], -1.0))
        L = lse_last(K[None, :, None] * a1[:, None, :] + (N - K)[None, :, None] * a2[:, None, :]) - lK   # (c, N+1)
        w = -y2[s:s + chunk] / (y1[s:s + chunk] - y2[s:s + chunk])
        P = binom_pmf_vec(N, w)
        for t, thr in enumerate(thr_list):
            out[s:s + chunk, t] = np.sum(P * (L >= thr), axis=1)
    return out


def x1_realizable(rule, Ns):
    """all 90 ordered pairs x all (positive, negative) cells of the normalised increment Y_jd."""
    res = {}
    thr = [-math.log(a) for a in ALPHAS]
    pos_all, neg_all, lab = [], [], []
    for j in range(V.NK):
        for d in range(V.NK):
            if j == d:
                continue
            y = rule.Y[j, d]
            p = np.unique(y[y > 1e-12])
            n = np.unique(y[y < -1e-12])
            P, Nn = np.meshgrid(p, n, indexing="ij")
            pos_all.append(P.ravel())
            neg_all.append(Nn.ravel())
            lab.append(np.full(P.size, j * 10 + d))
    pos_all, neg_all, lab = np.concatenate(pos_all), np.concatenate(neg_all), np.concatenate(lab)
    # deduplicate (y+, y-) pairs (rounded to 1e-13) -- the rejection probability depends only on them
    key = np.round(pos_all, 13) * 7.0 + np.round(neg_all, 13)
    _, idx = np.unique(key, return_index=True)
    ypos, yneg = pos_all[idx], neg_all[idx]
    for N in Ns:
        pr = pair_reject_prob(ypos, yneg, N, rule.theta, thr)
        rec = {}
        for t, a in enumerate(ALPHAS):
            i = int(np.argmax(pr[:, t]))
            rec[str(a)] = dict(max=float(pr[i, t]), y_plus=float(ypos[i]), y_minus=float(yneg[i]),
                               w=float(-yneg[i] / (ypos[i] - yneg[i])), violations=int(np.sum(pr[:, t] > a + 1e-12)))
        res[str(N)] = rec
    return dict(n_laws_distinct=int(ypos.size), n_laws_total=int(pos_all.size), by_N=res)


def x1_grid(rule, Ns, G=60):
    ymax = float(rule.Y.max())
    # union of a linear and a log-spaced grid in each coordinate (realizable increments go down to ~1e-4)
    yp = np.unique(np.concatenate([np.linspace(ymax / G, ymax, G), np.geomspace(1e-4, ymax, G)]))
    ym = -np.unique(np.concatenate([np.linspace(1.0 / G, 1.0, G), np.geomspace(1e-4, 1.0, G)]))
    P, M = np.meshgrid(yp, ym, indexing="ij")
    thr = [-math.log(a) for a in ALPHAS]
    res = {}
    for N in Ns:
        pr = pair_reject_prob(P.ravel(), M.ravel(), N, rule.theta, thr, chunk=max(1, 3_000_000 // (12 * (N + 1))))
        res[str(N)] = {str(a): dict(max=float(pr[:, t].max()),
                                    argmax=[float(P.ravel()[int(np.argmax(pr[:, t]))]),
                                            float(M.ravel()[int(np.argmax(pr[:, t]))])],
                                    violations=int(np.sum(pr[:, t] > a + 1e-12)))
                       for t, a in enumerate(ALPHAS)}
    return dict(grid=[int(yp.size), int(ym.size)], y_plus_range=[float(yp.min()), ymax],
                y_minus_range=[-1.0, float(ym.max())], by_N=res)


# ------------------------------------------------------------------------------------------------ X2 full decision, two-point laws
def profile_small(c0, B, M, iters=200):
    """exact profile ML on a reduced support: c0 (T, k), B (T, k), M (10, k) -> eta (T, 10), loglik (T, 10)."""
    T = c0.shape[0]
    D = M[None, :, :] - B[:, None, :]
    c = c0[:, None, :]
    Bb = B[:, None, :]

    def score(e):
        return np.sum(c * D / (Bb + e[:, :, None] * D), axis=2)

    lo, hi = np.zeros((T, V.NK)), np.ones((T, V.NK))
    g0, g1 = score(lo), score(hi)
    for _ in range(iters):
        mid = 0.5 * (lo + hi)
        pos = score(mid) > 0
        lo = np.where(pos, mid, lo)
        hi = np.where(pos, hi, mid)
        if np.all(np.nextafter(lo, 2.0) >= hi):
            break
    eta = 0.5 * (lo + hi)
    eta = np.where(g0 <= 0, 0.0, np.where(g1 >= 0, 1.0, eta))
    with np.errstate(divide="ignore"):
        ll = np.sum(np.where(c > 0, c * np.log(Bb + eta[:, :, None] * D), 0.0), axis=2)
    return eta, ll


def d0_qhat(rule, cells, d0counts):
    """for D0 count tables supported on `cells` (T, k): log Qhat_c on the support cells, per component -> list of (T, k)
    plus chosen keys.  Uses the rule's own background / tie logic on the reduced support (exact: the D0 likelihood only
    involves cells with D0 counts > 0, and Qhat is needed only on the law's support)."""
    T, k = d0counts.shape
    u = np.array([x // 16 for x in cells])
    v = np.array([x % 16 for x in cells])
    n0 = d0counts.sum(1).astype(float)
    out = []
    for comp in rule.comps:
        if comp["background"] == "uniform":
            B = np.full((T, k), 1.0 / V.NCELL)
        else:
            s = comp["s"]
            a0 = np.zeros((T, 16))
            b0 = np.zeros((T, 16))
            for c in range(k):
                a0[:, u[c]] += d0counts[:, c]
                b0[:, v[c]] += d0counts[:, c]
            pa = (a0 + s * rule.ref[None, :]) / (n0[:, None] + s)
            pb = (b0 + s * rule.ref[None, :]) / (n0[:, None] + s)
            B = pa[:, u] * pb[:, v]
        Msub = rule.M[:, cells]
        eta, ll = profile_small(d0counts.astype(float), B, Msub)
        key, size = rule.choose(ll)
        e = eta[np.arange(T), key]
        Qh = (1.0 - comp["eps"]) * (e[:, None] * Msub[key] + (1.0 - e[:, None]) * B) + comp["eps"] / V.NCELL
        out.append(dict(logQ=np.log(Qh), key=key, size=size))
    return out


def xlogx_counts(c, n):
    c = np.asarray(c, float)
    with np.errstate(divide="ignore", invalid="ignore"):
        t = np.where(c > 0, c * (np.log(np.where(c > 0, c, 1.0)) - math.log(n)), 0.0)
    return t


def full_decision_two_point(rule, x1, x2, w, N):
    """exact distribution of the full v3 decision for the law w*delta_x1 + (1-w)*delta_x2.
    Returns dict per alpha: P(cert key c) for c = 1..10, P(no cert), P(indep), E[E_I] (alpha-free), P(pair (j,d))."""
    n0, n1 = V.split_sizes(N)
    # pair statistics as a function of K = #x1 in all N shots
    K = np.arange(N + 1, dtype=float)
    LF1 = rule.LF[:, :, :, x1]                                      # (10, 10, 12)
    LF2 = rule.LF[:, :, :, x2]
    S = K[:, None, None, None] * LF1[None] + (N - K)[:, None, None, None] * LF2[None]   # (N+1, 10, 10, 12)
    LE = lse_last(S) - math.log(rule.K)
    LE[:, ~rule.offdiag] = np.nan
    Lm = np.nanmin(LE, axis=2)                                      # (N+1, 10)
    # D0 fits for k0 = 0..n0
    k0 = np.arange(n0 + 1)
    d0c = np.stack([k0, n0 - k0], axis=1)
    fits = d0_qhat(rule, [x1, x2], d0c)
    k1 = np.arange(n1 + 1, dtype=float)
    nums = []
    for comp, fit in zip(rule.comps, fits):
        nums.append(comp["logw"] + k1[None, :] * fit["logQ"][:, 0:1] + (n1 - k1)[None, :] * fit["logQ"][:, 1:2])
    nums = np.stack(nums, axis=0)                                   # (2, n0+1, n1+1)
    m = nums.max(0)
    num = m + np.log(np.exp(nums - m).sum(0))
    u1, v1, u2, v2 = x1 // 16, x1 % 16, x2 // 16, x2 % 16
    den = np.zeros(n1 + 1)
    if n1 > 0:
        two = xlogx_counts(k1, n1) + xlogx_counts(n1 - k1, n1)
        den = (two if u1 != u2 else 0.0) + (two if v1 != v2 else 0.0)
    LI = num - den[None, :]                                         # (n0+1, n1+1)
    b0 = binom_pmf(n0, w) if n0 > 0 else np.ones(1)
    b1 = binom_pmf(n1, w) if n1 > 0 else np.ones(1)
    W = b0[:, None] * b1[None, :]
    EEI = float(np.sum(W * np.exp(np.minimum(LI, 700.0))))
    out = dict(E_EI=EEI, max_logEI=float(LI.max()), d0_tie_fraction=float(np.mean([f["size"] >= 2 for f in fits])))
    idx = k0[:, None] + np.arange(n1 + 1)[None, :]                  # K = k0 + k1
    for a in ALPHAS:
        thr = -math.log(a)
        passes = Lm >= thr
        npass = passes.sum(1)
        dhat = np.argmax(Lm, axis=1)
        cpair = np.where(npass == 1, dhat + 1, 0)                   # (N+1,)
        ind = LI >= thr
        C = cpair[idx]                                              # (n0+1, n1+1)
        pc = np.array([float(np.sum(W * ind * (C == c))) for c in range(1, V.NK + 1)])
        out[str(a)] = dict(P_cert=pc.tolist(), P_indep=float(np.sum(W * ind)), Lm=Lm, passes=passes)
    return out


def x2_boundary(rule, Ns, per_pair, seed_tag):
    """class-(ii) boundary two-point laws with tied weak maximisers d, j; the remaining keys strictly below."""
    rng = V.rng_of(seed_tag)
    f = rule.f
    laws = []
    for j in range(V.NK):
        for d in range(V.NK):
            if j == d:
                continue
            y = f[j] - f[d]
            P = np.where(y > 1e-12)[0]
            Nn = np.where(y < -1e-12)[0]
            X1, X2 = np.meshgrid(P, Nn, indexing="ij")
            X1, X2 = X1.ravel(), X2.ravel()
            ok = (X1 // 16 != X2 // 16) & (X1 % 16 != X2 % 16)
            X1, X2 = X1[ok], X2[ok]
            w = -y[X2] / (y[X1] - y[X2])
            others = [i for i in range(V.NK) if i not in (j, d)]
            Ej = w[:, None] * (f[j][X1][:, None] - f[others][:, X1].T) + (1 - w)[:, None] * \
                (f[j][X2][:, None] - f[others][:, X2].T)
            score = Ej.min(1)
            good = np.where(score > 1e-9)[0]
            if good.size == 0:
                continue
            pick = list(good[np.argsort(-score[good])[:per_pair // 2]])
            rest = np.setdiff1d(good, pick)
            if rest.size:
                pick += list(rng.choice(rest, size=min(per_pair - len(pick), rest.size), replace=False))
            for p in pick:
                laws.append((j + 1, d + 1, int(X1[p]), int(X2[p]), float(w[p]), float(score[p]), int(good.size)))
    res = {}
    for N in Ns:
        worst = {str(a): dict(P_cert_j=0.0, P_cert_d=0.0, P_any_wrong_given_d=0.0, P_indep=0.0, P_pair_jd=0.0,
                              P_pair_dj=0.0) for a in ALPHAS}
        n_eval = 0
        maxEEI, maxLI = 0.0, -np.inf
        viol = {str(a): 0 for a in ALPHAS}
        sub = laws if N <= 1024 else laws[::max(1, len(laws) // 180)]
        for (j, d, x1, x2, w, score, ngood) in sub:
            r = full_decision_two_point(rule, x1, x2, w, N)
            n_eval += 1
            maxEEI = max(maxEEI, r["E_EI"])
            maxLI = max(maxLI, r["max_logEI"])
            bN = binom_pmf(N, w)
            for a in ALPHAS:
                thr = -math.log(a)
                pc = r[str(a)]["P_cert"]
                # exact pair rejection of the false pair (j, d) and of (d, j): from LE recomputed on K
                LF1, LF2 = rule.LF[j - 1, d - 1, :, x1], rule.LF[j - 1, d - 1, :, x2]
                K = np.arange(N + 1, dtype=float)
                Ljd = lse_last(K[:, None] * LF1[None] + (N - K)[:, None] * LF2[None]) - math.log(rule.K)
                LF1b, LF2b = rule.LF[d - 1, j - 1, :, x1], rule.LF[d - 1, j - 1, :, x2]
                Ldj = lse_last(K[:, None] * LF1b[None] + (N - K)[:, None] * LF2b[None]) - math.log(rule.K)
                pjd = float(np.sum(bN * (Ljd >= thr)))
                pdj = float(np.sum(bN * (Ldj >= thr)))
                wr = worst[str(a)]
                wrong_d = sum(pc[c - 1] for c in range(1, 11) if c != d)
                for nm, val in [("P_cert_j", pc[j - 1]), ("P_cert_d", pc[d - 1]), ("P_any_wrong_given_d", wrong_d),
                                ("P_indep", r[str(a)]["P_indep"]), ("P_pair_jd", pjd), ("P_pair_dj", pdj)]:
                    wr[nm] = max(wr[nm], float(val))
                if pc[j - 1] > a + 1e-12 or pc[d - 1] > a + 1e-12 or wrong_d > 9 * a + 1e-12 or pjd > a + 1e-12:
                    viol[str(a)] += 1
        res[str(N)] = dict(laws=n_eval, worst=worst, violations=viol, max_E_EI=maxEEI, max_logEI=maxLI)
    return dict(n_candidate_laws=len(laws), by_N=res)


def x2_product(rule, Ns, seed_tag, n_laws=60):
    """two-point PRODUCT laws: same row (u fixed) or same column (v fixed).  Class (i): any certification is false."""
    rng = V.rng_of(seed_tag)
    laws = []
    for _ in range(n_laws):
        if rng.random() < 0.5:
            u = int(rng.integers(16))
            v1, v2 = rng.choice(16, 2, replace=False)
            x1, x2 = u * 16 + int(v1), u * 16 + int(v2)
        else:
            v = int(rng.integers(16))
            u1, u2 = rng.choice(16, 2, replace=False)
            x1, x2 = int(u1) * 16 + v, int(u2) * 16 + v
        laws.append((x1, x2, float(rng.choice([0.5, 0.3, 0.1, 0.02]))))
    # plus laws on the mirror-invariant rows/cols (exact D0 ties j / 11-j)
    for (x1, x2) in [(0, 8), (8 * 16, 8 * 16 + 8), (0, 8 * 16), (8, 8 * 16 + 8), (0, 16 * 8 + 0)]:
        laws.append((x1, x2, 0.5))
    res = {}
    for N in Ns:
        worst = {str(a): dict(P_any_cert=0.0, P_indep=0.0, P_some_key_passes_all_pairs=0.0) for a in ALPHAS}
        maxEEI, maxLI, tie = 0.0, -np.inf, 0.0
        viol = {str(a): 0 for a in ALPHAS}
        for (x1, x2, w) in laws:
            r = full_decision_two_point(rule, x1, x2, w, N)
            maxEEI = max(maxEEI, r["E_EI"])
            maxLI = max(maxLI, r["max_logEI"])
            tie = max(tie, r["d0_tie_fraction"])
            bN = binom_pmf(N, w)
            for a in ALPHAS:
                pc = sum(r[str(a)]["P_cert"])
                pp = float(np.sum(bN * (r[str(a)]["passes"].sum(1) >= 1)))
                wr = worst[str(a)]
                wr["P_any_cert"] = max(wr["P_any_cert"], pc)
                wr["P_indep"] = max(wr["P_indep"], r[str(a)]["P_indep"])
                wr["P_some_key_passes_all_pairs"] = max(wr["P_some_key_passes_all_pairs"], pp)
                if pc > a + 1e-12 or r[str(a)]["P_indep"] > a + 1e-12:
                    viol[str(a)] += 1
        res[str(N)] = dict(laws=len(laws), worst=worst, violations=viol, max_E_EI=maxEEI, max_logEI=maxLI,
                           max_d0_tie_fraction=tie)
    return res


# ------------------------------------------------------------------------------------------------ X3 small-support product laws
def compositions(n, k):
    """all (k,) nonnegative integer vectors summing to n -> (C(n+k-1, k-1), k)."""
    if k == 1:
        return np.array([[n]])
    out = []
    for bars in itertools.combinations(range(n + k - 1), k - 1):
        prev = -1
        row = []
        for b in bars:
            row.append(b - prev - 1)
            prev = b
        row.append(n + k - 1 - prev - 1)
        out.append(row)
    return np.array(out, dtype=np.int64)


def log_multinom(C, p):
    n = C.sum(1)
    with np.errstate(divide="ignore"):
        lp = np.where(C > 0, C * np.log(np.where(p > 0, p, 1.0))[None, :], 0.0).sum(1)
    return gammaln(n + 1) - gammaln(C + 1).sum(1) + lp


def x3_small_product(rule, cases):
    out = []
    for (name, us, vs, pa, pb, N) in cases:
        cells = [u * 16 + v for u in us for v in vs]
        p = np.array([pa[i] * pb[jj] for i in range(len(us)) for jj in range(len(vs))])
        n0, n1 = V.split_sizes(N)
        C0 = compositions(n0, len(cells))
        C1 = compositions(n1, len(cells))
        lp0 = log_multinom(C0, p)
        lp1 = log_multinom(C1, p)
        fits = d0_qhat(rule, cells, C0)
        # denominator per D1 table: marginal counts over the support's u / v values
        uu = np.array([c // 16 for c in cells])
        vv = np.array([c % 16 for c in cells])
        au = np.stack([C1[:, uu == u].sum(1) for u in us], 1)
        bv = np.stack([C1[:, vv == v].sum(1) for v in vs], 1)
        den = xlogx_counts(au, n1).sum(1) + xlogx_counts(bv, n1).sum(1) if n1 > 0 else np.zeros(len(C1))
        nums = np.stack([comp["logw"] + C1 @ fit["logQ"].T for comp, fit in zip(rule.comps, fits)], 0)   # (2, n1tab, n0tab)
        m = nums.max(0)
        num = m + np.log(np.exp(nums - m).sum(0))
        LI = num - den[:, None]                                    # (n1tab, n0tab)
        W = np.exp(lp1)[:, None] * np.exp(lp0)[None, :]
        EEI = float(np.sum(W * np.exp(LI)))
        cond = (np.exp(lp1)[:, None] * np.exp(LI)).sum(0)          # E[E_I | D0] per D0 table
        rec = dict(name=name, cells=cells, N=N, n0=n0, n1=n1, n_tables=int(len(C0) * len(C1)), E_EI=EEI,
                   max_cond_E_EI=float(cond.max()), max_logEI=float(LI.max()),
                   d0_tie_fraction=float(np.mean([np.mean(f["size"] >= 2) for f in fits])))
        for a in ALPHAS:
            thr = -math.log(a)
            ind = LI >= thr
            pind = float(np.sum(W * ind))
            # certification needs indep: only tables with indep need the pair part
            pc = 0.0
            if ind.any():
                ii, kk = np.where(ind)
                full = np.zeros((ii.size, V.NCELL))
                full[:, cells] = C1[ii] + C0[kk]
                LE = rule.pair_logE(full)
                dec = rule.decide_parts(LE, LI[ii, kk], thr, thr)
                pc = float(np.sum(W[ii, kk] * dec["certified"]))
            rec[str(a)] = dict(P_indep=pind, P_cert=pc)
        out.append(rec)
    return out


def main():
    which = sys.argv[1] if len(sys.argv) > 1 else "both"
    t0 = time.time()
    res = dict(alphas=ALPHAS, note="exact computations; rule = vp2lib.Rule (independent implementation, prereg v3 constants)")
    designs = {"H": V.DESIGN_H, "L": V.DESIGN_L}
    for tag, des in designs.items():
        if which not in ("both", tag):
            continue
        rule = V.Rule(des)
        r = {}
        t = time.time()
        r["X1_realizable"] = x1_realizable(rule, NSMALL)
        r["X1_grid"] = x1_grid(rule, NGRID)
        r["t_X1"] = round(time.time() - t, 1)
        t = time.time()
        r["X2_boundary"] = x2_boundary(rule, [64, 256, 1024, 8192], per_pair=6, seed_tag=f"p3a|x2b|{tag}")
        r["t_X2b"] = round(time.time() - t, 1)
        t = time.time()
        r["X2_product"] = x2_product(rule, [16, 256, 8192], seed_tag=f"p3a|x2p|{tag}")
        r["t_X2p"] = round(time.time() - t, 1)
        t = time.time()
        ref = rule.ref
        cases = [
            ("2x2 rows{0,8} cols{0,8} (exact D0 ties)", [0, 8], [0, 8], [0.5, 0.5], [0.5, 0.5], 32),
            ("2x2 rows{0,8} cols{0,8} skew", [0, 8], [0, 8], [0.8, 0.2], [0.3, 0.7], 48),
            ("2x2 mirror u{3,13} v{5,11}", [3, 13], [5, 11], [0.5, 0.5], [0.5, 0.5], 48),
            ("2x2 generic u{1,6} v{2,9}", [1, 6], [2, 9], [0.6, 0.4], [0.25, 0.75], 48),
            ("2x3 u{0,8} v{0,1,15}", [0, 8], [0, 1, 15], [0.5, 0.5], [0.5, 0.25, 0.25], 24),
            ("2x3 ideal-marginal shape", [0, 1], [0, 1, 15], [ref[0] / (ref[0] + ref[1]), ref[1] / (ref[0] + ref[1])],
             [ref[0] / (ref[0] + 2 * ref[1]), ref[1] / (ref[0] + 2 * ref[1]), ref[1] / (ref[0] + 2 * ref[1])], 24),
            ("3x3 u{0,4,12} v{0,8,3}", [0, 4, 12], [0, 8, 3], [0.4, 0.3, 0.3], [0.5, 0.25, 0.25], 12),
            ("1x4 single row (u const)", [0], [0, 4, 8, 12], [1.0], [0.25, 0.25, 0.25, 0.25], 32),
        ]
        r["X3_small_product"] = x3_small_product(rule, cases)
        r["t_X3"] = round(time.time() - t, 1)
        res[des] = r
        print(tag, "done", round(time.time() - t0, 1), flush=True)
    res["seconds"] = round(time.time() - t0, 1)
    path = os.path.join(HERE, "out", f"p3a_exact_{which}.json")
    with open(path, "w") as fh:
        json.dump(res, fh, indent=1, default=float)
    # short summary
    for des in [d for d in (V.DESIGN_H, V.DESIGN_L) if d in res]:
        r = res[des]
        print(des)
        print(" X1 realizable max:", {N: {a: round(v[a]["max"], 6) for a in v} for N, v in r["X1_realizable"]["by_N"].items()})
        print(" X1 grid max:", {N: {a: round(v[a]["max"], 6) for a in v} for N, v in r["X1_grid"]["by_N"].items()})
        print(" X2 boundary:", json.dumps({N: v["worst"] for N, v in r["X2_boundary"]["by_N"].items()}))
        print(" X2 boundary viol:", {N: v["violations"] for N, v in r["X2_boundary"]["by_N"].items()},
              "maxEEI", {N: v["max_E_EI"] for N, v in r["X2_boundary"]["by_N"].items()})
        print(" X2 product:", json.dumps({N: v["worst"] for N, v in r["X2_product"].items()}))
        print(" X3:", [(c["name"], c["E_EI"], c["max_cond_E_EI"], c["max_logEI"], c["0.1"], c["d0_tie_fraction"])
                       for c in r["X3_small_product"]])
    print("seconds", res["seconds"])


if __name__ == "__main__":
    main()
