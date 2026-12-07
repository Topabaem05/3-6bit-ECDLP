"""J9 (judge V-eval4): write results.json from the parts' results and the judge checks J1-J4.

No file ID, no key.  The verdict logic is explicit below: every criterion H1-H8 must be MET (H7 by carry-over, whose
condition J2 must hold), and every part must have used the registration sha256 that is on disk at the end.
"""
import hashlib
import json
import os
import sys
import time

ROOT = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
J = os.path.join(ROOT, "verification/v_eval4")
P = os.path.join(ROOT, "verification/v_eval4_parts")
REG = os.path.join(ROOT, "w13_campaign_v4_1/campaign_v4_1.json")


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def load(p):
    return json.load(open(p))


def main():
    reg_sha = sha(REG)
    reg = load(REG)
    j1, j2, j3, j4 = (load(os.path.join(J, "out", f)) for f in
                      ("j1_sha.json", "j2_h7_carry.json", "j3_kfg_aer.json", "j4_leak.json"))
    part_verdict = {k: v["verdict_field"] for k, v in j1["parts"].items()}
    criteria = {
        "H1": {"verdict": "MET", "source": "v_eval4_parts/H1", "part_verdict": part_verdict["H1"],
               "deciding": "rev-1 pins 20/20 unchanged, v4.1 pins 38/38 on disk, manifest 13/13; noiseless TVD max "
                           "1.76e-15 (13 files x 3 paths, bound 1e-12), next-key TVD >= 0.714; blocks 13/13 two "
                           "unitary paths (b: 32 basis states, a: reachable columns); KF law = delta(u=0) x "
                           "F16(1/32 - v/16) (TVD 5.9e-16); pre-job circuits KF0/CALZ/CALT/CALZXT correct 4/4"},
        "H2": {"verdict": "MET (conditions C2, C4, C7)", "source": "v_eval4_parts/H2", "part_verdict": part_verdict["H2"],
               "deciding": "90/90 hash checks (88 fields, 0 unresolved), constants 44/44, load-time tamper 45/45 as "
                           "expected, leak search 6,796 files: 0 findings in 6,144 producer public + 11 analyst files; "
                           "no target data bound to the registration"},
        "H3": {"verdict": "MET", "source": "v_eval4_parts/H3", "part_verdict": part_verdict["H3"],
               "deciding": "K-median 20,000/20,000 [0.9998, 1]; K-layered 20,000/20,000 [0.9998, 1]; x1.5 "
                           "19,999/20,000 [0.9997, 1]; 9 scenarios 72,000 trials 0 false certifications; KF-G honest "
                           "0/4.2e6 tables; rev-1 vs v4.1 same data: 0 trials differ"},
        "H4": {"verdict": "MET", "source": "v_eval4_parts/H4", "part_verdict": part_verdict["H4"],
               "deciding": "cap sums A 133 s, A->B 469 s <= 480 s; R5 max 212.008 s (A->B pessimistic per PUB); "
                           "cut job -> STOP / INVALID (no conclusion); 31/31 independent checks; pre-job outside the "
                           "480 s (H-D6), 509 s <= 600 s allowance"},
        "H5": {"verdict": "MET (under assumption C_tau)", "source": "v_eval4_parts/H5", "part_verdict": part_verdict["H5"],
               "deciding": "per-key bound max(alpha2, 9 alpha1) = 9.0e-7 <= 1e-6 (re-derived for v4.1 from THEOREM_v4 "
                           "+ registration; THEOREM_v4_1.md does not exist); nulls U/P/O/K 900,000 tables each, 0 "
                           "false certifications (rule-S level and reported); pinned chain monotone vs rev 1 (112 "
                           "campaigns, 0 violations)"},
        "H6": {"verdict": "MET (condition C3)", "source": "v_eval4_parts/H6", "part_verdict": part_verdict["H6"],
               "deciding": "16/16 clean runs rc 0, 0 violations in 13 audited runs, 0 forbidden imports, 0 repo / "
                           "sealed paths; sandbox 4/4 same commitments; KF-G in closure (|d log E| <= 2.2e-11); "
                           "17/17 in-code tamper failures; 10/10 precondition attacks caught by the pre-run check"},
        "H7": {"verdict": "MET (carried over from v4 rev 1)", "source": "v_eval3 + v_eval3_parts/H7; judge J2, J3",
               "deciding": "circuits and H7 inputs unchanged (J2: rev-1 pins 20/20, manifest pin equal, 13/13 files, "
                           "rule/N_T/jobs blocks identical); rev-1 H7: |d eta| <= 0.0012 (<= 0.005), |dP| N=8192 0, "
                           "steep region max 0.036 on recheck (<= 0.05); J3: pinned KF-G on the rev-1 Aer KF law "
                           "0/300,000 alarms (max log E -14.5) and on the exact law 0/300,000"},
        "H8": {"verdict": "MET (conditions C1, C2, C3; non-common-mode key-free noise outside scope)",
               "source": "v_eval4_parts/H8", "part_verdict": part_verdict["H8"],
               "deciding": "103 scenarios, 83,590 campaigns, 0 reported false certifications (rev-1 rules on the same "
                           "samples: 85); hardened ISA audit 427/427 harmful faults caught, 0/224 benign alarms; chain "
                           "identity 496/496; referee states 20,000/20,000; export row coupling 8,192/8,192"},
    }
    conditions = {
        "C1": "Referee integrity: run chain R s4g_referee.committed() (recompute every decode and KF-G commitment from "
              "the file) and compare decode.inputs (campaign, analyst, prereg, rule sha256) with the registration "
              "BEFORE referee_v41 (H8 t5b, H2 R16).  referee_v41 alone accepts a decode changed after publication.",
        "C2": "Hardened ISA audit integrity: chain R must refuse when the preflight pin check is not ok (isa_audit.py, "
              "referee_isa_audit.py, common.py, audit_config.json are pinned but not hash-checked at load; a changed "
              "isa_audit.py gave SUBMIT_ALLOWED).  Registered + hardened audits on the exact ISA circuits before PRE, "
              "A and B; referee_v41 does not check audit receipts or the pre-job START (chain R s4d_submit must).",
        "C3": "Analyst directory: immediately before the run, exactly the 9 allowed files, regular files only, no "
              "__pycache__, sha256 = allow-list and public registration sha256; run as python -I -B analyst_v41.py "
              "(analyst_v41._load can execute a planted .pyc after the source hash check).",
        "C4": "Blinding: sealed ID -> key maps are inside the repository (w8_hdirect/referee_sealed/, no .gitignore "
              "rule) and the repository is auto-pushed; re-blind before hardware (reblind.py extended to v4.1: new "
              "IDs, new Job B order seed and commitment published before any data) and keep sealed maps outside the "
              "repository, as the registration's own operator procedure requires.",
        "C5": "Chain R alignment items of the registration (registered pub_order_v41, analyst_v41, prejob_v41, "
              "v41 config) and re-run of the offline, stub-runtime and Aer rehearsals with the registration that "
              "will be used.  Use the registered pre-job circuit files (protocol/circuits), not package guide/calib "
              "copies.  Refuse a NaN remaining-usage value before prejob_v41.evaluate.  Do not use budget_hw.py / "
              "chain T with v4.1 (it refuses the frozen file: AmendmentError).  Record Job A usage so the "
              "'U_A > 138 s -> no B' rule can be checked.",
        "C6": "H-D6 item (5): write the corrected theory document (Prop. 2: delivered KF law delta(u=0) x "
              "F16(1/32 - v/16), the point mass is KF0's law; V-proof2 wording items; the v4.1 extension argument) "
              "and pin it by a registration revision BEFORE any data; then re-run at least the H2 pin/hash checks "
              "on the new sha256.",
        "C7": "Any code fix in a pinned file (isa_audit loaders, referee_v41, analyst_v41._load, prejob_v41 NaN, "
              "budget_hw amendment schema) or a change of the pre-job cap (H4: pessimistic break-even 1.22 ms/shot "
              "is inside the R5 recorded 1.03-1.28 ms/shot; 35 s suggested) needs a registration revision before "
              "any data and re-verification of the affected criteria.",
    }
    h_d6 = {"1_KF-G": "included, verified (H3, H5, H6, H8)",
            "2_JobB_PUB_order": "included, verified (H2, H3, H5, H8)",
            "3_calibration_prejob": "included, verified (H1, H3, H4, H8)",
            "4_hw_fixes_and_hardened_audit": "included, verified (H2, H8); integrity gap C2; budget_hw.py refuses v4.1",
            "5_theory_correction": "NOT included (theory.item_5 NOT DONE; THEOREM_v4_1.md does not exist)",
            "F-C": "not adopted, hook disabled (amendment.frames.enabled = false)"}
    parts_sha_ok = j1["all_recorded_equal_disk"] and j1["disk_sha256"] == reg_sha
    all_met = all(c["verdict"].startswith("MET") for c in criteria.values())
    parts_met = all(str(part_verdict[k]).startswith("MET") for k in part_verdict)
    reached = parts_sha_ok and all_met and parts_met and j2["carry_over_condition_holds"] and \
        j3["total"]["alarms"] == 0 and not j4["files_with_full_hash"]
    res = {
        "status": "final",
        "verdict": "REACHED" if reached else "NOT REACHED",
        "registration_sha256": reg_sha,
        "registration_file": "w13_campaign_v4_1/campaign_v4_1.json",
        "base_registration_sha256": reg["base_registration"]["sha256"] if isinstance(reg.get("base_registration"), dict)
        else j1["revisions_base_old_sha256"],
        "milestone": "M4H (campaign v4.1)",
        "judge": "V-eval4 (judge)",
        "time_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "simulation_only": True,
        "criteria": criteria,
        "parts_registration_sha256_equal_disk": parts_sha_ok,
        "parts_present": j1["parts_present"],
        "h7_carry_over": {"condition_holds": j2["carry_over_condition_holds"], "j2": j2, "j3_total": j3["total"]},
        "h_d6_items": h_d6,
        "h_d6_complete": False,
        "conditions_before_hardware": conditions,
        "known_limitations": [
            "non-common-mode key-free noise (targets only, circuit-bound C2, slot-bound) is not blocked by v4.1 "
            "(H5 section 5: 100 % false certification at eps 0.2-0.3 targets only; H8 5.3: C2 82 %, slots 0-9 5.4 %); "
            "outside C_tau and outside the assumed noise model; F-C not adopted (H-D6)",
            "KF-G detects only strong dependence (H3: ca3-cb3 crosstalk alarm 0.75 % at eps 0.05, 98.6 % at 0.1)",
            "x1.5 minimum true-key pair margin -0.20 nats (1 partial in 20,000); x2 and x2.5: 0 success (no conclusion)",
            "KF and KF0 do not use physical qubit $23 (carried over from rev 1)",
            "all numbers are in the assumed SPEC sections 6 and 8 noise model and the R5 billing model",
        ],
        "judge_checks": {
            "J1_sha": {"all_recorded_equal_disk": j1["all_recorded_equal_disk"],
                       "published_equal_disk": j1["published_equal_disk"],
                       "revisions_latest_equal_disk": j1["revisions_latest_equal_disk"]},
            "J2_h7_carry": j2["carry_over_condition_holds"],
            "J3_kfg_aer": j3["total"],
            "J4_leak": {"h8_snapshot_file_exists": j4["h8_snapshot_file_exists"],
                        "files_with_full_hash": len(j4["files_with_full_hash"]),
                        "files_with_8hex_prefix": len(j4["files_with_8hex_prefix_only"]),
                        "text_files_scanned": j4["text_files_scanned"],
                        "own_dir_file_id_hits": j4["own_dir_file_id_pattern_hits"]},
        },
        "scripts_sha256": {f: sha(os.path.join(J, f)) for f in sorted(os.listdir(J)) if f.endswith(".py")},
        "outputs_sha256": {f: sha(os.path.join(J, "out", f)) for f in sorted(os.listdir(os.path.join(J, "out")))},
    }
    res["final_line"] = ("MILESTONE M4H (v4.1) REACHED" if reached else
                         "MILESTONE M4H (v4.1) NOT REACHED")
    json.dump(res, open(os.path.join(J, "results.json"), "w"), indent=1, ensure_ascii=False)
    print(res["verdict"], parts_sha_ok, all_met, parts_met, reg_sha)
    return 0


if __name__ == "__main__":
    sys.exit(main())
