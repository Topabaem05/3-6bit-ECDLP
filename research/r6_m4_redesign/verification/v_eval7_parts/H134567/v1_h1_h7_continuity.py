"""Independent V-eval7 verifier script 1: H1 & H7 Continuity + Immutable Baselines.

Strictly read-only on repository files; writes JSON output only to out/v1_h1_h7.json.
Never touches referee_sealed/, never runs git, never contacts IBM.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys

R6 = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
OUT_DIR = os.path.join(R6, "verification/v_eval7_parts/H134567/out")

EXPECTED_SHA = {
    "w16_campaign_v4_3_1/campaign_v4_3_1.json": "17bec9b8f0bd15da5ff024048c465088f31202ac4cad0969d4d8fc54f93fe4c8",
    "w16_campaign_v4_3_1/analyst_allowlist_v4_3_1.json": "c89d9212a92ab35b22099e33c921f11889f58b58a9cdb83843cc477664154b3d",
    "w16_campaign_v4_3_1/theory/THEOREM_v4_3_1.md": "29dc689a7c87d5b11f367cbf0d844326ba397a59e94c233e87f029f1b1f56043",
    "w15_campaign_v4_3/campaign_v4_3.json": "668b8444aa1ed8e2acc5078b9cdb19bd6738a88a9ead205f667c228e5935fb48",
    "w15_campaign_v4_3/theory/THEOREM_v4_3.md": "3763be907a6ed16ca7de5ffd26fec84348abf7394b11bdd4d256af9d2c11fcb0",
    "w15_campaign_v4_3/analyst_allowlist_v4_3.json": "d865c36b03d4f004667b4c0f0c72d305f110d71262ddb91c45851c6bab561004",
    "w14_campaign_v4_2/campaign_v4_2.json": "6a727ddac8c7ee1c7619869e24a977f2681a53b5a1e8ab922ef6bca896527df3",
    "w13_campaign_v4_1/campaign_v4_1.json": "ef50bd3bdf0bb0cd68f60a208567c87181887bc99ba0879d20271517f4a56487",
    "w13_campaign_v4_1/protocol/prejob_v41.py": "d015a0e3f9e457e6f5e230f85dfd96757e2db9b7ec84498d32bd28d7c37365d1",
}


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def load_json(rel: str) -> dict:
    with open(os.path.join(R6, rel), "r", encoding="utf-8") as fh:
        return json.load(fh)


def main() -> int:
    os.makedirs(OUT_DIR, exist_ok=True)
    res: dict = {"part": "V-eval7 H1 & H7 Continuity + Immutable Baselines"}

    # 1. Target files & immutable baselines
    baselines = {}
    all_baselines_ok = True
    for rel, want in EXPECTED_SHA.items():
        p = os.path.join(R6, rel)
        got = sha256_file(p)
        ok = got == want
        all_baselines_ok = all_baselines_ok and ok
        baselines[rel] = {"expected": want, "actual": got, "ok": ok}
    res["immutable_baselines"] = {"all_ok": all_baselines_ok, "files": baselines}

    c431 = load_json("w16_campaign_v4_3_1/campaign_v4_3_1.json")
    c43 = load_json("w15_campaign_v4_3/campaign_v4_3.json")
    al431 = load_json("w16_campaign_v4_3_1/analyst_allowlist_v4_3_1.json")
    al43 = load_json("w15_campaign_v4_3/analyst_allowlist_v4_3.json")

    # 2. Verify all 77 pins on disk + USER_PACKAGE tree digest
    pins_431 = c431["pins"]
    pin_checks = {}
    pin_mismatches = []
    for rel, want in sorted(pins_431.items()):
        p = os.path.join(R6, rel)
        exists = os.path.isfile(p) and not os.path.islink(p)
        got = sha256_file(p) if exists else None
        ok = exists and got == want
        pin_checks[rel] = {"expected": want, "actual": got, "ok": ok}
        if not ok:
            pin_mismatches.append(rel)

    # USER_PACKAGE tree digest check (37 files)
    pkg_root = os.path.join(R6, "w16_campaign_v4_3_1/USER_PACKAGE")
    pkg_files = []
    pkg_bytecode_or_symlink = []
    for dp, dn, fs in os.walk(pkg_root):
        for d in list(dn):
            if d == "__pycache__" or os.path.islink(os.path.join(dp, d)):
                pkg_bytecode_or_symlink.append(os.path.relpath(os.path.join(dp, d), pkg_root))
        for fn in fs:
            fp = os.path.join(dp, fn)
            rel_pkg = os.path.relpath(fp, R6).replace(os.sep, "/")
            if os.path.islink(fp) or fn.endswith((".pyc", ".pyo")):
                pkg_bytecode_or_symlink.append(rel_pkg)
            pkg_files.append((rel_pkg, sha256_file(fp)))
    pkg_files.sort()
    tree_payload = "".join(f"{r}:{h}\n" for r, h in pkg_files).encode("utf-8")
    tree_digest = hashlib.sha256(tree_payload).hexdigest()
    want_tree = c431["hardware_package"]["package_tree"]["digest"]
    pkg_all_pinned = all(r in pins_431 and pins_431[r] == h for r, h in pkg_files)

    res["pins_and_package"] = {
        "n_pins": len(pins_431),
        "n_pins_ok": len(pins_431) - len(pin_mismatches),
        "pin_mismatches": pin_mismatches,
        "pins_rehashed_claim_matches": c431["freeze"]["pins_rehashed"]["n_pins"] == len(pins_431) == 77,
        "user_package_n_files": len(pkg_files),
        "user_package_tree_digest": tree_digest,
        "user_package_tree_digest_expected": want_tree,
        "user_package_tree_digest_ok": tree_digest == want_tree and len(pkg_files) == 37,
        "user_package_all_pinned": pkg_all_pinned,
        "user_package_bytecode_or_symlink": pkg_bytecode_or_symlink,
    }

    # 3. 100% SHA-256 identity of all delivery/circuit/rule/simulator pins between v4.3 and v4.3.1
    def check_pin_pair(label: str, rel43: str, rel431: str) -> dict:
        h43 = c43["pins"].get(rel43)
        h431 = c431["pins"].get(rel431)
        disk43 = sha256_file(os.path.join(R6, rel43))
        disk431 = sha256_file(os.path.join(R6, rel431))
        ok = (h43 is not None) and (h43 == h431 == disk43 == disk431)
        return {
            "label": label,
            "v4_3_path": rel43,
            "v4_3_1_path": rel431,
            "v4_3_pin": h43,
            "v4_3_1_pin": h431,
            "disk_v4_3": disk43,
            "disk_v4_3_1": disk431,
            "identical": ok,
        }

    # H-direct / KF delivery & circuits
    hdirect_items = [
        ("w8_manifest", "w8_hdirect/qasm/manifest.json", "w8_hdirect/qasm/manifest.json"),
        ("compile_hdirect", "w8_hdirect/compile_hdirect.py", "w8_hdirect/compile_hdirect.py"),
        ("kf_build", "w8_hdirect/kf_build.py", "w8_hdirect/kf_build.py"),
        ("lib_hdirect_T5", "w8_hdirect/lib/lib_hdirect_T5_by_table.json", "w8_hdirect/lib/lib_hdirect_T5_by_table.json"),
    ]
    canaries = [
        ("CALA", "w7_campaign/circuits/CALA.qasm", "w7_campaign/circuits/CALA.qasm"),
        ("CALB", "w7_campaign/circuits/CALB.qasm", "w7_campaign/circuits/CALB.qasm"),
        ("CALC", "w11_campaign_v4/circuits/CALC.qasm", "w11_campaign_v4/circuits/CALC.qasm"),
        ("CALD", "w11_campaign_v4/circuits/CALD.qasm", "w11_campaign_v4/circuits/CALD.qasm"),
    ]
    prejob_circuits = [
        ("KF0", "w13_campaign_v4_1/protocol/circuits/KF0.qasm", "w13_campaign_v4_1/protocol/circuits/KF0.qasm"),
        ("CALZ", "w13_campaign_v4_1/protocol/circuits/CALZ.qasm", "w13_campaign_v4_1/protocol/circuits/CALZ.qasm"),
        ("CALT", "w13_campaign_v4_1/protocol/circuits/CALT.qasm", "w13_campaign_v4_1/protocol/circuits/CALT.qasm"),
        ("CALZXT", "w13_campaign_v4_1/protocol/circuits/CALZXT.qasm", "w13_campaign_v4_1/protocol/circuits/CALZXT.qasm"),
    ]
    probe_circuits = [
        ("PRB_ALIGN", "w15_campaign_v4_3/USER_PACKAGE/guide/probe_circuits/PRB_ALIGN.qasm",
         "w16_campaign_v4_3_1/USER_PACKAGE/guide/probe_circuits/PRB_ALIGN.qasm"),
        ("PRB_MEMORY", "w15_campaign_v4_3/USER_PACKAGE/guide/probe_circuits/PRB_MEMORY.qasm",
         "w16_campaign_v4_3_1/USER_PACKAGE/guide/probe_circuits/PRB_MEMORY.qasm"),
        ("PRB_PAT", "w15_campaign_v4_3/USER_PACKAGE/guide/probe_circuits/PRB_PAT.qasm",
         "w16_campaign_v4_3_1/USER_PACKAGE/guide/probe_circuits/PRB_PAT.qasm"),
        ("PRB_PATC", "w15_campaign_v4_3/USER_PACKAGE/guide/probe_circuits/PRB_PATC.qasm",
         "w16_campaign_v4_3_1/USER_PACKAGE/guide/probe_circuits/PRB_PATC.qasm"),
        ("probe_manifest", "w15_campaign_v4_3/USER_PACKAGE/guide/probe_circuits/probe_manifest.json",
         "w16_campaign_v4_3_1/USER_PACKAGE/guide/probe_circuits/probe_manifest.json"),
        ("make_probe_qasm", "w15_campaign_v4_3/USER_PACKAGE/guide/probe_circuits/make_probe_qasm.py",
         "w16_campaign_v4_3_1/USER_PACKAGE/guide/probe_circuits/make_probe_qasm.py"),
    ]
    rule_and_core_modules = [
        ("rule_s_v3 (w9)", "w9_rules3/rule_s_v3.py", "w9_rules3/rule_s_v3.py"),
        ("rule_s_v3 (w10)", "w10_tools/analyst/rule_s_v3.py", "w10_tools/analyst/rule_s_v3.py"),
        ("prereg_rule_s_v3 (w9)", "w9_rules3/prereg_rule_s_v3.json", "w9_rules3/prereg_rule_s_v3.json"),
        ("prereg_rule_s_v3 (w10)", "w10_tools/analyst/prereg_rule_s_v3.json", "w10_tools/analyst/prereg_rule_s_v3.json"),
        ("analyst.py", "w10_tools/analyst/analyst.py", "w10_tools/analyst/analyst.py"),
        ("analyst_view.json", "w11_campaign_v4/analyst_view.json", "w11_campaign_v4/analyst_view.json"),
        ("analyst_v41.py", "w13_campaign_v4_1/protocol/analyst_v41.py", "w13_campaign_v4_1/protocol/analyst_v41.py"),
        ("kfg_v41.py", "w13_campaign_v4_1/protocol/kfg_v41.py", "w13_campaign_v4_1/protocol/kfg_v41.py"),
        ("rule_v42_extras.py", "w15_campaign_v4_3/USER_PACKAGE/rule/rule_v42_extras.py",
         "w16_campaign_v4_3_1/USER_PACKAGE/rule/rule_v42_extras.py"),
        ("s3_probe.py", "w15_campaign_v4_3/USER_PACKAGE/guide/ref/s3_probe.py",
         "w16_campaign_v4_3_1/USER_PACKAGE/guide/ref/s3_probe.py"),
        ("export_shots.py", "w10_tools/operator/export_shots.py", "w10_tools/operator/export_shots.py"),
        ("referee.py", "w10_tools/referee/referee.py", "w10_tools/referee/referee.py"),
        ("referee_v4.py", "w11_campaign_v4/referee_v4.py", "w11_campaign_v4/referee_v4.py"),
        ("referee_v41.py", "w13_campaign_v4_1/protocol/referee_v41.py", "w13_campaign_v4_1/protocol/referee_v41.py"),
        ("pub_order_v41.py", "w13_campaign_v4_1/protocol/pub_order_v41.py", "w13_campaign_v4_1/protocol/pub_order_v41.py"),
        ("operator_v41.py", "w13_campaign_v4_1/protocol/operator_v41.py", "w13_campaign_v4_1/protocol/operator_v41.py"),
        ("circuit_audit.py", "w10_tools/referee/circuit_audit.py", "w10_tools/referee/circuit_audit.py"),
        ("isa_audit.py", "w13_campaign_v4_1/package/audit_tests/isa_audit.py",
         "w13_campaign_v4_1/package/audit_tests/isa_audit.py"),
    ]

    groups = {
        "hdirect_delivery": [check_pin_pair(*x) for x in hdirect_items],
        "canaries_4": [check_pin_pair(*x) for x in canaries],
        "prejob_circuits_4": [check_pin_pair(*x) for x in prejob_circuits],
        "probe_circuits_4_plus_manifest": [check_pin_pair(*x) for x in probe_circuits],
        "rule_and_core_modules": [check_pin_pair(*x) for x in rule_and_core_modules],
    }

    # Verify all 13/13 QASM files referenced by w8_hdirect/qasm/manifest.json directly on disk
    w8_manifest = load_json("w8_hdirect/qasm/manifest.json")
    manifest_qasm_checks = []
    for entry in w8_manifest["circuits"]:
        qpath = os.path.join(R6, "w8_hdirect", entry["file"])
        got = sha256_file(qpath)
        manifest_qasm_checks.append({
            "id": entry["id"],
            "role": entry["role"],
            "file": entry["file"],
            "manifest_sha256": entry["sha256"],
            "disk_sha256": got,
            "ok": got == entry["sha256"],
        })
    # Also verify prejob circuit hashes inside campaign_v4_3_1.json["calibration_prejob"]["pubs"] match pins & disk
    prejob_pub_hashes_ok = all(
        c431["pins"][p["circuit"]] == p["sha256"] == sha256_file(os.path.join(R6, p["circuit"]))
        for p in c431["calibration_prejob"]["pubs"]
    )
    # Also verify probe_manifest.json entries match pins & disk
    probe_manifest = load_json("w16_campaign_v4_3_1/USER_PACKAGE/guide/probe_circuits/probe_manifest.json")
    probe_manifest_ok = all(
        c431["pins"][f"w16_campaign_v4_3_1/USER_PACKAGE/guide/probe_circuits/{p['file']}"] == p["sha256"]
        == sha256_file(os.path.join(R6, "w16_campaign_v4_3_1/USER_PACKAGE/guide/probe_circuits", p["file"]))
        for p in probe_manifest["circuits"]
    )

    # Check fixed_members identity between allowlist v4.3 and v4.3.1
    allowlist_fixed_identical = (al431["fixed_members"] == al43["fixed_members"]) and (len(al431["fixed_members"]) == 6)

    # Check jobs/constants/rules/thresholds identity between v4.3 and v4.3.1
    structural_identity = {
        "jobs_identical": c431["jobs"] == c43["jobs"],
        "rule_block_identical": c431["rule"] == c43["rule"],
        "kf_g_block_identical": c431["kf_g"] == c43["kf_g"],
        "order_guard_identical": c431["order_guard"] == c43["order_guard"],
        "calibration_canaries_identical": c431["calibration"] == c43["calibration"],
        "prejob_rules_identical": c431["calibration_prejob"]["rules"] == c43["calibration_prejob"]["rules"],
        "prejob_pubs_identical": c431["calibration_prejob"]["pubs"] == c43["calibration_prejob"]["pubs"],
        "probe_thresholds_identical": (
            c431["operator_chain"]["probe_rules"]["thresholds"]
            == c43["operator_chain"]["probe_rules"]["thresholds"]
        ),
        "sim_region_identical": (
            c431["operator_chain"]["settings"]["layout"]["sim_region"]
            == c43["operator_chain"]["settings"]["layout"]["sim_region"]
        ),
        "budget_caps_reserves_paths_identical": (
            c431["budget"]["caps"] == c43["budget"]["caps"]
            and c431["budget"]["reserves"] == c43["budget"]["reserves"]
            and c431["budget"]["jobs"] == c43["budget"]["jobs"]
            and c431["budget"]["paths"] == c43["budget"]["paths"]
            and c431["budget"]["capB_min_s"] == c43["budget"]["capB_min_s"]
        ),
        "allowlist_fixed_members_identical": allowlist_fixed_identical,
    }

    # Summarize all pin diffs between v4.3 and v4.3.1 (mapping w15 USER_PACKAGE -> w16 USER_PACKAGE)
    def norm_pkg_key(k: str) -> str:
        return k.replace("w15_campaign_v4_3/USER_PACKAGE/", "USER_PACKAGE/").replace(
            "w16_campaign_v4_3_1/USER_PACKAGE/", "USER_PACKAGE/"
        )

    map43 = {norm_pkg_key(k): v for k, v in c43["pins"].items()}
    map431 = {norm_pkg_key(k): v for k, v in c431["pins"].items()}
    changed_pins = sorted(k for k in set(map43) & set(map431) if map43[k] != map431[k])
    added_pins = sorted(set(map431) - set(map43))
    removed_pins = sorted(set(map43) - set(map431))

    res["v4_3_to_v4_3_1_continuity"] = {
        "all_groups_identical": all(all(item["identical"] for item in grp) for grp in groups.values()),
        "groups": groups,
        "w8_13_qasm_circuits_all_ok": len(manifest_qasm_checks) == 13 and all(x["ok"] for x in manifest_qasm_checks),
        "w8_13_qasm_circuits": manifest_qasm_checks,
        "prejob_pub_hashes_ok": prejob_pub_hashes_ok,
        "probe_manifest_ok": probe_manifest_ok,
        "structural_identity": structural_identity,
        "pin_delta_summary": {
            "changed_normalized_pins": changed_pins,
            "added_normalized_pins": added_pins,
            "removed_normalized_pins": removed_pins,
        },
    }

    # 4. Cross-reference v_eval6/results.json and v_h7plus_check/results.json
    ve6 = load_json("verification/v_eval6/results.json")
    ve6_sha = sha256_file(os.path.join(R6, "verification/v_eval6/results.json"))
    vh7 = load_json("verification/v_h7plus_check/results.json")
    vh7_sha = sha256_file(os.path.join(R6, "verification/v_h7plus_check/results.json"))

    # Verify every input hash recorded in v_h7plus_check still matches disk
    vh7_inputs_check = {}
    for rel, want in vh7["inputs_sha256"].items():
        got = sha256_file(os.path.join(R6, rel))
        vh7_inputs_check[rel] = {"recorded": want, "disk": got, "ok": got == want}

    prejob_thr_h7 = {
        k: {
            "registered": vh7["prejob"]["X_exact"]["thresholds"][k]["registered"],
            "rederived": vh7["prejob"]["X_exact"]["thresholds"][k]["rederived"],
            "v4_3_1_reg": c431["calibration_prejob"]["rules"][k]["count_threshold"],
        }
        for k in ("S_leak", "S_q0", "S_q1")
    }
    prejob_thr_exact = all(
        v["registered"] == v["rederived"] == v["v4_3_1_reg"]
        for v in prejob_thr_h7.values()
    ) and (
        prejob_thr_h7["S_leak"]["v4_3_1_reg"] == 92
        and prejob_thr_h7["S_q0"]["v4_3_1_reg"] == 193
        and prejob_thr_h7["S_q1"]["v4_3_1_reg"] == 192
    )

    res["cross_references"] = {
        "v_eval6": {
            "file": "verification/v_eval6/results.json",
            "sha256": ve6_sha,
            "matches_design_screen_pin": ve6_sha == c431["design_screens"]["verification/v_eval6/results.json"],
            "verdict": ve6["verdict"],
            "H1_verdict": ve6["criteria"]["H1"]["verdict"],
            "H7_verdict": ve6["criteria"]["H7"]["verdict"],
            "v4_3_registration_sha256": ve6["registration_sha256"],
        },
        "v_h7plus_check": {
            "file": "verification/v_h7plus_check/results.json",
            "sha256": vh7_sha,
            "matches_v_eval6_input_sha": vh7_sha == ve6["inputs"]["v_h7plus_check"]["results_json_sha256"],
            "verdict": vh7["verdict"],
            "configs_mine_n": vh7["configs"]["mine"]["n"],
            "configs_mine_max_abs_d_eta": vh7["configs"]["mine"]["max_abs_d_eta"],
            "points_mine_n": vh7["points"]["mine"]["n"],
            "points_mine_max_abs_dP_rs": vh7["points"]["mine"]["max_abs_dP_rs"],
            "n8192_mine_max_abs_dP": vh7["n8192"]["mine"]["max_abs_dP"],
            "n8192_prod_max_abs_dP": vh7["n8192"]["prod"]["max_abs_dP"],
            "n8192_false_cert": vh7["n8192"]["mine"]["false_cert"] + vh7["n8192"]["prod"]["false_cert"],
            "prejob_thresholds": prejob_thr_h7,
            "prejob_thresholds_exact_92_193_192": prejob_thr_exact,
            "all_inputs_still_match_disk": all(v["ok"] for v in vh7_inputs_check.values()),
            "inputs_check": vh7_inputs_check,
        },
    }

    h1_ok = (
        all_baselines_ok
        and res["pins_and_package"]["n_pins"] == 77
        and not pin_mismatches
        and res["pins_and_package"]["user_package_tree_digest_ok"]
        and res["pins_and_package"]["user_package_all_pinned"]
        and not pkg_bytecode_or_symlink
        and res["v4_3_to_v4_3_1_continuity"]["all_groups_identical"]
        and res["v4_3_to_v4_3_1_continuity"]["w8_13_qasm_circuits_all_ok"]
        and prejob_pub_hashes_ok
        and probe_manifest_ok
        and all(structural_identity.values())
    )
    h7_ok = (
        h1_ok
        and res["cross_references"]["v_eval6"]["matches_design_screen_pin"]
        and res["cross_references"]["v_h7plus_check"]["verdict"] == "CONFIRMED"
        and res["cross_references"]["v_h7plus_check"]["matches_v_eval6_input_sha"]
        and res["cross_references"]["v_h7plus_check"]["all_inputs_still_match_disk"]
        and prejob_thr_exact
        and res["cross_references"]["v_h7plus_check"]["configs_mine_max_abs_d_eta"] <= 0.005
        and res["cross_references"]["v_h7plus_check"]["points_mine_max_abs_dP_rs"] <= 0.05
        and res["cross_references"]["v_h7plus_check"]["n8192_mine_max_abs_dP"] == 0.0
    )

    res["verdicts"] = {
        "H1": "MET" if h1_ok else "NOT_MET",
        "H7": "MET" if h7_ok else "NOT_MET",
    }

    out_path = os.path.join(OUT_DIR, "v1_h1_h7.json")
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(res, fh, indent=2, sort_keys=True)

    print(f"H1={res['verdicts']['H1']}  H7={res['verdicts']['H7']}")
    print(f"baselines_ok={all_baselines_ok}  pins={res['pins_and_package']['n_pins_ok']}/{res['pins_and_package']['n_pins']}")
    print(f"pkg_files={res['pins_and_package']['user_package_n_files']} tree_ok={res['pins_and_package']['user_package_tree_digest_ok']}")
    print(f"continuity_groups_identical={res['v4_3_to_v4_3_1_continuity']['all_groups_identical']} w8_13_qasm_ok={res['v4_3_to_v4_3_1_continuity']['w8_13_qasm_circuits_all_ok']}")
    print(f"changed_pins={changed_pins}")
    print(f"added_pins={added_pins}")
    print(f"removed_pins={removed_pins}")
    print(f"v_h7plus: verdict={vh7['verdict']} max_d_eta={vh7['configs']['mine']['max_abs_d_eta']:.6f} max_dP={vh7['points']['mine']['max_abs_dP_rs']:.5f} n8192_dP={vh7['n8192']['mine']['max_abs_dP']:.4f} prejob_92_193_192={prejob_thr_exact}")
    return 0 if (h1_ok and h7_ok) else 1


if __name__ == "__main__":
    sys.exit(main())
