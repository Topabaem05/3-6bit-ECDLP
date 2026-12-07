"""d2_extreme.py -- what happens to rule S v3 when the target law leaves the class-(ii) set (i.i.d. tables).

For every noise point with a negative class-(ii) margin found by d1 (families, random search) plus a coupled
'TLS on the control qubit' model, and for every key d:
  * exact class-(ii) margins min_j E[f_d - f_j] and the per-shot mean mu of the normalised pair increment Y_jd;
  * exact Markov quantity log E[E^{jd}_N] (N = 8,192, i.i.d.) and the critical fraction
      lambda*_d = min_j m_good(d, j) / (m_good(d, j) - m_bad(d, j))   over pairs with m_bad < 0,
    i.e. the smallest share of shots at the bad law (the rest at K-median) that makes the AVERAGE law leave the
    class-(ii) set for that key (below lambda*, Remark A6.1's AM-GM argument keeps the pair tests' Markov bound
    for non-adaptive independent drift; above it the bound is not guaranteed);
  * Monte Carlo of the frozen rule S v3 on T = 1,000 i.i.d. tables per key: P(certify d), P(certify a wrong key),
    P(some wrong key passes all its pair tests), P(E_I >= 1/alpha2).
TLS-on-control model (ASSUMPTION): control qubit T1 -> T1c, T2 -> min(T2, 2 T1c), and the readout of a |1> decays
during the first half of the 0.6 us measurement: e10 = e_ro + (1 - e_ro) (exp(-0.3us/T1_base) - exp(-0.3us/T1c)).
Run: OMP_NUM_THREADS=1 python -I -B d2_extreme.py      (2 worker processes)
"""
import math
import os
import sys
import time

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402

import driftlib as D  # noqa: E402

US = 1e-6
TARGETS = [f"d{d}" for d in D.KEYS]
T_MC = 1000


def tls_control(T1c, base=None, tau_r=0.3e-6):
    b = dict(D.BASE if base is None else base)
    e10 = b["e_ro"] + (1 - b["e_ro"]) * (math.exp(-tau_r / b["T1"]) - math.exp(-tau_r / T1c))
    return dict(b, T1q={1: T1c}, T2q={1: min(b["T2"], 2 * T1c)}, e01=b["e_ro"], e10=min(0.99, e10))


def bad_points():
    B = D.BASE
    pts = []
    for t in (8, 5, 3, 2, 1):
        pts.append((f"T1_all={t}us", dict(B, T1=t * US, T2=min(B["T2"], 2 * t * US))))
    for t in (5, 3, 2, 1.5, 1):
        pts.append((f"TLS_control_coupled_T1c={t}us", tls_control(t * US)))
    for q in (0, 1, 4):
        for t in (2, 1):
            pts.append((f"TLS_q{q}_T1={t}us_only", dict(B, T1q={q: t * US}, T2q={q: min(B["T2"], 2 * t * US)})))
    for e in (0.35, 0.4, 0.5, 0.7):
        pts.append((f"e10={e}", dict(B, e01=0.015, e10=e)))
    for e in (0.3, 0.4, 0.5):
        pts.append((f"e01={e}", dict(B, e01=e, e10=0.015)))
    pts.append(("e_ro_sym=0.45", dict(B, e_ro=0.45)))
    for f in (10, 12, 15, 20):
        pts.append((f"x{f}", D.scaled(f)))
    pts.append(("T2_all=5us", dict(B, T2=5 * US)))
    # the worst random-search points (if d1 random ran)
    for ch in ("plausible_0", "tls_0"):
        p = os.path.join(D.OUT, f"d1_random_{ch}.json")
        if os.path.exists(p):
            for r in D.loadj(p)["worst10"][:3]:
                if r["min_margin"] < 0:
                    prm = {k: ({int(q): x for q, x in v.items()} if isinstance(v, dict) else v)
                           for k, v in r["prm"].items()}
                    pts.append((r["label"], prm))
    return pts


def _mc_worker(args):
    name, Pd, d, seed = args
    rs = D.rule()
    rng = np.random.default_rng(seed)
    full, d0, d1 = D.RSM.sample_split(Pd, D.N_T, T_MC, rng, rs.split_num, rs.split_den)
    r = rs.decide_batch(full, d0, d1, return_pairs=False)
    wrong = r["certified"] & (r["cert_key"] != d)
    pm = r["pair_min_log_e"].copy()
    pm[:, d - 1] = -np.inf
    wrong_pass = (pm >= rs.thr1).any(1)
    keys = r["cert_key"][wrong]
    return dict(name=name, d=d, p_cert_correct=float((r["cert_key"] == d).mean()), n_cert_wrong=int(wrong.sum()),
                p_cert_wrong=float(wrong.mean()), wrong_keys=np.bincount(keys, minlength=11).tolist(),
                p_wrong_key_passes_pairs=float(wrong_pass.mean()), p_indep_reject=float(r["indep_reject"].mean()),
                max_wrong_min_pair_logE=float(pm.max()), median_log_EI=float(np.median(r["log_EI"])))


def main():
    t0 = time.time()
    rs = D.rule()
    good = D.law_set(D.BASE, TARGETS)
    Efg = {d: rs.f @ good[f"d{d}"] for d in D.KEYS}
    pts = bad_points()
    laws = D.law_grid([p for _, p in pts], TARGETS, procs=2)
    rows = []
    jobs = []
    for (name, prm), L in zip(pts, laws):
        m = D.margins_all(L)
        per = {}
        for d in D.KEYS:
            P = L[f"d{d}"]
            Ef = rs.f @ P
            mu = D.mu_matrix(P)[:, d - 1]                     # mu of pair (j, d), j = 0..9
            lam = math.inf
            jstar = None
            for j in range(10):
                if j == d - 1:
                    continue
                mb = float(Ef[d - 1] - Ef[j])
                mg = float(Efg[d][d - 1] - Efg[d][j])
                if mb < 0 and mg > 0:
                    lj = mg / (mg - mb)
                    if lj < lam:
                        lam, jstar = lj, j + 1
            logE = {j + 1: D.log_mean_e([mu[j]], [D.N_T]) for j in range(10) if j != d - 1}
            per[d] = dict(margin=m[d][0], argmin_j=m[d][1], lambda_star=lam, lambda_star_j=jstar,
                          max_log_mean_E=max(logE.values()), argmax_log_mean_E=max(logE, key=logE.get),
                          markov_bound_iid=min(1.0, 1e-7 * sum(math.exp(min(v, 700)) for v in logE.values())))
            jobs.append((name, P, d, D.seed_of(f"d2|{name}|{d}")))
        rows.append(dict(name=name, prm={k: ({str(q): x for q, x in v.items()} if isinstance(v, dict) else v)
                                         for k, v in prm.items()},
                         min_margin=min(per[d]["margin"] for d in D.KEYS),
                         keys_outside_class_ii=[d for d in D.KEYS if per[d]["margin"] < 0], per_key=per))
    import multiprocessing as mp
    with mp.get_context("spawn").Pool(2) as pool:
        mc = pool.map(_mc_worker, jobs, chunksize=4)
    by = {}
    for r in mc:
        by.setdefault(r["name"], {})[r["d"]] = r
    for row in rows:
        row["mc"] = by[row["name"]]
        row["n_cert_wrong_total"] = sum(v["n_cert_wrong"] for v in by[row["name"]].values())
        row["tables"] = T_MC * 10
        row["min_lambda_star"] = min(row["per_key"][d]["lambda_star"] for d in D.KEYS)
    out = dict(T_mc_per_key=T_MC, N=D.N_T, points=rows, seconds=time.time() - t0,
               note="i.i.d. tables at each bad law; rule S v3 frozen; laws of this track's key-compiled circuits")
    D.dumpj(out, os.path.join(D.OUT, "d2_extreme.json"))
    for row in rows:
        print(f"{row['name']:34s} min_margin {row['min_margin']:+.2e} outside {row['keys_outside_class_ii']} "
              f"lambda* {row['min_lambda_star']:.3f} wrong_cert {row['n_cert_wrong_total']}/{row['tables']} "
              f"max logE[E] {max(row['per_key'][d]['max_log_mean_E'] for d in D.KEYS):.2f}")
    print("seconds", round(out["seconds"], 1))


if __name__ == "__main__":
    main()
