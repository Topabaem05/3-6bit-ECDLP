"""pb2_dup.py -- independent pointwise check of the rule (a) lemmas B1.1-B1.5 and corollary B2.2 of THEOREM_v4_2.md.

Own implementation of rule (a) (no project module imported).  Exhaustive over all C in {0..n}^n and all sigma in S_n for
n = 4, 5, 6 (Rep taken as true: it is common to both events); corollary B2.2 exhaustive for n = 10 with sigma = identity
(WLOG: rule (a), M and G_c are equivariant under a common relabelling of keys), plus a random n = 10 cross-check with a
uniform sigma.  Usage: python -I -B pb2_dup.py out/pb2_dup.json
"""
import hashlib
import itertools
import json
import math
import sys
import time
from fractions import Fraction

import numpy as np


def rng_for(tag):
    return np.random.default_rng(int.from_bytes(hashlib.sha256(tag.encode()).digest()[:8], "little"))


def block_vec(C):
    """C: (..., n) int array, 0 = none.  Returns C' with every key of multiplicity >= 2 zeroed (rule (a), (B1.1))."""
    n = C.shape[-1]
    out = C.copy()
    for k in range(1, n + 1):
        mult = (C == k).sum(axis=-1, keepdims=True)
        out = np.where((C == k) & (mult >= 2), 0, out)
    return out


def lemma_check(n):
    perms = np.array(list(itertools.permutations(range(1, n + 1))), dtype=np.int16)      # (n!, n)
    S = perms.shape[0]
    viol = {k: 0 for k in ("B1.4", "B1.5", "B1.6", "B1.8", "B1.9", "B1.10", "B1.11")}
    pairs = 0
    for Ct in itertools.product(range(n + 1), repeat=n):
        C = np.array(Ct, dtype=np.int16)
        Cp = block_vec(C[None, :])[0]
        pairs += S
        # (B1.5)
        if not np.all((Cp == 0) | (Cp == C)):
            viol["B1.5"] += S
        mult = np.array([(C == k).sum() for k in range(1, n + 1)])
        dup = bool((mult >= 2).any())
        # (B1.9)
        if not dup and not np.array_equal(Cp, C):
            viol["B1.9"] += S
        FC = (C[None, :] != 0) & (C[None, :] != perms)                                     # (S, n)
        FCp = (Cp[None, :] != 0) & (Cp[None, :] != perms)
        viol["B1.6"] += int((FCp & ~FC).any(axis=1).sum())
        A = (C[None, :] == perms).all(axis=1)
        Ap = (Cp[None, :] == perms).all(axis=1)
        viol["B1.8"] += int((A != Ap).sum())
        if dup:
            viol["B1.11"] += int((~FC.any(axis=1)).sum())
        for k in range(1, n + 1):
            g = int(mult[k - 1])
            if g < 2:
                continue
            grp = C == k
            ncorr = (grp[None, :] & (perms == k)).sum(axis=1)
            nfalse = (grp[None, :] & (perms != k)).sum(axis=1)
            # (B1.4)
            viol["B1.4"] += int(((ncorr > 1) | (nfalse < g - 1)).sum())
            # (B1.10): removed correct <= 1 <= g-1 <= removed false (rule (a) removes the whole group)
            removed = grp & (Cp == 0)
            rc = (removed[None, :] & (perms == k)).sum(axis=1)
            rf = (removed[None, :] & (perms != k)).sum(axis=1)
            viol["B1.10"] += int(((rc > 1) | (rf < g - 1) | (removed.sum() != g)).sum())
    return pairs, viol


def p_distinct(r, M):
    """p for post-block c with r distinct certified keys and M correct: tail of (B2.11), exact."""
    tail = 0
    for h in range(M, r + 1):
        tail += math.comb(r, h) * sum((-1) ** i * math.comb(r - h, i) * math.factorial(10 - h - i) for i in range(r - h + 1))
    return Fraction(tail, math.factorial(10))


def cor_b22_exhaustive():
    n = 10
    sig = list(range(1, n + 1))
    nvec = nJ = nJD = 0
    viol = []
    for ncorr in (10, 9, 8):
        for pos in itertools.combinations(range(n), n - ncorr):
            choices = [[v for v in range(0, n + 1) if v != sig[t]] for t in pos]
            for vals in itertools.product(*choices):
                C = sig[:]
                for t, v in zip(pos, vals):
                    C[t] = v
                nvec += 1
                Ca = np.array(C)
                Cp = block_vec(Ca[None, :])[0]
                r = int((Cp != 0).sum())
                M = int(((Cp != 0) & (Cp == np.array(sig))).sum())
                Fp = r - M
                p = p_distinct(r, M)
                J = p <= Fraction(1, 10 ** 6)
                if J != (Fp == 0 and r >= 8):
                    viol.append(("B2.19", C))
                mult = {k: C.count(k) for k in range(1, n + 1)}
                groups = [k for k, g in mult.items() if g >= 2]
                dup = bool(groups)
                if J:
                    nJ += 1
                if J and dup:
                    nJD += 1
                    blocked = [t for t in range(n) if Cp[t] == 0 and C[t] != 0]
                    rf = sum(1 for t in blocked if C[t] != sig[t])
                    rc = sum(1 for t in blocked if C[t] == sig[t])
                    ok = (r == 8 and len(groups) == 1 and mult[groups[0]] == 2 and rf == 1 and rc == 1
                          and p == Fraction(2, math.factorial(10)))
                    if not ok:
                        viol.append(("B2.23", C))
    return dict(n_vectors=nvec, n_J=nJ, n_J_and_DUP=nJD, violations=viol[:10], n_violations=len(viol))


def cor_b22_random(npairs, tag):
    rng = rng_for(tag)
    n = 10
    nJ = nJD = 0
    viol = 0
    for _ in range(npairs):
        sig = rng.permutation(n) + 1
        # biased towards J: start from sigma, corrupt 0-3 coordinates, with duplicates likely
        C = sig.copy()
        k = rng.integers(0, 4)
        for t in rng.choice(n, size=k, replace=False):
            u = rng.random()
            C[t] = 0 if u < 0.3 else (sig[rng.integers(0, n)] if u < 0.8 else rng.integers(1, n + 1))
        Cp = block_vec(C[None, :])[0]
        r = int((Cp != 0).sum())
        M = int(((Cp != 0) & (Cp == sig)).sum())
        p = p_distinct(r, M)
        J = p <= Fraction(1, 10 ** 6)
        if J != (r - M == 0 and r >= 8):
            viol += 1
        dup = any((C == kk).sum() >= 2 for kk in range(1, n + 1))
        nJ += J
        if J and dup:
            nJD += 1
            groups = [kk for kk in range(1, n + 1) if (C == kk).sum() >= 2]
            blocked = np.where((Cp == 0) & (C != 0))[0]
            rf = int((C[blocked] != sig[blocked]).sum())
            rc = int((C[blocked] == sig[blocked]).sum())
            if not (r == 8 and len(groups) == 1 and len(blocked) == 2 and rf == 1 and rc == 1
                    and p == Fraction(2, math.factorial(10))):
                viol += 1
    return dict(n_pairs=npairs, n_J=int(nJ), n_J_and_DUP=nJD, n_violations=viol)


def negative_control(n):
    """A wrong rule ('keep the first member of each duplicate group') must be caught by the same lemma checks."""
    perms = np.array(list(itertools.permutations(range(1, n + 1))), dtype=np.int16)
    caught = {"B1.5": 0, "B1.6": 0, "B1.8": 0, "B1.10": 0}
    for Ct in itertools.product(range(n + 1), repeat=n):
        C = np.array(Ct, dtype=np.int16)
        Cw = C.copy()
        seen = set()
        for t in range(n):                              # wrong rule 1: keep first of group
            k = int(C[t])
            if k and (C == k).sum() >= 2:
                if k in seen:
                    Cw[t] = 0
                seen.add(k)
        FC = (C[None, :] != 0) & (C[None, :] != perms)
        FCw = (Cw[None, :] != 0) & (Cw[None, :] != perms)
        caught["B1.6"] += int((FCw & ~FC).any(axis=1).sum())
        A = (C[None, :] == perms).all(axis=1)
        Aw = (Cw[None, :] == perms).all(axis=1)
        caught["B1.8"] += int((A != Aw).sum())
        for k in range(1, n + 1):
            g = int((C == k).sum())
            if g < 2:
                continue
            grp = C == k
            removed = grp & (Cw == 0)
            rc = (removed[None, :] & (perms == k)).sum(axis=1)
            rf = (removed[None, :] & (perms != k)).sum(axis=1)
            caught["B1.10"] += int(((rc > 1) | (rf < g - 1) | (removed.sum() != g)).sum())
    return caught


def main(outpath):
    t0 = time.time()
    res = {"verifier": "v_theory42/proofB pb2_dup", "lemmas": {}}
    allok = True
    for n in (4, 5, 6):
        pairs, viol = lemma_check(n)
        res["lemmas"][f"n={n}"] = {"pairs": pairs, "violations": viol}
        allok &= not any(viol.values())
    res["cor_B2.2_exhaustive_sigma_id"] = cor_b22_exhaustive()
    allok &= res["cor_B2.2_exhaustive_sigma_id"]["n_violations"] == 0
    allok &= (res["cor_B2.2_exhaustive_sigma_id"]["n_vectors"], res["cor_B2.2_exhaustive_sigma_id"]["n_J"],
              res["cor_B2.2_exhaustive_sigma_id"]["n_J_and_DUP"]) == (4601, 146, 90)
    res["cor_B2.2_random_uniform_sigma"] = cor_b22_random(200000, "v_theory42/proofB/pb2/random")
    allok &= res["cor_B2.2_random_uniform_sigma"]["n_violations"] == 0
    res["negative_control_keep_first_n5"] = negative_control(5)
    # keep-first must be caught; the doc says it is caught by (B1.8); it is in fact caught by (B1.10) only
    nc = res["negative_control_keep_first_n5"]
    res["negative_control_note"] = ("keep-first variant: caught by (B1.10) %d, by (B1.8) %d, by (B1.6) %d"
                                    % (nc["B1.10"], nc["B1.8"], nc["B1.6"]))
    allok &= nc["B1.10"] > 0
    res["all_ok"] = bool(allok)
    res["seconds"] = round(time.time() - t0, 1)
    with open(outpath, "w") as f:
        json.dump(res, f, indent=1, default=str)
    print(json.dumps({"all_ok": res["all_ok"], "seconds": res["seconds"]}))


if __name__ == "__main__":
    main(sys.argv[1])
