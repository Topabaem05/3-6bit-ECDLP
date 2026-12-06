#!/usr/bin/env python3
"""s9_results_json.py - build the machine-readable results.json (findings with key numbers pulled
from results_s0..s6/s4b JSON files; no new computation)."""
from __future__ import annotations

import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))


def load(n):
    with open(os.path.join(HERE, n)) as f:
        return json.load(f)


def main():
    s0, s1, s2, s3, s4, s5, s6 = (load(f"results_s{i}.json") for i in range(7))
    s4b = load("results_s4b.json")
    sym = s5["symmetric_m4_and_mc"]
    mr = s5["multirun_m4_noise"]
    asym = s5["asymmetric"]

    def s3get(r, m):
        return s3[f"r{r}_m{m}"]

    def s4row(r, m, F):
        rows = s4[f"r{r}_m{m}"]["rows"]
        x = min(rows, key=lambda z: abs(z["F"] - F))
        return x

    f2 = {r: (1 - 2e-3) ** n for r, n in {11: 145, 59: 918, 113: 1301, 241: 1320, 499: 1596, 983: 1811}.items()}
    s6rows = s6["rows"]

    def s6pick(r, m, case, fa_is_one):
        for x in s6rows:
            if x["r"] == r and x["m"] == m and x["case"] == case and ((x["F_assumed"] == 1.0) == fa_is_one):
                return {k: x[k] for k in ("N", "F_assumed", "F_true", "plain_any", "plain_wrong", "plain_dstar",
                                          "guard_any", "guard_wrong", "guard_dstar", "trials")}
        return None

    findings = [
        {"id": "R2-F1", "title": "suite_v4 does not simulate Shor's output",
         "package_claim": "M8/M9: 498/498 and 982/982 blind recoveries by 3-run 4D-LLL/Schnorr-Euchner decoder",
         "verdict": "refuted (as evidence about Shor's algorithm); arithmetic reproduces",
         "evidence_type": "executed",
         "numbers": {"own_input_hits": s2["three_run"]["r=499"]["V0_suite_own_input"]["hits"],
                     "own_input_hits_983": s2["three_run"]["r=983"]["V0_suite_own_input"]["hits"],
                     "own_model_finite_1472_shots_hits": [s2["three_run"]["r=499"]["V4_suite_k1_model_1472_shots_per_run"]["hits"],
                                                         s2["three_run"]["r=983"]["V4_suite_k1_model_1472_shots_per_run"]["hits"]],
                     "suite_model_info_per_shot_nats": s1["mutual_information"]["r=983,m=4"]["suite_model_I(d;b) nats/shot (k=1 fixed, s=1)"],
                     "real_joint_info_per_shot_nats_m4": [s1["mutual_information"]["r=499,m=4"]["I(d;(u,v)) nats/shot"],
                                                          s1["mutual_information"]["r=983,m=4"]["I(d;(u,v)) nats/shot"]]},
         "artifacts": ["s1_marginal_independence.py", "results_s1.json", "s2_suite_decoder_on_correct_data.py", "results_s2.json"]},
        {"id": "R2-F2", "title": "b-register marginal is independent of d (theorem + numerics)",
         "verdict": "proved and numerically confirmed", "evidence_type": "proved+executed",
         "numbers": {"max_abs_dev": s1["b_marginal_independence"]},
         "artifacts": ["s1_marginal_independence.py", "results_s1.json"]},
        {"id": "R2-F3", "title": "suite decoder on correct-model data is at chance",
         "verdict": "confirmed (chance level)", "evidence_type": "executed",
         "numbers": {k: {kk: vv["hits"] for kk, vv in v.items() if isinstance(vv, dict)} for k, v in s2["three_run"].items()},
         "artifacts": ["s2_suite_decoder_on_correct_data.py", "results_s2.json"]},
        {"id": "R2-F4", "title": "2-run l=4 ceilings 49.4% / 24.1% not reproduced",
         "package_claim": "2-run l=4 success ceilings 49.4% (r=499), 24.1% (r=983)",
         "verdict": "unsupported", "evidence_type": "executed",
         "numbers": {r: {"hard_decision_distinct_pairs_frac": s2["two_run"][r]["C1_ceiling_distinct/(r-1)"],
                         "lattice_hard_decision": s2["two_run"][r]["C6_3D_lattice_hard_decision_input"]["rate"],
                         "lattice_exact_input": s2["two_run"][r]["C2_3D_lattice_exact_input_radius1.15r"]["rate"],
                         "one_run_exact_ML_hits": s2["two_run"][r]["C3_1run_exact_input_ML_hits"]}
                     for r in ("r=499", "r=983")} | {
                     "correct_model_joint_2run_ceiling": {"r=499": sym["r=499,m=4"]["ceiling_2run_s=(1,16)=#signatures/(r-1)"],
                                                          "r=983": sym["r=983,m=4"]["ceiling_2run_s=(1,16)=#signatures/(r-1)"]}},
         "artifacts": ["s2_suite_decoder_on_correct_data.py", "results_s2.json", "results_s5.json"]},
        {"id": "R2-F5", "title": "correct joint model validated at circuit level",
         "verdict": "new_result (validation)", "evidence_type": "executed",
         "numbers": {"coherent_TVD_EF7": s0["circuit_level"]["E(F_7)"]["coherent_fullQFT_vs_formula_TVD"],
                     "semiclassical_TVD_EF7": s0["circuit_level"]["E(F_7)"]["semiclassical_vs_formula_TVD"],
                     "semiclassical_TVD_EF61_m6": s0["circuit_level"]["E(F_61)_m6"]["semiclassical_vs_formula_TVD"],
                     "Q56_equals_d8_TVD": s0["circuit_level"]["E(F_7)_Q=(5,6)"]["TVD_vs_formula_d=8"],
                     "M5_curve": s0["curves"]["E(F_61) M5"]},
         "artifacts": ["s0_validate_model.py", "results_s0.json"]},
        {"id": "R2-F6", "title": "dark keys with 16-bin registers; 100% all-key recovery impossible for r=499, 983",
         "verdict": "new_result (proved + executed)", "evidence_type": "proved+executed",
         "numbers": {k: {kk: sym[k].get(kk) for kk in ("n_dark_analytic", "frac_dark", "n_distribution_classes",
                                                     "ceiling_1run_s=(1)=#signatures/(r-1)", "ceiling_2run_s=(1,16)=#signatures/(r-1)",
                                                     "ceiling_3run_s=(1,8,64)=#signatures/(r-1)", "dstar_dark", "multiples_dark",
                                                     "dark_set_matches_numeric")}
                     for k in ("r=241,m=4", "r=499,m=4", "r=983,m=4")},
         "artifacts": ["s5_identifiability.py", "results_s5.json"]},
        {"id": "R2-F7", "title": "truly blind decoders on correct data (noiseless)",
         "verdict": "new_result", "evidence_type": "executed",
         "numbers": {k: {"KLmin_dstar": v["KLmin_dstar"], "N_cert": v["N_cert_dstar=tau/KLmin"],
                         "N90_ml": v["success_dstar"]["N90_ml"], "N90_tau": v["success_dstar"]["N90_tau_ok"],
                         "N90_vote": v["success_dstar"]["N90_vote"], "N90_tau_random": v["success_random_keys"]["N90_tau_ok"],
                         "final_random_tau": v["success_random_keys"]["tau_ok"][-1]}
                     for k, v in s3.items()},
         "artifacts": ["s3_blind_decoders.py", "results_s3.json", "s3_parts/"]},
        {"id": "R2-F8", "title": "tau_cert rule false positives under model misspecification",
         "verdict": "new_result", "evidence_type": "executed",
         "numbers": {"uniform_FP_vs_N": {k: dict(zip(map(str, v["uniform_noise_FP"]["N"]), v["uniform_noise_FP"]["FP_tau_rule"]))
                                         for k, v in s3.items() if k in ("r11_m4", "r59_m6", "r241_m8", "r499_m9", "r983_m10")},
                     "campaign_pure_noise_Fa1": {f"r{r}_m{m}": s6pick(r, m, "pure_noise", True)
                                                 for r, m in ((11, 4), (59, 6), (113, 7), (241, 8), (499, 9), (983, 10))},
                     "overestimated_visibility_r241_m4": s6pick(241, 4, "overestimated_x4", True)},
         "artifacts": ["s3_blind_decoders.py", "results_s3.json", "s6_fp_campaign.py", "results_s6.json"]},
        {"id": "R2-F9", "title": "shots needed under global depolarising noise vs campaign budget",
         "verdict": "estimate (assumption-labelled)", "evidence_type": "estimate+executed",
         "numbers": {"multirun_m4": {k: {lab: [v[lab]["N90_gauss_single_lower"], v[lab]["N90_gauss_union_upper"], v[lab]["F"]]
                                         for lab in ("F=1", "F_claim(e2=2e-3)", "F_claim(e2=3e-3)")} for k, v in mr.items()},
                     "single_run_N90_union_at_F_claim_e2_2e-3": {f"r{r}_m{m}": s4row(r, m, f2[r])["N90_gauss_union_upper"]
                                                                  for r, m in ((11, 4), (59, 4), (59, 6), (113, 4), (113, 7), (241, 4), (241, 8),
                                                                               (499, 4), (499, 9), (983, 10))},
                     "N_CZ_1e4_e2_2e-3_N90_union": {k: v.get("1e4(N_CZ=10000,e2=0.002)", {}).get("N90_union_upper")
                                                    for k, v in s4b.items()},
                     "campaign_shots": {"JOB-09 (M7)": 70656, "JOB-10 (M8+M9)": 70656, "per curve M8/M9": 35328}},
         "artifacts": ["s4_noise_shots.py", "results_s4.json", "s4b_small_F_limit.py", "results_s4b.json", "results_s5.json"]},
        {"id": "R2-F10", "title": "asymmetric registers (full a-register, 4-bit b-register) remove dark keys",
         "verdict": "new_result", "evidence_type": "executed",
         "numbers": asym, "artifacts": ["s5_identifiability.py", "results_s5.json"]},
    ]
    out = {"track": "R2 - measurement model and blind decoders (M5..M9)", "date": "2026-12-06",
           "environment": "Python 3 venv numpy 2.4.6, scipy 1.17.1; Apple M5 Pro; no QPU access",
           "findings": findings,
           "commands": [f"/Users/topamini/code/양자연구/.venv/bin/python -I {s}" for s in
                        ("s0_validate_model.py", "s1_marginal_independence.py", "s2_suite_decoder_on_correct_data.py",
                         "s3_blind_decoders.py", "s4_noise_shots.py", "s4b_small_F_limit.py", "s5_identifiability.py",
                         "s6_fp_campaign.py", "s7_plots.py", "s8_summarize.py", "s9_results_json.py")]}
    with open(os.path.join(HERE, "results.json"), "w") as f:
        json.dump(out, f, indent=1, default=str)
    print("wrote results.json with", len(findings), "findings")


if __name__ == "__main__":
    main()
