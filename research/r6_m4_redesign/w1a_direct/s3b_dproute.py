#!/usr/bin/env python3
"""s3b_dproute.py - alternative lowering of the same candidates with the exact-DP SWAP router (dproute.py)
instead of qiskit's Sabre routing.  For each constant k, the N candidates screened by s3_lower.py are lowered
all-to-all once (qiskit opt 3, 3 seeds, qubits_initially_zero=False), then DP-routed for every one of the 24
register assignments on T5 and path5, re-optimised routing-free and verified exactly.
Output: cand/extra_dp_k{k}.json (best per (layout, candidate)), consumed by s4_assemble.py.
Usage: s3b_dproute.py [k ...]"""
import json, os, sys, time
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from w1a_lib import *          # noqa
import s3_lower as S3          # noqa
import dproute as DP           # noqa

N = 40


def job(args):
    k, cid, method, spec = args
    from qiskit import transpile
    qc = S3.build_qc(spec)
    C = kG(k)
    logicals = []
    for s in (1, 2, 3):
        tq = transpile(qc, basis_gates=BASIS, optimization_level=3, seed_transpiler=s, qubits_initially_zero=False)
        lay = tq.layout
        if lay is not None and (list(lay.initial_index_layout()) != list(range(5)) or list(lay.final_index_layout()) != list(range(5))):
            continue
        logicals.append(ops_from_qiskit(tq))
    out = []
    for layout in ("T5", "path5"):
        cm = coupling_map(layout)
        for a in assignments(layout):
            best = None
            start = list(a) + [LAYOUTS[layout]["control"]]
            for ops in logicals:
                qc_phys, dpc = DP.route(ops, layout, start, w_swap=3.0)
                tq2 = transpile(qc_phys, basis_gates=BASIS, coupling_map=cm, optimization_level=3, seed_transpiler=1,
                                initial_layout=list(range(5)), routing_method="none", qubits_initially_zero=False)
                f2 = tq2.layout.final_index_layout() if tq2.layout is not None else list(range(5))
                if list(f2) != list(range(5)):
                    continue
                o2 = ops_from_qiskit(tq2)
                key = (cz_count(o2), cz_depth(o2))
                if best is not None and key >= best[0]:
                    continue
                v = verify_block(o2, C, layout, a)
                if v["ok"]:
                    best = (key, o2, list(a), dpc, v["max_abs_dev"])
            if best:
                out.append({"k": k, "layout": layout, "cid": cid, "method": method + "+dp", "assign": best[2], "cz": best[0][0],
                            "depth": best[0][1], "dp_cost": best[3], "dev": best[4], "ops": best[1]})
    return out


def main():
    ks = [int(a) for a in sys.argv[1:]] or list(range(1, 11))
    t0 = time.time()
    jobs = []
    for k in ks:
        sc = json.load(open(os.path.join(HERE, f"cand/screen_k{k}.json")))
        for cid, d in sc["specs"].items():
            if cid.startswith("rel") and int(cid[3:]) >= N:
                continue
            jobs.append((k, cid, d["method"], d["spec"]))
    print("jobs", len(jobs), flush=True)
    res = {k: [] for k in ks}
    with Pool(14) as P:
        for i, out in enumerate(P.imap_unordered(job, jobs, chunksize=1)):
            for r in out:
                res[r["k"]].append(r)
            if i % 50 == 0:
                print(i, round(time.time() - t0), flush=True)
    for k in ks:
        # keep the best per (layout, assignment) and the best per (layout, candidate)
        keep = {}
        for r in res[k]:
            for key in (("A", r["layout"], tuple(r["assign"])), ("C", r["layout"], r["cid"])):
                if key not in keep or (r["cz"], r["depth"]) < (keep[key]["cz"], keep[key]["depth"]):
                    keep[key] = r
        uniq = {id(v): v for v in keep.values()}
        json.dump(list(uniq.values()), open(os.path.join(HERE, f"cand/extra_dp_k{k}.json"), "w"))
        for layout in ("T5", "path5"):
            L = sorted([r for r in res[k] if r["layout"] == layout], key=lambda r: (r["cz"], r["depth"]))
            print(k, layout, [(r["cid"], r["cz"], r["depth"]) for r in L[:4]], flush=True)
    print("sec", round(time.time() - t0), flush=True)


if __name__ == "__main__":
    main()
