#!/usr/bin/env python3
"""V6b: SAT decision version of V6.  Question: can ONE controlled p=7 translation stage (5 wires: 4 label wires +
1 control, no ancilla, completion of unused labels free) be built from mixed-polarity MCT gates with total per-gate
CZ weight <= B?   (Package M4 claim: 145 CZ for 8 stages, i.e. 18.1 per stage on average.)

Model (per-gate lowering, the same model as the researcher's counting bound C):
  * any {X, MCT} circuit = (mixed-polarity MCT gates with >= 1 control) . (final X layer)   [X pushed to the end]
  * a circuit of weight <= B has <= B controlled gates, so K = B gate slots are complete (a slot may hold a
    0-control gate = NOT, weight 0, which the final X-layer absorbs: padding).
  * weights per gate with c controls, two sets:
      'proven' : c=1:1, c=2:6 (Toffoli CNOT-cost 6, Shende-Markov arXiv:0803.2316), c=3:8, c=4:10
                 (2(c+1): Shende-Markov ancilla-free lower bound; on 5 wires a C3X has 1 idle wire, so treating 8
                 as a lower bound is an ASSUMPTION for that case)
      'qiskit' : c=1:1, c=2:6, c=3:14, c=4:36 (qiskit opt3 cost on 5 wires; upper-bound style)
UNSAT for budget B => every such MCT circuit for that stage has weight >= B+1 (inside the model only; relative-phase
gates whose phases cancel across gates, measurement-based tricks and non-MCT circuits are NOT covered).

usage: python -I v6b_p7_budget_sat.py <B> <weights:proven|qiskit> [stage ...]  -> verification/out/v6b_B<B>_<w>.json
"""
import itertools
import json
import multiprocessing as mp
import os
import sys
import time

from pysat.card import CardEnc, EncType
from pysat.formula import IDPool
from pysat.solvers import Solver

HERE = os.path.dirname(os.path.abspath(__file__))
os.makedirs(os.path.join(HERE, "out"), exist_ok=True)
P, A, B_ = 7, 2, 6
WEIGHTS = {"proven": {1: 1, 2: 6, 3: 8, 4: 10}, "qiskit": {1: 1, 2: 6, 3: 14, 4: 36}}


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


pts = sorted((x, y) for x in range(P) for y in range(P) if (y * y - x ** 3 - A * x - B_) % P == 0)
LAB = {None: 0, **{pt: i + 1 for i, pt in enumerate(pts)}}
INV = {v: k for k, v in LAB.items()}
G, Q = (1, 3), (3, 2)
STAGES = {"[8]G": mul(8, G), "[4]G": mul(4, G), "[2]G": mul(2, G), "[1]G": G, "[4]Q": mul(4, Q), "[2]Q": mul(2, Q),
          "[1]Q": Q}
WIRES = 5


def decide(args):
    name, budget, wname = args
    C = STAGES[name]
    wt = WEIGHTS[wname]
    K = budget
    pool = IDPool()
    cl = []
    s = [[[pool.id(("s", i, x, b)) for b in range(WIRES)] for x in range(32)] for i in range(K + 1)]
    t = [[pool.id(("t", i, b)) for b in range(WIRES)] for i in range(K)]
    c = [[pool.id(("c", i, b)) for b in range(WIRES)] for i in range(K)]
    v = [[pool.id(("v", i, b)) for b in range(WIRES)] for i in range(K)]
    ge = [[pool.id(("ge", i, k)) for k in range(5)] for i in range(K)]
    xl = [pool.id(("xl", b)) for b in range(WIRES)]  # final X layer
    tgt = {}
    for x in range(32):
        lab, ctl = x & 15, x >> 4
        if ctl == 0:
            tgt[x] = x
        elif lab < 11:
            tgt[x] = 16 | LAB[add(INV[lab], C)]
    for x in range(32):
        for b in range(WIRES):
            cl.append([s[0][x][b]] if x >> b & 1 else [-s[0][x][b]])
        if x in tgt:
            for b in range(WIRES):  # s[K] xor xl == tgt
                if tgt[x] >> b & 1:
                    cl += [[s[K][x][b], xl[b]], [-s[K][x][b], -xl[b]]]
                else:
                    cl += [[-s[K][x][b], xl[b]], [s[K][x][b], -xl[b]]]
    cost_lits = []
    for i in range(K):
        cl.append(t[i])
        for a_, b_ in itertools.combinations(range(WIRES), 2):
            cl.append([-t[i][a_], -t[i][b_]])
        for b in range(WIRES):
            cl.append([-c[i][b], -t[i][b]])
            cl.append([c[i][b], -v[i][b]])
        for k in range(1, 5):
            for S in itertools.combinations(range(WIRES), k):
                cl.append([-c[i][q] for q in S] + [ge[i][k]])
            inc = wt[k] - (wt[k - 1] if k > 1 else 0)
            cost_lits += [ge[i][k]] * inc
        for x in range(32):
            oks = []
            for b in range(WIRES):
                ok = pool.id(("ok", i, x, b))
                sb, vb, cb = s[i][x][b], v[i][b], c[i][b]
                cl += [[-ok, -cb, -sb, vb], [-ok, -cb, sb, -vb], [cb, ok], [-sb, -vb, ok], [sb, vb, ok]]
                oks.append(ok)
            f = pool.id(("f", i, x))
            cl += [[-f, ok] for ok in oks]
            cl.append([f] + [-ok for ok in oks])
            for b in range(WIRES):
                a0, a1, tb = s[i][x][b], s[i + 1][x][b], t[i][b]
                fl = pool.id(("fl", i, x, b))
                cl += [[-fl, f], [-fl, tb], [fl, -f, -tb],
                       [-a1, a0, fl], [-a1, -a0, -fl], [a1, -a0, fl], [a1, a0, -fl]]
        if i + 1 < K:  # symmetry breaking: NOT/no-op slots (0 controls) only at the end
            cl.append([ge[i][1], -ge[i + 1][1]])
    card = CardEnc.atmost(lits=cost_lits, bound=budget, vpool=pool, encoding=EncType.seqcounter)
    cl += card.clauses
    t0 = time.time()
    with Solver(name="cadical195", bootstrap_with=cl) as S:
        sat = S.solve()
        model = S.get_model() if sat else None
    out = {"stage": name, "label_C": LAB[C], "budget": budget, "weights": wname, "sat": sat,
           "solve_s": round(time.time() - t0, 1)}
    if sat:
        m = set(l for l in model if l > 0)
        gates = []
        for i in range(K):
            ctr = [(b, int(v[i][b] in m)) for b in range(WIRES) if c[i][b] in m]
            tb = [b for b in range(WIRES) if t[i][b] in m][0]
            if ctr:
                gates.append((ctr, tb))
        xmask = sum(1 << b for b in range(WIRES) if xl[b] in m)
        ok = True
        for x in tgt:
            y = x
            for ctr, tb in gates:
                if all((y >> b & 1) == p for b, p in ctr):
                    y ^= 1 << tb
            ok &= (y ^ xmask) == tgt[x]
        out.update({"gates": gates, "final_x_mask": xmask, "weight": sum(wt[len(g[0])] for g in gates),
                    "rechecked": ok})
    return out


if __name__ == "__main__":
    budget, wname = int(sys.argv[1]), sys.argv[2]
    names = sys.argv[3:] or list(STAGES)
    with mp.Pool(len(names)) as pl:
        res = pl.map(decide, [(nm, budget, wname) for nm in names])
    for r in res:
        print(r["stage"], "label", r["label_C"], "budget", budget, wname, "SAT" if r["sat"] else "UNSAT",
              r.get("weight"), r.get("rechecked"), r["solve_s"], "s", flush=True)
    json.dump({"doc": __doc__, "results": res}, open(os.path.join(HERE, "out", f"v6b_B{budget}_{wname}.json"), "w"),
              indent=1, default=str)
