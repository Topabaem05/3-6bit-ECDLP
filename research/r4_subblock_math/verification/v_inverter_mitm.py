#!/usr/bin/env python3
"""Independent check (different code path from bfs4_exact.cpp / m3_exact_synthesis_sat.py) of the
R4 claims about minimal X/CX/CCX circuits for the 4-bit F_11^-1 and F_13^-1 inverters.

Method: numpy BFS of the ball of radius 5 in the Cayley graph of <X, CX, CCX> on 4 bits (28 gates),
then meet-in-the-middle:
  d(T) <= 10  <=>  exists A in B5 with A∘T in B5            (exact distance = min |A| + |A∘T|)
  d(T) <= 11  <=>  exists A in B5, g gate with g∘A∘T in B5
Gate convention = package pillar1: bit i of the state integer is wire i; ("CX",c,t): s ^= ((s>>c)&1)<<t.
A permutation is stored as perm[x] = output state for input x. Applying gate g after perm π: g[π].
Only the care inputs are fixed; every bijective completion of the don't-care inputs is enumerated.

Run: /Users/topamini/code/양자연구/.venv/bin/python -I v_inverter_mitm.py   (writes v_inverter_mitm.json)
"""
from __future__ import annotations
import itertools, json, pathlib, time
import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
N = 16
SHIFTS = (np.arange(16, dtype=np.uint64) * np.uint64(4))


def gate_map(g):
    out = np.empty(16, dtype=np.uint8)
    for s in range(16):
        t = s
        if g[0] == "X":
            t ^= 1 << g[1]
        elif g[0] == "CX":
            t ^= ((s >> g[1]) & 1) << g[2]
        elif g[0] == "CCX":
            t ^= (((s >> g[1]) & 1) & ((s >> g[2]) & 1)) << g[3]
        out[s] = t
    return out


GATES = [("X", i) for i in range(4)]
GATES += [("CX", c, t) for c in range(4) for t in range(4) if c != t]
GATES += [("CCX", a, b, t) for t in range(4) for a, b in itertools.combinations([q for q in range(4) if q != t], 2)]
assert len(GATES) == 28
GMAPS = np.stack([gate_map(g) for g in GATES])


def pack(arr: np.ndarray) -> np.ndarray:
    a = arr.astype(np.uint64)
    return np.bitwise_or.reduce(a << SHIFTS, axis=1)


def run_circuit(gates):
    perm = np.arange(16, dtype=np.uint8)
    for g in gates:
        perm = gate_map(g)[perm]
    return perm


def build_ball(R=5):
    ident = np.arange(16, dtype=np.uint8)[None, :]
    layers = [ident]
    seen = pack(ident)
    for r in range(1, R + 1):
        fr = layers[-1]
        cand = GMAPS[:, fr].reshape(-1, 16)          # g[π] for every gate g and frontier π
        keys = pack(cand)
        keys, idx = np.unique(keys, return_index=True)
        cand = cand[idx]
        mask = ~np.isin(keys, seen, assume_unique=True)
        new = cand[mask]
        layers.append(new)
        seen = np.union1d(seen, keys[mask])
    return layers


def sign(perm):
    seen = [False] * len(perm); sw = 0
    for i in range(len(perm)):
        if not seen[i]:
            c, L = i, 0
            while not seen[c]:
                seen[c] = True; c = perm[c]; L += 1
            sw += L - 1
    return 1 if sw % 2 == 0 else -1


def targets(p):
    base = [0] + [pow(x, p - 2, p) for x in range(1, p)]
    dc = list(range(p, 16))
    out = []
    for comp in itertools.permutations(dc):
        t = base + list(comp)
        out.append(np.array(t, dtype=np.uint8))
    return out


def implements(perm, p):
    return int(perm[0]) == 0 and all((x * int(perm[x])) % p == 1 for x in range(1, p))


def main():
    t0 = time.time()
    layers = build_ball(5)
    sizes = [len(L) for L in layers]
    ball = np.concatenate(layers)
    dist = np.concatenate([np.full(len(L), r, dtype=np.int8) for r, L in enumerate(layers)])
    keys = pack(ball)
    order = np.argsort(keys)
    skeys, sdist = keys[order], dist[order]
    t_ball = time.time() - t0

    def lookup(cands):
        k = pack(cands)
        pos = np.searchsorted(skeys, k)
        pos[pos >= len(skeys)] = 0
        hit = skeys[pos] == k
        return hit, np.where(hit, sdist[pos], 99)

    res = {"ball_layer_sizes_0_5": sizes, "ball_build_sec": round(t_ball, 1)}

    for p in (11, 13):
        rows = []
        for T in targets(p):
            s = sign(T.tolist())
            # d <= 10 : A in B5, A∘T in B5 ; A∘T = A[:, T]
            AT = ball[:, T]
            hit, d2 = lookup(AT)
            if hit.any():
                d = int((dist[hit].astype(int) + d2[hit].astype(int)).min())
            else:
                d = None
            rows.append({"completion": T[p:].tolist(), "sign": s, "dist_le10": d})
        res[f"F{p}"] = rows

    # distance-11 test for F13 even completions lacking a <=10 solution
    f13_11 = []
    for row in res["F13"]:
        if row["sign"] != 1 or row["dist_le10"] is not None:
            continue
        T = np.array([0] + [pow(x, 11, 13) for x in range(1, 13)] + row["completion"], dtype=np.uint8)
        AT = ball[:, T]
        found = False
        for gi in range(28):
            hit, _ = lookup(GMAPS[gi][AT])
            if hit.any():
                found = True; break
        f13_11.append({"completion": row["completion"], "dist_le11": found})
    res["F13_dist11_check"] = f13_11

    # summaries
    for p in (11, 13):
        rows = res[f"F{p}"]
        hist = {}
        for r in rows:
            if r["sign"] == 1:
                k = r["dist_le10"] if r["dist_le10"] is not None else ">10"
                hist[str(k)] = hist.get(str(k), 0) + 1
        res[f"F{p}_even_hist_le10"] = hist
        res[f"F{p}_odd_with_solution_le10"] = sum(1 for r in rows if r["sign"] == -1 and r["dist_le10"] is not None)
        res[f"F{p}_n_even"] = sum(1 for r in rows if r["sign"] == 1)

    # witnesses and package circuits
    W10 = [("CX",1,0),("CX",1,3),("CX",2,1),("CCX",1,2,3),("CX",3,2),("CCX",0,3,1),("CCX",1,2,3),("CX",2,1),("CX",1,3),("CX",1,0)]
    W11 = [("CX",1,0),("CX",3,2),("CX",1,3),("CCX",0,2,1),("CCX",1,3,2),("CX",2,0),("CCX",0,2,3),("CX",1,3),("CCX",2,3,1),("CCX",1,2,0),("CX",3,2)]
    PKG = {
        "F11_INV_12G": (11, [("X",1),("X",2),("CCX",1,2,3),("CX",0,1),("X",3),("CCX",1,3,0),("CX",3,2),("CX",0,1),("CCX",1,2,3),("X",1),("X",2),("X",3)]),
        "F13_INV_4CCX_17G": (13, [("CX",0,2),("CX",0,3),("CX",1,0),("X",3),("CCX",2,3,1),("CX",3,0),("CCX",0,1,2),("CX",2,1),("X",3),("CCX",1,3,0),("CX",1,3),("X",3),("CCX",2,3,1),("CX",0,2),("CX",2,3),("X",0),("X",2)]),
        "F13_INV_16G_html": (13, [("X",0),("X",3),("CCX",3,0,2),("X",0),("CX",1,0),("CX",0,3),("X",2),("CCX",3,2,1),("X",3),("CCX",2,1,3),("CCX",3,0,2),("X",1),("CCX",2,1,0),("X",1),("CX",0,3),("CX",3,2)]),
        "R4_witness_F11_10G": (11, W10),
        "R4_witness_F13_11G": (13, W11),
    }
    circ = {}
    for name, (p, g) in PKG.items():
        perm = run_circuit(g)
        circ[name] = {"p": p, "n_gates": len(g), "implements": implements(perm, p),
                      "completion": perm[p:].tolist(),
                      "counts": {k: sum(1 for x in g if x[0] == k) for k in ("X", "CX", "CCX")}}
    res["circuits"] = circ
    res["total_sec"] = round(time.time() - t0, 1)
    (HERE / "v_inverter_mitm.json").write_text(json.dumps(res, indent=1))
    print(json.dumps({k: v for k, v in res.items() if k not in ("F11", "F13")}, indent=1))


if __name__ == "__main__":
    main()
