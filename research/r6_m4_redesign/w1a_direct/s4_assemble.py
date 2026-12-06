#!/usr/bin/env python3
"""s4_assemble.py - pick the best verified block per (constant [k]G, layout), use the inverse symmetry
c-pi_{-C} = (c-pi_C)^dagger (same CZ count/depth), re-verify exactly, write SPEC section 3 block JSONs and the summary
(per-constant table, per-(m_a, m_b) and per-key run totals, comparison with the package QASM and R3).
Policy: L-direct.  The compiler maps a stage constant (a public point) to its block by the POINT; the key d is used here
only to tabulate run totals for the evaluation (b-stage constants [2^j]Q = [2^j d]G), never by the compiler."""
import json, os, sys, glob, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from w1a_lib import *  # noqa

GEN = os.path.join(HERE, "s3_lower.py")
CONFIGS = [(2, 2), (2, 3), (3, 2), (3, 3), (3, 4), (4, 3), (4, 4)]
# package QASM (R1 audit, T5): per-stage CZ of the d=7 file, by constant k ([8]G,[4]G,[2]G,[1]G,[8]Q=[1]G,[4]Q=[6]G,[2]Q=[3]G,[1]Q=[7]G)
PACKAGE_T5 = {8: 330, 4: 302, 2: 259, 1: 327, 6: 265, 3: 336, 7: 266}
# R3 lookup oracles on the same T5 graph (R3 RESULTS 1.3, MMD + qiskit)
R3_T5 = {8: 333, 4: 315, 2: 338, 1: 325, 6: 222, 3: 276, 7: 259}
R3_ALL2ALL = {8: 214, 4: 188, 2: 212, 1: 203, 6: 132, 3: 159, 7: 171}


def collect():
    """all verified lowered results: (k, layout) -> list of dict(cz, depth, ops, assign, method, cid, origin)"""
    res = {}
    for f in sorted(glob.glob(os.path.join(HERE, "cand/screen_k*.json"))):
        sc = json.load(open(f))
        for key, r in sc["best"].items():
            res.setdefault((r["k"], r["layout"]), []).append(dict(r, origin="screen"))
    for f in sorted(glob.glob(os.path.join(HERE, "cand/refine_k*.json"))):
        for r in json.load(open(f)):
            res.setdefault((r["k"], r["layout"]), []).append(dict(r, origin="refine"))
    for f in sorted(glob.glob(os.path.join(HERE, "cand/extra_*.json"))):
        for r in json.load(open(f)):
            res.setdefault((r["k"], r["layout"]), []).append(dict(r, origin=os.path.basename(f)))
    return res


def to_ops(lst):
    return [tuple(o) if o[0] != "rz" else ("rz", int(o[1]), float(o[2])) for o in lst]


def main():
    t0 = time.time()
    res = collect()
    best = {}
    method_best = {}
    for (k, layout), L in res.items():
        for r in L:
            ops = to_ops(r["ops"])
            cand = {"cz": cz_count(ops), "depth": cz_depth(ops), "ops": ops, "assign": r["assign"], "method": r["method"],
                    "cid": r["cid"], "origin": r["origin"], "via": "direct"}
            mk = (k, layout, r["method"])
            if mk not in method_best or (cand["cz"], cand["depth"]) < (method_best[mk]["cz"], method_best[mk]["depth"]):
                method_best[mk] = cand
            for kk, c2 in ((k, cand), ((11 - k), dict(cand, ops=inverse_ops(ops), via=f"inverse of block for [{k}]G"))):
                key = (kk, layout)
                if key not in best or (c2["cz"], c2["depth"]) < (best[key]["cz"], best[key]["depth"]):
                    best[key] = c2
    os.makedirs(os.path.join(HERE, "blocks"), exist_ok=True)
    table = {}
    for (k, layout), b in sorted(best.items()):
        ops = simplify_1q(b["ops"])
        ver = verify_block(ops, kG(k), layout, b["assign"])
        assert ver["ok"], (k, layout, ver)
        assert cz_count(ops) == b["cz"]
        path = os.path.join(HERE, "blocks", f"block_k{k}_{layout}.json")
        blk = write_block_json(path, ops, k, layout, b["assign"], ver, GEN, policy="L-direct", stage=None, key_d=None,
                               extra={"method": b["method"], "derived": b["via"], "candidate": b["cid"],
                                      "notes": "key-independent block for the public constant point; the compiler selects it by the point "
                                               "([2^j]G for a-stages, [2^j]Q for b-stages). CZ count is heuristic (not proved minimal)."})
        table[(k, layout)] = {"cz": blk["cz"], "cz_depth": blk["cz_depth"], "method": b["method"], "via": b["via"],
                              "max_abs_dev": ver["max_abs_dev"], "register_qubits": b["assign"], "file": os.path.relpath(path, HERE)}
    # run totals
    totals = {}
    for layout in ("T5", "path5"):
        for (ma, mb) in CONFIGS:
            for d in range(1, 11):
                ka = [pow(2, ma - 1 - i, 11) for i in range(ma)]
                kb = [(pow(2, mb - 1 - i, 11) * d) % 11 for i in range(mb)]
                cz = sum(table[(k, layout)]["cz"] for k in ka + kb)
                dep = sum(table[(k, layout)]["cz_depth"] for k in ka + kb)
                totals[f"{layout}|{ma},{mb}|d={d}"] = {"layout": layout, "m_a": ma, "m_b": mb, "d": d, "a_consts_k": ka,
                                                      "b_consts_k": kb, "cz": cz, "cz_depth_sum": dep}
    # package / R3 comparison for the d=7, (4,4) T5 run
    pk_stages = [8, 4, 2, 1, 1, 6, 3, 7]
    cmp_ = {"stages_k": pk_stages,
            "package_T5": [PACKAGE_T5[k] for k in pk_stages], "R3_T5": [R3_T5[k] for k in pk_stages],
            "R3_all2all_spare0": [R3_ALL2ALL[k] for k in pk_stages],
            "W1a_T5": [table[(k, "T5")]["cz"] for k in pk_stages], "W1a_path5": [table[(k, "path5")]["cz"] for k in pk_stages]}
    for kk in list(cmp_):
        if kk != "stages_k":
            cmp_[kk + "_total"] = sum(cmp_[kk])
    mb = {f"k{k}|{layout}|{m}": {"cz": v["cz"], "depth": v["depth"], "cid": v["cid"]} for (k, layout, m), v in sorted(method_best.items())}
    out = {"policy": "L-direct", "per_constant": {f"k{k}|{layout}": v for (k, layout), v in sorted(table.items())},
           "method_best_direct": mb, "run_totals": totals, "package_comparison_d7_44": cmp_, "sec": time.time() - t0}
    json.dump(out, open(os.path.join(HERE, "out/s4_assemble.json"), "w"), indent=1)
    for layout in ("T5", "path5"):
        print(layout, [(k, table[(k, layout)]["cz"], table[(k, layout)]["cz_depth"]) for k in range(1, 11)])
    print(json.dumps({k: v for k, v in cmp_.items() if k.endswith("total")}))


if __name__ == "__main__":
    main()
