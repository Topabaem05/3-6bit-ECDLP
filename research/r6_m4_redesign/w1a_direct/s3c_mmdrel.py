#!/usr/bin/env python3
"""s3c_mmdrel.py - method comparison point A_mmd_rel: R3's MMD circuits (best 6 per constant by per-gate proxy)
with the controlled-lifting split + relative-phase search, lowered with Sabre (24 assignments x 2 seeds) on both
layouts.  Output cand/extra_mmdrel_k{k}.json (consumed by s4_assemble.py)."""
import json, os, sys, time
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from w1a_lib import *          # noqa
import s2_candidates as S2     # noqa
import s3_lower as S3          # noqa


def main():
    ks = [int(a) for a in sys.argv[1:]] or list(range(1, 11))
    t0 = time.time()
    specs = []
    for k in ks:
        best = []
        for gj in S2.mmd_pool(k, keep=6):
            best += S2.work((k, gj, None, "mmd"))
        best.sort(key=lambda r: (r["rel_cost"], r["exact_cost"]))
        for i, r in enumerate(best[:2]):
            specs.append((k, f"mmdrel{i}", dict(r, use_rel=True)))
    jobs = [(k, layout, cid, "A_mmd_rel", spec, a, S3.SCREEN_SEEDS) for (k, cid, spec) in specs
            for layout in ("T5", "path5") for a in assignments(layout)]
    print("jobs", len(jobs), flush=True)
    with Pool(14) as P:
        res = P.map(S3.job, jobs, chunksize=4)
    for k in ks:
        best = {}
        for r in res:
            if r["k"] != k or r.get("fail"):
                continue
            key = (r["layout"], r["cid"])
            if key not in best or (r["cz"], r["depth"]) < (best[key]["cz"], best[key]["depth"]):
                best[key] = r
        out = list(best.values())
        for r in out:
            r["rel_proxy"] = [s for (kk, c, s) in specs if kk == k and c == r["cid"]][0]["rel_cost"]
        json.dump(out, open(os.path.join(HERE, f"cand/extra_mmdrel_k{k}.json"), "w"))
        print(k, [(r["layout"], r["cid"], r["rel_proxy"], r["cz"]) for r in out], flush=True)
    print("sec", round(time.time() - t0))


if __name__ == "__main__":
    main()
