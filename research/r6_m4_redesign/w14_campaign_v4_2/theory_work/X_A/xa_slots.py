"""xa_slots.py -- exact slot combinatorics for PART A section A5 (Job B PUB-order randomisation).

Usage:  python -I -B xa_slots.py out/xa_slots.json

Stylised slot model (the one behind the observed 5.4 % in H8 and (A5.4)): 17 Job B slots 0..16; registered order =
10 targets (slots 0-9), replica KAT, replica KAT, KF replica (10-12), CALA-CALD (13-16).  A bad slot set B is fixed
independently of the seed.  A replica KAT or the KF replica in a bad slot makes Job B INVALID; a CAL in a bad slot
passes its canary; a target in a bad slot is falsely certified with probability 1; a target in a good slot never.
Campaign false certification <=> no control (2 KATs + KF) in B and at least one target in B.
Computed exactly by enumerating all C(17, 3) * C(14, 4) placements of the controls and the CALs (targets fill the
rest), for B = the first k slots and B = the last k slots, k = 0..17, under (a) the uniform random order, (b) the
registered order.  Also the right-hand side of (A5.3) for comparison.
"""
from __future__ import annotations

import itertools
import json
import math
import sys


def campaign_fc_random(B):
    S = range(17)
    tot = good = 0
    for ctrl in itertools.combinations(S, 3):
        rest = [s for s in S if s not in ctrl]
        for cal in itertools.combinations(rest, 4):
            tgt = [s for s in rest if s not in cal]
            tot += 1
            if not (set(ctrl) & B) and (set(tgt) & B):
                good += 1
    return good / tot


def campaign_fc_registered(B):
    tgt, ctrl = set(range(10)), {10, 11, 12}
    return 1.0 if (not (ctrl & B) and (tgt & B)) else 0.0


def main(out):
    rows = []
    for k in range(18):
        for name, B in (("first", set(range(k))), ("last", set(range(17 - k, 17)))):
            r = campaign_fc_random(B)
            g = campaign_fc_registered(B)
            rhs = min(1.0, 1 - math.comb(17 - k, 10) / math.comb(17, 10))
            rows.append(dict(k=k, B=name, random=r, registered=g, A5_3_rhs_minus_10b=rhs))
    worse = [r for r in rows if r["random"] > r["registered"] + 1e-12]
    res = dict(rows=rows, n_cases_random_worse=len(worse),
               examples_random_worse=[r for r in worse if r["k"] in (1, 4, 7)],
               first10=[r for r in rows if r["B"] == "first" and r["k"] == 10][0],
               first5=[r for r in rows if r["B"] == "first" and r["k"] == 5][0])
    with open(out, "w") as f:
        json.dump(res, f, indent=1)
    for r in rows:
        if r["k"] in (1, 2, 4, 5, 7, 10):
            print(r)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "out/xa_slots.json")
