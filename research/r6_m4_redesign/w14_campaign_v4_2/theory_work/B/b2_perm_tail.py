"""b2_perm_tail.py -- THEOREM_v4_2 PART B, item B2: exact null distribution of the hit count M under a uniform sealed
assignment sigma (10! bijections target -> key), cross-checked by two independent methods.

Method E (enumeration): all 10! = 3,628,800 permutations are built in numpy by repeated insertion (no itertools), checked
to be distinct permutations, and M(c, s) = #{t : c_t != 0, c_t = s(t)} is counted for every s.
Method R (rook polynomial / inclusion-exclusion): with m_k = #{t : c_t = k}, r_j = e_j(m_1..m_10) and
N_h = sum_{j>=h} (-1)^(j-h) C(j,h) r_j (10-j)!  (exact Python integers, written here independently).
Method Q (closed forms): full permutation c -> N_h = C(10,h) D_{10-h} (rencontres numbers D_n = n! sum (-1)^i/i!);
distinct partial c with r certified keys -> N_h = C(r,h) sum_i (-1)^i C(r-h,i) (10-h-i)!.
Optional third check: the module rule_v42_extras.py of PART rule (read-only import, no bytecode written).

Also: exact super-uniformity P_sigma(p <= alpha) <= alpha for every multiplicity type; the post-block reading table;
correct-case and incorrect-case demonstrations (leaked sigma, non-uniform sigma, reuse with selection, per-key rate).
Usage: python -I -B b2_perm_tail.py OUT.json
Simulation / arithmetic only; reads no sealed file; nothing is submitted anywhere.
"""
import hashlib
import importlib.util
import json
import math
import os
import sys
import time
from fractions import Fraction

sys.dont_write_bytecode = True
import numpy as np  # noqa: E402

N = 10
NF = math.factorial(N)
HERE = os.path.dirname(os.path.abspath(__file__))
RULE_MODULE = os.path.normpath(os.path.join(HERE, "..", "..", "rule", "rule_v42_extras.py"))


def seed_of(tag):
    return int.from_bytes(hashlib.sha256(tag.encode()).digest()[:8], "little")


# ------------------------------------------------------------------------------------------------ method E
def all_perms(n):
    """All permutations of 1..n as an (n!, n) uint8 array, built by inserting k at every position."""
    P = np.zeros((1, 0), dtype=np.uint8)
    for k in range(1, n + 1):
        m = P.shape[0]
        out = np.empty((m * k, k), dtype=np.uint8)
        for pos in range(k):
            out[pos * m:(pos + 1) * m] = np.insert(P, pos, k, axis=1)
        P = out
    return P


def check_perms(P, n):
    rows_ok = bool(np.all(np.sort(P, axis=1) == np.arange(1, n + 1, dtype=np.uint8)[None, :]))
    code = np.zeros(P.shape[0], dtype=np.int64)
    for i in range(n):
        code = code * (n + 1) + P[:, i].astype(np.int64)
    distinct = int(np.unique(code).size)
    return dict(n_rows=int(P.shape[0]), every_row_is_permutation=rows_ok, distinct_rows=distinct,
                equals_n_factorial=(distinct == math.factorial(n) == P.shape[0]))


def hits_enum(P, c):
    c = np.asarray(c, dtype=np.uint8)
    hit = (P == c[None, :]) & (c[None, :] != 0)
    M = hit.sum(axis=1)
    return [int(x) for x in np.bincount(M, minlength=N + 1)]


# ------------------------------------------------------------------------------------------------ method R
def esym(ms):
    e = [1] + [0] * len(ms)
    for m in ms:
        for j in range(len(ms), 0, -1):
            e[j] += e[j - 1] * m
    return e


def mults(c):
    return [sum(1 for v in c if v == k) for k in range(1, N + 1)]


def hits_rook(c):
    r = esym(mults(c))
    return [sum((-1) ** (j - h) * math.comb(j, h) * r[j] * math.factorial(N - j) for j in range(h, N + 1))
            for h in range(N + 1)]


# ------------------------------------------------------------------------------------------------ method Q
def derange(n):
    return sum((-1) ** i * math.factorial(n) // math.factorial(i) for i in range(n + 1))


def hits_closed_distinct(r):
    """Distinct partial c with r certified (distinct keys)."""
    return [math.comb(r, h) * sum((-1) ** i * math.comb(r - h, i) * math.factorial(N - h - i)
                                  for i in range(r - h + 1)) if h <= r else 0 for h in range(N + 1)]


# ------------------------------------------------------------------------------------------------ helpers
def partitions(n, maxpart=None):
    if maxpart is None:
        maxpart = n
    if n == 0:
        yield ()
        return
    for p in range(min(n, maxpart), 0, -1):
        for rest in partitions(n - p, p):
            yield (p,) + rest


def c_from_type(lam, rng=None):
    """Certification vector with multiplicity type lam (keys 1..len(lam)), remaining targets uncertified (0)."""
    c = []
    for i, m in enumerate(lam):
        c += [i + 1] * m
    c += [0] * (N - len(c))
    if rng is not None:
        keys = rng.permutation(np.arange(1, N + 1))
        relab = {i + 1: int(keys[i]) for i in range(N)}
        c = [relab[v] if v else 0 for v in c]
        c = list(rng.permutation(c))
    return [int(v) for v in c]


def tail(Nh):
    T = [0] * (N + 2)
    for m in range(N, -1, -1):
        T[m] = T[m + 1] + Nh[m]
    return T  # T[m] = #{s : M >= m}


def frac_s(x):
    x = Fraction(x)
    return f"{x.numerator}/{x.denominator}"


def super_uniform(Nh, alphas):
    """Exact P_sigma(p <= alpha) for p = G(M), G(m) = T[m]/n!."""
    T = tail(Nh)
    out = {}
    for a in alphas:
        prob = Fraction(sum(Nh[h] for h in range(N + 1) if Fraction(T[h], NF) <= a), NF)
        out[str(a)] = dict(P=frac_s(prob), P_float=float(prob), ok=(prob <= a))
    return out


def load_rule_module():
    if not os.path.exists(RULE_MODULE):
        return None
    spec = importlib.util.spec_from_file_location("rule_v42_extras_ro", RULE_MODULE)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def module_counts(mod, c):
    cert = {f"T{t:02d}": (v if v else None) for t, v in enumerate(c)}
    return mod.null_counts(cert, tuple(range(1, N + 1)))


# ------------------------------------------------------------------------------------------------ main
def main(out_path):
    t0 = time.time()
    res = {"n": N, "n_factorial": NF}
    P = all_perms(N)
    res["enumeration_check"] = check_perms(P, N)
    mod = load_rule_module()
    res["rule_module"] = None if mod is None else dict(
        path="w14_campaign_v4_2/rule/rule_v42_extras.py",
        sha256=hashlib.sha256(open(RULE_MODULE, "rb").read()).hexdigest())

    alphas = [Fraction(1, NF), Fraction(1, 10 ** 6), Fraction(1, 10 ** 5), Fraction(1, 10 ** 4), Fraction(1, 10 ** 3),
              Fraction(1, 100), Fraction(1, 20), Fraction(1, 10), Fraction(1, 2)]

    # (1) all multiplicity types: E = R (= module), sum = 10!, super-uniformity
    types = [lam for r in range(N + 1) for lam in partitions(r) if len(lam) <= N]
    rng = np.random.default_rng(seed_of("B2|types|relabel"))
    n_ok = 0
    n_mod_ok = 0
    worst_su = Fraction(0)
    type_rows = []
    for lam in types:
        c = c_from_type(lam, rng)
        e = hits_enum(P, c)
        r = hits_rook(c)
        good = (e == r and sum(e) == NF and min(e) >= 0)
        n_ok += good
        if mod is not None:
            n_mod_ok += (module_counts(mod, c) == e)
        su = super_uniform(e, alphas)
        for a in alphas:
            pr = Fraction(su[str(a)]["P"])
            worst_su = max(worst_su, pr / a)
        type_rows.append(dict(type=list(lam), r=sum(lam), N_h=e))
    res["types"] = dict(n_types=len(types), expected_139=(len(types) == 139), enum_equals_rook=n_ok,
                        module_equals_enum=(n_mod_ok if mod is not None else None),
                        max_ratio_P_over_alpha=float(worst_su), super_uniform_all=(worst_su <= 1),
                        rows=type_rows)

    # (2) random certification vectors (label invariance, duplicates allowed)
    rng2 = np.random.default_rng(seed_of("B2|random"))
    n_rand = 300
    ok = 0
    for _ in range(n_rand):
        c = [int(v) for v in rng2.integers(0, N + 1, size=N)]
        ok += (hits_enum(P, c) == hits_rook(c))
    res["random_vectors"] = dict(n=n_rand, enum_equals_rook=ok)

    # (3) full permutation: rencontres tail, three methods
    c_full = [int(v) for v in np.random.default_rng(seed_of("B2|full")).permutation(np.arange(1, N + 1))]
    e = hits_enum(P, c_full)
    r = hits_rook(c_full)
    q = [math.comb(N, h) * derange(N - h) for h in range(N + 1)]
    T = tail(e)
    res["full_permutation"] = dict(
        three_methods_agree=(e == r == q), N_h=e, D_n=[derange(n) for n in range(N + 1)],
        tail={str(m): dict(count=T[m], p=frac_s(Fraction(T[m], NF)), p_float=T[m] / NF) for m in range(N + 1)})

    # (4) post-block (distinct keys) table p(r, M) for r = 0..10, M = 0..r (three methods)
    tab = {}
    agree = True
    for rr in range(N + 1):
        c = list(range(1, rr + 1)) + [0] * (N - rr)
        e = hits_enum(P, c)
        r_ = hits_rook(c)
        q_ = hits_closed_distinct(rr)
        agree &= (e == r_ == q_)
        T = tail(e)
        tab[str(rr)] = {str(M): dict(count=T[M], p=frac_s(Fraction(T[M], NF)), p_float=T[M] / NF)
                        for M in range(rr + 1)}
    res["post_block_table"] = dict(three_methods_agree=agree, p_r_M=tab)

    # (5) reading p <= 1e-6 on post-block certifications; min p with >= 1 false
    reach = []
    for rr in range(N + 1):
        for M in range(rr + 1):
            F = rr - M
            # reachable: a sigma with exactly M hits on a distinct c with rr certified exists iff N_M > 0
            Nh = hits_closed_distinct(rr)
            if Nh[M] == 0:
                continue
            p = Fraction(tab[str(rr)][str(M)]["count"], NF)
            reach.append((rr, M, F, p))
    thr = Fraction(1, 10 ** 6)
    iff = all(((p <= thr) == (F == 0 and rr >= 8)) for rr, M, F, p in reach)
    min_false = min((p, rr, M) for rr, M, F, p in reach if F >= 1)
    swap1 = Fraction(tab["10"]["8"]["count"], NF)
    res["reading_1e-6"] = dict(n_reachable=len(reach), iff_no_false_and_r_ge_8=iff,
                               min_p_with_false=dict(p=frac_s(min_false[0]), p_float=float(min_false[0]),
                                                     r=min_false[1], M=min_false[2]),
                               one_swap_r10_M8=dict(p=frac_s(swap1), p_float=float(swap1)),
                               unreachable=[(rr, M) for rr in range(N + 1) for M in range(rr + 1)
                                            if hits_closed_distinct(rr)[M] == 0])

    # (6) duplicates before blocking: examples (general formula)
    ex = {}
    for lam in [(2, 1, 1, 1, 1, 1, 1, 1, 1), (2, 2, 1, 1, 1, 1, 1, 1), (10,), (5, 5), (3, 1, 1, 1, 1, 1, 1, 1)]:
        c = c_from_type(lam)
        e = hits_enum(P, c)
        T = tail(e)
        ex[str(list(lam))] = dict(enum_equals_rook=(e == hits_rook(c)), N_h=e,
                                  tail={str(m): frac_s(Fraction(T[m], NF)) for m in range(N + 1) if T[m]})
    res["pre_block_examples"] = ex

    # (7) demonstrations: correct case (H_sigma) and incorrect cases, exact in sigma
    demo = {}
    # 7a H_sigma: C independent of sigma; C = target-only attractor noise model (per target: key 1 w.p. .5,
    # uniform key w.p. .3, nothing w.p. .2), plus C = uniform random permutation (H0-perm).  P(p<=a) = E_C G_C(m*).
    rng3 = np.random.default_rng(seed_of("B2|demo|Hsigma"))
    for name in ("attractor", "random_permutation"):
        acc = {str(a): Fraction(0) for a in alphas}
        n_draw = 400
        per_key_false = Fraction(0)
        for _ in range(n_draw):
            if name == "attractor":
                u = rng3.random(N)
                c = [1 if x < 0.5 else (int(rng3.integers(1, N + 1)) if x < 0.8 else 0) for x in u]
            else:
                c = [int(v) for v in rng3.permutation(np.arange(1, N + 1))]
            e = hits_rook(c)
            su = super_uniform(e, alphas)
            for a in alphas:
                acc[str(a)] += Fraction(su[str(a)]["P"])
            # exact per-target false-certification probability given c (sigma uniform): P(c_t != 0, c_t != sigma(t))
            per_key_false += Fraction(sum(1 for v in c if v), N) * Fraction(N - 1, N)
        demo["H_sigma_" + name] = dict(
            n_C_draws=n_draw,
            P_p_le_alpha={k: dict(P=float(v / n_draw), ok=(v / n_draw <= Fraction(k))) for k, v in acc.items()},
            mean_per_target_false_cert=float(per_key_false / n_draw))
    # 7b leaked sigma: with prob q the decision copies sigma (e.g. circuits read), else a random permutation
    q = Fraction(1, 100)
    demo["leak_q_0.01"] = dict(P_p_le_1_over_10fact=float(q + (1 - q) * Fraction(1, NF)), bound=1 / NF,
                               violated=True)
    # 7c non-uniform sigma: a person picks the 'natural' order (sorted IDs <-> keys ascending) w.p. 1/2,
    # the analyst guesses the natural order
    pnat = Fraction(1, 2)
    demo["nonuniform_sigma_half_natural"] = dict(
        P_p_le_1_over_10fact=float(pnat + (1 - pnat) * Fraction(1, NF)), bound=1 / NF, violated=True)
    # 7d reuse with selection: two independent sigma-independent analyses of the same sigma, report min p
    full = [math.comb(N, h) * derange(N - h) for h in range(N + 1)]
    Tf = tail(full)
    sel = {}
    for m in (5, 6, 7, 8):
        a = Fraction(Tf[m], NF)
        pmin = 1 - (1 - a) ** 2
        sel[str(m)] = dict(alpha=float(a), P_min_p_le_alpha=float(pmin), ratio=float(pmin / a))
    demo["reuse_two_analyses_min_p"] = sel
    # 7e signal + key-independent noise: 8 correct, 2 swapped (sigma-dependent data, 2 false certifications)
    c_sw = list(range(1, N + 1))
    c_sw[0], c_sw[1] = c_sw[1], c_sw[0]
    e = hits_rook(c_sw)
    Tsw = tail(e)
    demo["signal_plus_swap"] = dict(M=8, F=2, p=frac_s(Fraction(Tsw[8], NF)), p_float=Tsw[8] / NF,
                                    note="data depend on sigma (H_sigma false); p is small and 2 certifications are"
                                         " false; per-key claims are not covered by the randomisation theorem")
    # 7f P(all 10 correct) under H_sigma = P(C is a bijection)/10! <= 1/10!
    demo["all_correct_bound"] = dict(value=float(Fraction(1, NF)), formula="P(C = sigma) = P(C bijective)/10!")
    res["demonstrations"] = demo

    res["all_checks_pass"] = bool(
        res["enumeration_check"]["equals_n_factorial"] and res["enumeration_check"]["every_row_is_permutation"]
        and res["types"]["expected_139"] and res["types"]["enum_equals_rook"] == 139
        and (mod is None or res["types"]["module_equals_enum"] == 139)
        and res["types"]["super_uniform_all"] and res["random_vectors"]["enum_equals_rook"] == n_rand
        and res["full_permutation"]["three_methods_agree"] and res["post_block_table"]["three_methods_agree"]
        and res["reading_1e-6"]["iff_no_false_and_r_ge_8"]
        and all(v["ok"] for k in ("H_sigma_attractor", "H_sigma_random_permutation")
                for v in demo[k]["P_p_le_alpha"].values()))
    res["sec"] = round(time.time() - t0, 1)
    with open(out_path, "w") as f:
        json.dump(res, f, indent=1)
    fp = res["full_permutation"]["tail"]
    print("perms", res["enumeration_check"], "| types", len(types), "E=R", n_ok, "module", n_mod_ok,
          "| random", ok, "| full 3-agree", res["full_permutation"]["three_methods_agree"],
          "| post-block 3-agree", agree, "| reading iff", iff, "| min p false", res["reading_1e-6"]["min_p_with_false"],
          "| ALL", res["all_checks_pass"], "| sec", res["sec"])
    for m in range(5, N + 1):
        print("full perm P(M>=%d) = %s = %.6e" % (m, fp[str(m)]["p"], fp[str(m)]["p_float"]))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "out", "b2_perm_tail.json"))
