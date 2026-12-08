"""f3_freeze.py -- v4.4 freeze step 3: turn the DRAFT registration into the FROZEN registration campaign_v4_4_2_conf.json (+ .sha256).
Run: PYTHONDONTWRITEBYTECODE=1 <repo>/.venv/bin/python -I -B f3_freeze.py [--dry-run] [--commitment FILE] [--revise REASON]
  --dry-run   build and verify everything, write ONLY freeze/out/campaign_v4_4_2_conf_FREEZE_DRYRUN.json (+ .sha256) and
              freeze/out/f3_freeze_DRYRUN.json; never creates campaign_v4_4_2_conf.json; uses a throw-away commitment if none is given.
  (real run)  needs freeze/out/f1_seed_commitment.json from f1_seed.py (non-dry); refuses if campaign_v4_4_2_conf.json exists unless
              --revise gives a reason (recorded in freeze.revisions).
Steps: (1) rebuild the DRAFT with integrate/build_draft_registration.py; (2) refuse on: unverified pins, unpinned theory, any
'PROVISIONAL' calibration status, a package-tree digest that differs from the files; (3) write the frozen registration
(status, revision, Job B order commitment, freeze block); (4) run check_user_package.py on the result: PACKAGE OK required."""
import argparse
import copy
import datetime
import hashlib
import json
import os
import subprocess
import sys
import unicodedata

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import flib as F  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--commitment", default=os.path.join(F.OUT, "f1_seed_commitment.json"))
    ap.add_argument("--revise", default=None)
    a = ap.parse_args()
    r = subprocess.run([sys.executable, "-I", "-B", F.BUILDER], capture_output=True, text=True, env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
    if r.returncode:
        raise SystemExit("REFUSED: the DRAFT builder failed:\n" + r.stdout[-800:] + r.stderr[-800:])
    draft_sha = F.sha_file(F.DRAFT)
    D = F.load_json(F.DRAFT)
    problems = []
    bad = F.verified_pins(D)
    if bad:
        problems.append(f"{len(bad)} pin(s) missing / mismatched: {bad[:5]}")
    if not (D.get("theory") or {}).get("supplement"):
        problems.append("THEOREM_v4_4_2.md is not pinned (theory.supplement missing)")
    if "PROVISIONAL" in json.dumps(D):
        problems.append("a calibration status is still PROVISIONAL")
    tree = hashlib.sha256("".join(f"{k}:{v}\n" for k, v in sorted(
        (k, v) for k, v in D["pins"].items() if k.startswith(F.PKG_REL + "/"))).encode()).hexdigest()
    if tree != D["hardware_package"]["package_tree"]["digest"]:
        problems.append("package-tree digest differs from the pinned files")
    if problems:
        raise SystemExit("REFUSED:\n  - " + "\n  - ".join(problems))
    PO = F.load_pinned_module(D, D["job_b_pub_order"]["module_file"], "pub_order_freeze3")
    ids = [p["id"] for j in D["jobs"] if j["name"] == D["job_b_pub_order"]["job"] for p in j["pubs"]]
    if a.dry_run and not os.path.exists(a.commitment):
        commit, status = PO.commitment(PO.new_seed(), ids), "DRY RUN: throw-away commitment (its seed was discarded)"
    else:
        c = F.load_json(a.commitment)
        if c.get("dry_run") and not a.dry_run:
            raise SystemExit("REFUSED: the commitment file is a dry-run file")
        if c["registered_ids_sha256"] != D["job_b_pub_order"]["registered_ids_sha256"]:
            raise SystemExit("REFUSED: the commitment was drawn for another Job B ID list")
        commit, status = c["commitment_sha256"], "FROZEN: drawn by freeze/f1_seed.py into a sealed file outside the repository"
    date = os.environ.get(F.FREEZE_DATE_ENV) or datetime.date.today().isoformat()
    FZ = copy.deepcopy(D)
    FZ["campaign_version"] = FZ["revision"] = "v4.4.2-conf"
    FZ["status"] = ("FROZEN confirmatory replication (v4.4.2-conf): 100% byte-identical rules, thresholds, circuits, and analysis/guard/referee code to Amendment 2 (v4.4.2, b8f00e21...); frozen BEFORE any confirmatory-run data to test v4.4.2 purely prospectively on a disjoint physical qubit patch. Prior QPU use: v4.4.1 Attempt #1 (31.0 s) + v4.4.2 Run #1 (76.0 s) = 107.0 s / 600.0 s (493.0 s remaining). Previous note:  the only prior real QPU use is v4.4.1 Attempt #1 (31.0 s, probes + PRE + Job A). All noise and billing numbers are "
                    "assumptions. Amendment 2 (v4.4.2): frozen BEFORE any target (Job B) data existed, after v4.4.1 Attempt #1 stopped at Gate A KF_MARGINAL_COLLAPSE with SIGMA unopened (R3-MG role=kf kf_bit_rate_max; PRE R5-R7 recalibrated for Heron r2 t_meas 2.18 us). Inherits v4.4.1 (executor_sampler >=0.52 module path & SPEC+ runnable-envelope R5-R7 calibration)." if not a.dry_run else
                    "DRY-RUN FREEZE (not a registration): " + FZ["status"])
    FZ["job_b_pub_order"]["commitment_sha256"] = commit
    FZ["job_b_pub_order"]["commitment_status"] = status
    prior = (D.get("freeze") or {}).get("revisions", [])
    FZ["freeze"] = {"decision": "v4.4 remediation SPEC", "date": date, "dry_run": bool(a.dry_run),
                    "from_draft": {"file": "campaign_v4_4_2_conf_DRAFT.json", "sha256": draft_sha},
                    "analyst_allowlist_sha256": D["analyst"]["allowlist_sha256"],
                    "package_tree_digest": D["hardware_package"]["package_tree"]["digest"],
                    "job_b_order_commitment_sha256": commit, "revisions": prior + ([a.revise] if a.revise else [])}
    out = os.path.join(F.OUT, "campaign_v4_4_2_conf_FREEZE_DRYRUN.json") if a.dry_run else F.FROZEN
    if not a.dry_run and os.path.exists(out) and not a.revise:
        raise SystemExit("REFUSED: campaign_v4_4_2_conf.json exists; a revision needs --revise 'reason'")
    os.makedirs(F.OUT, exist_ok=True)
    F.dump_json(FZ, out)
    sha = F.sha_file(out)
    with open(out[:-5] + ".sha256", "w") as fh:
        fh.write(f"{sha}  {os.path.basename(out)}\n")
    ok, txt = F.run_checker(out, sha)
    repo_abs = os.path.abspath(os.path.join(F.R6, "..", ".."))
    home_abs = os.path.expanduser("~")
    clean_txt = unicodedata.normalize("NFC", txt)
    for pat in {
        unicodedata.normalize("NFC", repo_abs),
        unicodedata.normalize("NFD", repo_abs),
        repo_abs,
    }:
        clean_txt = clean_txt.replace(pat, "<repo>")
    for pat in {
        unicodedata.normalize("NFC", home_abs),
        unicodedata.normalize("NFD", home_abs),
        home_abs,
    }:
        clean_txt = clean_txt.replace(pat, "~")
    rep = {"format": "r6-campaign-v4.4-freeze-report/1", "dry_run": bool(a.dry_run), "output": os.path.basename(out), "sha256": sha,
           "draft_sha256": draft_sha, "n_pins": len(D["pins"]), "check_user_package_ok": ok, "check_output_tail": clean_txt.strip().splitlines()[:4]}
    F.dump_json(rep, os.path.join(F.OUT, "f3_freeze_DRYRUN.json" if a.dry_run else "f3_freeze.json"))
    print(json.dumps(rep, indent=1))
    if not ok:
        raise SystemExit("REFUSED: check_user_package.py did not report PACKAGE OK for the frozen file")


if __name__ == "__main__":
    main()
