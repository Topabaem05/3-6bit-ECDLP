#!/usr/bin/env python3
"""s1_marginal_independence.py - Goal 1.

(a) What suite_v4 feeds its decoder: exact (infinite-shot) Born probabilities of the single
    eigenphase s*d/r (eigenmode k = 1), computed from the secret d.  We re-implement
    qpe_born_probs exactly as in the suite and show these inputs depend on d.
(b) Theorem check: for prime r the b-register marginal of the real Shor experiment,
    P(v|d,s) = (1/r) sum_k F_M(k s d / r - v/M), is independent of d (computed directly, by brute
    force over k, without using the bijection argument), for r in {499, 983}, every d in [1, r-1],
    s in {1, 8, 64} and M in {16, 2^ceil(log2 r), 2^(ceil(log2 r)+2)}.
(c) Mutual information per shot (uniform prior on d in [1, r-1]):
      I(d; v) for the real b-marginal (= 0),  I(d; (u,v)) for the real joint outcome,
      I(d; b) for the suite's single-phase model (one shot of the 16-bin register).
Writes results_s1.json.
"""
from __future__ import annotations

import json
import math
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import r2_model as R  # noqa: E402

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results_s1.json")


def qpe_born_probs_suite(phi: float, L: int = 16) -> list[float]:
    """Verbatim re-implementation of shor_ecdlp_research_suite_v4.qpe_born_probs."""
    probs = [0.0] * L
    for b in range(L):
        diff = (phi - b / L) % 1.0
        if diff > 0.5:
            diff -= 1.0
        probs[b] = 1.0 if abs(diff) < 1e-12 else (math.sin(math.pi * L * diff) / (L * math.sin(math.pi * diff))) ** 2
    return probs


def entropy(p):
    p = p[p > 0]
    return float(-(p * np.log(p)).sum())


def main():
    t0 = time.time()
    res = {"script": "s1_marginal_independence.py"}

    # (a) suite inputs
    suite = {}
    for r, d in [(499, 317), (983, 619)]:
        H = np.array([[qpe_born_probs_suite(((s * dd) % r) / r, 16) for s in (1, 8, 64)] for dd in range(1, r)])
        # how different are suite inputs of neighbouring keys? (TVD summed over the 3 runs)
        tv_next = 0.5 * np.abs(H[1:] - H[:-1]).sum(axis=(1, 2))
        corr = np.array([R.b_marginal(r, d, 16, s) for s in (1, 8, 64)])
        suite[f"r={r}"] = {
            "suite_input_d*_run_s=1": [round(x, 6) for x in H[d - 1, 0]],
            "correct_b_marginal_any_d_run_s=1": [round(x, 6) for x in corr[0]],
            "TVD(suite input, correct marginal) for d*, per run": [float(0.5 * np.abs(H[d - 1, j] - corr[j]).sum()) for j in range(3)],
            "min over d of sum_runs TVD(suite input(d), suite input(d+1))": float(tv_next.min()),
            "suite inputs pairwise distinct for all d": bool(len({tuple(np.round(h.ravel(), 12)) for h in H}) == r - 1),
        }
    res["suite_inputs"] = suite

    # (b) d-independence of the b-marginal, brute force
    marg = {}
    for r in (499, 983):
        mc = math.ceil(math.log2(r))
        for M in (16, 1 << mc, 1 << (mc + 2)):
            B = R.kernel_matrix(r, M)
            k = np.arange(r)
            ref = B[k].sum(axis=0) / r  # d = 1, s = 1
            maxdev = 0.0
            for s in (1, 8, 64):
                for d in range(1, r):
                    pv = B[(k * s * d) % r].sum(axis=0) / r
                    maxdev = max(maxdev, float(np.abs(pv - ref).max()))
            # a-register marginal does not involve d at all; sanity: equals ref (same kernel) when Ma = Mb
            marg[f"r={r},M={M}"] = {"keys_checked": r - 1, "runs_s": [1, 8, 64],
                                    "max_abs_dev_over_all_d_s_v": maxdev, "max_P": float(ref.max()),
                                    "min_P": float(ref.min())}
    res["b_marginal_independence"] = marg

    # (c) mutual information per shot
    mi = {}
    for r in (499, 983):
        mc = math.ceil(math.log2(r))
        for m in (4, mc):
            M = 1 << m
            A = R.kernel_matrix(r, M)
            B = R.kernel_matrix(r, M)
            k = np.arange(r)
            mix = np.zeros(M * M)
            Hsum = 0.0
            for d in range(1, r):
                P = ((A.T @ B[(k * d) % r]) / r).ravel()
                mix += P
                Hsum += entropy(P)
            mix /= (r - 1)
            I_joint = entropy(mix) - Hsum / (r - 1)
            ent = {"I(d;(u,v)) nats/shot": I_joint, "I(d;v) nats/shot": 0.0,
                   "ln(r-1)": math.log(r - 1),
                   "Fano-type lower bound on shots ~ ln(r-1)/I": math.log(r - 1) / I_joint}
            if m == 4:
                # suite single-phase model: one shot of the 16-bin register for phase d/r (run s=1)
                Hs = np.array([qpe_born_probs_suite((dd % r) / r, 16) for dd in range(1, r)])
                ent["suite_model_I(d;b) nats/shot (k=1 fixed, s=1)"] = entropy(Hs.mean(0)) - float(np.mean([entropy(h) for h in Hs]))
            mi[f"r={r},m={m}"] = ent
    res["mutual_information"] = mi
    res["elapsed_s"] = time.time() - t0
    with open(OUT, "w") as f:
        json.dump(res, f, indent=2)
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
