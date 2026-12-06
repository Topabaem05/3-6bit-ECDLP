"""V-synth step 5d: independent check of W1b finding F2 (CCZ in the CNOT+phase class).

CCZ = exp(i*pi*x0x1x2); its phase polynomial has all 7 nonzero parities with coefficient +-pi/4, so a CNOT+diagonal
circuit realises CCZ iff every nonzero parity appears on some wire at some time and the final linear map is the
identity (or, if a final qubit permutation is allowed, a permutation matrix).  BFS over (wire parities, covered set)."""
import json, os
from collections import deque


def bfs(edges, allow_perm):
    start = ((1, 2, 4), frozenset({1, 2, 4}))
    dist = {start: 0}
    dq = deque([start])
    perms = {(1, 2, 4), (1, 4, 2), (2, 1, 4), (2, 4, 1), (4, 1, 2), (4, 2, 1)}
    while dq:
        s = dq.popleft()
        w, cov = s
        if len(cov) == 7 and (w == (1, 2, 4) or (allow_perm and w in perms)):
            return dist[s]
        for c, t in edges:
            w2 = list(w)
            w2[t] ^= w[c]
            n = (tuple(w2), cov | {w2[t]})
            if n not in dist:
                dist[n] = dist[s] + 1
                dq.append(n)
    return None


line = [(0, 1), (1, 0), (1, 2), (2, 1)]
tri = line + [(0, 2), (2, 0)]
res = {"line_identity": bfs(line, False), "line_perm_allowed": bfs(line, True),
       "triangle_identity": bfs(tri, False), "triangle_perm_allowed": bfs(tri, True)}
print(res)
json.dump(res, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "ccz_phasepoly.json"), "w"), indent=1)
