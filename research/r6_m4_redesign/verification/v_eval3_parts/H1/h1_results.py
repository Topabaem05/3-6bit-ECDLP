"""h1_results.py -- collects out/*.json into results.json with the H1 sub-verdicts (aggregated, no ID->key map)."""
import hashlib
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import h1lib as H  # noqa: E402

SHA_START = "a3252589b412947c14eb1d624a4f99db7285000b29f1a44564991358e27a18d2"   # recorded 2026-12-07 13:36 KST


# H1-relevant fields of campaign_v4.json rev 0 as read at the start of this verification (13:36 KST)
REV0 = dict(
    design={"policy": "H-direct", "layout": "T5", "ma": 4, "mb": 4, "r": 11, "rule_design": "H-direct/T5/(4,4)",
            "a_stages": "W1c R-variant blocks (SPEC section 8, exact on reachable-domain columns; H-D2)",
            "b_stages": "W1a L-direct full-domain blocks", "compiler": "w8_hdirect/compile_hdirect.py (coordinates only)",
            "transpile": "optimization_level 0 or 1 only, qubits_initially_zero=False; CZ count must stay unchanged"},
    cal_circuits={"CALA": "w7_campaign/circuits/CALA.qasm", "CALB": "w7_campaign/circuits/CALB.qasm",
                  "CALC": "w11_campaign_v4/circuits/CALC.qasm", "CALD": "w11_campaign_v4/circuits/CALD.qasm"},
    cal_patterns={"CALA": "01001101", "CALB": "10110010", "CALC": "00011011", "CALD": "00100111"},
    pins={"w8_hdirect/qasm/manifest.json": "6071e3fc031ac65dc977dd5065c5b8fc2cfd89a8f4c7b02ddff86869dc237a02",
          "w8_hdirect/compile_hdirect.py": "cd6daf6692be397b71c4104124d8cca394c96e843267c25d2b7f8283d55cb3f2",
          "w8_hdirect/lib/lib_hdirect_T5_by_table.json": "0b67e786543747f25f43b86ca943d74587df5860f6bf220a226db80a925687ae",
          "w7_campaign/circuits/CALA.qasm": "0e3149d546b6ba02225bb5852d28d2888329136abd5a17b0ac42784116e9f98a",
          "w7_campaign/circuits/CALB.qasm": "870f936b7e769a0e880b8e11ad02fd8ded751bffa75f9617909495a9f6470d19",
          "w11_campaign_v4/circuits/CALC.qasm": "c67f45d719c075c0f040a5738782130b8fa1684e979b1633447b3b389bb258a8",
          "w11_campaign_v4/circuits/CALD.qasm": "fa68b67bc6baaad35fc7c0c255640d253919e873ce22cb4845e4be3ec67ab21a",
          "w11_campaign_v4/analyst_view.json": "b9c31ea2ad30e9673778e9db13d4559f3386d9aa0e8225b6fbc03981b8bd859f"},
    jobs={"A": [("W8EB4Y", "kat", 8192), ("W8UABV", "kat", 8192), ("W8Z6UM", "kf", 8192), ("CALA", "cal", 8192),
                ("CALB", "cal", 8192), ("CALC", "cal", 2048), ("CALD", "cal", 2048)],
          "B": [(i, "target", 8192) for i in ("W83CG7", "W88Y5X", "W894WT", "W89SZB", "W8B8MZ", "W8C5AG", "W8ES7C",
                                               "W8HPN8", "W8WP97", "W8WPVQ")] +
               [("W8EB4Y", "kat", 8192), ("W8UABV", "kat", 8192), ("W8Z6UM", "kf", 8192)] +
               [(c_, "cal", 2048) for c_ in ("CALA", "CALB", "CALC", "CALD")]})


def h1_fields_same(cv):
    ok = cv["design"] == REV0["design"] and cv["calibration"]["circuits"] == REV0["cal_circuits"] and \
        cv["calibration"]["patterns"] == REV0["cal_patterns"] and \
        all(cv["pins"].get(k_) == v for k_, v in REV0["pins"].items())
    for j in cv["jobs"]:
        if j["name"] in REV0["jobs"] and j.get("attempt", 1) == 1:
            ok = ok and [(p["id"], p["role"], p["shots"]) for p in j["pubs"]] == REV0["jobs"][j["name"]]
    return ok


def J(n):
    return json.load(open(os.path.join(HERE, "out", n)))


def main():
    a, b, c, d, e, f = (J("h1_a_trace.json"), J("h1_b_blocks.json"), J("h1_c_noiseless.json"), J("h1_d_kf.json"),
                        J("h1_e_ids.json"), J("h1_f_referee.json"))
    cv = os.path.join(H.W11, "campaign_v4.json")
    sha_end = hashlib.sha256(open(cv, "rb").read()).hexdigest()
    published = open(os.path.join(H.W11, "campaign_v4.sha256")).read().split()[0]
    T1 = a["T1_trace"]
    can = a["T2_canaries"]
    canary_ok = all(v["detected"] == v["of"] for k, v in can.items() if not k.startswith("base | K8"))
    sub = {}
    sub["compiler_provenance"] = dict(
        ok=(T1["base/a-only"]["flagged"] == 0 and T1["strict/a-only"]["flagged"] == 0 and canary_ok
            and T1["strict/total"]["flagged"] == 10 and a["T3_compile_equals_delivered"]["files_matching_exactly_one_input"]
            == 12 and a["T4_functional_dependence"]["b_ops_function_of_Q_and_placement_only"]
            and a["pins"]["compiler_pin_ok"] and a["pins"]["library_pin_ok"] and not a["T5_static"]["suspicious_identifiers"]
            and not a["T5_library"]["has_point_field"] and not a["T5_library"]["has_bracket_k_G"]),
        gq_comparisons_base_strict=[T1["base/a-only"]["gq_compare"], T1["strict/a-only"]["gq_compare"]],
        mixed_ops_base_strict=[T1["base/a-only"]["mixed_ops"], T1["strict/a-only"]["mixed_ops"]],
        canaries_detected={k: "%d/%d" % (v["detected"], v["of"]) for k, v in can.items()})
    bl = b["blocks"]
    mut_ok = all(v["rejected_path1"] == v["n"] and v["rejected_path3"] == v["n"] and v["rejected_qcec"] == v["n"]
                 for v in b["mutations"].values())
    pos_ok = all(v["as_expected_path1"] == v["n"] and v["as_expected_path3"] == v["n"] and v["as_expected_qcec"] == v["n"]
                 for v in b["positive_controls"].values())
    sub["blocks"] = dict(
        ok=(bl["a"]["all_three_ok"] == 48 and bl["b"]["all_three_ok"] == 48 and
            bl["b"]["completion_within_11_15_control_kept"] == 48 and mut_ok and pos_ok and
            all(t["as_expected"] for t in b["qcec_semantics"]) and not b["template"]["issues"] and
            b["placement"]["unique_and_equal_to_compiler"] == 12 and b["kf_blocks"]["alpha_match"]),
        a_blocks_three_paths="%d/48" % bl["a"]["all_three_ok"], b_blocks_three_paths="%d/48" % bl["b"]["all_three_ok"],
        max_dev=b["max_dev"], qcec=b["qcec_results"], mutations_all_rejected=mut_ok, positive_controls_ok=pos_ok,
        library_blocks_ok="%d/%d full, %d/%d domain" % (b["library_audit"]["full"], b["library_audit"]["n_full"],
                                                       b["library_audit"]["domain"], b["library_audit"]["n_domain"]))
    sub["noiseless"] = dict(
        ok=(c["max_tvd_all_targets_kats_all_paths"] <= 1e-12 and c["kf"]["tvd_A_vs_claimed"] <= 1e-12 and
            c["targets_cover_1_to_10"] and c["kat_keys"] == [2, 3] and c["negative_controls_all_rejected"] and
            c["sha256_matches_manifest"] == 13),
        max_tvd_targets_kats=c["max_tvd_all_targets_kats_all_paths"], kf_tvd=c["kf"]["tvd_A_vs_claimed"],
        structure=c["structure"])
    kfn = d["kf_noisy"]
    sub["kf_product_law"] = dict(
        ok=(c["kf"]["product_max_abs_dev"] < 1e-12 and d["kf_noisy_max_N_I"] < 0.1 * d["independence_threshold_log_1e7"]),
        noiseless_max_abs_dev=c["kf"]["product_max_abs_dev"], noiseless_MI=c["kf"]["mutual_information_nats"],
        noisy_max_I=d["kf_noisy_max_I"], noisy_max_N_I=d["kf_noisy_max_N_I"],
        noisy_I_by_setting={k: v["I_nats_per_shot"] for k, v in kfn.items()},
        dm_validation=d["dm_validation"])
    sub["ids_headers"] = dict(
        ok=(e["ids"]["format_ok"] and e["ids"]["distinct"] and not e["ids"]["reused_from_other_qasm_files"] and
            e["headers"]["identical_first_two_lines"] and e["headers"]["file_id_line_ok"] == 13 and
            e["headers"]["extra_comment_lines"] == 0 and all(e["listing_orders"].values()) and
            not e["leak_scan"]["lines_with_id_and_own_key_or_Q"] and
            e["id_key_independence"]["id_suffix_digit_equals_own_key_consistent_with_independence"] and
            e["id_key_independence"]["id_order_vs_key_rank_correlation_not_significant"]),
        referee_agreement=f)
    verdict = "MET" if all(v["ok"] for v in sub.values()) else "NOT MET"
    res = dict(part="H1", criterion="MILESTONE_H H1 (delivery)", verdict=verdict, sub_verdicts=sub,
               campaign_v4_sha256_start=SHA_START, campaign_v4_sha256_end=sha_end,
               campaign_v4_unchanged=(sha_end == SHA_START), campaign_v4_matches_published=(published == sha_end),
               campaign_v4_revision_note=json.load(open(cv)).get("revision_note"),
               campaign_v4_h1_relevant_fields_same_as_rev0=h1_fields_same(json.load(open(cv))),
               generated=time.strftime("%Y-%m-%d %H:%M:%S %Z"),
               note="simulation only; assumed noise model (SPEC sections 6, 8); no file-ID -> key mapping recorded")
    with open(os.path.join(HERE, "results.json"), "w") as fh:
        json.dump(res, fh, indent=1, default=str)
    print(json.dumps(dict(verdict=verdict, **{k: v["ok"] for k, v in sub.items()}, sha_end=sha_end,
                          unchanged=sha_end == SHA_START,
                          h1_fields_same=h1_fields_same(json.load(open(cv)))), indent=1))


if __name__ == "__main__":
    main()
