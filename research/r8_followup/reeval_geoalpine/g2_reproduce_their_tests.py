"""G2 - independent re-implementation of the upstream permutation tests S1 (residual
best-d-class z, squared and likelihood scorers) and S2 (index-ratio d-class vote),
with the upstream seeds, and comparison with the numbers the upstream documents report.

Usage:
  python -I g2_reproduce_their_tests.py <external_repo_dir> <out_json>

Upstream code was read as text (scripts/hnp_score_matrix.py, scripts/hnp_m5_discriminate.py,
scripts/hnp_negative_control.py); nothing upstream is imported or executed.
"""
from __future__ import annotations

import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import geo_lib as L  # noqa: E402

N = 7
T_BITS = 6
PT_W = 3
D_TRUE = 6
S1_SEED, S2_SEED, NPERM = 20260529, 20260601, 3000

IBM = [("IBM-P1", "results/shor_4bit_t6_1024shots_hnp_ibm_phase1.json"),
       ("IBM-R1", "results/shor_4bit_t6_1024shots_hnp_ibm_rep1.json"),
       ("IBM-R2", "results/shor_4bit_t6_1024shots_hnp_ibm_rep2.json"),
       ("IBM-R3", "results/shor_4bit_t6_1024shots_hnp_ibm_rep3.json")]
# upstream _discover_h2_results order: sorted by (shots, path)
H2 = [("H2E-16-phase1", "results/shor_4bit_t6_16shots_hnp_h2-1e_phase1.json"),
      ("H2E-16-rep2", "results/shor_4bit_t6_16shots_hnp_h2-1e_rep2.json"),
      ("H2E-16-rep3", "results/shor_4bit_t6_16shots_hnp_h2-1e_rep3.json"),
      ("H2E-16-rep4", "results/shor_4bit_t6_16shots_hnp_h2-1e_rep4.json"),
      ("H2E-230", "results/shor_azure_4bit_t6_230shots_quantinuum.sim.h2-1e_e5b6a654.json")]
IONQ = [("IonQ-aria1-1024", "results/shor_ionq_4bit_t6_1024shots_aria-1_67f5dc9e.json"),
        ("IonQ-forte1-1024", "results/shor_ionq_4bit_t6_1024shots_forte-1_06887538.json"),
        ("IonQ-aria1-256", "results/shor_ionq_4bit_t6_256shots_aria-1_835f7614.json")]

REPORTED = {
    "source": "docs/preregistration_hardware_m3.md section 7 and docs/preprint_genuineness_framework.md sections 6.1, 6.3, 6.4; README table",
    "IBM_pooled_S1_p_LR": 0.6508, "IBM_pooled_S1_p_sq": 0.6148,
    "H2_pooled_S1_p_LR": 0.0003, "H2_pooled_S1_p_sq": 0.0087,
    "H2_230_S1_p_LR": 0.0003, "H2_230_S1_p_sq": 0.0183,
    "H2_per_run_S1_p_LR": [0.058, 0.076, 0.042, 0.025, 0.000],
    "H2_pooled_S2": {"dclass": 0.649, "null": 0.287, "p": 0.0003},
    "IBM_pooled_S2": {"dclass": 0.290, "null": 0.288, "p": 0.42},
    "negative_control_table": {"IBM": {"0": 0.63, "1,6": 0.65, "2,5": 0.14, "3,4": 0.97},
                               "H2": {"0": 1.00, "1,6": 0.0003, "2,5": 0.52, "3,4": 0.99}},
    "IonQ_README": {"aria-1": "~0.03 (index-ratio)", "forte-1": "~0.15"},
}

RSQ, RNLL = L.s1_residual_tables(N, T_BITS)


def s1_test(jr, kr, dclass, R, seed=S1_SEED, nperm=NPERM):
    """Mirror of upstream significance_test (shot-wise means, same RNG stream)."""
    def stat(kk):
        scores = np.array([R[d][jr, kk].mean() for d in range(N)])
        mu = scores.mean()
        sd = scores.std() or 1.0
        return min((scores[d] - mu) / sd for d in dclass)
    obs = stat(kr)
    rng = np.random.default_rng(seed)
    null = np.empty(nperm)
    for i in range(nperm):
        null[i] = stat(rng.permutation(kr))
    p = (1 + int(np.count_nonzero(null <= obs))) / (1 + nperm)
    return float(obs), float(p), float(null.mean())


def s1_stratified(jr, kr, strata, dclass, R, seed, nperm=NPERM):
    """Same statistic, but k is shuffled only WITHIN each run (stratified null)."""
    def stat(kk):
        scores = np.array([R[d][jr, kk].mean() for d in range(N)])
        mu = scores.mean()
        sd = scores.std() or 1.0
        return min((scores[d] - mu) / sd for d in dclass)
    obs = stat(kr)
    rng = np.random.default_rng(seed)
    labs = np.unique(strata)
    idx = [np.nonzero(strata == lab)[0] for lab in labs]
    ge = 0
    for _ in range(nperm):
        kk = kr.copy()
        for ix in idx:
            kk[ix] = kr[ix][rng.permutation(len(ix))]
        ge += stat(kk) <= obs
    return float(obs), (1 + ge) / (1 + nperm)


def s2_test(sj, sk, dclass, seed=S2_SEED, nperm=NPERM, strata=None):
    obs = L.s2_frac(sj, sk, N, dclass)
    rng = np.random.default_rng(seed)
    null = np.empty(nperm)
    if strata is None:
        for i in range(nperm):
            null[i] = L.s2_frac(sj, rng.permutation(sk), N, dclass)
    else:
        labs = np.unique(strata)
        idx = [np.nonzero(strata == lab)[0] for lab in labs]
        for i in range(nperm):
            kk = sk.copy()
            for ix in idx:
                kk[ix] = sk[ix][rng.permutation(len(ix))]
            null[i] = L.s2_frac(sj, kk, N, dclass)
    p = (1 + int(np.count_nonzero(null >= obs))) / (1 + nperm)
    return float(obs), float(p), float(null.mean())


def load(repo, rel):
    _, counts = L.load_counts(os.path.join(repo, rel))
    u, v, r = L.expand_shots(counts, T_BITS, PT_W)
    return u, v, r


def main(repo, out):
    data = {}
    for lab, rel in IBM + H2 + IONQ:
        data[lab] = load(repo, rel)
    dc = (D_TRUE, (N - D_TRUE) % N)

    # S2 convention: rev chosen on the H2-230 run by max d-class fraction (upstream main())
    u, v, _ = data["H2E-230"]
    fr = {rev: L.s2_frac(L.s2_index(u, N, T_BITS, rev), L.s2_index(v, N, T_BITS, rev), N, dc) for rev in (False, True)}
    rev = False if fr[False] >= fr[True] else True

    res = {"reported": REPORTED, "S2_rev_calibration": {str(k): v for k, v in fr.items()}, "S2_rev_used": rev,
           "per_run": {}, "pooled": {}, "negative_control": {}, "stratified_pooled": {}}
    for lab in [x[0] for x in IBM + H2 + IONQ]:
        u, v, _ = data[lab]
        jr, kr = u % N, v % N
        o_sq, p_sq, _ = s1_test(jr, kr, dc, RSQ)
        o_lr, p_lr, _ = s1_test(jr, kr, dc, RNLL)
        sj, sk = L.s2_index(u, N, T_BITS, rev), L.s2_index(v, N, T_BITS, rev)
        o2, p2, nm2 = s2_test(sj, sk, dc)
        res["per_run"][lab] = dict(shots=int(len(u)), S1_z_sq=o_sq, S1_p_sq=p_sq, S1_z_LR=o_lr, S1_p_LR=p_lr,
                                   S2_dclass=o2, S2_null_mean=nm2, S2_p=p2)
        print(f"{lab:18s} N={len(u):5d}  S1 p_sq={p_sq:.4f} p_LR={p_lr:.4f}   S2 {o2:.3f} vs {nm2:.3f} p={p2:.4f}")

    for plat, group in (("IBM", IBM), ("H2", H2)):
        labs = [x[0] for x in group]
        u = np.concatenate([data[l][0] for l in labs])
        v = np.concatenate([data[l][1] for l in labs])
        strata = np.concatenate([np.full(len(data[l][0]), i) for i, l in enumerate(labs)])
        jr, kr = u % N, v % N
        o_sq, p_sq, _ = s1_test(jr, kr, dc, RSQ)
        o_lr, p_lr, _ = s1_test(jr, kr, dc, RNLL)
        sj, sk = L.s2_index(u, N, T_BITS, rev), L.s2_index(v, N, T_BITS, rev)
        o2, p2, nm2 = s2_test(sj, sk, dc)
        res["pooled"][plat] = dict(shots=int(len(u)), S1_z_sq=o_sq, S1_p_sq=p_sq, S1_z_LR=o_lr, S1_p_LR=p_lr,
                                   S2_dclass=o2, S2_null_mean=nm2, S2_p=p2)
        print(f"POOLED {plat:5s} N={len(u):5d}  S1 p_sq={p_sq:.4f} p_LR={p_lr:.4f}   S2 {o2:.3f} vs {nm2:.3f} p={p2:.4f}")
        # stratified (within-run) permutation, our seed
        _, ps_lr = s1_stratified(jr, kr, strata, dc, RNLL, seed=7001)
        _, ps_sq = s1_stratified(jr, kr, strata, dc, RSQ, seed=7002)
        _, ps2, _ = s2_test(sj, sk, dc, seed=7003, strata=strata)
        res["stratified_pooled"][plat] = dict(S1_p_LR=ps_lr, S1_p_sq=ps_sq, S2_p=ps2, seeds=[7001, 7002, 7003])
        print(f"   stratified-within-run: S1 p_LR={ps_lr:.4f} p_sq={ps_sq:.4f}  S2 p={ps2:.4f}")
        # negative control: every +/- class with the upstream seed
        nc = {}
        for drep in [0] + list(range(1, N // 2 + 1)):
            cls = (drep, (N - drep) % N)
            _, a, _ = s1_test(jr, kr, cls, RSQ)
            _, b, _ = s1_test(jr, kr, cls, RNLL)
            nc[",".join(str(x) for x in sorted(set(cls)))] = {"p_sq": a, "p_LR": b}
        res["negative_control"][plat] = nc
        print("   negative control:", {k: (round(x['p_sq'], 4), round(x['p_LR'], 4)) for k, x in nc.items()})

    # minimum attainable p-value of a 3000-permutation test
    res["min_attainable_p_3000_perms"] = 1 / 3001
    json.dump(res, open(out, "w"), indent=1)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
