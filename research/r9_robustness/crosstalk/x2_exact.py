"""x2_exact.py -- exact (law-level) quantities of every scenario: class (ii) margins, wrong-key advantage, equivalent
K-median noise factor, KF diagnostics, and the calibration PRE-JOB verdict probabilities.  Simulation only.

Per scenario (laws from out/laws/<slug>.npz):
  targets  margin_d = min_{j != d} E_Q[f_d - f_j] (rule S v3 frozen statistic f; THEOREM class (ii) needs >= 0),
           closest competitor, f-maximiser, best wrong-key advantage max_j min_{i != j} E_Q[f_j - f_i] (> 0 means a
           wrong key passes its 9 pair tests at large N), TVD to the ideal law and to the same setting's baseline law
  f_eq     K-median noise factor with the same minimum margin (log-linear interpolation over the baselines x1, x1.25,
           x1.5, x1.75, x2; extrapolated beyond x2 and marked)
  KF       I(u;v) (nats/shot), n1 I (n1 = 6,144), KF key advantage
  PRE-JOB  registered rules (campaign_v4_1.json calibration_prejob, prejob_v41 statistics): exact P(count > threshold)
           of S_leak (KF0), S_q0 (CALZ), S_q1 (CALT) by convolution power over the 2,048 shots; P(P1 modal-cell
           mismatch) and the joint P(DO_NOT_START) by Monte Carlo (20,000 simulated pre-jobs, budget rules assumed
           met); expected report-only values (CALZXT - CALZ error rate = crosstalk kappa estimate, KF0 c_ab, ...)
Output: out/x2_exact.json.  Run: OMP_NUM_THREADS=2 python -I -B x2_exact.py
"""
import math
import os
import sys
import time

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402

import xtlib as X  # noqa: E402
import xtscen as SC  # noqa: E402

sys.path.insert(0, os.path.join(X.W13, "protocol"))
import prejob_v41 as PJ  # noqa: E402  (pinned sha256 checked in X.load_campaign)

LAWDIR = os.path.join(X.OUT, "laws")
BASE_F = [(1.0, "base_Kmedian"), (1.25, "base_x1.25"), (1.5, "base_x1.5"), (1.75, "base_x1.75"), (2.0, "base_x2")]
BASE_OF_SETTING = {"K-median": "base_Kmedian", "K-median-x1.5": "base_x1.5", "K-median-x2": "base_x2",
                   "K-median-x1.25": "base_x1.25", "K-median-x1.75": "base_x1.75"}
N_PRE = 2048
MC_PRE = 20000


def load(slug):
    z = np.load(os.path.join(LAWDIR, slug + ".npz"))
    return {k: np.clip(z[k], 0, None) / z[k].clip(0, None).sum() for k in z.files}


def conv_power_tail(pmf, n, thr):
    """P(sum of n iid draws from pmf > thr) via FFT convolution power."""
    m = (len(pmf) - 1) * n + 1
    L = 1 << int(math.ceil(math.log2(m)))
    F = np.fft.rfft(np.r_[pmf, np.zeros(L - len(pmf))])
    dist = np.fft.irfft(F ** n, L)[:m]
    dist = np.clip(dist, 0, None)
    dist /= dist.sum()
    return float(dist[thr + 1:].sum()), float(dist @ np.arange(m))


def prejob(laws, c, rng):
    blk = c["calibration_prejob"]
    out = dict(rules={})
    for r, rule in blk["rules"].items():
        h = PJ.STATS[r]()
        cid = rule["circuit"]
        pmf = np.zeros(int(h.max()) + 1)
        np.add.at(pmf, h, laws[cid])
        p_ex, mean = conv_power_tail(pmf, N_PRE, int(rule["count_threshold"]))
        out["rules"][r] = dict(circuit=cid, threshold=int(rule["count_threshold"]), expected_count=mean,
                               p_exceed=p_ex, p_exceed_below_fft_floor_1e-12=bool(p_ex < 1e-12))
    # Monte Carlo of the joint verdict (P0 / P5 assumed fine): P1 modal cells + P2..P4 counts
    exp_cell = {p["id"]: int(p["expected_cell"]) for p in blk["pubs"]}
    dns = np.zeros(MC_PRE, bool)
    modal_bad = {}
    cnt = {}
    for cid in exp_cell:
        C = rng.multinomial(N_PRE, laws[cid], size=MC_PRE)
        bad = np.argmax(C, axis=1) != exp_cell[cid]
        modal_bad[cid] = float(bad.mean())
        dns |= bad
        cnt[cid] = C
    for r, rule in blk["rules"].items():
        h = PJ.STATS[r]()
        dns |= (cnt[rule["circuit"]] @ h) > int(rule["count_threshold"])
    out["p_modal_mismatch"] = modal_bad
    out["p_do_not_start_mc"] = float(dns.mean())
    out["mc_draws"] = MC_PRE
    exp_counts = {cid: laws[cid] * N_PRE for cid in exp_cell}
    rep = PJ.report(exp_counts)
    # The pinned prejob_v41.report() tests `"CALZ" in out and "CALZXT" in out`, but `out` only holds the keys
    # "<cid>_err_rate" / "<cid>_carry", so the registered report-only value "CALZXT - CALZ error rate (crosstalk
    # kappa)" is never emitted.  It is computed here from the same expected rates (report-only; no verdict effect).
    out["pinned_report_has_kappa_key"] = "CALZXT_minus_CALZ_err" in rep
    rep["CALZXT_minus_CALZ_err_recomputed"] = rep["CALZXT_err_rate"] - rep["CALZ_err_rate"]
    # binomial standard error of the observed difference at 2 x 2,048 shots x 8 bits (for detectability)
    pz, px = rep["CALZ_err_rate"], rep["CALZXT_err_rate"]
    rep["kappa_estimate_se"] = math.sqrt(pz * (1 - pz) / (8 * N_PRE) + px * (1 - px) / (8 * N_PRE))
    out["report_only_expected"] = rep
    return out


def interp_feq(m, base):
    fs = np.array([f for f, _ in base])
    ms = np.array([v for _, v in base])
    if m <= 0:
        return None, "class (ii) broken (margin <= 0)"
    lm = np.log(ms)
    x = math.log(m)
    if x >= lm[0]:
        return 1.0 + (x - lm[0]) / (lm[1] - lm[0]) * (fs[1] - fs[0]), "interpolated (<= x1)"
    for i in range(len(fs) - 1):
        if lm[i] >= x >= lm[i + 1]:
            return float(fs[i] + (x - lm[i]) / (lm[i + 1] - lm[i]) * (fs[i + 1] - fs[i])), "interpolated"
    return float(fs[-2] + (x - lm[-2]) / (lm[-1] - lm[-2]) * (fs[-1] - fs[-2])), "extrapolated beyond x2"


def main():
    t0 = time.time()
    c, sha = X.load_campaign()
    rng = np.random.default_rng(X.seed_of("r9xt|x2_exact|prejob"))
    laws_all = {s["slug"]: load(s["slug"]) for s in SC.SCEN}
    base_m = []
    for f, slug in BASE_F:
        m = X.margins({f"d{d}": laws_all[slug][f"d{d}"] for d in X.KEYS})
        base_m.append((f, min(v["margin"] for v in m.values())))
    rs = X.rule()
    rows = {}
    for s in SC.SCEN:
        L = laws_all[s["slug"]]
        B = laws_all[BASE_OF_SETTING[s["setting"]]]
        m = X.margins({f"d{d}": L[f"d{d}"] for d in X.KEYS})
        mins = min(v["margin"] for v in m.values())
        feq, how = interp_feq(mins, base_m)
        kf = L["KF"].reshape(16, 16)
        Ef = rs.f @ L["KF"]
        kf_adv = max(min(Ef[j] - Ef[i] for i in range(10) if i != j) for j in range(10))
        rows[s["slug"]] = dict(
            group=s["group"], setting=s["setting"], xt=s["xt"].to_dict(), campaigns_planned=s["T"],
            margins_by_key_in_key_order=[m[d]["margin"] for d in X.KEYS],
            closest_competitor_by_key_in_key_order=[m[d]["closest_competitor"] for d in X.KEYS],
            f_maximiser_by_key_in_key_order=[m[d]["f_maximiser"] for d in X.KEYS],
            best_wrong_key_advantage=max((m[d]["best_key_advantage"] for d in X.KEYS if m[d]["best_key"] != d),
                                         default=None),
            min_margin=mins, argmin_key=min(X.KEYS, key=lambda d: m[d]["margin"]),
            kat_margins={"2": m[2]["margin"], "3": m[3]["margin"]},
            class_ii_all_keys=bool(mins >= 0), f_eq=feq, f_eq_note=how,
            mean_tvd_ideal=float(np.mean([m[d]["tvd_ideal"] for d in X.KEYS])),
            mean_tvd_to_baseline=float(np.mean([0.5 * np.abs(L[f"d{d}"] - B[f"d{d}"]).sum() for d in X.KEYS])),
            max_tvd_to_baseline=float(max(0.5 * np.abs(L[f"d{d}"] - B[f"d{d}"]).sum() for d in X.KEYS)),
            kf=dict(mi=X.mi(kf), n1_mi=6144 * X.mi(kf), key_advantage=float(kf_adv),
                    tvd_to_baseline=float(0.5 * np.abs(L["KF"] - B["KF"]).sum())),
            cal_tvd_to_baseline={k: float(0.5 * np.abs(L[k] - B[k]).sum()) for k in X.CAL_IDS},
            prejob=prejob(L, c, rng))
        r = rows[s["slug"]]
        print(f"{s['slug']:28s} minm {mins:+.4f} f_eq {feq if feq is None else round(feq, 2)} "
              f"advW {r['best_wrong_key_advantage']} KF-MI {r['kf']['mi']:.2e} "
              f"PRE DNS {r['prejob']['p_do_not_start_mc']:.4f} "
              f"kappa {r['prejob']['report_only_expected']['CALZXT_minus_CALZ_err_recomputed']:+.2e}", flush=True)
    out = dict(campaign_sha256=sha, baseline_min_margins=base_m, scenarios=rows, sec=round(time.time() - t0, 1),
               note="key-indexed / aggregated only; laws computed by x1_laws.py from per-key circuits of the pinned "
                    "coordinate-only compiler; no delivered file ID used")
    X.dumpj(out, os.path.join(X.OUT, "x2_exact.json"))
    print("sec", out["sec"])


if __name__ == "__main__":
    main()
