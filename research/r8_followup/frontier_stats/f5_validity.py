"""f5_validity.py -- loose-alpha calibration of the generalised rule S (and rule C, randomisation e-value) at r = 13, 17
(FR-S task 5).  Statistic and independence numerator: L-direct profile design (f2_family.json); the checks of the
theorems do not depend on that choice.

Per-pair level alpha in {0.1, 0.01} (THEOREM_F thm 1/2 ingredient):
  a1  tilted tie laws  Q_t ∝ Q_d exp(t Y_jd) with E[Y_jd] = 0 exactly (weakest competitor j of keys d), fixed N in
      {1024, 8192} (Monte Carlo) and anytime sup_{n <= 1024} (per-shot paths)
  a2  two-point mean-zero laws on the extreme cells of Y_ji for EVERY ordered pair: exact binomial at N in
      {64, 256, 1024}; exact anytime dynamic programme (N <= 1024) for the 10 worst pairs
Per-key level beta in {0.1, 0.01}, alpha1 = beta / (r - 2), alpha2 = beta (THEOREM_F thm 4' at loose levels):
  b1  uniform law (every key ties with every key): rate of {some j != d has E^{jd} >= 1/alpha1} (the union event of
      the proof), of {some key passes}, and of any certification by the full rule
  b2  joint tie law: Q ∝ Q_d exp(sum_j t_j Y_jd) with E[Y_jd] = 0 for ALL r - 2 wrong keys simultaneously (exact
      moment matching), same rates
  c   product laws (class (i)): uniform, model-marginal products (L, H), Dirichlet(1), Dirichlet(0.2), near point mass;
      rate of E_I >= 1/alpha2 and of any certification by the full rule (rule S and rule C)
  d   rule C on the uniform law: pairs alone vs the full rule (the independence part is what protects class (i))
  e   randomisation e-value / rank p-value under H0R (data law fixed = law of another key; d uniform): exact average
      over d of P(E >= 1/alpha), P(p <= alpha), alpha in {0.5, 0.25, 0.1}
Every Monte Carlo rate carries a 95 % Wilson interval.  Output: out/f5_validity.json
Run: /Users/topamini/code/양자연구/.venv/bin/python -I f5_validity.py <f2_family.json> [workers]
"""
import os

for _v in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_v] = "1"

import hashlib  # noqa: E402
import json  # noqa: E402
import math  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402
from multiprocessing import Pool  # noqa: E402

import numpy as np  # noqa: E402
from scipy.optimize import brentq, minimize  # noqa: E402
from scipy.stats import binom  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rule_sr as R  # noqa: E402

F2 = json.load(open(sys.argv[1]))
WORKERS = int(sys.argv[2]) if len(sys.argv) > 2 else 6
RS = [13, 17]
ALPHAS = [0.1, 0.01]


def seed(s):
    return int(hashlib.sha256(s.encode()).hexdigest()[:12], 16)


def design(r, dz="L"):
    e = F2["design_laws"][f"{dz}|profile|{r}"]
    return e, np.array(e["Va"]), np.array(e["Vb"]), e["eta"]


def wil(k, n):
    lo, hi = R.wilson(k, n)
    return dict(k=int(k), n=int(n), rate=k / n, lo=lo, hi=hi)


def pair_row(pt, j, i):
    return pt.pairs.index((j, i))


def tilt_one(Q, Y):
    def m(t):
        w = Q * np.exp(t * Y - (t * Y).max())
        return float((w * Y).sum() / w.sum())
    a, b = -1.0, 1.0                                       # m(t) = E_t[Y] is increasing in t
    while m(a) > 0:
        a *= 2
    while m(b) < 0:
        b *= 2
    t = brentq(m, a, b, xtol=1e-14)
    w = Q * np.exp(t * Y - (t * Y).max())
    return w / w.sum()


def tilt_joint(Q, Ys):
    """Q_t ∝ Q exp(t . Y) with E[Y_l] = 0 for every row of Ys (convex dual: minimise log E_Q exp(t . Y))."""
    def f(t):
        z = t @ Ys
        mx = z.max()
        w = Q * np.exp(z - mx)
        s = w.sum()
        return math.log(s) + mx, (Ys @ w) / s
    res = minimize(lambda t: f(t), np.zeros(len(Ys)), jac=True, method="BFGS", options=dict(gtol=1e-13, maxiter=5000))
    t = res.x
    for _ in range(30):                                   # Newton polish
        z = t @ Ys
        w = Q * np.exp(z - z.max())
        w /= w.sum()
        g = Ys @ w
        H = (Ys * w) @ Ys.T - np.outer(g, g)
        t = t - np.linalg.solve(H + 1e-15 * np.eye(len(t)), g)
    z = t @ Ys
    w = Q * np.exp(z - z.max())
    return w / w.sum()


def job_a1(args):
    r, d, alpha = args
    e, Va, Vb, eta = design(r)
    Q = R.model_laws(r, Va, Vb, eta)
    pt = R.PairTests(R.stat_vis(r, Va, Vb))
    j = e["per_key"][d - 1]["weakest_competitor"] - 1
    row = pair_row(pt, j, d - 1)
    Qt = tilt_one(Q[d - 1], pt.Y[row])
    thr = math.log(1 / alpha)
    rng = np.random.default_rng(seed(f"a1|{r}|{d}|{alpha}"))
    out = dict(r=r, d=d, j=j + 1, alpha=alpha, EY=float(pt.Y[row] @ Qt))
    LFr = pt.LF.reshape(len(pt.pairs), pt.K, pt.ncell)[row]
    for N, T in [(1024, 6000), (8192, 6000)]:
        c = rng.multinomial(N, Qt, size=T).astype(float)
        L = R._logsumexp(c @ LFr.T + pt.logw[None, :], axis=1)
        out[f"fixed_N{N}"] = wil(int((L >= thr).sum()), T)
    T = 3000
    cells = rng.choice(pt.ncell, size=(T, 1024), p=Qt)
    cum = np.cumsum(LFr[:, cells], axis=2) + pt.logw[:, None, None]      # (K, T, n)
    path = R._logsumexp(cum, axis=0)
    out["anytime_N1024"] = wil(int((path.max(1) >= thr).sum()), T)
    return out


def anytime_two_point(N, q, ly_up, ly_dn, logw, thr):
    """exact P(sup_{n <= N} log E_n >= thr) for i.i.d. two-point increments (up with prob q)."""
    probs = np.array([1.0])
    absorbed = 0.0
    for n in range(1, N + 1):
        new = np.zeros(n + 1)
        new[1:] += probs * q
        new[:-1] += probs * (1 - q)
        k = np.arange(n + 1)
        L = R._logsumexp(k[:, None] * ly_up[None, :] + (n - k)[:, None] * ly_dn[None, :] + logw[None, :], axis=1)
        hit = L >= thr
        absorbed += new[hit].sum()
        new[hit] = 0.0
        probs = new
    return absorbed


def job_a2(r):
    e, Va, Vb, eta = design(r)
    pt = R.PairTests(R.stat_vis(r, Va, Vb))
    out = dict(r=r, n_pairs=len(pt.pairs))
    worst = []
    for alpha in ALPHAS:
        thr = math.log(1 / alpha)
        mx = {}
        for N in [64, 256, 1024]:
            best = 0.0
            for p in range(len(pt.pairs)):
                Y = pt.Y[p]
                yp = float(Y.max())
                q = 1.0 / (1.0 + yp)                      # q yp - (1 - q) = 0
                k = np.arange(N + 1)
                L = R._logsumexp(k[:, None] * np.log1p(pt.theta * yp)[None, :] +
                                 (N - k)[:, None] * np.log1p(-pt.theta)[None, :] + pt.logw[None, :], axis=1)
                rej = np.where(L >= thr)[0]
                P = float(binom.sf(rej[0] - 1, N, q)) if len(rej) else 0.0
                if N == 1024:
                    worst.append((P, p, alpha))
                best = max(best, P)
            mx[f"N{N}"] = best
        out[f"fixed_max_alpha{alpha}"] = mx
    any_res = {}
    for alpha in ALPHAS:
        thr = math.log(1 / alpha)
        cand = sorted([w for w in worst if w[2] == alpha], reverse=True)[:10]
        vals = []
        for _, p, _a in cand:
            yp = float(pt.Y[p].max())
            vals.append(anytime_two_point(1024, 1 / (1 + yp), np.log1p(pt.theta * yp), np.log1p(-pt.theta), pt.logw, thr))
        any_res[f"alpha{alpha}"] = max(vals)
    out["anytime_max_N1024_worst10"] = any_res
    return out


def full_rates(rule, Q, N, T, rng, betas, d=None):
    """rates of the per-key events on T tables of N shots from Q at loose levels beta (alpha1 = beta/(r-2))."""
    r = rule.r
    n0, n1 = rule.ind.split_sizes(N)
    c0 = rng.multinomial(n0, Q, size=T).astype(float)
    c1 = rng.multinomial(n1, Q, size=T).astype(float)
    full = c0 + c1
    Lm, LE = rule.pt.min_log_e(full)
    LI = rule.ind.log_e(c0, c1)
    out = {}
    for beta in betas:
        thr1, thr2 = math.log((r - 2) / beta), math.log(1 / beta)
        dec = rule.decide_from_parts(Lm, LI, thr1=thr1, thr2=thr2)
        o = dict(any_cert=wil(int(dec["certified"].sum()), T), indep_reject=wil(int(dec["indep_reject"].sum()), T),
                 some_key_passes=wil(int((dec["n_pass"] > 0).sum()), T))
        if d is not None:
            others = np.delete(np.arange(r - 1), d - 1)
            union = (LE[:, others, d - 1] >= thr1).any(1)
            o["union_event_some_E_jd"] = wil(int(union.sum()), T)
            o["wrong_key_cert"] = wil(int(((dec["cert_key"] != 0) & (dec["cert_key"] != d)).sum()), T)
            o["wrong_key_passes"] = wil(int(dec["passes"][:, others].any(1).sum()), T)
        out[f"beta{beta}"] = o
    return out


def job_b(args):
    r, kind, N = args
    e, Va, Vb, eta = design(r)
    rule = R.RuleSR(r, Va, Vb, stat="vis")
    rng = np.random.default_rng(seed(f"b|{r}|{kind}|{N}"))
    d = 1
    Q = R.model_laws(r, Va, Vb, eta)
    if kind == "uniform":
        L = np.full(rule.ncell, 1.0 / rule.ncell)
        info = {}
    else:
        rows = [pair_row(rule.pt, j, d - 1) for j in range(r - 1) if j != d - 1]
        L = tilt_joint(Q[d - 1], rule.pt.Y[rows])
        EY = rule.pt.Y[rows] @ L
        info = dict(max_abs_EY=float(np.abs(EY).max()), TVD_from_Qd=float(0.5 * np.abs(L - Q[d - 1]).sum()))
    T = 3000 if N <= 1024 else 1500
    res = full_rates(rule, L, N, T, rng, ALPHAS, d=d)
    return dict(r=r, kind=kind, N=N, d=d, info=info, rates=res)


def product_laws(r, rng):
    m = R.mstages(r)
    M = 1 << m
    laws = {"uniform": np.full(M * M, 1.0 / (M * M))}
    for dz in ["L", "H"]:
        e, Va, Vb, eta = design(r, dz)
        A = R.model_laws(r, Va, Vb, eta)[0].reshape(M, M)
        laws[f"marg_{dz}"] = np.outer(A.sum(1), A.sum(0)).ravel()
    for conc in [1.0, 0.2]:
        laws[f"dirichlet{conc}"] = np.outer(rng.dirichlet(np.full(M, conc)), rng.dirichlet(np.full(M, conc))).ravel()
    pa = np.full(M, 0.1 / (M - 1))
    pa[3] = 0.9
    pb = np.full(M, 0.1 / (M - 1))
    pb[5] = 0.9
    laws["near_point_mass"] = np.outer(pa, pb).ravel()
    return laws


def job_c(args):
    r, lname, N = args
    rng = np.random.default_rng(seed(f"c|{r}|{lname}|{N}"))
    laws = product_laws(r, np.random.default_rng(seed(f"claws|{r}")))
    L = laws[lname]
    e, Va, Vb, eta = design(r)
    T = 3000 if N <= 1024 else 1500
    out = dict(r=r, law=lname, N=N)
    for stat in ["vis", "cand_round"]:
        rule = R.RuleSR(r, Va, Vb, stat=stat)
        rr = np.random.default_rng(seed(f"c|{r}|{lname}|{N}|{stat}"))
        out[stat] = full_rates(rule, L, N, T, rr, ALPHAS)
    return out


def job_d(args):
    r, N = args
    e, Va, Vb, eta = design(r)
    rule = R.RuleSR(r, Va, Vb, stat="cand_round")
    rng = np.random.default_rng(seed(f"d|{r}|{N}"))
    U = np.full(rule.ncell, 1.0 / rule.ncell)
    T = 3000 if N <= 8192 else 1000
    n0, n1 = rule.ind.split_sizes(N)
    c0 = rng.multinomial(n0, U, size=T).astype(float)
    c1 = rng.multinomial(n1, U, size=T).astype(float)
    Lm, _ = rule.pt.min_log_e(c0 + c1)
    LI = rule.ind.log_e(c0, c1)
    out = dict(r=r, N=N)
    pi = np.bincount(R.cand_round(r, rule.ma, rule.mb), minlength=r)[1:] / rule.ncell
    out["pi_uniform_max_over_min"] = float(pi.max() / pi.min())
    out["most_frequent_candidate"] = int(np.argmax(pi) + 1)
    for beta in ALPHAS:
        thr1, thr2 = math.log((r - 2) / beta), math.log(1 / beta)
        passes = Lm >= thr1
        dec = rule.decide_from_parts(Lm, LI, thr1=thr1, thr2=thr2)
        out[f"beta{beta}"] = dict(pairs_only_some_key_passes=wil(int(passes.any(1).sum()), T),
                                  full_rule_any_cert=wil(int(dec["certified"].sum()), T))
    return out


def job_e(r):
    e, Va, Vb, eta = design(r)
    Q = R.model_laws(r, Va, Vb, eta)
    m = R.mstages(r)
    cr = R.cand_round(r, m, m)
    F = R.stat_candidate(cr, r)
    rng = np.random.default_rng(seed(f"e|{r}"))
    out = dict(r=r)
    for src in [3, 7]:                 # data law = law of key src (no information about the referee's key)
        for N in [16, 128, 1024]:
            h = rng.multinomial(N, Q[src - 1], size=2000) @ F.T
            K = r - 1
            res = {}
            for a in [0.5, 0.25, 0.1]:
                pe = pp = pu = 0.0
                for d in range(1, r):
                    E = np.where(h.sum(1) > 0, K * h[:, d - 1] / np.maximum(h.sum(1), 1), 0.0)
                    p = (h >= h[:, [d - 1]]).sum(1) / K
                    o = np.delete(h, d - 1, axis=1).max(1)
                    U = np.where(h[:, d - 1] > o, K, 0.0)
                    pe += (E >= 1 / a).mean() / K
                    pp += (p <= a).mean() / K
                    pu += (U >= 1 / a).mean() / K
                res[f"alpha{a}"] = dict(P_E_ge_1_over_alpha=pe, P_p_le_alpha=pp, P_uniqueTopE_ge_1_over_alpha=pu)
            res["mean_E_over_d_and_data"] = float(np.mean([np.where(h.sum(1) > 0, K * h[:, d - 1] / np.maximum(h.sum(1), 1),
                                                                    0.0).mean() for d in range(1, r)]))
            out[f"src{src}|N{N}"] = res
    return out


def main():
    t0 = time.time()
    jobs_a1 = []
    for r in RS:
        for d in range(1, r, 3):
            for a in ALPHAS:
                jobs_a1.append((r, d, a))
    jobs_b = [(r, k, N) for r in RS for k in ["uniform", "joint_tie"] for N in [1024, 8192]]
    jobs_c = [(r, ln, N) for r in RS for ln in ["uniform", "marg_L", "marg_H", "dirichlet1.0", "dirichlet0.2",
                                                "near_point_mass"] for N in [1024, 8192]]
    jobs_d = [(r, N) for r in RS for N in [1024, 8192, 65536]]
    with Pool(WORKERS) as pool:
        ra2 = pool.map_async(job_a2, RS)
        rb = pool.map_async(job_b, jobs_b, chunksize=1)
        rc = pool.map_async(job_c, jobs_c, chunksize=1)
        ra1 = pool.map_async(job_a1, jobs_a1, chunksize=1)
        rd = pool.map_async(job_d, jobs_d, chunksize=1)
        re = pool.map_async(job_e, RS)
        out = dict(a1=ra1.get(), a2=ra2.get(), b=rb.get(), c=rc.get(), d=rd.get(), e=re.get())
    # summary flags: every Monte Carlo rate's Wilson lower end <= level, exact values <= level
    viol = []
    for x in out["a1"]:
        for k in ["fixed_N1024", "fixed_N8192", "anytime_N1024"]:
            if x[k]["lo"] > x["alpha"]:
                viol.append(("a1", x["r"], x["d"], k))
    for x in out["a2"]:
        for a in ALPHAS:
            if max(x[f"fixed_max_alpha{a}"].values()) > a or x["anytime_max_N1024_worst10"][f"alpha{a}"] > a:
                viol.append(("a2", x["r"], a))
    for x in out["b"]:
        for a in ALPHAS:
            o = x["rates"][f"beta{a}"]
            for k in ["union_event_some_E_jd", "wrong_key_cert", "any_cert"]:
                if o[k]["lo"] > a:
                    viol.append(("b", x["r"], x["kind"], x["N"], a, k))
    for x in out["c"]:
        for st in ["vis", "cand_round"]:
            for a in ALPHAS:
                o = x[st][f"beta{a}"]
                for k in ["any_cert", "indep_reject"]:
                    if o[k]["lo"] > a:
                        viol.append(("c", x["r"], x["law"], x["N"], st, a, k))
    for x in out["d"]:
        for a in ALPHAS:
            if x[f"beta{a}"]["full_rule_any_cert"]["lo"] > a:
                viol.append(("d", x["r"], x["N"], a))
    for x in out["e"]:
        for k, v in x.items():
            if k == "r":
                continue
            for a in [0.5, 0.25, 0.1]:
                vv = v[f"alpha{a}"]
                if max(vv.values()) > a + 1e-12:
                    viol.append(("e", x["r"], k, a))
    out["violations"] = viol
    out["ALL_PASS"] = len(viol) == 0
    out["seconds"] = time.time() - t0
    json.dump(out, open(os.path.join(HERE, "out", "f5_validity.json"), "w"), indent=1, default=float)
    print("violations", viol, "ALL_PASS", out["ALL_PASS"], f"{out['seconds']:.0f}s")


if __name__ == "__main__":
    main()
