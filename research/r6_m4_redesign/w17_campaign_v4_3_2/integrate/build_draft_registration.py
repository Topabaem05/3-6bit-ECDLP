"""build_draft_registration.py -- Campaign v4.3.2 (Decision H-D8b) INTEGRATOR:
Build w17_campaign_v4_3_2/campaign_v4_3_2_DRAFT.json and .sha256 cleanly from frozen
w16_campaign_v4_3_1/campaign_v4_3_1.json (sha256 17bec9b8...fe4c8) and the 37-file
w17_campaign_v4_3_2/USER_PACKAGE/, closing EVERY code, package, and registration finding from
V-eval7 AUDIT (V7-L2-M1, V7-L1-N2, V7-L1-N3, V7-L2-N1, V7-L2-N2, V7-L2-N3) and REHEARSE:
  1. V7-L2-M1 (CRITICAL fail-open bug): referee_v42.export_check() now enforces refetch["match"] is True
     (EXPORT_FIDELITY_MATCH_FALSE) and binds Job B public_submission_sha256 (EXPORT_FIDELITY_PUBLIC_SUBMISSION_MISMATCH)
     and sub_ibm_job_id == refetch["ibm_job_id"] (EXPORT_FIDELITY_SUBMISSION_JOB_ID_MISMATCH); s4g_referee.py final
     passes public_submissions to preseal(); s4p_order.py verify & open verify submission_B.json ibm_job_id ==
     record_B.json job_id (PUBLIC_SUBMISSION_B_JOB_ID_MISMATCH); rehearsal branch
     B44_refetch_mismatch_and_submission_swap_refused added (41 branches B01-B44, 39 package_all).
  2. V7-L2-N1: ALL --public-file inputs in s4g_referee.py (commitments_*, shots_*, submission_*), s4p_order.py, and
     s5_publish.py (readback / readback-instance) reject paths inside $WS/$INST and reject hardlinks (os.path.samefile)
     to local publish/ or instance public/ files.
  3. V7-L2-N2: unreachable dead code block in protocol42/referee_v42.py unseal() removed.
  4. V7-L1-N2, V7-L1-N3, V7-L2-N3, REHEARSE N1: accurate dupblock_B.json timing wording across code, docs, and
     registration; updated deprecated_copies, randomisation_statistic.computed_by, reblind_derivation.randomisation_dependency
     ((U_sigma)), s5_publish.py list labels, and zero stale active v4.2/v4.3/v4.3.1/w16/DRAFT holdovers.

theory.supplement temporarily stays pointing to w16_campaign_v4_3_1/theory/THEOREM_v4_3_1.md (29dc689a...56043)
in this DRAFT until the main session writes THEOREM_v4_3_2.md and Freeze re-hashes the final v4.3.2 registration.
"""
import copy
import hashlib
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
W17 = os.path.dirname(HERE)
R6 = os.path.dirname(W17)
W16 = os.path.join(R6, "w16_campaign_v4_3_1")
PKG = os.path.join(W17, "USER_PACKAGE")
PKG_REL = "w17_campaign_v4_3_2/USER_PACKAGE"
OLD_PKG_REL = "w16_campaign_v4_3_1/USER_PACKAGE"
BASE_REG = os.path.join(W16, "campaign_v4_3_1.json")
BASE_REG_SHA = "17bec9b8f0bd15da5ff024048c465088f31202ac4cad0969d4d8fc54f93fe4c8"
THEOREM_V431_SHA = "29dc689a7c87d5b11f367cbf0d844326ba397a59e94c233e87f029f1b1f56043"
DRAFT_OUT = os.path.join(W17, "campaign_v4_3_2_DRAFT.json")
DRAFT_SHA = os.path.join(W17, "campaign_v4_3_2_DRAFT.sha256")
REPORT_OUT = os.path.join(HERE, "out", "draft_build_report.json")


def sha_file(p):
    with open(p, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def collect_user_package():
    files = {}
    for dp, dn, fs in os.walk(PKG, followlinks=False):
        dn[:] = sorted(dn)
        for d in dn:
            if d == "__pycache__" or os.path.islink(os.path.join(dp, d)):
                raise SystemExit(f"REFUSED: forbidden dir in USER_PACKAGE: {os.path.join(dp, d)}")
        for f in sorted(fs):
            p = os.path.join(dp, f)
            if os.path.islink(p) or f.endswith((".pyc", ".pyo")):
                raise SystemExit(f"REFUSED: forbidden file in USER_PACKAGE: {p}")
            rel = os.path.relpath(p, R6)
            files[rel] = sha_file(p)
    return dict(sorted(files.items()))


def repoint(v):
    if not isinstance(v, str):
        return v
    return v.replace(OLD_PKG_REL, PKG_REL)


def main():
    base_sha = sha_file(BASE_REG)
    if base_sha != BASE_REG_SHA:
        raise SystemExit(f"REFUSED: base campaign_v4_3_1.json sha256 mismatch: {base_sha} != {BASE_REG_SHA}")

    F = json.load(open(BASE_REG, encoding="utf-8"))
    D = copy.deepcopy(F)

    pkg_files = collect_user_package()
    if len(pkg_files) != 37:
        raise SystemExit(f"REFUSED: expected 37 pinned files in USER_PACKAGE, got {len(pkg_files)}")

    # 1. Top-level metadata (v4.3.2-DRAFT, Decision H-D8b)
    D["format"] = "r6-campaign-v4.3.2/1"
    D["campaign_version"] = "v4.3.2-DRAFT"
    D["revision"] = "v4.3.2-DRAFT"
    D["amendment_revision"] = 1
    D["created"] = "2026-12-08"
    D["title"] = (
        "R6 campaign v4.3.2 (DRAFT): H-direct / T5 / (4,4), fixed N_T = 8,192, rule S v3, blind analyst, KF-G, "
        "Job B PUB-order randomisation, calibration pre-job (prejob_v431) and probes INSIDE the 480 s hard cap, "
        "duplicate-key block, randomisation p-value (NOT COMPUTED fallback), exact-law F8 probe thresholds, "
        "verified-byte launcher, return-package sigma hygiene S1-S5, fail-closed export fidelity & public "
        "submission_B.json binding (L2-M2 + V7-L2-M1), universal --public-file path/hardlink enforcement (V7-L2-N1), "
        "direct budget cap defense-in-depth (H4-F1), and single pinned USER_PACKAGE (37 files)"
    )
    D["producer"] = "R6 / w17 INTEGRATOR (w17_campaign_v4_3_2/integrate/build_draft_registration.py, Antigravity / Gemini 4)"
    D["milestone"] = "MILESTONE_H (M4H); decisions H-D1..H-D8, H-D8a, H-D8b (auto-approved; user confirmation required before hardware)"
    D["base_registration"] = {
        "file": "w16_campaign_v4_3_1/campaign_v4_3_1.json",
        "revision": "v4.3.1",
        "sha256": base_sha,
    }
    D["revision_note"] = (
        "v4.3.2-DRAFT (2026-12-08, simulation only, no target data exist): surgical patch of frozen campaign v4.3.1 "
        f"(sha256 {base_sha}) by Decision H-D8b (MILESTONE_H.md), closing every code, package, and registration "
        "finding from V-eval7 AUDIT and REHEARSE without relaxing any milestone criterion: "
        "(1) V7-L2-M1 fail-open export_check closure: referee_v42.export_check() enforces refetch['match'] is True "
        "(EXPORT_FIDELITY_MATCH_FALSE), public_submission_sha256 equality (EXPORT_FIDELITY_PUBLIC_SUBMISSION_MISMATCH), "
        "and sub_ibm_job_id == refetch['ibm_job_id'] (EXPORT_FIDELITY_SUBMISSION_JOB_ID_MISMATCH), wired from "
        "s4g_referee.py final; s4p_order.py verify/open verify submission_B.json ibm_job_id == record_B.json job_id "
        "(PUBLIC_SUBMISSION_B_JOB_ID_MISMATCH); rehearsal branch B44_refetch_mismatch_and_submission_swap_refused "
        "added (41 branches B01-B44, 39 package_all); "
        "(2) V7-L2-N1 universal --public-file confinement ($WS/$INST outside + os.path.samefile hardlink refusal) "
        "across s4g_referee.py, s4p_order.py, and s5_publish.py; "
        "(3) V7-L2-N2 dead-code removal in referee_v42.unseal(); "
        "(4) V7-L1-N2 dupblock_B.json timing wording accuracy across registration, code, and docs; "
        "(5) V7-L1-N3 registration metadata alignment (deprecated_copies, randomisation_statistic.computed_by, "
        "reblind_derivation.randomisation_dependency (U_sigma)); "
        "(6) V7-L2-N3 & REHEARSE cosmetic cleanup (docstrings, RULE_V42_NOTE, guide L520, s5_publish list labels).  "
        "theory.supplement temporarily points to w16_campaign_v4_3_1/theory/THEOREM_v4_3_1.md (29dc689a...56043) "
        "until the main session writes THEOREM_v4_3_2.md (closing V7-L3-M1, V7-L1-N1, V7-L3-N1) and runs Freeze."
    )
    D["status"] = (
        "DRAFT before Freeze (simulation only; NOT frozen; NOT for hardware).  No target data exist; nothing was "
        "submitted to IBM.  All noise and billing numbers are assumptions (SPEC sections 6 and 8, R5 model, "
        "kf_gap/physics).  Out-of-model robustness (research/r9_robustness/REPORT_R9.md): model-based Heron r2 "
        "first-attempt success ~65-85% on screened days, ~35-65% on typical unscreened days, <5-30% on adverse days; "
        "localized Job B readout-discriminator failure (e01 >= 0.45) breaks class (ii) and leaves 0.20-0.80% residual "
        "false certification even after duplicate-key block; L-direct fixed-N backup ruled out; hardware-standard "
        "order frontier r=13 (B_opt) / r=11 (B_cons).  Provenance: v4.1/v4.2 and initial v4.3 fixers were authored by "
        "Claude Opus 5.5; after Claude reached its weekly usage limit on 2026-12-08 03:03 KST, Antigravity (Gemini 4) "
        "completed v4.3, V-eval6, R9 synthesis, v4.3.1, V-eval7, and this v4.3.2-DRAFT (Decision H-D8b).  Cross-model "
        "AI verification only; no Fable 5.2 Max re-review on v4.3/v4.3.1/v4.3.2; no human review.  Required before "
        "hardware: main-session creation of THEOREM_v4_3_2.md, Freeze re-hashing, independent V-eval8 verification, "
        "and the user's confirmation of H-D1..H-D8b.  Benchmark, not cryptanalysis."
    )

    h_d8a_items = copy.deepcopy(F["amendment"]["h_d8a_items"])
    D["amendment"] = {
        "format": "r6-campaign-v4-amendment/1",
        "id": "v4.3.2-DRAFT",
        "frames": {"enabled": False},
        "note": "frame consistency F-C NOT adopted (H-D6, H-D7, H-D8, H-D8a, H-D8b); hook kept, disabled",
        "decision": "MILESTONE_H.md H-D8, H-D8a, H-D8b",
        "h_d8b_items": {
            "V7-L2-M1": (
                "included (protocol42/referee_v42.export_check enforces refetch['match'] is True -> "
                "EXPORT_FIDELITY_MATCH_FALSE and binds Job B public_submission_sha256 -> "
                "EXPORT_FIDELITY_PUBLIC_SUBMISSION_MISMATCH and sub_ibm_job_id == refetch['ibm_job_id'] -> "
                "EXPORT_FIDELITY_SUBMISSION_JOB_ID_MISMATCH; s4g_referee.py final passes public_submissions into "
                "preseal(), keeping SIGMA closed and returning no-conclusion on failed refetch or post-refetch swap; "
                "s4p_order.py verify & open enforce submission_B.json ibm_job_id == record_B.json job_id -> "
                "PUBLIC_SUBMISSION_B_JOB_ID_MISMATCH; rehearsal branch B44_refetch_mismatch_and_submission_swap_refused "
                "added -> 41 branches B01-B44, 39 package_all)"
            ),
            "V7-L2-N1": (
                "included (s4g_referee.public_values enforces outside-$WS, outside-$INST, regular file, and non-hardlink "
                "os.path.samefile checks on ALL --public-file inputs including commitments_* and shots_*; "
                "require_public_submission, s4p_order.load_public_submission, and s5_publish readback/readback-instance "
                "all reject hardlinks to local files)"
            ),
            "V7-L2-N2": "included (unreachable dead code block in protocol42/referee_v42.py unseal() removed)",
            "V7-L1-N2": (
                "included (all dupblock_B.json timing text aligned across registration, code, and docs: computed from "
                "published decode_B.json and written to publish/dupblock_B.json by final BEFORE SIGMA is opened, then "
                "published with outcome.json)"
            ),
            "V7-L1-N3": (
                "included (hardware_package.deprecated_copies updated for v4.3.2 including the superseded v4.3.1 copy; "
                "randomisation_statistic.computed_by explicitly lists C1, F13/public submission_B, and AUDIT_BINDING_NOT_SIGMA; "
                "reblind_derivation.randomisation_dependency aligned to design_assumption (U_sigma))"
            ),
            "V7-L2-N3_and_REHEARSE_N1": (
                "included (USER_PACKAGE docstrings, RULE_V42_NOTE.md L26/L57/L76, s0_preflight.py L236, "
                "OPERATOR_GUIDE_KO.md L520 & v4.3.2 alignment, CHECKLIST_KO.md, r6env.sh, check_user_package.py, and "
                "s5_publish.py list labels for shots_A.sha256 / shots_B.sha256 updated)"
            ),
            "theory_and_freeze": (
                "pending main-session creation of w17_campaign_v4_3_2/theory/THEOREM_v4_3_2.md (closing V7-L3-M1, "
                "V7-L1-N1, V7-L3-N1) and Freeze re-hashing (including analyst_allowlist_v4_3_2.json as 78th pin)"
            ),
        },
        "h_d8a_items": h_d8a_items,
        "h_d8_items": F["amendment"]["h_d8_items"],
        "h_d7_items_of_v4_2": F["amendment"]["h_d7_items_of_v4_2"],
        "h_d6_items_of_v4_1": F["amendment"]["h_d6_items_of_v4_1"],
        "v41_fragment": F["amendment"]["v41_fragment"],
    }
    D.pop("freeze", None)

    # 2. Pins: replace the 37 w16 USER_PACKAGE pins with the 37 w17 USER_PACKAGE pins;
    #    keep w16_campaign_v4_3_1/analyst_allowlist_v4_3_1.json pinned (77 pins total in DRAFT;
    #    Freeze adds analyst_allowlist_v4_3_2.json as 78th pin).
    pins = D["pins"]
    removed_pins = sorted(k for k in pins if k.startswith(OLD_PKG_REL + "/"))
    for k in removed_pins:
        del pins[k]
    for k, v in pkg_files.items():
        pins[k] = v
    D["pins"] = dict(sorted(pins.items()))
    D["pins_note"] = (
        "sha256 of every code / data file the decision path or chain R reads (paths relative to research/r6_m4_redesign): "
        "w7/w8/w9/w10/w11/w13 shared protocol & audit pins and every file of the single pinned user package "
        "w17_campaign_v4_3_2/USER_PACKAGE/ (37 files, including protocol42/prejob_v431.py, protocol42/budget_v42.py, "
        "protocol42/referee_v42.py, rule/rule_v42_extras.py, secrets/, guide/, tools/).  Active analyst allow-list in "
        "this DRAFT is w16_campaign_v4_3_1/analyst_allowlist_v4_3_1.json (updated to analyst_allowlist_v4_3_2.json at "
        "Freeze); v4 rev-1, v4.1, v4.2, and v4.3 allow-lists stay pinned as history only."
    )

    # Verify every pin in D["pins"] exists on disk and matches sha256
    bad_pins = []
    for rel, expected in D["pins"].items():
        fp = os.path.join(R6, rel)
        if not os.path.isfile(fp) or sha_file(fp) != expected:
            bad_pins.append(rel)
    if bad_pins:
        raise SystemExit(f"REFUSED: {len(bad_pins)} pin(s) missing or mismatched: {bad_pins[:10]}")

    # 3. calibration_prejob block -> point to w17 USER_PACKAGE/protocol42/prejob_v431.py
    cp = D["calibration_prejob"]
    prejob_rel = f"{PKG_REL}/protocol42/prejob_v431.py"
    cp["module_file"] = prejob_rel
    cp["module_sha256"] = D["pins"][prejob_rel]

    # 4. Hardware package block
    hp = D["hardware_package"]
    budget_rel = f"{PKG_REL}/protocol42/budget_v42.py"
    hp["decision"] = "H-D6 item 4; H-D7 item 1; H-D8 items 1-5; H-D8a; H-D8b (V-eval7 AUDIT & REHEARSE)"
    hp["source"] = (
        f"{PKG_REL}/ (the ONE user package, H-D8 items 1-5 + H-D8a + H-D8b: guide, protocol42 incl. prejob_v431.py, "
        "secrets, rule, tools; 37 pinned files derived from frozen w16_campaign_v4_3_1/USER_PACKAGE/)"
    )
    hp["operator_chain"] = "r6-chain-R/v4.3.2 (operator_chain block; w17 USER_PACKAGE); chain T is not registered"
    tree_digest = hashlib.sha256("".join(f"{k}:{v}\n" for k, v in sorted(pkg_files.items())).encode()).hexdigest()
    hp["package_tree"] = {
        "root": PKG_REL,
        "n_files": len(pkg_files),
        "digest": tree_digest,
        "note": f"aggregate digest sha256 of 'path:sha256\\n' over every file of {PKG_REL} (37 files; every file is also pinned)",
    }
    hp["fixes"][0]["file"] = budget_rel
    hp["fixes"][0]["sha256"] = D["pins"][budget_rel]
    hp["fixes"][0]["fix"] = repoint(hp["fixes"][0]["fix"])
    hp["fix_files_sha256"]["1"] = {budget_rel: D["pins"][budget_rel]}
    hp["deprecated_copies"] = [
        (
            "w16_campaign_v4_3_1/USER_PACKAGE/ (superseded v4.3.1 package, 37 files; had V7-L2-M1 fail-open "
            "export_check bug and V7-L2-N1 path/hardlink asymmetry; not pinned by v4.3.2; refused by v4.3.2 "
            "check_user_package.py and s0_preflight.py)"
        ),
        (
            "w15_campaign_v4_3/USER_PACKAGE/ (previous v4.3 package, 36 files; not pinned by v4.3.2; refused by "
            "v4.3.2 check_user_package.py and s0_preflight.py)"
        ),
        (
            "w14_campaign_v4_2/package/ (stale unpinned pre-integrate copy: v1 re-blind tool leaks sigma, guide lacks "
            "refetch, final crashes)"
        ),
        (
            "w14_campaign_v4_2/integrate/chain/ (superseded v4.2 copy; refused by v4.3.2 check_user_package.py and "
            "s0_preflight.py)"
        ),
    ]

    # 5. Operator chain block
    oc = D["operator_chain"]
    oc["decision"] = "H-D7 item 1 (and items 4, 5); H-D8 items 1-5; H-D8a; H-D8b"
    oc["chain"] = "r6-chain-R/v4.3.2 (w17 USER_PACKAGE; H-D8 items 1-5 + H-D8a + H-D8b)"
    oc["package"] = PKG_REL
    for k in list(oc["modules"]):
        oc["modules"][k]["file"] = repoint(oc["modules"][k]["file"])
        oc["modules"][k]["sha256"] = D["pins"][oc["modules"][k]["file"]]
    oc["settings"]["probe_circuits"]["dir"] = repoint(oc["settings"]["probe_circuits"]["dir"])
    for k in ("rule_file", "tool", "checker"):
        oc["reblind"][k] = repoint(oc["reblind"][k])
    oc["runtime"]["smoke_test"] = repoint(oc["runtime"]["smoke_test"])
    oc["documents"] = {
        "guide/CHECKLIST_KO.md": D["pins"][f"{PKG_REL}/guide/CHECKLIST_KO.md"],
        "guide/OPERATOR_GUIDE_KO.md": D["pins"][f"{PKG_REL}/guide/OPERATOR_GUIDE_KO.md"],
    }
    launcher_rel = f"{PKG_REL}/guide/ref/verified_run.py"
    oc["integrity"]["launcher"] = launcher_rel
    oc["integrity"]["launcher_sha256"] = D["pins"][launcher_rel]
    oc["package_check"]["tool"] = f"{PKG_REL}/tools/check_user_package.py"
    oc["package_check"]["tool_sha256"] = D["pins"][f"{PKG_REL}/tools/check_user_package.py"]
    oc["package_check"]["env_helper"] = f"{PKG_REL}/tools/r6env.sh"
    oc["package_check"]["env_helper_sha256"] = D["pins"][f"{PKG_REL}/tools/r6env.sh"]

    # V7-L2-M1 & V7-L2-N1 updates to publication, export_fidelity, seals, close_out, sigma_hygiene
    oc["publication"] = (
        "every artefact of guide section 0.4 is copied to a public, time-stamped place chosen by the user (option 1: "
        "public GitHub gist; option 2: a public repository of the user's choice) and read back by download + sha256 "
        "before the value is used (instance public 4 files via s5_publish.py readback-instance into $RB0 before "
        "s0_preflight; attempt files via s5_publish.py readback into $RB, strictly outside $WS and $INST and never "
        "hardlinked via os.path.samefile to local publish/ or $INST/public/ per v4.3.2 V7-L2-N1; ALL --public-file "
        "arguments to s4g_referee.py and s4p_order.py -- commitments_*, shots_*, submission_B.json -- enforce outside-$WS, "
        "outside-$INST, and non-hardlink checks; downloaded public $RB/submission_B.json is required for s4p_order "
        "verify/open and s4g_referee refetch --job B / final per L2-M2 + V7-L2-M1)"
    )
    oc["export_fidelity"]["decision"] = (
        "orchestrator item 5; theory.supplement (INT-E), section A6 item 15 (integrate fix F13); v4.3.1 L2-M2; "
        "v4.3.2 V7-L2-M1 & V7-L2-N1"
    )
    oc["export_fidelity"]["rule"] = (
        "before the gate (Job A) and before the final verdict (Job B) the REFEREE re-fetches the IBM job by the "
        "ibm_job_id recorded at submission (status first), re-exports it with the pinned exporter (Job B: re-ordered "
        "by circuit-metadata ID through pinned operator_v41 against the downloaded PUBLIC submission_B.json outside "
        "$WS and $INST, non-hardlinked, verified SHA-256 == local publish/submission_B.json and matching ibm_job_id, "
        "L2-M2 + V7-L2-M1 + V7-L2-N1) and compares its sha256 with the PUBLISHED shot-file sha256 -> "
        "publish/refetch_<job>.json (ID-free, recording match and public_submission_sha256); referee_v42.export_check() "
        "requires refetch['match'] is True and, for Job B (or whenever public_submission_sha256 / sub_ibm_job_id is "
        "present), enforces refetch['public_submission_sha256'] == public_submission_sha256 and sub_ibm_job_id == "
        "refetch['ibm_job_id']"
    )
    oc["export_fidelity"]["on_failure"] = (
        "s4g_referee.py refuses gate/final without writing anything (attempt continues) if publish/refetch_<job>.json "
        "is absent and prints the exact r6py refetch command; s4g_referee.py and s4p_order.py refuse without writing "
        "anything if any --public-file lies inside $WS/$INST, is hardlinked to local publish/ (V7-L2-N1), is invalid "
        "JSON, or if public $RB/submission_B.json diverges from local publish/submission_B.json "
        "(PUBLIC_SUBMISSION_B_MISMATCH, L2-M2) or (in s4p_order verify/open) has ibm_job_id != record_B.json job_id "
        "(PUBLIC_SUBMISSION_B_JOB_ID_MISMATCH, V7-L2-M1); once refetch runs, any failed re-fetch, refetch['match'] != "
        "True (EXPORT_FIDELITY_MATCH_FALSE), other job id, sha256 mismatch, post-refetch submission_B.json swap "
        "(EXPORT_FIDELITY_PUBLIC_SUBMISSION_MISMATCH), or submission_B ibm_job_id mismatch "
        "(EXPORT_FIDELITY_SUBMISSION_JOB_ID_MISMATCH): Job A -> gate STOP (no conclusion); Job B -> INVALID "
        "(no conclusion, SIGMA stays closed per L1-N4 + V7-L2-M1); blocking only"
    )
    oc["seals"]["decision"] = (
        "orchestrator item 2; theory.supplement section B4 requirement 12 (i) (integrate fix F9); v4.3.1 L1-N4; "
        "v4.3.2 V7-L2-M1"
    )
    oc["seals"]["sigma"] = (
        "referee_sigma/: sigma_map.json (target IDs -> key), sigma_secret.json (salt); opened ONLY by s4g_referee.py "
        "final when a verdict on the targets is due (hwlib.verdict_due) AND Job A said RUN_B, Job B passed C1/F13 "
        "(including refetch['match'] is True and public submission_B.json sha256/ibm_job_id binding per V7-L2-M1), "
        "and psi_phase marked Job B VALID (v4.3.1 L1-N4; load_sigma_checked refuses otherwise and before decode "
        "commitments are public, and burns the instance in USE_LEDGER.jsonl BEFORE reading); referee_v42.unseal fixes "
        "Rep (gate RUN_B, Job B VALID) from the PSI seal BEFORE calling open_sigma() and leaves SIGMA closed on any "
        "INVALID/C1/F13 failure; dupblock_B.json is computed from published decode_B.json and written by final before "
        "SIGMA is opened, then published with outcome.json; close-out of stopped attempts and s6_package NEVER open SIGMA."
    )
    oc["close_out"] = (
        "an attempt that ends without a VALID exported and analysed Job B (probe / pre-job DO_NOT_START, audit alarm, "
        "gate STOP, rule U2 / H, Job B window, refused export, cut / failed Job A or B, or Job B failing C1/F13 -- "
        "including refetch['match'] != True or public submission_B.json swap/ibm_job_id mismatch per v4.3.2 V7-L2-M1 "
        "-- or marked INVALID in psi_phase per v4.3.1 L1-N4) is closed by s4g_referee final without opening the SIGMA "
        "seal (outcome.json 'no-conclusion', sigma_seal 'closed ...', no opened_map.json written; if Job A/B data "
        "exist, decided from the PSI seal alone without invoking open_sigma()); s6_package never opens SIGMA (uses a "
        "temporary 0700 scan map from PSI + label-invariant target binding, deleted immediately) and publishes only "
        "the publishable part after both leakscan and sigma-hygiene scan report 0 findings."
    )
    oc["sigma_hygiene"]["decision"] = (
        "H-D8 item 3 (V-eval5 H2-f; theory.supplement section B4 requirements 3, 6, 12); v4.3.1 L1-N3 & L1-N4; "
        "v4.3.2 V7-L2-M1"
    )
    oc["sigma_hygiene"]["S3_sigma_only_when_verdict_due"] = (
        "hwlib.verdict_due (targets job has decode_<T>.json and shots_<T>.json); load_sigma_checked refuses otherwise; "
        "referee_v42.unseal (v4.3.1 L1-N4 + v4.3.2 V7-L2-M1) calls open_sigma() ONLY when Job A said RUN_B, Job B "
        "passed C1 and fail-closed F13 (refetch['match'] is True + public submission_B.json binding), and psi_phase "
        "marked Job B VALID, leaving SIGMA closed and writing no opened_map.json on any INVALID/C1/F13 failure or "
        "non-verdict close-out; s6_package never opens SIGMA (uses temporary 0700 PSI + label-invariant scan map)"
    )

    # 6. Reblind derivation block (incl. V7-L1-N3 item 3: (R) -> (U_sigma))
    rd = D["reblind_derivation"]
    rd["decision"] = "H-D7 item 4; V-eval4 condition C4; H-D8 items 2, 3, 4; H-D8a; H-D8b"
    for k in ("rule_file", "tool_file", "check_file"):
        rd[k] = repoint(rd[k])
    rd["rule_sha256"] = D["pins"][rd["rule_file"]]
    rd["tool_sha256"] = D["pins"][rd["tool_file"]]
    rd["check_sha256"] = D["pins"][rd["check_file"]]
    rd["checks"]["regression_test"] = rd["checks"]["regression_test"].replace(
        "w16_campaign_v4_3_1/integrate/tools/t_sigma_leak_enum.py",
        "w17_campaign_v4_3_2/integrate/tools/t_sigma_leak_enum.py",
    )
    rd["enforced_by"] = [
        x.replace(
            "w16_campaign_v4_3_1/integrate/tools/t_sigma_leak_enum.py",
            "w17_campaign_v4_3_2/integrate/tools/t_sigma_leak_enum.py",
        )
        for x in rd["enforced_by"]
    ]
    rd["randomisation_dependency"] = (
        "randomisation_statistic.design_assumption (U_sigma) (sigma uniform, independent of the non-target sealed "
        "information S0) holds only for an instance derived by this rule"
    )

    # 7. Duplicate key block, randomisation statistic, outcome table (closing V7-L1-N2 & V7-L1-N3 item 2!)
    rule_rel = f"{PKG_REL}/rule/rule_v42_extras.py"
    rule_sha = D["pins"][rule_rel]
    D["duplicate_key_block"]["code"] = repoint(D["duplicate_key_block"]["code"])
    D["duplicate_key_block"]["module_sha256"] = rule_sha
    D["duplicate_key_block"]["timing"] = (
        "computed by the referee from the published decode_B.json and written to publish/dupblock_B.json by final "
        "BEFORE SIGMA is opened, then published with outcome.json (deterministic function of the already-published "
        "decode_B.json; anyone can recompute it)"
    )

    rs = D["randomisation_statistic"]
    rs["code"] = repoint(rs["code"])
    rs["module_sha256"] = rule_sha
    rs["computed_by"] = (
        "referee, after the sealed map is opened, for EVERY valid Job B (success, partial, "
        "failure-false-certification, valid with no certification); not computed for gate STOP, invalid, cut or "
        "refused jobs, C1 decode integrity failure, F13 export fidelity / public submission_B failure, or "
        "AUDIT_BINDING_NOT_SIGMA"
    )
    rs["design_assumption"] = (
        "(U_sigma): sigma is uniform over the 10! bijections and independent of S0 (registered derivation rule of "
        "the re-blinding tool, H-D7 item 4); (FIX): the certification after rule (a) and the reporting bit are "
        "registered deterministic functions of Z_dec that never read sigma (pinned analyst, gate, Job B validity and "
        "duplicate_key_block; digests used in equality checks only).  Implementation (w14 PART integrate fix F9): "
        "two seals -- the PSI seal (KAT keys, KF, Job B order seed = S0) is the only sealed input of the gate, the "
        "Job B validity and the audits; the SIGMA seal is opened only by the referee's final verdict after the "
        "decode commitments are public and dupblock_B.json is computed from the published decode_B.json and written "
        "to publish/dupblock_B.json by final BEFORE SIGMA is opened (then published with outcome.json), and the "
        "reporting bit is fixed from the PSI seal before SIGMA is opened.  (H_sigma) and (FIX) give (H_C): "
        "(C', 1_Rep) independent of sigma, which is what Theorem B2 uses"
    )
    rs["requires_from_other_parts"]["item_1_referee"] = (
        "call target_statuses_v42 after job_b_validity_v41 (VALID) and before the outcome; compute dupblock_B.json "
        "from the published decode_B.json and write publish/dupblock_B.json by final BEFORE SIGMA is opened, then "
        "publish it with outcome.json; never let a rule that reads sigma decide whether a Job B is reported"
    )

    D["outcome_table"]["campaign"]["no-conclusion"] = (
        "pre-submission audit alarm, gate STOP, Job B invalid, job cut by max_execution_time, export refused, or "
        "valid job with no certification, pre-job DO_NOT_START, KF-G STOP, Job B invalidated by KF-G or by a "
        "PUB-order mismatch, hardened ISA audit alarm before a submission, submitted cap above the registered cap, "
        "valid job with no certification left after duplicate_key_block, decode integrity (C1) failed, export "
        "fidelity (F13) or public submission_B binding failed, audit target binding differs from the SIGMA seal"
    )
    D["outcome_table"]["code"] = (
        f"{rule_rel}: target_statuses_v42 (wrapped by the v4.3.2 referee protocol42/referee_v42.py of H-D7 item 1 / "
        "H-D8 item 5 / H-D8a L1-N4 / H-D8b V7-L2-M1)"
    )

    # 8. Theory block: temporarily keep theory.supplement pointing to w16 THEOREM_v4_3_1.md (29dc689a...) in DRAFT
    assert D["theory"]["supplement"]["file"] == "w16_campaign_v4_3_1/theory/THEOREM_v4_3_1.md"
    assert D["theory"]["supplement"]["sha256"] == THEOREM_V431_SHA
    D["theory"]["v4_2_rule_note"]["note_file"] = f"{PKG_REL}/rule/RULE_V42_NOTE.md"
    D["theory"]["v4_2_rule_note"]["note_sha256"] = D["pins"][f"{PKG_REL}/rule/RULE_V42_NOTE.md"]
    D["theory"]["v4_2_rule_note"]["scope"] = (
        "the note covers only the blocking lemma and the randomisation p-value of this part; the governing theory "
        "document is registration theory.supplement (w16_campaign_v4_3_1/theory/THEOREM_v4_3_1.md in this DRAFT; "
        "updated to w17_campaign_v4_3_2/theory/THEOREM_v4_3_2.md at Freeze)"
    )
    D["theory"]["v4_3_2_statement"] = (
        "H-D8b (v4.3.2) preserves the per-key bound 9e-7, campaign bound 9e-6, and randomisation theorem B2 bound "
        "2/10!: (1) V7-L2-M1 closes a fail-open enforcement hole in protocol42/referee_v42.export_check() by "
        "requiring refetch['match'] is True, refetch['public_submission_sha256'] == public_submission_sha256, and "
        "sub_ibm_job_id == refetch['ibm_job_id'] (and matching ibm_job_id in s4p_order verify/open), strictly "
        "blocking and leaving SIGMA closed without relaxing any rule; (2) V7-L2-N1 enforces outside-$WS/$INST and "
        "non-hardlink confinement on every --public-file and readback input; (3) V7-L2-N2 removes unreachable dead "
        "code in unseal(); (4) V7-L1-N2/V7-L1-N3/V7-L2-N3 align documentation and metadata with executed behavior."
    )
    D["out_of_model_caveats"]["readout_discriminator_failure"]["class_ii_status"] = (
        "breaks class (ii) assumption (C_tau); documented in theory.supplement §A6 item 17 & §B1"
    )

    # 9. Operator procedure list (closing V7-L1-N2 occurrence 1!)
    op = D["operator_procedure"]
    op[0] = (
        f"GUIDE: {PKG_REL}/guide/OPERATOR_GUIDE_KO.md (pinned in operator_chain.documents); "
        "before any step source tools/r6env.sh and run tools/check_user_package.py --show; "
        "every number is read from this registration by the pinned chain R scripts (executed via guide/ref/verified_run.py)."
    )
    op[7] = (
        "JOB B: within 2 h of A's results; PUBs in the sealed order (operator_v41), results re-ordered by metadata id; "
        "analyst; publish (incl. submission_B.json) and read back into $RB (outside $WS/$INST, non-hardlinked); order "
        "verify with --public-file $RB/submission_B.json (also checks ibm_job_id == record_B.json job_id, V7-L2-M1); "
        "referee re-fetch + re-export of B with --public-file $RB/shots_B.sha256 --public-file $RB/submission_B.json "
        "(export fidelity, L2-M2 + V7-L2-M1); final with --public-file $RB/submission_B.json (fail-closed F13 incl. "
        "match=True & public_submission_sha256/ibm_job_id binding + C1 -> dupblock_B.json computed from published "
        "decode_B.json and written to publish/dupblock_B.json by final BEFORE SIGMA is opened, then published with "
        "outcome.json -> Rep from the PSI seal -> SIGMA seal opened ONLY if Job B passed C1/F13 and is VALID per "
        "L1-N4 + V7-L2-M1 -> referee_v41 on the merged map -> audit binding = SIGMA -> v4.2 statuses, then the "
        "randomisation p-value or NOT COMPUTED); s6 package; account clean-up."
    )
    op[9] = (
        "SEALED MATERIAL & INSTANCE REUSE: PSI seal (referee_psi/) and SIGMA seal (referee_sigma/) outside the "
        "repository; SIGMA opens ONLY inside s4g_referee.py final when a verdict on the targets is due AND Job B passed "
        "C1 and fail-closed F13 (refetch['match'] is True + public submission_B.json binding) and psi_phase marked Job B "
        "VALID (v4.3.1 L1-N4 + v4.3.2 V7-L2-M1), never on invalid/stopped close-out or s6_package; no file that can "
        "become public (RUN_FILES.sha256, preflight.json, audit receipts, events, return/public/*, top-level "
        "return/SHA256SUMS, return/leakscan_public.json, return/sigma_hygiene.json across ALL attempts including "
        "stopped attempts) holds an ID->key pairing or an unsalted sigma-dependent digest (s6_package enforces "
        "hygiene_scan and splits private SHA256SUMS); opening SIGMA, Job B submission intent, or releasing private "
        "material (--record-burn) BURNS the instance ($INST/USE_LEDGER.jsonl), and hwlib.submit_job refuses Job B on "
        "ANY burn record except an identical-attempt targets_job_submission_intent (L1-N3)."
    )

    # Write DRAFT registration and .sha256
    with open(DRAFT_OUT, "w", encoding="utf-8") as fh:
        json.dump(D, fh, indent=1, ensure_ascii=False)
        fh.write("\n")
    draft_sha = sha_file(DRAFT_OUT)
    with open(DRAFT_SHA, "w", encoding="utf-8") as fh:
        fh.write(f"{draft_sha}  {os.path.basename(DRAFT_OUT)}\n")

    # Audit: check zero stale active-state references AND zero V7-L1-N2/N3 holdovers in DRAFT
    stale = []
    skip_prefixes = (
        "design_screens",
        "fragments",
        "verification",
        "hardware_package.deprecated_copies",
        "hardware_package.source",
        "hardware_package.fixes[0].evidence",
        "base_registration",
        "revision_note",
        "theory.item_5",
        "theory.supplement",
        "theory.v4_2_rule_note.supplement",
        "amendment.h_d6_items_of_v4_1",
        "amendment.h_d7_items_of_v4_2",
        "amendment.h_d8_items",
        "amendment.h_d8a_items",
        "reblind_derivation.version_note",
    )
    bad_tokens = (
        OLD_PKG_REL,
        "v4.3.1-DRAFT",
        "v4.3-DRAFT",
        "chain R v4.2",
        "chain R v4.3.1",
        "THEOREM_v4_2",
        "$WS/readback",
        "prejob_v41",
        "design_assumption (R)",
        "refused by v4.3 check_user_package.py",
        "duplicate-key block published",
        "duplicate block are public",
        "publish the duplicate block before unsealing",
        "published with the decode commitment",
    )

    def scan(obj, path=""):
        if any(path == p or path.startswith(p + ".") or path.startswith(p + "[") for p in skip_prefixes):
            return
        if isinstance(obj, dict):
            for k, v in obj.items():
                p = f"{path}.{k}" if path else k
                for tok in bad_tokens:
                    if tok in str(k):
                        stale.append(("KEY", tok, p))
                scan(v, p)
        elif isinstance(obj, list):
            for i, v in enumerate(obj):
                scan(v, f"{path}[{i}]")
        elif isinstance(obj, str):
            for tok in bad_tokens:
                if tok in obj:
                    stale.append(("VAL", tok, path, obj[:140]))

    scan(D)
    # Also scan deprecated_copies specifically for "refused by v4.3 check_user_package.py"
    for idx, dc in enumerate(D["hardware_package"]["deprecated_copies"]):
        if "refused by v4.3 check_user_package.py" in dc:
            stale.append(("VAL", "refused by v4.3 check_user_package.py", f"hardware_package.deprecated_copies[{idx}]"))

    if stale:
        raise SystemExit(f"REFUSED: stale active-state token(s) remain in DRAFT: {stale}")

    report = {
        "format": "w17-integrate-draft-build/1",
        "base_registration": {"file": "w16_campaign_v4_3_1/campaign_v4_3_1.json", "sha256": base_sha},
        "draft_registration": {"file": "w17_campaign_v4_3_2/campaign_v4_3_2_DRAFT.json", "sha256": draft_sha},
        "user_package": {"root": PKG_REL, "n_files": len(pkg_files), "tree_digest": tree_digest, "files": pkg_files},
        "pins_removed_count": len(removed_pins),
        "pins_added_count": len(pkg_files),
        "pins_total_count": len(D["pins"]),
        "all_pins_verified_on_disk": True,
        "stale_active_tokens": stale,
        "theory_supplement_preserved": {
            "file": D["theory"]["supplement"]["file"],
            "sha256": D["theory"]["supplement"]["sha256"],
        },
    }
    os.makedirs(os.path.dirname(REPORT_OUT), exist_ok=True)
    with open(REPORT_OUT, "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=1, ensure_ascii=False)
        fh.write("\n")
    print(json.dumps({
        "draft_sha256": draft_sha,
        "n_pkg_files": len(pkg_files),
        "tree_digest": tree_digest,
        "pins_total": len(D["pins"]),
        "all_pins_verified_on_disk": True,
        "stale_active_tokens": len(stale),
    }, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
