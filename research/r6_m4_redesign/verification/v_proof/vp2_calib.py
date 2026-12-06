"""vp2_calib.py -- V-proof adversarial calibration of rule S at LOOSE alpha (0.1, 0.01).

Part A  pair tests under H0 (E[Y] <= 0, Y >= -1), the frozen theta grid (12 geometric points 0.05..0.95, equal weights):
  A1  fixed N, EXACT binomial, two-point mean-zero laws on a continuous grid of (y-, y+) (superset of every realisable
      two-point law of the frozen statistic), N = 1 .. 16,384
  A1r fixed N, EXACT, every realisable two-point law (all 90 ordered pairs x all (negative cell, positive cell)), small N
  A2  ANYTIME (sup over n <= N), EXACT dynamic programme with absorption, two-point laws incl. small steps, N up to 1e5
  A3  three-point mean-zero laws, EXACT trinomial, random + hill-climbing search (N = 64, 256)
  A4  realisable multi-cell laws: random Dirichlet weights on the 256 cells, exponentially tilted to E[Y_ji] = 0 exactly,
      Monte Carlo (own implementation), N = 256 / 1,024 / 4,096
  A5  ALL-KEY TIE law: mixture of K-median key laws (+ backgrounds) with E_Q[f_1] = ... = E_Q[f_10] exactly
      (every one of the 90 pair nulls on its boundary) -- per-pair and per-key certification rates, full rule
Part B  independence test under i.i.d. PRODUCT laws:
  B0  normalisation / positivity of W6a's fitted numerators Qhat_c (sum_x Qhat_c(x) = 1)
  B1  EXACT enumeration (all D0 and D1 count tables) for small-support product laws: E[E_I] and P(E_I >= 1/alpha),
      for BOTH implementations (W6a's rule_s.py and own vp_rule.py)
  B2  Monte Carlo hill-climbing over product laws (maximise the 99.9 % quantile of log E_I), then rejection rates
Run: /Users/topamini/code/양자연구/.venv/bin/python -I vp2_calib.py [workers]
"""
import itertools
import json
import math
import os
import sys
import time
from multiprocessing import Pool

import numpy as np
from scipy.special import gammaln, logsumexp
from scipy.stats import binom

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import vp_rule as V  # noqa: E402

BASE = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
W4 = f"{BASE}/w4_eval/out/s2_noise.npz"
TH = 0.05 * (0.95 / 0.05) ** (np.arange(12) / 11)
LW = np.full(12, -math.log(12))
ALPHAS = [0.1, 0.01]


def logE_two_point(ym, yp, N):
    """log E_N(S) for S = 0..N plus-steps; ym in [-1,0), yp > 0 (scalars)."""
    S = np.arange(N + 1)[:, None]
    a = np.log1p(TH * yp)[None, :]
    b = np.log1p(TH * ym)[None, :]
    return logsumexp(LW[None, :] + S * a + (N - S) * b, axis=1)


def rej_two_point(ym, yp, N, alpha):
    q = -ym / (yp - ym)  # P(plus) -> mean exactly 0
    le = logE_two_point(ym, yp, N)
    ok = np.nonzero(le >= math.log(1 / alpha))[0]
    if len(ok) == 0:
        return 0.0
    s0 = ok[0]  # E increasing in S
    assert np.all(le[s0:] >= math.log(1 / alpha) - 1e-12)
    return float(binom.sf(s0 - 1, N, q))


def A1():
    ys_m = -np.geomspace(1e-3, 1.0, 60)
    ys_p = np.geomspace(1e-3, 1.27, 60)
    res = {}
    for N in [1, 2, 3, 5, 10, 20, 50, 100, 256, 1024, 4096, 16384]:
        for a in ALPHAS:
            best = (0.0, None)
            for ym in ys_m:
                for yp in ys_p:
                    r = rej_two_point(ym, yp, N, a)
                    if r > best[0]:
                        best = (r, (float(ym), float(yp)))
            res[f"N={N}|alpha={a}"] = dict(max_rate=best[0], argmax=best[1], ratio_to_alpha=best[0] / a)
    return res


def A1r(rs):
    """all realisable two-point laws of the frozen statistic, exact, small N (both alphas from one evaluation)."""
    res = {f"N={N}|alpha={a}": dict(max_rate=0.0, argmax=None) for N in [1, 2, 3, 5, 8, 16, 32, 64] for a in ALPHAS}
    for N in [1, 2, 3, 5, 8, 16, 32, 64]:
        S = np.arange(N + 1)
        for j in range(10):
            for i in range(10):
                if i == j:
                    continue
                Y = np.unique(np.round(rs.Y[j, i], 14))
                neg, pos = Y[Y < 0], Y[Y > 0]
                ym = np.repeat(neg, len(pos))
                yp = np.tile(pos, len(neg))
                q = -ym / (yp - ym)
                A = np.log1p(TH[None, :] * yp[:, None])
                B = np.log1p(TH[None, :] * ym[:, None])
                le = logsumexp(LW[None, None, :] + S[None, :, None] * A[:, None, :] +
                               (N - S)[None, :, None] * B[:, None, :], axis=2)  # (L, N+1)
                pm = binom.pmf(S[None, :], N, q[:, None])
                for a in ALPHAS:
                    rate = (pm * (le >= math.log(1 / a))).sum(1)
                    k = int(rate.argmax())
                    r = res[f"N={N}|alpha={a}"]
                    if rate[k] > r["max_rate"]:
                        r["max_rate"] = float(rate[k])
                        r["argmax"] = (j + 1, i + 1, float(ym[k]), float(yp[k]))
    for k, r in res.items():
        r["ratio_to_alpha"] = r["max_rate"] / float(k.split("alpha=")[1])
    return res


def anytime_dp(args):
    ym, yp, N, alpha = args
    q = -ym / (yp - ym)
    t = math.log(1 / alpha)
    a = np.log1p(TH * yp)
    b = np.log1p(TH * ym)
    p = np.array([1.0])  # p[S - off] for S = off .. off+len-1 at time n
    off = 0
    absorbed = 0.0
    curve = {}
    for n in range(1, N + 1):
        newp = np.zeros(len(p) + 1)
        newp[:-1] += p * (1 - q)
        newp[1:] += p * q
        p = newp
        S = off + np.arange(len(p))
        le = logsumexp(LW[None, :] + S[:, None] * a[None, :] + (n - S)[:, None] * b[None, :], axis=1)
        hit = le >= t
        if hit.any():
            k = int(np.argmax(hit))
            assert hit[k:].all()
            absorbed += p[k:].sum()
            p = p[:k]
        # trim negligible lower tail
        if len(p) > 0:
            c = np.cumsum(p)
            k0 = int(np.searchsorted(c, 1e-18))
            if k0 > 0:
                absorbed += 0.0  # dropped lower-tail mass (< 1e-18) can only lower the absorbed probability -> record
                p = p[k0:]
                off += k0
        if n in (100, 1000, 10000, 20000, 50000, 100000):
            curve[n] = absorbed
        if len(p) == 0:
            break
    return dict(ym=ym, yp=yp, N=N, alpha=alpha, rate=absorbed, curve=curve)


def A2(pool):
    jobs = []
    for a in ALPHAS:
        for ym in [-1.0, -0.3, -0.1, -0.03, -0.01]:
            for yp in [1.27, 0.3, 0.1, 0.03, 0.01]:
                N = 20000 if min(-ym, yp) >= 0.03 else 100000
                jobs.append((ym, yp, N, a))
    res = pool.map(anytime_dp, jobs)
    out = {}
    for a in ALPHAS:
        rr = [r for r in res if r["alpha"] == a]
        best = max(rr, key=lambda r: r["rate"])
        out[f"alpha={a}"] = dict(max_rate=best["rate"], argmax=(best["ym"], best["yp"], best["N"]),
                                 ratio_to_alpha=best["rate"] / a, all=[(r["ym"], r["yp"], r["N"], r["rate"]) for r in rr])
    return out


def trinomial_rate(y, p, N, alpha):
    """exact P(E_N >= 1/alpha) for a 3-point law (values y[3], probs p[3]) by enumeration of counts."""
    t = math.log(1 / alpha)
    L = np.log1p(TH[None, :] * np.asarray(y)[:, None])  # (3, K)
    n1 = np.arange(N + 1)
    tot = 0.0
    lp = np.log(np.maximum(p, 1e-300))
    for c0 in range(N + 1):
        c1 = np.arange(N - c0 + 1)
        c2 = N - c0 - c1
        le = logsumexp(LW[None, :] + c0 * L[0][None, :] + c1[:, None] * L[1][None, :] + c2[:, None] * L[2][None, :],
                       axis=1)
        lpm = gammaln(N + 1) - gammaln(c0 + 1) - gammaln(c1 + 1) - gammaln(c2 + 1) + c0 * lp[0] + c1 * lp[1] + c2 * lp[2]
        tot += np.exp(lpm[le >= t]).sum()
    return float(tot)


def three_point_law(ymin, ymid, ymax, wmid):
    """mean-zero law on (ymin < 0 < ymax) with mass wmid at ymid; returns probs or None."""
    # p0*ymin + pm*ymid + p2*ymax = 0, p0 + pm + p2 = 1, pm = wmid
    rest = 1 - wmid
    # p0 ymin + p2 ymax = -wmid ymid, p0 + p2 = rest
    p2 = (-wmid * ymid - rest * ymin) / (ymax - ymin)
    p0 = rest - p2
    if p0 < 0 or p2 < 0:
        return None
    return np.array([p0, wmid, p2])


def A3_job(args):
    seed, N, alpha = args
    rng = np.random.default_rng(seed)
    best = (0.0, None)

    def rand_par():
        return [-10 ** rng.uniform(-2.5, 0), rng.uniform(-1, 1.27), 10 ** rng.uniform(-2.5, np.log10(1.27)),
                rng.uniform(0, 0.95)]

    def ev(par):
        ymin, ymid, ymax, w = par
        ymin = max(-1.0, min(ymin, -1e-4))
        ymax = min(1.27, max(ymax, 1e-4))
        ymid = min(max(ymid, -1.0), 1.27)
        p = three_point_law(ymin, ymid, ymax, w)
        if p is None:
            return 0.0
        return trinomial_rate([ymin, ymid, ymax], p, N, alpha)
    for _ in range(6):  # random restarts + hill climbing
        par = rand_par()
        val = ev(par)
        step = 0.3
        for it in range(40):
            cand = list(par)
            k = rng.integers(4)
            cand[k] = cand[k] * (1 + step * rng.normal()) if k != 1 else cand[k] + step * rng.normal()
            cand[3] = min(max(cand[3], 0.0), 0.99)
            v = ev(cand)
            if v > val:
                par, val = cand, v
            else:
                step *= 0.95
        if val > best[0]:
            best = (val, [float(x) for x in par])
    return dict(N=N, alpha=alpha, best=best)


def A3(pool):
    jobs = [(s, N, a) for a in ALPHAS for N in [64, 256] for s in range(8)]
    res = pool.map(A3_job, jobs)
    out = {}
    for a in ALPHAS:
        for N in [64, 256]:
            rr = [r for r in res if r["alpha"] == a and r["N"] == N]
            b = max(rr, key=lambda r: r["best"][0])
            out[f"N={N}|alpha={a}"] = dict(max_rate=b["best"][0], argmax=b["best"][1], ratio_to_alpha=b["best"][0] / a)
    return out


def tilt_zero(w, Y):
    """exponential tilt of weights w so that sum w' Y = 0 exactly (bisection on the tilt parameter)."""
    lo, hi = -200.0, 200.0
    for _ in range(200):
        s = 0.5 * (lo + hi)
        lw = np.log(w) + s * Y
        lw -= lw.max()
        p = np.exp(lw)
        p /= p.sum()
        m = p @ Y
        if m > 0:
            hi = s
        else:
            lo = s
    return p


def A4_job(args):
    seed, N, T = args
    rs = V.MyRuleS()
    rng = np.random.default_rng(seed)
    out = []
    for _ in range(10):
        j, i = rng.choice(10, 2, replace=False)
        conc = 10 ** rng.uniform(-1.5, 0.5)
        w = rng.dirichlet(np.full(256, conc)) + 1e-12
        Y = rs.Y[j, i]
        p = tilt_zero(w, Y)
        mean = float(p @ Y)
        C = rng.multinomial(N, p, size=T).astype(float)
        S = C @ rs.L[j, i].T  # (T, K)
        le = logsumexp(S + LW[None, :], axis=1)
        out.append(dict(j=int(j + 1), i=int(i + 1), conc=conc, mean=mean, N=N,
                        rej={str(a): int((le >= math.log(1 / a)).sum()) for a in ALPHAS}, T=T))
    return out


def A4(pool):
    jobs = [(1000 + s, N, 20000) for N in [256, 1024, 4096] for s in range(12)]
    res = [r for rr in pool.map(A4_job, jobs) for r in rr]
    out = {}
    for a in ALPHAS:
        for N in [256, 1024, 4096]:
            rr = [r for r in res if r["N"] == N]
            mx = max(rr, key=lambda r: r["rej"][str(a)])
            k, T = mx["rej"][str(a)], mx["T"]
            tot = sum(r["rej"][str(a)] for r in rr)
            out[f"N={N}|alpha={a}"] = dict(n_laws=len(rr), max_rate=k / T, wilson=V.wilson(k, T), pooled=tot / (T * len(rr)),
                                           max_abs_mean=max(abs(r["mean"]) for r in rr))
    return out


def all_tie_law():
    from scipy.optimize import linprog
    rs = V.MyRuleS()
    z = np.load(W4)
    comps = [z[f"L-direct|T5|4,4|{d}|K-median"].ravel() for d in range(1, 11)]
    names = [f"key{d}" for d in range(1, 11)]
    comps.append(np.full(256, 1 / 256))
    names.append("uniform")
    for d in range(1, 11):
        Q = z[f"L-direct|T5|4,4|{d}|K-median"]
        comps.append(np.outer(Q.sum(1), Q.sum(0)).ravel())
        names.append(f"prod{d}")
    C = np.array(comps).T  # (256, n)
    Fm = rs.f @ C  # (10, n): E_{comp}[f_j]
    A_eq = np.vstack([Fm[1:] - Fm[0][None, :], np.ones((1, C.shape[1]))])
    b_eq = np.concatenate([np.zeros(9), [1.0]])
    cost = np.array([0.0] * 10 + [1.0] * 11)  # minimise background weight
    lp = linprog(cost, A_eq=A_eq, b_eq=b_eq, bounds=[(0, None)] * C.shape[1], method="highs")
    w = lp.x
    Q = C @ w
    e = rs.f @ Q
    Qm = Q.reshape(16, 16)
    mi = float(np.sum(np.where(Qm > 0, Qm * np.log(Qm / np.outer(Qm.sum(1), Qm.sum(0))), 0.0)))
    return Q, dict(status=lp.status, weights={n: float(x) for n, x in zip(names, w) if x > 1e-12},
                   Ef_spread=float(e.max() - e.min()), mutual_info=mi)


def A5_job(args):
    seed, N, T = args
    rs = V.MyRuleS()
    Q, _ = all_tie_law()
    rng = np.random.default_rng(seed)
    full, d0, d1 = V.sample_split(Q, N, T, rng)
    P = rs.pair_log_e(full)
    LI = rs.log_e_indep(d0, d1)
    out = {}
    for a in ALPHAS:
        t = math.log(1 / a)
        rej = (P >= t)  # nan -> False
        Pm = np.where(np.isnan(P), np.inf, P).min(2)
        passes = Pm >= t
        npass = passes.sum(1)
        cert = (npass == 1) & (LI >= t)
        key = np.where(cert, passes.argmax(1) + 1, 0)
        out[str(a)] = dict(pair_rej=rej.sum(0).tolist(), key_cert=[int((key == k).sum()) for k in range(1, 11)],
                           any_cert=int(cert.sum()), indep=int((LI >= t).sum()), T=T)
    return N, out


def A5(pool):
    Q, info = all_tie_law()
    jobs = [(77 + s, N, 5000) for N in [1024, 4096, 16384] for s in range(4)]
    res = pool.map(A5_job, jobs)
    out = dict(law=info)
    for N in [1024, 4096, 16384]:
        for a in ALPHAS:
            rr = [o[str(a)] for n, o in res if n == N]
            T = sum(r["T"] for r in rr)
            pr = np.sum([np.array(r["pair_rej"]) for r in rr], axis=0)
            kc = np.sum([np.array(r["key_cert"]) for r in rr], axis=0)
            mxp = int(pr.max())
            out[f"N={N}|alpha={a}"] = dict(T=T, max_pair_rate=mxp / T, max_pair_wilson=V.wilson(mxp, T),
                                           max_key_cert_rate=int(kc.max()) / T, any_cert_rate=sum(r["any_cert"] for r in rr) / T,
                                           indep_rate=sum(r["indep"] for r in rr) / T)
    return out


# ------------------------------------------------------------------ Part B
def B0():
    sys.path.insert(0, f"{BASE}/w6_rigorous")
    import rule_s as S
    rs = S.RuleS(design="L-direct/T5/(4,4)")
    mine = V.MyRuleS()
    rng = np.random.default_rng(5)
    z = np.load(W4)
    worst_sum = 0.0
    minval = 1.0
    worst_sum_mine = 0.0
    for N0 in [1, 2, 5, 20, 300, 4000]:
        for src in ["unif", "key", "sparse"]:
            if src == "unif":
                Q = np.full(256, 1 / 256)
            elif src == "key":
                Q = z["L-direct|T5|4,4|4|K-median"].ravel()
            else:
                Q = rng.dirichlet(np.full(256, 0.05))
            d0 = rng.multinomial(N0, Q, size=50).astype(float)
            T = d0.shape[0]
            for ci, comp in enumerate(rs.components):
                # log Qhat(x) for every x by passing unit D1 tables
                c0 = np.repeat(d0, 256, axis=0)
                c1 = np.tile(np.eye(256), (T, 1))
                lq = rs.component_loglik(comp, c0, c1).reshape(T, 256)
                s = np.exp(lq).sum(1)
                worst_sum = max(worst_sum, float(np.abs(s - 1).max()))
                minval = min(minval, float(np.exp(lq).min()))
            for Qh in mine.qhats(d0):
                worst_sum_mine = max(worst_sum_mine, float(np.abs(Qh.sum(1) - 1).max()))
    return dict(max_abs_sum_minus_1_w6a=worst_sum, min_Qhat_w6a=minval, max_abs_sum_minus_1_own=worst_sum_mine,
                floor=0.01 / 256)


def compositions(n, k):
    """all count vectors of length k summing to n (array)."""
    out = []
    for c in itertools.combinations(range(n + k - 1), k - 1):
        prev = -1
        v = []
        for x in c:
            v.append(x - prev - 1)
            prev = x
        v.append(n + k - 1 - prev - 1)
        out.append(v)
    return np.array(out, dtype=float)


def B1_job(args):
    cells_u, cells_v, pa, pb, N = args
    sys.path.insert(0, f"{BASE}/w6_rigorous")
    import rule_s as S
    rs = S.RuleS(design="L-direct/T5/(4,4)")
    mine = V.MyRuleS()
    n0, n1 = mine.split_sizes(N)
    cells = [16 * u + v for u in cells_u for v in cells_v]
    p = np.array([pa[a] * pb[b] for a in range(len(cells_u)) for b in range(len(cells_v))])
    k = len(cells)
    C0 = compositions(n0, k)
    C1 = compositions(n1, k)

    def lmult(C, n):
        return gammaln(n + 1) - gammaln(C + 1).sum(1) + (C * np.log(p)[None, :]).sum(1)
    lp0 = lmult(C0, n0)
    lp1 = lmult(C1, n1)
    # D0 tables in 256-cell form
    T0 = np.zeros((len(C0), 256))
    T0[:, cells] = C0
    # log Qhat_c(x) at the support cells for every D0 table: W6a via unit D1 tables; own via qhats
    lq_w = []
    for comp in rs.components:
        c0 = np.repeat(T0, k, axis=0)
        c1 = np.zeros((len(C0) * k, 256))
        c1[np.arange(len(C0) * k), np.tile(cells, len(C0))] = 1.0
        lq_w.append(rs.component_loglik(comp, c0, c1).reshape(len(C0), k))
    lq_m = [np.log(Qh[:, cells]) for Qh in mine.qhats(T0)]
    # denominator for every D1 table: product MLE on the support
    ua = np.array([cells_u.index(c // 16) for c in cells])
    vb = np.array([cells_v.index(c % 16) for c in cells])
    A1 = np.zeros((len(C1), len(cells_u)))
    B1 = np.zeros((len(C1), len(cells_v)))
    for x in range(k):
        A1[:, ua[x]] += C1[:, x]
        B1[:, vb[x]] += C1[:, x]
    with np.errstate(divide="ignore", invalid="ignore"):
        den = np.where(A1 > 0, A1 * np.log(A1 / n1), 0).sum(1) + np.where(B1 > 0, B1 * np.log(B1 / n1), 0).sum(1)
    res = {}
    for tag, lq in [("w6a", lq_w), ("own", lq_m)]:
        # log E_I (n0tables, n1tables)
        num = logsumexp(np.stack([lq[c] @ C1.T for c in range(len(lq))]) + math.log(0.5), axis=0)
        LE = num - den[None, :]
        LP = lp0[:, None] + lp1[None, :]
        mean_E = float(np.exp(logsumexp(LP + LE)))
        r = dict(mean_E=mean_E, max_logE=float(LE.max()))
        for a in ALPHAS + [0.5]:
            r[f"P_rej_{a}"] = float(np.exp(LP[LE >= math.log(1 / a)]).sum()) if (LE >= math.log(1 / a)).any() else 0.0
        res[tag] = r
    # also W6a's own end-to-end log_e_indep on a random subset of (D0, D1) pairs -> consistency of the decomposition
    rng = np.random.default_rng(N)
    i0 = rng.integers(len(C0), size=200)
    i1 = rng.integers(len(C1), size=200)
    D1t = np.zeros((200, 256))
    D1t[:, cells] = C1[i1]
    le_direct = rs.log_e_indep(T0[i0], D1t)
    num = logsumexp(np.stack([(lq_w[c][i0] * C1[i1]).sum(1) for c in range(2)]) + math.log(0.5), axis=0)
    res["decomp_check_max_diff"] = float(np.abs(le_direct - (num - den[i1])).max())
    return dict(cells_u=cells_u, cells_v=cells_v, pa=list(map(float, pa)), pb=list(map(float, pb)), N=N, n0=n0, n1=n1,
                n_tables=(len(C0), len(C1)), res=res)


def B1(pool):
    rng = np.random.default_rng(11)
    jobs = []
    supports = [([0], [0, 1]), ([0, 8], [0, 8]), ([3, 7], [5, 12]), ([0, 1], [0, 1]), ([2, 13], [4, 9]),
                ([0, 4, 8], [0, 4]), ([1, 6, 11], [3, 7, 10])]
    for su, sv in supports:
        k = len(su) * len(sv)
        Ns = [8, 16, 24, 32, 48, 64] if k <= 4 else ([8, 16, 24] if k <= 6 else [8, 12])
        for N in Ns:
            for rep in range(3):
                pa = rng.dirichlet(np.ones(len(su))) if rep else np.full(len(su), 1 / len(su))
                pb = rng.dirichlet(np.ones(len(sv))) if rep else np.full(len(sv), 1 / len(sv))
                jobs.append((su, sv, pa, pb, N))
    res = pool.map(B1_job, jobs)
    summ = {}
    for tag in ["w6a", "own"]:
        summ[tag] = dict(max_mean_E=max(r["res"][tag]["mean_E"] for r in res),
                         max_logE=max(r["res"][tag]["max_logE"] for r in res),
                         **{f"max_P_rej_{a}": max(r["res"][tag][f"P_rej_{a}"] for r in res) for a in ALPHAS + [0.5]})
    summ["decomp_check_max_diff"] = max(r["res"]["decomp_check_max_diff"] for r in res)
    summ["n_laws"] = len(res)
    return dict(summary=summ, rows=res)


def B2_eval(args):
    pa, pb, N, T, seed, which = args
    rng = np.random.default_rng(seed)
    Q = np.outer(pa, pb).ravel()
    full, d0, d1 = V.sample_split(Q, N, T, rng)
    if which == "own":
        LI = V.MyRuleS().log_e_indep(d0, d1)
    else:
        sys.path.insert(0, f"{BASE}/w6_rigorous")
        import rule_s as S
        LI = S.RuleS(design="L-direct/T5/(4,4)").log_e_indep(d0, d1)
    return LI


def B2_search(args):
    seed, N = args
    rng = np.random.default_rng(seed)
    mine = V.MyRuleS()

    def score(la, lb, s2):
        pa = np.exp(la - la.max())
        pa /= pa.sum()
        pb = np.exp(lb - lb.max())
        pb /= pb.sum()
        r = np.random.default_rng(s2)
        full, d0, d1 = V.sample_split(np.outer(pa, pb).ravel(), N, 400, r)
        LI = mine.log_e_indep(d0, d1)
        return float(np.quantile(LI, 0.999)), pa, pb
    la = rng.normal(0, rng.uniform(0.1, 4), 16)
    lb = rng.normal(0, rng.uniform(0.1, 4), 16)
    val, pa, pb = score(la, lb, 1)
    for it in range(25):
        na = la + rng.normal(0, 0.7, 16)
        nb = lb + rng.normal(0, 0.7, 16)
        v, a_, b_ = score(na, nb, 1)
        if v > val:
            la, lb, val, pa, pb = na, nb, v, a_, b_
    return dict(N=N, q999=val, pa=pa.tolist(), pb=pb.tolist())


def B2(pool):
    z = np.load(W4)
    found = pool.map(B2_search, [(500 + s, N) for N in [64, 256, 1024, 4096] for s in range(6)])
    cand = sorted(found, key=lambda r: -r["q999"])
    laws = [(np.array(r["pa"]), np.array(r["pb"]), r["N"]) for r in cand[:8]]
    # structured candidates: ideal marginals, vis marginals, noisy-law marginals, uniform
    rs = V.MyRuleS()
    for N in [64, 1024, 4096]:
        laws.append((rs.ia, rs.ib, N))
        mv = rs.m[0].reshape(16, 16)
        laws.append((mv.sum(1), mv.sum(0), N))
        Q = z["L-direct|T5|4,4|4|K-median"]
        laws.append((Q.sum(1), Q.sum(0), N))
        laws.append((np.full(16, 1 / 16), np.full(16, 1 / 16), N))
    jobs = []
    for li, (pa, pb, N) in enumerate(laws):
        for which in ["own", "w6a"]:
            for s in range(4):
                jobs.append((pa, pb, N, 5000, 900 + 7 * li + s, which))
    LIs = pool.map(B2_eval, jobs)
    out = dict(search=[dict(N=r["N"], q999=r["q999"]) for r in cand], laws=[])
    k = 0
    tot = {"own": {str(a): [0, 0] for a in ALPHAS}, "w6a": {str(a): [0, 0] for a in ALPHAS}}
    for li, (pa, pb, N) in enumerate(laws):
        row = dict(N=N)
        for which in ["own", "w6a"]:
            L = np.concatenate(LIs[k:k + 4])
            k += 4
            row[which] = dict(T=len(L), max_logE=float(L.max()), q999=float(np.quantile(L, 0.999)),
                              mean_E_sample=float(np.exp(L).mean()),
                              rej={str(a): int((L >= math.log(1 / a)).sum()) for a in ALPHAS})
            for a in ALPHAS:
                tot[which][str(a)][0] += row[which]["rej"][str(a)]
                tot[which][str(a)][1] += len(L)
        out["laws"].append(row)
    out["totals"] = {w: {a: dict(rej=v[0], T=v[1], wilson=V.wilson(v[0], v[1])) for a, v in d.items()}
                     for w, d in tot.items()}
    return out


def main():
    nw = int(sys.argv[1]) if len(sys.argv) > 1 else 8
    parts = sys.argv[2].split(",") if len(sys.argv) > 2 else ["A1", "A1r", "A2", "A3", "A4", "A5", "B0", "B1", "B2"]
    t0 = time.time()
    path = os.path.join(HERE, "out", "vp2_calib.json")
    out = json.load(open(path)) if os.path.exists(path) else {}
    rs = V.MyRuleS()
    with Pool(nw) as pool:
        for p in parts:
            t1 = time.time()
            if p == "A1":
                out[p] = A1()
            elif p == "A1r":
                out[p] = A1r(rs)
            elif p == "A2":
                out[p] = A2(pool)
            elif p == "A3":
                out[p] = A3(pool)
            elif p == "A4":
                out[p] = A4(pool)
            elif p == "A5":
                out[p] = A5(pool)
            elif p == "B0":
                out[p] = B0()
            elif p == "B1":
                out[p] = B1(pool)
            elif p == "B2":
                out[p] = B2(pool)
            out.setdefault("sec", {})[p] = time.time() - t1
            with open(path, "w") as fh:
                json.dump(out, fh, indent=1, default=float)
            show = out[p] if p not in ("B1",) else out[p]["summary"]
            if p == "A2":
                show = {k: {kk: vv for kk, vv in v.items() if kk != "all"} for k, v in show.items()}
            if p == "B2":
                show = show["totals"]
            print(p, round(time.time() - t1, 1), "s", json.dumps(show, default=float)[:3000], flush=True)
    print("total", time.time() - t0)


if __name__ == "__main__":
    main()
