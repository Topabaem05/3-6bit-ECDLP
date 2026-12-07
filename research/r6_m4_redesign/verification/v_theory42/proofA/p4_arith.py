"""p4_arith.py -- arithmetic and small exact checks for PART A (own code).

Usage: /Users/topamini/code/양자연구/.venv/bin/python -I -B p4_arith.py out/p4_arith.json
"""
from __future__ import annotations

import itertools
import json
import math
import os
import sys
from fractions import Fraction

HERE = os.path.dirname(os.path.abspath(__file__))


def adjacent_equal(seq):
    return sum(1 for t in range(1, len(seq)) if seq[t] == seq[t - 1])


def main(out):
    res = {}
    a1 = a2 = 1e-7
    res["b"] = max(a2, 9 * a1)
    res["campaign"] = 10 * max(a2, 9 * a1)
    res["thr"] = dict(ln1e7=math.log(1e7), ln1e3=math.log(1e3))
    # floating point step 6 of class (i)
    for eps in (4.4e-16, 4.440892098500626e-16, 2.220446049250313e-16):
        res[f"fp_{eps:.4g}"] = dict(pow_minus_1=math.expm1(6144 * math.log1p(eps)), linear=6144 * eps,
                                    le_2_7e_12=math.expm1(6144 * math.log1p(eps)) <= 2.7e-12)
    # (A1.15)
    res["A1_15"] = math.expm1(math.log(10) / 6144)
    res["need_aKF"] = math.expm1(math.log(1e3) / 6144)
    # (A1.2)
    res["p_v0"] = 1 / (256 * math.sin(math.pi / 32) ** 2)
    # D0 sets: 0-based vs 1-based
    N = 8192
    D0_0 = {t for t in range(N) if t % 8 < 2}
    D0_1 = {t - 1 for t in range(1, N + 1) if t % 8 < 2}     # rule applied to 1-based numbers, mapped to 0-based rows
    res["D0"] = dict(n0_0based=len(D0_0), n0_1based=len(D0_1), equal=D0_0 == D0_1,
                     overlap=len(D0_0 & D0_1), first_rows_0=sorted(D0_0)[:6], first_rows_1=sorted(D0_1)[:6])
    # order guard: E_y = sum n_c (n_c - 1)/N is the exact mean of A_y under a uniform permutation of the multiset
    ex = []
    for ms in [(0, 0, 1, 1, 2), (0, 0, 0, 1, 1, 2, 2), (3, 3, 3, 3, 1), (0, 1, 2, 3), (5, 5, 5, 5, 5, 6, 6, 7)]:
        perms = list(itertools.permutations(ms))
        mean = Fraction(sum(adjacent_equal(p) for p in perms), len(perms))
        n = {c: ms.count(c) for c in set(ms)}
        E = Fraction(sum(v * (v - 1) for v in n.values()), len(ms))
        ex.append(dict(multiset=list(ms), enum_mean=str(mean), formula=str(E), equal=mean == E))
    res["order_guard_E"] = ex
    # theta grid and 1 + theta Y >= 1 - theta_max
    th = [0.05 * 19 ** ((k - 1) / 11) for k in range(1, 13)]
    res["theta"] = dict(first=th[0], last=th[-1], min_one_plus_thetaY=1 - th[-1])
    # (A4.8) floor
    res["A4_8_floor"] = 0.1 / (2 * (2048 + 128)) + 0.9 / (4 * (2048 + 8) ** 2)
    # KL route
    res["kl_route"] = [(8192 * I + math.log(2)) / math.log(1e7) for I in (5.808460919258079e-07, 2.2295453248003937e-06)]
    # (A5.4), 10/17, 1/10!
    res["misc"] = dict(A5_4=35 / 680, ten_over_17=10 / 17, inv10fact=1 / math.factorial(10),
                       H5_pair_margin=math.log(1e7) - 9.263872589828875,
                       H5_indep_margin=math.log(1e7) + 13.506987757424213)
    json.dump(res, open(out, "w"), indent=1)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "out", "p4_arith.json"))
