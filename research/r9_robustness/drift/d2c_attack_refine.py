"""d2c_attack_refine.py -- refine the false-certification region found by d2b (readout drift with e01 ~ 0.4).

Bad law X(e01) = K-median with P(record 1 | true 0) = e01 (e10 = 0.015), good law G = K-median.
Row patterns (counts-level, as d2b):
  uniform   D0 and D1 rows both from g G + (1 - g) X   (no alignment: e.g. a readout-failure window that covers a
            share 1 - g of the table's shots, rows hit uniformly)
  d0bad     D0 rows from X, D1 rows from g' G + (1 - g') X with the same overall bad share
  d0good    D0 rows from G, D1 rows from g' G + (1 - g') X with the same overall bad share (only if feasible)
Overall bad share lambda = 1 - g in every pattern.  Every key, T = 1,000 tables per cell; for the worst cells a
second, independent run of T = 4,000 tables (key 10 and the worst other key) gives the confirmation rate.
Run: OMP_NUM_THREADS=1 python -I -B d2c_attack_refine.py      (2 worker processes)
"""
import os
import sys
import time

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402

import driftlib as D  # noqa: E402

E01 = [0.35, 0.38, 0.4, 0.42, 0.45]
LAMS = [0.8, 0.85, 0.88, 0.9, 0.92, 0.94, 0.96]
PATTERNS = ("uniform", "d0bad", "d0good")


def mix(PG, PX, g):
    P = g * PG + (1 - g) * PX
    return P / P.sum()


def split_laws(pattern, lam, PG, PX):
    if pattern == "uniform":
        return mix(PG, PX, 1 - lam), mix(PG, PX, 1 - lam)
    if pattern == "d0bad":
        gb = 1 - (lam - 0.25) / 0.75
        return PX / PX.sum(), mix(PG, PX, gb)
    gb = 1 - lam / 0.75
    if gb < 0:
        return None
    return PG / PG.sum(), mix(PG, PX, gb)


def _worker(args):
    e01, pattern, lam, d, PG, PX, T, seed = args
    sl = split_laws(pattern, lam, PG, PX)
    if sl is None:
        return None
    A, B = sl
    rs = D.rule()
    rng = np.random.default_rng(seed)
    d0 = rng.multinomial(2048, A, size=T)
    d1 = rng.multinomial(6144, B, size=T)
    r = rs.decide_batch(d0 + d1, d0, d1, return_pairs=False)
    wrong = r["certified"] & (r["cert_key"] != d)
    return dict(e01=e01, pattern=pattern, lam=lam, d=d, T=T, n_wrong=int(wrong.sum()),
                wrong_keys=np.bincount(r["cert_key"][wrong], minlength=11).tolist(),
                n_correct=int((r["cert_key"] == d).sum()), p_indep=float(r["indep_reject"].mean()))


def main():
    t0 = time.time()
    keys = [f"d{d}" for d in D.KEYS]
    PG = D.law_set(D.BASE, keys)
    PXs = dict(zip(E01, D.law_grid([dict(D.BASE, e01=e, e10=0.015) for e in E01], keys, procs=2)))
    jobs = [(e, p, lam, d, PG[f"d{d}"], PXs[e][f"d{d}"], 1000, D.seed_of(f"d2c|{e}|{p}|{lam}|{d}"))
            for e in E01 for p in PATTERNS for lam in LAMS for d in D.KEYS]
    import multiprocessing as mp
    with mp.get_context("spawn").Pool(2) as pool:
        res = [r for r in pool.map(_worker, jobs, chunksize=5) if r is not None]
        # confirmation: the 4 worst (e01, pattern, lam, d) cells, fresh seeds, T = 4,000
        top = sorted(res, key=lambda r: -r["n_wrong"])[:4]
        conf_jobs = [(r["e01"], r["pattern"], r["lam"], r["d"], PG[f"d{r['d']}"], PXs[r["e01"]][f"d{r['d']}"],
                      4000, D.seed_of(f"d2c-confirm|{r['e01']}|{r['pattern']}|{r['lam']}|{r['d']}")) for r in top
                     if r["n_wrong"] > 0]
        conf = pool.map(_worker, conf_jobs, chunksize=1) if conf_jobs else []
    for r in conf:
        r["rate"] = r["n_wrong"] / r["T"]
        r["wilson95"] = D.wilson(r["n_wrong"], r["T"])
    agg = {}
    for r in res:
        k = f"e01={r['e01']}|{r['pattern']}|lam={r['lam']}"
        a = agg.setdefault(k, dict(e01=r["e01"], pattern=r["pattern"], lam=r["lam"], n_wrong=0, tables=0,
                                   wrong_by_true_key=[0] * 10, wrong_key_hist=[0] * 11, n_correct=0))
        a["n_wrong"] += r["n_wrong"]
        a["tables"] += r["T"]
        a["n_correct"] += r["n_correct"]
        a["wrong_by_true_key"][r["d"] - 1] += r["n_wrong"]
        a["wrong_key_hist"] = [x + y for x, y in zip(a["wrong_key_hist"], r["wrong_keys"])]
    out = dict(cells=agg, per_key=res, confirmation=conf, total_wrong=sum(a["n_wrong"] for a in agg.values()),
               total_tables=sum(a["tables"] for a in agg.values()), seconds=time.time() - t0)
    D.dumpj(out, os.path.join(D.OUT, "d2c_attack_refine.json"))
    for k, a in sorted(agg.items()):
        if a["n_wrong"]:
            print(f"{k:34s} wrong {a['n_wrong']}/{a['tables']} by true key {a['wrong_by_true_key']} "
                  f"wrong keys {[i for i, x in enumerate(a['wrong_key_hist']) if x]} correct {a['n_correct']}")
    for r in conf:
        print("CONFIRM", r["e01"], r["pattern"], r["lam"], "d", r["d"], r["n_wrong"], "/", r["T"], r["wilson95"],
              "wrong keys", [i for i, x in enumerate(r["wrong_keys"]) if x])
    print("total", out["total_wrong"], "/", out["total_tables"], "seconds", round(out["seconds"], 1))


if __name__ == "__main__":
    main()
