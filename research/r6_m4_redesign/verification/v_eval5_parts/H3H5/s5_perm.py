"""s5_perm.py -- independent exact recomputation of the v4.2 randomisation p-value and of its stated null.

Own methods (h3h5lib): (R) rook numbers r_j = e_j(m) + binomial inversion; (P) Ryser permanent with a Gray-code walk
over column subsets, integer polynomials in x; (E) full enumeration of all 10! bijections (numpy, Heap-free
lexicographic construction).  Checks
  1. all 139 multiplicity classes (partitions of r <= 10): R = P = E, sum 10!, relabelling invariance
  2. THEOREM_v4_2 tables B2.1, B2.2 and (B2.9)-(B2.12), (B2.22) values
  3. exact super-uniformity: P_sigma(p <= a | c) <= a for every class and a grid of a (U_sigma, H_C)
  4. Corollary B2.1: p <= 1e-6 <=> (F' = 0 and r >= 8) over every reachable (r, M) after rule (a); (B2.20); (B2.21)
  5. Corollary B2.2: every c with >= 8 coordinates equal to sigma = identity (4,601 vectors): J and DUP => r = 8,
     one blocked pair, one false and one correct removed, p = 2/10!; plus 200,000 random (c, sigma) with duplicates
  6. comparison with the pinned producer module rule_v42_extras.py (comparison only)
Output: out/s5_perm.json
"""
import hashlib
import importlib.util
import itertools
import json
import math
import os
import sys
import time
from fractions import Fraction

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h3h5lib as L  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
N10 = math.factorial(10)


def partitions(n, maxpart=None):
    maxpart = n if maxpart is None else maxpart
    if n == 0:
        yield ()
        return
    for k in range(min(n, maxpart), 0, -1):
        for rest in partitions(n - k, k):
            yield (k,) + rest


def all_perms10():
    """(10!, 10) int8 array of all permutations of 0..9 built by inserting values one at a time."""
    P = np.zeros((1, 1), np.int8)
    for v in range(1, 10):
        n = P.shape[0]
        k = P.shape[1]
        out = np.empty((n * (k + 1), k + 1), np.int8)
        for pos in range(k + 1):
            blk = out[pos * n:(pos + 1) * n]
            blk[:, :pos] = P[:, :pos]
            blk[:, pos] = v
            blk[:, pos + 1:] = P[:, pos:]
        P = out
    return P


def rep_vector(part, rng):
    """random certification vector (keys 1..10, 0 = none) with multiplicity partition `part`."""
    keys = rng.permutation(10)[:len(part)] + 1
    c = []
    for k, m in zip(keys, part):
        c += [int(k)] * m
    c += [0] * (10 - len(c))
    return [int(x) for x in rng.permutation(c)]


def enum_counts(c, PERMS):
    cc = np.array([x - 1 if x else -1 for x in c], np.int8)
    M = (PERMS == cc[None, :]).sum(1)
    return np.bincount(M, minlength=11).tolist()


def load_rx():
    reg = json.load(open(L.REG))
    blk = reg["randomisation_statistic"]
    path = os.path.join(L.R6, blk["code"].split(":")[0].strip())
    raw = open(path, "rb").read()
    assert hashlib.sha256(raw).hexdigest() == blk["module_sha256"] == reg["duplicate_key_block"]["module_sha256"]
    spec = importlib.util.spec_from_file_location("p_rx", path)
    m = importlib.util.module_from_spec(spec)
    exec(compile(raw, path, "exec"), m.__dict__)
    return m


def main():
    t0 = time.time()
    rng = np.random.default_rng(5)
    res = {}
    PERMS = all_perms10()
    assert PERMS.shape == (N10, 10)
    assert len(np.unique(PERMS.astype(np.int64) @ (10 ** np.arange(10)))) == N10
    res["enumeration"] = dict(n=int(PERMS.shape[0]), all_distinct=True)
    RX = load_rx()
    # ---------------------------------------------------------------- 1. 139 classes, three methods
    classes = [p for r in range(11) for p in partitions(r) if len(p) <= 10]
    rows, bad, inv_bad, prod_bad = [], 0, 0, 0
    NC = {}
    for part in classes:
        c1 = rep_vector(part, rng)
        c2 = rep_vector(part, rng)
        a = L.null_counts_rook(c1)
        b = L.null_counts_ryser_gray(c1)
        e = enum_counts(c1, PERMS)
        a2 = L.null_counts_rook(c2)
        e2 = enum_counts(c2, PERMS)
        ok = a == b == e and sum(a) == N10 and min(a) >= 0
        bad += int(not ok)
        inv_bad += int(not (a == a2 == e2))
        ids = [f"T{i}" for i in range(10)]
        pr = RX.null_counts({i: (k or None) for i, k in zip(ids, c1)})
        prod_bad += int(pr != a)
        NC[part] = a
    res["classes"] = dict(n=len(classes), methods_disagree=bad, relabel_disagree=inv_bad,
                          producer_null_counts_disagree=prod_bad)
    # ---------------------------------------------------------------- 2. table values
    perm = list(range(1, 11))
    Nfull = L.null_counts_rook(perm)
    D = [1, 0]
    for n in range(2, 11):
        D.append((n - 1) * (D[-1] + D[-2]))
    b29 = [math.comb(10, h) * D[10 - h] for h in range(11)]
    tB21 = {m: sum(Nfull[m:]) for m in (10, 9, 8, 7, 6, 5)}
    res["table_B2_1"] = dict(N_h=Nfull, matches_B2_9=Nfull == b29, tail_counts=tB21,
                             expected={10: 1, 9: 1, 8: 46, 7: 286, 6: 2176, 5: 13264},
                             ok=tB21 == {10: 1, 9: 1, 8: 46, 7: 286, 6: 2176, 5: 13264},
                             G_4_3_2_1=[sum(Nfull[m:]) / N10 for m in (4, 3, 2, 1)])
    exp22 = {10: [1, None, 46, 286], 9: [1, 10, 118, 1042], 8: [2, 34, 426, 4010], 7: [6, 132, 1770, 16680],
             6: [24, 600, 8160, 72480], 5: [120, 3120, 40320, 312720]}
    t22, ok22 = {}, True
    for r, ex in exp22.items():
        c = list(range(1, r + 1)) + [0] * (10 - r)
        N = L.null_counts_rook(c)
        got = []
        for dm in range(4):
            M = r - dm
            got.append(None if (r == 10 and M == 9) else sum(N[M:]))
        t22[r] = got
        ok22 &= got == ex
        # (B2.11) closed form
        b211 = [math.comb(r, h) * sum((-1) ** i * math.comb(r - h, i) * math.factorial(10 - h - i)
                                      for i in range(r - h + 1)) if h <= r else 0 for h in range(11)]
        ok22 &= b211 == N
        if 1 <= r <= 9:
            ok22 &= Fraction(sum(N[r - 1:]), N10) == Fraction(math.factorial(10 - r) * (r * (10 - r) + 1), N10)  # B2.22
        ok22 &= sum(N[r:]) == math.factorial(10 - r)                                                          # B2.12
    res["table_B2_2"] = dict(tail_counts=t22, ok_incl_B2_11_B2_12_B2_22=ok22)
    dupex = [2] + [1] * 8
    cdup = [1, 1] + list(range(2, 10))
    res["duplicate_example_B2_2"] = dict(N_h=L.null_counts_rook(cdup),
                                         expected=[1320128, 1349794, 674896, 220024, 52528, 9772, 1456, 184, 16, 2, 0])
    res["duplicate_example_B2_2"]["ok"] = res["duplicate_example_B2_2"]["N_h"] == \
        res["duplicate_example_B2_2"]["expected"]
    # ---------------------------------------------------------------- 3. exact super-uniformity per class
    alphas = [Fraction(1, N10), Fraction(2, N10), Fraction(1, 10 ** 6), Fraction(1, 10 ** 5), Fraction(1, 10 ** 4),
              Fraction(1, 10 ** 3), Fraction(1, 100), Fraction(1, 20), Fraction(1, 10), Fraction(1, 2), Fraction(1)]
    worst_ratio = Fraction(0)
    viol = 0
    for part, N in NC.items():
        G = [Fraction(sum(N[m:]), N10) for m in range(12)]
        for a in alphas:
            ms = min(m for m in range(12) if G[m] <= a)
            prob = G[ms]                       # P_sigma(p <= a | c)
            viol += int(prob > a)
            worst_ratio = max(worst_ratio, prob / a)
    res["super_uniformity"] = dict(n_classes=len(NC), n_alpha=len(alphas), violations=viol,
                                   max_ratio=float(worst_ratio))
    # ---------------------------------------------------------------- 4. Corollary B2.1 over reachable (r, M)
    pairs, eq_bad, b220_bad = 0, 0, 0
    minp_false = Fraction(1)
    for r in range(0, 11):
        c = list(range(1, r + 1)) + [0] * (10 - r)
        N = L.null_counts_rook(c)
        for M in range(0, r + 1):
            if N[M] == 0:
                continue                            # unreachable (r = 10, M = 9)
            pairs += 1
            p = Fraction(sum(N[M:]), N10)
            F = r - M
            eq_bad += int((p <= Fraction(1, 10 ** 6)) != (F == 0 and r >= 8))
            if F >= 1:
                minp_false = min(minp_false, p)
                b220_bad += int(p < Fraction(10, N10))
    max_b221 = Fraction(0)
    for r in range(11):
        c = list(range(1, r + 1)) + [0] * (10 - r)
        N = L.null_counts_rook(c)
        G = [Fraction(sum(N[m:]), N10) for m in range(12)]
        ms = min(m for m in range(12) if G[m] <= Fraction(1, 10 ** 6))
        max_b221 = max(max_b221, G[ms])
    res["corollary_B2_1"] = dict(reachable_pairs=pairs, equivalence_violations=eq_bad,
                                 min_p_with_false=str(minp_false), min_p_with_false_float=float(minp_false),
                                 B2_20_violations=b220_bad, max_P_p_le_1e6_given_c=str(max_b221),
                                 B2_21_ok=max_b221 <= Fraction(2, N10))
    # ---------------------------------------------------------------- 5. Corollary B2.2 exhaustive near-correct
    sig = list(range(1, 11))
    nJ = nJD = bad22 = nvec = 0
    others = {t: [0] + [k for k in range(1, 11) if k != sig[t]] for t in range(10)}
    for ncorr in (8, 9, 10):
        for pos in itertools.combinations(range(10), ncorr):
            rest = [t for t in range(10) if t not in pos]
            for vals in itertools.product(*[others[t] for t in rest]):
                c = list(sig)
                for t, v in zip(rest, vals):
                    c[t] = v
                nvec += 1
                o = L.outcome_v42(c, sig)
                pv = L.pvalue_exact(o["Cp"], sig)
                J = pv["p_frac"] <= Fraction(1, 10 ** 6)
                nJ += int(J)
                if J and o["dup"]:
                    nJD += 1
                    ok = (pv["r"] == 8 and o["n_blocked"] == 2 and o["n_false_removed"] == 1 and
                          o["n_correct_removed"] == 1 and pv["p_frac"] == Fraction(2, N10) and o["n_false"] == 0)
                    bad22 += int(not ok)
                if J:
                    bad22 += int(not (o["n_false"] == 0 and pv["r"] >= 8))
    res["corollary_B2_2_exhaustive"] = dict(n_vectors=nvec, J=nJ, J_and_DUP=nJD, violations=bad22,
                                            expected_from_theorem=dict(n_vectors=4601, J=146, J_and_DUP=90))
    rnd_bad = rnd_J = rnd_JD = 0
    for k in range(200000):
        sg = [int(x) for x in rng.permutation(10) + 1]
        c = []
        for t in range(10):
            u = rng.random()
            c.append(sg[t] if u < 0.75 else (0 if u < 0.85 else int(rng.integers(1, 11))))
        o = L.outcome_v42(c, sg)
        pv = L.pvalue_exact(o["Cp"], sg)
        J = pv["p_frac"] <= Fraction(1, 10 ** 6)
        rnd_J += int(J)
        if J:
            rnd_bad += int(not (o["n_false"] == 0 and pv["r"] >= 8))
            if o["dup"]:
                rnd_JD += 1
                rnd_bad += int(not (pv["r"] == 8 and o["n_blocked"] == 2 and o["n_false_removed"] == 1 and
                                    o["n_correct_removed"] == 1 and pv["p_frac"] == Fraction(2, N10)))
    res["corollary_B2_1_B2_2_random"] = dict(n=200000, J=rnd_J, J_and_DUP=rnd_JD, violations=rnd_bad)
    # ---------------------------------------------------------------- 6. producer perm_pvalue vs own (comparison)
    pb = 0
    for k in range(3000):
        sg = [int(x) for x in rng.permutation(10) + 1]
        c = [sg[t] if rng.random() < 0.6 else int(rng.integers(0, 11)) for t in range(10)]
        o = L.outcome_v42(c, sg)
        mine = L.pvalue_exact(o["Cp"], sg)
        ids = [f"T{i}" for i in range(10)]
        theirs = RX.perm_pvalue({i: (x or None) for i, x in zip(ids, o["Cp"])}, dict(zip(ids, sg)))
        pb += int(theirs["p"] != mine["p"] or theirs["M_obs"] != mine["M"])
    res["producer_perm_pvalue_disagreements"] = dict(n=3000, disagreements=pb)
    res["stated_null_reading"] = (
        "registration randomisation_statistic: null (H_sigma) on the projected decision inputs Z_dec; design "
        "assumptions (U_sigma) uniform sigma independent of S0 and (FIX) decision functions never read sigma; "
        "(H_sigma)+(FIX) => (H_C); Theorem B2 needs only 'sigma uniform given C' = c and Rep'.  Checked here: "
        "exact P_sigma(p <= a | c) <= a for every class (item 3) and the H0-perm Monte Carlo through the own decision "
        "path (s4 family otherkey)")
    res["seconds"] = round(time.time() - t0, 1)
    json.dump(res, open(os.path.join(HERE, "out", "s5_perm.json"), "w"), indent=1, default=str)
    print(json.dumps(res, indent=1, default=str))


if __name__ == "__main__":
    main()
