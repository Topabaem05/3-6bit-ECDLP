"""k2_lawcmp.py -- compare my CkDM laws (laws/*.npz, written by k1_scan.py) with the PRODUCER's laws
(../coherent/laws/*.npz; key-indexed d1..d10, KF, CAL*, pre-job) at every scenario both of us simulated.
Read-only on the producer's directory.  Output: out/k2_lawcmp.json (max TVD per scenario and over all).
"""
import glob
import json
import os
import re
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402

import cklib as K  # noqa: E402

PROD = os.path.join(K.R9, "coherent", "laws")


def my_to_prod(tag):
    parts = tag.split("|")
    base = parts[0]
    rest = parts[1:]
    over = [p for p in rest if re.match(r"^e(1|2|_ro)=", p)]
    rest = [p for p in rest if p not in over and p not in ("PREONLY", "EXACT")]
    if base == "zero":
        b = "none"
    elif base.startswith("K-medianx"):
        b = "K-median-x" + base[len("K-medianx"):]
    else:
        b = base
    if over:
        b = b + ":" + ",".join(over)
    fam = rest[0]
    if fam in ("ALL", "ORCP"):
        kv = dict(p.split("=") for p in rest[1:])
        e = kv.get("eps", "+0.00000")
        ph = kv.get("phi", "+0.00000")
        th = kv.get("theta", "+0.00000")
        return f"{b}|ALL|eps={e}|phi={ph}|theta={th}"
    if fam == "RBx":
        th = rest[1].rstrip("x")
        return f"{b}|RBx|{th}"
    return "|".join([b] + rest)


def main():
    prod = {}
    for f in glob.glob(os.path.join(PROD, "*.npz")):
        z = np.load(f)
        prod[str(z["tag"])] = f
    rows, worst = [], 0.0
    for f in sorted(glob.glob(os.path.join(HERE, "laws", "*.npz"))):
        z = np.load(f)
        tag = str(z["tag"])
        pt = my_to_prod(tag)
        if pt not in prod:
            continue
        zp = np.load(prod[pt])
        tv = {}
        for nm in z.files:
            if nm in ("tag", "KAT2", "KAT3"):
                continue
            pn = "d" + nm[1:] if re.match(r"^T\d+$", nm) else nm
            if pn not in zp.files:
                continue
            a = np.asarray(z[nm], float).ravel()
            b = np.asarray(zp[pn], float).ravel()
            tv[nm] = 0.5 * float(np.abs(a / a.sum() - b / b.sum()).sum())
        m = max(tv.values())
        worst = max(worst, m)
        rows.append(dict(my_tag=tag, producer_tag=pt, n_laws=len(tv), max_tvd=m,
                         argmax=max(tv, key=tv.get)))
        print(f"{tag:55s} {pt:55s} n={len(tv):2d} maxTVD={m:.2e}")
    out = dict(n_scenarios=len(rows), n_laws=sum(r["n_laws"] for r in rows), max_tvd_all=worst, rows=rows)
    K.dumpj(out, os.path.join(HERE, "out", "k2_lawcmp.json"))
    print("scenarios", len(rows), "laws", out["n_laws"], "max TVD", worst)


if __name__ == "__main__":
    main()
