"""s3_validity.py -- validity checks of rule S at LOOSE alpha (0.1 and 0.01), where violations would be visible.

(a) pair tests on boundary laws with E[Y] = 0 exactly
    a1  exponentially tilted noisy laws: Q_t ∝ Q_d exp(t Y_jd), t solving E[Y_jd] = 0, for the weakest competitor j of
        every key d (L-direct T5 (4,4), K-median and K-layered); Monte Carlo of the fixed-N test, N in {1024, 8192,
        32768}; anytime (sup over n <= 1024) by per-shot paths.
    a2  adversarial two-point laws realised on cells: every ordered pair, every (negative cell, positive cell)
        combination, mean exactly 0; the fixed-N rejection probability is computed EXACTLY (log E is decreasing in
        the number k of negative outcomes, so the rejection region is k <= k*; P = BinomCDF(k*)); maximum reported.
        Anytime version (sup over n <= 1024) by exact dynamic programming for the 20 worst laws.
    a3  three-point mean-zero laws (random cells, random point of the mean-zero segment): exact trinomial at N = 1024
        (and the worst ones by Monte Carlo at N = 8192).
(b) independence test on product laws: uniform, product of the marginals of every noisy key law (L-direct and
    H-direct, K-median and K-layered), random Dirichlet marginals (concentration 1 and 0.2), near point-mass products;
    N in {1024, 8192, 32768}; rate of E_I >= 1/alpha and of ANY certification by the full rule at loose alpha.
(c) informative: the old W2 rule R at loose thresholds (tau = ln(10/alpha), z_v = Phi_bar^-1(alpha/9)) on exact
    KL-tie laws (swap-symmetrised noisy laws, keys j and j^-1 tie) and on product laws; rule S on the same laws.
Every Monte Carlo rate carries a two-sided 95 % Wilson interval.  Output: out/s3_validity.json
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s3_validity.py [workers] [prereg.json]
"""
import hashlib
import json
import math
import os
import sys
import time
from multiprocessing import Pool

import numpy as np
from scipy.optimize import brentq
from scipy.stats import binom, norm

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rule_s as S  # noqa: E402

D = S.D
W4NPZ = "/Users/topamini/code/양자연구/research/r6_m4_redesign/w4_eval/out/s2_noise.npz"
PREREG = sys.argv[2] if len(sys.argv) > 2 else S.PREREG_PATH
ALPHAS = [0.1, 0.01]
NS = [1024, 8192, 32768]
DESIGN = "L-direct/T5/(4,4)"


def seed(s):
    return int(hashlib.sha256(s.encode()).hexdigest()[:12], 16)


def loose_rule(alpha, prereg=PREREG, design=DESIGN):
    pr = json.load(open(prereg))
    pr["rule"]["alpha1"] = alpha
    pr["rule"]["alpha2"] = alpha
    return S.RuleS(pr, design=design)


def laws(pol, st):
    z = np.load(W4NPZ)
    return {d: z[f"{pol}|T5|4,4|{d}|{st}"].ravel() / z[f"{pol}|T5|4,4|{d}|{st}"].sum() for d in range(1, 11)}


def wil(k, n):
    lo, hi = S.wilson(k, n)
    return dict(k=int(k), n=int(n), rate=k / n, lo=lo, hi=hi)


# ------------------------------------------------------------------ (a1) tilted boundary laws
def tilt_to_zero(Q, Y):
    f = lambda t: float((Q * np.exp(t * Y) * Y).sum())  # noqa: E731
    if f(0) <= 0:
        t = brentq(f, 0, 200)
    else:
        t = brentq(f, -200, 0)
    Qt = Q * np.exp(t * Y)
    return Qt / Qt.sum(), t


def job_a1(args):
    st, d, alpha, N, trials = args
    rs = loose_rule(alpha)
    Q = laws("L-direct", st)[d]
    Ef = rs.f @ Q
    j = min((Ef[d - 1] - Ef[k], k + 1) for k in range(10) if k != d - 1)[1]
    p = rs.pairs.index((j - 1, d - 1))
    Qt, t = tilt_to_zero(Q, rs.Y[p])
    rng = np.random.default_rng(seed(f"a1|{st}|{d}|{alpha}|{N}"))
    rej = 0
    full_cert_j = 0
    done = 0
    while done < trials:
        m = min(2000, trials - done)
        full, d0, d1 = S.sample_split(Qt, N, m, rng, rs.split_num, rs.split_den)
        LE = rs.pair_log_e(full)
        rej += int((LE[:, j - 1, d - 1] >= rs.thr1).sum())
        r = rs.decide_from_parts(LE, rs.log_e_indep(d0, d1))
        full_cert_j += int((r["cert_key"] == j).sum())
        done += m
    out = dict(setting=st, d=d, j=j, alpha=alpha, N=N, tilt=t, mean_Y=float((Qt * rs.Y[p]).sum()),
               test_reject=wil(rej, trials), rule_certifies_j=wil(full_cert_j, trials))
    if N == 1024:   # anytime: sup over n <= 1024 by per-shot paths
        ntr = 4000
        cells = rng.choice(Qt.size, size=(ntr, N), p=Qt)
        LF = rs.LF.reshape(len(rs.pairs), rs.K, rs.ncell)[p]                  # (K, ncell)
        hit = 0
        for a in range(0, ntr, 500):
            steps = LF[:, cells[a:a + 500]]                                     # (K, b, N)
            path = S._logsumexp(np.cumsum(steps, axis=2) + rs.logw[:, None, None], axis=0)
            hit += int((path.max(1) >= rs.thr1).sum())
        out["anytime_sup_n_le_1024"] = wil(hit, ntr)
    return out


# ------------------------------------------------------------------ (a2) exact two-point laws
def logE_two_point(rs, y1, y2, k, N):
    """log E after N shots with k outcomes y1 (<0) and N-k outcomes y2 (>0); arrays broadcast."""
    a = np.log1p(rs.theta[:, None] * y1[None, :])          # (K, C)
    b = np.log1p(rs.theta[:, None] * y2[None, :])
    v = rs.logw[:, None] + k[None, :] * a + (N - k[None, :]) * b
    return S._logsumexp(v, axis=0)


def kstar(rs, y1, y2, N, thr):
    """largest k in [-1, N] with log E(k) >= thr (log E decreasing in k)."""
    lo = np.full(y1.shape, -1.0)
    hi = np.full(y1.shape, float(N))
    ok_hi = logE_two_point(rs, y1, y2, hi, N) >= thr
    for _ in range(40):
        mid = np.floor((lo + hi) / 2)
        good = logE_two_point(rs, y1, y2, np.maximum(mid, 0), N) >= thr
        lo = np.where(good & (mid >= 0), mid, lo)
        hi = np.where(good & (mid >= 0), hi, mid)
        if np.all(hi - lo <= 1):
            break
    return np.where(ok_hi, float(N), lo)


def job_a2(alpha):
    rs = loose_rule(alpha)
    res = {}
    worst_all = []
    for N in NS:
        best = (0.0, None)
        allrates = []
        for p, (j, i) in enumerate(rs.pairs):
            Y = rs.Y[p]
            yn = np.unique(np.round(Y[Y < -1e-9], 12))
            yp = np.unique(np.round(Y[Y > 1e-9], 12))
            y1, y2 = np.meshgrid(yn, yp, indexing="ij")
            y1, y2 = y1.ravel(), y2.ravel()
            p1 = y2 / (y2 - y1)                       # P(y1) for mean 0
            ks = kstar(rs, y1, y2, N, rs.thr1)
            P = np.nan_to_num(np.where(ks >= 0, binom.cdf(ks, N, p1), 0.0), nan=1.0)   # nan would be flagged
            q = int(np.argmax(P))
            allrates.append(float(P[q]))
            worst_all.append((float(P[q]), N, j + 1, i + 1, float(y1[q]), float(y2[q])))
            if P[q] > best[0]:
                best = (float(P[q]), dict(pair=[j + 1, i + 1], y_neg=float(y1[q]), y_pos=float(y2[q]),
                                          p_neg=float(p1[q]), kstar=int(ks[q])))
        res[N] = dict(max_exact_reject=best[0], argmax=best[1], n_pairs=len(rs.pairs),
                      median_over_pairs=float(np.median(allrates)), alpha=alpha, ok=best[0] <= alpha)
    # anytime (sup over n <= 1024) for the 20 worst laws at N = 1024: exact DP over (n, k)
    worst = sorted([w for w in worst_all if w[1] == 1024], reverse=True)[:20]
    anyt = []
    for P0, N, j, i, y1, y2 in worst:
        p1 = y2 / (y2 - y1)
        alive = np.zeros(N + 2)
        alive[0] = 1.0
        crossed = 0.0
        a, b = np.log1p(rs.theta * y1), np.log1p(rs.theta * y2)
        for n in range(1, N + 1):
            new = np.zeros(N + 2)
            new[1:n + 1] += alive[0:n] * p1
            new[0:n] += alive[0:n] * (1 - p1)
            k = np.arange(n + 1)
            le = S._logsumexp(rs.logw[:, None] + k[None, :] * a[:, None] + (n - k[None, :]) * b[:, None], axis=0)
            hit = le >= rs.thr1
            crossed += float(new[:n + 1][hit].sum())
            new[:n + 1][hit] = 0.0
            alive = new
        anyt.append(dict(pair=[j, i], y_neg=y1, y_pos=y2, fixedN_1024=P0, sup_n_le_1024=crossed))
    return dict(alpha=alpha, fixedN=res, anytime_worst20=anyt,
                anytime_max=max(a["sup_n_le_1024"] for a in anyt))


# ------------------------------------------------------------------ (a3) three-point laws, exact trinomial at N = 1024
def job_a3(args):
    alpha, nlaws = args
    rs = loose_rule(alpha)
    rng = np.random.default_rng(seed(f"a3|{alpha}"))
    N = 1024
    from scipy.special import gammaln
    k1, k2 = np.meshgrid(np.arange(N + 1), np.arange(N + 1), indexing="ij")
    valid = k1 + k2 <= N
    k3 = N - k1 - k2
    lnc = gammaln(N + 1) - gammaln(k1 + 1) - gammaln(k2 + 1) - gammaln(np.maximum(k3, 0) + 1)
    out = []
    for _ in range(nlaws):
        p = rng.integers(len(rs.pairs))
        Y = rs.Y[p]
        neg, pos = np.where(Y < 0)[0], np.where(Y > 0)[0]
        # extreme-ish choice half the time: most negative cell
        neg, pos = neg[Y[neg] < -1e-9], pos[Y[pos] > 1e-9]
        c1 = int(np.argmin(Y)) if rng.random() < 0.5 else int(rng.choice(neg))
        c2, c3 = (int(x) for x in rng.choice(pos, 2, replace=False)) if rng.random() < 0.5 else \
            (int(rng.choice(neg)), int(rng.choice(pos)))
        y = np.array([Y[c1], Y[c2], Y[c3]])
        # mean-zero segment: q = (q1, q2, q3) with q.y = 0, q >= 0, sum 1 -> random point
        for _try in range(100):
            q = rng.dirichlet(np.ones(3))
            # project onto mean zero by adjusting along a direction keeping the sum 1
            dvec = y - y.mean()                                        # sum 0, dvec.y = sum (y - ybar)^2 > 0
            q = q - (q @ y) / (dvec @ y) * dvec
            if np.all(q > 0):
                break
        else:
            continue
        lq = np.log(q)
        logE = S._logsumexp(rs.logw[:, None, None] + k1[None] * np.log1p(rs.theta[:, None, None] * y[0])
                            + k2[None] * np.log1p(rs.theta[:, None, None] * y[1])
                            + k3[None] * np.log1p(rs.theta[:, None, None] * y[2]), axis=0)
        lp = lnc + k1 * lq[0] + k2 * lq[1] + np.maximum(k3, 0) * lq[2]
        P = float(np.exp(lp[valid & (logE >= rs.thr1)]).sum())
        out.append(dict(pair=[rs.pairs[p][0] + 1, rs.pairs[p][1] + 1], y=y.tolist(), q=q.tolist(), P_reject=P))
    out.sort(key=lambda r: -r["P_reject"])
    if not out:
        raise RuntimeError("no three-point law constructed")
    return dict(alpha=alpha, N=N, n_laws=len(out), max_P=out[0]["P_reject"], top5=out[:5])


# ------------------------------------------------------------------ (b) independence test on product laws
def product_laws():
    L = {"uniform": np.full(256, 1 / 256)}
    for pol in ("L-direct", "H-direct"):
        for st in ("K-median", "K-layered"):
            for d, Q in laws(pol, st).items():
                Qm = Q.reshape(16, 16)
                L[f"marg|{pol}|{st}|{d}"] = np.outer(Qm.sum(1), Qm.sum(0)).ravel()
    rng = np.random.default_rng(seed("dirichlet"))
    for c in (1.0, 0.2):
        for k in range(10):
            L[f"dirichlet{c}|{k}"] = np.outer(rng.dirichlet(np.full(16, c)), rng.dirichlet(np.full(16, c))).ravel()
    for eps in (0.03, 0.003):
        a = np.full(16, eps / 15)
        a[0] = 1 - eps
        b = np.full(16, eps / 15)
        b[5] = 1 - eps
        L[f"pointmass{eps}"] = np.outer(a, b).ravel()
        L[f"pointmass{eps}|a_only"] = np.outer(a, np.full(16, 1 / 16)).ravel()
    return L


def job_b(args):
    name, Q, alpha, N, trials = args
    rs = loose_rule(alpha)
    rng = np.random.default_rng(seed(f"b|{name}|{alpha}|{N}"))
    rej = 0
    anyc = 0
    done = 0
    while done < trials:
        m = min(2000, trials - done)
        full, d0, d1 = S.sample_split(Q, N, m, rng, rs.split_num, rs.split_den)
        LI = rs.log_e_indep(d0, d1)
        r = rs.decide_from_parts(rs.pair_log_e(full), LI)
        rej += int((LI >= rs.thr2).sum())
        anyc += int(r["certified"].sum())
        done += m
    return dict(law=name, alpha=alpha, N=N, indep_reject=wil(rej, trials), any_cert=wil(anyc, trials))


# ------------------------------------------------------------------ (c) rule R vs rule S on KL-tie laws (informative)
def job_c(args):
    lawname, Q, keys, alpha, N, trials = args
    tau = math.log(10.0 / alpha)
    zv = float(norm.isf(alpha / 9))
    rng = np.random.default_rng(seed(f"c|{lawname}|{alpha}|{N}"))
    rs = loose_rule(alpha)
    cR = cS = 0
    done = 0
    while done < trials:
        m = min(2000, trials - done)
        full, d0, d1 = S.sample_split(Q, N, m, rng, rs.split_num, rs.split_den)
        dec = D.decode_batch(full.reshape(m, 16, 16), 4, 4, tau=tau, z_v=zv, rule="R")
        cR += int(np.asarray(dec["certified"]).sum())
        r = rs.decide_from_parts(rs.pair_log_e(full), rs.log_e_indep(d0, d1))
        cS += int(r["certified"].sum())
        done += m
    return dict(law=lawname, tie_keys=keys, alpha=alpha, N=N, tau=tau, z_v=zv,
                ruleR_any_cert=wil(cR, trials), ruleS_any_cert=wil(cS, trials))


def main():
    nw = int(sys.argv[1]) if len(sys.argv) > 1 else 12
    t0 = time.time()
    out = dict(prereg=PREREG, prereg_sha256=S.file_sha256(PREREG), design=DESIGN, alphas=ALPHAS, Ns=NS)
    rs = loose_rule(0.1)
    out["b_ji_min"] = float(rs.b.min())
    out["Y_min"] = float(rs.Y.min())
    with Pool(nw) as pool:
        A2 = pool.map_async(job_a2, ALPHAS)
        A3 = pool.map_async(job_a3, [(a, 300) for a in ALPHAS])
        a1_tasks = [(st, d, a, N, 20000) for st in ("K-median", "K-layered") for d in range(1, 11) for a in ALPHAS
                    for N in NS]
        A1 = pool.map_async(job_a1, a1_tasks, chunksize=1)
        PL = product_laws()
        b_tasks = [(nm, Q, a, N, 20000) for nm, Q in PL.items() for a in ALPHAS for N in NS]
        B = pool.map_async(job_b, b_tasks, chunksize=1)
        c_tasks = []
        for pol in ("L-direct", "H-direct"):
            for st in ("K-median",):
                Ls = laws(pol, st)
                for j in (2, 3, 4):        # j and j^-1 (6, 4, 3): swap-symmetrised law is an exact KL tie
                    Qm = Ls[j].reshape(16, 16)
                    Qs = (0.5 * (Qm + Qm.T)).ravel()
                    for a in ALPHAS:
                        for N in (256, 1024, 4096):
                            c_tasks.append((f"tie|{pol}|{st}|{j}", Qs, [j, D.inverse_mod(j)], a, N, 20000))
        for a in ALPHAS:
            for N in (256, 1024, 4096):
                c_tasks.append(("uniform", np.full(256, 1 / 256), [], a, N, 20000))
                Qm = laws("L-direct", "K-median")[4].reshape(16, 16)
                c_tasks.append(("marg|L-direct|K-median|4", np.outer(Qm.sum(1), Qm.sum(0)).ravel(), [], a, N, 20000))
        C = pool.map_async(job_c, c_tasks, chunksize=1)
        out["a2_two_point_exact"] = A2.get()
        print("a2", round(time.time() - t0), flush=True)
        out["a3_three_point_exact"] = A3.get()
        print("a3", round(time.time() - t0), flush=True)
        out["a1_tilted"] = A1.get()
        print("a1", round(time.time() - t0), flush=True)
        out["b_products"] = B.get()
        print("b", round(time.time() - t0), flush=True)
        out["c_ruleR_vs_ruleS"] = C.get()
        print("c", round(time.time() - t0), flush=True)
    # summaries
    summ = {}
    for a in ALPHAS:
        a1 = [r for r in out["a1_tilted"] if r["alpha"] == a]
        b = [r for r in out["b_products"] if r["alpha"] == a]
        summ[str(a)] = dict(
            a1_max_test_reject=max(r["test_reject"]["rate"] for r in a1),
            a1_any_lower_CI_above_alpha=any(r["test_reject"]["lo"] > a for r in a1),
            a1_max_anytime=max(r["anytime_sup_n_le_1024"]["rate"] for r in a1 if "anytime_sup_n_le_1024" in r),
            a1_max_rule_cert_j=max(r["rule_certifies_j"]["rate"] for r in a1),
            a2_max_exact={N: v["max_exact_reject"] for N, v in
                          next(x for x in out["a2_two_point_exact"] if x["alpha"] == a)["fixedN"].items()},
            a2_anytime_max=next(x for x in out["a2_two_point_exact"] if x["alpha"] == a)["anytime_max"],
            a3_max_exact=next(x for x in out["a3_three_point_exact"] if x["alpha"] == a)["max_P"],
            b_max_indep_reject=max(r["indep_reject"]["rate"] for r in b),
            b_any_lower_CI_above_alpha=any(r["indep_reject"]["lo"] > a for r in b),
            b_max_any_cert=max(r["any_cert"]["rate"] for r in b),
            c_ruleR_max=max(r["ruleR_any_cert"]["rate"] for r in out["c_ruleR_vs_ruleS"] if r["alpha"] == a),
            c_ruleR_any_lower_CI_above_alpha=any(r["ruleR_any_cert"]["lo"] > a for r in out["c_ruleR_vs_ruleS"]
                                                 if r["alpha"] == a),
            c_ruleS_max=max(r["ruleS_any_cert"]["rate"] for r in out["c_ruleR_vs_ruleS"] if r["alpha"] == a))
    out["summary"] = summ
    out["sec"] = time.time() - t0
    with open(os.path.join(HERE, "out", "s3_validity.json"), "w") as fh:
        json.dump(out, fh, indent=1, default=float)
    print(json.dumps(summ, indent=1, default=float))
    print("sec", round(time.time() - t0, 1))


if __name__ == "__main__":
    main()
