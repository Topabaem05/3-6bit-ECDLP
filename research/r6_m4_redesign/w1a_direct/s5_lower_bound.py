#!/usr/bin/env python3
"""s5_lower_bound.py - a PROVED (but weak) lower bound on the CZ count of any block for c-pi_C on T5 / path5.

Both layouts are trees, so every edge e splits the 5 qubits into two sides and only CZs on e cross that cut.
A CZ has operator Schmidt rank 2, single-qubit gates rank 1, so  #CZ(e) >= ceil(log2 OSR_e(U))  and
#CZ >= sum_e ceil(log2 OSR_e(U)).  The block unitary U is fixed by the spec up to (i) the global phase (rank-neutral),
(ii) the completion of labels 11..15 for c = 0 and for c = 1 (120 x 120 choices) and (iii) the register-bit -> qubit
assignment (24).  We take the minimum over all of them.  Native gates other than CZ are single-qubit, so the bound
holds for every circuit over {rz, sx, x, cz} on the layout."""
import itertools, json, math, os, sys, time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from w1a_lib import *  # noqa


def osr(P, side):
    """operator Schmidt rank of the 32x32 permutation matrix P (logical qubits 0..4, little endian) across side|rest."""
    other = [q for q in range(5) if q not in side]
    T = P.reshape([2] * 10)  # axes: out q4..q0, in q4..q0  (C order, little endian -> axis 4-q)
    out_ax = lambda q: 4 - q
    in_ax = lambda q: 9 - q
    A = [out_ax(q) for q in side] + [in_ax(q) for q in side]
    B = [out_ax(q) for q in other] + [in_ax(q) for q in other]
    M = np.transpose(T, A + B).reshape(1 << (2 * len(side)), -1)
    return int(np.linalg.matrix_rank(M))


def main():
    t0 = time.time()
    cuts = []
    for r in (1, 2):
        for side in itertools.combinations(range(5), r):
            cuts.append(side)
    out = {}
    for k in range(1, 6):  # k and 11-k: U_{-C} = U_C^dagger has the same operator Schmidt ranks (completions map bijectively)
        pu = pi_used(kG(k))
        best_by_cut = {}
        rows = []
        for c0 in COMPLETIONS:
            for c1 in COMPLETIONS:
                f0 = list(range(11)) + list(c0)
                f1 = pu + list(c1)
                P = np.zeros((32, 32))
                for x in range(16):
                    P[f0[x], x] = 1
                    P[16 + f1[x], 16 + x] = 1
                rows.append({side: osr(P, side) for side in cuts})
            if k > 1:
                pass
        # layout bound: logical register bit i on physical assign[i], control (logical 4) on layout control
        res = {}
        for layout in ("T5", "path5"):
            L = LAYOUTS[layout]
            ctrl = L["control"]
            best = None
            for a in assignments(layout):
                log_of_phys = {p: i for i, p in enumerate(a)}
                log_of_phys[ctrl] = 4
                # edge cut sides: remove edge, take component containing smaller side
                ecuts = []
                for (u, v) in L["edges"]:
                    adj = {q: set() for q in range(5)}
                    for (x, y) in L["edges"]:
                        if (x, y) != (u, v):
                            adj[x].add(y)
                            adj[y].add(x)
                    comp, st = {u}, [u]
                    while st:
                        z = st.pop()
                        for w in adj[z]:
                            if w not in comp:
                                comp.add(w)
                                st.append(w)
                    side = comp if len(comp) <= 2 else set(range(5)) - comp
                    ecuts.append(tuple(sorted(log_of_phys[p] for p in side)))
                for row in rows:
                    s = sum(math.ceil(math.log2(row[c])) for c in ecuts)
                    if best is None or s < best[0]:
                        best = (s, a, [row[c] for c in ecuts])
            res[layout] = {"cz_lower_bound": best[0], "assign": best[1], "edge_osr": best[2]}
        out[f"k{k}"] = res
        out[f"k{11 - k}"] = dict(res, note=f"same as k{k} (inverse block)")
        print(k, res, round(time.time() - t0, 1), flush=True)
    json.dump({"bound": out, "method": "sum over tree edges of ceil(log2 operator-Schmidt-rank), min over 120x120 completions and 24 assignments",
               "sec": time.time() - t0}, open(os.path.join(HERE, "out/s5_lower_bound.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
