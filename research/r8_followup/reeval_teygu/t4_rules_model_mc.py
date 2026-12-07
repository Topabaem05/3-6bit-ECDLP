"""T4 (INTERPRETATION): would our certification rule have certified TEYGU's keys if the hardware
law were the depolarising model fitted to TEYGU's published margins (t2, model B)?

Rule used: a rule-S-style decision (our frozen structure, adapted to M_a = M_b = 4, N = 7):
  pairwise e-processes E^{di} = mean_k prod_t (1 + theta_k Y_di(x_t)), 12-point geometric theta grid
  0.05..0.95, Y_di = (s_d - s_i)/b_di; certify d iff min_i E^{di} >= 1/alpha1, no other key passes all
  its pairs, and an independence e-value E_I >= 1/alpha2 (index split D0 = 1/4; Q-hat = 0.99*[(1-mu)P_j0 +
  mu/16] + 0.01/16 fitted on D0 by grid ML over (j0, mu); denominator = D1 product MLE).
  alpha1 = alpha2 = 1e-7 (per-key false-certification bound <= max(alpha2, 5 alpha1) = 5e-7).
Two statistics s: TEYGU's template log-score (their f) and a double-centred log(0.5 P_j + 0.5/16).
Shots: the kept (st < 7) count of each TEYGU circuit, and 4x that count.

usage: python -I t4_rules_model_mc.py <t2_bounds_nulls.json> <out.json> [reps]
"""
from __future__ import annotations

import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # our own directory only

import numpy as np

import teygu_model as tm

LOG_T = math.log(1e7)
THETAS = tm.THETA_GRID
MU_GRID = np.linspace(0.0, 1.0, 101)


def double_centre(f44):
    return f44 - f44.mean(axis=1, keepdims=True) - f44.mean(axis=0, keepdims=True) + f44.mean()


def pair_logE(counts16, stat, d, i):
    diff = (stat[d] - stat[i]).reshape(-1)
    b = float(np.max(-diff))
    y = diff / b
    G = np.log1p(np.outer(THETAS, y))  # (K, 16)
    logs = G @ counts16.T  # (K, reps)
    mx = logs.max(axis=0)
    return mx + np.log(np.mean(np.exp(logs - mx), axis=0))


def indep_logE(c0, c1, P16):
    """universal-inference independence e-value (single uniform-background component)."""
    reps = c0.shape[0]
    # fit (j0, mu) on D0 by ML
    best_ll = np.full(reps, -np.inf)
    best_q = np.zeros((reps, 16))
    for j in tm.KEYS:
        for mu in MU_GRID:
            q = 0.99 * ((1 - mu) * P16[j].reshape(-1) + mu / 16.0) + 0.01 / 16.0
            ll = c0 @ np.log(q)
            upd = ll > best_ll
            best_ll[upd] = ll[upd]
            best_q[upd] = q
    num = np.sum(c1 * np.log(best_q), axis=1)
    c1g = c1.reshape(reps, 4, 4)
    a = c1g.sum(axis=2)
    bb = c1g.sum(axis=1)
    n1 = c1.sum(axis=1, keepdims=True)
    with np.errstate(divide="ignore", invalid="ignore"):
        la = np.where(a > 0, a * np.log(a / n1), 0.0).sum(axis=1)
        lb = np.where(bb > 0, bb * np.log(bb / n1), 0.0).sum(axis=1)
    return num - (la + lb)


def certify_prob(law16, d, n, stat, P16, reps, rng):
    c0 = rng.multinomial(n // 4, law16.reshape(-1), size=reps).astype(float)
    c1 = rng.multinomial(n - n // 4, law16.reshape(-1), size=reps).astype(float)
    c = c0 + c1
    passes = {}
    for j in tm.KEYS:
        ok = np.ones(reps, dtype=bool)
        for i in tm.KEYS:
            if i != j:
                ok &= pair_logE(c, stat, j, i) >= LOG_T
        passes[j] = ok
    eI = indep_logE(c0, c1, P16) >= LOG_T
    others = np.zeros(reps, dtype=bool)
    for j in tm.KEYS:
        if j != d:
            others |= passes[j]
    cert_true = passes[d] & ~others & eI
    cert_wrong = others & eI
    return float(cert_true.mean()), float(cert_wrong.mean()), float(passes[d].mean()), float(eI.mean())


def main(t2_path, out_path, reps):
    rng = np.random.default_rng(99)
    t2 = json.loads(open(t2_path, encoding="utf-8").read())
    T = tm.teygu_templates()
    logt = tm.teygu_logtemplates(T)
    ideal = {d: tm.ideal_joint_law(d) for d in tm.KEYS}
    P16 = {d: ideal[d].sum(axis=2) for d in tm.KEYS}
    stats = {"teygu_template": {d: logt[d] for d in tm.KEYS},
             "double_centred_ideal": {d: double_centre(np.log(0.5 * P16[d] + 0.5 / 16)) for d in tm.KEYS}}
    out = {"note": "INTERPRETATION: model law = (1-mu) P_ideal(u,v|d) + mu/16 with mu fitted to the published margin (t2 model B)",
           "reps": reps, "rows": []}
    for row in t2["D_model_interpretation"]["rows"]:
        d = row["true_d"]
        mu = row["modelB_uv_depol"]["mu_fit_margin"]
        n_kept = int(round(row["our_standard_under_modelB"]["kept_shots_available"]))
        law = (1 - mu) * P16[d] + mu / 16.0
        e = {"blind_idx": row["blind_idx"], "true_d": d, "mu": mu, "n_kept": n_kept, "results": {}}
        for sname, st in stats.items():
            for mult in (1, 4):
                pt, pw, pp, pi = certify_prob(law, d, n_kept * mult, st, P16, reps, rng)
                e["results"][f"{sname}_n{mult}x"] = {"n": n_kept * mult, "P_certify_true": pt, "P_certify_wrong": pw,
                                                     "P_all_pairs_true": pp, "P_independence_pass": pi}
        out["rows"].append(e)
        print(d, "mu=%.3f n=%d" % (mu, n_kept), {k: round(v["P_certify_true"], 3) for k, v in e["results"].items()})
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 1000)
