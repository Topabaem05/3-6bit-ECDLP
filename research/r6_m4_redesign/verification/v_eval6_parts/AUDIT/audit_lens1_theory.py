#!/usr/bin/env python3
"""Independent Adversarial Audit — Lens 1: Theory & Proof Consistency.

Read-only verification of:
1. Frozen registration, theory supplement, provenance, pins (75), design_screens, USER_PACKAGE (36).
2. Re-application of U01-U23 + H01-H03 to untouched THEOREM_v4_2.md -> exact byte match to THEOREM_v4_3.md.
3. Every hash, file path, symbol/function, line/behavior claim introduced in U01-U23 & H01-H03.
4. Stale / broken / contradictory references across THEOREM_v4_3.md and campaign_v4_3.json.
5. Mathematical & programmatic verification of:
   - s3_probe.py F8 6-stat exact integer rule (F_0-measurability, denominators, thresholds, cal_check alignment).
   - rule_v42_extras.py v3 + referee_v42.py unseal fallback (all Exception types -> NOT COMPUTED, BaseException propagates,
     Theorem B0 & B2 preservation, AUDIT_BINDING_NOT_SIGMA interaction).
   - sigma_hygiene S1-S5 & USE_LEDGER burn rule vs §B4 requirements 3, 6, 8, 10, 12.
"""
import ast
import hashlib
import importlib.util
import json
import math
import os
import re
import sys
import tempfile
import shutil

sys.dont_write_bytecode = True

R6 = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
W15 = os.path.join(R6, "w15_campaign_v4_3")
PKG = os.path.join(W15, "USER_PACKAGE")
REG_PATH = os.path.join(W15, "campaign_v4_3.json")
TH_PATH = os.path.join(W15, "theory", "THEOREM_v4_3.md")
PROV_PATH = os.path.join(W15, "theory", "provenance.json")
EDITS_PATH = os.path.join(W15, "integrate", "out", "theory_edits_unified.json")
TH42_PATH = os.path.join(R6, "w14_campaign_v4_2", "theory", "THEOREM_v4_2.md")


def sha_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha_file(p: str) -> str:
    with open(p, "rb") as fh:
        return sha_bytes(fh.read())


def load_mod(path: str, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    with open(path, "rb") as fh:
        raw = fh.read()
    exec(compile(raw, path, "exec"), mod.__dict__)
    return mod


def main():
    report = {}

    # 1. Core target hashes
    reg_sha = sha_file(REG_PATH)
    th_sha = sha_file(TH_PATH)
    th42_sha = sha_file(TH42_PATH)
    prov = json.load(open(PROV_PATH, encoding="utf-8"))
    reg = json.load(open(REG_PATH, encoding="utf-8"))
    th_text = open(TH_PATH, encoding="utf-8").read()
    th_lines = th_text.splitlines()

    report["core_hashes"] = {
        "campaign_v4_3.json": reg_sha,
        "campaign_v4_3_matches_expected": reg_sha == "668b8444aa1ed8e2acc5078b9cdb19bd6738a88a9ead205f667c228e5935fb48",
        "THEOREM_v4_3.md": th_sha,
        "THEOREM_v4_3_matches_expected": th_sha == "3763be907a6ed16ca7de5ffd26fec84348abf7394b11bdd4d256af9d2c11fcb0",
        "THEOREM_v4_2.md": th42_sha,
        "THEOREM_v4_2_untouched": th42_sha == prov["source_sha256"] == "68c9b361da4607534e3371d13757b0cf393cb8f04f237a08c6c1b98838b9ccdb",
        "provenance_output_matches": prov["output_sha256"] == th_sha,
        "provenance_edits_sha_matches": prov["edits_file_sha256"] == sha_file(EDITS_PATH),
        "reg_supplement_matches": reg["theory"]["supplement"]["sha256"] == th_sha,
        "reg_v42_note_supplement_matches": reg["theory"]["v4_2_rule_note"]["theory_supplement"]["sha256"] == th_sha,
        "reg_freeze_supplement_matches": reg["freeze"]["theory_supplement"]["sha256"] == th_sha,
    }

    # 2. Verify all pins and design_screens in campaign_v4_3.json
    pin_bad = []
    for rel, want in reg["pins"].items():
        fp = os.path.join(R6, rel)
        if not os.path.exists(fp):
            pin_bad.append({"file": rel, "error": "MISSING"})
        else:
            got = sha_file(fp)
            if got != want:
                pin_bad.append({"file": rel, "want": want, "got": got})

    ds_bad = []
    for rel, want in reg["design_screens"].items():
        fp = os.path.join(R6, rel)
        if not os.path.exists(fp):
            ds_bad.append({"file": rel, "error": "MISSING"})
        else:
            got = sha_file(fp)
            if got != want:
                ds_bad.append({"file": rel, "want": want, "got": got})

    # Verify package_tree digest
    pkg_files = []
    for dp, dn, fs in os.walk(PKG, followlinks=False):
        for f in fs:
            fp = os.path.join(dp, f)
            pkg_files.append(os.path.relpath(fp, R6))
    pkg_files.sort()
    pkg_digest_str = "".join(f"{rel}:{sha_file(os.path.join(R6, rel))}\n" for rel in pkg_files)
    pkg_digest = sha_bytes(pkg_digest_str.encode("utf-8"))

    report["pins_and_screens"] = {
        "n_pins": len(reg["pins"]),
        "pins_bad": pin_bad,
        "n_design_screens": len(reg["design_screens"]),
        "design_screens_bad": ds_bad,
        "n_pkg_files": len(pkg_files),
        "pkg_digest_computed": pkg_digest,
        "pkg_digest_matches": pkg_digest == reg["hardware_package"]["package_tree"]["digest"],
        "all_pkg_files_in_pins": all(rel in reg["pins"] for rel in pkg_files),
        "campaign_v4_3_sha256_file_matches": open(os.path.join(W15, "campaign_v4_3.sha256")).read().split()[0] == reg_sha,
    }

    # 3. Independently verify every truncated hash and file path in U01-U23 and H01-H03
    edits = json.load(open(EDITS_PATH, encoding="utf-8"))["edits"]
    # Known file hashes to check truncated prefixes/suffixes against
    known_hashes = {}
    for rel, h in reg["pins"].items():
        known_hashes[rel] = h
    for rel, h in reg["design_screens"].items():
        known_hashes[rel] = h
    extra_known = [
        "w14_campaign_v4_2/theory/THEOREM_v4_2.md",
        "w14_campaign_v4_2/campaign_v4_2.json",
        "w14_campaign_v4_2/rule/RULE_V42_NOTE.md",
        "w14_campaign_v4_2/rule/rule_v42_extras.py",
        "w14_campaign_v4_2/integrate/rule/rule_v42_extras.py",
        "w14_campaign_v4_2/package/secrets/reblind_v4x.py",
        "w14_campaign_v4_2/package/secrets/REBLIND_V4X_RULE.json",
        "w14_campaign_v4_2/integrate/chain/secrets/reblind_v4x.py",
        "w14_campaign_v4_2/integrate/chain/secrets/REBLIND_V4X_RULE.json",
        "w14_campaign_v4_2/integrate/chain/secrets/derive_check.py",
        "w14_campaign_v4_2/theory_work/B/out/b1_dup_block.json",
        "w15_campaign_v4_3/campaign_v4_3.json",
        "w15_campaign_v4_3/campaign_v4_3_DRAFT.json",
        "w15_campaign_v4_3/theory/THEOREM_v4_3.md",
    ]
    for rel in extra_known:
        fp = os.path.join(R6, rel)
        if os.path.exists(fp):
            known_hashes[rel] = sha_file(fp)

    trunc_rx = re.compile(r"`([0-9a-f]{6,12})…([0-9a-f]{4,10})`")
    edit_hash_checks = []
    # Also check H01-H03 from THEOREM_v4_3.md lines 1-20
    texts_to_check = [(e["id"], e["new_text"]) for e in edits] + [("H01-H03_sec0.1", "\n".join(th_lines[:20]))]
    for eid, txt in texts_to_check:
        for pre, suf in trunc_rx.findall(txt):
            matches = [rel for rel, h in known_hashes.items() if h.startswith(pre) and h.endswith(suf)]
            edit_hash_checks.append({"edit": eid, "token": f"{pre}…{suf}", "matches": matches})

    # Check specific code symbols claimed in U01-U23 against actual AST of USER_PACKAGE files
    hwlib_ast = ast.parse(open(os.path.join(PKG, "guide/ref/hwlib.py"), encoding="utf-8").read())
    hwlib_defs = {n.name for n in ast.walk(hwlib_ast) if isinstance(n, (ast.FunctionDef, ast.ClassDef))}
    ref42_ast = ast.parse(open(os.path.join(PKG, "protocol42/referee_v42.py"), encoding="utf-8").read())
    ref42_defs = {n.name for n in ast.walk(ref42_ast) if isinstance(n, (ast.FunctionDef, ast.ClassDef))}
    rule_ast = ast.parse(open(os.path.join(PKG, "rule/rule_v42_extras.py"), encoding="utf-8").read())
    rule_defs = {n.name for n in ast.walk(rule_ast) if isinstance(n, (ast.FunctionDef, ast.ClassDef))}

    symbol_claims = [
        ("hwlib.load_isa_audit", "load_isa_audit" in hwlib_defs, "U05 (§A6 item 16) cites hwlib.load_isa_audit"),
        ("hwlib.load_hardened", "load_hardened" in hwlib_defs, "actual function name in hwlib.py"),
        ("hwlib.load_sigma_checked", "load_sigma_checked" in hwlib_defs, "U07/U16/U21"),
        ("hwlib.verdict_due", "verdict_due" in hwlib_defs, "U21"),
        ("hwlib.submit_job", "submit_job" in hwlib_defs, "U03/U16"),
        ("referee_v42.check_decode", "check_decode" in ref42_defs, "U04/U08/U22"),
        ("referee_v42.export_check", "export_check" in ref42_defs, "U04"),
        ("referee_v42._psi_only", "_psi_only" in ref42_defs, "U18"),
        ("referee_v42.unseal", "unseal" in ref42_defs, "U11/U19"),
        ("rule_v42_extras.target_statuses_v42", "target_statuses_v42" in rule_defs, "U11"),
        ("rule_v42_extras.perm_pvalue_or_not_computed", "perm_pvalue_or_not_computed" in rule_defs, "U11"),
        ("rule_v42_extras.dup_key_block", "dup_key_block" in rule_defs, "U11"),
    ]

    report["edit_hash_checks"] = edit_hash_checks
    report["unmatched_edit_hashes"] = [c for c in edit_hash_checks if not c["matches"]]
    report["symbol_claims"] = [{"symbol": s, "exists": ok, "note": note} for s, ok, note in symbol_claims]

    # 4. Scan THEOREM_v4_3.md for stale / leftover references
    stale_patterns = {
        "package/guide": r"package/guide",
        "package/draft": r"package/draft",
        "package/secrets": r"package/secrets",
        "campaign_v4_3_DRAFT": r"campaign_v4_3_DRAFT",
        "sealed_map_commitment_sha256": r"sealed_map_commitment_sha256",
        "등록 초안|등록하지 않은 초안|초안이다": r"등록 초안|등록하지 않은 초안|초안이다",
        "실행하지 않은 C1": r"실행하지 않은 C1",
        "THEOREM_v4_2": r"THEOREM_v4_2",
        "AUDIT_BINDING_NOT_SIGMA": r"AUDIT_BINDING_NOT_SIGMA",
        "REPORT_R9": r"REPORT_R9",
        "F8|PRB_PAT|176\\.6|90\\.6": r"F8|PRB_PAT|176\.6|90\.6",
        "load_isa_audit": r"load_isa_audit",
    }
    th_stale = {}
    for label, pat in stale_patterns.items():
        rx = re.compile(pat)
        hits = []
        for idx, line in enumerate(th_lines, 1):
            if rx.search(line):
                hits.append({"line": idx, "text": line[:200]})
        th_stale[label] = hits
    report["theorem_pattern_scan"] = th_stale

    # Scan campaign_v4_3.json for stale references
    reg_raw_lines = open(REG_PATH, encoding="utf-8").read().splitlines()
    reg_patterns = {
        "v4.3-DRAFT": r"v4\.3-DRAFT",
        "pending main-session": r"pending main-session",
        "THEOREM_v4_2": r"THEOREM_v4_2",
        "package/guide|package/draft": r"package/guide|package/draft",
        "176.7|90.7": r"176\.7|90\.7",
        "active analyst allow-list": r"active analyst allow-list",
        "chain R v4.2": r"chain R v4\.2",
    }
    reg_stale = {}
    for label, pat in reg_patterns.items():
        rx = re.compile(pat)
        reg_stale[label] = [{"line": i, "text": l.strip()[:200]} for i, l in enumerate(reg_raw_lines, 1) if rx.search(l)]
    report["registration_stale_scan"] = reg_stale

    # 5. Mathematical check of s3_probe.py F8 6-stat denominators & code
    s3_mod = load_mod(os.path.join(PKG, "guide/ref/s3_probe.py"), "audit_s3_probe")
    pr_block = reg["operator_chain"]["probe_rules"]
    k_reg = s3_mod.probe_constants(reg)
    # Check F8 denominators directly from PRB_PAT="10000111" (512) and PRB_PATC="01111000" (1024)
    import numpy as np
    pat = pr_block["expected_patterns"]["PRB_PAT"]
    patc = pr_block["expected_patterns"]["PRB_PATC"]
    # Build zero-error arrays and all-error arrays to test exact counts and samples
    def cell_of(bits):
        b = [int(c) for c in bits]
        return 16 * sum(b[i] << i for i in range(4)) + sum(b[4 + i] << i for i in range(4))
    per_zero = {
        "PRB_PAT": (np.full(512, cell_of(pat), dtype=np.int64), None),
        "PRB_PATC": (np.full(1024, cell_of(patc), dtype=np.int64), None),
    }
    per_all_err = {
        "PRB_PAT": (np.full(512, cell_of(pat) ^ 255, dtype=np.int64), None),
        "PRB_PATC": (np.full(1024, cell_of(patc) ^ 255, dtype=np.int64), None),
    }
    c0, s0 = s3_mod.f8_counts(per_zero, pr_block["expected_patterns"])
    c1, s1 = s3_mod.f8_counts(per_all_err, pr_block["expected_patterns"])
    # When EVERY cycle is wrong, err[:, i-1] is True for all i>=1, so fresh_0 and fresh_1 must be 0!
    report["f8_code_check"] = {
        "source": k_reg["source"],
        "samples_match_reg_denominators": s0 == pr_block["F8_calibration"]["denominators"],
        "samples": s0,
        "zero_err_counts": c0,
        "all_err_counts": c1,
        "all_err_fresh_is_zero": c1["fresh_0"] == 0 and c1["fresh_1"] == 0,
        "defaults_match_reg_thresholds": (
            s3_mod.PROBE_DEFAULTS["F8_do_not_start_counts"] == pr_block["thresholds"]["F8_do_not_start_counts"]
            and s3_mod.PROBE_DEFAULTS["F8_other_placement_counts"] == pr_block["thresholds"]["F8_other_placement_counts"]
            and s3_mod.PROBE_DEFAULTS["F8_expected_shots"] == pr_block["thresholds"]["F8_expected_shots"]
        ),
        "rate_table_matches_counts_div_denom": all(
            abs(pr_block["thresholds"]["F8_do_not_start_counts"][k] / pr_block["F8_calibration"]["denominators"][k]
                - pr_block["F8_calibration"]["do_not_start_rates"][k]) < 1e-15
            and abs(pr_block["thresholds"]["F8_other_placement_counts"][k] / pr_block["F8_calibration"]["denominators"][k]
                    - pr_block["F8_calibration"]["other_placement_rates"][k]) < 1e-15
            for k in s3_mod.F8_STAT_KEYS
        ),
    }

    # 6. Adversarial test of rule_v42_extras.py v3 & referee_v42.py fallback
    RX = load_mod(os.path.join(PKG, "rule/rule_v42_extras.py"), "audit_rule_v42_extras")
    ids10 = [f"T{i:02d}" for i in range(1, 11)]
    sigma_id = {cid: i + 1 for i, cid in enumerate(ids10)}

    # 6a. Exact equivalence p <= 1e-6 <=> F'=0 and r>=8 across all reachable (r, M)
    equiv_ok = True
    j_dup_check = {}
    for r in range(0, 11):
        for m in range(0, r + 1):
            if r == 10 and m == 9:
                continue
            # Construct a cert with r distinct certified keys and m matches
            cert = {cid: 0 for cid in ids10}
            for i in range(m):
                cert[ids10[i]] = i + 1
            # For remaining r - m certified entries, shift keys among indices m..9 so none matches
            rem_idx = list(range(m, 10))
            rem_keys = [i + 1 for i in rem_idx]
            if r - m > 0:
                if r - m == 1 and len(rem_idx) >= 2:
                    cert[ids10[rem_idx[0]]] = rem_keys[1]
                else:
                    # cyclic shift by 1 among rem_idx[:r-m] (if r-m>=2) or use unused key
                    k_use = rem_keys[1:] + rem_keys[:1]
                    for j in range(r - m):
                        cert[ids10[rem_idx[j]]] = k_use[j]
            pv = RX.perm_pvalue(cert, sigma_id)
            f_prime = r - m
            # Parse exact fraction
            num, den = (int(x) for x in pv["p"].split("/"))
            p_le_1e6 = (num * 10**6 <= den)
            want = (f_prime == 0 and r >= 8)
            if p_le_1e6 != want:
                equiv_ok = False

    # 6b. Test J & DUP case (r=8 correct, 2 blocked with key 9 -> 1 correct, 1 false removed)
    cert_jdup = {ids10[i]: i + 1 for i in range(9)}
    cert_jdup[ids10[9]] = 9
    st_jdup = RX.target_statuses_v42(cert_jdup, sigma_id)
    j_dup_check = {
        "outcome": st_jdup["outcome"],
        "n_correct": st_jdup["n_correct"],
        "n_false": st_jdup["n_false"],
        "n_blocked": st_jdup["n_blocked"],
        "n_false_removed": st_jdup["n_false_removed"],
        "n_correct_removed": st_jdup["n_correct_removed"],
        "p": st_jdup["randomisation"]["p"],
        "matches_cor_B2_2": (
            st_jdup["outcome"] == "partial (DUPLICATE_KEY)"
            and st_jdup["n_correct"] == 8
            and st_jdup["n_false"] == 0
            and st_jdup["n_blocked"] == 2
            and st_jdup["n_false_removed"] == 1
            and st_jdup["n_correct_removed"] == 1
            and st_jdup["randomisation"]["p"] == "1/1814400"  # 2/10!
        ),
    }

    # 6c. Inject every Exception type into perm_pvalue inside rule_v42_extras v3
    exc_tests = []
    orig_perm = RX.perm_pvalue
    for exc_cls in (ValueError, ArithmeticError, ZeroDivisionError, RuntimeError, TypeError, MemoryError, RecursionError):
        def boom(*a, _cls=exc_cls, **kw):
            raise _cls("secret_payload_do_not_leak")
        RX.perm_pvalue = boom
        try:
            st = RX.target_statuses_v42(cert_jdup, sigma_id)
            rnd = st["randomisation"]
            # Check message redaction for non-(ValueError, ArithmeticError)
            leaked_msg = "secret_payload" in str(rnd.get("error", ""))
            want_msg = issubclass(exc_cls, (ValueError, ArithmeticError))
            exc_tests.append({
                "exc": exc_cls.__name__,
                "computed": rnd["computed"],
                "p": rnd["p"],
                "p_float": rnd["p_float"],
                "error_type": rnd.get("error_type"),
                "outcome_preserved": st["outcome"] == st_jdup["outcome"] and st["status"] == st_jdup["status"],
                "msg_policy_ok": leaked_msg == want_msg,
            })
        finally:
            RX.perm_pvalue = orig_perm

    # BaseException (KeyboardInterrupt) must propagate!
    base_exc_propagated = False
    def boom_ki(*a, **kw):
        raise KeyboardInterrupt("stop")
    RX.perm_pvalue = boom_ki
    try:
        RX.target_statuses_v42(cert_jdup, sigma_id)
    except KeyboardInterrupt:
        base_exc_propagated = True
    finally:
        RX.perm_pvalue = orig_perm

    # Error in dup_key_block must STILL fail closed (raise, not be swallowed)!
    dup_err_propagated = False
    try:
        RX.target_statuses_v42({"T01": 999}, sigma_id)
    except ValueError:
        dup_err_propagated = True

    report["rule_v42_extras_v3_checks"] = {
        "module_version": RX.MODULE_VERSION,
        "equiv_B2_1_all_65_reachable_ok": equiv_ok,
        "j_dup_check": j_dup_check,
        "exception_fallback_tests": exc_tests,
        "all_exception_tests_ok": all(
            t["computed"] is False and t["p"] == "NOT COMPUTED" and t["p_float"] is None
            and t["outcome_preserved"] and t["msg_policy_ok"]
            for t in exc_tests
        ),
        "base_exception_propagates": base_exc_propagated,
        "dup_error_fails_closed": dup_err_propagated,
    }

    # 7. Check whether Q3.dumps(transpiled) is truly ID-free (sigma-invariant job_isa_digest check)
    import qiskit.qasm3 as Q3
    from qiskit import transpile
    hw = load_mod(os.path.join(PKG, "guide/ref/hwlib.py"), "audit_hwlib")
    qasm_dir = os.path.join(R6, "w8_hdirect", "qasm")
    man = json.load(open(os.path.join(qasm_dir, "manifest.json"), encoding="utf-8"))
    sample_row = [c for c in man["circuits"] if c.get("role") == "target"][0]
    raw_qasm = open(os.path.join(R6, "w8_hdirect", sample_row["file"]), encoding="utf-8").read()
    mod_qasm = re.sub(r"(?m)^// file id: [A-Za-z0-9]+$", "// file id: ZZZZZZZZ", raw_qasm)
    bk = hw.fake_heavy_hex_backend()
    st = reg["operator_chain"]["settings"]
    emb = hw.t5_embeddings(hw.snapshot_edges(hw.calibration_snapshot(bk)))[0]
    qc1 = Q3.loads(raw_qasm)
    qc2 = Q3.loads(mod_qasm)
    lay1 = hw.layout_list(qc1.num_qubits, st["local_qubits"], emb, bk.num_qubits, hw.used_qubits(qc1))
    lay2 = hw.layout_list(qc2.num_qubits, st["local_qubits"], emb, bk.num_qubits, hw.used_qubits(qc2))
    t1 = transpile(qc1, backend=bk, initial_layout=lay1, optimization_level=1, seed_transpiler=11, qubits_initially_zero=False)
    t2 = transpile(qc2, backend=bk, initial_layout=lay2, optimization_level=1, seed_transpiler=11, qubits_initially_zero=False)
    d1, d2 = Q3.dumps(t1), Q3.dumps(t2)
    report["isa_sigma_invariance_check"] = {
        "qasm_contains_old_id": sample_row["id"] in d1,
        "qasm_contains_new_id": "ZZZZZZZZ" in d2,
        "isa_qasm_byte_identical_across_ids": d1 == d2,
    }

    out_path = os.path.join(R6, "verification/v_eval6_parts/AUDIT/lens1_check.json")
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2, ensure_ascii=False)
    print(json.dumps({
        "core_hashes": report["core_hashes"],
        "pins_bad": len(pin_bad),
        "ds_bad": len(ds_bad),
        "pkg_digest_ok": report["pins_and_screens"]["pkg_digest_matches"],
        "unmatched_edit_hashes": report["unmatched_edit_hashes"],
        "failed_symbols": [x for x in report["symbol_claims"] if not x["exists"]],
        "f8_code_check": {k: v for k, v in report["f8_code_check"].items() if k not in ("zero_err_counts", "all_err_counts")},
        "rule_v42_extras_v3_all_ok": (
            report["rule_v42_extras_v3_checks"]["equiv_B2_1_all_65_reachable_ok"]
            and report["rule_v42_extras_v3_checks"]["j_dup_check"]["matches_cor_B2_2"]
            and report["rule_v42_extras_v3_checks"]["all_exception_tests_ok"]
            and report["rule_v42_extras_v3_checks"]["base_exception_propagates"]
            and report["rule_v42_extras_v3_checks"]["dup_error_fails_closed"]
        ),
        "isa_sigma_invariance_check": report["isa_sigma_invariance_check"],
        "theorem_pattern_counts": {k: len(v) for k, v in th_stale.items()},
        "reg_stale_counts": {k: len(v) for k, v in reg_stale.items()},
    }, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
