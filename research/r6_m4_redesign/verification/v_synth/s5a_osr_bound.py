"""V-synth step 5a: independent recomputation of W1a's 'proved' CZ lower bound (finding F8).

Bound: for a tree layout every CZ crosses exactly one edge cut, a CZ has operator Schmidt rank (OSR) 2 and 1q gates
OSR 1, hence #CZ >= sum_e ceil(log2 OSR_e(U)).  U ranges over all unitaries allowed by SPEC section 2 for c-pi_C:
global phase (irrelevant to OSR) x completion at c=0 (120) x completion at c=1 (120); register assignment (24) with
the control fixed (T5: local 1, path5: local 2).  Own code (vs_lib conventions, batched numpy ranks).
Output: out/osr_bound.json
"""
import itertools, json, math, os, sys, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vs_lib as V

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
CTRL = {"T5": 1, "path5": 2}
EDGE_LIST = {"T5": [(0, 1), (1, 2), (1, 3), (3, 4)], "path5": [(0, 1), (1, 2), (2, 3), (3, 4)]}
COMPS = list(itertools.permutations(range(11, 16)))


def side_of_edge(edges, e):
    adj = {q: set() for q in range(5)}
    for x, y in edges:
        if (x, y) != e:
            adj[x].add(y); adj[y].add(x)
    comp, st = {e[0]}, [e[0]]
    while st:
        z = st.pop()
        for w in adj[z]:
            if w not in comp:
                comp.add(w); st.append(w)
    return frozenset(comp)


def batch_perm_mats(k):
    """(14400, 32, 32) permutation matrices in LOGICAL coordinates: bit 4 = control, bits 0..3 = register label."""
    pi = V.translation(V.mul(k, V.G))
    n = len(COMPS)
    P = np.zeros((n * n, 32, 32), dtype=np.float32)
    idx = 0
    for c0 in COMPS:
        f0 = list(range(11)) + list(c0)
        for c1 in COMPS:
            f1 = pi + list(c1)
            for x in range(16):
                P[idx, f0[x], x] = 1
                P[idx, 16 + f1[x], 16 + x] = 1
            idx += 1
    return P


def ranks_for_side(P, side):
    """OSR across logical qubit set `side` for every matrix in the batch."""
    other = [q for q in range(5) if q not in side]
    T = P.reshape((P.shape[0],) + (2,) * 10)  # axes 1..5 out bits q4..q0, 6..10 in bits q4..q0
    oa = lambda q: 1 + (4 - q)
    ia = lambda q: 6 + (4 - q)
    perm = [0] + [oa(q) for q in side] + [ia(q) for q in side] + [oa(q) for q in other] + [ia(q) for q in other]
    M = np.transpose(T, perm).reshape(P.shape[0], 1 << (2 * len(side)), -1)
    return np.linalg.matrix_rank(M)


def main():
    t0 = time.time()
    cuts = [frozenset(s) for r in (1, 2) for s in itertools.combinations(range(5), r)]
    out = {}
    for k in range(1, 11):
        P = batch_perm_mats(k)
        R = {s: ranks_for_side(P, sorted(s)) for s in cuts}
        res = {}
        for lay in ("T5", "path5"):
            ctrl = CTRL[lay]
            best = None
            for a in itertools.permutations([q for q in range(5) if q != ctrl]):
                log_of = {p: i for i, p in enumerate(a)}
                log_of[ctrl] = 4
                tot = np.zeros(P.shape[0], dtype=int)
                for e in EDGE_LIST[lay]:
                    side = side_of_edge(EDGE_LIST[lay], e)
                    if len(side) > 2:
                        side = frozenset(range(5)) - side
                    ls = frozenset(log_of[p] for p in side)
                    tot += np.ceil(np.log2(R[ls])).astype(int)
                m = int(tot.min())
                if best is None or m < best[0]:
                    best = (m, list(a))
            res[lay] = {"cz_lower_bound": best[0], "at_assignment": best[1]}
        out[f"k{k}"] = res
        print(k, res, round(time.time() - t0, 1), flush=True)
    json.dump({"bound": out, "sec": time.time() - t0}, open(os.path.join(OUT, "osr_bound.json"), "w"), indent=1)
    # compare with W1a
    w = json.load(open("/Users/topamini/code/양자연구/research/r6_m4_redesign/w1a_direct/out/s5_lower_bound.json"))["bound"]
    diff = [(k, lay, out[k][lay]["cz_lower_bound"], w[k][lay]["cz_lower_bound"]) for k in out for lay in ("T5", "path5")
            if out[k][lay]["cz_lower_bound"] != w[k][lay]["cz_lower_bound"]]
    print("differences vs W1a:", diff)


if __name__ == "__main__":
    main()
