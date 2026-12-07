"""t4c_nominal.py -- supplementary: how far are the designs that fail the x1.5 requirement?

(1) Nominal-only standard campaign: smallest N (1,024 grid) with P(SUCCESS | setting x1) >= 0.99 for the full
    r = 11-standard campaign on all r-1 keys (same simulation and estimator as t4_power.py), i.e. the x1.5 survival
    requirement dropped.  Compared with the H4 budget limit.  (This is NOT the standard; it isolates the effect of
    the x1.5 requirement from the effect of the heavier campaign and of the all-key worst case.)
(2) Any-theta growth bound: for the weakest key of each law, the best expected per-shot log-growth of its weakest pair
    test over ALL theta in (0, 1) (not only the registered grid 0.05..0.95), g_any = max_theta min_i E[log(1 + theta Y_di)],
    and the crossing scale thr1 / g_any.  A rule with a finer theta grid cannot certify the weakest key with probability
    near 1 below about this N (expected-growth crossing; P >= 0.99 needs more).  Shows whether "non-positive growth on
    the grid" is a grid artefact that would matter within the budget.
Output: out/t4c_nominal.json
Run: /Users/topamini/code/양자연구/.venv/bin/python -I t4c_nominal.py [workers=1]
"""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fs_lib as FS  # noqa: E402

FS.limit_threads(1)
import json  # noqa: E402
import math  # noqa: E402
import time  # noqa: E402
from multiprocessing import Pool  # noqa: E402

import numpy as np  # noqa: E402

import rule_sg_v3 as RG  # noqa: E402
import t4_power as T4  # noqa: E402

TH_FINE = np.geomspace(1e-6, 0.95, 400)


def any_theta(rule, Q, d):
    Y = rule.Y.reshape(len(rule.pairs), rule.ncell)
    rows = [p for p, (a, b) in enumerate(rule.pairs) if a == d - 1]
    q = np.asarray(Q, float).ravel()
    best = -np.inf
    for th in TH_FINE:
        g = (np.log1p(th * np.maximum(Y[rows], -1.0)) @ q).min()
        best = max(best, g)
    return float(best)


def nominal_search(spec):
    t0 = time.time()
    r, ma, mb = spec["r"], spec["ma"], spec["mb"]
    rule = RG.RuleSgV3(r, ma, mb, spec["Va"], spec["Vb"])
    laws = {sc: dict(np.load(p)) for sc, p in spec["laws"].items()}
    out = dict(name=spec["name"], any_theta={})
    for sc, L in laws.items():
        gs = []
        for d in range(1, r):
            gs.append(any_theta(rule, L[f"d{d}"], d))
        gmin = min(gs)
        out["any_theta"][sc] = dict(g_any_min=gmin, argmin_key=int(np.argmin(gs)) + 1,
                                    n_cross=(rule.thr1 / gmin if gmin > 0 else math.inf),
                                    g_grid_min=min(rule.growth(L[f"d{d}"], d)[0] for d in range(1, r)))
    L10 = laws["x1"]
    g10 = min(rule.growth(L10[f"d{d}"], d)[0] for d in range(1, r))
    nmax = spec["n_max"]
    if g10 <= 0:
        out.update(nominal_mode="nonpositive_growth_x1", sec=time.time() - t0)
        return out
    o10 = T4.eval_order(rule, L10, r)
    grid = [n for n in T4.GRID if n >= min(rule.thr1 / g10, T4.N_CAP)] or [T4.N_CAP]
    lo, hi = max([n for n in T4.GRID if n < grid[0]], default=0), None
    trace = []
    for N in grid:
        a = T4.campaign(rule, L10, N, T4.T_SCAN, f"{spec['name']}|nom|scan", o10, early=0.95)
        trace.append((N, a["p"], a["complete"]))
        if a["complete"] and a["p"] >= T4.P10:
            hi = N
            break
        lo = N
    if hi is None:
        out.update(nominal_mode="not_reached", nominal_N=f">{T4.N_CAP}", trace=trace, sec=time.time() - t0)
        return out
    if hi > 2 * nmax["h4"]:
        out.update(nominal_mode="bracket_only", nominal_bracket=[lo, hi], trace=trace, sec=time.time() - t0)
        return out
    while hi - lo > 1024:
        mid = max(lo + 1024, (lo + hi) // 2 // 1024 * 1024)
        a = T4.campaign(rule, L10, mid, T4.T_REFINE, f"{spec['name']}|nom|refine", o10, early=0.95)
        trace.append((mid, a["p"], a["complete"]))
        if a["complete"] and a["p"] >= T4.P10:
            hi = mid
        else:
            lo = mid
    order = [("target", d) for d in range(1, r)] + [("kf", "KF")]
    a = T4.campaign(rule, L10, hi, T4.T_FINAL, f"{spec['name']}|nom|final", order)
    out.update(nominal_mode="selected", nominal_N=hi, nominal_p_success_x1=a["p"],
               nominal_false=a["false"], trace=trace, sec=time.time() - t0)
    return out


def main():
    workers = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    sp = {s["name"]: s for s in T4.specs()}
    parts = {}
    for p in sorted(os.listdir(T4.PARTS)):
        parts[p[:-5]] = FS.loadj(os.path.join(T4.PARTS, p))
    todo = []
    for name, t in parts.items():
        if name in sp and t["mode"] != "selected" and "x1.5" in sp[name]["laws"]:
            s = dict(sp[name])
            s["n_max"] = t["n_max"]
            todo.append(s)
    todo.sort(key=lambda s: (s["r"], s["ma"], s["B"]))
    path = os.path.join(FS.OUT, "t4c_nominal.json")
    res = FS.loadj(path) if os.path.exists(path) else {}
    todo = [s for s in todo if s["name"] not in res]
    print("designs", [s["name"] for s in todo], flush=True)
    with Pool(workers) as pool:
        for o in pool.imap_unordered(nominal_search, todo):
            res[o["name"]] = o
            FS.dumpj(res, path)
            print(o["name"], json.dumps({k: o.get(k) for k in ("nominal_mode", "nominal_N", "nominal_bracket",
                                                                "nominal_p_success_x1")}, default=str),
                  {sc: (round(v["g_any_min"], 7), v["n_cross"]) for sc, v in o["any_theta"].items()}, flush=True)
    # post-pass: if the independent final estimate (T_FINAL, fresh seeds) misses 0.99, raise N by 1,024 and re-estimate
    for name, o in res.items():
        if o.get("nominal_mode") != "selected" or o["nominal_p_success_x1"] >= T4.P10 or o.get("nominal_confirm"):
            continue
        s = sp[name]
        rule = RG.RuleSgV3(s["r"], s["ma"], s["mb"], s["Va"], s["Vb"])
        L10 = dict(np.load(s["laws"]["x1"]))
        order = [("target", d) for d in range(1, s["r"])] + [("kf", "KF")]
        N = o["nominal_N"]
        steps = []
        for _ in range(6):
            N += 1024
            a = T4.campaign(rule, L10, N, T4.T_FINAL, f"{name}|nom|confirm", order)
            steps.append((N, a["p"]))
            print(name, "confirm", N, a["p"], flush=True)
            if a["p"] >= T4.P10:
                break
        o["nominal_confirm"] = dict(steps=steps, N_confirmed=N if steps[-1][1] >= T4.P10 else None,
                                    first_estimate=dict(N=o["nominal_N"], p=o["nominal_p_success_x1"]))
        o["nominal_N"] = N if steps[-1][1] >= T4.P10 else o["nominal_N"]
        o["nominal_p_success_x1"] = steps[-1][1]
        FS.dumpj(res, path)


if __name__ == "__main__":
    main()
