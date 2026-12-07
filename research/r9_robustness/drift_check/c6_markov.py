"""c6_markov.py -- exact non-adaptive Markov per-key quantity (Corollary D2 of the producer, re-derived):
for independent rows with laws q_t, E[E^{jd}_N] = sum_l w_l prod_t (1 + theta_l mu_t^{jd}), mu = E_q[Y_jd]; the per-key
bound is alpha1 * sum_{j != d} E[E^{jd}_N]; reported here as the max over keys d.
  AB   Job B at x_f, i.i.d. (deterministic): f = 1, 1.5, 2, 2.5, 3, 4
  lin  Job B linear drift x1 -> x3 over the job, sequential execution, uniformly random PUB order (Monte Carlo over
       2,000 orders; laws on a grid of f with step 0.05, nearest grid law per row); mean over orders of the per-key
       quantity, max over keys
  ogx  own order guard vs pinned analyst.order_guard on 300 tables with forced blocky law changes (flag agreement)
Run: OMP_NUM_THREADS=1 python -I -B c6_markov.py"""
import os
import sys
import time

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402

import chklib as C  # noqa: E402

t0 = time.time()
rs = C.rule()
a1 = rs.alpha1
out = {"AB": {}}
for f in (1.0, 1.5, 2.0, 2.5, 3.0, 4.0):
    per = {}
    for d in C.KEYS:
        lm = C.log_markov_iid(C.law_of(d, C.scaled(f)), d)
        per[d] = a1 * float(np.sum(np.exp(list(lm.values()))))
    dm = max(per, key=per.get)
    out["AB"][f"x{f:g}"] = dict(max_per_key=per[dm], key=dm, per_key=per)
    print("AB", f, per[dm], dm, flush=True)

# ---- linear drift x1 -> x3 over Job B (sequential, random order)
fgrid = np.round(np.arange(1.0, 3.0001, 0.05), 4)
Y = {}
for d in C.KEYS:
    M = np.stack([C.law_of(d, C.scaled(float(f))) for f in fgrid])          # (F, 256)
    Y[d] = {j: M @ rs.Y[rs.pairs.index((j - 1, d - 1))] for j in C.KEYS if j != d}   # (F,)
sizes = [8192] * 13 + [2048] * 4      # targets 0..9, KAT x2, KF, CAL x4
NT = sum(sizes)
rng = np.random.default_rng(C.seed_of("c6|lin"))
acc = {d: 0.0 for d in C.KEYS}
R = 2000
logw = rs.logw
th = rs.theta
for r in range(R):
    order = rng.permutation(17)
    off = np.zeros(17, int)
    o = 0
    for i in order:
        off[i] = o
        o += sizes[i]
    for d in C.KEYS:
        tau = (off[d - 1] + np.arange(8192)) / NT
        fi = np.clip(np.round((2.0 * tau) / 0.05).astype(int), 0, len(fgrid) - 1)   # f = 1 + 2 tau
        cnt = np.bincount(fi, minlength=len(fgrid))
        s = 0.0
        for j, yv in Y[d].items():
            terms = logw + (cnt[None, :] * np.log1p(th[:, None] * yv[None, :])).sum(1)
            m = terms.max()
            s += np.exp(m + np.log(np.exp(terms - m).sum()))
        acc[d] += a1 * s / R
dm = max(acc, key=acc.get)
out["lin_B_x1_to_x3_seq"] = dict(max_per_key=acc[dm], key=dm, per_key=acc, orders=R)
print("lin", acc[dm], dm, flush=True)

# ---- order guard cross-check (own vs pinned analyst) on blocky changes
gcfg = C.campaign()["order_guard"]
agree = flags = 0
for t in range(300):
    d = 1 + t % 10
    G = C.law_of(d, C.KM)
    X = C.law_of(d, C.ro_fail(0.4 + 0.3 * rng.random()))
    k = int(rng.integers(1000, 7000))
    idx = (np.arange(8192) >= k).astype(int)
    cells = C.sample_rows(idx, np.stack([G, X]), rng)
    a = bool(C.AN.order_guard(cells, float(gcfg["z"]), float(gcfg["frac"]))["flag"])
    b = C.order_guard_stats(cells)
    agree += int(a == b)
    flags += int(a)
out["order_guard_crosscheck"] = dict(tables=300, agree=agree, pinned_flags=flags)
print("ogx", agree, flags, flush=True)
out["seconds"] = time.time() - t0
C.dumpj(out, os.path.join(C.OUT, "c6_markov.json"))
