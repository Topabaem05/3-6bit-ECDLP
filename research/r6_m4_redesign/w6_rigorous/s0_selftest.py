"""s0_selftest.py -- implementation self-tests of rule_s.py with the FROZEN rule.
 1 frozen file sha256 matches prereg_rule_s.sha256; rule loads for both designs
 2 vis model with V = 1 equals W2 ideal_joint; vis laws sum to 1 and are > 0
 3 Y_ji >= -1, b_ji > 0, theta in [0, 1)
 4 count-based pair log-e == per-shot sequential path (final value) == direct product formula (small N, float128-free)
 5 decide_cells == decide(counts) with the pre-registered split
 6 no overflow: N = 1e9 counts (huge) give finite log-e values
 7 double-centring lemma: E_{pa x pb}[h] == sum (pa - 1/16)(pb - 1/16) h for random product laws
 8 independence e-value: log E_I <= log of the same mixture against the TRUE product law (product-MLE inequality)
 9 noiseless ideal data of every key certify the right key with N = 256 shots; swapped data (u<->v) certify d^-1
Output: out/s0_selftest.json
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s0_selftest.py
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rule_s as S  # noqa: E402

D = S.D


def main():
    res = {}
    h = open(os.path.join(HERE, "prereg_rule_s.sha256")).read().split()[0]
    res["1_sha256_match"] = h == S.file_sha256(S.PREREG_PATH)
    rsL = S.RuleS(design="L-direct/T5/(4,4)")
    rsH = S.RuleS(design="H-direct/T5/(4,4)")
    res["2_vis_V1_vs_ideal_maxabs"] = float(np.abs(S.vis_models([1] * 4, [1] * 4) - S.ideal_models()).max())
    Pv = S.vis_models(rsL.cfg["designs"]["L-direct/T5/(4,4)"]["Va"], rsL.cfg["designs"]["L-direct/T5/(4,4)"]["Vb"])
    res["2_vis_sum_minus_1_maxabs"] = float(np.abs(Pv.sum(1) - 1).max())
    res["2_vis_min"] = float(Pv.min())
    res["3_Ymin"] = float(min(rsL.Y.min(), rsH.Y.min()))
    res["3_bmin"] = float(min(rsL.b.min(), rsH.b.min()))
    res["3_theta"] = [float(rsL.theta.min()), float(rsL.theta.max())]
    rng = np.random.default_rng(1)
    z = np.load(os.path.join(HERE, "out", "s4_ldirect_laws.npz"))
    Q = z["L-direct|T5|4,4|7|K-median"].ravel()
    Q = Q / Q.sum()
    cells = rng.choice(256, size=3000, p=Q)
    full, d0, d1 = rsL.counts_from_cells(cells)
    LE = rsL.pair_log_e(full)[0]
    seq = rsL.pair_log_e_sequential(cells, 7)[-1]
    others = [i for i in range(10) if i != 6]
    direct = []
    for i in others:
        p = rsL.pairs.index((6, i))
        terms = [np.sum(np.log1p(th * rsL.Y[p][cells])) for th in rsL.theta]
        direct.append(float(np.log(np.sum(np.exp(np.array(terms) + rsL.logw)))))
    res["4_count_vs_seq_maxabs"] = float(np.abs(LE[6, others] - seq).max())
    res["4_count_vs_direct_maxabs"] = float(np.abs(LE[6, others] - np.array(direct)).max())
    a = rsL.decide_cells(cells)
    b = rsL.decide(full, d0, d1)
    res["5_decide_cells_eq_counts"] = a == b
    res["5_first_crossing_key7"] = rsL.first_crossing(cells, 7)
    big = np.round(Q * 1e9)
    LEb = rsL.pair_log_e(big)
    LIb = rsL.log_e_indep(np.zeros_like(big), big)
    res["6_huge_N_finite"] = bool(np.all(np.isfinite(LEb[~np.isnan(LEb)])) and np.all(np.isfinite(LIb)))
    errs = []
    for _ in range(200):
        pa, pb = rng.dirichlet(np.ones(16)), rng.dirichlet(np.ones(16))
        B = np.outer(pa, pb).ravel()
        lhs = rsL.f @ B
        rhs = np.array([np.sum(np.outer(pa - 1 / 16, pb - 1 / 16).ravel() * rsL.f[j]) for j in range(10)])
        errs.append(np.abs(lhs - rhs).max())
    res["7_centring_lemma_maxabs"] = float(max(errs))
    worst = -np.inf
    for _ in range(50):
        pa, pb = rng.dirichlet(np.ones(16)), rng.dirichlet(np.ones(16))
        B = np.outer(pa, pb).ravel()
        c = rng.multinomial(4000, B).astype(float)[None, :]
        LI = rsL.log_e_indep(np.zeros_like(c), c)[0]
        num_minus_true = LI + float(np.sum(c * np.log(np.where(c > 0, B, 1.0))))
        # LI = num - den(MLE) <= num - loglik_true  <=>  den(MLE) >= loglik_true
        C = c.reshape(16, 16)
        den = S._xlogx_over_n(C.sum(1)[None, :], np.array([4000.0]))[0] + S._xlogx_over_n(C.sum(0)[None, :], np.array([4000.0]))[0]
        worst = max(worst, float(np.sum(c * np.log(B)) - den))
    res["8_true_loglik_minus_MLE_max(<=0)"] = worst
    ok_keys, swap_keys = [], []
    for d in range(1, 11):
        P = D.ideal_joint(d, 4, 4)
        cells = rng.choice(256, size=256, p=P.ravel())
        r = rsL.decide_cells(cells)
        ok_keys.append(r["cert_key"] == d)
        swapped = (cells % 16) * 16 + cells // 16          # u <-> v
        r2 = rsL.decide_cells(swapped)
        swap_keys.append((r2["cert_key"], D.inverse_mod(d)))
    res["9_noiseless_certify_true_key_N256"] = ok_keys
    res["9_swapped_data_certified_as"] = swap_keys
    res["all_pass"] = bool(res["1_sha256_match"] and res["2_vis_V1_vs_ideal_maxabs"] < 1e-12
                           and res["2_vis_sum_minus_1_maxabs"] < 1e-12 and res["2_vis_min"] > 0
                           and res["3_Ymin"] >= -1 - 1e-12 and res["3_bmin"] > 0
                           and res["4_count_vs_seq_maxabs"] < 1e-8 and res["4_count_vs_direct_maxabs"] < 1e-8
                           and res["5_decide_cells_eq_counts"] and res["6_huge_N_finite"]
                           and res["7_centring_lemma_maxabs"] < 1e-12 and res["8_true_loglik_minus_MLE_max(<=0)"] <= 1e-9
                           and all(ok_keys))
    with open(os.path.join(HERE, "out", "s0_selftest.json"), "w") as fh:
        json.dump(res, fh, indent=1, default=str)
    print(json.dumps(res, indent=1, default=str))


if __name__ == "__main__":
    main()
