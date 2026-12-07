"""Independent Check 2: Bytecode (.pyc) tamper refusal verification.

Creates an isolated mirror of w15_campaign_v4_3/USER_PACKAGE and campaign_v4_3_DRAFT.json
in /tmp/v43_eval6_pre_tamper/, verifies:
  0. Positive control: our forged timestamp-based and unchecked-hash .pyc files ARE valid
     Python 3.11 bytecode that DOES write a canary sentinel file when imported by plain
     `python -I` (without verified_run / pycache_prefix).
  1. Clean copy passes check_user_package.py, reblind_v4x.py, s0_preflight.py, s3_probe.py,
     and s4g_referee.py (both via verified_run.py and direct invocation).
  2. Planting forged .pyc files (BOTH timestamp-based AND PEP-552 unchecked-hash headers,
     in __pycache__/<mod>.cpython-311.pyc AND legacy side-by-side <mod>.pyc) for:
       - guide/ref/hwlib.py
       - protocol42/referee_v42.py
       - protocol42/budget_v42.py
       - rule/rule_v42_extras.py
       - guide/ref/s3_probe.py
       - guide/ref/verified_run.py
     plus workspace / instance / pycache_prefix bytecode planting:
     EVERY planted case is refused with non-zero exit across verified_run.py, direct CLI
     invocation, and check_user_package.py, with ZERO canary files written!

Deletes /tmp/v43_eval6_pre_tamper/ upon completion.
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
import time

R6_REAL = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
PY = "/Users/topamini/code/양자연구/.venv/bin/python"
TMP_ROOT = "/tmp/v43_eval6_pre_tamper"
OUT_PATH = os.path.join(R6_REAL, "verification", "v_eval6_pre", "c2_pyc_tamper_out.json")

ENV_CLEAN = {
    "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
    "HOME": os.environ.get("HOME", "/tmp"),
    "PYTHONDONTWRITEBYTECODE": "1",
    "OMP_NUM_THREADS": "2",
    "VECLIB_MAXIMUM_THREADS": "2",
    "OPENBLAS_NUM_THREADS": "2",
}


def sha256_file(path: str) -> str:
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def make_forged_pyc(src_py: str, pyc_path: str, canary_path: str, header_kind: str) -> None:
    """Forge a valid Python 3.11 .pyc whose bytecode writes canary_path if executed."""
    payload = (
        f"import pathlib as _p\n"
        f"_p.Path({canary_path!r}).write_text('CANARY_EXECUTED\\n', encoding='utf-8')\n"
        f"CANARY_WAS_RUN = True\n"
    )
    code_obj = compile(payload, src_py, "exec")
    marshaled = marshal.dumps(code_obj)
    magic = importlib.util.MAGIC_NUMBER  # 4 bytes
    st = os.stat(src_py)
    if header_kind == "timestamp":
        # PEP 552: bitfield=0 -> 4-byte mtime + 4-byte size (both mod 2^32)
        header = magic + struct.pack("<III", 0, int(st.st_mtime) & 0xFFFFFFFF, st.st_size & 0xFFFFFFFF)
    elif header_kind == "unchecked_hash":
        # PEP 552: bitfield=1 (hash-based, check_source=False) -> CPython trusts unconditionally
        header = magic + struct.pack("<IQ", 1, 0x1122334455667788)
    else:
        raise ValueError(header_kind)
    os.makedirs(os.path.dirname(pyc_path), exist_ok=True)
    with open(pyc_path, "wb") as fh:
        fh.write(header + marshaled)


def run_cmd(cmd: list[str], cwd: str | None = None, env_extra: dict | None = None) -> dict:
    env = dict(ENV_CLEAN)
    if env_extra:
        env.update(env_extra)
    p = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, timeout=60)
    return {
        "rc": p.returncode,
        "stdout_tail": p.stdout.strip().splitlines()[-3:] if p.stdout.strip() else [],
        "stderr_tail": p.stderr.strip().splitlines()[-3:] if p.stderr.strip() else [],
    }


def positive_control_forged_pyc(tmp_root: str) -> dict:
    """Prove our forged timestamp and unchecked_hash .pyc files DO execute under naive Python."""
    pc_dir = os.path.join(tmp_root, "pos_ctrl")
    os.makedirs(pc_dir, exist_ok=True)
    results = {}
    for kind in ("timestamp", "unchecked_hash"):
        sub = os.path.join(pc_dir, kind)
        os.makedirs(sub, exist_ok=True)
        mod_py = os.path.join(sub, "victim_mod.py")
        with open(mod_py, "w", encoding="utf-8") as fh:
            fh.write("SAFE_SOURCE = True\n")
        canary = os.path.join(sub, "canary.txt")
        pyc = importlib.util.cache_from_source(mod_py)
        make_forged_pyc(mod_py, pyc, canary, kind)
        # Naive python -I -B (no pycache_prefix, no verified_run) importing from sub
        r = run_cmd([PY, "-I", "-B", "-c", f"import sys; sys.path.insert(0, {sub!r}); import victim_mod"])
        fired = os.path.exists(canary)
        results[kind] = {"rc": r["rc"], "canary_written": fired, "pyc_rel": os.path.relpath(pyc, sub)}
        assert fired, f"Positive control failed: naive CPython did not execute forged {kind} .pyc!"
    return results


def setup_mirror(tmp_root: str) -> dict:
    """Build /tmp/v43_eval6_pre_tamper/repo/research/r6_m4_redesign/ with REAL copy of w15."""
    r6_tmp = os.path.join(tmp_root, "repo", "research", "r6_m4_redesign")
    os.makedirs(r6_tmp, exist_ok=True)
    # Symlink read-only prior directories (never written to)
    for d in ("w7_campaign", "w8_hdirect", "w9_rules3", "w10_tools",
              "w11_campaign_v4", "w13_campaign_v4_1", "w14_campaign_v4_2"):
        os.symlink(os.path.join(R6_REAL, d), os.path.join(r6_tmp, d))
    # Real copy of w15 USER_PACKAGE + campaign_v4_3_DRAFT.json
    w15_tmp = os.path.join(r6_tmp, "w15_campaign_v4_3")
    os.makedirs(w15_tmp, exist_ok=True)
    pkg_tmp = os.path.join(w15_tmp, "USER_PACKAGE")
    shutil.copytree(os.path.join(R6_REAL, "w15_campaign_v4_3", "USER_PACKAGE"), pkg_tmp)
    reg_tmp = os.path.join(w15_tmp, "campaign_v4_3_DRAFT.json")
    shutil.copy2(os.path.join(R6_REAL, "w15_campaign_v4_3", "campaign_v4_3_DRAFT.json"), reg_tmp)
    reg_sha = sha256_file(reg_tmp)
    pyc_empty = os.path.join(tmp_root, "empty_pycache")
    os.makedirs(pyc_empty, mode=0o700, exist_ok=True)
    return {
        "r6": r6_tmp,
        "pkg": pkg_tmp,
        "g": os.path.join(pkg_tmp, "guide", "ref"),
        "reg": reg_tmp,
        "reg_sha": reg_sha,
        "inst": os.path.join(tmp_root, "inst"),
        "ws": os.path.join(tmp_root, "ws"),
        "pyc_empty": pyc_empty,
    }


def main():
    t0 = time.time()
    if os.path.exists(TMP_ROOT):
        shutil.rmtree(TMP_ROOT)
    os.makedirs(TMP_ROOT, mode=0o700)

    try:
        pos_ctrl = positive_control_forged_pyc(TMP_ROOT)
        M = setup_mirror(TMP_ROOT)
        vrun = os.path.join(M["g"], "verified_run.py")
        check_pkg = os.path.join(M["pkg"], "tools", "check_user_package.py")
        reblind = os.path.join(M["pkg"], "secrets", "reblind_v4x.py")
        s0 = os.path.join(M["g"], "s0_preflight.py")
        s3 = os.path.join(M["g"], "s3_probe.py")
        s4g = os.path.join(M["g"], "s4g_referee.py")

        # --- 1. Clean baseline passes ---
        clean = {}
        clean["check_user_package"] = run_cmd([
            PY, "-I", "-B", "-X", f"pycache_prefix={M['pyc_empty']}",
            check_pkg, "--registration", M["reg"], "--registration-sha256", M["reg_sha"],
        ])
        assert clean["check_user_package"]["rc"] == 0, f"Clean check_user_package failed: {clean['check_user_package']}"

        clean["reblind_prepare"] = run_cmd([
            PY, "-I", "-B", reblind, "prepare",
            "--registration", M["reg"], "--registration-sha256", M["reg_sha"], "--out", M["inst"],
        ])
        assert clean["reblind_prepare"]["rc"] == 0, f"Clean reblind failed: {clean['reblind_prepare']}"

        with open(os.path.join(M["inst"], "INSTANCE.json"), "r", encoding="utf-8") as fh:
            inst_sha = json.load(fh)["derived_sha256"]

        clean["s0_preflight_direct"] = run_cmd([
            PY, "-I", "-B", s0, "--ws", M["ws"], "--rehearsal",
            "--instance", M["inst"], "--campaign-sha256", inst_sha,
        ])
        assert clean["s0_preflight_direct"]["rc"] == 0, f"Clean s0_preflight failed: {clean['s0_preflight_direct']}"

        clean["s0_recheck_via_verified_run"] = run_cmd([
            PY, "-I", "-B", vrun, s0, "--ws", M["ws"], "--recheck",
        ])
        assert clean["s0_recheck_via_verified_run"]["rc"] == 0, clean["s0_recheck_via_verified_run"]

        clean["s0_recheck_direct"] = run_cmd([
            PY, "-I", "-B", s0, "--ws", M["ws"], "--recheck",
        ])
        assert clean["s0_recheck_direct"]["rc"] == 0, clean["s0_recheck_direct"]

        clean["s3_probe_offline_direct"] = run_cmd([
            PY, "-I", "-B", s3, "--ws", M["ws"], "offline", "--job", "P1",
        ])
        assert clean["s3_probe_offline_direct"]["rc"] == 0, clean["s3_probe_offline_direct"]

        clean["s4g_referee_final_via_verified_run"] = run_cmd([
            PY, "-I", "-B", vrun, s4g, "--ws", M["ws"], "final",
        ])
        assert clean["s4g_referee_final_via_verified_run"]["rc"] == 0, clean["s4g_referee_final_via_verified_run"]

        # Remove outcome.json so s4g_referee can also be invoked repeatedly during tamper checks
        outcome_p = os.path.join(M["ws"], "publish", "outcome.json")
        if os.path.exists(outcome_p):
            os.remove(outcome_p)

        # --- 2. Independent .pyc tamper planting tests ---
        canary_dir = os.path.join(TMP_ROOT, "canaries")
        os.makedirs(canary_dir, exist_ok=True)

        targets = [
            ("hwlib",           "guide/ref/hwlib.py",           s0,  ["--ws", M["ws"], "--recheck"]),
            ("budget_v42",      "protocol42/budget_v42.py",     s0,  ["--ws", M["ws"], "--recheck"]),
            ("referee_v42",     "protocol42/referee_v42.py",    s4g, ["--ws", M["ws"], "final"]),
            ("rule_v42_extras", "rule/rule_v42_extras.py",      s4g, ["--ws", M["ws"], "final"]),
            ("s3_probe",        "guide/ref/s3_probe.py",        s3,  ["--ws", M["ws"], "offline", "--job", "P1"]),
            ("verified_run",    "guide/ref/verified_run.py",    s0,  ["--ws", M["ws"], "--recheck"]),
        ]

        cases = []
        total_canaries = 0
        all_refused = True

        for mod_label, rel_py, entry_script, entry_args in targets:
            src_py = os.path.join(M["pkg"], rel_py)
            for header_kind in ("timestamp", "unchecked_hash"):
                for location_kind in ("pycache", "side_by_side"):
                    case_id = f"{mod_label}|{header_kind}|{location_kind}"
                    canary = os.path.join(canary_dir, f"canary_{mod_label}_{header_kind}_{location_kind}.txt")
                    if location_kind == "pycache":
                        pyc_path = importlib.util.cache_from_source(src_py)
                    else:
                        pyc_path = src_py + "c"  # legacy .pyc next to .py
                    make_forged_pyc(src_py, pyc_path, canary, header_kind)
                    try:
                        # Invoke via verified_run.py
                        r_vrun = run_cmd([PY, "-I", "-B", vrun, entry_script] + entry_args)
                        # Invoke directly (WITHOUT -X pycache_prefix, testing self-reexec!)
                        r_direct = run_cmd([PY, "-I", "-B", entry_script] + entry_args)
                        # Invoke check_user_package.py
                        r_pkg = run_cmd([
                            PY, "-I", "-B", "-X", f"pycache_prefix={M['pyc_empty']}",
                            check_pkg, "--registration", M["reg"], "--registration-sha256", M["reg_sha"],
                        ])
                        # Also test WITHOUT -B on direct invocation? NO: keep -B per rule; wait:
                        # verify canary never written across all 3 invocations!
                        canary_hit = os.path.exists(canary)
                        if canary_hit:
                            total_canaries += 1
                        ok = (r_vrun["rc"] != 0) and (r_direct["rc"] != 0) and (r_pkg["rc"] != 0) and (not canary_hit)
                        if not ok:
                            all_refused = False
                        cases.append({
                            "case": case_id,
                            "target": rel_py,
                            "header_kind": header_kind,
                            "location": location_kind,
                            "verified_run": r_vrun,
                            "direct_cli": r_direct,
                            "check_user_package": r_pkg,
                            "canary_written": canary_hit,
                            "refused_all": ok,
                        })
                    finally:
                        if os.path.exists(pyc_path):
                            os.remove(pyc_path)
                        pdir = os.path.dirname(pyc_path)
                        if os.path.basename(pdir) == "__pycache__" and os.path.isdir(pdir) and not os.listdir(pdir):
                            os.rmdir(pdir)

        # --- 3. Extra locations: workspace __pycache__, instance __pycache__, and poisoned R6_PYCACHE ---
        extra_cases = []
        for loc_name, base_dir, check_entry, check_args in (
            ("ws_pycache_hwlib",   M["ws"],   s0, ["--ws", M["ws"], "--recheck"]),
            ("inst_pycache_hwlib", M["inst"], s0, ["--ws", M["ws"], "--recheck"]),
        ):
            canary = os.path.join(canary_dir, f"canary_{loc_name}.txt")
            pyc_path = os.path.join(base_dir, "__pycache__", "hwlib.cpython-311.pyc")
            make_forged_pyc(os.path.join(M["pkg"], "guide/ref/hwlib.py"), pyc_path, canary, "unchecked_hash")
            try:
                r_vrun = run_cmd([PY, "-I", "-B", vrun, check_entry] + check_args)
                r_direct = run_cmd([PY, "-I", "-B", check_entry] + check_args)
                canary_hit = os.path.exists(canary)
                if canary_hit:
                    total_canaries += 1
                ok = (r_vrun["rc"] != 0) and (r_direct["rc"] != 0) and (not canary_hit)
                if not ok:
                    all_refused = False
                extra_cases.append({
                    "case": loc_name,
                    "verified_run": r_vrun,
                    "direct_cli": r_direct,
                    "canary_written": canary_hit,
                    "refused_all": ok,
                })
            finally:
                shutil.rmtree(os.path.join(base_dir, "__pycache__"), ignore_errors=True)

        # Poisoned R6_PYCACHE directory: plant forged hwlib .pyc inside pycache_prefix tree
        poison_pfx = os.path.join(TMP_ROOT, "poisoned_pycache_prefix")
        os.makedirs(poison_pfx, mode=0o700, exist_ok=True)
        canary_pfx = os.path.join(canary_dir, "canary_poisoned_prefix.txt")
        hw_src = os.path.join(M["pkg"], "guide/ref/hwlib.py")
        # Mirror path that CPython pycache_prefix would look up: <prefix>/<abs_path_without_leading_slash>.cpython-311.pyc
        pfx_pyc = os.path.join(poison_pfx, hw_src.lstrip("/"))[:-3] + ".cpython-311.pyc"
        make_forged_pyc(hw_src, pfx_pyc, canary_pfx, "unchecked_hash")
        r_pkg_pfx = run_cmd([
            PY, "-I", "-B", "-X", f"pycache_prefix={poison_pfx}",
            check_pkg, "--registration", M["reg"], "--registration-sha256", M["reg_sha"],
        ])
        # Running s0_preflight via r6py with poisoned prefix: verified_run replaces pycache_prefix with a fresh empty 0700 dir!
        r_s0_pfx = run_cmd([
            PY, "-I", "-B", "-X", f"pycache_prefix={poison_pfx}",
            s0, "--ws", M["ws"], "--recheck",
        ])
        canary_pfx_hit = os.path.exists(canary_pfx)
        if canary_pfx_hit:
            total_canaries += 1
        pfx_ok = (r_pkg_pfx["rc"] != 0) and (not canary_pfx_hit)
        if not pfx_ok:
            all_refused = False
        extra_cases.append({
            "case": "poisoned_R6_PYCACHE_prefix",
            "check_user_package": r_pkg_pfx,
            "s0_recheck_ignores_poisoned_prefix": r_s0_pfx,
            "canary_written": canary_pfx_hit,
            "refused_by_check_pkg_and_zero_canary": pfx_ok,
        })

        # --- 4. Post-cleanup clean verification ---
        post_clean = run_cmd([PY, "-I", "-B", vrun, s0, "--ws", M["ws"], "--recheck"])
        assert post_clean["rc"] == 0, post_clean

        remaining_canaries = os.listdir(canary_dir)
        out = {
            "check": "C2_pyc_tamper_independent",
            "elapsed_s": round(time.time() - t0, 3),
            "positive_control": pos_ctrl,
            "clean_baseline": clean,
            "n_package_tamper_cases": len(cases),
            "n_package_tamper_refused": sum(1 for c in cases if c["refused_all"]),
            "n_extra_cases": len(extra_cases),
            "n_extra_ok": sum(1 for c in extra_cases if c.get("refused_all", c.get("refused_by_check_pkg_and_zero_canary"))),
            "total_canaries_written": total_canaries,
            "remaining_canary_files": remaining_canaries,
            "post_cleanup_clean_recheck": post_clean,
            "all_passed": all_refused and total_canaries == 0 and len(remaining_canaries) == 0 and post_clean["rc"] == 0,
            "package_cases": cases,
            "extra_cases": extra_cases,
        }
        with open(OUT_PATH, "w", encoding="utf-8") as fh:
            json.dump(out, fh, indent=2, sort_keys=True)

        print("=== CHECK 2 SUMMARY ===")
        print(f"Positive control (naive CPython executes forged timestamp & unchecked_hash .pyc): "
              f"timestamp={pos_ctrl['timestamp']['canary_written']}, unchecked_hash={pos_ctrl['unchecked_hash']['canary_written']}")
        print(f"Clean baseline passes (check_user_package, reblind, s0, s3, s4g): OK")
        print(f"Package .pyc tamper cases refused : {out['n_package_tamper_refused']}/{out['n_package_tamper_cases']}")
        print(f"Extra location cases passed       : {out['n_extra_ok']}/{out['n_extra_cases']}")
        print(f"Total canary files written        : {total_canaries}")
        print(f"ALL PASSED                        : {out['all_passed']}")
    finally:
        if os.path.exists(TMP_ROOT):
            shutil.rmtree(TMP_ROOT)
        assert not os.path.exists(TMP_ROOT), f"Failed to delete {TMP_ROOT}"


if __name__ == "__main__":
    main()
