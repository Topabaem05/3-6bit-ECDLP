#!/usr/bin/env python3
"""V6: exact (MaxSAT) minimum of the per-gate CZ cost of MCT circuits on 5 wires that implement the CONTROLLED
p=7 translation oracle of one stage (4 label wires + 1 control wire; no extra ancilla), in the per-gate lowering
model used by the researcher (each mixed-polarity MCT gate lowered on its own; X layers free).

Differences from the researcher's pipeline (so this tests their "our best is 118-185 CZ per stage" claim):
  * gates are ARBITRARY mixed-polarity MCT gates on the 5 wires (they need not contain the control wire, so
    conjugation tricks  V . C-W . V^-1  are inside the search space);
  * completion of the 5 unused labels (11..15) is left free when ctrl=1 (reversibility fixes it automatically);
  * the optimum is exact for a given maximum gate number K (NOT gates cost 0, so padding is free).
Weights (CZ per gate with c controls, qiskit opt3 on 5 wires, idle wires dirty): c=0:0, 1:1, 2:6, 3:14, 4:36.
This is a statement inside the per-gate MCT model only (no relative-phase / cross-gate CZ cancellation, no
measurement-based tricks); it is NOT a lower bound for arbitrary circuits.

usage: python -I v6_p7_maxsat_optimal.py [K] [timeout_s]   -> verification/out/v6_p7_maxsat.json
"""
import itertools
import json
import os
import sys
import time
import multiprocessing as mp

from pysat.examples.rc2 import RC2
from pysat.formula import WCNF

HERE = os.path.dirname(os.path.abspath(__file__))
os.makedirs(os.path.join(HERE, "out"), exist_ok=True)
P, A, B = 7, 2, 6
W_CZ = {0: 0, 1: 1, 2: 6, 3: 14, 4: 36}


def add(p1, p2):
    if p1 is None:
        return p2
    if p2 is None:
        return p1
    if p1[0] == p2[0] and (p1[1] + p2[1]) % P == 0:
        return None
    if p1 == p2:
        s = (3 * p1[0] ** 2 + A) * pow(2 * p1[1], P - 2, P) % P
    else:
        s = (p2[1] - p1[1]) * pow((p2[0] - p1[0]) % P, P - 2, P) % P
    x = (s * s - p1[0] - p2[0]) % P
    return (x, (s * (p1[0] - x) - p1[1]) % P)


def mul(k, pt):
    acc = None
    for _ in range(k):
        acc = add(acc, pt)
    return acc


pts = sorted((x, y) for x in range(P) for y in range(P) if (y * y - x ** 3 - A * x - B) % P == 0)
LAB = {None: 0, **{pt: i + 1 for i, pt in enumerate(pts)}}
INV = {v: k for k, v in LAB.items()}
G, Q = (1, 3), (3, 2)
STAGES = [("[8]G", mul(8, G)), ("[4]G", mul(4, G)), ("[2]G", mul(2, G)), ("[1]G", G),
          ("[4]Q", mul(4, Q)), ("[2]Q", mul(2, Q)), ("[1]Q", Q)]  # [8]Q = [1]G (same constant)
WIRES = 5


def solve_stage(args):
    name, C, K, timeout = args
    target = {}
    for x in range(32):
        lab, ctl = x & 15, x >> 4
        if ctl == 0:
            target[x] = x
        elif lab < 11:
            target[x] = 16 | LAB[add(INV[lab], C)]
        # ctl=1, lab>=11: free
    w = WCNF()
    cnt = [0]

    def nv():
        cnt[0] += 1
        return cnt[0]

    s = [[[nv() for _ in range(WIRES)] for _ in range(32)] for _ in range(K + 1)]
    t = [[nv() for _ in range(WIRES)] for _ in range(K)]
    c = [[nv() for _ in range(WIRES)] for _ in range(K)]
    v = [[nv() for _ in range(WIRES)] for _ in range(K)]
    ge = [[nv() for _ in range(5)] for _ in range(K)]  # ge[i][k]: gate i has >= k controls (k=1..4)
    for x in range(32):
        for b in range(WIRES):
            w.append([s[0][x][b]] if x >> b & 1 else [-s[0][x][b]])
        if x in target:
            for b in range(WIRES):
                w.append([s[K][x][b]] if target[x] >> b & 1 else [-s[K][x][b]])
    for i in range(K):
        w.append(t[i])  # exactly one target
        for a_, b_ in itertools.combinations(range(WIRES), 2):
            w.append([-t[i][a_], -t[i][b_]])
        for b in range(WIRES):
            w.append([-c[i][b], -t[i][b]])
            w.append([c[i][b], -v[i][b]])  # polarity only meaningful when controlled (symmetry breaking)
        for k in range(1, 5):
            for S in itertools.combinations(range(WIRES), k):
                w.append([-c[i][q] for q in S] + [ge[i][k]])
            w.append([-ge[i][k], ge[i][k - 1]] if k > 1 else [-ge[i][k], ge[i][k]])
            wt = W_CZ[k] - W_CZ[k - 1]
            if wt > 0:
                w.append([-ge[i][k]], weight=wt)
        for x in range(32):
            # ok_b <-> (not c) or (s == v)
            oks = []
            for b in range(WIRES):
                ok = nv()
                sb, vb, cb = s[i][x][b], v[i][b], c[i][b]
                # ok -> (-c or s==v)
                w.append([-ok, -cb, -sb, vb])
                w.append([-ok, -cb, sb, -vb])
                # (-c) -> ok ; (s==v) -> ok
                w.append([cb, ok])
                w.append([-sb, -vb, ok])
                w.append([sb, vb, ok])
                oks.append(ok)
            f = nv()
            for ok in oks:
                w.append([-f, ok])
            w.append([f] + [-ok for ok in oks])
            for b in range(WIRES):
                a0, a1, tb = s[i][x][b], s[i + 1][x][b], t[i][b]
                fl = nv()  # fl <-> f & tb
                w.append([-fl, f])
                w.append([-fl, tb])
                w.append([fl, -f, -tb])
                # a1 = a0 xor fl
                w.append([-a1, a0, fl])
                w.append([-a1, -a0, -fl])
                w.append([a1, -a0, fl])
                w.append([a1, a0, -fl])
    t0 = time.time()
    with RC2(w, solver="g4") as rc2:
        model = rc2.compute()
        cost = rc2.cost
    if model is None:
        return {"stage": name, "C": C, "label_C": LAB[C], "K_max_gates": K, "min_cz_per_gate_model": None,
                "infeasible_with_K_gates": True, "controlled_gates_used": None, "controls_hist": None,
                "decoded_circuit_rechecked": None, "gates": [], "solve_s": round(time.time() - t0, 1)}
    mset = set(l for l in model if l > 0)
    gates = []
    for i in range(K):
        tgt = [b for b in range(WIRES) if t[i][b] in mset][0]
        ctr = [(b, int(v[i][b] in mset)) for b in range(WIRES) if c[i][b] in mset]
        gates.append((ctr, tgt))
    # classical re-check of the decoded circuit
    ok = True
    for x in range(32):
        y = x
        for ctr, tgt in gates:
            if all((y >> b & 1) == pol for b, pol in ctr):
                y ^= 1 << tgt
        if x in target and y != target[x]:
            ok = False
    used = [(ctr, tgt) for ctr, tgt in gates if ctr]
    return {"stage": name, "C": C, "label_C": LAB[C], "K_max_gates": K, "min_cz_per_gate_model": cost,
            "controlled_gates_used": len(used), "controls_hist": {k: sum(1 for g in used if len(g[0]) == k) for k in range(1, 5)},
            "decoded_circuit_rechecked": ok, "gates": gates, "solve_s": round(time.time() - t0, 1)}


if __name__ == "__main__":
    K = int(sys.argv[1]) if len(sys.argv) > 1 else 14
    jobs = [(nm, C, K, None) for nm, C in STAGES]
    with mp.Pool(len(jobs)) as pool:
        res = pool.map(solve_stage, jobs)
    for r in res:
        print(r["stage"], r["label_C"], "min CZ", r["min_cz_per_gate_model"], "ctrl-gates", r["controlled_gates_used"],
              r["controls_hist"], "ok", r["decoded_circuit_rechecked"], r["solve_s"], "s", flush=True)
    byname = {r["stage"]: r["min_cz_per_gate_model"] for r in res}
    order = ["[8]G", "[4]G", "[2]G", "[1]G", "[1]G", "[4]Q", "[2]Q", "[1]Q"]  # QASM order; [8]Q == [1]G
    total = None if any(byname[o] is None for o in order) else sum(byname[o] for o in order)
    out = {"doc": __doc__, "K": K, "stages": res, "run_total_8_stages": total,
           "researcher_best_all_to_all_spare0_total": 1482, "package_M4_claim_total": 145}
    print("run total (8 stages):", total)
    json.dump(out, open(os.path.join(HERE, "out", f"v6_p7_maxsat_K{K}.json"), "w"), indent=1, default=str)
