"""vp4_caveats.py -- checks of the THEOREM.md caveats and auxiliary claims (own implementation vp_rule.py).

D1  i.i.d. qualifier of class (i) is essential: every shot from a PRODUCT law, but the product law cycles over the 11
    eigenphases k_t = t mod 11 (A_Va(.|k/11) x A_Vb(.|kj/11)).  Pooled data look exactly like the vis model of key j.
    -> rule S certifies j although every individual shot law is a product law (not covered; THEOREM states i.i.d.).
D2  adaptive N on TARGET data (optional stopping of the independence part) under i.i.d. product laws, alpha = 0.1:
    looks at n = 64 * 2^i up to 16,384 (not covered by the proof; measure how much it matters for this numerator).
D3  double-centering lemma, numerically (random product laws).
D4  W6a claim: in the uncovered region (K-median x3, x4) every wrong key's weakest pair test has negative expected
    log-growth (asymptotic growth of the mixture = max over theta components).
D5  Theorem 5 option 2 (Job C valid combination) under i.i.d. product nulls with a data-dependent second batch, alpha 0.1.
Run: /Users/topamini/code/양자연구/.venv/bin/python -I vp4_caveats.py
"""
import json
import math
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import vp_rule as V  # noqa: E402

BASE = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
W4 = f"{BASE}/w4_eval/out/s2_noise.npz"
W6A = f"{BASE}/w6_rigorous/out/s4_ldirect_laws.npz"


def D1(rs, rng):
    out = {}
    for j in [2, 7]:
        laws = [np.outer(V.A_vis(rs.Va, k / 11), V.A_vis(rs.Vb, ((k * j) % 11) / 11)).ravel() for k in range(11)]
        for N in [256, 512, 1024]:
            T = 2000
            t = np.arange(N)
            in0 = (t % 8) < 2
            kt = t % 11
            full = np.zeros((T, 256))
            d0 = np.zeros((T, 256))
            for k in range(11):
                n0k = int(((kt == k) & in0).sum())
                n1k = int(((kt == k) & ~in0).sum())
                a = rng.multinomial(n0k, laws[k], size=T)
                b = rng.multinomial(n1k, laws[k], size=T)
                d0 += a
                full += a + b
            r = rs.decide_batch(full, d0, full - d0)
            out[f"j={j}|N={N}"] = dict(P_cert_j=float((r["cert_key"] == j).mean()), P_cert_any=float(r["certified"].mean()),
                                       median_logEI=float(np.median(r["log_EI"])))
    return out


def D2(rs, rng):
    z = np.load(W4)
    laws = {"uniform": np.full(256, 1 / 256)}
    for d in [1, 4, 8]:
        Q = z[f"L-direct|T5|4,4|{d}|K-median"]
        laws[f"prod{d}"] = np.outer(Q.sum(1), Q.sum(0)).ravel()
    laws["ideal_marg"] = np.outer(rs.ia, rs.ib).ravel()
    looks = [64 * 2 ** i for i in range(9)]  # 64 .. 16384
    out = {}
    T = 2000
    for name, Q in laws.items():
        # simulate one i.i.d. stream per trial: counts at each look are nested -> sample increments
        mx = np.full(T, -np.inf)
        cert_any = np.zeros(T, bool)
        cum0 = np.zeros((T, 256))
        cum1 = np.zeros((T, 256))
        prev = 0
        for n in looks:
            n0p, n1p = rs.split_sizes(prev)
            n0, n1 = rs.split_sizes(n)
            cum0 += rng.multinomial(n0 - n0p, Q, size=T)
            cum1 += rng.multinomial(n1 - n1p, Q, size=T)
            prev = n
            LI = rs.log_e_indep(cum0, cum1)
            mx = np.maximum(mx, LI)
            P = rs.pair_log_e(cum0 + cum1)
            Pm = np.where(np.isnan(P), np.inf, P).min(2)
            passes = Pm >= math.log(10)
            cert_any |= (passes.sum(1) == 1) & (LI >= math.log(10))
        out[name] = dict(T=T, looks=looks, P_sup_logEI_ge_log10=float((mx >= math.log(10)).mean()),
                         max_over_trials_sup_logEI=float(mx.max()), P_cert_any_some_look=float(cert_any.mean()))
    return out


def D3(rng):
    worst = 0.0
    for _ in range(500):
        f = rng.normal(size=(16, 16))
        h = V.double_center(f)
        pa = rng.dirichlet(np.full(16, rng.uniform(0.1, 3)))
        pb = rng.dirichlet(np.full(16, rng.uniform(0.1, 3)))
        lhs = pa @ h @ pb
        rhs = (pa - 1 / 16) @ h @ (pb - 1 / 16)
        worst = max(worst, abs(lhs - rhs))
    return dict(max_abs_diff=worst)


def D4(rs):
    zz = np.load(W6A)
    out = {}
    for sc in ["K-median-x2", "K-median-x2.5", "K-median-x3", "K-median-x4"]:
        worst_wrong_growth = -np.inf
        neg_keys = []
        for e in range(1, 11):
            Q = zz[f"L-direct|T5|4,4|{e}|{sc}"].ravel()
            mn, arg, mm = rs.margins(Q, e)
            if mn < 0:
                neg_keys.append(e)
            for j in range(10):
                if j == e - 1:
                    continue
                g = []
                for i in range(10):
                    if i == j:
                        continue
                    gr = (np.log1p(rs.theta[:, None] * rs.Y[j, i][None, :]) @ Q).max()  # best component
                    g.append(gr)
                worst_wrong_growth = max(worst_wrong_growth, min(g))  # weakest of the 9 tests of key j
        out[sc] = dict(keys_with_negative_margin=neg_keys, max_over_wrong_keys_of_weakest_pair_growth=float(worst_wrong_growth))
    return out


def D5(rs, rng):
    """batch 1: N1 = 1024; batch 2 only if batch 1 did not certify, size N2 = 4096 if log E_I^(1) > -10 else 16384
    (data dependent).  Decision at batch b: concatenated pair tests + product of per-batch E_I >= 1/alpha."""
    z = np.load(W4)
    out = {}
    T = 4000
    a = 0.1
    t = math.log(1 / a)
    for name in ["uniform", "prod4"]:
        Q = np.full(256, 1 / 256) if name == "uniform" else np.outer(z["L-direct|T5|4,4|4|K-median"].sum(1),
                                                                      z["L-direct|T5|4,4|4|K-median"].sum(0)).ravel()
        f1, a1, b1 = V.sample_split(Q, 1024, T, rng)
        r1 = rs.decide_batch(f1, a1, b1)
        L1 = r1["log_EI"]
        P1 = r1["pair_min"]
        c1 = ((P1 >= t).sum(1) == 1) & (L1 >= t)
        cert = c1.copy()
        for N2 in [4096, 16384]:
            sel = (~c1) & ((L1 > -10) if N2 == 4096 else (L1 <= -10))
            if not sel.any():
                continue
            f2, a2, b2 = V.sample_split(Q, N2, int(sel.sum()), rng)
            L2 = rs.log_e_indep(a2, b2)
            P = rs.pair_log_e(f1[sel] + f2)
            Pm = np.where(np.isnan(P), np.inf, P).min(2)
            c2 = ((Pm >= t).sum(1) == 1) & (L1[sel] + L2 >= t)
            cert[np.nonzero(sel)[0]] |= c2
        out[name] = dict(T=T, P_cert=float(cert.mean()), wilson=V.wilson(int(cert.sum()), T))
    return out


def main():
    t0 = time.time()
    rs = V.MyRuleS()
    rng = np.random.default_rng(424242)
    out = {"D3": D3(rng), "D4": D4(rs)}
    print("D3", out["D3"], "\nD4", out["D4"], flush=True)
    out["D1"] = D1(rs, rng)
    print("D1", out["D1"], flush=True)
    out["D5"] = D5(rs, rng)
    print("D5", out["D5"], flush=True)
    out["D2"] = D2(rs, rng)
    print("D2", out["D2"], flush=True)
    out["sec"] = time.time() - t0
    with open(os.path.join(HERE, "out", "vp4_caveats.json"), "w") as fh:
        json.dump(out, fh, indent=1, default=float)
    print("sec", out["sec"])


if __name__ == "__main__":
    main()
