#!/usr/bin/env python3
"""s3_lower.py - lower candidate controlled blocks to native {rz, sx, x, cz} on T5 / path5 (policy L-direct).

For every constant [k]G (k = 1..10) and layout, candidates from cand/pool_k{k}.json (s2) are lowered with
qiskit 2.6.3 transpile(optimization_level=3, qubits_initially_zero=False) for ALL 24 register-bit -> qubit
assignments (control fixed: T5 local 1, path5 local 2) and several seeds; a net routing permutation is undone with
edge swaps + routing-free re-optimisation, so every block ends in its starting placement.  Every kept result is
verified exactly (w1a_lib.verify_block: 32x32 unitary, one global phase).

Method labels (for the comparison table):
  A_mmd_full      R3 MMD (best per-gate proxy over 120 completions x 4 variants), every gate controlled, exact MCX
  A_mmd_rel       MMD circuits with controlled-lifting split + relative-phase search (best of pool entries src=mmd)
  B_exact         exact-gate controlled lifting of BFS/conj circuits (no relative phase)
  BC_rel          lifting + relative-phase gates with provable phase cancellation (free rz corrections)
Usage: s3_lower.py <stage: screen|refine> [k ...]
"""
import json, os, sys, time
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from w1a_lib import *          # noqa
from splitlib import *         # noqa
import relphase as RP          # noqa

SCREEN_SEEDS = (1, 2)
REFINE_SEEDS = tuple(range(1, 31))
N_REL = 40
N_EXACT = 2


def build_qc(spec):
    gates, mask = spec["gates"], spec["mask"]
    hl = RP.lift(gates, mask)
    if spec.get("use_rel", True) and spec.get("choice"):
        ch = [tuple(c) for c in spec["choice"]]
        corr = [tuple(c) for c in spec.get("corrections", [])]
        return RP.build_qiskit(hl, ch, corr)
    return RP.build_qiskit(hl)


def job(args):
    k, layout, cid, method, spec, assign, seeds = args
    qc = build_qc(spec)
    t0 = time.time()
    r = lower_hl(qc, layout, assign, seeds=seeds, C=kG(k))
    if r is None:
        return {"k": k, "layout": layout, "cid": cid, "method": method, "assign": assign, "fail": True}
    ops, cz0 = r["ops"], r["key"][0]
    if len(seeds) > len(SCREEN_SEEDS):  # refine stage: extra routing-free polish passes
        ops = polish(ops, layout, kG(k), assign)
    v = verify_block(ops, kG(k), layout, assign)
    assert v["ok"]
    return {"k": k, "layout": layout, "cid": cid, "method": method, "assign": assign, "cz": cz_count(ops), "depth": cz_depth(ops),
            "cz_before_polish": cz0, "seed": r["seed"], "restore_swaps": r["restore_swaps"], "ops": ops, "dev": v["max_abs_dev"],
            "sec": time.time() - t0}


def specs_for(k):
    pool = json.load(open(os.path.join(HERE, f"cand/pool_k{k}.json")))
    out = []
    for i, r in enumerate(pool[:N_REL]):
        out.append((f"rel{i}", "BC_rel" if r["src"] != "mmd" else "A_mmd_rel", dict(r, use_rel=True)))
    # B_exact: best exact-gate controlled lifting over the raw BFS / conj witness files (no relative phase)
    import s2_candidates as S2
    ex = []
    for path, kind in (("cand/bfs_wit_s0_400.jsonl", "bfs"), ("cand/conj_Ru12_Rc50.jsonl", "conj")):
        d = S2.load_jsonl(os.path.join(HERE, path), kind)
        for gj in d.get(k, {}):
            g = json.loads(gj)
            for (c, m) in best_split(g, COST_U, COST_C, topn=2):
                ex.append((c, gj, m))
    ex.sort()
    seen = set()
    j = 0
    for (c, gj, m) in ex:
        if (gj, m) in seen:
            continue
        seen.add((gj, m))
        out.append((f"exact{j}", "B_exact", {"gates": json.loads(gj), "mask": m, "use_rel": False, "src": "exact_split", "exact_cost": c}))
        j += 1
        if j >= N_EXACT:
            break
    mm = [r for r in pool if r["src"] == "mmd"]
    if mm:
        out.append(("mmdrel0", "A_mmd_rel", dict(mm[0], use_rel=True)))
    # R3-style baseline: best MMD circuit, every gate controlled, exact gates
    C = kG(k)
    best = None
    for comp in COMPLETIONS:
        f = full_table(C, comp)
        for bi in (False, True):
            for rc in (False, True):
                g = r3lib.mmd_synthesize(f, 4, bidirectional=bi, reduce_controls=rc)
                c = r3lib.proxy_cost(g, 4, 0)
                if best is None or c < best[0]:
                    best = (c, mmd_to_gates(g))
    out.append(("mmdfull", "A_mmd_full", {"gates": best[1], "mask": 0, "use_rel": False, "src": "mmd_full", "exact_cost": best[0]}))
    return out


def main():
    stage = sys.argv[1]
    ks = [int(a) for a in sys.argv[2:]] or [1, 2, 3, 4, 5]
    t0 = time.time()
    if stage == "screen":
        jobs = []
        specs = {}
        for k in ks:
            for (cid, method, spec) in specs_for(k):
                specs[(k, cid)] = (method, spec)
                for layout in ("T5", "path5"):
                    for a in assignments(layout):
                        jobs.append((k, layout, cid, method, spec, a, SCREEN_SEEDS))
        print("jobs", len(jobs), flush=True)
        results = []
        with Pool(14) as P:
            for i, r in enumerate(P.imap_unordered(job, jobs, chunksize=4)):
                results.append(r)
                if i % 500 == 0:
                    print(i, round(time.time() - t0), flush=True)
        for k in ks:
            out = {"k": k, "specs": {cid: {"method": m, "spec": s} for (kk, cid), (m, s) in specs.items() if kk == k},
                   "results": [dict(r, ops=None) for r in results if r["k"] == k]}
            # keep ops only for the best per (layout, cid)
            best = {}
            for r in results:
                if r["k"] != k or r.get("fail"):
                    continue
                key = (r["layout"], r["cid"])
                if key not in best or (r["cz"], r["depth"]) < (best[key]["cz"], best[key]["depth"]):
                    best[key] = r
            out["best"] = {f"{a}|{b}": v for (a, b), v in best.items()}
            # best per (layout, register assignment) over all candidates: a run needs ONE assignment for all stages
            ba = {}
            for r in results:
                if r["k"] != k or r.get("fail"):
                    continue
                key = (r["layout"], tuple(r["assign"]))
                if key not in ba or (r["cz"], r["depth"]) < (ba[key]["cz"], ba[key]["depth"]):
                    ba[key] = r
            out["best_assign"] = [dict(v) for v in ba.values()]
            json.dump(out, open(os.path.join(HERE, f"cand/screen_k{k}.json"), "w"))
            for layout in ("T5", "path5"):
                bl = sorted([v for (a, b), v in best.items() if a == layout], key=lambda v: (v["cz"], v["depth"]))
                print(k, layout, [(v["cid"], v["cz"], v["depth"]) for v in bl[:5]], flush=True)
    elif stage == "refine":
        jobs = []
        for k in ks:
            sc = json.load(open(os.path.join(HERE, f"cand/screen_k{k}.json")))
            for layout in ("T5", "path5"):
                rs = sorted([r for r in sc["results"] if r["layout"] == layout and not r.get("fail")], key=lambda r: (r["cz"], r["depth"]))
                picked = []
                for r in rs:
                    key = (r["cid"], tuple(r["assign"]))
                    if key not in picked:
                        picked.append(key)
                    if len(picked) >= 6:
                        break
                for (cid, a) in picked:
                    s = sc["specs"][cid]
                    jobs.append((k, layout, cid, s["method"], s["spec"], list(a), REFINE_SEEDS))
        print("refine jobs", len(jobs), flush=True)
        with Pool(14) as P:
            res = P.map(job, jobs, chunksize=1)
        for k in ks:
            out = [r for r in res if r["k"] == k and not r.get("fail")]
            json.dump(out, open(os.path.join(HERE, f"cand/refine_k{k}.json"), "w"))
            for layout in ("T5", "path5"):
                bl = sorted([r for r in out if r["layout"] == layout], key=lambda r: (r["cz"], r["depth"]))
                print(k, layout, [(r["cid"], r["cz"], r["depth"]) for r in bl[:3]], flush=True)
    print("sec", round(time.time() - t0), flush=True)


if __name__ == "__main__":
    main()
