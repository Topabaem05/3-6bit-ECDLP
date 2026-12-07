"""f0_selftest.py -- implementation self-tests of rule_sr.py (FR-S).

 (1) r = 11, (4,4), frozen design visibilities (L-direct, H-direct): rule_sr reproduces the frozen rule S v2
     (rule_s.py + prereg_rule_s.json, imported read-only): f, b, all 90 pair log-e, log E_I and every decision on
     tables sampled from the exact dmsim K-median / K-layered laws (W4 archive, passed as argument) and uniform.
 (2) ideal and visibility laws for every prime r <= 31 and (m_a, m_b) = ceil(log2 r): normalisation, key-independent
     marginals, V = 1 reproduces the Fejer law.
 (3) double-centring lemma on random product laws for grids (16,16), (16,32), (32,32), (32,16).
 (4) a/b swap: P(v, u | d) = P(u, v | d^-1) for m_a = m_b (ideal law and visibility law with Va = Vb), every r.
 (5) rule C: the O(N) top-2 pass statistic equals min_i log E_ji from all pairs; candidate maps cover every key.
Output: out/f0_selftest.json
Run: /Users/topamini/code/양자연구/.venv/bin/python -I f0_selftest.py <W4 s2_noise.npz> <w6_rigorous dir>
"""
import json
import math
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rule_sr as R  # noqa: E402

W4NPZ = sys.argv[1]
W6 = sys.argv[2]


def main():
    t0 = time.time()
    out = {}
    sys.path.insert(1, W6)
    import rule_s as S  # project code (frozen rule), read-only import
    pre = json.load(open(os.path.join(W6, "prereg_rule_s.json")))
    z = np.load(W4NPZ)
    rng = np.random.default_rng(20261207)
    eq = {}
    for design, pfx in [("L-direct/T5/(4,4)", "L-direct"), ("H-direct/T5/(4,4)", "H-direct")]:
        dv = pre["rule"]["designs"][design]
        rs = S.RuleS(design=design)
        rr = R.RuleSR(11, dv["Va"], dv["Vb"], alpha1=1e-7, alpha2=1e-7)
        d_f = float(np.abs(rs.f - rr.pt.f).max())
        d_b = float(np.abs(rs.b - rr.pt.b).max())
        mx_pair = mx_ind = 0.0
        mism = 0
        ntab = 0
        for st in ["K-median", "K-layered"]:
            for d in range(1, 11):
                Q = z[f"{pfx}|T5|4,4|{d}|{st}"].ravel()
                Q = Q / Q.sum()
                for N in [256, 2048, 6144]:
                    full, d0, d1 = S.sample_split(Q, N, 20, rng, rs.split_num, rs.split_den)
                    a = rs.decide_batch(full, d0, d1)
                    b = rr.decide(full, d0, d1)
                    LEa = np.nan_to_num(a["pair_log_e"], nan=0.0)
                    LEb = np.nan_to_num(b["pair_log_e"], nan=0.0)
                    mx_pair = max(mx_pair, float(np.abs(LEa - LEb).max()))
                    mx_ind = max(mx_ind, float(np.abs(a["log_EI"] - b["log_EI"]).max()))
                    mism += int((a["cert_key"] != b["cert_key"]).sum() + (a["d_hat"] != b["d_hat"]).sum())
                    ntab += len(full)
        U = np.full(256, 1 / 256)
        full, d0, d1 = S.sample_split(U, 4096, 50, rng, rs.split_num, rs.split_den)
        a = rs.decide_batch(full, d0, d1)
        b = rr.decide(full, d0, d1)
        mx_ind = max(mx_ind, float(np.abs(a["log_EI"] - b["log_EI"]).max()))
        mism += int((a["cert_key"] != b["cert_key"]).sum())
        ntab += 50
        eq[design] = dict(max_abs_f=d_f, max_abs_b=d_b, max_abs_pair_log_e=mx_pair, max_abs_log_EI=mx_ind,
                          decision_mismatches=mism, tables=ntab,
                          PASS=bool(d_f < 1e-12 and d_b < 1e-12 and mx_pair < 1e-8 and mx_ind < 1e-6 and mism == 0))
        print(design, eq[design])
    out["equivalence_r11_frozen_v2"] = eq

    laws = {}
    for r in R.PRIMES:
        m = R.mstages(r)
        P = R.ideal_laws(r, m, m)
        Pv1 = R.vis_laws(r, np.ones(m), np.ones(m))
        Pv = R.vis_laws(r, np.full(m, 0.7), np.linspace(0.9, 0.5, m))
        M = 1 << m
        ma = P.reshape(r - 1, M, M).sum(2)
        mb = P.reshape(r - 1, M, M).sum(1)
        mva = Pv.reshape(r - 1, M, M).sum(2)
        mvb = Pv.reshape(r - 1, M, M).sum(1)
        laws[r] = dict(m=m, norm_err=float(np.abs(P.sum(1) - 1).max()), vis_norm_err=float(np.abs(Pv.sum(1) - 1).max()),
                       vis_min=float(Pv.min()), marg_a_spread=float(np.abs(ma - ma[0]).max()),
                       marg_b_spread=float(np.abs(mb - mb[0]).max()),
                       vis_marg_spread=float(max(np.abs(mva - mva[0]).max(), np.abs(mvb - mvb[0]).max())),
                       V1_equals_fejer=float(np.abs(Pv1 - P).max()))
        laws[r]["PASS"] = bool(max(laws[r]["norm_err"], laws[r]["vis_norm_err"], laws[r]["marg_a_spread"],
                                   laws[r]["marg_b_spread"], laws[r]["vis_marg_spread"], laws[r]["V1_equals_fejer"]) < 1e-12
                               and laws[r]["vis_min"] >= -1e-15)
    out["laws"] = laws
    print("laws", {r: v["PASS"] for r, v in laws.items()})

    dc = {}
    for Ma, Mb in [(16, 16), (16, 32), (32, 32), (32, 16)]:
        err = 0.0
        for _ in range(200):
            F = rng.normal(size=(1, Ma * Mb))
            H = R.double_center(F, Ma, Mb)[0].reshape(Ma, Mb)
            pa = rng.dirichlet(np.full(Ma, 0.5))
            pb = rng.dirichlet(np.full(Mb, 0.5))
            lhs = float(pa @ H @ pb)
            rhs = float((pa - 1 / Ma) @ H @ (pb - 1 / Mb))
            err = max(err, abs(lhs - rhs))
        dc[f"{Ma}x{Mb}"] = err
    out["double_centering_max_err"] = dc
    print("double centring", dc)

    sw = {}
    for r in R.PRIMES:
        m = R.mstages(r)
        M = 1 << m
        P = R.ideal_laws(r, m, m).reshape(r - 1, M, M)
        V = np.linspace(0.95, 0.55, m)
        Pv = R.vis_laws(r, V, V).reshape(r - 1, M, M)
        e1 = e2 = 0.0
        for d in range(1, r):
            di = pow(d, -1, r)
            e1 = max(e1, float(np.abs(P[d - 1].T - P[di - 1]).max()))
            e2 = max(e2, float(np.abs(Pv[d - 1].T - Pv[di - 1]).max()))
        sw[r] = dict(ideal=e1, vis_Va_eq_Vb=e2)
    out["swap_theorem_max_err"] = sw
    print("swap", sw)

    cc = {}
    for r in R.PRIMES:
        m = R.mstages(r)
        V = np.linspace(0.9, 0.6, m)
        for name in ["cand_round", "cand_map"]:
            rule = R.RuleSR(r, V, V, stat=name, indep=False)
            f = rule.pt.f
            cover = int((f.sum(1) > 0).sum())
            h = rng.multinomial(400, np.full(rule.ncell, 1 / rule.ncell), size=300)
            hk = h @ f.T                       # candidate counts per key
            Lm, _ = rule.pt.min_log_e(h)
            L2 = R.candidate_min_log_e_top2(hk)
            cc[f"{r}|{name}"] = dict(keys_covered=cover, n_keys=r - 1, max_abs_diff_top2=float(np.abs(Lm - L2).max()))
    out["rule_C_top2"] = cc
    print("rule C", {k: (v["keys_covered"], v["max_abs_diff_top2"]) for k, v in cc.items()})
    out["ALL_PASS"] = bool(all(v["PASS"] for v in eq.values()) and all(v["PASS"] for v in laws.values())
                           and max(dc.values()) < 1e-12
                           and max(max(v.values()) for v in sw.values()) < 1e-12
                           and all(v["keys_covered"] == v["n_keys"] and v["max_abs_diff_top2"] < 1e-9 for v in cc.values()))
    out["seconds"] = time.time() - t0
    json.dump(out, open(os.path.join(HERE, "out", "f0_selftest.json"), "w"), indent=1)
    print("ALL_PASS", out["ALL_PASS"], f"{out['seconds']:.1f}s")


if __name__ == "__main__":
    main()
