"""v4b_bignull.py -- criterion F, larger empirical false-certification run (rule R, delivered W2 decoder), same
distributions and task function as v4_nulls.py (V-eval's own exact simulation of the delivered files).
Goal: 0 false certifications in >= 3e6 trials per null family, i.e. an empirical Wilson-95 % bound near or below 1e-6
for these specific nulls (this is NOT an analytic bound).
Output: out/v4b_bignull.json
Run: /Users/topamini/code/양자연구/.venv/bin/python -I v4b_bignull.py [workers]
"""
import json
import os
import sys
import time
from multiprocessing import Pool

os.environ.setdefault("OMP_NUM_THREADS", "1")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import v4_nulls as T  # noqa: E402

if __name__ == "__main__":
    W = int(sys.argv[1]) if len(sys.argv) > 1 else 4
    t0 = time.time()
    tasks = []
    s = 50_000
    CH = 100_000  # trials per task (chunking for the pool)

    def add(label, key, N, total):
        global s
        for i in range(0, total, CH):
            tasks.append((label, key, N, min(CH, total - i), s))
            s += 1
    add("uniform", None, 4096, 3_000_000)
    add("uniform", None, 32768, 300_000)
    for d in range(1, 11):
        add(f"PM:H-direct|T5|4,4|{d}|K-median", None, 4096, 300_000)
        add(f"XK:H-direct|T5|4,4|{d}|K-median", d, 4096, 300_000)
        add(f"XK:H-direct|T5|4,4|{d}|K-median", d, 2048, 100_000)
        add(f"XK:H-direct|T5|4,4|{d}|K-layered", d, 8192, 100_000)
        add(f"XK:H-direct|T5|4,4|{d}|K-median-x2", d, 32768, 20_000)
        add(f"XK:H-direct|T5|4,4|{d}|K-median-x2.5", d, 16384, 20_000)
    with Pool(W) as pool:
        res = []
        for i, r in enumerate(pool.imap_unordered(T.task, tasks)):
            res.append(r)
            if i % 20 == 0:
                print(i, len(tasks), f"{time.time() - t0:.0f}s", flush=True)

    def agg(pred):
        rr = [r for r in res if pred(r)]
        n = sum(r["trials"] for r in rr)
        f = sum(r["cert_R_false"] for r in rr)
        return dict(trials=n, false_R=f, wilson95=T.D.wilson_upper(f, n), false_M=sum(r["cert_M_false"] for r in rr),
                    cert_R_true=sum(r["cert_R_true"] for r in rr))
    summ = dict(uniform=agg(lambda r: r["label"] == "uniform"),
                product_of_marginals=agg(lambda r: r["label"].startswith("PM:")),
                cross_key=agg(lambda r: r["label"].startswith("XK:")),
                cross_key_K_median_4096=agg(lambda r: r["label"].startswith("XK:") and r["label"].endswith("|K-median") and r["N"] == 4096),
                cross_key_degraded=agg(lambda r: "-x2" in r["label"]),
                decoder_xcheck_diffs=sum(r["decoder_xcheck"]["dhat_diff"] + r["decoder_xcheck"]["certR_diff"] for r in res),
                decoder_xcheck_n=sum(r["decoder_xcheck"]["n"] for r in res),
                seconds=time.time() - t0)
    json.dump(dict(summary=summ, n_tasks=len(tasks)), open(os.path.join(HERE, "out", "v4b_bignull.json"), "w"), indent=1)
    print(json.dumps(summ, indent=1))
