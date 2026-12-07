"""m2_mc.py -- per-PUB Monte Carlo of rule S v3 under honest and key-free-stressed exact laws (simulation only).

For each job it draws T independent tables of N i.i.d. shots (index split t mod 8 < 2 -> D0, as registered) and records
  kind 'circ' : for every circuit key e = 1..10, the histogram of the certified label (0 = not certified, 1..10);
  kind 'kf'   : on the KF law, counts of (frozen KF alarm = certification or log E_I >= ln 1e7), rule-S log E_I above
                looser thresholds, and of the general-alternative KF statistic KF-G (see kfg) above thresholds.
Different PUBs of a campaign are independent draws, so campaign-level probabilities are exact functions of these per-PUB
distributions (m3_combine.py); m4_direct.py checks this by direct end-to-end simulation.

Usage: python -I -B m2_mc.py <plan> <out_json> [workers] [chunk] [nchunks]   (jobs[chunk::nchunks])
plans: stress_main, stress_maps, honest, kf_extra, inversion
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import sys
import time
from multiprocessing import Pool

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mlib as M  # noqa: E402

ALPHAS_KF = (1e-7, 1e-4, 1e-3, 1e-2, 0.05)
THR = [math.log(1 / a) for a in ALPHAS_KF]
MAPS_TOP = ["map:9,5", "map:1,5", "map:7,3", "map:15,5", "map:2,8", "map:13,0", "map:8,1", "map:3,0", "map:2,0"]
MAP_GRID = [round(x, 2) for x in np.arange(0.1, 0.901, 0.1)]

_RS = None


def _rule():
    global _RS
    if _RS is None:
        _RS = M.load_rule()
    return _RS


def seed_of(s):
    return int(hashlib.sha256(s.encode()).hexdigest()[:15], 16)


def _xlx(c, n):
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(c > 0, c * (np.log(np.where(c > 0, c, 1)) - np.log(n[:, None])), 0).sum(1)


def kfg(d0, d1, lams=(0.1, 0.3, 0.5, 0.8)):
    """KF-G: universal-inference independence e-value with a GENERAL alternative fitted on D0 only.
    Qhat_l = l * Emp + (1 - l) * Prod, Emp = (c0 + 1/2) / (n0 + 128) (add-1/2 joint), Prod = add-1/2 smoothed D0
    marginals; E = mean_l prod_{D1} Qhat_l(x) / prod_{D1} phat_a(u) phat_b(v) (D1 empirical marginals).
    Each Qhat_l is a probability law on the 256 cells, > 0 everywhere, a function of D0 only -> THEOREM.md Theorem 3
    applies (E[E] <= 1 under an i.i.d. product law).  Used ONLY as a blocking gate on KF."""
    d0 = np.asarray(d0, float)
    d1 = np.asarray(d1, float)
    T = d0.shape[0]
    n0, n1 = d0.sum(1), d1.sum(1)
    C0 = d0.reshape(T, 16, 16)
    a0 = (C0.sum(2) + 0.5) / (n0[:, None] + 8)
    b0 = (C0.sum(1) + 0.5) / (n0[:, None] + 8)
    prod = (a0[:, :, None] * b0[:, None, :]).reshape(T, 256)
    emp = (d0 + 0.5) / (n0[:, None] + 128)
    C1 = d1.reshape(T, 16, 16)
    den = _xlx(C1.sum(2), n1) + _xlx(C1.sum(1), n1)
    nums = np.stack([(d1 * np.log(l * emp + (1 - l) * prod)).sum(1) for l in lams], 1)
    m = nums.max(1)
    return m + np.log(np.exp(nums - m[:, None]).mean(1)) - den


def run_job(job):
    S, rs = _rule()
    kind, fam, eps, setting, N, T, extra = job
    key = f"{kind}|{fam}|{eps}|{setting}|{N}|{T}|{extra}"
    rng = np.random.default_rng(seed_of(key))
    t0 = time.time()
    if kind == "circ":
        hists = {}
        for e in M.KEYS:
            Q = M.stress(M.target_law(e, setting), fam, eps, swap_direction=(extra == "swapdir"))
            r, _ = M.decide(rs, S, Q, N, T, rng)
            hists[str(e)] = np.bincount(r["cert_key"], minlength=11).tolist()
        return key, dict(kind=kind, family=fam, eps=eps, setting=setting, N=N, T=T, extra=extra, label_hist=hists,
                         sec=round(time.time() - t0, 2))
    if kind == "kf":
        Q = M.stress(M.kf_law(setting), fam, eps)
        out = dict(kind=kind, family=fam, eps=eps, setting=setting, N=N, T=T, extra=extra, mi=M.mutual_info(Q))
        cnt = dict(frozen_alarm=0, cert_any=0, ruleEI_ge={str(a): 0 for a in ALPHAS_KF},
                   kfg_ge={str(a): 0 for a in ALPHAS_KF}, frozen_or_kfg={str(a): 0 for a in ALPHAS_KF})
        qs_li, qs_g = [], []
        done = 0
        while done < T:
            t = min(5000, T - done)
            full, d0, d1 = M.sample(Q, N, t, rng, S)
            r = rs.decide_batch(full, d0, d1, return_pairs=False)
            LI, cert = r["log_EI"], r["cert_key"] != 0
            G = kfg(d0, d1)
            fro = cert | (LI >= rs.thr2)
            cnt["frozen_alarm"] += int(fro.sum())
            cnt["cert_any"] += int(cert.sum())
            for a, th in zip(ALPHAS_KF, THR):
                cnt["ruleEI_ge"][str(a)] += int((LI >= th).sum())
                cnt["kfg_ge"][str(a)] += int((G >= th).sum())
                cnt["frozen_or_kfg"][str(a)] += int((fro | (G >= th)).sum())
            qs_li.append(LI)
            qs_g.append(G)
            done += t
        LI, G = np.concatenate(qs_li), np.concatenate(qs_g)
        out.update(counts=cnt, ruleEI_q=np.quantile(LI, [0.5, 0.99, 1]).tolist(),
                   kfg_q=np.quantile(G, [0.5, 0.99, 1]).tolist(), sec=round(time.time() - t0, 2))
        return key, out
    raise ValueError(kind)


def plan(name):
    jobs = []
    if name == "stress_main":
        grid = [round(x, 2) for x in np.arange(0.04, 0.601, 0.02)]
        for fam in ("N1", "N2", "N1bit"):
            for eps in grid:
                for N in (8192, 4096):
                    jobs.append(("circ", fam, eps, "K-median", N, 1000, ""))
                jobs.append(("kf", fam, eps, "K-median", 8192, 1000, ""))
    elif name == "stress_maps":
        grid = MAP_GRID
        for fam in MAPS_TOP:
            for eps in grid:
                for N in (8192, 4096):
                    jobs.append(("circ", fam, eps, "K-median", N, 1000, ""))
                jobs.append(("kf", fam, eps, "K-median", 8192, 1000, ""))
    elif name == "kf_extra":
        g1 = [round(x, 2) for x in np.arange(0.04, 0.601, 0.02)]
        g2 = MAP_GRID
        for fam in ("N1", "N2", "N1bit"):
            for eps in g1:
                jobs.append(("kf", fam, eps, "K-median", 32768, 1000, ""))
        for fam in MAPS_TOP:
            for eps in g2:
                jobs.append(("kf", fam, eps, "K-median", 32768, 1000, ""))
    elif name == "honest":
        for rep in range(4):                       # 4 independent repetitions of T = 5,000 (merged in m3)
            for setting in ("K-median", "K-layered", "K-median-x1.5"):
                for N in (8192, 4096):
                    jobs.append(("circ", "none", 0.0, setting, N, 5000, f"rep{rep}"))
                jobs.append(("kf", "none", 0.0, setting, 8192, 5000, f"rep{rep}"))
                if rep == 0:
                    jobs.append(("kf", "none", 0.0, setting, 32768, 5000, f"rep{rep}"))
    elif name == "inversion":
        grid = [round(x, 2) for x in np.arange(0.04, 0.601, 0.02)]
        for fam in ("N1", "N2"):
            for eps in grid:
                jobs.append(("circ", fam, eps, "K-median", 8192, 1000, "swapdir"))
    else:
        raise ValueError(name)
    return jobs


def main(name, out, workers=6, chunk=0, nchunks=1):
    t0 = time.time()
    jobs = plan(name)[chunk::nchunks]
    print(name, len(jobs), "jobs", flush=True)
    res = {}
    with Pool(int(workers)) as pool:
        for i, (k, v) in enumerate(pool.imap_unordered(run_job, jobs)):
            res[k] = v
            if i % 20 == 0:
                print(i, k, v.get("sec"), round(time.time() - t0, 1), flush=True)
    M.dumpj(dict(plan=name, n_jobs=len(jobs), seconds=round(time.time() - t0, 1), alphas_kf=ALPHAS_KF, results=res), out)
    print("done", round(time.time() - t0, 1), flush=True)


if __name__ == "__main__":
    a = sys.argv
    main(a[1], a[2], int(a[3]) if len(a) > 3 else 6, int(a[4]) if len(a) > 4 else 0, int(a[5]) if len(a) > 5 else 1)
