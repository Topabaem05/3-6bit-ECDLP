"""x1_laws.py -- exact laws (256 cells, cell x = 16 u + v) of every campaign / pre-job circuit for every scenario.

Key-indexed only: d1..d10 (target circuits; the KAT circuits are those of keys 2 and 3), KF, CALA..CALD, KF0, CALZ,
CALT, CALZXT.  Output: out/laws/<slug>.npz (resumable: existing files are skipped).
Run: OMP_NUM_THREADS=1 python -I -B x1_laws.py [workers<=2] [slug ...]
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
_C = {}


def task(slug):
    path = os.path.join(LAWDIR, slug + ".npz")
    if os.path.exists(path):
        return slug, "exists", 0.0
    if not _C:
        _C.update(X.circuits())
    s = SC.BY_SLUG[slug]
    t0 = time.time()
    out = {k: X.law(ops, s["setting"], s["xt"]).ravel() for k, ops in _C.items()}
    tmp = path + ".tmp.npz"
    np.savez_compressed(tmp, **out)
    os.replace(tmp, path)
    return slug, "done", round(time.time() - t0, 1)


def main():
    args = sys.argv[1:]
    nw = 2
    if args and args[0].isdigit():
        nw = min(2, int(args[0]))
        args = args[1:]
    slugs = args or [s["slug"] for s in SC.SCEN]
    os.makedirs(LAWDIR, exist_ok=True)
    t0 = time.time()
    with Pool(nw) as pool:
        for slug, st, dt in pool.imap_unordered(task, slugs):
            print(slug, st, dt, flush=True)
    print("sec", round(time.time() - t0, 1))


if __name__ == "__main__":
    main()
