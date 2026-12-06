"""s8_breakeven_proxy: PRELIMINARY break-even CZ-per-stage for (4,4) and (3,4) on the semi-exact dynamic proxy
('local' gate noise, ideal oracles; ASSUMED noise K-median / K-good).  Rule R N90 (Monte Carlo, 600 trials) for
the lowest-KL keys of each config.  W4 must redo this with the real compiled circuits.
Writes out/s8_breakeven_proxy.json."""
import json
import os
import sys
import zlib
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402
import decoder as D  # noqa: E402
import proxies as PX  # noqa: E402

CASES = [((4, 4), (3, 4, 7, 8), "K-median", (80, 100, 120, 140)), ((4, 4), (3, 4, 7, 8), "K-good", (120, 160, 200, 240)),
         ((3, 4), (4, 7), "K-median", (80, 100, 120)), ((3, 4), (4, 7), "K-good", (120, 160, 200))]


def job(a):
    (ma, mb), d, st, cz = a
    Q, _, T = PX.dynamic_proxy(d, ma, mb, cz, st, "local", return_records=True)
    pr = D.projection(Q, ma, mb)
    clt = D.n90_clt(Q, d, ma, mb)["n90_clt"]
    n = float("inf")
    if np.isfinite(clt) and pr["limit_decision"] == d:
        n = D.n90(Q, d, ma, mb, trials=600, rng=np.random.default_rng(zlib.crc32(f"{a}".encode())), n_max=3e6,
                  n_start=max(4, int(0.8 * clt)))["n90"]
    return dict(ma=ma, mb=mb, d=d, setting=st, cz_stage=cz, total_cz=cz * (ma + mb), duration_us=T * 1e6,
                eta_star=pr["eta_star"][d], margin=pr["margin_per_shot"], n90_R=n, n90_clt_R=clt)


if __name__ == "__main__":
    jobs = [(cfg, d, st, cz) for cfg, ds, st, czs in CASES for d in ds for cz in czs]
    with Pool(int(os.environ.get("W2_WORKERS", 6))) as pool:
        rows = pool.map(job, jobs, chunksize=1)
    summ = {}
    for cfg, ds, st, czs in CASES:
        for cz in czs:
            rr = [r for r in rows if (r["ma"], r["mb"]) == cfg and r["setting"] == st and r["cz_stage"] == cz]
            summ[f"{cfg[0]},{cfg[1]}|{st}|{cz}"] = dict(n90_worst=max(r["n90_R"] for r in rr), eta_star_min=min(r["eta_star"] for r in rr),
                                                        duration_us=rr[0]["duration_us"], total_cz=rr[0]["total_cz"])
            print(cfg, st, cz, summ[f"{cfg[0]},{cfg[1]}|{st}|{cz}"], flush=True)
    json.dump(dict(rows=rows, summary=summ), open(os.path.join(HERE, "out", "s8_breakeven_proxy.json"), "w"), indent=1, default=float)
