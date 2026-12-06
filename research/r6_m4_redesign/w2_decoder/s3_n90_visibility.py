"""s3_n90_visibility: N90 of the W2 blind decoder vs visibility, all configs x all keys, two synthetic proxies.

  GD  : Q = lam P_d + (1 - lam) U                                  (global depolarizing; inside the eta-family
                                                                     up to the product-background plug-in)
  T1  : Q = K^{(x)bits}[lam P_d + (1 - lam) B_beta], beta = 0.45, p(0->1) = 0.01, p(1->0) = 0.03
                                                                    (bit-biased background + asymmetric readout
                                                                     on every record bit; structured misspecification)
Reported per point: KL-projection eta*, limit decision and per-shot margin (consistency), N90 (Monte Carlo,
1000 trials/point, log-bisection to 4 %), CLT+union estimate, and for GD the N90 of an ORACLE decoder that knows
lam exactly (reference for what perfect eta calibration could buy; not used), and N90 without the
misspecification floor G_MIN (g_min = 0) where the floor can bind.
Rule: env W2_RULE = R (default, robust) or M (model-based; also computes the no-floor and oracle references).
Writes out/s3_n90_visibility_rule{R,M}.json.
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
import decoder as D  # noqa: E402

LAMS = [1.0, 0.7, 0.5, 0.3, 0.2, 0.1, 0.05, 0.03, 0.02, 0.01]
TRIALS = int(os.environ.get("W2_TRIALS", 1000))
RULE = os.environ.get("W2_RULE", "R")     # certification level: R (robust, default) or M (model-based)
NMAX = 3e7


def oracle_n90(Q, lam, d, ma, mb, trials, rng):
    P = D.models(ma, mb)
    logM = np.log(lam * P + (1 - lam) / P.shape[1])

    def pc(N):
        c = D.sample_counts(Q, N, trials, rng).reshape(trials, -1)
        LL = c @ logM.T
        s = np.sort(LL, 1)
        return float(np.mean((np.argmax(LL, 1) + 1 == d) & (s[:, -1] - s[:, -2] >= D.TAU)))
    lo, hi = 1, 2
    while pc(hi) < 0.9:
        lo, hi = hi, int(hi * 1.8) + 1
        if hi > NMAX:
            return float("inf")
    while hi / lo > 1.04 and hi - lo > 1:
        mid = int(round(math.sqrt(lo * hi)))
        if pc(mid) >= 0.9:
            hi = mid
        else:
            lo = mid
    return hi


def job(args):
    ma, mb, d, proxy, lam = args
    seed = zlib.crc32(f"{ma},{mb},{d},{proxy},{lam}".encode())
    rng = np.random.default_rng(seed)
    Q = D.gd_proxy(d, ma, mb, lam) if proxy == "GD" else D.t1_proxy(d, ma, mb, lam)
    pr = D.projection(Q, ma, mb)
    out = dict(ma=ma, mb=mb, d=d, proxy=proxy, lam=lam, eta_star=pr["eta_star"][d], limit_decision=pr["limit_decision"],
               margin_per_shot=pr["margin_per_shot"], runner_up=pr["runner_up"])
    clt = D.n90_clt(Q, d, ma, mb, rule=RULE)
    out["n90_clt"] = clt["n90_clt"]
    if pr["limit_decision"] != d or not np.isfinite(clt["n90_clt"]):
        out["n90"] = float("inf")
    else:
        r = D.n90(Q, d, ma, mb, trials=TRIALS, rng=rng, n_max=NMAX, n_start=max(4, int(0.8 * clt["n90_clt"])), rule=RULE)
        out["n90"] = r["n90"]
        out["false_cert_seen"] = int(sum(round(h[2] * TRIALS) for h in r["history"]))
        out["mc_points"] = len(r["history"])
    # reference without the misspecification floor (only where the floor can matter)
    clt0 = D.n90_clt(Q, d, ma, mb, g_min=0.0, rule=RULE)["n90_clt"]
    if RULE == "M" and pr["limit_decision"] == d and np.isfinite(clt0) and (not np.isfinite(out["n90"]) or out["n90"] > 1.0e4):
        r0 = D.n90(Q, d, ma, mb, trials=TRIALS, rng=rng, n_max=NMAX, n_start=max(4, int(0.8 * clt0)), g_min=0.0, rule=RULE)
        out["n90_nofloor"] = r0["n90"]
    else:
        out["n90_nofloor"] = out["n90"]
    if RULE == "M" and proxy == "GD" and np.isfinite(out["n90"]) and d in (1, 3, 4, 7, 2):
        out["n90_oracle_known_lam"] = oracle_n90(Q, lam, d, ma, mb, TRIALS, rng)
    return out


if __name__ == "__main__":
    t0 = time.time()
    jobs = [(ma, mb, d, px, lam) for px in ("GD", "T1") for ma, mb in D.CONFIGS for d in D.KEYS for lam in LAMS]
    jobs.sort(key=lambda j: (-(j[0] + j[1]), j[4]))
    with Pool(int(os.environ.get("W2_WORKERS", 6))) as pool:
        rows = pool.map(job, jobs, chunksize=1)
    summ = {}
    for px in ("GD", "T1"):
        for ma, mb in D.CONFIGS:
            for lam in LAMS:
                rr = [r for r in rows if r["proxy"] == px and r["ma"] == ma and r["mb"] == mb and r["lam"] == lam]
                n = [r["n90"] for r in rr]
                n0 = [r["n90_nofloor"] for r in rr]
                summ[f"{px}|{ma},{mb}|{lam}"] = dict(n90_max=max(n), n90_median=float(np.median(n)), n90_min=min(n),
                                                    n90_nofloor_max=max(n0),
                                                    n90_d7=[r["n90"] for r in rr if r["d"] == 7][0],
                                                    worst_key=rr[int(np.argmax(n))]["d"],
                                                    eta_star_d7=[r["eta_star"] for r in rr if r["d"] == 7][0],
                                                    inconsistent_keys=[r["d"] for r in rr if r["limit_decision"] != r["d"]])
            print(px, (ma, mb), " ".join(f"{lam}:{summ[f'{px}|{ma},{mb}|{lam}']['n90_max']:.3g}" for lam in LAMS), flush=True)
    # small-visibility scaling constant c = N90 * lam^2 (GD, worst key)
    scal = {}
    for ma, mb in D.CONFIGS:
        scal[f"{ma},{mb}"] = {str(lam): summ[f"GD|{ma},{mb}|{lam}"]["n90_nofloor_max"] * lam ** 2 for lam in LAMS}
    res = dict(rule=RULE, z_v=D.Z_V, lams=LAMS, trials=TRIALS, tau=D.TAU, g_min=D.G_MIN, rows=rows, summary=summ, n90_times_lam2_GD_worst=scal,
               seconds=time.time() - t0)
    os.makedirs(os.path.join(HERE, "out"), exist_ok=True)
    json.dump(res, open(os.path.join(HERE, "out", f"s3_n90_visibility_rule{RULE}.json"), "w"), indent=1, default=float)
    print(f"done {res['seconds']:.0f}s")
