#!/usr/bin/env python3
"""s4_noise_shots.py - Goal 4: shots needed under global depolarising noise.

Noise model (ASSUMPTION): every shot's outcome distribution is P_F = F * P_ideal + (1-F) * uniform;
the decoder knows F exactly (fixed calibrated visibility, the package's [C5-G3] convention) and uses
the tau_cert rule  "declare argmax d only if LL(best) - LL(second) >= tau_cert(r)".

For every (r, m) configuration of s3 and F in {1, .5, .1, .03, .01, .003} plus the F values implied by
F = (1 - e2)^N_CZ (e2 in {2e-3, 3e-3}, N_CZ in {145, 918, 1301, 1320, 1596, 1811, 2412}):
  * exact KL_min(F) and the variance of the per-shot log-likelihood ratio for every competitor d
  * Gaussian (CLT) estimate of N90 = shots for >= 90 % 'declared and correct' with key d*:
      N90_single : lower bound, closest single competitor only
      N90_union  : conservative, union bound over all competitors
  * Monte-Carlo validation (200 trials, exact multinomial sampling of N shots) for the small tables
  * N_CZ = 1e4 is handled by the exact small-F expansion KL(F) = F^2 * c2 + O(F^3)
    (c2 is fitted from the computed F = 0.003 point; ratio to F = 0.01 reported as a check).
Usage: python -I s4_noise_shots.py [r m] ...   (default: all)
Writes s4_parts/r{r}_m{m}.json and results_s4.json.
"""
from __future__ import annotations

import json
import math
import os
import sys
import time

import numpy as np
from scipy.stats import norm

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import r2_model as R  # noqa: E402

PARTS = os.path.join(HERE, "s4_parts")
BASE_F = [1.0, 0.5, 0.1, 0.03, 0.01, 0.003]
E2 = [2e-3, 3e-3]
NCZ = {"M4_roadmap": 145, "M5": 918, "M6": 1301, "M7": 1320, "M8": 1596, "M9": 1811, "M4_qasm": 2412, "1e4": 10000}
MILESTONE_R = {"M4_roadmap": 11, "M4_qasm": 11, "M5": 59, "M6": 113, "M7": 241, "M8": 499, "M9": 983}
Z90 = norm.ppf(0.9)
SIM_CELLS_LIMIT = 65536
T_SIM = 200


def all_configs():
    out = []
    for r in (11, 59, 113, 241, 499, 983):
        mc = math.ceil(math.log2(r))
        for m in sorted({4, mc, mc + 2}):
            out.append((r, m))
    return out


def f_of(ncz, e2):
    return (1.0 - e2) ** ncz


KL_ZERO = 1e-12


def n90_gauss(mu, var, tau):
    if float(mu.min()) <= KL_ZERO:
        return float("inf"), float("inf")
    sig = np.sqrt(np.maximum(var, 1e-300))
    # single competitor: N mu - tau = z sqrt(N) sigma
    sq = (Z90 * sig + np.sqrt(Z90 ** 2 * sig ** 2 + 4 * mu * tau)) / (2 * mu)
    n_single = float(np.max(sq ** 2))

    def p_union(N):
        return 1.0 - float(np.sum(norm.sf((N * mu - tau) / (np.sqrt(N) * sig))))
    lo, hi = max(1.0, n_single * 0.5), max(2.0, n_single)
    while p_union(hi) < 0.9:
        hi *= 2.0
        if hi > 1e30:
            return n_single, float("inf")
    for _ in range(80):
        mid = math.sqrt(lo * hi)
        if p_union(mid) >= 0.9:
            hi = mid
        else:
            lo = mid
    return n_single, hi


def simulate_n90(r, M, dstar, F, tau, n_lo, n_hi, rng):
    C = M * M
    Pmat = R.all_joint_P(r, M, M)
    PF = F * Pmat + (1.0 - F) / C if F < 1.0 else Pmat
    LPF = np.log(PF)
    D = np.ascontiguousarray((LPF - LPF[dstar - 1][None, :]).T)  # (C, r-1): log P_d - log P_d*
    p = PF[dstar - 1] / PF[dstar - 1].sum()
    grid, x = [], max(1.0, n_lo)
    while x <= n_hi * 1.0001:
        grid.append(int(round(x)))
        x *= 2 ** 0.25
    grid = sorted(set(grid))
    ok_tau = np.zeros(len(grid))
    ok_ml = np.zeros(len(grid))
    others = np.ones(r - 1, dtype=bool)
    others[dstar - 1] = False
    for _ in range(T_SIM):
        llr = np.zeros(r - 1)
        prev = 0
        for gi, N in enumerate(grid):
            cnt = rng.multinomial(N - prev, p).astype(float)
            prev = N
            llr += cnt @ D
            mx = float(llr[others].max())
            ok_ml[gi] += mx < 0.0
            ok_tau[gi] += mx <= -tau
    ok_tau /= T_SIM
    ok_ml /= T_SIM
    n90 = next((N for N, s in zip(grid, ok_tau) if s >= 0.9), None)
    n90ml = next((N for N, s in zip(grid, ok_ml) if s >= 0.9), None)
    return {"N": grid, "tau_rule_success": ok_tau.tolist(), "ml_success": ok_ml.tolist(),
            "N90_tau_sim": n90, "N90_ml_sim": n90ml, "trials": T_SIM}


def main():
    os.makedirs(PARTS, exist_ok=True)
    args = sys.argv[1:]
    cfgs = all_configs() if not args else [(int(args[i]), int(args[i + 1])) for i in range(0, len(args), 2)]
    for r, m in cfgs:
        t0 = time.time()
        M = 1 << m
        C = M * M
        tau = R.tau_cert(r)
        dstar = R.PACKAGE_KEYS[r]
        big = (r - 1) * C > 2.6e8
        Fs = list(BASE_F)
        for key, ncz in NCZ.items():
            if ncz >= 10000:
                continue
            if big and MILESTONE_R.get(key) != r:
                continue
            for e2 in E2:
                Fs.append(f_of(ncz, e2))
        Fs = sorted(set(Fs), reverse=True)
        print(f"== r={r} m={m} C={C} nF={len(Fs)}", flush=True)
        st = R.stream_kl_rows(r, M, M, {F: [dstar] for F in Fs}, verbose=big)
        rows = []
        for F in Fs:
            kl = st[F]["KL"][0].copy()
            m2 = st[F]["M2"][0].copy()
            mask = np.ones(r - 1, dtype=bool)
            mask[dstar - 1] = False
            mu, var = kl[mask], m2[mask] - kl[mask] ** 2
            ns, nu = n90_gauss(mu, var, tau)
            kmin = float(mu.min())
            rows.append({"F": F, "KLmin": kmin, "identifiable": kmin > KL_ZERO,
                         "N_cert=tau/KLmin": tau / kmin if kmin > KL_ZERO else float("inf"),
                         "N90_gauss_single_lower": ns, "N90_gauss_union_upper": nu})
        # small-F expansion for very small F (N_CZ = 1e4): KL ~ c2 F^2
        r003 = next(x for x in rows if abs(x["F"] - 0.003) < 1e-12)
        r01 = next(x for x in rows if abs(x["F"] - 0.01) < 1e-12)
        c2 = r003["KLmin"] / 0.003 ** 2
        extrap = {"c2=KLmin(0.003)/0.003^2": c2,
                  "check_KLmin(0.01)/(c2*0.01^2)": (r01["KLmin"] / (c2 * 0.01 ** 2)) if c2 > KL_ZERO else None}
        for e2 in (E2 if c2 > KL_ZERO else []):
            F = f_of(10000, e2)
            # N90 scales as 1/F^2 in this regime: use the union estimate at F=0.003
            extrap[f"F(1e4,e2={e2})"] = F
            extrap[f"N90_union_extrap(1e4,e2={e2})"] = r003["N90_gauss_union_upper"] * (0.003 / F) ** 2
            extrap[f"N_cert_extrap(1e4,e2={e2})"] = tau / (c2 * F * F)
        out = {"r": r, "m": m, "cells": C, "d*": dstar, "tau": tau, "rows": rows, "small_F_extrapolation": extrap}
        # Monte-Carlo validation on small tables
        if C <= SIM_CELLS_LIMIT:
            rng = np.random.default_rng(7 * r + m)
            sims = []
            for row in rows:
                if row["F"] not in BASE_F or not row["identifiable"] or row["N90_gauss_union_upper"] > 1e12:
                    continue
                lo = row["N90_gauss_single_lower"] / 3.0
                hi = row["N90_gauss_union_upper"] * 3.0
                s = simulate_n90(r, M, dstar, row["F"], tau, lo, hi, rng)
                s["F"] = row["F"]
                s["gauss_bracket"] = [row["N90_gauss_single_lower"], row["N90_gauss_union_upper"]]
                sims.append(s)
                print(f"   F={row['F']}: sim N90={s['N90_tau_sim']} gauss=[{row['N90_gauss_single_lower']:.4g},"
                      f" {row['N90_gauss_union_upper']:.4g}]", flush=True)
            out["simulation"] = sims
        out["elapsed_s"] = time.time() - t0
        with open(os.path.join(PARTS, f"r{r}_m{m}.json"), "w") as f:
            json.dump(out, f, indent=1)
        print("   " + " | ".join(f"F={x['F']:.3g}:N90u={x['N90_gauss_union_upper']:.3g}" for x in rows) +
              f"  ({out['elapsed_s']:.1f}s)", flush=True)
    agg = {}
    for fn in sorted(os.listdir(PARTS)):
        if fn.endswith(".json"):
            with open(os.path.join(PARTS, fn)) as f:
                agg[fn[:-5]] = json.load(f)
    # F <-> CZ table and campaign comparison
    agg["F_vs_CZ"] = {k: {str(e2): f_of(n, e2) for e2 in E2} for k, n in NCZ.items()}
    with open(os.path.join(HERE, "results_s4.json"), "w") as f:
        json.dump(agg, f, indent=1)


if __name__ == "__main__":
    main()
