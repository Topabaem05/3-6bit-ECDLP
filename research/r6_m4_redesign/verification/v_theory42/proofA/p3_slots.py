"""p3_slots.py -- independent check of PART A section A5.3: Remark A5.2 (A5.2)-(A5.3), (A5.4), (A5.5), and the
registered-order statements, by exact enumeration of type placements (own code).

Usage: /Users/topamini/code/양자연구/.venv/bin/python -I -B p3_slots.py out/p3_slots.json

Model (M1)-(M3): 17 slots 0..16; registered order: targets 0-9, controls (2 replica KATs + KF replica) 10-12,
CAL 13-16.  Bad set B (|B| = k) independent of the uniform order.  Bad control -> Job B INVALID; bad CAL -> canary
passes; bad target -> false certification (prob. 1); good target -> none.
Enumeration: all C(17,3) x C(14,4) = 680,680 type placements are equally likely under a uniform permutation of the
17 PUBs (targets interchangeable for the campaign event; per-target slot is uniform).
"""
from __future__ import annotations

import itertools
import json
import math
import os
import sys
from math import comb

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))


def placements():
    slots = range(17)
    out = []
    for ctrl in itertools.combinations(slots, 3):
        rest = [s for s in slots if s not in ctrl]
        for cal in itertools.combinations(rest, 4):
            tgt = [s for s in rest if s not in cal]
            m_ctrl = sum(1 << s for s in ctrl)
            m_tgt = sum(1 << s for s in tgt)
            out.append((m_ctrl, m_tgt))
    return np.array(out, dtype=np.int64)


def p_rand_formula(k):
    if k > 14:
        return 0.0
    return comb(17 - k, 3) / comb(17, 3) * (1 - (comb(4, k) / comb(14, k) if k <= 4 else 0.0))


def campaign_event(PL, Bmask):
    valid = (PL[:, 0] & Bmask) == 0
    hit = (PL[:, 1] & Bmask) != 0
    return float((valid & hit).mean())


def registered(Bmask):
    ctrl = sum(1 << s for s in (10, 11, 12))
    tgt = sum(1 << s for s in range(10))
    return float(((ctrl & Bmask) == 0) and ((tgt & Bmask) != 0))


def wilson(k, n, z=1.959963984540054):
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return [c - h, c + h]


def main(out):
    PL = placements()
    assert len(PL) == comb(17, 3) * comb(14, 4) == 680680
    rng = np.random.default_rng(7)
    rows = []
    ok = True
    for k in range(18):
        first = sum(1 << s for s in range(k))
        last = sum(1 << s for s in range(17 - k, 17))
        e_first, e_last = campaign_event(PL, first), campaign_event(PL, last)
        rnd = []
        for _ in range(5):
            B = rng.choice(17, size=k, replace=False)
            rnd.append(campaign_event(PL, sum(1 << int(s) for s in B)))
        f = p_rand_formula(k)
        a53 = 1 - comb(17 - k, 10) / comb(17, 10) if k <= 7 else 1.0
        # per-target: slot of a fixed target is uniform over 17 -> P(slot in B) = k/17, by enumeration of the
        # per-target slot with all permutations equally likely (exact): fraction of placements weighted by #targets
        tgt_in_B = float(np.mean([bin(int(m) & first).count("1") for m in PL[:, 1]]) / 10) if k else 0.0
        ok &= abs(e_first - f) < 1e-12 and abs(e_last - f) < 1e-12 and all(abs(r - f) < 1e-12 for r in rnd)
        ok &= f <= a53 + 1e-15
        ok &= abs(tgt_in_B - k / 17) < 1e-12
        rows.append(dict(k=k, formula=f, enum_first=e_first, enum_last=e_last, enum_random_B=rnd,
                         A5_3_rhs_minus_10b=a53, per_target_P_slot_in_B=tgt_in_B, k_over_17=k / 17,
                         registered_first=registered(first), registered_last=registered(last)))
    res = dict(n_placements=len(PL), rows=rows, all_ok=bool(ok),
               values={str(k): round(p_rand_formula(k), 4) for k in (1, 2, 4, 5, 7, 10)},
               A5_4=comb(7, 3) / comb(17, 3), A5_4_frac=[comb(7, 3), comb(17, 3)],
               k1_equals_A5_3=abs(p_rand_formula(1) - (1 - comb(16, 10) / comb(17, 10))) < 1e-15,
               wilson_107_2000=wilson(107, 2000), wilson_1645_2000=wilson(1645, 2000),
               wilson_579_2000=wilson(579, 2000), wilson_49_2000=wilson(49, 2000))
    json.dump(res, open(out, "w"), indent=1)
    print(json.dumps({k: v for k, v in res.items() if k != "rows"}, indent=1))
    for r in rows:
        print(r["k"], round(r["formula"], 6), round(r["enum_first"], 6), round(r["enum_last"], 6),
              r["registered_first"], r["registered_last"], round(r["A5_3_rhs_minus_10b"], 4))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "out", "p3_slots.json"))
