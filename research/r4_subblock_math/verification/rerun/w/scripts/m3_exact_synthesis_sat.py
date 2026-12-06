#!/usr/bin/env python3
"""R4 / Goal 2(b) - SAT-based exact synthesis (independent cross-check of bfs4_exact.cpp).

Question: does an n-gate circuit over {X (4), CX (12), CCX (12)} on 4 wires, no ancilla, implement
x -> x^-1 mod p (0 -> 0) on the care inputs 0..p-1?  Only care inputs are constrained, so ONE query covers every
don't-care completion (the circuit is automatically a bijection; odd completions are automatically excluded).

Encoding: one-hot gate selection per slot; wire value variables per (time, care input, wire); frame axioms.
Sound symmetry breaking (does not remove all optimal circuits): adjacent identical gates are forbidden (they cancel),
and for adjacent COMMUTING gates the index order is fixed (lexicographic normal form of the trace monoid).
Solver: CaDiCaL 1.9.5 via pysat, wall-clock cap per instance enforced by a child process (timeout => "INCONCLUSIVE").
Optional 5th argument "nop": slot may hold an identity (NOP) only as a suffix, so one query decides "<= n gates".
Optional 6th argument "maxccx=K": at most K CCX gates (pysat cardinality encoding), e.g. Pareto check of F13 17G.
Run examples:
  .venv/bin/python -I m3_exact_synthesis_sat.py 11 9 900     (expect UNSAT)
  .venv/bin/python -I m3_exact_synthesis_sat.py 11 10 900    (expect SAT, witness verified)
Writes out/sat_synth_p{p}_n{n}.json
"""
from __future__ import annotations

import json
import pathlib
import sys
import time

from pysat.card import CardEnc, EncType

HERE = pathlib.Path(__file__).resolve().parent
GATES = ([("X", q) for q in range(4)] + [("CX", c, t) for c in range(4) for t in range(4) if c != t]
         + [("CCX", a, b, t) for t in range(4) for a in range(4) for b in range(a + 1, 4) if t not in (a, b)])


def perm_of(g):
    out = []
    for x in range(16):
        y = x
        if g[0] == "X":
            y ^= 1 << g[1]
        elif g[0] == "CX":
            y ^= ((x >> g[1]) & 1) << g[2]
        else:
            y ^= (((x >> g[1]) & 1) & ((x >> g[2]) & 1)) << g[3]
        out.append(y)
    return out


def target(g):
    return g[1] if g[0] == "X" else g[-1]


def build(p, n, nop=False):
    spec = {x: (0 if x == 0 else pow(x, p - 2, p)) for x in range(p)}
    nv = [0]

    def new():
        nv[0] += 1
        return nv[0]

    cl = []
    G = len(GATES)
    W = G + (1 if nop else 0)  # index G = NOP
    s = [[new() for _ in range(W)] for _ in range(n)]
    for i in range(n):
        cl.append(s[i][:])
        for a in range(W):
            for b in range(a + 1, W):
                cl.append([-s[i][a], -s[i][b]])
    if nop:
        for i in range(n - 1):
            cl.append([-s[i][G], s[i + 1][G]])  # NOPs only as a suffix
    P = [perm_of(g) for g in GATES]
    commute = [[all(P[a][P[b][x]] == P[b][P[a][x]] for x in range(16)) for b in range(G)] for a in range(G)]
    nsb = 0
    for i in range(n - 1):
        for a in range(G):
            for b in range(G):
                if a == b or (commute[a][b] and a > b):
                    cl.append([-s[i][a], -s[i + 1][b]])
                    nsb += 1
    xs = sorted(spec)
    v = [[[new() for _ in range(4)] for _ in xs] for _ in range(n + 1)]
    for xi, x in enumerate(xs):
        for w in range(4):
            cl.append([v[0][xi][w]] if (x >> w) & 1 else [-v[0][xi][w]])
            cl.append([v[n][xi][w]] if (spec[x] >> w) & 1 else [-v[n][xi][w]])
    for i in range(n):
        for xi in range(len(xs)):
            old, nw = v[i][xi], v[i + 1][xi]
            for w in range(4):
                tg = [s[i][gi] for gi, g in enumerate(GATES) if target(g) == w]
                cl.append([old[w], -nw[w]] + tg)
                cl.append([-old[w], nw[w]] + tg)
            for gi, g in enumerate(GATES):
                sl = s[i][gi]
                t = target(g)
                a, b = old[t], nw[t]
                if g[0] == "X":
                    cl += [[-sl, a, b], [-sl, -a, -b]]
                elif g[0] == "CX":
                    c = old[g[1]]
                    cl += [[-sl, -c, a, b], [-sl, -c, -a, -b], [-sl, c, a, -b], [-sl, c, -a, b]]
                else:
                    c1, c2 = old[g[1]], old[g[2]]
                    cl += [[-sl, -c1, -c2, a, b], [-sl, -c1, -c2, -a, -b],
                           [-sl, c1, a, -b], [-sl, c1, -a, b], [-sl, c2, a, -b], [-sl, c2, -a, b]]
    return cl, s, nv[0], nsb, spec


def _solve_worker(clauses, q):
    from pysat.solvers import Solver as _S
    with _S(name="cadical195", bootstrap_with=clauses) as S_:
        r_ = S_.solve()
        q.put((r_, S_.get_model() if r_ else None))


def solve_capped(clauses, cap):
    """CaDiCaL 1.9.5 in a forked child process; the parent enforces the wall-clock cap by terminating the child
    (the in-process interrupt timer does not fire because the binding holds the GIL). Returns (True/False/None, model)."""
    import multiprocessing as mp
    import queue as _queue
    ctx = mp.get_context("fork")
    q = ctx.Queue()
    pr = ctx.Process(target=_solve_worker, args=(clauses, q))
    pr.start()
    try:
        r_, model = q.get(timeout=cap)
    except _queue.Empty:
        pr.terminate()
        pr.join()
        return None, None
    pr.join()
    return r_, model


def main():
    p, n, cap = int(sys.argv[1]), int(sys.argv[2]), float(sys.argv[3]) if len(sys.argv) > 3 else 900.0
    solver_name = "cadical195"
    nop = len(sys.argv) > 4 and sys.argv[4] == "nop"
    maxccx = None
    for a in sys.argv[5:]:
        if a.startswith("maxccx="):
            maxccx = int(a.split("=")[1])
    cl, s, nvars, nsb, spec = build(p, n, nop)
    if maxccx is not None:
        lits = [s[i][gi] for i in range(n) for gi, g in enumerate(GATES) if g[0] == "CCX"]
        card = CardEnc.atmost(lits=lits, bound=maxccx, top_id=nvars, encoding=EncType.seqcounter)
        cl = cl + card.clauses
        nvars = max(nvars, card.nv)
    t0 = time.time()
    res = {"p": p, "n_gates": n, "vars": nvars, "clauses": len(cl), "symmetry_breaking_clauses": nsb,
           "solver": solver_name, "cap_sec": cap, "mode": "<= n (NOP suffix)" if nop else "exactly n", "max_ccx": maxccx}
    if True:
        r, model_list = solve_capped(cl, cap)
        res["sec"] = round(time.time() - t0, 2)
        if r is None:
            res["result"] = "INCONCLUSIVE(timeout)"
        elif r is False:
            res["result"] = "UNSAT"
        else:
            res["result"] = "SAT"
            model = set(l for l in model_list if l > 0)
            circ = [GATES[gi] for i in range(n) for gi in range(len(GATES)) if s[i][gi] in model]
            perm = list(range(16))
            for g in circ:
                pg = perm_of(g)
                perm = [pg[x] for x in perm]
            res["witness"] = circ
            res["witness_verified"] = all(perm[x] == y for x, y in spec.items())
            res["witness_dont_care_images"] = {x: perm[x] for x in range(p, 16)}
            cnt = {}
            for g in circ:
                cnt[g[0]] = cnt.get(g[0], 0) + 1
            res["witness_counts"] = cnt
    (HERE / "out").mkdir(exist_ok=True)
    tag = ("_nop" if nop else "") + (f"_maxccx{maxccx}" if maxccx is not None else "")
    (HERE / "out" / f"sat_synth_p{p}_n{n}{tag}.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res))


if __name__ == "__main__":
    main()
