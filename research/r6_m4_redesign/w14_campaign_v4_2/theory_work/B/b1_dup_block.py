"""b1_dup_block.py -- THEOREM_v4_2 PART B, item B1: exhaustive check of the duplicate-key blocking lemmas.

For n = 4, 5, 6 every certification vector C in {0..n}^n (0 = not certified) and every bijection sigma (n! of them)
is checked; for n = 10 random pairs (C biased towards duplicates) are checked.  Rule: C'_t = 0 if some t' != t has
C_t' = C_t != 0, else C'_t = C_t.  Checked statements (pointwise, i.e. for every (C, sigma)):
  L1 (only blocks)       C'_t in {0, C_t}; {C'_t != 0, C'_t != sigma(t)} subset of {C_t != 0, C_t != sigma(t)}
  L2 (duplicate => false) every group G_k = C^-1(k) with |G_k| = g >= 2 has <= 1 correct and >= g-1 false
  L3 (removal order)     per group: correct removed <= 1 <= g-1 <= false removed
  L4 (all-correct event) {C = sigma} == {C' = sigma}
  L5 (no duplicate)      C has no duplicate => C' = C
Usage: python -I -B b1_dup_block.py OUT.json
"""
import hashlib
import itertools
import json
import sys
import time

sys.dont_write_bytecode = True
import numpy as np  # noqa: E402


def block(C):
    """C: (m, n) int array -> C' (same shape)."""
    m, n = C.shape
    out = C.copy()
    for k in range(1, int(C.max(initial=0)) + 1):
        eq = (C == k)
        dup = eq.sum(axis=1) >= 2
        out[eq & dup[:, None]] = 0
    return out


def check(C, S):
    """C: (m, n) certification vectors, S: (q, n) bijections.  Returns dict of violation counts."""
    Cp = block(C)
    v = dict(L1_values=0, L1_false_subset=0, L2=0, L3=0, L4=0, L5=0)
    v["L1_values"] = int(np.sum(~((Cp == 0) | (Cp == C))))
    has_dup = np.zeros(C.shape[0], dtype=bool)
    for k in range(1, C.shape[1] + 1):
        has_dup |= (C == k).sum(axis=1) >= 2
    v["L5"] = int(np.sum(~has_dup & np.any(Cp != C, axis=1)))
    stats = dict(pairs=int(C.shape[0] * S.shape[0]), with_duplicate=0, false_removed=0, correct_removed=0,
                 all_correct=0)
    for s in S:
        corr = (C == s[None, :]) & (C != 0)
        fals = (C != s[None, :]) & (C != 0)
        corrp = (Cp == s[None, :]) & (Cp != 0)
        falsp = (Cp != s[None, :]) & (Cp != 0)
        v["L1_false_subset"] += int(np.sum(falsp & ~fals))
        for k in range(1, C.shape[1] + 1):
            g = (C == k)
            gs = g.sum(axis=1)
            dg = gs >= 2
            nc = (corr & g).sum(axis=1)
            nf = (fals & g).sum(axis=1)
            v["L2"] += int(np.sum(dg & ((nc > 1) | (nf < gs - 1))))
            rc = (corr & ~corrp & g).sum(axis=1)
            rf = (fals & ~falsp & g).sum(axis=1)
            v["L3"] += int(np.sum(dg & ~((rc <= 1) & (1 <= gs - 1) & (gs - 1 <= rf))))
        allc = np.all(C == s[None, :], axis=1)
        allcp = np.all(Cp == s[None, :], axis=1)
        v["L4"] += int(np.sum(allc != allcp))
        stats["with_duplicate"] += int(has_dup.sum())
        stats["false_removed"] += int((fals & ~falsp).sum())
        stats["correct_removed"] += int((corr & ~corrp).sum())
        stats["all_correct"] += int(allc.sum())
    return v, stats


def main(out_path):
    t0 = time.time()
    res = {}
    for n in (4, 5, 6):
        S = np.array(list(itertools.permutations(range(1, n + 1))), dtype=np.int16)
        allC = np.array(list(itertools.product(range(n + 1), repeat=n)), dtype=np.int16)
        tot_v = None
        tot_s = None
        for i in range(0, allC.shape[0], 20000):
            v, s = check(allC[i:i + 20000], S)
            tot_v = v if tot_v is None else {k: tot_v[k] + v[k] for k in v}
            tot_s = s if tot_s is None else {k: tot_s[k] + s[k] for k in s}
        res[f"n={n}_exhaustive"] = dict(n_C=int(allC.shape[0]), n_sigma=int(S.shape[0]), violations=tot_v,
                                        stats=tot_s, ok=all(x == 0 for x in tot_v.values()))
    # n = 10 random pairs, C biased to duplicates: each entry 0 w.p. .2, key 1 w.p. .3, uniform key otherwise
    rng = np.random.default_rng(int.from_bytes(hashlib.sha256(b"B1|n10").digest()[:8], "little"))
    n = 10
    m = 20000
    u = rng.random((m, n))
    C = np.where(u < 0.2, 0, np.where(u < 0.5, 1, rng.integers(1, n + 1, size=(m, n)))).astype(np.int16)
    S = np.array([rng.permutation(np.arange(1, n + 1)) for _ in range(20)], dtype=np.int16)
    v, s = check(C, S)
    res["n=10_random"] = dict(n_C=m, n_sigma=int(S.shape[0]), violations=v, stats=s,
                              ok=all(x == 0 for x in v.values()))
    res["all_ok"] = all(r["ok"] for r in res.values() if isinstance(r, dict))
    res["sec"] = round(time.time() - t0, 1)
    with open(out_path, "w") as f:
        json.dump(res, f, indent=1)
    for k, r in res.items():
        if isinstance(r, dict):
            print(k, "ok", r["ok"], r["violations"], r["stats"])
    print("ALL", res["all_ok"], "sec", res["sec"])


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "out/b1_dup_block.json")
