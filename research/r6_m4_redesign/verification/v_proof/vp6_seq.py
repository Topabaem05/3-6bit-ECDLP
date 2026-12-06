"""vp6_seq.py -- W6a's per-shot paths (pair_log_e_sequential, first_crossing, decide_cells, counts_from_cells) versus
an OWN per-shot computation (cumulative sums of log(1 + theta Y) per theta, logsumexp) on random shot sequences.
Run: /Users/topamini/code/양자연구/.venv/bin/python -I vp6_seq.py
"""
import json
import math
import os
import sys

import numpy as np
from scipy.special import logsumexp

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import vp_rule as V  # noqa: E402

sys.path.insert(0, "/Users/topamini/code/양자연구/research/r6_m4_redesign/w6_rigorous")
import rule_s as S  # noqa: E402  (object under test)

W4 = "/Users/topamini/code/양자연구/research/r6_m4_redesign/w4_eval/out/s2_noise.npz"


def own_seq(rs, cells, j):
    """(n, 9) running log E_{j,i}, i != j in increasing order."""
    out = []
    for i in range(10):
        if i == j - 1:
            continue
        L = rs.L[j - 1, i][:, cells]  # (K, n)
        C = np.cumsum(L, axis=1)
        out.append(logsumexp(C + rs.logw[:, None], axis=0))
    return np.array(out).T


def main():
    mine = V.MyRuleS()
    rs = S.RuleS(design="L-direct/T5/(4,4)")
    z = np.load(W4)
    rng = np.random.default_rng(99)
    res = dict(max_abs_diff_seq=0.0, first_crossing_disagree=0, decide_cells_disagree=0, counts_disagree=0, n_seq=0,
               n_crossed=0)
    t1 = math.log(1e7)
    for rep in range(60):
        d = int(rng.integers(1, 11))
        Q = z[f"L-direct|T5|4,4|{d}|K-median"].ravel() if rep % 3 else V.ideal(d).ravel()
        N = int(rng.choice([7, 100, 1000, 4000]))
        cells = rng.choice(256, size=N, p=Q / Q.sum())
        for j in [d, 1 + (d % 10)]:
            A = own_seq(mine, cells, j)
            B = np.asarray(rs.pair_log_e_sequential(cells, j))
            res["max_abs_diff_seq"] = max(res["max_abs_diff_seq"], float(np.abs(A - B).max()))
            hit = np.all(A >= t1, axis=1)
            fc_own = int(np.argmax(hit) + 1) if hit.any() else math.inf
            fc_w = rs.first_crossing(cells, j)
            # W6a semantics (docstring): every one of the 9 tests has crossed at least once (not necessarily together)
            ever = A >= t1
            fc_ever = int(np.max(np.argmax(ever, axis=0) + 1)) if ever.any(0).all() else math.inf
            res["n_crossed"] += int(hit.any())
            res["first_crossing_disagree"] += int(fc_own != fc_w)
            res["first_crossing_disagree_ever_semantics"] = res.get("first_crossing_disagree_ever_semantics", 0) + int(fc_ever != fc_w)
            res["n_ever_before_simultaneous"] = res.get("n_ever_before_simultaneous", 0) + int(fc_ever < fc_own)
            res["n_seq"] += 1
        f0, a0, b0 = mine.counts_from_cells(cells)
        f1, a1, b1 = rs.counts_from_cells(cells)
        res["counts_disagree"] += int(not (np.array_equal(f0, np.ravel(f1)) and np.array_equal(a0, np.ravel(a1))
                                           and np.array_equal(b0, np.ravel(b1))))
        dm = mine.decide_batch(f0, a0, b0)
        dw = rs.decide_cells(cells)
        res["decide_cells_disagree"] += int(bool(dm["certified"][0]) != dw["certified"] or int(dm["cert_key"][0]) != dw["cert_key"])
    with open(os.path.join(HERE, "out", "vp6_seq.json"), "w") as fh:
        json.dump(res, fh, indent=1)
    print(res)


if __name__ == "__main__":
    main()
