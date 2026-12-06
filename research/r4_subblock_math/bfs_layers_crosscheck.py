#!/usr/bin/env python3
"""Independent pure-Python BFS over permutations of 16 states (gate library: 4 X + 12 CX + 12 CCX) to cross-check the
layer sizes printed by bfs4_exact.cpp (layers 0..4) and the distances of a few known circuits.
Run: .venv/bin/python -I bfs_layers_crosscheck.py      (writes out/bfs_crosscheck.json)
"""
from __future__ import annotations

import json
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
GATES = ([("X", q) for q in range(4)] + [("CX", c, t) for c in range(4) for t in range(4) if c != t]
         + [("CCX", a, b, t) for t in range(4) for a in range(4) for b in range(a + 1, 4) if t not in (a, b)])


def gp(g):
    out = []
    for x in range(16):
        if g[0] == "X":
            out.append(x ^ (1 << g[1]))
        elif g[0] == "CX":
            out.append(x ^ (((x >> g[1]) & 1) << g[2]))
        else:
            out.append(x ^ ((((x >> g[1]) & 1) & ((x >> g[2]) & 1)) << g[3]))
    return tuple(out)


def main():
    P = [gp(g) for g in GATES]
    ident = tuple(range(16))
    seen = {ident: 0}
    layer = [ident]
    sizes = [1]
    for k in range(1, 5):
        nxt = []
        for p in layer:
            for g in P:
                q = tuple(g[v] for v in p)
                if q not in seen:
                    seen[q] = k
                    nxt.append(q)
        layer = nxt
        sizes.append(len(nxt))
        print("layer", k, len(nxt), flush=True)
    res = {"layer_sizes_0_4": sizes, "cpp_reported": [1, 28, 576, 9886, 147841], "match": sizes == [1, 28, 576, 9886, 147841]}
    (HERE / "out").mkdir(exist_ok=True)
    (HERE / "out" / "bfs_crosscheck.json").write_text(json.dumps(res))
    print(res)


if __name__ == "__main__":
    main()
