#!/usr/bin/env python3
"""s3d_dp_more.py - DP-routed lowering (s3b_dproute.job) of pool candidates ranked LO..HI-1 (default 40..79, not screened by s3).
Env: W1A_LO, W1A_HI, W1A_POOL_PREFIX (pool file prefix), W1A_OUT (output prefix, default extra_dp2).
Output cand/{OUT}_k{k}.json (best per (layout, assignment) and per (layout, candidate))."""
import json, os, sys, time
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from w1a_lib import *          # noqa
import s3b_dproute as S3B      # noqa

LO, HI = int(os.environ.get("W1A_LO", 40)), int(os.environ.get("W1A_HI", 80))
POOL = os.environ.get("W1A_POOL_PREFIX", "pool")
OUT = os.environ.get("W1A_OUT", "extra_dp2")


def main():
    ks = [int(a) for a in sys.argv[1:]] or list(range(1, 11))
    t0 = time.time()
    jobs = []
    for k in ks:
        pool = json.load(open(os.path.join(HERE, f"cand/{POOL}_k{k}.json")))
        for i, r in enumerate(pool[LO:HI]):
            jobs.append((k, f"pool{LO + i}", "BC_rel" if r["src"] != "mmd" else "A_mmd_rel", dict(r, use_rel=True)))
    print("jobs", len(jobs), flush=True)
    res = {k: [] for k in ks}
    with Pool(14) as P:
        for i, out in enumerate(P.imap_unordered(S3B.job, jobs, chunksize=1)):
            for r in out:
                res[r["k"]].append(r)
    for k in ks:
        keep = {}
        for r in res[k]:
            for key in (("A", r["layout"], tuple(r["assign"])), ("C", r["layout"], r["cid"])):
                if key not in keep or (r["cz"], r["depth"]) < (keep[key]["cz"], keep[key]["depth"]):
                    keep[key] = r
        uniq = {id(v): v for v in keep.values()}
        json.dump(list(uniq.values()), open(os.path.join(HERE, f"cand/{OUT}_k{k}.json"), "w"))
        for layout in ("T5", "path5"):
            L = sorted([r for r in res[k] if r["layout"] == layout], key=lambda r: (r["cz"], r["depth"]))
            print(k, layout, [(r["cid"], r["cz"], r["depth"]) for r in L[:3]], flush=True)
    print("sec", round(time.time() - t0), flush=True)


if __name__ == "__main__":
    main()
