#!/usr/bin/env python3
"""Collect every out/*.json produced by the R4 scripts into results.json (machine-readable summary + raw data).
Run AFTER the individual scripts:  .venv/bin/python -I assemble_results.py
"""
from __future__ import annotations

import json
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE / "out"


def load(name):
    p = OUT / name
    if not p.exists():
        return None
    txt = p.read_text()
    try:
        return json.loads(txt)
    except json.JSONDecodeError:
        return {"unparsed": txt[:2000]}


def main():
    raw = {p.name: load(p.name) for p in sorted(OUT.glob("*.json"))}
    m1, rt, ccx, cz11 = raw.get("m1_adder.json"), raw.get("m1_routing.json"), raw.get("m3_ccx_bounds.json"), raw.get("cz_cost_f11.json")
    bfs5, bfs13 = raw.get("bfs_S5E5.json"), raw.get("bfs_S6E6X1_p13.json")
    m6, cur, tau, cat = raw.get("m6_f127.json"), raw.get("curves.json"), raw.get("tau_cert.json"), raw.get("catalogue.json")
    czsat13 = {k: v for k, v in raw.items() if k.startswith("czsat_p13")}
    satsyn = {k: v for k, v in raw.items() if k.startswith("sat_synth")}

    def czres(k, c):
        r = raw.get(f"czsat_p13_k{k}_c{c}.json")
        return r["result"] if r else "not_run"

    summary = {
        "M1": {
            "gate_counts": m1["gate_counts"], "logical_cz": m1["logical_cz_CX1_MARG3_PERES5"],
            "real_margolus_matching_pillar_model": m1["barenco_variants_exactly_equal_pillar_model"],
            "qiskit_RCCX_matches_pillar_model": m1["margolus_variants"]["qiskit_RCCX(c2,c1->t)"]["equals_pillar_model_exactly"],
            "adder_ok_with_real_margolus": m1["full_adder_256x256"]["barenco_first=c1_signs=++--"],
            "adder_ok_with_qiskit_RCCX": m1["full_adder_256x256"]["qiskit_RCCX(c2,c1->t)"],
            "peres_min_cz": 5, "peres_numeric_evidence": raw.get("peres_cz_numeric.json"),
            "b7_rows_q7_dirty": m1["precondition_noncanonical"]["b7_rows_with_q7_1"],
            "routing_estimate": {k: rt[k] for k in ("all_to_all", "heavy_hex_d3", "line_8")} if rt else None,
        },
        "M3_modadder_construction": raw.get("m3_modadder.json"),
        "M3_inverters": {
            "parity": ccx["parity"] if ccx else None,
            "anf_rank": ccx["anf_rank"] if ccx else None,
            "anf_lemma_random_test": ccx["anf_rank_lemma_random_test"] if ccx else None,
            "sat_ccx": ccx["sat_ccx"] if ccx else None,
            "circuits": ccx["circuits"] if ccx else None,
            "F11_min_total_gates_bfs": bfs5["queries"][0]["min_over_completions"] if bfs5 else None,
            "F11_distance_hist_bfs_S6E6": (raw.get("bfs_S6E6_p11.json") or {}).get("queries", [{}])[0].get("hist"),
            "F13_min_total_gates_bfs": bfs13["queries"][0]["min_over_completions"] if bfs13 else None,
            "F13_bfs_hist": bfs13["queries"][0]["hist"] if bfs13 else None,
            "sat_synthesis": satsyn,
            "F11_cz_cost_enumeration": cz11,
            "F13_cz_cost_sat": {f"k{k}_c{c}": czres(k, c) for k, c in [(5, 0), (5, 1)] + [(4, c) for c in range(9)]},
        },
        "M6": {k: m6[k] for k in ("n_square", "n_multiply", "x^125_is_inverse_all_126_nonzero_and_0->0",
                                   "optimal_addition_chain_length_125", "doubling_is_rotl7_on_all_128_bitstrings",
                                   "power_maps", "pebble_pareto_frontier")} if m6 else None,
        "curves": cur,
        "tau_cert": tau,
        "catalogue": cat,
    }
    s13 = raw.get("sat_synth_p13_n11.json") or {}
    par = raw.get("sat_synth_p13_n16_nop_maxccx4.json") or {}
    findings = [
        {"id": "R4-1", "claim": "M1 61 logical CZ", "verdict": "confirmed", "evidence": "a,b",
         "numbers": f"CX20+3*MARG12+5*PERES1={summary['M1']['logical_cz']}"},
        {"id": "R4-2", "claim": "MARG phase model / phase cancellation with real gates", "verdict": "confirmed",
         "evidence": "a", "numbers": "real Barenco Ry(pi/4) 3-CX form equals model exactly; 256x256 adder 49/49, anc 00, 0 rad; also with qiskit RCCX"},
        {"id": "R4-3", "claim": "Peres 5-CZ", "verdict": "confirmed (method absent)", "evidence": "b,a",
         "numbers": "5-CNOT decomposition err 3.5e-16; >=5 via Shende-Markov reduction"},
        {"id": "R4-4", "claim": "M1 137 phys CZ / 114 depth", "verdict": "unsupported (plausible)", "evidence": "c",
         "numbers": json.dumps(summary["M1"]["routing_estimate"])},
        {"id": "R4-5", "claim": "F11^-1 >= 3 CCX", "verdict": "confirmed", "evidence": "a,b",
         "numbers": "ANF min rank 3 over 120 completions; affine-layer SAT k=2 UNSAT (CaDiCaL, z3)"},
        {"id": "R4-6", "claim": "F11^-1 12G minimal", "verdict": "refuted (gate count) / confirmed (CZ cost)", "evidence": "a",
         "numbers": f"min gates {summary['M3_inverters']['F11_min_total_gates_bfs']} (BFS; SAT n=9 UNSAT, n=10 SAT); min CZ-cost 21"},
        {"id": "R4-7", "claim": "F13^-1 16G total-gate minimum", "verdict": "refuted", "evidence": "a",
         "numbers": f"min gates {summary['M3_inverters']['F13_min_total_gates_bfs']} (BFS hist {summary['M3_inverters']['F13_bfs_hist']}); SAT n<=10 UNSAT; n=11 {s13.get('result')}"},
        {"id": "R4-8", "claim": "F13^-1 min 4 CCX; 4-CCX 17G Pareto (32 CZ)", "verdict": "partially confirmed: 4 CCX (28 T) optimal; CZ-cost proved in [28,32]; Pareto (<=16 gates with <=4 CCX) inconclusive at 900 s", "evidence": "a,b",
         "numbers": f"ANF rank 4 on all completions; CZ-cost SAT {summary['M3_inverters']['F13_cz_cost_sat']}; Pareto <=16 gates with <=4 CCX: {par.get('result')}"},
        {"id": "R4-9", "claim": "M3 10Q adders 59G/129CZ, 65G/153CZ", "verdict": "unsupported", "evidence": "a,c",
         "numbers": "own verified construction 70G/271CZ (p=11), 71G/285CZ (p=13)"},
        {"id": "R4-10", "claim": "F127 squaring = free bit rotation", "verdict": "refuted", "evidence": "a,b",
         "numbers": "squaring image size 64 (2:1); 0/5040 bit permutations; doubling is rotation"},
        {"id": "R4-11", "claim": "Fermat chain 3 mul + 6 sq, x^125=x^-1", "verdict": "confirmed; new: reversible cost 17-25 mults, 42-70 register qubits",
         "evidence": "a,b", "numbers": json.dumps(summary["M6"]["pebble_pareto_frontier"]) if summary["M6"] else None},
        {"id": "R4-12", "claim": "M2/M4 d*=7, Q=(5,6)", "verdict": "inconsistent", "evidence": "a", "numbers": "[7]G=(3,2), (5,6)=[8]G"},
        {"id": "R4-13", "claim": "tau_cert values / Sanov-Wilks / P_FP<1e-6", "verdict": "values confirmed; name wrong; guarantee only vs uniform noise",
         "evidence": "a,b", "numbers": "all 8 values match; register swap certifies wrong key 100% in MC"},
        {"id": "R4-14", "claim": "internal consistency", "verdict": "many inconsistencies", "evidence": "a",
         "numbers": "QASM 2412 CZ / depth 2317 vs 145/88; pillars import no z3/cadical/mqt/qiskit; HTML code differs"},
    ]
    res = {"track": "R4 sub-block mathematics and internal consistency", "date": "2026-12-06",
           "findings": findings, "summary": summary, "raw_files": sorted(raw)}
    (HERE / "results.json").write_text(json.dumps(res, indent=1, ensure_ascii=False, default=str))
    print("wrote results.json with", len(raw), "raw files")


if __name__ == "__main__":
    main()
