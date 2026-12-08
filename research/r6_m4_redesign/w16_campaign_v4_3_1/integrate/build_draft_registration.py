"""build_draft_registration.py -- Campaign v4.3.1 (Decision H-D8a) INTEGRATOR:
Build w16_campaign_v4_3_1/campaign_v4_3_1_DRAFT.json and .sha256 cleanly from frozen
w15_campaign_v4_3/campaign_v4_3.json (sha256 668b8444...5fb48) and the 37-file
w16_campaign_v4_3_1/USER_PACKAGE/, resolving every V-eval6 AUDIT, H4-F1, and REHEARSE finding:
  1. L2-M2: downloaded public submission_B.json required & SHA-256 verified against local publish/submission_B.json
     in s4g_referee (refetch --job B, final) and s4p_order (verify, open); rehearsal branch B43 added (40 branches)
  2. H4-F1: protocol42/budget_v42.py direct post-hoc defense-in-depth (reject invalid/NaN/bool/negative submitted_cap,
     reject submitted_cap > registered_cap with SUBMITTED_CAP_ABOVE_REGISTERED, clamp U2 threshold to min(sub,reg)+tol)
  3. prejob_v431.py: protocol42/prejob_v431.py (copied from w13 prejob_v41.py, untouched) fixing L82 CALZXT_minus_CALZ_err
     key typo and adding math.isfinite guard on remaining_after_s (P5_REMAINING_INVALID) & usage_s
  4. L1-N3 / L1-N4 / L2-N3 / L2-N5 / REHEARSE N3: hwlib.submit_job same-attempt burn refusal; referee_v42.unseal keeps
     SIGMA closed when Job B fails C1/F13 or psi_phase marks Job B INVALID; s4d_submit stdout hint; docstring alignments;
     r6env.sh default REG -> campaign_v4_3_1.json & $RB outside $WS/$INST
  5. Documentation & metadata hygiene: L2-N1 (L580 Korean mistranslation), L2-N2 (RULE_V42_NOTE / REBLIND_V4X_RULE),
     L2-N4 (v4.3.1 labels), L3-M1 (R9 Out-of-Model Risk Summary Box), L3-M3 (Claude Opus 5.5 -> Antigravity Gemini 4
     provenance & no-human-review / no-Fable-v4.3+ notice), REHEARSE N1-N2, and zero stale active-state fields.

theory.supplement temporarily stays pointing to w15_campaign_v4_3/theory/THEOREM_v4_3.md (3763be90...fcb0)
in this DRAFT until the main session writes THEOREM_v4_3_1.md and Freeze re-hashes the final v4.3.1 registration.
"""
import copy
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
W16 = os.path.dirname(HERE)
R6 = os.path.dirname(W16)
W15 = os.path.join(R6, "w15_campaign_v4_3")
PKG = os.path.join(W16, "USER_PACKAGE")
PKG_REL = "w16_campaign_v4_3_1/USER_PACKAGE"
OLD_PKG_REL = "w15_campaign_v4_3/USER_PACKAGE"
BASE_REG = os.path.join(W15, "campaign_v4_3.json")
BASE_REG_SHA = "668b8444aa1ed8e2acc5078b9cdb19bd6738a88a9ead205f667c228e5935fb48"
THEOREM_V43_SHA = "3763be907a6ed16ca7de5ffd26fec84348abf7394b11bdd4d256af9d2c11fcb0"
DRAFT_OUT = os.path.join(W16, "campaign_v4_3_1_DRAFT.json")
DRAFT_SHA = os.path.join(W16, "campaign_v4_3_1_DRAFT.sha256")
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
        raise SystemExit(f"REFUSED: base campaign_v4_3.json sha256 mismatch: {base_sha} != {BASE_REG_SHA}")

    F = json.load(open(BASE_REG, encoding="utf-8"))
    D = copy.deepcopy(F)

    pkg_files = collect_user_package()
    if len(pkg_files) != 37:
        raise SystemExit(f"REFUSED: expected 37 pinned files in USER_PACKAGE, got {len(pkg_files)}")

    # 1. Top-level metadata (v4.3.1-DRAFT, Decision H-D8a)
    D["format"] = "r6-campaign-v4.3.1/1"
    D["campaign_version"] = "v4.3.1-DRAFT"
    D["revision"] = "v4.3.1-DRAFT"
    D["amendment_revision"] = 1
    D["created"] = "2026-12-08"
    D["title"] = (
        "R6 campaign v4.3.1 (DRAFT): H-direct / T5 / (4,4), fixed N_T = 8,192, rule S v3, blind analyst, KF-G, "
        "Job B PUB-order randomisation, calibration pre-job (prejob_v431) and probes INSIDE the 480 s hard cap, "
        "duplicate-key block, randomisation p-value (NOT COMPUTED fallback), exact-law F8 probe thresholds, "
        "verified-byte launcher, return-package sigma hygiene S1-S5, public submission_B.json verification (L2-M2), "
        "direct budget cap defense-in-depth (H4-F1), and single pinned USER_PACKAGE (37 files)"
    )
    D["producer"] = "R6 / w16 INTEGRATOR (w16_campaign_v4_3_1/integrate/build_draft_registration.py, Antigravity / Gemini 4)"
    D["milestone"] = "MILESTONE_H (M4H); decisions H-D1..H-D8, H-D8a (auto-approved; user confirmation required before hardware)"
    D["base_registration"] = {
        "file": "w15_campaign_v4_3/campaign_v4_3.json",
        "revision": "v4.3",
        "sha256": base_sha,
    }
    D["revision_note"] = (
        "v4.3.1-DRAFT (2026-12-08, simulation only, no target data exist): amendment of frozen campaign v4.3 "
        f"(sha256 {base_sha}) by Decision H-D8a (MILESTONE_H.md), resolving all V-eval6 AUDIT, H4-F1, and REHEARSE "
        "findings without relaxing any milestone criterion: (1) L2-M2 downloaded public submission_B.json required & "
        "SHA-256 verified outside $WS/$INST in s4g_referee (refetch --job B, final) and s4p_order (verify, open), plus "
        "rehearsal branch B43 (40 branches total); (2) H4-F1 direct post-hoc defense-in-depth in protocol42/budget_v42.py "
        "(reject non-finite/bool/negative submitted_cap and submitted_cap > registered_cap, clamp U2 threshold to "
        "min(submitted_cap, registered_cap) + tol); (3) protocol42/prejob_v431.py fixing L82 CALZXT_minus_CALZ_err key "
        "omission and adding finite guard on remaining_after_s (P5_REMAINING_INVALID) & usage_s; (4) L1-N3 same-attempt "
        "burn refusal in hwlib.submit_job, L1-N4 SIGMA kept closed in referee_v42.unseal when Job B fails C1/F13 or "
        "psi_phase marks Job B INVALID, L2-N3/N5/REHEARSE N3 fixes; (5) documentation cleanups L2-N1/N2/N4, L3-M1 "
        "(R9 out-of-model risk summary), L3-M3 (Claude Opus 5.5 -> Antigravity Gemini 4 provenance, no Fable 5.2 Max "
        "re-review on v4.3/v4.3.1, no human review), REHEARSE N1-N2, and 37-file w16_campaign_v4_3_1/USER_PACKAGE/.  "
        "theory.supplement temporarily points to w15_campaign_v4_3/theory/THEOREM_v4_3.md (3763be90...fcb0) until the "
        "main session creates THEOREM_v4_3_1.md and Freeze re-hashes the final v4.3.1 registration."
    )
    D["status"] = (
        "DRAFT before Freeze (simulation only; NOT frozen; NOT for hardware).  No target data exist; nothing was "
        "submitted to IBM.  All noise and billing numbers are assumptions (SPEC sections 6 and 8, R5 model, "
        "kf_gap/physics; out-of-model robustness in research/r9_robustness/REPORT_R9.md).  Provenance: v4.1/v4.2 and "
        "initial v4.3 fixers were authored by Claude Opus 5.5; after Claude reached its weekly usage limit on "
        "2026-12-08 03:03 KST, Antigravity (Gemini 4) completed v4.3, V-eval6, and this v4.3.1-DRAFT (Decision H-D8a).  "
        "Cross-model AI verification only; no Fable 5.2 Max re-review on v4.3/v4.3.1; no human review.  Required before "
        "hardware: main-session creation of THEOREM_v4_3_1.md, Freeze re-hashing, independent verification, and the "
        "user's confirmation of H-D1..H-D8a.  Benchmark, not cryptanalysis."
    )
    h_d8_items = copy.deepcopy(F["amendment"]["h_d8_items"])
    h_d8_items["4"] = (
        "included (fix_package: single USER_PACKAGE layout with tools/check_user_package.py, tools/r6env.sh, "
        "G1-G8 guide/checklist/CLI fixes, s5_publish readback-instance, s4g require_refetch, rehearsal max_reads=30 + "
        "stubenv + B39-B42 + package_all; superseded in v4.3.1 by the 37-file w16_campaign_v4_3_1/USER_PACKAGE/)"
    )
    h_d8_items["5"] = (
        "included (fix_integrity: rule_v42_extras.py v3 catches every Exception -> p = NOT COMPUTED; "
        "referee_v42.unseal compute_p=False fallback; theory supplement updated in w15_campaign_v4_3/theory/THEOREM_v4_3.md)"
    )
    D["amendment"] = {
        "format": "r6-campaign-v4-amendment/1",
        "id": "v4.3.1-DRAFT",
        "frames": {"enabled": False},
        "note": "frame consistency F-C NOT adopted (H-D6, H-D7, H-D8, H-D8a); hook kept, disabled",
        "decision": "MILESTONE_H.md H-D8, H-D8a",
        "h_d8a_items": {
            "L2-M2": "included (s4g_referee.py refetch --job B & final, s4p_order.py verify & open require downloaded public submission_B.json outside $WS/$INST, verified SHA-256 == local publish/submission_B.json else PUBLIC_SUBMISSION_B_MISMATCH; readbacks moved to $RB; rehearsal branch B43 added -> 40 branches B01-B43)",
            "H4-F1": "included (protocol42/budget_v42.py rejects non-finite/bool/negative submitted_cap with SUBMITTED_CAP_INVALID, rejects submitted_cap > registered_cap with SUBMITTED_CAP_ABOVE_REGISTERED, clamps U2 threshold to min(submitted_cap, registered_cap) + tol; 100% identical on finite in-cap inputs)",
            "prejob_v431": "included (protocol42/prejob_v431.py derived from the untouched w13 pre-job module: fixes L82 CALZXT_minus_CALZ_err report key, adds math.isfinite guard on remaining_after_s -> P5_REMAINING_INVALID and usage_s -> P5_USAGE_MALFORMED; 100% finite parity on thresholds 92/193/192)",
            "L1-N3": "included (hwlib.submit_job refuses Job B if ANY burn record exists in $INST/USE_LEDGER.jsonl except an identical-attempt targets_job_submission_intent)",
            "L1-N4": "included (protocol42/referee_v42.py unseal leaves SIGMA closed when Job B fails C1/F13 or psi_phase marks Job B INVALID; s4g_referee final writes opened_map.json only when SIGMA actually opened)",
            "docs_and_hygiene": "included (L2-N1 L580 Korean translation fix, L2-N2 RULE_V42_NOTE & REBLIND_V4X_RULE frozen v4.3.1 headers, L2-N3/N4/N5 CLI/docstring/label fixes, L3-M1 R9 out-of-model risk summary box, L3-M3 Claude Opus 5.5 -> Antigravity Gemini 4 provenance & review notices, REHEARSE N1-N3 fixes, active registration metadata cleanup)",
        },
        "h_d8_items": h_d8_items,
        "h_d7_items_of_v4_2": F["amendment"]["h_d7_items_of_v4_2"],
        "h_d6_items_of_v4_1": F["amendment"]["h_d6_items_of_v4_1"],
        "v41_fragment": F["amendment"]["v41_fragment"],
    }
    D.pop("freeze", None)

    # 2. Pins: remove old w15 USER_PACKAGE pins and superseded w13 prejob_v41.py pin; add all 37 w16 USER_PACKAGE pins
    pins = D["pins"]
    removed_pins = sorted(
        k for k in pins
        if k.startswith(OLD_PKG_REL + "/") or k == "w13_campaign_v4_1/protocol/prejob_v41.py"
    )
    for k in removed_pins:
        del pins[k]
    for k, v in pkg_files.items():
        pins[k] = v
    D["pins"] = dict(sorted(pins.items()))
    D["pins_note"] = (
        "sha256 of every code / data file the decision path or chain R reads (paths relative to research/r6_m4_redesign): "
        "w7/w8/w9/w10/w11/w13 shared protocol & audit pins and every file of the single pinned user package "
        "w16_campaign_v4_3_1/USER_PACKAGE/ (37 files, including protocol42/prejob_v431.py, protocol42/budget_v42.py, "
        "protocol42/referee_v42.py, rule/rule_v42_extras.py, secrets/, guide/, tools/).  Active analyst allow-list in "
        "this DRAFT is w15_campaign_v4_3/analyst_allowlist_v4_3.json (updated to analyst_allowlist_v4_3_1.json at Freeze); "
        "v4 rev-1, v4.1, and v4.2 allow-lists stay pinned as history only."
    )

    # Verify every pin in D["pins"] exists on disk and matches sha256
    bad_pins = []
    for rel, expected in D["pins"].items():
        fp = os.path.join(R6, rel)
        if not os.path.isfile(fp) or sha_file(fp) != expected:
            bad_pins.append(rel)
    if bad_pins:
        raise SystemExit(f"REFUSED: {len(bad_pins)} pin(s) missing or mismatched: {bad_pins[:10]}")

    # 3. calibration_prejob block -> point to w16 USER_PACKAGE/protocol42/prejob_v431.py
    cp = D["calibration_prejob"]
    prejob_rel = f"{PKG_REL}/protocol42/prejob_v431.py"
    cp["decision"] = "H-D6 item 3; H-D8a (prejob_v431 L82 CALZXT_minus_CALZ_err fix + finite remaining_after_s guard)"
    cp["module_file"] = prejob_rel
    cp["module_sha256"] = D["pins"][prejob_rel]
    cp["reasons_do_not_start"] = [
        "P0_* integrity",
        "P1_MODAL_CELL_MISMATCH",
        "P2_LEAKAGE",
        "P3_NONQND_Q0",
        "P4_NONQND_Q1",
        "P5_CAP_NOT_HONOURED",
        "P5_USAGE_WINDOW",
        "P5_USAGE_NOT_REPORTED / P5_USAGE_MALFORMED / P5_REMAINING_NOT_GIVEN / P5_REMAINING_INVALID",
    ]
    cp["budget"]["v4_2_note"] = (
        "cap 35 s (V-eval4 C7); remaining_needed_after_prejob_s = rule W before A (reserve A + tol + reserve B + tol) "
        "so that the pinned prejob_v431.evaluate P5 window test equals rule W (and rejects NaN/inf/bool remaining_after_s "
        "with P5_REMAINING_INVALID); remaining_needed_before_prejob_s = rule W before PRE (not read by prejob_v431)"
    )

    # 4. Hardware package block
    hp = D["hardware_package"]
    budget_rel = f"{PKG_REL}/protocol42/budget_v42.py"
    hp["decision"] = "H-D6 item 4; H-D7 item 1; H-D8 items 1-5; H-D8a (V-eval6 AUDIT & H4-F1)"
    hp["source"] = (
        f"{PKG_REL}/ (the ONE user package, H-D8 items 1-5 + H-D8a: guide, protocol42 incl. prejob_v431.py, secrets, "
        "rule, tools; 37 pinned files derived from frozen w15_campaign_v4_3/USER_PACKAGE/ + w13 prejob_v41.py)"
    )
    hp["operator_chain"] = "chain R v4.3.1 (operator_chain block; w16 USER_PACKAGE); chain T is not registered"
    tree_digest = hashlib.sha256("".join(f"{k}:{v}\n" for k, v in sorted(pkg_files.items())).encode()).hexdigest()
    hp["package_tree"] = {
        "root": PKG_REL,
        "n_files": len(pkg_files),
        "digest": tree_digest,
        "note": f"aggregate digest sha256 of 'path:sha256\\n' over every file of {PKG_REL} (37 files; every file is also pinned)",
    }
    hp["fixes"][0] = {
        "id": 1,
        "finding": "w12 check 3-1; V-eval6 H4-F1 (H-D8a)",
        "file": budget_rel,
        "sha256": D["pins"][budget_rel],
        "fix": (
            f"budget ({budget_rel}): rejects invalid/non-finite/bool/negative submitted_cap (SUBMITTED_CAP_INVALID), "
            "refuses submitted_cap > registered_cap (SUBMITTED_CAP_ABOVE_REGISTERED), and clamps the cap-not-honoured "
            "threshold to min(submitted_cap, registered_cap) + tol (direct post-hoc defense-in-depth, H4-F1)"
        ),
        "evidence": "package check c1 E2-E3, c7 F1; w16_campaign_v4_3_1/integrate/RESULTS.md H4-F1 unit & 10,000-trial parity tests",
    }
    hp["fix_files_sha256"]["1"] = {budget_rel: D["pins"][budget_rel]}
    hp["deprecated_copies"] = [
        "w15_campaign_v4_3/USER_PACKAGE/ (previous v4.3 package, 36 files; not pinned by v4.3.1; refused by check_user_package.py and s0_preflight.py)",
        *hp["deprecated_copies"],
    ]

    # 5. Operator chain block
    oc = D["operator_chain"]
    oc["decision"] = "H-D7 item 1 (and items 4, 5); H-D8 items 1-5; H-D8a"
    oc["chain"] = "chain R v4.3.1 (w16 USER_PACKAGE; H-D8 items 1-5 + H-D8a)"
    oc["package"] = PKG_REL
    for k in list(oc["modules"]):
        oc["modules"][k]["file"] = repoint(oc["modules"][k]["file"])
        oc["modules"][k]["sha256"] = D["pins"][oc["modules"][k]["file"]]
    oc["modules"]["prejob_v431"] = {
        "file": prejob_rel,
        "sha256": D["pins"][prejob_rel],
    }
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

    # H4-F1 budget_C5
    oc["budget_C5"] = (
        "protocol42/budget_v42.py reads every number from the budget block (caps fragment rules U1, U2, H, W) and "
        "accepts the v4.1 shape; a missing / NaN / inf / negative / non-numeric usage counts as "
        "max(submitted cap, reserve) + tolerance (PRE and P2 stop instead); v4.3.1 H4-F1 direct post-hoc defense: "
        "non-finite / bool / negative submitted_cap fails closed (SUBMITTED_CAP_INVALID), submitted_cap > registered_cap "
        "fails closed (SUBMITTED_CAP_ABOVE_REGISTERED), and the U2 cap-not-honoured threshold is clamped to "
        "min(submitted_cap, registered_cap) + tol."
    )

    # L2-M2 publication & export_fidelity
    oc["publication"] = (
        "every artefact of guide section 0.4 is copied to a public, time-stamped place chosen by the user (option 1: "
        "public GitHub gist; option 2: a public repository of the user's choice) and read back by download + sha256 "
        "before the value is used (instance public 4 files via s5_publish.py readback-instance into $RB0 before "
        "s0_preflight; attempt files via s5_publish.py readback into $RB, strictly outside $WS and $INST; v4.3.1 L2-M2 "
        "requires downloaded public $RB/submission_B.json for s4p_order verify/open and s4g_referee refetch --job B / final)"
    )
    oc["export_fidelity"]["decision"] = "orchestrator item 5; theory.supplement (INT-E), section A6 item 15 (integrate fix F13); v4.3.1 L2-M2"
    oc["export_fidelity"]["rule"] = (
        "before the gate (Job A) and before the final verdict (Job B) the REFEREE re-fetches the IBM job by the "
        "ibm_job_id recorded at submission (status first), re-exports it with the pinned exporter (Job B: re-ordered "
        "by circuit-metadata ID through pinned operator_v41 against the downloaded PUBLIC submission_B.json outside "
        "$WS and $INST, verified SHA-256 == local publish/submission_B.json and matching ibm_job_id, L2-M2) and "
        "compares its sha256 with the PUBLISHED shot-file sha256; publish/refetch_<job>.json (ID-free)"
    )
    oc["export_fidelity"]["on_failure"] = (
        "s4g_referee.py refuses gate/final without writing anything (attempt continues) if publish/refetch_<job>.json "
        "is absent and prints the exact r6py refetch command; s4g_referee.py refetch --job B and final (when Job B data "
        "exist) and s4p_order.py verify/open refuse without writing anything if downloaded public $RB/submission_B.json "
        "is missing, inside $WS/$INST, invalid JSON, or diverges from local publish/submission_B.json "
        "(PUBLIC_SUBMISSION_B_MISMATCH, L2-M2); once refetch runs, failed re-fetch, other job id, sha256 mismatch (or "
        "missing record if referee_v42 is called directly): Job A -> gate STOP (no conclusion); Job B -> INVALID "
        "(no conclusion, SIGMA stays closed per L1-N4); blocking only"
    )

    # L1-N3 / L1-N4 seals, attempt_rules, close_out, sigma_hygiene
    oc["seals"]["decision"] = "orchestrator item 2; theory.supplement section B4 requirement 12 (i) (integrate fix F9); v4.3.1 L1-N4"
    oc["seals"]["sigma"] = (
        "referee_sigma/: sigma_map.json (target IDs -> key), sigma_secret.json (salt); opened ONLY by s4g_referee.py "
        "final when a verdict on the targets is due (hwlib.verdict_due) AND Job A said RUN_B, Job B passed C1/F13, and "
        "psi_phase marked Job B VALID (v4.3.1 L1-N4; load_sigma_checked refuses otherwise and before decode commitments "
        "are public, and burns the instance in USE_LEDGER.jsonl BEFORE reading); referee_v42.unseal fixes Rep (gate "
        "RUN_B, Job B VALID) from the PSI seal BEFORE calling open_sigma() and leaves SIGMA closed on any INVALID/C1/F13 "
        "failure; close-out of stopped attempts and s6_package NEVER open SIGMA."
    )
    oc["seals"]["residual"] = (
        "who holds the operator circuits can compute sigma (r = 11; KAT circuits equal the key-2 / key-3 target "
        "circuits): the operator and the audit are sigma-aware by construction (theory.supplement B4 requirement 10); "
        "their discretion is limited by the registered rules (procedural)"
    )
    oc["attempt_rules"] = (
        "one workspace = one attempt; usage of earlier attempts of the same base registration inside the 28-day window "
        "enters rule H through s0_preflight --prior-attempt-ws; a new attempt after any QPU usage is allowed only when "
        "rules H and W hold; a pre-data failure never changes a cap or a rule; every attempt is published (publishable "
        "part of return package only). INSTANCE REUSE / BURN RULE (H-D8 item 3 S4; v4.3.1 L1-N3): an instance is BURNED "
        "as soon as (a) its SIGMA seal is opened (load_sigma_checked, recorded before reading), or (b) sigma-dependent "
        "material leaves the operator side (targets-job submission intent recorded before sampler.run, or user-recorded "
        "release of operator_side/, referee_sealed/, circuit or ISA files via s6_package.py --record-burn). Burn records "
        "live in $INST/USE_LEDGER.jsonl (mode 0600, no ID, no key); s0_preflight refuses a new workspace on a burned "
        "instance (checking both USE_LEDGER.jsonl and --prior-attempt-ws) and hwlib.submit_job refuses targets-job "
        "submission if ANY burn record exists in USE_LEDGER.jsonl except an identical-attempt "
        "targets_job_submission_intent (so same-attempt --record-burn or sigma_seal_opened also blocks Job B, L1-N3); "
        "a burned instance requires a NEW re-blind. An attempt stopped before (a) and (b) leaves the instance reusable "
        "provided private files stay unshared."
    )
    oc["close_out"] = (
        "an attempt that ends without a VALID exported and analysed Job B (probe / pre-job DO_NOT_START, audit alarm, "
        "gate STOP, rule U2 / H, Job B window, refused export, cut / failed Job A or B, or Job B failing C1/F13 or "
        "marked INVALID in psi_phase per v4.3.1 L1-N4) is closed by s4g_referee final without opening the SIGMA seal "
        "(outcome.json 'no-conclusion', sigma_seal 'closed ...', no opened_map.json written; if Job A/B data exist, "
        "decided from the PSI seal alone without invoking open_sigma()); s6_package never opens SIGMA (uses a temporary "
        "0700 scan map from PSI + label-invariant target binding, deleted immediately) and publishes only the publishable "
        "part after both leakscan and sigma-hygiene scan report 0 findings."
    )
    oc["sigma_hygiene"]["decision"] = "H-D8 item 3 (V-eval5 H2-f; theory.supplement section B4 requirements 3, 6, 12); v4.3.1 L1-N3 & L1-N4"
    oc["sigma_hygiene"]["S3_sigma_only_when_verdict_due"] = (
        "hwlib.verdict_due (targets job has decode_<T>.json and shots_<T>.json); load_sigma_checked refuses otherwise; "
        "referee_v42.unseal (v4.3.1 L1-N4) calls open_sigma() ONLY when Job A said RUN_B, Job B passed C1/F13, and "
        "psi_phase marked Job B VALID, leaving SIGMA closed and writing no opened_map.json on any INVALID/C1/F13 failure "
        "or non-verdict close-out; s6_package never opens SIGMA (uses temporary 0700 PSI + label-invariant scan map)"
    )
    oc["sigma_hygiene"]["S4_instance_reuse_and_burn"] = (
        "$INST/USE_LEDGER.jsonl (mode 0600, no ID, no key); BURN_KINDS = [sigma_seal_opened, "
        "targets_job_submission_intent, user_recorded_release]; enforced by s0_preflight (ledger + --prior-attempt-ws "
        "defense in depth), hwlib.submit_job (v4.3.1 L1-N3: refuses Job B on ANY burn record except an identical-attempt "
        "targets_job_submission_intent), and s6_package --record-burn"
    )

    # 6. Reblind derivation block
    rd = D["reblind_derivation"]
    rd["decision"] = "H-D7 item 4; V-eval4 condition C4; H-D8 items 2, 3, 4; H-D8a"
    for k in ("rule_file", "tool_file", "check_file"):
        rd[k] = repoint(rd[k])
    rd["rule_sha256"] = D["pins"][rd["rule_file"]]
    rd["tool_sha256"] = D["pins"][rd["tool_file"]]
    rd["check_sha256"] = D["pins"][rd["check_file"]]
    rd["public_digest_policy"] = rd["public_digest_policy"].replace("THEOREM_v4_2", "theory.supplement")
    rd["checks"]["regression_test"] = rd["checks"]["regression_test"].replace(
        "w15_campaign_v4_3/integrate/tools/t_sigma_leak_enum.py",
        "w16_campaign_v4_3_1/integrate/tools/t_sigma_leak_enum.py",
    )
    rd["enforced_by"] = [
        x.replace(
            "w15_campaign_v4_3/integrate/tools/t_sigma_leak_enum.py",
            "w16_campaign_v4_3_1/integrate/tools/t_sigma_leak_enum.py",
        )
        for x in rd["enforced_by"]
    ]

    # 7. Duplicate key block, randomisation statistic, outcome table
    rule_rel = f"{PKG_REL}/rule/rule_v42_extras.py"
    rule_sha = D["pins"][rule_rel]
    D["duplicate_key_block"]["code"] = repoint(D["duplicate_key_block"]["code"])
    D["duplicate_key_block"]["module_sha256"] = rule_sha
    D["duplicate_key_block"]["reporting"] = D["duplicate_key_block"]["reporting"].replace(
        "THEOREM_v4_2 section B1", "theory.supplement section B1"
    )
    D["duplicate_key_block"]["validity"] = D["duplicate_key_block"]["validity"].replace(
        "THEOREM_v4_2 Lemmas B1.2, B1.3", "theory.supplement Lemmas B1.2, B1.3"
    )

    rs = D["randomisation_statistic"]
    rs["code"] = repoint(rs["code"])
    rs["module_sha256"] = rule_sha
    for k in ("computation", "null_hypothesis", "guarantee", "pre_registered_reading"):
        if isinstance(rs.get(k), str):
            rs[k] = rs[k].replace("THEOREM_v4_2", "theory.supplement")

    D["outcome_table"]["campaign"]["partial (DUPLICATE_KEY)"] = (
        D["outcome_table"]["campaign"]["partial (DUPLICATE_KEY)"].replace("THEOREM_v4_2", "theory.supplement")
    )
    D["outcome_table"]["code"] = (
        f"{rule_rel}: target_statuses_v42 (wrapped by the v4.3.1 referee protocol42/referee_v42.py of H-D7 item 1 / H-D8 item 5 / H-D8a L1-N4)"
    )

    # 8. Theory block: keep theory.supplement temporarily pointing to w15 THEOREM_v4_3.md (3763be90...) in DRAFT;
    #    re-point RULE_V42_NOTE.md and remove stale THEOREM_v4_2 active scope reference
    assert D["theory"]["supplement"]["file"] == "w15_campaign_v4_3/theory/THEOREM_v4_3.md"
    assert D["theory"]["supplement"]["sha256"] == THEOREM_V43_SHA
    D["theory"]["v4_2_rule_note"]["note_file"] = f"{PKG_REL}/rule/RULE_V42_NOTE.md"
    D["theory"]["v4_2_rule_note"]["note_sha256"] = D["pins"][f"{PKG_REL}/rule/RULE_V42_NOTE.md"]
    D["theory"]["v4_2_rule_note"]["scope"] = (
        "the note covers only the blocking lemma and the randomisation p-value of this part; the governing theory "
        "document is registration theory.supplement (w15_campaign_v4_3/theory/THEOREM_v4_3.md in this DRAFT; "
        "updated to w16_campaign_v4_3_1/theory/THEOREM_v4_3_1.md at Freeze)"
    )
    D["theory"]["randomisation_null"] = D["theory"]["randomisation_null"].replace(
        "THEOREM_v4_2 (B2.15)", "theory.supplement (B2.15)"
    )
    D["theory"]["v4_2_statement"] = D["theory"]["v4_2_statement"].replace(
        "THEOREM_v4_2", "theory.supplement"
    )
    D["theory"]["v4_3_1_statement"] = (
        "H-D8a (v4.3.1) preserves the per-key bound 9e-7, campaign bound 9e-6, and randomisation theorem B2 bound "
        "2/10!: (1) L2-M2 public submission_B.json verification strengthens (INT-E) without relaxing any blocking rule; "
        "(2) H4-F1 budget_v42 cap defense-in-depth is purely blocking on invalid/forged caps and identical on all "
        "finite in-cap inputs; (3) prejob_v431 fixes the report-only CALZXT_minus_CALZ_err key and adds a fail-closed "
        "P5_REMAINING_INVALID guard on non-finite remaining_after_s (pre-data F_0-measurable blocking only); "
        "(4) L1-N3 same-attempt burn refusal and L1-N4 keeping SIGMA closed on invalid/C1/F13-failed Job B tighten "
        "B4 sigma hygiene without changing any valid verdict."
    )

    # 9. Operator procedure list
    op = D["operator_procedure"]
    op[0] = (
        f"GUIDE: {PKG_REL}/guide/OPERATOR_GUIDE_KO.md (pinned in operator_chain.documents); "
        "before any step source tools/r6env.sh and run tools/check_user_package.py --show; "
        "every number is read from this registration by the pinned chain R scripts (executed via guide/ref/verified_run.py)."
    )
    op[5] = (
        "PRE-JOB: build + audit (KF0 kf-type, CAL types) -> submit (cap 35 s) -> fetch -> usage -> evaluate with the "
        "pinned prejob_v431 (package evaluator only cross-checks) -> START valid 2 h."
    )
    op[7] = (
        "JOB B: within 2 h of A's results; PUBs in the sealed order (operator_v41), results re-ordered by metadata id; "
        "analyst; publish (incl. submission_B.json) and read back into $RB (outside $WS/$INST); order verify with "
        "--public-file $RB/submission_B.json; referee re-fetch + re-export of B with --public-file $RB/shots_B.sha256 "
        "--public-file $RB/submission_B.json (export fidelity, L2-M2); final with --public-file $RB/submission_B.json "
        "(F13 + C1 -> duplicate-key block published -> Rep from the PSI seal -> SIGMA seal opened ONLY if Job B is VALID "
        "per L1-N4 -> referee_v41 on the merged map -> audit binding = SIGMA -> v4.2 statuses, then the randomisation "
        "p-value or NOT COMPUTED); s6 package; account clean-up."
    )
    op[9] = (
        "SEALED MATERIAL & INSTANCE REUSE: PSI seal (referee_psi/) and SIGMA seal (referee_sigma/) outside the "
        "repository; SIGMA opens ONLY inside s4g_referee.py final when a verdict on the targets is due AND Job B passed "
        "C1/F13 and psi_phase marked Job B VALID (v4.3.1 L1-N4), never on invalid/stopped close-out or s6_package; no "
        "file that can become public (RUN_FILES.sha256, preflight.json, audit receipts, events, return/public/*, "
        "top-level return/SHA256SUMS, return/leakscan_public.json, return/sigma_hygiene.json across ALL attempts "
        "including stopped attempts) holds an ID->key pairing or an unsalted sigma-dependent digest (s6_package enforces "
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

    # Audit: check zero stale active-state references in DRAFT
    stale = []
    skip_prefixes = (
        "design_screens",
        "fragments",
        "verification",
        "hardware_package.deprecated_copies",
        "hardware_package.source",
        "base_registration",
        "revision_note",
        "theory.item_5",
        "theory.supplement.derived_from",
        "theory.supplement.status",
        "theory.supplement.review_state",
        "amendment.h_d6_items_of_v4_1",
        "amendment.h_d7_items_of_v4_2",
        "reblind_derivation.version_note",
    )
    bad_tokens = (
        OLD_PKG_REL,
        "v4.3-DRAFT",
        "pending main-session",
        "chain R v4.2",
        "THEOREM_v4_2",
        "$WS/readback",
        "prejob_v41",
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
                    stale.append(("VAL", tok, path, obj[:120]))

    scan(D)
    if stale:
        raise SystemExit(f"REFUSED: stale active-state token(s) remain in DRAFT: {stale}")

    report = {
        "format": "w16-integrate-draft-build/1",
        "base_registration": {"file": "w15_campaign_v4_3/campaign_v4_3.json", "sha256": base_sha},
        "draft_registration": {"file": "w16_campaign_v4_3_1/campaign_v4_3_1_DRAFT.json", "sha256": draft_sha},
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
