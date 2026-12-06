#!/usr/bin/env python3
"""R4 / Goal 6 - tau_cert(r) = 13.81551 + ln(r-1): recomputation and statistical meaning.

  1. Recompute tau_cert for every r and compare with the roadmap/JSONL values. 13.815510557964274 == ln(1e6).
  2. Meaning (proof, category b): the workbench JS defines Lambda(d) = sum_shots ln(P_d(u,v) / P_uniform(u,v))
     with a FIXED eta0 (scoreAllCandidatesRun). Under H0 = uniform noise, E_H0[exp Lambda(d)] = 1 for every d, so by
     Markov (Ville for any stopping rule) P_H0(Lambda(d) >= tau) <= e^-tau; Bonferroni over r-1 keys gives
     P_H0(max_d Lambda(d) >= tau) <= (r-1) e^-tau = 1e-6 at tau = tau_cert. This is NOT Wilks (chi^2 asymptotics of 2 log LR)
     and NOT Sanov (large-deviation exponent); thresholds from Wilks are printed for comparison.
  3. Monte Carlo (executed, small model r=11, 4+4 phase bits, 512 shots like JOB-02):
     a) H0 calibration at testable levels alpha in {0.05, 0.01}: empirical P(max Lambda >= ln((r-1)/alpha)) <= alpha?
     b) structured mis-specification (register swap u<->v, bit-reversed readout): which key is certified and with what
        Lambda - shows that tau_cert bounds only 'noise-only' false certification, not wrong-key certification.
  Model assumption (d, labelled): P_d = eta0 * P_ideal,d + (1-eta0)/256 with P_ideal,d the exact semiclassical-QPE
  distribution of the uniform eigenmode mixture (k uniform in 0..r-1); eta0 = 0.9 for data and model unless stated.
Run: .venv/bin/python -I tau_cert_analysis.py      (writes out/tau_cert.json)
"""
from __future__ import annotations

import json
import math
import pathlib

import numpy as np
from scipy.stats import chi2

HERE = pathlib.Path(__file__).resolve().parent
CLAIMED = {11: 16.12, 13: 16.30, 17: 16.59, 59: 17.88, 113: 18.53, 241: 19.30, 499: 20.03, 983: 20.71}
ALL_R = [11, 13, 17, 19, 41, 59, 113, 241, 499, 983]


def tau(r):
    return 13.815510557964274 + math.log(r - 1)


def fejer(M, delta):
    f = delta - round(delta)
    if abs(f) < 1e-12:
        return 1.0
    return (math.sin(math.pi * M * f) / (M * math.sin(math.pi * f))) ** 2


def p_ideal(r, d, M=16):
    P = np.zeros((M, M))  # P[v, u]
    for k in range(r):
        pu = np.array([fejer(M, k / r - u / M) for u in range(M)])
        pv = np.array([fejer(M, (k * d % r) / r - v / M) for v in range(M)])
        P += np.outer(pv, pu) / r
    return P / P.sum()


def model(r, d, eta, M=16):
    return eta * p_ideal(r, d, M) + (1 - eta) / (M * M)


def bitrev4(x):
    return int(format(x, "04b")[::-1], 2)


def main():
    res = {"ln_1e6": math.log(1e6), "tau_cert": {}, "claimed_match_2dp": {}}
    for r in ALL_R:
        t = tau(r)
        a_bonf = 1e-6 / (r - 1)
        res["tau_cert"][str(r)] = {
            "tau": round(t, 5),
            "bound_P_FP_noise": (r - 1) * math.exp(-t),
            "wilks_1dof_threshold_on_Lambda_alpha_1e-6": round(0.5 * chi2.isf(1e-6, 1), 4),
            "wilks_1dof_bonferroni_threshold_on_Lambda": round(0.5 * chi2.isf(a_bonf, 1), 4),
        }
        if r in CLAIMED:
            res["claimed_match_2dp"][str(r)] = {"claimed": CLAIMED[r], "recomputed": round(t, 2), "match": round(t, 2) == CLAIMED[r]}

    rng = np.random.default_rng(20261206)
    r, d0, eta, N, M = 11, 7, 0.9, 512, 16
    models = {d: model(r, d, eta, M) for d in range(1, r)}
    logratio = {d: np.log(models[d] * M * M) for d in models}  # ln(P_d / P_unif)
    # (a) H0 calibration
    trials = 20000
    alphas = [0.05, 0.01]
    exceed = {a: 0 for a in alphas}
    maxlam = []
    for _ in range(trials):
        counts = rng.multinomial(N, np.full(M * M, 1 / (M * M))).reshape(M, M)
        lam = max(float((counts * logratio[d]).sum()) for d in models)
        maxlam.append(lam)
        for a in alphas:
            if lam >= math.log((r - 1) / a):
                exceed[a] += 1
    res["mc_H0_uniform"] = {"r": r, "shots": N, "trials": trials, "eta0_model": eta,
                            "levels": {str(a): {"threshold": math.log((r - 1) / a), "empirical": exceed[a] / trials,
                                                "bound": a} for a in alphas},
                            "max_Lambda_quantiles": {q: float(np.quantile(maxlam, q)) for q in (0.5, 0.99, 0.999)},
                            "tau_cert": tau(r),
                            "trials_exceeding_tau_cert": int(sum(1 for x in maxlam if x >= tau(r)))}

    # (b) structured mis-specification
    true = models[d0]
    scen = {
        "correct": true,
        "register_swap_u_v": true.T.copy(),
        "bit_reversed_readout": true[np.ix_([bitrev4(v) for v in range(M)], [bitrev4(u) for u in range(M)])],
    }
    out = {}
    for name, Pdata in scen.items():
        wins, cert_wrong, lam_best = {}, 0, []
        T = 2000
        for _ in range(T):
            counts = rng.multinomial(N, Pdata.ravel() / Pdata.sum()).reshape(M, M)
            lams = {d: float((counts * logratio[d]).sum()) for d in models}
            dh = max(lams, key=lams.get)
            wins[dh] = wins.get(dh, 0) + 1
            lam_best.append(lams[dh])
            if dh != d0 and lams[dh] >= tau(r):
                cert_wrong += 1
        out[name] = {"trials": T, "argmax_key_histogram": {str(k): v for k, v in sorted(wins.items())},
                     "P(certify_wrong_key_at_tau_cert)": cert_wrong / T,
                     "median_Lambda_of_argmax": float(np.median(lam_best)),
                     "expected_inverse_key_d0^-1_mod_r": pow(d0, -1, r)}
    res["mc_misspecification"] = {"r": r, "d0": d0, "shots": N, "eta": eta, "scenarios": out}
    # exact identity: swapped-register distribution of key d == distribution of key d^-1 (statistically undetectable)
    res["swap_identity_max_abs_diff"] = max(float(np.max(np.abs(models[d].T - models[pow(d, -1, r)]))) for d in models)
    (HERE / "out").mkdir(exist_ok=True)
    (HERE / "out" / "tau_cert.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
