"""s8_results.py -- results.json from out/*.json (no new computation).
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s8_results.py
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import w6lib as L  # noqa: E402


def j(name):
    return json.load(open(os.path.join(HERE, "out", name)))


def main():
    s1 = j("s1_deliver.json")
    s2 = j("s2_blocks.json")["summary"]
    s3 = j("s3_noiseless.json")["summary"]
    s4 = j("s4_laws.json")["summary"]
    s5 = j("s5_aer.json")
    a = j("a_trace.json")["summary"]
    s7 = j("s7_resources.json")
    val = s5["validation"]
    res = dict(
        track="R6 / W6b", date="2026-12-07", directory="research/r6_m4_redesign/w6_ldirect",
        design=dict(policy="L-direct", layout="T5", ma=4, mb=4, blocks="W1a full-domain (all 32 basis states)",
                    register_assignment_rule="argmin (total CZ, total CZ depth) over 24 assignments, tie -> assignment "
                                             "tuple (W4 rule, public function of the 8 stage tables)"),
        compiler=dict(file="compile_strict.py", sha256=s1["compiler_sha256"], library="lib/lib_ldirect_T5_by_table.json",
                      library_sha256=s1["library_sha256"], library_blocks=240, library_tables=10),
        delivery=dict(files=12, targets=10, kats=2, kat_keys=[3, 2], ids_targets="L01..L10", ids_kats="LK1, LK2",
                      identical_to_W4_L_direct_ops=s1["all_identical_to_w4"],
                      identical_to_W4_assignment=s1["all_assignment_identical_to_w4"],
                      roundtrip_ok=s1["all_roundtrip"], leak_scan_hits=s1["any_leak"],
                      kat_ops_equal_to_target_of_same_key=s1["kat_ops_equal_to_target_of_same_key"]),
        criterion_A=a,
        criterion_B=s2,
        criterion_C=s3,
        exact_laws=dict(n=s4["n_laws"], settings=s4["settings"], max_diff_vs_W4=s4["max_diff_vs_W4_identical_ops"],
                        max_diff_vs_vlib_dm=s4["max_diff_vs_vlib_dm"], targets_by_setting=s4["targets_by_setting"]),
        criterion_G_input=dict(validation=dict(
            timing=val["timing_probe"],
            semantics_e_ro_0_3={k: v for k, v in val["v1_semantics_e_ro_0.3"].items() if k != "exact_law_nonzero"},
            one_file_per_shot_vs_anc={k: ({kk: vv for kk, vv in v.items() if kk not in (
                "eta_hat_true_aer", "eta_star_true_dmsim", "ruleS_g_margin_aer", "ruleS_g_margin_dmsim")}
                if isinstance(v, dict) else v) for k, v in val["v2_one_file_K-median"].items() if k != "id"}),
            summary=s5["summary"]),
        resources=s7["ranges"],
        findings=[
            "Aer shot branching + NoiseModel ReadoutError does not apply the assignment error to the bit that drives "
            "the conditional reset (3-measurement test at e_ro = 0.3: TVD 0.205, max z 299 vs exact). The ancilla "
            "assignment-error construction ('anc') is exact with and without branching and agrees with V-eval's "
            "per-shot pipeline on a delivered file (two-sample p = 0.25).",
            "Rule S g statistic is not background-neutral: E_U[g_j] = 0.1098 for j in {1,10}, 0.0967/0.0984 otherwise. "
            "All 10 keys are in SPEC 9 class (ii) for K-median, K-layered, K-good, K-slow, K-mcm3, K-mcm5, x1.5; "
            "for x2 and x2.5 the g-margin is negative for the 8 keys other than 1 and 10 (outside class (ii)).",
            "compile_strict reproduces W4's L-direct/T5/(4,4) ops and register assignment bit-for-bit for all 12 inputs.",
        ],
        not_verified=[
            "P(certified) under rule S or rule R on Aer data for this design (other roles: D/F/G decoders)",
            "hardware behaviour: crosstalk, leakage, coherent errors, drift, Stark phases, DD (not modelled)",
            "minimality of any CZ count; the library is W1a's heuristic best per (table, assignment)",
            "Aer per-shot mode was run on one file only (120,000 shots); the 1e6/1e7-shot tables use the ancilla "
            "assignment-error construction with shot branching",
        ],
    )
    L.dumpj(res, os.path.join(HERE, "results.json"))
    print("results.json written")


if __name__ == "__main__":
    main()
