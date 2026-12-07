"""s2_rule_check.py -- H5: invariants of the own rule S v3, side-by-side comparison with the producer's rule_s_v3.py
(imported ONLY for comparison), and class membership of the null laws (class (ii) margins, KF dependence).

Writes out/s2_rule_check.json (aggregated / key-order values only).
"""
import importlib.util
import json
import math
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np

import h5lib as H


def load_producer_rule():
    path = os.path.join(H.ROOT, "w9_rules3", "rule_s_v3.py")
    spec = importlib.util.spec_from_file_location("producer_rule_s_v3", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.RuleS(design=H.DESIGN), H.sha256_file(path)


def main():
    t0 = time.time()
    me = H.MyRuleS3()
    laws = np.load(os.path.join(H.OUT, "laws_h5.npz"))
    out = {}

    # ---------------- invariants
    th = me.theta
    out["invariants"] = dict(
        prereg_sha256=me.prereg_sha, alpha1=me.alpha1, alpha2=me.alpha2, thr_nats=me.t1,
        theta=[float(x) for x in th], b_min=float(me.b.min()), b_max=float(me.b.max()),
        Y_min=float(me.Y.min()), Y_max=float(me.Y.max()),
        min_1_plus_theta_Y=float((1 + th.max() * me.Y.min())),
        f_row_mean_max=float(np.abs(me.f.reshape(10, 16, 16).mean(2)).max()),
        f_col_mean_max=float(np.abs(me.f.reshape(10, 16, 16).mean(1)).max()),
        mvis_sums=[float(x) for x in me.mvis.sum(1)], mvis_min=float(me.mvis.min()),
        split_sizes_8192=me.sizes(8192))

    # ---------------- comparison with the producer's rule (comparison only)
    pr, pr_sha = load_producer_rule()
    rng = np.random.default_rng(np.random.SeedSequence(20261207 + 5))
    srcs = []
    for s in ["K-median", "K-layered", "K-median-x2.5"]:
        for d in H.KEYS:
            srcs.append(("target", laws["key%d|%s" % (d, s)].ravel()))
    for s in H.SETTING_ORDER:
        srcs.append(("kf", laws["KF|" + s].ravel()))
    srcs.append(("uniform", np.full(256, 1 / 256)))
    for d in H.KEYS:
        P = laws["key%d|K-median" % d]
        srcs.append(("product", np.outer(P.sum(1), P.sum(0)).ravel()))
    stats = dict(tables=0, LE_maxabs=0.0, LI_maxabs=0.0, LI_maxabs_N_ge_256=0.0, dec_mismatch=0, certkey_mismatch=0,
                 d0key_mismatch=0, any_alpha_mismatch=0, by_N={})
    alphas = [1e-1, 1e-2, 1e-3, 1e-5, 1e-7, 1e-8]
    for N in [8, 16, 64, 256, 2048, 8192]:
        n0, n1 = me.sizes(N)
        bN = dict(tables=0, LE=0.0, LI=0.0, dec=0)
        for kind, Q in srcs:
            T = 60 if N == 8192 else 30
            full, c0, c1 = H.sample_tables(Q, N, T, rng, n0)
            a = me.decide(full, c0, c1)
            b = pr.decide_batch(full, c0, c1)
            LEp = b["pair_log_e"]
            # my layout (10, 9 opponents increasing) -> (10,10)
            LEm = np.full((T, 10, 10), np.nan)
            for j in range(10):
                LEm[:, j, me.opp[j]] = a["LE"][:, j, :]
            dle = np.nanmax(np.abs(LEm - LEp))
            dli = np.max(np.abs(a["LI"] - b["log_EI"]))
            _, fits = me.log_EI(c0, c1, want_fit=True)
            myk = np.stack([fits[0][0], fits[1][0]], 1)
            stats["d0key_mismatch"] += int((myk != b["d0_key"]).any(1).sum())
            stats["tables"] += T
            stats["LE_maxabs"] = max(stats["LE_maxabs"], float(dle))
            stats["LI_maxabs"] = max(stats["LI_maxabs"], float(dli))
            if N >= 256:
                stats["LI_maxabs_N_ge_256"] = max(stats["LI_maxabs_N_ge_256"], float(dli))
            stats["dec_mismatch"] += int((a["cert"] != b["certified"]).sum())
            stats["certkey_mismatch"] += int((a["cert_key"] != b["cert_key"]).sum())
            for al in alphas:
                tt = math.log(1 / al)
                pa_ = a["minlog"] >= tt
                ca = (pa_.sum(1) == 1) & pa_[np.arange(T), a["dhat"] - 1] & (a["LI"] >= tt)
                pb_ = b["pair_min_log_e"] >= tt
                cb = (pb_.sum(1) == 1) & pb_[np.arange(T), b["d_hat"] - 1] & (b["log_EI"] >= tt)
                stats["any_alpha_mismatch"] += int((ca != cb).sum())
            bN["tables"] += T
            bN["LE"] = max(bN["LE"], float(dle))
            bN["LI"] = max(bN["LI"], float(dli))
            bN["dec"] += int((a["cert"] != b["certified"]).sum())
        stats["by_N"][str(N)] = bN
    # exact mirror-tie tables (constructed): D0 symmetric under v -> -v
    mt = dict(tables=0, LI_maxabs=0.0, dec_mismatch=0, d0key_mismatch=0)
    for d in H.KEYS:
        P = laws["key%d|K-median" % d]
        Pm = 0.5 * (P + P[:, (-np.arange(16)) % 16])
        for N in [256, 8192]:
            n0, n1 = me.sizes(N)
            full, c0, c1 = H.sample_tables(Pm.ravel(), N, 20, rng, n0)
            # symmetrise D0 exactly: c0'(u,v) = c0(u,v) + c0(u,-v) has an exact mirror tie
            C = c0.reshape(-1, 16, 16)
            C = C + C[:, :, (-np.arange(16)) % 16]
            c0s = C.reshape(-1, 256)
            # rescale D1 to keep the registered split sizes: use n0' = 2 n0 shots by resampling D1 accordingly
            n0s = int(c0s[0].sum())
            if n0s != n0:
                # build a table with N' = n0s * 4 so that the split rule matches (den 8, num 2)
                Np = n0s * 4
                c1 = rng.multinomial(Np - n0s, Pm.ravel(), size=len(c0s))
            full = c0s + c1
            a = me.decide(full, c0s, c1)
            b = pr.decide_batch(full, c0s, c1)
            _, fits = me.log_EI(c0s, c1, want_fit=True)
            myk = np.stack([fits[0][0], fits[1][0]], 1)
            mt["tables"] += len(c0s)
            mt["LI_maxabs"] = max(mt["LI_maxabs"], float(np.max(np.abs(a["LI"] - b["log_EI"]))))
            mt["dec_mismatch"] += int((a["cert"] != b["certified"]).sum())
            mt["d0key_mismatch"] += int((myk != b["d0_key"]).any(1).sum())
    stats["mirror_tie_tables"] = mt
    stats["producer_rule_sha256"] = pr_sha
    out["vs_producer_rule"] = stats

    # ---------------- Qhat invariants on sampled tables
    full, c0, c1 = H.sample_tables(laws["key7|K-median"].ravel(), 8192, 200, rng, 2048)
    _, fits = me.log_EI(c0, c1, want_fit=True)
    qs = np.concatenate([fits[0][3], fits[1][3]], 0)
    out["qhat"] = dict(min=float(qs.min()), floor=0.01 / 256, max_abs_sum_minus_1=float(np.abs(qs.sum(1) - 1).max()))

    # ---------------- class membership of the null laws
    Ef = lambda Q: me.f @ np.asarray(Q).ravel()
    marg = {}
    for s in H.SETTING_ORDER:
        row = []
        for d in H.KEYS:
            e = Ef(laws["key%d|%s" % (d, s)])
            row.append(float(min(e[d - 1] - e[j] for j in range(10) if j != d - 1)))
        marg[s] = dict(min_margin_by_key=row, min=min(row))
    out["class_ii_margins_targets"] = marg
    kf = {}
    for s in H.SETTING_ORDER:
        e = Ef(laws["KF|" + s])
        best = [float(min(e[d] - e[j] for j in range(10) if j != d)) for d in range(10)]
        # expected per-shot log growth of the best theta for the weakest pair of every candidate key
        G = (me.LT.T @ laws["KF|" + s].ravel()).reshape(10, 9, me.K)
        weakest = G.max(2).min(1)
        kf[s] = dict(max_over_keys_of_min_margin=max(best), keys_with_positive_min_margin=int(sum(b > 0 for b in best)),
                     max_weakest_pair_growth_per_shot=float(weakest.max()),
                     MI=H.mutual_info(laws["KF|" + s]))
    out["kf_class"] = kf
    # other-key data: the strongest wrong key's expected log-growth (best theta) of its weakest pair, per setting
    ok = {}
    for s in H.SETTING_ORDER:
        worst = -np.inf
        for d in H.KEYS:
            G = (me.LT.T @ laws["key%d|%s" % (d, s)].ravel()).reshape(10, 9, me.K)
            wk = G.max(2).min(1)
            wk[d - 1] = -np.inf
            worst = max(worst, float(wk.max()))
        ok[s] = dict(max_wrong_key_weakest_pair_growth_per_shot=worst)
    out["other_key_growth"] = ok
    out["seconds"] = round(time.time() - t0, 1)
    json.dump(out, open(os.path.join(H.OUT, "s2_rule_check.json"), "w"), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
