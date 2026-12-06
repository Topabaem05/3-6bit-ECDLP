"""V-synth step 5e: W1b claim 'long-range CX over a path of length L with dirty middle qubits costs 4(L-1) CZ,
minimal among CNOT-only (linear reversible) circuits'.  Vectorised BFS over GL(n,2), n = L+1, nearest-neighbour
CNOTs on a path; target = identity with row(end) ^= row(start)."""
import json, os
import numpy as np


def bfs(n):
    bits = n * n
    vis = np.full(1 << bits, 255, dtype=np.uint8)
    start = sum((1 << i) << (n * i) for i in range(n))
    tgt = start ^ (1 << 0) << (n * (n - 1))  # wire n-1 gets x0 added: CX(0 -> n-1)
    vis[start] = 0
    fr = np.array([start], dtype=np.int64)
    edges = [(i, i + 1) for i in range(n - 1)] + [(i + 1, i) for i in range(n - 1)]
    mask = (1 << n) - 1
    d = 0
    while fr.size:
        if vis[tgt] != 255:
            return int(vis[tgt])
        d += 1
        nxt = []
        for c, t in edges:
            s2 = fr ^ (((fr >> (n * c)) & mask) << (n * t))
            new = s2[vis[s2] == 255]
            new = np.unique(new)
            vis[new] = d
            nxt.append(new)
        fr = np.unique(np.concatenate(nxt))
    return None


res = {f"L={n - 1}": bfs(n) for n in (3, 4, 5)}
print(res)
json.dump(res, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "longrange_cx.json"), "w"), indent=1)
