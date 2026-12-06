#!/usr/bin/env python3
"""Independent check of R4-11: every X/CX/CCX gate on 4 bits is an even permutation of {0..15}, the generated
group has order 16!/2 (= A_16), and the {13,14,15}-fixed completion of F_13^-1 is odd. Uses sympy (Schreier-Sims).
Run: /Users/topamini/code/양자연구/.venv/bin/python -I v_parity_group.py   (writes v_parity_group.json)"""
import itertools, json, math, pathlib
from sympy.combinatorics import Permutation, PermutationGroup
HERE = pathlib.Path(__file__).resolve().parent
def gmap(g):
    out = []
    for s in range(16):
        t = s
        if g[0] == "X": t ^= 1 << g[1]
        elif g[0] == "CX": t ^= ((s >> g[1]) & 1) << g[2]
        else: t ^= (((s >> g[1]) & 1) & ((s >> g[2]) & 1)) << g[3]
        out.append(t)
    return out
G = [("X", i) for i in range(4)] + [("CX", c, t) for c in range(4) for t in range(4) if c != t] + \
    [("CCX", a, b, t) for t in range(4) for a, b in itertools.combinations([q for q in range(4) if q != t], 2)]
perms = [Permutation(gmap(g)) for g in G]
grp = PermutationGroup(perms)
f13_fixed = [0] + [pow(x, 11, 13) for x in range(1, 13)] + [13, 14, 15]
res = {"n_gates": len(G), "all_even": all(p.is_even for p in perms), "group_order": int(grp.order()),
       "16!/2": math.factorial(16) // 2, "is_alternating": int(grp.order()) == math.factorial(16) // 2,
       "f13_fixed_cycles": Permutation(f13_fixed).cyclic_form, "f13_fixed_is_odd": Permutation(f13_fixed).is_odd,
       "f13_swap13_14_is_even": Permutation([0] + [pow(x, 11, 13) for x in range(1, 13)] + [14, 13, 15]).is_even,
       "f13_swap14_15_is_even": Permutation([0] + [pow(x, 11, 13) for x in range(1, 13)] + [13, 15, 14]).is_even}
(HERE / "v_parity_group.json").write_text(json.dumps(res, indent=1)); print(json.dumps(res, indent=1))
