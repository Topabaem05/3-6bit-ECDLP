"""f3_freeze.py -- w14 / PART freeze: FREEZE campaign v4.2 from the integrated DRAFT (decision H-D7).

Simulation only: nothing is submitted to IBM, no credentials, no IBM account call, no git.
Inputs (all sha256-checked; never modified):
  w14_campaign_v4_2/integrate/campaign_v4_2_DRAFT.json (revision 2, 4c30b57e...)    the integrated DRAFT
  every file the DRAFT pins or names with a sha256 (re-hashed here: pins, design screens, fragments, modules, theory,
  documents, fix files, pre-job circuits, the chain package tree digest)
  w13_campaign_v4_1/campaign_v4_1.json (ef50bd3b...) + its revision log + its analyst allow-list (cdfc457e...)
  w14_campaign_v4_2/theory/THEOREM_v4_2.md (re-hashed: theory.supplement)
  freeze/out/f1_seed_commitment.json + the sealed seed file OUTSIDE the repository (new Job B order commitment)
Writes (w14_campaign_v4_2/):
  analyst_allowlist_v4_2.json   final analyst allow-list (fixed members = v4.1's, sha256 unchanged; C3 rule; v4.2 notes)
  campaign_v4_2.json            the registration
  campaign_v4_2.sha256          sha256 of campaign_v4_2.json (publish before any data)
  campaign_v4_2_revisions.json  revision log (v4.1 history entry + v4.1 ef50bd3b -> v4.2, reason H-D7)
  freeze/out/f3_freeze.json     check record (no IDs, no keys, no seed)
What the freeze changes relative to the DRAFT (checked: any other difference refuses): identity fields (format,
revision, notes, title, status, created, producer), the analyst allow-list (file, sha256, note, pin), the Job B order
commitment (fresh seed, f1_seed.py) and its texts, design screens (+ the integrate records and the freeze inputs),
theory.supplement (re-hash + review state), draft_revision -> freeze block, verification_pending -> verification block.
Refuses to overwrite a frozen file with different content unless --revise "<reason>" (appended to the revision log).
Run: /Users/topamini/code/양자연구/.venv/bin/python -I -B f3_freeze.py [--revise "reason"]
"""
import copy
import importlib.util
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import flib as F  # noqa: E402

HEX64 = re.compile(r"\b[0-9a-f]{64}\b")
INTEG_SCREENS = ["i0_compare.json", "i1_build.json", "i2_fixes.json", "i3_discovery_run.json",
                 "i3_honest_K-median.json", "i3_honest_K-layered.json", "i3_honest_K-median-x1.5.json", "i3_suite.json",
                 "i4_constants.json", "i5_guide_numbers.json", "i6_leakscan.json", "i6_sigma_enum.json",
                 "i8_sigma_leak.json"]
ALLOWED_CHANGES = {
    ("format",), ("revision",), ("revision_note",), ("title",), ("status",), ("created",), ("producer",),
    ("analyst", "allowlist_file"), ("analyst", "allowlist_sha256"), ("analyst", "allowlist_note"),
    ("job_b_pub_order", "commitment_sha256"), ("job_b_pub_order", "commitment_status"),
    ("job_b_pub_order", "seed_location"), ("job_b_pub_order", "reblinded_instance"),
    ("pins",), ("design_screens",), ("design_screens_note",), ("pins_note",),
    ("theory", "supplement", "pinned_at"), ("theory", "supplement", "review_state"),
    ("draft_revision",), ("verification_pending",), ("verification",), ("freeze",)}


# ============================================================================================ helpers
def read_checked(rel_path, sha):
    raw = open(F.ab(rel_path), "rb").read()
    if F.sha256_bytes(raw) != sha:
        raise SystemExit(f"{rel_path} changed (sha256 {F.sha256_bytes(raw)} != {sha})")
    return json.loads(raw.decode("utf-8"))


def load_mod(rel_path, name, sha):
    path = F.ab(rel_path)
    with open(path, "rb") as fh:
        raw = fh.read()
    if F.sha256_bytes(raw) != sha:
        raise SystemExit(f"{rel_path}: sha256 differs from its pin")
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    exec(compile(raw, path, "exec"), mod.__dict__)
    return mod


def write_if_new(path, text, revise):
    if os.path.exists(path):
        with open(path, encoding="utf-8") as fh:
            old = fh.read()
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
    """Differences between two JSON values as tuples of keys (lists compared whole)."""
    if isinstance(a, dict) and isinstance(b, dict):
        out = []
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                out.append(pre + (k,))
            else:
                out += jpaths(a[k], b[k], pre + (k,))
        return out
    return [] if a == b else [pre]


def chain_files():
    root = F.ab(F.CHAIN_REL)
    out = []
    for sub in ("guide", "protocol42", "secrets"):
        for dp, dn, fs in os.walk(os.path.join(root, sub)):
            dn[:] = sorted(d for d in dn if d != "__pycache__")
            for f in sorted(fs):
                if f.endswith(".pyc"):
                    continue
                out.append(os.path.relpath(os.path.join(dp, f), F.R6))
    return sorted(out)


# ============================================================================================ re-hash every claim
def rehash_claims(d):
    """Every file / sha256 claim of the DRAFT re-hashed against the current file.  Returns a record; also classifies
    every 64-hex value of the DRAFT so that nothing is left unexplained."""
    pins = d["pins"]
    checked = {}            # json path -> dict(file, ok)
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
    for blk, pairs in (("kf_g", ("module", "wrapper")), ("job_b_pub_order", ("module", "operator_module")),
                       ("calibration_prejob", ("module",)), ("reblind_derivation", ("rule", "tool", "check"))):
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
    files = chain_files()
    dig = F.sha256_bytes("".join(f"{r}:{F.sha256_file(F.ab(r))}\n" for r in files).encode())
    pt = d["hardware_package"]["package_tree"]
    checked[("hardware_package", "package_tree")] = dict(file=pt["root"], ok=dig == pt["digest"] and
                                                         len(files) == pt["n_files"], n_files=len(files))
    if not checked[("hardware_package", "package_tree")]["ok"]:
        stale.append(("hardware_package", "package_tree"))
    unpinned_chain = [r for r in files if pins.get(r) != F.sha256_file(F.ab(r))]
    if unpinned_chain:
        stale.append(("chain files not pinned", len(unpinned_chain)))
    th = d["theory"]
    chk(("theory", "document"), th["document"], th["document_sha256"])
    chk(("theory", "base_document"), th["base_document"], th["base_document_sha256"])
    chk(("theory", "v_proof2"), th["v_proof2"]["file"], th["v_proof2"]["sha256"])
    chk(("theory", "supplement"), th["supplement"]["file"], th["supplement"]["sha256"])
    rn = th["v4_2_rule_note"]
    chk(("theory", "v4_2_rule_note", "note"), by_pin("RULE_V42_NOTE.md", rn["note_sha256"]), rn["note_sha256"])
    chk(("theory", "v4_2_rule_note", "theory_supplement"), rn["theory_supplement"]["file"],
        rn["theory_supplement"]["sha256"])
    for k, v in d["fragments"].items():
        chk(("fragments", k), v["file"], v["sha256"])
    m = re.search(r"sha256 ([0-9a-f]{64})", d["fragments"]["rule"]["note"])
    chk(("fragments", "rule", "note: original rule fragment"), "w14_campaign_v4_2/rule/campaign_v4_2_rule_fragment.json",
        m.group(1))
    for k in ("duplicate_key_block", "randomisation_statistic"):
        chk((k, "code"), d[k]["code"].split(":")[0].strip(), d[k]["module_sha256"])
    oc = d["operator_chain"]
    for k, v in oc["modules"].items():
        chk(("operator_chain", "modules", k), v["file"], v["sha256"])
    pc = oc["settings"]["probe_circuits"]
    chk(("operator_chain", "settings", "probe_circuits"), pc["dir"] + "/" + pc["manifest"], pc["manifest_sha256"])
    for relp, s in oc["documents"].items():
        chk(("operator_chain", "documents", relp), F.CHAIN_REL + "/" + relp, s)
    # every 64-hex value of the DRAFT: a verified file claim, or a named non-file digest
    verified = set()
    for pk, r in checked.items():
        if r.get("ok") and r.get("file") and os.path.isfile(F.ab(r["file"])):
            verified.add(F.sha256_file(F.ab(r["file"])))
    verified.add(dig)
    # the canonical rule digest is recomputed with the pinned rule module from the pinned pre-registration
    RS = load_mod("w10_tools/analyst/rule_s_v3.py", "rule_s_v3_w14freeze", pins["w10_tools/analyst/rule_s_v3.py"])
    prereg = json.loads(open(F.ab("w10_tools/analyst/prereg_rule_s_v3.json"), "rb").read())
    canon = RS.canonical_sha256(prereg["rule"])
    checked[("rule", "rule_canonical_sha256 (recomputed)")] = dict(file=None, ok=canon == d["rule"]["rule_canonical_sha256"]
                                                                   == prereg["rule_canonical_sha256"])
    if not checked[("rule", "rule_canonical_sha256 (recomputed)")]["ok"]:
        stale.append(("rule", "rule_canonical_sha256"))
    non_file = {d["rule"]["rule_canonical_sha256"]: "rule.rule_canonical_sha256 (recomputed: canonical_sha256 of the "
                                                    "pinned pre-registration's rule with the pinned rule module)",
                d["job_b_pub_order"]["registered_ids_sha256"]: "job_b_pub_order.registered_ids_sha256 (recomputed)",
                d["job_b_pub_order"]["commitment_sha256"]: "job_b_pub_order.commitment_sha256 (v4.1 commitment; "
                                                           "REPLACED at the freeze)"}
    allhex = set(HEX64.findall(json.dumps(d)))
    unexplained = sorted(h for h in allhex if h not in verified and h not in non_file)
    return dict(n_claims=len(checked), n_pins=len(pins), stale=[list(map(str, s)) for s in stale],
                n_hex_values=len(allhex), n_verified_file_hashes=len(allhex & verified),
                non_file_digests=sorted(non_file.values()), unexplained_hex=unexplained,
                n_chain_files=len(files), chain_files_all_pinned=not unpinned_chain,
                checked_paths=sorted("/".join(map(str, k)) for k in checked))


# ============================================================================================ build
def build_allowlist(base_allow, d):
    pins = d["pins"]
    for m in base_allow["fixed_members"]:
        src = m["source"].split()[0]
        if F.sha256_file(F.ab(src)) != m["sha256"] or pins.get(src) != m["sha256"]:
            raise SystemExit(f"allow-list member {m['file']} differs from its source or pin")
    allow = dict(
        title="R6 campaign v4.2 analyst allow-list (w14 PART freeze; fixed members = v4.1's, sha256 unchanged)",
        rule=("The analyst receives ONLY these files, copied into an EMPTY directory, and runs analyst_v41.py "
              "(analyze_v41: the pinned rev-1 analyst.analyze() unchanged + KF-G on the KF tables) with python -I -B "
              "(standard library + numpy).  No sealed map, no seal secret, no circuit file, no operator manifest, no "
              "noise model, no law file, no pre-job file, no submission record, no IBM account, no other repository "
              "or workspace file."),
        directory_check_C3=(
            "V-eval4 condition C3 (chain R guide/ref/s4f_analyst.py c3_check, before AND after the run): the directory "
            "holds exactly the fixed members below (regular files, sha256 equal to this list), the registration file "
            "(sha256 = the registration's) and shots_<job>.json (sha256 = the published value); no symlink, no "
            "subdirectory, no __pycache__, no .pyc / .pyo anywhere; after the run only out/ with decode_<job>.json "
            "and kfg_<job>.json may be added.  Any other entry -> REFUSED (no analysis, no commitment)."),
        fixed_members=copy.deepcopy(base_allow["fixed_members"]),
        per_campaign_members=[
            dict(file="the registration",
                 sha256=("hardware: public/campaign_reblinded.json of the user's re-blinded instance (sha256 published "
                         "and read back before s0_preflight); a rehearsal on the canonical registration: "
                         "campaign_v4_2.json (sha256 in w14_campaign_v4_2/campaign_v4_2.sha256)")),
            dict(file="shots_A.json", sha256="per-PUB cells_sha256 inside; file sha256 published by the operator before "
                                             "the analyst step and re-checked by the referee's re-fetch (export fidelity)"),
            dict(file="shots_B.json", sha256="exported in the REGISTERED order after the operator re-ordered the results "
                                             "by circuit-metadata ID; file sha256 published as for shots_A.json")],
        reblinded_instance=("a re-blinded instance (reblind_derivation) changes ONLY the analyst_view.json member (its "
                            "sha256, and source 'INSTANCE:public/analyst_view.json'); derive_check.py --mode public "
                            "proves that no other member and no other field changed"),
        outputs=base_allow["outputs"],
        runtime=base_allow["runtime"],
        provenance=dict(base_file=F.BASE_ALLOW_REL, base_sha256=F.BASE_ALLOW_SHA,
                        change=("title, rule text, C3 directory rule, per_campaign_members (v4.2 registration or the "
                                "derived registration of a re-blinded instance), reblinded_instance note; fixed_members "
                                "byte-identical in content (file, source, sha256, kind)")))
    assert [m["sha256"] for m in allow["fixed_members"]] == [m["sha256"] for m in base_allow["fixed_members"]]
    text = json.dumps(allow, indent=1, ensure_ascii=False) + "\n"
    return allow, text, F.sha256_bytes(text.encode("utf-8"))


def build(d, seedrec, allow_sha, theorem_sha):
    c = copy.deepcopy(d)
    draft_created = c["created"]
    c["format"] = "r6-campaign-v4.2/1"
    c["revision"] = "v4.2"
    c["amendment_revision"] = 0
    c.pop("draft_revision")
    c["revision_note"] = (
        f"v4.2 ({F.FREEZE_DATE}, simulation only, no target data exist): amendment of campaign v4.1 (sha256 "
        f"{F.BASE_SHA}) by decision H-D7 items 1-5 (MILESTONE_H.md), frozen by w14 PART freeze from the w14 PART "
        f"integrate DRAFT revision {F.DRAFT_REVISION} (sha256 {F.DRAFT_SHA}; block 'freeze').  H-D6 item 5 is included "
        "through theory.supplement (THEOREM_v4_2.md).  Frame consistency F-C is not adopted.  See "
        "campaign_v4_2_revisions.json.")
    c["title"] = d["title"].replace("R6 campaign v4.2 DRAFT:", "R6 campaign v4.2:")
    assert "DRAFT" not in c["title"]
    c["status"] = (
        "FROZEN before any target data.  Simulation only: nothing was submitted to IBM.  All noise and billing numbers "
        "are assumptions (SPEC sections 6 and 8, R5 model, kf_gap/physics).  Hardware runs use ONLY a re-blinded "
        "instance that the user derives from this registration right before the run (reblind_derivation; the instance "
        "replaces the Job B order seed and commitment below).  Not yet done on these frozen bytes: an independent "
        "re-verification of H3, H4, H5 and H8 with a code comparison, and a Fable 5.2 Max re-review of the revised "
        "THEOREM_v4_2 (theory.supplement.review_state).  Decisions H-D1..H-D7 are auto-approved; the user's "
        "confirmation is pending.  Every producer, verifier and judge is the same model (Claude) in separate "
        "sessions; no person reviewed it.  Benchmark, not cryptanalysis.")
    c["created"] = F.FREEZE_DATE
    c["producer"] = "R6 / w14 PART freeze (w14_campaign_v4_2/freeze/f3_freeze.py) from the w14 PART integrate DRAFT"
    # ---------------------------------------------------------------- analyst allow-list (final)
    c["analyst"]["allowlist_file"] = F.ALLOW_NAME
    c["analyst"]["allowlist_sha256"] = allow_sha
    c["analyst"]["allowlist_note"] = (
        f"{F.ALLOW_REL} (final v4.2 allow-list, w14 PART freeze): fixed members = v4.1's ({F.BASE_ALLOW_REL}, "
        "cdfc457e...) with the same sha256; adds the V-eval4 C3 directory rule and the v4.2 per-campaign members; "
        "module_sha256 (analyst.py), analyst_view_sha256 and entry_point_sha256 unchanged")
    c["pins"][F.ALLOW_REL] = allow_sha
    c["pins"] = dict(sorted(c["pins"].items()))
    c["pins_note"] = d["pins_note"] + (
        "; the active analyst allow-list is analyst.allowlist_file / allowlist_sha256 (v4.2, pinned at the freeze); "
        "the v4 rev-1 and v4.1 allow-lists stay pinned as history only")
    # ---------------------------------------------------------------- Job B order (fresh canonical seed)
    po = c["job_b_pub_order"]
    po["commitment_sha256"] = seedrec["commitment_sha256"]
    po["commitment_status"] = (
        f"FROZEN: drawn at the v4.2 freeze ({F.FREEZE_DATE}; w14_campaign_v4_2/freeze/f1_seed.py, pinned "
        "pub_order_v41.new_seed, OS CSPRNG) for the registered (canonical) Job B ID list into a sealed file OUTSIDE the "
        "repository (block 'pub_order': {seed, commitment_sha256}); the v4.1 commitment (77e48611...) is NOT reused")
    po["seed_location"] = (
        f"sealed file {F.SEED_FILE_SHOWN} on the freezing machine (referee only; mode 0600 in 0700 directories).  It "
        "serves the canonical registration only (a rehearsal with --seed-file); a hardware run never uses it")
    po["reblinded_instance"] = (
        "every hardware run uses a re-blinded instance (reblind_derivation) that the USER derives right before the "
        "run: it replaces the Job B IDs and draws its own order seed (PSI seal, outside the repository) and commitment "
        "(reblinding.job_b_pub_order_commitment_sha256 = job_b_pub_order.commitment_sha256 of the derived "
        "registration); the commitment above is the canonical ID list's and is never opened for a derived ID list")
    # ---------------------------------------------------------------- design screens (+ integrate records, freeze inputs)
    ds = dict(c["design_screens"])
    for f in INTEG_SCREENS:
        ds[f"{F.INTEG_REL}/out/{f}"] = F.sha256_file(F.ab(f"{F.INTEG_REL}/out/{f}"))
    ds[f"{F.INTEG_REL}/results.json"] = F.sha256_file(F.ab(f"{F.INTEG_REL}/results.json"))
    for f in ("f0_snapshot_before.json", "f1_seed_commitment.json"):
        ds[f"w14_campaign_v4_2/freeze/out/{f}"] = F.sha256_file(os.path.join(F.OUT, f))
    c["design_screens"] = dict(sorted(ds.items()))
    c["design_screens_note"] = d["design_screens_note"] + (
        "; v4.2 (no target data exist): PART caps c1/c2, PART chain check42 t1/t2, PART rule r1/r2 and the integrate "
        "revisions r1_selftest_v2 / r3_jdup, the integrate end-to-end records on the DRAFT (i3 honest 15/15, suite "
        "82/82, discovery run 78/82), constants i4, guide numbers i5, leak scan i6, sigma enumeration i6 / i8, "
        "protected-tree compare i0, integrate/results.json; freeze f0 snapshot and f1 seed commitment")
    # ---------------------------------------------------------------- theory supplement (re-hashed)
    sup = c["theory"]["supplement"]
    assert sup["file"] == F.THEOREM_REL
    sup["sha256"] = theorem_sha
    sup["pinned_at"] = (
        f"re-hashed at the freeze ({F.FREEZE_DATE}): {theorem_sha} "
        + ("= the DRAFT's pin" if theorem_sha == F.THEOREM_DRAFT_SHA else "(CHANGED since the DRAFT)")
        + "; any later edit needs a revision of this registration before any data")
    sup["review_state"] = (
        "the revised edition pinned here has NOT had a Fable 5.2 Max re-review (its section 0.1); w14 integrate "
        "RESULTS.md section 7 lists passages that still describe the pre-fix code (one seal instead of PSI / SIGMA, no "
        "INT-E check, the ValueError path, the reblind v1 tool hashes); the registered blocks and pinned code are the "
        "fixed state; the bounds 9e-7 per key, 9e-6 per campaign and 2/10! are not affected")
    # ---------------------------------------------------------------- verification + freeze provenance
    c.pop("verification_pending")
    c["verification"] = {
        "integrate_end_to_end_on_draft": (
            "w14 PART integrate ran the Korean guide end to end on the DRAFT 4c30b57e... (stub IBM runtime, Aer, exact "
            "dmsim laws): honest 15/15 success with 0 false certifications reported (K-median, K-layered, x1.5); "
            "failure branches and tamper cases 82/82, 797/797 steps; sigma enumeration 0 recoverable on 7 run "
            "instances; pinned leak scan 0 findings (design_screens integrate/out/*)"),
        "freeze_checks": (
            "w14_campaign_v4_2/freeze/out/: f3_freeze.json (every pin and file claim re-hashed, read back), f4_* (the "
            "guide end to end on THIS frozen registration), f5_* (pinned leak scan and sigma enumeration over the "
            "public / analyst files); written after the freeze and therefore not pinned here"),
        "independent_verification": (
            "PENDING: an independent re-verification of H3, H4, H5 and H8 with a code comparison on these frozen files "
            "by a separate verifier session; a Fable 5.2 Max re-review of the revised THEOREM_v4_2; the user's "
            "confirmation of H-D1..H-D7")}
    c["freeze"] = {
        "decision": "MILESTONE_H.md H-D7 (campaign v4.2); w14 PART freeze",
        "date": F.FREEZE_DATE,
        "from_draft": {"file": F.DRAFT_REL, "sha256": F.DRAFT_SHA, "draft_revision": F.DRAFT_REVISION,
                       "created": draft_created},
        "changes_from_draft": None,       # filled below (JSON paths)
        "pins_rehashed": None,
        "allowlist": {"file": F.ALLOW_REL, "sha256": allow_sha},
        "job_b_seed": {"commitment_sha256": seedrec["commitment_sha256"], "location": F.SEED_FILE_SHOWN,
                       "public_record": "w14_campaign_v4_2/freeze/out/f1_seed_commitment.json"},
        "theory_supplement_sha256": theorem_sha,
        "note": ("the freeze changed only the fields listed in changes_from_draft; every other value (caps, shots, "
                 "roles, rules, thresholds, pins of decision-path and chain files, text) is the DRAFT's")}
    diffs = [p for p in jpaths(d, c) if p[:1] != ("freeze",)]
    c["freeze"]["changes_from_draft"] = sorted(".".join(map(str, p)) for p in diffs)
    return c, diffs


# ============================================================================================ checks
def checks_before(d, c, diffs, BV, PO, seed_file):
    res = {}
    bad = [p for p in diffs if not any(p[:len(a)] == a for a in ALLOWED_CHANGES)]
    assert not bad, f"unexpected changes: {bad}"
    added_pins = sorted(set(c["pins"]) - set(d["pins"]))
    assert added_pins == [F.ALLOW_REL] and all(c["pins"][k] == v for k, v in d["pins"].items())
    added_ds = sorted(set(c["design_screens"]) - set(d["design_screens"]))
    assert all(c["design_screens"][k] == v for k, v in d["design_screens"].items())
    res["changes_from_draft"] = dict(n=len(diffs), paths=c["freeze"]["changes_from_draft"], added_pins=added_pins,
                                     n_added_design_screens=len(added_ds))
    # budget: unchanged block, pinned budget_v42 gives the same rules; independent sums
    assert c["budget"] == d["budget"] and c["jobs"] == d["jobs"] and c["paths"] == d["paths"]
    rc, rd = BV.rules(c), BV.rules(d)
    assert json.dumps(rc, sort_keys=True, default=str) == json.dumps(rd, sort_keys=True, default=str)
    b = c["budget"]
    worst = ["P1", "P1b", "P2", "PRE", "A", "B"]
    cap_sum = sum(b["caps"][j] for j in worst)
    res_sum = sum(b["reserves"][j] for j in worst)
    assert cap_sum <= b["limit_s"] and res_sum + b["safety_s"] <= b["limit_s"]
    assert cap_sum == b["paths"]["worst_cap_sum_s"] and res_sum == b["paths"]["worst_reserve_sum_s"]
    assert {j["name"]: j["max_execution_time_s"] for j in c["jobs"]} == {"A": b["caps"]["A"], "B": b["caps"]["B"]}
    assert c["calibration_prejob"]["budget"]["cap_s"] == b["caps"]["PRE"] == 35
    assert c["calibration_prejob"]["outside_campaign"] is False and b["jobs"]["PRE"]["counted_in_480"] is True
    assert b["allowance_window_days"] == 28
    res["budget"] = dict(mode=rc["mode"], caps={k: v["cap_s"] for k, v in rc["jobs"].items()}, capB_min=rc["capB_min"],
                         tol=rc["tol"], worst_path=worst, worst_cap_sum_s=cap_sum, worst_reserve_sum_s=res_sum,
                         safety_s=b["safety_s"], limit_s=b["limit_s"], prejob_cap_s=b["caps"]["PRE"],
                         prejob_counted_in_480=True, same_as_draft=True)
    # KF-G constants, ID order, KAT key set
    kg = c["kf_g"]
    assert abs(kg["threshold_log_E"] - math.log(1.0 / kg["alpha_KF"])) < 1e-12 and kg["blocking_only"]
    for j in c["jobs"]:
        for role in ("target", "kat"):
            ids = [p["id"] for p in j["pubs"] if p["role"] == role]
            assert ids == sorted(ids), (j["name"], role)
    assert c["kat_key_set"] == sorted(c["kat_key_set"])
    res["id_order"] = "IDs sorted inside every role block; kat_key_set sorted; no per-ID hash added"
    # Job B order: the new commitment opens with the sealed seed (boolean only); the ID-list digest recomputed
    po = c["job_b_pub_order"]
    reg = [p["id"] for j in c["jobs"] if j["name"] == po["job"] for p in j["pubs"]]
    assert PO.ids_digest(reg) == po["registered_ids_sha256"]
    seal = F.loadj(seed_file)["pub_order"]
    opens = PO.commitment(seal["seed"], reg) == po["commitment_sha256"]
    del seal
    assert opens
    res["job_b_order"] = dict(commitment_sha256=po["commitment_sha256"], opens_with_sealed_seed=True,
                              ids_digest_recomputed=True, v41_commitment_reused=False)
    # blocks that H-D7 requires are present and enabled
    req = dict(dup=c["duplicate_key_block"]["enabled"], rand=c["randomisation_statistic"]["enabled"],
               export_fidelity=c["operator_chain"]["export_fidelity"]["required"],
               run_files_pinned=c["operator_chain"]["run_files_pinned"],
               reblind_mandatory=c["reblind_derivation"]["mandatory_for_hardware"],
               item5_not_pending=c["theory"]["item_5"]["pending"] is False,
               alignment_required_empty=c["hardware_package"]["alignment_required"] == [])
    assert all(req.values()), req
    res["h_d7_blocks"] = req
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
    res["read_back"] = dict(sha256=reg_sha, n_pins=len(c["pins"]), all_pins_equal_current_files=True,
                            allowlist_pin_ok=True, sha_file_ok=True)
    # analyst: rev-1 verify_inputs from an ISOLATED copy of the allow-list members (+ the frozen registration)
    tmp = tempfile.mkdtemp(prefix="w14f_analyst_")
    try:
        for m in allow["fixed_members"]:
            dst = os.path.join(tmp, m["file"])
            shutil.copyfile(F.ab(m["source"].split()[0]), dst)
            assert F.sha256_file(dst) == m["sha256"], m["file"]
        shutil.copyfile(reg_path, os.path.join(tmp, F.REG_NAME))
        code = ("import json,sys,importlib.util,os,hashlib\n"
                "d=sys.argv[1]\n"
                "sp=importlib.util.spec_from_file_location('an',os.path.join(d,'analyst.py'))\n"
                "AN=importlib.util.module_from_spec(sp);sp.loader.exec_module(AN)\n"
                f"ctx=AN.verify_inputs(os.path.join(d,'analyst_view.json'),os.path.join(d,'{F.REG_NAME}'),"
                "os.path.join(d,'prereg_rule_s_v3.json'),None,sys.argv[2])\n"
                "c=ctx['campaign']\n"
                "w=hashlib.sha256(open(os.path.join(d,'analyst_v41.py'),'rb').read()).hexdigest()\n"
                "k=hashlib.sha256(open(os.path.join(d,'kfg_v41.py'),'rb').read()).hexdigest()\n"
                "print(json.dumps(dict(roles=len(ctx['roles']),jobs=sorted(ctx['jobs']),"
                "wrapper_pinned=w==c['kf_g']['wrapper_sha256'],kfg_pinned=k==c['kf_g']['module_sha256'])))\n")
        r = subprocess.run([F.PY, "-I", "-B", "-c", code, tmp, reg_sha], capture_output=True, text=True, cwd=tmp,
                           timeout=600)
        assert r.returncode == 0, r.stderr[-2000:]
        res["analyst_isolated_verify_inputs"] = json.loads(r.stdout.strip().splitlines()[-1])
        assert res["analyst_isolated_verify_inputs"]["wrapper_pinned"] and \
            res["analyst_isolated_verify_inputs"]["kfg_pinned"]
        leftovers = [x for dp, dn, fs in os.walk(tmp) for x in dn + fs if x == "__pycache__" or x.endswith(".pyc")]
        res["analyst_isolated_no_bytecode"] = not leftovers
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    # referee: the pinned v4.2 wrapper loads its pinned modules (referee_v41 -> referee_v4 -> referee.py, analyst, rule
    # extras) from this registration
    RV = load_mod(c["operator_chain"]["modules"]["referee_v42"]["file"], "referee_v42_w14freeze",
                  c["operator_chain"]["modules"]["referee_v42"]["sha256"])
    ctx = RV.Ctx42(reg_path, reg_sha, F.R6, F.ab("w11_campaign_v4/analyst_view.json"))
    res["referee_ctx42"] = dict(loaded=True, dup_enabled=ctx.dup_enabled, rand_enabled=ctx.rand_enabled,
                                export_required=ctx.export_required, rule_extras_loaded=ctx.RX is not None,
                                referee_v41_loaded=ctx.ctx41 is not None)
    # pinned leak scanner over the written files (full scan: f5_leak.py)
    scan_json = os.path.join(tempfile.mkdtemp(prefix="w14f_ls_"), "ls.json")
    r = subprocess.run([F.PY, "-I", "-B", F.ab(F.LEAKSCAN_REL), "--sealed", F.ab(F.SEALED_KEYS_REL),
                        "--rel-to", F.R6, "--json", scan_json] + written, capture_output=True, text=True, timeout=900)
    rep = F.loadj(scan_json) if os.path.exists(scan_json) else {}
    shutil.rmtree(os.path.dirname(scan_json), ignore_errors=True)
    res["leakscan_written"] = dict(exit=r.returncode, n_findings=rep.get("n_findings"),
                                   files=[F.rel(p) for p in written])
    assert r.returncode == 0 and not rep.get("n_findings"), r.stdout[-2000:] + r.stderr[-2000:]
    return res


# ============================================================================================ main
def main():
    revise = sys.argv[sys.argv.index("--revise") + 1] if "--revise" in sys.argv else None
    t0 = time.time()
    d = read_checked(F.DRAFT_REL, F.DRAFT_SHA)
    assert d.get("draft_revision") == F.DRAFT_REVISION and d["base_registration"]["sha256"] == F.BASE_SHA
    read_checked(F.BASE_REL, F.BASE_SHA)
    base_allow = read_checked(F.BASE_ALLOW_REL, F.BASE_ALLOW_SHA)
    base_revs_raw = open(F.ab(F.BASE_REVS_REL), "rb").read()
    base_revs = json.loads(base_revs_raw)
    assert base_revs[-1]["new_sha256"] == F.BASE_SHA
    theorem_sha = F.sha256_file(F.ab(F.THEOREM_REL))
    seedrec = F.loadj(os.path.join(F.OUT, "f1_seed_commitment.json"))
    assert seedrec["opens_commitment"] and seedrec["outside_repository"] and seedrec["differs_from_v41_commitment"]
    # 1. every claim of the DRAFT re-hashed (refuse on any stale value)
    rh = rehash_claims(d)
    if rh["stale"] or rh["unexplained_hex"]:
        F.dumpj(rh, os.path.join(F.OUT, "f3_rehash_FAILED.json"))
        raise SystemExit(f"stale claims {rh['stale'][:5]} / unexplained hex {len(rh['unexplained_hex'])}")
    # 2. build
    allow, allow_text, allow_sha = build_allowlist(base_allow, d)
    c, diffs = build(d, seedrec, allow_sha, theorem_sha)
    c["freeze"]["pins_rehashed"] = dict(n_pins=rh["n_pins"], n_claims=rh["n_claims"], all_current=True,
                                        n_hex_values=rh["n_hex_values"], unexplained_hex=0,
                                        chain_files_all_pinned=rh["chain_files_all_pinned"])
    BV = load_mod(c["operator_chain"]["modules"]["budget_v42"]["file"], "budget_v42_w14freeze",
                  c["operator_chain"]["modules"]["budget_v42"]["sha256"])
    PO = load_mod(F.PO_REL, "pub_order_v41_w14freeze3", c["job_b_pub_order"]["module_sha256"])
    pre = checks_before(d, c, diffs, BV, PO, F.SEED_FILE)
    # 3. write (allow-list first: the registration pins it)
    st_allow, _ = write_if_new(F.ALLOW_PATH, allow_text, revise)
    assert F.sha256_file(F.ALLOW_PATH) == allow_sha
    text = json.dumps(c, indent=1, ensure_ascii=False) + "\n"
    st_reg, old = write_if_new(F.REG_PATH, text, revise)
    sha = F.sha256_file(F.REG_PATH)
    revs = F.loadj(F.REV_PATH) if os.path.exists(F.REV_PATH) else []
    if not revs:
        hist = copy.deepcopy(base_revs)
        for h in hist:
            h["history_from"] = f"{F.BASE_REVS_REL} (sha256 {F.sha256_bytes(base_revs_raw)})"
        revs = hist + [dict(
            old_sha256=F.BASE_SHA, old_file=F.BASE_REL, new_sha256=sha, new_file=F.REG_REL, revision="v4.2",
            amendment_revision=0, date=F.FREEZE_DATE,
            reason=("decision H-D7 (MILESTONE_H.md): (1) operator chain R and the Korean guide / checklist aligned to the "
                    "registration (Fable 5.2 Max hardware-package review: both Blockers and every Major; V-eval4 "
                    "conditions C1 decode-commitment recompute in the decision path, C2 hash check at load of the "
                    "hardened audit, C3 analyst-directory check incl. __pycache__ / .pyc, C5 budget tool for v4.x that "
                    "rejects NaN / missing usage); (2) calibration pre-job counted INSIDE the 480 s hard cap (pre-job "
                    "cap 35 s); (3) duplicate-key block + pre-registered randomisation statistic; (4) registered v4.x "
                    "re-blind derivation rule, run by the USER right before hardware, sealed output outside the "
                    "repository; (5) IBM Runtime API facts from official documentation (runtime pin 0.51.0, usage "
                    "reading).  H-D6 item 5 included (theory.supplement = THEOREM_v4_2.md).  F-C not adopted.  Fresh "
                    "Job B order seed (canonical list; the user's re-blind replaces it).  Frozen from the integrate "
                    "DRAFT revision 2.  Simulation only, no target data exist."),
            draft=dict(file=F.DRAFT_REL, sha256=F.DRAFT_SHA))]
    elif st_reg == "revised":
        revs.append(dict(old_sha256=F.sha256_bytes(old.encode("utf-8")), new_sha256=sha, new_file=F.REG_REL,
                         date=time.strftime("%Y-%m-%d"), reason=revise))
    assert revs[-1]["new_sha256"] == sha, "revision log does not end at the current registration"
    F.dumpj(revs, F.REV_PATH)
    with open(F.SHA_PATH, "w") as fh:
        fh.write(f"{sha}  {F.REG_NAME}\n")
    # 4. read back and check
    post = checks_after(F.REG_PATH, sha, F.ALLOW_PATH, allow_sha, allow,
                        [F.REG_PATH, F.ALLOW_PATH, F.REV_PATH, F.SHA_PATH, os.path.join(F.OUT, "f1_seed_commitment.json")])
    out = dict(format="w14-freeze-f3/1", registration=F.REG_REL, sha256=sha,
               status=dict(allowlist=st_allow, registration=st_reg), allowlist_sha256=allow_sha,
               n_pins=len(c["pins"]), theorem_sha256=theorem_sha,
               theorem_equals_draft_pin=theorem_sha == F.THEOREM_DRAFT_SHA, rehash=rh, before=pre, after=post,
               revisions=[dict(old=r_.get("old_sha256", "")[:12], new=r_["new_sha256"][:12], rev=r_.get("revision"))
                          for r_ in revs], sec=round(time.time() - t0, 1))
    F.dumpj(out, os.path.join(F.OUT, "f3_freeze.json"))
    print("registration", st_reg, sha)
    print("allow-list", st_allow, allow_sha)
    print("rehash: claims", rh["n_claims"], "pins", rh["n_pins"], "hex", rh["n_hex_values"], "stale 0, unexplained 0")
    print("changes from DRAFT", pre["changes_from_draft"]["n"], pre["changes_from_draft"]["paths"])
    print("budget", pre["budget"])
    print("analyst", post["analyst_isolated_verify_inputs"], "| ctx42", post["referee_ctx42"])
    print("leakscan written", post["leakscan_written"]["exit"], post["leakscan_written"]["n_findings"])


if __name__ == "__main__":
    main()
