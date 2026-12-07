"""t0_selftest.py -- implementation checks of this track (frontier_std).

1. provenance: sha256 of every upstream file used (read-only).
2. rule_sg_v3 (canonical generalised rule) vs the frozen rule_s_v3 at r = 11, (4,4), registered H-direct visibilities,
   alpha1 = 1e-7: f, pair increments, every pair log-e, log E_I, D0 keys, tie sizes and decisions on
   (a) ideal-law tables, (b) uniform / product tables, (c) r = 11 proxy-law tables (K-median, x1.5, x2),
   (d) constructed exact-tie tables (constant D0 counts; key j and r - j tie in exact arithmetic).
3. rule_sg_v3 vs fc_rules.RuleSg (FR-C) and rule_sr.RuleSR (FR-S) at r = 13 (4,4) and r = 17 (4,4) and (5,5):
   decision agreement on simulated proxy-law tables (expected differences: the D0 tie rule only).
4. kfg_g (generalised KF-G) vs registered kfg_v41 at 16 x 16.
5. fast proxy simulator (CZ-pair merge) vs the unmodified fc_sim.BranchDMn; noiseless proxy target = ideal law,
   noiseless KF proxy = delta(u=0) x F_Mb(phi_b - v/Mb).
Output: out/t0_selftest.json, out/t0_provenance.json
Run: /Users/topamini/code/양자연구/.venv/bin/python -I t0_selftest.py
"""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fs_lib as FS  # noqa: E402

FS.limit_threads(2)
import importlib.util  # noqa: E402
import json  # noqa: E402
import time  # noqa: E402

import numpy as np  # noqa: E402

import fs_sim as SS  # noqa: E402
import kfg_g as KGG  # noqa: E402
import rule_sg_v3 as RG  # noqa: E402


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def tables(Q, N, T, rng, ncell):
    Q = np.clip(np.asarray(Q, float).ravel(), 0, None)
    Q = Q / Q.sum()
    q, rr = divmod(int(N), 8)
    n0 = q * 2 + min(rr, 2)
    d0 = rng.multinomial(n0, Q, size=T)
    d1 = rng.multinomial(int(N) - n0, Q, size=T)
    return d0 + d1, d0, d1


def compare_v3(rs, rg, full, d0, d1):
    a = rs.decide_batch(full, d0, d1, return_pairs=True)
    b = rg.decide_batch(full, d0, d1, return_pairs=True)
    LEa, LEb = a["pair_log_e"], b["pair_log_e"]
    m = ~np.isnan(LEa)
    return dict(tables=int(full.shape[0]),
                max_abs_pair_log_e=float(np.max(np.abs(LEa[m] - LEb[m]))),
                pair_log_e_bitwise_equal=bool(np.array_equal(LEa[m], LEb[m])),
                max_abs_log_EI=float(np.max(np.abs(a["log_EI"] - b["log_EI"]))),
                log_EI_bitwise_equal=bool(np.array_equal(a["log_EI"], b["log_EI"])),
                d0_key_equal=bool(np.array_equal(a["d0_key"], b["d0_key"])),
                tie_size_equal=bool(np.array_equal(a["d0_tie_size"], b["d0_tie_size"])),
                max_tie_size=int(np.max(a["d0_tie_size"])),
                decisions_equal=bool(np.array_equal(a["cert_key"], b["cert_key"]) and np.array_equal(a["d_hat"], b["d_hat"])),
                n_certified=int(a["certified"].sum()))


def main():
    t_start = time.time()
    out = {}
    FS.dumpj(FS.provenance(), os.path.join(FS.OUT, "t0_provenance.json"))
    # ------------------------------------------------------------------ 2. r = 11 equivalence with frozen v3
    sys.path.insert(0, FS.W9)
    rsv3 = load("rule_s_v3_frozen", FS.UPSTREAM["rule_s_v3"])
    rs = rsv3.RuleS(prereg=FS.UPSTREAM["prereg_rule_s_v3"], design="H-direct/T5/(4,4)")
    pre = json.load(open(FS.UPSTREAM["prereg_rule_s_v3"]))
    dv = pre["rule"]["designs"]["H-direct/T5/(4,4)"]
    rg = RG.RuleSgV3(11, 4, 4, dv["Va"], dv["Vb"])
    eq = dict(alpha1_equal=(rg.alpha1 == rs.alpha1), alpha2_equal=(rg.alpha2 == rs.alpha2),
              thr1=rg.thr1, thr2=rg.thr2, f_max_abs=float(np.max(np.abs(rg.f - rs.f))),
              f_bitwise=bool(np.array_equal(rg.f, rs.f)), Y_bitwise=bool(np.array_equal(rg.Y, rs.Y)),
              LF_bitwise=bool(np.array_equal(rg.LF, rs.LF)))
    rng = np.random.default_rng(FS.seed_of("t0|r11"))
    groups = {}
    acc = []
    Pid = RG.ideal_models(11, 4, 4)
    for N in (256, 1024, 8192):
        for d in range(1, 11):
            Q = 0.15 * Pid[d - 1] + 0.85 / 256
            acc.append(tables(Q, N, 60, rng, 256))
    groups["ideal_mixture_eta0.15"] = acc
    acc = []
    for N in (1000, 8192):
        acc.append(tables(np.full(256, 1 / 256), N, 300, rng, 256))
        pa = rng.dirichlet(np.ones(16))
        pb = rng.dirichlet(np.ones(16))
        acc.append(tables(np.outer(pa, pb).ravel(), N, 300, rng, 256))
    groups["uniform_and_product"] = acc
    kap = FS.kappas()
    acc = []
    for st, sc in (("K-median", 1.0), ("K-median", 1.5), ("K-median", 2.0), ("K-good", 1.0)):
        for d in (1, 2, 4, 7, 10):
            Q, _, _ = SS.simulate_law(11, 4, 4, d, 63.0, kap[st], st, sc)
            for N in (1024, 4096, 8192):
                acc.append(tables(Q, N, 40, rng, 256))
    groups["r11_proxy_laws"] = acc
    # constructed exact ties: constant D0 counts (L_j = L_{r-j} in exact arithmetic)
    acc = []
    for c in (1, 3, 8):
        T = 200
        d0 = np.full((T, 256), c, dtype=np.int64)
        n0 = 256 * c
        N = n0 * 4                       # n0 = N/4 exactly for N divisible by 8
        Q = 0.2 * Pid[6] + 0.8 / 256
        d1 = rng.multinomial(N - n0, Q, size=T)
        acc.append((d0 + d1, d0, d1))
    groups["constructed_ties"] = acc
    res = {}
    for g, lst in groups.items():
        parts = [compare_v3(rs, rg, *x) for x in lst]          # one call per N (v3 checks the split sizes)
        res[g] = dict(tables=sum(p["tables"] for p in parts),
                      max_abs_pair_log_e=max(p["max_abs_pair_log_e"] for p in parts),
                      pair_log_e_bitwise_equal=all(p["pair_log_e_bitwise_equal"] for p in parts),
                      max_abs_log_EI=max(p["max_abs_log_EI"] for p in parts),
                      log_EI_bitwise_equal=all(p["log_EI_bitwise_equal"] for p in parts),
                      d0_key_equal=all(p["d0_key_equal"] for p in parts),
                      tie_size_equal=all(p["tie_size_equal"] for p in parts),
                      max_tie_size=max(p["max_tie_size"] for p in parts),
                      decisions_equal=all(p["decisions_equal"] for p in parts),
                      n_certified=sum(p["n_certified"] for p in parts))
    eq["groups"] = res
    eq["all_decisions_equal"] = all(v["decisions_equal"] and v["d0_key_equal"] for v in res.values())
    eq["max_abs_log_e_any"] = max(max(v["max_abs_pair_log_e"], v["max_abs_log_EI"]) for v in res.values())
    out["r11_vs_frozen_rule_s_v3"] = eq
    print("r11 equivalence", eq["all_decisions_equal"], eq["max_abs_log_e_any"], flush=True)
    # ------------------------------------------------------------------ 3. r = 13, 17 vs FR-C / FR-S implementations
    import fc_rules as FR
    sys.path.insert(0, FS.FSTAT)
    rsr = load("rule_sr_frs", FS.UPSTREAM["rule_sr"])
    cross = {}
    for (r, cfg, B) in ((13, (4, 4), 80.5), (17, (4, 4), 201.0), (17, (5, 5), 201.0)):
        ma, mb = cfg
        laws = {}
        for d in range(1, r):
            Q, _, _ = SS.simulate_law(r, ma, mb, d, B, kap["K-median"], "K-median", 1.0)
            laws[d] = Q.ravel()
        Va, Vb, _ = RG.fit_vis_pooled(laws, r, ma, mb)
        g = RG.RuleSgV3(r, ma, mb, Va, Vb)
        f1 = FR.RuleSg(r, ma, mb, Va, Vb)
        f2 = rsr.RuleSR(r, Va, Vb)
        n_tab = agree1 = agree2 = 0
        maxd1 = maxd2 = 0.0
        ties = 0
        ncert = 0
        for d in range(1, r):
            for N in (2048, 8192, 32768):
                full, d0, d1 = tables(laws[d], N, 25, rng, 1 << (ma + mb))
                a = g.decide_batch(full, d0, d1)
                b_hat, b_cert, b_LI, b_Lm = f1.decide(full, d0, d1)
                c = f2.decide(full, d0, d1)
                agree1 += int(np.sum((np.where(b_cert, b_hat, 0) == a["cert_key"])))
                agree2 += int(np.sum(c["cert_key"] == a["cert_key"]))
                maxd1 = max(maxd1, float(np.max(np.abs(b_LI - a["log_EI"]))))
                maxd2 = max(maxd2, float(np.max(np.abs(c["log_EI"] - a["log_EI"]))))
                ties += int(np.sum(a["d0_tie_size"] > 1))
                ncert += int(a["certified"].sum())
                n_tab += full.shape[0]
        cross[f"r{r}|{ma},{mb}"] = dict(tables=n_tab, certified_by_rule_sg_v3=ncert,
                                         agree_fc_rules=agree1, agree_rule_sr=agree2,
                                         max_abs_log_EI_vs_fc_rules=maxd1, max_abs_log_EI_vs_rule_sr=maxd2,
                                         tables_with_d0_tie=ties, alpha1=g.alpha1, thr1=g.thr1,
                                         alpha1_fc_rules=f1.alpha1, alpha1_rule_sr=f2.alpha1)
        print("cross", r, cfg, cross[f"r{r}|{ma},{mb}"], flush=True)
    out["cross_implementations"] = cross
    # ------------------------------------------------------------------ 4. KF-G
    kg = load("kfg_v41_frozen", FS.UPSTREAM["kfg_v41"])
    full, d0, d1 = tables(np.full(256, 1 / 256), 8192, 400, rng, 256)
    Qk, _, _ = SS.simulate_law(11, 4, 4, "KF", 63.0, kap["K-median"], "K-median", 1.5)
    f2_, d02, d12 = tables(Qk, 30000, 400, rng, 256)
    D0 = np.concatenate([d0, d02])
    D1 = np.concatenate([d1, d12])
    a = kg.kfg_log_e(D0, D1)
    b = KGG.kfg_log_e(D0, D1, 4, 4)
    out["kfg_vs_registered"] = dict(tables=int(len(a)), max_abs=float(np.max(np.abs(a - b))),
                                    bitwise=bool(np.array_equal(a, b)),
                                    alarms_equal=bool(np.array_equal(a >= KGG.threshold(), b >= kg.threshold())))
    print("kfg", out["kfg_vs_registered"], flush=True)
    # ------------------------------------------------------------------ 5. simulator checks
    sims = {}
    import dmsim as DM
    import fc_sim as S
    for (r, cfg, B, d, st, sc) in ((13, (4, 4), 80.5, 5, "K-median", 1.5), (17, (4, 4), 201.0, 13, "K-good", 1.0),
                                   (19, (4, 4), 316.25, "KF", "K-median", 1.0), (23, (5, 5), 353.6, 13, "K-good", 1.0)):
        t0 = time.time()
        Qa, da, _ = SS.simulate_law(r, cfg[0], cfg[1], d, B, kap[st], st, sc, fast=True)
        ta = time.time() - t0
        t0 = time.time()
        Qb, db, _ = SS.simulate_law(r, cfg[0], cfg[1], d, B, kap[st], st, sc, fast=False)
        tb = time.time() - t0
        sims[f"r{r}|{cfg}|{d}|{st}|x{sc}"] = dict(max_abs_diff=float(np.max(np.abs(Qa - Qb))), dur_equal=bool(da == db),
                                                 sec_fast=ta, sec_orig=tb)
    noiseless = {}
    for (r, cfg) in ((11, (4, 4)), (13, (4, 4)), (17, (4, 4)), (19, (4, 4)), (23, (5, 5))):
        ma, mb = cfg
        for d in (1, 2, r - 1, "KF"):
            ops, nq, _ = SS.build_ops(r, ma, mb, d, 100.0, 1.0)
            sim = SS.BranchDMfast(DM.Noise(), nq, ma, mb)
            sim.run_ops(ops)
            Q = sim.law_uv()
            ref = SS.kf_ideal(ma, mb) if d == "KF" else RG.ideal_joint(d, ma, mb, r)
            noiseless[f"r{r}|{ma},{mb}|{d}"] = float(0.5 * np.abs(Q - ref).sum())
    out["simulator_fast_vs_orig"] = sims
    out["noiseless_tvd_to_ideal"] = noiseless
    out["noiseless_max_tvd"] = max(noiseless.values())
    out["checks"] = dict(
        r11_rule_equivalence=bool(eq["all_decisions_equal"] and eq["max_abs_log_e_any"] <= 1e-9),
        kfg_equivalence=bool(out["kfg_vs_registered"]["max_abs"] <= 1e-9 and out["kfg_vs_registered"]["alarms_equal"]),
        fast_sim_equivalence=bool(max(v["max_abs_diff"] for v in sims.values()) <= 1e-12),
        noiseless_ideal=bool(out["noiseless_max_tvd"] <= 1e-12))
    out["sec"] = time.time() - t_start
    FS.dumpj(out, os.path.join(FS.OUT, "t0_selftest.json"))
    print(json.dumps(out["checks"]), f"{out['sec']:.0f}s", flush=True)


if __name__ == "__main__":
    main()
