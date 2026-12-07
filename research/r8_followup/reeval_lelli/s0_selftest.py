# RE-L self-test: the vectorised (r, s, k) emulation in lib_lelli.success_from_shots must agree with a literal,
# line-by-line re-implementation (own code) of the published extract_discrete_log logic on bitstrings
# (direct candidates, pair candidates within equal r, EC verification d_c*G == Q, argmax of verified votes).
# Also: positive control (no-QFT data r = j0 + d k0 always succeeds), negative control (wrong key never verifies).
# Usage: python -I s0_selftest.py <input_curves.json> <out.json>
import sys, os, json, math
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib_lelli import ec_mul, load_curves, success_from_shots

curves = load_curves(sys.argv[1])
c = curves[6]
p, n, G, Q, d = c["prime"], c["subgroup_order"], tuple(c["generator_point"]), tuple(c["public_key"]), c["private_key"]
nb, t = 5, 6
rng = np.random.default_rng(7)


def literal_extract(counts, pairs=True, Qpt=Q):
    verify = lambda dc: dc != 0 and ec_mul(dc, G, p) == Qpt
    cand = {}
    parsed = []
    for bs, cnt in counts.items():
        k_bits, j_bits, pt_bits = bs[:t], bs[t:2 * t], bs[2 * t:]
        parsed.append(((int(j_bits, 2) % n, int(k_bits, 2) % n, int(pt_bits, 2) % n), cnt))
    for (j, k, r), cnt in parsed:
        if k == 0 or math.gcd(k, n) != 1:
            continue
        dc = ((r - j) * pow(k, -1, n)) % n
        if verify(dc):
            cand[dc] = cand.get(dc, 0) + cnt
    if pairs:
        by_r = {}
        for (j, k, r), cnt in parsed:
            by_r.setdefault(r, []).append((j, k, cnt))
        for r, meas in by_r.items():
            for i, (j1, k1, c1) in enumerate(meas):
                for j2, k2, c2 in meas[i + 1:]:
                    dk, dj = (k1 - k2) % n, (j2 - j1) % n
                    if dk == 0 or math.gcd(dk, n) != 1:
                        continue
                    dc = (dj * pow(dk, -1, n)) % n
                    if verify(dc):
                        cand[dc] = cand.get(dc, 0) + c1 + c2
    return max(cand, key=cand.get) if cand else None


T, S = 20000, 8
jr = rng.integers(0, 1 << t, (T, S)); kr = rng.integers(0, 1 << t, (T, S)); pr = rng.integers(0, 1 << nb, (T, S))
vec, _ = success_from_shots(jr % n, kr % n, pr % n, n, d, "direct+pairs")
lit = np.zeros(T, bool)
for i in range(T):
    counts = {}
    for a, b, cpt in zip(jr[i], kr[i], pr[i]):
        bs = format(int(b), f"0{t}b") + format(int(a), f"0{t}b") + format(int(cpt), f"0{nb}b")
        counts[bs] = counts.get(bs, 0) + 1
    res = literal_extract(counts)
    assert res in (None, d)
    lit[i] = res == d
agree = int(np.sum(vec == lit))
# positive control: measuring counting registers without the inverse QFT gives r = j0 + d k0 -> success if any k0 != 0 mod n
j0 = rng.integers(0, 1 << t, (2000, S)); k0 = rng.integers(0, 1 << t, (2000, S))
pos, _ = success_from_shots(j0 % n, k0 % n, (j0 + d * k0) % n, n, d, "direct+pairs")
# negative control: data generated for the true d, verification against a different public key never returns d
wrongQ = ec_mul((d + 1) % n, G, p)
neg = sum(literal_extract({format(int(b), f"0{t}b") + format(int(a), f"0{t}b") + format(int((a + d * b) % n), f"0{nb}b"): 1
                           for a, b in zip(j0[i], k0[i])}, Qpt=wrongQ) == d for i in range(200))
out = dict(trials=T, shots=S, agree=agree, success_rate_literal=float(lit.mean()), success_rate_vectorised=float(vec.mean()),
           positive_control_success_rate=float(pos.mean()), negative_control_returns_true_d=int(neg))
json.dump(out, open(sys.argv[2], "w"), indent=1)
print(out)
assert agree == T and neg == 0
