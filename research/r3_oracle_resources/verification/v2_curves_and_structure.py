#!/usr/bin/env python3
"""V2 (independent code path; does not import r3lib): re-derive the curve data used by the researcher and check
structural facts that the R3 conclusions rely on.

  (a) For every curve used in R3: #E(F_p) by Euler-criterion point counting, r prime, n = ceil(log2 r), ord(G) = r,
      Q = [d]G as tabulated in RESULTS.md 1.1; for the 'searched' curves, that (a,b) is the lexicographically smallest
      non-singular pair with #E = target r (and containing Q=(25,53) for p=61).
  (b) Every translation pi_C (C != O) on lexicographic labels is a single r-cycle on {0..r-1}.
  (c) Conjugation identity:  pi_C = sigma^-1 o (+k mod r) o sigma, sigma(label(P)) = log_G(P), k = log_G(C).
      => all stage permutations of one run lie in the cyclic group <pi_G>; exploiting that structure (sigma cancels
      between consecutive stages) needs the discrete logs of the stage constants, i.e. d for the [2^j]Q stages.
  (d) Side check of a package statement used as M6 'innovation': 'squaring x^(2^k) mod 127 is a free cyclic bit
      shift'.  In the prime field F_127 a cyclic shift is multiplication by 2, not squaring.

usage: python -I v2_curves_and_structure.py -> verification/out/v2_curves.json
"""
import json
import math
import os

HERE = os.path.dirname(os.path.abspath(__file__))
os.makedirs(os.path.join(HERE, "out"), exist_ok=True)


def count_points(a, b, p):
    tot = 1  # point at infinity
    for x in range(p):
        rhs = (x * x * x + a * x + b) % p
        if rhs == 0:
            tot += 1
        elif pow(rhs, (p - 1) // 2, p) == 1:
            tot += 2
    return tot


def isprime(n):
    return n > 1 and all(n % q for q in range(2, math.isqrt(n) + 1))


class EC:
    def __init__(s, p, a, b):
        s.p, s.a, s.b = p, a, b

    def add(s, P, Q):
        p = s.p
        if P is None:
            return Q
        if Q is None:
            return P
        if P[0] == Q[0] and (P[1] + Q[1]) % p == 0:
            return None
        if P == Q:
            m = (3 * P[0] ** 2 + s.a) * pow(2 * P[1], p - 2, p) % p
        else:
            m = (Q[1] - P[1]) * pow((Q[0] - P[0]) % p, p - 2, p) % p
        x = (m * m - P[0] - Q[0]) % p
        return (x, (m * (P[0] - x) - P[1]) % p)

    def mul(s, k, P):
        R, T = None, P
        while k:
            if k & 1:
                R = s.add(R, T)
            T = s.add(T, T)
            k >>= 1
        return R


# (p, a, b, G, d, Q_expected, provenance, target_r)
CURVES = [(7, 2, 6, (1, 3), 7, (3, 2), "package", 11), (11, 1, 6, (2, 4), 9, (10, 2), "searched", 13),
          (13, 2, 4, (0, 2), 11, (5, 3), "searched", 17), (17, 2, 2, (0, 6), 12, (13, 7), "searched", 19),
          (31, 1, 3, (1, 6), 27, (14, 8), "searched", 41), (61, 2, 5, (0, 26), 37, (25, 53), "searched+Q", 59),
          (127, 5, 9, (0, 3), 73, (34, 85), "package", 113), (251, 1, 25, (0, 5), 173, (94, 12), "package", 241),
          (509, 506, 205, (2, 35), 317, (412, 438), "package", 499), (1021, 1018, 31, (1, 143), 619, (614, 959), "package", 983)]

res = {"curves": [], "translations": [], "conjugation": []}
for (p, a, b, G, d, Qe, prov, tr) in CURVES:
    E = EC(p, a, b)
    N = count_points(a, b, p)
    ent = {"p": p, "a": a, "b": b, "#E": N, "target_r": tr, "r_prime": isprime(N), "n": math.ceil(math.log2(N)),
           "G_on_curve": (G[1] ** 2 - G[0] ** 3 - a * G[0] - b) % p == 0, "ord_G_is_r": E.mul(N, G) is None,
           "dG": E.mul(d, G), "Q_expected": Qe, "Q_matches": E.mul(d, G) == Qe, "provenance": prov}
    if prov.startswith("searched"):
        first = None
        for aa in range(p):
            for bb in range(p):
                if (4 * aa ** 3 + 27 * bb ** 2) % p == 0:
                    continue
                if prov == "searched+Q" and (53 ** 2 - 25 ** 3 - aa * 25 - bb) % p != 0:
                    continue
                if count_points(aa, bb, p) == tr:
                    first = (aa, bb)
                    break
            if first:
                break
        ent["smallest_ab_with_target_r"] = first
        ent["is_smallest"] = first == (a, b)
    res["curves"].append(ent)

    if p <= 1021:
        # lexicographic labels
        pts = []
        for x in range(p):
            rhs = (x ** 3 + a * x + b) % p
            for y in range(p):
                if (y * y - rhs) % p == 0:
                    pts.append((x, y))
        pts.sort()
        lab = {None: 0}
        for i, P in enumerate(pts):
            lab[P] = i + 1
        r = N
        # sigma: label -> discrete log base G
        dl = {}
        R = None
        for k in range(r):
            dl[R] = k
            R = E.add(R, G)
        sigma = [0] * r
        for P, l in lab.items():
            sigma[l] = dl[P]
        sig_inv = [0] * r
        for l, k in enumerate(sigma):
            sig_inv[k] = l
        n = math.ceil(math.log2(r))
        consts = [E.mul(1 << j, G) for j in reversed(range(n))] + [E.mul(1 << j, E.mul(d, G)) for j in reversed(range(n))]
        all_cycles, all_conj = True, True
        for C in consts:
            pi = [lab[E.add(P, C)] for P in sorted(lab, key=lambda z: lab[z])]
            # single r-cycle check
            seen, x, L = set(), 0, 0
            while x not in seen:
                seen.add(x)
                x = pi[x]
                L += 1
            all_cycles &= (L == r)
            k = dl[C]
            all_conj &= all(pi[l] == sig_inv[(sigma[l] + k) % r] for l in range(r))
        res["translations"].append({"p": p, "r": r, "stages": len(consts), "all_single_r_cycles": all_cycles})
        res["conjugation"].append({"p": p, "pi_C_equals_sigma_inv_add_k_sigma_all_stages": all_conj,
                                   "dl_of_Q_stage_constants": [dl[C] for C in consts[n:]],
                                   "note": "the Q-stage additive constants are 2^j*d mod r: d is readable from them"})

# (d) squaring vs cyclic shift in F_127
p = 127
rot = lambda x: ((x << 1) | (x >> 6)) & 0x7F  # noqa: E731
sq_is_rot = sum(1 for x in range(1, 127) if (x * x) % p == rot(x))
dbl_is_rot = sum(1 for x in range(0, 127) if (2 * x) % p == rot(x))
res["F127_squaring_vs_rotation"] = {"x in 1..126 with x^2 mod 127 == rotl1(x)": sq_is_rot,
                                    "x in 0..126 with 2x mod 127 == rotl1(x)": dbl_is_rot,
                                    "conclusion": "rotation = doubling (linear), not squaring"}
print(json.dumps(res, indent=1, default=str))
json.dump(res, open(os.path.join(HERE, "out", "v2_curves.json"), "w"), indent=1, default=str)
