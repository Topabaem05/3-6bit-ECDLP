"""f2_family.py -- statistic family of the generalised rule S for general (m_a, m_b, r) (FR-S task 2).

For prime r in {11, ..., 31}, (m_a, m_b) = (m, m), m = ceil(log2 r):
 (a) uniform-visibility sweep: data law Q_d = m^vis_d(V, ..., V) (eta = 1), statistic matched (same V), V in VGRID.
 (b) design laws: Q_d = eta m^vis_d(Va, Vb) + (1 - eta) pa x pb with the K-median fits of W6a (prereg_rule_s.json
     visibilities, mean fitted eta of out/s1_visfit.json, passed as arguments); m = 5 extension "profile" (linear
     interpolation of the fitted 4-stage profile) and "uniform" (every stage = geometric mean of the 8 fitted values);
     statistic matched; also the ideal (V = 1) statistic on the same laws (mismatch check of the margin sign).
Per key d (exact, no sampling): class-(ii) margin min_j E_Q[f_d - f_j] (raw and normalised by max f - min f),
weakest true-key pair growth g* = min_i max_theta E_Q log(1 + theta Y_di) over the frozen theta grid, mutual
information I(u; v), and an analytic N90 (normal approximation of each component of the mixture, product over the
r - 2 pairs; THEOREM_F section 4.3), at thr1(r) = log((r-2)/9e-7) and at the r = 11 threshold log(1e7).
 (c) r = 11 calibration: the same quantities on the exact dmsim K-median laws (W4 archive) vs the model laws.
 (d) cost: build time and memory of f, b and the log(1 + theta Y) table; time of the all-pairs evaluation per table;
     time of the independence e-value per table; per-shot work of the anytime update.
Output: out/f2_family.json
Run: /Users/topamini/code/양자연구/.venv/bin/python -I f2_family.py <prereg_rule_s.json> <s1_visfit.json> <W4 s2_noise.npz>
"""
import json
import math
import os
import sys
import time

import numpy as np
from scipy.stats import norm

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rule_sr as R  # noqa: E402

VGRID = [1.0, 0.95, 0.9, 0.85, 0.8, 0.7, 0.6, 0.5, 0.4]
THR11 = math.log(1e7)
Z90 = norm.ppf(0.9)


def design_params(prereg_path, visfit_path):
    pre = json.load(open(prereg_path))["rule"]["designs"]
    vf = json.load(open(visfit_path))["designs"]
    out = {}
    for name, short in [("L-direct/T5/(4,4)", "L"), ("H-direct/T5/(4,4)", "H")]:
        Va, Vb = np.array(pre[name]["Va"]), np.array(pre[name]["Vb"])
        eta = float(np.mean([f["eta"] for f in vf[name]["per_key_fits"]]))
        g = float(np.exp(np.mean(np.log(np.r_[Va, Vb]))))
        out[short] = dict(name=name, Va=Va.tolist(), Vb=Vb.tolist(), eta=eta, geo=g)
    return out


def stage_vectors(dp, variant, m):
    if variant == "profile":
        return R.extend_profile(dp["Va"], m), R.extend_profile(dp["Vb"], m)
    if variant == "uniform":
        return np.full(m, dp["geo"]), np.full(m, dp["geo"])
    raise ValueError(variant)


def pair_moments(Y, Q, theta):
    """Y (P, n) normalised increments, Q (n,) -> mu, sd (P, K) of log(1 + theta Y) under Q."""
    L = np.log1p(theta[None, :, None] * np.maximum(Y[:, None, :], -1.0))
    mu = (L * Q).sum(2)
    var = (L * L * Q).sum(2) - mu ** 2
    return mu, np.sqrt(np.maximum(var, 0.0))


def p_pass_pairs(N, mu, sd, c):
    """normal-approximation P(all pairs pass) at N: per pair max over mixture components of
    Phi((N mu_k - c_k) / (sd_k sqrt N)), product over pairs (positive association -> conservative)."""
    z = (N * mu - c) / np.maximum(sd * math.sqrt(N), 1e-300)
    pk = norm.cdf(z).max(1)
    return float(np.prod(pk)), pk


def n90_analytic(mu, sd, thr, logK, weakest_only=False, target=0.9):
    c = thr + logK
    if weakest_only:
        i = int(np.argmin(mu.max(1)))
        mu, sd = mu[i:i + 1], sd[i:i + 1]
    if np.all(mu.max(1) <= 0):
        return math.inf
    lo, hi = 1.0, 1e9
    if p_pass_pairs(hi, mu, sd, c)[0] < target:
        return math.inf
    for _ in range(80):
        mid = math.sqrt(lo * hi)
        if p_pass_pairs(mid, mu, sd, c)[0] >= target:
            hi = mid
        else:
            lo = mid
    return hi


def key_stats(f, Q, d, theta, thr_r, ma, mb):
    """per-key exact quantities for the true key d (1-based) and law Q (n,)."""
    nk = f.shape[0]
    E = f @ Q
    marg = E[d - 1] - np.delete(E, d - 1)
    rng_f = float(f.max() - f.min())
    others = [i for i in range(nk) if i != d - 1]
    Yraw = f[d - 1][None, :] - f[others]
    b = np.maximum(-Yraw.min(1), 1e-300)
    Y = Yraw / b[:, None]
    mu, sd = pair_moments(Y, Q, theta)
    g = mu.max(1)
    logK = math.log(len(theta))
    Ma, Mb = 1 << ma, 1 << mb
    A = Q.reshape(Ma, Mb)
    Bp = np.outer(A.sum(1), A.sum(0))
    with np.errstate(divide="ignore", invalid="ignore"):
        MI = float(np.where(A > 0, A * np.log(A / Bp), 0).sum())
    istar = int(np.argmin(g))
    return dict(d=d, margin=float(marg.min()), margin_norm=float(marg.min() / rng_f),
                argmin_key=int(others[int(np.argmin(marg))] + 1), growth=float(g.min()),
                weakest_competitor=int(others[istar] + 1), theta_best=float(theta[int(np.argmax(mu[istar]))]),
                MI=MI, N_det_r=float((thr_r + logK) / g.min()) if g.min() > 0 else math.inf,
                N90_an_r=n90_analytic(mu, sd, thr_r, logK), N90_an_11=n90_analytic(mu, sd, THR11, logK),
                N90_an_weakest_r=n90_analytic(mu, sd, thr_r, logK, weakest_only=True),
                n_pairs_growth_within_2x=int((g <= 2 * g.min()).sum()))


def summarize(rows):
    w = min(rows, key=lambda x: (-x["N90_an_r"], x["growth"]))
    return dict(worst_key_N90_an=w["d"], N90_an_r=max(x["N90_an_r"] for x in rows),
                N90_an_11=max(x["N90_an_11"] for x in rows),
                N90_an_weakest_r=max(x["N90_an_weakest_r"] for x in rows),
                min_margin=min(x["margin"] for x in rows), min_margin_norm=min(x["margin_norm"] for x in rows),
                min_growth=min(x["growth"] for x in rows), min_MI=min(x["MI"] for x in rows),
                keys_negative_margin=int(sum(x["margin"] < 0 for x in rows)))


def main():
    t0 = time.time()
    dps = design_params(sys.argv[1], sys.argv[2])
    w4 = np.load(sys.argv[3])
    theta, _ = R.theta_grid()
    out = dict(designs=dps, vgrid=VGRID, sweep={}, design_laws={}, calib_r11={}, cost={})

    # (a) uniform-visibility sweep, eta = 1
    for r in R.PRIMES:
        m = R.mstages(r)
        thr_r = math.log(1 / R.alpha_alloc(r)[0])
        for V in VGRID:
            Vv = np.full(m, V)
            f = R.stat_vis(r, Vv, Vv)
            Q = R.vis_laws(r, Vv, Vv)
            rows = [key_stats(f, Q[d - 1], d, theta, thr_r, m, m) for d in range(1, r)]
            out["sweep"][f"{r}|{V}"] = dict(r=r, V=V, summary=summarize(rows))
        print(r, "sweep", {V: round(out["sweep"][f"{r}|{V}"]["summary"]["N90_an_r"]) for V in VGRID if
                          math.isfinite(out["sweep"][f"{r}|{V}"]["summary"]["N90_an_r"])}, f"{time.time() - t0:.0f}s")

    # (b) design laws
    for short, dp in dps.items():
        for variant in ["profile", "uniform"]:
            for r in R.PRIMES:
                m = R.mstages(r)
                thr_r = math.log(1 / R.alpha_alloc(r)[0])
                Va, Vb = stage_vectors(dp, variant, m)
                Q = R.model_laws(r, Va, Vb, dp["eta"])
                f = R.stat_vis(r, Va, Vb)
                rows = [key_stats(f, Q[d - 1], d, theta, thr_r, m, m) for d in range(1, r)]
                fid = R.stat_vis(r, np.ones(m), np.ones(m))
                rows_id = [key_stats(fid, Q[d - 1], d, theta, thr_r, m, m) for d in range(1, r)]
                out["design_laws"][f"{short}|{variant}|{r}"] = dict(
                    design=short, variant=variant, r=r, m=m, Va=Va.tolist(), Vb=Vb.tolist(), eta=dp["eta"],
                    summary=summarize(rows), per_key=rows, ideal_stat_summary=summarize(rows_id))
                s = out["design_laws"][f"{short}|{variant}|{r}"]["summary"]
                print(short, variant, r, {k: (round(v, 5) if isinstance(v, float) else v) for k, v in s.items()})

    # (c) r = 11 calibration on the exact dmsim K-median laws
    thr11 = THR11
    for short, dp in dps.items():
        pfx = "L-direct" if short == "L" else "H-direct"
        f = R.stat_vis(11, dp["Va"], dp["Vb"])
        for st in ["K-median", "K-layered"]:
            rows = []
            for d in range(1, 11):
                Q = w4[f"{pfx}|T5|4,4|{d}|{st}"].ravel()
                rows.append(key_stats(f, Q / Q.sum(), d, theta, thr11, 4, 4))
            out["calib_r11"][f"{short}|{st}|dmsim"] = summarize(rows)
        out["calib_r11"][f"{short}|model"] = out["design_laws"][f"{short}|profile|11"]["summary"]
        print("calib", short, out["calib_r11"][f"{short}|K-median|dmsim"], out["calib_r11"][f"{short}|model"])

    # (d) cost
    rng = np.random.default_rng(1)
    for r in R.PRIMES:
        m = R.mstages(r)
        V = np.full(m, 0.7)
        t1 = time.perf_counter()
        f = R.stat_vis(r, V, V)
        t_f = time.perf_counter() - t1
        t1 = time.perf_counter()
        pt = R.PairTests(f)
        t_pt = time.perf_counter() - t1
        n = f.shape[1]
        full = rng.multinomial(4096, np.full(n, 1 / n), size=500).astype(float)
        t1 = time.perf_counter()
        pt.min_log_e(full)
        t_pair = (time.perf_counter() - t1) / 500
        ind = R.Independence(r, m, m, V, V)
        d0 = rng.multinomial(1024, np.full(n, 1 / n), size=64).astype(float)
        d1 = rng.multinomial(3072, np.full(n, 1 / n), size=64).astype(float)
        t1 = time.perf_counter()
        ind.log_e(d0, d1)
        t_ind = (time.perf_counter() - t1) / 64
        out["cost"][r] = dict(cells=n, keys=r - 1, ordered_pairs=(r - 1) * (r - 2), K=len(theta),
                              f_entries=int(f.size), f_build_s=t_f, table_build_s=t_pt,
                              table_MB=pt.LF.nbytes / 2 ** 20, pair_eval_ms_per_table=1e3 * t_pair,
                              indep_eval_ms_per_table=1e3 * t_ind,
                              anytime_update_flops_per_shot=(r - 1) * (r - 2) * len(theta),
                              vis_law_flops=(r - 1) * r * n)
        print("cost", r, {k: (round(v, 4) if isinstance(v, float) else v) for k, v in out["cost"][r].items()})
    out["seconds"] = time.time() - t0
    json.dump(out, open(os.path.join(HERE, "out", "f2_family.json"), "w"), indent=1, default=float)
    print(f"done {out['seconds']:.0f}s")


if __name__ == "__main__":
    main()
