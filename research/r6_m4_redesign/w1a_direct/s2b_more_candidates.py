#!/usr/bin/env python3
"""s2b_more_candidates.py - add two more circuit sources to the per-constant pools written by s2_candidates.py:
  conj_optw   conj4 with relative-phase-optimistic weights (uncontrolled X/CX/CCX = 0/1/3, controlled = 1/3/6)
  bfs_s1      gate count = optimum + 1 (bfs4_dc slack 1); pre-filtered to the NPRE best per k by the optimistic split cost
Each circuit gets the same lifting + relative-phase search as in s2; pools are merged, re-sorted, top KEEP kept."""
import json, os, sys, time
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from w1a_lib import *          # noqa
from splitlib import *         # noqa
import s2_candidates as S2     # noqa

NPRE = 120


def main():
    t0 = time.time()
    jobs = []
    d = S2.load_jsonl(os.path.join(HERE, "cand/conj_opt_Ru7_Rc26.jsonl"), "conj")
    for k, v in d.items():
        for gj, known in v.items():
            jobs.append((k, gj, known, "conj_optw"))
    print("conj_optw", {k: len(v) for k, v in sorted(d.items())}, flush=True)
    d1 = S2.load_jsonl(os.path.join(HERE, "cand/bfs_wit_s1_300.jsonl"), "bfs")
    for k, v in sorted(d1.items()):
        sc = []
        for gj in v:
            g = json.loads(gj)
            sc.append((best_split(g, COST_U_OPT, COST_C_OPT, topn=1)[0][0], gj))
        sc.sort()
        for c, gj in sc[:NPRE]:
            jobs.append((k, gj, None, "bfs_s1"))
    print("bfs_s1 total", sum(len(v) for v in d1.values()), "kept", NPRE, "per k", flush=True)
    res = {k: [] for k in range(1, 11)}
    with Pool(12) as P:
        for out in P.imap_unordered(S2.work, jobs, chunksize=4):
            for r in out:
                res[r["k"]].append(r)
    summ = {}
    for k in range(1, 11):
        old = json.load(open(os.path.join(HERE, f"cand/pool_k{k}.json")))
        L = sorted(old + res[k], key=lambda r: (r["rel_cost"], r["exact_cost"]))
        seen, keep = set(), []
        for r in L:
            key = (json.dumps(r["gates"]), r["mask"])
            if key in seen:
                continue
            seen.add(key)
            keep.append(r)
        bysrc = {}
        for r in res[k]:
            bysrc[r["src"]] = min(bysrc.get(r["src"], 10 ** 9), r["rel_cost"])
        summ[k] = {"n_new": len(res[k]), "best_rel_new_by_source": bysrc, "best_rel_merged": keep[0]["rel_cost"]}
        json.dump(keep[:S2.KEEP], open(os.path.join(HERE, f"cand/pool_k{k}.json"), "w"))
        print(k, summ[k], flush=True)
    json.dump({"summary": summ, "sec": time.time() - t0, "npre": NPRE}, open(os.path.join(HERE, "out/s2b_summary.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
