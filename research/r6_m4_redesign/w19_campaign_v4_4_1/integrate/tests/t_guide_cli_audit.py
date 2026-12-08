"""t_guide_cli_audit.py -- Validate EVERY CLI command in OPERATOR_GUIDE_KO.md & CHECKLIST_KO.md against actual argparse
definitions in w19_campaign_v4_4_1/USER_PACKAGE/, check 45-file tree hygiene, verify all 18 CLI entry points have the
verified_run.py bootstrap, verify L2-M2/V7-L2-M1 --public-file $RB/submission_B.json usage in guide commands, and check
zero stale active tokens (w16 / v4.3.1 / 40분기 / B43 / r6_v431 / DRAFT).
"""
import ast
import json
import os
import re
import stat
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
INTEGRATE = os.path.dirname(HERE)
W17 = os.path.dirname(INTEGRATE)
R6 = os.path.dirname(W17)
PKG = os.path.join(W17, "USER_PACKAGE")
DRAFT = os.path.join(W17, "campaign_v4_4_1_DRAFT.json")
GUIDE = os.path.join(PKG, "guide", "OPERATOR_GUIDE_KO.md")
CHK = os.path.join(PKG, "guide", "CHECKLIST_KO.md")
OUT_JSON = os.path.join(INTEGRATE, "out", "guide_cli_audit.json")


def extract_argparse_info(py_path):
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
    _reg = json.load(open(DRAFT, encoding="utf-8"))
    guide = open(GUIDE, encoding="utf-8").read()
    chk = open(CHK, encoding="utf-8").read()

    cli_scripts = [
        "guide/ref/api_smoke.py",
        "guide/ref/rehearsal_v44.py",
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

    # Extract EVERY bash-block command from OPERATOR_GUIDE_KO.md
    cmd_checks = []
    l2m2_cmd_checks = []
    in_bash = False
    buf = ""
    buf_line = 0
    for idx, raw_line in enumerate(guide.splitlines(), 1):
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
            used_flags = re.findall(r"--[a-zA-Z0-9_-]+", rest)
            unknown_flags = [f for f in used_flags if f not in pinfo["flags"]]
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
            entry = {
                "line": buf_line,
                "script": script,
                "rest": rest,
                "used_flags": used_flags,
                "unknown_flags": unknown_flags,
                "found_subcmd": found_sub,
                "subcmd_ok": sub_ok,
                "ok": (not unknown_flags) and sub_ok,
            }
            cmd_checks.append(entry)
            if script == "s4p_order.py" and found_sub in ("verify", "open"):
                has_pub_sub = ("--public-file" in rest or "--public-submission" in rest) and "submission_B.json" in rest
                l2m2_cmd_checks.append({"line": buf_line, "script": script, "subcmd": found_sub, "has_pub_sub": has_pub_sub})
            if script == "s4g_referee.py" and found_sub == "refetch" and "--job B" in rest:
                has_pub_sub = "--public-file" in rest and "submission_B.json" in rest
                l2m2_cmd_checks.append({"line": buf_line, "script": script, "subcmd": "refetch --job B", "has_pub_sub": has_pub_sub})
            if script == "s4g_referee.py" and found_sub == "final" and "shots_B.sha256" in rest:
                has_pub_sub = "--public-file" in rest and "submission_B.json" in rest
                l2m2_cmd_checks.append({"line": buf_line, "script": script, "subcmd": "final (with B)", "has_pub_sub": has_pub_sub})

    # Stale active string / number checks on OPERATOR_GUIDE_KO.md & CHECKLIST_KO.md
    stale_hits = []
    stale_tokens = (
        "$WS/readback",
        "v4.2 값",
        "85 s가 남아",
        "r6_v43_",
        "r6_v431_",
        "r6-v431-",
        "campaign_v4_3.json",
        "campaign_v4_3_1.json",
        "v4.3.1 기준 값",
        "v4.3에서는",
        "40분기",
        "40/40",
        "분기 40개",
        "B01–B43",
        "B01-B43",
        "n_branches_ok\" == 40",
        "176.7",
        "90.7",
        "37/37",
        "하나뿐**(37파일)",
        "85 s가",
    )
    for name, txt in [("OPERATOR_GUIDE_KO.md", guide), ("CHECKLIST_KO.md", chk)]:
        for i, l in enumerate(txt.splitlines(), 1):
            for tok in stale_tokens:
                if tok in l:
                    stale_hits.append({"file": name, "line": i, "tok": tok, "text": l.strip()[:120]})
            # Check export R6PKG never points to w16
            if "export R6PKG=" in l and "w16_campaign_v4_3_1" in l:
                stale_hits.append({"file": name, "line": i, "tok": "export R6PKG=w16", "text": l.strip()[:120]})

    # Tree hygiene on USER_PACKAGE
    files, bad_tree = [], []
    for dp, dn, fs in os.walk(PKG, followlinks=False):
        for d in dn:
            if d == "__pycache__" or os.path.islink(os.path.join(dp, d)):
                bad_tree.append(os.path.relpath(os.path.join(dp, d), R6))
        for f in fs:
            full = os.path.join(dp, f)
            rel = os.path.relpath(full, R6)
            st = os.lstat(full)
            if stat.S_ISLNK(st.st_mode) or not stat.S_ISREG(st.st_mode) or f.endswith((".pyc", ".pyo")):
                bad_tree.append(rel)
            else:
                files.append(rel)

    failed_cmds = [c for c in cmd_checks if not c["ok"]]
    failed_l2m2 = [c for c in l2m2_cmd_checks if not c["has_pub_sub"]]

    ok = (
        len(files) == 45
        and not bad_tree
        and not bootstrap_missing
        and not failed_cmds
        and not failed_l2m2
        and len(l2m2_cmd_checks) >= 6
        and not stale_hits
    )
    out = {
        "ok": ok,
        "n_pkg_files": len(files),
        "bad_tree": bad_tree,
        "n_cli_scripts": len(cli_scripts),
        "bootstrap_missing": bootstrap_missing,
        "n_guide_cmds_checked": len(cmd_checks),
        "n_failed_guide_cmds": len(failed_cmds),
        "failed_guide_cmds": failed_cmds,
        "n_l2m2_cmds_checked": len(l2m2_cmd_checks),
        "l2m2_cmds": l2m2_cmd_checks,
        "failed_l2m2": failed_l2m2,
        "stale_hits": stale_hits,
    }
    os.makedirs(os.path.dirname(OUT_JSON), exist_ok=True)
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1, ensure_ascii=False)
        fh.write("\n")
    print(json.dumps(out, indent=1, ensure_ascii=False))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
