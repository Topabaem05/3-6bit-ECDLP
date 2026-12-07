"""x3_campaign.py -- end-to-end Monte Carlo of the registered campaign v4.1 decision path on the crosstalk laws.

Per scenario: T campaigns in chunks of 1,000 (each chunk: its own seed tag; counterfactual Job B drawn every trial),
reduced per-trial arrays saved to out/camp/<slug>/c<i>.npz (resumable).  Stops launching chunks after a wall-time
budget (default 780 s) so a single invocation stays under ~15 min; re-run until 'remaining 0'.
Run: OMP_NUM_THREADS=1 python -I -B x3_campaign.py [workers<=2] [budget_s]
"""
import os
import sys
import time
from multiprocessing import Pool

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402

import xtlib as X  # noqa: E402
import xtscen as SC  # noqa: E402

LAWDIR = os.path.join(X.OUT, "laws")
CAMPDIR = os.path.join(X.OUT, "camp")
CHUNK = 1000


def chunk_path(slug, i):
    return os.path.join(CAMPDIR, slug, f"c{i:03d}.npz")


def todo():
    out = []
    for s in SC.SCEN:
        for i in range((s["T"] + CHUNK - 1) // CHUNK):
            if not os.path.exists(chunk_path(s["slug"], i)):
                out.append((s["slug"], i, min(CHUNK, s["T"] - i * CHUNK)))
    return out


def task(a):
    import xtcamp as XC
    slug, i, T = a
    z = np.load(os.path.join(LAWDIR, slug + ".npz"))
    laws = {k: z[k] for k in z.files}
    t0 = time.time()
    r = XC.run(laws, T, f"r9xt|{slug}|chunk{i}|T{T}")
    p = chunk_path(slug, i)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = p + ".tmp.npz"
    np.savez_compressed(tmp, **{k: np.asarray(v) for k, v in r.items()})
    os.replace(tmp, p)
    return slug, i, T, round(time.time() - t0, 1)


def main():
    nw = min(2, int(sys.argv[1])) if len(sys.argv) > 1 else 2
    budget = float(sys.argv[2]) if len(sys.argv) > 2 else 780.0
    jobs = todo()
    print("chunks to do", len(jobs), flush=True)
    t0 = time.time()
    done = 0
    with Pool(nw) as pool:
        pending = []
        it = iter(jobs)
        for _ in range(nw):
            a = next(it, None)
            if a is not None:
                pending.append(pool.apply_async(task, (a,)))
        while pending:
            res = pending.pop(0).get()
            done += 1
            print(*res, flush=True)
            if time.time() - t0 < budget:
                a = next(it, None)
                if a is not None:
                    pending.append(pool.apply_async(task, (a,)))
    print("done", done, "remaining", len(todo()), "sec", round(time.time() - t0, 1), flush=True)


if __name__ == "__main__":
    main()
