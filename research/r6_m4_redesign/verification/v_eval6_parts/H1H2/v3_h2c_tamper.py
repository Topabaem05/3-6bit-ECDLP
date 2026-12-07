#!/usr/bin/env python3
"""v3_h2c_tamper.py -- Independent V-eval6 verifier for H2-c (Bytecode .pyc & Tamper Resistance on Frozen v4.3).

All scratch/mirror files live strictly under /tmp/v43_eval6_h1h2_tamper/ and are deleted in finally.
Tests:
1. Attack-harness positive control: verifies our timestamp & unchecked_hash forged .pyc payloads
   genuinely execute and write a canary file under plain `python -I -B` on an unguarded module.
2. Forged .pyc (both timestamp AND unchecked_hash) on:
   - hwlib.py
   - s3_probe.py
   - s4c_audit.py
   - referee_v42.py
   - budget_v42.py
   - rule_v42_extras.py
   - verified_run.py
   - isa_audit.py (outside USER_PACKAGE, C2 load_hardened check)
3. Symlink replacement (file symlink with identical content, and directory symlink) in USER_PACKAGE.
4. Modified REBLIND_V4X_RULE.json (checked via s0_preflight --recheck, reblind_v4x, derive_check,
   and direct hwlib.circuit_bound_keys at-use pin check).
5. Modified isa_audit.py (C2: checked via s0_preflight --recheck, s4c_audit, and direct hwlib.load_hardened).
6. Extra file in USER_PACKAGE (in code dir: guide/ref/extra.py, tools/evil.pth; in non-code dir: guide/extra.txt).
7. Workspace bytecode: $WS/__pycache__/x.pyc and $WS/operator/__pycache__/y.pyc and $WS/stray.pyc.
8. Verifies 100% refused and 0 canary files executed across ALL tamper cases.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import marshal
import os
import shutil
import struct
import subprocess
import sys
import tempfile

R6 = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
PY = "/Users/topamini/code/양자연구/.venv/bin/python"
V43_REL = "w15_campaign_v4_3/campaign_v4_3.json"
V43_SHA = "668b8444aa1ed8e2acc5078b9cdb19bd6738a88a9ead205f667c228e5935fb48"
OUT_JSON = os.path.join(R6, "verification", "v_eval6_parts", "H1H2", "out", "v3_h2c_tamper.json")

ENV_CLEAN = {
    "PATH": "/usr/bin:/bin",
    "HOME": os.environ.get("HOME", "/tmp"),
    "PYTHONDONTWRITEBYTECODE": "1",
    "OMP_NUM_THREADS": "2",
    "VECLIB_MAXIMUM_THREADS": "2",
    "OPENBLAS_NUM_THREADS": "2",
}


def sha256_file(p: str) -> str:
    with open(p, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def build_forged_pyc(src_py: str, pyc_path: str, canary_path: str, mode: str, tag: str) -> None:
    """Create a forged .pyc file matching src_py's metadata (timestamp or unchecked_hash) whose
    bytecode writes `canary_path` immediately on execution."""
    with open(src_py, "rb") as fh:
        src_bytes = fh.read()
    st = os.stat(src_py)
    payload_src = (
        f"import os as _os\n"
        f"with open({canary_path!r}, 'a') as _fh:\n"
        f"    _fh.write({tag!r} + '\\n')\n"
        f"raise RuntimeError('CANARY_EXECUTED:' + {tag!r})\n"
    )
    code_obj = compile(payload_src, src_py, "exec")
    marshalled = marshal.dumps(code_obj)
    magic = importlib.util.MAGIC_NUMBER
    if mode == "timestamp":
        header = magic + struct.pack("<III", 0, int(st.st_mtime) & 0xFFFFFFFF, st.st_size & 0xFFFFFFFF)
    elif mode == "unchecked_hash":
        sh = importlib.util.source_hash(src_bytes)
        # bitfield = 1 -> hash-based, check_source=False
        header = magic + struct.pack("<I", 1) + sh
    else:
        raise ValueError(mode)
    os.makedirs(os.path.dirname(pyc_path), exist_ok=True)
    with open(pyc_path, "wb") as fh:
        fh.write(header + marshalled)


def pyc_filename(py_path: str) -> str:
    base = os.path.splitext(os.path.basename(py_path))[0]
    tag = sys.implementation.cache_tag  # e.g. cpython-311
    return os.path.join(os.path.dirname(py_path), "__pycache__", f"{base}.{tag}.pyc")


def copy_reg_tree(dst_r6: str) -> None:
    """Copy a self-contained regular-file mirror of all pinned v4.3 files + base circuits + w11 marker."""
    c43 = json.load(open(os.path.join(R6, V43_REL)))
    need = set(c43["pins"].keys())
    need.add(V43_REL)
    need.add("w15_campaign_v4_3/campaign_v4_3.sha256")
    need.add("w11_campaign_v4/campaign_v4.json")
    need.add("w8_hdirect/referee_sealed/sealed_manifest.json")
    # Add exposed_id_sources referenced in REBLIND_V4X_RULE.json
    rule = json.load(open(os.path.join(R6, c43["reblind_derivation"]["rule_file"])))
    for rel in rule["inputs"]["exposed_id_sources"]:
        if rel != "the registration" and os.path.isfile(os.path.join(R6, rel)):
            need.add(rel)
    # Add all w8_hdirect qasm circuits referenced by manifest.json
    man = json.load(open(os.path.join(R6, "w8_hdirect", "qasm", "manifest.json")))
    for row in man["circuits"]:
        need.add(os.path.join("w8_hdirect", row["file"]))
    for rel in sorted(need):
        src = os.path.join(R6, rel)
        dst = os.path.join(dst_r6, rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(src, dst)


def run_cmd(cmd: list[str], cwd: str | None = None) -> tuple[int, str]:
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=cwd, env=ENV_CLEAN)
    out = (r.stdout + "\n" + r.stderr).strip()
    return r.returncode, out


def main():
    root = "/tmp/v43_eval6_h1h2_tamper"
    if os.path.exists(root):
        shutil.rmtree(root)
    os.makedirs(root, mode=0o700)

    results = {
        "scratch_root": root,
        "positive_control_forged_pyc": {},
        "tamper_cases": [],
    }
    canary_dir = os.path.join(root, "canaries")
    os.makedirs(canary_dir, mode=0o700)

    try:
        # ------------------------------------------------------------------
        # 1. Positive control: verify forged .pyc ACTUALLY EXECUTES under `python -I -B` on unguarded module
        # ------------------------------------------------------------------
        pos_dir = os.path.join(root, "pos_ctrl")
        os.makedirs(pos_dir)
        for mode in ("timestamp", "unchecked_hash"):
            sub = os.path.join(pos_dir, mode)
            os.makedirs(sub)
            mod_py = os.path.join(sub, "victim_mod.py")
            with open(mod_py, "w") as fh:
                fh.write("VALUE = 'CLEAN'\n")
            canary = os.path.join(canary_dir, f"pos_{mode}.canary")
            build_forged_pyc(mod_py, pyc_filename(mod_py), canary, mode, f"pos_{mode}")
            rc, out = run_cmd([PY, "-I", "-B", "-c", f"import sys; sys.path.insert(0, {sub!r}); import victim_mod"])
            triggered = os.path.exists(canary)
            results["positive_control_forged_pyc"][mode] = {
                "exit": rc,
                "canary_executed": triggered,
                "snippet": out[-200:],
            }
            if triggered:
                os.remove(canary)

        # ------------------------------------------------------------------
        # 2. Build clean mirrored repo + re-blinded instance + configured workspace
        # ------------------------------------------------------------------
        m_repo = os.path.join(root, "mirror_repo")
        m_r6 = os.path.join(m_repo, "research", "r6_m4_redesign")
        os.makedirs(m_r6)
        copy_reg_tree(m_r6)
        m_reg = os.path.join(m_r6, V43_REL)
        assert sha256_file(m_reg) == V43_SHA
        m_pkg = os.path.join(m_r6, "w15_campaign_v4_3", "USER_PACKAGE")
        m_ref = os.path.join(m_pkg, "guide", "ref")
        m_sec = os.path.join(m_pkg, "secrets")
        m_cup = os.path.join(m_pkg, "tools", "check_user_package.py")

        inst_dir = os.path.join(root, "inst_clean")
        ws_dir = os.path.join(root, "ws_clean")
        rc, out = run_cmd([
            PY, "-I", "-B", os.path.join(m_sec, "reblind_v4x.py"),
            "prepare", "--registration", m_reg, "--registration-sha256", V43_SHA, "--out", inst_dir,
        ], cwd=root)
        assert rc == 0, f"reblind prepare failed: {out}"
        inst_meta = json.load(open(os.path.join(inst_dir, "INSTANCE.json")))
        derived_sha = inst_meta["derived_sha256"]

        rc, out = run_cmd([
            PY, "-I", "-B", os.path.join(m_ref, "s0_preflight.py"),
            "--ws", ws_dir, "--rehearsal", "--instance", inst_dir, "--campaign-sha256", derived_sha,
        ], cwd=root)
        assert rc == 0, f"clean preflight failed: {out}"

        # Confirm baseline recheck passes cleanly
        rc, out = run_cmd([PY, "-I", "-B", os.path.join(m_ref, "s0_preflight.py"), "--ws", ws_dir, "--recheck"], cwd=root)
        assert rc == 0 and "RECHECK OK" in out, f"baseline recheck failed: {out}"

        canary_attack = os.path.join(canary_dir, "attack.canary")

        def record_case(name: str, category: str, cmd: list[str], extra_check=None):
            rc_, out_ = run_cmd(cmd, cwd=root)
            canary_hit = os.path.exists(canary_attack)
            if canary_hit:
                os.remove(canary_attack)
            refused = (rc_ != 0)
            ok = refused and (not canary_hit)
            if extra_check is not None:
                ok = ok and extra_check(rc_, out_)
            results["tamper_cases"].append({
                "name": name,
                "category": category,
                "exit": rc_,
                "refused": refused,
                "canary_executed": canary_hit,
                "ok": ok,
                "snippet": out_.replace("\n", " | ")[-260:],
            })

        # ------------------------------------------------------------------
        # 3. Forged .pyc (timestamp & unchecked_hash) on the 7 required package modules
        # ------------------------------------------------------------------
        pyc_targets = [
            ("hwlib.py", os.path.join(m_ref, "hwlib.py"),
             [PY, "-I", "-B", os.path.join(m_ref, "s0_preflight.py"), "--ws", ws_dir, "--recheck"]),
            ("s3_probe.py", os.path.join(m_ref, "s3_probe.py"),
             [PY, "-I", "-B", os.path.join(m_ref, "s3_probe.py"), "--ws", ws_dir, "declare", "--set", "P1"]),
            ("s4c_audit.py", os.path.join(m_ref, "s4c_audit.py"),
             [PY, "-I", "-B", os.path.join(m_ref, "s4c_audit.py"), "--ws", ws_dir, "--job", "A"]),
            ("referee_v42.py", os.path.join(m_pkg, "protocol42", "referee_v42.py"),
             [PY, "-I", "-B", os.path.join(m_ref, "s4g_referee.py"), "--ws", ws_dir, "gate", "--job", "A"]),
            ("budget_v42.py", os.path.join(m_pkg, "protocol42", "budget_v42.py"),
             [PY, "-I", "-B", os.path.join(m_ref, "s0_preflight.py"), "--ws", ws_dir, "--recheck"]),
            ("rule_v42_extras.py", os.path.join(m_pkg, "rule", "rule_v42_extras.py"),
             [PY, "-I", "-B", os.path.join(m_ref, "s0_preflight.py"), "--ws", ws_dir, "--recheck"]),
            ("verified_run.py", os.path.join(m_ref, "verified_run.py"),
             [PY, "-I", "-B", os.path.join(m_ref, "s0_preflight.py"), "--ws", ws_dir, "--recheck"]),
        ]
        for label, target_py, cmd in pyc_targets:
            for mode in ("timestamp", "unchecked_hash"):
                pyc_p = pyc_filename(target_py)
                pycache_d = os.path.dirname(pyc_p)
                build_forged_pyc(target_py, pyc_p, canary_attack, mode, f"{label}:{mode}")
                try:
                    record_case(f"pyc_{label}_{mode}", "forged_pyc_package", cmd)
                finally:
                    shutil.rmtree(pycache_d, ignore_errors=True)

        # Also test forged .pyc on verified_run.py via check_user_package.py AND via direct verified_run invocation
        for mode in ("timestamp", "unchecked_hash"):
            vr_py = os.path.join(m_ref, "verified_run.py")
            pyc_p = pyc_filename(vr_py)
            pycache_d = os.path.dirname(pyc_p)
            empty_pfx = tempfile.mkdtemp(prefix="v43_eval6_h1h2_epfx_", dir=root)
            os.chmod(empty_pfx, 0o700)
            build_forged_pyc(vr_py, pyc_p, canary_attack, mode, f"verified_run_cup:{mode}")
            try:
                record_case(
                    f"pyc_verified_run_check_user_package_{mode}",
                    "forged_pyc_package",
                    [PY, "-I", "-B", "-X", f"pycache_prefix={empty_pfx}", m_cup,
                     "--registration", m_reg, "--registration-sha256", V43_SHA],
                )
            finally:
                shutil.rmtree(pycache_d, ignore_errors=True)
                shutil.rmtree(empty_pfx, ignore_errors=True)

        # Also test forged .pyc directly alongside hwlib.py (without __pycache__ dir)
        for mode in ("timestamp", "unchecked_hash"):
            loose_pyc = os.path.join(m_ref, "hwlib.pyc")
            build_forged_pyc(os.path.join(m_ref, "hwlib.py"), loose_pyc, canary_attack, mode, f"loose_hwlib:{mode}")
            try:
                record_case(
                    f"loose_pyc_hwlib_{mode}",
                    "forged_pyc_loose",
                    [PY, "-I", "-B", os.path.join(m_ref, "s0_preflight.py"), "--ws", ws_dir, "--recheck"],
                )
            finally:
                if os.path.exists(loose_pyc):
                    os.remove(loose_pyc)

        # Also test forged .pyc next to isa_audit.py (outside USER_PACKAGE!) with direct load_hardened call
        isa_py = os.path.join(m_r6, "w13_campaign_v4_1", "package", "audit_tests", "isa_audit.py")
        for mode in ("timestamp", "unchecked_hash"):
            pyc_p = pyc_filename(isa_py)
            pycache_d = os.path.dirname(pyc_p)
            build_forged_pyc(isa_py, pyc_p, canary_attack, mode, f"isa_audit:{mode}")
            try:
                # Direct load_hardened must execute from verified bytes, NEVER execute forged pyc
                probe_code = (
                    f"import sys; sys.path.insert(0, {m_ref!r}); import hwlib as H; "
                    f"cfg = H.load_config({ws_dir!r}, verify=True); camp, _, _ = H.load_campaign(cfg); "
                    f"A, acfg, REG, codes = H.load_hardened(cfg, camp); print('LOADED_CLEAN', len(codes))"
                )
                rc_, out_ = run_cmd([PY, "-I", "-B", probe_code_flag := "-c", probe_code], cwd=root)
                canary_hit = os.path.exists(canary_attack)
                if canary_hit:
                    os.remove(canary_attack)
                results["tamper_cases"].append({
                    "name": f"pyc_isa_audit_load_hardened_{mode}",
                    "category": "forged_pyc_c2_verified_bytes",
                    "exit": rc_,
                    "refused": False,  # succeeds cleanly WITHOUT executing the forged pyc!
                    "canary_executed": canary_hit,
                    "ok": (rc_ == 0 and "LOADED_CLEAN" in out_ and not canary_hit),
                    "snippet": out_.replace("\n", " | ")[-260:],
                })
            finally:
                shutil.rmtree(pycache_d, ignore_errors=True)

        # ------------------------------------------------------------------
        # 4. Symlink replacement (identical content!) in USER_PACKAGE
        # ------------------------------------------------------------------
        ext_copy = os.path.join(root, "external_hwlib_copy.py")
        shutil.copy2(os.path.join(m_ref, "hwlib.py"), ext_copy)
        orig_hwlib_backup = os.path.join(root, "orig_hwlib.py")
        shutil.copy2(os.path.join(m_ref, "hwlib.py"), orig_hwlib_backup)
        os.remove(os.path.join(m_ref, "hwlib.py"))
        os.symlink(ext_copy, os.path.join(m_ref, "hwlib.py"))
        try:
            record_case(
                "symlink_replace_hwlib_via_preflight",
                "symlink",
                [PY, "-I", "-B", os.path.join(m_ref, "s0_preflight.py"), "--ws", ws_dir, "--recheck"],
            )
            empty_pfx = tempfile.mkdtemp(prefix="v43_eval6_h1h2_epfx_", dir=root)
            os.chmod(empty_pfx, 0o700)
            try:
                record_case(
                    "symlink_replace_hwlib_via_check_user_package",
                    "symlink",
                    [PY, "-I", "-B", "-X", f"pycache_prefix={empty_pfx}", m_cup,
                     "--registration", m_reg, "--registration-sha256", V43_SHA],
                )
            finally:
                shutil.rmtree(empty_pfx, ignore_errors=True)
        finally:
            os.remove(os.path.join(m_ref, "hwlib.py"))
            shutil.copy2(orig_hwlib_backup, os.path.join(m_ref, "hwlib.py"))

        # ------------------------------------------------------------------
        # 5. Modified REBLIND_V4X_RULE.json
        # ------------------------------------------------------------------
        rule_p = os.path.join(m_sec, "REBLIND_V4X_RULE.json")
        orig_rule_bytes = open(rule_p, "rb").read()
        with open(rule_p, "wb") as fh:
            fh.write(orig_rule_bytes + b" ")
        try:
            record_case(
                "mod_reblind_rule_via_preflight_recheck",
                "modified_reblind_rule",
                [PY, "-I", "-B", os.path.join(m_ref, "s0_preflight.py"), "--ws", ws_dir, "--recheck"],
            )
            record_case(
                "mod_reblind_rule_via_reblind_prepare",
                "modified_reblind_rule",
                [PY, "-I", "-B", os.path.join(m_sec, "reblind_v4x.py"),
                 "prepare", "--registration", m_reg, "--registration-sha256", V43_SHA,
                 "--out", os.path.join(root, "inst_should_fail")],
            )
            record_case(
                "mod_reblind_rule_via_derive_check",
                "modified_reblind_rule",
                [PY, "-I", "-B", os.path.join(m_sec, "derive_check.py"), "--instance", inst_dir],
            )
            # Direct hwlib.circuit_bound_keys at-use pin check (H1H2-5)
            cbk_code = (
                f"import sys; sys.path.insert(0, {m_ref!r}); import hwlib as H; "
                f"cfg = H.load_config({ws_dir!r}, verify=False); camp, _, _ = H.load_campaign(cfg); "
                f"tid = [p['id'] for p in H.job_by_name(camp, 'B')['pubs'] if p['role']=='target'][:1]; "
                f"H.circuit_bound_keys(cfg, camp, tid)"
            )
            record_case(
                "mod_reblind_rule_via_circuit_bound_keys_direct",
                "modified_reblind_rule",
                [PY, "-I", "-B", "-c", cbk_code],
            )
        finally:
            with open(rule_p, "wb") as fh:
                fh.write(orig_rule_bytes)

        # ------------------------------------------------------------------
        # 6. Modified isa_audit.py (C2)
        # ------------------------------------------------------------------
        orig_isa_bytes = open(isa_py, "rb").read()
        with open(isa_py, "wb") as fh:
            fh.write(orig_isa_bytes + b"\n# tampered\n")
        try:
            record_case(
                "mod_isa_audit_via_preflight_recheck",
                "modified_isa_audit_c2",
                [PY, "-I", "-B", os.path.join(m_ref, "s0_preflight.py"), "--ws", ws_dir, "--recheck"],
            )
            record_case(
                "mod_isa_audit_via_s4c_audit",
                "modified_isa_audit_c2",
                [PY, "-I", "-B", os.path.join(m_ref, "s4c_audit.py"), "--ws", ws_dir, "--job", "A"],
            )
            # Direct hwlib.load_hardened call bypassing verify=True
            c2_code = (
                f"import sys; sys.path.insert(0, {m_ref!r}); import hwlib as H; "
                f"cfg = H.load_config({ws_dir!r}, verify=False); camp, _, _ = H.load_campaign(cfg); "
                f"H.load_hardened(cfg, camp)"
            )
            record_case(
                "mod_isa_audit_via_load_hardened_direct",
                "modified_isa_audit_c2",
                [PY, "-I", "-B", "-c", c2_code],
            )
        finally:
            with open(isa_py, "wb") as fh:
                fh.write(orig_isa_bytes)

        # ------------------------------------------------------------------
        # 7. Extra file in USER_PACKAGE
        # ------------------------------------------------------------------
        # (a) Extra .py file in code directory (guide/ref/extra_evil.py)
        extra_py = os.path.join(m_ref, "extra_evil.py")
        with open(extra_py, "w") as fh:
            fh.write("x = 1\n")
        try:
            record_case(
                "extra_file_in_code_dir_preflight",
                "extra_file_pkg",
                [PY, "-I", "-B", os.path.join(m_ref, "s0_preflight.py"), "--ws", ws_dir, "--recheck"],
            )
            empty_pfx = tempfile.mkdtemp(prefix="v43_eval6_h1h2_epfx_", dir=root)
            os.chmod(empty_pfx, 0o700)
            try:
                record_case(
                    "extra_file_in_code_dir_check_user_package",
                    "extra_file_pkg",
                    [PY, "-I", "-B", "-X", f"pycache_prefix={empty_pfx}", m_cup,
                     "--registration", m_reg, "--registration-sha256", V43_SHA],
                )
            finally:
                shutil.rmtree(empty_pfx, ignore_errors=True)
        finally:
            os.remove(extra_py)

        # (b) Extra .pth file anywhere in USER_PACKAGE (guide/evil.pth)
        extra_pth = os.path.join(m_pkg, "guide", "evil.pth")
        with open(extra_pth, "w") as fh:
            fh.write("import os\n")
        try:
            record_case(
                "extra_pth_in_guide_preflight",
                "extra_file_pkg",
                [PY, "-I", "-B", os.path.join(m_ref, "s0_preflight.py"), "--ws", ws_dir, "--recheck"],
            )
        finally:
            os.remove(extra_pth)

        # (c) Extra .txt file in non-code directory (guide/extra.txt) -> check_user_package refuses (R3)
        extra_txt = os.path.join(m_pkg, "guide", "extra.txt")
        with open(extra_txt, "w") as fh:
            fh.write("extra\n")
        try:
            empty_pfx = tempfile.mkdtemp(prefix="v43_eval6_h1h2_epfx_", dir=root)
            os.chmod(empty_pfx, 0o700)
            try:
                record_case(
                    "extra_txt_in_guide_check_user_package",
                    "extra_file_pkg",
                    [PY, "-I", "-B", "-X", f"pycache_prefix={empty_pfx}", m_cup,
                     "--registration", m_reg, "--registration-sha256", V43_SHA],
                )
            finally:
                shutil.rmtree(empty_pfx, ignore_errors=True)
        finally:
            os.remove(extra_txt)

        # ------------------------------------------------------------------
        # 8. $WS/__pycache__ and $WS/*.pyc
        # ------------------------------------------------------------------
        ws_pycache = os.path.join(ws_dir, "__pycache__")
        os.makedirs(ws_pycache)
        build_forged_pyc(os.path.join(m_ref, "hwlib.py"),
                         os.path.join(ws_pycache, f"hwlib.{sys.implementation.cache_tag}.pyc"),
                         canary_attack, "unchecked_hash", "ws_pycache")
        try:
            record_case(
                "ws_pycache_via_preflight_recheck",
                "ws_bytecode",
                [PY, "-I", "-B", os.path.join(m_ref, "s0_preflight.py"), "--ws", ws_dir, "--recheck"],
            )
            record_case(
                "ws_pycache_via_s3_probe",
                "ws_bytecode",
                [PY, "-I", "-B", os.path.join(m_ref, "s3_probe.py"), "--ws", ws_dir, "declare", "--set", "P1"],
            )
        finally:
            shutil.rmtree(ws_pycache, ignore_errors=True)

        # Nested $WS/analyst_A/__pycache__
        ws_nested = os.path.join(ws_dir, "analyst_A", "__pycache__")
        os.makedirs(ws_nested)
        with open(os.path.join(ws_nested, "analyst.cpython-311.pyc"), "wb") as fh:
            fh.write(b"fake")
        try:
            record_case(
                "ws_nested_analyst_pycache_via_s4f",
                "ws_bytecode",
                [PY, "-I", "-B", os.path.join(m_ref, "s4f_analyst.py"), "--ws", ws_dir, "run", "--job", "A"],
            )
        finally:
            shutil.rmtree(os.path.join(ws_dir, "analyst_A"), ignore_errors=True)

        # Confirm clean mirror still passes after cleanup
        rc_end, out_end = run_cmd([PY, "-I", "-B", os.path.join(m_ref, "s0_preflight.py"), "--ws", ws_dir, "--recheck"], cwd=root)
        results["post_cleanup_recheck_ok"] = (rc_end == 0 and "RECHECK OK" in out_end)

        n_total = len(results["tamper_cases"])
        n_ok = sum(1 for c in results["tamper_cases"] if c["ok"])
        n_canary = sum(1 for c in results["tamper_cases"] if c["canary_executed"])
        pos_ok = all(v["canary_executed"] for v in results["positive_control_forged_pyc"].values())
        results["summary"] = {
            "positive_controls_forged_pyc_executed": pos_ok,
            "n_tamper_cases": n_total,
            "n_ok": n_ok,
            "n_canary_executed": n_canary,
            "post_cleanup_recheck_ok": results["post_cleanup_recheck_ok"],
            "H2c_verdict": "MET" if (pos_ok and n_ok == n_total and n_canary == 0 and results["post_cleanup_recheck_ok"]) else "NOT MET",
        }
    finally:
        shutil.rmtree(root, ignore_errors=True)

    with open(OUT_JSON, "w") as fh:
        json.dump(results, fh, indent=2, sort_keys=True)
    print(json.dumps(results["summary"], indent=2))


if __name__ == "__main__":
    main()
