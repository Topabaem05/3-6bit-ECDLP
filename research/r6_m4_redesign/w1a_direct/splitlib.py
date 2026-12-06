#!/usr/bin/env python3
"""splitlib.py - controlled lifting of a 4-bit NCT circuit W = g_1 ... g_m (time order) for pi.

c-W can be realised as  prod_i ( g_i  or  c-g_i )  whenever the ORDERED product of the uncontrolled gates is the
identity on the used labels 0..10 (it may permute 11..15 among themselves):  for c=0 only the uncontrolled gates act,
for c=1 all gates act.  This contains the conjugation rule c-(A X A^-1) = A (c-X) A^-1 as a special case.
"""
from __future__ import annotations

import itertools
import numpy as np

GTYPE = {"X": 0, "CX": 1, "CCX": 2, "C3X": 3}
# all-to-all CZ proxy (qiskit 2.6.3, opt 3, qubits_initially_zero=False): uncontrolled / controlled-by-c
COST_U = {"X": 0, "CX": 1, "CCX": 6, "C3X": 14}
COST_C = {"X": 1, "CX": 6, "CCX": 14, "C3X": 36}
# optimistic costs if every Toffoli-family gate could be replaced by its relative-phase version (RCCX 3, RC3X 6)
COST_U_OPT = {"X": 0, "CX": 1, "CCX": 3, "C3X": 6}
COST_C_OPT = {"X": 1, "CX": 3, "CCX": 6, "C3X": 36}


def gate_table(g):
    idx = np.arange(16)
    if g[0] == "X":
        return idx ^ (1 << g[1])
    if g[0] == "CX":
        return idx ^ (((idx >> g[1]) & 1) << g[2])
    if g[0] == "CCX":
        return idx ^ ((((idx >> g[1]) & 1) & ((idx >> g[2]) & 1)) << g[3])
    return idx ^ ((((idx >> g[1]) & 1) & ((idx >> g[2]) & 1) & ((idx >> g[3]) & 1)) << g[4])


def circuit_perm(gates):
    v = np.arange(16)
    for g in gates:
        v = gate_table(g)[v]
    return v


def mmd_to_gates(mct):
    """r3lib MMD output [(control_mask, target)] -> ["X",t] / ["CX",c,t] / ["CCX",a,b,t] / ["C3X",a,b,c,t]."""
    out = []
    for (S, t) in mct:
        cs = [q for q in range(4) if S >> q & 1]
        out.append([["X", "CX", "CCX", "C3X"][len(cs)]] + cs + [t])
    return out


def best_split(gates, cost_u=COST_U, cost_c=COST_C, topn=1):
    """Exhaustive over all 2^m choices (meet in the middle).  Returns list of (cost, mask) best first;
    bit i of mask = 1 means gate i is UNcontrolled."""
    m = len(gates)
    tabs = [gate_table(g) for g in gates]
    h = m // 2

    def half(lo, hi):
        n = hi - lo
        res = []
        for mask in range(1 << n):
            v = np.arange(16)
            cu = 0
            cc = 0
            for j in range(n):
                g = gates[lo + j]
                if mask >> j & 1:
                    v = tabs[lo + j][v]
                    cu += cost_u[g[0]]
                else:
                    cc += cost_c[g[0]]
            res.append((mask, v, cu + cc))
        return res

    left = half(0, h)
    right = half(h, m)
    # need R o L to fix 0..10: R[L[x]] = x for x<=10  <=>  L[x] = Rinv[x]... use key = L restricted to 0..10 vs R^-1
    from collections import defaultdict
    byk = defaultdict(list)
    for (mk, v, c) in left:
        byk[tuple(v[:11])].append((c, mk))
    out = []
    for (mk, v, c) in right:
        rinv = np.argsort(v)
        key = tuple(rinv[:11])
        for (cl, ml) in byk.get(key, ()):
            out.append((cl + c, ml | (mk << h)))
    out.sort()
    return out[:topn]


def lifted_hl_circuit(gates, mask, rel_phase=None):
    """qiskit circuit on 5 virtual qubits (0..3 label bits, 4 = control).  rel_phase: optional dict i -> 'rccx' etc."""
    from qiskit import QuantumCircuit
    qc = QuantumCircuit(5)
    c = 4
    for i, g in enumerate(gates):
        unc = mask >> i & 1
        if g[0] == "X":
            if unc:
                qc.x(g[1])
            else:
                qc.cx(c, g[1])
        elif g[0] == "CX":
            if unc:
                qc.cx(g[1], g[2])
            else:
                qc.ccx(c, g[1], g[2])
        else:
            if unc:
                qc.ccx(g[1], g[2], g[3])
            else:
                qc.mcx([c, g[1], g[2]], g[3])
    return qc
