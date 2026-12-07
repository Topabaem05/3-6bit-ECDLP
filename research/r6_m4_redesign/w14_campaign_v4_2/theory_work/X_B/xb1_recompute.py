"""xb1_recompute.py -- adversarial re-check of PART B numbers by an INDEPENDENT method (bitmask DP over targets),
plus a direct counterexample to the B3 template claim 'DUPLICATE_KEY => no J'.  Reads no sealed file.
Usage: python -I -B xb1_recompute.py OUT.json
"""
import json, math, sys, itertools, importlib.util, os
from fractions import Fraction
sys.dont_write_bytecode = True
N = 10
NF = math.factorial(N)

def hits_dp(c):
    """N_h by DP over targets t=0..9 assigning distinct keys (bitmask of used keys); poly in hits."""
    # dp[mask] = list of counts by hits
    dp = {0: [1] + [0] * N}
    for t in range(N):
        nd = {}
        for mask, poly in dp.items():
            for k in range(1, N + 1):
                b = 1 << (k - 1)
                if mask & b:
                    continue
                h = 1 if (c[t] != 0 and c[t] == k) else 0
                tgt = nd.setdefault(mask | b, [0] * (N + 1))
                for i, v in enumerate(poly):
                    if v:
                        tgt[i + h] += v
        dp = nd
    return dp[(1 << N) - 1]

def tail(Nh):
    T = [0] * (N + 2)
    for m in range(N, -1, -1):
        T[m] = T[m + 1] + Nh[m]
    return T

res = {}
# full permutation
full = list(range(1, N + 1))
Nf = hits_dp(full)
Tf = tail(Nf)
res["full_N_h"] = Nf
res["full_tail_counts_m0_10"] = Tf[:N + 1]
res["full_tail_p"] = {m: [str(Fraction(Tf[m], NF)), Tf[m] / NF] for m in range(1, N + 1)}
D = [sum((-1) ** i * math.factorial(n) // math.factorial(i) for i in range(n + 1)) for n in range(N + 1)]
res["D"] = D
# post-block table r, M
tab = {}
for r in range(N + 1):
    c = list(range(1, r + 1)) + [0] * (N - r)
    Nh = hits_dp(c)
    T = tail(Nh)
    tab[r] = {M: T[M] for M in range(r + 1) if Nh[M] > 0}
    # also check (B2.22)
    if 1 <= r <= 9:
        assert T[r - 1] == math.factorial(10 - r) * (r * (10 - r) + 1), (r, T[r - 1])
    if r >= 1:
        assert T[r] == math.factorial(10 - r)
res["post_block_tail_counts"] = {str(r): {str(M): v for M, v in d.items()} for r, d in tab.items()}
# reading: p<=1e-6 iff F=0 and r>=8
thr = Fraction(1, 10 ** 6)
ok = True
minF = None
for r, d in tab.items():
    for M, cnt in d.items():
        p = Fraction(cnt, NF)
        F = r - M
        ok &= ((p <= thr) == (F == 0 and r >= 8))
        if F >= 1 and (minF is None or p < minF[0]):
            minF = (p, r, M)
res["reading_iff"] = ok
res["n_reachable"] = sum(len(d) for d in tab.values())
res["min_p_with_false"] = [str(minF[0]), minF[1], minF[2]]
# duplicate example: one key twice, 8 other keys once (10 certifications)
cdup = [1, 1, 2, 3, 4, 5, 6, 7, 8, 9]
Nd = hits_dp(cdup)
Td = tail(Nd)
res["dup_example_N_h"] = Nd
res["dup_example_tail_ge9_ge8"] = [Td[9], Td[8]]
# super-uniformity, worst over all 139 types (DP)
def partitions(n, mx=None):
    mx = n if mx is None else mx
    if n == 0:
        yield ()
        return
    for p in range(min(n, mx), 0, -1):
        for rest in partitions(n - p, p):
            yield (p,) + rest
alphas = [Fraction(1, NF), Fraction(1, 10**6), Fraction(1, 10**5), Fraction(1, 10**4), Fraction(1, 10**3), Fraction(1, 100), Fraction(1, 20), Fraction(1, 10), Fraction(1, 2)]
worst = Fraction(0)
ntypes = 0
for r in range(N + 1):
    for lam in partitions(r):
        ntypes += 1
        c = []
        for i, m in enumerate(lam):
            c += [i + 1] * m
        c += [0] * (N - len(c))
        Nh = hits_dp(c)
        assert sum(Nh) == NF
        T = tail(Nh)
        for a in alphas:
            P = Fraction(sum(Nh[h] for h in range(N + 1) if Fraction(T[h], NF) <= a), NF)
            worst = max(worst, P / a)
res["types"] = ntypes
res["worst_P_over_alpha"] = float(worst)
# J with DUPLICATE_KEY: sigma = identity; targets 0..7 certified correctly, targets 8,9 both certified key 9
spec = importlib.util.spec_from_file_location("rv42", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "rule", "rule_v42_extras.py"))
R = importlib.util.module_from_spec(spec); spec.loader.exec_module(R)
ids = [f"T{i:02d}" for i in range(N)]
sigma = {ids[i]: i + 1 for i in range(N)}
cert = {ids[i]: i + 1 for i in range(8)}
cert[ids[8]] = 9; cert[ids[9]] = 9
out = R.target_statuses_v42(cert, sigma)
res["J_with_duplicate_example"] = dict(duplicate_flag=out["duplicate_flag"], n_blocked=out["n_blocked"],
    n_false_removed=out["n_false_removed"], n_correct_removed=out["n_correct_removed"], outcome=out["outcome"],
    p=out["randomisation"]["p"], p_float=out["randomisation"]["p_float"], J=(out["randomisation"]["p_float"] <= 1e-6))
# same with 9th uncertified key: targets 8 and 9 both certified key 10 (neither correct for 9; one correct for 10)
cert2 = {ids[i]: i + 1 for i in range(8)}
cert2[ids[8]] = 10; cert2[ids[9]] = 10
out2 = R.target_statuses_v42(cert2, sigma)
res["J_with_duplicate_example_2"] = dict(duplicate_flag=out2["duplicate_flag"], n_false_removed=out2["n_false_removed"],
    n_correct_removed=out2["n_correct_removed"], outcome=out2["outcome"], p=out2["randomisation"]["p"], J=(out2["randomisation"]["p_float"] <= 1e-6))
# min-of-two selection ratios (independent uniform perms)
for m in (6, 8):
    a = Fraction(Tf[m], NF)
    res[f"sel_ratio_m{m}"] = float((1 - (1 - a) ** 2) / a)
# rule (b) under nonuniform sigma / leak examples
res["nonuniform_half_natural"] = float(Fraction(1, 2) + Fraction(1, 2) * Fraction(1, NF))
res["leak_q001"] = float(Fraction(1, 100) + Fraction(99, 100) * Fraction(1, NF))
res["two_over_10fact"] = 2 / NF
res["B34_sum"] = 9.0e-6 + 2 / NF
json.dump(res, open(sys.argv[1], "w"), indent=1, default=str)
print(json.dumps({k: res[k] for k in ("full_N_h", "D", "reading_iff", "n_reachable", "min_p_with_false", "dup_example_N_h", "dup_example_tail_ge9_ge8", "types", "worst_P_over_alpha", "J_with_duplicate_example", "J_with_duplicate_example_2", "sel_ratio_m6", "sel_ratio_m8", "nonuniform_half_natural", "leak_q001", "two_over_10fact", "B34_sum")}, default=str))
print("full tail p", res["full_tail_p"])
print("post-block", res["post_block_tail_counts"])
