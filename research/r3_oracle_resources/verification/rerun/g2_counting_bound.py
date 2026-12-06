#!/usr/bin/env python3
"""Goal 2 - counting (information-theoretic) lower bounds for GENERIC permutations of 2^n labels.

Model: circuits of multiple-control Toffoli (MCT) gates on w wires (w = n uncontrolled, w = n+1 controlled oracle).
Every bound here is about MOST permutations (a generic / random one), NOT about the specific EC translation
permutation: a fixed, structured permutation could in principle be much cheaper.

Bounds
 (A) plain:     #circuits with <= g gates <= (L+1)^g,  L = w 2^(w-1) positive-polarity MCT gates (NOT included)
                => g >= log2(N!) / log2(L+1),  N = 2^n.
 (B) NOT-layer: any MCT circuit equals X-layer . C1 . X-layer . C2 ... Ck . X-layer (NOT gates commute with each other
                and are free in CZ), C_i = MCT with >= 1 control (Lc = w (2^(w-1) - 1) choices)
                => #functions with <= k controlled gates <= 2^w * sum_{i<=k} (2^w Lc)^i
 (C) weighted:  same as (B) but each controlled gate with c controls carries a CZ weight wt(c); counts circuits with
                total weight <= B (log-domain DP).  Gives the minimum total weight any generic permutation needs IN THE
                PER-GATE LOWERING MODEL (each MCT lowered independently, no cross-gate cancellation).
                wt_conn(c) = c  (rigorous: a gate entangling c+1 qubits needs >= c two-qubit gates, even with ancillas)
                wt_SM(c)   = 1 for c=1, 2(c+1) for c>=2  (Shende-Markov 2008, arXiv:0803.2316, ANCILLA-FREE bound)
usage:  python -I g2_counting_bound.py   -> out/g2_counting.json
"""
from __future__ import annotations

import json
import math
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
os.makedirs(OUT, exist_ok=True)

LOG2E = 1 / math.log(2)


def log2_factorial(N):
    return math.lgamma(N + 1) * LOG2E


def lse2(a, b):
    """log2(2^a + 2^b)"""
    if a == -math.inf:
        return b
    if b == -math.inf:
        return a
    m = max(a, b)
    return m + math.log2(2 ** (a - m) + 2 ** (b - m))


def bound_A(n, w):
    L = w * 2 ** (w - 1)
    return math.ceil(log2_factorial(2 ** n) / math.log2(L + 1))


def bound_B(n, w):
    target = log2_factorial(2 ** n)
    Lc = w * (2 ** (w - 1) - 1)
    per = math.log2(2 ** w * Lc)
    # 2^w * sum_{i<=k} (2^w Lc)^i <= 2^w * (2^w Lc)^k * (1 + 1/(2^w Lc - 1))
    corr = math.log2(1 + 1 / (2 ** w * Lc - 1))
    k = math.ceil((target - w - corr) / per)
    return max(k, 0)


def bound_C(n, w, wt):
    """Smallest B with  2^w * #(controlled-gate sequences of total weight <= B, interleaved with X-layers) >= N!."""
    target = log2_factorial(2 ** n)
    # a_c = number of controlled MCT gates with c controls on w wires = w * C(w-1, c)
    a = {c: w * math.comb(w - 1, c) for c in range(1, w)}
    by_wt = {}
    for c, cnt in a.items():
        by_wt.setdefault(wt(c), 0)
        by_wt[wt(c)] += cnt
    # S(B) = log2 #sequences with total weight exactly B ;  S(0)=0 (empty sequence)
    # each gate preceded by an X-layer (2^w choices); final X-layer gives the leading 2^w factor.
    S = [0.0]
    cum = 0.0  # log2 sum_{b<=B} S(b)
    B = 0
    while True:
        if w + cum >= target:
            return B
        B += 1
        tot = -math.inf
        for wv, cnt in by_wt.items():
            if wv <= B and S[B - wv] != -math.inf:
                tot = lse2(tot, S[B - wv] + math.log2(cnt) + w)
        S.append(tot)
        cum = lse2(cum, tot)
        if B > 10 ** 7:
            return None


def wt_conn(c):
    return c


def wt_sm(c):
    return 1 if c == 1 else 2 * (c + 1)


PKG = {  # claimed per-stage CZ = per-run CZ / per-run MCM  (roadmap table)
    4: ("M4 p=7", 145 / 8), 6: ("M5 p=61", 918 / 9), 7: ("M6 p=127", 1301 / 10), 8: ("M7 p=251", 1320 / 11),
    9: ("M8 p=509", 1596 / 12), 10: ("M9 p=1021", 1811 / 13)}


def main():
    rows = []
    for n in range(4, 11):
        N = 2 ** n
        ent = {"n": n, "N_labels": N, "log2_N_factorial": round(log2_factorial(N), 1)}
        for tag, w in (("uncontrolled", n), ("controlled", n + 1)):
            ent[tag] = {
                "wires": w,
                "L_mct_library": w * 2 ** (w - 1),
                "A_min_mct_gates": bound_A(n, w),
                "B_min_controlled_gates(NOT free)": bound_B(n, w),
                "C_min_CZ_weight_connectivity": bound_C(n, w, wt_conn),
                "C_min_CZ_weight_ShendeMarkov_ancillafree": bound_C(n, w, wt_sm),
            }
        if n in PKG:
            ent["package_claim_cz_per_stage"] = {"milestone": PKG[n][0], "cz_per_stage": round(PKG[n][1], 1)}
        rows.append(ent)
        print(n, json.dumps(ent))
    res = {"description": __doc__, "rows": rows,
           "caveat": "Bounds hold for a generic (most) permutation(s) of 2^n labels in the MCT / per-gate-lowering model; "
                     "they do NOT bound the specific EC translation permutation, nor circuits outside the MCT model "
                     "(e.g. arithmetic with ancillas, cross-gate CZ cancellation)."}
    with open(os.path.join(OUT, "g2_counting.json"), "w") as fh:
        json.dump(res, fh, indent=1)


if __name__ == "__main__":
    main()
