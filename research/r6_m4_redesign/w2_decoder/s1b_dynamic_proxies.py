"""s1b_dynamic_proxies: precompute semi-exact noisy dynamic-circuit proxies (proxies.dynamic_proxy) for every
config x key x CZ-per-stage x gate-noise variant x noise setting.  ASSUMPTION-based placeholders for W4's real
noisy distributions.  Writes out/dyn_proxies.npz (key 'ma,mb|d|cz|variant|setting' -> P[u,v]) and
out/s1b_dynamic_proxies.json (projection summary: eta*, limit decision, per-shot margin, CLT N90).
"""
import json
import os
import sys
import time
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402
import decoder as D  # noqa: E402
import proxies as PX  # noqa: E402

CZS = [10, 20, 40, 80, 160]
VARIANTS = ["local", "global"]
SETTINGS = ["K-median", "K-good"]


def job(a):
    ma, mb, d, cz, var, st = a
    Q, P256, T = PX.dynamic_proxy(d, ma, mb, cz, st, var, return_records=True)
    pr = D.projection(Q, ma, mb)
    clt = D.n90_clt(Q, d, ma, mb)["n90_clt"]
    key = f"{ma},{mb}|{d}|{cz}|{var}|{st}"
    return key, Q, dict(ma=ma, mb=mb, d=d, cz_stage=cz, variant=var, setting=st, duration_us=T * 1e6,
                        eta_star=pr["eta_star"][d], limit_decision=pr["limit_decision"],
                        margin_per_shot=pr["margin_per_shot"], runner_up=pr["runner_up"], n90_clt=clt,
                        tvd_uniform=0.5 * float(np.abs(Q - 1 / Q.size).sum()))


if __name__ == "__main__":
    t0 = time.time()
    jobs = [(ma, mb, d, cz, v, s) for ma, mb in D.CONFIGS for d in D.KEYS for cz in CZS for v in VARIANTS for s in SETTINGS]
    jobs.sort(key=lambda j: -(j[0] + j[1]))
    with Pool(int(os.environ.get("W2_WORKERS", 6))) as pool:
        out = pool.map(job, jobs, chunksize=4)
    np.savez_compressed(os.path.join(HERE, "out", "dyn_proxies.npz"), **{k: q for k, q, _ in out})
    rows = [r for _, _, r in out]
    bad = [r for r in rows if r["limit_decision"] != r["d"]]
    res = dict(czs=CZS, variants=VARIANTS, settings=SETTINGS, rows=rows, n_inconsistent=len(bad),
               inconsistent=[(r["ma"], r["mb"], r["d"], r["cz_stage"], r["variant"], r["setting"]) for r in bad],
               seconds=time.time() - t0)
    json.dump(res, open(os.path.join(HERE, "out", "s1b_dynamic_proxies.json"), "w"), indent=1, default=float)
    for ma, mb in D.CONFIGS:
        for st in SETTINGS:
            for v in VARIANTS:
                line = []
                for cz in CZS:
                    rr = [r for r in rows if (r["ma"], r["mb"], r["cz_stage"], r["variant"], r["setting"]) == (ma, mb, cz, v, st)]
                    line.append(f"{cz}:eta{np.median([r['eta_star'] for r in rr]):.3f}/N{max(r['n90_clt'] for r in rr):.3g}")
                print((ma, mb), st, v, " ".join(line), flush=True)
    print("inconsistent:", len(bad), f"{res['seconds']:.0f}s")
