"""s7_crn_check.py -- checker: test of the producer's finding F3 ("pseudo-Aer draws evaluated on common random
numbers underestimate the shot noise") and of the delta-method shot SD, with own code.
At a point (setting, label, N), with the dmsim law L and M Aer shots:
  pseudo-Aer laws L_r = Mult(M, L) / M, r = 1..R (independent draws)
  CRN : ONE set of uniforms (T tables): dP_r = P_T(L_r) - P_T(L) on the same uniforms; scatter over r
  IND : fresh uniforms for every r (T tables, paired with L on those uniforms); scatter over r
  predicted SD = sqrt(SD_delta^2 + SE_pair^2) (SE_pair = 0 for the pure shot part in CRN when T -> inf)
Run: python -I s7_crn_check.py R T M setting:label:N[,setting:label:N...]
"""
import math
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cklib as K  # noqa: E402
from s3_points import crn_tables, delta_terms, law_dm, seed_of  # noqa: E402


def run_point(s, lab, N, R, T, M):
    key = int(lab.split("_k")[1])
    L = law_dm(s, lab)
    rng = np.random.default_rng(seed_of("pseudo", s, lab, N) % 2 ** 63)
    p = np.clip(L.ravel(), 0, None)
    p /= p.sum()
    pseudo = [rng.multinomial(M, p).reshape(16, 16) / M for _ in range(R)]
    t0 = time.time()
    # CRN: one set of uniforms for L and all pseudo laws
    oks = [[] for _ in range(R + 1)]
    full_dm = []
    for parts in crn_tables([L] + pseudo, N, T, seed_of("s7crn", s, lab, N)):
        for i, (d0, d1) in enumerate(parts):
            oks[i].append(K.decide(d0, d1)[:, 0].astype(int) == key)
            if i == 0:
                full_dm.append(d0 + d1)
    oks = [np.concatenate(o).astype(float) for o in oks]
    V, b2M = delta_terms(np.concatenate(full_dm).astype(float), oks[0], L, N)
    sd_delta = math.sqrt(max(V, 0) / M)
    crn = np.array([oks[i + 1].mean() - oks[0].mean() for i in range(R)])
    crn_pair_se = np.array([(oks[i + 1] - oks[0]).std(ddof=1) / math.sqrt(T) for i in range(R)])
    # IND: fresh uniforms per pseudo law
    ind, ind_se = [], []
    for i in range(R):
        a, b = [], []
        for parts in crn_tables([L, pseudo[i]], N, T, seed_of("s7ind", s, lab, N, i)):
            a.append(K.decide(*parts[0])[:, 0].astype(int) == key)
            b.append(K.decide(*parts[1])[:, 0].astype(int) == key)
        a = np.concatenate(a).astype(float)
        b = np.concatenate(b).astype(float)
        ind.append(b.mean() - a.mean())
        ind_se.append((b - a).std(ddof=1) / math.sqrt(T))
    ind, ind_se = np.array(ind), np.array(ind_se)
    pred_ind = math.sqrt(sd_delta ** 2 + float((ind_se ** 2).mean()))
    from scipy.stats import chi2
    out = dict(setting=s, label=lab, N=N, R=R, T=T, M=M, P_dm=float(oks[0].mean()), sd_delta=sd_delta,
               b2=b2M / M,
               crn=dict(dP=crn.tolist(), mean=float(crn.mean()), sd=float(crn.std(ddof=1)),
                        ratio_to_sd_delta=float(crn.std(ddof=1) / sd_delta),
                        chi2_p_two_sided=float(2 * min(chi2.cdf((R - 1) * crn.var(ddof=1) / sd_delta ** 2, R - 1),
                                                   chi2.sf((R - 1) * crn.var(ddof=1) / sd_delta ** 2, R - 1))),
                        mean_pair_se=float(crn_pair_se.mean())),
               ind=dict(dP=ind.tolist(), mean=float(ind.mean()), sd=float(ind.std(ddof=1)), predicted_sd=pred_ind,
                        ratio=float(ind.std(ddof=1) / pred_ind),
                        chi2_p_two_sided=float(2 * min(chi2.cdf((R - 1) * ind.var(ddof=1) / pred_ind ** 2, R - 1),
                                                       chi2.sf((R - 1) * ind.var(ddof=1) / pred_ind ** 2, R - 1)))),
               seconds=round(time.time() - t0, 1))
    print(out["setting"], lab, N, "sd_delta %.4f crn sd %.4f (ratio %.2f) ind sd %.4f pred %.4f (ratio %.2f)" % (
        sd_delta, out["crn"]["sd"], out["crn"]["ratio_to_sd_delta"], out["ind"]["sd"], pred_ind, out["ind"]["ratio"]),
        out["seconds"], flush=True)
    return out


def main():
    R, T, M = int(sys.argv[1]), int(float(sys.argv[2])), int(float(sys.argv[3]))
    pts = [x.split(":") for x in sys.argv[4].split(",")]
    res = [run_point(s, lab, int(N), R, T, M) for s, lab, N in pts]
    f = os.path.join(HERE, "out", "s7_crn_check.json")
    old = []
    if os.path.exists(f):
        import json
        old = json.load(open(f))["points"]
    K.dumpj(dict(points=old + res), f)


if __name__ == "__main__":
    main()
