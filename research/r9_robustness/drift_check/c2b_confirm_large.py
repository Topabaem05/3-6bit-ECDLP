"""c2b_confirm_large.py -- larger sample of the headline cell (key 10, e01 = 0.45, lambda = 0.8) and of the
e01 = 0.42 / 0.85 cell: 5 independent seeds x 4,000 tables each (own laws, multinomial split, frozen rule S).
Run: OMP_NUM_THREADS=1 python -I -B c2b_confirm_large.py"""
import os
import sys
import time

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402

import chklib as C  # noqa: E402

t0 = time.time()
out = {}
G = C.law_of(10, C.KM)
for e, lam in ((0.45, 0.8), (0.42, 0.85)):
    X = C.law_of(10, C.ro_fail(e))
    Q = (1 - lam) * G + lam * X
    runs = []
    for s in range(5):
        rng = np.random.default_rng(C.seed_of(f"c2b|{e}|{lam}|{s}"))
        f, d0, d1 = C.tables_mult(Q, Q, 4000, rng)
        r = C.decide(f, d0, d1)
        ck = r["cert_key"]
        runs.append(int(((ck != 0) & (ck != 10)).sum()))
    k = sum(runs)
    out[f"e01={e}|lam={lam}|key10"] = dict(per_seed=runs, n_wrong=k, tables=20000, rate=k / 20000,
                                          wilson95=C.wilson(k, 20000))
    print(e, lam, runs, k / 20000, C.wilson(k, 20000), flush=True)
C.dumpj(dict(result=out, seconds=time.time() - t0), os.path.join(C.OUT, "c2b_confirm_large.json"))
