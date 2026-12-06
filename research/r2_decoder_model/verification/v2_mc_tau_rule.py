#!/usr/bin/env python3
"""v2_mc_tau_rule.py - INDEPENDENT Monte-Carlo check (adversarial verifier) of R2-F7, R2-F8, R2-F9.

Independent code path: outcome tables come from v1's group-element FFT construction (no Fejer kernel),
data are drawn with numpy multinomial on those tables (not the researcher's k-sampler), and the
decision rule is re-implemented here:
    LL(d) = sum_cells n_cell * log P_{d,F}(cell),  P_{d,F} = F P_d + (1-F)/C   (multi-run: sum over runs,
    run s uses key s*d mod r, shots split equally);  declare argmax iff LL(best) - LL(second) >= tau_cert(r);
    guard: additionally LL(best) - N log(1/C) >= tau_cert(r).
Parts
  A  noiseless single run, m=4: success of the tau rule at 0.7x / 1.0x / 1.3x the researcher's N90.
  B  package design as modelled by the researcher (4+4 bits, multi-run, joint data) at F_claim:
     success at the campaign budget and at the researcher's N90 interval.
  C  designs consistent with the roadmap's MCM column (12 bits/run for M8, 13 for M9): (ma,mb)=(8,4) r=499,
     (9,4) r=983, single run and 3-run s=(1,8,64), at F_claim (e2 = 2e-3 and 3e-3), vs shots incl. the budget.
  D  pure-noise and over-estimated-visibility false declarations at campaign shots.
ASSUMPTION (as in the researcher's s4/s5): global depolarising output, F = (1-e2)^N_CZ with the package's
claimed CZ counts per run, F known to the decoder.  Writes v2_results.json.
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
from v1_group_tables import group_table  # noqa: E402  (verifier's own construction)

OUT = os.path.join(HERE, "v2_results.json")
CACHE = os.environ.get("V2_CACHE", "/private/tmp/claude-501/s/460337186513/scratchpad")
PKG = {11: 7, 59: 37, 113: 73, 241: 173, 499: 317, 983: 619}


def tau(r):
    return math.log(1e6) + math.log(r - 1)


def table(r, ma, mb):
    fn = os.path.join(CACHE, f"v2_tab_r{r}_{ma}_{mb}.npy")
    if os.path.exists(fn):
        return np.load(fn)
    T = np.stack([group_table(r, d, ma, mb).ravel() for d in range(1, r)])
    os.makedirs(CACHE, exist_ok=True)
    np.save(fn, T)
    return T


def trial_stats(T, r, dstar, mults, F_true, F_assumed, N, trials, rng, pure_noise=False):
    C = T.shape[1]
    LP = np.log(np.maximum(F_assumed * T + (1.0 - F_assumed) / C, 1e-300))  # (r-1, C)
    n_run = len(mults)
    shots = [N // n_run + (1 if i < N % n_run else 0) for i in range(n_run)]
    idx = [(np.arange(1, r) * s) % r - 1 for s in mults]          # candidate d -> row of key s*d
    p_true = []
    for s in mults:
        if pure_noise:
            p = np.full(C, 1.0 / C)
        else:
            p = F_true * T[(s * dstar) % r - 1] + (1.0 - F_true) / C
        p_true.append(p / p.sum())
    t = tau(r)
    ok = wrong = g_ok = g_wrong = ml = 0
    for _ in range(trials):
        LL = np.zeros(r - 1)
        for i, s in enumerate(mults):
            cnt = rng.multinomial(shots[i], p_true[i]).astype(float)
            LL += (LP @ cnt)[idx[i]]
        order = np.argsort(LL)[::-1]
        best, second = order[0], order[1]
        margin = LL[best] - LL[second]
        dh = int(best) + 1
        ml += int(dh == dstar and margin > 0)
        if margin >= t:
            if dh == dstar:
                ok += 1
            else:
                wrong += 1
            if LL[best] - N * math.log(1.0 / C) >= t:
                if dh == dstar:
                    g_ok += 1
                else:
                    g_wrong += 1
    return {"N": int(N), "trials": trials, "tau_declared_correct": ok / trials, "tau_declared_wrong": wrong / trials,
            "guard_declared_correct": g_ok / trials, "guard_declared_wrong": g_wrong / trials, "ml_unique_correct": ml / trials}


def main():
    t0 = time.time()
    rng = np.random.default_rng(20261206)
    res = {"script": "v2_mc_tau_rule.py", "A": {}, "B": {}, "C": {}, "D": {}}
    # ---------------- A ----------------
    claimed_n90 = {59: 91, 113: 108, 241: 1448, 499: 4871, 11: 11}
    for r, n90 in claimed_n90.items():
        T = table(r, 4, 4)
        rows = []
        for fac in (0.7, 1.0, 1.3):
            rows.append(trial_stats(T, r, PKG[r], (1,), 1.0, 1.0, max(1, int(round(fac * n90))), 400, rng))
        res["A"][f"r={r},m=4,claimed_N90_tau={n90}"] = rows
        print("A", r, [(x["N"], x["tau_declared_correct"], x["tau_declared_wrong"]) for x in rows], flush=True)
    # ---------------- B ----------------
    cases_B = [
        ("M7 r=241 2run(1,16) 4+4 NCZ=1320", 241, (1, 16), 1320, [70656, 48843, 51825]),
        ("M8 r=499 3run(1,8,64) 4+4 NCZ=1596", 499, (1, 8, 64), 1596, [35328, 784695, 1329227]),
        ("M9 r=983 3run(1,8,64) 4+4 NCZ=1811", 983, (1, 8, 64), 1811, [35328, 9472606, 17800678]),
        ("M4 r=11 1run 4+4 NCZ=2412(QASM)", 11, (1,), 2412, [8192, 73000]),
        ("M4 r=11 1run 4+4 NCZ=145(roadmap)", 11, (1,), 145, [8192, 22]),
    ]
    for lab, r, mults, ncz, Ns in cases_B:
        T = table(r, 4, 4)
        F = (1 - 2e-3) ** ncz
        rows = [trial_stats(T, r, PKG[r], mults, F, F, N, 200, rng) for N in Ns]
        res["B"][lab + f" F(e2=2e-3)={F:.4g}"] = rows
        print("B", lab, [(x["N"], x["tau_declared_correct"], x["tau_declared_wrong"]) for x in rows], flush=True)
    # ---------------- C ----------------
    for r, ma, mb, ncz in ((499, 8, 4, 1596), (983, 9, 4, 1811)):
        T = table(r, ma, mb)
        for e2 in (2e-3, 3e-3):
            F = (1 - e2) ** ncz
            for mults in ((1,), (1, 8, 64)):
                grid = [2000, 5000, 10000, 20000, 35328, 70000, 150000] if e2 == 2e-3 else [35328, 100000, 200000, 400000, 800000]
                rows = [trial_stats(T, r, PKG[r], mults, F, F, N, 200, rng) for N in grid]
                key = f"r={r} (ma,mb)=({ma},{mb}) runs={mults} e2={e2} F={F:.4g}"
                res["C"][key] = rows
                print("C", key, [(x["N"], x["tau_declared_correct"], x["tau_declared_wrong"]) for x in rows], flush=True)
    # ---------------- D ----------------
    cases_D = [
        ("r=11 m=4 N=8192 F_a=1 pure noise", 11, 4, 8192, 1.0, None),
        ("r=59 m=4 N=40960 F_a=1 pure noise", 59, 4, 40960, 1.0, None),
        ("r=59 m=4 N=40960 F_a=F(918CZ) pure noise", 59, 4, 40960, (1 - 2e-3) ** 918, None),
        ("r=241 m=4 N=70656 F_a=1 F_t=1/4", 241, 4, 70656, 1.0, 0.25),
        ("r=241 m=4 N=70656 F_a=1 pure noise", 241, 4, 70656, 1.0, None),
        ("r=499 (8,4) N=35328 F_a=F(1596CZ) pure noise", 499, (8, 4), 35328, (1 - 2e-3) ** 1596, None),
        ("r=499 (8,4) N=35328 F_a=1 pure noise", 499, (8, 4), 35328, 1.0, None),
    ]
    for lab, r, m, N, Fa, Ft in cases_D:
        ma, mb = (m, m) if isinstance(m, int) else m
        T = table(r, ma, mb)
        if Ft is None:
            row = trial_stats(T, r, PKG[r], (1,), 0.0, Fa, N, 200, rng, pure_noise=True)
        else:
            row = trial_stats(T, r, PKG[r], (1,), Ft * Fa, Fa, N, 200, rng)
        res["D"][lab] = row
        print("D", lab, row, flush=True)
    res["elapsed_s"] = time.time() - t0
    with open(OUT, "w") as f:
        json.dump(res, f, indent=1)


if __name__ == "__main__":
    main()
