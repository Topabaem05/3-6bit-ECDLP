"""G3 - (a) independence tests of the two counting registers for every run with data.

Usage:
  python -I g3_independence.py <external_repo_dir> <out_json> [n_perm_small] [n_perm_large]

Tests (all permutation-calibrated, p = (1 + #{T_perm >= T_obs}) / (1 + B)):
  * MI of the full-width (u, v) table (u = j register, v = k register);
  * MI of the index table (s_j, s_k), s = round(x n / M) mod n (upstream S2 geometry);
  * MI of the reduced table (u mod n, v mod n) (upstream S1 geometry);
  * large runs (t = 12, 14): MI of the (top-6-bit u, top-6-bit v) table and the
    maximum over all bit pairs (j_a, k_b) of the binary MI (global p via max statistic).
Pooled per platform: plain and within-run (stratified) shuffles.
"""
from __future__ import annotations

import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import geo_lib as L  # noqa: E402

SMALL = [
    # label, file, n, t, pt_w
    ("P0-IBM-fez-4bit-t3", "results/_ibm_4bit_counts.json", 7, 3, 3),
    ("IBM-P1", "results/shor_4bit_t6_1024shots_hnp_ibm_phase1.json", 7, 6, 3),
    ("IBM-R1", "results/shor_4bit_t6_1024shots_hnp_ibm_rep1.json", 7, 6, 3),
    ("IBM-R2", "results/shor_4bit_t6_1024shots_hnp_ibm_rep2.json", 7, 6, 3),
    ("IBM-R3", "results/shor_4bit_t6_1024shots_hnp_ibm_rep3.json", 7, 6, 3),
    ("H2E-16-phase1", "results/shor_4bit_t6_16shots_hnp_h2-1e_phase1.json", 7, 6, 3),
    ("H2E-16-rep2", "results/shor_4bit_t6_16shots_hnp_h2-1e_rep2.json", 7, 6, 3),
    ("H2E-16-rep3", "results/shor_4bit_t6_16shots_hnp_h2-1e_rep3.json", 7, 6, 3),
    ("H2E-16-rep4", "results/shor_4bit_t6_16shots_hnp_h2-1e_rep4.json", 7, 6, 3),
    ("H2E-230", "results/shor_azure_4bit_t6_230shots_quantinuum.sim.h2-1e_e5b6a654.json", 7, 6, 3),
    ("IonQ-aria1-1024", "results/shor_ionq_4bit_t6_1024shots_aria-1_67f5dc9e.json", 7, 6, 3),
    ("IonQ-forte1-1024", "results/shor_ionq_4bit_t6_1024shots_forte-1_06887538.json", 7, 6, 3),
    ("IonQ-aria1-256", "results/shor_ionq_4bit_t6_256shots_aria-1_835f7614.json", 7, 6, 3),
    ("IBM-m5-P2", "results/shor_6bit_t8_1024shots_hnp_ibm_phase2.json", 31, 8, 5),
]
LARGE = [
    ("P0-IBM-19bit-t12", "results/_ibm_19bit_t12_counts.json", 262567, 12, 20),
    ("P0-IBM-19bit-t14", "results/_ibm_19bit_t14_counts.json", 262567, 14, 20),
    ("P0-IBM-22bit-t12", "results/_ibm_22bit_t12_counts.json", 2098699, 12, 23),
]
POOLS = {"IBM-kingston-m3": ["IBM-P1", "IBM-R1", "IBM-R2", "IBM-R3"],
         "H2-1E-m3": ["H2E-16-phase1", "H2E-16-rep2", "H2E-16-rep3", "H2E-16-rep4", "H2E-230"]}


def small_tests(u, v, n, t, B, seed, strata=None):
    M = 1 << t
    out = {}
    out["MI_uv_full"], out["p_uv_full"] = L.perm_pvalue_mi(u, v, M, M, B, seed, strata)
    sj, sk = L.s2_index(u, n, t), L.s2_index(v, n, t)
    out["MI_index"], out["p_index"] = L.perm_pvalue_mi(sj, sk, n, n, B, seed + 1, strata)
    out["MI_reduced"], out["p_reduced"] = L.perm_pvalue_mi(u % n, v % n, n, n, B, seed + 2, strata)
    # marginal uniformity of each register (chi-square vs uniform on M cells), descriptive
    from scipy.stats import chisquare
    out["chi2_p_u_uniform"] = float(chisquare(np.bincount(u, minlength=M)).pvalue)
    out["chi2_p_v_uniform"] = float(chisquare(np.bincount(v, minlength=M)).pvalue)
    out["frac_u0"] = float((u == 0).mean())
    out["frac_v0"] = float((v == 0).mean())
    return out


def bit_matrix(x, nb):
    return ((x[:, None] >> np.arange(nb)[None, :]) & 1).astype(np.float64)


def max_bitpair_mi(U, V, N):
    """binary MI (nats) for every bit pair from the (N x a), (N x b) 0/1 matrices."""
    n11 = U.T @ V
    a1 = U.sum(0)[:, None]
    b1 = V.sum(0)[None, :]
    n10 = a1 - n11
    n01 = b1 - n11
    n00 = N - a1 - b1 + n11
    tot = 0.0
    for nij, ra, rb in ((n11, a1, b1), (n10, a1, N - b1), (n01, N - a1, b1), (n00, N - a1, N - b1)):
        with np.errstate(divide="ignore", invalid="ignore"):
            tot = tot + np.where(nij > 0, nij * np.log(nij * N / (ra * rb)), 0.0)
    return tot / N


def large_tests(u, v, t, B, seed):
    rng = np.random.default_rng(seed)
    N = len(u)
    out = {}
    ub, vb = u >> (t - 6), v >> (t - 6)
    out["MI_top6"], out["p_top6"] = L.perm_pvalue_mi(ub, vb, 64, 64, B, seed + 1)
    U, V = bit_matrix(u, t), bit_matrix(v, t)
    mi = max_bitpair_mi(U, V, N)
    obs = float(mi.max())
    ia, ib = np.unravel_index(int(np.argmax(mi)), mi.shape)
    ge = 0
    for _ in range(B):
        ge += max_bitpair_mi(U, V[rng.permutation(N)], N).max() >= obs - 1e-15
    out["max_bitpair_MI"] = obs
    out["max_bitpair"] = [int(ia), int(ib)]
    out["p_max_bitpair"] = (1 + ge) / (1 + B)
    out["mean_bit_u"] = float(U.mean())
    out["mean_bit_v"] = float(V.mean())
    return out


def main(repo, out, B_small=20000, B_large=2000):
    res = {"B_small": B_small, "B_large": B_large, "runs": {}, "pooled": {}, "large": {}}
    cache = {}
    for i, (lab, rel, n, t, ptw) in enumerate(SMALL):
        _, counts = L.load_counts(os.path.join(repo, rel))
        u, v, r = L.expand_shots(counts, t, ptw)
        cache[lab] = (u, v)
        res["runs"][lab] = dict(N=int(len(u)), n=n, t=t, **small_tests(u, v, n, t, B_small, 1000 + 10 * i))
        x = res["runs"][lab]
        print(f"{lab:18s} N={len(u):5d} p_uv={x['p_uv_full']:.4f} p_index={x['p_index']:.4f} p_red={x['p_reduced']:.4f} "
              f"u0={x['frac_u0']:.3f} v0={x['frac_v0']:.3f}")
    for j, (pname, labs) in enumerate(POOLS.items()):
        u = np.concatenate([cache[l][0] for l in labs])
        v = np.concatenate([cache[l][1] for l in labs])
        strata = np.concatenate([np.full(len(cache[l][0]), q) for q, l in enumerate(labs)])
        plain = small_tests(u, v, 7, 6, B_small, 5000 + 10 * j)
        strat = small_tests(u, v, 7, 6, B_small, 6000 + 10 * j, strata=strata)
        res["pooled"][pname] = {"plain": plain, "stratified": {k: strat[k] for k in ("p_uv_full", "p_index", "p_reduced")}, "N": int(len(u))}
        print(f"POOL {pname:14s} plain p_uv={plain['p_uv_full']:.4f} p_index={plain['p_index']:.4f} p_red={plain['p_reduced']:.4f} | "
              f"strat p_uv={strat['p_uv_full']:.4f} p_index={strat['p_index']:.4f} p_red={strat['p_reduced']:.4f}")
    for i, (lab, rel, n, t, ptw) in enumerate(LARGE):
        _, counts = L.load_counts(os.path.join(repo, rel))
        u, v, r = L.expand_shots(counts, t, ptw)
        res["large"][lab] = dict(N=int(len(u)), t=t, n=n, **large_tests(u, v, t, B_large, 9000 + 10 * i))
        x = res["large"][lab]
        print(f"{lab:18s} N={len(u):6d} p_top6={x['p_top6']:.4f} max_bitpair_MI={x['max_bitpair_MI']:.2e} p={x['p_max_bitpair']:.4f} "
              f"mean bits u={x['mean_bit_u']:.3f} v={x['mean_bit_v']:.3f}")
    json.dump(res, open(out, "w"), indent=1)


if __name__ == "__main__":
    a = sys.argv
    main(a[1], a[2], int(a[3]) if len(a) > 3 else 20000, int(a[4]) if len(a) > 4 else 2000)
