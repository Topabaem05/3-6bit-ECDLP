"""c9_results.py -- w13 package check: results.json (PASS/FAIL per item + overall line) from out/*.json.  Aggregates only.

Items: registration / read-only trees; each of the five w12 FAIL findings re-tested on the fixed copies; the w12 PASS
items re-run on the fixed copies (parts' own tests, independent audit, secrets, guide); the v4.1 additions (pre-job,
KF-G, PUB order, mandatory hardened audit); the full Aer dry run of appendix A up to (not including) submission.
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
O = os.path.join(HERE, "out")


def j(name):
    p = os.path.join(O, name)
    return json.load(open(p)) if os.path.exists(p) else None


c0b, c0a, c0c = j("c0_snapshot_before.json"), j("c0_snapshot_after.json"), j("c0_compare_before_after.json")
c1, c2, c3 = j("c1_tools_extra.json"), j("c2_own_audit.json"), j("c3_secrets_check.json")
c3b, c3c, c4 = j("c3b_hardened_audit_reblinded.json"), j("c3c_public_ignored.json"), j("c4_guide_dryrun.json")
c4b, c5, c6, c7 = j("c4b_guide_tampers.json"), j("c5_id_hygiene.json"), j("c6_rerun_summary.json"), j("c7_fixes.json")
checks = []


def add(item, target, ok, notes):
    checks.append(dict(item=item, target=target, status="PASS" if ok else "FAIL", notes=notes))


g = lambda d, *ks: (d or {}).get(ks[0]) if len(ks) == 1 else g((d or {}).get(ks[0]), *ks[1:])  # noqa: E731
# ------------------------------------------------------------------ 0. integrity
c0b2, c0a2, c0c2 = j("c0_snapshot_before2.json"), j("c0_snapshot_after2.json"), j("c0_compare_before2_after2.json")
reg_ok = all(x and x["registration"]["equals_rev1"] and x["registration"]["pins_ok"] == 20 and
             x["registration"]["design_screens_ok"] == 3 for x in (c0b, c0a, c0b2, c0a2))
pt = (c0c or {}).get("per_tree", {})
same = {t: v == {"changed": 0, "added": 0, "removed": 0} for t, v in pt.items()}
pt2 = (c0c2 or {}).get("per_tree", {})
same2 = {t: v == {"changed": 0, "added": 0, "removed": 0} for t, v in pt2.items()}
ro = [t for t in same if not t.startswith("w13_")]
changed_pkg = {t: v for t, v in pt.items() if t.startswith("w13_") and v != {"changed": 0, "added": 0, "removed": 0}}
add("0", "registration rev 1 and read-only trees (w7-w11, verification, kf_gap, w12_hw_package) unchanged during the "
         "whole check; package parts unchanged from the last package edit to the end",
    reg_ok and bool(same) and all(same[t] for t in ro) and bool(same2) and all(same2.values()),
    f"campaign = rev 1, pins 20/20, design screens 3/3 at all four snapshots; read-only trees unchanged over the whole "
    f"check: { {t: same[t] for t in ro} }; package changes during the check (deliberate fix of the guide KF-G test "
    f"dependence and of the guide wording, after which the guide self-tests, c3/c3b/c3c/c4/c4b/c5/c7 were repeated on "
    f"byte-identical mirrors): {changed_pkg}; second snapshot pair (after that edit): every tree unchanged {same2}")
# ------------------------------------------------------------------ 1. the five w12 findings, re-tested
cs1 = (c1 or {}).get("cases", {})
cs7 = (c7 or {}).get("cases", {})
e2 = cs1.get("E2_budget_registered_cap_rule_with_operator_cap_above_registration", {})
e3 = cs1.get("E3_w13_fix1_submitted_cap_above_registered_refused", {})
f1 = cs7.get("F1_submitted_cap_above_registered_refused", {})
add("fix 1", "budget_hw refuses submitted caps above the registered cap (w12 check E2 FAIL)",
    e2.get("ok") and e3.get("ok") and f1.get("ok"),
    f"E2 (w12 case): submitted 200 s, U_A = 150 s -> stop {g(e2, 'E2_submitted_cap_above_registered_UA150', 'stop')} "
    f"{g(e2, 'E2_submitted_cap_above_registered_UA150', 'reasons')}; E3: cap 134 s with U_A = 30 s -> stop "
    f"{g(e3, 'E3_above_UA30', 'stop')}; 133 s / 137 s -> submit; bool/str/NaN/0 caps refused; record_usage and "
    f"record_export refuse caps above the registered cap; CLI exit {g(f1, 'cli_above_rc')} (above) / "
    f"{g(f1, 'cli_registered_rc')} (registered); forged manifest entry -> STOP")
t = g(c3, "cases", "S6_extra_prepare_tampers") or {}
f2 = cs7.get("F2_reblind_existing_tracked_sealed_root", {})
add("fix 2", "reblind.py leaves no .gitignore after a refused prepare (w12 check S6/T2 FAIL)",
    bool(t) and t.get("T2_symlinked_sealed_root_into_tracked_dir_refused") and
    not t.get("T2_leftover_entries_in_tracked_dir") and f2.get("ok"),
    f"symlinked sealed root into a tracked directory: refused, leftover {t.get('T2_leftover_entries_in_tracked_dir')}; "
    f"existing tracked directory as sealed root: rc {f2.get('rc')}, leftover {f2.get('leftover')}, git status "
    f"unchanged {f2.get('git_status_unchanged')}; S6 all cases {t.get('ok')}")
add("fix 3", "reblind.py refuses a git-ignored public directory (w12 check c3c FAIL)",
    bool(c3c) and c3c.get("fixed") and not c3c.get("finding"),
    f"--git-check require: rc {g(c3c, 'prepare_rc')}, sealed root unchanged {g(c3c, 'sealed_root_entries_unchanged')}, "
    f"public run directory created {g(c3c, 'public_dir_of_this_run_exists')}; --git-check warn: completes with "
    f"warning_public {g(c3c, 'warn_mode', 'warning_public')}")
add("fix 4", "hardened ISA audit CLI accepts the derived / re-blinded registration and renamed circuits (w12 c3b FAIL)",
    bool(c3b) and c3b.get("cli_usable_with_reblinded_ids") and c3b.get("cli_negative_all_refused") and
    c3b.get("cli_default_args_refuse_fresh_ids") and c3b.get("library_usable_with_reblinded_ids"),
    f"CLI with --campaign (derived) --campaign-sha256-file --manifest (operator manifest) --sealed (fresh map): "
    f"{ {k: (v['rc'], v['verdict'], v['n']) for k, v in (g(c3b, 'cli_fixed') or {}).items()} }; negatives "
    f"{ {k: (v['rc'], v['verdict']) for k, v in (g(c3b, 'cli_negative') or {}).items()} }")
h1ok = all(g(c4b, k, "rc") not in (None, 0) for k in ("H1_script_changed_after_preflight_submit",
                                                      "H1_script_changed_after_preflight_audit",
                                                      "H2_run_files_edited_after_publication",
                                                      "H3_wrong_public_run_files_value"))
add("fix 5", "guide records and publishes the sha256 of guide/ref (and of every package file chain R runs) with the "
             "registration sha (w12 guide FAIL)",
    bool(c4) and g(c4, "run_files", "published") and h1ok and g(c4b, "H1_script_restored"),
    f"RUN_FILES.sha256: {g(c4, 'run_files', 'n')} files + registration; a reference script changed after the preflight "
    f"-> audit and submit refused; RUN_FILES edited after publication / a value never published -> submit refused")
add("fix 6", "both chains state (and check) that the referee reads commitments from the PUBLIC record",
    cs7.get("F6_referee_hw_public_commitment_checked", {}).get("ok") and
    all(g(c4b, k, "rc") not in (None, 0) for k in ("G3_decode_changed_after_commitment",
                                                   "H12_final_public_commitment_differs")) and
    any(s["step"].startswith("A20 ") and s["as_expected"] for s in (c4 or {}).get("steps", [])),
    "chain R: gate/final need --public-commitment JOB=HEX (without it, or with a value that differs from the local copy, "
    "no verdict); chain T: referee_hw --public-commitment mismatch -> exit 2, TOOLS_MANIFEST procedure text says the "
    "commitments file is downloaded from the public record")
# ------------------------------------------------------------------ 2. w12 PASS items re-run on the fixed copies
add("rerun tools", "tools own tests (t1-t5, t7, t8 noiseless / frames / noisy) on the fixed copy",
    bool(c6) and c6.get("tools_all_ok") and g(c6, "mirror_code_identical", "tools"),
    f"{ {k: v for k, v in (g(c6, 'tools') or {}).items()} }")
oth = ["B_referee_extra_tampers", "C_preflight_extra", "D_export_extra", "E1_budget_bad_usage_refused",
       "F_pinning_extra"]
am = [k for k in cs1 if k.startswith("A")]
add("rerun c1", "tools amendment-hook negative paths and extra tampers (w12 c1)",
    bool(cs1) and all(cs1[k]["ok"] for k in am + oth if k in cs1), f"cases ok: {sum(v['ok'] for v in cs1.values())}/"
    f"{len(cs1)}; nits {g(c1, 'nits')}")
add("rerun audit", "audit_tests own tests (t0, t1, t2, t4, t5) on the fixed copy vs the w12 outputs",
    bool(c6) and c6.get("audit_all_ok"), f"{g(c6, 'audit')}")
s2 = (c2 or {}).get("summary", {})
add("rerun c2", "independent audit re-implementation on own backend and faults (w12 c2), fixed audit copy",
    bool(s2) and s2.get("benign_false_alarms") == {"own": 0, "reg": 0, "hard": 0} and
    s2.get("missed_by_hard_law_changing") == 0 and s2.get("keyed_law_changing_missed_by_registered") == 0,
    f"rows {s2.get('n_rows')}; benign false alarms {s2.get('benign_false_alarms')}; law-changing detected "
    f"{s2.get('law_changing_detected')}; law-invariant detected {s2.get('law_invariant_detected')}")
add("rerun secrets", "secrets own tests (t1-t4) on the fixed copy", bool(c6) and c6.get("secrets_all_ok"),
    f"{g(c6, 'secrets')}")
cs3 = (c3 or {}).get("cases", {})
add("rerun c3", "secrets scratch git repo + autosync, attacker view, prepare tampers, chain R / chain T integration",
    bool(cs3) and all(v["ok"] for v in cs3.values()), f"{ {k: v['ok'] for k, v in cs3.items()} }")
add("rerun guide", "guide self-tests (offline + stub; rev-1 procedure and v4.1 rehearsal) on the fixed copy",
    bool(c6) and c6.get("guide_all_ok"),
    f"{ {k: (v['ok'], v['outcome'], v.get('v41')) for k, v in (g(c6, 'guide') or {}).items()} }")
add("rerun c5", "ID hygiene of every package part and of this check part, pinned leak scan",
    bool(c5) and c5.get("ok"), f"{ {k: v['files_with_any_id'] for k, v in (c5 or {}).get('parts', {}).items()} }; "
                               f"leakscan {g(c5, 'leakscan_check_part')}")
# ------------------------------------------------------------------ 3. v4.1 and the dry run
add("dry run", "full Aer dry run of appendix A (v4.1) up to (not including) submission",
    bool(c4) and c4.get("ok"),
    f"steps as expected {c4 and c4.get('all_steps_as_expected')} ({len((c4 or {}).get('steps', []))} steps; IBM steps "
    f"stop at the qiskit-ibm-runtime import after their local checks); outcome {g(c4, 'outcome', 'outcome')} "
    f"{g(c4, 'outcome', 'n_certified_correct')}/{g(c4, 'outcome', 'n_targets')}, false {g(c4, 'outcome', 'n_false_reported')}; "
    f"pre-job {g(c4, 'calib_prejob', 'verdict')}; PUB order {g(c4, 'pub_order')}; writes outside $WS "
    f"{g(c4, 'writes_outside_ws')}; leakscan publish {g(c4, 'leakscan_publish')}")
add("tampers", "guide tampers (w12 G1-G7 + w13 H1-H12: run files, hardened receipt, pre-job, PUB order, public "
               "commitments)", bool(c4b) and c4b.get("ok"),
    f"all refused {g(c4b, 'all_refused')}; G5 copy change accepted as designed {g(c4b, 'G5_copy_change_accepted_as_expected')}; "
    f"no traceback {g(c4b, 'no_traceback')}; H11 (B not in the committed order) -> {g(c4b, 'H11_job_B_not_in_committed_order', 'outcome')}")
hard = {j_: g(c4, "audits", j_) for j_ in ("A", "B")}
add("hardened audit", "hardened ISA audit mandatory: clean runs pass, KF / CAL / placement faults block submission",
    bool(c4) and all(h and h["hardened"] == "SUBMIT_ALLOWED" for h in hard.values()) and
    g(c4b, "H4_receipt_hardened_alarm", "rc") not in (None, 0) and g(c4b, "H4b_receipt_without_hardened_audit", "rc")
    not in (None, 0) and g(c6, "guide", "selftest_offline_v41", "tamper_ok"),
    f"dry run: {hard}; receipt with a hardened alarm or without the hardened block -> submit refused; self-test tamper "
    f"(KF CZ removed: registered audit clean, hardened alarm; qubit outside the placement: E1) ok "
    f"{g(c6, 'guide', 'selftest_offline_v41', 'tamper_ok')}")
add("KF-G", "KF-G module = kf_gap sources; honest noisy KF no alarm; dependent KF alarm; gate STOP end to end",
    cs7.get("K1_kfg_equals_sources", {}).get("ok") and cs7.get("K2_kfg_noisy_kf_law", {}).get("ok") and
    g(c6, "guide", "selftest_offline_v41", "kfg_gate_test_ok"),
    f"K1 {cs7.get('K1_kfg_equals_sources')}; K2 {cs7.get('K2_kfg_noisy_kf_law')}")
add("pre-job", "calibration pre-job: circuits = protocol draft (except comments), evaluator = draft evaluator, "
               "START on noiseless Aer, DO_NOT_START on injected faults, Job A refused without START",
    cs7.get("P1_prejob_circuits_and_evaluator_match_protocol_draft", {}).get("ok") and
    g(c6, "guide", "selftest_offline_v41", "calib_adversarial_ok") and
    all(g(c4b, k, "rc") not in (None, 0) for k in ("H5_prejob_do_not_start", "H6_prejob_verdict_too_old",
                                                   "H7_prejob_other_placement", "H8_no_prejob_report")),
    f"P1 {cs7.get('P1_prejob_circuits_and_evaluator_match_protocol_draft')}")
add("PUB order", "Job B PUB order: commitment before data, release after RUN_B only, shuffled submission, registered-"
                 "order export by metadata id, verification at the verdict (mismatch -> INVALID)",
    bool(c4) and all(g(c4, "pub_order").values()) and
    g(c4b, "H10_wrong_public_order_commitment", "rc") not in (None, 0) and
    g(c4b, "H9_released_order_edited_caught_at_verdict", "outcome") == "no-conclusion" and
    g(c4b, "H11_job_B_not_in_committed_order", "outcome") == "no-conclusion",
    f"dry run {g(c4, 'pub_order')}; wrong public order commitment -> submission refused; an edited released order "
    f"is NOT caught before submission (the operator holds no salt) but the verdict makes Job B INVALID (no "
    f"conclusion, targets NOT_ANALYZED); job record order changed -> same")
n_fail = sum(c["status"] == "FAIL" for c in checks)
overall = ("PACKAGE FIXES: DONE -- the five w12 findings are fixed and re-tested, the hardened ISA audit is mandatory, "
           "the w12 check suite passes on the fixed copies and the v4.1 Aer dry run runs end to end up to submission"
           if n_fail == 0 else f"PACKAGE FIXES: {n_fail} item(s) FAIL (see checks)")
out = dict(part="w13_campaign_v4_1/package (PART fixes)", date="2026-12-07", simulation_only=True,
           ibm_submissions=0, credentials_used=False, git_used_in_repository=False, overall=overall,
           n_checks=len(checks), n_fail=n_fail, checks=checks,
           seconds={k: (v or {}).get("sec") for k, v in dict(c1=c1, c2=c2, c3=c3, c4=c4, c7=c7).items()})
json.dump(out, open(os.path.join(HERE, "results.json"), "w"), indent=1, ensure_ascii=False, default=str)
print(overall)
for c in checks:
    print(f"{c['status']}  {c['item']}: {c['target']}")
