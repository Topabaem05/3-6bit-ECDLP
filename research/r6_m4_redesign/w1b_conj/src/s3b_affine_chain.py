"""L-merged improvement probe: find core pairs (K_s, K_{s+1}) among the coresearch witnesses whose inter-stage relabeling
R: A_s(E_s(m)) -> E_{s+1}(2m + delta) extends to an AFFINE map of F_2^4 (then R needs only X/CX gates).
Test: the GF(2) affine-dependency kernels of the two 11-point sequences must coincide (hash join on RREF)."""
import json, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import w1b_common as W
lay = sys.argv[1]
cores = json.load(open(os.path.join(W.OUT, f"core_{lay}.json")))
rec = [W.reconstruct_core(g) for g in cores["goals"]]
def enc(c):
    E = [c["S"][0]]
    for _ in range(10): E.append(c["D"][E[-1]])
    return E
def kernel_key(pts):
    # affine dependencies: lambda in GF(2)^11, sum lambda = 0, sum lambda*p = 0 -> rows = [p bits..., 1] per point
    import numpy as np
    M = np.array([[(p >> b) & 1 for b in range(4)] + [1] for p in pts], dtype=np.uint8).T  # 5 x 11
    # nullspace of M over GF(2): RREF
    A = M.copy(); r = 0; piv = []
    for c in range(11):
        k = next((i for i in range(r, 5) if A[i, c]), None)
        if k is None: continue
        A[[r, k]] = A[[k, r]]
        for i in range(5):
            if i != r and A[i, c]: A[i] ^= A[r]
        piv.append(c); r += 1
        if r == 5: break
    free = [c for c in range(11) if c not in piv]
    basis = []
    for f in free:
        v = [0] * 11; v[f] = 1
        for i, c in enumerate(piv):
            v[c] = int(A[i, f])
        basis.append(tuple(v))
    # canonical: RREF of basis rows
    B = [list(b) for b in basis]; out = []; r = 0
    import copy
    rows = B
    for c in range(11):
        k = next((i for i in range(r, len(rows)) if rows[i][c]), None)
        if k is None: continue
        rows[r], rows[k] = rows[k], rows[r]
        for i in range(len(rows)):
            if i != r and rows[i][c]: rows[i] = [x ^ y for x, y in zip(rows[i], rows[r])]
        r += 1
    return tuple(tuple(x) for x in rows)
outk = {}
for i, c in enumerate(rec):
    E = enc(c); O = [c["A"][E[m]] for m in range(11)]
    outk.setdefault(kernel_key(O), []).append(i)
hits = []
for j, c in enumerate(rec):
    E = enc(c)
    for dl in range(11):
        I = [E[(2 * m + dl) % 11] for m in range(11)]
        k = kernel_key(I)
        if k in outk:
            for i in outk[k]:
                hits.append((rec[i]["cost"] + 0, i, j, dl))
print(lay, "affine-extendable (K_s, K_s+1, delta) pairs:", len(hits), "self pairs:", sum(1 for h in hits if h[1] == h[2]))
print(sorted(hits)[:10])
json.dump(hits, open(os.path.join(W.OUT, f"affine_chain_{lay}.json"), "w"))
