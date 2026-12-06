"""s2_null_calibration: empirical false-certification rates and null tails of the W2 profile-GLRT.

Key-less nulls (every certification is false; statistic S = max_d Lam_d, false cert needs S >= TAU):
  uniform; product of the ideal marginals (only differs from uniform for 4-bit registers); bit-biased product
  (every record bit 1 w.p. 0.35); random product (Dirichlet(1) marginals, fixed seed).
Keyed nulls = data from the (noisy) circuit of key d0; false cert = certifying any e != d0
  (statistic S = max_{e != d0} Lam_e - Lam_d0):
  GD proxy lam in {0.3, 0.05, 0.01}; T1 proxy lam in {0.3, 0.05, 0.01};
  semi-exact dynamic proxies (local / global gate noise, K-median) with 20, 80, 160 CZ per stage.
For each case: survival P(S >= t) on a grid, false certifications with the official rule
(gap >= max(TAU, G_MIN N)), with the rule without floor (g_min = 0), and at REDUCED thresholds tau_a at which
the asymptotic bound K * Phi_bar(sqrt(2 tau)) equals a = 1e-3 and 1e-4 (the "1e-3..1e-4 level" check).
Writes out/s2_null_calibration.json.
"""
import json
import math
import os
import sys
import time
import zlib
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402
from scipy.stats import norm  # noqa: E402
import decoder as D  # noqa: E402

T_GRID = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, D.TAU]
KEYLESS_N = [10, 30, 100, 1000, 10000, 100000]
KEYED_N = [100, 1000, 10000, 100000]
TRIALS_KEYLESS = int(os.environ.get("W2_TRIALS_KEYLESS", 100000))
TRIALS_KEYED = int(os.environ.get("W2_TRIALS_KEYED", 30000))
DYN = np.load(os.path.join(HERE, "out", "dyn_proxies.npz"))


def tau_at(alpha, K):
    return 0.5 * norm.isf(alpha / K) ** 2


def null_Q(kind, ma, mb):
    if kind == "uniform":
        return np.full((1 << ma, 1 << mb), 1.0 / (1 << (ma + mb)))
    if kind == "prod_ideal_marg":
        pa, pb = D.ideal_marginals(ma, mb)
        return np.outer(pa, pb)
    if kind == "prod_biased":
        return D.biased_product(ma, mb, 0.35)
    if kind == "prod_dirichlet":
        rg = np.random.default_rng(zlib.crc32(f"dir{ma}{mb}".encode()))
        return np.outer(rg.dirichlet(np.ones(1 << ma)), rg.dirichlet(np.ones(1 << mb)))
    raise ValueError(kind)


def keyed_Q(kind, ma, mb, d0):
    typ, par = kind.split(":", 1)
    if typ == "GD":
        return D.gd_proxy(d0, ma, mb, float(par))
    if typ == "T1":
        return D.t1_proxy(d0, ma, mb, float(par))
    if typ == "dyn":
        var, cz = par.split("@")
        return DYN[f"{ma},{mb}|{d0}|{cz}|{var}|K-median"]
    raise ValueError(kind)


def run_case(args):
    ma, mb, kind, d0, N, trials = args
    Q = null_Q(kind, ma, mb) if d0 is None else keyed_Q(kind, ma, mb, d0)
    rng = np.random.default_rng(zlib.crc32(f"{ma},{mb},{kind},{d0},{N}".encode()))
    K = 10 if d0 is None else 9
    t_a = {"1e-3": tau_at(1e-3, K), "1e-4": tau_at(1e-4, K)}
    surv = np.zeros(len(T_GRID), dtype=np.int64)
    fc = fc0 = 0
    fc_red = {k: 0 for k in t_a}
    smax = -np.inf
    done = 0
    while done < trials:
        t = min(2500, trials - done)
        c = D.sample_counts(Q, N, t, rng)
        res = D.decode_batch(c, ma, mb)
        lam = res["lam"]
        if d0 is None:
            S = lam.max(1)
            wrong = np.ones(t, bool)
        else:
            S = np.delete(lam, d0 - 1, axis=1).max(1) - lam[:, d0 - 1]
            wrong = res["d_hat"] != d0
        surv += (S[:, None] >= np.array(T_GRID)[None, :]).sum(0)
        fc += int((wrong & res["certified"]).sum())
        fc0 += int((wrong & (res["gap"] >= D.TAU)).sum())
        for k, ta in t_a.items():
            fc_red[k] += int((wrong & (res["gap"] >= ta)).sum())
        smax = max(smax, float(S.max()))
        done += t
    return dict(ma=ma, mb=mb, kind=kind, d0=d0, N=N, trials=trials, survival_counts=surv.tolist(),
                false_cert=fc, false_cert_nofloor=fc0, false_cert_upper95=D.wilson_upper(fc, trials),
                reduced_tau=t_a, false_cert_reduced=fc_red,
                analytic_reduced={k: float(a) for k, a in (("1e-3", 1e-3), ("1e-4", 1e-4))},
                S_max=smax)


def worst_key(ma, mb):
    best = None
    for d in D.KEYS:
        kl, _ = D.kl_min_ideal(d, ma, mb)
        if kl > 1e-9 and (best is None or kl < best[0]):
            best = (kl, d)
    return best[1]


if __name__ == "__main__":
    t0 = time.time()
    jobs = []
    for ma, mb in D.CONFIGS:
        kinds = ["uniform", "prod_biased", "prod_dirichlet"] + (["prod_ideal_marg"] if max(ma, mb) == 4 else [])
        for kind in kinds:
            for N in KEYLESS_N:
                jobs.append((ma, mb, kind, None, N, TRIALS_KEYLESS))
        keys = sorted({worst_key(ma, mb), 7})
        kinds = [f"GD:{x}" for x in (0.3, 0.05, 0.01)] + [f"T1:{x}" for x in (0.3, 0.05, 0.01)] + \
                [f"dyn:{v}@{cz}" for v in ("local", "global") for cz in (20, 80, 160)]
        for d0 in keys:
            for kind in kinds:
                for N in KEYED_N:
                    jobs.append((ma, mb, kind, d0, N, TRIALS_KEYED))
    jobs.sort(key=lambda j: -(j[0] + j[1]) * j[5])
    with Pool(int(os.environ.get("W2_WORKERS", 6))) as pool:
        rows = pool.map(run_case, jobs, chunksize=1)
    # aggregate: empirical survival vs analytic bounds
    agg = {}
    for grp, sel in (("keyless", lambda r: r["d0"] is None), ("keyed_GD", lambda r: r["d0"] is not None and r["kind"].startswith("GD")),
                     ("keyed_T1", lambda r: r["d0"] is not None and r["kind"].startswith("T1")),
                     ("keyed_dyn", lambda r: r["d0"] is not None and r["kind"].startswith("dyn"))):
        rr = [r for r in rows if sel(r)]
        K = 10 if grp == "keyless" else 9
        tab = []
        for i, t in enumerate(T_GRID):
            p = [r["survival_counts"][i] / r["trials"] for r in rr]
            tab.append(dict(t=t, max_empirical=max(p), analytic_gauss=float(D.chernoff_boundary_tail(t, K)),
                            analytic_exp=K * math.exp(-t), worst_case=[(r["ma"], r["mb"], r["kind"], r["d0"], r["N"]) for r in rr][int(np.argmax(p))]))
        agg[grp] = dict(n_cases=len(rr), total_trials=sum(r["trials"] for r in rr), total_false_cert=sum(r["false_cert"] for r in rr),
                        total_false_cert_nofloor=sum(r["false_cert_nofloor"] for r in rr),
                        reduced_1e3=dict(total=sum(r["false_cert_reduced"]["1e-3"] for r in rr),
                                         max_rate=max(r["false_cert_reduced"]["1e-3"] / r["trials"] for r in rr)),
                        reduced_1e4=dict(total=sum(r["false_cert_reduced"]["1e-4"] for r in rr),
                                         max_rate=max(r["false_cert_reduced"]["1e-4"] / r["trials"] for r in rr)),
                        survival=tab)
        print(grp, {k: v for k, v in agg[grp].items() if k != "survival"}, flush=True)
        for row in tab:
            print(f"   t={row['t']:.2f} max_emp={row['max_empirical']:.2e} gauss={row['analytic_gauss']:.2e} exp={row['analytic_exp']:.2e} worst={row['worst_case']}")
    res = dict(T_GRID=T_GRID, tau=D.TAU, g_min=D.G_MIN, trials_keyless=TRIALS_KEYLESS, trials_keyed=TRIALS_KEYED,
               rows=rows, aggregate=agg, seconds=time.time() - t0)
    json.dump(res, open(os.path.join(HERE, "out", "s2_null_calibration.json"), "w"), indent=1, default=float)
    print(f"done {res['seconds']:.0f}s")
