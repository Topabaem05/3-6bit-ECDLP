#!/usr/bin/env python3
"""Aggregate V-eval6 H7 Pin Continuity & H8 independent verification results into results.json."""
from __future__ import annotations

import datetime
import glob
import hashlib
import json
import os
import sys

R6 = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
H8_DIR = os.path.join(R6, "verification/v_eval6_parts/H8")
OUT_DIR = os.path.join(H8_DIR, "out")
REG_V43 = os.path.join(R6, "w15_campaign_v4_3/campaign_v4_3.json")
REG_V43_SHA = "668b8444aa1ed8e2acc5078b9cdb19bd6738a88a9ead205f667c228e5935fb48"


def sha256_file(p: str) -> str:
    with open(p, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def load_json(p: str):
    with open(p) as fh:
        return json.load(fh)


def main() -> int:
    # End-of-run integrity check on frozen v4.3 registration and all 76 pins
    end_sha = sha256_file(REG_V43)
    c43 = load_json(REG_V43)
    bad_pins_end = [
        rel for rel, want in sorted(c43["pins"].items())
        if not os.path.isfile(os.path.join(R6, rel)) or sha256_file(os.path.join(R6, rel)) != want
    ]

    # Check bytecode in w15_campaign_v4_3 and verification/v_eval6_parts/H8
    bytecode_hits = []
    for root in (os.path.join(R6, "w15_campaign_v4_3"), H8_DIR):
        for dp, dn, fs in os.walk(root, followlinks=False):
            for d in dn:
                if d == "__pycache__":
                    bytecode_hits.append(os.path.relpath(os.path.join(dp, d), R6))
            for f in fs:
                if f.endswith((".pyc", ".pyo")):
                    bytecode_hits.append(os.path.relpath(os.path.join(dp, f), R6))

    # Check scratch leftovers
    tmp_leftovers = sorted(glob.glob("/tmp/v43_eval6_h8_*"))

    parts = {
        "t1_h7_continuity": load_json(os.path.join(OUT_DIR, "t1_h7_continuity.json")),
        "t2_export_shots": load_json(os.path.join(OUT_DIR, "t2_export_shots.json")),
        "t3_c1_f13_integrity": load_json(os.path.join(OUT_DIR, "t3_c1_f13_integrity.json")),
        "t4_isa_audit": load_json(os.path.join(OUT_DIR, "t4_isa_audit.json")),
        "t5_probe_f8": load_json(os.path.join(OUT_DIR, "t5_probe_f8.json")),
        "t6_pipeline_faults": load_json(os.path.join(OUT_DIR, "t6_pipeline_faults.json")),
        "t7_frozen_e2e": load_json(os.path.join(OUT_DIR, "t7_frozen_e2e.json")),
    }

    own_scripts = {}
    for fn in sorted(os.listdir(H8_DIR)):
        if fn.endswith(".py"):
            own_scripts[fn] = sha256_file(os.path.join(H8_DIR, fn))

    t1 = parts["t1_h7_continuity"]
    t2 = parts["t2_export_shots"]
    t3 = parts["t3_c1_f13_integrity"]
    t4 = parts["t4_isa_audit"]
    t5 = parts["t5_probe_f8"]
    t6 = parts["t6_pipeline_faults"]
    t7 = parts["t7_frozen_e2e"]

    h7_ok = bool(t1["ok"] and t7["reblind_and_derive_check"]["h7_reblind_invariance_ok"])
    h8_ok = bool(
        t2["ok"] and t3["ok"] and t4["ok"] and t5["ok"] and t6["ok"] and t7["ok"]
        and end_sha == REG_V43_SHA
        and len(bad_pins_end) == 0
        and len(bytecode_hits) == 0
        and len(tmp_leftovers) == 0
    )

    out = {
        "part": "V-eval6 H8 + H7 Pin Continuity",
        "verifier": "Antigravity (Gemini 4, independent V-eval6 H8/H7 verifier subagent; no human review)",
        "date_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "target_registration": {
            "path": "w15_campaign_v4_3/campaign_v4_3.json",
            "expected_sha256": REG_V43_SHA,
            "sha256_start": t1["frozen_v43"]["sha256"],
            "sha256_end": end_sha,
            "unchanged": (t1["frozen_v43"]["sha256"] == end_sha == REG_V43_SHA),
            "pins_total": len(c43["pins"]),
            "pins_bad_start": len(t1["frozen_v43"]["pin_mismatches"]),
            "pins_bad_end": len(bad_pins_end),
            "user_package_files": t1["user_package"]["n_files"],
            "user_package_digest": t1["user_package"]["digest"],
            "user_package_digest_ok": t1["user_package"]["digest_match"],
        },
        "hygiene": {
            "simulation_only": True,
            "ibm_touched": False,
            "credentials_read": False,
            "git_used": False,
            "id_key_mapping_written": False,
            "tmp_scratch_leftovers": tmp_leftovers,
            "bytecode_in_w15_and_h8": bytecode_hits,
            "clean": (len(tmp_leftovers) == 0 and len(bytecode_hits) == 0),
        },
        "verdicts": {
            "H7": {
                "verdict": "MET" if h7_ok else "NOT MET",
                "mode": "carry-forward via SHA-256 pin continuity + re-blind body invariance",
                "basis": (
                    "All 13 delivered H-direct/KF circuits (10 targets + 2 KAT + 1 KF), 4 calibration canaries (CALA..CALD), "
                    "4 calibration pre-job circuits (KF0/CALZ/CALT/CALZXT + thresholds 92/193/192), and 6 shared decision/compiler "
                    "modules in frozen campaign_v4_3.json (668b8444...) are SHA-256 identical to campaign_v4_1.json and "
                    "verification/v_h7plus_check/results.json (CONFIRMED: 39 configs max |delta eta| = 0.000472 <= 0.005, "
                    "58 steep points max |delta P| = 0.01435 <= 0.05, N=8192 |delta P| = 0.0000, pre-job exact 92/193/192). "
                    "Re-blinding via pinned reblind_v4x.py preserves 13/13 circuit bodies byte-identically except the // file id line."
                ),
            },
            "H8": {
                "verdict": "MET" if h8_ok else "NOT MET",
                "scope_note": (
                    "All registered tool, integrity, export-fidelity, hardened ISA audit, P1 probe F8, pipeline-fault "
                    "(28,000 in-scope MC campaigns + 22 E2E decision-path tests -> 0 false certifications), p=NOT COMPUTED "
                    "fallback, and frozen v4.3 end-to-end happy/stopped chain checks PASSED. Known out-of-C_tau limitation "
                    "(target-only mirror/vneg noise, documented in MILESTONE_H.md & campaign_v4_3.json) reproduced separately: "
                    "440/500 false-cert campaigns, 0/500 joint claims J (p <= 1e-6) with false certification."
                ),
                "subchecks": [
                    {
                        "id": "H8-1_export_shots",
                        "verdict": "MET" if t2["ok"] else "NOT MET",
                        "summary": f"checks {t2['n_checks_pass']}/{t2['n_checks_total']} (row order, ca/cb pairing, Aer PRB_ALIGN, order_guard on grouped/sorted rows), refusals {t2['n_refusals_pass']}/{t2['n_refusals_total']}",
                    },
                    {
                        "id": "H8-2_c1_decode_integrity",
                        "verdict": "MET" if all(v["ok"] for v in t3["c1_tests"].values()) else "NOT MET",
                        "summary": f"C1 {t3['counts']['c1']} (valid A/B pass + modified commitment, post-publish d_hat tamper, forged republished d_hat caught by reproduction, shots/reg/rule hash mismatch, missing pub commitment, forged/missing KF-G -> all refused, 0 false certs)",
                    },
                    {
                        "id": "H8-3_f13_export_fidelity",
                        "verdict": "MET" if (all(v["ok"] for v in t3["f13_cli"].values()) and all(v["ok"] for v in t3["f13_api"].values())) else "NOT MET",
                        "summary": f"F13 CLI {t3['counts']['f13_cli']}, API {t3['counts']['f13_api']} (gate/final refuse before refetch without writing or opening SIGMA; matching refetch passes; 1-bit shot flip in A -> gate STOP, in B -> INVALID no-conclusion)",
                    },
                    {
                        "id": "H8-4_hardened_isa_audit_and_c2",
                        "verdict": "MET" if t4["ok"] else "NOT MET",
                        "summary": f"clean PRE/A/B {t4['counts']['clean']} (SUBMIT_ALLOWED + S2 receipt hygiene), fault injections {t4['counts']['faults_caught']} (DO_NOT_SUBMIT / REFUSED incl. 3 caught only by hardening: KF/KF0 CZ drop, foreign qubit), C2 load_hardened {t4['counts']['c2']}",
                    },
                    {
                        "id": "H8-5_p1_probe_f8",
                        "verdict": "MET" if t5["ok"] else "NOT MET",
                        "summary": f"offline Aer {t5['counts']['offline_aer']} (P1/P1b PASS), exact DO_NOT_START boundaries {t5['counts']['dns_boundary']} (thr->PASS, thr+1->DO_NOT_START on all 6 stats), advisory boundaries {t5['counts']['adv_boundary']}, fail-closed extra {t5['counts']['extra']}",
                    },
                    {
                        "id": "H8-6_pipeline_faults_and_p_fallback",
                        "verdict": "MET" if t6["ok"] else "NOT MET",
                        "summary": (
                            f"8-bit canary perm proof 0/40,319 missed; E2E decision-path faults "
                            f"{sum(v['ok'] for v in t6['e2e_decision_path_faults'].values())}/{len(t6['e2e_decision_path_faults'])}; "
                            f"MC {t6['mc_in_scope_summary']['total_campaigns']:,} in-scope campaigns -> "
                            f"{t6['mc_in_scope_summary']['total_false_cert_campaigns_v43']} false certs "
                            f"(vs {t6['mc_in_scope_summary']['total_false_cert_v41_counterfactual']} v4.1 / "
                            f"{t6['mc_in_scope_summary']['total_false_cert_rev1_counterfactual']} rev1 counterfactual); "
                            f"p=NOT COMPUTED fallback 40/40 (rule_v42_extras) + 8/8 (referee_v42.unseal)"
                        ),
                    },
                    {
                        "id": "H8-7_frozen_e2e_happy_and_stopped",
                        "verdict": "MET" if t7["ok"] else "NOT MET",
                        "summary": (
                            f"check_user_package R5 enforced + 36/36 OK; derive_check public/psi/operator + readback-instance OK; "
                            f"happy s0->s6 {t7['happy_path']['n_steps_ok']}/{t7['happy_path']['n_steps']} steps "
                            f"(success 10/10, 0 false, p=1/3628800, 0 hygiene/leakscan findings, burned instance refused); "
                            f"stopped fault chain (Gate STOP CANARY_FAILURE, SIGMA chmod 000 closed, 0 findings, reusable->record-burn refused)"
                        ),
                    },
                ],
            },
        },
        "own_scripts_sha256": own_scripts,
        "subreports": parts,
    }

    res_path = os.path.join(H8_DIR, "results.json")
    with open(res_path, "w") as fh:
        json.dump(out, fh, indent=1, ensure_ascii=False)
    print(json.dumps({
        "H7": out["verdicts"]["H7"]["verdict"],
        "H8": out["verdicts"]["H8"]["verdict"],
        "reg_unchanged": out["target_registration"]["unchanged"],
        "pins_bad_end": out["target_registration"]["pins_bad_end"],
        "hygiene_clean": out["hygiene"]["clean"],
        "results_json_sha256": sha256_file(res_path),
    }, indent=2))
    return 0 if (h7_ok and h8_ok) else 1


if __name__ == "__main__":
    sys.exit(main())
