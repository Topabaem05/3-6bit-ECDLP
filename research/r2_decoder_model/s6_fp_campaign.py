#!/usr/bin/env python3
"""s6_fp_campaign.py - is the package's tau_cert decision rule safe at the campaign's shot counts?

The union-Chernoff argument behind tau_cert(r) = ln(1e6) + ln(r-1) bounds the wrong-key rate only
when the data come from the assumed model family.  Here the decoder uses the mixture model with an
ASSUMED visibility F_a, while the data are generated with a TRUE visibility F_t:
    F_t = 0          (pure noise, e.g. a decohered device)
    F_t = F_a        (correct calibration: guarantee applies)
    F_t = F_a / 4    (visibility over-estimated by 4x)
N = the package's planned shots per curve (open_plan_600s_campaign_schedule.json):
    r=11: 8,192 (JOB-02/03, per key)   r=59: 40,960 (JOB-06)   r=113: 114,688 (JOB-07+08)
    r=241: 70,656 (JOB-09)             r=499, 983: 35,328 (JOB-10 split over two curves)
F_a = 1 and F_a = (1-2e-3)^N_CZ with the package's claimed CZ count per run (ASSUMPTION).
Reports P(declare any key), P(declare wrong key), P(declare d*) for the plain tau rule and for the
guard rule (tau rule + LL(best) - LL(uniform) >= tau).  200 trials (float32 table for r=983, m=10).
Writes results_s6.json.
"""
from __future__ import annotations

import json
import math
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import r2_model as R  # noqa: E402

OUT = os.path.join(HERE, "results_s6.json")
N_CAMPAIGN = {11: 8192, 59: 40960, 113: 114688, 241: 70656, 499: 35328, 983: 35328}
NCZ_CLAIM = {11: 145, 59: 918, 113: 1301, 241: 1320, 499: 1596, 983: 1811}


def decide(LLrel, tau):
    dh, mg = R.top2_margin(LLrel)
    dec = mg >= tau
    return dh, dec, dec and LLrel[dh - 1] >= tau


def run_table(r, m, Fa, Ft, N, T, rng):
    M = 1 << m
    C = M * M
    dstar = R.PACKAGE_KEYS[r]
    Pmat = R.all_joint_P(r, M, M)
    LT = np.ascontiguousarray(np.log(Fa * C * Pmat + (1.0 - Fa)).T) if Fa < 1 else np.ascontiguousarray(np.log(C * Pmat).T)
    p = Ft * Pmat[dstar - 1] + (1.0 - Ft) / C
    p = p / p.sum()
    c = {"plain_any": 0, "plain_wrong": 0, "plain_dstar": 0, "guard_any": 0, "guard_wrong": 0, "guard_dstar": 0}
    for _ in range(T):
        cnt = rng.multinomial(N, p).astype(float)
        LL = cnt @ LT
        dh, dec, grd = decide(LL, R.tau_cert(r))
        for tag, flag in (("plain", dec), ("guard", grd)):
            if flag:
                c[f"{tag}_any"] += 1
                c[f"{tag}_dstar" if dh == dstar else f"{tag}_wrong"] += 1
    return {k: v / T for k, v in c.items()}


_T32 = {}


def run_table32(r, m, Fa, Ft, N, T, rng):
    """Large tables: float32 log-likelihood table (C, r-1) of log(C * P_{d,Fa}), row gathers per shot.
    Data are drawn with the physics sampler (k ~ U, u|k, v|kd) plus uniform noise with prob 1-Ft."""
    M = 1 << m
    C = M * M
    dstar = R.PACKAGE_KEYS[r]
    key = (r, m, Fa)
    if key not in _T32:
        _T32.clear()
        A = R.kernel_matrix(r, M)
        k = np.arange(r)
        LT = np.empty((C, r - 1), dtype=np.float32)
        for d in range(1, r):
            P = ((A.T @ A[(k * d) % r]) / r).ravel()
            LT[:, d - 1] = R.plog(Fa * C * P + (1.0 - Fa)) if Fa < 1 else R.plog(C * P)
        _T32[key] = (LT, R.KSampler(r, M, M))
    LT, S = _T32[key]
    c = {"plain_any": 0, "plain_wrong": 0, "plain_dstar": 0, "guard_any": 0, "guard_wrong": 0, "guard_dstar": 0}
    for _ in range(T):
        u, v = S.sample(dstar, N, rng, F=Ft) if Ft > 0 else (rng.integers(0, M, N), rng.integers(0, M, N))
        cells = u * M + v
        LL = np.zeros(r - 1)
        for s in range(0, N, 4096):
            LL += LT[cells[s:s + 4096]].astype(np.float64).sum(axis=0)
        dh, dec, grd = decide(LL, R.tau_cert(r))
        for tag, flag in (("plain", dec), ("guard", grd)):
            if flag:
                c[f"{tag}_any"] += 1
                c[f"{tag}_dstar" if dh == dstar else f"{tag}_wrong"] += 1
    return {k_: v_ / T for k_, v_ in c.items()}


def run_fft(r, m, Fa, Ft, N, T, rng):
    M = 1 << m
    C = M * M
    dstar = R.PACKAGE_KEYS[r]
    L = R.FFTLikelihood(r, M, M)
    S = R.KSampler(r, M, M)
    c = {"plain_any": 0, "plain_wrong": 0, "plain_dstar": 0, "guard_any": 0, "guard_wrong": 0, "guard_dstar": 0}
    for _ in range(T):
        u, v = S.sample(dstar, N, rng, F=Ft) if Ft > 0 else (rng.integers(0, M, N), rng.integers(0, M, N))
        LL = np.zeros(r - 1)
        for s in range(0, N, 8192):
            P = L.prob(u[s:s + 8192], v[s:s + 8192])
            LL += np.log(Fa * C * P + (1.0 - Fa)).sum(axis=0) if Fa < 1 else np.log(C * P).sum(axis=0)
        dh, dec, grd = decide(LL, R.tau_cert(r))
        for tag, flag in (("plain", dec), ("guard", grd)):
            if flag:
                c[f"{tag}_any"] += 1
                c[f"{tag}_dstar" if dh == dstar else f"{tag}_wrong"] += 1
    return {k: v / T for k, v in c.items()}


def main():
    t0 = time.time()
    res = {"script": "s6_fp_campaign.py", "rows": []}
    rng = np.random.default_rng(66)
    for r in (11, 59, 113, 241, 499, 983):
        mc = math.ceil(math.log2(r))
        for m in sorted({4, mc}):
            M = 1 << m
            table = (r - 1) * M * M <= 2.6e8
            table32 = (not table) and (r - 1) * M * M <= 1.1e9
            Fclaim = (1 - 2e-3) ** NCZ_CLAIM[r]
            for Fa in (1.0, Fclaim):
                for lab, Ft in (("pure_noise", 0.0), ("calibrated", Fa), ("overestimated_x4", Fa / 4)):
                    if Fa == 1.0 and lab == "calibrated":
                        Ft = 1.0
                    T = 200 if (table or table32) else 100
                    tt = time.time()
                    fn = run_table if table else (run_table32 if table32 else run_fft)
                    out = fn(r, m, Fa, Ft, N_CAMPAIGN[r], T, rng)
                    row = {"r": r, "m": m, "N": N_CAMPAIGN[r], "F_assumed": Fa, "F_true": Ft, "case": lab,
                           "trials": T, **out, "elapsed_s": time.time() - tt}
                    res["rows"].append(row)
                    print(json.dumps(row), flush=True)
    res["elapsed_s"] = time.time() - t0
    with open(OUT, "w") as f:
        json.dump(res, f, indent=1)


if __name__ == "__main__":
    main()
