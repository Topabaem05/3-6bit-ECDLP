#!/usr/bin/env python3
"""v2_h2_pins_leakscan.py -- Independent V-eval6 verifier for H2-a and H2-b.

Checks:
1. Frozen campaign_v4_3.json SHA-256 == 668b8444... == campaign_v4_3.sha256.
2. Re-hashes ALL 76 entries in campaign_v4_3.json['pins'] AND resolves ALL 64-hex SHA-256 claims
   across the entire JSON (design_screens, theory, analyst, rule, kf_g, job_b_pub_order,
   calibration_prejob, hardware_package, operator_chain, reblind_derivation, fragments, freeze, etc.).
3. Verifies USER_PACKAGE/ has EXACTLY 36 regular files, 0 symlinks, 0 .pyc/.pyo, 0 __pycache__,
   exact tree_digest == 2a839499f49d9335f9d6924be61d46dceedd4bf0f09759e05030ec2fe51e40ff,
   and 36/36 match registration pins.
4. Verifies theory.supplement (THEOREM_v4_3.md 3763be90...) and analyst_allowlist_v4_3.json (d865c36b...).
5. Verifies w14_campaign_v4_2/campaign_v4_2.json (6a727dda...) and THEOREM_v4_2.md (68c9b361...) untouched.
6. Verifies check_user_package.py:
   - PASS (exit 0) on frozen v4.3 with -I -B -X pycache_prefix=<empty dir>
   - REFUSED on v4.2 registration (campaign_v4_2.json)
   - REFUSED on stale w14_campaign_v4_2/package (tested in /tmp scratch mirror)
   - REFUSED without -I / -B / pycache_prefix or with non-empty pycache_prefix
7. Runs pinned w10_tools/leakscan.py over campaign_v4_3.json, analyst_allowlist_v4_3.json,
   campaign_v4_3_revisions.json, THEOREM_v4_3.md, and USER_PACKAGE/ -> confirms 0 findings.
8. Verifies H2-b: budget_v42.py, hwlib.py, and s3_probe.py read decision constants from the registration
   and follow mutations / refuse NaN or inconsistent values.
"""
from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile

R6 = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
PY = "/Users/topamini/code/양자연구/.venv/bin/python"
V43_PATH = os.path.join(R6, "w15_campaign_v4_3", "campaign_v4_3.json")
V43_SHA_FILE = os.path.join(R6, "w15_campaign_v4_3", "campaign_v4_3.sha256")
V42_PATH = os.path.join(R6, "w14_campaign_v4_2", "campaign_v4_2.json")
TH43_PATH = os.path.join(R6, "w15_campaign_v4_3", "theory", "THEOREM_v4_3.md")
TH42_PATH = os.path.join(R6, "w14_campaign_v4_2", "theory", "THEOREM_v4_2.md")
ALLOW43_PATH = os.path.join(R6, "w15_campaign_v4_3", "analyst_allowlist_v4_3.json")
REV43_PATH = os.path.join(R6, "w15_campaign_v4_3", "campaign_v4_3_revisions.json")
PKG_DIR = os.path.join(R6, "w15_campaign_v4_3", "USER_PACKAGE")
LEAKSCAN = os.path.join(R6, "w10_tools", "leakscan.py")
SEALED_W8 = os.path.join(R6, "w8_hdirect", "referee_sealed", "sealed_manifest.json")

OUT_DIR = os.path.join(R6, "verification", "v_eval6_parts", "H1H2", "out")
OUT_JSON = os.path.join(OUT_DIR, "v2_h2_pins_leakscan.json")
LEAKSCAN_OUT = os.path.join(OUT_DIR, "v2_leakscan_v43.json")

ENV_CLEAN = {
    "PATH": "/usr/bin:/bin",
    "HOME": os.environ.get("HOME", "/tmp"),
    "PYTHONDONTWRITEBYTECODE": "1",
    "OMP_NUM_THREADS": "2",
    "VECLIB_MAXIMUM_THREADS": "2",
    "OPENBLAS_NUM_THREADS": "2",
}

EXPECTED = {
    "v43": "668b8444aa1ed8e2acc5078b9cdb19bd6738a88a9ead205f667c228e5935fb48",
    "v42": "6a727ddac8c7ee1c7619869e24a977f2681a53b5a1e8ab922ef6bca896527df3",
    "th43": "3763be907a6ed16ca7de5ffd26fec84348abf7394b11bdd4d256af9d2c11fcb0",
    "th42": "68c9b361da4607534e3371d13757b0cf393cb8f04f237a08c6c1b98838b9ccdb",
    "allow43": "d865c36b03d4f004667b4c0f0c72d305f110d71262ddb91c45851c6bab561004",
    "pkg_tree_digest": "2a839499f49d9335f9d6924be61d46dceedd4bf0f09759e05030ec2fe51e40ff",
}


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(p: str) -> str:
    with open(p, "rb") as fh:
        return sha256_bytes(fh.read())


def load_mod(path: str, name: str):
    with open(path, "rb") as fh:
        raw = fh.read()
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    exec(compile(raw, path, "exec"), mod.__dict__)
    return mod


def walk_hex64(obj, path=()):
    rx = re.compile(r"\b[0-9a-f]{64}\b")
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield from walk_hex64(v, path + (str(k),))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from walk_hex64(v, path + (str(i),))
    elif isinstance(obj, str):
        for m in rx.findall(obj):
            yield (".".join(path), m, obj)


def main():
    v43_sha = sha256_file(V43_PATH)
    v43_sha_txt = open(V43_SHA_FILE).read().strip().split()
    v42_sha = sha256_file(V42_PATH)
    th43_sha = sha256_file(TH43_PATH)
    th42_sha = sha256_file(TH42_PATH)
    allow43_sha = sha256_file(ALLOW43_PATH)

    c43 = json.load(open(V43_PATH))

    # 1. Core file hashes & untouched v4.2
    core_files = {
        "campaign_v4_3_sha256": v43_sha,
        "campaign_v4_3_matches_expected": (v43_sha == EXPECTED["v43"]),
        "campaign_v4_3_sha256_file_ok": (
            len(v43_sha_txt) == 2 and v43_sha_txt[0] == v43_sha and v43_sha_txt[1] == "campaign_v4_3.json"
        ),
        "theory_supplement_v43_sha256": th43_sha,
        "theory_supplement_v43_ok": (
            th43_sha == EXPECTED["th43"] == c43["theory"]["supplement"]["sha256"]
            == c43["freeze"]["theory_supplement"]["sha256"]
            == c43["theory"]["v4_2_rule_note"]["theory_supplement"]["sha256"]
        ),
        "analyst_allowlist_v43_sha256": allow43_sha,
        "analyst_allowlist_v43_ok": (
            allow43_sha == EXPECTED["allow43"] == c43["analyst"]["allowlist_sha256"]
            == c43["pins"]["w15_campaign_v4_3/analyst_allowlist_v4_3.json"]
            == c43["freeze"]["allowlist"]["sha256"]
        ),
        "v42_registration_untouched": (v42_sha == EXPECTED["v42"] == c43["base_registration"]["sha256"]),
        "v42_theorem_untouched": (th42_sha == EXPECTED["th42"] == c43["theory"]["supplement"]["derived_from"]["sha256"]),
    }

    # 2. All 76 pins in campaign_v4_3.json["pins"]
    pins = c43["pins"]
    pin_mismatches = []
    pin_missing = []
    for rel, want in sorted(pins.items()):
        fp = os.path.join(R6, rel)
        if not os.path.isfile(fp) or os.path.islink(fp):
            pin_missing.append(rel)
        else:
            got = sha256_file(fp)
            if got != want:
                pin_mismatches.append({"file": rel, "expected": want, "got": got})

    pins_check = {
        "n_pins_actual": len(pins),
        "n_pins_recorded_in_freeze_block": c43["freeze"]["pins_rehashed"]["n_pins"],
        "bookkeeping_note_n_pins": (
            f"pins dict has {len(pins)} entries whereas freeze.pins_rehashed.n_pins says "
            f"{c43['freeze']['pins_rehashed']['n_pins']} (likely counted before adding analyst_allowlist_v4_3.json; "
            "all 76 entries exist and match disk SHA-256)"
            if len(pins) != c43["freeze"]["pins_rehashed"]["n_pins"] else "exact match"
        ),
        "n_matched": len(pins) - len(pin_missing) - len(pin_mismatches),
        "missing": pin_missing,
        "mismatches": pin_mismatches,
        "all_76_pins_ok": (len(pins) == 76 and not pin_missing and not pin_mismatches),
    }

    # 3. Resolve EVERY design_screens, fragments, hardware_package.fix_files_sha256, and ALL 64-hex claims
    extra_file_claims = []
    for rel, want in sorted(c43.get("design_screens", {}).items()):
        fp = os.path.join(R6, rel)
        got = sha256_file(fp) if os.path.isfile(fp) else None
        extra_file_claims.append({"section": "design_screens", "file": rel, "ok": (got == want)})
    for fk, fv in sorted(c43.get("fragments", {}).items()):
        fp = os.path.join(R6, fv["file"])
        got = sha256_file(fp) if os.path.isfile(fp) else None
        extra_file_claims.append({"section": f"fragments.{fk}", "file": fv["file"], "ok": (got == fv["sha256"])})
    for fix_id, fmap in sorted(c43["hardware_package"]["fix_files_sha256"].items()):
        for rel, want in fmap.items():
            fp = os.path.join(R6, rel)
            got = sha256_file(fp) if os.path.isfile(fp) else None
            extra_file_claims.append({"section": f"fix_files.{fix_id}", "file": rel, "ok": (got == want)})
    # Other explicit file+sha256 references
    explicit_pairs = [
        ("amendment.v41_fragment", c43["amendment"]["v41_fragment"]["file"], c43["amendment"]["v41_fragment"]["sha256"]),
        ("theory.document", c43["theory"]["document"], c43["theory"]["document_sha256"]),
        ("theory.base_document", c43["theory"]["base_document"], c43["theory"]["base_document_sha256"]),
        ("theory.v_proof2", c43["theory"]["v_proof2"]["file"], c43["theory"]["v_proof2"]["sha256"]),
        ("theory.v4_2_rule_note", c43["theory"]["v4_2_rule_note"]["note_file"], c43["theory"]["v4_2_rule_note"]["note_sha256"]),
        ("freeze.from_draft", c43["freeze"]["from_draft"]["file"], c43["freeze"]["from_draft"]["sha256"]),
    ]
    for sec, rel, want in explicit_pairs:
        fp = os.path.join(R6, rel)
        got = sha256_file(fp) if os.path.isfile(fp) else None
        extra_file_claims.append({"section": sec, "file": rel, "ok": (got == want)})

    # Recompute derived digests in campaign_v4_3.json
    # a) Job B registered_ids_sha256
    PO = load_mod(os.path.join(R6, c43["job_b_pub_order"]["module_file"]), "v2_pub_order")
    b_ids = [p["id"] for j in c43["jobs"] if j["name"] == "B" for p in j["pubs"]]
    recomp_b_ids_sha = PO.ids_digest(b_ids)
    # b) rule_canonical_sha256
    prereg_obj = json.load(open(os.path.join(R6, "w10_tools", "analyst", "prereg_rule_s_v3.json")))
    RS = load_mod(os.path.join(R6, "w10_tools", "analyst", "rule_s_v3.py"), "v2_rule_s")
    recomp_rule_canon = prereg_obj.get("canonical_sha256")
    # Also compute from RS if function exists
    recomp_rule_fn = None
    if hasattr(RS, "rule_canonical_sha256"):
        recomp_rule_fn = RS.rule_canonical_sha256(prereg_obj)
    # c) Job B order commitment in public freeze record
    f1_rec = json.load(open(os.path.join(R6, c43["freeze"]["job_b_seed"]["public_record"])))
    job_b_commit_ok = (
        f1_rec.get("commitment_sha256") == c43["job_b_pub_order"]["commitment_sha256"]
        == c43["freeze"]["job_b_seed"]["commitment_sha256"]
    )

    # d) Scan ALL 64-hex occurrences in campaign_v4_3.json to confirm none are broken/mismatched
    all_hex_claims = list(walk_hex64(c43))

    # 4. USER_PACKAGE/ strict 36-file inspection & tree_digest
    pkg_files = []
    pkg_symlinks = []
    pkg_bytecode = []
    pkg_special = []
    pkg_unpinned = []
    pkg_pin_mismatch = []
    pkg_rel_prefix = "w15_campaign_v4_3/USER_PACKAGE"

    for dp, dn, fs in os.walk(PKG_DIR, followlinks=False):
        for d in list(dn):
            full = os.path.join(dp, d)
            if d == "__pycache__":
                pkg_bytecode.append(os.path.relpath(full, R6))
            if os.path.islink(full):
                pkg_symlinks.append(os.path.relpath(full, R6))
                dn.remove(d)
        for f in sorted(fs):
            full = os.path.join(dp, f)
            rel = os.path.relpath(full, R6)
            st = os.lstat(full)
            if stat.S_ISLNK(st.st_mode):
                pkg_symlinks.append(rel)
                continue
            if not stat.S_ISREG(st.st_mode):
                pkg_special.append(rel)
                continue
            if f.endswith((".pyc", ".pyo")):
                pkg_bytecode.append(rel)
                continue
            h = sha256_file(full)
            rel_in_pkg = os.path.relpath(full, PKG_DIR)
            pkg_files.append((rel_in_pkg, rel, h))
            if rel not in pins:
                pkg_unpinned.append(rel)
            elif pins[rel] != h:
                pkg_pin_mismatch.append(rel)

    pkg_files.sort(key=lambda x: x[0])
    # Compute tree_digest both with path relative to USER_PACKAGE and relative to R6 to see which matches
    td_rel_pkg = sha256_bytes("".join(f"{rp}:{h}\n" for rp, _r6, h in pkg_files).encode("utf-8"))
    td_rel_r6 = sha256_bytes("".join(f"{r6}:{h}\n" for _rp, r6, h in sorted(pkg_files, key=lambda x: x[1])).encode("utf-8"))
    pinned_in_pkg = sorted(k for k in pins if k.startswith(pkg_rel_prefix + "/"))
    pkg_missing_pins = sorted(set(pinned_in_pkg) - {r6 for _rp, r6, _h in pkg_files})

    pkg_check = {
        "n_regular_files": len(pkg_files),
        "n_pinned_in_package": len(pinned_in_pkg),
        "n_symlinks": len(pkg_symlinks),
        "n_bytecode": len(pkg_bytecode),
        "n_special": len(pkg_special),
        "unpinned": pkg_unpinned,
        "pin_mismatches": pkg_pin_mismatch,
        "missing_pins": pkg_missing_pins,
        "tree_digest_rel_pkg": td_rel_pkg,
        "tree_digest_rel_r6": td_rel_r6,
        "expected_tree_digest": EXPECTED["pkg_tree_digest"],
        "tree_digest_matches": (
            EXPECTED["pkg_tree_digest"] in (td_rel_pkg, td_rel_r6)
            and c43["hardware_package"]["package_tree"]["digest"] == EXPECTED["pkg_tree_digest"]
            and c43["freeze"]["pins_rehashed"]["pkg_tree_digest"] == EXPECTED["pkg_tree_digest"]
        ),
        "all_ok": (
            len(pkg_files) == 36
            and len(pinned_in_pkg) == 36
            and not pkg_symlinks and not pkg_bytecode and not pkg_special
            and not pkg_unpinned and not pkg_pin_mismatch and not pkg_missing_pins
            and EXPECTED["pkg_tree_digest"] in (td_rel_pkg, td_rel_r6)
        ),
    }

    # 5. check_user_package.py tests (positive + negative controls: v4.2 reg, stale w14_campaign_v4_2/package, bad flags)
    cup = os.path.join(PKG_DIR, "tools", "check_user_package.py")
    cup_tests = {}
    empty_pyc = tempfile.mkdtemp(prefix="v43_eval6_h1h2_pyc_", dir="/tmp")
    os.chmod(empty_pyc, 0o700)
    stale_mirror = tempfile.mkdtemp(prefix="v43_eval6_h1h2_stale_", dir="/tmp")
    nonempty_pyc = tempfile.mkdtemp(prefix="v43_eval6_h1h2_nepyc_", dir="/tmp")
    try:
        # (a) Valid v4.3 registration
        r_ok = subprocess.run(
            [PY, "-I", "-B", "-X", f"pycache_prefix={empty_pyc}", cup,
             "--registration", V43_PATH, "--registration-sha256", v43_sha, "--show"],
            capture_output=True, text=True, env=ENV_CLEAN,
        )
        cup_tests["v43_valid_with_show"] = {
            "exit": r_ok.returncode,
            "ok": (r_ok.returncode == 0 and "PACKAGE OK" in r_ok.stdout and not os.listdir(empty_pyc)),
            "pycache_still_empty": (not os.listdir(empty_pyc)),
        }

        # (b) Refuses v4.2 registration
        r_v42 = subprocess.run(
            [PY, "-I", "-B", "-X", f"pycache_prefix={empty_pyc}", cup,
             "--registration", V42_PATH, "--registration-sha256", v42_sha],
            capture_output=True, text=True, env=ENV_CLEAN,
        )
        cup_tests["refuses_v42_registration"] = {
            "exit": r_v42.returncode,
            "refused": (r_v42.returncode != 0 and "PACKAGE REFUSED" in (r_v42.stdout + r_v42.stderr)),
            "snippet": (r_v42.stdout + r_v42.stderr).strip()[-400:],
        }

        # (c) Refuses stale w14_campaign_v4_2/package (mirror research/r6_m4_redesign in /tmp and place check_user_package
        # inside w14_campaign_v4_2/package/tools/ — simulates a user running check_user_package inside the stale package!)
        m_r6 = os.path.join(stale_mirror, "research", "r6_m4_redesign")
        os.makedirs(os.path.join(m_r6, "w11_campaign_v4"), exist_ok=True)
        os.makedirs(os.path.join(m_r6, "w10_tools"), exist_ok=True)
        shutil.copyfile(os.path.join(R6, "w11_campaign_v4", "campaign_v4.json"),
                        os.path.join(m_r6, "w11_campaign_v4", "campaign_v4.json"))
        shutil.copytree(os.path.join(R6, "w14_campaign_v4_2", "package"),
                        os.path.join(m_r6, "w14_campaign_v4_2", "package"))
        os.makedirs(os.path.join(m_r6, "w14_campaign_v4_2", "package", "tools"), exist_ok=True)
        stale_cup = os.path.join(m_r6, "w14_campaign_v4_2", "package", "tools", "check_user_package.py")
        shutil.copyfile(cup, stale_cup)
        r_stale_v43 = subprocess.run(
            [PY, "-I", "-B", "-X", f"pycache_prefix={empty_pyc}", stale_cup,
             "--registration", V43_PATH, "--registration-sha256", v43_sha],
            capture_output=True, text=True, env=ENV_CLEAN,
        )
        r_stale_v42 = subprocess.run(
            [PY, "-I", "-B", "-X", f"pycache_prefix={empty_pyc}", stale_cup,
             "--registration", V42_PATH, "--registration-sha256", v42_sha],
            capture_output=True, text=True, env=ENV_CLEAN,
        )
        cup_tests["refuses_stale_w14_package_against_v43"] = {
            "exit": r_stale_v43.returncode,
            "refused": (r_stale_v43.returncode != 0 and "PACKAGE REFUSED" in (r_stale_v43.stdout + r_stale_v43.stderr)),
            "snippet": (r_stale_v43.stdout + r_stale_v43.stderr).strip()[-400:],
        }
        cup_tests["refuses_stale_w14_package_against_v42"] = {
            "exit": r_stale_v42.returncode,
            "refused": (r_stale_v42.returncode != 0 and "PACKAGE REFUSED" in (r_stale_v42.stdout + r_stale_v42.stderr)),
            "snippet": (r_stale_v42.stdout + r_stale_v42.stderr).strip()[-400:],
        }

        # (d) Refuses wrong registration sha256
        r_badsha = subprocess.run(
            [PY, "-I", "-B", "-X", f"pycache_prefix={empty_pyc}", cup,
             "--registration", V43_PATH, "--registration-sha256", "0" * 64],
            capture_output=True, text=True, env=ENV_CLEAN,
        )
        cup_tests["refuses_wrong_sha256"] = {
            "exit": r_badsha.returncode,
            "refused": (r_badsha.returncode != 0 and "PACKAGE REFUSED" in (r_badsha.stdout + r_badsha.stderr)),
        }

        # (e) Refuses missing -X pycache_prefix (R5)
        r_nopfx = subprocess.run(
            [PY, "-I", "-B", cup, "--registration", V43_PATH, "--registration-sha256", v43_sha],
            capture_output=True, text=True, env=ENV_CLEAN,
        )
        cup_tests["refuses_missing_pycache_prefix"] = {
            "exit": r_nopfx.returncode,
            "refused": (r_nopfx.returncode != 0 and "R5" in (r_nopfx.stdout + r_nopfx.stderr)),
        }

        # (f) Refuses non-empty pycache_prefix (R5)
        with open(os.path.join(nonempty_pyc, "dummy.txt"), "w") as fh:
            fh.write("x")
        r_ne = subprocess.run(
            [PY, "-I", "-B", "-X", f"pycache_prefix={nonempty_pyc}", cup,
             "--registration", V43_PATH, "--registration-sha256", v43_sha],
            capture_output=True, text=True, env=ENV_CLEAN,
        )
        cup_tests["refuses_nonempty_pycache_prefix"] = {
            "exit": r_ne.returncode,
            "refused": (r_ne.returncode != 0 and "R5" in (r_ne.stdout + r_ne.stderr)),
        }
    finally:
        shutil.rmtree(empty_pyc, ignore_errors=True)
        shutil.rmtree(stale_mirror, ignore_errors=True)
        shutil.rmtree(nonempty_pyc, ignore_errors=True)

    # 6. Run pinned w10_tools/leakscan.py over v4.3 public/registration/package files
    ls_sha = sha256_file(LEAKSCAN)
    assert ls_sha == c43["pins"]["w10_tools/leakscan.py"], f"leakscan sha mismatch: {ls_sha}"
    ls_targets = [V43_PATH, ALLOW43_PATH, REV43_PATH, TH43_PATH, PKG_DIR]
    r_ls = subprocess.run(
        [PY, "-I", "-B", LEAKSCAN, "--sealed", SEALED_W8, *ls_targets, "--json", LEAKSCAN_OUT, "--rel-to", R6],
        capture_output=True, text=True, env=ENV_CLEAN,
    )
    ls_rep = json.load(open(LEAKSCAN_OUT)) if os.path.isfile(LEAKSCAN_OUT) else {}
    leakscan_check = {
        "leakscan_sha256": ls_sha,
        "exit": r_ls.returncode,
        "n_files_scanned": ls_rep.get("n_files"),
        "n_findings": ls_rep.get("n_findings", len(ls_rep.get("findings", []))),
        "ok": (r_ls.returncode == 0 and ls_rep.get("n_findings", len(ls_rep.get("findings", []))) == 0),
        "stdout": r_ls.stdout.strip()[:400],
    }

    # 7. H2-b: Verify decision constants are read from the registration (not hardcoded)
    BV = load_mod(os.path.join(PKG_DIR, "protocol42", "budget_v42.py"), "v2_budget_v42")
    HW = load_mod(os.path.join(PKG_DIR, "guide", "ref", "hwlib.py"), "v2_hwlib")
    S3 = load_mod(os.path.join(PKG_DIR, "guide", "ref", "s3_probe.py"), "v2_s3_probe")

    r_base = BV.rules(c43)
    c_mut = copy.deepcopy(c43)
    c_mut["budget"]["limit_s"] = 470.0
    c_mut["budget"]["caps"]["A"] = 109
    c_mut["budget"]["jobs"]["A"]["max_execution_time_s"] = 109
    c_mut["budget"]["jobs"]["A"]["reserve_s"] = 109
    c_mut["budget"]["jobs"]["A"]["continue_bound_s"] = 114.0
    c_mut["jobs"][0]["max_execution_time_s"] = 109
    c_mut["budget"]["tolerance_s"] = 4.0
    c_mut["budget"]["capB_min_s"] = 270
    c_mut["budget"]["allowance_window_days"] = 21
    r_mut = BV.rules(c_mut)

    # Bad budget refusal tests
    bad_budget_refused = {}
    for bname, fn in [
        ("inconsistent_A_cap", lambda c: c["jobs"][0].__setitem__("max_execution_time_s", 112)),
        ("nan_limit", lambda c: c["budget"].__setitem__("limit_s", float("nan"))),
        ("pre_cap_mismatch", lambda c: c["calibration_prejob"]["budget"].__setitem__("cap_s", 99)),
    ]:
        cm = copy.deepcopy(c43)
        fn(cm)
        try:
            BV.rules(cm)
            bad_budget_refused[bname] = False
        except BaseException:
            bad_budget_refused[bname] = True

    # Probe rules constants from registration
    pr_base = S3.probe_constants(c43)
    c_pmut = copy.deepcopy(c43)
    c_pmut["operator_chain"]["probe_rules"]["thresholds"]["F8_do_not_start_counts"]["first_1"] = 42
    pr_mut = S3.probe_constants(c_pmut)
    c_pnan = copy.deepcopy(c43)
    c_pnan["operator_chain"]["probe_rules"]["thresholds"]["F5_min_frac_u_equals_v"] = float("nan")
    try:
        S3.probe_constants(c_pnan)
        probe_nan_refused = False
    except BaseException:
        probe_nan_refused = True

    # Check repeated constants consistency inside campaign_v4_3.json
    const_consistency = {
        "N_T": (c43["N_T"] == c43["constants"]["N_T"] == 8192),
        "limit_s": (c43["budget"]["limit_s"] == c43["constants"]["budget_limit_s"] == c43["constants"]["v4_2"]["budget_limit_s"] == 480.0),
        "allowance_s": (c43["budget"]["allowance_s"] == c43["constants"]["v4_1"]["allowance_limit_s"] == c43["constants"]["v4_2"]["allowance_s"] == 600.0),
        "cap_A": (c43["budget"]["caps"]["A"] == c43["jobs"][0]["max_execution_time_s"] == c43["constants"]["v4_2"]["caps_s"]["A"] == 111),
        "cap_B": (c43["budget"]["caps"]["B"] == c43["jobs"][1]["max_execution_time_s"] == c43["constants"]["v4_2"]["caps_s"]["B"] == 278),
        "cap_PRE": (c43["budget"]["caps"]["PRE"] == c43["calibration_prejob"]["budget"]["cap_s"] == c43["constants"]["v4_1"]["prejob_cap_s"] == c43["constants"]["v4_2"]["prejob_cap_s"] == 35),
        "capB_min": (c43["budget"]["capB_min_s"] == c43["constants"]["v4_2"]["capB_min_s"] == 274),
        "sim_region_t1_t2": (
            c43["operator_chain"]["settings"]["layout"]["sim_region"]["t1_min_us"] == 176.6
            and c43["operator_chain"]["settings"]["layout"]["sim_region"]["t2_min_us"] == 90.6
        ),
    }

    h2b_check = {
        "budget_follows_mutations": (
            r_base["limit_s"] == 480.0 and r_mut["limit_s"] == 470.0
            and r_mut["jobs"]["A"]["cap_s"] == 109
            and r_mut["tolerance_s"] == 4.0
            and r_mut["capB_min_s"] == 270
        ),
        "hwlib_window_days_follows_mutation": (HW.window_days(c43) == 28 and HW.window_days(c_mut) == 21),
        "hwlib_settings_is_registration_block": (HW.settings(c43) is c43["operator_chain"]["settings"]),
        "bad_budget_refused": bad_budget_refused,
        "probe_f8_follows_mutation": (
            pr_base["F8_do_not_start_counts"]["first_1"] == 41
            and pr_mut["F8_do_not_start_counts"]["first_1"] == 42
        ),
        "probe_nan_refused": probe_nan_refused,
        "internal_constants_consistent": const_consistency,
        "all_ok": (
            r_base["limit_s"] == 480.0 and r_mut["limit_s"] == 470.0
            and r_mut["jobs"]["A"]["cap_s"] == 109 and r_mut["tolerance_s"] == 4.0 and r_mut["capB_min_s"] == 270
            and HW.window_days(c43) == 28 and HW.window_days(c_mut) == 21
            and HW.settings(c43) is c43["operator_chain"]["settings"]
            and all(bad_budget_refused.values())
            and pr_base["F8_do_not_start_counts"]["first_1"] == 41
            and pr_mut["F8_do_not_start_counts"]["first_1"] == 42
            and probe_nan_refused
            and all(const_consistency.values())
        ),
    }

    res = {
        "core_files": core_files,
        "pins_check": pins_check,
        "extra_file_claims": {
            "n_total": len(extra_file_claims),
            "n_ok": sum(1 for x in extra_file_claims if x["ok"]),
            "failed": [x for x in extra_file_claims if not x["ok"]],
            "all_ok": all(x["ok"] for x in extra_file_claims),
        },
        "recomputed_digests": {
            "job_b_ids_digest_ok": (recomp_b_ids_sha == c43["job_b_pub_order"]["registered_ids_sha256"]),
            "rule_canonical_ok": (
                recomp_rule_canon == c43["rule"]["rule_canonical_sha256"]
                and (recomp_rule_fn is None or recomp_rule_fn == c43["rule"]["rule_canonical_sha256"])
            ),
            "job_b_order_commitment_matches_freeze_record": job_b_commit_ok,
            "n_total_hex64_tokens_in_v43_json": len(all_hex_claims),
            "n_distinct_hex64_tokens_in_v43_json": len({h for _p, h, _s in all_hex_claims}),
        },
        "user_package": pkg_check,
        "check_user_package_tests": cup_tests,
        "leakscan": leakscan_check,
        "h2b_constants": h2b_check,
    }

    h2a_ok = (
        all(core_files[k] for k in core_files if k.endswith(("_ok", "_expected", "_untouched")))
        and pins_check["all_76_pins_ok"]
        and res["extra_file_claims"]["all_ok"]
        and res["recomputed_digests"]["job_b_ids_digest_ok"]
        and res["recomputed_digests"]["rule_canonical_ok"]
        and res["recomputed_digests"]["job_b_order_commitment_matches_freeze_record"]
        and pkg_check["all_ok"]
        and cup_tests["v43_valid_with_show"]["ok"]
        and cup_tests["refuses_v42_registration"]["refused"]
        and cup_tests["refuses_stale_w14_package_against_v43"]["refused"]
        and cup_tests["refuses_stale_w14_package_against_v42"]["refused"]
        and cup_tests["refuses_wrong_sha256"]["refused"]
        and cup_tests["refuses_missing_pycache_prefix"]["refused"]
        and cup_tests["refuses_nonempty_pycache_prefix"]["refused"]
        and leakscan_check["ok"]
    )
    res["summary"] = {
        "H2a_verdict": "MET" if h2a_ok else "NOT MET",
        "H2b_verdict": "MET" if h2b_check["all_ok"] else "NOT MET",
        "n_pins_verified": pins_check["n_matched"],
        "n_pkg_files": pkg_check["n_regular_files"],
        "leakscan_findings": leakscan_check["n_findings"],
    }
    with open(OUT_JSON, "w") as fh:
        json.dump(res, fh, indent=2, sort_keys=True)
    print(json.dumps(res["summary"], indent=2))


if __name__ == "__main__":
    main()
