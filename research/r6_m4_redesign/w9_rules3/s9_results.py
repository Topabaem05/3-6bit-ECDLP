"""s9_results.py -- R6 / X2: assemble results.json from out/*.json (aggregates only; per-key data in key order 1..10;
no file IDs exist in this directory).  Also runs a simple leak scan over this directory's non-sealed files.
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s9_results.py
"""
import glob
import hashlib
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
R6 = os.path.dirname(HERE)


def sha(p):
    with open(p, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def load(name):
    with open(os.path.join(HERE, "out", name)) as fh:
        return json.load(fh)


def leak_scan():
    """file-ID patterns of earlier deliveries (L01.., LK1/LK2, H01.., HK1..) and mapping-like 'X -> k' text."""
    pats = [re.compile(r"\b[LH]K?\d{1,2}\s*(->|→|:)\s*\d{1,2}\b"), re.compile(r"\bL(0[1-9]|10)\b"),
            re.compile(r"\bLK[12]\b"), re.compile(r"referee_sealed/[^\s`]*\.(json|txt|csv)")]
    hits = []
    for p in sorted(glob.glob(os.path.join(HERE, "**", "*"), recursive=True)):
        if os.path.isdir(p) or p.endswith((".npz", ".pyc")) or "/referee_sealed/" in p:
            continue
        if os.path.basename(p) == "s9_results.py":
            continue
        try:
            text = open(p, encoding="utf-8").read()
        except UnicodeDecodeError:
            continue
        for pat in pats:
            for m in pat.finditer(text):
                hits.append(dict(file=os.path.relpath(p, HERE), match=m.group(0)))
    return hits


def main():
    eH, eL = load("e1_equivalence_H.json"), load("e1_equivalence_L.json")
    tb = load("e1b_tie_diagnostics.json")
    det = load("e2_determinism.json")
    mar = load("e3_margins.json")
    pw = load("e4_power.json")
    inv = load("e5_invariants.json")

    def eq_summary(e):
        cls = {}
        for k, a in e["classes"].items():
            cls[k] = dict(n_tables=a["n"], certified_mismatch=a["field_mismatch"]["certified"],
                          any_field_mismatch=sum(a["field_mismatch"].values()), rethreshold_mismatch=a["alpha_mismatch"],
                          pair_log_e_not_bitwise_equal=a["pair_neq_tables"], tie_tables=a["tie_tables"],
                          choice_differs_tables=a["choice_differs_tables"], log_EI_diff_tables=a["li_diff_tables"],
                          log_EI_diff_outside_choice_differs=a["li_diff_outside_choice_differs"],
                          log_EI_max_abs_diff=a["li_maxdiff"], max_log_EI_on_choice_differs=a["max_li_choice_differs"],
                          max_within_tie_rel_gap=a["max_gin"], min_outside_tie_rel_gap=a["min_gout"],
                          perturbation_changes_v3=a["pert_changes_v3"], perturbation_changes_v2=a["pert_changes_v2"],
                          near_threshold_pair_lt1nat=a["near_thr_pair"], near_threshold_indep_lt1nat=a["near_thr_indep"])
        return dict(design=e["design"], total_tables=e["total_tables"], summary=e["summary"], classes=cls,
                    decide_cells_parity=e["decide_cells_parity"], sequential_path=e["sequential_path"], N0=e["N0"],
                    seconds=e["seconds"])

    natural_ok = all(e["classes"][c]["field_mismatch"]["certified"] == 0 and
                     all(v == 0 for v in e["classes"][c]["alpha_mismatch"].values())
                     for e in (eH, eL) for c in ("natural", "single_cell", "two_cell_seq", "near_threshold"))
    margins = {k: {kk: v[kk] for kk in ("min_margin", "min_margin_key", "min_margin_competitor", "min_margin_normalised",
                                        "n_keys_negative", "min_growth_true", "max_growth_wrong", "MI_min", "MI_max")}
               for k, v in mar["H_direct"].items()}
    power = {k: dict(min_P_cert=v["min_P_cert"], min_P_cert_key=v["min_P_cert_key"],
                     min_P_cert_wilson95=v["min_P_cert_wilson95"],
                     P_cert_by_key_in_key_order=[r["P_cert"] for r in v["per_key_in_key_order"]],
                     P_all10_targets_correct=v["P_all10_targets_correct"], P_all10_wilson95=v["P_all10_wilson95"],
                     P_gate_pass=v["P_gate_pass"], P_replica_wrong_key_invalidation=v["P_replica_wrong_key_invalidation"],
                     P_preview_success=v["P_preview_success"], P_preview_success_wilson95=v["P_preview_success_wilson95"],
                     n_false_cert_targets=v["n_false_cert_targets"], n_wrong_key_KAT=v["n_wrong_key_KAT"],
                     min_indep_margin_nats=min(v["min_indep_margin_by_role"].values()),
                     v2_v3_decision_mismatches=v["v2_v3_decision_mismatches"], trials=v["trials"])
             for k, v in pw["settings"].items()}
    out = dict(
        track="R6 / X2 (w9_rules3): rule S v3 and the v4 theory addendum",
        date="2026-12-07",
        simulation_only=True, ibm_submissions=0, credentials_used=False,
        files=dict(
            rule_s_v3_py_sha256=sha(os.path.join(HERE, "rule_s_v3.py")),
            prereg_rule_s_v3_json_sha256=sha(os.path.join(HERE, "prereg_rule_s_v3.json")),
            prereg_rule_s_v3_rule_canonical_sha256=json.load(open(os.path.join(HERE, "prereg_rule_s_v3.json")))[
                "rule_canonical_sha256"],
            embedded_prereg_sha256_in_module=det["pinning"]["embedded_sha256"],
            v2_prereg_sha256_unchanged=sha(os.path.join(R6, "w6_rigorous", "prereg_rule_s.json")),
            v2_rule_s_py_sha256_unchanged=sha(os.path.join(R6, "w6_rigorous", "rule_s.py")),
            theorem_v4_md_sha256=sha(os.path.join(HERE, "THEOREM_v4.md"))),
        tie_rule=dict(statement="L_max = max_j L_j; tol = 1e-9 * max(1, |L_max|); tied = {j : L_j >= L_max - tol}; choose "
                                "the smallest tied key (each fitted_single component, D0 profile log-likelihood)",
                      decision="MILESTONE_H H-D4", only_change_vs_v2=True),
        isolation=dict(module_imports_nonstdlib=det["isolation_audit"]["nonstdlib_top_modules"],
                       scipy_imported=det["isolation_audit"]["scipy_imported"],
                       opened_not_allowed=det["isolation_audit"]["opened_not_allowed"],
                       empty_directory_run_identical=sum(det["runs"]["E_isolated"]["discrete_mismatch_tables"].values()) == 0,
                       absolute_paths_in_module=False, pinning_tests=det["pinning"]),
        equivalence=dict(H=eq_summary(eH), L=eq_summary(eL),
                         distinct_tables=(eH["classes"]["natural"]["n"] + eH["classes"]["single_cell"]["n"]
                                          + eH["classes"]["two_cell_seq"]["n"] + eH["classes"]["constructed_tie"]["n"]
                                          + eL["classes"]["constructed_tie"]["n"] + eH["classes"]["near_threshold"]["n"]
                                          + eL["classes"]["near_threshold"]["n"]),
                         table_evaluations=eH["total_tables"] + eL["total_tables"],
                         plus_power_tables_compared=pw["total_tables"],
                         plus_power_tables_mismatches=pw["total_v2_v3_decision_mismatches"],
                         identical_decisions_on_natural_edge_near_threshold=natural_ok,
                         constructed_exact_tie_decision_mismatches=dict(
                             H=tb["H"]["constructed_mismatch_count"], L=tb["L"]["constructed_mismatch_count"],
                             of_tables=eH["classes"]["constructed_tie"]["n"],
                             v2_decision_noise_dependent=dict(H=tb["H"]["constructed_mismatch_v2_noise_dependent"],
                                                              L=tb["L"]["constructed_mismatch_v2_noise_dependent"]),
                             false_certifications_among_them=dict(H=tb["H"]["constructed_mismatch_all_false_certifications"],
                                                                  L=tb["L"]["constructed_mismatch_all_false_certifications"]),
                             cert_rate_signal_laws=dict(H=tb["H"]["constructed_cert_rate_signal_laws"],
                                                        L=tb["L"]["constructed_cert_rate_signal_laws"])),
                         natural_choice_differs_N_ge_256=dict(H=tb["H"]["natural_choice_differs_N_ge_256"],
                                                             L=tb["L"]["natural_choice_differs_N_ge_256"])),
        determinism={k: det[k] for k in ("n_tables", "n_constructed_tie_tables", "within_process_repeat_identical",
                                         "all_checks_pass", "runs", "tie_statistics")},
        invariants=inv,
        class_ii_margins_H_direct=dict(laws="W4 6 SPEC settings; K-median x f rebuilt with w4lib+dmsim (= W5 laws for "
                                            "x1.5..x3 bitwise); readout-bias stress via W2 bitflip_channel",
                                       checks=mar["H_direct_checks"], settings=margins,
                                       negative_margin_settings=mar["H_direct_negative_margin_settings"],
                                       L_direct_crosscheck={k: dict(min_margin=v["min_margin"],
                                                                    n_keys_negative=v["n_keys_negative"])
                                                            for k, v in mar["L_direct_crosscheck"].items()}),
        power_preview_H_direct_N8192=dict(note="PREVIEW for X4: existing W4/W5 H-direct circuit laws, KF/canary/budget not "
                                               "modelled; X1 delivers the final v4 laws", trials_per_role=pw["trials_per_role"],
                                          settings=power, total_tables=pw["total_tables"],
                                          total_false_cert_targets=pw["total_false_cert_targets"],
                                          total_wrong_key_KAT=pw["total_wrong_key_KAT"]),
        theorem_v4=dict(file="THEOREM_v4.md", tools="Markov, Ville, Gibbs, tower property, union bound, monotonicity",
                        per_key_bound_registered_path=9.0e-7, per_key_bound_KAT_only_second_attempt=9.0e-7,
                        per_key_bound_reanalysis_plan_S1=9.0e-7, plan_S1="alpha1 = alpha2 = 5e-8 in both attempts",
                        per_key_bound_reanalysis_plan_S2=9.9e-7, plan_S2="attempt 1 alpha 1e-7, attempt 2 alpha 1e-8",
                        campaign_10_targets=9.0e-6, assumption="(C_tau): conditional class (i) or (ii) given F_0",
                        human_review=False),
        leak_scan_hits=leak_scan(),
        commands=[
            "cd /Users/topamini/code/양자연구/research/r6_m4_redesign/w9_rules3",
            "P=/Users/topamini/code/양자연구/.venv/bin/python",
            "$P -I s1_make_prereg_v3.py                      # freeze prereg v3 (refuses to overwrite)",
            "OMP_NUM_THREADS=2 VECLIB_MAXIMUM_THREADS=2 $P -I e1_equivalence.py H 8   # ~3 min",
            "OMP_NUM_THREADS=2 VECLIB_MAXIMUM_THREADS=2 $P -I e1_equivalence.py L 8   # ~3 min",
            "OMP_NUM_THREADS=2 VECLIB_MAXIMUM_THREADS=2 $P -I e1b_tie_diagnostics.py  # ~1 min",
            "OMP_NUM_THREADS=2 VECLIB_MAXIMUM_THREADS=2 $P -I e2_determinism.py       # ~1 min",
            "OMP_NUM_THREADS=2 $P -I e3_margins.py                                    # ~5 s",
            "OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 $P -I e4_power.py 4000 5      # ~3 min",
            "OMP_NUM_THREADS=2 $P -I e5_invariants.py                                 # ~30 s",
            "$P -I s9_results.py"])
    with open(os.path.join(HERE, "results.json"), "w") as fh:
        json.dump(out, fh, indent=1, sort_keys=True, ensure_ascii=False)
    print("leak scan hits:", out["leak_scan_hits"])
    print("identical decisions natural/edge/near-threshold:", natural_ok)
    print("files:", json.dumps(out["files"], indent=1))


if __name__ == "__main__":
    main()
