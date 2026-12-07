"""s6e_extra_keys.py -- worst-key check for the (4,4) alternative at L = 5: with M = 16 < r the ideal mutual information
varies strongly between keys (r = 31: 0.87 .. 1.48 nats), so the least-separated pair used in s6c/s6d need not contain
the worst key.  Adds the key of LOWEST ideal mutual information to the simulated set (visibilities refitted on the
three keys) for r in {17, 19, 23}, B in {170, 250}, K-median and K-good.  Same job as s6c otherwise.
Output: out/s6e_extra_keys.json
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s6e_extra_keys.py [workers]
"""
import os

for _v in ("OMP_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "OPENBLAS_NUM_THREADS", "RAYON_NUM_THREADS"):
    os.environ[_v] = "1"
import json  # noqa: E402
import sys  # noqa: E402
from multiprocessing import Pool  # noqa: E402

import numpy as np  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fc_lib as F  # noqa: E402
import s6b_proxy_sweep as SW  # noqa: E402
import s6c_stage_alternatives as ALT  # noqa: E402


def lowest_mi_key(r, ma, mb):
    P = F.ideal_models(r, ma, mb)
    mis = []
    for d in range(len(P)):
        Q = P[d].reshape(1 << ma, 1 << mb)
        B = np.outer(Q.sum(1), Q.sum(0))
        m = Q > 0
        mis.append(float((Q[m] * np.log(Q[m] / B[m])).sum()))
    return int(np.argmin(mis)) + 1


_orig_keys = ALT.keys


def job(args):
    r, ma, mb, st, B, kap = args
    pair = _orig_keys(r, ma, mb)
    extra = lowest_mi_key(r, ma, mb)
    ks = pair + ([extra] if extra not in pair else [])
    ALT.keys = lambda rr, a, b: ks
    res = ALT.job(args)
    res["keys"] = ks
    res["extra_key"] = extra
    return res


def main():
    workers = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    kap = SW.kappas()
    path = os.path.join(HERE, "out", "s6e_extra_keys.json")
    out = dict(rows={})
    jobs = [(r, 4, 4, st, B, kap[st]) for r in (17, 19, 23) for B in (170, 250) for st in SW.SETTINGS]
    with Pool(workers) as pool:
        for res in pool.imap_unordered(job, jobs):
            out["rows"][res["key"]] = res
            json.dump(out, open(path, "w"), indent=1, default=float)
            print(res["key"], "keys", res["keys"], "N90", res["n90_worst"],
                  {d: (round(v["MI"], 5), v["n90"]) for d, v in res["per_key"].items()}, f"{res['sec']:.0f}s", flush=True)


if __name__ == "__main__":
    main()
