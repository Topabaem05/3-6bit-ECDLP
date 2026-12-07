"""Independent V-eval6 H6 (Analyst Isolation + Import/Open Closure Audit + C3 Pack/Run/Record) Verifier.

Read-only on frozen Campaign v4.3, allowlist, and USER_PACKAGE.
All throwaway scratch dirs live strictly under /tmp/v43_eval6_h4h6_* and are cleaned up on exit.
Never touches IBM, never reads sealed maps or credentials, never writes inside w8-w15.
"""
from __future__ import annotations

import base64
import hashlib
import importlib.util
import json
import math
import os
import shutil
import subprocess
import sys
import sysconfig
import tarfile
import textwrap

import numpy as np

R6_DIR = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
REPO_ROOT = "/Users/topamini/code/양자연구"
PYTHON_BIN = "/Users/topamini/code/양자연구/.venv/bin/python"
REG_PATH = os.path.join(R6_DIR, "w15_campaign_v4_3/campaign_v4_3.json")
ALLOW_PATH = os.path.join(R6_DIR, "w15_campaign_v4_3/analyst_allowlist_v4_3.json")
S4F_PATH = os.path.join(R6_DIR, "w15_campaign_v4_3/USER_PACKAGE/guide/ref/s4f_analyst.py")
S0_PATH = os.path.join(R6_DIR, "w15_campaign_v4_3/USER_PACKAGE/guide/ref/s0_preflight.py")
EXPECTED_REG_SHA256 = "668b8444aa1ed8e2acc5078b9cdb19bd6738a88a9ead205f667c228e5935fb48"
EXPECTED_ALLOW_SHA256 = "d865c36b03d4f004667b4c0f0c72d305f110d71262ddb91c45851c6bab561004"
OUT_JSON = os.path.join(R6_DIR, "verification/v_eval6_parts/H4H6/h6_raw.json")

TMP_ANALYST_BASE = "/tmp/v43_eval6_h4h6_analyst"
TMP_PYC_DIR = "/tmp/v43_eval6_h4h6_pyc"
TMP_C3_BASE = "/tmp/v43_eval6_h4h6_c3"


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(path: str) -> str:
    with open(path, "rb") as fh:
        return sha256_bytes(fh.read())


def clean_tmp():
    for d in (TMP_ANALYST_BASE, TMP_PYC_DIR, TMP_C3_BASE):
        if os.path.lexists(d):
            shutil.rmtree(d, ignore_errors=True)


def synthetic_ideal_law(d: int, ma: int = 4, mb: int = 4, r: int = 11) -> np.ndarray:
    """Pure Fejer formula for synthetic shots (reads no sealed map or repo module)."""
    Ma, Mb = 1 << ma, 1 << mb
    k = np.arange(r)

    def fejer(M, x):
        f = x - np.round(x)
        out = np.ones_like(f, dtype=float)
        nz = np.abs(f) > 1e-13
        out[nz] = (np.sin(np.pi * M * f[nz]) / (M * np.sin(np.pi * f[nz]))) ** 2
        return out

    fu = fejer(Ma, k[:, None] / r - np.arange(Ma)[None, :] / Ma)
    fv = fejer(Mb, ((k * d) % r)[:, None] / r - np.arange(Mb)[None, :] / Mb)
    P = (fu.T @ fv / r).ravel()
    P = np.clip(P, 0.0, None)
    return P / P.sum()


def pattern_cell(bits: str) -> int:
    b = [int(c) for c in bits]
    return 16 * sum(b[i] << i for i in range(4)) + sum(b[4 + i] << i for i in range(4))


def make_synthetic_shots(reg: dict, reg_sha: str, job_name: str, seed: int) -> dict:
    """Create a realistic, valid r6-campaign-v4-shots/1 payload without reading any sealed map."""
    rng = np.random.default_rng(seed)
    job = next(j for j in reg["jobs"] if j["name"] == job_name)
    cal_pats = reg["calibration"]["patterns"]
    exp_sha = reg["pins"]["w10_tools/operator/export_shots.py"]
    pubs_out = []
    for idx, p in enumerate(job["pubs"]):
        cid = str(p["id"])
        role = str(p["role"])
        n = int(p["shots"])
        if role == "cal":
            ec = pattern_cell(cal_pats[cid])
            probs = np.full(256, 0.02 / 255.0)
            probs[ec] = 0.98
            cells = rng.choice(256, size=n, p=probs).astype(np.uint8)
        elif role == "kf":
            cells = rng.integers(0, 256, size=n, dtype=np.uint8)
        else:
            # Arbitrary synthetic key independent of any sealed map
            d_syn = (idx % 10) + 1
            P_id = synthetic_ideal_law(d_syn)
            probs = 0.55 * P_id + 0.45 / 256.0
            probs /= probs.sum()
            cells = rng.choice(256, size=n, p=probs).astype(np.uint8)
        raw = cells.tobytes()
        pubs_out.append({
            "index": idx,
            "id": cid,
            "n": n,
            "cells_b64": base64.b64encode(raw).decode("ascii"),
            "cells_sha256": sha256_bytes(raw),
            "metadata_id_checked": True,
            "shots_registered": n,
        })
    return {
        "format": "r6-campaign-v4-shots/1",
        "job": job_name,
        "campaign_sha256": reg_sha,
        "ma": 4,
        "mb": 4,
        "registers": {"a": "ca", "b": "cb"},
        "record_convention": "ca[i] -> bit i, cb[i] -> bit 4+i; u = sum ca[i] 2^i, v = sum cb[i] 2^i; cell x = 16 u + v",
        "row_order": "synthetic i.i.d. per-shot row order",
        "exporter_sha256": exp_sha,
        "pubs": pubs_out,
    }


def list_bytecode(root: str) -> list[str]:
    hits = []
    if not os.path.exists(root):
        return hits
    for dp, dn, fs in os.walk(root, followlinks=False):
        for x in dn + fs:
            if x == "__pycache__" or x.endswith((".pyc", ".pyo")):
                hits.append(os.path.relpath(os.path.join(dp, x), root))
    return sorted(hits)


def run_audited_analyst(job_name: str, isolated_dir: str, pyc_dir: str, reg_sha: str, audit_out_path: str) -> dict:
    """Run analyst_v41.py inside isolated_dir under sys.addaudithook via python -I -B -X pycache_prefix=... -c."""
    harness = textwrap.dedent(f"""
        import json, os, sys

        AUDIT_OUT = {audit_out_path!r}
        JOB = {job_name!r}
        CSHA = {reg_sha!r}

        events = []
        recording = True

        def hook(event, args):
            if not recording:
                return
            if event in (
                "import", "open", "os.scandir", "os.listdir",
                "subprocess.Popen", "os.system", "os.exec", "os.posix_spawn",
                "socket.connect", "socket.getaddrinfo", "socket.bind",
            ):
                safe = []
                for a in args:
                    if isinstance(a, (str, int, float, bool, type(None))):
                        safe.append(a)
                    elif isinstance(a, bytes):
                        safe.append(a.decode("utf-8", errors="replace"))
                    elif isinstance(a, os.PathLike):
                        safe.append(os.fspath(a))
                    else:
                        safe.append(repr(a)[:200])
                events.append({{"event": event, "args": safe}})

        pre_modules = set(sys.modules.keys())
        sys.addaudithook(hook)

        # Now add current isolated directory to sys.path (as python -I -B analyst_v41.py would load from cwd)
        cwd = os.getcwd()
        sys.path.insert(0, cwd)
        import analyst_v41
        analyst_v41.main([
            "--shots", f"shots_{{JOB}}.json",
            "--view", "analyst_view.json",
            "--campaign", "campaign_v4_3.json",
            "--campaign-sha256", CSHA,
            "--prereg", "prereg_rule_s_v3.json",
            "--out", "out",
        ])

        recording = False
        new_modules = {{}}
        for name, mod in sorted(sys.modules.items()):
            if name not in pre_modules:
                new_modules[name] = getattr(mod, "__file__", None)

        payload = {{
            "cwd": cwd,
            "flags": {{
                "isolated": sys.flags.isolated,
                "dont_write_bytecode": sys.flags.dont_write_bytecode,
                "pycache_prefix": sys.pycache_prefix,
            }},
            "events": events,
            "new_modules": new_modules,
        }}
        with open(AUDIT_OUT, "w") as fh:
            json.dump(payload, fh, indent=2, sort_keys=True)
    """).strip()

    env = {
        "PATH": "/usr/bin:/bin",
        "HOME": isolated_dir,
        "PYTHONDONTWRITEBYTECODE": "1",
        "OMP_NUM_THREADS": "2",
        "VECLIB_MAXIMUM_THREADS": "2",
        "OPENBLAS_NUM_THREADS": "2",
    }
    cmd = [PYTHON_BIN, "-I", "-B", "-X", f"pycache_prefix={pyc_dir}", "-c", harness]
    proc = subprocess.run(cmd, cwd=isolated_dir, env=env, capture_output=True, text=True)
    audit = json.load(open(audit_out_path)) if os.path.exists(audit_out_path) else None
    return {
        "returncode": proc.returncode,
        "stdout": proc.stdout.strip(),
        "stderr": proc.stderr.strip(),
        "audit": audit,
    }


def classify_audit(audit: dict, isolated_dir: str, pyc_dir: str) -> dict:
    """Classify every import, new module, open, scandir, listdir, subprocess, and socket event."""
    iso_real = os.path.realpath(isolated_dir)
    pyc_real = os.path.realpath(pyc_dir)
    repo_real = os.path.realpath(REPO_ROOT)
    r6_real = os.path.realpath(R6_DIR)
    venv_real = os.path.realpath(os.path.join(REPO_ROOT, ".venv"))
    stdlib_names = set(getattr(sys, "stdlib_module_names", set())) | set(sys.builtin_module_names)
    stdlib_dirs = set()
    for key in ("stdlib", "platstdlib"):
        p = sysconfig.get_path(key)
        if p:
            stdlib_dirs.add(os.path.realpath(p))
    for pref in {sys.prefix, sys.base_prefix, sys.exec_prefix, sys.base_exec_prefix}:
        if pref:
            stdlib_dirs.add(os.path.realpath(pref))

    allow_mod_names = {"analyst_v41", "analyst_pinned_v41", "kfg_pinned_v41", "rule_s_v3_pinned", "analyst", "kfg_v41", "rule_s_v3"}

    forbidden_mod_substrings = ("qiskit", "scipy", "dmsim", "hwlib", "referee", "reblind", "compile_hdirect", "decoder", "budget", "export_shots", "sealed", "user_package")
    forbidden_path_substrings = (
        "sealed", "sigma", "psi", "dmsim", "qiskit", "scipy", "user_package",
        "compile_hdirect", "referee", "reblind", "w8_hdirect", "w9_rules3",
        "w10_tools", "w11_campaign", "w12_", "w13_campaign", "w14_campaign",
        "w15_campaign", "kf_gap", "verification", "operator", "credentials", ".qiskit",
    )

    # 1. Import closure: separate actually loaded modules (new_modules) vs failed speculative import attempts
    import_events = [e["args"][0] for e in audit["events"] if e["event"] == "import"]
    loaded_modules = audit["new_modules"]
    loaded_roots = sorted({m.split(".")[0] for m in loaded_modules})
    non_allowed_loaded = []
    failed_speculative_imports = []

    for modname in sorted(set(import_events) | set(loaded_modules.keys())):
        root = modname.split(".")[0]
        if modname not in loaded_modules:
            failed_speculative_imports.append(modname)
            if any(s in modname.lower() for s in forbidden_mod_substrings):
                non_allowed_loaded.append({"module": modname, "file": None, "forbidden_match": True, "loaded": False})
            continue
        mfile = loaded_modules.get(modname)
        mfile_real = os.path.realpath(mfile) if isinstance(mfile, str) and os.path.exists(mfile) else None
        is_stdlib = root in stdlib_names or (mfile_real is not None and any(mfile_real.startswith(d + os.sep) for d in stdlib_dirs) and not mfile_real.startswith(venv_real + os.sep))
        is_numpy = (root == "numpy") or (mfile_real is not None and "/site-packages/numpy" in mfile_real)
        is_allowlisted = (modname in allow_mod_names) and (mfile_real is None or mfile_real.startswith(iso_real + os.sep))
        is_builtin_internal = root.startswith("_") and (mfile_real is None or not mfile_real.startswith(venv_real + os.sep))
        if not (is_stdlib or is_numpy or is_allowlisted or is_builtin_internal):
            non_allowed_loaded.append({"module": modname, "file": mfile, "loaded": True})
        if any(s in modname.lower() for s in forbidden_mod_substrings):
            non_allowed_loaded.append({"module": modname, "file": mfile, "forbidden_match": True, "loaded": True})

    # 2. Open / scandir / listdir closure
    fs_events = [e for e in audit["events"] if e["event"] in ("open", "os.scandir", "os.listdir")]
    isolated_opens = []
    pyc_prefix_probes = []
    venv_opens = []
    venv_non_numpy_opens = []
    stdlib_os_opens = []
    repo_non_venv_opens = []
    forbidden_opens = []
    other_opens = []

    for e in fs_events:
        ev = e["event"]
        raw_p = e["args"][0] if e["args"] else None
        mode = e["args"][1] if (ev == "open" and len(e["args"]) > 1) else None
        if isinstance(raw_p, int):
            stdlib_os_opens.append({"event": ev, "path": f"<fd:{raw_p}>", "mode": mode})
            continue
        if raw_p is None:
            continue
        abs_p = raw_p if os.path.isabs(raw_p) else os.path.join(iso_real, raw_p)
        real_p = os.path.realpath(abs_p)
        rec = {"event": ev, "raw": raw_p, "real": real_p, "mode": mode}

        if real_p == iso_real or real_p.startswith(iso_real + os.sep):
            isolated_opens.append(rec)
        elif real_p == pyc_real or real_p.startswith(pyc_real + os.sep):
            # Read-only lookup into empty -X pycache_prefix directory (proves no source-adjacent .pyc read)
            if mode and any(c in str(mode) for c in ("w", "a", "x", "+")):
                forbidden_opens.append(dict(rec, reason="write_to_pycache_prefix"))
            else:
                pyc_prefix_probes.append(rec)
        elif real_p.startswith(venv_real + os.sep):
            rel_venv = os.path.relpath(real_p, venv_real)
            venv_opens.append(rel_venv)
            low_rv = rel_venv.lower()
            if any(bad in low_rv for bad in ("qiskit", "scipy", "dmsim")):
                forbidden_opens.append(rec)
            elif not (rel_venv.startswith("lib/python3.11/site-packages/numpy") or rel_venv in ("lib/python3.11/site-packages", "lib/python3.11", "pyvenv.cfg") or rel_venv.endswith(".pth")):
                venv_non_numpy_opens.append(rel_venv)
        elif real_p == repo_real or real_p.startswith(repo_real + os.sep) or real_p.startswith(r6_real + os.sep):
            repo_non_venv_opens.append(rec)
            forbidden_opens.append(rec)
        elif any(real_p == d or real_p.startswith(d + os.sep) for d in stdlib_dirs) or real_p.startswith(("/usr/", "/System/", "/Library/", "/etc/", "/private/etc/", "/dev/")):
            stdlib_os_opens.append(rec)
        else:
            other_opens.append(rec)

        # Independent substring check across non-isolated, non-pyc-prefix paths
        if not (real_p == iso_real or real_p.startswith(iso_real + os.sep) or real_p == pyc_real or real_p.startswith(pyc_real + os.sep)):
            low = real_p.lower()
            if any(s in low for s in forbidden_path_substrings):
                if rec not in forbidden_opens:
                    forbidden_opens.append(rec)

    # 3. Subprocess / network events
    proc_net_events = [
        e for e in audit["events"]
        if e["event"] in ("subprocess.Popen", "os.system", "os.exec", "os.posix_spawn",
                          "socket.connect", "socket.getaddrinfo", "socket.bind")
    ]

    return {
        "n_total_audit_events": len(audit["events"]),
        "n_import_events": len(import_events),
        "n_loaded_modules": len(loaded_modules),
        "loaded_top_level_roots": loaded_roots,
        "failed_speculative_imports": sorted(set(failed_speculative_imports)),
        "non_allowed_loaded_imports": non_allowed_loaded,
        "n_fs_events": len(fs_events),
        "isolated_dir_opens": isolated_opens,
        "n_pycache_prefix_read_probes": len(pyc_prefix_probes),
        "n_venv_opens": len(venv_opens),
        "venv_non_numpy_opens": sorted(set(venv_non_numpy_opens)),
        "n_stdlib_os_opens": len(stdlib_os_opens),
        "repo_non_venv_opens": repo_non_venv_opens,
        "forbidden_opens": forbidden_opens,
        "other_opens": other_opens,
        "subprocess_or_network_events": proc_net_events,
        "import_closure_clean": len(non_allowed_loaded) == 0,
        "open_closure_clean": (
            len(repo_non_venv_opens) == 0
            and len(forbidden_opens) == 0
            and len(other_opens) == 0
            and len(venv_non_numpy_opens) == 0
            and len(proc_net_events) == 0
        ),
    }


def run_cli(script: str, args: list[str], cwd: str) -> dict:
    env = {
        "PATH": "/usr/bin:/bin",
        "HOME": cwd,
        "PYTHONDONTWRITEBYTECODE": "1",
        "OMP_NUM_THREADS": "2",
        "VECLIB_MAXIMUM_THREADS": "2",
        "OPENBLAS_NUM_THREADS": "2",
    }
    cmd = [PYTHON_BIN, "-I", "-B", script] + args
    proc = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True)
    return {
        "returncode": proc.returncode,
        "stdout": proc.stdout.strip(),
        "stderr": proc.stderr.strip(),
        "combined": (proc.stdout + "\n" + proc.stderr).strip(),
    }


def main() -> int:
    clean_tmp()
    try:
        reg_sha = sha256_file(REG_PATH)
        allow_sha = sha256_file(ALLOW_PATH)
        assert reg_sha == EXPECTED_REG_SHA256
        assert allow_sha == EXPECTED_ALLOW_SHA256

        with open(REG_PATH, "rb") as fh:
            reg = json.loads(fh.read().decode("utf-8"))
        with open(ALLOW_PATH, "rb") as fh:
            allow = json.loads(fh.read().decode("utf-8"))

        # ------------------------------------------------------------------ 1. Verify fixed member SHA-256 against allowlist AND pins
        allowlist_self_check = {
            "allowlist_sha256": allow_sha,
            "matches_expected": allow_sha == EXPECTED_ALLOW_SHA256,
            "matches_reg_analyst_block": allow_sha == reg["analyst"]["allowlist_sha256"],
            "matches_reg_pins": allow_sha == reg["pins"]["w15_campaign_v4_3/analyst_allowlist_v4_3.json"],
            "n_fixed_members": len(allow["fixed_members"]),
        }

        member_checks = []
        fixed_sources = {}
        for m in allow["fixed_members"]:
            fname = m["file"]
            src_rel = m["source"].split()[0]
            src_abs = os.path.join(R6_DIR, src_rel)
            actual_sha = sha256_file(src_abs)
            allow_pin = m["sha256"]
            reg_pin = reg["pins"].get(src_rel)
            # Also check specific semantic registration fields
            extra_match = True
            if fname == "analyst.py":
                extra_match = (actual_sha == reg["analyst"]["module_sha256"])
            elif fname == "rule_s_v3.py":
                extra_match = (actual_sha == reg["rule"]["module_sha256"])
            elif fname == "prereg_rule_s_v3.json":
                extra_match = (actual_sha == reg["rule"]["prereg_sha256"])
            elif fname == "analyst_view.json":
                extra_match = (actual_sha == reg["analyst"]["analyst_view_sha256"])
            elif fname == "kfg_v41.py":
                extra_match = (actual_sha == reg["kf_g"]["module_sha256"])
            elif fname == "analyst_v41.py":
                extra_match = (actual_sha == reg["analyst"]["entry_point_sha256"] == reg["kf_g"]["wrapper_sha256"])

            ok = (actual_sha == allow_pin == reg_pin) and extra_match
            member_checks.append({
                "file": fname,
                "source": src_rel,
                "actual_sha256": actual_sha,
                "allowlist_sha256": allow_pin,
                "reg_pin_sha256": reg_pin,
                "extra_reg_block_match": extra_match,
                "ok": ok,
            })
            fixed_sources[fname] = (src_abs, actual_sha)

        # ------------------------------------------------------------------ 2. Isolated empty-directory runs for Job A and Job B with sys.addaudithook
        os.makedirs(TMP_ANALYST_BASE, mode=0o700, exist_ok=True)
        os.makedirs(TMP_PYC_DIR, mode=0o700, exist_ok=True)

        shots_payloads = {
            "A": make_synthetic_shots(reg, reg_sha, "A", seed=2026120801),
            "B": make_synthetic_shots(reg, reg_sha, "B", seed=2026120802),
        }

        isolated_runs = {}
        for jname in ("A", "B"):
            iso_dir = os.path.join(TMP_ANALYST_BASE, f"job_{jname}")
            os.makedirs(iso_dir, mode=0o700)
            # Copy ONLY the 6 fixed members + campaign_v4_3.json + shots_<job>.json
            for fname, (src_abs, expected_sha) in fixed_sources.items():
                dst = os.path.join(iso_dir, fname)
                shutil.copyfile(src_abs, dst)
                assert sha256_file(dst) == expected_sha
            shutil.copyfile(REG_PATH, os.path.join(iso_dir, "campaign_v4_3.json"))
            assert sha256_file(os.path.join(iso_dir, "campaign_v4_3.json")) == reg_sha

            shots_path = os.path.join(iso_dir, f"shots_{jname}.json")
            with open(shots_path, "w") as fh:
                json.dump(shots_payloads[jname], fh, indent=1)
            shots_sha = sha256_file(shots_path)

            files_before = sorted(os.listdir(iso_dir))
            assert len(files_before) == 8, f"Expected exact 8 files, got {files_before}"

            pyc_sub = os.path.join(TMP_PYC_DIR, f"job_{jname}")
            os.makedirs(pyc_sub, mode=0o700)
            audit_log = os.path.join(TMP_ANALYST_BASE, f"audit_{jname}.json")

            run_res = run_audited_analyst(jname, iso_dir, pyc_sub, reg_sha, audit_log)
            files_after = sorted(os.listdir(iso_dir))
            out_files = sorted(os.listdir(os.path.join(iso_dir, "out"))) if os.path.isdir(os.path.join(iso_dir, "out")) else []
            pyc_in_iso = list_bytecode(iso_dir)
            pyc_in_pfx = os.listdir(pyc_sub)

            dec = json.load(open(os.path.join(iso_dir, "out", f"decode_{jname}.json"))) if f"decode_{jname}.json" in out_files else None
            kfg = json.load(open(os.path.join(iso_dir, "out", f"kfg_{jname}.json"))) if f"kfg_{jname}.json" in out_files else None

            audit_summary = classify_audit(run_res["audit"], iso_dir, pyc_sub) if run_res["audit"] else None

            # Validate decode & kfg content
            dec_ok = False
            kfg_ok = False
            n_cert = 0
            if dec and kfg:
                dec_ok = (
                    dec.get("format") == "r6-campaign-v4-decode/1"
                    and dec.get("job") == jname
                    and dec["inputs"]["campaign_sha256"] == reg_sha
                    and dec["inputs"]["shot_file"]["sha256"] == shots_sha
                    and dec["job_flags"]["complete"] is True
                    and dec["job_flags"]["canary_ok"] is True
                    and dec["job_flags"]["kf_alarm"] is False
                    and dec["job_flags"]["n_order_guard_flags"] == 0
                    and len(dec.get("commitment_sha256", "")) == 64
                )
                n_cert = sum(1 for t in dec["tables"].values() if t.get("certified") is True)
                kfg_ok = (
                    kfg.get("format") == "r6-campaign-v4.1-kfg/1"
                    and kfg.get("job") == jname
                    and kfg.get("campaign_sha256") == reg_sha
                    and kfg.get("shot_file_sha256") == shots_sha
                    and kfg.get("decode_commitment_sha256") == dec["commitment_sha256"]
                    and kfg.get("alarm") is False
                    and len(kfg.get("commitment_sha256", "")) == 64
                )

            # Also run direct CLI invocation (without -c harness) in a fresh dir to verify pure CLI exit 0
            cli_dir = os.path.join(TMP_ANALYST_BASE, f"cli_{jname}")
            os.makedirs(cli_dir, mode=0o700)
            for fname in files_before:
                shutil.copyfile(os.path.join(iso_dir, fname), os.path.join(cli_dir, fname))
            pyc_cli = os.path.join(TMP_PYC_DIR, f"cli_{jname}")
            os.makedirs(pyc_cli, mode=0o700)
            cli_env = {
                "PATH": "/usr/bin:/bin",
                "HOME": cli_dir,
                "PYTHONDONTWRITEBYTECODE": "1",
                "OMP_NUM_THREADS": "2",
                "VECLIB_MAXIMUM_THREADS": "2",
                "OPENBLAS_NUM_THREADS": "2",
            }
            cli_proc = subprocess.run(
                [PYTHON_BIN, "-I", "-B", "-X", f"pycache_prefix={pyc_cli}", "analyst_v41.py",
                 "--shots", f"shots_{jname}.json", "--view", "analyst_view.json",
                 "--campaign", "campaign_v4_3.json", "--campaign-sha256", reg_sha,
                 "--prereg", "prereg_rule_s_v3.json", "--out", "out"],
                cwd=cli_dir, env=cli_env, capture_output=True, text=True,
            )
            cli_dec_sha = sha256_file(os.path.join(cli_dir, "out", f"decode_{jname}.json")) if cli_proc.returncode == 0 else None
            cli_kfg_sha = sha256_file(os.path.join(cli_dir, "out", f"kfg_{jname}.json")) if cli_proc.returncode == 0 else None
            aud_dec_sha = sha256_file(os.path.join(iso_dir, "out", f"decode_{jname}.json")) if dec else None
            aud_kfg_sha = sha256_file(os.path.join(iso_dir, "out", f"kfg_{jname}.json")) if kfg else None

            isolated_runs[jname] = {
                "files_before": files_before,
                "files_after": files_after,
                "out_files": out_files,
                "exit_code": run_res["returncode"],
                "stdout": run_res["stdout"],
                "stderr": run_res["stderr"],
                "cli_direct_exit_code": cli_proc.returncode,
                "cli_and_audited_outputs_byte_identical": (cli_dec_sha == aud_dec_sha and cli_kfg_sha == aud_kfg_sha and cli_dec_sha is not None),
                "pyc_in_isolated_dir": pyc_in_iso,
                "pyc_in_pycache_prefix": pyc_in_pfx,
                "pyc_in_cli_dir": list_bytecode(cli_dir),
                "pyc_in_cli_prefix": os.listdir(pyc_cli),
                "decode_ok": dec_ok,
                "kfg_ok": kfg_ok,
                "n_tables_certified": n_cert,
                "decode_commitment_sha256": dec["commitment_sha256"] if dec else None,
                "kfg_commitment_sha256": kfg["commitment_sha256"] if kfg else None,
                "audit_closure": audit_summary,
                "ok": (
                    run_res["returncode"] == 0
                    and cli_proc.returncode == 0
                    and cli_dec_sha == aud_dec_sha
                    and cli_kfg_sha == aud_kfg_sha
                    and files_after == sorted(files_before + ["out"])
                    and out_files == sorted([f"decode_{jname}.json", f"kfg_{jname}.json"])
                    and len(pyc_in_iso) == 0
                    and len(pyc_in_pfx) == 0
                    and len(list_bytecode(cli_dir)) == 0
                    and len(os.listdir(pyc_cli)) == 0
                    and dec_ok and kfg_ok
                    and audit_summary is not None
                    and audit_summary["import_closure_clean"]
                    and audit_summary["open_closure_clean"]
                ),
            }

        # ------------------------------------------------------------------ 3. Test s4f_analyst.py C3 enforcement across pack, run, AND record
        os.makedirs(TMP_C3_BASE, mode=0o700, exist_ok=True)
        dummy_seed = os.path.join(TMP_C3_BASE, "dummy_seed.json")
        dummy_sealed = os.path.join(TMP_C3_BASE, "dummy_sealed.json")
        with open(dummy_seed, "w") as fh:
            json.dump({"seed": "00" * 32}, fh)
        with open(dummy_sealed, "w") as fh:
            json.dump({"circuits": {}}, fh)

        base_ws = os.path.join(TMP_C3_BASE, "ws_base")
        pf = run_cli(S0_PATH, [
            "--ws", base_ws, "--rehearsal",
            "--campaign", REG_PATH, "--campaign-sha256", reg_sha,
            "--seed-file", dummy_seed, "--sealed-map", dummy_sealed,
        ], cwd=TMP_C3_BASE)
        assert pf["returncode"] == 0, f"preflight failed: {pf['combined']}"

        # Place synthetic shots_A.json and shots_B.json in handoff + publish sha256
        for jname in ("A", "B"):
            sp = os.path.join(base_ws, "handoff", f"shots_{jname}.json")
            with open(sp, "w") as fh:
                json.dump(shots_payloads[jname], fh, indent=1)
            ssha = sha256_file(sp)
            with open(os.path.join(base_ws, "publish", f"shots_{jname}.sha256"), "w") as fh:
                fh.write(f"{ssha}  shots_{jname}.json\n")

        # Baseline clean prepare -> pack -> run (Job A) and prepare -> record (Job B)
        c3_clean = {}
        ws_clean = os.path.join(TMP_C3_BASE, "ws_clean")
        shutil.copytree(base_ws, ws_clean)
        r_prepA = run_cli(S4F_PATH, ["--ws", ws_clean, "prepare", "--job", "A"], cwd=TMP_C3_BASE)
        r_packA = run_cli(S4F_PATH, ["--ws", ws_clean, "pack", "--job", "A"], cwd=TMP_C3_BASE)
        tar_members = []
        tar_path = os.path.join(ws_clean, "handoff", "analyst_A.tar")
        if os.path.exists(tar_path):
            with tarfile.open(tar_path, "r") as tf:
                tar_members = sorted(tf.getnames())
        r_runA = run_cli(S4F_PATH, ["--ws", ws_clean, "run", "--job", "A"], cwd=TMP_C3_BASE)

        # Clean record for Job B (separate analyst outputs taken from our isolated Job B run!)
        ext_dec_B = os.path.join(TMP_ANALYST_BASE, "job_B", "out", "decode_B.json")
        ext_kfg_B = os.path.join(TMP_ANALYST_BASE, "job_B", "out", "kfg_B.json")
        r_prepB = run_cli(S4F_PATH, ["--ws", ws_clean, "prepare", "--job", "B"], cwd=TMP_C3_BASE)
        r_recB = run_cli(S4F_PATH, ["--ws", ws_clean, "record", "--job", "B", "--decode", ext_dec_B, "--kfg", ext_kfg_B], cwd=TMP_C3_BASE)

        # Clean record for Job A when out/ already exists (copy ws_clean's analyst_A/out to a fresh ws_recA)
        ws_recA = os.path.join(TMP_C3_BASE, "ws_clean_recA_with_out")
        shutil.copytree(base_ws, ws_recA)
        run_cli(S4F_PATH, ["--ws", ws_recA, "prepare", "--job", "A"], cwd=TMP_C3_BASE)
        os.makedirs(os.path.join(ws_recA, "analyst_A", "out"))
        shutil.copyfile(os.path.join(TMP_ANALYST_BASE, "job_A", "out", "decode_A.json"), os.path.join(ws_recA, "analyst_A", "out", "decode_A.json"))
        shutil.copyfile(os.path.join(TMP_ANALYST_BASE, "job_A", "out", "kfg_A.json"), os.path.join(ws_recA, "analyst_A", "out", "kfg_A.json"))
        r_recA_out = run_cli(S4F_PATH, [
            "--ws", ws_recA, "record", "--job", "A",
            "--decode", os.path.join(ws_recA, "analyst_A", "out", "decode_A.json"),
            "--kfg", os.path.join(ws_recA, "analyst_A", "out", "kfg_A.json"),
        ], cwd=TMP_C3_BASE)

        c3_clean = {
            "prepare_A_rc": r_prepA["returncode"],
            "pack_A_rc": r_packA["returncode"],
            "pack_A_tar_members": tar_members,
            "run_A_rc": r_runA["returncode"],
            "prepare_B_rc": r_prepB["returncode"],
            "record_B_no_out_rc": r_recB["returncode"],
            "record_A_with_out_rc": r_recA_out["returncode"],
            "commitments_A_exists": os.path.exists(os.path.join(ws_clean, "publish", "commitments_A.txt")),
            "commitments_B_exists": os.path.exists(os.path.join(ws_clean, "publish", "commitments_B.txt")),
            "ok": (
                r_prepA["returncode"] == 0
                and r_packA["returncode"] == 0
                and len(tar_members) == 8
                and r_runA["returncode"] == 0
                and r_prepB["returncode"] == 0
                and r_recB["returncode"] == 0
                and r_recA_out["returncode"] == 0
                and os.path.exists(os.path.join(ws_clean, "publish", "commitments_A.txt"))
                and os.path.exists(os.path.join(ws_clean, "publish", "commitments_B.txt"))
            ),
        }

        # Prepare a reusable prepared-state template for Job A
        ws_prep_tpl = os.path.join(TMP_C3_BASE, "ws_prep_tpl")
        shutil.copytree(base_ws, ws_prep_tpl)
        rp_tpl = run_cli(S4F_PATH, ["--ws", ws_prep_tpl, "prepare", "--job", "A"], cwd=TMP_C3_BASE)
        assert rp_tpl["returncode"] == 0

        ext_dec_A = os.path.join(TMP_ANALYST_BASE, "job_A", "out", "decode_A.json")
        ext_kfg_A = os.path.join(TMP_ANALYST_BASE, "job_A", "out", "kfg_A.json")

        # Helper to run C3 mutation across pack, run, record (and record_with_out)
        def make_ext_target(ws_dir):
            p = os.path.join(ws_dir, "_outside_dummy.txt")
            with open(p, "w") as fh:
                fh.write("dummy\n")
            return p

        mutations = {
            "extra_file": lambda ws_d, ad: open(os.path.join(ad, "extra_injected.txt"), "w").write("leak\n"),
            "extra_symlink": lambda ws_d, ad: os.symlink(make_ext_target(ws_d), os.path.join(ad, "sym_extra.txt")),
            "symlink_replacing_allowlist": lambda ws_d, ad: (
                shutil.move(os.path.join(ad, "analyst_view.json"), os.path.join(ws_d, "_moved_view.json")),
                os.symlink(os.path.join(ws_d, "_moved_view.json"), os.path.join(ad, "analyst_view.json")),
            ),
            "pycache_dir": lambda ws_d, ad: os.makedirs(os.path.join(ad, "__pycache__")),
            "pyc_file": lambda ws_d, ad: open(os.path.join(ad, "analyst.pyc"), "wb").write(b"\x00\x00\x00\x00"),
            "pycache_with_pyc": lambda ws_d, ad: (
                os.makedirs(os.path.join(ad, "__pycache__")),
                open(os.path.join(ad, "__pycache__", "analyst.cpython-311.pyc"), "wb").write(b"\x00\x00\x00\x00"),
            ),
            "modified_allowlist_analyst_py": lambda ws_d, ad: open(os.path.join(ad, "analyst.py"), "a").write("\n# tamper\n"),
            "modified_allowlist_kfg_py": lambda ws_d, ad: open(os.path.join(ad, "kfg_v41.py"), "a").write("\n# tamper\n"),
            "modified_allowlist_view_json": lambda ws_d, ad: open(os.path.join(ad, "analyst_view.json"), "a").write(" "),
            "modified_campaign_json": lambda ws_d, ad: open(os.path.join(ad, "campaign_v4_3.json"), "a").write(" "),
            "modified_shots_json": lambda ws_d, ad: open(os.path.join(ad, "shots_A.json"), "a").write(" "),
            "extra_subdir": lambda ws_d, ad: os.makedirs(os.path.join(ad, "sneaky_dir")),
            "fifo_special_file": lambda ws_d, ad: os.mkfifo(os.path.join(ad, "pipe_entry")),
            "missing_fixed_member": lambda ws_d, ad: os.remove(os.path.join(ad, "kfg_v41.py")),
        }

        c3_matrix = {}
        for mut_name, mut_fn in mutations.items():
            row = {}
            for cmd in ("pack", "run", "record", "record_with_out"):
                ws_m = os.path.join(TMP_C3_BASE, f"ws_{mut_name}_{cmd}")
                shutil.copytree(ws_prep_tpl, ws_m)
                ad = os.path.join(ws_m, "analyst_A")
                if cmd == "record_with_out":
                    os.makedirs(os.path.join(ad, "out"))
                    shutil.copyfile(ext_dec_A, os.path.join(ad, "out", "decode_A.json"))
                    shutil.copyfile(ext_kfg_A, os.path.join(ad, "out", "kfg_A.json"))
                mut_fn(ws_m, ad)
                if cmd == "pack":
                    res = run_cli(S4F_PATH, ["--ws", ws_m, "pack", "--job", "A"], cwd=TMP_C3_BASE)
                    no_artefact = not os.path.exists(os.path.join(ws_m, "handoff", "analyst_A.tar"))
                elif cmd == "run":
                    res = run_cli(S4F_PATH, ["--ws", ws_m, "run", "--job", "A"], cwd=TMP_C3_BASE)
                    no_artefact = not os.path.exists(os.path.join(ws_m, "publish", "commitments_A.txt"))
                else:
                    res = run_cli(S4F_PATH, ["--ws", ws_m, "record", "--job", "A", "--decode", ext_dec_A, "--kfg", ext_kfg_A], cwd=TMP_C3_BASE)
                    no_artefact = not os.path.exists(os.path.join(ws_m, "publish", "commitments_A.txt"))
                refused = (res["returncode"] != 0) and ("REFUSED" in res["combined"]) and no_artefact
                row[cmd] = {
                    "returncode": res["returncode"],
                    "refused": refused,
                    "no_artefact_written": no_artefact,
                    "msg": res["combined"].splitlines()[-1][:220] if res["combined"] else "",
                }
            c3_matrix[mut_name] = row

        # Extra K25 / K26 / out-tamper / non-empty-prepare / pair-mismatch regressions
        k_regressions = {}

        # K25: tampered prepared command refused on BOTH pack AND run
        for cmd in ("pack", "run"):
            ws_k25 = os.path.join(TMP_C3_BASE, f"ws_k25_{cmd}")
            shutil.copytree(ws_prep_tpl, ws_k25)
            pp = os.path.join(ws_k25, "operator", "analyst_A_prepared.json")
            prep = json.load(open(pp))
            prep["command"] = ["python", "analyst_v41.py", "--tampered"]
            with open(pp, "w") as fh:
                json.dump(prep, fh)
            res = run_cli(S4F_PATH, ["--ws", ws_k25, cmd, "--job", "A"], cwd=TMP_C3_BASE)
            k_regressions[f"K25_tampered_prepared_cmd_{cmd}"] = {
                "returncode": res["returncode"],
                "refused": res["returncode"] != 0 and "REFUSED" in res["combined"],
                "msg": res["combined"].splitlines()[-1][:220] if res["combined"] else "",
            }

        # K26 extra: extra file inside analyst_A/out/ refused by record
        ws_k26_out = os.path.join(TMP_C3_BASE, "ws_k26_extra_in_out")
        shutil.copytree(ws_prep_tpl, ws_k26_out)
        os.makedirs(os.path.join(ws_k26_out, "analyst_A", "out"))
        shutil.copyfile(ext_dec_A, os.path.join(ws_k26_out, "analyst_A", "out", "decode_A.json"))
        shutil.copyfile(ext_kfg_A, os.path.join(ws_k26_out, "analyst_A", "out", "kfg_A.json"))
        open(os.path.join(ws_k26_out, "analyst_A", "out", "extra.json"), "w").write("{}\n")
        res = run_cli(S4F_PATH, ["--ws", ws_k26_out, "record", "--job", "A", "--decode", ext_dec_A, "--kfg", ext_kfg_A], cwd=TMP_C3_BASE)
        k_regressions["K26_extra_file_in_out_record"] = {
            "returncode": res["returncode"],
            "refused": res["returncode"] != 0 and "REFUSED" in res["combined"] and not os.path.exists(os.path.join(ws_k26_out, "publish", "commitments_A.txt")),
            "msg": res["combined"].splitlines()[-1][:220] if res["combined"] else "",
        }

        # K26 extra: symlink inside analyst_A/out/decode_A.json refused by record
        ws_k26_osym = os.path.join(TMP_C3_BASE, "ws_k26_sym_in_out")
        shutil.copytree(ws_prep_tpl, ws_k26_osym)
        os.makedirs(os.path.join(ws_k26_osym, "analyst_A", "out"))
        os.symlink(ext_dec_A, os.path.join(ws_k26_osym, "analyst_A", "out", "decode_A.json"))
        shutil.copyfile(ext_kfg_A, os.path.join(ws_k26_osym, "analyst_A", "out", "kfg_A.json"))
        res = run_cli(S4F_PATH, ["--ws", ws_k26_osym, "record", "--job", "A", "--decode", ext_dec_A, "--kfg", ext_kfg_A], cwd=TMP_C3_BASE)
        k_regressions["K26_symlink_in_out_record"] = {
            "returncode": res["returncode"],
            "refused": res["returncode"] != 0 and "REFUSED" in res["combined"] and not os.path.exists(os.path.join(ws_k26_osym, "publish", "commitments_A.txt")),
            "msg": res["combined"].splitlines()[-1][:220] if res["combined"] else "",
        }

        # prepare into non-empty directory refused
        ws_nonempty = os.path.join(TMP_C3_BASE, "ws_prepare_nonempty")
        shutil.copytree(base_ws, ws_nonempty)
        os.makedirs(os.path.join(ws_nonempty, "analyst_A"))
        open(os.path.join(ws_nonempty, "analyst_A", "leftover.txt"), "w").write("x\n")
        res = run_cli(S4F_PATH, ["--ws", ws_nonempty, "prepare", "--job", "A"], cwd=TMP_C3_BASE)
        k_regressions["prepare_nonempty_refused"] = {
            "returncode": res["returncode"],
            "refused": res["returncode"] != 0 and "REFUSED" in res["combined"],
            "msg": res["combined"].splitlines()[-1][:220] if res["combined"] else "",
        }

        # record with mismatched decode/kfg (job B kfg paired with job A decode) refused
        ws_mismatch = os.path.join(TMP_C3_BASE, "ws_record_mismatch")
        shutil.copytree(ws_prep_tpl, ws_mismatch)
        res = run_cli(S4F_PATH, ["--ws", ws_mismatch, "record", "--job", "A", "--decode", ext_dec_A, "--kfg", ext_kfg_B], cwd=TMP_C3_BASE)
        k_regressions["record_mismatched_pair_refused"] = {
            "returncode": res["returncode"],
            "refused": res["returncode"] != 0 and "REFUSED" in res["combined"],
            "msg": res["combined"].splitlines()[-1][:220] if res["combined"] else "",
        }

        # Also directly unit-test s4f_analyst.c3_check() on __pycache__ and .pyc (bypassing verified_run boot guard)
        spec_s4f = importlib.util.spec_from_file_location("s4f_unit_check", S4F_PATH)
        s4f_mod = importlib.util.module_from_spec(spec_s4f)
        spec_s4f.loader.exec_module(s4f_mod)
        unit_c3 = {}
        for kind in ("clean", "pycache_dir", "pyc_file", "extra_file", "extra_symlink", "modified_allowlist_analyst_py"):
            ws_u = os.path.join(TMP_C3_BASE, f"ws_unit_{kind}")
            shutil.copytree(ws_prep_tpl, ws_u)
            ad = os.path.join(ws_u, "analyst_A")
            if kind != "clean":
                mutations[kind](ws_u, ad)
            cfg_u = s4f_mod.H.load_config(ws_u, verify=False)
            camp_u, _, _ = s4f_mod.H.load_campaign(cfg_u)
            exp_u, _ = s4f_mod.expected_files(cfg_u, camp_u, ws_u, "A")
            probs = s4f_mod.c3_check(ad, exp_u, after=False, job="A")
            unit_c3[kind] = {
                "probs": probs,
                "ok": (len(probs) == 0) if kind == "clean" else (len(probs) > 0),
            }

        all_c3_matrix_ok = all(
            cell["refused"]
            for row in c3_matrix.values()
            for cell in row.values()
        )
        all_k_ok = all(v["refused"] for v in k_regressions.values())
        all_unit_ok = all(v["ok"] for v in unit_c3.values())
        all_members_ok = all(m["ok"] for m in member_checks)
        all_iso_ok = all(v["ok"] for v in isolated_runs.values())

        report = {
            "allowlist_self_check": allowlist_self_check,
            "fixed_member_checks": member_checks,
            "all_fixed_members_ok": all_members_ok,
            "isolated_runs": isolated_runs,
            "all_isolated_runs_ok": all_iso_ok,
            "s4f_c3_clean": c3_clean,
            "s4f_c3_mutation_matrix": c3_matrix,
            "s4f_c3_mutation_matrix_total_cases": sum(len(r) for r in c3_matrix.values()),
            "s4f_c3_mutation_matrix_all_refused": all_c3_matrix_ok,
            "s4f_k_regressions": k_regressions,
            "s4f_k_regressions_all_refused": all_k_ok,
            "s4f_c3_direct_unit_checks": unit_c3,
            "s4f_c3_direct_unit_all_ok": all_unit_ok,
            "h6_all_checks_ok": (
                allowlist_self_check["matches_expected"]
                and allowlist_self_check["matches_reg_analyst_block"]
                and allowlist_self_check["matches_reg_pins"]
                and all_members_ok
                and all_iso_ok
                and c3_clean["ok"]
                and all_c3_matrix_ok
                and all_k_ok
                and all_unit_ok
            ),
        }

        with open(OUT_JSON, "w") as fh:
            json.dump(report, fh, indent=2, sort_keys=True)

        print("H6 verification complete. Summary:")
        print("  allowlist self-check ok:", allowlist_self_check["matches_expected"] and allowlist_self_check["matches_reg_analyst_block"] and allowlist_self_check["matches_reg_pins"])
        print("  6/6 fixed members sha256 ok:", all_members_ok)
        for j in ("A", "B"):
            ir = isolated_runs[j]
            ac = ir["audit_closure"]
            print(f"  Job {j} isolated run ok: {ir['ok']} (exit={ir['exit_code']}, cli_exit={ir['cli_direct_exit_code']}, cert={ir['n_tables_certified']}, imports_clean={ac['import_closure_clean']}, opens_clean={ac['open_closure_clean']}, pyc={len(ir['pyc_in_isolated_dir'])}/{len(ir['pyc_in_pycache_prefix'])})")
            print(f"    loaded roots: {ac['loaded_top_level_roots']}")
            print(f"    failed speculative imports: {ac['failed_speculative_imports']}")
            print(f"    isolated opens ({len(ac['isolated_dir_opens'])}): {[os.path.basename(x['real']) for x in ac['isolated_dir_opens']]}")
            print(f"    pycache_prefix_probes={ac['n_pycache_prefix_read_probes']}, venv_opens={ac['n_venv_opens']}, venv_non_numpy={ac['venv_non_numpy_opens']}, repo_non_venv={len(ac['repo_non_venv_opens'])}, forbidden={len(ac['forbidden_opens'])}, other={len(ac['other_opens'])}, proc_net={len(ac['subprocess_or_network_events'])}")
        print("  s4f_analyst clean prepare/pack/run/record ok:", c3_clean["ok"])
        print(f"  s4f_analyst C3 mutation matrix ({report['s4f_c3_mutation_matrix_total_cases']} cases) all refused:", all_c3_matrix_ok)
        print(f"  s4f_analyst K25/K26/extra regressions ({len(k_regressions)} cases) all refused:", all_k_ok)
        print(f"  s4f_analyst direct c3_check unit checks ({len(unit_c3)} cases) all ok:", all_unit_ok)
        print("  OVERALL H6 OK:", report["h6_all_checks_ok"])
        return 0
    finally:
        clean_tmp()


if __name__ == "__main__":
    sys.exit(main())
