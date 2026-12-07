"""f9_results.py -- w14 / PART freeze: results.json from the freeze records (no ID, no key, no seed), then the pinned
leak scanner (w8 map) over the whole freeze/ directory (results.json, RESULTS.md, COMMANDS.md, out/, logs/, scripts) and
the four frozen files at the w14 top level.

Run: /Users/topamini/code/양자연구/.venv/bin/python -I -B f9_results.py
"""
import json
import os
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import flib as F  # noqa: E402


def ld(name):
    p = os.path.join(F.OUT, name)
    return F.loadj(p) if os.path.exists(p) else None


def main():
    reg = F.loadj(F.REG_PATH)
    sha = F.sha256_file(F.REG_PATH)
    f1, f3, f5s, f5l, cmp_ = ld("f1_seed_commitment.json"), ld("f3_freeze.json"), ld("f5_sigma_enum.json"), \
        ld("f5_leakscan.json"), ld("f0_compare.json")
    honest = {s: ld(f"f4_honest_{s}.json") for s in ("K-median", "K-layered", "K-median-x1.5")}
    suite = ld("f4_suite.json")
    f6 = ld("f6_guide_rehearsal.json")
    h_rows = {s: (None if h is None else dict(
        n_campaigns=h["n_campaigns"], n_success=h["n_success"], n_false_reported_total=h["n_false_reported_total"],
        all_steps_ok=h["all_steps_ok"], n_steps=h["n_steps"], registration_sha256=h["registration_sha256"],
        derive_check_public_ok=h["instance"]["derive_check"]["public"]["ok"],
        derive_check_referee_ok=h["instance"]["derive_check"]["referee"]["ok"],
        instance_base_is_frozen=h["instance"]["base_sha256"] == sha,
        outcomes=[r.get("outcome") for r in h["runs"]], gate=[(r.get("gate") or {}).get("action") for r in h["runs"]],
        p=[(r.get("randomisation") or {}).get("p") for r in h["runs"]], seconds=h["seconds"]))
        for s, h in honest.items()}
    s_row = None if suite is None else dict(
        n_branches=suite["n_branches"], n_branches_ok=suite["n_branches_ok"], failed=suite["failed"],
        n_steps=suite["n_steps"], all_steps_ok=suite["all_steps_ok"], happy_ok=suite["happy_ok"],
        coverage_missing=suite["coverage_missing"], registration_sha256=suite["registration_sha256"],
        seconds_per_chunk=suite["seconds_per_chunk"])
    e2e_ok = all(h is not None and h["all_steps_ok"] and h["n_success"] == h["n_campaigns"] and
                 h["n_false_reported_total"] == 0 and h["registration_sha256"] == sha for h in honest.values()) and \
        s_row is not None and s_row["n_branches"] == s_row["n_branches_ok"] and s_row["all_steps_ok"] and \
        s_row["happy_ok"] and s_row["registration_sha256"] == [sha]
    g1 = (f5l or {}).get("groups", {}).get("G1_public_analyst", {})
    leak_ok = bool(f5s and f5s["all_clean"] and f5s["positive_control_detected"] and g1.get("exit") == 0 and
                   not g1.get("n_findings"))
    prot = (cmp_ or {}).get("protected", {})
    oth = (cmp_ or {}).get("other_w14", {})
    out = dict(
        format="w14-freeze-results/1", part="w14 PART freeze (decision H-D7, campaign v4.2)", date=F.FREEZE_DATE,
        status=(("DONE (simulation and stub only): campaign v4.2 frozen" if (f3 and e2e_ok and leak_ok) else
                 "INCOMPLETE: see the failing item") +
                ("" if (f6 and f6["combined_ok"]) else
                 "; ISSUE FOUND: the guide's mandatory rehearsal (OPERATOR_GUIDE_KO.md 1.2 (a), rehearsal_v42.py "
                 "--phase all) reports ok=false on the frozen registration (branches " +
                 ", ".join(b.split("_")[0] for b in (f6 or {}).get("failed_branches", [])) + " assume 3 usage reads; "
                 "the registration has 30); fix before hardware by an amendment (amendment_revision 1)")),
        scope="simulation only; nothing submitted to IBM; no credentials; no IBM account call; no git",
        registration=dict(file=F.REG_REL, sha256=sha, format=reg["format"], revision=reg["revision"],
                          n_pins=len(reg["pins"]), sha256_file="w14_campaign_v4_2/campaign_v4_2.sha256",
                          revisions_file="w14_campaign_v4_2/campaign_v4_2_revisions.json",
                          revisions=[(r_.get("old_sha256", "")[:12], r_["new_sha256"][:12], r_.get("revision"))
                                     for r_ in F.loadj(F.REV_PATH)]),
        draft=dict(file=F.DRAFT_REL, sha256=F.DRAFT_SHA, draft_revision=F.DRAFT_REVISION),
        changes_from_draft=reg["freeze"]["changes_from_draft"],
        rehash=None if f3 is None else {k: f3["rehash"][k] for k in ("n_claims", "n_pins", "stale", "n_hex_values",
                                                                      "n_verified_file_hashes", "non_file_digests",
                                                                      "unexplained_hex", "n_chain_files",
                                                                      "chain_files_all_pinned")},
        allowlist=dict(file=F.ALLOW_REL, sha256=reg["analyst"]["allowlist_sha256"],
                       fixed_members=[m["file"] for m in F.loadj(F.ALLOW_PATH)["fixed_members"]],
                       base=F.BASE_ALLOW_REL, base_sha256=F.BASE_ALLOW_SHA),
        theory_supplement=dict(file=reg["theory"]["supplement"]["file"], sha256=reg["theory"]["supplement"]["sha256"],
                               equals_draft_pin=reg["theory"]["supplement"]["sha256"] == F.THEOREM_DRAFT_SHA,
                               review_state=reg["theory"]["supplement"]["review_state"]),
        job_b_seed=None if f1 is None else {k: f1[k] for k in ("commitment_sha256", "opens_commitment", "file_mode",
                                                                "dir_modes", "sealed_file_location", "outside_repository",
                                                                "differs_from_v41_commitment")},
        freeze_checks=None if f3 is None else dict(before=f3["before"], after=f3["after"]),
        e2e_on_frozen=dict(ok=e2e_ok, honest=h_rows, suite=s_row),
        guide_rehearsal_literal=None if f6 is None else dict(
            combined_ok=f6["combined_ok"], n_branches=f6["n_branches"], n_branches_ok=f6["n_branches_ok"],
            failed_branches=f6["failed_branches"], failed_steps=f6["failed_steps"],
            happy=[c.get("happy_outcome") for c in f6["chunks"]], on_frozen=f6["all_chunks_on_frozen"],
            cause=("rehearsal_v42.py B10 / B15 / B25 expect the decision at the 3rd usage read (the rehearsal "
                   "registration of PART chain used max_reads 3); campaign_v4_2.json registers "
                   "operator_chain.settings.usage.max_reads = 30 (unchanged from the DRAFT); the chain scripts follow "
                   "the registration; the integrate re-implementations B10r / B15r / B25r with 30 reads pass (f4_suite)"),
            fix_options=["amend: rehearsal_v42.py B10 / B15 / B25 read up to settings.usage.max_reads (as integrate "
                         "B10r / B15r / B25r), re-pin, re-freeze as amendment_revision 1 before any data, re-run f3-f6",
                         "amend: guide 1.2 (a) expected result names the three branches and their 30-read checks "
                         "(also a pinned-file change -> amendment)"]),
        sigma_enumeration=None if f5s is None else dict(
            all_clean=f5s["all_clean"], positive_control=f5s["positive_control"],
            rows={k: {kk: v[kk] for kk in ("sigma_recoverable", "n_recovered", "per_id_circuit_hash_hits",
                                            "n_public_files", "n_public_hex", "every_assignment_enumerated",
                                            "n_assignments", "with_run_publish_dir")} for k, v in f5s["rows"].items()}),
        pinned_leakscan=None if f5l is None else dict(
            scanner_sha256=f5l["scanner_sha256"], n_sealed_maps=f5l["n_sealed_maps"],
            groups={g: {k: v.get(k) for k in ("exit", "n_files_scanned", "n_findings", "by_type", "files_flagged")}
                    for g, v in f5l["groups"].items()}),
        protected_trees=None if cmp_ is None else dict(
            protected_unchanged=prot.get("unchanged"),
            protected_unchanged_outside_concurrent_rounds=prot.get("unchanged_outside_concurrent_rounds"),
            protected_changes=prot.get("changes"),
            other_w14_unchanged=oth.get("unchanged"), other_w14_changes=oth.get("changes"),
            concurrent_rounds=cmp_.get("concurrent_rounds"), single_files=cmp_.get("single_files"),
            draft_unchanged=cmp_.get("draft_unchanged"), theorem_unchanged=cmp_.get("theorem_unchanged")),
        safety_classifier_refusals=0,
        not_done=["fix of the guide rehearsal issue (guide_rehearsal_literal) by an amendment before hardware",
                  "independent re-verification of H3, H4, H5, H8 with a code comparison on the frozen files",
                  "Fable 5.2 Max re-review of the revised THEOREM_v4_2.md (theory.supplement)",
                  "user confirmation of H-D1..H-D7; user's own re-blinding right before hardware",
                  "THEOREM_v4_1.md was not written (classifier refusals; awaits the user's decision)"],
        same_model_note="producer, checks and this record: the same model (Claude) in separate sessions; no person "
                        "reviewed them")
    F.dumpj(out, os.path.join(F.HERE, "results.json"))
    targets = [F.HERE, F.REG_PATH, F.ALLOW_PATH, F.REV_PATH, F.SHA_PATH]    # the whole freeze/ tree + the frozen files
    tmpd = tempfile.mkdtemp(prefix="w14f9_")
    rep = os.path.join(tmpd, "ls.json")
    r = subprocess.run([F.PY, "-I", "-B", F.ab(F.LEAKSCAN_REL), "--sealed", F.ab(F.SEALED_KEYS_REL), "--rel-to", F.R6,
                        "--json", rep] + targets, capture_output=True, text=True, timeout=900)
    raw = F.loadj(rep)
    os.remove(rep)
    os.rmdir(tmpd)
    print(json.dumps(dict(status=out["status"], e2e_ok=e2e_ok, leak_ok=leak_ok, self_scan_exit=r.returncode,
                          self_scan_findings=raw.get("n_findings"), files=[F.rel(t) for t in targets], n_files_scanned=raw.get("n_files_scanned"))))
    return 0 if r.returncode == 0 and not raw.get("n_findings") else 1


if __name__ == "__main__":
    sys.exit(main())
