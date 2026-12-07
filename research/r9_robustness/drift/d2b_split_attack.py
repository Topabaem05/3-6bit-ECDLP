"""d2b_split_attack.py -- adversarial row patterns aligned with the registered D0/D1 split (t mod 8 < 2 -> D0).

Rule S v3 sees a target table only through (D0 counts, D1 counts): the pair tests use D0 + D1 (order-free), the
independence e-value E_I fits Qhat on D0 and evaluates it on D1.  A drift pattern aligned with the split therefore
acts exactly like: D0 rows i.i.d. from a law A, D1 rows i.i.d. from a law B (any interleaving inside D1 gives the
same count distribution if the bad rows are placed at uniformly chosen D1 positions; a deterministic placement gives
a hypergeometric instead of a binomial split -- not material here).
We search, per key d and per bad law X from the region outside class (ii) (d2):
  A in {G (K-median), X},   B = g G + (1 - g) X  with g in {0, 0.1, ..., 1}
and estimate P(rule S certifies a wrong key) on T = 600 tables per cell (all 10 keys).  Overall bad share
lambda = 0.25 [A = X] + 0.75 (1 - g).  This is a WORST-CASE, role-aware, row-aware adversary (it must know which
PUB is a target and where the D0 rows are); it is not a physical drift model.
Run: OMP_NUM_THREADS=1 python -I -B d2b_split_attack.py     (2 worker processes)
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

T_MC = 600
GS = [0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9]
BAD = {"e01_0.4": dict(D.BASE, e01=0.4, e10=0.015), "e01_0.5": dict(D.BASE, e01=0.5, e10=0.015),
       "e10_0.5": dict(D.BASE, e01=0.015, e10=0.5), "e10_0.7": dict(D.BASE, e01=0.015, e10=0.7),
       "tlsc1": tls_control(1e-6)}


def _worker(args):
    bad, a_bad, g, d, PG, PX, seed = args
    rs = D.rule()
    rng = np.random.default_rng(seed)
    A = PX if a_bad else PG
    B = g * PG + (1 - g) * PX
    d0 = rng.multinomial(2048, A / A.sum(), size=T_MC)
    d1 = rng.multinomial(6144, B / B.sum(), size=T_MC)
    r = rs.decide_batch(d0 + d1, d0, d1, return_pairs=False)
    wrong = r["certified"] & (r["cert_key"] != d)
    pm = r["pair_min_log_e"].copy()
    pm[:, d - 1] = -np.inf
    return dict(bad=bad, a_bad=a_bad, g=g, d=d, lam=0.25 * a_bad + 0.75 * (1 - g),
                n_wrong=int(wrong.sum()), wrong_keys=np.bincount(r["cert_key"][wrong], minlength=11).tolist(),
                n_correct=int((r["cert_key"] == d).sum()), p_wrong_pairs=float((pm >= rs.thr1).any(1).mean()),
                p_indep=float(r["indep_reject"].mean()), med_logEI=float(np.median(r["log_EI"])))


def main():
    t0 = time.time()
    good = D.law_set(D.BASE, [f"d{d}" for d in D.KEYS])
    badl = dict(zip(BAD, D.law_grid(list(BAD.values()), [f"d{d}" for d in D.KEYS], procs=2)))
    jobs = []
    for bn in BAD:
        for a_bad in (0, 1):
            for g in GS:
                for d in D.KEYS:
                    jobs.append((bn, a_bad, g, d, good[f"d{d}"], badl[bn][f"d{d}"],
                                 D.seed_of(f"d2b|{bn}|{a_bad}|{g}|{d}")))
    import multiprocessing as mp
    with mp.get_context("spawn").Pool(2) as pool:
        res = pool.map(_worker, jobs, chunksize=5)
    cells = {}
    for r in res:
        k = f"{r['bad']}|A={'X' if r['a_bad'] else 'G'}|g={r['g']}"
        c = cells.setdefault(k, dict(bad=r["bad"], A="X" if r["a_bad"] else "G", g=r["g"], lam=r["lam"],
                                     n_wrong=0, n_correct=0, tables=0, max_p_wrong_pairs=0.0, min_p_indep=1.0,
                                     wrong_by_true_key=[0] * 10))
        c["n_wrong"] += r["n_wrong"]
        c["n_correct"] += r["n_correct"]
        c["tables"] += T_MC
        c["max_p_wrong_pairs"] = max(c["max_p_wrong_pairs"], r["p_wrong_pairs"])
        c["min_p_indep"] = min(c["min_p_indep"], r["p_indep"])
        c["wrong_by_true_key"][r["d"] - 1] += r["n_wrong"]
    tot_wrong = sum(c["n_wrong"] for c in cells.values())
    worst = max(cells.values(), key=lambda c: c["n_wrong"])
    out = dict(T_per_key_cell=T_MC, cells=cells, total_wrong=tot_wrong, total_tables=len(res) * T_MC,
               worst_cell=worst, per_table_rate_worst_cell=worst["n_wrong"] / worst["tables"],
               wilson95_worst=D.wilson(worst["n_wrong"], worst["tables"]), seconds=time.time() - t0)
    D.dumpj(out, os.path.join(D.OUT, "d2b_split_attack.json"))
    for k, c in sorted(cells.items()):
        if c["n_wrong"] or c["max_p_wrong_pairs"] > 0.01:
            print(f"{k:28s} lam {c['lam']:.3f} wrong {c['n_wrong']}/{c['tables']} correct {c['n_correct']} "
                  f"pairs {c['max_p_wrong_pairs']:.3f} indep_min {c['min_p_indep']:.3f}")
    print("total wrong", tot_wrong, "/", out["total_tables"], "worst", worst["bad"], worst["A"], worst["g"],
          out["per_table_rate_worst_cell"], "seconds", round(out["seconds"], 1))


if __name__ == "__main__":
    main()
