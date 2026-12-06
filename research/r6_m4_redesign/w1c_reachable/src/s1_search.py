#!/usr/bin/env python3
"""s1_search.py - R6/W1c native search for R-variant a-stage blocks (one task = stage x layout x register assignment).

Usage: python -I s1_search.py <m_a> <k> <layout> <plan> [assign ...]
  plan: "a0" | "a1" | "a2" | "a3" (search recipe, see RECIPES) ; assignments default to the 12 orbit representatives.
Results are cached in out/sols/<m>_<k>_<layout>_<q0q1q2q3>.json (list of runs; re-running appends new runs only).

Method (all numerical, exact verification later in s2_assemble.py):
  exhaust : every CZ skeleton of length n = 0,1,... (commutation-reduced; <=3 consecutive CZ per pair; every changed
            qubit connected to the control), multi-start instantiation.  A level that completes without a solution is
            recorded as 'level_failed' (numerical evidence for a lower bound, not a proof).
  beam    : LEAP-like growth (width W) + greedy single-CZ deletion with warm start ('prune').
No point Q and no key d is used anywhere: the target only depends on G and the stage order.
"""
from __future__ import annotations

import itertools
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import w1c_lib as L  # noqa: E402
import nat  # noqa: E402

OUT = os.path.join(L.HERE, "out", "sols")
os.makedirs(OUT, exist_ok=True)
NTH = int(os.environ.get("W1C_THREADS", "8"))

AUTOS = {"T5": [list(range(5)), [2, 1, 0, 3, 4]], "path5": [list(range(5)), [4, 3, 2, 1, 0]]}


def orbit_reps(layout):
    reps = []
    for rq in L.assignments(layout):
        imgs = [[a[q] for q in rq] for a in AUTOS[layout]]
        if rq == min(imgs):
            reps.append(rq)
    return reps


def path_of(m, k, layout, rq):
    return os.path.join(OUT, f"{m}_{k}_{layout}_{''.join(map(str, rq))}.json")


def load(m, k, layout, rq):
    p = path_of(m, k, layout, rq)
    if os.path.exists(p):
        return json.load(open(p))
    return {"m_a": m, "k": k, "layout": layout, "register_qubits": rq, "runs": []}


def save(rec):
    p = path_of(rec["m_a"], rec["k"], rec["layout"], rec["register_qubits"])
    tmp = p + ".tmp"
    json.dump(rec, open(tmp, "w"), indent=0)
    os.replace(tmp, p)


def sol_to_json(s):
    return {"n": s["n"], "f": s["f"], "skel": [list(e) for e in s["skel"]],
            "gates": [[[[float(g[i, j].real), float(g[i, j].imag)] for j in range(2)] for i in range(2)] for g in s["gates"]]}


def sol_from_json(d):
    import numpy as np
    return {"n": d["n"], "f": d["f"], "skel": [tuple(e) for e in d["skel"]],
            "gates": [np.array([[complex(*g[i][j]) for j in range(2)] for i in range(2)]) for g in d["gates"]]}


def best_n(rec):
    ns = [r["sol"]["n"] for r in rec["runs"] if r.get("sol")]
    return min(ns) if ns else None


def do_beam(rec, cols, layout, width, seed, nmax, tlimit, restarts=2, prune_restarts=4, quick=0):
    tag = f"beam_w{width}_s{seed}" + (f"_q{quick}" if quick else "")
    if any(r["method"] == tag for r in rec["runs"]):
        return
    t0 = time.time()
    sols, info = nat.beam(cols, layout, width=width, nmax=nmax, tlimit=tlimit, restarts=restarts, maxsweeps=600,
                          seed=seed, nthreads=NTH, timeout=tlimit + 600, quick=quick)
    run = {"method": tag, "time_s": None, "beam_info": info[-2:]}
    if sols:
        s = min(sols, key=lambda s: s["n"])
        run["beam_n"] = s["n"]
        ps, pinfo = nat.prune(cols, layout, s["skel"], s["gates"], tlimit=tlimit, restarts=prune_restarts,
                              maxsweeps=800, seed=seed, nthreads=NTH, timeout=tlimit + 600)
        if ps:
            s = ps[0]
        run["sol"] = sol_to_json(s)
    run["time_s"] = round(time.time() - t0, 1)
    rec["runs"].append(run)
    save(rec)
    print(f"  {tag}: beam_n={run.get('beam_n')} pruned_n={run.get('sol', {}).get('n')} t={run['time_s']}", flush=True)


def do_exhaust(rec, cols, layout, nmax, tlimit, restarts=4, tag="exhaust"):
    t0 = time.time()
    sols, info = nat.exhaust(cols, layout, nmin=0, nmax=nmax, maxsol=4, tlimit=tlimit, restarts=restarts,
                             maxsweeps=600, nthreads=NTH, timeout=tlimit + 600)
    levels = []
    for ln in info:
        if ln.startswith("INFO n="):
            d = dict(kv.split("=") for kv in ln.split()[1:])
            levels.append({k: float(v) if "." in v else int(v) for k, v in d.items()})
    failed = [lv["n"] for lv in levels if lv["solutions"] == 0 and lv["timeout"] == 0]
    run = {"method": tag, "nmax": nmax, "restarts": restarts, "levels": levels,
           "levels_failed_upto": max(failed) if failed else -1, "time_s": round(time.time() - t0, 1)}
    if sols:
        sols.sort(key=lambda s: s["n"])
        run["sol"] = sol_to_json(sols[0])
        run["all_sols"] = [sol_to_json(s) for s in sols[1:4]]
    rec["runs"].append(run)
    save(rec)
    print(f"  {tag}: failed<= {run['levels_failed_upto']} sol_n={run.get('sol', {}).get('n')} t={run['time_s']}",
          flush=True)


def best_sol(rec):
    best = None
    for r in rec["runs"]:
        for sj in ([r["sol"]] if r.get("sol") else []) + r.get("all_sols", []):
            if best is None or sj["n"] < best["n"]:
                best = sj
    return best


def do_grow_from_sub(rec, cols, layout, width=2, quick=40, sample=48, tlimit=900, seed=1):
    """Hierarchical warm start: stage k of m_a has domain D_k^(m_a) containing the domain of stage k-1 of m_a-1 (same
    constant), so the best block found for (m_a-1, k-1) is exact on a subset of the columns.  Grow from it."""
    m, k = rec["m_a"], rec["k"]
    tag = f"grow_from_m{m - 1}a{k - 1}_w{width}_q{quick}_s{sample}_seed{seed}"
    if any(r["method"] == tag for r in rec["runs"]):
        return
    sub = load(m - 1, k - 1, layout, rec["register_qubits"])
    sj = best_sol(sub)
    if sj is None:
        print("  no sub-solution for", tag, flush=True)
        return
    s0 = sol_from_json(sj)
    t0 = time.time()
    sols, info = nat.grow(cols, layout, s0["skel"], s0["gates"], width=width, nmax=200, tlimit=tlimit, quick=quick,
                          sample=sample, restarts=4, maxsweeps=800, seed=seed, nthreads=NTH, timeout=tlimit + 900)
    run = {"method": tag, "start_n": s0["n"], "grow_info": info[-2:]}
    if sols:
        s = min(sols, key=lambda s: s["n"])
        run["grow_n"] = s["n"]
        ps, pinfo = nat.prune(cols, layout, s["skel"], s["gates"], tlimit=tlimit, restarts=3, maxsweeps=1000,
                              seed=seed, nthreads=NTH, timeout=tlimit + 900)
        if ps:
            s = ps[0]
        run["sol"] = sol_to_json(s)
    run["time_s"] = round(time.time() - t0, 1)
    rec["runs"].append(run)
    save(rec)
    print(f"  {tag}: start_n={s0['n']} grow_n={run.get('grow_n')} pruned_n={run.get('sol', {}).get('n')} "
          f"t={run['time_s']}", flush=True)


def do_beam_from_sub(rec, cols, layout, width=16, seed=1, nmax=200, tlimit=900, restarts=2, quick=0):
    """Hierarchical beam: start the LEAP-like growth from the best block of (m_a-1, k-1) (exact on a subset of the
    columns, same constant), then prune."""
    m, k = rec["m_a"], rec["k"]
    tag = f"beam_from_m{m - 1}a{k - 1}_w{width}_s{seed}" + (f"_q{quick}" if quick else "")
    if any(r["method"] == tag for r in rec["runs"]):
        return
    sj = best_sol(load(m - 1, k - 1, layout, rec["register_qubits"]))
    if sj is None:
        print("  no sub-solution for", tag, flush=True)
        return
    s0 = sol_from_json(sj)
    t0 = time.time()
    sols, info = nat.beam(cols, layout, width=width, nmax=nmax, tlimit=tlimit, quick=quick, skel=s0["skel"],
                          gates=s0["gates"], restarts=restarts, maxsweeps=600, seed=seed, nthreads=NTH,
                          timeout=tlimit + 900)
    run = {"method": tag, "start_n": s0["n"], "beam_info": info[-2:]}
    if sols:
        s = min(sols, key=lambda s: s["n"])
        run["beam_n"] = s["n"]
        ps, pinfo = nat.prune(cols, layout, s["skel"], s["gates"], tlimit=tlimit, restarts=3, maxsweeps=1000,
                              seed=seed, nthreads=NTH, timeout=tlimit + 900)
        if ps:
            s = ps[0]
        run["sol"] = sol_to_json(s)
    run["time_s"] = round(time.time() - t0, 1)
    rec["runs"].append(run)
    save(rec)
    print(f"  {tag}: start_n={s0['n']} beam_n={run.get('beam_n')} pruned_n={run.get('sol', {}).get('n')} "
          f"t={run['time_s']}", flush=True)


def recipe(plan, rec, cols, layout):
    if plan == "a0":
        if not any(r["method"] == "exhaust" for r in rec["runs"]):
            do_exhaust(rec, cols, layout, nmax=10, tlimit=600)
    elif plan == "a1":
        for seed in (1, 2):
            do_beam(rec, cols, layout, 16, seed, nmax=40, tlimit=300)
    elif plan == "a1more":
        for width, seed in ((32, 3), (32, 4), (64, 5), (64, 6), (128, 7)):
            do_beam(rec, cols, layout, width, seed, nmax=40, tlimit=300)
    elif plan == "a2":
        for width, seed in ((16, 1), (16, 2), (32, 3)):
            do_beam(rec, cols, layout, width, seed, nmax=80, tlimit=600)
    elif plan == "a3":
        for width, seed in ((16, 1),):
            do_beam(rec, cols, layout, width, seed, nmax=160, tlimit=900, restarts=1, quick=60)
    elif plan == "a3h":
        do_grow_from_sub(rec, cols, layout)
    elif plan == "a2h":
        do_beam_from_sub(rec, cols, layout, width=16, seed=1, tlimit=float(os.environ.get("W1C_TLIM", "400")))
    elif plan == "a3hb":
        do_beam_from_sub(rec, cols, layout, width=16, seed=1, tlimit=float(os.environ.get("W1C_TLIM", "300")))
    elif plan == "a3more":
        for width, seed in ((16, 2), (32, 3)):
            do_beam(rec, cols, layout, width, seed, nmax=160, tlimit=900, restarts=1, quick=60)
    elif plan == "lb":  # exhaustive levels n = 0 .. min(best_n - 1, W1C_LBMAX): lower-bound evidence (or a better block)
        if not any(r["method"] == "exhaust_lb" for r in rec["runs"]):
            ub = best_n(rec)
            nmax = int(os.environ.get("W1C_LBMAX", "9"))
            if ub is not None:
                nmax = min(nmax, ub - 1)
            do_exhaust(rec, cols, layout, nmax=nmax, tlimit=float(os.environ.get("W1C_LBTIME", "900")),
                       tag="exhaust_lb")
    else:
        raise ValueError(plan)


def main():
    m, k, layout, plan = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3], sys.argv[4]
    st = L.stages(m)[k]
    rqs = [list(map(int, a)) for a in sys.argv[5:]] or orbit_reps(layout)
    for rq in rqs:
        lock = path_of(m, k, layout, rq) + ".lock"
        try:
            fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            print(f"m_a={m} {st['stage']} {layout} rq={rq}: locked by another process, skipped", flush=True)
            continue
        try:
            rec = load(m, k, layout, rq)
            cols = nat.problem_columns(st, layout, rq)
            print(f"m_a={m} {st['stage']} {layout} rq={rq}", flush=True)
            recipe(plan, rec, cols, layout)
        finally:
            os.close(fd)
            os.remove(lock)


if __name__ == "__main__":
    main()
