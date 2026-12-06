#!/usr/bin/env python3
"""s4b_small_F_limit.py - exact small-visibility limit (used for N_CZ = 1e4, where F ~ 1e-9 .. 1e-13).

For P_F = F P + (1-F)/C, a second-order expansion in F gives (exact as F -> 0)
    KL(P_{d*,F} || P_{d,F}) = (F^2 C / 2) * ||P_d* - P_d||_2^2 + O(F^3) =: c2(d) F^2,
    Var[log-likelihood ratio] = 2 c2(d) F^2 + O(F^3)          (local asymptotic normality)
so  N_cert(F) = tau / (F^2 min_d c2(d))  and the CLT N90 bracket follows from mu_d = c2(d) F^2,
sigma_d^2 = 2 mu_d.  c2(d) is computed exactly from the tables (no fit).  The ratio
KL_exact(F=0.003) / (c2 * 0.003^2) from s4 shows where the quadratic regime is already reached.
Usage: python -I s4b_small_F_limit.py [r m] ...   Writes results_s4b.json (merged over runs).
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

OUT = os.path.join(HERE, "results_s4b.json")
NCZ = {"M4_roadmap": 145, "M5": 918, "M6": 1301, "M7": 1320, "M8": 1596, "M9": 1811, "M4_qasm": 2412, "1e4": 10000}
E2 = [2e-3, 3e-3]


def all_configs():
    out = []
    for r in (11, 59, 113, 241, 499, 983):
        mc = math.ceil(math.log2(r))
        for m in sorted({4, mc, mc + 2}):
            out.append((r, m))
    return out


def main():
    args = sys.argv[1:]
    cfgs = all_configs() if not args else [(int(args[i]), int(args[i + 1])) for i in range(0, len(args), 2)]
    res = {}
    if os.path.exists(OUT):
        with open(OUT) as f:
            res = json.load(f)
    for r, m in cfgs:
        t0 = time.time()
        M = 1 << m
        C = M * M
        dstar = R.PACKAGE_KEYS[r]
        tau = R.tau_cert(r)
        A = R.kernel_matrix(r, M)
        k = np.arange(r)
        Pt = ((A.T @ A[(k * dstar) % r]) / r).ravel()
        nt = float(Pt @ Pt)
        c2 = np.zeros(r - 1)
        for d in range(1, r):
            Pd = ((A.T @ A[(k * d) % r]) / r).ravel()
            c2[d - 1] = 0.5 * C * (nt - 2.0 * float(Pt @ Pd) + float(Pd @ Pd))
        mask = np.arange(1, r) != dstar
        c2m = c2[mask]
        ent = {"r": r, "m": m, "c2_min": float(c2m.min()), "argmin_d": int(np.arange(1, r)[mask][np.argmin(c2m)])}
        for key, n in NCZ.items():
            for e2 in E2:
                F = (1.0 - e2) ** n
                if c2m.min() <= 1e-12:
                    continue
                # with mu = c2 F^2 and sigma = sqrt(2 c2) F, x = sqrt(N) F solves the F = 1 problem exactly:
                # N90(F) = N90'(mu = c2, var = 2 c2) / F^2   (avoids underflow of mu at F ~ 1e-9)
                ns1, nu1 = R.n90_gauss(c2m, 2.0 * c2m, tau)
                ns, nu = ns1 / (F * F), nu1 / (F * F)
                ent[f"{key}(N_CZ={n},e2={e2})"] = {"F": F, "N_cert": tau / (float(c2m.min()) * F * F),
                                                    "N90_single_lower": ns, "N90_union_upper": nu,
                                                    "quadratic_regime_ok(F*C*maxP<0.1)": bool(F * C * float(Pt.max()) < 0.1)}
        ent["elapsed_s"] = time.time() - t0
        res[f"r{r}_m{m}"] = ent
        print(json.dumps({kk: vv for kk, vv in ent.items() if not kk.startswith(("M4", "M5", "M6", "M7"))}), flush=True)
        with open(OUT, "w") as f:
            json.dump(res, f, indent=1)


if __name__ == "__main__":
    main()
