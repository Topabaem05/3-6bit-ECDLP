"""V-synth step 9: collect results.json from out/*.json (no hand-typed numbers for the checks)."""
import json, os
H = os.path.dirname(os.path.abspath(__file__))
O = lambda f: json.load(open(os.path.join(H, "out", f)))
b = O("blocks_check.json"); q = O("qcec_check.json"); n = O("negative_controls.json"); sen = O("sensitivity.json")
rt = O("run_totals.json"); osr = O("osr_bound.json"); w4 = O("w4_check.json"); q4 = O("qcec_w4.json"); e2e = O("e2e_w4.json")
nct = [json.loads(l) for l in open(os.path.join(H, "out", "nct_bfs.jsonl"))]
res = {
    "track": "R6 M4 redesign", "role": "V-synth (adversarial verifier of synthesized stage blocks)", "date": "2026-12-07",
    "milestone_criteria": {
        "A": {"verdict": "PASS (conditional) for L-direct, L-conj, H-direct, H-conj; L-merged excluded (structure-exposing)",
              "basis": "static audit of W1a/W1b/W1c/W4 compile code; blocks are functions of the public stage point only; "
                       "W4 compile_stage_blocks receives Q as a point, derives [2^j]Q by doubling and looks blocks up by point; "
                       "d appears only in evaluation harnesses (Q=[d]G, ideal distribution, run tables) and in L-merged loading",
              "condition": "point-keyed lookup into a library precomputed over all 10 points (memoised synthesis, SPEC s1 note); "
                           "campaign artefacts must not carry d (file names *_d7*, key_d_for_evaluation_only, [k]G names)"},
        "B": {"verdict": "PASS for every block produced so far and every stage block inside the 178 W4 circuits",
              "paths": ["own einsum unitary builder + SPEC s2/s8 check (vs_lib.py)",
                        "mqt.qcec 3.12 construction AND alternating checkers vs own MCX reference circuits"]},
    },
    "block_checks_own_builder": b["summary"],
    "w1a_common_register_qubits": {"T5": b["w1a_common_T5_register_qubits"], "path5": b["w1a_common_path5_register_qubits"]},
    "qcec": {"counts": q["counts"], "not_equivalent_or_unknown": q["not_equivalent_or_unknown"],
             "reference_selftest_max_dev": q["selftest_perm_circuit_max_dev"],
             "caveat": "qcec simulation checker ignores ancillary declarations and raced to false not_equivalent for 213 "
                       "domain-exact R-blocks; only construction+alternating checkers are used"},
    "negative_controls": {"rows": len(n["rows"]), "all_as_expected": n["all_as_expected"]},
    "sensitivity_relative_phase": sen,
    "w4": {"summary": w4["summary"], "qcec": q4["counts"], "qcec_bad": q4["bad"],
           "own_e2e_simulation": {"circuits": e2e["n"], "max_tvd": e2e["max_tvd"],
                                  "negative_control_tvd": e2e.get("negative_control_H-direct_T5_m44_d7_vs_ideal_d8_tvd")},
           "lib_w1a_cache_sha256_16": w4.get("lib_w1a_cache_sha256_16")},
    "run_totals_recomputed": {k: v for k, v in rt.items() if k.startswith("W1") and "runs" in v},
    "w1a_best_run_assignment_unbacked_by_w1a_files": rt["W1a_best_run_assignment_unbacked_by_files"],
    "minimality_claims": [
        {"claim": "W1a F1: 4-bit NCT (X,CX,CCX unit cost) minimum 12 (k=1,3,8,10) / 11 (others)", "producer": "proved",
         "v_synth": "reproduced", "evidence": {"bfs_layers": nct[0]["sizes"], "targets": nct[1:]},
         "scope": "gate-count model only; says nothing about CZ minimality"},
        {"claim": "W1a F8: CZ lower bound sum_e ceil(log2 OSR_e): T5 9-10, path5 10-12", "producer": "proved",
         "v_synth": "reproduced (independent computation, all 10 constants)", "evidence": osr["bound"]},
        {"claim": "W1a F2: weighted full-control min (79 / >=84) and conjugate-split class minima", "producer": "proved (model/class)",
         "v_synth": "not reproduced; keep as model/class-restricted, irrelevant to native CZ"},
        {"claim": "W1b F1: minimal controlled 11-cycle inner core T5 33 / path5 40 / logical 25; 8-stage model bound 264",
         "producer": "proved-model", "v_synth": "not reproduced; upper bounds 33 (T5) and 39 (path5) confirmed as verified "
         "native stage blocks; NOT a native lower bound (path5 core already 38-39 natively)"},
        {"claim": "W1b F2: line CCZ 8 (perm 7, triangle 6) in CNOT+phase class; long-range CX 4/8/12 in CNOT-only class",
         "producer": "proved", "v_synth": "reproduced within the stated classes", "evidence": [O("ccz_phasepoly.json"), O("longrange_cx.json")]},
        {"claim": "W1b F8: F13^-1 minimum cost 31 (X=0, CX=1, CCX=6)", "producer": "proved-model",
         "v_synth": "partially: witness (4 CCX + 7 CX = 31) verified; lower bound not reproduced", "evidence": O("f13_witness.json")},
        {"claim": "W1b: R* = 30 (T5) / 35 (path5) exact in model; sigma/tau lower bounds", "producer": "exact-in-model",
         "v_synth": "not reproduced (model-restricted)"},
        {"claim": "W1c: a0 = 2 CZ minimal", "producer": "proved (exhaustive)",
         "v_synth": "reproduced for the 84 two-CZ a0 blocks by a rigorous cut (Steiner/OSR) bound; the 60 a0 blocks with 4 or 6 CZ "
                    "have rigorous bound 3 or 4 -> numerical evidence only (downgrade the 'for all' wording)"},
        {"claim": "W1c: 30 a1 blocks 'exhaustive numerical min'", "producer": "numerical (stated)",
         "v_synth": "numerical evidence only; rigorous bound 3-4 vs 7-9 CZ", "evidence": O("w1c_bounds.json")["summary"]},
    ],
    "audit": {
        "W1a": "blocks synthesized from pi_C of the point [k]G (enumeration of all 10 points); own e2e assembler picks blocks by point "
               "and gets [2^j]Q by doubling; dkey only in s4_assemble run tables (evaluation)",
        "W1b_Lconj": "sigma_C from multiples of C only (log_table(C)); compile_lconj_run looks blocks up by point",
        "W1b_Lmerged": "frames from multiples of each stage constant; transition = relabel_table(frame_out_a, frame_in_b) = F_b^-1 o F_a "
                       "from separate G- and Q-orbits; no log_G(Q); r_b chosen from tables (stored per d); b-stage JSON carries key_d; "
                       "d readable from the circuit (disclosed)",
        "W1c": "stages() from G only; no Q, no d",
        "W4": "compile_stage_blocks uses stage_constants (doubling) + point-keyed libraries; build() forms Q=[d]G as evaluation harness; "
              "L-merged loaded by d (disclosed lower bound); point_name_G defined but unused",
        "transpile": "every qiskit transpile call in W1a/W1b passes qubits_initially_zero=False",
    },
    "commands": [
        "cd /Users/topamini/code/양자연구/research/r6_m4_redesign/verification/v_synth; PY='/Users/topamini/code/양자연구/.venv/bin/python -I'",
        "$PY s1_check_blocks.py", "$PY s2_qcec.py", "$PY s3_negative_controls.py", "$PY s3b_sensitivity.py",
        "$PY s4_run_totals.py", "$PY s5a_osr_bound.py",
        "clang++ -O3 -std=c++17 -mcpu=native -o out/s5b_nct_bfs s5b_nct_bfs.cpp && ./out/s5b_nct_bfs < out/nct_targets.txt > out/nct_bfs.jsonl",
        "$PY s5c_nct_witness.py", "$PY s5d_ccz_phasepoly.py", "$PY s5e_longrange_cx.py", "$PY s5f_f13_witness.py",
        "$PY s5g_w1c_bounds.py", "$PY s6_check_w4.py", "$PY s7_qcec_w4.py", "$PY s8_e2e_w4.py", "$PY s9_results.py"],
}
json.dump(res, open(os.path.join(H, "results.json"), "w"), indent=1, default=str)
print("results.json written")
