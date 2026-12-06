#!/usr/bin/env python3
"""dproute.py - exact dynamic-programming SWAP insertion for 5-qubit blocks on a tree layout (T5 / path5).

Input: a logical circuit over {rz, sx, x, cz} on 5 virtual qubits (0..3 register bits, 4 = control), e.g. the
all-to-all qiskit lowering of a high-level candidate.  The CZ order is kept fixed.  Placements are bijections
virtual -> physical (120).  DP over the CZ sequence:
    cost_i(P) = min_P' [cost_{i-1}(P') + w_swap * swapdist(P', P)] + 1   if P puts CZ_i on an edge (else infinity),
with the start AND end placement fixed to the requested one (block returns to its starting placement).
The routed circuit (explicit SWAPs) is then re-optimised by qiskit (opt 3, routing_method='none'), which merges SWAPs
into neighbouring two-qubit blocks; the result is verified exactly by the caller.  Optimal only for the fixed CZ order
and the SWAP-cost model, i.e. a heuristic for the block.
"""
from __future__ import annotations

import itertools
from collections import deque
from functools import lru_cache

import numpy as np

from w1a_lib import LAYOUTS, BASIS, coupling_map, ops_from_qiskit, cz_count, cz_depth

PERMS = [tuple(p) for p in itertools.permutations(range(5))]   # phys_of[v]
PIDX = {p: i for i, p in enumerate(PERMS)}


@lru_cache(maxsize=None)
def swap_tables(layout):
    """all-pairs swap distance and next-hop (edge) between placements."""
    es = LAYOUTS[layout]["edges"]
    n = len(PERMS)
    dist = np.full((n, n), 99, dtype=np.int64)
    parent = {}
    for s in range(n):
        dist[s, s] = 0
        dq = deque([s])
        par = {s: None}
        while dq:
            u = dq.popleft()
            pu = PERMS[u]
            for (a, b) in es:
                # swap physical a <-> b : virtual on a moves to b and vice versa
                pv = tuple(b if x == a else a if x == b else x for x in pu)
                v = PIDX[pv]
                if v not in par:
                    par[v] = (u, (a, b))
                    dist[s, v] = dist[s, u] + 1
                    dq.append(v)
        parent[s] = par
    return dist, parent


def swap_path(layout, s, t):
    _, parent = swap_tables(layout)
    par = parent[s]
    path = []
    v = t
    while par[v] is not None:
        u, e = par[v]
        path.append(e)
        v = u
    return path[::-1]


def route(ops_logical, layout, start_phys, w_swap=3.0):
    """ops_logical: list of ('rz', q, t) / ('sx', q) / ('x', q) / ('cz', a, b) on virtual qubits.
    start_phys: phys_of[v] for v = 0..4.  Returns (physical qiskit circuit with swaps, dp_cost)."""
    from qiskit import QuantumCircuit
    es = LAYOUTS[layout]["edgeset"]
    dist, _ = swap_tables(layout)
    n = len(PERMS)
    adj_ok = {}
    czs = [o for o in ops_logical if o[0] == "cz"]
    s0 = PIDX[tuple(start_phys)]
    INF = 1e18
    cost = np.full(n, INF)
    cost[s0] = 0.0
    back = []
    D = w_swap * dist
    for (_, a, b) in czs:
        ok = np.array([tuple(sorted((p[a], p[b]))) in es for p in PERMS])
        tot = cost[:, None] + D            # from u to v
        arg = np.argmin(tot, axis=0)
        best = tot[arg, np.arange(n)]
        new = np.where(ok, best + 1.0, INF)
        back.append(arg)
        cost = new
    final = cost + D[:, s0]
    end = int(np.argmin(final))
    dp_cost = float(final[end])
    # backtrack placements at each CZ
    seq = [end]
    for arg in reversed(back[1:]):
        seq.append(int(arg[seq[-1]]))
    seq = seq[::-1]  # placement index at CZ i
    # build physical circuit
    qc = QuantumCircuit(5)
    cur = s0
    ci = 0
    for o in ops_logical:
        p = PERMS[cur]
        if o[0] == "cz":
            tgt = seq[ci]
            for (u, v) in swap_path(layout, cur, tgt):
                qc.swap(u, v)
            cur = tgt
            p = PERMS[cur]
            qc.cz(p[o[1]], p[o[2]])
            ci += 1
        elif o[0] == "rz":
            qc.rz(o[2], p[o[1]])
        elif o[0] == "sx":
            qc.sx(p[o[1]])
        elif o[0] == "x":
            qc.x(p[o[1]])
    for (u, v) in swap_path(layout, cur, s0):
        qc.swap(u, v)
    return qc, dp_cost


def lower_dp(qc_hl, layout, assign, C, seeds=(1, 2, 3), w_swaps=(3.0, 2.0), verify_fn=None):
    """all-to-all lowering (several seeds) -> DP routing -> routing-free opt-3 merge -> exact verification."""
    from qiskit import transpile
    ctrl = LAYOUTS[layout]["control"]
    start = [int(a) for a in assign] + [ctrl]
    cm = coupling_map(layout)
    best = None
    logicals = []
    for s in seeds:
        tq = transpile(qc_hl, basis_gates=BASIS, optimization_level=3, seed_transpiler=s, qubits_initially_zero=False)
        lay = tq.layout
        # all-to-all transpile of a 5-qubit circuit: layout may permute virtual -> physical; map back to virtual indices
        if lay is not None:
            init = lay.initial_index_layout()
            fin = lay.final_index_layout()
            if list(init) != list(range(5)) or list(fin) != list(range(5)):
                # relabel: physical j holds virtual init^-1[j] at the start; require no net permutation
                if list(fin) != list(init):
                    continue
                inv = {p: v for v, p in enumerate(init)}
                ops = [(o[0], inv[o[1]]) + tuple(inv[x] for x in o[2:3] if o[0] == "cz") + ((o[2],) if o[0] == "rz" else ())
                       for o in ops_from_qiskit(tq)]
            else:
                ops = ops_from_qiskit(tq)
        else:
            ops = ops_from_qiskit(tq)
        logicals.append(ops)
    for ops in logicals:
        for w in w_swaps:
            qc_phys, dpc = route(ops, layout, start, w_swap=w)
            for s in seeds[:2]:
                tq2 = transpile(qc_phys, basis_gates=BASIS, coupling_map=cm, optimization_level=3, seed_transpiler=s,
                                initial_layout=list(range(5)), routing_method="none", qubits_initially_zero=False)
                f2 = tq2.layout.final_index_layout() if tq2.layout is not None else list(range(5))
                if list(f2) != list(range(5)):
                    continue
                o2 = ops_from_qiskit(tq2)
                key = (cz_count(o2), cz_depth(o2))
                if best is not None and key >= best["key"]:
                    continue
                if verify_fn is not None:
                    v = verify_fn(o2)
                    if not v["ok"]:
                        continue
                best = {"key": key, "ops": o2, "w_swap": w, "dp_cost": dpc, "assign": list(assign)}
    return best
