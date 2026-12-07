#!/usr/bin/env python3
"""Independent V-eval6 H7 Pin Continuity & Frozen v4.3 Integrity Check."""
from __future__ import annotations

import hashlib
import json
import os
import sys

R6 = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
REG_V43 = os.path.join(R6, "w15_campaign_v4_3/campaign_v4_3.json")
REG_V41 = os.path.join(R6, "w13_campaign_v4_1/campaign_v4_1.json")
V_H7PLUS = os.path.join(R6, "verification/v_h7plus_check/results.json")
EXPECTED_V43_SHA = "668b8444aa1ed8e2acc5078b9cdb19bd6738a88a9ead205f667c228e5935fb48"
OUT_JSON = os.path.join(R6, "verification/v_eval6_parts/H8/out/t1_h7_continuity.json")


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(path: str) -> str:
    with open(path, "rb") as fh:
        return sha256_bytes(fh.read())


def main() -> int:
    v43_sha = sha256_file(REG_V43)
    v41_sha = sha256_file(REG_V41)
    h7_sha = sha256_file(V_H7PLUS)

    with open(REG_V43) as fh:
        c43 = json.load(fh)
    with open(REG_V41) as fh:
        c41 = json.load(fh)
    with open(V_H7PLUS) as fh:
        h7 = json.load(fh)

    # 1. Verify all 75 pins in campaign_v4_3.json
    pins43 = c43["pins"]
    pin_mismatches = []
    for rel, want in sorted(pins43.items()):
        p = os.path.join(R6, rel)
        if not os.path.isfile(p):
            pin_mismatches.append({"file": rel, "error": "missing"})
        else:
            got = sha256_file(p)
            if got != want:
                pin_mismatches.append({"file": rel, "want": want, "got": got})

    # 2. Verify USER_PACKAGE tree (36 files + aggregate digest)
    pkg_root = os.path.join(R6, c43["hardware_package"]["package_tree"]["root"])
    pkg_files = []
    bytecode_in_pkg = []
    for dp, dn, fs in os.walk(pkg_root, followlinks=False):
        for d in list(dn):
            if d == "__pycache__":
                bytecode_in_pkg.append(os.path.relpath(os.path.join(dp, d), R6))
        for f in fs:
            fp = os.path.join(dp, f)
            rel = os.path.relpath(fp, R6)
            if f.endswith((".pyc", ".pyo")):
                bytecode_in_pkg.append(rel)
            else:
                pkg_files.append(rel)
    pkg_files.sort()
    tree_lines = "".join(f"{rel}:{sha256_file(os.path.join(R6, rel))}\n" for rel in pkg_files)
    pkg_digest_got = sha256_bytes(tree_lines.encode("utf-8"))
    pkg_digest_want = c43["hardware_package"]["package_tree"]["digest"]
    pkg_unpinned = [rel for rel in pkg_files if rel not in pins43]

    # 3. Verify H-direct circuits (10 targets + 2 KAT + 1 KF) continuity
    man_rel = "w8_hdirect/qasm/manifest.json"
    man_sha_disk = sha256_file(os.path.join(R6, man_rel))
    man_sha_v43 = pins43[man_rel]
    man_sha_v41 = c41["pins"][man_rel]
    man_sha_h7 = h7["inputs_sha256"][man_rel]

    with open(os.path.join(R6, man_rel)) as fh:
        man = json.load(fh)

    delivered_checks = []
    delivered_mismatches = []
    role_counts = {"target": 0, "kat": 0, "kf": 0}
    for entry in man["circuits"]:
        cid = entry["id"]
        role = entry["role"]
        rel_qasm = os.path.join("w8_hdirect", entry["file"])
        want = entry["sha256"]
        got = sha256_file(os.path.join(R6, rel_qasm))
        ok = (got == want)
        role_counts[role] = role_counts.get(role, 0) + 1
        delivered_checks.append({
            "id": cid, "role": role, "file": rel_qasm, "sha256": got, "manifest_match": ok
        })
        if not ok:
            delivered_mismatches.append(cid)

    # Check Job A & Job B PUB lists (IDs, roles, shots) match exactly between v4.1 and v4.3
    def job_pubs(c):
        return {
            j["name"]: [(p["id"], p["role"], int(p["shots"])) for p in j["pubs"]]
            for j in c["jobs"]
        }

    pubs41 = job_pubs(c41)
    pubs43 = job_pubs(c43)
    jobs_pubs_identical = (pubs41 == pubs43)

    # Verify every target/kat/kf ID in jobs A and B is in manifest.json
    man_ids_by_role = {e["id"]: e["role"] for e in man["circuits"]}
    cal_ids = set(c43["calibration"]["circuits"].keys())
    job_id_coverage_ok = True
    for jname, plist in pubs43.items():
        for cid, role, shots in plist:
            if role in ("target", "kat", "kf"):
                if man_ids_by_role.get(cid) != role:
                    job_id_coverage_ok = False
            elif role == "cal":
                if cid not in cal_ids:
                    job_id_coverage_ok = False

    # 4. Calibration canary circuits (CALA..CALD) continuity
    cal_checks = {}
    for cid, rel in sorted(c43["calibration"]["circuits"].items()):
        sha_disk = sha256_file(os.path.join(R6, rel))
        sha_43 = pins43.get(rel)
        sha_41 = c41["pins"].get(rel)
        pat_43 = c43["calibration"]["patterns"][cid]
        pat_41 = c41["calibration"]["patterns"][cid]
        cal_checks[cid] = {
            "file": rel,
            "sha256_disk": sha_disk,
            "sha256_v43": sha_43,
            "sha256_v41": sha_41,
            "pattern_identical": pat_43 == pat_41,
            "all_match": (sha_disk == sha_43 == sha_41) and (pat_43 == pat_41),
        }

    # 5. Calibration pre-job circuits (KF0, CALZ, CALT, CALZXT) + rules continuity
    pre43 = {p["id"]: p for p in c43["calibration_prejob"]["pubs"]}
    pre41 = {p["id"]: p for p in c41["calibration_prejob"]["pubs"]}
    prejob_checks = {}
    for pid in ("KF0", "CALZ", "CALT", "CALZXT"):
        p43 = pre43[pid]
        p41 = pre41[pid]
        rel = p43["circuit"]
        sha_disk = sha256_file(os.path.join(R6, rel))
        sha_pin43 = pins43.get(rel)
        sha_pin41 = c41["pins"].get(rel)
        prejob_checks[pid] = {
            "file": rel,
            "sha256_disk": sha_disk,
            "sha256_v43_block": p43["sha256"],
            "sha256_v43_pin": sha_pin43,
            "sha256_v41_block": p41["sha256"],
            "sha256_v41_pin": sha_pin41,
            "shots_match": p43["shots"] == p41["shots"] == 2048,
            "expected_cell_match": p43["expected_cell"] == p41["expected_cell"],
            "all_match": (
                sha_disk == p43["sha256"] == sha_pin43 == p41["sha256"] == sha_pin41
                and p43["shots"] == p41["shots"]
                and p43["expected_cell"] == p41["expected_cell"]
            ),
        }

    prejob_rules43 = {
        k: (v["count_threshold"], v["denominator"], v["circuit"])
        for k, v in c43["calibration_prejob"]["rules"].items()
    }
    prejob_rules41 = {
        k: (v["count_threshold"], v["denominator"], v["circuit"])
        for k, v in c41["calibration_prejob"]["rules"].items()
    }
    prejob_rules_identical = (
        prejob_rules43 == prejob_rules41
        and prejob_rules43["S_leak"][0] == 92
        and prejob_rules43["S_q0"][0] == 193
        and prejob_rules43["S_q1"][0] == 192
    )

    # 6. Shared core modules between v_h7plus_check, v4.1, and v4.3
    shared_mods = [
        "w9_rules3/rule_s_v3.py",
        "w9_rules3/prereg_rule_s_v3.json",
        "w8_hdirect/compile_hdirect.py",
        "w8_hdirect/qasm/manifest.json",
        "w13_campaign_v4_1/protocol/kfg_v41.py",
        "w13_campaign_v4_1/protocol/prejob_v41.py",
    ]
    shared_mod_checks = {}
    for rel in shared_mods:
        sd = sha256_file(os.path.join(R6, rel))
        s43 = pins43.get(rel)
        s41 = c41["pins"].get(rel)
        sh7 = h7["inputs_sha256"].get(rel)
        shared_mod_checks[rel] = {
            "disk": sd, "v43": s43, "v41": s41, "v_h7plus_check": sh7,
            "all_match": (sd == s43 == s41 == sh7),
        }

    # Check v_h7plus_check verified campaign_v4_1.json matches disk v4.1
    h7_v41_match = (h7["inputs_sha256"]["w13_campaign_v4_1/campaign_v4_1.json"] == v41_sha)

    # 7. Extract H7+ quantitative evidence from verification/v_h7plus_check/results.json
    h7_summary = {
        "results_json_sha256": h7_sha,
        "verdict": h7["verdict"],
        "v41_registration_match": h7_v41_match,
        "configs_n": h7["configs"]["mine"]["n"],
        "configs_shots_total_mine": h7["configs"]["mine"]["shots_total"],
        "configs_max_abs_d_eta_mine": h7["configs"]["mine"]["max_abs_d_eta"],
        "configs_max_abs_d_eta_ci95_mine": h7["configs"]["mine"]["max_abs_d_eta_ci95_bound"],
        "configs_max_abs_d_eta_prod": h7["configs"]["prod"]["max_abs_d_eta"],
        "eta_tolerance": 0.005,
        "eta_within_tolerance": (
            h7["configs"]["mine"]["max_abs_d_eta"] <= 0.005
            and h7["configs"]["mine"]["max_abs_d_eta_ci95_bound"] <= 0.005
        ),
        "steep_points_n": h7["points"]["mine"]["n"],
        "steep_max_abs_dP_rs_mine": h7["points"]["mine"]["max_abs_dP_rs"],
        "steep_max_abs_ci95_rs_mine": h7["points"]["mine"]["max_abs_ci95_bound_rs"],
        "steep_max_abs_dP_rs_prod": h7["points"]["prod"]["max_abs_dP_rs"],
        "dP_tolerance": 0.05,
        "dP_within_tolerance": (
            h7["points"]["mine"]["max_abs_dP_rs"] <= 0.05
            and h7["points"]["mine"]["max_abs_ci95_bound_rs"] <= 0.05
        ),
        "false_cert_steep_mine": h7["points"]["mine"]["false_cert_rs"],
        "false_cert_steep_direct_mine": h7["points"]["mine"]["false_cert_direct"],
        "n8192_rechecked_entry": next(
            r for r in h7["rechecked"] if "N = 8,192 (36 keyed" in r["quantity"]
        ),
        "prejob_rechecked_entry": next(
            r for r in h7["rechecked"] if "Calibration pre-job circuits" in r["quantity"]
        ),
    }

    # Check N=8192 exact numbers inside h7['n8192'] if present
    if "n8192" in h7:
        n8 = h7["n8192"]
        h7_summary["n8192_detail"] = n8

    all_ok = (
        v43_sha == EXPECTED_V43_SHA
        and len(pin_mismatches) == 0
        and len(pkg_files) == 36
        and pkg_digest_got == pkg_digest_want
        and len(pkg_unpinned) == 0
        and len(bytecode_in_pkg) == 0
        and man_sha_disk == man_sha_v43 == man_sha_v41 == man_sha_h7
        and role_counts == {"target": 10, "kat": 2, "kf": 1}
        and len(delivered_mismatches) == 0
        and jobs_pubs_identical
        and job_id_coverage_ok
        and all(v["all_match"] for v in cal_checks.values())
        and all(v["all_match"] for v in prejob_checks.values())
        and prejob_rules_identical
        and all(v["all_match"] for v in shared_mod_checks.values())
        and h7_v41_match
        and h7["verdict"] == "CONFIRMED"
        and h7_summary["eta_within_tolerance"]
        and h7_summary["dP_within_tolerance"]
    )

    out = {
        "test": "t1_h7_continuity",
        "ok": all_ok,
        "h7_carry_forward_verdict": "MET" if all_ok else "NOT MET",
        "frozen_v43": {
            "path": "w15_campaign_v4_3/campaign_v4_3.json",
            "sha256": v43_sha,
            "expected_sha256": EXPECTED_V43_SHA,
            "match": v43_sha == EXPECTED_V43_SHA,
            "n_pins": len(pins43),
            "pin_mismatches": pin_mismatches,
        },
        "user_package": {
            "n_files": len(pkg_files),
            "expected_n_files": 36,
            "digest": pkg_digest_got,
            "expected_digest": pkg_digest_want,
            "digest_match": pkg_digest_got == pkg_digest_want,
            "unpinned_files": pkg_unpinned,
            "bytecode_found": bytecode_in_pkg,
        },
        "hdirect_manifest_continuity": {
            "manifest_sha256_disk": man_sha_disk,
            "manifest_sha256_v43": man_sha_v43,
            "manifest_sha256_v41": man_sha_v41,
            "manifest_sha256_h7plus": man_sha_h7,
            "all_match": (man_sha_disk == man_sha_v43 == man_sha_v41 == man_sha_h7),
            "role_counts": role_counts,
            "delivered_mismatches": delivered_mismatches,
            "delivered_circuits": delivered_checks,
            "jobs_pubs_identical_v41_v43": jobs_pubs_identical,
            "job_id_coverage_ok": job_id_coverage_ok,
        },
        "calibration_canary_continuity": cal_checks,
        "calibration_prejob_continuity": {
            "circuits": prejob_checks,
            "rules_v43": prejob_rules43,
            "rules_identical_to_v41_and_92_193_192": prejob_rules_identical,
        },
        "shared_module_continuity": shared_mod_checks,
        "v_h7plus_check_summary": h7_summary,
    }
    os.makedirs(os.path.dirname(OUT_JSON), exist_ok=True)
    with open(OUT_JSON, "w") as fh:
        json.dump(out, fh, indent=1)
    print(json.dumps({
        "ok": all_ok,
        "h7_verdict": out["h7_carry_forward_verdict"],
        "v43_sha_match": v43_sha == EXPECTED_V43_SHA,
        "pins": f"{len(pins43) - len(pin_mismatches)}/{len(pins43)}",
        "user_pkg": f"{len(pkg_files)}/36 digest_ok={pkg_digest_got == pkg_digest_want}",
        "delivered_hdirect": f"{len(delivered_checks) - len(delivered_mismatches)}/{len(delivered_checks)} roles={role_counts}",
        "cal_canaries": sum(v["all_match"] for v in cal_checks.values()),
        "prejob_circuits": sum(v["all_match"] for v in prejob_checks.values()),
        "prejob_rules_ok": prejob_rules_identical,
        "shared_mods_ok": all(v["all_match"] for v in shared_mod_checks.values()),
        "h7plus_verdict": h7["verdict"],
        "max_abs_d_eta": h7_summary["configs_max_abs_d_eta_mine"],
        "max_abs_dP_rs": h7_summary["steep_max_abs_dP_rs_mine"],
    }, indent=2))
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
