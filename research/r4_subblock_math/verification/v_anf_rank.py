#!/usr/bin/env python3
"""Independent check of R4-06/R4-10 rank numbers: non-affine ANF rank of F_11^-1 and F_13^-1 over all bijective
don't-care completions (own Moebius transform + GF(2) rank via integer bit-vectors), plus a randomized test of
the lemma 'k CCX => non-affine rank <= k' on random X/CX/CCX circuits.
Run: /Users/topamini/code/양자연구/.venv/bin/python -I v_anf_rank.py   (writes v_anf_rank.json)"""
import itertools, json, pathlib, random
HERE = pathlib.Path(__file__).resolve().parent
def anf(tt):            # tt: list of 16 bits -> ANF coefficient list
    a = tt[:]
    for i in range(4):
        for s in range(16):
            if s >> i & 1: a[s] ^= a[s ^ (1 << i)]
    return a
def nonaffine_rank(perm):
    vecs = []
    for j in range(4):
        a = anf([(perm[x] >> j) & 1 for x in range(16)])
        v = sum(1 << m for m in range(16) if a[m] and bin(m).count("1") >= 2)
        vecs.append(v)
    basis = []                                  # GF(2) elimination on ints
    for v in vecs:
        for b in basis:
            v = min(v, v ^ b)
        if v: basis.append(v)
    return len(basis)
def comps(p):
    base = [0] + [pow(x, p - 2, p) for x in range(1, p)]
    return [base + list(c) for c in itertools.permutations(range(p, 16))]
res = {}
for p in (11, 13):
    ranks = [nonaffine_rank(t) for t in comps(p)]
    res[f"F{p}"] = {"n_completions": len(ranks), "min_rank": min(ranks),
                    "hist": {str(k): ranks.count(k) for k in sorted(set(ranks))}}
random.seed(20261207)
viol = 0
for _ in range(20000):
    perm = list(range(16)); k = 0
    for _ in range(random.randint(1, 14)):
        t = random.choice(["X", "CX", "CCX"])
        q = random.sample(range(4), 3)
        if t == "CCX": k += 1
        new = []
        for s in perm:
            if t == "X": s ^= 1 << q[0]
            elif t == "CX": s ^= ((s >> q[0]) & 1) << q[1]
            else: s ^= (((s >> q[0]) & 1) & ((s >> q[1]) & 1)) << q[2]
            new.append(s)
        perm = new
    viol += nonaffine_rank(perm) > k
res["lemma_random_test_20000_violations"] = viol
(HERE / "v_anf_rank.json").write_text(json.dumps(res, indent=1)); print(json.dumps(res, indent=1))
