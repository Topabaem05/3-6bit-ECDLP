"""s4_degraded.py -- exact dmsim laws of L-direct / T5 / (4,4) under W5's degradation scenarios K-median-x1.5, -x2,
-x2.5 (plus -x3, -x4 for the record; every error channel x f, T1/T2 / f; definition copied from w5_campaign/w5lib.py::scenario_override, an
ASSUMPTION standing in for unmodelled error).  Circuits are rebuilt with W4's assembler (w4lib.build, public Q only);
the K-median law is recomputed as a check against W4's out/s2_noise.npz.
Output: out/s4_ldirect_laws.npz (keys 'L-direct|T5|4,4|d|scenario'), out/s4_degraded.json
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s4_degraded.py [workers]
"""
import json
import os
import sys
import time
from multiprocessing import Pool

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, "/Users/topamini/code/양자연구/research/r6_m4_redesign/w4_eval")
import w4lib as W  # noqa: E402

W4NPZ = os.path.join(W.HERE, "out", "s2_noise.npz")
SCEN = {"K-median": 1.0, "K-median-x1.5": 1.5, "K-median-x2": 2.0, "K-median-x2.5": 2.5, "K-median-x3": 3.0, "K-median-x4": 4.0}


def override(f):
    s = W.SETTINGS["K-median"]
    if f == 1.0:
        return {}
    return dict(e1=s["e1"] * f, e2=s["e2"] * f, e_ro=min(0.5, s["e_ro"] * f), T1=s["T1"] / f, T2=s["T2"] / f)


def job(args):
    d, sc = args
    b = W.build("L-direct", "T5", d, 4, 4)
    Q, _, T = W.noisy(b["ops"], 4, 4, "K-median", **override(SCEN[sc]))
    return d, sc, Q, T, b["cz"]


def main():
    nw = int(sys.argv[1]) if len(sys.argv) > 1 else 10
    t0 = time.time()
    with Pool(nw) as pool:
        res = pool.map(job, [(d, sc) for d in range(1, 11) for sc in SCEN])
    z = np.load(W4NPZ)
    laws, meta = {}, []
    for d, sc, Q, T, cz in res:
        laws[f"L-direct|T5|4,4|{d}|{sc}"] = Q
        row = dict(d=d, scenario=sc, duration_us=T * 1e6, cz=cz, total=float(Q.sum()))
        if sc == "K-median":
            row["max_abs_diff_vs_W4"] = float(np.abs(Q - z[f"L-direct|T5|4,4|{d}|K-median"]).max())
        meta.append(row)
    for st in ["K-median", "K-layered", "K-good", "K-slow", "K-mcm3", "K-mcm5"]:
        for d in range(1, 11):
            laws.setdefault(f"L-direct|T5|4,4|{d}|{st}", z[f"L-direct|T5|4,4|{d}|{st}"])
    np.savez_compressed(os.path.join(HERE, "out", "s4_ldirect_laws.npz"), **laws)
    chk = max(r["max_abs_diff_vs_W4"] for r in meta if "max_abs_diff_vs_W4" in r)
    out = dict(scenarios=SCEN, rows=meta, max_abs_diff_Kmedian_vs_W4=chk, sec=time.time() - t0,
               note="K-layered..K-mcm5 copied from W4 out/s2_noise.npz; K-median recomputed (check) and degradations new")
    with open(os.path.join(HERE, "out", "s4_degraded.json"), "w") as fh:
        json.dump(out, fh, indent=1)
    print("max |diff| K-median vs W4:", chk, "sec", round(time.time() - t0, 1))


if __name__ == "__main__":
    main()
