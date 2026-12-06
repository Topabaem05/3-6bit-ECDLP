"""s3b_nulls.py -- key-free null runs of the frozen rule S at the N_T values campaign v3 can actually use
(W6a covered N = 5,120 / 16,384 / 32,768; v3 allows 4,096 .. 40,960).  Every certification counts as false.

Nulls: (i) uniform law; (ii) product of the marginals of every delivered file's exact law (K-median, K-layered,
K-median-x2 -- the x2 product is the closest to the boundary of the independence test); (iii) other-key data is
covered by s3_oc.py (every Job B table is a wrong-key null for 9 keys).  Also the order guard on the null tables.
Output: out/s3b_nulls.json
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s3b_nulls.py [workers]
"""
import os
import sys
import time
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402
import w7lib as L  # noqa: E402

S = L.S


def job(args):
    kind, sc, cid, N, T = args
    rs = L.rule_s()
    rng = np.random.default_rng(L.seed_of(f"s3b|{kind}|{sc}|{cid}|{N}"))
    if kind == "uniform":
        Q = np.full(256, 1 / 256)
    else:
        P = L.laws(sc)[cid].reshape(16, 16)
        Q = np.outer(P.sum(1), P.sum(0)).ravel()
    n = 0
    max_LI = -np.inf
    max_pair = -np.inf
    for a in range(0, T, 2000):
        m = min(2000, T - a)
        full, d0, d1 = S.sample_split(Q, N, m, rng, rs.split_num, rs.split_den)
        r = rs.decide_batch(full, d0, d1, return_pairs=False)
        n += int(r["certified"].sum())
        max_LI = max(max_LI, float(r["log_EI"].max()))
        max_pair = max(max_pair, float(r["pair_min_log_e"].max()))
    return dict(kind=kind, scenario=sc, id=cid, N=N, trials=T, certified=n, max_log_EI=max_LI, max_pair_min_log_e=max_pair)


def main():
    nw = int(sys.argv[1]) if len(sys.argv) > 1 else 12
    t0 = time.time()
    targets, kats = L.delivered_ids()
    jobs = []
    for N in (4096, 8192, 40960):
        jobs.append(("uniform", "-", "-", N, 20000))
        for sc in ("K-median", "K-layered", "K-median-x2"):
            for cid in targets + kats:
                jobs.append(("product", sc, cid, N, 4000 if N < 40960 else 2000))
    with Pool(nw) as pool:
        rows = pool.map(job, jobs, chunksize=1)
    tot = sum(r["trials"] for r in rows)
    nf = sum(r["certified"] for r in rows)
    summ = {}
    for r in rows:
        k = f"{r['kind']}|N={r['N']}"
        s = summ.setdefault(k, dict(trials=0, certified=0, max_log_EI=-np.inf, max_pair_min_log_e=-np.inf))
        s["trials"] += r["trials"]
        s["certified"] += r["certified"]
        s["max_log_EI"] = max(s["max_log_EI"], r["max_log_EI"])
        s["max_pair_min_log_e"] = max(s["max_pair_min_log_e"], r["max_pair_min_log_e"])
    for s in summ.values():
        s["wilson95_upper"] = S.wilson(s["certified"], s["trials"])[1]
    rs = L.rule_s()
    out = dict(rows=rows, summary=summ, trials_total=tot, false_cert_total=nf, thresholds=dict(pair=rs.thr1, indep=rs.thr2),
               wilson95_upper_total=S.wilson(nf, tot)[1], sec=time.time() - t0)
    L.dumpj(out, os.path.join(L.OUT, "s3b_nulls.json"))
    for k, v in summ.items():
        print(k, v)
    print("total", tot, "false", nf, "sec", round(out["sec"], 1))


if __name__ == "__main__":
    main()
