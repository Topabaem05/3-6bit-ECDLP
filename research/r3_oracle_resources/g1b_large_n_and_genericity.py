#!/usr/bin/env python3
"""Goal 1b - (i) actual MMD synthesis of the lookup-label oracles for the PACKAGE curves with n = 8, 9, 10
(p = 251, 509, 1021) with per-gate qiskit CZ costing ("proxy", no full transpile), and
(ii) genericity check: EC translation permutations vs random r-cycles vs fully random permutations (same pipeline).

usage:  python -I g1b_large_n_and_genericity.py   -> out/g1b_large_n.json, out/g1b_genericity.json
"""
from __future__ import annotations

import json
import os
import random
import sys
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from r3lib import mmd_synthesize, verify_gates, proxy_cost, _popcount  # noqa: E402
from g1_lookup_oracles import make_curve, stage_constants  # noqa: E402

OUT = os.path.join(HERE, "out")


def synth_best(f_list, n, spare_list=(0, 1)):
    """Best (min proxy) over MMD variants and the supplied completions; returns per-spare dict."""
    out = {}
    for spare in spare_list:
        best = None
        for f in f_list:
            for bid in (True, False):
                for red in (False, True):
                    g = mmd_synthesize(f, n, bidirectional=bid, reduce_controls=red)
                    assert verify_gates(g, f, n)
                    pc = proxy_cost(g, n, spare=spare)
                    if best is None or pc < best[0]:
                        best = (pc, len(g), bid, red, sum(_popcount(S) + 1 for S, _ in g) / max(1, len(g)))
        out[f"spare{spare}"] = {"proxy_cz": best[0], "mct_gates": best[1], "bidirectional": best[2],
                                "reduce_controls": best[3], "mean_controls(controlled)": round(best[4], 2)}
    return out


def _ec_stage(args):
    p, name, n_random = args
    E, _ = make_curve(p)
    C = dict(stage_constants(E))[name]
    rng = random.Random(hash((p, name)) & 0xffff)
    fl = [E.translation_table(C, "identity")] + [E.translation_table(C, "random", random.Random(rng.random()))
                                                  for _ in range(n_random)]
    t = time.time()
    r = synth_best(fl, E.n)
    r.update({"stage": name, "C": C, "secs": round(time.time() - t, 1)})
    print(p, name, r, flush=True)
    return r


def _generic_job(args):
    kind, n, r, seed, n_random = args
    rng = random.Random(seed)
    N = 1 << n
    fl = []
    if kind == "random_perm":
        f = list(range(N))
        rng.shuffle(f)
        fl = [np.array(f)]
    elif kind == "random_r_cycle":
        cyc = list(range(r))
        rng.shuffle(cyc)
        base = np.arange(N)
        for i in range(r):
            base[cyc[i]] = cyc[(i + 1) % r]
        for c in range(n_random + 1):
            f = base.copy()
            if c > 0:
                tail = list(range(r, N))
                rng.shuffle(tail)
                f[r:] = tail
            fl.append(f)
    return {"kind": kind, "n": n, "r": r, "seed": seed, **synth_best(fl, n, spare_list=(0,))}


def main():
    t0 = time.time()
    res_large = {}
    jobs = []
    for p in (251, 509, 1021):
        E, prov = make_curve(p)
        res_large[p] = {"p": p, "a": E.a, "b": E.b, "r": E.r, "n": E.n, "G": E.G, "d": E.d, "Q": E.Q, "stages": []}
        n_random = 3 if p == 251 else (2 if p == 509 else 1)
        res_large[p]["n_random_completions"] = n_random
        for nm, _ in stage_constants(E):
            jobs.append((p, nm, n_random))
    with ProcessPoolExecutor(max_workers=14) as ex:
        outs = list(ex.map(_ec_stage, jobs))
    for (p, nm, _), o in zip(jobs, outs):
        res_large[p]["stages"].append(o)
    for p, d in res_large.items():
        for sp in ("spare0", "spare1"):
            v = [s[sp]["proxy_cz"] for s in d["stages"]]
            g = [s[sp]["mct_gates"] for s in d["stages"]]
            d[f"summary_{sp}"] = {"proxy_cz_per_stage_mean": sum(v) / len(v), "min": min(v), "max": max(v),
                                  "mct_gates_mean": sum(g) / len(g)}
    with open(os.path.join(OUT, "g1b_large_n.json"), "w") as fh:
        json.dump({"note": "proxy = sum of per-gate qiskit CZ costs (opt3, all-to-all, idle wires dirty); "
                           "no cross-gate optimisation, no routing.  Calibrate with g1 full transpiles (n<=7).",
                   "curves": res_large, "elapsed_s": round(time.time() - t0, 1)}, fh, indent=1, default=str)

    # genericity check (spare=0 proxy, controlled oracle)
    R = {4: 11, 5: 19, 6: 59, 7: 113, 8: 241, 9: 499, 10: 983}
    gj = []
    for n in range(4, 11):
        reps = 8 if n <= 7 else (4 if n <= 8 else 2)
        for s in range(reps):
            gj.append(("random_perm", n, R[n], 1000 + s, 0))
            gj.append(("random_r_cycle", n, R[n], 2000 + s, 3 if n <= 8 else 1))
    with ProcessPoolExecutor(max_workers=14) as ex:
        gouts = list(ex.map(_generic_job, gj))
    summ = {}
    for o in gouts:
        key = f"n{o['n']}/{o['kind']}"
        summ.setdefault(key, []).append(o["spare0"]["proxy_cz"])
    summ = {k: {"mean": float(np.mean(v)), "min": int(min(v)), "max": int(max(v)), "samples": len(v)} for k, v in summ.items()}
    for k, v in sorted(summ.items()):
        print(k, v)
    with open(os.path.join(OUT, "g1b_genericity.json"), "w") as fh:
        json.dump({"note": "same synthesis pipeline + per-gate proxy CZ (controlled oracle, n+1 wires, no spare). "
                           "random_r_cycle: single r-cycle on labels 0..r-1 (same cycle type as an EC translation), "
                           "best over identity + random completions of unused labels.",
                   "summary": summ, "samples": gouts, "elapsed_s": round(time.time() - t0, 1)}, fh, indent=1)


if __name__ == "__main__":
    main()
