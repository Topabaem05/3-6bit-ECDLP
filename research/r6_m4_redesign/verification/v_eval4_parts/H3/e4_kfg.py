"""e4_kfg.py -- KF-G false-STOP rate under honest noise (own KF-G, own exact KF laws), validity check on exact product
laws, and power against injected key-free dependence (implementation sanity).

KF-G depends on a KF table only through its D0 / D1 count vectors (registered split t mod 8 < 2, N = 8,192 -> n0 =
2,048, n1 = 6,144); for i.i.d. shots these are independent multinomials, so tables are drawn as multinomial counts.
Usage: python -I e4_kfg.py [N_MAIN] [N_OTHER]   -> out/e4_kfg.json
"""
import json
import math
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402
import h3lib as H  # noqa: E402

OUT = os.path.join(HERE, "out")


def kfg_rates(P, n_tables, rng, thr, n0=2048, n1=6144, chunk=50000):
    P = np.clip(np.asarray(P, float), 0, None)
    P = P / P.sum()
    alarms, mx, qs = 0, -np.inf, []
    done = 0
    while done < n_tables:
        m = min(chunk, n_tables - done)
        d0 = rng.multinomial(n0, P, size=m).astype(float)
        d1 = rng.multinomial(n1, P, size=m).astype(float)
        le = H.kfg_log_e(d0, d1)
        alarms += int((le >= thr).sum())
        mx = max(mx, float(le.max()))
        qs.append(le[: min(m, 20000)])
        done += m
    q = np.concatenate(qs)
    return dict(tables=n_tables, alarms=alarms, rate=alarms / n_tables, wilson95=H.wilson(alarms, n_tables),
                max_log_E=mx, quantiles_50_99_999=[float(np.quantile(q, x)) for x in (0.5, 0.99, 0.999)])


def crosstalk(P, eps, bu=3, bv=0):
    """with prob eps flip record bit ca[bu] AND cb[bv] together (key-free, u-v dependent readout error)."""
    x = np.arange(256)
    y = x ^ ((1 << bu) << 4) ^ (1 << bv)
    Q = (1 - eps) * P.copy()
    np.add.at(Q, y, eps * P)
    return Q


def main():
    n_main = int(sys.argv[1]) if len(sys.argv) > 1 else 1_000_000
    n_other = int(sys.argv[2]) if len(sys.argv) > 2 else 200_000
    t0 = time.time()
    c, csha = H.load_campaign()
    thr = float(c["kf_g"]["threshold_log_E"])
    L = np.load(os.path.join(OUT, "laws.npz"))
    rng = np.random.default_rng(np.random.SeedSequence([41207, 4]))
    honest = {}
    for s in H.SCEN_ORDER:
        n = n_main if s in ("K-median", "K-layered", "K-median-x1.5") else n_other
        r = kfg_rates(L[f"{s}|kf"], n, rng, thr)
        # per-campaign false STOP (A) or INVALID (B): two independent KF tables
        p1 = r["rate"]
        r["p_campaign_blocked_by_kfg_A_or_B"] = 1 - (1 - p1) ** 2
        r["wilson95_upper_campaign"] = 1 - (1 - r["wilson95"][1]) ** 2
        honest[s] = r
        print(s, r, flush=True)
    # validity: exact product laws (Markov / universal inference bound alpha_KF = 1e-3 must hold)
    K = L["K-median|kf"].reshape(16, 16)
    prodkf = np.outer(K.sum(1), K.sum(0)).ravel()
    tl = L["K-median|target_by_key"][4].reshape(16, 16)
    prodt = np.outer(tl.sum(1), tl.sum(0)).ravel()
    validity = {"product_of_KF_marginals_K-median": kfg_rates(prodkf, n_main, rng, thr),
                "uniform": kfg_rates(np.full(256, 1 / 256), n_other, rng, thr),
                "product_of_key5_target_marginals_K-median": kfg_rates(prodt, n_other, rng, thr)}
    for k, v in validity.items():
        print("validity", k, v, flush=True)
    # power: injected key-free dependence on the K-median KF law
    power = {}
    for bv in (3, 0):        # cb3: visible on the KF law; cb0: swaps v = 0 <-> 1, which the KF law weights equally
        for eps in (0.005, 0.01, 0.02, 0.05, 0.1, 0.2):
            power[f"crosstalk_ca3_cb{bv}_eps{eps:g}"] = kfg_rates(crosstalk(L["K-median|kf"], eps, 3, bv), 20000,
                                                                 rng, thr)
    for eps in (0.02, 0.05, 0.1):
        Q = (1 - eps) * L["K-median|kf"] + eps * L["K-median|target_by_key"][4]
        power[f"mixture_key5_target_eps{eps:g}"] = kfg_rates(Q, 20000, rng, thr)
    for k, v in power.items():
        print("power", k, v["rate"], flush=True)
    # KL of the honest noisy KF law from its marginal product (log-E drift per D1 shot is at most this)
    info = {}
    for s in H.SCEN_ORDER:
        P = L[f"{s}|kf"].reshape(16, 16)
        pr = np.outer(P.sum(1), P.sum(0))
        with np.errstate(divide="ignore", invalid="ignore"):
            mi = float(np.nansum(np.where(P > 0, P * np.log(P / pr), 0.0)))
        info[s] = dict(mutual_information_nats=mi, n1_times_MI=6144 * mi)
    out = dict(campaign_sha256=csha, threshold_log_E=thr, alpha_KF=c["kf_g"]["alpha_KF"], honest=honest,
               validity_product_laws=validity, power_key_free_dependence=power, kf_dependence=info,
               seconds=time.time() - t0)
    json.dump(out, open(os.path.join(OUT, "e4_kfg.json"), "w"), indent=1)
    print("done", time.time() - t0)


if __name__ == "__main__":
    main()
