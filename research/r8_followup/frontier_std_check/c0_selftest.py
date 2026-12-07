"""c0_selftest.py -- implementation checks of the checker's own code.
 (1) rule_g at r = 11 (registered H-direct visibilities, alpha1 = 1e-7) vs the frozen w9_rules3/rule_s_v3.py:
     pair log-e, log E_I, D0 keys, tie sizes, decisions on mixed / product / uniform / forced-tie tables;
 (2) generalised KF-G vs w13 kfg_v41.py at 16 x 16;
 (3) own curve tables vs FR-C fc_lib.Curve; noiseless proxy target / KF laws vs ideal laws;
 (4) cross-implementation at r = 13, 17: decisions of rule_g vs FR-C fc_rules.RuleSg and FR-S rule_sr.RuleSR
     (upstream) and the producer's rule_sg_v3.RuleSgV3 (comparison only).
Output: out/c0_selftest.json
"""
import json
import os
import sys
import time

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ck_lib as CL  # noqa: E402
import numpy as np  # noqa: E402
import rule_g as G  # noqa: E402

out = {}
t0 = time.time()

# ------------------------------------------------------------------ (1) r = 11 vs rule_s_v3
sys.path.insert(0, os.path.join(CL.R6, "w9_rules3"))
import rule_s_v3 as V3  # noqa: E402

ref = V3.RuleS(design="H-direct/T5/(4,4)")
pre = json.load(open(os.path.join(CL.R6, "w9_rules3", "prereg_rule_s_v3.json")))["rule"]["designs"]["H-direct/T5/(4,4)"]
mine = G.RuleG(11, 4, 4, pre["Va"], pre["Vb"])
assert abs(mine.alpha1 - 1e-7) < 1e-20
rng = np.random.default_rng(CL.seed_of("c0|r11"))
Pid = np.array([G.ideal_law(d, 11, 4, 4).ravel() for d in range(1, 11)])
U = np.full(256, 1 / 256)
cases = []
for N in (512, 2048, 8192):
    n0, n1 = G.RuleG.sizes(N)
    for kind in ("mix", "prod", "unif", "tie"):
        T = 200
        if kind == "mix":
            Qs = []
            for t in range(T):
                d = rng.integers(1, 11)
                eta = rng.uniform(0, 0.4)
                Qs.append(eta * Pid[d - 1] + (1 - eta) * U)
            d0 = np.array([rng.multinomial(n0, q) for q in Qs])
            d1 = np.array([rng.multinomial(n1, q) for q in Qs])
        elif kind == "prod":
            a = rng.dirichlet(np.ones(16) * 3, size=T)
            b = rng.dirichlet(np.ones(16) * 3, size=T)
            Qs = (a[:, :, None] * b[:, None, :]).reshape(T, 256)
            d0 = np.array([rng.multinomial(n0, q) for q in Qs])
            d1 = np.array([rng.multinomial(n1, q) for q in Qs])
        elif kind == "unif":
            d0 = rng.multinomial(n0, U, size=T)
            d1 = rng.multinomial(n1, U, size=T)
        else:   # forced D0 ties: constant D0 counts (needs n0 divisible by 256 -> use the closest valid N)
            c = n0 // 256
            if c == 0:
                continue
            d0 = np.full((T, 256), c)
            d0[:, : n0 - 256 * c] += 1
            mixq = 0.3 * Pid[rng.integers(0, 10, size=T)] + 0.7 * U
            d1 = np.array([rng.multinomial(n1, q) for q in mixq])
        full = d0 + d1
        r = ref.decide_batch(full, d0, d1, return_pairs=True)
        LEm = mine.pair_log_e(full)
        LI, k0, ts = mine.log_e_indep(d0, d1, diag=True)
        dm = mine.decide(full, d0, d1)
        # rule_s_v3 pair array (T,10,10) diag nan -> to (T,10,9)
        LEr = np.array([[np.delete(r["pair_log_e"][t, j], j) for j in range(10)] for t in range(len(full))])
        cases.append(dict(N=N, kind=kind, T=int(len(full)),
                          max_abs_pair=float(np.abs(LEr - LEm).max()), max_abs_LI=float(np.abs(r["log_EI"] - LI).max()),
                          d0_key_equal=bool(np.array_equal(r["d0_key"], k0)),
                          tie_equal=bool(np.array_equal(r["d0_tie_size"], ts)), max_tie=int(ts.max()),
                          decision_equal=bool(np.array_equal(r["certified"], dm["cert"]) and np.array_equal(r["d_hat"], dm["dhat"])),
                          n_cert=int(dm["cert"].sum())))
        print(cases[-1], flush=True)
out["r11_vs_rule_s_v3"] = cases
out["r11_all_equal"] = all(c["d0_key_equal"] and c["tie_equal"] and c["decision_equal"] and c["max_abs_pair"] < 1e-9
                           and c["max_abs_LI"] < 1e-9 for c in cases)

# ------------------------------------------------------------------ (2) KF-G
sys.path.insert(0, os.path.join(CL.R6, "w13_campaign_v4_1", "protocol"))
import kfg_v41 as KG  # noqa: E402

d0 = rng.multinomial(2048, U, size=300)
d1 = rng.multinomial(6144, rng.dirichlet(np.ones(256) * 50), size=300)
a = KG.kfg_log_e(d0, d1)
b = G.kfg_log_e(d0, d1, 16, 16)
out["kfg_max_abs_diff"] = float(np.abs(a - b).max())
print("kfg diff", out["kfg_max_abs_diff"])

# ------------------------------------------------------------------ (3) curve tables, noiseless laws
sys.path.insert(0, CL.FRC)
import fc_lib as FL  # noqa: E402

tabs_ok = True
for r, (p, aa, bb, Gp) in CL.CURVES.items():
    C = FL.Curve(p, aa, bb, Gp)
    Cm = CL.Curve(r)
    for k in range(r):
        t_fc = np.concatenate([C.perm(C.mul(k)), np.arange(r, 1 << (r - 1).bit_length())])
        tabs_ok &= bool(np.array_equal(t_fc, Cm.table(k)))
out["curve_tables_equal_fc_lib"] = tabs_ok
print("tables equal", tabs_ok)
nl = {}
for (r, m) in ((11, 4), (13, 4), (17, 4), (17, 5)):
    laws, _, _ = CL.sim_group(r, m, "K-median", 1.0, 100.0, 1.0, keys=[1, 2, r - 2], noiseless=True)
    Mb = 1 << m
    tv = max(0.5 * np.abs(laws[d] - G.ideal_law(d, r, m, m).ravel()).sum() for d in (1, 2, r - 2))
    kf_ideal = np.zeros((1 << m, Mb))
    kf_ideal[0] = G.fejer(Mb, 1.0 / (1 << (m + 1)) - np.arange(Mb) / Mb)
    tvk = 0.5 * np.abs(laws["KF"] - kf_ideal.ravel()).sum()
    nl[f"r{r}_m{m}"] = dict(tvd_targets=float(tv), tvd_kf=float(tvk))
    print("noiseless", r, m, tv, tvk, flush=True)
out["noiseless"] = nl

# ------------------------------------------------------------------ (4) cross-implementation r = 13, 17
import fc_rules as FR  # noqa: E402

sys.path.insert(0, "/Users/topamini/code/양자연구/research/r8_followup/frontier_stats")
import rule_sr as RSR  # noqa: E402

sys.path.insert(0, "/Users/topamini/code/양자연구/research/r8_followup/frontier_std")
import rule_sg_v3 as PSG  # noqa: E402  (producer module; comparison only)

xc = []
for (r, m) in ((13, 4), (17, 4)):
    Va = [0.8, 0.82, 0.88, 0.93][:m]
    Vb = [0.97, 0.7, 0.53, 0.44][:m]
    mineR = G.RuleG(r, m, m, Va, Vb)
    fcR = FR.RuleSg(r, m, m, Va, Vb)
    Pid = np.array([G.ideal_law(d, r, m, m).ravel() for d in range(1, r)])
    nc = Pid.shape[1]
    T = 600
    N = 2048
    n0, n1 = G.RuleG.sizes(N)
    Qs = [(e := rng.uniform(0.05, 0.4)) * Pid[rng.integers(0, r - 1)] + (1 - e) / nc for _ in range(T)]
    d0 = np.array([rng.multinomial(n0, q) for q in Qs])
    d1 = np.array([rng.multinomial(n1, q) for q in Qs])
    full = d0 + d1
    a = mineR.decide(full, d0, d1)
    dh, cert, LI, Lm = fcR.decide(full, d0, d1)
    row = dict(r=r, m=m, T=T, N=N, n_cert=int(a["cert"].sum()),
               fc_rules_decision_equal=bool(np.array_equal(cert, a["cert"]) and np.array_equal(dh, a["dhat"])),
               fc_rules_max_abs_LI=float(np.abs(LI - a["LI"]).max()), fc_rules_max_abs_Lm=float(np.abs(Lm - a["Lm"]).max()))
    try:
        srR = RSR.RuleSR(r, Va, Vb) if m == RSR.mstages(r) else None
    except Exception as e:  # noqa: BLE001
        srR = None
        row["rule_sr_error"] = str(e)
    if srR is not None:
        rs = srR.decide(full, d0, d1)
        row["rule_sr_keys"] = sorted(rs.keys()) if isinstance(rs, dict) else str(type(rs))
        if isinstance(rs, dict):
            row["rule_sr_decision_equal"] = bool(np.array_equal(np.asarray(rs["certified"]), a["cert"]))
    pR = PSG.RuleSgV3(r, m, m, Va, Vb)
    pr = pR.decide_batch(full, d0, d1)
    row["producer_rule_sg_v3_decision_equal"] = bool(np.array_equal(pr["certified"], a["cert"]) and np.array_equal(pr["d_hat"], a["dhat"]))
    row["producer_rule_sg_v3_max_abs_LI"] = float(np.abs(pr["log_EI"] - a["LI"]).max())
    xc.append(row)
    print(row, flush=True)
out["cross_impl"] = xc
out["sec"] = time.time() - t0
json.dump(out, open(os.path.join(CL.OUT, "c0_selftest.json"), "w"), indent=1)
print("done", out["sec"])
