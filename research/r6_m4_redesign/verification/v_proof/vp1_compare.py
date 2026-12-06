"""vp1_compare.py -- compare V-proof's own rule S (vp_rule.py) with W6a's rule_s.py on >= 1e5 tables.

Tables: random tables from many laws and N (tiny to 65,536), zero-cell tables, degenerate tables, near-threshold
tables (N chosen so that the statistics straddle log(1/alpha)), D1-empty tables, swapped tables.
Compared: all 90 pair log E values, log E_I, n_pass, certified, cert_key, d_hat; decisions also at loose alpha
(0.1, 0.01, 1e-3, 1e-5) recomputed from each implementation's own continuous statistics.
Run: /Users/topamini/code/양자연구/.venv/bin/python -I vp1_compare.py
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

sys.path.insert(0, "/Users/topamini/code/양자연구/research/r6_m4_redesign/w6_rigorous")
import rule_s as S  # noqa: E402  (W6a implementation, used ONLY as the object under test)

LAWS = "/Users/topamini/code/양자연구/research/r6_m4_redesign/w6_rigorous/out/s4_ldirect_laws.npz"
W4 = "/Users/topamini/code/양자연구/research/r6_m4_redesign/w4_eval/out/s2_noise.npz"


def law_bank(rng):
    z = np.load(W4)
    zz = np.load(LAWS)
    bank = []
    for d in range(1, 11):
        for st in ["K-median", "K-layered", "K-good"]:
            bank.append((f"L|{d}|{st}", z[f"L-direct|T5|4,4|{d}|{st}"].ravel()))
        for sc in ["K-median-x2", "K-median-x4"]:
            bank.append((f"L|{d}|{sc}", zz[f"L-direct|T5|4,4|{d}|{sc}"].ravel()))
        Q = z[f"L-direct|T5|4,4|{d}|K-median"]
        bank.append((f"prod|{d}", np.outer(Q.sum(1), Q.sum(0)).ravel()))
        bank.append((f"swap|{d}", Q.T.ravel()))
        bank.append((f"ideal|{d}", V.ideal(d).ravel()))
    bank.append(("uniform", np.full(256, 1 / 256)))
    for i in range(6):
        bank.append((f"dir0.05|{i}", rng.dirichlet(np.full(256, 0.05))))
        bank.append((f"dir1|{i}", rng.dirichlet(np.ones(256))))
    for i in range(6):  # sparse product laws
        pa = rng.dirichlet(np.full(16, 0.1))
        pb = rng.dirichlet(np.full(16, 0.1))
        bank.append((f"sparseprod|{i}", np.outer(pa, pb).ravel()))
    for i in range(10):  # two-key mixtures
        a, b = rng.choice(np.arange(1, 11), 2, replace=False)
        t = rng.uniform()
        bank.append((f"mix|{a}|{b}|{t:.2f}", t * z[f"L-direct|T5|4,4|{a}|K-median"].ravel() +
                     (1 - t) * z[f"L-direct|T5|4,4|{b}|K-median"].ravel()))
    out = []
    for name, Q in bank:
        Q = np.clip(Q, 0, None)
        out.append((name, Q / Q.sum()))
    return out


def main():
    rng = np.random.default_rng(20261207)
    mine = V.MyRuleS()
    rs = S.RuleS(design="L-direct/T5/(4,4)")
    assert rs.split_num == mine.num and rs.split_den == mine.den
    bank = law_bank(rng)
    Ns_small = [1, 2, 3, 4, 5, 7, 8, 9, 10, 13, 16, 20, 33, 50, 64, 100]
    Ns_mid = [256, 500, 1000, 2000, 2500, 3000, 3370, 4000, 4467, 5120]
    Ns_big = [8192, 12288, 16384, 32768, 65536]
    jobs = []  # (name, N, T)
    for name, Q in bank:
        for N in Ns_small:
            jobs.append((name, Q, N, 60))
        for N in Ns_mid:
            jobs.append((name, Q, N, 40))
        for N in Ns_big:
            jobs.append((name, Q, N, 12))
    alphas = [1e-7, 1e-1, 1e-2, 1e-3, 1e-5]
    agg = dict(T=0, max_dpair=0.0, max_dpair_rel=0.0, max_dEI=0.0, max_dEI_by_n1=[], dis={}, near={}, by_kind={})
    for a in alphas:
        agg["dis"][str(a)] = dict(cert=0, cert_key=0, npass=0, indep=0)
        agg["near"][str(a)] = 0
    agg["dis_dhat"] = 0
    agg["dis_dhat_nontie"] = 0
    agg["frozen_dis_direct"] = dict(certified=0, cert_key=0, n_pass=0)
    worst = []
    t0 = time.time()
    buf_full, buf_d0, buf_d1, buf_meta = [], [], [], []

    def flush():
        if not buf_full:
            return
        full = np.array(buf_full)
        d0 = np.array(buf_d0)
        d1 = np.array(buf_d1)
        A = mine.decide_batch(full, d0, d1)
        B = rs.decide_batch(full, d0, d1)
        PB = rs.pair_log_e(full)
        LIB = np.asarray(B["log_EI"], float)
        PA = A["pair_log_e"]
        LIA = A["log_EI"]
        off = ~np.isnan(PA)
        dp = np.abs(np.where(off, PA - PB, 0.0)).max(axis=(1, 2))
        scale = np.maximum(1.0, np.abs(np.where(off, PB, 0.0)).max(axis=(1, 2)))
        dei = np.abs(LIA - LIB)
        gaps = np.min(np.array(mine._last_gaps), axis=0)  # smallest key-gap over the two components
        tie = gaps < 1e-9
        agg["n_fit_tie"] = agg.get("n_fit_tie", 0) + int(tie.sum())
        agg["max_dEI_nontie"] = max(agg.get("max_dEI_nontie", 0.0), float(np.where(tie, 0.0, dei).max()))
        agg["n_dEI_gt_1e-6"] = agg.get("n_dEI_gt_1e-6", 0) + int((dei > 1e-6).sum())
        agg["n_dEI_gt_1e-6_nontie"] = agg.get("n_dEI_gt_1e-6_nontie", 0) + int(((dei > 1e-6) & ~tie).sum())
        agg["max_LI_when_dEI_gt_1e-6"] = max(agg.get("max_LI_when_dEI_gt_1e-6", -1e300),
                                              float(np.where(dei > 1e-6, np.maximum(LIA, LIB), -1e300).max()))
        agg["T"] += len(full)
        agg["max_dpair"] = max(agg["max_dpair"], float(dp.max()))
        agg["max_dpair_rel"] = max(agg["max_dpair_rel"], float((dp / scale).max()))
        agg["max_dEI"] = max(agg["max_dEI"], float(dei.max()))
        # frozen decisions as returned by both codes
        agg["frozen_dis_direct"]["certified"] += int((A["certified"] != np.asarray(B["certified"], bool)).sum())
        agg["frozen_dis_direct"]["cert_key"] += int((A["cert_key"] != np.asarray(B["cert_key"], int)).sum())
        agg["frozen_dis_direct"]["n_pass"] += int((A["n_pass"] != np.asarray(B["n_pass"], int)).sum())
        dh = A["d_hat"] != np.asarray(B["d_hat"], int)
        agg["dis_dhat"] += int(dh.sum())
        # d_hat ties (argmax of min log E nearly equal) are not disagreements of substance
        PmA = A["pair_min"]
        srt = np.sort(PmA, 1)
        nontie = (srt[:, -1] - srt[:, -2]) > 1e-9
        agg["dis_dhat_nontie"] += int((dh & nontie).sum())
        PminB = np.where(np.isnan(PB), np.inf, PB).min(2)
        for a in alphas:
            t1 = t2 = math.log(1 / a)
            passA = PmA >= t1
            passB = PminB >= t1
            npA, npB = passA.sum(1), passB.sum(1)
            indA, indB = LIA >= t2, LIB >= t2
            certA = (npA == 1) & indA
            certB = (npB == 1) & indB
            kA = np.where(certA, passA.argmax(1) + 1, 0)
            kB = np.where(certB, passB.argmax(1) + 1, 0)
            dd = agg["dis"][str(a)]
            dd["cert"] += int((certA != certB).sum())
            dd["cert_key"] += int((kA != kB).sum())
            dd["npass"] += int((npA != npB).sum())
            dd["indep"] += int((indA != indB).sum())
            near = (np.abs(np.where(off, PB, np.inf) - t1) < 1e-3).any(axis=(1, 2)) | (np.abs(LIB - t2) < 1e-3)
            agg["near"][str(a)] += int(near.sum())
        for i in np.argsort(-dei)[:3]:
            worst.append(dict(meta=buf_meta[i], dEI=float(dei[i]), LI_mine=float(LIA[i]), LI_w6a=float(LIB[i]),
                              n1=int(d1[i].sum())))
        for i, m in enumerate(buf_meta):
            k = m[0].split("|")[0]
            bk = agg["by_kind"].setdefault(k, dict(T=0, max_dpair=0.0, max_dEI=0.0, cert=0))
            bk["T"] += 1
            bk["max_dpair"] = max(bk["max_dpair"], float(dp[i]))
            bk["max_dEI"] = max(bk["max_dEI"], float(dei[i]))
            bk["cert"] += int(A["certified"][i])
        buf_full.clear()
        buf_d0.clear()
        buf_d1.clear()
        buf_meta.clear()

    # W6a's decide_batch requires one N per batch -> group by N
    for Ngrp in sorted({j[2] for j in jobs}):
        for name, Q, N, T in jobs:
            if N != Ngrp:
                continue
            f, a0, a1 = V.sample_split(Q, N, T, rng, mine.num, mine.den)
            for t in range(T):
                buf_full.append(f[t])
                buf_d0.append(a0[t])
                buf_d1.append(a1[t])
                buf_meta.append((name, N))
            if len(buf_full) >= 4000:
                flush()
        flush()
    # degenerate / edge tables
    for N in [1, 2, 3, 8, 9, 100, 5120, 65536]:
        n0, n1 = mine.split_sizes(N)
        for x in [0, 17, 255, 128, 77]:
            d0 = np.zeros(256)
            d1 = np.zeros(256)
            d0[x] = n0
            d1[x] = n1
            buf_full.append(d0 + d1)
            buf_d0.append(d0)
            buf_d1.append(d1)
            buf_meta.append(("edge_onecell", N))
        # D0 in one cell, D1 in another; D1 split across two cells in a row / column / diagonal
        for (xa, xb, xc) in [(0, 1, 16), (5, 5 + 16, 5 + 32), (3, 200, 201), (0, 17, 34)]:
            d0 = np.zeros(256)
            d1 = np.zeros(256)
            d0[xa] = n0
            d1[xb] += n1 // 2
            d1[xc] += n1 - n1 // 2
            buf_full.append(d0 + d1)
            buf_d0.append(d0)
            buf_d1.append(d1)
            buf_meta.append(("edge_twocell", N))
        flush()
    # noiseless (ideal) data replicated: strong certification region
    for d in range(1, 11):
        for N in [16, 32, 64, 128, 256, 512]:
            f, a0, a1 = V.sample_split(V.ideal(d).ravel(), N, 50, rng)
            for t in range(50):
                buf_full.append(f[t])
                buf_d0.append(a0[t])
                buf_d1.append(a1[t])
                buf_meta.append((f"noiseless|{d}", N))
            flush()
    flush()
    # near-threshold block: for each K-median key law, N near its N50 so statistics straddle 16.118
    z = np.load(W4)
    for d in range(1, 11):
        Q = z[f"L-direct|T5|4,4|{d}|K-median"].ravel()
        for N in [1800, 2100, 2400, 2700, 3000]:
            f, a0, a1 = V.sample_split(Q, N, 400, rng)
            for t in range(400):
                buf_full.append(f[t])
                buf_d0.append(a0[t])
                buf_d1.append(a1[t])
                buf_meta.append((f"nearthr|{d}", N))
            flush()
    flush()
    agg["worst_dEI"] = sorted(worst, key=lambda r: -r["dEI"])[:10]
    agg["sec"] = time.time() - t0
    agg["n_laws"] = len(bank)
    with open(os.path.join(HERE, "out", "vp1_compare.json"), "w") as fh:
        json.dump(agg, fh, indent=1)
    print(json.dumps({k: agg[k] for k in ["T", "max_dpair", "max_dpair_rel", "max_dEI", "max_dEI_nontie", "n_fit_tie",
                                         "n_dEI_gt_1e-6", "n_dEI_gt_1e-6_nontie", "max_LI_when_dEI_gt_1e-6", "dis",
                                         "near", "dis_dhat", "dis_dhat_nontie", "frozen_dis_direct", "sec"]}, indent=1))
    print("worst dEI:", agg["worst_dEI"][:5])


if __name__ == "__main__":
    main()
