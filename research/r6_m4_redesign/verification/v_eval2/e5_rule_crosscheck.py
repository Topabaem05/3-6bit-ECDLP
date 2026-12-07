"""e5_rule_crosscheck.py -- own rule-S implementation (ev2lib.MyRuleS) vs W6a rule_s.py and V-proof vp_rule.py.
Compared on count tables from many laws and N (incl. tiny N, near-threshold tables), at the frozen alpha (1e-7) and at
alpha 0.1 / 0.01 / 1e-3 (thresholds applied to each implementation's own statistics).
Also checks the prereg file hash and basic invariants (b_ji > 0, Y >= -1, theta grid, Qhat positivity)."""
import json
import math
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ev2lib as L  # noqa: E402

sys.path.insert(0, L.ROOT + "/w6_rigorous")
sys.path.insert(0, L.ROOT + "/verification/v_proof")
import rule_s as S  # noqa: E402  (comparison only)
import vp_rule as VP  # noqa: E402  (comparison only)


def decide_at(pm, LI, a):
    t = math.log(1 / a)
    passes = pm >= t
    npass = passes.sum(1)
    cert = (npass == 1) & (LI >= t)
    return np.where(cert, passes.argmax(1) + 1, 0), npass, LI >= t


def main():
    t0 = time.time()
    rng = np.random.default_rng(20261207)
    mine = L.MyRuleS()
    w6 = S.RuleS(design="L-direct/T5/(4,4)")
    vp = VP.MyRuleS()
    laws = np.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "e4_laws.npz"))
    pool = []
    for f in L.IDS:
        for s in ("K-median", "K-layered", "K-median-x2", "K-median-x2.5"):
            pool.append((f"{f}|{s}", laws[f"{f}|{s}"]))
    for d in range(1, 11):
        P = laws[f"{L.IDS[d - 1]}|K-median"]
        pool.append((f"prod{d}", np.outer(P.sum(1), P.sum(0))))
        pool.append((f"ideal{d}", L.ideal_uv(d)))
        pool.append((f"swap{d}", P.T.copy()))
    pool.append(("uniform", np.full((16, 16), 1 / 256)))
    for i in range(10):
        pool.append((f"dirichlet{i}", rng.dirichlet(np.full(256, 0.3)).reshape(16, 16)))
    Ns = [1, 2, 3, 5, 8, 16, 64, 256, 1024, 2048, 4096, 6144, 8192]
    rows = []
    tabs = []
    for nm, Q in pool:
        for N in Ns:
            T = 40 if N >= 1024 else 20
            full, d0, d1 = L.sample_tables(Q, N, T, rng)
            tabs.append((nm, N, full, d0, d1))
    # near-threshold tables: K-median laws at N where the weakest pair test is near 16.1 nats
    for f in L.TARGETS:
        for N in (1500, 2000, 2500, 3000):
            full, d0, d1 = L.sample_tables(laws[f"{f}|K-median"], N, 100, rng)
            tabs.append((f"{f}|near", N, full, d0, d1))
    full = np.concatenate([t[2] for t in tabs])
    d0 = np.concatenate([t[3] for t in tabs])
    d1 = np.concatenate([t[4] for t in tabs])
    names = sum([[f"{t[0]}@{t[1]}"] * len(t[2]) for t in tabs], [])
    print("tables", len(full), flush=True)
    a = mine.decide(full, d0, d1)
    bl = [w6.decide_batch(t[2], t[3], t[4]) for t in tabs]
    b = {k: np.concatenate([np.asarray(x[k]) for x in bl]) for k in ("log_EI", "cert_key", "n_pass")}
    c = vp.decide_batch(full, d0, d1)
    Pm_mine = mine.pair_log_e(full)
    Pm_w6 = w6.pair_log_e(full)
    Pm_vp = vp.pair_log_e(full)
    off = ~np.eye(10, dtype=bool)
    dpair_w6 = float(np.abs(Pm_mine[:, off] - Pm_w6[:, off]).max())
    dpair_vp = float(np.abs(Pm_mine[:, off] - Pm_vp[:, off]).max())
    dLI_w6 = np.abs(a["log_EI"] - np.asarray(b["log_EI"]))
    dLI_vp = np.abs(a["log_EI"] - c["log_EI"])
    pm_w6 = np.where(np.isnan(Pm_w6), np.inf, Pm_w6).min(2)
    pm_vp = c["pair_min"]
    res = dict(n_tables=len(full), max_pair_logE_diff_vs_w6a=dpair_w6, max_pair_logE_diff_vs_vproof=dpair_vp,
               logEI_diff_vs_w6a=dict(max=float(dLI_w6.max()), p999=float(np.quantile(dLI_w6, 0.999)),
                                      n_gt_1e6=int((dLI_w6 > 1e-6).sum())),
               logEI_diff_vs_vproof=dict(max=float(dLI_vp.max()), p999=float(np.quantile(dLI_vp, 0.999)),
                                         n_gt_1e6=int((dLI_vp > 1e-6).sum())))
    Nt = full.sum(1)
    res["logEI_diff_vs_w6a"]["N_of_tables_gt_1e6"] = sorted({int(x) for x in Nt[dLI_w6 > 1e-6]})
    res["logEI_diff_vs_vproof"]["N_of_tables_gt_1e6"] = sorted({int(x) for x in Nt[dLI_vp > 1e-6]})
    big = np.where(((dLI_w6 > 1e-6) | (dLI_vp > 1e-6)) & (Nt >= 64))[0]
    res["logEI_diffs_N_ge_64"] = [dict(table=names[i], N=int(Nt[i]), mine=float(a["log_EI"][i]), w6a=float(b["log_EI"][i]),
                                       vproof=float(c["log_EI"][i])) for i in big]
    worst = np.argsort(-dLI_w6)[:5]
    res["largest_logEI_diffs"] = [dict(table=names[i], N=int(full[i].sum()), mine=float(a["log_EI"][i]),
                                       w6a=float(b["log_EI"][i]), vproof=float(c["log_EI"][i])) for i in worst]
    # frozen alpha: compare with W6a's own decision output
    res["frozen_alpha"] = dict(
        cert_key_disagree_w6a=int((a["cert_key"] != np.asarray(b["cert_key"])).sum()),
        cert_key_disagree_vproof=int((a["cert_key"] != c["cert_key"]).sum()),
        n_pass_disagree_w6a=int((a["n_pass"] != np.asarray(b["n_pass"])).sum()),
        n_certified_mine=int(a["certified"].sum()))
    for al in (0.1, 0.01, 1e-3, 1e-5):
        km, nm_, im = decide_at(a["pair_min"], a["log_EI"], al)
        kw, nw, iw = decide_at(pm_w6, np.asarray(b["log_EI"]), al)
        kv, nv, iv = decide_at(pm_vp, c["log_EI"], al)
        res[f"alpha_{al}"] = dict(cert_key_disagree_w6a=int((km != kw).sum()), cert_key_disagree_vproof=int((km != kv).sum()),
                                  indep_disagree_w6a=int((im != iw).sum()), indep_disagree_vproof=int((im != iv).sum()),
                                  n_cert_mine=int((km > 0).sum()),
                                  near_threshold_tables=int((np.abs(a["pair_min"] - math.log(1 / al)) < 1e-3).sum()
                                                            + (np.abs(a["log_EI"] - math.log(1 / al)) < 1e-3).sum()))
    # invariants
    off_b = mine.b[off]
    res["invariants"] = dict(prereg_sha256=L.sha256(L.PREREG),
                             prereg_sha_expected=open(L.ROOT + "/w6_rigorous/prereg_rule_s.sha256").read().split()[0],
                             b_min=float(off_b.min()), Y_min=float(mine.Y[:, :, :][np.broadcast_to(off[:, :, None], mine.Y.shape)].min()),
                             Y_max=float(mine.Y.max()), theta=mine.theta.tolist(),
                             one_plus_theta_y_min=float((1 + mine.theta.max() * mine.Y.min())),
                             f_row_col_means_max=float(max(np.abs(mine.f.reshape(10, 16, 16).mean(1)).max(),
                                                           np.abs(mine.f.reshape(10, 16, 16).mean(2)).max())))
    res["seconds"] = time.time() - t0
    L.dump(res, os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "e5_rule_crosscheck.json"))
    print(json.dumps(res, indent=1)[:3000])


if __name__ == "__main__":
    main()
