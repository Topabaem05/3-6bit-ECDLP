"""f9_results.py -- results.json of w13 PART freeze (counts and hashes only; no IDs, no keys, no seed).

Reads freeze/out/f0_snapshot_{before,after}.json, f1_seed_commitment.json, f3_freeze.json, f4_chain.json,
f5_leakscan.json and the registration files; checks the sha256 file and the revision log; writes freeze/results.json
and then runs the pinned leak scanner over results.json itself (exit code in the log).
Run: /Users/topamini/code/양자연구/.venv/bin/python -I -B f9_results.py
"""
import json
import os
import subprocess
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import flib as F  # noqa: E402


def main():
    o = lambda n: F.loadj(os.path.join(F.OUT, n))  # noqa: E731
    before, after = o("f0_snapshot_before.json"), o("f0_snapshot_after.json")
    f1, f3, f4, f5 = o("f1_seed_commitment.json"), o("f3_freeze.json"), o("f4_chain.json"), o("f5_leakscan.json")
    reg = F.loadj(F.REG_PATH)
    sha = F.sha256_file(F.REG_PATH)
    sha_file = open(F.SHA_PATH).read().split()[0]
    revs = F.loadj(F.REV_PATH)
    unchanged = {t: before["trees"][t] == after["trees"][t] for t in before["trees"]}
    checks = {
        "registration sha256 file matches": sha == sha_file == f3["sha256"],
        "revision log ends at the registration": revs[-1]["new_sha256"] == sha and revs[0]["old_sha256"] == F.BASE_SHA,
        "base registration rev 1 unchanged": before["base_registration_sha256"] == after["base_registration_sha256"]
        == F.BASE_SHA,
        "read-only trees unchanged (w8-w12, verification, kf_gap, other w13 parts)": all(unchanged.values()),
        "caps A/B 133/336, sum 469 <= 480": f3["before"]["caps"]["caps"] == {"A": 133, "B": 336},
        "pinned budget tool: every path within 480 s, caps cover base/pess costs": f3["before"]["budget_tool"]["ok"],
        "allowance: pre-job + caps + safety 509 s, with probes 552.7 s <= 600 s":
            f3["before"]["allowance"]["worst_with_probes_s"] <= 600,
        "every pin re-hashed (38)": not f3["before"]["pins"]["bad"] and not f4["pins_bad"],
        "analyst verify_inputs from an isolated allow-list copy": f3["after"]["analyst_isolated_verify_inputs"]["roles"] == 17,
        "referee_v41 loads every pinned module": f3["after"]["referee_ctx"]["loaded"],
        "sealed seed opens the registered commitment (boolean only)":
            f1["opens_commitment"] and f3["after"]["sealed_seed_opens_registered_commitment"]
            and f4["sealed_seed_opens_frozen_commitment"],
        "seed file outside the repository, 0600 / 0700": f1["outside_repository"] and f1["file_mode"] == "0o600",
        "TESTCOPY chain identical to the simulator (86 campaigns, 77 Job B)": f4["testcopy_identical_to_simulator"],
        "FROZEN: Job B in a non-committed order is always INVALID": f4["frozen_job_b_always_invalid_by_commitment"],
        "tamper cases blocked, honest passes": f4["tamper_all_as_expected"],
        "pre-job evaluator on the frozen block as expected": f4["prejob"]["all_as_expected"],
        "leak scan of every public / analyst file: 0 findings": f5["exit"] == 0 and f5["summary"]["n_findings"] == 0,
    }
    out = dict(
        part="w13_campaign_v4_1/freeze (PART freeze)", date="2026-12-07", simulation_only=True, ibm_submissions=0,
        credentials_used=False, git_used=False, llm_wiki_hindsight_used=False,
        verdict=("FROZEN with H-D6 items (1)-(4); item (5) NOT DONE (theory document missing; the write was stopped "
                 "by a safety classifier and was not retried).  v4.1 re-verification (H1-H6, H8) not done."),
        registration=dict(file=F.REG_REL, sha256=sha, revision=reg["revision"],
                          amendment_revision=reg["amendment_revision"], n_pins=len(reg["pins"]),
                          base=dict(file=F.BASE_REL, sha256=F.BASE_SHA),
                          fragment=dict(file=F.FRAG_REL, sha256=F.FRAG_SHA), items=reg["amendment"]["items"]),
        allowlist=dict(file=F.ALLOW_REL, sha256=f3["allowlist_sha256"]),
        pub_order_commitment=dict(sha256=f1["commitment_sha256"], registered_ids_sha256=f1["registered_ids_sha256"],
                                  sealed_file_location=f1["sealed_file_location"],
                                  differs_from_draft=f1["differs_from_draft_commitment"]),
        checks=checks, n_checks=len(checks), n_fail=sum(not v for v in checks.values()),
        caps=f3["before"]["caps"], allowance=f3["before"]["allowance"], budget_tool=f3["before"]["budget_tool"],
        chain=dict(n_trials=f4["n_trials"], n_trials_with_B=f4["n_trials_with_B"], outcomes=f4["outcomes"],
                   frozen_invalid_reasons=f4["frozen_invalid_reasons"], max_abs_delta_kfg_logE=f4["max_abs_delta_kfg_logE"],
                   mismatches=f4["mismatches"], tamper=f4["tamper"], sec=f4["sec"]),
        prejob=f4["prejob"]["summary"], leak_scan=f5["summary"], read_only_trees_unchanged=unchanged,
        snapshots=dict(before=before["time"], after=after["time"]),
        limitations=[
            "H-D6 item (5) is not in the registration: THEOREM_v4_1.md does not exist (theory.item_5); a revision before "
            "any data is needed to add it",
            "the v4.1 re-verification (H1-H6, H8) on the frozen file has not been done (this part ran its own checks)",
            "the operator chain R is not yet aligned to the frozen registration (hardware_package.alignment_required); "
            "secrets/reblind.py is not v4.1-aware",
            "the Job B order seed exists only in one sealed file outside the repository on this machine; losing it makes "
            "Job B unverifiable (INVALID) and needs a re-freeze before any data",
            "the w8 sealed ID -> key map lies inside the repository (no .gitignore rule; autosync) and is treated as "
            "exposed (guide U-6); a blinded hardware run needs re-blinding",
            "end-to-end checks are simulations under the assumed noise model; FROZEN Job B could only be exercised as a "
            "negative control because the real order must stay sealed until RUN_B",
            "same-model agents, no human review"])
    path = os.path.join(F.HERE, "results.json")
    F.dumpj(out, path)
    r = subprocess.run([F.PY, "-I", "-B", F.ab("w10_tools/leakscan.py"), "--sealed", F.ab(F.SEALED_KEYS_REL),
                        "--rel-to", F.R6, path], capture_output=True, text=True, timeout=600)
    print(json.dumps(dict(n_checks=out["n_checks"], n_fail=out["n_fail"], sha256=sha,
                          failed=[k for k, v in checks.items() if not v]), indent=1))
    print("leakscan(results.json) exit", r.returncode)
    if out["n_fail"] or r.returncode:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
