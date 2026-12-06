"""vp5_nulls.py -- independent re-run (OWN implementation vp_rule.py, default alpha1 = alpha2 = 1e-7) of the three SPEC
nulls at the recommended N_S = 5,120 (and 16,384) for L-direct / T5 / (4,4):
  uniform; product of marginals of the 10 K-median and 10 K-layered key laws; data of a DIFFERENT key's noisy circuit
  (K-median and K-layered laws of key e; false = certifying any j != e).
Records false certifications and the closest approaches (max log E_I under key-free nulls, max min_i log E_ji of
wrong keys).  This checks the implementation, not the 1e-7 level (which only the proof gives).
Run: /Users/topamini/code/양자연구/.venv/bin/python -I vp5_nulls.py [workers]
"""
import json
import math
import os
import sys
import time
from multiprocessing import Pool

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import vp_rule as V  # noqa: E402

W4 = "/Users/topamini/code/양자연구/research/r6_m4_redesign/w4_eval/out/s2_noise.npz"


def job(args):
    kind, name, e, N, T, seed = args
    rs = V.MyRuleS()
    z = np.load(W4)
    if kind == "uniform":
        Q = np.full(256, 1 / 256)
    elif kind == "product":
        L = z[name]
        Q = np.outer(L.sum(1), L.sum(0)).ravel()
    else:
        Q = z[name].ravel()
    rng = np.random.default_rng(seed)
    nf = 0
    mx_LI = -np.inf
    mx_wrong = -np.inf
    done = 0
    while done < T:
        t = min(2000, T - done)
        full, d0, d1 = V.sample_split(Q, N, t, rng)
        r = rs.decide_batch(full, d0, d1)
        if kind == "other":
            nf += int((r["certified"] & (r["cert_key"] != e)).sum())
            pm = r["pair_min"].copy()
            pm[:, e - 1] = -np.inf
            mx_wrong = max(mx_wrong, float(pm.max()))
        else:
            nf += int(r["certified"].sum())
            mx_LI = max(mx_LI, float(r["log_EI"].max()))
            mx_wrong = max(mx_wrong, float(r["pair_min"].max()))
        done += t
    return dict(kind=kind, name=name, e=e, N=N, T=T, false=nf, max_logEI=mx_LI, max_wrong_min_logE=mx_wrong)


def main():
    nw = int(sys.argv[1]) if len(sys.argv) > 1 else 10
    t0 = time.time()
    jobs = []
    s = 0
    for N in [5120, 16384]:
        jobs += [("uniform", "uniform", 0, N, 10000, (s := s + 1)) for _ in range(4)]
        for st in ["K-median", "K-layered"]:
            for d in range(1, 11):
                nm = f"L-direct|T5|4,4|{d}|{st}"
                jobs.append(("product", nm, 0, N, 2000, (s := s + 1)))
                jobs.append(("other", nm, d, N, 2000, (s := s + 1)))
    with Pool(nw) as pool:
        res = pool.map(job, jobs)
    out = dict(rows=res, summary={})
    for N in [5120, 16384]:
        for kind in ["uniform", "product", "other"]:
            rr = [r for r in res if r["N"] == N and r["kind"] == kind]
            T = sum(r["T"] for r in rr)
            f = sum(r["false"] for r in rr)
            out["summary"][f"{kind}|N={N}"] = dict(T=T, false=f, wilson95=V.wilson(f, T),
                                                   max_logEI=max(r["max_logEI"] for r in rr),
                                                   max_wrong_min_logE=max(r["max_wrong_min_logE"] for r in rr),
                                                   threshold=math.log(1e7))
    out["sec"] = time.time() - t0
    with open(os.path.join(HERE, "out", "vp5_nulls.json"), "w") as fh:
        json.dump(out, fh, indent=1, default=float)
    for k, v in out["summary"].items():
        print(k, v)
    print("sec", out["sec"])


if __name__ == "__main__":
    main()
