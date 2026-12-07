"""f3_freeze.py -- w15 / PART freeze: FREEZE campaign v4.3 from the integrated DRAFT (Decision H-D8).

Simulation only: nothing submitted to IBM, no credentials, no git.
Run: PYTHONDONTWRITEBYTECODE=1 /Users/topamini/code/양자연구/.venv/bin/python -I -B f3_freeze.py [--revise "reason"]
"""
import copy
import importlib.util
import json
import math
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import flib as F  # noqa: E402

HEX64 = re.compile(r"\b[0-9a-f]{64}\b")

V43_SCREENS = [
    "w15_campaign_v4_3/fix_probe/results.json",
    "w15_campaign_v4_3/fix_probe/out/p1_f8_calibration.json",
    "w15_campaign_v4_3/fix_probe/out/p2_full_oc.json",
    "w15_campaign_v4_3/fix_integrity/results.json",
    "w15_campaign_v4_3/fix_sigma/results.json",
    "w15_campaign_v4_3/fix_package/results.json",
    "w15_campaign_v4_3/integrate/results.json",
    "w15_campaign_v4_3/theory/provenance.json",
    "verification/v_eval6_pre/results.json",
    "w15_campaign_v4_3/freeze/out/f1_seed_commitment.json",
]

ALLOWED_CHANGES = {
    ("campaign_version",), ("revision",), ("revision_note",), ("title",), ("status",),
    ("created",), ("producer",),
    ("analyst", "allowlist_file"), ("analyst", "allowlist_sha256"), ("analyst", "allowlist_note"),
    ("job_b_pub_order", "commitment_sha256"), ("job_b_pub_order", "commitment_status"),
    ("job_b_pub_order", "seed_location"), ("job_b_pub_order", "reblinded_instance"),
    ("pins",), ("pins_note",), ("design_screens",), ("design_screens_note",),
    ("theory", "supplement"), ("theory", "v4_2_rule_note", "theory_supplement"),
    ("theory", "v4_3_statement"), ("theory", "assumption"),
    ("verification",), ("freeze",),
}


def read_checked(rel_path: str, sha: str):
    raw = open(F.ab(rel_path), "rb").read()
    got = F.sha256_bytes(raw)
    if got != sha:
        raise SystemExit(f"{rel_path} changed (sha256 {got} != {sha})")
    return json.loads(raw.decode("utf-8"))


def load_mod(rel_path: str, name: str, sha: str):
    path = F.ab(rel_path)
    raw = open(path, "rb").read()
    if F.sha256_bytes(raw) != sha:
        raise SystemExit(f"{rel_path}: sha256 differs from its pin")
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    exec(compile(raw, path, "exec"), mod.__dict__)
    return mod


def write_if_new(path: str, text: str, revise):
    if os.path.exists(path):
        old = open(path, encoding="utf-8").read()
        if old == text:
            return "unchanged", old
        if not revise:
            raise SystemExit(f"{os.path.basename(path)} is frozen and differs; use --revise \"reason\"")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        return "revised", old
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)
    return "written", None


def jpaths(a, b, pre=()):
    if isinstance(a, dict) and isinstance(b, dict):
        out = []
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                out.append(pre + (k,))
            else:
                out += jpaths(a[k], b[k], pre + (k,))
        return out
    return [] if a == b else [pre]


def pkg_files():
    root = F.ab(F.PKG_REL)
    out = []
    for dp, dn, fs in os.walk(root, followlinks=False):
        for d in list(dn):
            full = os.path.join(dp, d)
            if d == "__pycache__" or os.path.islink(full):
                raise SystemExit(f"Forbidden directory/symlink in USER_PACKAGE: {full}")
        dn.sort()
        for f in sorted(fs):
            full = os.path.join(dp, f)
            st = os.lstat(full)
            if stat.S_ISLNK(st.st_mode) or not stat.S_ISREG(st.st_mode) or f.endswith((".pyc", ".pyo")):
                raise SystemExit(f"Forbidden entry in USER_PACKAGE: {full}")
            out.append(os.path.relpath(full, F.R6))
    return sorted(out)


def rehash_claims(d):
    pins = d["pins"]
    checked = {}
    stale = []

    def chk(path_key, relp, want):
        if relp is None or not os.path.isfile(F.ab(relp)):
            checked[path_key] = dict(file=relp, ok=False, why="missing")
            stale.append(path_key)
            return
        ok = F.sha256_file(F.ab(relp)) == want
        checked[path_key] = dict(file=relp, ok=ok)
        if not ok:
            stale.append(path_key)

    def by_pin(basename, want):
        hits = sorted(k for k, v in pins.items() if v == want and os.path.basename(k) == basename)
        return hits[0] if hits else None

    for k, v in pins.items():
        chk(("pins", k), k, v)
    for k, v in d["design_screens"].items():
        chk(("design_screens", k), k, v)
    chk(("base_registration",), d["base_registration"]["file"], d["base_registration"]["sha256"])
    chk(("amendment", "v41_fragment"), d["amendment"]["v41_fragment"]["file"], d["amendment"]["v41_fragment"]["sha256"])
    for k in ("module", "prereg"):
        chk(("rule", k), by_pin(d["rule"][f"{k}_file"], d["rule"][f"{k}_sha256"]), d["rule"][f"{k}_sha256"])
    for k in ("module", "analyst_view"):
        chk(("analyst", k), by_pin(d["analyst"][f"{k}_file"], d["analyst"][f"{k}_sha256"]), d["analyst"][f"{k}_sha256"])
    chk(("analyst", "allowlist"), by_pin(d["analyst"]["allowlist_file"], d["analyst"]["allowlist_sha256"]),
        d["analyst"]["allowlist_sha256"])
    chk(("analyst", "entry_point"), by_pin(d["analyst"]["entry_point"].split()[0], d["analyst"]["entry_point_sha256"]),
        d["analyst"]["entry_point_sha256"])
    for blk, pairs in (
        ("kf_g", ("module", "wrapper")),
        ("job_b_pub_order", ("module", "operator_module")),
        ("calibration_prejob", ("module",)),
        ("reblind_derivation", ("rule", "tool", "check")),
    ):
        for p in pairs:
            chk((blk, p), d[blk][f"{p}_file"], d[blk][f"{p}_sha256"])
    for i, p in enumerate(d["calibration_prejob"]["pubs"]):
        chk(("calibration_prejob", "pubs", i), p["circuit"], p["sha256"])
        if pins.get(p["circuit"]) != p["sha256"]:
            stale.append(("calibration_prejob", "pubs", i, "pin"))
    for fx, m in d["hardware_package"]["fix_files_sha256"].items():
        for relp, s in m.items():
            chk(("hardware_package", "fix_files_sha256", fx, relp), relp, s)
    for relp in d["hardware_package"]["hardened_audit"]["files"]:
        if relp not in pins:
            stale.append(("hardware_package", "hardened_audit", relp, "not pinned"))

    files = pkg_files()
    dig = F.sha256_bytes("".join(f"{r}:{F.sha256_file(F.ab(r))}\n" for r in files).encode())
    pt = d["hardware_package"]["package_tree"]
    checked[("hardware_package", "package_tree")] = dict(
        file=pt["root"], ok=(dig == pt["digest"] and len(files) == pt["n_files"]), n_files=len(files)
    )
    if not checked[("hardware_package", "package_tree")]["ok"]:
        stale.append(("hardware_package", "package_tree"))
    unpinned_pkg = [r for r in files if pins.get(r) != F.sha256_file(F.ab(r))]
    if unpinned_pkg:
        stale.append(("USER_PACKAGE files not pinned", len(unpinned_pkg)))

    th = d["theory"]
    chk(("theory", "document"), th["document"], th["document_sha256"])
    chk(("theory", "base_document"), th["base_document"], th["base_document_sha256"])
    chk(("theory", "v_proof2"), th["v_proof2"]["file"], th["v_proof2"]["sha256"])
    chk(("theory", "supplement"), th["supplement"]["file"], th["supplement"]["sha256"])
    rn = th["v4_2_rule_note"]
    chk(("theory", "v4_2_rule_note", "note"), rn["note_file"], rn["note_sha256"])
    chk(("theory", "v4_2_rule_note", "theory_supplement"), rn["theory_supplement"]["file"],
        rn["theory_supplement"]["sha256"])
    for k, v in d["fragments"].items():
        chk(("fragments", k), v["file"], v["sha256"])
    for k in ("duplicate_key_block", "randomisation_statistic"):
        chk((k, "code"), d[k]["code"].split(":")[0].strip(), d[k]["module_sha256"])
    oc = d["operator_chain"]
    for k, v in oc["modules"].items():
        chk(("operator_chain", "modules", k), v["file"], v["sha256"])
    pc = oc["settings"]["probe_circuits"]
    chk(("operator_chain", "settings", "probe_circuits"), pc["dir"] + "/" + pc["manifest"], pc["manifest_sha256"])
    for relp, s in oc["documents"].items():
        chk(("operator_chain", "documents", relp), F.PKG_REL + "/" + relp, s)

    RS = load_mod("w10_tools/analyst/rule_s_v3.py", "rule_s_v3_w15freeze", pins["w10_tools/analyst/rule_s_v3.py"])
    prereg = json.loads(open(F.ab("w10_tools/analyst/prereg_rule_s_v3.json"), "rb").read())
    canon = RS.canonical_sha256(prereg["rule"])
    checked[("rule", "rule_canonical_sha256")] = dict(
        file=None, ok=(canon == d["rule"]["rule_canonical_sha256"] == prereg["rule_canonical_sha256"])
    )
    if not checked[("rule", "rule_canonical_sha256")]["ok"]:
        stale.append(("rule", "rule_canonical_sha256"))

    return dict(
        n_claims=len(checked),
        n_pins=len(pins),
        stale=[list(map(str, s)) for s in stale],
        n_pkg_files=len(files),
        pkg_tree_digest=dig,
        pkg_files_all_pinned=not unpinned_pkg,
    )


def build_allowlist(base_allow, d):
    pins = d["pins"]
    for m in base_allow["fixed_members"]:
        src = m["source"].split()[0]
        if F.sha256_file(F.ab(src)) != m["sha256"] or pins.get(src) != m["sha256"]:
            raise SystemExit(f"allow-list member {m['file']} differs from its source or pin")
    allow = dict(
        title="R6 campaign v4.3 analyst allow-list (w15 PART freeze; fixed members = v4.1/v4.2, sha256 unchanged)",
        rule=(
            "The analyst receives ONLY these files, copied into an EMPTY directory, and runs analyst_v41.py "
            "(analyze_v41: the pinned rev-1 analyst.analyze() unchanged + KF-G on the KF tables) through r6py "
            "(python -I -B -X pycache_prefix=<fresh empty 0700 dir>, standard library + numpy). "
            "No sealed map, no seal secret, no circuit file, no operator manifest, no noise model, no law file, "
            "no pre-job file, no submission record, no IBM account, no other repository or workspace file."
        ),
        directory_check_C3=(
            "V-eval4 condition C3 + H-D8 item 2 (USER_PACKAGE/guide/ref/s4f_analyst.py c3_check, before AND after "
            "run/pack/record): the directory holds exactly the fixed members below (regular files, sha256 equal to "
            "this list), the registration file (sha256 = the registration's) and shots_<job>.json (sha256 = the "
            "published value); no symlink, no subdirectory, no __pycache__, no .pyc / .pyo anywhere; after the run "
            "only out/ with decode_<job>.json and kfg_<job>.json may be added. Any other entry -> REFUSED."
        ),
        fixed_members=copy.deepcopy(base_allow["fixed_members"]),
        per_campaign_members=[
            dict(
                file="the registration",
                sha256=(
                    "hardware: public/campaign_reblinded.json of the user's re-blinded instance (sha256 published "
                    "and read back before s0_preflight); a rehearsal on the canonical registration: "
                    "campaign_v4_3.json (sha256 in w15_campaign_v4_3/campaign_v4_3.sha256)"
                ),
            ),
            dict(
                file="shots_A.json",
                sha256=(
                    "per-PUB cells_sha256 inside; file sha256 published by the operator before the analyst step "
                    "and re-checked by the referee's re-fetch (export fidelity, mandatory before gate)"
                ),
            ),
            dict(
                file="shots_B.json",
                sha256=(
                    "exported in the REGISTERED order after the operator re-ordered the results by circuit-metadata ID; "
                    "file sha256 published and re-fetched before final"
                ),
            ),
        ],
        reblinded_instance=(
            "a re-blinded instance (reblind_derivation) changes ONLY the analyst_view.json member (its sha256, "
            "and source 'INSTANCE:public/analyst_view.json'); derive_check.py --mode public proves no other field changed"
        ),
        outputs=base_allow["outputs"],
        runtime=base_allow["runtime"],
        provenance=dict(
            base_file=F.BASE_ALLOW_REL,
            base_sha256=F.BASE_ALLOW_SHA,
            change=(
                "title, v4.3 rule text (r6py + verified_run + pack/record C3), per_campaign_members pointing to "
                "campaign_v4_3.json; fixed_members byte-identical in content (file, source, sha256, kind)"
            ),
        ),
    )
    assert [m["sha256"] for m in allow["fixed_members"]] == [m["sha256"] for m in base_allow["fixed_members"]]
    text = json.dumps(allow, indent=1, ensure_ascii=False) + "\n"
    return allow, text, F.sha256_bytes(text.encode("utf-8"))


def build(d, seedrec, allow_sha, theorem_sha):
    c = copy.deepcopy(d)
    draft_created = c["created"]
    c["campaign_version"] = "v4.3"
    c["revision"] = "v4.3"
    c["amendment_revision"] = 0
    c["revision_note"] = (
        f"v4.3 ({F.FREEZE_DATE}, simulation only, no target data exist): amendment of campaign v4.2 (sha256 "
        f"{F.BASE_SHA}) by Decision H-D8 items 1-5 (MILESTONE_H.md), frozen by w15 PART freeze from the "
        f"integrated DRAFT ({F.DRAFT_REL}, sha256 {F.DRAFT_SHA}; 36 pinned USER_PACKAGE files unchanged since DRAFT). "
        "Fixes all V-eval5 defects without relaxing any milestone criterion: (1) P1 probe F8 exact integer counts & "
        "exact-law corner thresholds + sim_region T1/T2 floor (176.6/90.6 us); (2) verified-byte launcher "
        "verified_run.py + at-load hash checks + .pyc/__pycache__/symlink refusal + H6 K25/K26; (3) return-package "
        "sigma hygiene S1-S5 + burned-instance USE_LEDGER + SIGMA closed on non-verdict close-out; (4) single pinned "
        "USER_PACKAGE (36 files) + G1-G8 + mandatory rehearsal ok:true; (5) p=NOT COMPUTED on every Exception in "
        "rule_v42_extras v3 / referee_v42.unseal + theory supplement updated as THEOREM_v4_3.md. "
        "See campaign_v4_3_revisions.json."
    )
    c["title"] = d["title"].replace("R6 campaign v4.3 (DRAFT):", "R6 campaign v4.3:")
    assert "DRAFT" not in c["title"]
    c["status"] = (
        "FROZEN before any target data. Simulation only: nothing was submitted to IBM. All noise and billing numbers "
        "are assumptions (SPEC sections 6 and 8, R5 model, kf_gap/physics; out-of-model robustness in "
        "research/r9_robustness/REPORT_R9.md). Hardware runs use ONLY a re-blinded instance that the user derives "
        "from this registration right before the run (reblind_derivation; replaces the canonical Job B order seed "
        "below). Provenance: v4.1/v4.2 and initial v4.3 fixers were built by Claude Opus 5.5; after Claude reached "
        "its weekly usage limit on 2026-12-08 03:03 KST, Antigravity (Gemini 4) completed the fixers, integration, "
        "v_eval6_pre spot check, THEOREM_v4_3.md update, and this freeze. Pending on these frozen bytes: full "
        "independent V-eval6 re-verification (H1-H8 + naive-operator rehearsal + cross-model math/package/scope audit) "
        "and the user's confirmation of H-D1..H-D8. No human review. Benchmark, not cryptanalysis."
    )
    c["created"] = F.FREEZE_DATE
    c["producer"] = "R6 / w15 PART freeze (w15_campaign_v4_3/freeze/f3_freeze.py, Antigravity / Gemini 4 handoff)"

    # Analyst allow-list (final v4.3)
    c["analyst"]["allowlist_file"] = F.ALLOW_NAME
    c["analyst"]["allowlist_sha256"] = allow_sha
    c["analyst"]["allowlist_note"] = (
        f"{F.ALLOW_REL} (final v4.3 allow-list, w15 PART freeze): fixed members = v4.1/v4.2 "
        f"({F.BASE_ALLOW_REL}, {F.BASE_ALLOW_SHA[:8]}...) with identical sha256; adds v4.3 r6py/verified_run/C3 "
        "pack-record checks and campaign_v4_3.json references; analyst.py, analyst_view.json, entry_point unchanged"
    )
    c["pins"][F.ALLOW_REL] = allow_sha
    c["pins"] = dict(sorted(c["pins"].items()))
    c["pins_note"] = d["pins_note"] + (
        "; active analyst allow-list is w15_campaign_v4_3/analyst_allowlist_v4_3.json (pinned at v4.3 freeze); "
        "v4 rev-1, v4.1, and v4.2 allow-lists stay pinned as history only"
    )

    # Job B order (fresh v4.3 canonical seed)
    po = c["job_b_pub_order"]
    po["commitment_sha256"] = seedrec["commitment_sha256"]
    po["commitment_status"] = (
        f"FROZEN: drawn at the v4.3 freeze ({F.FREEZE_DATE}; w15_campaign_v4_3/freeze/f1_seed.py, pinned "
        "pub_order_v41.new_seed, OS CSPRNG) for the registered (canonical) Job B ID list into a sealed file OUTSIDE "
        "the repository; neither the v4.1 commitment (77e48611...) nor the v4.2 commitment (42b3e8a3...) is reused"
    )
    po["seed_location"] = (
        f"sealed file {F.SEED_FILE_SHOWN} on the freezing machine (referee only; mode 0600 in 0700 directories). "
        "Serves the canonical registration only (rehearsal with --seed-file); a hardware run never uses it"
    )
    po["reblinded_instance"] = (
        "every hardware run uses a re-blinded instance (reblind_derivation) that the USER derives right before the "
        "run: it replaces the Job B IDs and draws its own order seed (PSI seal, outside the repository) and commitment; "
        "the commitment above is the canonical ID list's and is never opened for a derived ID list"
    )

    # Design screens
    ds = dict(c["design_screens"])
    for relp in V43_SCREENS:
        ds[relp] = F.sha256_file(F.ab(relp))
    c["design_screens"] = dict(sorted(ds.items()))
    c["design_screens_note"] = d["design_screens_note"] + (
        "; v4.3 (no target data exist): fix_{probe,integrity,sigma,package} results, integrate/results.json "
        "(V1-V6 all pass on DRAFT 0ac88bd3...), theory/provenance.json, verification/v_eval6_pre/results.json "
        "(independent spot check PASS), freeze/out/f1_seed_commitment.json"
    )

    # Theory supplement (THEOREM_v4_3.md)
    c["theory"]["assumption"] = c["theory"]["assumption"].replace("THEOREM_v4_2", "THEOREM_v4_3")
    c["theory"]["supplement"] = {
        "file": F.THEOREM_V43_REL,
        "sha256": theorem_sha,
        "derived_from": {"file": F.THEOREM_V42_REL, "sha256": F.THEOREM_V42_SHA, "untouched": True},
        "role": (
            "theory supplement of campaign v4.1 / v4.2 / v4.3 (H-D6 item 5, H-D7 items 3-4, H-D8 items 2-5): "
            "corrected proposition 2, blocking lemma, per-key bounds (Theorems A3.3, B0: 9e-7 per key, 9e-6 per "
            "campaign), KF-G, PUB order, duplicate-key block, randomisation theorem B2 (2/10!), NOT COMPUTED "
            "exception handling (§B3 item 3), return-package sigma hygiene S1-S5 & instance burn rule (§B4), "
            "verified-byte launcher & single USER_PACKAGE citations"
        ),
        "status": (
            "derived from frozen THEOREM_v4_2.md (68c9b361...ccdb, verified by V-theory42 4 lenses + Fable 5.2 Max "
            "SOUND WITH ISSUES) by applying 23 unified H-D8 edits U01-U23 + header provenance H01-H03 in the main "
            "session (Antigravity / Gemini 4 handoff); no human review"
        ),
        "pinned_at": (
            f"hashed at the v4.3 freeze ({F.FREEZE_DATE}): {theorem_sha}; any later edit requires a registration "
            "revision before any target data"
        ),
        "precedence": "where RULE_V42_NOTE or fragments and THEOREM_v4_3 differ, THEOREM_v4_3 governs (its section 0.3)",
        "review_state": (
            "core mathematical bounds (9e-7 per key, 9e-6 per campaign, 2/10! randomisation) are unchanged from "
            "THEOREM_v4_2.md (Fable 5.2 Max SOUND WITH ISSUES); the v4.3 code/hygiene/NOT COMPUTED alignment edits "
            "(U01-U23) have NOT been re-reviewed by Fable 5.2 Max (Claude weekly limit reached) and undergo "
            "independent cross-model verification (Gemini 4) in V-eval6"
        ),
    }
    c["theory"]["v4_2_rule_note"]["theory_supplement"] = {
        "file": F.THEOREM_V43_REL,
        "sha256": theorem_sha,
        "relation": "THEOREM_v4_3 governs where the NOTE and it differ (its section 0.3)",
    }
    c["theory"]["v4_3_statement"] = (
        "H-D8 items 1-5 leave the per-key bound 9e-7, campaign bound 9e-6, and randomisation theorem B2 bound 2/10! "
        "unchanged: (1) P1 probe F8 and sim_region rounding are pre-data F_0-measurable blocking rules calibrated from "
        "exact count distributions (<=1% corner false stop); (2) verified_run.py and at-load hash checks enforce (INT); "
        "(3) S1-S5 sigma hygiene and USE_LEDGER burn rules enforce §B4 requirements 3, 6, 8, 12; (4) single USER_PACKAGE "
        "removes unpinned stale copies; (5) rule_v42_extras v3 / referee_v42.unseal map any p-computation Exception to "
        "p = NOT COMPUTED without altering per-target verdicts."
    )

    # Verification & Freeze provenance
    c["verification"] = {
        "integrate_end_to_end_on_draft": (
            f"w15 INTEGRATOR ran V1-V6 on DRAFT {F.DRAFT_SHA[:8]}... (USER_PACKAGE 36 files, byte-identical to frozen): "
            "V1 package/UX 30/30; V2 mandatory rehearsal ok:true (happy 58/58, 10/10 certified, 0 false, 39/39 failure "
            "branches incl. B10/B15/B25/B34/B39-B42, 37/37 package_all SIGMA chmod 000); V3 tamper 52/52 .pyc + 36/36 "
            "mod + 18/18 CLI + 9/9 symlinks + 20/20 extra + 5/5 ws + 8/8 launcher + 5/5 protocol42, and p=NOT COMPUTED "
            "57/57 + 10,000/10,000 random parity; V4 full 7,257,600 sigma enumeration over 36 packaged workspaces "
            "(0 recoverable); V5 full-procedure OC 10,000/scenario (K-median 1.0000, K-layered 1.0000, x1.5 0.9999, "
            "0 false); V6 real Qiskit Aer CLI smoke PASS"
        ),
        "pre_freeze_independent_spot_check": (
            "verification/v_eval6_pre/ (verdict PASS, independent code): 12/12 F8 thresholds matched identically "
            "(sim_corner_slow UB 0.009098 <= 0.01, MC 0.008045, K-median/K-layered/x1.5 0/200,000 false stops, "
            "e_ro=0.070 power 0.999980, p_reset_fail=0.10 power 1.000000); 24/24 planted .pyc + 3/3 ws/prefix refused "
            "(0 canary writes); independent C++ CommonCrypto SHA-256 7,257,600 sigma enumerator (9/9 synthetic "
            "recovered, 58,060,800 real candidates on stopped-attempt return package -> 0 hits); verbatim guide "
            "rehearsal ok:true (39/39 branches, 37/37 package_all)"
        ),
        "freeze_checks": (
            "w15_campaign_v4_3/freeze/out/f3_freeze.json (every pin and claim re-hashed, read-back, isolated analyst "
            "verify_inputs, referee Ctx42, check_user_package --show 36/36 PACKAGE OK, pinned leak scan 0 findings)"
        ),
        "independent_verification": (
            "PENDING on these frozen bytes: full V-eval6 independent re-verification (H1-H8, naive-operator rehearsal, "
            "and cross-model math/package/scope audit); user confirmation of H-D1..H-D8"
        ),
    }

    c["freeze"] = {
        "decision": "MILESTONE_H.md H-D8 (campaign v4.3); w15 PART freeze",
        "date": F.FREEZE_DATE,
        "from_draft": {"file": F.DRAFT_REL, "sha256": F.DRAFT_SHA, "created": draft_created},
        "changes_from_draft": None,
        "pins_rehashed": None,
        "allowlist": {"file": F.ALLOW_REL, "sha256": allow_sha},
        "job_b_seed": {
            "commitment_sha256": seedrec["commitment_sha256"],
            "location": F.SEED_FILE_SHOWN,
            "public_record": "w15_campaign_v4_3/freeze/out/f1_seed_commitment.json",
        },
        "theory_supplement": {"file": F.THEOREM_V43_REL, "sha256": theorem_sha},
        "note": (
            "the freeze changed only the fields listed in changes_from_draft; every USER_PACKAGE file (36 files), "
            "cap, shot count, rule, threshold, probe constant, and circuit pin is byte-identical to the verified DRAFT"
        ),
    }

    diffs = [p for p in jpaths(d, c) if p[:1] != ("freeze",)]
    c["freeze"]["changes_from_draft"] = sorted(".".join(map(str, p)) for p in diffs)
    return c, diffs


def checks_before(d, c, diffs, BV, PO, seed_file):
    res = {}
    bad = [p for p in diffs if not any(p[:len(a)] == a for a in ALLOWED_CHANGES)]
    assert not bad, f"unexpected changes from DRAFT: {bad}"
    added_pins = sorted(set(c["pins"]) - set(d["pins"]))
    assert added_pins == [F.ALLOW_REL] and all(c["pins"][k] == v for k, v in d["pins"].items()), added_pins
    res["changes_from_draft"] = dict(n=len(diffs), paths=c["freeze"]["changes_from_draft"], added_pins=added_pins)

    # Budget unchanged & valid
    assert c["budget"] == d["budget"] and c["jobs"] == d["jobs"] and c["paths"] == d["paths"]
    rc, rd = BV.rules(c), BV.rules(d)
    assert json.dumps(rc, sort_keys=True, default=str) == json.dumps(rd, sort_keys=True, default=str)
    b = c["budget"]
    worst = ["P1", "P1b", "P2", "PRE", "A", "B"]
    cap_sum = sum(b["caps"][j] for j in worst)
    res_sum = sum(b["reserves"][j] for j in worst)
    assert cap_sum == 458 <= b["limit_s"] == 480
    assert res_sum + b["safety_s"] <= b["limit_s"]
    assert {j["name"]: j["max_execution_time_s"] for j in c["jobs"]} == {"A": b["caps"]["A"], "B": b["caps"]["B"]}
    assert c["calibration_prejob"]["budget"]["cap_s"] == b["caps"]["PRE"] == 35
    assert c["calibration_prejob"]["outside_campaign"] is False and b["jobs"]["PRE"]["counted_in_480"] is True
    res["budget"] = dict(
        worst_cap_sum_s=cap_sum, worst_reserve_sum_s=res_sum, safety_s=b["safety_s"],
        limit_s=b["limit_s"], prejob_cap_s=b["caps"]["PRE"], prejob_counted_in_480=True
    )

    # KF-G, sorted IDs, Job B seed opens commitment
    kg = c["kf_g"]
    assert abs(kg["threshold_log_E"] - math.log(1.0 / kg["alpha_KF"])) < 1e-12 and kg["blocking_only"]
    for j in c["jobs"]:
        for role in ("target", "kat"):
            ids = [p["id"] for p in j["pubs"] if p["role"] == role]
            assert ids == sorted(ids)
    assert c["kat_key_set"] == sorted(c["kat_key_set"])

    po = c["job_b_pub_order"]
    reg = [p["id"] for j in c["jobs"] if j["name"] == po["job"] for p in j["pubs"]]
    assert PO.ids_digest(reg) == po["registered_ids_sha256"]
    seal = F.loadj(seed_file)["pub_order"]
    assert PO.commitment(seal["seed"], reg) == po["commitment_sha256"]
    del seal
    res["job_b_order"] = dict(
        commitment_sha256=po["commitment_sha256"], opens_with_sealed_seed=True,
        differs_from_v41=po["commitment_sha256"] != F.V41_COMMITMENT,
        differs_from_v42=po["commitment_sha256"] != F.V42_COMMITMENT,
    )

    # H-D7 & H-D8 flags
    req = dict(
        dup=c["duplicate_key_block"]["enabled"],
        rand=c["randomisation_statistic"]["enabled"],
        export_fidelity=c["operator_chain"]["export_fidelity"]["required"],
        run_files_pinned=c["operator_chain"]["run_files_pinned"],
        reblind_mandatory=c["reblind_derivation"]["mandatory_for_hardware"],
        single_user_package=c["operator_chain"]["package"] == F.PKG_REL,
        sim_region_floored=(
            c["operator_chain"]["settings"]["layout"]["sim_region"]["t1_min_us"] == 176.6
            and c["operator_chain"]["settings"]["layout"]["sim_region"]["t2_min_us"] == 90.6
        ),
        f8_counts_present="F8_do_not_start_counts" in c["operator_chain"]["probe_rules"]["thresholds"],
        sigma_hygiene_present=bool(c["operator_chain"].get("sigma_hygiene")),
        integrity_launcher=c["operator_chain"].get("integrity", {}).get("launcher") == f"{F.PKG_REL}/guide/ref/verified_run.py",
    )
    assert all(req.values()), req
    res["hd7_hd8_blocks"] = req
    return res


def checks_after(reg_path, reg_sha, allow_path, allow_sha, allow, written):
    res = {}
    raw = open(reg_path, "rb").read()
    assert F.sha256_bytes(raw) == reg_sha
    c = json.loads(raw.decode("utf-8"))
    bad = [k for k, v in c["pins"].items() if F.sha256_file(F.ab(k)) != v]
    assert not bad, bad
    assert F.sha256_file(allow_path) == allow_sha == c["analyst"]["allowlist_sha256"] == c["pins"][F.ALLOW_REL]
    assert open(F.SHA_PATH).read().split()[0] == reg_sha
    res["read_back"] = dict(sha256=reg_sha, n_pins=len(c["pins"]), all_pins_ok=True, sha_file_ok=True)

    # Isolated analyst verify_inputs
    tmp = tempfile.mkdtemp(prefix="w15f_analyst_")
    try:
        for m in allow["fixed_members"]:
            dst = os.path.join(tmp, m["file"])
            shutil.copyfile(F.ab(m["source"].split()[0]), dst)
            assert F.sha256_file(dst) == m["sha256"], m["file"]
        shutil.copyfile(reg_path, os.path.join(tmp, F.REG_NAME))
        code = (
            "import json,sys,importlib.util,os,hashlib\n"
            "d=sys.argv[1]\n"
            "sp=importlib.util.spec_from_file_location('an',os.path.join(d,'analyst.py'))\n"
            "AN=importlib.util.module_from_spec(sp);sp.loader.exec_module(AN)\n"
            f"ctx=AN.verify_inputs(os.path.join(d,'analyst_view.json'),os.path.join(d,'{F.REG_NAME}'),"
            "os.path.join(d,'prereg_rule_s_v3.json'),None,sys.argv[2])\n"
            "c=ctx['campaign']\n"
            "w=hashlib.sha256(open(os.path.join(d,'analyst_v41.py'),'rb').read()).hexdigest()\n"
            "k=hashlib.sha256(open(os.path.join(d,'kfg_v41.py'),'rb').read()).hexdigest()\n"
            "print(json.dumps(dict(roles=len(ctx['roles']),jobs=sorted(ctx['jobs']),"
            "wrapper_pinned=w==c['kf_g']['wrapper_sha256'],kfg_pinned=k==c['kf_g']['module_sha256'])))\n"
        )
        r = subprocess.run([F.PY, "-I", "-B", "-c", code, tmp, reg_sha], capture_output=True, text=True, cwd=tmp, timeout=600)
        assert r.returncode == 0, r.stderr[-2000:]
        res["analyst_isolated_verify_inputs"] = json.loads(r.stdout.strip().splitlines()[-1])
        assert res["analyst_isolated_verify_inputs"]["wrapper_pinned"] and res["analyst_isolated_verify_inputs"]["kfg_pinned"]
        leftovers = [x for dp, dn, fs in os.walk(tmp) for x in dn + fs if x == "__pycache__" or x.endswith(".pyc")]
        assert not leftovers
        res["analyst_isolated_no_bytecode"] = True
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    # Referee Ctx42 load
    RV = load_mod(
        c["operator_chain"]["modules"]["referee_v42"]["file"],
        "referee_v42_w15freeze",
        c["operator_chain"]["modules"]["referee_v42"]["sha256"],
    )
    ctx = RV.Ctx42(reg_path, reg_sha, F.R6, F.ab("w11_campaign_v4/analyst_view.json"))
    res["referee_ctx42"] = dict(
        loaded=True, dup_enabled=ctx.dup_enabled, rand_enabled=ctx.rand_enabled,
        export_required=ctx.export_required, rule_extras_loaded=ctx.RX is not None,
    )

    # USER_PACKAGE/tools/check_user_package.py --show via r6env.sh + r6py on FROZEN campaign_v4_3.json
    px = tempfile.mkdtemp(prefix="w15f_pyc_")
    try:
        cmd = (
            f"export PYTHONDONTWRITEBYTECODE=1 R6PKG={F.ab(F.PKG_REL)} R6_TAG=freeze_check "
            f"PY={F.PY} R6_PYCACHE={px} && source $R6PKG/tools/r6env.sh && "
            f"r6py $PKG/tools/check_user_package.py --registration $REG --registration-sha256 {reg_sha} --show"
        )
        r = subprocess.run(["/bin/zsh", "-c", cmd], capture_output=True, text=True, timeout=120)
        assert r.returncode == 0, r.stdout + "\n" + r.stderr
        assert "PACKAGE OK:" in r.stdout
        assert len(os.listdir(px)) == 0
        res["check_user_package_frozen"] = dict(exit=r.returncode, package_ok=True, pycache_files=0)
    finally:
        shutil.rmtree(px, ignore_errors=True)

    # Pinned leak scanner over all written files
    scan_dir = tempfile.mkdtemp(prefix="w15f_ls_")
    try:
        scan_json = os.path.join(scan_dir, "ls.json")
        r = subprocess.run(
            [F.PY, "-I", "-B", F.ab(F.LEAKSCAN_REL), "--sealed", F.ab(F.SEALED_KEYS_REL),
             "--rel-to", F.R6, "--json", scan_json] + written,
            capture_output=True, text=True, timeout=900,
        )
        rep = F.loadj(scan_json) if os.path.exists(scan_json) else {}
        res["leakscan_written"] = dict(exit=r.returncode, n_findings=rep.get("n_findings"), files=[F.rel(p) for p in written])
        assert r.returncode == 0 and not rep.get("n_findings"), r.stdout[-2000:] + r.stderr[-2000:]
    finally:
        shutil.rmtree(scan_dir, ignore_errors=True)

    return res


def main():
    revise = sys.argv[sys.argv.index("--revise") + 1] if "--revise" in sys.argv else None
    t0 = time.time()
    d = read_checked(F.DRAFT_REL, F.DRAFT_SHA)
    assert d["base_registration"]["sha256"] == F.BASE_SHA
    read_checked(F.BASE_REL, F.BASE_SHA)
    base_allow = read_checked(F.BASE_ALLOW_REL, F.BASE_ALLOW_SHA)
    base_revs_raw = open(F.ab(F.BASE_REVS_REL), "rb").read()
    base_revs = json.loads(base_revs_raw)
    assert base_revs[-1]["new_sha256"] == F.BASE_SHA

    # Verify untouched THEOREM_v4_2.md and fresh THEOREM_v4_3.md
    assert F.sha256_file(F.ab(F.THEOREM_V42_REL)) == F.THEOREM_V42_SHA
    theorem_sha = F.sha256_file(F.ab(F.THEOREM_V43_REL))
    assert theorem_sha == F.THEOREM_V43_SHA

    seedrec = F.loadj(os.path.join(F.OUT, "f1_seed_commitment.json"))
    assert seedrec["opens_commitment"] and seedrec["outside_repository"]
    assert seedrec["differs_from_v41_commitment"] and seedrec["differs_from_v42_commitment"]

    # 1. Rehash every DRAFT claim
    rh = rehash_claims(d)
    if rh["stale"]:
        F.dumpj(rh, os.path.join(F.OUT, "f3_rehash_FAILED.json"))
        raise SystemExit(f"stale claims: {rh['stale'][:10]}")

    # 2. Build final allow-list and frozen registration
    allow, allow_text, allow_sha = build_allowlist(base_allow, d)
    c, diffs = build(d, seedrec, allow_sha, theorem_sha)
    c["freeze"]["pins_rehashed"] = dict(
        n_pins=rh["n_pins"], n_claims=rh["n_claims"], all_current=True,
        n_pkg_files=rh["n_pkg_files"], pkg_tree_digest=rh["pkg_tree_digest"],
        pkg_files_all_pinned=rh["pkg_files_all_pinned"],
    )

    BV = load_mod(
        c["operator_chain"]["modules"]["budget_v42"]["file"],
        "budget_v42_w15freeze",
        c["operator_chain"]["modules"]["budget_v42"]["sha256"],
    )
    PO = load_mod(F.PO_REL, "pub_order_v41_w15freeze3", c["job_b_pub_order"]["module_sha256"])
    pre = checks_before(d, c, diffs, BV, PO, F.SEED_FILE)

    # 3. Write frozen artifacts
    st_allow, _ = write_if_new(F.ALLOW_PATH, allow_text, revise)
    assert F.sha256_file(F.ALLOW_PATH) == allow_sha
    text = json.dumps(c, indent=1, ensure_ascii=False) + "\n"
    st_reg, old = write_if_new(F.REG_PATH, text, revise)
    sha = F.sha256_file(F.REG_PATH)

    revs = F.loadj(F.REV_PATH) if os.path.exists(F.REV_PATH) else []
    if not revs:
        hist = copy.deepcopy(base_revs)
        for h in hist:
            h.setdefault("history_from", f"{F.BASE_REVS_REL} (sha256 {F.sha256_bytes(base_revs_raw)})")
        revs = hist + [dict(
            old_sha256=F.BASE_SHA,
            old_file=F.BASE_REL,
            new_sha256=sha,
            new_file=F.REG_REL,
            revision="v4.3",
            amendment_revision=0,
            date=F.FREEZE_DATE,
            reason=(
                "Decision H-D8 (MILESTONE_H.md; closes every V-eval5 defect without relaxing criteria): "
                "(1) P1 probe F8 redesigned as 6 exact integer error-count statistics calibrated by exact convolution "
                "at sim_region corners (<=1% false stop) + sim_region T1/T2 floor (176.6/90.6 us); "
                "(2) verified-byte launcher verified_run.py + at-load hash checks + .pyc/__pycache__/symlink refusal "
                "+ H6 K25/K26; (3) return-package sigma hygiene S1-S5 + burned-instance USE_LEDGER + SIGMA closed "
                "on non-verdict close-out; (4) single pinned USER_PACKAGE (36 files) + G1-G8 + mandatory rehearsal "
                "ok:true (39/39 branches); (5) rule_v42_extras v3 / referee_v42.unseal map any p-computation Exception "
                "to p = NOT COMPUTED + updated theory supplement THEOREM_v4_3.md. Fresh canonical Job B order seed. "
                "Simulation only, no target data exist."
            ),
            draft=dict(file=F.DRAFT_REL, sha256=F.DRAFT_SHA),
        )]
    elif st_reg == "revised":
        revs.append(dict(
            old_sha256=F.sha256_bytes(old.encode("utf-8")), new_sha256=sha, new_file=F.REG_REL,
            date=time.strftime("%Y-%m-%d"), reason=revise
        ))
    assert revs[-1]["new_sha256"] == sha
    F.dumpj(revs, F.REV_PATH)
    with open(F.SHA_PATH, "w", encoding="utf-8") as fh:
        fh.write(f"{sha}  {F.REG_NAME}\n")

    # 4. Read-back & post-freeze verification
    written = [
        F.REG_PATH, F.ALLOW_PATH, F.REV_PATH, F.SHA_PATH,
        F.ab(F.THEOREM_V43_REL), os.path.join(F.OUT, "f1_seed_commitment.json"),
    ]
    post = checks_after(F.REG_PATH, sha, F.ALLOW_PATH, allow_sha, allow, written)

    out = dict(
        format="w15-freeze-f3/1",
        registration=F.REG_REL,
        sha256=sha,
        status=dict(allowlist=st_allow, registration=st_reg),
        allowlist=F.ALLOW_REL,
        allowlist_sha256=allow_sha,
        n_pins=len(c["pins"]),
        n_user_package_files=rh["n_pkg_files"],
        user_package_tree_digest=rh["pkg_tree_digest"],
        theorem_file=F.THEOREM_V43_REL,
        theorem_sha256=theorem_sha,
        theorem_v42_untouched=True,
        rehash=rh,
        before=pre,
        after=post,
        revisions=[dict(old=r_.get("old_sha256", "")[:12], new=r_["new_sha256"][:12], rev=r_.get("revision")) for r_ in revs],
        sec=round(time.time() - t0, 1),
    )
    F.dumpj(out, os.path.join(F.OUT, "f3_freeze.json"))
    print(json.dumps({
        "registration_status": st_reg,
        "campaign_v4_3_sha256": sha,
        "allowlist_sha256": allow_sha,
        "theorem_v4_3_sha256": theorem_sha,
        "n_pins": len(c["pins"]),
        "n_pkg_files": rh["n_pkg_files"],
        "budget_worst_cap_s": pre["budget"]["worst_cap_sum_s"],
        "check_user_package_frozen": post["check_user_package_frozen"],
        "leakscan_written": post["leakscan_written"],
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
