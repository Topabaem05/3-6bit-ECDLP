"""s6d_m44_sweep.py -- the (m_a, m_b) = (4, 4) alternative for L = 5 (r = 17..31), because s6c showed that fewer
stages beat ceil(log2 r) = 5 at r = 17.  Same job as s6c (proxy laws of the least-separated (4,4) key pair,
H-direct-like budgets a = [4, 10, 22, 45], b = 4 x B, kappa from s6a, rule S-g with fitted visibilities, MC N90).
B in {110, 170, 250, 360}; K-median and K-good.
Output: out/s6d_m44_sweep.json
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s6d_m44_sweep.py [workers]
"""
import os

for _v in ("OMP_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "OPENBLAS_NUM_THREADS", "RAYON_NUM_THREADS"):
    os.environ[_v] = "1"
import json  # noqa: E402
import sys  # noqa: E402
from multiprocessing import Pool  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import s6b_proxy_sweep as SW  # noqa: E402
import s6c_stage_alternatives as ALT  # noqa: E402

RS = [17, 19, 23, 29, 31]
BS = [110, 170, 250, 360]


def main():
    workers = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    kap = SW.kappas()
    path = os.path.join(HERE, "out", "s6d_m44_sweep.json")
    out = json.load(open(path)) if os.path.exists(path) else dict(rows={})
    jobs = [(r, 4, 4, st, B, kap[st]) for B in BS for r in RS for st in SW.SETTINGS
            if f"{r}|4,4|{st}|{B}" not in out["rows"]]
    print("jobs", len(jobs), flush=True)
    with Pool(workers) as pool:
        for res in pool.imap_unordered(ALT.job, jobs):
            out["rows"][res["key"]] = res
            json.dump(out, open(path, "w"), indent=1, default=float)
            print(res["key"], "N90", res["n90_worst"], {d: (round(v["MI"], 5), v["n90"]) for d, v in res["per_key"].items()},
                  f"{res['sec']:.0f}s", flush=True)


if __name__ == "__main__":
    main()
