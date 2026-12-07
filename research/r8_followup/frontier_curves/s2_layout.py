"""s2_layout.py -- FR-C step 2: register sizes and layouts.
Label bits L = ceil(log2 r) (labels 0..r-1; equals ceil(log2(r+1)) for every r in the set), qubits = L + 1.
Enumerates ALL connected 5- and 6-qubit subgraphs of an IBM-style heavy-hex lattice (qiskit CouplingMap.from_heavy_hex,
distance 7 and 9; the bulk local structure is the one of Heron r2 devices) and classifies them up to isomorphism.
For each shape: degree sequence, whether it is a tree, the best control position (min sum of distances to the
register qubits, then max degree) and the distance profile.  Also checks that the R6 layouts T5 and path5 occur.

Output: out/s2_layout.json
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s2_layout.py
"""
import json
import math
import os
import sys
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fc_lib as F  # noqa: E402

RSET = [11, 13, 17, 19, 23, 29, 31]


def dist_matrix(n, E):
    adj = [[] for _ in range(n)]
    for a, b in E:
        adj[a].append(b)
        adj[b].append(a)
    D = [[math.inf] * n for _ in range(n)]
    for s in range(n):
        D[s][s] = 0
        q = [s]
        while q:
            nq = []
            for v in q:
                for w in adj[v]:
                    if D[s][w] == math.inf:
                        D[s][w] = D[s][v] + 1
                        nq.append(w)
            q = nq
    return D, adj


def shape_info(E, n):
    D, adj = dist_matrix(n, E)
    deg = [len(adj[v]) for v in range(n)]
    best = None
    for c in range(n):
        s = sum(D[c][v] for v in range(n) if v != c)
        key = (s, -deg[c])
        if best is None or key < best[0]:
            best = (key, c, sorted(D[c][v] for v in range(n) if v != c))
    return dict(n=n, edges=E, degree_sequence=sorted(deg, reverse=True), n_edges=len(E), tree=(len(E) == n - 1),
                best_control=best[1], control_degree=deg[best[1]], control_distance_profile=best[2],
                control_sum_dist=best[0][0])


def name_tree(info):
    ds = info["degree_sequence"]
    n = info["n"]
    if max(ds) <= 2:
        return f"path{n}"
    return None


def main():
    out = dict(label_bits={}, lattices={}, shapes={})
    for r in RSET:
        L = math.ceil(math.log2(r))
        out["label_bits"][str(r)] = dict(L=L, L_formula_task=math.ceil(math.log2(r + 1)), qubits=L + 1,
                                         unused_labels=(1 << L) - r, stages_ceil_log2_r=math.ceil(math.log2(r)))
    for dist in (7, 9):
        nv, E = F.heavy_hex_edges(dist)
        degs = Counter()
        adjc = defaultdict(int)
        for a, b in E:
            adjc[a] += 1
            adjc[b] += 1
        degs = Counter(adjc.values())
        lat = dict(n_qubits=nv, n_edges=len(E), degree_histogram={str(k): v for k, v in sorted(degs.items())})
        for k in (5, 6, 7):
            subs, adj = F.connected_subsets(nv, E, k)
            cls = Counter()
            rep = {}
            for S in subs:
                c, is_tree = F.tree_canon(S, adj)
                cls[c] += 1
                if c not in rep:
                    rep[c] = F.induced(S, adj)
            shapes = []
            for c, cnt in sorted(cls.items(), key=lambda t: -t[1]):
                info = shape_info(rep[c], k)
                info.update(canon=c, count_on_lattice=cnt)
                shapes.append(info)
            lat[f"k{k}"] = dict(n_connected_subsets=len(subs), n_shapes=len(shapes), shapes=shapes)
        out["lattices"][f"heavy_hex_d{dist}"] = lat
    # which shapes; names
    sh5 = out["lattices"]["heavy_hex_d9"]["k5"]["shapes"]
    sh6 = out["lattices"]["heavy_hex_d9"]["k6"]["shapes"]
    T5 = [(0, 1), (1, 2), (1, 3), (3, 4)]
    path5 = [(0, 1), (1, 2), (2, 3), (3, 4)]
    adjT5 = [[] for _ in range(5)]
    for a, b in T5:
        adjT5[a].append(b)
        adjT5[b].append(a)
    adjP5 = [[] for _ in range(5)]
    for a, b in path5:
        adjP5[a].append(b)
        adjP5[b].append(a)
    cT5 = F.tree_canon(range(5), adjT5)[0]
    cP5 = F.tree_canon(range(5), adjP5)[0]
    out["shapes"]["T5_found"] = any(s["canon"] == cT5 for s in sh5)
    out["shapes"]["path5_found"] = any(s["canon"] == cP5 for s in sh5)
    # all trees on 6 vertices with max degree <= 3 (for comparison): enumerate via Pruefer codes
    import itertools
    allc = set()
    for code in itertools.product(range(6), repeat=4):
        deg = [1] * 6
        for c in code:
            deg[c] += 1
        if max(deg) > 3:
            continue
        # decode
        dg = deg[:]
        E = []
        cd = list(code)
        for c in cd:
            leaf = min(v for v in range(6) if dg[v] == 1)
            E.append((leaf, c))
            dg[leaf] -= 1
            dg[c] -= 1
        u, w = [v for v in range(6) if dg[v] == 1]
        E.append((u, w))
        adj = [[] for _ in range(6)]
        for a, b in E:
            adj[a].append(b)
            adj[b].append(a)
        allc.add(F.tree_canon(range(6), adj)[0])
    out["shapes"]["trees6_maxdeg3_total"] = len(allc)
    out["shapes"]["trees6_maxdeg3_on_heavy_hex"] = sum(1 for c in allc if any(s["canon"] == c for s in sh6))
    out["shapes"]["trees6_maxdeg3_missing"] = [c for c in sorted(allc) if not any(s["canon"] == c for s in sh6)]
    with open(os.path.join(HERE, "out", "s2_layout.json"), "w") as fh:
        json.dump(out, fh, indent=1)
    for k in (5, 6):
        print(f"k={k}:")
        for s in out["lattices"]["heavy_hex_d9"][f"k{k}"]["shapes"]:
            print("  deg", s["degree_sequence"], "edges", s["edges"], "ctrl", s["best_control"], "ctrl-deg",
                  s["control_degree"], "dist", s["control_distance_profile"], "count", s["count_on_lattice"])
    print("T5 found", out["shapes"]["T5_found"], "path5 found", out["shapes"]["path5_found"])
    print("trees6 maxdeg3 total", out["shapes"]["trees6_maxdeg3_total"], "on heavy hex",
          out["shapes"]["trees6_maxdeg3_on_heavy_hex"], "missing", out["shapes"]["trees6_maxdeg3_missing"])
    for d in ("heavy_hex_d7", "heavy_hex_d9"):
        print(d, out["lattices"][d]["n_qubits"], out["lattices"][d]["degree_histogram"],
              {k: out["lattices"][d][k]["n_shapes"] for k in ("k5", "k6", "k7")})


if __name__ == "__main__":
    main()
