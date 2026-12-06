#!/usr/bin/env python3
"""R4 / Goal 2(b) supplement - CZ-cost optimality via SAT (metric: CCX = 6 CZ, CX = 1 CZ, X = 0).

X gates are free, so a circuit equals  tau o g_n o ... o g_1  with tau a translation (final X layer) and
g_i in L' = {12 CX} u {48 CCX with arbitrary control polarities}. Query (p, k, c): is there such a circuit with
EXACTLY k polarized CCX and EXACTLY c CX implementing x -> x^-1 mod p on the care inputs (every completion at once)?
Sound symmetry breaking: no identical adjacent gates; fixed order for adjacent commuting gates.
Usage: .venv/bin/python -I m3_cz_cost_sat.py <p> <k> <c> [cap_sec]      writes out/czsat_p{p}_k{k}_c{c}.json
"""
from __future__ import annotations

import json
import pathlib
import sys
import time

from pysat.card import CardEnc, EncType

HERE = pathlib.Path(__file__).resolve().parent
LIB = [("CX", c, t) for c in range(4) for t in range(4) if c != t]
LIB += [("PCCX", a, pa, b, pb, t) for t in range(4) for a in range(4) for b in range(a + 1, 4) if t not in (a, b)
        for pa in (0, 1) for pb in (0, 1)]


def apply(g, x):
    if g[0] == "CX":
        return x ^ (((x >> g[1]) & 1) << g[2])
    _, a, pa, b, pb, t = g
    return x ^ ((int(((x >> a) & 1) == pa) & int(((x >> b) & 1) == pb)) << t)


def to_nct(circ, tau):
    """Explicit X/CX/CCX circuit (negative controls realised with X sandwiches) + final X layer."""
    out = []
    for g in circ:
        if g[0] == "CX":
            out.append(g)
        else:
            _, a, pa, b, pb, t = g
            neg = [q for q, pq in ((a, pa), (b, pb)) if pq == 0]
            out += [("X", q) for q in neg] + [("CCX", a, b, t)] + [("X", q) for q in neg]
    out += [("X", w) for w in range(4) if (tau >> w) & 1]
    return out


def sim(circ, x):
    for g in circ:
        if g[0] == "X":
            x ^= 1 << g[1]
        elif g[0] == "CX":
            x ^= ((x >> g[1]) & 1) << g[2]
        else:
            x ^= (((x >> g[1]) & 1) & ((x >> g[2]) & 1)) << g[3]
    return x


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
    p, k, c = int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])
    cap = float(sys.argv[4]) if len(sys.argv) > 4 else 900.0
    n = k + c
    spec = {x: (0 if x == 0 else pow(x, p - 2, p)) for x in range(p)}
    nv = [0]

    def new():
        nv[0] += 1
        return nv[0]

    G = len(LIB)
    s = [[new() for _ in range(G)] for _ in range(n)]
    cl = []
    for i in range(n):
        cl.append(s[i][:])
        for a in range(G):
            for b in range(a + 1, G):
                cl.append([-s[i][a], -s[i][b]])
    ccx_lits = [s[i][gi] for i in range(n) for gi in range(G) if LIB[gi][0] == "PCCX"]
    card = CardEnc.equals(lits=ccx_lits, bound=k, top_id=nv[0], encoding=EncType.seqcounter)
    nv[0] = max(nv[0], card.nv)
    cl += card.clauses
    perm = [[apply(g, x) for x in range(16)] for g in LIB]
    for i in range(n - 1):
        for a in range(G):
            for b in range(G):
                comm = all(perm[a][perm[b][x]] == perm[b][perm[a][x]] for x in range(16))
                if a == b or (comm and a > b):
                    cl.append([-s[i][a], -s[i + 1][b]])
    tau = [new() for _ in range(4)]
    xs = sorted(spec)
    v = [[[new() for _ in range(4)] for _ in xs] for _ in range(n + 1)]
    for xi, x in enumerate(xs):
        for w in range(4):
            cl.append([v[0][xi][w]] if (x >> w) & 1 else [-v[0][xi][w]])
            # v[n] xor tau == spec
            yb = (spec[x] >> w) & 1
            a, t = v[n][xi][w], tau[w]
            if yb:
                cl += [[a, t], [-a, -t]]
            else:
                cl += [[-a, t], [a, -t]]
    for i in range(n):
        for xi in range(len(xs)):
            old, nw = v[i][xi], v[i + 1][xi]
            for w in range(4):
                tg = [s[i][gi] for gi, g in enumerate(LIB) if g[-1] == w]
                cl.append([old[w], -nw[w]] + tg)
                cl.append([-old[w], nw[w]] + tg)
            for gi, g in enumerate(LIB):
                sl = s[i][gi]
                t = g[-1]
                a_, b_ = old[t], nw[t]
                if g[0] == "CX":
                    cc = old[g[1]]
                    cl += [[-sl, -cc, a_, b_], [-sl, -cc, -a_, -b_], [-sl, cc, a_, -b_], [-sl, cc, -a_, b_]]
                else:
                    _, qa, pa, qb, pb, _t = g
                    la = old[qa] if pa else -old[qa]  # literal true <=> control active
                    lb = old[qb] if pb else -old[qb]
                    cl += [[-sl, -la, -lb, a_, b_], [-sl, -la, -lb, -a_, -b_],
                           [-sl, la, a_, -b_], [-sl, la, -a_, b_], [-sl, lb, a_, -b_], [-sl, lb, -a_, b_]]
    res = {"p": p, "k_ccx": k, "c_cx": c, "cz_cost": 6 * k + c, "vars": nv[0], "clauses": len(cl), "cap_sec": cap}
    t0 = time.time()
    if True:
        r, model = solve_capped(cl, cap)
        res["sec"] = round(time.time() - t0, 2)
        res["result"] = {None: "INCONCLUSIVE(timeout)", False: "UNSAT", True: "SAT"}[r]
        if r:
            m = set(l for l in model if l > 0)
            circ = [LIB[gi] for i in range(n) for gi in range(G) if s[i][gi] in m]
            tv = sum(1 << w for w in range(4) if tau[w] in m)
            nct = to_nct(circ, tv)
            res["witness_nct"] = nct
            res["witness_verified"] = all(sim(nct, x) == y for x, y in spec.items())
            cnt = {}
            for g in nct:
                cnt[g[0]] = cnt.get(g[0], 0) + 1
            res["witness_counts"] = cnt
    (HERE / "out").mkdir(exist_ok=True)
    (HERE / "out" / f"czsat_p{p}_k{k}_c{c}.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res))


if __name__ == "__main__":
    main()
