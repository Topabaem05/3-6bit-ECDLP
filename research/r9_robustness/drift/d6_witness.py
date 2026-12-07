"""d6_witness.py -- one concrete false-certification table, re-decided by the PINNED analyst (analyst.analyze_table,
rule S v3 + order guard) and KF-free.  Target key d = 10; every shot independently at the readout-failure state
e01 = 0.45 (P(record 1 | true 0); e10 = 0.015; rest K-median) with probability 0.8, else K-median (d2c cell).
Rows are drawn per shot (row order = acquisition order), so the order guard sees the real sequence.
Writes out/d6_witness.json (seed, cell-array sha256, the pinned analyst's verdict; the cells themselves as base64
so the verdict can be re-checked without re-sampling).
Run: OMP_NUM_THREADS=2 python -I -B d6_witness.py
"""
import base64
import hashlib
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402

import driftlib as D  # noqa: E402


def main():
    rs = D.rule()
    C = D.circuits()
    d = 10
    PG = D.law(C["d10"], D.BASE)[0]
    PX = D.law(C["d10"], dict(D.BASE, e01=0.45, e10=0.015))[0]
    cdf = D.cdfs([PG, PX])
    seed = D.seed_of("d6-witness")
    rng = np.random.default_rng(seed)
    T = 400
    cells = D.draw_rows(cdf, np.zeros(D.N_T, int), np.full(D.N_T, 0.8), T, rng)
    v = D.analyse_tables(cells, "target", None, rs)
    wrong = np.where((v["key"] != 0) & (v["key"] != d))[0]
    out = dict(d=d, lam=0.8, e01=0.45, seed=seed, T=T, n_wrong_vectorised=int(len(wrong)),
               n_correct_vectorised=int((v["key"] == d).sum()))
    if len(wrong):
        i = int(wrong[0])
        x = cells[i].astype(np.int64)
        t = D.AN.analyze_table(rs, x, dict(z=8.0, frac=0.01))
        raw = x.astype(np.uint8).tobytes()
        out.update(index=i, cells_sha256=hashlib.sha256(raw).hexdigest(), cells_b64=base64.b64encode(raw).decode(),
                   pinned_analyst=dict(certified=t["certified"], cert_key=t["cert_key"], d_hat=t["d_hat"],
                                       n_pass=t["n_pass"], passes=t["passes"], log_EI=t["log_EI"],
                                       pair_margin=t["pair_margin"], indep_margin=t["indep_margin"],
                                       order_guard_flag=t["order_guard"]["flag"],
                                       order_guard=t["order_guard"]))
        # every wrong table re-decided by the pinned analyst
        agree = 0
        for k in wrong:
            tt = D.AN.analyze_table(rs, cells[k].astype(np.int64), dict(z=8.0, frac=0.01))
            agree += int(tt["certified"] and tt["cert_key"] == int(v["key"][k]))
        out["pinned_analyst_agrees_on_all_wrong_tables"] = agree == len(wrong)
        out["n_pinned_agree"] = agree
    D.dumpj(out, os.path.join(D.OUT, "d6_witness.json"))
    print({k: v for k, v in out.items() if k != "cells_b64"})


if __name__ == "__main__":
    main()
