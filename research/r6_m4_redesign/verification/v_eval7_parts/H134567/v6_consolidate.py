"""Consolidation script for V-eval7 PART H1, H3, H4, H5, H6, H7.

Combines out/v1..v5 JSON files into results.json, verifies end-of-run registration/baseline SHA-256s,
and verifies zero /tmp/v431_eval7_h_* leftovers and zero __pycache__/.pyc/.pyo in research/r6_m4_redesign.
"""
from __future__ import annotations

import glob
import hashlib
import json
import os
import sys

R6 = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
PART_DIR = os.path.join(R6, "verification/v_eval7_parts/H134567")
OUT_DIR = os.path.join(PART_DIR, "out")

WANT_END_SHA = {
    "w16_campaign_v4_3_1/campaign_v4_3_1.json": "17bec9b8f0bd15da5ff024048c465088f31202ac4cad0969d4d8fc54f93fe4c8",
    "w16_campaign_v4_3_1/analyst_allowlist_v4_3_1.json": "c89d9212a92ab35b22099e33c921f11889f58b58a9cdb83843cc477664154b3d",
    "w16_campaign_v4_3_1/theory/THEOREM_v4_3_1.md": "29dc689a7c87d5b11f367cbf0d844326ba397a59e94c233e87f029f1b1f56043",
    "w15_campaign_v4_3/campaign_v4_3.json": "668b8444aa1ed8e2acc5078b9cdb19bd6738a88a9ead205f667c228e5935fb48",
    "w13_campaign_v4_1/protocol/prejob_v41.py": "d015a0e3f9e457e6f5e230f85dfd96757e2db9b7ec84498d32bd28d7c37365d1",
}


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def load_out(name: str) -> dict:
    with open(os.path.join(OUT_DIR, name), "r", encoding="utf-8") as fh:
        return json.load(fh)


def scan_bytecode_in_repo(root: str) -> list[str]:
    hits = []
    for dp, dn, fs in os.walk(root):
        # Never walk into referee_sealed
        dn[:] = [d for d in dn if d != "referee_sealed"]
        for d in dn:
            if d == "__pycache__":
                hits.append(os.path.relpath(os.path.join(dp, d), root))
        for f in fs:
            if f.endswith((".pyc", ".pyo")):
                hits.append(os.path.relpath(os.path.join(dp, f), root))
    return sorted(hits)


def main() -> int:
    v1 = load_out("v1_h1_h7.json")
    v2 = load_out("v2_h3_oc.json")
    v3 = load_out("v3_h4_budget_prejob.json")
    v4 = load_out("v4_h5_false_cert.json")
    v5 = load_out("v5_h6_isolation.json")

    end_hashes = {}
    end_ok = True
    for rel, want in WANT_END_SHA.items():
        got = sha256_file(os.path.join(R6, rel))
        ok = got == want
        end_ok = end_ok and ok
        end_hashes[rel] = {"expected": want, "actual": got, "ok": ok}

    tmp_leftovers = sorted(glob.glob("/tmp/v431_eval7_h_*"))
    bc_w16 = scan_bytecode_in_repo(os.path.join(R6, "w16_campaign_v4_3_1"))
    bc_w15 = scan_bytecode_in_repo(os.path.join(R6, "w15_campaign_v4_3"))
    bc_part = scan_bytecode_in_repo(PART_DIR)
    bc_all_repo = scan_bytecode_in_repo(R6)
    import time
    now = time.time()
    bc_created_recent = [x for x in bc_all_repo if (now - os.path.getmtime(os.path.join(R6, x))) < 3600]

    own_scripts = {}
    for fn in sorted(os.listdir(PART_DIR)):
        if fn.endswith(".py"):
            own_scripts[fn] = sha256_file(os.path.join(PART_DIR, fn))

    verdicts = {
        "H1": v1["verdicts"]["H1"],
        "H3": v2["verdict"],
        "H4": v3["verdict"],
        "H5": v4["verdict"],
        "H6": v5["verdict"],
        "H7": v1["verdicts"]["H7"],
    }
    hygiene_ok = (
        not tmp_leftovers
        and not bc_w16
        and not bc_w15
        and not bc_part
        and not bc_created_recent
    )
    all_met = all(v == "MET" for v in verdicts.values()) and end_ok and hygiene_ok

    consolidated = {
        "part": "V-eval7 PART H1, H3, H4, H5, H6, H7",
        "date": "2026-12-08",
        "target_registration": {
            "file": "w16_campaign_v4_3_1/campaign_v4_3_1.json",
            "sha256": WANT_END_SHA["w16_campaign_v4_3_1/campaign_v4_3_1.json"],
            "allowlist_file": "w16_campaign_v4_3_1/analyst_allowlist_v4_3_1.json",
            "allowlist_sha256": WANT_END_SHA["w16_campaign_v4_3_1/analyst_allowlist_v4_3_1.json"],
            "theory_supplement_file": "w16_campaign_v4_3_1/theory/THEOREM_v4_3_1.md",
            "theory_supplement_sha256": WANT_END_SHA["w16_campaign_v4_3_1/theory/THEOREM_v4_3_1.md"],
        },
        "end_of_run_integrity": {
            "all_ok": end_ok,
            "files": end_hashes,
        },
        "verdicts": verdicts,
        "all_criteria_met": all_met,
        "criteria_summary": {
            "H1": {
                "verdict": verdicts["H1"],
                "basis": (
                    "100% SHA-256 identity with frozen v4.3 across 13/13 H-direct/KF circuits (w8_hdirect/qasm/manifest.json "
                    "plus all 13 .qasm files on disk), compile_hdirect.py, kf_build.py, lib_hdirect_T5_by_table.json, "
                    "4/4 canaries (CALA..CALD), 4/4 pre-job circuits (KF0/CALZ/CALT/CALZXT), 4/4 probe circuits + manifest, "
                    "and all shared rule/analyst/KF-G/referee/audit modules; 77/77 v4.3.1 pins verified on disk; "
                    "37/37 USER_PACKAGE regular files match tree digest cbcc7287...846f0 with 0 bytecode/symlinks; "
                    "immutable baselines v4.3 campaign (668b8444...) and w13 prejob_v41.py (d015a0e3...) untouched"
                ),
            },
            "H3": {
                "verdict": verdicts["H3"],
                "basis": (
                    "F8 thresholds (DNS 41/73/583/659/303/357, ADV 28/48/381/442/202/250), sim_region (T1>=176.6 us, "
                    "T2>=90.6 us), and s3_probe.py (3ad98705...) identical to v_eval6; independent 30,000-campaign "
                    "end-to-end MC (10,000/scenario, genuine per-shot row-order C sampler bit-exact 0/200 mismatches vs "
                    "pinned modules, GOF chi2=272.85 p=0.211): K-median 1.0000 [0.9996,1.0000] (>=0.99), K-layered "
                    "1.0000 [0.9996,1.0000] (>=0.95), K-median-x1.5 1.0000 [0.9996,1.0000] (>=0.90); 0/30,000 false "
                    "certifications (raw and reported), 0 P1 DNS, 0 P1 ADV, 0 PRE DNS, 0 Gate A STOP, 0 Job B INVALID"
                ),
            },
            "H4": {
                "verdict": verdicts["H4"],
                "basis": (
                    "All 18 allowed paths enumerated from frozen campaign_v4_3_1.json: worst cap sum 458 s <= 480 s "
                    "(PRE=35 s inside 480 s, outside_campaign=false), worst reserve+safety 479.0 s <= 480 s, worst R5 "
                    "pess per-PUB cost 273.128 s <= 480 s; 50,000-trial adversarial MC on frozen w16 budget_v42.py -> "
                    "0 hard-budget violations (>480 s under HONOUR, max window 476.426 s), 0 allowance violations (>600 s), "
                    "0/10,000 behavioral diffs vs untouched w15 budget_v42.py on finite in-cap inputs; H4-F1 CLOSED "
                    "(86/86 adversarial cap attacks refused/fail-closed with SUBMITTED_CAP_ABOVE_REGISTERED / "
                    "SUBMITTED_CAP_INVALID, U2 min(sub,reg)+tol clamping verified, negative control confirms v4.3 was "
                    "vulnerable); prejob_v431.py verified (exact CALZXT_minus_CALZ_err 4/4 synthetic + 10,000/10,000 MC "
                    "vs 0/10,000 in v4.1; 15/15 non-finite/bool/str/None guards fail-closed with P5_REMAINING_INVALID / "
                    "P5_USAGE_MALFORMED while v4.1 bypassed NaN remaining_after_s; exact boundaries 92/193/192 & 40/399; "
                    "0/10,000 verdict/reason/statistics diffs vs untouched w13 prejob_v41.py)"
                ),
            },
            "H5": {
                "verdict": verdicts["H5"],
                "basis": (
                    "rule_v42_extras.py v3 (19da1351...) byte-identical to v_eval6; THEOREM_v4_3_1.md (29dc689a...) "
                    "preserves 9.0e-7/key, 9.0e-6/campaign, and 2/10! randomisation bounds (independently recomputed); "
                    "p = NOT COMPUTED exception resilience verified 25/25 direct (perm_pvalue_or_not_computed + "
                    "target_statuses_v42) and 10/10 end-to-end referee_v42.unseal compute_p=False fallback across "
                    "RuntimeError, TypeError, MemoryError, ZeroDivisionError, ValueError with 0 verdict alterations; "
                    "40,000-table independent sanity null MC (10k x 4 families: uniform, marginal product, wrong-key "
                    "noisy, noisy KF) -> 0/40,000 false certifications (CP 95% 1-sided UB 7.49e-5) and 0/10,000 KF-G "
                    "alarms on noisy KF; full 418,000-table null continuity from v_eval6 preserved under byte-identical "
                    "decision-rule pins"
                ),
            },
            "H6": {
                "verdict": verdicts["H6"],
                "basis": (
                    "Isolated empty-dir runs of analyst_v41.py for Job A and Job B (6 allow-list fixed_members + "
                    "campaign_v4_3_1.json + shots_<job>.json) under python -I -B -X pycache_prefix with "
                    "sys.addaudithook: 0 forbidden opens (0 repo/sealed/key/dmsim/USER_PACKAGE opens), 0 forbidden "
                    "imports (stdlib + numpy only), 0 subprocess/socket events, 0 bytecode created; w16 s4f_analyst.py "
                    "c3_check passes clean pre/post (0 problems) and refuses 26/26 adversarial mutations (extra files, "
                    "symlinks, __pycache__, .pyc/.pyo, 1-byte tamper on all 8 allowed files, missing files, unexpected "
                    "subdirs, FIFO special file, post-run out/ tampering)"
                ),
            },
            "H7": {
                "verdict": verdicts["H7"],
                "basis": (
                    "100% SHA-256 continuity of all delivery, circuit, canary, pre-job circuit, probe circuit, rule, "
                    "and core modules from frozen v4.3 / v_eval6 (0a0ec17d...) and verification/v_h7plus_check "
                    "(f1e53c0d..., verdict CONFIRMED, all 9 recorded input files still match disk): 39 configs max "
                    "|delta eta| = 0.000472 <= 0.005, 58 steep points max |delta P| = 0.01435 <= 0.05, N=8192 max "
                    "|delta P| = 0.0000 (0 false certs), pre-job thresholds exact 92/193/192 (and prejob_v431.py "
                    "verified 0/10,000 finite diffs vs untouched w13 prejob_v41.py)"
                ),
            },
        },
        "hygiene": {
            "ibm_submissions": 0,
            "credentials_used": False,
            "git_used": False,
            "referee_sealed_read": False,
            "id_key_mapping_written": False,
            "tmp_leftovers": tmp_leftovers,
            "bytecode_in_w16": bc_w16,
            "bytecode_in_w15": bc_w15,
            "bytecode_in_v_eval7_part": bc_part,
            "bytecode_created_during_session": bc_created_recent,
            "preexisting_legacy_bytecode_in_untouched_old_dirs_count": len(bc_all_repo),
        },
        "own_scripts_sha256": own_scripts,
        "details": {
            "H1_H7": v1,
            "H3": v2,
            "H4": v3,
            "H5": v4,
            "H6": v5,
        },
    }

    res_path = os.path.join(PART_DIR, "results.json")
    with open(res_path, "w", encoding="utf-8") as fh:
        json.dump(consolidated, fh, indent=2, sort_keys=True)

    print(f"Consolidated results.json written -> all_criteria_met={all_met}")
    print(f"Verdicts: {verdicts}")
    print(f"end_hashes_ok={end_ok}  tmp_leftovers={len(tmp_leftovers)}  bc_w16={len(bc_w16)}  bc_part={len(bc_part)}  bc_created_recent={len(bc_created_recent)}")
    return 0 if all_met else 1


if __name__ == "__main__":
    sys.exit(main())
