"""e8b_h7_recheck.py -- V-eval3 H7 recheck of the steep-region points with the largest |dP| in e8_h7_aer.json.
For each point: P(certify true key) from the exact law and from the Aer 10^6-shot empirical law with M tables (common
random numbers), plus R 'pseudo-Aer' laws = empirical laws of 10^6 multinomial draws from the EXACT law (same shot
count as Aer), to show the |dP| expected from finite Aer sampling alone.
Usage: python -I e8b_h7_recheck.py n_workers n_points M R
"""
import os
import sys
import time
from multiprocessing import Pool

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import v3lib as L

_RULE = None


def pcert(p, d, N, M, tag):
    global _RULE
    if _RULE is None:
        _RULE = L.MyRuleS(os.path.join(L.W9, "prereg_rule_s_v3.json"))
    rng = np.random.default_rng(L.seed_of(tag))
    hit = 0
    cdf = np.cumsum(p)
    cdf[-1] = 1
    for b in range(0, M, 2000):
        m = min(2000, M - b)
        U = rng.random((m, N))
        rows = np.minimum(np.searchsorted(cdf, U, side="right"), 255).astype(np.uint8)
        full, d0, d1 = L.split_counts(rows)
        hit += int((_RULE.decide(full, d0, d1)["cert_key"] == d).sum())
    return hit / M


def job(arg):
    lab, s, N, M, which, rep = arg
    z = np.load(os.path.join(L.V3, "out", "e3_laws.npz"))
    pe = L.cell_law(z[f"{lab}|{s}"])
    d = int(lab.split("_k")[1])
    tag = f"h7b|{lab}|{s}|{N}"            # common random numbers for every law of this point
    if which == "exact":
        p = pe
    elif which == "aer":
        C = np.load(os.path.join(L.V3, "out", "e8_aer_counts.npz"))[f"{lab}|{s}"]
        p = L.cell_law(C)
    else:
        rng = np.random.default_rng(L.seed_of(f"h7b-pseudo|{lab}|{s}|{rep}"))
        p = L.cell_law(rng.multinomial(1_000_000, pe))
    return (lab, s, N, which, rep), pcert(p, d, N, M, tag)


def main():
    nw, npt, M, R = (int(x) for x in sys.argv[1:5])
    t0 = time.time()
    d = L.loadj(os.path.join(L.V3, "out", "e8_h7_aer.json"))
    pts = []
    for r in d["runs"]:
        if r["label"] == "kf":
            continue
        for c in r["curve"]:
            if 0.2 <= c["P_exact"] <= 0.9:
                pts.append((abs(c["dP"]), r["label"], r["setting"], c["N"]))
    pts.sort(reverse=True)
    pts = pts[:npt]
    tasks = []
    for _, lab, s, N in pts:
        tasks += [(lab, s, N, M, "exact", 0), (lab, s, N, M, "aer", 0)]
        tasks += [(lab, s, N, M, "pseudo", k) for k in range(R)]
    res = {}
    with Pool(nw) as pool:
        for key, v in pool.imap_unordered(job, tasks):
            res[key] = v
    out = []
    for dp0, lab, s, N in pts:
        pe = res[(lab, s, N, "exact", 0)]
        pa = res[(lab, s, N, "aer", 0)]
        ps = [res[(lab, s, N, "pseudo", k)] - pe for k in range(R)]
        out.append(dict(label=lab, setting=s, N=N, dP_first_run_M2000=dp0, M=M, P_exact=pe, P_aer=pa, dP=pa - pe,
                        pseudo_aer_dP=ps, pseudo_max_abs=max(abs(x) for x in ps)))
        print(out[-1], flush=True)
    summ = dict(points=out, max_abs_dP_recheck=max(abs(o["dP"]) for o in out),
                max_abs_pseudo_dP=max(o["pseudo_max_abs"] for o in out), wall_s=time.time() - t0)
    L.dumpj(summ, os.path.join(L.V3, "out", "e8b_h7_recheck.json"))
    print({k: v for k, v in summ.items() if k != "points"})


if __name__ == "__main__":
    main()
