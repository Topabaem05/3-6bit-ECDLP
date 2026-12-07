"""s4_configs.py -- checker: law-level comparison for the 39 configs (36 keyed + 3 KF) for BOTH Aer data sets
(own 'ck' Aer counts and the producer's Aer counts, the latter read only to compare):
  * TVD vs the multinomial null of the dmsim law (R = 400), Pearson chi^2 with cells of expected count < 5 pooled
  * homogeneity own-vs-producer Aer counts (2 x k contingency chi^2, pooled small cells)
  * eta (SPEC 5 profile ML, own solver): eta_hat(counts, true key) - eta*(dmsim law); SE from a parametric bootstrap
    (B multinomial draws of M shots from the dmsim law), CI95 = d +- 1.96 SE
  * blind key (argmax profile likelihood) of the counts and of the dmsim law
Run: python -I s4_configs.py B
"""
import glob
import math
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cklib as K  # noqa: E402
from s3_points import MY_AER, PROD_AER, counts, law_dm, seed_of  # noqa: E402


def homogeneity(A, B, min_exp=5.0):
    from scipy.stats import chi2
    A = np.asarray(A, float).ravel()
    B = np.asarray(B, float).ravel()
    tot = A + B
    na, nb, n = A.sum(), B.sum(), tot.sum()
    ea, eb = tot * na / n, tot * nb / n
    big = (ea >= min_exp) & (eb >= min_exp)
    oa, ob = list(A[big]), list(B[big])
    xa, xb = list(ea[big]), list(eb[big])
    if (~big).any() and tot[~big].sum() > 0:
        oa.append(A[~big].sum()); ob.append(B[~big].sum()); xa.append(ea[~big].sum()); xb.append(eb[~big].sum())
    oa, ob, xa, xb = map(np.array, (oa, ob, xa, xb))
    x2 = float(((oa - xa) ** 2 / xa).sum() + ((ob - xb) ** 2 / xb).sum())
    df = len(oa) - 1
    return x2, df, float(chi2.sf(x2, df))


def main():
    B = int(sys.argv[1]) if len(sys.argv) > 1 else 200
    rows = []
    t0 = time.time()
    for s in K.SETS3:
        for lab in K.LABELS + ["kf"]:
            L = law_dm(s, lab)
            Cm, nm = counts(MY_AER, s, lab)
            Cp, npf = counts(PROD_AER, s, lab)
            row = dict(setting=s, label=lab)
            for k, C in (("mine", Cm), ("prod", Cp)):
                M = int(C.sum())
                obs, q99, p = K.tvd_null_p(C, L, R=400, seed=seed_of("tvd", k, s, lab) % 2 ** 32)
                x2, df, pc = K.chi2_pooled(C, L)
                row[k] = dict(M=M, chunks=nm if k == "mine" else npf, tvd=obs, tvd_null_q99=q99, tvd_ratio=obs / q99,
                              tvd_p=p, chi2=x2, df=df, chi2_p=pc)
            x2, df, ph = homogeneity(Cm, Cp)
            row["homog_mine_vs_prod"] = dict(chi2=x2, df=df, p=ph)
            if lab != "kf":
                d = int(lab.split("_k")[1])
                eta_star = K.eta_profile(L, d)[0]
                row["eta_star"] = eta_star
                row["blind_key_dm_ok"] = K.blind_key(L) == d
                rng = np.random.default_rng(seed_of("etaboot", s, lab) % 2 ** 63)
                p = np.clip(L.ravel(), 0, None)
                p = p / p.sum()
                for k, C in (("mine", Cm), ("prod", Cp)):
                    M = int(C.sum())
                    eh = K.eta_profile(C, d)[0]
                    boot = np.array([K.eta_profile(rng.multinomial(M, p).reshape(16, 16), d)[0] for _ in range(B)])
                    se = float(boot.std(ddof=1))
                    dd = eh - eta_star
                    row[k].update(eta_hat=eh, d_eta=dd, eta_se_boot=se, eta_boot_bias=float(boot.mean() - eta_star),
                                  d_eta_ci95=[dd - 1.96 * se, dd + 1.96 * se], z_eta=dd / se,
                                  blind_key_ok=K.blind_key(C) == d)
            rows.append(row)
            print(s, lab, "tvd p mine %.3f prod %.3f homog p %.3f" % (row["mine"]["tvd_p"], row["prod"]["tvd_p"],
                                                                     row["homog_mine_vs_prod"]["p"]),
                  ("d_eta mine %+.5f prod %+.5f se %.5f/%.5f" % (row["mine"]["d_eta"], row["prod"]["d_eta"],
                                                                 row["mine"]["eta_se_boot"], row["prod"]["eta_se_boot"])
                   if lab != "kf" else ""), round(time.time() - t0), flush=True)
    K.dumpj(dict(B=B, rows=rows), os.path.join(HERE, "out", "s4_configs.json"))


if __name__ == "__main__":
    main()
