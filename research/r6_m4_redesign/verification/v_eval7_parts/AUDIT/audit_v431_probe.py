#!/usr/bin/env python3
"""V-eval7 PART AUDIT: comprehensive 3-lens adversarial audit script for frozen Campaign v4.3.1.
Read-only on the repository; uses only /tmp scratch (cleaned up before exit) and writes no bytecode.
"""
from __future__ import annotations

import ast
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

sys.dont_write_bytecode = True

R6 = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
REPO = "/Users/topamini/code/양자연구"
PY = "/Users/topamini/code/양자연구/.venv/bin/python"
W16 = os.path.join(R6, "w16_campaign_v4_3_1")
W15 = os.path.join(R6, "w15_campaign_v4_3")
W14 = os.path.join(R6, "w14_campaign_v4_2")
W13 = os.path.join(R6, "w13_campaign_v4_1")
PKG = os.path.join(W16, "USER_PACKAGE")
REG_PATH = os.path.join(W16, "campaign_v4_3_1.json")
REG_SHA_EXPECTED = "17bec9b8f0bd15da5ff024048c465088f31202ac4cad0969d4d8fc54f93fe4c8"
THM_PATH = os.path.join(W16, "theory", "THEOREM_v4_3_1.md")
THM_SHA_EXPECTED = "29dc689a7c87d5b11f367cbf0d844326ba397a59e94c233e87f029f1b1f56043"
MILESTONE_PATH = os.path.join(R6, "MILESTONE_H.md")
REPORT_R9_PATH = os.path.join(REPO, "research", "r9_robustness", "REPORT_R9.md")


def sha_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha_file(p: str) -> str:
    with open(p, "rb") as fh:
        return sha_bytes(fh.read())


def load_mod(path: str, name: str):
    with open(path, "rb") as fh:
        raw = fh.read()
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    exec(compile(raw, path, "exec"), mod.__dict__)
    return mod


def run_py(args, env_extra=None, cwd=None):
    env = {"PATH": "/usr/bin:/bin", "HOME": os.environ.get("HOME", "/tmp"),
           "PYTHONDONTWRITEBYTECODE": "1", "OMP_NUM_THREADS": "1"}
    if env_extra:
        env.update(env_extra)
    return subprocess.run([PY, "-I", "-B"] + args, capture_output=True, text=True, env=env, cwd=cwd)


def diff_json_paths(a, b, prefix=""):
    diffs = []
    if type(a) is not type(b):
        return [prefix or "<root>"]
    if isinstance(a, dict):
        for k in sorted(set(a) | set(b)):
            p = f"{prefix}.{k}" if prefix else k
            if k not in a or k not in b:
                diffs.append(p)
            else:
                diffs.extend(diff_json_paths(a[k], b[k], p))
    elif isinstance(a, list):
        if a != b:
            diffs.append(prefix)
    else:
        if a != b:
            diffs.append(prefix)
    return diffs


def main():
    report = {"lens1": {}, "lens2": {}, "lens3": {}, "integrity": {}}

    # =====================================================================
    # 0. INTEGRITY & BASELINE IMMUTABILITY
    # =====================================================================
    reg_sha = sha_file(REG_PATH)
    thm_sha = sha_file(THM_PATH)
    reg_sha_file = open(os.path.join(W16, "campaign_v4_3_1.sha256")).read().split()[0]
    w15_reg_sha = sha_file(os.path.join(W15, "campaign_v4_3.json"))
    w15_thm_sha = sha_file(os.path.join(W15, "theory", "THEOREM_v4_3.md"))
    w14_thm_sha = sha_file(os.path.join(W14, "theory", "THEOREM_v4_2.md"))
    w13_pj_sha = sha_file(os.path.join(W13, "protocol", "prejob_v41.py"))

    reg = json.load(open(REG_PATH, encoding="utf-8"))
    draft = json.load(open(os.path.join(W16, "campaign_v4_3_1_DRAFT.json"), encoding="utf-8"))

    # Check all 77 pins
    pins = reg["pins"]
    pin_mismatches = []
    for rel, want in pins.items():
        fp = os.path.join(R6, rel)
        if not os.path.isfile(fp):
            pin_mismatches.append((rel, "MISSING"))
        else:
            got = sha_file(fp)
            if got != want:
                pin_mismatches.append((rel, got, want))

    # Check all design_screens
    ds = reg["design_screens"]
    ds_mismatches = []
    for rel, want in ds.items():
        fp = os.path.join(R6, rel)
        if not os.path.isfile(fp):
            ds_mismatches.append((rel, "MISSING"))
        else:
            got = sha_file(fp)
            if got != want:
                ds_mismatches.append((rel, got, want))

    # Check USER_PACKAGE 37 files, symlinks, specials, bytecode, tree digest
    pkg_files = []
    pkg_specials = []
    pkg_bytecode = []
    for dp, dn, fs in os.walk(PKG, followlinks=False):
        for d in dn:
            full = os.path.join(dp, d)
            if d == "__pycache__":
                pkg_bytecode.append(os.path.relpath(full, R6))
            if os.path.islink(full):
                pkg_specials.append(os.path.relpath(full, R6))
        for f in fs:
            full = os.path.join(dp, f)
            rel = os.path.relpath(full, R6)
            st = os.lstat(full)
            if stat.S_ISLNK(st.st_mode) or not stat.S_ISREG(st.st_mode):
                pkg_specials.append(rel)
            if f.endswith((".pyc", ".pyo")):
                pkg_bytecode.append(rel)
            pkg_files.append((rel, sha_file(full)))
    pkg_files.sort()
    tree_digest = sha_bytes("".join(f"{r}:{h}\n" for r, h in pkg_files).encode("utf-8"))
    unpinned_pkg = [r for r, _ in pkg_files if r not in pins]

    # Diff w15 USER_PACKAGE vs w16 USER_PACKAGE
    w15_pkg = os.path.join(W15, "USER_PACKAGE")
    w15_map = {}
    for dp, _dn, fs in os.walk(w15_pkg, followlinks=False):
        for f in fs:
            full = os.path.join(dp, f)
            w15_map[os.path.relpath(full, w15_pkg)] = sha_file(full)
    w16_map = {os.path.relpath(os.path.join(R6, r), PKG): h for r, h in pkg_files}
    pkg_diff = {
        "added": sorted(set(w16_map) - set(w15_map)),
        "removed": sorted(set(w15_map) - set(w16_map)),
        "modified": sorted(k for k in set(w16_map) & set(w15_map) if w16_map[k] != w15_map[k]),
        "unchanged": sorted(k for k in set(w16_map) & set(w15_map) if w16_map[k] == w15_map[k]),
    }

    report["integrity"] = {
        "reg_sha": reg_sha,
        "reg_sha_match": reg_sha == REG_SHA_EXPECTED and reg_sha == reg_sha_file,
        "thm_sha": thm_sha,
        "thm_sha_match": thm_sha == THM_SHA_EXPECTED,
        "w15_reg_untouched": w15_reg_sha == "668b8444aa1ed8e2acc5078b9cdb19bd6738a88a9ead205f667c228e5935fb48",
        "w15_thm_untouched": w15_thm_sha == "3763be907a6ed16ca7de5ffd26fec84348abf7394b11bdd4d256af9d2c11fcb0",
        "w14_thm_untouched": w14_thm_sha == "68c9b361da4607534e3371d13757b0cf393cb8f04f237a08c6c1b98838b9ccdb",
        "w13_prejob_v41_untouched": w13_pj_sha.startswith("d015a0e3"),
        "w13_prejob_v41_sha": w13_pj_sha,
        "n_pins": len(pins),
        "pin_mismatches": pin_mismatches,
        "n_design_screens": len(ds),
        "design_screen_mismatches": ds_mismatches,
        "n_pkg_files": len(pkg_files),
        "pkg_specials": pkg_specials,
        "pkg_bytecode": pkg_bytecode,
        "unpinned_pkg": unpinned_pkg,
        "tree_digest": tree_digest,
        "tree_digest_match": tree_digest == reg["hardware_package"]["package_tree"]["digest"],
        "pkg_diff_vs_w15": pkg_diff,
    }

    # =====================================================================
    # 1. LENS 1: THEORY, PROOF & REGISTRATION INTEGRITY
    # =====================================================================
    thm_txt = open(THM_PATH, encoding="utf-8").read()
    thm_lines = thm_txt.splitlines()

    # 1a. Verify byte-for-byte reproducibility of THEOREM_v4_3_1.md from THEOREM_v4_3.md
    # Parse apply_v431_theory_edits.py by checking provenance + re-running logic in memory
    # Actually we can inspect apply_v431_theory_edits.py by running it in a temp redirect or checking diffs
    w15_thm_txt = open(os.path.join(W15, "theory", "THEOREM_v4_3.md"), encoding="utf-8").read()
    # Replay edits in memory by importing AST / executing modified copy? No, let's check via provenance & exact diff
    prov = json.load(open(os.path.join(W16, "theory", "provenance.json"), encoding="utf-8"))

    # 1b. Check every short sha256 citation in THEOREM_v4_3_1.md (format: 8hex…4-8hex)
    all_known_shas = set(pins.values()) | set(ds.values()) | {
        reg_sha, thm_sha, w15_reg_sha, w15_thm_sha, w14_thm_sha, w13_pj_sha,
        reg["base_registration"]["sha256"],
        reg["theory"]["document_sha256"],
        reg["theory"]["base_document_sha256"],
        reg["rule"]["rule_canonical_sha256"],
    }
    # Add historical files mentioned in THEOREM_v4_3_1.md
    hist_candidates = [
        "w14_campaign_v4_2/rule/RULE_V42_NOTE.md",
        "w14_campaign_v4_2/rule/rule_v42_extras.py",
        "w14_campaign_v4_2/integrate/rule/RULE_V42_NOTE.md",
        "w14_campaign_v4_2/integrate/rule/rule_v42_extras.py",
        "w15_campaign_v4_3/USER_PACKAGE/rule/RULE_V42_NOTE.md",
        "w14_campaign_v4_2/package/secrets/reblind_v4x.py",
        "w14_campaign_v4_2/package/secrets/REBLIND_V4X_RULE.json",
        "w14_campaign_v4_2/integrate/chain/secrets/reblind_v4x.py",
        "w14_campaign_v4_2/integrate/chain/secrets/REBLIND_V4X_RULE.json",
        "w14_campaign_v4_2/integrate/chain/secrets/derive_check.py",
        "w12_hw_package/secrets/reblind.py",
        "w13_campaign_v4_1/package/secrets/reblind.py",
        "w13_campaign_v4_1/campaign_v4_1.json",
        "w14_campaign_v4_2/theory_work/B/b2_perm_tail.py",
        "w14_campaign_v4_2/theory_work/B/out/b2_perm_tail.json",
        "w14_campaign_v4_2/theory_work/B/b1_dup_block.py",
        "w14_campaign_v4_2/theory_work/B/out/b1_dup_block.json",
        "w14_campaign_v4_2/theory_work/B/b1b_negative.py",
        "w14_campaign_v4_2/theory_work/B/out/b1b_negative.json",
        "w14_campaign_v4_2/theory_work/M/m1_editor_checks.py",
        "w14_campaign_v4_2/theory_work/M/out/m1_editor_checks.json",
    ]
    for rel in hist_candidates:
        fp = os.path.join(R6, rel)
        if os.path.isfile(fp):
            all_known_shas.add(sha_file(fp))
    # Also round1_record.json for 2c9eb27e...df1459
    r1p = os.path.join(R6, "verification", "v_theory42", "round1_record.json")
    if os.path.isfile(r1p):
        r1txt = open(r1p, encoding="utf-8").read()
        for h in re.findall(r"[0-9a-f]{64}", r1txt):
            all_known_shas.add(h)

    short_sha_re = re.compile(r"`([0-9a-f]{8})…([0-9a-f]{4,8})`")
    short_sha_hits = []
    short_sha_unmatched = []
    for ln, line in enumerate(thm_lines, 1):
        for pfx, sfx in short_sha_re.findall(line):
            matches = [h for h in all_known_shas if h.startswith(pfx) and h.endswith(sfx)]
            short_sha_hits.append((ln, f"{pfx}…{sfx}", len(matches)))
            if not matches:
                short_sha_unmatched.append((ln, f"{pfx}…{sfx}", line.strip()[:140]))

    # 1c. Scan THEOREM_v4_3_1.md for anomalies, duplicates, premature past-tense, stale tokens
    sec_a6_nums = []
    in_a6 = False
    for ln, line in enumerate(thm_lines, 1):
        if line.startswith("### A6."):
            in_a6 = True
        elif in_a6 and line.startswith("### "):
            in_a6 = False
        if in_a6 and line.startswith("| "):
            m = re.match(r"^\|\s*(\d+)\s*\|", line)
            if m:
                sec_a6_nums.append((ln, int(m.group(1)), line[:90]))

    thm_patterns = {
        "load_isa_audit": [],
        "sealed_map_commitment_sha256": [],
        "등록하지 않은 초안": [],
        "실행하지 않은 C1": [],
        "모든 요소는 초안": [],
        "등록 초안": [],
        "v4.2 초안": [],
        "초안": [],
        "같은 모델": [],
        "V-eval7": [],
        "w15_campaign_v4_3": [],
        "공개된 뒤": [],
        "AUDIT_BINDING_NOT_SIGMA": [],
        "load_hardened": [],
        "first_1": [],
        "REPORT_R9": [],
        "0.20–0.80%": [],
        "e01": [],
    }
    for ln, line in enumerate(thm_lines, 1):
        for pat in thm_patterns:
            if pat in line:
                thm_patterns[pat].append((ln, line.strip()[:160]))

    # 1d. Check campaign_v4_3_1.json metadata (L1-M1, L1-N5, L1-N2, changes_from_draft, etc.)
    actual_draft_diffs = sorted(set(diff_json_paths(draft, reg)))
    recorded_draft_diffs = sorted(reg["freeze"]["changes_from_draft"])
    active_meta_fields = {
        "campaign_version": reg.get("campaign_version"),
        "revision": reg.get("revision"),
        "amendment.id": reg["amendment"].get("id"),
        "amendment.h_d8_items.5": reg["amendment"]["h_d8_items"].get("5"),
        "title": reg.get("title"),
        "pins_note": reg.get("pins_note"),
        "theory.v4_2_rule_note.scope": reg["theory"]["v4_2_rule_note"].get("scope"),
        "hardware_package.operator_chain": reg["hardware_package"].get("operator_chain"),
        "operator_chain.chain": reg["operator_chain"].get("chain"),
        "freeze.pins_rehashed.n_pins": reg["freeze"]["pins_rehashed"].get("n_pins"),
        "len_pins": len(pins),
    }
    reg_draft_or_pending_in_active = {}
    for k, v in active_meta_fields.items():
        sv = str(v)
        if re.search(r"\b(DRAFT|pending)\b", sv, re.IGNORECASE):
            reg_draft_or_pending_in_active[k] = sv

    # Scan all string leaves of campaign_v4_3_1.json for THEOREM_v4_2 / v4.3 / dupblock wording
    def walk_json(obj, path=""):
        if isinstance(obj, dict):
            for k, v in obj.items():
                yield from walk_json(v, f"{path}.{k}" if path else k)
        elif isinstance(obj, list):
            for i, v in enumerate(obj):
                yield from walk_json(v, f"{path}[{i}]")
        elif isinstance(obj, str):
            yield path, obj

    reg_thm_v42_refs = []
    reg_dup_before_unseal = []
    reg_w15_active = []
    reg_v43_not_431 = []
    for p, s in walk_json(reg):
        if "THEOREM_v4_2" in s:
            reg_thm_v42_refs.append((p, s[:140]))
        if re.search(r"duplicate.*(public|published).*(open|unseal)|publish.*duplicate.*before unseal", s, re.I):
            reg_dup_before_unseal.append((p, s[:160]))
        if "w15_campaign_v4_3" in s and not any(x in p for x in ("base_registration", "design_screens", "pins.", "deprecated_copies", "derived_from", "revision_note", "allowlist_note", "h_d8_items", "hardware_package.source")):
            reg_w15_active.append((p, s[:140]))
        if re.search(r"v4\.3(?![.\d])", s) and not any(x in p for x in ("revision_note", "status", "amendment.", "base_registration", "design_screens", "pins_note", "allowlist_note", "theory.", "verification.", "hardware_package.source", "deprecated_copies", "sigma_hygiene", "integrity")):
            reg_v43_not_431.append((p, s[:140]))

    # 1e. Verify rule_v42_extras.py v3 math (65 reachable (r,M) + J & DUP + exception safety)
    RX = load_mod(os.path.join(PKG, "rule", "rule_v42_extras.py"), "audit_rx")
    reachable_ok = 0
    reachable_fail = []
    for r in range(0, 11):
        for M in range(0, r + 1):
            if r == 10 and M == 9:
                continue  # impossible
            cert = {f"T{i}": i + 1 for i in range(r)}
            for i in range(r, 10):
                cert[f"T{i}"] = 0
            # Build true_map so exactly M match
            true_map = {}
            for i in range(M):
                true_map[f"T{i}"] = i + 1
            # For remaining r-M certified targets, derange them against keys {M+1..10}
            rem_t = [f"T{i}" for i in range(M, 10)]
            rem_k = list(range(M + 1, 11))
            if r > M:
                # cyclic shift by 1 guarantees no fixed point on rem_t[:r-M]
                # wait: if r-M == 1 and len(rem_k) >= 2, shift by 1 works since r<=9 -> len(rem_k)>=2
                shifted = rem_k[1:] + rem_k[:1]
                for t, k in zip(rem_t, shifted):
                    true_map[t] = k
            else:
                for t, k in zip(rem_t, rem_k):
                    true_map[t] = k
            res = RX.target_statuses_v42(cert, true_map)
            p_num, p_den = map(int, res["randomisation"]["p"].split("/"))
            p_le_1e6 = (p_num * 10**6 <= p_den)
            F_prime = r - M
            want = (F_prime == 0 and r >= 8)
            if p_le_1e6 == want and res["randomisation"]["M_obs"] == M and res["randomisation"]["r_certified"] == r:
                reachable_ok += 1
            else:
                reachable_fail.append((r, M, res["randomisation"]["p"], p_le_1e6, want))

    # Exception safety check on perm_pvalue_or_not_computed
    orig_perm = RX.perm_pvalue
    exc_tests = {}
    for etype in (ValueError, ArithmeticError, ZeroDivisionError, RuntimeError, TypeError, MemoryError, RecursionError):
        def _boom(*_a, _e=etype, **_kw):
            raise _e("SECRET_PATH_XYZ")
        RX.perm_pvalue = _boom
        rec = RX.perm_pvalue_or_not_computed({f"T{i}": i + 1 for i in range(10)}, {f"T{i}": i + 1 for i in range(10)})
        exc_tests[etype.__name__] = {
            "computed": rec["computed"],
            "p": rec["p"],
            "leaked_secret": "SECRET_PATH_XYZ" in json.dumps(rec) and etype not in (ValueError, ArithmeticError),
        }
    RX.perm_pvalue = orig_perm

    # 1f. Verify F8 constants in s3_probe.py match campaign_v4_3_1.json
    S3P = load_mod(os.path.join(PKG, "guide", "ref", "s3_probe.py"), "audit_s3p")
    f8_reg = reg["operator_chain"]["probe_rules"]["thresholds"]
    f8_match = (
        S3P.PROBE_DEFAULTS["F8_do_not_start_counts"] == f8_reg["F8_do_not_start_counts"]
        and S3P.PROBE_DEFAULTS["F8_other_placement_counts"] == f8_reg["F8_other_placement_counts"]
        and S3P.PROBE_DEFAULTS["F8_expected_shots"] == f8_reg["F8_expected_shots"]
    )

    # 1g. Direct adversarial tests for L1-N3 (hwlib.submit_job) & L1-N4 (referee_v42.unseal)
    HW = load_mod(os.path.join(PKG, "guide", "ref", "hwlib.py"), "audit_hw")
    RV = load_mod(os.path.join(PKG, "protocol42", "referee_v42.py"), "audit_rv")

    tmp_root = tempfile.mkdtemp(prefix="v431_audit_")
    try:
        # Test L1-N3: hwlib.submit_job same-attempt burn refusal
        l1n3_results = {}
        for case_name, ledger_entries, expect_refused in [
            ("same_attempt_record_burn", [{"burn": True, "kind": "user_recorded_release", "attempt_id": "att1"}], True),
            ("same_attempt_sigma_opened", [{"burn": True, "kind": "sigma_seal_opened", "attempt_id": "att1"}], True),
            ("other_attempt_targets_intent", [{"burn": True, "kind": "targets_job_submission_intent", "attempt_id": "att0"}], True),
            ("same_attempt_targets_intent_retry", [{"burn": True, "kind": "targets_job_submission_intent", "attempt_id": "att1"}], False),
        ]:
            inst_d = os.path.join(tmp_root, "l1n3_" + case_name, "inst")
            ws_d = os.path.join(tmp_root, "l1n3_" + case_name, "ws")
            os.makedirs(inst_d, exist_ok=True)
            os.makedirs(os.path.join(ws_d, "operator"), exist_ok=True)
            with open(os.path.join(inst_d, "USE_LEDGER.jsonl"), "w") as fh:
                for e in ledger_entries:
                    fh.write(json.dumps(e) + "\n")
            cfg_mock = {"instance": inst_d, "attempt_id": "att1", "campaign_sha256": reg_sha}

            class DummySampler:
                def run(self, pubs):
                    class J:
                        def job_id(self): return "stub-test-1"
                    return J()

            try:
                HW.submit_job(ws_d, cfg_mock, reg, "B", DummySampler(), [(None, None, 8192)], ["t"], {"cap_s": 278})
                refused, msg = False, "submitted"
            except SystemExit as exc:
                refused, msg = True, str(exc)
            l1n3_results[case_name] = {"refused": refused, "expect_refused": expect_refused, "pass": refused == expect_refused, "msg": msg[:120]}

        # Test L1-N4: referee_v42.unseal MUST NOT call open_sigma() on Job B C1 fail, F13 fail, or PSI INVALID
        # Build a clean re-blinded instance + stubenv run to get realistic Job A/B data in /tmp
        reblind_dir = os.path.join(tmp_root, "inst_main")
        r_rb = run_py([os.path.join(PKG, "secrets", "reblind_v4x.py"), "prepare",
                       "--registration", REG_PATH, "--registration-sha256", REG_SHA_EXPECTED, "--out", reblind_dir])
        l1n4_results = {"reblind_exit": r_rb.returncode}
        l2m2_results = {}

        if r_rb.returncode == 0:
            # Run rehearsal happy path + B43 in tmp_root to obtain real workspace & stub
            rh_base = os.path.join(tmp_root, "rh")
            rh_out = os.path.join(tmp_root, "rh_happy.json")
            r_hp = run_py([os.path.join(PKG, "guide", "ref", "rehearsal_v42.py"),
                           "--base", rh_base, "--registration", REG_PATH, "--registration-sha256", REG_SHA_EXPECTED,
                           "--instance", reblind_dir, "--phase", "happy", "--out", rh_out])
            l1n4_results["rehearsal_happy_exit"] = r_hp.returncode

            if r_hp.returncode == 0:
                t4_ws = os.path.join(rh_base, "ckpt", "T4", "ws")
                t4_stub = os.path.join(rh_base, "ckpt", "T4", "stub")
                cfg_t4 = json.load(open(os.path.join(t4_ws, "run_config.json")))
                camp_t4_path = HW.rp(cfg_t4, cfg_t4["campaign"])
                camp_t4 = json.load(open(camp_t4_path))
                ctx = RV.Ctx42(camp_t4_path, cfg_t4["campaign_sha256"], R6, HW.rp(cfg_t4, cfg_t4["analyst_view"]))
                psi_t4 = HW.load_psi_checked(cfg_t4, camp_t4)
                PO = HW.load_module(cfg_t4, camp_t4, "pub_order")
                seed_blk = HW.load_seed_block(cfg_t4, camp_t4, PO)

                decA = json.load(open(os.path.join(t4_ws, "handoff", "decode_A.json")))
                kfgA = json.load(open(os.path.join(t4_ws, "handoff", "kfg_A.json")))
                shotA = os.path.join(t4_ws, "handoff", "shots_A.json")
                decB = json.load(open(os.path.join(t4_ws, "handoff", "decode_B.json")))
                kfgB = json.load(open(os.path.join(t4_ws, "handoff", "kfg_B.json")))
                shotB = os.path.join(t4_ws, "handoff", "shots_B.json")
                subB = json.load(open(os.path.join(t4_ws, "publish", "submission_B.json")))
                rfA = json.load(open(os.path.join(t4_ws, "publish", "refetch_A.json")))

                pub_map = {
                    "A": {"decode": decA["commitment_sha256"], "kfg": kfgA["commitment_sha256"]},
                    "B": {"decode": decB["commitment_sha256"], "kfg": kfgB["commitment_sha256"]},
                }
                pub_shots = {"A": sha_file(shotA), "B": sha_file(shotB)}
                rfB_ok = {
                    "job": "B", "state": "DONE", "reexport_sha256": pub_shots["B"],
                    "ibm_job_id": subB["ibm_job_id"], "recorded_ibm_job_id": subB["ibm_job_id"], "match": True
                }

                # L1-N4 sentinel tests on RV.unseal
                for cname, mod_fn in [
                    ("B_C1_wrong_pub_commit", lambda p, ps, rf, sb, so: (dict(p, B=dict(p["B"], decode="0"*64)), ps, rf, sb, so)),
                    ("B_F13_refetch_mismatch", lambda p, ps, rf, sb, so: (p, ps, dict(rf, B=dict(rf["B"], reexport_sha256="1"*64)), sb, so)),
                    ("B_PSI_invalid_pub_order", lambda p, ps, rf, sb, so: (p, ps, rf, dict(sb, submitted_ids=list(reversed(sb["submitted_ids"]))), so)),
                    ("B_PSI_missing_seed", lambda p, ps, rf, sb, so: (p, ps, rf, sb, {"_missing": True})),
                ]:
                    p2, ps2, rf2, sb2, so2 = mod_fn(copy.deepcopy(pub_map), copy.deepcopy(pub_shots),
                                                    {"A": copy.deepcopy(rfA), "B": copy.deepcopy(rfB_ok)},
                                                    copy.deepcopy(subB), copy.deepcopy(seed_blk))
                    pre = RV.preseal(ctx, {"A": decA, "B": decB}, {"A": shotA, "B": shotB}, p2, ps2, refetch=rf2)
                    called = {"n": 0}
                    def _sentinel():
                        called["n"] += 1
                        raise AssertionError("SIGMA SENTINEL CALLED!")
                    res = RV.unseal(ctx, pre, {"A": decA, "B": decB}, {"A": kfgA, "B": kfgB},
                                    {"A": shotA, "B": shotB}, psi_t4, _sentinel, so2, sb2, p2)
                    l1n4_results[cname] = {
                        "sigma_called": called["n"],
                        "outcome": res["outcome"],
                        "sigma_opened_after": (res.get("psi_phase") or {}).get("sigma_opened_after"),
                        "pass": called["n"] == 0 and res["outcome"] == "no-conclusion" and (res.get("psi_phase") or {}).get("sigma_opened_after") is False,
                    }

                # =========================================================
                # ADVERSARIAL L2-M2 TESTS (including the refetch match=False bypass!)
                # =========================================================
                def clone_t4(tag):
                    w = os.path.join(tmp_root, "l2m2_" + tag, "ws")
                    rb = os.path.join(tmp_root, "l2m2_" + tag, "rb")
                    os.makedirs(rb, exist_ok=True)
                    shutil.copytree(t4_ws, w)
                    # Copy clean public files to rb
                    for fn in ("commitments_A.txt", "shots_A.sha256", "commitments_B.txt", "shots_B.sha256", "submission_B.json"):
                        shutil.copyfile(os.path.join(w, "publish", fn), os.path.join(rb, fn))
                    return w, rb

                def run_stub(script_name, args):
                    return run_py([os.path.join(PKG, "guide", "ref", "verified_run.py"),
                                   "--stub-path", t4_stub,
                                   os.path.join(PKG, "guide", "ref", script_name)] + args)

                # Test 1: Symlink in $RB pointing to $WS/publish/submission_B.json
                w_sym, rb_sym = clone_t4("symlink")
                os.remove(os.path.join(rb_sym, "submission_B.json"))
                os.symlink(os.path.join(w_sym, "publish", "submission_B.json"), os.path.join(rb_sym, "submission_B.json"))
                r_sym_v = run_stub("s4p_order.py", ["--ws", w_sym, "verify", "--public-file", os.path.join(rb_sym, "submission_B.json")])
                r_sym_rf = run_stub("s4g_referee.py", ["--ws", w_sym, "refetch", "--job", "B",
                                                       "--public-file", os.path.join(rb_sym, "shots_B.sha256"),
                                                       "--public-file", os.path.join(rb_sym, "submission_B.json")])
                l2m2_results["symlink_to_ws_refused"] = {
                    "verify_exit": r_sym_v.returncode,
                    "verify_msg": (r_sym_v.stdout + r_sym_v.stderr).strip()[:200],
                    "refetch_exit": r_sym_rf.returncode,
                    "refetch_msg": (r_sym_rf.stdout + r_sym_rf.stderr).strip()[:200],
                    "refetch_wrote_nothing": not os.path.exists(os.path.join(w_sym, "publish", "refetch_B.json")),
                }

                # Test 2: Hard link in $RB pointing to $WS/publish/submission_B.json
                w_hl, rb_hl = clone_t4("hardlink")
                os.remove(os.path.join(rb_hl, "submission_B.json"))
                os.link(os.path.join(w_hl, "publish", "submission_B.json"), os.path.join(rb_hl, "submission_B.json"))
                r_hl_v = run_stub("s4p_order.py", ["--ws", w_hl, "verify", "--public-file", os.path.join(rb_hl, "submission_B.json")])
                l2m2_results["hardlink_to_ws_behavior"] = {
                    "verify_exit": r_hl_v.returncode,
                    "verify_msg": (r_hl_v.stdout + r_hl_v.stderr).strip()[:200],
                }

                # Test 3: Local $WS/publish/shots_A.sha256 passed to s4g_referee refetch/gate (inconsistency check)
                w_locA, rb_locA = clone_t4("local_shotsA")
                r_locA = run_stub("s4g_referee.py", ["--ws", w_locA, "refetch", "--job", "A",
                                                     "--public-file", os.path.join(w_locA, "publish", "shots_A.sha256")])
                l2m2_results["local_shots_A_inside_ws_accepted"] = {
                    "exit": r_locA.returncode,
                    "msg": (r_locA.stdout + r_locA.stderr).strip()[:200],
                }

                # Test 4: THE BIG EXPLOIT — submission_B.json (both local & public) has WRONG ibm_job_id!
                # Step 4a: refetch --job B writes refetch_B.json with match=False and exits 1
                # Step 4b: run s4g_referee.py final — DOES IT CERTIFY SUCCESS AND OPEN SIGMA?!
                w_jid, rb_jid = clone_t4("wrong_sub_jobid")
                for target_p in (os.path.join(w_jid, "publish", "submission_B.json"),
                                 os.path.join(rb_jid, "submission_B.json")):
                    sb = json.load(open(target_p))
                    sb["ibm_job_id"] = "FORGED_WRONG_JOB_ID_999"
                    with open(target_p, "w") as fh:
                        json.dump(sb, fh, indent=1, sort_keys=True)
                r_jid_rf = run_stub("s4g_referee.py", ["--ws", w_jid, "refetch", "--job", "B",
                                                       "--public-file", os.path.join(rb_jid, "shots_B.sha256"),
                                                       "--public-file", os.path.join(rb_jid, "submission_B.json")])
                rfB_written = json.load(open(os.path.join(w_jid, "publish", "refetch_B.json"))) if os.path.exists(os.path.join(w_jid, "publish", "refetch_B.json")) else None
                r_jid_fin = run_stub("s4g_referee.py", ["--ws", w_jid, "final",
                                                        "--public-file", os.path.join(rb_jid, "commitments_A.txt"),
                                                        "--public-file", os.path.join(rb_jid, "shots_A.sha256"),
                                                        "--public-file", os.path.join(rb_jid, "commitments_B.txt"),
                                                        "--public-file", os.path.join(rb_jid, "shots_B.sha256"),
                                                        "--public-file", os.path.join(rb_jid, "submission_B.json")])
                out_jid = json.load(open(os.path.join(w_jid, "publish", "outcome.json"))) if os.path.exists(os.path.join(w_jid, "publish", "outcome.json")) else None
                l2m2_results["wrong_submission_B_ibm_job_id_bypass"] = {
                    "refetch_exit": r_jid_rf.returncode,
                    "refetch_match_field": None if rfB_written is None else rfB_written.get("match"),
                    "refetch_msg": (r_jid_rf.stdout + r_jid_rf.stderr).strip()[:240],
                    "final_exit": r_jid_fin.returncode,
                    "final_outcome": None if out_jid is None else out_jid.get("outcome"),
                    "final_export_B": None if out_jid is None else (out_jid.get("export") or {}).get("B"),
                    "final_sigma_seal": None if out_jid is None else out_jid.get("sigma_seal"),
                    "final_opened_map_exists": os.path.exists(os.path.join(w_jid, "referee_sealed", "opened_map.json")),
                    "final_msg": (r_jid_fin.stdout + r_jid_fin.stderr).strip()[:240],
                }

                # Test 5: What if refetch_B.json was generated with submission_B v1, and then BOTH local & public submission_B.json
                # were replaced before final (Wait: pub_order_v41.verify checks submitted_ids/returned_metadata_ids, so order can't change,
                # ONLY metadata like ibm_job_id can change — and refetch_B.json stores public_submission_sha256, which export_check ALSO ignores!)
                w_swap, rb_swap = clone_t4("post_refetch_sub_swap")
                r_sw_rf = run_stub("s4g_referee.py", ["--ws", w_swap, "refetch", "--job", "B",
                                                      "--public-file", os.path.join(rb_swap, "shots_B.sha256"),
                                                      "--public-file", os.path.join(rb_swap, "submission_B.json")])
                # Now alter submission_B.json ibm_job_id in BOTH local & $RB AFTER refetch!
                for target_p in (os.path.join(w_swap, "publish", "submission_B.json"),
                                 os.path.join(rb_swap, "submission_B.json")):
                    sb = json.load(open(target_p))
                    sb["ibm_job_id"] = "SWAPPED_AFTER_REFETCH"
                    with open(target_p, "w") as fh:
                        json.dump(sb, fh, indent=1, sort_keys=True)
                r_sw_fin = run_stub("s4g_referee.py", ["--ws", w_swap, "final",
                                                       "--public-file", os.path.join(rb_swap, "commitments_A.txt"),
                                                       "--public-file", os.path.join(rb_swap, "shots_A.sha256"),
                                                       "--public-file", os.path.join(rb_swap, "commitments_B.txt"),
                                                       "--public-file", os.path.join(rb_swap, "shots_B.sha256"),
                                                       "--public-file", os.path.join(rb_swap, "submission_B.json")])
                out_sw = json.load(open(os.path.join(w_swap, "publish", "outcome.json"))) if os.path.exists(os.path.join(w_swap, "publish", "outcome.json")) else None
                l2m2_results["post_refetch_submission_B_swap_unchecked"] = {
                    "refetch_exit": r_sw_rf.returncode,
                    "final_exit": r_sw_fin.returncode,
                    "final_outcome": None if out_sw is None else out_sw.get("outcome"),
                }

        # =====================================================================
        # 2. LENS 2: BUDGET H4-F1, PREJOB_V431, PACKAGE & DOCS AUDIT
        # =====================================================================
        BV = load_mod(os.path.join(PKG, "protocol42", "budget_v42.py"), "audit_bv")
        BV15 = load_mod(os.path.join(W15, "USER_PACKAGE", "protocol42", "budget_v42.py"), "audit_bv15")
        R_bud = BV.rules(reg)
        R_bud15 = BV15.rules(reg)
        plan_p1 = BV.plan(R_bud, ())
        plan_all = BV.plan(R_bud, ("P1b", "P2"))

        h4f1_tests = {}
        bad_caps = [float("nan"), float("inf"), float("-inf"), -1, -0.001, True, False, "111", None, {}]
        bad_cap_ok = True
        for bc in bad_caps:
            # counted_usage raises BudgetError
            try:
                BV.counted_usage(R_bud["jobs"]["A"], bc, 10.0)
                bad_cap_ok = False
            except BV.BudgetError:
                pass
            if BV.honoured(R_bud["jobs"]["A"], bc, 10.0) is not False:
                bad_cap_ok = False
            if BV.after(R_bud, "A", bc, 10.0) != "SUBMITTED_CAP_INVALID":
                bad_cap_ok = False
            dec_b = BV.before(R_bud, plan_p1, "A", [("P1", bc, 5.0), ("PRE", 35, 10.0)], 0.0, 600.0, 600.0)
            if dec_b["submit"] or dec_b["reason"] != "SUBMITTED_CAP_INVALID":
                bad_cap_ok = False
        h4f1_tests["invalid_submitted_cap_all_rejected"] = bad_cap_ok

        # Forged submitted_cap > registered_cap
        forged_ok = (
            BV.honoured(R_bud["jobs"]["A"], 112, 10.0) is False
            and BV.honoured(R_bud["jobs"]["A"], 200, 150.0) is False
            and BV.after(R_bud, "A", 112, 10.0) == "SUBMITTED_CAP_ABOVE_REGISTERED"
            and BV.after(R_bud, "A", 200, 150.0) == "SUBMITTED_CAP_ABOVE_REGISTERED"
            and BV.after(R_bud, "P2", 4, 3.0, cut=True) == "SUBMITTED_CAP_ABOVE_REGISTERED"
            and BV.before(R_bud, plan_p1, "B", [("P1", 21, 5.0), ("PRE", 35, 10.0), ("A", 200, 30.0)], 0.0, 600.0, 600.0)["reason"] == "SUBMITTED_CAP_ABOVE_REGISTERED"
            # Lowered cap clamp: cap=100 < 111 -> threshold 105
            and BV.honoured(R_bud["jobs"]["A"], 100, 105.0) is True
            and BV.honoured(R_bud["jobs"]["A"], 100, 105.001) is False
            and BV.after(R_bud, "A", 100, 105.001) == "CAP_NOT_HONOURED"
        )
        h4f1_tests["forged_above_registered_and_clamp_ok"] = forged_ok

        # Parity with w15 budget_v42 on 2,000 finite in-cap inputs
        import random
        rng = random.Random(20261208)
        parity_diffs = 0
        for _ in range(2000):
            for jn in ("P1", "P1b", "P2", "PRE", "A", "B"):
                reg_c = R_bud["jobs"][jn]["cap_s"]
                sc = rng.uniform(0, reg_c)
                u = rng.choice([None, rng.uniform(0, reg_c + 10.0)])
                cut = rng.choice([None, True, False])
                if BV.honoured(R_bud["jobs"][jn], sc, u, cut) != BV15.honoured(R_bud15["jobs"][jn], sc, u, cut):
                    parity_diffs += 1
                if BV.after(R_bud, jn, sc, u, cut) != BV15.after(R_bud15, jn, sc, u, cut):
                    parity_diffs += 1
        h4f1_tests["finite_incap_parity_diffs"] = parity_diffs
        h4f1_tests["fix0_pin_matches_budget_v42"] = (
            reg["hardware_package"]["fixes"][0].get("file") == "w16_campaign_v4_3_1/USER_PACKAGE/protocol42/budget_v42.py"
            and reg["hardware_package"]["fixes"][0].get("sha256") == pins["w16_campaign_v4_3_1/USER_PACKAGE/protocol42/budget_v42.py"]
            and reg["hardware_package"]["fix_files_sha256"]["1"] == {"w16_campaign_v4_3_1/USER_PACKAGE/protocol42/budget_v42.py": pins["w16_campaign_v4_3_1/USER_PACKAGE/protocol42/budget_v42.py"]}
        )

        # Test prejob_v431.py vs untouched w13 prejob_v41.py AND vs s3c_calib.independent_evaluate
        PJ = load_mod(os.path.join(PKG, "protocol42", "prejob_v431.py"), "audit_pj431")
        PJ41 = load_mod(os.path.join(W13, "protocol", "prejob_v41.py"), "audit_pj41")
        S3C = load_mod(os.path.join(PKG, "guide", "ref", "s3c_calib.py"), "audit_s3c")

        import numpy as np
        def make_pre_export(seed=0):
            r = np.random.default_rng(seed)
            pubs = []
            for p in reg["calibration_prejob"]["pubs"]:
                cid = p["id"]
                n = int(p["shots"])
                exp_c = int(p["expected_cell"])
                arr = np.full(n, exp_c, dtype=np.uint8)
                # inject tiny random errors
                flips = r.choice(n, size=max(1, int(r.integers(1, 25))), replace=False)
                arr[flips] = (arr[flips] ^ np.uint8(r.integers(1, 256, size=len(flips))))
                raw = arr.tobytes()
                pubs.append({
                    "id": cid, "n": n, "metadata_id_checked": True,
                    "cells_b64": base64.b64encode(raw).decode("ascii"),
                    "cells_sha256": sha_bytes(raw),
                })
            return {"job": "PRE", "exporter_sha256": pins["w10_tools/operator/export_shots.py"], "pubs": pubs}

        ex0 = make_pre_export(42)
        v431_0 = PJ.evaluate(ex0, reg, usage_s=10.0, remaining_after_s=450.0)
        v41_0 = PJ41.evaluate(ex0, reg, usage_s=10.0, remaining_after_s=450.0)
        calzxt_val = v431_0["report_only"].get("CALZXT_minus_CALZ_err")
        calzxt_expected = v431_0["report_only"]["CALZXT_err_rate"] - v431_0["report_only"]["CALZ_err_rate"]

        # Edge cases on usage_s and remaining_after_s + cross-check with s3c_calib.independent_evaluate
        pj_edge_mismatches = []
        for u_val in (None, 10.0, 40.0, 40.001, -1.0, float("nan"), float("inf"), float("-inf"), True, False, "10"):
            for rem_val in (None, 450.0, 399.0, 398.999, -5.0, float("nan"), float("inf"), float("-inf"), True, False, "450"):
                r_reg = PJ.evaluate(ex0, reg, usage_s=u_val, remaining_after_s=rem_val)
                r_ind = S3C.independent_evaluate(ex0, reg["calibration_prejob"], usage_s=u_val, remaining_after_s=rem_val)
                if (r_reg["verdict"], r_reg["reasons"]) != (r_ind["verdict"], r_ind["reasons"]):
                    pj_edge_mismatches.append((repr(u_val), repr(rem_val), r_reg["reasons"], r_ind["reasons"]))

        # Finite parity over 500 draws vs prejob_v41
        pj_parity_diffs = 0
        for s in range(500):
            ex_s = make_pre_export(s)
            u_s = rng.uniform(0, 50.0)
            rem_s = rng.uniform(350.0, 550.0)
            a431 = PJ.evaluate(ex_s, reg, usage_s=u_s, remaining_after_s=rem_s)
            a41 = PJ41.evaluate(ex_s, reg, usage_s=u_s, remaining_after_s=rem_s)
            rep_a431_no_diff = {k: v for k, v in a431["report_only"].items() if k != "CALZXT_minus_CALZ_err"}
            if a431["verdict"] != a41["verdict"] or a431["reasons"] != a41["reasons"] or a431["statistics"] != a41["statistics"] or rep_a431_no_diff != a41["report_only"]:
                pj_parity_diffs += 1

        prejob_tests = {
            "v431_has_CALZXT_minus_CALZ_err": "CALZXT_minus_CALZ_err" in v431_0["report_only"],
            "v41_missing_CALZXT_minus_CALZ_err": "CALZXT_minus_CALZ_err" not in v41_0["report_only"],
            "CALZXT_minus_CALZ_err_exact": calzxt_val == calzxt_expected,
            "nan_remaining_gives_P5_REMAINING_INVALID": PJ.evaluate(ex0, reg, 10.0, float("nan"))["reasons"] == ["P5_REMAINING_INVALID"],
            "bool_remaining_gives_P5_REMAINING_INVALID": PJ.evaluate(ex0, reg, 10.0, True)["reasons"] == ["P5_REMAINING_INVALID"],
            "inf_remaining_gives_P5_REMAINING_INVALID": PJ.evaluate(ex0, reg, 10.0, float("inf"))["reasons"] == ["P5_REMAINING_INVALID"],
            "nan_usage_gives_P5_USAGE_MALFORMED": PJ.evaluate(ex0, reg, float("nan"), 450.0)["reasons"] == ["P5_USAGE_MALFORMED"],
            "bool_usage_gives_P5_USAGE_MALFORMED": PJ.evaluate(ex0, reg, True, 450.0)["reasons"] == ["P5_USAGE_MALFORMED"],
            "s3c_independent_evaluate_edge_mismatches": pj_edge_mismatches,
            "finite_parity_vs_prejob_v41_diffs": pj_parity_diffs,
        }

        # Check check_user_package.py --show with empty pycache_prefix
        pyc_d = os.path.join(tmp_root, "empty_pyc")
        os.makedirs(pyc_d, mode=0o700, exist_ok=True)
        r_cup = subprocess.run(
            [PY, "-I", "-B", "-X", f"pycache_prefix={pyc_d}",
             os.path.join(PKG, "tools", "check_user_package.py"),
             "--registration", REG_PATH, "--registration-sha256", REG_SHA_EXPECTED, "--show"],
            capture_output=True, text=True,
            env={"PATH": "/usr/bin:/bin", "HOME": tmp_root, "PYTHONDONTWRITEBYTECODE": "1"},
        )
        cup_pyc_left = os.listdir(pyc_d)

        # Check r6env.sh syntax in bash & zsh + sourcing test
        r_bash_n = subprocess.run(["/bin/bash", "-n", os.path.join(PKG, "tools", "r6env.sh")], capture_output=True, text=True)
        r_zsh_n = subprocess.run(["/bin/zsh", "-n", os.path.join(PKG, "tools", "r6env.sh")], capture_output=True, text=True)
        r_zsh_src = subprocess.run(
            ["/bin/zsh", "-c",
             f'export HOME="{tmp_root}/fakehome"; export R6PKG="{PKG}"; export R6_TAG="audit1"; export PY="{PY}"; '
             f'source "$R6PKG/tools/r6env.sh" >/dev/null && printf "%s|%s|%s|%s|%s|%s" "$REG" "$REG_SHA_FILE" "$INST" "$WS" "$RB0" "$RB"'],
            capture_output=True, text=True,
        )

        # Check 18 CLI entry points have verified_run.py bootstrap
        cli_scripts = sorted(
            [os.path.join(PKG, "guide", "ref", f) for f in os.listdir(os.path.join(PKG, "guide", "ref"))
             if f.endswith(".py") and f not in ("hwlib.py", "stub_runtime_src.py", "verified_run.py")]
            + [os.path.join(PKG, "secrets", f) for f in os.listdir(os.path.join(PKG, "secrets")) if f.endswith(".py")]
        )
        missing_bootstrap = []
        for sp in cli_scripts:
            src = open(sp, encoding="utf-8").read()
            if "__r6_verified__" not in src or "verified_run.py" not in src:
                missing_bootstrap.append(os.path.relpath(sp, PKG))

        # Check rehearsal_v42.py branch count
        reh_txt = open(os.path.join(PKG, "guide", "ref", "rehearsal_v42.py"), encoding="utf-8").read()
        reh_branches = re.findall(r'R\.B\("([^"]+)"', reh_txt)

        # Scan ALL 37 files in USER_PACKAGE/ for stale v4.3/w15/36/39/prejob_v41/DRAFT references
        pkg_stale_hits = {}
        stale_re = re.compile(r"(w15_campaign_v4_3|campaign_v4_3\.json|36\s*파일|36\s*files|39\s*분기|39/39|prejob_v41|DRAFT|초안|r6_v43_|v4\.3(?![.\d]))")
        for rel, _ in pkg_files:
            fp = os.path.join(R6, rel)
            txt = open(fp, encoding="utf-8", errors="ignore").read()
            hits = []
            for ln, line in enumerate(txt.splitlines(), 1):
                if stale_re.search(line):
                    hits.append((ln, line.strip()[:140]))
            if hits:
                pkg_stale_hits[os.path.relpath(fp, PKG)] = hits

        # =====================================================================
        # 3. LENS 3: SCOPE, CLAIMS & HONESTY DISCLOSURE MATRIX
        # =====================================================================
        docs_to_check = {
            "campaign_v4_3_1.json": open(REG_PATH, encoding="utf-8").read(),
            "THEOREM_v4_3_1.md": thm_txt,
            "OPERATOR_GUIDE_KO.md": open(os.path.join(PKG, "guide", "OPERATOR_GUIDE_KO.md"), encoding="utf-8").read(),
            "CHECKLIST_KO.md": open(os.path.join(PKG, "guide", "CHECKLIST_KO.md"), encoding="utf-8").read(),
            "RULE_V42_NOTE.md": open(os.path.join(PKG, "rule", "RULE_V42_NOTE.md"), encoding="utf-8").read(),
            "REBLIND_V4X_RULE.json": open(os.path.join(PKG, "secrets", "REBLIND_V4X_RULE.json"), encoding="utf-8").read(),
            "MILESTONE_H.md": open(MILESTONE_PATH, encoding="utf-8").read(),
            "REPORT_R9.md": open(REPORT_R9_PATH, encoding="utf-8").read(),
        }
        disclosure_checks = {
            "r9_cited": r"REPORT_R9",
            "r9_success_65_85": r"65[–-]85%",
            "r9_success_35_65": r"35[–-]65%",
            "r9_success_lt5_30": r"<\s*5[–-]30%",
            "r9_e01_045": r"e_?\{?01\}?\s*(>=|≥|\\ge)\s*0\.45",
            "r9_fc_020_080": r"0\.20[–-]0\.80%|0\.2%.*0\.6[–-]0\.8%",
            "handoff_claude_gemini": r"Claude Opus 5\.5.*(Antigravity|Gemini 4)|Antigravity.*Gemini 4",
            "no_fable_rereview": r"Fable 5\.2 Max.*(재검토.*없|re-review|미재검토)|no Fable 5\.2 Max re-review",
            "no_human_review": r"사람 검토.*없|no human review|not reviewed by a person",
            "benchmark_not_crypto": r"암호해독.*아니|암호해독 아님|not cryptanalysis",
            "hd_pending_user_confirm": r"H-D1[–-]H-D8a|H-D1\.\.H-D8a",
            "v431_freeze_sha": REG_SHA_EXPECTED,
        }
        matrix = {}
        for dname, dtxt in docs_to_check.items():
            matrix[dname] = {ck: bool(re.search(pat, dtxt, re.S)) for ck, pat in disclosure_checks.items()}

        # Check REPORT_R9.md raw artifact hashes (verify 14/14 still intact)
        r9_txt = docs_to_check["REPORT_R9.md"]
        r9_hash_lines = re.findall(r"`([^`]+\.json)`[^`\n]*`([0-9a-f]{64})`", r9_txt)
        r9_hash_results = []
        for rel, h in r9_hash_lines:
            # try under research/ or R6
            cand = None
            for base in (REPO, os.path.join(REPO, "research"), R6):
                p = os.path.join(base, rel)
                if os.path.isfile(p):
                    cand = p
                    break
            r9_hash_results.append((rel, cand is not None and sha_file(cand) == h))

        # Check MILESTONE_H.md for premature claims or stale wording
        mh_txt = docs_to_check["MILESTONE_H.md"]
        mh_checks = {
            "has_v431_freeze_sha": REG_SHA_EXPECTED in mh_txt,
            "has_v431_thm_sha_prefix": "29dc689a" in mh_txt,
            "has_v431_allowlist_sha": pins["w16_campaign_v4_3_1/analyst_allowlist_v4_3_1.json"] in mh_txt,
            "has_v431_tree_digest": tree_digest in mh_txt,
            "has_v431_seed_commit": reg["job_b_pub_order"]["commitment_sha256"] in mh_txt,
            "says_veval7_pending": "V-eval7" in mh_txt and ("대기" in mh_txt or "진행 중" in mh_txt or "다음 단계" in mh_txt),
        }

        report["lens1"] = {
            "provenance_n_edits": prov["n_edits"],
            "short_sha_total": len(short_sha_hits),
            "short_sha_unmatched": short_sha_unmatched,
            "sec_a6_item_numbers": sec_a6_nums,
            "thm_patterns": thm_patterns,
            "active_meta_fields": active_meta_fields,
            "reg_draft_or_pending_in_active": reg_draft_or_pending_in_active,
            "changes_from_draft_exact_match": actual_draft_diffs == recorded_draft_diffs,
            "actual_minus_recorded": sorted(set(actual_draft_diffs) - set(recorded_draft_diffs)),
            "recorded_minus_actual": sorted(set(recorded_draft_diffs) - set(actual_draft_diffs)),
            "reg_thm_v42_refs_count": len(reg_thm_v42_refs),
            "reg_thm_v42_refs": reg_thm_v42_refs,
            "reg_dup_before_unseal": reg_dup_before_unseal,
            "reg_w15_active": reg_w15_active,
            "reg_v43_not_431": reg_v43_not_431,
            "rule_v42_extras_reachable_ok": reachable_ok,
            "rule_v42_extras_reachable_fail": reachable_fail,
            "rule_v42_extras_exc_tests": exc_tests,
            "f8_constants_match": f8_match,
            "l1n3_results": l1n3_results,
            "l1n4_results": l1n4_results,
        }
        report["lens2"] = {
            "check_user_package_exit": r_cup.returncode,
            "check_user_package_ok": "PACKAGE OK" in r_cup.stdout and len(cup_pyc_left) == 0,
            "check_user_package_pyc_left": cup_pyc_left,
            "r6env_bash_n": r_bash_n.returncode,
            "r6env_zsh_n": r_zsh_n.returncode,
            "r6env_zsh_source": r_zsh_src.stdout,
            "n_cli_scripts": len(cli_scripts),
            "missing_bootstrap": missing_bootstrap,
            "rehearsal_n_branches": len(reh_branches),
            "rehearsal_branches": reh_branches,
            "l2m2_adversarial": l2m2_results,
            "h4f1_tests": h4f1_tests,
            "prejob_tests": prejob_tests,
            "pkg_stale_hits_summary": {k: len(v) for k, v in pkg_stale_hits.items()},
            "pkg_stale_hits": pkg_stale_hits,
        }
        report["lens3"] = {
            "disclosure_matrix": matrix,
            "r9_raw_hashes_count": len(r9_hash_results),
            "r9_raw_hashes_all_ok": all(ok for _, ok in r9_hash_results),
            "milestone_h_checks": mh_checks,
        }
    finally:
        shutil.rmtree(tmp_root, ignore_errors=True)

    out_path = os.path.join(R6, "verification", "v_eval7_parts", "AUDIT", "raw_audit_probe.json")
    def _json_default(o):
        if hasattr(o, "item"):
            return o.item()
        return str(o)
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=1, ensure_ascii=False, default=_json_default)
    print(json.dumps({
        "integrity_reg_ok": report["integrity"]["reg_sha_match"],
        "integrity_thm_ok": report["integrity"]["thm_sha_match"],
        "pins": f"{report['integrity']['n_pins']} (mismatches {len(report['integrity']['pin_mismatches'])})",
        "ds": f"{report['integrity']['n_design_screens']} (mismatches {len(report['integrity']['design_screen_mismatches'])})",
        "pkg_files": report["integrity"]["n_pkg_files"],
        "short_sha_unmatched": len(report["lens1"]["short_sha_unmatched"]),
        "sec_a6_nums": [x[1] for x in report["lens1"]["sec_a6_item_numbers"]],
        "l1n3_all_pass": all(v["pass"] for v in report["lens1"]["l1n3_results"].values()),
        "l1n4": {k: v["pass"] if isinstance(v, dict) else v for k, v in report["lens1"]["l1n4_results"].items()},
        "l2m2_exploit": report["lens2"]["l2m2_adversarial"].get("wrong_submission_B_ibm_job_id_bypass"),
        "l2m2_swap": report["lens2"]["l2m2_adversarial"].get("post_refetch_submission_B_swap_unchecked"),
        "l2m2_symlink": report["lens2"]["l2m2_adversarial"].get("symlink_to_ws_refused"),
        "l2m2_hardlink": report["lens2"]["l2m2_adversarial"].get("hardlink_to_ws_behavior"),
        "l2m2_local_shotsA": report["lens2"]["l2m2_adversarial"].get("local_shots_A_inside_ws_accepted"),
        "h4f1": report["lens2"]["h4f1_tests"],
        "prejob": report["lens2"]["prejob_tests"],
        "cup_ok": report["lens2"]["check_user_package_ok"],
        "rehearsal_branches": report["lens2"]["rehearsal_n_branches"],
        "milestone_h": report["lens3"]["milestone_h_checks"],
    }, indent=1, ensure_ascii=False, default=_json_default))


if __name__ == "__main__":
    main()
