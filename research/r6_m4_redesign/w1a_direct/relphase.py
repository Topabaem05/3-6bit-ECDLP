#!/usr/bin/env python3
"""relphase.py - relative-phase replacement of multi-controlled X gates whose phases provably cancel.

High-level circuits are lists of MCT gates on 5 qubits: ("mcx", controls_tuple, target) (qubit 4 = stage control).
Every gate is a permutation, so the circuit maps |x> -> e^{i phi(x)} |s_m(x)>.  Replacing gate i by a relative-phase
variant (qiskit RCCXGate: 3 CZ instead of 6; RC3XGate / its inverse: 6 CZ instead of 14) multiplies by a diagonal
delta_i(s_i(x)) in units of pi/2 (Z4), where s_i(x) is the state before gate i.  Single-qubit S-type rz(k pi/2) gates
(0 CZ) inserted before gate i add k * bit_q(s_i(x)).  The block is exact iff the total phase vector lies in the
Z4-module  L = span{ 1, bit_q(s_i(.)) : q, i }.  We search all variant choices by meet in the middle on canonical
coset representatives (Howell form over Z/4Z) and return the cheapest exact choice with explicit rz corrections.
The final lowered circuit is always re-verified on the full 32x32 unitary (w1a_lib.verify_block).
"""
from __future__ import annotations

import itertools
import math

import numpy as np

NQ = 5
MCX_COST = {0: 0, 1: 1, 2: 6, 3: 14, 4: 36}
RCCX_PAT = {3: 1, 5: 2, 7: 3}                 # local index a + 2b + 4t -> Z4 phase on the INPUT state
RC3X_PAT = {3: 1, 7: 2, 11: 3, 15: 0}         # a + 2b + 4c + 8t
RC3XDG_PAT = {3: 3, 7: 0, 11: 1, 15: 2}


def gate_perm(g):
    _, ctr, t = g
    x = np.arange(1 << NQ)
    fire = np.ones_like(x, dtype=bool)
    for c in ctr:
        fire &= ((x >> c) & 1) == 1
    return np.where(fire, x ^ (1 << t), x)


def variants(g):
    """list of (cost, spec, phase_vector_on_input_states[32])"""
    _, ctr, t = g
    k = len(ctr)
    out = [(MCX_COST[k], ("exact",), np.zeros(32, dtype=np.int64))]
    x = np.arange(32)
    if k == 2:
        for (a, b) in itertools.permutations(ctr):
            loc = ((x >> a) & 1) | (((x >> b) & 1) << 1) | (((x >> t) & 1) << 2)
            ph = np.array([RCCX_PAT.get(int(l), 0) for l in loc], dtype=np.int64)
            out.append((3, ("rccx", a, b, t), ph))
    elif k == 3:
        for (a, b, c) in itertools.permutations(ctr):
            loc = ((x >> a) & 1) | (((x >> b) & 1) << 1) | (((x >> c) & 1) << 2) | (((x >> t) & 1) << 3)
            for nm, pat in (("rc3x", RC3X_PAT), ("rc3xdg", RC3XDG_PAT)):
                ph = np.array([pat.get(int(l), 0) for l in loc], dtype=np.int64)
                out.append((6, (nm, a, b, c, t), ph))
    return out


# ----------------------------------------------------------------------------- Z4 Howell form with tracking
class Z4Module:
    def __init__(self, gens):
        n = gens.shape[1]
        G = gens.shape[0]
        rows = [(gens[j] % 4, np.eye(G, dtype=np.int64)[j]) for j in range(G)]
        piv = []
        for col in range(n):
            odd = [r for r in rows if r[0][col] % 2 == 1]
            if odd:
                p = odd[0]
                rows = [r for r in rows if r is not p]
                inv = 1 if p[0][col] == 1 else 3
                pv, pc = (p[0] * inv) % 4, (p[1] * inv) % 4
                rows = [((r[0] - r[0][col] * pv) % 4, (r[1] - r[0][col] * pc) % 4) for r in rows]
                piv.append((col, 1, pv, pc))
                continue
            two = [r for r in rows if r[0][col] == 2]
            if two:
                p = two[0]
                rows = [r for r in rows if r is not p]
                rows = [(((r[0] - p[0]) % 4, (r[1] - p[1]) % 4) if r[0][col] == 2 else r) for r in rows]
                rows.append(((2 * p[0]) % 4, (2 * p[1]) % 4))
                piv.append((col, 2, p[0], p[1]))
        self.piv = piv
        self.G = G

    def reduce(self, v, track=False):
        v = np.array(v, dtype=np.int64) % 4
        comb = np.zeros(self.G, dtype=np.int64)
        for (col, t, pv, pc) in self.piv:
            e = v[col]
            if e == 0:
                continue
            if t == 1:
                v = (v - e * pv) % 4
                comb = (comb + e * pc) % 4
            elif e >= 2:  # type-2 pivot: canonical residue e mod 2
                f = 1
                v = (v - f * pv) % 4
                comb = (comb + f * pc) % 4
        return (v, comb) if track else v


def analyse(gates, max_combos=20_000):
    """Return dict(best_cost, exact_cost, choice=[variant spec per gate], corrections=[(pos, q, k)])."""
    m = len(gates)
    states = [np.arange(32)]
    for g in gates:
        states.append(gate_perm(g)[states[-1]])
    # free generators: const and bit_q(s_i(x)) for i in 0..m
    gens = [np.ones(32, dtype=np.int64)]
    meta = [None]
    for i in range(m + 1):
        for q in range(NQ):
            gens.append(((states[i] >> q) & 1).astype(np.int64))
            meta.append((i, q))
    Mod = Z4Module(np.array(gens))
    opts = []
    for i, g in enumerate(gates):
        vs = variants(g)
        opts.append([(c, s, ph[states[i]] % 4) for (c, s, ph) in vs])
    # drop variants whose (cost, phase vector) coincide - identical contribution, shrinks the search
    for i in range(m):
        seen, keep = set(), []
        for o in opts[i]:
            key = (o[0], o[2].tobytes())
            if key not in seen:
                seen.add(key)
                keep.append(o)
        opts[i] = keep

    def _worst(op):
        sz = [len(o) for o in op]
        return min(max(int(np.prod(sz[:h])) if h else 1, int(np.prod(sz[h:])) if h < m else 1) for h in range(m + 1))
    # if the meet-in-the-middle would be too large, thin the variant lists (exact first, then the first variants)
    for cap in (7, 5, 3, 2):
        if _worst(opts) <= max_combos:
            break
        opts = [o[:cap] for o in opts]
    exact_cost = sum(o[0][0] for o in opts)
    # split for meet in the middle, balancing the product of option counts
    sizes = [len(o) for o in opts]
    best_split, best_val = 0, None
    for h in range(m + 1):
        a = int(np.prod(sizes[:h])) if h else 1
        b = int(np.prod(sizes[h:])) if h < m else 1
        val = max(a, b)
        if best_val is None or val < best_val:
            best_split, best_val = h, val
    if best_val > max_combos:
        return {"best_cost": exact_cost, "exact_cost": exact_cost, "choice": [("exact",)] * m, "corrections": [],
                "note": f"search skipped ({best_val} combos)"}
    h = best_split
    left = {}
    for combo in itertools.product(*[range(s) for s in sizes[:h]]):
        cost = sum(opts[i][j][0] for i, j in enumerate(combo))
        ph = np.zeros(32, dtype=np.int64)
        for i, j in enumerate(combo):
            ph += opts[i][j][2]
        key = Mod.reduce(ph).tobytes()
        if key not in left or cost < left[key][0]:
            left[key] = (cost, combo, ph % 4)
    best = None
    for combo in itertools.product(*[range(s) for s in sizes[h:]]):
        cost = sum(opts[h + i][j][0] for i, j in enumerate(combo))
        ph = np.zeros(32, dtype=np.int64)
        for i, j in enumerate(combo):
            ph += opts[h + i][j][2]
        key = Mod.reduce(-ph).tobytes()
        if key in left:
            tot = left[key][0] + cost
            if best is None or tot < best[0]:
                best = (tot, left[key][1] + combo, (left[key][2] + ph) % 4)
    tot, combo, ph = best
    # corrections: need ph + sum k_j gen_j == const  ->  -ph in L
    r, comb = Mod.reduce(-ph, track=True)
    assert not r.any()
    corr = []
    for j, k in enumerate(comb):
        if k and meta[j] is not None:
            corr.append((meta[j][0], meta[j][1], int(k)))
    choice = [opts[i][j][1] for i, j in enumerate(combo)]
    return {"best_cost": int(tot), "exact_cost": int(exact_cost), "choice": choice, "corrections": corr}


def build_qiskit(gates, choice=None, corrections=()):
    from qiskit import QuantumCircuit
    from qiskit.circuit.library import RCCXGate, RC3XGate
    qc = QuantumCircuit(NQ)
    corr_at = {}
    for (pos, q, k) in corrections:
        corr_at.setdefault(pos, []).append((q, k))
    m = len(gates)
    for i in range(m + 1):
        for (q, k) in corr_at.get(i, ()):
            qc.rz(k * math.pi / 2, q)
        if i == m:
            break
        _, ctr, t = gates[i]
        ch = choice[i] if choice is not None else ("exact",)
        if ch[0] == "exact":
            if len(ctr) == 0:
                qc.x(t)
            elif len(ctr) == 1:
                qc.cx(ctr[0], t)
            elif len(ctr) == 2:
                qc.ccx(ctr[0], ctr[1], t)
            else:
                qc.mcx(list(ctr), t)
        elif ch[0] == "rccx":
            qc.append(RCCXGate(), [ch[1], ch[2], ch[3]])
        elif ch[0] == "rc3x":
            qc.append(RC3XGate(), [ch[1], ch[2], ch[3], ch[4]])
        elif ch[0] == "rc3xdg":
            qc.append(RC3XGate().inverse(), [ch[1], ch[2], ch[3], ch[4]])
        else:
            raise ValueError(ch)
    return qc


def lift(gates4, mask):
    """4-bit NCT gates (["X",t] / ["CX",c,t] / ["CCX",a,b,t]) + uncontrolled mask -> 5-qubit MCT list (control = 4)."""
    out = []
    for i, g in enumerate(gates4):
        unc = mask >> i & 1
        ctr = tuple(g[1:-1]) if g[0] != "X" else ()
        t = g[-1]
        if not unc:
            ctr = (4,) + ctr
        out.append(("mcx", ctr, t))
    return out


def hl_unitary(qc):
    from qiskit.quantum_info import Operator
    return Operator(qc).data
