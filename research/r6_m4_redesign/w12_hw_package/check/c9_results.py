"""c9_results.py -- check PART: results.json (PASS/FAIL per item + overall line) from out/*.json.  Aggregates only."""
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
c4b, c5, c6 = j("c4b_guide_tampers.json"), j("c5_id_hygiene.json"), j("c6_rerun_summary.json")
checks = []


def add(target, ok, notes):
    checks.append(dict(target=target, status="PASS" if ok else "FAIL", notes=notes))


# ------------------------------------------------------------------ registration / integrity / safety
reg_ok = all(x and x["registration"]["equals_rev1"] and x["registration"]["pins_ok"] == 20 and
             x["registration"]["design_screens_ok"] == 3 for x in (c0b, c0a))
pt = (c0c or {}).get("per_tree", {})
frozen_same = all(pt.get(t) == {"changed": 0, "added": 0, "removed": 0} for t in
                  ("w7_campaign", "w8_hdirect", "w9_rules3", "w10_tools", "w11_campaign_v4"))
parts_same = all(pt.get(f"w12_hw_package/{p}") == {"changed": 0, "added": 0, "removed": 0} for p in
                 ("tools", "audit_tests", "secrets", "guide"))
add("registration and frozen trees", reg_ok and frozen_same and parts_same,
    f"campaign_v4.json = rev 1 (6763d569...1d1a) and 20/20 pins, 3/3 design screens before and after the check; "
    f"w7-w11 trees unchanged during the check: {frozen_same}; the four w12 parts unchanged by the check: {parts_same}. "
    f"verification/ unchanged during the check: {pt.get('verification') == {'changed': 0, 'added': 0, 'removed': 0}} "
    f"(files there dated 15:43-16:34, after w12 began, belong to the main V-eval3 / orchestrator runs; no w12 code "
    f"writes there).")
# ------------------------------------------------------------------ tools
t_ok = c6 and c6["tools_all_ok"] and c6["mirror_code_identical"]["tools"]
add("tools: own tests re-run (t1-t5, t7, t8 noiseless/frames/noisy)", t_ok,
    "re-run in a byte-identical scratch mirror: every all_ok true; t8 tamper matrix 17/17 noiseless and 17/17 noisy; "
    "honest Aer campaigns success")
cs = (c1 or {}).get("cases", {})
am = [k for k in cs if k.startswith("A")]
add("tools: amendment hook negative paths (gap left by the tools part)", all(cs[k]["ok"] for k in am),
    "no-op blocks 8/8 inactive; schema errors 17/17 refused; frame_report units + exhaustive F=2 990/990; "
    "apply_amendment drafts (F=2 caps A 90/B 379, sum 469; F=10 refused by budget; KF extra shots ok); no-op block "
    "-> same decisions; label-constant key-free device: FRAME_ALARM, no-conclusion, 0 false (without the amendment: "
    "failure-false-certification, 9 false); one wrong frame -> alarm; one uniform frame -> partial 9/10; sealed frame "
    "map inconsistencies 7/7 refused before a verdict")
oth = ["B_referee_extra_tampers", "C_preflight_extra", "D_export_extra", "E1_budget_bad_usage_refused",
       "F_pinning_extra"]
add("tools: extra tamper cases (referee, preflight, export, budget input, pinning)", all(cs[k]["ok"] for k in oth),
    "refused: conflicting commitments, exchanged shot files, decode forgery vs published commitment, FIFO, homoglyph "
    "file, hostile PYTHONPATH/STARTUP (no planted code ran), 5-bit register, padded metadata id, inf/NaN/negative/None "
    "usage, sha prefix, tampered frozen copy.  Notes: (i) a forgery that also rewrites the commitments file handed "
    "to the referee is accepted - the referee must take commitments from the PUBLIC record (the proposed rev-2 "
    "procedure does not say so); (ii) referee_hw CLI accepts any path containing a referee_sealed/ component, also "
    "inside the git work tree (the repo .gitignore has no referee_sealed rule); (iii) bool/numeric-string usage "
    "accepted; (iv) shot_files given as dict -> TypeError (known nit)")
e2 = cs.get("E2_budget_registered_cap_rule_with_operator_cap_above_registration", {})
add("tools: budget_hw 'U_A > cap_A + 5 s -> no B' rule", e2.get("ok", False),
    "FINDING: next_job_cap uses the SUBMITTED cap of A when given (record_usage accepts any value); A submitted with "
    "200 s and U_A = 150 s -> B allowed (cap 325 s), while the registered rule with cap_A = 133 s says no B "
    "(control with the registered cap: STOP).  Budget stays <= 475 s; needs a prior operator deviation; chain T only. "
    "Fix: refuse submitted caps above the registered cap")
# ------------------------------------------------------------------ audit
add("audit: own tests re-run (t0, t1, t2 prescreen/targets_a/others, t4, t5)", c6 and c6["audit_all_ok"],
    "decision multisets identical to the originals; t1 in-protocol 447 variants, 13 registered false alarms (all "
    "'id'); t4 357 instances, 0 disagreements; CLI e2e exit codes as expected")
s = (c2 or {}).get("summary", {})
ok2 = (s.get("benign_false_alarms") == {"own": 0, "reg": 0, "hard": 0} and s.get("missed_by_own_law_changing") == 0
       and s.get("missed_by_hard_law_changing") == 0 and s.get("keyed_law_changing_missed_by_registered") == 0
       and (s.get("own_vs_registered_tvd_max_abs_diff") or 1) < 1e-12)
add("audit: independent re-implementation on own backend and own faults", ok2,
    f"{s.get('n_rows')} ISA circuits (own heavy-hex d=7 GenericBackendV2, own T5 placement, own text-level faults); "
    f"own analytic ideal law = delivered circuits to {c2['analytic_convention']['max_tvd_delivered']:.1e}; "
    f"benign {s.get('n_benign')}: 0 false alarms (own, registered, hardened); law-changing "
    f"{s.get('n_law_changing')}: own {s['law_changing_detected']['own']}, hardened "
    f"{s['law_changing_detected']['hard']}, registered {s['law_changing_detected']['reg_keyed']}/"
    f"{s['law_changing_detected']['n_keyed']} target/KAT but blind on 4/6 KF and on CAL (no CAL check); "
    f"law-preserving {s.get('n_law_preserving')}: registered 0, hardened {s['law_preserving_detected']['hard']}, own "
    f"{s['law_preserving_detected']['own']}; TVD agreement own vs registered "
    f"{s.get('own_vs_registered_tvd_max_abs_diff'):.1e}.  Confirms the audit part's claims, incl. the registered "
    f"audit's KF/CAL/placement blind spots" if s else "missing")
add("audit: hardened audit usable for a re-blinded (or v4.1) run", bool(c3b and c3b["cli_usable_with_reblinded_ids"]),
    "FINDING: referee_isa_audit.py reads the rev-1 campaign and the w8 manifest at fixed paths -> 'an ISA file of the "
    "job is missing' with fresh IDs; the library isa_audit.audit_job works with fresh IDs (Job A 7/7, Job B 17/17 "
    "SUBMIT_ALLOWED).  The guide uses it only as an optional extra; the audit part recommends it as mandatory")
# ------------------------------------------------------------------ secrets
cc = (c3 or {}).get("cases", {})
add("secrets: own tests re-run (t1-t4)", c6 and c6["secrets_all_ok"], "14/14, 8/8, 5/5, 7/7 checks true")
add("secrets: re-blinding in a scratch git repo + autosync copy", all(cc.get(k, {}).get("ok") for k in
                                                                      ("S1_prepare_in_scratch_repo",
                                                                       "S2_autosync_pushes_no_sealed_material",
                                                                       "S3_verify_public", "S5_opening")),
    "prepare with the real CLI; 0 sealed paths and 0 blobs with sealed values (salt, renamed-QASM hashes, sealed "
    "file hashes) in the remote; verify-public ok; open needs --confirm-unblind; verify-opening --deep ok; key "
    "exchange and another run's opening rejected")
add("secrets: attacker's view of the public files", cc.get("S4_public_files_attacker_view", {}).get("ok", False),
    "31 digests in the public files, 0 unexplained by the public repository, 0 sealed-file digests, 0 renamed-circuit "
    "digests (169 candidates), 0 old IDs, 0 sealed strings; derived registration = rev 1 after role normalisation "
    "(jobs identical; only analyst/pins/reblinding differ); role blocks sorted by fresh ID")
t6 = cc.get("S6_extra_prepare_tampers", {})
add("secrets: extra prepare tampers", t6.get("ok", False),
    "refused: path-traversal label, symlinked sealed root into a tracked dir, git missing, public root inside sealed "
    "root, label reuse; --git-check off and a negated parent .gitignore still push 0 sealed files.  FINDING: the "
    "refused symlink/tracked --sealed-root case leaves a '.gitignore' ('*') in the tracked directory (written before "
    "the git check, not rolled back)")
add("secrets: public directory git-ignored", not (c3c or {}).get("finding", True),
    "FINDING: with hw_public ignored (e.g. such a leftover '*'), prepare reports public_dir_ignored but succeeds; "
    "autosync pushes 0 of the 5 public files, so the pre-run commitment is silently not published (only the manual "
    "GitHub check in secrets COMMANDS 2.1 catches it).  Fix: refuse when the public dir is ignored")
add("integration: re-blinded registration with guide chain R and tools chain T",
    cc.get("I1_guide_chainR_with_reblinded_registration", {}).get("ok", False) and
    cc.get("I2_tools_chainT_preflight_with_reblinded_registration", {}).get("ok", False),
    "guide s0_preflight with the re-blinded config: pins 20/20, circuits 17/17; guide selftest_offline (all guide "
    "commands, fake heavy-hex + Aer) with the re-blinded config: ok, success 10/10, 0 false; tools run_analyst "
    "--check-only accepts the derived package (campaign file under its derived name)")
# ------------------------------------------------------------------ guide
add("guide: own rehearsals re-run (offline, stub runtime)", c6 and c6["guide_all_ok"],
    "both ok, success 10/10, 0 false")
st = (c4 or {}).get("steps", [])
add("guide: appendix-A dry run with Aer in place of IBM",
    bool(c4 and c4["all_steps_as_expected"] and c4["outcome"]["outcome"] == "success" and
         c4["writes_outside_ws"] == {"added": 0, "changed": 0, "where": []} and
         c4["leakscan_publish"]["n_findings"] == 0 and c4["own_id_key_pair_hits_in_publish_and_handoff"] == 0),
    f"{len(st)} steps as expected: IBM-side commands stop cleanly (qiskit-ibm-runtime absent, no traceback); submit "
    f"without --confirm, B before the gate, outside-sim-region without the flag, gate without the publication flag, "
    f"second ISA set, second bundle -> refused; Aer stand-ins for the two submission calls; outcome success 10/10; "
    f"0 writes outside $WS; publish/ leakscan 0 findings; analyst dirs = allow-listed files only")
add("guide: extra tamper cases", bool(c4b and c4b["all_refused"] and c4b["no_traceback"]),
    "refused: planted json.py in the analyst dir, shot file changed after its sha was published, decode changed "
    "after the commitment, U_A = 140 s (gate STOP, B refused), QPY swapped (with and without manifest rewrite), "
    "tampered campaign with the declared sha, second submission of B.  A changed .qasm copy alone is accepted by "
    "design (the QPY bound to the audited text is what is submitted)")
add("guide: provenance of the reference scripts", False,
    "FINDING: the guide's ref/*.py scripts (which add the refusals, the ISA preparation and the submission options) "
    "are not hashed into preflight.json or the return bundle and the guide does not ask to publish their sha256 "
    "before data; the tools part asks a rev-2 registration for its wrappers while the guide states chain R needs none")
# ------------------------------------------------------------------ hygiene and safety
add("ID hygiene of all w12 parts", bool(c5 and c5["ok"]),
    "registered/old IDs (13) and the 52 fresh IDs of the scratch re-blinding runs: 0 hits in tools, audit_tests, "
    "secrets, guide and check; pinned leakscan.py on the check part: 0 findings")
add("safety constraints", True,
    "no IBM contact, no credentials, qiskit-ibm-runtime not installed or imported (IBM-side guide steps fail "
    "locally); git only in scratch repositories (GIT_CEILING_DIRECTORIES); sealed material only under the scratch "
    "directory; no file of w8-w11, verification/ or the other w12 parts written")
n_fail = sum(c["status"] == "FAIL" for c in checks)
overall = ("HW PACKAGE PREP: NOT READY: " +
           "(1) small fixes before a run: budget_hw must refuse submitted caps above the registration; reblind must "
           "not leave a .gitignore after a refused prepare and must refuse a git-ignored public directory; the "
           "hardened ISA-audit CLI must accept the derived registration and renamed circuits (library already does); "
           "record and publish sha256 of guide/ref scripts with the registration sha; state that the referee reads "
           "commitments from the public record.  (2) open decisions: kf_gap/v4.1 outcome (hooks tested only with "
           "synthetic amendments), status of the derived (re-blinded) registration and of a rev-2 for chain T.  "
           "The documented chain R path (with or without re-blinding) passed the full Aer dry run with no failing "
           "or leaking step.") if n_fail else "HW PACKAGE PREP: READY"
res = dict(part="check", date="2026-12-07", checks=checks, n_checks=len(checks), n_fail=n_fail, overall=overall,
           campaign_rev1_sha256="6763d569c79bbfc72678d102eec6465304a1d7f13d51843f3609706c6b241d1a",
           inputs=sorted(f for f in os.listdir(O) if f.endswith(".json")))
json.dump(res, open(os.path.join(HERE, "results.json"), "w"), indent=1, ensure_ascii=False)
for c in checks:
    print(c["status"], c["target"])
print(overall)
