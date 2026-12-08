"""f3_freeze.py -- w16 / PART freeze: FREEZE campaign v4.3.1 from the integrated DRAFT (Decision H-D8a).

Fixes the v4.3 freeze ordering bug (V-eval6 AUDIT L1-M1): writes analyst_allowlist_v4_3_1.json
and adds it to c["pins"] BEFORE running the final rehash_claims(c) so freeze.pins_rehashed.n_pins
equals len(c["pins"]) (77/77). Also eliminates all active DRAFT/pending tokens, self-contradictory
pins_note (L1-N5), and embeds REPORT_R9.md out-of-model risk ranges (L3-N1).

Simulation only: nothing submitted to IBM, no credentials, no git.
Run: PYTHONDONTWRITEBYTECODE=1 /Users/topamini/code/양자연구/.venv/bin/python -I -B f3_freeze.py [--revise "reason"]
"""
import base64
import copy
import hashlib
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

V431_SCREENS = [
    "verification/v_eval6/results.json",
    "w16_campaign_v4_3_1/integrate/results.json",
    "w16_campaign_v4_3_1/theory/provenance.json",
    "w16_campaign_v4_3_1/freeze/out/f1_seed_commitment.json",
]

ALLOWED_CHANGES = {
    ("campaign_version",), ("revision",), ("revision_note",), ("title",), ("status",),
    ("created",), ("producer",), ("out_of_model_caveats",),
    ("amendment", "id"), ("amendment", "h_d8_items", "5"), ("amendment", "h_d8a_items", "theory_and_freeze"),
    ("analyst", "allowlist_file"), ("analyst", "allowlist_sha256"), ("analyst", "allowlist_note"),
    ("job_b_pub_order", "commitment_sha256"), ("job_b_pub_order", "commitment_status"),
    ("job_b_pub_order", "seed_location"), ("job_b_pub_order", "reblinded_instance"),
    ("pins",), ("pins_note",), ("design_screens",), ("design_screens_note",),
    ("theory", "supplement"), ("theory", "v4_2_rule_note", "scope"),
    ("theory", "v4_2_rule_note", "theory_supplement"), ("theory", "assumption"),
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
    chk(("operator_chain", "integrity", "launcher"), oc["integrity"]["launcher"], oc["integrity"]["launcher_sha256"])
    chk(("operator_chain", "package_check", "tool"), oc["package_check"]["tool"], oc["package_check"]["tool_sha256"])
    chk(("operator_chain", "package_check", "env_helper"), oc["package_check"]["env_helper"], oc["package_check"]["env_helper_sha256"])

    RS = load_mod("w10_tools/analyst/rule_s_v3.py", "rule_s_v3_w16freeze", pins["w10_tools/analyst/rule_s_v3.py"])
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
        title="R6 campaign v4.3.1 analyst allow-list (w16 PART freeze; fixed members = v4.1/v4.2/v4.3, sha256 unchanged)",
        rule=(
            "The analyst receives ONLY these files, copied into an EMPTY directory, and runs analyst_v41.py "
            "(analyze_v41: the pinned rev-1 analyst.analyze() unchanged + KF-G on the KF tables) through r6py "
            "(python -I -B -X pycache_prefix=<fresh empty 0700 dir>, standard library + numpy). "
            "No sealed map, no seal secret, no circuit file, no operator manifest, no noise model, no law file, "
            "no pre-job file, no submission record, no IBM account, no other repository or workspace file."
        ),
        directory_check_C3=(
            "V-eval4 condition C3 + H-D8 item 2 (w16_campaign_v4_3_1/USER_PACKAGE/guide/ref/s4f_analyst.py c3_check, "
            "before AND after run/pack/record): the directory holds exactly the fixed members below (regular files, "
            "sha256 equal to this list), the registration file (sha256 = the registration's) and shots_<job>.json "
            "(sha256 = the published value); no symlink, no subdirectory, no __pycache__, no .pyc / .pyo anywhere; "
            "after the run only out/ with decode_<job>.json and kfg_<job>.json may be added. Any other entry -> REFUSED."
        ),
        fixed_members=copy.deepcopy(base_allow["fixed_members"]),
        per_campaign_members=[
            dict(
                file="the registration",
                sha256=(
                    "hardware: public/campaign_reblinded.json of the user's re-blinded instance (sha256 published "
                    "and read back before s0_preflight); a rehearsal on the canonical registration: "
                    "campaign_v4_3_1.json (sha256 in w16_campaign_v4_3_1/campaign_v4_3_1.sha256)"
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
                    "file sha256 published and re-fetched before final (against downloaded public submission_B.json, L2-M2)"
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
                "title, v4.3.1 paths and L2-M2 public submission_B.json note, per_campaign_members pointing to "
                "campaign_v4_3_1.json; fixed_members byte-identical in content (file, source, sha256, kind)"
            ),
        ),
    )
    assert [m["sha256"] for m in allow["fixed_members"]] == [m["sha256"] for m in base_allow["fixed_members"]]
    text = json.dumps(allow, indent=1, ensure_ascii=False) + "\n"
    return allow, text, F.sha256_bytes(text.encode("utf-8"))


def build(d, seedrec, allow_sha, theorem_sha):
    c = copy.deepcopy(d)
    draft_created = c["created"]
    c["campaign_version"] = "v4.3.1"
    c["revision"] = "v4.3.1"
    c["amendment_revision"] = 1
    c["revision_note"] = (
        f"v4.3.1 ({F.FREEZE_DATE}, simulation only, no target data exist): amendment of frozen campaign v4.3 (sha256 "
        f"{F.BASE_SHA}) by Decision H-D8a (MILESTONE_H.md), frozen by w16 PART freeze from the integrated DRAFT "
        f"({F.DRAFT_REL}, sha256 {F.DRAFT_SHA}; 37 pinned USER_PACKAGE files unchanged since DRAFT). "
        "Resolves every V-eval6 AUDIT Major/Nit, H4-F1, and REHEARSE Nit without relaxing any milestone criterion: "
        "(1) L2-M2 downloaded public submission_B.json required & SHA-256 verified outside $WS/$INST in s4g_referee "
        "(refetch --job B, final) and s4p_order (verify, open), plus rehearsal branch B43 (40 branches total); "
        "(2) H4-F1 direct post-hoc defense-in-depth in protocol42/budget_v42.py (rejects non-finite/bool/negative "
        "submitted_cap and submitted_cap > registered_cap, clamps U2 threshold to min(submitted_cap, registered_cap) + tol); "
        "(3) protocol42/prejob_v431.py derived from untouched w13 prejob_v41.py fixing L82 CALZXT_minus_CALZ_err report key "
        "and adding finite guards on remaining_after_s (P5_REMAINING_INVALID) & usage_s; "
        "(4) L1-N3 same-attempt burn refusal in hwlib.submit_job and L1-N4 keeping SIGMA closed in referee_v42.unseal "
        "when Job B fails C1/F13 or psi_phase marks Job B INVALID; "
        "(5) L1-M1..M4 / L2-M1 / L3-M1..M3 / L1-N1..N5 / L2-N1..N5 / L3-N1 closed across THEOREM_v4_3_1.md "
        f"(sha256 {theorem_sha[:12]}...), OPERATOR_GUIDE_KO.md, CHECKLIST_KO.md, RULE_V42_NOTE.md, REBLIND_V4X_RULE.json, "
        "and this frozen registration (77/77 pins re-hashed after allow-list inclusion). "
        "See campaign_v4_3_1_revisions.json."
    )
    c["title"] = d["title"].replace("R6 campaign v4.3.1 (DRAFT):", "R6 campaign v4.3.1:")
    assert "DRAFT" not in c["title"]
    c["status"] = (
        "FROZEN before any target data. Simulation only: nothing was submitted to IBM. All noise and billing numbers "
        "are assumptions (SPEC sections 6 and 8, R5 model, kf_gap/physics). Out-of-model robustness "
        "(research/r9_robustness/REPORT_R9.md): model-based Heron r2 first-attempt success ~65-85% on screened days, "
        "~35-65% on typical unscreened days, <5-30% on adverse days; localized Job B readout-discriminator failure "
        "(e01 >= 0.45) breaks class (ii) and leaves 0.20-0.80% residual false certification even after duplicate-key block; "
        "L-direct fixed-N backup ruled out; hardware-standard order frontier r=13 (B_opt) / r=11 (B_cons). "
        "Hardware runs use ONLY a re-blinded instance that the user derives from this registration right before the run "
        "(reblind_derivation; replaces the canonical Job B order seed below). Provenance: v4.1/v4.2 and initial v4.3 "
        "fixers were built by Claude Opus 5.5; after Claude reached its weekly usage limit on 2026-12-08 03:03 KST, "
        "Antigravity (Gemini 4) completed v4.3, V-eval6, R9 synthesis, and this v4.3.1 amendment (THEOREM_v4_3_1.md, "
        "USER_PACKAGE 37 files, freeze). Cross-model AI verification only; no Fable 5.2 Max re-review on v4.3/v4.3.1; "
        "no human review. Pending on these frozen bytes: independent V-eval7 re-verification (H1-H8 + naive-operator "
        "rehearsal + 3-lens adversarial audit) and the user's confirmation of H-D1..H-D8a. Benchmark, not cryptanalysis."
    )
    c["out_of_model_caveats"] = {
        "source": "research/r9_robustness/REPORT_R9.md",
        "heron_r2_first_attempt_success_estimate": {
            "screened_day": "~65-85%",
            "typical_unscreened_day": "~35-65%",
            "adverse_day": "<5-30%",
            "note": "simulation-based estimate under modeled uncalibrated hardware mechanisms; not empirical hardware data",
        },
        "readout_discriminator_failure": {
            "mechanism": "localized Job B readout-discriminator failure mixture (e01 >= 0.45)",
            "residual_false_certification_after_dup_block": "0.20-0.80%",
            "class_ii_status": "breaks class (ii) assumption (C_tau); documented in THEOREM_v4_3_1.md §A6 item 17 & §B1",
        },
        "coherent_and_crosstalk": {
            "coherent_cp": "2.77-2.93x more damaging than incoherent depolarising noise; PRE is blind to CP",
            "crosstalk": "plausible bundle f_eq=1.16 shrinks margin ~1.6x -> ~1.4x; pessimistic f_eq=1.42 -> ~1.1x; PRE/KF blind",
        },
        "backup_and_frontier": {
            "l_direct_backup": "ruled out at fixed N=8,192 (K-layered 0.044-0.048, x1.5 0); N=36,864 exceeds 480 s",
            "order_frontier": "r=13 under optimistic B_opt; r=11 under verified B_cons or c* >= 1.5 ms/shot; r>=17 globally infeasible",
        },
    }
    c["created"] = F.FREEZE_DATE
    c["producer"] = "R6 / w16 PART freeze (w16_campaign_v4_3_1/freeze/f3_freeze.py, Antigravity / Gemini 4 handoff)"

    # Amendment metadata (L1-M1: no -DRAFT, no pending)
    c["amendment"]["id"] = "v4.3.1"
    c["amendment"]["h_d8_items"]["5"] = (
        "included (fix_integrity: rule_v42_extras.py v3 catches every Exception -> p = NOT COMPUTED; "
        "referee_v42.unseal compute_p=False fallback; theory supplement updated in w15_campaign_v4_3/theory/THEOREM_v4_3.md "
        "and superseded in v4.3.1 by w16_campaign_v4_3_1/theory/THEOREM_v4_3_1.md)"
    )
    c["amendment"]["h_d8a_items"]["theory_and_freeze"] = (
        f"included (THEOREM_v4_3_1.md sha256 {theorem_sha[:12]}... closing L1-M2/M3/M4/L1-N1/N2/L3-M1; "
        "freeze re-hashes all 77 pins AFTER writing analyst_allowlist_v4_3_1.json so pins_rehashed.n_pins == len(pins) == 77, "
        "closing L1-M1/L1-N5/L3-N1)"
    )

    # Analyst allow-list (final v4.3.1)
    c["analyst"]["allowlist_file"] = F.ALLOW_NAME
    c["analyst"]["allowlist_sha256"] = allow_sha
    c["analyst"]["allowlist_note"] = (
        f"{F.ALLOW_REL} (final v4.3.1 allow-list, w16 PART freeze): fixed members = v4.1/v4.2/v4.3 "
        f"({F.BASE_ALLOW_REL}, {F.BASE_ALLOW_SHA[:8]}...) with identical sha256; updates paths to w16_campaign_v4_3_1, "
        "campaign_v4_3_1.json, and L2-M2 public submission_B.json note; analyst.py, analyst_view.json, entry_point unchanged"
    )
    c["pins"][F.ALLOW_REL] = allow_sha
    c["pins"] = dict(sorted(c["pins"].items()))
    c["pins_note"] = (
        "sha256 of every code / data file the decision path or chain R v4.3.1 reads (paths relative to "
        "research/r6_m4_redesign; 77 pins total): w7/w8/w9/w10/w11/w13 shared protocol & audit pins, all 37 files "
        "of the single pinned user package w16_campaign_v4_3_1/USER_PACKAGE/ (including protocol42/prejob_v431.py, "
        "protocol42/budget_v42.py, protocol42/referee_v42.py, rule/rule_v42_extras.py, secrets/, guide/, tools/), "
        "and the active analyst allow-list w16_campaign_v4_3_1/analyst_allowlist_v4_3_1.json (pinned at v4.3.1 freeze). "
        "Earlier v4 rev-1, v4.1, v4.2, and v4.3 allow-lists stay pinned as history only."
    )

    # Job B order (fresh v4.3.1 canonical seed)
    po = c["job_b_pub_order"]
    po["commitment_sha256"] = seedrec["commitment_sha256"]
    po["commitment_status"] = (
        f"FROZEN: drawn at the v4.3.1 freeze ({F.FREEZE_DATE}; w16_campaign_v4_3_1/freeze/f1_seed.py, pinned "
        "pub_order_v41.new_seed, OS CSPRNG) for the registered (canonical) Job B ID list into a sealed file OUTSIDE "
        "the repository; none of the v4.1 (77e48611...), v4.2 (42b3e8a3...), or v4.3 (0d41fb23...) commitments is reused"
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
    for relp in V431_SCREENS:
        ds[relp] = F.sha256_file(F.ab(relp))
    c["design_screens"] = dict(sorted(ds.items()))
    c["design_screens_note"] = d["design_screens_note"] + (
        "; v4.3.1 (no target data exist): verification/v_eval6/results.json (v4.3 REACHED), "
        "w16_campaign_v4_3_1/integrate/results.json (L2-M2, H4-F1, prejob_v431, L1-N3/N4, 40/40 rehearsal ok:true, "
        "95/95 guide CLI audit on DRAFT e7926956...), w16_campaign_v4_3_1/theory/provenance.json (23 edits -> THEOREM_v4_3_1.md), "
        "w16_campaign_v4_3_1/freeze/out/f1_seed_commitment.json"
    )

    # Theory supplement (THEOREM_v4_3_1.md)
    c["theory"]["assumption"] = c["theory"]["assumption"].replace("THEOREM_v4_3", "THEOREM_v4_3_1")
    c["theory"]["supplement"] = {
        "file": F.THEOREM_V431_REL,
        "sha256": theorem_sha,
        "derived_from": {"file": F.THEOREM_V43_REL, "sha256": F.THEOREM_V43_SHA, "untouched": True},
        "role": (
            "theory supplement of campaign v4.1 / v4.2 / v4.3 / v4.3.1 (H-D6 item 5, H-D7 items 3-4, H-D8 items 1-5, "
            "H-D8a): corrected proposition 2, blocking lemma, per-key bounds (Theorems A3.3, B0: 9e-7 per key, 9e-6 "
            "per campaign), KF-G, PUB order, duplicate-key block, randomisation theorem B2 (2/10!), H-D8 item 1 F8 "
            "6-stat F_0-measurability (§B0, §B0.1), NOT COMPUTED exception handling (§B3 item 3), return-package sigma "
            "hygiene S1-S5 & same-attempt burn / INVALID-keeps-SIGMA-closed rules (§B4), L2-M2 public submission_B.json "
            "(INT-E), H4-F1 budget cap clamp, prejob_v431, and R9 out-of-model e01 >= 0.45 counterexample (§A6 item 17, §B1)"
        ),
        "status": (
            "derived from frozen THEOREM_v4_3.md (3763be90...fcb0, untouched; itself derived from THEOREM_v4_2.md "
            "68c9b361...ccdb verified by V-theory42 4 lenses + Fable 5.2 Max SOUND WITH ISSUES) by applying 23 "
            "verbatim H-D8a edits V01-V23 in the main session (Antigravity / Gemini 4 handoff); closes V-eval6 AUDIT "
            "L1-M2, L1-M3, L1-M4, L1-N1, L1-N2, and L3-M1; no human review"
        ),
        "pinned_at": (
            f"hashed at the v4.3.1 freeze ({F.FREEZE_DATE}): {theorem_sha}; any later edit requires a registration "
            "revision before any target data"
        ),
        "precedence": "where RULE_V42_NOTE or fragments and THEOREM_v4_3_1 differ, THEOREM_v4_3_1 governs (its section 0.3)",
        "review_state": (
            "core mathematical bounds (9e-7 per key, 9e-6 per campaign, 2/10! randomisation) are unchanged from "
            "THEOREM_v4_2.md (Fable 5.2 Max SOUND WITH ISSUES); the v4.3 (U01-U23) and v4.3.1 (V01-V23) alignment "
            "edits have NOT been re-reviewed by Fable 5.2 Max (Claude weekly limit reached) and undergo independent "
            "cross-model verification (Gemini 4) in V-eval7"
        ),
    }
    c["theory"]["v4_2_rule_note"]["scope"] = (
        "the note covers only the blocking lemma and the randomisation p-value of this part; the governing theory "
        f"document is registration theory.supplement ({F.THEOREM_V431_REL})"
    )
    c["theory"]["v4_2_rule_note"]["theory_supplement"] = {
        "file": F.THEOREM_V431_REL,
        "sha256": theorem_sha,
        "relation": "THEOREM_v4_3_1 governs where the NOTE and it differ (its section 0.3)",
    }

    # Verification & Freeze provenance
    c["verification"] = {
        "prior_v4_3_verification": (
            "verification/v_eval6/ (on frozen campaign_v4_3.json 668b8444...): REACHED (in-model, conditionally), "
            "package_ready: true, H1-H8 all MET, REHEARSE PASS (0 guesses, 39/39 branches ok:true), "
            "AUDIT SOUND WITH ISSUES (Blocker 0 / Major 9 / Nit 12) + H4-F1 defense-in-depth note; "
            "v4.3.1 (H-D8a) closes every non-blocking Major/Nit and H4-F1"
        ),
        "integrate_end_to_end_on_draft": (
            f"w16 INTEGRATOR ran full checks on DRAFT {F.DRAFT_SHA[:8]}... (USER_PACKAGE 37 files, byte-identical to frozen): "
            "check_user_package --show 37/37 PACKAGE OK (pycache_files=0); L2-M2 16/16; H4-F1 budget_v42 unit + 11,000-trial "
            "parity (0 diffs); prejob_v431 CALZXT_minus_CALZ_err + NaN guard + 10,200-draw parity (0 diffs); L1-N3 4/4; "
            "L1-N4 5/5 (0 sentinel calls); docs/nits 14/14; mandatory rehearsal_v42 --phase all ok:true (happy 60/60, "
            "10/10 certified, 0 false, 40/40 branches B01-B43 incl. B43 public submission_B mismatch, 38/38 package_all "
            "SIGMA chmod 000, stubenv PASS); guide CLI audit 95/95 valid (8/8 L2-M2 commands carry --public-file)"
        ),
        "freeze_checks": (
            "w16_campaign_v4_3_1/freeze/out/f3_freeze.json (all 77/77 pins and claims re-hashed AFTER allow-list pin, "
            "read-back, isolated analyst verify_inputs, referee Ctx42, budget_v42 H4-F1 + prejob_v431 smoke, "
            "check_user_package --show 37/37 PACKAGE OK, frozen reblind_v4x + derive_check public+psi+operator PASS, "
            "pinned leak scan 0 findings)"
        ),
        "independent_verification": (
            "PENDING on these frozen v4.3.1 bytes: full V-eval7 independent re-verification (H1-H8, naive-operator "
            "rehearsal, and 3-lens adversarial audit targeting Blocker 0 / Major 0); user confirmation of H-D1..H-D8a"
        ),
    }

    c["freeze"] = {
        "decision": "MILESTONE_H.md H-D8a (campaign v4.3.1); w16 PART freeze",
        "date": F.FREEZE_DATE,
        "from_draft": {"file": F.DRAFT_REL, "sha256": F.DRAFT_SHA, "created": draft_created},
        "changes_from_draft": None,
        "pins_rehashed": None,
        "allowlist": {"file": F.ALLOW_REL, "sha256": allow_sha},
        "job_b_seed": {
            "commitment_sha256": seedrec["commitment_sha256"],
            "location": F.SEED_FILE_SHOWN,
            "public_record": "w16_campaign_v4_3_1/freeze/out/f1_seed_commitment.json",
        },
        "theory_supplement": {"file": F.THEOREM_V431_REL, "sha256": theorem_sha},
        "note": (
            "the freeze changed only the fields listed in changes_from_draft; every USER_PACKAGE file (37 files), "
            "cap, shot count, rule, threshold, probe constant, and circuit pin is byte-identical to the verified DRAFT; "
            "pins_rehashed reflects the FINAL frozen pin table (77/77 pins including analyst_allowlist_v4_3_1.json)"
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

    # Zero stale DRAFT / pending tokens in active metadata
    assert c["campaign_version"] == "v4.3.1"
    assert c["revision"] == "v4.3.1"
    assert c["amendment"]["id"] == "v4.3.1"
    assert "DRAFT" not in c["title"]
    assert "DRAFT" not in c["pins_note"]
    assert "DRAFT" not in c["theory"]["v4_2_rule_note"]["scope"]
    assert "v4.3.1-DRAFT" not in json.dumps({k: v for k, v in c.items() if k != "freeze"})

    # Budget unchanged & valid + H4-F1 sanity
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

    # Quick H4-F1 check on frozen budget module
    ev_forged = BV.after(rc, "A", 500.0, 111.0)
    assert ev_forged == "SUBMITTED_CAP_ABOVE_REGISTERED", ev_forged
    ev_nan = BV.after(rc, "A", float("nan"), 50.0)
    assert ev_nan == "SUBMITTED_CAP_INVALID", ev_nan

    res["budget"] = dict(
        worst_cap_sum_s=cap_sum, worst_reserve_sum_s=res_sum, safety_s=b["safety_s"],
        limit_s=b["limit_s"], prejob_cap_s=b["caps"]["PRE"], prejob_counted_in_480=True,
        h4_f1_forged_cap_refused=True, h4_f1_nan_cap_refused=True,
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
        differs_from_v43=po["commitment_sha256"] != F.V43_COMMITMENT,
    )

    # H-D7, H-D8, and H-D8a flags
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
        prejob_v431_pinned=c["calibration_prejob"]["module_file"] == f"{F.PKG_REL}/protocol42/prejob_v431.py",
        pins_rehashed_matches_len=(c["freeze"]["pins_rehashed"]["n_pins"] == len(c["pins"]) == 77),
        out_of_model_caveats_present=bool(c.get("out_of_model_caveats")),
    )
    assert all(req.values()), req
    res["hd7_hd8_hd8a_blocks"] = req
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
    assert c["freeze"]["pins_rehashed"]["n_pins"] == len(c["pins"]) == 77
    res["read_back"] = dict(sha256=reg_sha, n_pins=len(c["pins"]), all_pins_ok=True, sha_file_ok=True)

    # Isolated analyst verify_inputs
    tmp = tempfile.mkdtemp(prefix="w16f_analyst_")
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
        "referee_v42_w16freeze",
        c["operator_chain"]["modules"]["referee_v42"]["sha256"],
    )
    ctx = RV.Ctx42(reg_path, reg_sha, F.R6, F.ab("w11_campaign_v4/analyst_view.json"))
    res["referee_ctx42"] = dict(
        loaded=True, dup_enabled=ctx.dup_enabled, rand_enabled=ctx.rand_enabled,
        export_required=ctx.export_required, rule_extras_loaded=ctx.RX is not None,
    )

    # prejob_v431 load & report/NaN quick smoke
    PJ = load_mod(
        c["calibration_prejob"]["module_file"],
        "prejob_v431_w16freeze",
        c["calibration_prejob"]["module_sha256"],
    )
    def _mk_pub(pid, cell, n=2048):
        raw_cells = bytes([cell]) * n
        return dict(
            id=pid, n=n, metadata_id_checked=True,
            cells_b64=base64.b64encode(raw_cells).decode("ascii"),
            cells_sha256=hashlib.sha256(raw_cells).hexdigest(),
        )
    dummy_shots = {
        "format": "r6-shots/1", "job": "PRE",
        "exporter_sha256": c["pins"]["w10_tools/operator/export_shots.py"],
        "pubs": [
            _mk_pub("KF0", 0),
            _mk_pub("CALZ", 0),
            _mk_pub("CALT", 85),
            _mk_pub("CALZXT", 0),
        ],
    }
    pj_ev = PJ.evaluate(dummy_shots, c, usage_s=10.0, remaining_after_s=float("nan"))
    assert "CALZXT_minus_CALZ_err" in pj_ev["report_only"] and pj_ev["verdict"] == "DO_NOT_START"
    assert pj_ev["reasons"] == ["P5_REMAINING_INVALID"], pj_ev["reasons"]
    pj_ok = PJ.evaluate(dummy_shots, c, usage_s=10.0, remaining_after_s=450.0)
    assert pj_ok["verdict"] == "START" and pj_ok["report_only"]["CALZXT_minus_CALZ_err"] == 0.0
    res["prejob_v431_smoke"] = dict(
        loaded=True, has_CALZXT_minus_CALZ_err=True, nan_remaining_refused=True, valid_start_ok=True,
    )

    # USER_PACKAGE/tools/check_user_package.py --show via r6env.sh + r6py on FROZEN campaign_v4_3_1.json
    px = tempfile.mkdtemp(prefix="w16f_pyc_")
    rb_tmp = tempfile.mkdtemp(prefix="w16f_reblind_")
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

        # Re-blind + derive_check on frozen campaign_v4_3_1.json (outside repo)
        inst_dir = os.path.join(rb_tmp, "inst")
        cmd_rb = (
            f"export PYTHONDONTWRITEBYTECODE=1 R6PKG={F.ab(F.PKG_REL)} R6_TAG=freeze_rb "
            f"PY={F.PY} R6_PYCACHE={px} && source $R6PKG/tools/r6env.sh && "
            f"r6py $PKG/secrets/reblind_v4x.py prepare --registration $REG --registration-sha256 {reg_sha} --out {inst_dir} && "
            f"r6py $PKG/secrets/derive_check.py --instance {inst_dir} --mode public --mode psi --mode operator"
        )
        r2 = subprocess.run(["/bin/zsh", "-c", cmd_rb], capture_output=True, text=True, timeout=180)
        assert r2.returncode == 0, r2.stdout + "\n" + r2.stderr
        assert "DERIVE CHECK (public+psi+operator): PASS" in r2.stdout
        assert len(os.listdir(px)) == 0
        res["frozen_reblind_and_derive_check"] = dict(exit=r2.returncode, ok=True, pycache_files=0)
    finally:
        shutil.rmtree(px, ignore_errors=True)
        shutil.rmtree(rb_tmp, ignore_errors=True)

    # Pinned leak scanner over all written files
    scan_dir = tempfile.mkdtemp(prefix="w16f_ls_")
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

    # Verify untouched immutable baselines
    assert F.sha256_file(F.ab(F.BASE_REL)) == F.BASE_SHA
    assert F.sha256_file(F.ab(F.THEOREM_V43_REL)) == F.THEOREM_V43_SHA
    assert F.sha256_file(F.ab(F.W13_PREJOB_REL)) == F.W13_PREJOB_SHA
    res["baselines_untouched"] = dict(
        w15_campaign_v4_3=True, w15_theorem_v4_3=True, w13_prejob_v41=True,
    )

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

    # Verify untouched THEOREM_v4_3.md, w13 prejob_v41.py, and fresh THEOREM_v4_3_1.md
    assert F.sha256_file(F.ab(F.THEOREM_V43_REL)) == F.THEOREM_V43_SHA
    assert F.sha256_file(F.ab(F.W13_PREJOB_REL)) == F.W13_PREJOB_SHA
    theorem_sha = F.sha256_file(F.ab(F.THEOREM_V431_REL))
    assert theorem_sha == F.THEOREM_V431_SHA

    seedrec = F.loadj(os.path.join(F.OUT, "f1_seed_commitment.json"))
    assert seedrec["opens_commitment"] and seedrec["outside_repository"]
    assert (
        seedrec["differs_from_v41_commitment"]
        and seedrec["differs_from_v42_commitment"]
        and seedrec["differs_from_v43_commitment"]
    )

    # 1. Rehash every DRAFT claim first
    rh_draft = rehash_claims(d)
    if rh_draft["stale"]:
        F.dumpj(rh_draft, os.path.join(F.OUT, "f3_rehash_draft_FAILED.json"))
        raise SystemExit(f"stale DRAFT claims: {rh_draft['stale'][:10]}")

    # 2. Build & write final allow-list FIRST so final rehash_claims(c) verifies all 77/77 pins (L1-M1 fix!)
    allow, allow_text, allow_sha = build_allowlist(base_allow, d)
    st_allow, _ = write_if_new(F.ALLOW_PATH, allow_text, revise)
    assert F.sha256_file(F.ALLOW_PATH) == allow_sha

    # 3. Build frozen registration and rehash ALL FINAL claims & 77 pins
    c, diffs = build(d, seedrec, allow_sha, theorem_sha)
    rh_final = rehash_claims(c)
    if rh_final["stale"]:
        F.dumpj(rh_final, os.path.join(F.OUT, "f3_rehash_final_FAILED.json"))
        raise SystemExit(f"stale FINAL claims: {rh_final['stale'][:10]}")
    assert rh_final["n_pins"] == len(c["pins"]) == 77, (rh_final["n_pins"], len(c["pins"]))
    assert rh_final["n_pkg_files"] == 37, rh_final["n_pkg_files"]

    c["freeze"]["pins_rehashed"] = dict(
        n_pins=rh_final["n_pins"], n_claims=rh_final["n_claims"], all_current=True,
        n_pkg_files=rh_final["n_pkg_files"], pkg_tree_digest=rh_final["pkg_tree_digest"],
        pkg_files_all_pinned=rh_final["pkg_files_all_pinned"],
    )

    BV = load_mod(
        c["operator_chain"]["modules"]["budget_v42"]["file"],
        "budget_v42_w16freeze",
        c["operator_chain"]["modules"]["budget_v42"]["sha256"],
    )
    PO = load_mod(F.PO_REL, "pub_order_v41_w16freeze3", c["job_b_pub_order"]["module_sha256"])
    pre = checks_before(d, c, diffs, BV, PO, F.SEED_FILE)

    # 4. Write frozen registration, sha256, and revisions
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
            revision="v4.3.1",
            amendment_revision=1,
            date=F.FREEZE_DATE,
            reason=(
                "Decision H-D8a (MILESTONE_H.md; closes every V-eval6 AUDIT Major/Nit, H4-F1, and REHEARSE Nit "
                "without relaxing any criterion): (1) L2-M2 downloaded public submission_B.json required & SHA-256 "
                "verified outside $WS/$INST in s4g_referee (refetch --job B, final) and s4p_order (verify, open) "
                "+ rehearsal branch B43 (40/40); (2) H4-F1 direct post-hoc defense-in-depth in protocol42/budget_v42.py "
                "(reject non-finite/bool/negative submitted_cap and submitted_cap > registered_cap, clamp U2 threshold "
                "to min(submitted_cap, registered_cap) + tol); (3) protocol42/prejob_v431.py fixing L82 "
                "CALZXT_minus_CALZ_err key and adding finite remaining_after_s / usage_s guards; (4) L1-N3 same-attempt "
                "burn refusal in hwlib.submit_job and L1-N4 keeping SIGMA closed in referee_v42.unseal on INVALID/C1/F13 "
                "Job B; (5) THEOREM_v4_3_1.md + 37-file USER_PACKAGE docs/guide/R9/provenance fixes + 77/77 post-allowlist "
                "pin re-hash (L1-M1..M4, L2-M1, L3-M1..M3, L1-N1..N5, L2-N1..N5, L3-N1). Fresh canonical Job B order seed. "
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

    # 5. Read-back & post-freeze verification
    written = [
        F.REG_PATH, F.ALLOW_PATH, F.REV_PATH, F.SHA_PATH,
        F.ab(F.THEOREM_V431_REL), os.path.join(F.OUT, "f1_seed_commitment.json"),
    ]
    post = checks_after(F.REG_PATH, sha, F.ALLOW_PATH, allow_sha, allow, written)

    out = dict(
        format="w16-freeze-f3/1",
        registration=F.REG_REL,
        sha256=sha,
        status=dict(allowlist=st_allow, registration=st_reg),
        allowlist=F.ALLOW_REL,
        allowlist_sha256=allow_sha,
        n_pins=len(c["pins"]),
        n_user_package_files=rh_final["n_pkg_files"],
        user_package_tree_digest=rh_final["pkg_tree_digest"],
        theorem_file=F.THEOREM_V431_REL,
        theorem_sha256=theorem_sha,
        theorem_v43_untouched=True,
        rehash_draft=rh_draft,
        rehash_final=rh_final,
        before=pre,
        after=post,
        revisions=[dict(old=r_.get("old_sha256", "")[:12], new=r_["new_sha256"][:12], rev=r_.get("revision")) for r_ in revs],
        sec=round(time.time() - t0, 1),
    )
    F.dumpj(out, os.path.join(F.OUT, "f3_freeze.json"))
    print(json.dumps({
        "registration_status": st_reg,
        "campaign_v4_3_1_sha256": sha,
        "allowlist_sha256": allow_sha,
        "theorem_v4_3_1_sha256": theorem_sha,
        "n_pins": len(c["pins"]),
        "pins_rehashed_n_pins": c["freeze"]["pins_rehashed"]["n_pins"],
        "n_pkg_files": rh_final["n_pkg_files"],
        "budget_worst_cap_s": pre["budget"]["worst_cap_sum_s"],
        "check_user_package_frozen": post["check_user_package_frozen"],
        "frozen_reblind_and_derive_check": post["frozen_reblind_and_derive_check"],
        "leakscan_written": post["leakscan_written"],
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
