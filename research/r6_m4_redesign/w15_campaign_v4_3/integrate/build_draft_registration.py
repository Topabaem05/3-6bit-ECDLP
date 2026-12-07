"""build_draft_registration.py -- Campaign v4.3 (Decision H-D8) INTEGRATOR:
Build w15_campaign_v4_3/campaign_v4_3_DRAFT.json and .sha256 from w14_campaign_v4_2/campaign_v4_2.json
and the integrated 36-file w15_campaign_v4_3/USER_PACKAGE/, applying all 4 fixers' registration updates:
  1. fix_probe     (H-D8 item 1): F8 6-stat exact integer thresholds + F8_calibration + sim_region T1/T2 floor (176.6/90.6)
  2. fix_integrity (H-D8 items 2, 5): verified_run.py launcher + operator_chain.integrity + C3 pycache_prefix + rule_v42_extras v3 / referee_v42 fallback
  3. fix_sigma     (H-D8 item 3): S1-S5 public-only run files, audit receipt split, SIGMA closed unless verdict_due, instance burn/reuse rule, sigma_hygiene block
  4. fix_package   (H-D8 item 4): single USER_PACKAGE/ (36 files), package_check block, deprecated_copies, export_fidelity require_refetch, publication §0.4 + readback-instance

theory.supplement is intentionally kept pointing to w14_campaign_v4_2/theory/THEOREM_v4_2.md (68c9b361...ccdb)
until the main session applies theory_edits_unified.json and Freeze re-hashes it.
"""
import copy
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
W15 = os.path.dirname(HERE)
R6 = os.path.dirname(W15)
W14 = os.path.join(R6, "w14_campaign_v4_2")
PKG = os.path.join(W15, "USER_PACKAGE")
PKG_REL = "w15_campaign_v4_3/USER_PACKAGE"
OLD_CHAIN = "w14_campaign_v4_2/integrate/chain"
OLD_RULE = "w14_campaign_v4_2/integrate/rule"
BASE_REG = os.path.join(W14, "campaign_v4_2.json")
DRAFT_OUT = os.path.join(W15, "campaign_v4_3_DRAFT.json")
DRAFT_SHA = os.path.join(W15, "campaign_v4_3_DRAFT.sha256")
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
    v = v.replace(OLD_RULE + "/", PKG_REL + "/rule/")
    return v.replace(OLD_CHAIN, PKG_REL)


def main():
    base_sha = sha_file(BASE_REG)
    if base_sha != "6a727ddac8c7ee1c7619869e24a977f2681a53b5a1e8ab922ef6bca896527df3":
        raise SystemExit(f"REFUSED: base campaign_v4_2.json sha256 mismatch: {base_sha}")

    F = json.load(open(BASE_REG))
    D = copy.deepcopy(F)

    # Load fixer registration change specs for verbatim fields
    probe_rc = json.load(open(os.path.join(W15, "fix_probe", "out", "registration_changes.json")))
    sigma_rc = json.load(open(os.path.join(W15, "fix_sigma", "out", "registration_changes.json")))
    pkg_rc = json.load(open(os.path.join(W15, "fix_package", "out", "registration_changes.json")))
    sigma_policy = {x["path"]: x["with_this_fix"] for x in sigma_rc["policy_and_text_field_changes"]}
    pkg_rec = {x["field"]: x["proposed"] for x in pkg_rc["recommended_text_updates"]}

    pkg_files = collect_user_package()
    if len(pkg_files) != 36:
        raise SystemExit(f"REFUSED: expected 36 pinned files in USER_PACKAGE, got {len(pkg_files)}")

    # 1. Top-level metadata (v4.3-DRAFT, Decision H-D8)
    D["format"] = "r6-campaign-v4.3/1"
    D["campaign_version"] = "v4.3-DRAFT"
    D["revision"] = "v4.3-DRAFT"
    D["amendment_revision"] = 0
    D["created"] = "2026-12-08"
    D["title"] = (
        "R6 campaign v4.3 (DRAFT): H-direct / T5 / (4,4), fixed N_T = 8,192, rule S v3, blind analyst, KF-G, "
        "Job B PUB-order randomisation, calibration pre-job and probes INSIDE the 480 s hard cap, duplicate-key block, "
        "randomisation p-value (NOT COMPUTED fallback), exact-law F8 probe thresholds, verified-byte launcher, "
        "return-package sigma hygiene S1-S5 and single pinned USER_PACKAGE"
    )
    D["producer"] = "R6 / w15 INTEGRATOR (w15_campaign_v4_3/integrate/build_draft_registration.py)"
    D["milestone"] = "MILESTONE_H (M4H); decisions H-D1..H-D8 (auto-approved, user confirmation pending)"
    D["base_registration"] = {
        "file": "w14_campaign_v4_2/campaign_v4_2.json",
        "revision": "v4.2",
        "sha256": base_sha,
    }
    D["revision_note"] = (
        "v4.3-DRAFT (2026-12-08, simulation only, no target data exist): amendment of frozen campaign v4.2 "
        f"(sha256 {base_sha}) by decision H-D8 items 1-5 (MILESTONE_H.md), integrating fix_probe (H-D8 item 1), "
        "fix_integrity (H-D8 items 2 & 5), fix_sigma (H-D8 item 3), and fix_package (H-D8 item 4) into the single "
        "pinned w15_campaign_v4_3/USER_PACKAGE/ (36 files).  theory.supplement still points to "
        "w14_campaign_v4_2/theory/THEOREM_v4_2.md (68c9b361...ccdb) until main-session theory edits are applied "
        "and Freeze re-hashes the final v4.3 registration."
    )
    D["status"] = (
        "DRAFT before Freeze (simulation only; NOT frozen; NOT for hardware).  No target data exist; nothing was "
        "submitted to IBM.  All noise and billing numbers are assumptions (SPEC sections 6 and 8, R5 model, "
        "kf_gap/physics).  Integrates Decision H-D8 items 1-5 into w15_campaign_v4_3/USER_PACKAGE/ (36 pinned files).  "
        "Pending before hardware: main-session application of integrate/out/theory_edits_unified.json to "
        "THEOREM_v4_2.md, Freeze re-hashing, independent verification, and user confirmation of H-D1..H-D8.  "
        "Benchmark, not cryptanalysis."
    )
    D["amendment"] = {
        "format": "r6-campaign-v4-amendment/1",
        "id": "v4.3-DRAFT",
        "frames": {"enabled": False},
        "note": "frame consistency F-C NOT adopted (H-D6, H-D7, H-D8); hook kept, disabled",
        "decision": "MILESTONE_H.md H-D8",
        "h_d8_items": {
            "1": "included (fix_probe: F8 exact integer 6-stat thresholds calibrated at sim_region / control corners with exact convolution alpha=0.01; sim_region T1/T2 floor 176.6 / 90.6 us)",
            "2": "included (fix_integrity: guide/ref/verified_run.py verified-byte launcher on all 18 CLI scripts, -I -B -X pycache_prefix=<fresh empty 0700 dir>, load-time pin verification, bytecode/symlink/extra-file refusal, s4f_analyst K25/K26/K27/T13)",
            "3": "included (fix_sigma: S1-S5 public-only run-file inventory r6-hw-run-files/3, audit receipt split audit_binding_{A,B}.json, SIGMA closed unless verdict_due, instance burn/reuse rule USE_LEDGER.jsonl, split SHA256SUMS + s6_package sigma-hygiene scan)",
            "4": "included (fix_package: single w15_campaign_v4_3/USER_PACKAGE/ of 36 pinned files, tools/check_user_package.py, tools/r6env.sh, G1-G8 guide/checklist/CLI fixes, s5_publish readback-instance, s4g require_refetch, rehearsal max_reads=30 + stubenv + B39-B42 + package_all)",
            "5": "code included (fix_integrity: rule_v42_extras.py v3 catches every Exception -> p = NOT COMPUTED; referee_v42.unseal compute_p=False fallback); theory edits collected & dry-verified in integrate/out/theory_edits_unified.json pending main-session application + Freeze re-hash",
        },
        "h_d7_items_of_v4_2": F["amendment"]["items"],
        "h_d6_items_of_v4_1": F["amendment"]["h_d6_items_of_v4_1"],
        "v41_fragment": F["amendment"]["v41_fragment"],
    }
    D.pop("freeze", None)

    # 2. Pins: remove old w14 integrate chain/rule pins, add all 36 USER_PACKAGE pins
    pins = D["pins"]
    removed_pins = sorted(k for k in pins if k.startswith((OLD_CHAIN + "/", OLD_RULE + "/")))
    for k in removed_pins:
        del pins[k]
    for k, v in pkg_files.items():
        pins[k] = v
    D["pins"] = dict(sorted(pins.items()))

    # Verify every pin in D["pins"] exists on disk and matches sha256!
    bad_pins = []
    for rel, expected in D["pins"].items():
        fp = os.path.join(R6, rel)
        if not os.path.isfile(fp) or sha_file(fp) != expected:
            bad_pins.append(rel)
    if bad_pins:
        raise SystemExit(f"REFUSED: {len(bad_pins)} pin(s) missing or mismatched: {bad_pins[:10]}")

    # 3. Hardware package block
    hp = D["hardware_package"]
    hp["decision"] = "H-D6 item 4; H-D7 item 1; H-D8 items 1-5"
    hp["source"] = (
        f"{PKG_REL}/ (the ONE user package, H-D8 items 1-5: guide, protocol42, secrets, rule, tools; "
        "36 pinned files integrated from w14_campaign_v4_2/integrate/{chain,rule} + H-D8 fixers)"
    )
    tree_digest = hashlib.sha256("".join(f"{k}:{v}\n" for k, v in sorted(pkg_files.items())).encode()).hexdigest()
    hp["package_tree"] = {
        "root": PKG_REL,
        "n_files": len(pkg_files),
        "digest": tree_digest,
        "note": "aggregate digest sha256 of 'path:sha256\\n' over every file of w15_campaign_v4_3/USER_PACKAGE (every file is also pinned)",
    }
    hp["deprecated_copies"] = pkg_rec["hardware_package.deprecated_copies"]

    # 4. Operator chain block: re-point all paths + merge all 4 fixers' domain fields
    oc = D["operator_chain"]
    oc["decision"] = "H-D7 item 1 (and items 4, 5); H-D8 items 1-5"
    oc["chain"] = "chain R v4.3 (w15 USER_PACKAGE; H-D8 items 1-5)"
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

    # 4a. fix_probe updates
    pf = probe_rc["field_updates"]
    oc["settings"]["layout"]["sim_region"]["t1_min_us"] = pf["operator_chain.settings.layout.sim_region.t1_min_us"]["new"]
    oc["settings"]["layout"]["sim_region"]["t2_min_us"] = pf["operator_chain.settings.layout.sim_region.t2_min_us"]["new"]
    oc["probe_rules"]["F8"] = pf["operator_chain.probe_rules.F8"]["new"]
    oc["probe_rules"]["thresholds"] = pf["operator_chain.probe_rules.thresholds"]["new"]
    oc["probe_rules"]["F8_calibration"] = pf["operator_chain.probe_rules.F8_calibration"]["new"]
    oc["probe_rules"]["constants_note"] = pf["operator_chain.probe_rules.constants_note"]["new"]

    # 4b. fix_integrity updates
    launcher_rel = f"{PKG_REL}/guide/ref/verified_run.py"
    oc["integrity"] = {
        "decision": "H-D8 item 2 (V-eval5 H2-c2, P4, H6 K25-K27, T13, H1H2-4/5)",
        "launcher": launcher_rel,
        "launcher_sha256": D["pins"][launcher_rel],
        "rule": (
            "every chain R CLI entry point (18 scripts: api_smoke, rehearsal_v42, s0_preflight..s6_package, "
            "derive_check, reblind_v4x) re-executes through guide/ref/verified_run.py with python -I -B "
            "-X pycache_prefix=<fresh empty 0700 dir outside repo>; installs VerifiedLoader meta_path guard so "
            "hwlib, protocol42, rule_v42_extras and every pinned package module compile and run strictly from "
            "bytes matching registration pins; refuses bytecode (__pycache__/.pyc/.pyo), symlinks, special files, "
            "native hooks (.so/.pyd/.dylib/.pth), extra files in code directories, or pin mismatches in the package, "
            "workspace, or instance before any script byte executes"
        ),
        "reblind_rule_pin_check": "hwlib.circuit_bound_keys verifies reblind_derivation.rule_file sha256 against registration pin at use (H1H2-5)",
    }
    oc["analyst_directory_C3"] = (
        "the analyst directory holds exactly the allow-list fixed members + the registration + the job's shot files "
        "(regular files via lstat, no FIFO/special file, no symlink, no subdirectory, no __pycache__, no .pyc), each "
        "sha256 = allow-list / registration / published shot-file sha256, checked immediately before and after "
        "`python -I -B -X pycache_prefix=<fresh empty 0700 dir> analyst_v41.py` (with pycache_prefix verified empty "
        "after the run, H-D8 item 2 K27); run and pack rebuild the registered command and refuse tampered "
        "analyst_<job>_prepared.json (K25); record re-runs C3 when local analyst_<job>/ exists (K26); after the run "
        "only out/decode_<job>.json and out/kfg_<job>.json may be new."
    )

    # 4c. fix_sigma updates
    oc["run_files_rule"] = sigma_policy["operator_chain.run_files_rule"]
    oc["attempt_rules"] = sigma_policy["operator_chain.attempt_rules"]
    oc["close_out"] = sigma_policy["operator_chain.close_out"]
    oc["seals"]["sigma"] = sigma_policy["operator_chain.seals.sigma"]
    oc["sigma_hygiene"] = sigma_policy["operator_chain.sigma_hygiene"]

    # 4d. fix_package updates
    oc["publication"] = pkg_rec["operator_chain.publication"]
    oc["export_fidelity"]["on_failure"] = pkg_rec["operator_chain.export_fidelity.on_failure"]
    oc["package_check"] = {
        "tool": f"{PKG_REL}/tools/check_user_package.py",
        "tool_sha256": D["pins"][f"{PKG_REL}/tools/check_user_package.py"],
        "env_helper": f"{PKG_REL}/tools/r6env.sh",
        "env_helper_sha256": D["pins"][f"{PKG_REL}/tools/r6env.sh"],
        "rule": pkg_rec["operator_chain.package_check"]["rule"],
    }

    # 5. Reblind derivation block
    rd = D["reblind_derivation"]
    rd["decision"] = "H-D7 item 4; V-eval4 condition C4; H-D8 items 2, 3, 4"
    for k in ("rule_file", "tool_file", "check_file"):
        rd[k] = repoint(rd[k])
    rd["rule_sha256"] = D["pins"][rd["rule_file"]]
    rd["tool_sha256"] = D["pins"][rd["tool_file"]]
    rd["check_sha256"] = D["pins"][rd["check_file"]]
    rd["public_digest_policy"] = sigma_policy["reblind_derivation.public_digest_policy"]
    rd["checks"]["regression_test"] = sigma_policy["reblind_derivation.checks.regression_test"].replace(
        "integrate/tools/t_sigma_leak_enum.py", "w15_campaign_v4_3/integrate/tools/t_sigma_leak_enum.py"
    )
    rd["enforced_by"] = [
        x.replace("integrate/tools/t_sigma_leak_enum.py", "w15_campaign_v4_3/integrate/tools/t_sigma_leak_enum.py")
        for x in rd["enforced_by"]
    ]

    # 6. Duplicate key block, randomisation statistic, outcome table
    rule_rel = f"{PKG_REL}/rule/rule_v42_extras.py"
    rule_sha = D["pins"][rule_rel]
    D["duplicate_key_block"]["code"] = repoint(D["duplicate_key_block"]["code"])
    D["duplicate_key_block"]["module_sha256"] = rule_sha

    rs = D["randomisation_statistic"]
    rs["code"] = repoint(rs["code"])
    rs["module_sha256"] = rule_sha
    rs["computation"] = (
        "rule_v42_extras.perm_pvalue: rook polynomial (r_j = e_j of the key multiplicities, inclusion-exclusion) and "
        "Ryser permanent of A(x) must agree and sum to 10!; otherwise -- and on ANY Exception of the p computation "
        "(module v3, H-D8 item 5, V-eval5 H3H5 #3: not only ValueError/ArithmeticError, also RuntimeError, TypeError, "
        "MemoryError, RecursionError, ...) -- the statistic is recorded as p = 'NOT COMPUTED' with error_type (no "
        "claim).  target_statuses_v42 computes the per-target statuses, the duplicate block and the campaign outcome "
        "FIRST and the p-value LAST, and referee_v42.unseal wraps target_statuses_v42 with a compute_p=False fallback "
        "so a failure of the p computation never changes or aborts the verdict (THEOREM_v4_2 section B3 item 3)."
    )
    rs["requires_from_other_parts"]["item_4_reblind"] = sigma_policy["randomisation_statistic.requires_from_other_parts.item_4_reblind"]

    D["outcome_table"]["code"] = (
        f"{rule_rel}: target_statuses_v42 (wrapped by the v4.3 referee protocol42/referee_v42.py of H-D7 item 1 / H-D8 item 5)"
    )

    # 7. Theory block: re-point RULE_V42_NOTE.md into USER_PACKAGE, KEEP theory.supplement pointing to w14 THEOREM_v4_2.md
    D["theory"]["v4_2_rule_note"]["note_file"] = f"{PKG_REL}/rule/RULE_V42_NOTE.md"
    D["theory"]["v4_2_rule_note"]["note_sha256"] = D["pins"][f"{PKG_REL}/rule/RULE_V42_NOTE.md"]
    assert D["theory"]["supplement"]["file"] == "w14_campaign_v4_2/theory/THEOREM_v4_2.md"
    assert D["theory"]["supplement"]["sha256"] == "68c9b361da4607534e3371d13757b0cf393cb8f04f237a08c6c1b98838b9ccdb"

    # 8. Operator procedure list
    op = D["operator_procedure"]
    op[0] = (
        f"GUIDE: {PKG_REL}/guide/OPERATOR_GUIDE_KO.md (pinned in operator_chain.documents); "
        "before any step source tools/r6env.sh and run tools/check_user_package.py --show; "
        "every number is read from this registration by the pinned chain R scripts (executed via guide/ref/verified_run.py)."
    )
    op[8] = sigma_policy["operator_procedure[8]"]
    op[9] = sigma_policy["operator_procedure[9]"]

    # Write DRAFT registration and .sha256
    with open(DRAFT_OUT, "w", encoding="utf-8") as fh:
        json.dump(D, fh, indent=1, ensure_ascii=False)
        fh.write("\n")
    draft_sha = sha_file(DRAFT_OUT)
    with open(DRAFT_SHA, "w", encoding="utf-8") as fh:
        fh.write(f"{draft_sha}  {os.path.basename(DRAFT_OUT)}\n")

    # Audit: check zero stale references to w14_campaign_v4_2/integrate/{chain,rule} in active fields
    stale = []
    def scan(obj, path=""):
        if isinstance(obj, dict):
            for k, v in obj.items():
                p = f"{path}.{k}" if path else k
                if p.startswith(("design_screens", "fragments", "verification", "hardware_package.deprecated_copies", "hardware_package.source", "revision_note")):
                    continue
                if OLD_CHAIN in str(k) or OLD_RULE in str(k):
                    stale.append(("KEY", p))
                scan(v, p)
        elif isinstance(obj, list):
            for i, v in enumerate(obj):
                scan(v, f"{path}[{i}]")
        elif isinstance(obj, str):
            if OLD_CHAIN in obj or OLD_RULE in obj:
                stale.append(("VAL", path, obj[:120]))
    scan(D)
    if stale:
        raise SystemExit(f"REFUSED: stale w14 integrate path(s) remain in active DRAFT fields: {stale}")

    report = {
        "format": "w15-integrate-draft-build/1",
        "base_registration": {"file": "w14_campaign_v4_2/campaign_v4_2.json", "sha256": base_sha},
        "draft_registration": {"file": "w15_campaign_v4_3/campaign_v4_3_DRAFT.json", "sha256": draft_sha},
        "user_package": {"root": PKG_REL, "n_files": len(pkg_files), "tree_digest": tree_digest, "files": pkg_files},
        "pins_removed_count": len(removed_pins),
        "pins_added_count": len(pkg_files),
        "pins_total_count": len(D["pins"]),
        "all_pins_verified_on_disk": True,
        "stale_active_paths": stale,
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
        "stale_active_paths": len(stale),
    }, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
