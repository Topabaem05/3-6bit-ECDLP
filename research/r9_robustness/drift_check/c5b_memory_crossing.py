"""c5b_memory_crossing.py -- smallest reset-failure probability r at which some conditional law q(. | h) leaves M_d
(bisection on r, min over previous final states h and keys), K-median and x2.  Same assumed model as c5_memory.py.
Run: OMP_NUM_THREADS=1 python -I -B c5b_memory_crossing.py"""
import os
import sys
import time

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402

import chklib as C  # noqa: E402


def minmarg(L, r):
    best = np.inf
    for h in range(32):
        w = np.ones(32)
        for s in range(32):
            for q in range(5):
                hb, sb = (h >> q) & 1, (s >> q) & 1
                w[s] *= (1.0 if sb == 0 else 0.0) if hb == 0 else (r if sb else 1 - r)
        for d in C.KEYS:
            best = min(best, C.margin(np.tensordot(w, L[d - 1], axes=(0, 0)), d)[0])
    return best


t0 = time.time()
out = {}
for tag, prm in (("KM", C.KM), ("x2", C.scaled(2))):
    L = np.zeros((10, 32, 256))
    for d in C.KEYS:
        ops = C.target_ops(d)
        for s in range(32):
            L[d - 1, s] = C.law(ops, prm, init_index=s)
    lo, hi = 0.5, 1.0
    if minmarg(L, hi) >= 0:
        out[tag] = dict(r_cross=None)
        continue
    for _ in range(25):
        mid = 0.5 * (lo + hi)
        if minmarg(L, mid) >= 0:
            lo = mid
        else:
            hi = mid
    out[tag] = dict(r_cross=0.5 * (lo + hi), margin_at_0_5=minmarg(L, 0.5), margin_at_0_8=minmarg(L, 0.8))
    print(tag, out[tag], flush=True)
out["seconds"] = time.time() - t0
C.dumpj(out, os.path.join(C.OUT, "c5b_memory_crossing.json"))
