#!/usr/bin/env python3
"""v5_small_F.py - adversarial verifier: order-of-magnitude check of the N_CZ = 1e4 column (R2-F9, s4b).
Small-F expansion of KL for P_F = F P + (1-F)/C:  KL(P*_F || P_d,F) = (F^2 C / 2) sum_cells (P* - P_d)^2 + O(F^3).
N_cert = tau_cert / min_d KL  (a lower-bound-type proxy; the researcher's N90 should be >= ~N_cert).
Tables from the verifier's sparse Fourier construction (v4).  ASSUMPTION: global depolarising, F = (1-e2)^1e4.
"""
from __future__ import annotations

import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from v4_fourier_form import fourier_table  # noqa: E402

PKG = {11: 7, 59: 37, 113: 73, 241: 173, 499: 317, 983: 619}
res = {}
for e2 in (2e-3, 3e-3):
    F = (1 - e2) ** 10000
    for r, m in ((11, 4), (59, 6), (241, 8), (499, 9), (983, 10)):
        C = 1 << (2 * m)
        ds = PKG[r]
        Ps = fourier_table(r, ds, m, m)
        best = np.inf
        for d in range(1, r):
            if d != ds:
                best = min(best, float(((Ps - fourier_table(r, d, m, m)) ** 2).sum()))
        kl = F * F * C / 2 * best
        tau = math.log(1e6) + math.log(r - 1)
        res[f"e2={e2},r={r},m={m}"] = {"F": F, "KLmin_smallF": kl, "N_cert": tau / kl}
        print(f"e2={e2} r={r} m={m}: F={F:.3g} N_cert={tau/kl:.3g}", flush=True)
json.dump(res, open(os.path.join(HERE, "v5_results.json"), "w"), indent=1)
