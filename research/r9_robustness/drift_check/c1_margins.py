"""c1_margins.py -- class-(ii) margin landscape re-computed with the own simulator.
  fam     SPEC x_f family (x1 .. x12), min margin over keys
  points  producer's worst random 'plausible' point and its hill-climb best point (parameters read from the producer's
          out/ JSON only to compare; the laws are recomputed here)
  rand_<i>  own random sample of the 'plausible' box (own sampling distribution: log-uniform rates / T1, uniform T2 and
          timings), 150 points per chunk, chunk i
Run: OMP_NUM_THREADS=1 python -I -B c1_margins.py fam|points|rand_0|rand_1"""
import json
import os
import sys
import time

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402

import chklib as C  # noqa: E402

PROD = "/Users/topamini/code/양자연구/research/r9_robustness/drift/out"


def min_margin(prm):
    ms = [C.margin(C.law(C.target_ops(d), prm), d) for d in C.KEYS]
    i = int(np.argmin([m[0] for m in ms]))
    return dict(min_margin=ms[i][0], key=i + 1, j=ms[i][1], by_key=[m[0] for m in ms])


def fam():
    out = {}
    for f in (1, 2, 4, 6, 8, 9, 10, 12):
        out[f"x{f}"] = min_margin(C.scaled(f))
        print(f, out[f"x{f}"]["min_margin"], flush=True)
    return out


def points():
    out = {}
    d = json.load(open(os.path.join(PROD, "d1_refine.json")))
    b = d["best"]
    prm = {k: v for k, v in b["prm"].items() if not k.startswith("_")}
    out["producer_refined_best"] = dict(prm=prm, producer=b["min_margin"], mine=min_margin(prm))
    d = json.load(open(os.path.join(PROD, "d1_random_plausible_0.json")))
    w = d["worst10"][0]
    prm = {k: v for k, v in w["prm"].items() if not k.startswith("_")}
    out["producer_random_worst"] = dict(prm=prm, producer=w["min_margin"], mine=min_margin(prm))
    for k, v in out.items():
        print(k, v["producer"], v["mine"]["min_margin"], flush=True)
    return out


def rand_box(chunk, n=150):
    rng = np.random.default_rng(C.seed_of(f"c1-plausible-{chunk}"))
    res = []
    for i in range(n):
        T1q = {q: float(np.exp(rng.uniform(np.log(60e-6), np.log(400e-6)))) for q in range(5)}
        T2q = {q: float(rng.uniform(40e-6, min(300e-6, 2 * T1q[q]))) for q in range(5)}
        lu = lambda a, b: float(np.exp(rng.uniform(np.log(a), np.log(b))))  # noqa: E731
        prm = dict(C.KM, e1=lu(1e-4, 1e-3), e2=lu(1e-3, 1e-2), e01=lu(0.003, 0.05), e10=lu(0.005, 0.1),
                   t_meas=float(rng.uniform(0.5e-6, 1.6e-6)), t_ff=float(rng.uniform(0.5e-6, 2.0e-6)), T1q=T1q, T2q=T2q)
        m = min_margin(prm)
        res.append(dict(prm=prm, **m))
        if i % 25 == 0:
            print(chunk, i, m["min_margin"], flush=True)
    mm = [r["min_margin"] for r in res]
    w = int(np.argmin(mm))
    return dict(n=n, n_negative=int(np.sum(np.array(mm) < 0)), min=float(np.min(mm)), median=float(np.median(mm)),
                worst=res[w], all_min=mm)


if __name__ == "__main__":
    t0 = time.time()
    a = sys.argv[1]
    if a == "fam":
        r = fam()
    elif a == "points":
        r = points()
    elif a.startswith("rand_"):
        r = rand_box(int(a.split("_")[1]))
    else:
        raise SystemExit(a)
    C.dumpj(dict(result=r, seconds=time.time() - t0), os.path.join(C.OUT, f"c1_{a}.json"))
    print("done", time.time() - t0)
