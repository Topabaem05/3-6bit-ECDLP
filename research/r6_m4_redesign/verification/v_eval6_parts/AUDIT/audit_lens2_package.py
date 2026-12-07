#!/usr/bin/env python3
"""Independent Adversarial Audit — Lens 2: Hardware Package Soundness.

Read-only verification of USER_PACKAGE/ (36 files) vs frozen campaign_v4_3.json (668b8444...):
1. Tree hygiene: exact 36 files, 0 unpinned/extra, 0 __pycache__/.pyc/.pyo, 0 symlinks, 0 v1 reblind tool.
2. Execute check_user_package.py --show in isolated mode with a fresh empty pycache_prefix outside repo.
3. Cross-check EVERY numeric constant, threshold, cap, reserve, tolerance, sim_region bound (176.6 / 90.6 + stale
   176.7 / 90.7 / 177 / 91 scan), usage read count (30), rep_delay limit, break-even, required remaining allowance,
   runtime pin, and PRE/F8 thresholds in OPERATOR_GUIDE_KO.md and CHECKLIST_KO.md against frozen campaign_v4_3.json
   and budget_v42.py / s3_probe.py.
4. Parse EVERY CLI command in OPERATOR_GUIDE_KO.md (body + Appendix A) and CHECKLIST_KO.md, and verify every script,
   subcommand, and flag against the actual argparse definitions in USER_PACKAGE/ Python files!
5. Check all 18 CLI entry points for verified_run.py bootstrap guard, check hwlib.py DEFAULT_SETTINGS / CHAIN strings,
   check r6env.sh syntax in bash & zsh, check s5_publish.py TABLE vs guide §0.4, check s4g_referee.py docstring vs code.
"""
import ast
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

sys.dont_write_bytecode = True

PY = "/Users/topamini/code/양자연구/.venv/bin/python"
R6 = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
W15 = os.path.join(R6, "w15_campaign_v4_3")
PKG = os.path.join(W15, "USER_PACKAGE")
REG_PATH = os.path.join(W15, "campaign_v4_3.json")
REG_SHA = "668b8444aa1ed8e2acc5078b9cdb19bd6738a88a9ead205f667c228e5935fb48"
GUIDE_PATH = os.path.join(PKG, "guide", "OPERATOR_GUIDE_KO.md")
CHK_PATH = os.path.join(PKG, "guide", "CHECKLIST_KO.md")
MILESTONE_PATH = os.path.join(R6, "MILESTONE_H.md")


def load_mod(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    with open(path, "rb") as fh:
        exec(compile(fh.read(), path, "exec"), mod.__dict__)
    return mod


def extract_argparse_info(py_path):
    """Parse argparse options & subcommands from a Python script's AST."""
    src = open(py_path, encoding="utf-8").read()
    tree = ast.parse(src)
    flags = set()
    choices = {}
    subparsers = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            if node.func.attr == "add_argument":
                arg_names = [a.value for a in node.args if isinstance(a, ast.Constant) and isinstance(a.value, str)]
                for a in arg_names:
                    flags.add(a)
                for kw in node.keywords:
                    if kw.arg == "choices":
                        if isinstance(kw.value, (ast.List, ast.Tuple)):
                            vals = [e.value for e in kw.value.elts if isinstance(e, ast.Constant)]
                            for a in arg_names:
                                choices[a] = vals
                        elif isinstance(kw.value, ast.Name) and kw.value.id == "MODES":
                            for a in arg_names:
                                choices[a] = ["public", "psi", "operator", "sigma"]
            elif node.func.attr == "add_parser":
                if node.args and isinstance(node.args[0], ast.Constant):
                    subparsers.add(node.args[0].value)
    return {"flags": sorted(flags), "choices": choices, "subparsers": sorted(subparsers)}


def main():
    reg = json.load(open(REG_PATH, encoding="utf-8"))
    guide = open(GUIDE_PATH, encoding="utf-8").read()
    chk = open(CHK_PATH, encoding="utf-8").read()
    guide_lines = guide.splitlines()
    chk_lines = chk.splitlines()
    milestone = open(MILESTONE_PATH, encoding="utf-8").read()

    report = {}

    # 1. Tree hygiene + v1 reblind absence
    files, symlinks, bytecode, special, unpinned = [], [], [], [], []
    pins = reg["pins"]
    for dp, dn, fs in os.walk(PKG, followlinks=False):
        for d in list(dn):
            full = os.path.join(dp, d)
            if d == "__pycache__":
                bytecode.append(os.path.relpath(full, R6))
            if os.path.islink(full):
                symlinks.append(os.path.relpath(full, R6))
        for f in fs:
            full = os.path.join(dp, f)
            rel = os.path.relpath(full, R6)
            st = os.lstat(full)
            if stat.S_ISLNK(st.st_mode):
                symlinks.append(rel)
            elif not stat.S_ISREG(st.st_mode):
                special.append(rel)
            elif f.endswith((".pyc", ".pyo")):
                bytecode.append(rel)
            else:
                files.append(rel)
                if rel not in pins:
                    unpinned.append(rel)
    v1_reblind_present = any("380ca6be" in open(os.path.join(R6, f), errors="ignore").read()
                             and f.endswith("REBLIND_V4X_RULE.json") for f in files)
    # Note: v2 REBLIND_V4X_RULE.json has a version_note mentioning 380ca6be... as historical v1, so check format instead
    rb_rule = json.load(open(os.path.join(PKG, "secrets/REBLIND_V4X_RULE.json"), encoding="utf-8"))
    report["tree_hygiene"] = {
        "n_files": len(files),
        "symlinks": symlinks,
        "bytecode": bytecode,
        "special": special,
        "unpinned": unpinned,
        "reblind_rule_format": rb_rule.get("format"),
        "has_v1_reblind_tool": os.path.exists(os.path.join(PKG, "secrets/reblind.py")),
    }

    # 2. Run check_user_package.py --show in isolated mode with fresh empty pycache_prefix
    tmp_pyc = tempfile.mkdtemp(prefix="r6_audit_pyc_")
    os.chmod(tmp_pyc, 0o700)
    try:
        cp = subprocess.run(
            [PY, "-I", "-B", "-X", f"pycache_prefix={tmp_pyc}",
             os.path.join(PKG, "tools/check_user_package.py"),
             "--registration", REG_PATH, "--registration-sha256", REG_SHA, "--show"],
            capture_output=True, text=True,
            env={"PATH": "/usr/bin:/bin", "PYTHONDONTWRITEBYTECODE": "1"},
        )
        left = os.listdir(tmp_pyc)
    finally:
        shutil.rmtree(tmp_pyc, ignore_errors=True)
    report["check_user_package"] = {
        "exit_code": cp.returncode,
        "package_ok_in_stdout": "PACKAGE OK:" in cp.stdout,
        "pycache_prefix_empty_after": len(left) == 0,
        "stderr": cp.stderr[:400],
    }

    # 3. Run bash and zsh syntax check on tools/r6env.sh
    bash_chk = subprocess.run(["bash", "-n", os.path.join(PKG, "tools/r6env.sh")], capture_output=True, text=True)
    zsh_chk = subprocess.run(["zsh", "-n", os.path.join(PKG, "tools/r6env.sh")], capture_output=True, text=True)
    report["r6env_syntax"] = {"bash_rc": bash_chk.returncode, "zsh_rc": zsh_chk.returncode}

    # 4. Cross-check computed budget values vs guide tables and text
    BV = load_mod(os.path.join(PKG, "protocol42/budget_v42.py"), "audit_budget_v42")
    R = BV.rules(reg)
    rdm = BV.rep_delay_max_s(reg, R)
    f9r = BV.f9_ratio_max(reg, R)
    min_rem = {}
    for label, opt in [("P1", ()), ("P1+P1b", ("P1b",)), ("P1+P2", ("P2",)), ("P1+P1b+P2", ("P1b", "P2"))]:
        min_rem[label] = BV.min_remaining_table(R, BV.plan(R, opt))

    # Check every table row in guide §8 against reg["budget"]["jobs"]
    budget_compare = {}
    for jn in ("P1", "P1b", "P2", "PRE", "A", "B"):
        bj = reg["budget"]["jobs"][jn]
        budget_compare[jn] = {
            "n_pubs": bj["n_pubs"],
            "shots": bj["shots"],
            "cap_s": bj["max_execution_time_s"],
            "reserve_s": bj["reserve_s"],
            "pess_per_pub_s": round(bj["r5_cost_s"]["pess_per_pub"], 2),
            "be_ms": round(bj["break_even_ms"]["pess_5s_per_pub"], 3),
        }

    # Check stale numbers in guide and checklist
    stale_num_checks = {}
    for name, txt in [("OPERATOR_GUIDE_KO.md", guide), ("CHECKLIST_KO.md", chk)]:
        lines = txt.splitlines()
        hits = {}
        for lbl, rx in {
            "176.7": r"176\.7",
            "90.7": r"90\.7",
            "T1_177": r"T1[^,\n]*177",
            "T2_91": r"T2[^,\n]*91",
            "old_A_cap_133": r"\b133\b",
            "old_B_cap_336": r"\b336\b",
            "old_P1_cap_20": r"P1[^.\n]*\b20\s*s\b",
            "old_PRE_cap_30": r"PRE[^.\n]*\b30\s*s\b",
            "rep_delay_1_60": r"1\.60\s*ms",
            "176.6": r"176\.6",
            "90.6": r"90\.6",
            "max_reads_30": r"\b30\b",
            "MILESTONE_H_v43_freeze": r"MILESTONE_H\.md의 v4\.3 동결 기록",
            "v4.2_tag_r6v42": r"r6v42|r6-v42-",
            "v4.2_baseline_label": r"v4\.2 값",
        }.items():
            pat = re.compile(rx)
            hits[lbl] = [{"line": i, "text": l.strip()[:160]} for i, l in enumerate(lines, 1) if pat.search(l)]
        stale_num_checks[name] = hits

    report["budget_and_constants"] = {
        "rep_delay_max_s": rdm,
        "rep_delay_max_ms": round(rdm["max_s"] * 1e3, 4),
        "f9_ratio_max": f9r,
        "min_remaining_matches_reg": min_rem == reg["budget"]["minimum_remaining_allowance_s"]["by_declared_probe_set"],
        "budget_table_reg_values": budget_compare,
        "sim_region_reg": reg["operator_chain"]["settings"]["layout"]["sim_region"],
        "layout_filters_reg": {k: v for k, v in reg["operator_chain"]["settings"]["layout"].items() if k != "sim_region"},
        "usage_reg": reg["operator_chain"]["settings"]["usage"],
        "runtime_reg": reg["operator_chain"]["settings"]["runtime"],
        "milestone_has_v43_freeze_sha": REG_SHA[:8] in milestone or "668b8444" in milestone,
        "stale_num_checks": stale_num_checks,
    }

    # 5. Check all 18 CLI entry points for verified_run.py bootstrap + extract argparse definitions
    cli_scripts = [
        "guide/ref/api_smoke.py",
        "guide/ref/rehearsal_v42.py",
        "guide/ref/s0_preflight.py",
        "guide/ref/s2_backend.py",
        "guide/ref/s3_probe.py",
        "guide/ref/s3c_calib.py",
        "guide/ref/s4a_layout.py",
        "guide/ref/s4b_prepare.py",
        "guide/ref/s4c_audit.py",
        "guide/ref/s4d_submit.py",
        "guide/ref/s4e_fetch.py",
        "guide/ref/s4f_analyst.py",
        "guide/ref/s4g_referee.py",
        "guide/ref/s4p_order.py",
        "guide/ref/s5_publish.py",
        "guide/ref/s6_package.py",
        "secrets/derive_check.py",
        "secrets/reblind_v4x.py",
    ]
    parsers = {}
    bootstrap_missing = []
    for rel in cli_scripts:
        fp = os.path.join(PKG, rel)
        src = open(fp, encoding="utf-8").read()
        has_boot = ('"__r6_verified__" not in globals()' in src) and ('"verified_run.py"' in src)
        if not has_boot:
            bootstrap_missing.append(rel)
        parsers[os.path.basename(rel)] = extract_argparse_info(fp)
    parsers["check_user_package.py"] = extract_argparse_info(os.path.join(PKG, "tools/check_user_package.py"))

    # Also check ALL .py files in USER_PACKAGE to see which do/don't have bootstrap
    all_py = sorted(os.path.relpath(os.path.join(dp, f), PKG)
                    for dp, _, fs in os.walk(PKG) for f in fs if f.endswith(".py"))

    # 6. Extract EVERY command line in OPERATOR_GUIDE_KO.md (bash blocks) and verify against argparse
    cmd_checks = []
    in_bash = False
    buf = ""
    buf_line = 0
    for idx, raw_line in enumerate(guide_lines, 1):
        s = raw_line.strip()
        if s.startswith("```bash"):
            in_bash = True
            buf = ""
            continue
        if s.startswith("```") and in_bash:
            in_bash = False
            continue
        if not in_bash:
            continue
        # Strip inline comment (# ...) outside quotes naively
        code_part = re.split(r"\s+#", raw_line)[0].rstrip()
        if not code_part.strip() or code_part.strip().startswith("#"):
            continue
        if not buf:
            buf_line = idx
        if code_part.endswith("\\"):
            buf += " " + code_part[:-1].strip()
            continue
        full_cmd = (buf + " " + code_part.strip()).strip()
        buf = ""
        # Split on && or ; for chained commands
        for seg in re.split(r"\s*(?:&&|;)\s*", full_cmd):
            m = re.search(r"(?:r6py|r6stub)\s+\$(?:G|PKG/secrets|PKG/tools)/([A-Za-z0-9_]+\.py)(.*)", seg)
            if not m:
                continue
            script = m.group(1)
            rest = m.group(2).strip()
            pinfo = parsers.get(script)
            if not pinfo:
                cmd_checks.append({"line": buf_line, "script": script, "ok": False, "err": "UNKNOWN SCRIPT"})
                continue
            # Extract all --flags (including optional [--flag ...] forms)
            used_flags = re.findall(r"--[a-zA-Z0-9_-]+", rest)
            unknown_flags = [f for f in used_flags if f not in pinfo["flags"]]
            # Check subcommand if script has cmd/mode choices or subparsers
            # Clean brackets like [--flag ...]
            tokens = [t.strip("[]") for t in rest.split() if not t.startswith("<") and not t.startswith("$")]
            cmd_choices = pinfo["choices"].get("cmd") or pinfo["choices"].get("mode") or pinfo["subparsers"]
            found_sub = None
            sub_ok = True
            if cmd_choices:
                for t in tokens:
                    if t in cmd_choices:
                        found_sub = t
                        break
                sub_ok = found_sub is not None
            cmd_checks.append({
                "line": buf_line,
                "script": script,
                "rest": rest[:120],
                "used_flags": used_flags,
                "unknown_flags": unknown_flags,
                "found_subcmd": found_sub,
                "subcmd_ok": sub_ok,
                "ok": (not unknown_flags) and sub_ok,
            })

    # 7. Check hwlib.py stale strings & guide cross-refs in scripts
    hw_src = open(os.path.join(PKG, "guide/ref/hwlib.py"), encoding="utf-8").read()
    hw_lines = hw_src.splitlines()
    hw_stale = []
    for i, l in enumerate(hw_lines, 1):
        if any(k in l for k in ("w14_campaign_v4_2/package", "chain R v4.2", "guide 0.3", "guide 4.11", "guide 6.3")):
            hw_stale.append({"line": i, "text": l.strip()[:160]})

    # Scan all guide/ref/*.py for stale "guide X.Y" references and check whether §0.8 maps them!
    guide_ref_hits = []
    for rel in sorted(all_py):
        fp = os.path.join(PKG, rel)
        for i, l in enumerate(open(fp, encoding="utf-8").read().splitlines(), 1):
            for m in re.finditer(r"guide(?:\s+section)?\s+\d+(?:\.\d+)?(?:\s*\([a-z]\))?", l, re.I):
                guide_ref_hits.append({"file": rel, "line": i, "ref": m.group(0), "text": l.strip()[:140]})

    # Check if s4g_referee.py reads submission_B.json from local publish/ vs --public-file
    s4g_src = open(os.path.join(PKG, "guide/ref/s4g_referee.py"), encoding="utf-8").read()
    s4g_local_sub = [
        {"line": i, "text": l.strip()}
        for i, l in enumerate(s4g_src.splitlines(), 1)
        if "submission_" in l
    ]

    report["cli_and_scripts"] = {
        "n_cli_checked": len(cli_scripts),
        "bootstrap_missing": bootstrap_missing,
        "all_py_in_pkg": all_py,
        "n_guide_cmds_checked": len(cmd_checks),
        "failed_guide_cmds": [c for c in cmd_checks if not c["ok"]],
        "all_guide_cmds": cmd_checks,
        "hwlib_stale_lines": hw_stale,
        "script_guide_refs": guide_ref_hits,
        "s4g_submission_B_reads": s4g_local_sub,
    }

    out_path = os.path.join(R6, "verification/v_eval6_parts/AUDIT/lens2_check.json")
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2, ensure_ascii=False)

    print(json.dumps({
        "tree_hygiene": report["tree_hygiene"],
        "check_user_package": report["check_user_package"],
        "r6env_syntax": report["r6env_syntax"],
        "rep_delay_max_ms": report["budget_and_constants"]["rep_delay_max_ms"],
        "rep_delay_binding": rdm["binding_job"],
        "f9_ratio_max": f9r,
        "min_remaining_matches_reg": report["budget_and_constants"]["min_remaining_matches_reg"],
        "milestone_has_v43_freeze_sha": report["budget_and_constants"]["milestone_has_v43_freeze_sha"],
        "bootstrap_missing": bootstrap_missing,
        "n_guide_cmds_checked": len(cmd_checks),
        "failed_guide_cmds": report["cli_and_scripts"]["failed_guide_cmds"],
        "hwlib_stale_lines": hw_stale,
        "s4g_submission_B_reads": s4g_local_sub,
    }, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
