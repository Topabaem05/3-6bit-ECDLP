#!/usr/bin/env python3
"""s2_candidates.py - build the per-constant candidate pool of high-level controlled blocks (policy L-direct).

Sources of 4-bit circuits for pi_C (k = 1..10, every completion of labels 11..15):
  bfs_s0   exact minimum-gate-count NCT circuits (bfs4_dc, slack 0)          [proved optimal gate count]
  bfs_s1   gate count = optimum + 1 (bfs4_dc, slack 1)
  conj     conjugation splits A^-1 . c-M . A from conj4 (exact-gate weights and relative-phase-optimistic weights)
  mmd      R3 MMD synthesis (uni/bidirectional x control reduction) for all 120 completions (best 12 per k)
Each circuit gets the cheapest controlled liftings (subset of uncontrolled gates whose ordered product fixes labels
0..10; exact and optimistic cost orderings), then the relative-phase search (relphase.analyse).  Output: cand/pool_k{k}.json
sorted by the relative-phase all-to-all CZ proxy.
"""
import json, os, sys, time
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from w1a_lib import *          # noqa
from splitlib import *         # noqa
import relphase as RP          # noqa

TOPMASK = 6
KEEP = 80


def load_jsonl(path, kind):
    out = {}
    if not os.path.exists(path):
        return out
    for l in open(path):
        d = json.loads(l)
        if d.get("type") != "wit":
            continue
        k = int(d["name"][1:])
        if kind == "bfs":
            gates = d["gates"]
            known = None
        else:  # conj: time order = A^-1 (reversed A) + M (controlled) + A
            A, M = d["A"], d["M"]
            gates = list(reversed(A)) + M + A
            known = sum(1 << i for i in range(len(A))) | sum(1 << (len(A) + len(M) + i) for i in range(len(A)))
        out.setdefault(k, {}).setdefault(json.dumps(gates), known)
    return out


def mmd_pool(k, keep=12):
    C = kG(k)
    res = []
    for comp in COMPLETIONS:
        f = full_table(C, comp)
        for bi in (False, True):
            for rc in (False, True):
                g = r3lib.mmd_synthesize(f, 4, bidirectional=bi, reduce_controls=rc)
                res.append((r3lib.proxy_cost(g, 4, 0), json.dumps(mmd_to_gates(g))))
    res.sort()
    seen = []
    for c, gj in res:
        if gj not in seen:
            seen.append(gj)
        if len(seen) >= keep:
            break
    return seen


def work(args):
    k, gj, known, src = args
    gates = json.loads(gj)
    pu = pi_used(kG(k))
    assert list(circuit_perm(gates)[:11]) == pu, "circuit does not implement pi_C"
    masks = set()
    for (c, m) in best_split(gates, COST_U, COST_C, topn=TOPMASK):
        masks.add(m)
    for (c, m) in best_split(gates, COST_U_OPT, COST_C_OPT, topn=TOPMASK):
        masks.add(m)
    if known is not None:
        masks.add(known)
    masks.add(0)
    out = []
    for m in masks:
        hl = RP.lift(gates, m)
        exact = sum((COST_U if m >> i & 1 else COST_C)[g[0]] for i, g in enumerate(gates))
        try:
            r = RP.analyse(hl)
        except Exception as e:  # pragma: no cover
            r = {"best_cost": exact, "choice": [("exact",)] * len(hl), "corrections": [], "note": repr(e)}
        out.append({"k": k, "src": src, "gates": gates, "mask": m, "exact_cost": exact, "rel_cost": r["best_cost"],
                    "choice": [list(c) for c in r["choice"]], "corrections": [list(c) for c in r["corrections"]]})
    return out


CAPS = {"bfs_s0": 150, "bfs_s1": 100, "conj_exactw": 120, "conj_optw": 120}
KS = (1, 2, 3, 4, 5)   # default; override on the command line, e.g. `s2_candidates.py 6 7 8 9 10`; k and 11-k are related by inversion (c-pi_{-C} = (c-pi_C)^dagger); s4 uses both directions
MMD_KEEP = 6


def main():
    global KS, KEEP
    KS = tuple(int(a) for a in sys.argv[1:]) or KS
    KEEP = int(os.environ.get("W1A_KEEP", KEEP))
    prefix = os.environ.get("W1A_POOL_PREFIX", "pool")
    t0 = time.time()
    pools = {}
    for path, kind, src in [("cand/bfs_wit_s0_400.jsonl", "bfs", "bfs_s0"), ("cand/bfs_wit_s1_300.jsonl", "bfs", "bfs_s1"),
                            ("cand/conj_Ru12_Rc50.jsonl", "conj", "conj_exactw"), ("cand/conj_opt_Ru7_Rc26.jsonl", "conj", "conj_optw")]:
        d = load_jsonl(os.path.join(HERE, path), kind)
        for k, v in d.items():
            if k not in KS:
                continue
            items = list(v.items())
            if kind == "bfs":   # prefilter by the relative-phase-optimistic split cost
                items.sort(key=lambda it: best_split(json.loads(it[0]), COST_U_OPT, COST_C_OPT, topn=1)[0][0])
            for gj, known in items[:CAPS[src]]:
                pools.setdefault(k, {}).setdefault(gj, (known, src))
        print(path, {k: min(len(v), CAPS[src]) for k, v in sorted(d.items()) if k in KS}, flush=True)
    for k in KS:
        for gj in mmd_pool(k, keep=MMD_KEEP):
            pools.setdefault(k, {}).setdefault(gj, (None, "mmd"))
    jobs = [(k, gj, kn, src) for k in sorted(pools) for gj, (kn, src) in pools[k].items()]
    print("jobs", len(jobs), flush=True)
    res = {k: [] for k in KS}
    with Pool(14) as P:
        for i, out in enumerate(P.imap_unordered(work, jobs, chunksize=8)):
            for r in out:
                res[r["k"]].append(r)
            if i % 500 == 0:
                print("done", i, round(time.time() - t0), flush=True)
    summ = {}
    for k in KS:
        L = sorted(res[k], key=lambda r: (r["rel_cost"], r["exact_cost"]))
        seen, keep = set(), []
        for r in L:
            key = (json.dumps(r["gates"]), r["mask"])
            if key in seen:
                continue
            seen.add(key)
            keep.append(r)
        bysrc = {}
        for r in L:
            bysrc[r["src"]] = min(bysrc.get(r["src"], 10 ** 9), r["rel_cost"])
        summ[k] = {"n_evaluated": len(L), "best_rel": keep[0]["rel_cost"], "best_exact_split": min(r["exact_cost"] for r in L),
                   "best_rel_by_source": bysrc}
        json.dump(keep[:KEEP], open(os.path.join(HERE, f"cand/{prefix}_k{k}.json"), "w"))
        print(k, summ[k], flush=True)
    json.dump({"summary": summ, "sec": time.time() - t0, "topmask": TOPMASK, "keep": KEEP, "caps": CAPS, "ks": KS, "mmd_keep": MMD_KEEP},
              open(os.path.join(HERE, f"out/s2_candidates_summary_{prefix}_{KS[0]}-{KS[-1]}.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
