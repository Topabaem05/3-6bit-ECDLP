"""s6_misspec: structured-noise (misspecification) study and N90 vs CZ-per-stage on the semi-exact dynamic proxies.

1. For every dynamic proxy (out/dyn_proxies.npz: 7 configs x 10 keys x 5 CZ levels x 2 variants x 2 settings),
   every T1 proxy of s3 and R1's 96 gate-level distributions: limit decision, per-shot margin, ratio to the
   margin of a GD proxy with the same eta*, and the semi-analytic false-certification estimate WITH and WITHOUT
   the G_MIN floor (decoder.misspec_certificate).
2. Monte Carlo false certification (2,000 trials) for the most dangerous cases at 1e3..1e7 shots, with/without floor.
3. N90 (rule R, Monte Carlo 600 trials) for the 'local' dynamic proxies of 6 configs x CZ/stage 10..80 x 2 settings
   x 10 keys -> worst key: a PRELIMINARY break-even estimate (ideal oracles + assumed noise; W4 must redo).
Writes out/s6_misspec.json.
"""
import json
import os
import sys
import time
import zlib
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402
import decoder as D  # noqa: E402

DYN = np.load(os.path.join(HERE, "out", "dyn_proxies.npz"))
R1Z = np.load("/Users/topamini/code/양자연구/research/r1_qasm_audit/data_noise_P256.npz")
BIG_N = [1000, 10000, 30000, 100000, 300000, 1000000, 10000000]
T1_LAMS = [0.3, 0.2, 0.1, 0.05, 0.03, 0.02, 0.01]
N90_CFGS = ["2,3", "3,2", "3,3", "3,4", "4,3", "4,4"]
N90_CZS = [10, 20, 40, 80]


def get_Q(src):
    kind, key = src
    if kind == "dyn":
        cfg, d = key.split("|")[:2]
        ma, mb = map(int, cfg.split(","))
        return DYN[key], int(d), ma, mb
    if kind == "T1":
        ma, mb, d, lam = key
        return D.t1_proxy(d, ma, mb, lam), d, ma, mb
    if kind == "R1":
        return D.records_to_uv(R1Z[key], 4, 4), 7, 4, 4
    raise ValueError(kind)


def margin_gd(d, ma, mb, eta):
    pr = D.projection(D.gd_proxy(d, ma, mb, eta), ma, mb)
    return pr["margin_per_shot"] if pr["limit_decision"] == d else -pr["margin_per_shot"]


def cert_job(src):
    Q, d, ma, mb = get_Q(src)
    pr = D.projection(Q, ma, mb)
    marg = pr["margin_per_shot"] if pr["limit_decision"] == d else -pr["margin_per_shot"]
    eta = pr["eta_star"][d]
    cR = D.misspec_certificate(Q, d, ma, mb, rule="R")
    cf = D.misspec_certificate(Q, d, ma, mb, rule="M")
    c0 = D.misspec_certificate(Q, d, ma, mb, g_min=0.0, rule="M")
    mg = margin_gd(d, ma, mb, eta)
    return dict(src=src[0], key=src[1] if src[0] != "T1" else list(src[1]), d=d, ma=ma, mb=mb, eta_star=eta,
                limit_decision=pr["limit_decision"], margin=marg, margin_gd_same_eta=mg,
                ratio_to_gd=(marg / mg if mg > 0 else float("nan")),
                max_wrong_drift=cf["max_drift_wrong"], cert_R=cR["p_false_cert_max"], cert_R_at=cR["at_shots"],
                cert_floor=cf["p_false_cert_max"], cert_floor_at=cf["at_shots"],
                cert_nofloor=c0["p_false_cert_max"], cert_nofloor_at=c0["at_shots"])


def mc_job(args):
    src, N, trials = args
    Q, d, ma, mb = get_Q(src)
    rng = np.random.default_rng(zlib.crc32(f"{src}{N}".encode()))
    c = D.sample_counts(Q, N, trials, rng)
    res = D.decode_batch(c, ma, mb)
    wrong = res["d_hat"] != d
    return dict(src=src[0], key=src[1] if src[0] != "T1" else list(src[1]), N=N, trials=trials,
                false_cert_R=int((wrong & res["certified_R"]).sum()),
                false_cert_floor=int((wrong & res["certified_M"]).sum()),
                false_cert_nofloor=int((wrong & (res["gap"] >= D.TAU)).sum()),
                cert_correct_R=int((~wrong & res["certified_R"]).sum()),
                cert_correct_floor=int((~wrong & res["certified_M"]).sum()),
                cert_correct_nofloor=int((~wrong & (res["gap"] >= D.TAU)).sum()))


def n90_job(key):
    Q, d, ma, mb = get_Q(("dyn", key))
    clt = D.n90_clt(Q, d, ma, mb, rule="R")["n90_clt"]
    if not np.isfinite(clt):
        return key, float("inf"), clt
    r = D.n90(Q, d, ma, mb, trials=600, rng=np.random.default_rng(zlib.crc32(key.encode())), n_max=3e6,
              n_start=max(4, int(0.8 * clt)), rule="R")
    return key, r["n90"], clt


if __name__ == "__main__":
    t0 = time.time()
    srcs = [("dyn", k) for k in DYN.files] + [("R1", k) for k in R1Z.files] + \
           [("T1", (ma, mb, d, lam)) for ma, mb in D.CONFIGS for d in D.KEYS for lam in T1_LAMS]
    with Pool(int(os.environ.get("W2_WORKERS", 6))) as pool:
        rows = pool.map(cert_job, srcs, chunksize=8)
        summ = {}
        for grp in ("dyn", "T1", "R1"):
            rr = [r for r in rows if r["src"] == grp]
            nonal = [r for r in rr if not ((r["ma"], r["mb"]) == (2, 2) and r["d"] in (2, 5, 6, 9))]
            summ[grp] = dict(n=len(rr), n_wrong_limit=sum(r["limit_decision"] != r["d"] for r in nonal),
                             wrong_limit_cases=[(r["key"], r["eta_star"], r["margin"]) for r in nonal if r["limit_decision"] != r["d"]],
                             n_cert_nofloor_gt_1e6=sum(r["cert_nofloor"] > 1e-6 for r in nonal),
                             n_cert_R_gt_1e6=sum(r["cert_R"] > 1e-6 for r in nonal),
                             max_cert_R=max(r["cert_R"] for r in nonal),
                             n_cert_floor_gt_1e6=sum(r["cert_floor"] > 1e-6 for r in nonal),
                             max_cert_floor=max(r["cert_floor"] for r in nonal),
                             max_cert_nofloor=max(r["cert_nofloor"] for r in nonal),
                             max_wrong_drift=max(r["max_wrong_drift"] for r in nonal),
                             ratio_to_gd_quantiles=[float(np.nanquantile([r["ratio_to_gd"] for r in nonal], q)) for q in (0, 0.01, 0.1, 0.5)])
            print(grp, json.dumps({k: v for k, v in summ[grp].items() if k != "wrong_limit_cases"}, default=float), flush=True)
            print("   wrong-limit:", summ[grp]["wrong_limit_cases"][:12], flush=True)
        # bias vs eta* bins (dyn + R1)
        bins = [(0.3, 1.01), (0.1, 0.3), (0.05, 0.1), (0.02, 0.05), (0.0, 0.02)]
        btab = []
        for lo, hi in bins:
            rr = [r for r in rows if r["src"] in ("dyn", "R1") and lo <= r["eta_star"] < hi and r["margin_gd_same_eta"] > 0
                  and not ((r["ma"], r["mb"]) == (2, 2) and r["d"] in (2, 5, 6, 9))]
            if rr:
                bias = [r["margin_gd_same_eta"] - r["margin"] for r in rr]
                btab.append(dict(eta_lo=lo, eta_hi=hi, n=len(rr), min_ratio=min(r["ratio_to_gd"] for r in rr),
                                 median_ratio=float(np.median([r["ratio_to_gd"] for r in rr])), max_bias=max(bias)))
        summ["bias_by_eta"] = btab
        for b in btab:
            print("   bias bin", b)
        # Monte Carlo on the most dangerous cases (largest no-floor certificate, non-aliased)
        cand = [r for r in rows if not ((r["ma"], r["mb"]) == (2, 2) and r["d"] in (2, 5, 6, 9))]
        cand.sort(key=lambda r: -r["cert_floor"])
        top = cand[:4] + sorted(cand, key=lambda r: -r["cert_R"])[:2]
        mc_src = []
        for r in top:
            src = (r["src"], r["key"] if r["src"] != "T1" else tuple(r["key"]))
            for N in BIG_N:
                mc_src.append((src, N, 2000))
        mc = pool.map(mc_job, mc_src, chunksize=1)
        for m in mc:
            print("   MC", m["key"], m["N"], "false R", m["false_cert_R"], "M", m["false_cert_floor"], "nofloor", m["false_cert_nofloor"],
                  "correct R", m["cert_correct_R"], "M", m["cert_correct_floor"], "nofloor", m["cert_correct_nofloor"], flush=True)
        # N90 vs CZ per stage (dyn)
        n90keys = [k for k in DYN.files if k.split("|")[0] in N90_CFGS and int(k.split("|")[2]) in N90_CZS and k.split("|")[3] == "local"]
        n90s = pool.map(n90_job, n90keys, chunksize=2)
    n90map = {k: (n, c) for k, n, c in n90s}
    tab = {}
    for cfg in N90_CFGS:
        ma, mb = map(int, cfg.split(","))
        for st in ("K-median", "K-good"):
            for var in ("local",):
                for cz in N90_CZS:
                    ks = [f"{ma},{mb}|{d}|{cz}|{var}|{st}" for d in D.KEYS]
                    vals = [n90map[k][0] for k in ks]
                    etas = [r["eta_star"] for r in rows if r["src"] == "dyn" and r["key"] in ks]
                    tab[f"{ma},{mb}|{cz}|{var}|{st}"] = dict(n90_worst=max(vals), n90_median=float(np.median(vals)),
                                                             eta_star_median=float(np.median(etas)),
                                                             total_cz=cz * (ma + mb))
    for st in ("K-median", "K-good"):
        for cfg in N90_CFGS:
            print(st, "local", cfg, " ".join(f"{cz}:{tab[f'{cfg}|{cz}|local|{st}']['n90_worst']:.3g}" for cz in N90_CZS), flush=True)
    res = dict(tau=D.TAU, g_min=D.G_MIN, rows=rows, summary=summ, mc=mc, n90_dyn={k: dict(n90=v[0], n90_clt=v[1]) for k, v in n90map.items()},
               n90_vs_cz=tab, seconds=time.time() - t0)
    json.dump(res, open(os.path.join(HERE, "out", "s6_misspec.json"), "w"), indent=1, default=float)
    print(f"done {res['seconds']:.0f}s")
