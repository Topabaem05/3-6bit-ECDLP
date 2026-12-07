"""G5 - (c) noise-only pass rates of the upstream success criteria, and of our rule-S-style
decision, under key-free laws.

Usage:
  python -I g5_null_passrate.py <external_repo_dir> <out_json> [reps] [n_perm]

Criteria evaluated (upstream definitions read as text):
  C_succ   key-recovery 'success' flag: HNP top-10 + verify (n = 7, n = 31) and the
           Phase-0 t = 3 direct/pairwise + verify extractor (n = 7);
  C_S1     pre-registered primary gate: pooled S1 p_LR < 0.05 (shuffle k vs j);
  C_S2     co-primary: pooled S2 index-ratio d-class p < 0.05;
  C_both   C_S1 and C_S2.
Simulated permutation tests use n_perm (default 999) instead of 3000 (validity is unchanged;
only the p-value resolution differs).
Key-free scenarios (no law below depends on d):
  N1 uniform i.i.d. 15-bit outcomes;
  N2 product of the empirical marginals of the pooled IBM data (= the shuffle null);
  N3 five runs (32, 64, 128, 256, 256 shots, the pre-registered physical ladder), each an
     i.i.d. PRODUCT law, with run-to-run drift of the readout bias (P(bit = 1) = q_run);
     pooled as upstream does (plain shuffle);
  N4 common-mode copy: with prob eps the k register equals the j register, else independent uniform;
  N5 common-mode mirror: with prob eps v = (M - u) mod M, else independent uniform.
"""
from __future__ import annotations

import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import geo_lib as L  # noqa: E402
from g4b_rule_s_index import index_laws, budget  # noqa: E402

N7, T6, M6 = 7, 6, 64
DC = (6, 1)
RSQ, RNLL = L.s1_residual_tables(N7, T6)
S_IDX = L.s2_index(np.arange(M6), N7, T6)


def their_tests(u, v, n_perm, rng):
    """p-values of S1 (LR and sq) and S2 for one dataset (pooled, plain shuffle)."""
    jr, kr = u % N7, v % N7
    T1 = L.table(jr, kr, N7, N7)
    o_lr = L.s1_stat_from_tables(T1, RNLL, DC)
    o_sq = L.s1_stat_from_tables(T1, RSQ, DC)
    sj, sk = S_IDX[u], S_IDX[v]
    o2 = L.s2_table_frac(L.table(sj, sk, N7, N7), N7, DC)
    # one shared permutation stream: permute shot order of v, derive both tables
    ge_lr = ge_sq = ge2 = 0
    N = len(u)
    B0 = 0
    while B0 < n_perm:
        B = min(333, n_perm - B0)
        P = rng.permuted(np.tile(np.arange(N), (B, 1)), axis=1)
        vp = v[P]
        codes1 = jr[None, :] * N7 + (vp % N7) + (np.arange(B)[:, None] * 49)
        Tp1 = np.bincount(codes1.ravel(), minlength=B * 49).reshape(B, N7, N7)
        codes2 = sj[None, :] * N7 + S_IDX[vp] + (np.arange(B)[:, None] * 49)
        Tp2 = np.bincount(codes2.ravel(), minlength=B * 49).reshape(B, N7, N7)
        ge_lr += int(np.count_nonzero(L.s1_stat_from_tables(Tp1, RNLL, DC) <= o_lr))
        ge_sq += int(np.count_nonzero(L.s1_stat_from_tables(Tp1, RSQ, DC) <= o_sq))
        ge2 += int(np.count_nonzero(L.s2_table_frac(Tp2, N7, DC) >= o2))
        B0 += B
    f = lambda g: (1 + g) / (1 + n_perm)
    return f(ge_lr), f(ge_sq), f(ge2)


def sample_bits(N, q, rng, nb=6):
    bits = (rng.random((N, nb)) < q).astype(np.int64)
    return (bits << np.arange(nb)[None, :]).sum(1)


def scenario(name, N, rng, ibm_uv=None, eps=None):
    if name == "N1":
        return rng.integers(0, M6, N), rng.integers(0, M6, N), None
    if name == "N2":
        u, v = ibm_uv
        iu = rng.integers(0, len(u), N)
        iv = rng.integers(0, len(v), N)
        return u[iu], v[iv], None
    if name == "N3":
        sizes = [32, 64, 128, 256, 256]
        qs = [0.50, 0.44, 0.38, 0.32, 0.26]
        us, vs, st = [], [], []
        for i, (s, q) in enumerate(zip(sizes, qs)):
            us.append(sample_bits(s, q, rng))
            vs.append(sample_bits(s, q, rng))
            st.append(np.full(s, i))
        return np.concatenate(us), np.concatenate(vs), np.concatenate(st)
    if name in ("N4", "N5"):
        u = rng.integers(0, M6, N)
        v = rng.integers(0, M6, N)
        m = rng.random(N) < eps
        v = np.where(m, u if name == "N4" else (M6 - u) % M6, v)
        return u, v, None
    raise ValueError(name)


def hnp_success_rate(n, t, N, reps, rng, d_true):
    hits = 0
    M = 1 << t
    for _ in range(reps):
        u = rng.integers(0, M, N)
        v = rng.integers(0, M, N)
        ok, _ = L.hnp_recover_top_k(u % n, v % n, n, t, d_true, top_k=10)
        hits += ok
    return hits


def p0_direct_success(N, reps, rng, n=7, t=3, d_true=6):
    """Phase-0 extract(): Pass 1 d=(r-j)k^-1, Pass 2 same-r pairs; success iff any candidate == d."""
    M = 1 << t
    hits = 0
    for _ in range(reps):
        j = rng.integers(0, M, N) % n
        k = rng.integers(0, M, N) % n
        r = rng.integers(0, 8, N) % n
        ok = False
        nz = k != 0
        inv = np.array([0] + [pow(x, -1, n) for x in range(1, n)])
        if np.any(((r[nz] - j[nz]) * inv[k[nz]]) % n == d_true):
            ok = True
        hits += ok
    return hits


def main(repo, out, reps=400, n_perm=999):
    rng = np.random.default_rng(777)
    res = {"reps": reps, "n_perm": n_perm, "C_succ": {}, "their_gates": {}, "rule_s_index": {}, "applied_to_other_runs": {}}
    # ---------------- C_succ
    res["C_succ"]["n7_hnp_top10_analytic"] = "top_k = 10 >= n = 7, so every d in [0, 7) is verified; the true key always verifies -> success = 1 for ANY data (incl. the all-zero syntax-checker output, whose file records success = true)"
    hs = hnp_success_rate(7, 6, 1024, 2000, rng, 6)
    res["C_succ"]["n7_hnp_top10_uniform_N1024"] = {"success": hs, "reps": 2000}
    hs31 = hnp_success_rate(31, 8, 1024, 2000, rng, 18)
    res["C_succ"]["n31_hnp_top10_uniform_N1024"] = {"success": hs31, "reps": 2000, "rate": hs31 / 2000, "wilson95": L.wilson(hs31, 2000)}
    p0 = p0_direct_success(4096, 2000, rng)
    res["C_succ"]["p0_t3_direct_verify_uniform_N4096"] = {"success": p0, "reps": 2000}
    res["C_succ"]["p0_22bit_from_their_numbers"] = {"expected_random_hits": 10.0, "source": "results/shor_22bit_t12_analysis.md ('expected 10.0 from random alone')",
                                                     "P_at_least_one_hit_poisson": 1 - float(np.exp(-10.0))}
    res["C_succ"]["p0_19bit_t12_from_their_numbers"] = {"observed_hits": 1, "expected_random_hits": [0.076, 0.095],
                                                         "source": "results/shor_19bit_t12_step1_analysis.md, shor_19bit_t14_step2_analysis.md",
                                                         "P_at_least_one_hit_poisson": [1 - float(np.exp(-0.076)), 1 - float(np.exp(-0.095))]}
    print("C_succ:", res["C_succ"])
    # ---------------- their gates under key-free laws
    _, c = None, None
    ibm_u, ibm_v = [], []
    for f in ["shor_4bit_t6_1024shots_hnp_ibm_phase1.json", "shor_4bit_t6_1024shots_hnp_ibm_rep1.json",
              "shor_4bit_t6_1024shots_hnp_ibm_rep2.json", "shor_4bit_t6_1024shots_hnp_ibm_rep3.json"]:
        _, cc = L.load_counts(os.path.join(repo, "results", f))
        u, v, _ = L.expand_shots(cc, 6, 3)
        ibm_u.append(u); ibm_v.append(v)
    ibm_uv = (np.concatenate(ibm_u), np.concatenate(ibm_v))
    keys, Pidx, _ = index_laws(7, 6)
    b1, b2, a = budget(7)
    rs = L.RuleSGeo(Pidx, keys, 7, 7, a, a)
    plan = [("N1", 294, None), ("N1", 512, None), ("N1", 4096, None), ("N2", 4096, None), ("N3", 736, None),
            ("N4", 294, 0.05), ("N4", 512, 0.05), ("N4", 512, 0.10), ("N4", 512, 0.20),
            ("N5", 294, 0.05), ("N5", 512, 0.10), ("N5", 512, 0.20)]
    for (sc, N, eps) in plan:
        key = f"{sc}_N{N}" + (f"_eps{eps}" if eps is not None else "")
        rr = reps if N <= 1024 else max(100, reps // 2)
        cnt = {"S1_LR": 0, "S1_sq": 0, "S2": 0, "S1LR_and_S2": 0}
        rs_cnt = {"certified_any": 0, "certified_6": 0, "certified_other": 0}
        rs_reps = min(rr, 200)
        for q in range(rr):
            u, v, st = scenario(sc, N, rng, ibm_uv=ibm_uv, eps=eps)
            p_lr, p_sq, p2 = their_tests(u, v, n_perm, rng)
            cnt["S1_LR"] += p_lr < 0.05
            cnt["S1_sq"] += p_sq < 0.05
            cnt["S2"] += p2 < 0.05
            cnt["S1LR_and_S2"] += (p_lr < 0.05) and (p2 < 0.05)
            if q < rs_reps:
                cells = S_IDX[u] * 7 + S_IDX[v]
                if st is None:
                    dec, _, _ = rs.decide(cells, 50_000 + q)
                else:  # per-run E_I product, pair tests on all shots (our pooled rule)
                    LE = rs.pair_log_e(np.bincount(cells, minlength=49).astype(float))
                    LI = 0.0
                    for s_ in np.unique(st):
                        d_, _, li = rs.decide(cells[st == s_], 60_000 + 10 * q + int(s_))
                        LI += li
                    dec = rs.decide_from(LE, LI)
                if dec["certified"]:
                    rs_cnt["certified_any"] += 1
                    rs_cnt["certified_6" if dec["certified_key"] == 6 else "certified_other"] += 1
        res["their_gates"][key] = {k: {"count": int(x), "reps": rr, "rate": x / rr, "wilson95": L.wilson(int(x), rr)} for k, x in cnt.items()}
        res["rule_s_index"][key] = {k: {"count": int(x), "reps": rs_reps, "rate": x / rs_reps,
                                        "clopper95_upper": L.clopper_upper(int(x), rs_reps)} for k, x in rs_cnt.items()}
        print(f"{key:18s} their: S1_LR {cnt['S1_LR']}/{rr}  S1_sq {cnt['S1_sq']}/{rr}  S2 {cnt['S2']}/{rr}  both {cnt['S1LR_and_S2']}/{rr} | "
              f"ruleS(index) cert any {rs_cnt['certified_any']}/{rs_reps} (6: {rs_cnt['certified_6']}, other: {rs_cnt['certified_other']})")
    # ---------------- their S1/S2 gates applied (by us) to the Phase-0 t = 3 hardware run
    _, cc = L.load_counts(os.path.join(repo, "results/_ibm_4bit_counts.json"))
    u, v, _ = L.expand_shots(cc, 3, 3)
    Rsq3, Rnll3 = L.s1_residual_tables(7, 3)
    s3 = L.s2_index(np.arange(8), 7, 3)
    jr, kr = u % 7, v % 7
    out_p = {}
    for name, R in (("S1_LR", Rnll3), ("S1_sq", Rsq3)):
        obs = L.s1_stat_from_tables(L.table(jr, kr, 7, 7), R, DC)
        null = np.concatenate([L.s1_stat_from_tables(T, R, DC) for T in L.perm_tables(jr, kr, 7, 7, 2999, np.random.default_rng(31))])
        out_p[name] = (1 + int((null <= obs).sum())) / 3000
    obs2 = L.s2_table_frac(L.table(s3[u], s3[v], 7, 7), 7, DC)
    null2 = np.concatenate([L.s2_table_frac(T, 7, DC) for T in L.perm_tables(s3[u], s3[v], 7, 7, 2999, np.random.default_rng(32))])
    out_p["S2"] = (1 + int((null2 >= obs2).sum())) / 3000
    out_p["S2_dclass"] = float(obs2)
    # all classes for S2 on this run
    cls_p = {}
    for drep in range(1, 4):
        cls = (drep, 7 - drep)
        o = L.s2_table_frac(L.table(s3[u], s3[v], 7, 7), 7, cls)
        nl = np.concatenate([L.s2_table_frac(T, 7, cls) for T in L.perm_tables(s3[u], s3[v], 7, 7, 2999, np.random.default_rng(40 + drep))])
        cls_p[f"{drep},{7 - drep}"] = {"frac": float(o), "p": (1 + int((nl >= o).sum())) / 3000}
    out_p["S2_all_classes"] = cls_p
    res["applied_to_other_runs"]["P0-IBM-fez-4bit-t3"] = out_p
    print("their gates applied to P0 t=3 run:", out_p)
    json.dump(res, open(out, "w"), indent=1)


if __name__ == "__main__":
    a = sys.argv
    main(a[1], a[2], int(a[3]) if len(a) > 3 else 400, int(a[4]) if len(a) > 4 else 999)
