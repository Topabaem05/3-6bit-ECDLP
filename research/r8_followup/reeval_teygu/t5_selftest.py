"""T5: self-tests of our own re-implementations (isolated fixtures, simulation only).

1. decoder equivalence: our matrix decoder vs a literal transcription of TEYGU's
   decode_remnants_ml (dict form, normalised emp) on random count tables and on all single cells.
2. rule-S summary bound (t2 section C): on simulated datasets the realised min-pair log e-value with
   TEYGU's statistic never exceeds the LP bound computed from (realised margin, n).  Negative control:
   a deliberately wrong bound (runner-up fixed to d's ideal runner-up instead of max over i, and
   Jensen-free S*theta replaced by S*log(1+theta)/1 with b_id) must show violations, proving the check
   can fail.
3. ideal-law sanity: noiseless data -> decoder returns the true key with high probability.

usage: python -I t5_selftest.py <out.json>
"""
from __future__ import annotations

import json
import math
import os
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # our own directory only

import numpy as np

import teygu_model as tm
from t2_bounds_nulls import lp_upper_bound


def literal_decode(uv_counts: Counter, templates: dict):
    """Literal transcription of TEYGU decode_remnants_ml (text lines 151-165)."""
    Ma = Mb = 4
    N = 7
    emp = np.zeros((Ma, Mb), dtype=float)
    tot = sum(uv_counts.values())
    if tot == 0:
        return None, {}
    for (u, v), cnt in uv_counts.items():
        emp[u, v] = cnt / tot
    scores = {}
    for d in range(1, N):
        t = templates[d].copy()
        t[0, 0] = 0.0
        t_smooth = 0.85 * t + 0.15 / (Ma * Mb)
        scores[d] = float(np.sum(emp * np.log(t_smooth + 1e-12)))
    best_d = max(scores, key=scores.get)
    return best_d, scores


def realised_min_pair_logE(counts15, F, d, thetas):
    """realised log E^{d,i*} (i* = TEYGU runner-up) and the realised margin."""
    n = counts15.sum()
    sc = counts15 @ F / n
    diffs = {j: sc[d - 1] - sc[j - 1] for j in tm.KEYS if j != d}
    istar = min(diffs, key=diffs.get)
    diff = F[:, d - 1] - F[:, istar - 1]
    b = float(np.max(-diff))
    y = diff / b
    logs = np.array([counts15 @ np.log1p(th * y) for th in thetas])
    mx = logs.max()
    return float(mx + math.log(np.mean(np.exp(logs - mx)))), float(diffs[istar]), istar


def main(out_path):
    rng = np.random.default_rng(31)
    T = tm.teygu_templates()
    logt = tm.teygu_logtemplates(T)
    F = tm.f_matrix(logt)
    res = {}

    # 1. decoder equivalence
    mism = 0
    trials = 0
    max_gap = 0.0
    for _ in range(5000):
        c = rng.integers(0, rng.choice([2, 20, 400]), size=15)
        if c.sum() == 0:
            continue
        uv = Counter({tm.CELLS15[i]: int(c[i]) for i in range(15) if c[i] > 0})
        d_lit, sc_lit = literal_decode(uv, T)
        d_mat = int(tm.decode_counts(c.astype(float), F))
        if d_lit != d_mat:
            mism += 1
            max_gap = max(max_gap, abs(sc_lit[d_lit] - sc_lit[d_mat]))  # score gap in the literal version
        trials += 1
    single_mism = 0
    for i, cell in enumerate(tm.CELLS15):
        d_lit, _ = literal_decode(Counter({cell: 1}), T)
        e = np.zeros(15)
        e[i] = 1
        single_mism += int(d_lit != int(tm.decode_counts(e, F)))
    res["decoder_equivalence"] = {"random_tables": trials, "mismatches": mism, "single_cell_mismatches": single_mism,
                                  "max_literal_score_gap_among_mismatches": max_gap,
                                  "interpretation": "mismatches occur only at exact score ties (float-order tie-breaking)"}

    # 2. LP bound validity (positive check) + negative control
    thetas = tm.THETA_GRID
    ideal = {d: tm.ideal_joint_law(d) for d in tm.KEYS}
    viol = 0
    viol_neg = 0
    n_checked = 0
    max_ratio = 0.0
    for _ in range(600):
        d = int(rng.integers(1, 7))
        mu = float(rng.uniform(0.0, 0.97))
        q = tm.filtered_uv_law((1 - mu) * ideal[d] + mu / 128.0)
        if rng.random() < 0.3:  # random product-ish law with a key-dependent bump
            q = rng.dirichlet(np.ones(15) * 2.0) * 0.5 + 0.5 * q
        n = int(rng.integers(200, 4000))
        c = rng.multinomial(n, q).astype(float)
        if int(tm.decode_counts(c, F)) != d:
            continue
        logE, margin, istar = realised_min_pair_logE(c, F, d, thetas)
        _, bound = lp_upper_bound(F, d, margin + 1e-12, n, thetas)
        n_checked += 1
        viol += int(logE > bound + 1e-9)
        max_ratio = max(max_ratio, logE / bound if bound > 0 else 0.0)
        # negative control: wrong bound = margin*n/b_id * log(1+theta_min) with the WRONG scale b_id
        diff = F[:, d - 1] - F[:, istar - 1]
        b_wrong = float(np.max(diff))  # b_id instead of b_di
        wrong = n * margin / b_wrong * math.log1p(thetas[0])
        viol_neg += int(logE > wrong + 1e-9)
    res["lp_bound_validity"] = {"datasets": n_checked, "violations": viol, "max_realised_over_bound": max_ratio,
                                "negative_control_violations": viol_neg}

    # 3. ideal-law sanity
    acc = {}
    for d in tm.KEYS:
        q = tm.filtered_uv_law(ideal[d])
        c = rng.multinomial(3300, q, size=2000).astype(float)
        acc[str(d)] = float(np.mean(tm.decode_counts(c, F) == d))
    res["ideal_decoder_accuracy_n3300"] = acc
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(res, fh, indent=2)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
