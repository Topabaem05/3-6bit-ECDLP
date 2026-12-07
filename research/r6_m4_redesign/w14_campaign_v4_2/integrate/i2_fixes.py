"""i2_fixes.py -- w14 PART integrate, step 2: the record of every change this part made to its copy of chain R (and to
the DRAFT assembly), with before / after sha256 and a unified diff against the PART chain original.

  $PY -I -B i2_fixes.py      # -> out/i2_fixes.json, out/i2_diffs/<file>.diff

A fix is listed with the mismatch that made it necessary, how it was found and the test that shows it works.  Files of
the copy that are byte-identical to the PART chain original are counted, not listed.
"""
import difflib
import hashlib
import json
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
W14 = os.path.dirname(HERE)
R6 = os.path.dirname(W14)
OUT = os.path.join(HERE, "out")

FIXES = [
    dict(id="F1", files=["guide/ref/s0_preflight.py"],
         mismatch="The DRAFT pins every chain R file, but chain R compared its run files only with the preflight "
                  "inventory (RUN_FILES.sha256 written at preflight), never with the registration: a chain file "
                  "changed BEFORE the preflight would have been accepted and published as 'the' run file.",
         fix="s0_preflight.validate: when the registration declares operator_chain.run_files_pinned, every file of "
             "the run-file inventory (instance files excepted) must be pinned and equal its pin; otherwise refuse "
             "before writing anything.",
         found_by="review of the pin set while building the DRAFT (task: pin every decision-path file)",
         test="suite I40 (one chain file unpinned -> preflight refused, nothing written); every honest / suite "
              "preflight passes the check"),
    dict(id="F2", files=["guide/ref/s0_preflight.py", "guide/ref/hwlib.py", "secrets/derive_check.py",
                         "secrets/reblind_v4x.py"],
         mismatch="H-D7 item 4 asks for a REGISTERED derivation rule, but the re-blind tool, derive_check.py and the "
                  "preflight accepted any rule file / tool (derive_check compared the instance with the rule file next "
                  "to itself; the tool's sha256 was recorded but never checked; the preflight did not run "
                  "derive_check).",
         fix="DRAFT block reblind_derivation (rule, tool, checker with sha256; allowed differences); reblind_v4x "
             "refuses another rule / tool; derive_check adds rule_is_the_registered_rule and "
             "tool_is_the_registered_tool; s0_preflight --instance refuses an instance of another rule / tool and runs "
             "the pinned derive_check (public mode) before configuring; hwlib adds the three files to RUN_FILES.",
         found_by="integration of the PART chain re-blind tool with the registration (task item 'the re-blind "
                  "derivation rule')",
         test="suite I38 (instance of an unregistered rule -> preflight refused), I39 (changed tool copy refuses to "
              "derive), B38 (derive_check negative controls); derive_check public + referee PASS on every instance"),
    dict(id="F3", files=["guide/ref/s3_probe.py"],
         mismatch="Constants read from the registration only: the probe verdict used numbers fixed in the script "
                  "(F5 threshold 0.5, F13 0.05 and 1/3, PAT / PATC patterns) that the registration did not carry.",
         fix="DRAFT operator_chain.probe_rules.thresholds / expected_patterns; s3_probe reads them (defaults only for "
             "a registration without the block) and reports constants_source.",
         found_by="static constants scan of the chain (out/i4_constants.json)",
         test="probe reports of every run show constants_source = registration; suite I18-I20; i4 perturbation test"),
    dict(id="F4", files=["../i1_build_draft.py (DRAFT assembly, not a chain file)"],
         mismatch="The PART caps fragment lists 'paths' among the fields it replaces and carries an attempt-path "
                  "TABLE there, but the pinned w10 budget tool (allowed_paths / next_job_cap, called by the gate) reads "
                  "campaign['paths'] as the campaign JOB GRAPH (lists of job names): with the fragment's value the gate "
                  "crashed (ValueError) and Job B could never be submitted.",
         fix="the DRAFT keeps paths = [[A], [A, B]] (v4.1) and carries the caps table as budget.paths; paths_note "
             "explains it.",
         found_by="first end-to-end run on DRAFT revision 0 (gate step exit 1; PART chain's rehearsal registration had "
                  "kept the v4.1 paths, so the PART chain rehearsal could not see it)",
         test="every honest run and the suite pass the gate with the pinned w10 cross-check of the rolled cap"),
    dict(id="F5", files=["guide/OPERATOR_GUIDE_KO.md", "guide/CHECKLIST_KO.md"],
         mismatch="The guide pointed at w14_campaign_v4_2/package (PKG) and at the fragment-based rehearsal "
                  "registration; the DRAFT pins the integrate copy and is itself the pre-freeze registration.",
         fix="PKG = w14_campaign_v4_2/integrate/chain; rehearsal on the DRAFT; preflight, re-blind and probe sections "
             "describe F1-F3.",
         found_by="comparison of the guide text with the DRAFT",
         test="i5 guide-number check (guide tables = DRAFT values)"),
    # ---------------------------------------------------------------- round 2 (after V-theory42 round 1)
    dict(id="F6", files=["guide/ref/hwlib.py", "guide/ref/s0_preflight.py", "../i1_build_draft.py (DRAFT assembly)"],
         mismatch="Constants from the registration only: the window accounting of earlier attempts (rule H) used the "
                  "constant WINDOW_DAYS = 28 of hwlib; the registration carried the window only as text "
                  "(budget.allowance_window).",
         fix="DRAFT budget.allowance_window_days = 28; hwlib.window_days(campaign) reads it (refuses a non-integer); "
             "s0_preflight.prior_attempts uses it.",
         found_by="static constants scan (out/i4_constants.json) in round 1; prepared then, applied in round 2",
         test="i4 constants scan; suite B34 (same-window retry refused by rule H with --prior-attempt-ws)"),
    dict(id="F7", files=["guide/ref/s3c_calib.py"],
         mismatch="Guide section 5.3 gives one form for every job, `<s3_probe.py|s3c_calib.py|s4d_submit.py> reconcile "
                  "--job <J>`, and hwlib's REFUSED message prints `reconcile --job PRE`, but s3c_calib.py rejected "
                  "--job (argparse error): the operator could not follow the guide after an ambiguous PRE submission.",
         fix="s3c_calib.py accepts --job (choices: PRE only).",
         found_by="first suite run on DRAFT revision 1 (branch I26 failed at `reconcile --job PRE`)",
         test="suite I26 (PRE not accepted -> reconcile none -> void after the dashboard check -> retry -> START)"),
    dict(id="F8", files=["secrets/reblind_v4x.py", "secrets/REBLIND_V4X_RULE.json", "secrets/derive_check.py",
                         "guide/ref/hwlib.py", "guide/ref/s0_preflight.py"],
         mismatch="BLOCKER (V-theory42 code B-1, THEOREM_v4_2 B4 requirements 6, 7): reblind_v4x v1 put "
                  "operator_manifest_sha256 = sha256 of the operator manifest (per-ID circuit hashes, NO salt) into "
                  "the public derived registration; sigma is recovered by hashing the 10! x 2! candidate assignments "
                  "(reproduced: out/i8_sigma_leak.json L1, 1 match, equal to the sealed map).  The tool's leak scan "
                  "missed it and derive_check REQUIRED the field.  Chain R published the same plain hash a second "
                  "time in RUN_FILES.sha256 (line INSTANCE:manifest.json).",
         fix="v2 tool: no unsalted digest of operator-side material in any public / analyst file; the manifest is "
             "bound by operator_manifest_commitment_sha256 = sha256(tag || 32-byte sealed salt || manifest); leak scan "
             "before writing = forbidden-digest list (plain sha256 of every operator-side / sealed file, dump and "
             "canonical, per-ID circuit hashes, v1 joint map) + variation test (public leaf changing with the "
             "assignment but not with the salts -> refuse); rule v2 (exact reblinding key list, public_digest_policy); "
             "derive_check fails on an unregistered reblinding key and on any unclassified 64-hex value; hwlib "
             "lists the manifest in the public RUN_FILES.sha256 by its salted commitment and checks the manifest "
             "through the commitment (manifest_ok).",
         found_by="orchestrator item 1 (V-theory42 round 1 code finding B-1); the RUN_FILES path found while fixing it",
         test="out/i8_sigma_leak.json: L1 (v1 tool: sigma recovered), L2 (v2 tool on the DRAFT: 0 of 7,257,600 "
              "assignments match, tool scan 0 unkeyed leaves), L3 (3 injected leaks detected), L4 (derive_check "
              "negative controls); tools/t_sigma_leak_enum.py on every e2e instance"),
    dict(id="F9", files=["secrets/reblind_v4x.py", "secrets/REBLIND_V4X_RULE.json", "secrets/derive_check.py",
                         "guide/ref/hwlib.py", "guide/ref/s0_preflight.py", "guide/ref/s4c_audit.py",
                         "guide/ref/s4g_referee.py", "guide/ref/s6_package.py", "protocol42/referee_v42.py",
                         "guide/ref/rehearsal_v42.py"],
         mismatch="Orchestrator item 2 (V-theory42 code M-2, THEOREM_v4_2 (FIX), B4 requirement 12): one sealed map held "
                  "sigma and the KAT keys; the gate / Job B validity (psi) and the audits loaded the whole map before "
                  "any data, so sigma was open to the referee from the first audit on.",
         fix="two seals: PSI (KAT keys, KF, Job B order seed = S0) read by audits, gate, validity, s4p_order; SIGMA "
             "(target assignment) opened only by s4g final after the decode commitments are public "
             "(hwlib.load_sigma_checked refuses otherwise); referee_v42.unseal fixes Rep from the PSI seal first, then "
             "opens SIGMA and requires the merged-map v4.1 walk to agree; the audits use a label-invariant target "
             "binding (exposed base circuit equal except the ID line; bijection) and record no target key; the final "
             "verdict requires binding = SIGMA (else no conclusion, p not computed); derive_check modes public / psi / "
             "operator / sigma (preflight: never sigma).",
         found_by="orchestrator item 2",
         test="suite I41 (SIGMA seal moved away from the pre-job checkpoint until analysis B: success), I42 (final "
              "before commitments_B is public: SIGMA refused), I46 (audit rows), I47 (binding != SIGMA -> no "
              "conclusion); every honest run's outcome.json psi_phase"),
    dict(id="F10", files=["../rule/rule_v42_extras.py (integrate copy, module v2)", "protocol42/referee_v42.py"],
         mismatch="Orchestrator item 3 (V-theory42 code M-5, THEOREM_v4_2 B3 item 3): a disagreement of the two exact "
                  "p methods raised ValueError inside target_statuses_v42 and aborted the whole v4.2 verdict "
                  "(statuses, duplicate block, outcome), while the fragment promised 'NOT COMPUTED'.",
         fix="module v2: target_statuses_v42 computes statuses, block and outcome first and the p-value last through "
             "perm_pvalue_or_not_computed (p = 'NOT COMPUTED', computed = False, error recorded); referee_v42 and "
             "public_summary carry it.",
         found_by="orchestrator item 3",
         test="out/r1_selftest_v2.json v2_checks; out/i8_sigma_leak.json U1; suite I47 (in-process referee)"),
    dict(id="F11", files=["../rule/rule_v42_extras.py (integrate copy, module v2)", "protocol42/referee_v42.py",
                          "guide/ref/rehearsal_v42.py"],
         mismatch="Orchestrator item 4 / THEOREM_v4_2 section B1: a partial result with a duplicate block must be "
                  "labelled 'partial (DUPLICATE_KEY)'; module, referee and fragment wrote plain 'partial'.",
         fix="outcome 'partial (DUPLICATE_KEY)' (outcome_base 'partial', flags ['DUPLICATE_KEY']) in the module, the "
             "referee reason table and the public summary; rehearsal B30 expects it.",
         found_by="orchestrator item 4",
         test="suite B30 (two targets on one key -> partial (DUPLICATE_KEY)); r1 v2 enumeration of 4,601 vectors"),
    dict(id="F12", files=["../rule/RULE_V42_NOTE.md (integrate copy)", "../rule/campaign_v4_2_rule_fragment.json "
                          "(integrate copy, generated by i7_rule_fragment.py)", "../rule/r1_selftest.py (copy)",
                          "../rule/r3_jdup.py (new)"],
         mismatch="Orchestrator item 4 (V-theory42 proofB M1, M3; code M-1): the NOTE said 'p <= 1e-6 campaigns show no "
                  "visible false certification' (false: in J-and-DUP campaigns n_false_removed = 1 after unsealing); "
                  "the null was stated on 'all campaign data' (false by construction: the derived registration's "
                  "sha256 depends on the salted sigma commitment); the aggregates did not count J-and-DUP.",
         fix="NOTE / fragment: null (H_sigma) on the projected Z_dec, (U_sigma) and (FIX), J-and-DUP reporting, label, "
             "NOT COMPUTED, THEOREM_v4_2 governs; r3_jdup.py re-runs the stress rows that can hold J and DUP on the "
             "same samples (r2_stress aggregates reproduced) and counts them.",
         found_by="orchestrator item 4",
         test="out/r3_jdup.json (15 J-and-DUP campaigns of 2,055 with p <= 1e-6, all satisfying Corollary B2.2; every "
              "re-run row reproduces r2_stress.json); out/r1_selftest_v2.json"),
    dict(id="F13", files=["guide/ref/s4g_referee.py", "protocol42/referee_v42.py", "guide/ref/rehearsal_v42.py",
                          "guide/OPERATOR_GUIDE_KO.md", "guide/CHECKLIST_KO.md"],
         mismatch="Orchestrator item 5 (V-theory42 proofB M2, THEOREM_v4_2 (INT-E), A6 item 15): nothing compared the "
                  "shot file with the IBM job result; an operator edit before publication passes C1 and can produce "
                  "any false certification.",
         fix="s4g_referee.py refetch --job A|B: the referee re-fetches the job by its recorded ibm_job_id (status "
             "first; stub in rehearsal), re-exports with the pinned exporter (Job B re-ordered by metadata ID against "
             "the PUBLIC submission record) and compares the sha256 with the PUBLISHED shot file; referee_v42 "
             "export_check in gate / preseal: missing or mismatch -> A gate STOP, B INVALID; registration block "
             "operator_chain.export_fidelity (required); guide 6.3 / 7.3 / 9, checklist.",
         found_by="orchestrator item 5",
         test="suite I43 (B shot file forged before publication: C1 accepts, B INVALID), I44 (A forged: gate STOP), "
              "I45 (no re-fetch record: STOP); every honest run passes the re-fetch"),
    dict(id="F14", files=["../i1_build_draft.py (DRAFT assembly)", "guide/OPERATOR_GUIDE_KO.md"],
         mismatch="Orchestrator item 6: the DRAFT kept theory.item_5 'pending' and theory.supplement null; "
                  "THEOREM_v4_2.md now exists and must be pinned; theory.assumption kept the v4.1 (C_tau) wording that "
                  "THEOREM_v4_2 section 0.1 asks to replace.",
         fix="theory.supplement = THEOREM_v4_2.md + sha256 + status; item_5 resolved; theory.assumption in the "
             "(A0.19)-(A0.23) form (old text kept as assumption_v4_1_text); randomisation_null; amendment h_d6 item 5.",
         found_by="orchestrator item 6",
         test="out/i1_build.json; i5 guide-number check"),
    dict(id="F15", files=["protocol42/referee_v42.py", "guide/ref/s0_preflight.py"],
         mismatch="Found by the first full run on DRAFT revision 2 (discovery run, 78 of 82 branches ok): (a) a Job B "
                  "that failed C1 AND had no re-fetch record was reported as 'export fidelity (F13) failed' only, "
                  "hiding the C1 failure in the reason text (rehearsal B27b expects 'C1'); (b) s0_preflight crashed "
                  "with FileNotFoundError (fail-closed, nothing written) when --prior-attempt-ws named a directory "
                  "without run_config.json.",
         fix="(a) the INVALID reason names every failed kind ('decode integrity (C1) and export fidelity (F13)'); "
             "(b) a clean REFUSED message before anything is written.",
         found_by="discovery run on DRAFT c91c9e1b (suite B27b; B34 run in a chunk without the prior attempt b14)",
         test="suite B27b, B34 (final run)"),
]


def sha(p):
    with open(p, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def main():
    prov = json.load(open(os.path.join(HERE, "PROVENANCE_COPY_INTEGRATE.json")))
    provr = json.load(open(os.path.join(HERE, "PROVENANCE_COPY_RULE.json")))
    rows = [dict(r, _base="chain") for r in prov["files"]] + \
        [dict(r, file=r["file"].split("/", 1)[1], _base="rule") for r in provr["files"]]
    changed, same = [], 0
    os.makedirs(os.path.join(OUT, "i2_diffs"), exist_ok=True)
    for r in rows:
        cp = os.path.join(HERE, r["_base"], r["file"])
        now = sha(cp)
        if now == r["source_sha256"]:
            same += 1
            continue
        orig = os.path.join(R6, r["source"])
        a = open(orig, encoding="utf-8").read().splitlines(keepends=True)
        b = open(cp, encoding="utf-8").read().splitlines(keepends=True)
        d = "".join(difflib.unified_diff(a, b, fromfile=r["source"], tofile=f"w14_campaign_v4_2/integrate/{r['_base']}/"
                                         + r["file"]))
        dp = os.path.join(OUT, "i2_diffs", (r["_base"] + "__" if r["_base"] == "rule" else "") +
                          r["file"].replace("/", "__") + ".diff")
        with open(dp, "w", encoding="utf-8") as fh:
            fh.write(d)
        key = r["file"] if r["_base"] == "chain" else "../rule/" + r["file"]
        changed.append(dict(file=key, source=r["source"], source_sha256=r["source_sha256"],
                            source_still_equal_to_copy_record=sha(orig) == r["source_sha256"], copy_sha256=now,
                            diff=os.path.relpath(dp, HERE),
                            fixes=[f["id"] for f in FIXES if any(x.split(" (")[0] == key for x in f["files"])]))
    listed = {f_.split(" (")[0] for f in FIXES for f_ in f["files"]}
    unexplained = [c["file"] for c in changed if c["file"] not in listed]
    out = dict(format="w14-integrate-fixes/2", n_copy_files=len(rows), n_unchanged=same, changed=changed,
               fixes=FIXES, unexplained_changes=unexplained)
    with open(os.path.join(OUT, "i2_fixes.json"), "w") as fh:
        json.dump(out, fh, indent=1, ensure_ascii=False)
    print(json.dumps(dict(n_changed=len(changed), n_unchanged=same, unexplained=unexplained,
                          files=[c["file"] for c in changed]), indent=1))
    return 0 if not unexplained else 1


if __name__ == "__main__":
    sys.exit(main())
