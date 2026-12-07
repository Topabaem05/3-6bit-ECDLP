"""d2d_mix_map.py -- map the false-certification region of an UNALIGNED mixture: every shot of a target is, independently,
at the bad law X with probability lambda and at K-median otherwise (= a target whose noise flips between two levels
during its table, e.g. a readout-discriminator drift or a TLS that is on for a share lambda of the table).
Bad laws: e01 in {0.3, 0.35, 0.45, 0.5, 0.55, 0.6, 0.7} (P(record 1 | true 0); e10 = 0.015), e10 in {0.5, 0.7},
TLS on the control with T1c = 1 us (coupled readout), all-qubit T1 = 1 us.  lambda in {0.5, 0.6, 0.7, 0.75, 0.8, 0.85,
0.9}.  All 10 keys, T = 500 tables per cell.
Run: OMP_NUM_THREADS=1 python -I -B d2d_mix_map.py      (2 worker processes)
"""
import os
import sys
import time

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402

import driftlib as D  # noqa: E402
from d2_extreme import tls_control  # noqa: E402

T_MC = 500
LAMS = [0.5, 0.6, 0.7, 0.75, 0.8, 0.85, 0.9]
BAD = {f"e01_{e}": dict(D.BASE, e01=e, e10=0.015) for e in (0.3, 0.35, 0.45, 0.5, 0.55, 0.6, 0.7)}
BAD.update({"e10_0.5": dict(D.BASE, e01=0.015, e10=0.5), "e10_0.7": dict(D.BASE, e01=0.015, e10=0.7),
            "tlsc1": tls_control(1e-6), "T1all_1us": dict(D.BASE, T1=1e-6, T2=2e-6)})


def _worker(args):
    bn, lam, d, PG, PX, seed = args
    rs = D.rule()
    rng = np.random.default_rng(seed)
    P = lam * PX + (1 - lam) * PG
    P = P / P.sum()
    full, d0, d1 = D.RSM.sample_split(P, D.N_T, T_MC, rng, rs.split_num, rs.split_den)
    r = rs.decide_batch(full, d0, d1, return_pairs=False)
    wrong = r["certified"] & (r["cert_key"] != d)
    m, j = rs.margins(P, d)
    return dict(bad=bn, lam=lam, d=d, n_wrong=int(wrong.sum()), n_correct=int((r["cert_key"] == d).sum()),
                wrong_keys=np.bincount(r["cert_key"][wrong], minlength=11).tolist(), margin=m, margin_j=j)


def main():
    t0 = time.time()
    keys = [f"d{d}" for d in D.KEYS]
    PG = D.law_set(D.BASE, keys)
    PX = dict(zip(BAD, D.law_grid(list(BAD.values()), keys, procs=2)))
    jobs = [(bn, lam, d, PG[f"d{d}"], PX[bn][f"d{d}"], D.seed_of(f"d2d|{bn}|{lam}|{d}"))
            for bn in BAD for lam in LAMS for d in D.KEYS]
    import multiprocessing as mp
    with mp.get_context("spawn").Pool(2) as pool:
        res = pool.map(_worker, jobs, chunksize=5)
    grid = {}
    for r in res:
        g = grid.setdefault(r["bad"], {}).setdefault(str(r["lam"]), dict(n_wrong=0, tables=0, n_correct=0,
                                                                            wrong_by_true_key=[0] * 10,
                                                                            wrong_keys=[0] * 11,
                                                                            min_margin=np.inf))
        g["n_wrong"] += r["n_wrong"]
        g["tables"] += T_MC
        g["n_correct"] += r["n_correct"]
        g["wrong_by_true_key"][r["d"] - 1] += r["n_wrong"]
        g["wrong_keys"] = [a + b for a, b in zip(g["wrong_keys"], r["wrong_keys"])]
        g["min_margin"] = min(g["min_margin"], r["margin"])
    best = max(((bn, lam, g) for bn, v in grid.items() for lam, g in v.items()), key=lambda t: t[2]["n_wrong"])
    out = dict(T_per_key_cell=T_MC, lams=LAMS, grid=grid, per_key=res,
               worst=dict(bad=best[0], lam=best[1], **best[2]), seconds=time.time() - t0)
    D.dumpj(out, os.path.join(D.OUT, "d2d_mix_map.json"))
    print("bad law      " + " ".join(f"{l:>9}" for l in LAMS))
    for bn, v in grid.items():
        print(f"{bn:12s} " + " ".join(f"{v[str(l)]['n_wrong']:4d}/{v[str(l)]['tables']}" for l in LAMS))
    print("worst", out["worst"]["bad"], out["worst"]["lam"], out["worst"]["n_wrong"], out["worst"]["wrong_by_true_key"])
    print("seconds", round(out["seconds"], 1))


if __name__ == "__main__":
    main()
