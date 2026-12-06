"""Collect the key numbers of the adversarial verification into verification_summary.json
and print the v7 markdown table (pasted into VERIFICATION.md section 3)."""
import json
import os

H = os.path.dirname(os.path.abspath(__file__))


def j(name):
    p = os.path.join(H, name)
    return json.load(open(p)) if os.path.exists(p) else None


v1, v2, v3, v4, v5 = (j(f) for f in ("out_v1_parse.json", "out_v2_oracle_blind.json", "out_v3_noiseless.json",
                                      "out_v4_blind_ml.json", "out_v5_resources.json"))
v6b, v6c, v7, v8, v9 = (j(f) for f in ("out_v6b_grid.json", "out_v6c_ablation.json", "out_v7_all_keys.json",
                                        "out_v8_metrics.json", "out_v9_claimed_level.json"))
S = {
    "G1": dict(original_loads=v1["original_loads"], n_replaced=v1["n_replaced"], counts=v1["qiskit_counts_incl_if_bodies"]),
    "G2": dict(orbit_len=v2["orbit_length_of_reg0_under_ca3"], translations=v2["translations"], d_read=v2["d_read_from_cb3"],
               lex=v2["orbit_equals_lex_label_of_kG_with_bitorder_$2,$4,$16,$23"], max_dev=v2["max_dev_any_stage"],
               negative_controls_detected=v2["negative_controls_all_detected"]),
    "G3": dict(tvd_d7=v3["tvd_lsb_lsb_d7"], max_diff_vs_r1=v3.get("max_abs_diff_vs_r1_saved_P256"),
               tvd_d4=v3["tvd_lsb_lsb_d4(=-7 mod 11)"], canary=[v3["canary_k1_tvd_vs_mode_k"], v3["canary_k1_tvd_vs_mode_minus_k"]]),
    "G4": dict(KL_min=v4["KL_min"], closest=v4["closest"], shots=v4["shots_expected_gap_tau"],
               uniform_eta1=v4["eta1_decoder_on_uniform_8192"]),
    "G5": dict(cz=v5["cz_total"], depth=v5["depth_2q"], crit=v5["critical_path_us"]),
    "G6a": dict(grid_n=v6b["n"] if v6b else None, grid_max_abs_diff=v6b["max_abs_diff_overall"] if v6b else None,
                ablation=v6c, additive=v8["additive"], budgeted=v8["budgeted"], mc=v8["monte_carlo_8192"]),
    "G6c": dict(F_range=v9["F_range"], shots_range=v9["shots_tau_range"], eta_star=v9["eta_star_8192"]),
}
if v7:
    S["v7"] = {k: {kk: vv for kk, vv in v.items() if kk != "per_key"} for k, v in v7["settings"].items()}
    S["v7_checks"] = dict(key7_identical=v7["key7_rebuild_identical_to_file"],
                          noiseless_max=max(v7["noiseless_tvd_rebuild_vs_ideal"].values()))
    print("| 설정 [가정] | TVD(Q₇,균일) | η(Q₇) | d*=7: KL_min (최근접) | d*=7: τ 도달 샷 | 10개 키 τ 도달 샷 [최소, 최대] | P_ML@8192 (d*=7) | P_cert@8192 (10개 키 최대) | 오인증 (최대) |")
    print("|---|---|---|---|---|---|---|---|---|")
    for k, v in v7["settings"].items():
        d7 = v["d7"]
        print(f"| {k} | {v['tvd_uniform_Q7']:.4f} | {v['eta_ls_Q7']:.2e} | {d7['KL_min']:.2e} (d={d7['closest']}) | "
              f"{d7['shots_expected_gap_tau']:.3g} | [{v['min_over_keys_shots_tau']:.3g}, {v['max_over_keys_shots_tau']:.3g}] | "
              f"{d7['p_ml_8192']:.3f} | {v['max_over_keys_p_cert_8192']:.4f} | {v['max_over_keys_p_false_cert']:.4f} |")
json.dump(S, open(os.path.join(H, "verification_summary.json"), "w"), indent=1, default=float, ensure_ascii=False)
print("written verification_summary.json")
