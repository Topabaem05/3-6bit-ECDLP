"""vp7_results.py -- assemble results.json from out/*.json (V-proof).
Run: /Users/topamini/code/양자연구/.venv/bin/python -I vp7_results.py
"""
import hashlib
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
W6 = "/Users/topamini/code/양자연구/research/r6_m4_redesign/w6_rigorous"


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def L(name):
    return json.load(open(os.path.join(HERE, "out", name)))


def main():
    c1, c2, c3, c4, c5, c6 = (L("vp1_compare.json"), L("vp2_calib.json"), L("vp3_margins.json"), L("vp4_caveats.json"),
                              L("vp5_nulls.json"), L("vp6_seq.json"))
    prereg_ok = sha(f"{W6}/prereg_rule_s.json") == open(f"{W6}/prereg_rule_s.sha256").read().split()[0]
    pr = json.load(open(f"{W6}/prereg_rule_s.json"))
    out = dict(
        role="V-proof (adversarial reviewer of rule S, W6a)", date="2026-12-07",
        verdict="F-analytic: PROVED (for the stated classes; scope limits in 'limits')",
        hashes=dict(prereg_file_matches_sha256_file=prereg_ok,
                    rule_s_py_sha256=sha(f"{W6}/rule_s.py"),
                    rule_s_py_matches_prereg_provenance=sha(f"{W6}/rule_s.py") == pr["provenance"]["rule_s_py_sha256"]),
        theorem_steps=dict(
            T1_supermartingale_Ville="correct: theta in [0.05,0.95] subset [0,1), Y >= -1 (min Y = -1.0, max 1.270), "
                                     "equal weights 1/12; b_ji >= 0.914 > 0",
            T2_class_ii_9alpha1="correct: {certify j} subset {E^{jd} >= 1/alpha1}; winner selection and ties harmless",
            T3_universal_inference="correct: exact product MLE denominator on D1, Qhat > 0, sums to 1, depends on D0 only",
            T4_union="correct: per key <= max(alpha2, 9 alpha1) = 9e-7",
            T5_JobC_option2="correct (proof only; one data-dependent second-batch simulation, 0/4000 at alpha 0.1)",
            T6_swap="correct as stated (conditional on swap-symmetric noise); the W6a summary phrase 'undetectable by any "
                    "test' is too strong for a record-level ca<->cb swap under the modelled register-asymmetric noise",
        ),
        compare=dict(tables=c1["T"], laws=c1["n_laws"], max_abs_diff_pair_logE=c1["max_dpair"],
                     max_abs_diff_logEI_nontie=c1["max_dEI_nontie"], tables_dEI_gt_1e6=c1["n_dEI_gt_1e-6"],
                     tables_dEI_gt_1e6_not_exact_key_tie=c1["n_dEI_gt_1e-6_nontie"],
                     max_logEI_where_dEI_gt_1e6=c1["max_LI_when_dEI_gt_1e-6"],
                     decision_disagreements={a: v for a, v in c1["dis"].items()},
                     frozen_decision_disagreements=c1["frozen_dis_direct"], near_threshold_tables=c1["near"],
                     d_hat_disagreements_nontie=c1["dis_dhat_nontie"], sequential=c6),
        calibration=dict(
            A1_two_point_continuous_grid_fixedN={k: v["max_rate"] for k, v in c2["A1"].items()},
            A1r_two_point_realisable_fixedN={k: v["max_rate"] for k, v in c2["A1r"].items()},
            A2_anytime_exact_DP={k: dict(max_rate=v["max_rate"], argmax=v["argmax"]) for k, v in c2["A2"].items()},
            A3_three_point_exact_hillclimb={k: v["max_rate"] for k, v in c2["A3"].items()},
            A4_tilted_realisable_MC={k: dict(max_rate=v["max_rate"], wilson=v["wilson"]) for k, v in c2["A4"].items()},
            A5_all_key_tie_law=c2["A5"],
            B0_Qhat_normalisation=c2["B0"],
            B1_exact_enumeration_product_laws=c2["B1"]["summary"],
            B2_product_law_search_MC=c2["B2"]["totals"]),
        margins=dict(summary=c3["summary"], own_dm_vs_dmsim=c3["own_dm_max_diff_vs_dmsim"],
                     file_key_map_from_W4_equality=c3["file_key_map_from_W4_equality"], swap=c3["swap"],
                     product_of_marginals_fmax=c3["product_of_marginals_fmax"]),
        caveats=c4,
        default_alpha_nulls=c5["summary"],
        findings_against_W6a=[
            "No refutation of THEOREM.md steps or of rule_s.py decisions.",
            "Under-specification: prereg/THEOREM do not fix the tie-break of exactly tied keys in the D0 profile fit; "
            "rule_s.py takes np.argmax over float-noise values. Changes log E_I by up to 8.4 nats at N <= 16 "
            "(329/177,852 tables, all with log E_I <= -4.2); no decision affected; validity unaffected.",
            "Overstatement (summary/F1, not THEOREM): 'a/b swap undetectable by any test' -- under the modelled noise "
            "TVD(Q_d o s, Q_{d^-1}) = 0.059-0.118; rule S nevertheless certifies d^-1 on swapped data (margin 0.036-0.051), "
            "so the KAT countermeasure remains necessary.",
            "SPEC section 9 (i) says 'for every product law'; the proof needs i.i.d. Non-identical product shots "
            "(eigenphase-cycling) are certified with P ~ 1 at N = 1,024 (THEOREM states i.i.d. correctly).",
            "first_crossing uses 'each of the 9 tests crossed at least once' semantics (docstring), not simultaneous "
            "crossing; still covered by Ville for class (ii); it is a reporting helper, not the frozen fixed-N rule.",
            "Loose-alpha maxima are higher than W6a reported once small N and long horizons are included "
            "(fixed N: 0.0166 at N = 5; anytime: 0.0945 / 0.00939), still <= alpha.",
        ],
        limits=[
            "Class membership is shown only for SIMULATED exact laws (assumed noise model); hardware laws not covered.",
            "Class (ii) margin is negative for 5 keys at K-median x4 (own DM confirms): outside both classes, not proved.",
            "Class (i) needs i.i.d. shots and N fixed before target data; drift / target-driven N not covered "
            "(no exploitable effect found for this numerator, max sup log E_I -2.8 over 9 looks).",
            "1e-7 level itself not checked by Monte Carlo (impossible); loose-alpha calibration and default-alpha nulls "
            "(2.4e5 tables, 0 false) check the implementation.",
            "Power (criterion D) and budget (E) not re-verified here.",
        ],
    )
    with open(os.path.join(HERE, "results.json"), "w") as fh:
        json.dump(out, fh, indent=1, default=float)
    print("written results.json; prereg ok:", prereg_ok, out["hashes"])


if __name__ == "__main__":
    main()
