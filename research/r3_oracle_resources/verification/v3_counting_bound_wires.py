#!/usr/bin/env python3
"""V3 (independent re-implementation): counting lower bound on the per-gate CZ weight needed by MCT circuits that
implement a GENERIC controlled permutation of 2^n labels, and its sensitivity to the number of WIRES w.

The researcher evaluated bound (C) only with w = n+1 wires.  The package claims 2n+2 logical qubits (M5..M9), and a
lower bound against a claim must allow the claim's own qubit budget (extra wires = ancillas, clean or dirty).
Each distinct circuit on w wires induces at most ONE permutation on the data subspace (ancillas in a fixed
initial state, restored), so the count is still bounded by the number of circuits.

Two counting models (both valid upper bounds on #functions; model T is tighter):
  R (researcher's): each MCT gate (c >= 1 positive controls) is preceded by an arbitrary X-layer (2^w choices), plus
                    a final X-layer.  #gates with c controls: w*C(w-1,c).
  T (tight):        push every X gate to the end (X on a control flips its polarity, X on a target commutes with an
                    X-type target).  Any {X, MCT} circuit = (mixed-polarity MCT gates with c >= 1) . (one X-layer).
                    #gates with c controls: w*C(w-1,c)*2^c.
Weight per gate: wt(c) = c (a gate acting on c+1 qubits needs >= c two-qubit gates if lowered on its own).
Smallest B with  2^w * sum_{b<=B} #seq(b) >= (2^n)!  is the bound.

usage: python -I v3_counting_bound_wires.py -> verification/out/v3_counting.json
"""
import json
import math
import os

HERE = os.path.dirname(os.path.abspath(__file__))
os.makedirs(os.path.join(HERE, "out"), exist_ok=True)


def log2fact(N):
    return math.lgamma(N + 1) / math.log(2)


def logadd(a, b):
    if a == -math.inf:
        return b
    if b == -math.inf:
        return a
    hi, lo = max(a, b), min(a, b)
    return hi + math.log2(1.0 + 2.0 ** (lo - hi))


def bound(n, w, model):
    target = log2fact(2 ** n)
    cnt = {}
    for c in range(1, w):
        base = w * math.comb(w - 1, c)
        if model == "R":
            lg = math.log2(base) + w
        else:
            lg = math.log2(base) + c
        cnt[c] = lg  # weight c, log2 multiplicity
    S = [0.0]  # log2 #sequences of weight exactly b
    cum = 0.0
    b = 0
    while w + cum < target:
        b += 1
        s = -math.inf
        for c, lg in cnt.items():
            if c <= b:
                s = logadd(s, S[b - c] + lg)
        S.append(s)
        cum = logadd(cum, s)
    return b


PKG = {4: ("M4", 5, 145 / 8), 6: ("M5", 14, 918 / 9), 7: ("M6", 16, 1301 / 10), 8: ("M7", 18, 1320 / 11),
       9: ("M8", 20, 1596 / 12), 10: ("M9", 22, 1811 / 13)}
rows = []
for n in range(4, 11):
    row = {"n": n, "log2_(2^n)!": round(log2fact(2 ** n), 1)}
    for tag, w in (("w=n+1", n + 1), ("w=2n+2", 2 * n + 2)):
        row[tag] = {"wires": w, "R_researcher_model": bound(n, w, "R"), "T_tight_model": bound(n, w, "T")}
    if n in PKG:
        ms, q, cz = PKG[n]
        row["package"] = {"milestone": ms, "claimed_logical_qubits": q, "claimed_cz_per_stage": round(cz, 1),
                          "bound_at_claimed_qubits_R": bound(n, q, "R"), "bound_at_claimed_qubits_T": bound(n, q, "T")}
    rows.append(row)
    print(json.dumps(row))
json.dump({"doc": __doc__, "rows": rows}, open(os.path.join(HERE, "out", "v3_counting.json"), "w"), indent=1)
