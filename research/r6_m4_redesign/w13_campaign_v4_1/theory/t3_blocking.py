"""t3_blocking.py -- exact (no Monte Carlo) toy checks of Lemma B, Lemma S and Proposition 6 of THEOREM_v4_1.md.

Usage: python -I -B t3_blocking.py out/t3_blocking.json
Toy pair test (THEOREM.md section 0): shots Y_t in {+1, -1}, the registered theta grid (12 geometric points
0.05..0.95, equal weights), E_N = mean_k prod_t (1 + theta_k Y_t), N = 256, loose alpha = 0.05 so that probabilities
are visible.  FC^S := {E_N >= 1/alpha} (the one pair test (j, d) that every false certification of j needs).
  Lemma B, correct cases : an F_0-measurable gate that selects the worst conditional law; a data-dependent block.
  Lemma B, incorrect     : (X1) re-run Job B until certified (not blocking-only); (X2) report argmax when not
                           certified (changes the reported key).
  Lemma S                : uniform PUB order over S = 17 slots, a bad slot set of size k.
  Proposition 6, correct : non-adaptive drift (independent shots, laws fixed in advance, time average E[Y] <= 0).
  Proposition 6, incorrect: adaptive drift (law of the second half depends on E_{N/2}), path-averaged E[Y] = 0.
"""
from __future__ import annotations

import math
import os
import sys

import numpy as np
from scipy.stats import binom

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tlib as T  # noqa: E402

THETAS = np.geomspace(0.05, 0.95, 12)
ALPHA = 0.05
N = 256


def log_e_of_k(n, k):
    """log E_n for k shots with Y = +1 out of n (vectorised over k)."""
    k = np.asarray(k, float)
    terms = k[:, None] * np.log1p(THETAS)[None, :] + (n - k)[:, None] * np.log1p(-THETAS)[None, :]
    return T.logmeanexp(terms, 1)


def p_fc_binom(p, n=N, alpha=ALPHA):
    k = np.arange(n + 1)
    return float(binom.pmf(k, n, p)[log_e_of_k(n, k) >= math.log(1 / alpha)].sum())


def poisson_binomial(ps):
    dist = np.zeros(len(ps) + 1)
    dist[0] = 1.0
    for i, p in enumerate(ps):
        new = dist * (1 - p)
        new[1:] += dist[:-1] * p
        dist = new
    return dist


def lemma_b():
    pf = {p: p_fc_binom(p) for p in (0.5, 0.45, 0.4)}
    # (B1) latent state Z, gate data G ~ Bin(64, q_Z), pass iff G >= 32; target law p_0 = 0.5 (boundary), p_1 = 0.4
    nA = 64
    q = {0: 0.6, 1: 0.4}
    pz = {0: 0.5, 1: 0.5}
    ptgt = {0: 0.5, 1: 0.4}
    ppass = {z: float(binom.sf(31, nA, q[z])) for z in (0, 1)}
    joint = sum(pz[z] * ppass[z] * pf[ptgt[z]] for z in (0, 1))
    p_pass = sum(pz[z] * ppass[z] for z in (0, 1))
    b1 = dict(P_pass=p_pass, P_pass_and_FC=joint, P_FC_given_pass=joint / p_pass, bound=ALPHA,
              perfect_selector_P_FC_given_pass=pf[0.5])
    # (B2) data-dependent block of the target itself: report only if k is even
    k = np.arange(N + 1)
    fc = log_e_of_k(N, k) >= math.log(1 / ALPHA)
    pk = binom.pmf(k, N, 0.5)
    b2 = dict(P_FC=float(pk[fc].sum()), P_report_and_FC=float(pk[fc & (k % 2 == 0)].sum()), bound=ALPHA)
    # (X1) incorrect: re-run until certified, up to K attempts, fresh data each time
    p0 = pf[0.5]
    x1 = {str(K): 1 - (1 - p0) ** K for K in (1, 2, 5, 10, 20, 50)}
    kmin = next(K for K in range(1, 10000) if 1 - (1 - p0) ** K > ALPHA)
    # (X2) incorrect: when not certified, report d_hat = argmax (j iff k > N/2; tie -> smaller key d)
    x2 = float(pk[(k > N / 2)].sum())
    return dict(P_FC_boundary=p0, P_FC_by_p={str(p): v for p, v in pf.items()}, B1_F0_gate=b1,
                B2_data_dependent_block=b2, X1_rerun_until_certified=dict(P_FC_by_K=x1, min_K_exceeding_alpha=kmin),
                X2_report_argmax_when_not_certified=dict(P_wrong_report=x2, bound=ALPHA),
                ok_correct=bool(b1["P_FC_given_pass"] <= ALPHA and joint <= ALPHA and b2["P_report_and_FC"] <= ALPHA),
                incorrect_exceeds=bool(x1["50"] > ALPHA and x2 > ALPHA))


def lemma_s():
    S = 17
    p0 = p_fc_binom(0.5)
    rows = []
    for kbad in (0, 1, 3, 10, 17):
        rand = kbad / S * 1.0 + (1 - kbad / S) * p0          # worst case: FC prob 1 in a bad slot
        fixed = 1.0 if kbad > 0 else p0                     # adversarial fixed order puts the target in a bad slot
        rows.append(dict(bad_slots=kbad, P_FC_uniform_order=rand, bound=ALPHA + kbad / S, P_FC_fixed_bad_order=fixed))
    return dict(S=S, rows=rows, ok=all(r["P_FC_uniform_order"] <= r["bound"] + 1e-15 for r in rows))


def prop6():
    k = np.arange(N + 1)
    thr = math.log(1 / ALPHA)
    le = log_e_of_k(N, k)
    cases = {}
    t = np.arange(N)
    seqs = {
        "constant 0.5 (class ii boundary)": np.full(N, 0.5),
        "sinusoid 0.5 + 0.3 sin": 0.5 + 0.3 * np.sin(2 * np.pi * t / N),
        "step 0.8 then 0.2": np.where(t < N // 2, 0.8, 0.2),
        "step 1.0 then 0.0": np.where(t < N // 2, 1.0, 0.0),
        "ramp 0.2 -> 0.8": np.linspace(0.2, 0.8, N),
        "step 0.9 then 0.05 (mean < 0.5)": np.where(t < N // 2, 0.9, 0.05),
    }
    for name, ps in seqs.items():
        dist = poisson_binomial(ps)
        EN = float(np.mean([np.prod(1 + th * (2 * ps - 1)) for th in THETAS]))
        cases[name] = dict(mean_EY=float((2 * ps - 1).mean()), E_EN_exact=EN, E_EN_via_dist=float((dist * np.exp(le)).sum()),
                           amgm_bound=float(np.mean([(1 + th * (2 * ps - 1).mean()) ** N for th in THETAS])),
                           P_FC=float(dist[le >= thr].sum()), bound=ALPHA)
    ok = all(c["P_FC"] <= ALPHA and c["E_EN_exact"] <= c["amgm_bound"] + 1e-12 <= 1 + 1e-12 for c in cases.values())
    # incorrect: adaptive drift.  First half p = 0.5.  If E_{N/2} >= c_lvl: p_hi for the second half, else p_lo chosen so
    # that the path-averaged mean of Y over all N shots is exactly 0.
    h = N // 2
    k1 = np.arange(h + 1)
    p1 = binom.pmf(k1, h, 0.5)
    le1 = log_e_of_k(h, k1)
    rows = []
    for c_lvl, p_hi in ((2.0, 0.75), (4.0, 0.8), (1.0, 0.7)):
        hi = le1 >= math.log(c_lvl)
        P_hi = float(p1[hi].sum())
        # E[sum Y] over second half = h (P_hi (2 p_hi - 1) + (1 - P_hi)(2 p_lo - 1)) = 0
        p_lo = 0.5 - P_hi * (2 * p_hi - 1) / (2 * (1 - P_hi))
        pfc = 0.0
        k2 = np.arange(h + 1)
        for kk, w, is_hi in zip(k1, p1, hi):
            pp = p_hi if is_hi else p_lo
            tot = kk + k2
            lefinal = log_e_of_k(N, tot)
            pfc += w * float(binom.pmf(k2, h, pp)[lefinal >= thr].sum())
        mean_EY = 0.5 * 0.0 + 0.5 * (P_hi * (2 * p_hi - 1) + (1 - P_hi) * (2 * p_lo - 1))
        rows.append(dict(level=c_lvl, p_hi=p_hi, P_hi=P_hi, p_lo=p_lo, path_avg_EY=mean_EY, P_FC=pfc, bound=ALPHA))
    return dict(non_adaptive=cases, ok_non_adaptive=bool(ok), adaptive_incorrect=rows,
                adaptive_exceeds=bool(max(r["P_FC"] for r in rows) > ALPHA))


def main(out):
    res = dict(toy=dict(N=N, alpha=ALPHA, thetas=THETAS.tolist()), lemma_B=lemma_b(), lemma_S=lemma_s(), prop6=prop6())
    T.dump(res, out)
    lb, ls, p6 = res["lemma_B"], res["lemma_S"], res["prop6"]
    print("P_FC boundary", lb["P_FC_boundary"], "B1", lb["B1_F0_gate"], "B2", lb["B2_data_dependent_block"])
    print("X1", lb["X1_rerun_until_certified"], "X2", lb["X2_report_argmax_when_not_certified"])
    print("lemma S", ls)
    for k, v in p6["non_adaptive"].items():
        print("prop6", k, {kk: round(vv, 6) for kk, vv in v.items()})
    print("adaptive", p6["adaptive_incorrect"])
    print("ok_correct", lb["ok_correct"], "incorrect_exceeds", lb["incorrect_exceeds"], "S ok", ls["ok"],
          "prop6 ok", p6["ok_non_adaptive"], "adaptive exceeds", p6["adaptive_exceeds"])


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(T.OUT, "t3_blocking.json"))
