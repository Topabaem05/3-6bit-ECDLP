#!/usr/bin/env python3
"""s2_assemble.py - pick the best numerical solution per (m_a, stage, layout, assignment), realise it as native ops,
verify exactly by two code paths, expand to the symmetric assignment, write SPEC section 3 JSON blocks (+ "domain"),
and produce out/table_blocks.json (consumed by s4_report.py).

Verification paths (both on the 2|D_k| domain columns, one global phase):
  (1) r1lib.unitary_of (R1 code) via w1c_lib.verify_domain_block
  (2) qiskit.quantum_info.Operator of the same ops (independent matrix construction)
"""
from __future__ import annotations

import glob
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import w1c_lib as L  # noqa: E402
import nat  # noqa: E402
import s1_search as S  # noqa: E402

BLK = os.path.join(L.HERE, "blocks")
OUTD = os.path.join(L.HERE, "out")
os.makedirs(BLK, exist_ok=True)
GEN = "research/r6_m4_redesign/w1c_reachable/src/s1_search.py + src/inst.cpp (numerical native search) ; src/s2_assemble.py"


def verify_qiskit(ops, st, layout, rq):
    from qiskit.quantum_info import Operator
    U = Operator(L.ops_to_qiskit(ops) if hasattr(L, "ops_to_qiskit") else to_qc(ops)).data
    return L.verify_domain_block(ops, st, layout, rq, U=U)


def to_qc(ops):
    from qiskit import QuantumCircuit
    qc = QuantumCircuit(5)
    for o in ops:
        if o[0] == "rz":
            qc.rz(o[2], o[1])
        elif o[0] == "sx":
            qc.sx(o[1])
        elif o[0] == "x":
            qc.x(o[1])
        else:
            qc.cz(o[1], o[2])
    return qc


def map_ops(ops, perm):
    out = []
    for o in ops:
        if o[0] == "cz":
            out.append(("cz", perm[o[1]], perm[o[2]]))
        elif o[0] == "rz":
            out.append(("rz", perm[o[1]], o[2]))
        else:
            out.append((o[0], perm[o[1]]))
    return out


def candidates(rec):
    out = []
    for r in rec["runs"]:
        for key in ("sol",):
            if r.get(key):
                out.append((r["method"], r[key]))
        for s in r.get("all_sols", []):
            out.append((r["method"], s))
    return out


def lower_bound(rec):
    lb = -1
    for r in rec["runs"]:
        if r["method"].startswith("exhaust"):
            lb = max(lb, r.get("levels_failed_upto", -1))
    return lb + 1  # no solution with <= lb CZ found by exhaustive enumeration


def main():
    rows = []
    for p in sorted(glob.glob(os.path.join(OUTD, "sols", "*.json"))):
        rec = json.load(open(p))
        m, k, layout, rq = rec["m_a"], rec["k"], rec["layout"], rec["register_qubits"]
        st = L.stages(m)[k]
        cols = nat.problem_columns(st, layout, rq)
        cands = candidates(rec)
        # superset stages: (m+j, k+j) has the same constant and a domain containing D_k^(m) -> its blocks are valid here
        for j in (1, 2):
            sup = os.path.join(OUTD, "sols", f"{m + j}_{k + j}_{layout}_{''.join(map(str, rq))}.json")
            if m + j <= 4 and os.path.exists(sup):
                cands += [(f"superset m{m + j}a{k + j}:{meth}", sj) for meth, sj in candidates(json.load(open(sup)))]
        if not cands:
            print("no solution", p)
            continue
        best = None
        for nmin in sorted({c[1]["n"] for c in cands}):
            for meth, sj in cands:
                if sj["n"] != nmin:
                    continue
                sol = S.sol_from_json(sj)
                cols_m = cols
                if meth.startswith("superset"):
                    mm, kk = int(meth[len("superset m")]), int(meth.split("a")[1].split(":")[0])
                    cols_m = nat.problem_columns(L.stages(mm)[kk], layout, rq)
                ops, ver = nat.realise(sol, cols_m, st, layout, rq)
                if not ver["ok"]:
                    print("VERIFY FAIL", p, meth, ver.get("max_abs_dev"))
                    continue
                key = (L.cz_count(ops), L.cz_depth(ops), len(ops))
                if best is None or key < best[0]:
                    best = (key, ops, ver, meth)
            if best is not None:
                break
        if best is None:
            print("no verified solution", p)
            continue
        key, ops, ver, meth = best
        lb = lower_bound(rec)
        for perm in S.AUTOS[layout]:
            rq2 = [perm[q] for q in rq]
            ops2 = map_ops(ops, perm)
            v1 = L.verify_domain_block(ops2, st, layout, rq2)
            v2 = verify_qiskit(ops2, st, layout, rq2)
            assert v1["ok"] and v2["ok"], (p, perm, v1, v2)
            name = f"R_ma{m}_a{k}_{layout}_rq{''.join(map(str, rq2))}.json"
            status = ("min (exhaustive numerical: no solution with fewer CZ)" if lb == key[0]
                      else f"heuristic (exhaustive levels < {lb} empty; best found {key[0]})" if lb > 0
                      else "heuristic (beam + prune)")
            L.write_block_json(os.path.join(BLK, name), ops2, st, layout, rq2,
                               {"max_abs_dev": max(v1["max_abs_dev"], v2["max_abs_dev"]),
                                "global_phase_rad": v1["global_phase_rad"]}, GEN,
                               extra={"verified_paths": {"r1lib.unitary_of": v1["max_abs_dev"],
                                                         "qiskit.Operator": v2["max_abs_dev"]},
                                      "search": {"method": meth, "lower_bound_cz": lb, "status": status,
                                                 "orbit_representative": rq}})
            rows.append({"m_a": m, "stage": st["stage"], "k": k, "layout": layout, "register_qubits": rq2,
                         "cz": key[0], "cz_depth": key[1], "lower_bound_cz": lb, "status": status,
                         "max_abs_dev": max(v1["max_abs_dev"], v2["max_abs_dev"]), "file": f"blocks/{name}",
                         "method": meth})
            if perm == list(range(5)) and rq2 != [perm[q] for q in rq]:
                pass
        print(f"m_a={m} a{k} {layout} rq={rq}: cz={key[0]} depth={key[1]} lb={lb} ({meth})", flush=True)
    # dedupe (identity automorphism image == representative)
    seen = {}
    for r in rows:
        seen[(r["m_a"], r["k"], r["layout"], tuple(r["register_qubits"]))] = r
    rows = sorted(seen.values(), key=lambda r: (r["m_a"], r["k"], r["layout"], r["register_qubits"]))
    json.dump(rows, open(os.path.join(OUTD, "table_blocks.json"), "w"), indent=1)
    print("rows", len(rows))


if __name__ == "__main__":
    main()
