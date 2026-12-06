#!/usr/bin/env python3
"""s7_results.py - collect every W1a number into results.json and markdown tables (out/tables.md)."""
import json, os, sys, glob, statistics

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from w1a_lib import *  # noqa

PY = "/Users/topamini/code/양자연구/.venv/bin/python -I"


def jl(path):
    return [json.loads(l) for l in open(os.path.join(HERE, path))]


def main():
    R = {"track": "R6/W1a", "policy": "L-direct", "date": "2026-12-07",
         "directory": "research/r6_m4_redesign/w1a_direct", "d_used_by_compiler": False}
    # constants and translation tables
    R["constants"] = {f"k{k}": {"point": list(kG(k)), "lex_label": LABEL[kG(k)], "pi_used_labels_0_10": pi_used(kG(k))} for k in range(1, 11)}
    # proved: minimum NCT gate count
    bfs = {d["name"]: d for d in jl("out/bfs_summary_s6e6.jsonl") if d["type"] == "summary"}
    R["proved_min_nct_gate_count"] = {
        "library": "X, CX, CCX on 4 bits (28 gates), unit cost; minimum over the 60 even completions of labels 11..15 "
                   "(odd completions are unreachable with this even library); exact meet-in-the-middle, decides <= 12",
        "per_constant": {n: {"min": d["min"], "hist_over_even_completions": d["hist"]} for n, d in bfs.items()},
        "command": "out/bfs4_dc 6 6 0 0 14 < out/targets.txt > out/bfs_summary_s6e6.jsonl"}
    # weighted fully-controlled
    w = {d["name"]: d for d in jl("out/bfsw_1_6_14_R54E42.jsonl") if d["type"] == "summary"}
    R["fully_controlled_weighted_min"] = {
        "weights": "c-X=1, c-CX=6, c-CCX=14 (all-to-all qiskit CZ of the controlled gate); every gate controlled",
        "decides_up_to": 83,
        "per_constant": {n: ({"exact_min": d["min"]} if d["min_is_exact"] else
                             {"lower_bound": 84, "upper_bound_found": (d["min"] if d["min"] > 0 else None)}) for n, d in w.items()}}
    # conj class minima
    for f, key in (("cand/conj_Ru12_Rc50.jsonl", "conj_class_min_exact_gate_weights"), ("cand/conj_opt_Ru7_Rc26.jsonl", "conj_class_min_optimistic_weights")):
        rows = jl(f)
        tab = [r for r in rows if r["type"] == "tables"][0]
        R[key] = {"tables": tab, "per_constant": {r["name"]: r["min"] for r in rows if r["type"] == "summary"},
                  "meaning": "exact minimum of 2 cu(A) + cc(M) over A with cu(A) <= Ru, M with cc(M) <= Rc, all even completions; "
                             "-1 = no split inside the class"}
    # candidate pools
    R["candidate_pools"] = {}
    for f in sorted(glob.glob(os.path.join(HERE, "out/s2_candidates_summary_*.json"))):
        R["candidate_pools"][os.path.basename(f)] = json.load(open(f))["summary"]
    # lower bound
    lb = json.load(open(os.path.join(HERE, "out/s5_lower_bound.json")))
    R["proved_cz_lower_bound"] = lb
    # assembly
    A = json.load(open(os.path.join(HERE, "out/s4_assemble.json")))
    R["per_constant_best"] = A["per_constant_best"]
    R["common_assignment"] = A["common_assignment"]
    R["method_best_direct"] = A["method_best_direct"]
    R["run_totals"] = A["run_totals"]
    R["package_comparison_d7_44"] = A["package_comparison_d7_44"]
    e2e = json.load(open(os.path.join(HERE, "out/s6_e2e_check.json")))
    R["end_to_end_noiseless_check"] = {"max_tvd": e2e["max_tvd"], "negative_control_tvd": e2e["negative_control_tvd"],
                                       "n_runs": len(e2e["tvd"])}
    R["status_labels"] = {
        "proved": ["min NCT gate counts", "fully-controlled weighted min for k=2,9 (79) and lower bound 84 for the others",
                   "conjugation-class minima (within the stated class only)", "CZ lower bounds from operator Schmidt rank (weak)"],
        "executed_heuristic": ["all lowered CZ counts / CZ depths (not proved minimal)", "run totals"]}
    R["commands"] = [
        f"{PY} s1_targets.py",
        "clang++ -O3 -std=c++17 -o out/bfs4_dc bfs4_dc.cpp && out/bfs4_dc 6 6 0 0 14 < out/targets.txt > out/bfs_summary_s6e6.jsonl",
        "out/bfs4_dc 6 6 0 400 14 < out/targets.txt > cand/bfs_wit_s0_400.jsonl",
        "out/bfs4_dc 6 6 1 300 14 < out/targets.txt > cand/bfs_wit_s1_300.jsonl",
        "clang++ -O3 -std=c++17 -o out/bfs4w bfs4w.cpp && out/bfs4w 1 6 14 54 42 0 0 14 < out/targets.txt > out/bfsw_1_6_14_R54E42.jsonl",
        "clang++ -O3 -std=c++17 -o out/conj4 conj4.cpp && out/conj4 12 50 4 300 14 < out/targets.txt > cand/conj_Ru12_Rc50.jsonl",
        "out/conj4 7 26 3 400 14 1 3 1 3 6 < out/targets.txt > cand/conj_opt_Ru7_Rc26.jsonl",
        f"{PY} s2_candidates.py 1 2 3 4 5 && {PY} s2_candidates.py 6 7 8 9 10",
        f"{PY} s3_lower.py screen 1 2 3 4 5 6 7 8 9 10 && {PY} s3_lower.py refine 1 2 3 4 5 6 7 8 9 10",
        f"{PY} s3b_dproute.py", f"{PY} s3c_mmdrel.py", f"{PY} s3d_dp_more.py",
        f"W1A_KEEP=200 W1A_POOL_PREFIX=poolwide {PY} s2_candidates.py 1 2 3 4 5 && W1A_KEEP=200 W1A_POOL_PREFIX=poolwide {PY} s2_candidates.py 6 7 8 9 10",
        f"W1A_LO=80 W1A_HI=200 W1A_POOL_PREFIX=poolwide W1A_OUT=extra_dp3 {PY} s3d_dp_more.py",
        f"{PY} s4_assemble.py", f"{PY} s0_selftest.py", f"{PY} s5_lower_bound.py", f"{PY} s6_e2e_check.py", f"{PY} s8_independent_check.py", f"{PY} s7_results.py"]
    R["selftest"] = json.load(open(os.path.join(HERE, "out/s0_selftest.json")))
    R["independent_check"] = json.load(open(os.path.join(HERE, "out/s8_independent_check.json")))
    R["independent_check"].pop("rows", None)
    json.dump(R, open(os.path.join(HERE, "results.json"), "w"), indent=1)

    # ---------------- markdown tables
    L = []
    pc = A["per_constant_best"]
    ca = A["common_assignment"]
    mb = A["method_best_direct"]
    lbb = lb["bound"]
    L.append("| k | 점 C=[k]G | 라벨 | 최소 NCT 게이트(증명) | T5 최선 CZ / CZ-깊이 | T5 공통배치 CZ | path5 최선 CZ / 깊이 | path5 공통배치 CZ | CZ 하한(증명) T5 / path5 |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    for k in range(1, 11):
        t, p = pc[f"k{k}|T5"], pc[f"k{k}|path5"]
        L.append(f"| {k} | {tuple(kG(k))} | P{LABEL[kG(k)]} | {bfs[f'k{k}']['min']} | {t['cz']} / {t['cz_depth']} | "
                 f"{ca['T5']['blocks'][f'k{k}']['cz']} | {p['cz']} / {p['cz_depth']} | {ca['path5']['blocks'][f'k{k}']['cz']} | "
                 f"{lbb[f'k{k}']['T5']['cz_lower_bound']} / {lbb[f'k{k}']['path5']['cz_lower_bound']} |")
    L.append("")
    methods = ["A_mmd_full", "A_mmd_rel", "B_exact", "B_exact+dp", "BC_rel", "BC_rel+dp"]
    L.append("| k | 배치 | " + " | ".join(methods) + " |")
    L.append("|---|---|" + "---|" * len(methods))
    for k in range(1, 11):
        for layout in ("T5", "path5"):
            cells = []
            for m in methods:
                v = mb.get(f"k{k}|{layout}|{m}")
                cells.append(str(v["cz"]) if v else "–")
            L.append(f"| {k} | {layout} | " + " | ".join(cells) + " |")
    L.append("")
    T = A["run_totals"]
    for layout in ("T5", "path5"):
        L.append(f"**{layout}** — 런당 CZ 합 (그 런에 가장 좋은 공통 배치 / 전역 공통 배치 {ca[layout]['register_qubits']})")
        L.append("")
        L.append("| (m_a,m_b) | " + " | ".join(f"d={d}" for d in range(1, 11)) + " | 평균 | 최대 |")
        L.append("|---|" + "---|" * 12)
        for (ma, mbb) in [(2, 2), (2, 3), (3, 2), (3, 3), (3, 4), (4, 3), (4, 4)]:
            vals = [T[f"{layout}|{ma},{mbb}|d={d}"] for d in range(1, 11)]
            cells = [f"{v['cz_best_run_assignment']}/{v['cz_common_assignment']}" for v in vals]
            b = [v["cz_best_run_assignment"] for v in vals]
            L.append(f"| ({ma},{mbb}) | " + " | ".join(cells) + f" | {statistics.mean(b):.1f} | {max(b)} |")
        L.append("")
    open(os.path.join(HERE, "out/tables.md"), "w").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
