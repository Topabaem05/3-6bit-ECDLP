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
]


def sha(p):
    with open(p, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def main():
    prov = json.load(open(os.path.join(HERE, "PROVENANCE_COPY_INTEGRATE.json")))
    changed, same = [], 0
    os.makedirs(os.path.join(OUT, "i2_diffs"), exist_ok=True)
    for r in prov["files"]:
        cp = os.path.join(HERE, "chain", r["file"])
        now = sha(cp)
        if now == r["source_sha256"]:
            same += 1
            continue
        orig = os.path.join(R6, r["source"])
        a = open(orig, encoding="utf-8").read().splitlines(keepends=True)
        b = open(cp, encoding="utf-8").read().splitlines(keepends=True)
        d = "".join(difflib.unified_diff(a, b, fromfile=r["source"], tofile="w14_campaign_v4_2/integrate/chain/"
                                         + r["file"]))
        dp = os.path.join(OUT, "i2_diffs", r["file"].replace("/", "__") + ".diff")
        with open(dp, "w", encoding="utf-8") as fh:
            fh.write(d)
        changed.append(dict(file=r["file"], source=r["source"], source_sha256=r["source_sha256"],
                            source_still_equal_to_copy_record=sha(orig) == r["source_sha256"], copy_sha256=now,
                            diff=os.path.relpath(dp, HERE), fixes=[f["id"] for f in FIXES if r["file"] in f["files"]]))
    listed = {f_ for f in FIXES for f_ in f["files"]}
    unexplained = [c["file"] for c in changed if c["file"] not in listed]
    out = dict(format="w14-integrate-fixes/1", n_copy_files=len(prov["files"]), n_unchanged=same, changed=changed,
               fixes=FIXES, unexplained_changes=unexplained)
    with open(os.path.join(OUT, "i2_fixes.json"), "w") as fh:
        json.dump(out, fh, indent=1, ensure_ascii=False)
    print(json.dumps(dict(n_changed=len(changed), n_unchanged=same, unexplained=unexplained,
                          files=[c["file"] for c in changed]), indent=1))
    return 0 if not unexplained else 1


if __name__ == "__main__":
    sys.exit(main())
