#!/usr/bin/env python3
"""Goal 1 - d-independent lookup-label oracles: synthesize CONTROLLED translation permutations
pi_C(label(P)) = label(P + C) for C = [2^j]G and [2^j]Q, lower to {cz,rz,sx,x}, verify exactly, count CZ / 2Q depth.

usage:  python -I g1_lookup_oracles.py <p> [<p> ...]          (p in 7 11 13 17 31 61 127)
writes  out/g1_p<p>.json
"""
from __future__ import annotations

import json
import os
import random
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from r3lib import (Curve, find_prime_order_curve, mmd_synthesize, verify_gates, proxy_cost,  # noqa: E402
                   controlled_oracle_circuit, lower, verify_lowered, controlled_table, heavy_hex,
                   kingston_T5, _popcount, ec_mul)

OUT = os.path.join(HERE, "out")
os.makedirs(OUT, exist_ok=True)

# package per-run mid-circuit-measurement counts (roadmap / benchmarks jsonl)
PKG_MCM = {7: 8, 13: 8, 61: 9, 127: 10, 251: 11, 509: 12, 1021: 13}
PKG_CLAIM = {  # (logical qubits, CZ per run, 2Q depth per run, runs) from the roadmap table
    7: (5, 145, 88, 1), 13: (9, 196, 128, 1), 61: (14, 918, 637, 1), 127: (16, 1301, 467, 2),
    251: (18, 1320, 543, 2), 509: (20, 1596, 685, 3), 1021: (22, 1811, 792, 3)}


def make_curve(p):
    """Curves: package-specified where given; otherwise smallest (a,b) with the required prime order."""
    if p == 7:
        return Curve(7, 2, 6, G=(1, 3), d=7, name="E(F_7): y^2=x^3+2x+6 (package M2/M4)"), "package"
    if p == 127:
        return Curve(127, 5, 9, G=(0, 3), d=73, name="E(F_127): y^2=x^3+5x+9 (package M6)"), "package"
    if p == 251:
        return Curve(251, 1, 25, G=(0, 5), d=173), "package"
    if p == 509:
        return Curve(509, 506, 205, G=(2, 35), d=317), "package"
    if p == 1021:
        return Curve(1021, 1018, 31, G=(1, 143), d=619), "package"
    target_r = {11: 13, 13: 17, 17: 19, 31: 41, 61: 59}[p]
    if p == 61:
        # package M5: d*=37, Q=(25,53) but no (a,b)/G given -> choose smallest (a,b) of order 59 containing Q
        a, b = find_prime_order_curve(p, target_r, must_contain=(25, 53))
        E0 = Curve(p, a, b)
        Q = (25, 53)
        G = ec_mul(pow(37, -1, E0.r), Q, a, p)
        E = Curve(p, a, b, G=G, d=37, name=f"E(F_61): y^2=x^3+{a}x+{b} (chosen; contains package Q=(25,53))")
        assert E.Q == Q
        return E, "searched (smallest (a,b) with r=59 containing Q=(25,53)); G=[37^-1]Q"
    a, b = find_prime_order_curve(p, target_r)
    d = {11: 9, 13: 11}.get(p)
    E0 = Curve(p, a, b)
    if d is None:
        d = (2 * E0.r) // 3  # arbitrary non-special key (oracle cost is d-independent in distribution)
    return Curve(p, a, b, d=d, name=f"E(F_{p}): y^2=x^3+{a}x+{b} (searched)"), "searched (smallest (a,b)); G=lexicographically first point"


def stage_constants(E):
    m = E.n
    st = []
    for j in reversed(range(m)):
        st.append((f"[2^{j}]G", E.mul(1 << j, E.G)))
    for j in reversed(range(m)):
        st.append((f"[2^{j}]Q", E.mul(1 << j, E.Q)))
    return st


def best_synthesis(E, C, w, n_random=16, seed=0):
    """Search MMD variants x completions; pick min proxy CZ (per-gate qiskit cost, w wires)."""
    rng = random.Random(seed)
    cands = []
    comps = [("identity", None)] + [("random", random.Random(rng.random())) for _ in range(n_random)]
    for ci, (comp, crng) in enumerate(comps):
        f = E.translation_table(C, completion=comp, rng=crng)
        for bid in (True, False):
            for red in (False, True):
                g = mmd_synthesize(f, E.n, bidirectional=bid, reduce_controls=red)
                assert verify_gates(g, f, E.n)
                cands.append({"completion": comp if comp == "identity" else f"random#{ci}", "bidirectional": bid,
                              "reduce_controls": red, "gates": g, "f": f,
                              "proxy_cz": proxy_cost(g, E.n, spare=w - E.n - 1)})
    cands.sort(key=lambda c: (c["proxy_cz"], len(c["gates"])))
    ident_std = [c for c in cands if c["completion"] == "identity" and c["bidirectional"] and not c["reduce_controls"]][0]
    return cands[0], ident_std, len(cands)


def _stage_job(args):
    p, name, maps, n_random, seeds, hh_seeds = args
    E, _ = make_curve(p)
    C = dict(stage_constants(E))[name]
    n = E.n
    hh = heavy_hex(5)
    st = {"stage": name, "C": C, "label_C": E.label[C]}
    for spare in (0, 1):
        w = n + 1 + spare
        best, ident, ncand = best_synthesis(E, C, w, n_random=n_random)
        g = best["gates"]
        hist = {}
        for (S, t) in g:
            k = _popcount(S) + 1
            hist[k] = hist.get(k, 0) + 1
        key = f"spare{spare}"
        st[key] = {"wires": w, "spare_semantics": "none" if spare == 0 else "1 dirty spare wire (arbitrary state, verified on all inputs)",
                   "n_candidates": ncand, "chosen": {k: best[k] for k in ("completion", "bidirectional", "reduce_controls")},
                   "mct_gates": len(g), "controls_hist(controlled)": dict(sorted(hist.items())),
                   "proxy_cz_best": best["proxy_cz"], "proxy_cz_identity_std_mmd": ident["proxy_cz"],
                   "mct_gates_identity_std_mmd": len(ident["gates"])}
        qc = controlled_oracle_circuit(g, n, spare=spare)
        tab = controlled_table(best["f"], n, spare=spare)
        for mp in maps:
            if mp == "T5_kingston" and (p != 7 or spare != 0):
                continue
            cm = None if mp == "all_to_all" else (hh if mp == "heavy_hex_d5" else kingston_T5())
            t1 = time.time()
            L = lower(qc, coupling_map=cm, seeds=(hh_seeds if mp == "heavy_hex_d5" else seeds))
            ver = verify_lowered(L["circuit"], tab, w)
            st[key][mp] = {"cz": L["cz"], "depth2q": L["depth2q"], "seed": L["seed"],
                           "transpile_s": round(time.time() - t1, 2), "verify": ver}
            print(f"p={p} {name:9s} spare={spare} {mp:13s} MCT={len(g):4d} proxy={best['proxy_cz']:6d} "
                  f"CZ={L['cz']:6d} D2={L['depth2q']:6d} verify={ver.get('ok')} {ver.get('mode')}", flush=True)
    return st


def run_curve(p, maps=("all_to_all", "heavy_hex_d5", "T5_kingston"), n_random=16, seeds=(1, 2, 3), hh_seeds=(1, 2, 3),
              workers=12, stage_subset=None):
    from concurrent.futures import ProcessPoolExecutor
    E, provenance = make_curve(p)
    n = E.n
    t0 = time.time()
    res = {"p": p, "a": E.a, "b": E.b, "r": E.r, "n_label_qubits": n, "G": E.G, "d_used": E.d, "Q": E.Q,
           "curve": E.name, "provenance": provenance, "settings": {"n_random_completions": n_random, "seeds": seeds,
           "heavy_hex_seeds": hh_seeds, "heavy_hex": "CouplingMap.from_heavy_hex(5) (57 qubits)"}, "stages": []}
    names = [nm for nm, _ in stage_constants(E)]
    if stage_subset is not None:
        names = [nm for nm in names if nm in stage_subset]
        res["settings"]["stage_subset"] = names
        res["settings"]["note"] = "subset of stages (time cap); per-run numbers = mean per stage x stage count"
    with ProcessPoolExecutor(max_workers=min(workers, len(names))) as ex:
        res["stages"] = list(ex.map(_stage_job, [(p, nm, maps, n_random, seeds, hh_seeds) for nm in names]))
    # per-run aggregates
    agg = {}
    for spare in (0, 1):
        key = f"spare{spare}"
        for mp in maps:
            vals = [s[key][mp] for s in res["stages"] if mp in s[key]]
            if not vals:
                continue
            cz = [v["cz"] for v in vals]
            d2 = [v["depth2q"] for v in vals]
            ent = {"stages": len(vals), "cz_per_stage_mean": sum(cz) / len(cz), "cz_min": min(cz), "cz_max": max(cz),
                   "depth2q_per_stage_mean": sum(d2) / len(d2),
                   "cz_per_run_2m_stages": sum(cz) / len(cz) * 2 * n, "depth2q_per_run_2m_stages(sum)": sum(d2) / len(d2) * 2 * n,
                   "all_verified": all(v["verify"].get("ok") for v in vals)}
            if p in PKG_MCM:
                k = PKG_MCM[p]
                ent["pkg_mcm_per_run"] = k
                ent["cz_per_run_at_pkg_mcm"] = k * ent["cz_per_stage_mean"]
                ent["depth2q_per_run_at_pkg_mcm"] = k * ent["depth2q_per_stage_mean"]
            agg[f"{key}/{mp}"] = ent
    res["per_run"] = agg
    if p in PKG_CLAIM:
        q, cz, d2, runs = PKG_CLAIM[p]
        res["package_claim"] = {"logical_qubits": q, "cz_per_run": cz, "depth2q_per_run": d2, "runs": runs}
    res["elapsed_s"] = round(time.time() - t0, 1)
    with open(os.path.join(OUT, f"g1_p{p}.json"), "w") as fh:
        json.dump(res, fh, indent=1, default=str)
    return res


if __name__ == "__main__":
    ps = [int(x) for x in sys.argv[1:]] or [7]
    for p in ps:
        # n>=7: fewer random completions / seeds to respect the ~15 min per-computation cap (recorded in settings)
        kw = (dict(n_random=4, seeds=(1,), hh_seeds=(1,), stage_subset=("[2^6]G", "[2^0]G", "[2^6]Q", "[2^0]Q"))
              if p >= 127 else {})
        r = run_curve(p, **kw)
        print(json.dumps(r["per_run"], indent=1))
