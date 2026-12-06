#!/usr/bin/env python3
"""V5: analytic (no transpiler) CZ count of the researcher's Beauregard-style stage, to cross-check g4's transpiled
numbers by a different route.  Per stage (m = n+1 data qubits, Fourier-space register kept between stages):
  3 x ctrl-phiADD(+-a) + 1 x anc-ctrl-phiADD(r) + 4 x (I)QFT(no swaps, m(m-1)/2 CP each) + 2 CX;
  ctrl-phiADD(c) has one CP per qubit j with 2*pi*c/2^(j+1) != 0 mod 2*pi;  CP = 2 CZ (generic angle).
  -> upper bound before any optimisation:  CZ <= 2*#CP + 2.
Representative constants as in g4: a in {2^(n-1) mod r, 1, 2^(n-1)*d mod r}.
usage: python -I v5_beauregard_analytic.py -> verification/out/v5_beauregard.json"""
import json, os
HERE = os.path.dirname(os.path.abspath(__file__))
D = {11: 7, 19: 12, 59: 37, 113: 73, 241: 173, 499: 317, 983: 619}
cases = [(11, 4), (19, 5), (59, 6), (113, 7), (241, 8), (499, 9), (983, 10)]
PKG = {11: (8, 145), 499: (12, 1596), 983: (13, 1811)}

def nz(c, m):
    """number of qubits j < m with a non-trivial phase 2*pi*c/2^(j+1) (mod 2*pi)"""
    c %= 1 << m
    return sum(1 for j in range(m) if c % (1 << (j + 1)) != 0)

out = []
for r, n in cases:
    m = n + 1
    reps = [pow(2, n - 1, r), 1, (pow(2, n - 1) * D[r]) % r]  # = g4's consts[0], consts[n-1], consts[n]
    czs = []
    for a in reps:
        cp = 2 * nz(a, m) + nz((-a) % (1 << m), m) + nz(r, m) + 4 * (m * (m - 1) // 2)
        czs.append(2 * cp + 2)
    row = {"r": r, "n": n, "reps": reps, "cz_upper_bound_per_stage": czs, "mean": sum(czs) / 3}
    if r in PKG:
        mcm, claim = PKG[r]
        row["per_run_at_pkg_mcm"] = mcm * row["mean"]
        row["claim_per_run"] = claim
        row["ratio"] = round(row["per_run_at_pkg_mcm"] / claim, 2)
    out.append(row); print(row)
json.dump(out, open(os.path.join(HERE, "out", "v5_beauregard.json"), "w"), indent=1)
