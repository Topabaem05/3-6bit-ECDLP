"""c4b_og_margin.py -- empirical order-guard margin: per-shot draws, (threshold - (A - E)) / sd_emp(A - E) for the
families with the smallest analytic margin in c4_checks.py (KF-L, KF-H, CAL).  Output: out/c4b_og_margin.json"""
import json, os, sys
sys.dont_write_bytecode = True
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, "/Users/topamini/code/양자연구/research/r6_m4_redesign/w11_campaign_v4")
import w11sim as WS
z = np.load(os.path.join(HERE, "out", "c1_laws.npz"))
rng = np.random.default_rng(7)
res = {}
for name, N in [("KFL|KF|K-median", 8192), ("KFL|KF|K-median-x1.5", 8192), ("KFL|KF|K-median-x1.5", 40960),
                ("KFH|KF|K-median", 8192), ("CAL|CALA|K-median", 8192), ("CAL|CALC|K-median-x2", 2048),
                ("CAL|CALB|K-median", 2048)]:
    P = np.asarray(z[name], float).ravel(); P /= P.sum()
    cells = WS.draw_cells(P, N, 1000 if N <= 8192 else 300, rng).astype(np.int64)
    worst = np.inf
    for arr, nc in ((cells, 256), (cells >> 4, 16), (cells & 15, 16)):
        A = (arr[:, 1:] == arr[:, :-1]).sum(1)
        c = WS.counts_rows(arr, nc).astype(float)
        E = (c * (c - 1)).sum(1) / N
        thr = 8.0 * np.sqrt(E + 1.0) + 0.01 * N
        D = A - E
        zz = float((thr.mean() - D.mean()) / D.std())
        worst = min(worst, zz)
    res[f"{name}|N{N}"] = round(worst, 2)
    print(name, N, round(worst, 2), flush=True)
json.dump(res, open(os.path.join(HERE, "out", "c4b_og_margin.json"), "w"), indent=1)
