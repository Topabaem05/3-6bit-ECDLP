#!/usr/bin/env python3
"""s4_assemble.py - assemble the verified lowered blocks (policy L-direct) into SPEC section-3 JSON files and the summary.

* Every lowered result (s3 screen / refine, s3b DP routing, s3c MMD+rel) is a block for one constant [k]G, one layout and
  one register-bit -> qubit assignment.  Its exact inverse (inverse_ops) is a block for [11-k]G = -[k]G with the SAME
  assignment and the same CZ count / CZ depth (c-pi_{-C} = (c-pi_C)^dagger); both directions are used.
* All stages of one run share the register, so ONE assignment must be used for all stages of a run (frames are identity
  in L-direct).  We therefore report (a) the best block per (C, layout) over all assignments and (b) a common-assignment
  block set per layout (assignment minimising the sum over the 10 constants), and per-run totals for the best common
  assignment of that run.
* The compiler selects a block by the public constant POINT ([2^j]G for a-stages, [2^j]Q for b-stages); the key d is
  used below only to tabulate run totals for evaluation (b-stage constant [2^j]Q = [2^j d]G).
Every written block is re-verified exactly (w1a_lib.verify_block)."""
import json, os, sys, glob, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from w1a_lib import *  # noqa

GEN = "research/r6_m4_redesign/w1a_direct/s4_assemble.py (candidates: s2_candidates.py, lowering: s3_lower.py / s3b_dproute.py / s3c_mmdrel.py)"
CONFIGS = [(2, 2), (2, 3), (3, 2), (3, 3), (3, 4), (4, 3), (4, 4)]
PACKAGE_T5 = {8: 330, 4: 302, 2: 259, 1: 327, 6: 265, 3: 336, 7: 266}     # R1 audit of the package QASM (d=7 file)
R3_T5 = {8: 333, 4: 315, 2: 338, 1: 325, 6: 222, 3: 276, 7: 259}          # R3 RESULTS 1.3 (MMD + qiskit, same T5 graph)
R3_ALL2ALL = {8: 214, 4: 188, 2: 212, 1: 203, 6: 132, 3: 159, 7: 171}


def to_ops(lst):
    out = []
    for o in lst:
        if o[0] == "rz":
            out.append(("rz", int(o[1]), float(o[2])))
        elif o[0] == "cz":
            out.append(("cz", int(o[1]), int(o[2])))
        else:
            out.append((o[0], int(o[1])))
    return out


def collect():
    rows = []
    for f in sorted(glob.glob(os.path.join(HERE, "cand/screen_k*.json"))):
        sc = json.load(open(f))
        for r in list(sc["best"].values()) + sc.get("best_assign", []):
            rows.append(dict(r, origin="s3_screen"))
    for f in sorted(glob.glob(os.path.join(HERE, "cand/refine_k*.json"))):
        rows += [dict(r, origin="s3_refine") for r in json.load(open(f))]
    for f in sorted(glob.glob(os.path.join(HERE, "cand/extra_*.json"))):
        rows += [dict(r, origin=os.path.basename(f).split("_k")[0]) for r in json.load(open(f))]
    return [r for r in rows if r.get("ops")]


def better(a, b):
    return b is None or (a["cz"], a["depth"]) < (b["cz"], b["depth"])


def main():
    t0 = time.time()
    rows = collect()
    bestKA = {}      # (k, layout, assign) -> block
    method_best = {}  # (k, layout, method) -> direct result
    for r in rows:
        ops = to_ops(r["ops"])
        a = tuple(r["assign"])
        c = {"cz": cz_count(ops), "depth": cz_depth(ops), "ops": ops, "assign": list(a), "method": r["method"],
             "cid": r["cid"], "origin": r["origin"], "via": "direct"}
        mk = (r["k"], r["layout"], r["method"])
        if better(c, method_best.get(mk)):
            method_best[mk] = c
        for kk, cc in ((r["k"], c), (11 - r["k"], dict(c, ops=None, inv_of=r["k"], via=f"inverse of a block for [{r['k']}]G"))):
            key = (kk, r["layout"], a)
            if better(cc, bestKA.get(key)):
                bestKA[key] = cc
    # materialise inverse ops lazily
    for key, c in bestKA.items():
        if c["ops"] is None:
            src = [r for r in rows if r["k"] == c["inv_of"] and r["layout"] == key[1] and tuple(r["assign"]) == key[2]
                   and r["cid"] == c["cid"] and r["method"] == c["method"]]
            src = min(src, key=lambda r: (cz_count(to_ops(r["ops"])), cz_depth(to_ops(r["ops"]))))
            c["ops"] = inverse_ops(to_ops(src["ops"]))
    os.makedirs(os.path.join(HERE, "blocks"), exist_ok=True)

    def emit(k, layout, c, path, tag):
        ops = simplify_1q(c["ops"])
        ver = verify_block(ops, kG(k), layout, c["assign"])
        assert ver["ok"], (k, layout, ver)
        assert cz_count(ops) == c["cz"], (cz_count(ops), c["cz"])
        note = ("Key-independent block for the public constant point (selected by the point: [2^j]G for a-stages, [2^j]Q for "
                "b-stages). All stages of one run must use the same register_qubits. CZ count is heuristic (not proved minimal).")
        if ver["completion_c0"] != [11, 12, 13, 14, 15]:
            note += (" For c=0 the never-populated labels 11..15 are permuted among themselves (completion_c0), which SPEC section 2 "
                     "allows; used labels 0..10 are exactly the identity for c=0.")
        blk = write_block_json(path, ops, k, layout, c["assign"], ver, GEN, policy="L-direct", stage=None, key_d=None,
                               extra={"method": c["method"], "derived": c["via"], "candidate": c["cid"], "selection": tag,
                                      "notes": note})
        return {"cz": blk["cz"], "cz_depth": blk["cz_depth"], "method": c["method"], "via": c["via"], "max_abs_dev": ver["max_abs_dev"],
                "register_qubits": c["assign"], "file": os.path.relpath(path, HERE)}

    per_const = {}
    for layout in ("T5", "path5"):
        for k in range(1, 11):
            cs = [v for (kk, l, a), v in bestKA.items() if kk == k and l == layout]
            b = min(cs, key=lambda v: (v["cz"], v["depth"]))
            per_const[(k, layout)] = emit(k, layout, b, os.path.join(HERE, "blocks", f"block_k{k}_{layout}.json"), "best over all 24 assignments")
    # common assignment per layout
    common = {}
    for layout in ("T5", "path5"):
        best = None
        for a in assignments(layout):
            vals = [bestKA.get((k, layout, tuple(a))) for k in range(1, 11)]
            if any(v is None for v in vals):
                continue
            tot = sum(v["cz"] for v in vals)
            if best is None or tot < best[0]:
                best = (tot, a)
        a = best[1]
        d = os.path.join(HERE, "blocks", f"common_{layout}")
        os.makedirs(d, exist_ok=True)
        common[layout] = {"register_qubits": a, "sum_cz_all_10_constants": best[0], "blocks": {}}
        for k in range(1, 11):
            common[layout]["blocks"][f"k{k}"] = emit(k, layout, bestKA[(k, layout, tuple(a))], os.path.join(d, f"block_k{k}.json"),
                                                     f"common assignment {a} for all constants ({layout})")
    # run totals
    totals = {}
    for layout in ("T5", "path5"):
        for (ma, mb) in CONFIGS:
            for dkey in range(1, 11):
                ka = [pow(2, ma - 1 - i, 11) for i in range(ma)]
                kb = [(pow(2, mb - 1 - i, 11) * dkey) % 11 for i in range(mb)]
                best = None
                for a in assignments(layout):
                    vals = [bestKA.get((k, layout, tuple(a))) for k in ka + kb]
                    if any(v is None for v in vals):
                        continue
                    tot = (sum(v["cz"] for v in vals), sum(v["depth"] for v in vals))
                    if best is None or tot < best[0]:
                        best = (tot, a)
                ca = common[layout]["register_qubits"]
                cv = [bestKA[(k, layout, tuple(ca))] for k in ka + kb]
                totals[f"{layout}|{ma},{mb}|d={dkey}"] = {
                    "layout": layout, "m_a": ma, "m_b": mb, "d": dkey, "a_consts_k": ka, "b_consts_k": kb,
                    "cz_best_run_assignment": best[0][0], "cz_depth_sum_best_run_assignment": best[0][1], "run_assignment": best[1],
                    "cz_common_assignment": sum(v["cz"] for v in cv), "cz_depth_sum_common_assignment": sum(v["depth"] for v in cv),
                    "cz_sum_of_per_constant_best_(not_realisable_if_assignments_differ)": sum(per_const[(k, layout)]["cz"] for k in ka + kb)}
    pk_stages = [8, 4, 2, 1, 1, 6, 3, 7]
    cmp_ = {"stages_k": pk_stages, "package_T5": [PACKAGE_T5[k] for k in pk_stages], "R3_T5": [R3_T5[k] for k in pk_stages],
            "R3_all2all_spare0": [R3_ALL2ALL[k] for k in pk_stages],
            "W1a_T5_per_constant_best": [per_const[(k, "T5")]["cz"] for k in pk_stages],
            "W1a_T5_common_assignment": [common["T5"]["blocks"][f"k{k}"]["cz"] for k in pk_stages],
            "W1a_path5_common_assignment": [common["path5"]["blocks"][f"k{k}"]["cz"] for k in pk_stages],
            "W1a_T5_run_d7_44_best_run_assignment": totals["T5|4,4|d=7"]["cz_best_run_assignment"]}
    for kk in list(cmp_):
        if isinstance(cmp_[kk], list) and kk != "stages_k":
            cmp_[kk + "_total"] = sum(cmp_[kk])
    mb = {}
    for (k, layout, m), v in sorted(method_best.items()):
        mb[f"k{k}|{layout}|{m}"] = {"cz": v["cz"], "depth": v["depth"], "cid": v["cid"], "assign": v["assign"]}
    out = {"policy": "L-direct",
           "per_constant_best": {f"k{k}|{layout}": v for (k, layout), v in sorted(per_const.items())},
           "common_assignment": common, "method_best_direct": mb, "run_totals": totals, "package_comparison_d7_44": cmp_,
           "n_rows": len(rows), "sec": time.time() - t0}
    json.dump(out, open(os.path.join(HERE, "out/s4_assemble.json"), "w"), indent=1)
    for layout in ("T5", "path5"):
        print(layout, "per-constant best", [(k, per_const[(k, layout)]["cz"], per_const[(k, layout)]["cz_depth"]) for k in range(1, 11)])
        print(layout, "common", common[layout]["register_qubits"], [(k, common[layout]["blocks"][f"k{k}"]["cz"]) for k in range(1, 11)],
              common[layout]["sum_cz_all_10_constants"])
    print(json.dumps({k: v for k, v in cmp_.items() if k.endswith("total") or k.startswith("W1a_T5_run")}))


if __name__ == "__main__":
    main()
