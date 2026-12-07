"""s5_alpha_checks.py -- H5: Monte Carlo check of the two building blocks of the bound at alpha levels that Monte Carlo
can resolve (the registered 1e-7 cannot be resolved; this checks the machinery, with the OWN rule implementation).

(a) Theorem 1/2 (pair test, class (ii) boundary): laws Q = lam Q_j + (1 - lam) Q_d (own DM target laws, K-median and
    K-median-x2.5) with lam chosen so that E_Q[f_j - f_d] = 0 exactly.  P(log E^{jd}_N >= log(1/alpha)) at N = 8,192
    (fixed N) and P(max_{n <= N} log E^{jd}_n >= log(1/alpha)) (anytime, per-shot sequences) must be <= alpha.
(b) Theorem 3 (independence test, class (i)): i.i.d. product laws (uniform, products of target / KF marginals, small-
    support products with exact D0 ties).  P(log E_I >= log(1/alpha)) <= alpha and mean E_I <= 1 (up to MC error).
Writes out/s5_alpha_checks.json.
"""
import json
import math
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np

import h5lib as H

ALPHAS = [0.5, 0.2, 0.1, 0.05, 0.02, 0.01]
Z99 = 2.5758293035489004


def wilson_lo(k, n, z=Z99):
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return max(0.0, c - h)


def viol(pdict, n):
    """alpha levels where the bound P <= alpha is REJECTED: two-sided 99 % Wilson lower bound of the MC estimate > alpha
    (an estimate slightly above alpha is expected when the bound is tight, e.g. Ville for a martingale's running max)."""
    return [al for al in ALPHAS if wilson_lo(round(pdict[str(al)] * n), n) > al]


def main():
    t0 = time.time()
    me = H.MyRuleS3()
    laws = np.load(os.path.join(H.OUT, "laws_h5.npz"))
    rng = np.random.default_rng(np.random.SeedSequence(entropy=20261207, spawn_key=(5, 55)))
    out = dict(pair_boundary=[], indep_product=[])
    N = 8192
    n0, n1 = me.sizes(N)
    # ---------------- (a) pair-test boundary laws
    for s in ["K-median", "K-median-x2.5"]:
        for d in [2, 3, 7]:
            Qd = laws["key%d|%s" % (d, s)].ravel()
            Ef = me.f @ Qd
            j_close = int(np.argmin([Ef[d - 1] - Ef[j] if j != d - 1 else np.inf for j in range(10)])) + 1
            j_mirror = 11 - d
            for j in sorted({j_close, j_mirror}):
                Qj = laws["key%d|%s" % (j, s)].ravel()
                a_d = float((me.f[j - 1] - me.f[d - 1]) @ Qd)     # < 0
                a_j = float((me.f[j - 1] - me.f[d - 1]) @ Qj)     # > 0
                lam = -a_d / (a_j - a_d)
                Q = lam * Qj + (1 - lam) * Qd
                mean_Y = float((me.f[j - 1] - me.f[d - 1]) @ Q)
                a = list(me.opp[j - 1]).index(d - 1)
                LTjd = me.LT.reshape(me.LT.shape[0], 10, 9, me.K)[:, j - 1, a, :]      # (256, K)
                # fixed N, many tables
                T = 20000
                full = rng.multinomial(N, Q, size=T)
                S = full @ LTjd
                mx = S.max(1)
                LE = mx + np.log(np.exp(S - mx[:, None]).mean(1))
                # anytime: per-shot sequences
                Ts = 2000
                runmax = np.full(Ts, -np.inf)
                cum = np.zeros((Ts, me.K))
                for blk in range(N // 1024):
                    x = rng.choice(256, size=(Ts, 1024), p=Q)
                    inc = LTjd[x]                                   # (Ts, 1024, K)
                    c = cum[:, None, :] + np.cumsum(inc, axis=1)
                    m = c.max(2)
                    path = m + np.log(np.exp(c - m[..., None]).mean(2))
                    runmax = np.maximum(runmax, path.max(1))
                    cum = c[:, -1, :]
                row = dict(setting=s, true_key=d, wrong_key=j, lam=lam, mean_Y_at_lam=mean_Y, tables=T, sequences=Ts,
                           mean_E_fixed=float(np.exp(LE).mean()), max_logE_fixed=float(LE.max()),
                           p_fixed={str(al): float((LE >= math.log(1 / al)).mean()) for al in ALPHAS},
                           p_anytime={str(al): float((runmax >= math.log(1 / al)).mean()) for al in ALPHAS})
                row["violations_fixed"] = viol(row["p_fixed"], T)
                row["violations_anytime"] = viol(row["p_anytime"], Ts)
                row["estimate_above_alpha_anytime"] = [al for al in ALPHAS if row["p_anytime"][str(al)] > al]
                out["pair_boundary"].append(row)
                print(json.dumps({k: v for k, v in row.items()}), flush=True)
    # ---------------- (b) independence test on i.i.d. product laws
    prods = [("uniform", np.full((16, 16), 1 / 256))]
    for name, P in [("target key7 K-median marginals", laws["key7|K-median"]),
                    ("target key4 K-median-x2.5 marginals", laws["key4|K-median-x2.5"]),
                    ("KF K-median marginals", laws["KF|K-median"]),
                    ("KF K-good marginals", laws["KF|K-good"])]:
        prods.append((name, np.outer(P.sum(1), P.sum(0))))
    for name, (us, vs) in [("2x2 support u{0,8} v{0,8} (exact D0 ties)", ([0, 8], [0, 8])),
                           ("2x2 support u{3,13} v{5,11} (mirror)", ([3, 13], [5, 11])),
                           ("3x3 support u{0,4,12} v{0,3,8}", ([0, 4, 12], [0, 3, 8]))]:
        pa = np.zeros(16)
        pb = np.zeros(16)
        pa[us] = 1 / len(us)
        pb[vs] = 1 / len(vs)
        prods.append((name, np.outer(pa, pb)))
    for Nn in [256, 8192]:
        a0, a1_ = me.sizes(Nn)
        for name, P in prods:
            T = 20000
            full, c0, c1 = H.sample_tables(P.ravel(), Nn, T, rng, a0)
            LI = me.log_EI(c0, c1)
            row = dict(law=name, N=Nn, tables=T, mean_E_I=float(np.exp(np.minimum(LI, 700)).mean()),
                       max_log_EI=float(LI.max()),
                       p={str(al): float((LI >= math.log(1 / al)).mean()) for al in ALPHAS})
            row["violations"] = viol(row["p"], T)
            out["indep_product"].append(row)
            print(json.dumps(row), flush=True)
    pooled = {}
    for al in ALPHAS:
        k = sum(round(r["p_anytime"][str(al)] * r["sequences"]) for r in out["pair_boundary"])
        n = sum(r["sequences"] for r in out["pair_boundary"])
        kf = sum(round(r["p_fixed"][str(al)] * r["tables"]) for r in out["pair_boundary"])
        nf = sum(r["tables"] for r in out["pair_boundary"])
        pooled[str(al)] = dict(anytime=k / n, anytime_n=n, anytime_wilson99_lo=wilson_lo(k, n), fixed=kf / nf, fixed_n=nf)
    out["pair_boundary_pooled"] = pooled
    out["any_violation"] = bool(any(r["violations_fixed"] or r["violations_anytime"] for r in out["pair_boundary"]) or
                                any(r["violations"] for r in out["indep_product"]))
    out["seconds"] = round(time.time() - t0, 1)
    json.dump(out, open(os.path.join(H.OUT, "s5_alpha_checks.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
