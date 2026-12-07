"""G4 - (b) per-key likelihoods and rule-S-style e-values with multiplicity control,
(d) certification of the claimed key under our standard, for every small run with data.

Usage:
  python -I g4_rule_s_geo.py <external_repo_dir> <out_json>

Candidate laws: exact noiseless law of the upstream dense-oracle circuit for each
candidate key j = 1..n-1 (geo_lib.exact_law_uvr), marginalised over the point register.
alpha2 = 1e-7, alpha1 = min(1e-7, 9e-7/(K-1)) -> per-claim bound max(alpha2,(K-1)alpha1) <= 9e-7.
Split seeds are fixed here before any decision was computed.
"""
from __future__ import annotations

import json
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import geo_lib as L  # noqa: E402

RUNS = [
    ("P0-IBM-fez-4bit-t3", "results/_ibm_4bit_counts.json", 7, 3, 3, 6, "hardware"),
    ("IBM-P1", "results/shor_4bit_t6_1024shots_hnp_ibm_phase1.json", 7, 6, 3, 6, "hardware"),
    ("IBM-R1", "results/shor_4bit_t6_1024shots_hnp_ibm_rep1.json", 7, 6, 3, 6, "hardware"),
    ("IBM-R2", "results/shor_4bit_t6_1024shots_hnp_ibm_rep2.json", 7, 6, 3, 6, "hardware"),
    ("IBM-R3", "results/shor_4bit_t6_1024shots_hnp_ibm_rep3.json", 7, 6, 3, 6, "hardware"),
    ("H2E-16-phase1", "results/shor_4bit_t6_16shots_hnp_h2-1e_phase1.json", 7, 6, 3, 6, "emulator"),
    ("H2E-16-rep2", "results/shor_4bit_t6_16shots_hnp_h2-1e_rep2.json", 7, 6, 3, 6, "emulator"),
    ("H2E-16-rep3", "results/shor_4bit_t6_16shots_hnp_h2-1e_rep3.json", 7, 6, 3, 6, "emulator"),
    ("H2E-16-rep4", "results/shor_4bit_t6_16shots_hnp_h2-1e_rep4.json", 7, 6, 3, 6, "emulator"),
    ("H2E-230", "results/shor_azure_4bit_t6_230shots_quantinuum.sim.h2-1e_e5b6a654.json", 7, 6, 3, 6, "emulator"),
    ("H2SC-16", "results/shor_azure_4bit_t6_16shots_quantinuum.sim.h2-1sc_66f235c2fbaf.json", 7, 6, 3, 6, "syntax-checker"),
    ("IonQ-aria1-1024", "results/shor_ionq_4bit_t6_1024shots_aria-1_67f5dc9e.json", 7, 6, 3, 6, "noise-model"),
    ("IonQ-forte1-1024", "results/shor_ionq_4bit_t6_1024shots_forte-1_06887538.json", 7, 6, 3, 6, "noise-model"),
    ("IonQ-aria1-256", "results/shor_ionq_4bit_t6_256shots_aria-1_835f7614.json", 7, 6, 3, 6, "noise-model"),
    ("IBM-m5-P2", "results/shor_6bit_t8_1024shots_hnp_ibm_phase2.json", 31, 8, 5, 18, "hardware"),
]
POOLS = {"IBM-kingston-m3": ["IBM-P1", "IBM-R1", "IBM-R2", "IBM-R3"],
         "H2-1E-m3": ["H2E-16-phase1", "H2E-16-rep2", "H2E-16-rep3", "H2E-16-rep4", "H2E-230"]}
SPLIT_SEED0 = 20261207


def profile_llr(c, P, B):
    """max_eta sum_x c_x log((eta P + (1-eta) B)/B), eta in [0,1]; returns (llr, eta)."""
    eta, ll = L.RuleSGeo.profile_eta(c, B, P[None, :])
    with np.errstate(divide="ignore"):
        base = float((c * np.log(B)).sum())
    return float(ll[0] - base), float(eta[0])


def laws_for(n, t):
    keys = list(range(1, n))
    Puv, Puvr = [], []
    for d in keys:
        A = L.exact_law_uvr(n, t, d)
        Puv.append(A.sum(2).ravel())
        if n <= 7:
            Puvr.append(A.ravel())
    return keys, np.array(Puv), (np.array(Puvr) if Puvr else None)


def main(repo, out):
    res = {"alpha2": 1e-7, "runs": {}, "pooled": {}, "notes": []}
    lawcache = {}
    rules = {}
    cellcache = {}
    for idx, (lab, rel, n, t, ptw, d_true, kind) in enumerate(RUNS):
        if (n, t) not in lawcache:
            lawcache[(n, t)] = laws_for(n, t)
        keys, Puv, Puvr = lawcache[(n, t)]
        K = len(keys)
        a1 = min(1e-7, 9e-7 / (K - 1))
        if (n, t) not in rules:
            rules[(n, t)] = L.RuleSGeo(Puv, keys, 1 << t, 1 << t, a1, 1e-7)
        rs = rules[(n, t)]
        _, counts = L.load_counts(os.path.join(repo, rel))
        u, v, r = L.expand_shots(counts, t, ptw)
        M = 1 << t
        cells = u * M + v
        cellcache[lab] = (cells, n, t)
        dec, LE, LI = rs.decide(cells, SPLIT_SEED0 + idx)
        c = np.bincount(cells, minlength=M * M).astype(float)
        N = c.sum()
        # descriptive per-key likelihoods (uv), background = product of empirical marginals
        C = c.reshape(M, M)
        Bm = (C.sum(1)[:, None] * C.sum(0)[None, :] / N ** 2).ravel()
        Bm = 0.999 * Bm + 0.001 / (M * M)
        llr = {}
        for kk, P in zip(keys, Puv):
            llr[str(kk)] = profile_llr(c, P, Bm)
        # uvr version for n = 7
        llr_uvr = None
        if Puvr is not None:
            rr = np.minimum(r, n - 1)  # r = 7 (out of range) folded to 6 for the descriptive fit
            cr_ = np.bincount((u * M + v) * n + rr, minlength=M * M * n).astype(float)
            Cr = cr_.reshape(M, M, n)
            Bmr = (Cr.sum((1, 2))[:, None, None] * Cr.sum((0, 2))[None, :, None] * Cr.sum((0, 1))[None, None, :] / N ** 3).ravel()
            Bmr = 0.999 * Bmr + 0.001 / Bmr.size
            llr_uvr = {str(kk): profile_llr(cr_, P, Bmr) for kk, P in zip(keys, Puvr)}
        best_key = max(llr, key=lambda k: llr[k][0])
        others = [llr[k][0] for k in llr if int(k) != d_true]
        # plug-in growth of the weakest true-key pair test (descriptive): max over theta of mean log(1+theta Y)
        di = keys.index(d_true)
        nz = np.nonzero(c)[0]
        g_min = math.inf
        for i in range(K):
            if i == di:
                continue
            Y = (rs.F[di, nz] - rs.F[i, nz]) / rs.b[di, i]
            g = max(float((c[nz] * np.log1p(th * np.maximum(Y, -1))).sum() / N) for th in rs.theta)
            g_min = min(g_min, g)
        rec = dict(platform_kind=kind, N=int(N), n=n, t=t, d_true=d_true, K=K, alpha1=a1, alpha2=1e-7,
                   per_claim_bound=rs.bound, decision=dec,
                   true_key_min_pair_log_e=dec["min_pair_log_e_by_key"][str(d_true)],
                   llr_uv=llr, llr_uvr=llr_uvr, best_llr_key=int(best_key),
                   llr_true_minus_best_other=float(llr[str(d_true)][0] - max(others)),
                   eta_true_key=llr[str(d_true)][1],
                   plugin_growth_weakest_true_pair=g_min,
                   plugin_N_needed_pairs=(rs.thr1 / g_min if g_min > 0 else None))
        res["runs"][lab] = rec
        print(f"{lab:18s} N={int(N):5d} cert={dec['certified']} key={dec['certified_key']} d_hat={dec['d_hat']} "
              f"minpair(true)={rec['true_key_min_pair_log_e']:.2f}/{rs.thr1:.2f} logEI={dec['log_EI']:.2f}/{rs.thr2:.2f} "
              f"LLR best={best_key} gap(true-best other)={rec['llr_true_minus_best_other']:.2f} eta_true={rec['eta_true_key']:.3f} "
              f"g={g_min:.4f} Nneed={rec['plugin_N_needed_pairs']}")

    # pooled per platform: pair e-process over all shots; E_I = product of per-run E_I (valid under per-run iid product law)
    for pname, labs in POOLS.items():
        n, t = cellcache[labs[0]][1], cellcache[labs[0]][2]
        rs = rules[(n, t)]
        M = 1 << t
        cfull = sum(np.bincount(cellcache[l][0], minlength=M * M).astype(float) for l in labs)
        LE = rs.pair_log_e(cfull)
        LI_prod = sum(res["runs"][l]["decision"]["log_EI"] for l in labs)
        dec_prod = rs.decide_from(LE, LI_prod)
        # sensitivity: treat the concatenation as ONE iid sample (assumes identical law across runs)
        allcells = np.concatenate([cellcache[l][0] for l in labs])
        dec_iid, _, _ = rs.decide(allcells, SPLIT_SEED0 + 100 + len(pname))
        res["pooled"][pname] = {"runs": labs, "N": int(cfull.sum()), "decision_product_EI": dec_prod,
                                "decision_concat_iid_sensitivity": dec_iid}
        print(f"POOL {pname:16s} N={int(cfull.sum())} cert(prodEI)={dec_prod['certified']} d_hat={dec_prod['d_hat']} "
              f"minpair={dec_prod['min_pair_log_e_by_key']} logEI_prod={LI_prod:.2f} | concat-iid cert={dec_iid['certified']} "
              f"logEI={dec_iid['log_EI']:.2f} minpair6={dec_iid['min_pair_log_e_by_key']['6']:.2f}")
    res["notes"].append("Shot order is not published (counts only). Pair e-values with a fixed theta mixture are order-invariant; the D0/D1 split uses a seeded random permutation (external randomness), valid under the i.i.d. assumption.")
    res["notes"].append("Family-wise across all certification attempts in this file: union bound = sum of per-claim bounds (reported in g6).")
    json.dump(res, open(out, "w"), indent=1)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
