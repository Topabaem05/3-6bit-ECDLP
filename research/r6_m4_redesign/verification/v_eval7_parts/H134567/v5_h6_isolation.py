"""Independent V-eval7 verifier script 5: H6 Analyst Isolation & s4f_analyst.py c3_check Verification.

- Copies ONLY the 6 fixed_members from w16_campaign_v4_3_1/analyst_allowlist_v4_3_1.json, frozen
  campaign_v4_3_1.json, and synthetic shots_A.json / shots_B.json into empty directories under
  /tmp/v431_eval7_h_iso/ (strictly outside the repo; deleted before exit).
- Runs analyst_v41.py in each empty directory under python -I -B -X pycache_prefix=<fresh empty dir>
  with a sys.addaudithook monitor recording every open, import, os.listdir, os.scandir, subprocess,
  and socket event -> asserts 0 opens outside iso_dir / stdlib / numpy, 0 references to sealed/key/
  dmsim/repo files, 0 subprocess/socket events, and 0 bytecode files created.
- Independently tests w16_campaign_v4_3_1/USER_PACKAGE/guide/ref/s4f_analyst.py c3_check against
  clean before/after + injected extra file, symlink, __pycache__, .pyc/.pyo, modified file (every
  allowed file), missing file, unexpected subdir, FIFO special file, and post-run out/ tampering ->
  asserts 100% refused on all mutations.

Strictly read-only on repository files; writes output only to out/v5_h6_isolation.json.
Never touches referee_sealed/, never runs git, never contacts IBM.
"""
from __future__ import annotations

import base64
import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import time

import numpy as np

R6 = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
PY = "/Users/topamini/code/양자연구/.venv/bin/python"
OUT_DIR = os.path.join(R6, "verification/v_eval7_parts/H134567/out")
TMP_ISO = "/tmp/v431_eval7_h_iso"

CAMPAIGN_REL = "w16_campaign_v4_3_1/campaign_v4_3_1.json"
CAMPAIGN_SHA = "17bec9b8f0bd15da5ff024048c465088f31202ac4cad0969d4d8fc54f93fe4c8"
ALLOWLIST_REL = "w16_campaign_v4_3_1/analyst_allowlist_v4_3_1.json"
ALLOWLIST_SHA = "c89d9212a92ab35b22099e33c921f11889f58b58a9cdb83843cc477664154b3d"

AUDIT_HARNESS = r"""
import json, os, runpy, sys

iso_dir = os.path.realpath(sys.argv[1])
job = sys.argv[2]
csha = sys.argv[3]
log_path = sys.argv[4]

events = []
recording = True

def hook(event, args):
    if not recording:
        return
    if event in ("open", "import", "os.listdir", "os.scandir", "subprocess.Popen",
                 "os.system", "os.exec", "os.posix_spawn") or event.startswith("socket."):
        safe_args = []
        for a in args[:3]:
            if isinstance(a, (str, bytes, int, float, bool, type(None))):
                safe_args.append(a.decode("utf-8", "replace") if isinstance(a, bytes) else a)
            else:
                safe_args.append(repr(a)[:200])
        events.append({"event": event, "args": safe_args})

sys.addaudithook(hook)
sys.argv = [
    "analyst_v41.py",
    "--shots", f"shots_{job}.json",
    "--view", "analyst_view.json",
    "--campaign", "campaign_v4_3_1.json",
    "--campaign-sha256", csha,
    "--prereg", "prereg_rule_s_v3.json",
    "--out", "out",
]
try:
    runpy.run_path("analyst_v41.py", run_name="__main__")
finally:
    recording = False
    with open(log_path, "w", encoding="utf-8") as fh:
        json.dump(events, fh)
"""


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def draw_iid_rows(rng: np.random.Generator, p: np.ndarray, N: int) -> np.ndarray:
    p = np.asarray(p, dtype=np.float64).ravel()
    p = p / p.sum()
    return rng.choice(256, size=N, p=p).astype(np.uint8)


def write_synthetic_shot_file(path: str, job_name: str, pubs_cells: list[tuple[str, np.ndarray]],
                              c431: dict) -> str:
    recs = []
    for idx, (cid, arr) in enumerate(pubs_cells):
        u8 = np.asarray(arr, dtype=np.uint8)
        raw = u8.tobytes()
        recs.append({
            "index": idx,
            "id": cid,
            "n": int(len(u8)),
            "cells_b64": base64.b64encode(raw).decode("ascii"),
            "cells_sha256": hashlib.sha256(raw).hexdigest(),
            "metadata_id_checked": True,
            "shots_registered": int(len(u8)),
        })
    obj = {
        "format": "r6-campaign-v4-shots/1",
        "job": job_name,
        "campaign_sha256": CAMPAIGN_SHA,
        "ma": 4,
        "mb": 4,
        "registers": {"a": "ca", "b": "cb"},
        "exporter_sha256": c431["pins"]["w10_tools/operator/export_shots.py"],
        "pubs": recs,
    }
    raw_json = json.dumps(obj, indent=1, sort_keys=True).encode("utf-8")
    with open(path, "wb") as fh:
        fh.write(raw_json)
    return hashlib.sha256(raw_json).hexdigest()


def is_allowed_open(path_arg, iso_real: str, pfx_real: str, py_prefixes: list[str]) -> tuple[bool, str]:
    if not isinstance(path_arg, str):
        # file descriptor integer (e.g. fd 0/1/2 or openat fd)
        return True, "fd"
    if path_arg in ("", "<stdin>", "<stdout>", "<stderr>"):
        return True, "stdio"
    # Resolve relative paths against iso_real
    abs_p = path_arg if os.path.isabs(path_arg) else os.path.join(iso_real, path_arg)
    real_p = os.path.realpath(abs_p)
    # 1. Inside isolated directory?
    if real_p == iso_real or real_p.startswith(iso_real + os.sep):
        return True, "iso_dir"
    # 1b. Read-only cache-miss probe inside the empty -X pycache_prefix directory (never exists, never written)
    if real_p == pfx_real or real_p.startswith(pfx_real + os.sep):
        return True, "pycache_prefix_probe"
    # 2. Explicitly forbid anything inside repository research/ or sealed directories
    if "/research/" in real_p or "referee_sealed" in real_p or "r6_sealed" in real_p or "dmsim" in real_p:
        return False, f"FORBIDDEN_REPO_OR_SEALED:{real_p}"
    # 3. Inside Python stdlib / venv site-packages (numpy ONLY among third-party) / OS system libs
    for pfx in py_prefixes:
        if real_p == pfx or real_p.startswith(pfx + os.sep):
            # Inside venv site-packages, forbid anything other than numpy / _distutils / packaging / stdlib
            if "site-packages" in real_p:
                after_sp = real_p.split("site-packages" + os.sep, 1)[1]
                top_pkg = after_sp.split(os.sep, 1)[0]
                if not (top_pkg.startswith("numpy") or top_pkg.startswith("_") or top_pkg.endswith(".pth")):
                    return False, f"FORBIDDEN_SITE_PKG:{real_p}"
            return True, "python_stdlib_or_numpy"
    for sys_pfx in ("/usr/lib", "/usr/share", "/System/", "/Library/", "/dev/", "/etc/", "/private/etc/",
                    "/opt/homebrew/Cellar/python", "/opt/homebrew/opt/python", "/opt/homebrew/lib/"):
        if real_p.startswith(sys_pfx):
            return True, "os_system"
    return False, f"OUTSIDE_ALLOWED:{real_p}"


def find_bytecode(root_dir: str) -> list[str]:
    found = []
    for dp, dn, fs in os.walk(root_dir):
        for d in dn:
            if d == "__pycache__":
                found.append(os.path.relpath(os.path.join(dp, d), root_dir))
        for f in fs:
            if f.endswith((".pyc", ".pyo")):
                found.append(os.path.relpath(os.path.join(dp, f), root_dir))
    return found


def main() -> int:
    t0 = time.time()
    os.makedirs(OUT_DIR, exist_ok=True)
    shutil.rmtree(TMP_ISO, ignore_errors=True)
    os.makedirs(TMP_ISO, exist_ok=True)

    try:
        cpath = os.path.join(R6, CAMPAIGN_REL)
        alpath = os.path.join(R6, ALLOWLIST_REL)
        assert sha256_file(cpath) == CAMPAIGN_SHA
        assert sha256_file(alpath) == ALLOWLIST_SHA
        with open(cpath, "r", encoding="utf-8") as fh:
            c431 = json.load(fh)
        with open(alpath, "r", encoding="utf-8") as fh:
            al431 = json.load(fh)

        fixed_members = al431["fixed_members"]
        assert len(fixed_members) == 6

        # Load exact laws to generate synthetic Job A and Job B shot files
        ind_laws = np.load(os.path.join(R6, "verification/v_eval6_parts/H3H5/out/laws_independent.npz"))
        rng = np.random.default_rng(202612084316)

        # Compute Python stdlib/venv allowed prefixes
        py_prefixes = sorted({
            os.path.realpath(sys.prefix),
            os.path.realpath(sys.base_prefix),
            os.path.realpath(sys.exec_prefix),
            os.path.realpath(sys.base_exec_prefix),
            os.path.realpath(os.path.dirname(os.__file__)),
            os.path.realpath(os.path.dirname(np.__file__)),
        })

        # =====================================================================
        # 1. Isolated empty-directory runs of analyst_v41.py under sys.addaudithook
        # =====================================================================
        iso_runs = {}
        all_iso_ok = True
        shot_shas = {}
        shot_paths_synth = {}

        for job_idx, job_name in enumerate(("A", "B")):
            job_dir = os.path.join(TMP_ISO, f"job_{job_name}")
            log_dir = os.path.join(TMP_ISO, f"logs_{job_name}")
            pfx_dir = os.path.join(TMP_ISO, f"pycache_{job_name}")
            os.makedirs(job_dir, exist_ok=True)
            os.makedirs(log_dir, exist_ok=True)
            os.makedirs(pfx_dir, mode=0o700, exist_ok=True)

            # Copy ONLY the 6 fixed_members + campaign_v4_3_1.json
            exp_map = {}
            for m in fixed_members:
                src = os.path.join(R6, m["source"].split()[0])
                dst = os.path.join(job_dir, m["file"])
                shutil.copyfile(src, dst)
                assert sha256_file(dst) == m["sha256"]
                exp_map[m["file"]] = (dst, m["sha256"])
            c_dst = os.path.join(job_dir, "campaign_v4_3_1.json")
            shutil.copyfile(cpath, c_dst)
            assert sha256_file(c_dst) == CAMPAIGN_SHA
            exp_map["campaign_v4_3_1.json"] = (c_dst, CAMPAIGN_SHA)

            # Generate synthetic shots_<job>.json directly in job_dir
            pubs_spec = c431["jobs"][job_idx]["pubs"]
            pubs_cells = []
            tgt_k = 1
            kat_k = 2
            for p in pubs_spec:
                role, cid, sh = p["role"], p["id"], int(p["shots"])
                if role == "cal":
                    law = ind_laws[f"K-median__{cid}"]
                elif role == "kf":
                    law = ind_laws["K-median__KF"]
                elif role == "kat":
                    law = ind_laws[f"K-median__key_{kat_k}"]
                    kat_k = 3 if kat_k == 2 else 2
                else:
                    law = ind_laws[f"K-median__key_{tgt_k}"]
                    tgt_k += 1
                pubs_cells.append((cid, draw_iid_rows(rng, law, sh)))
            s_dst = os.path.join(job_dir, f"shots_{job_name}.json")
            s_sha = write_synthetic_shot_file(s_dst, job_name, pubs_cells, c431)
            shot_shas[job_name] = s_sha
            shot_paths_synth[job_name] = s_dst
            exp_map[f"shots_{job_name}.json"] = (s_dst, s_sha)

            # Confirm strictly 8 files before run
            pre_entries = sorted(os.listdir(job_dir))
            assert len(pre_entries) == 8, f"Expected 8 entries, got {pre_entries}"

            # Run analyst_v41.py inside job_dir with sys.addaudithook under -I -B -X pycache_prefix
            log_path = os.path.join(log_dir, "audit.json")
            env = {
                "PATH": "/usr/bin:/bin",
                "HOME": job_dir,
                "OMP_NUM_THREADS": "1",
                "PYTHONDONTWRITEBYTECODE": "1",
            }
            cmd = [PY, "-I", "-B", "-X", f"pycache_prefix={pfx_dir}", "-c", AUDIT_HARNESS,
                   job_dir, job_name, CAMPAIGN_SHA, log_path]
            proc = subprocess.run(cmd, cwd=job_dir, env=env, capture_output=True, text=True)

            with open(log_path, "r", encoding="utf-8") as fh:
                events = json.load(fh)

            iso_real = os.path.realpath(job_dir)
            pfx_real = os.path.realpath(pfx_dir)
            open_events = [e for e in events if e["event"] == "open"]
            import_events = [e for e in events if e["event"] == "import"]
            dir_events = [e for e in events if e["event"] in ("os.listdir", "os.scandir")]
            subproc_events = [e for e in events if e["event"] in ("subprocess.Popen", "os.system", "os.exec", "os.posix_spawn")]
            socket_events = [e for e in events if e["event"].startswith("socket.")]

            forbidden_opens = []
            iso_opens = []
            for ev in open_events:
                p_arg = ev["args"][0] if ev["args"] else None
                ok_o, tag = is_allowed_open(p_arg, iso_real, pfx_real, py_prefixes)
                if not ok_o:
                    forbidden_opens.append({"path": p_arg, "why": tag})
                elif tag == "iso_dir":
                    iso_opens.append(os.path.relpath(os.path.realpath(
                        p_arg if os.path.isabs(p_arg) else os.path.join(iso_real, p_arg)), iso_real))

            forbidden_imports = []
            forbidden_mod_prefixes = ("qiskit", "scipy", "dmsim", "hwlib", "referee", "reblind", "budget", "ibm", "requests", "urllib")
            for ev in import_events:
                mname = str(ev["args"][0]) if ev["args"] else ""
                if any(mname == p or mname.startswith(p + ".") for p in forbidden_mod_prefixes):
                    forbidden_imports.append(mname)

            # Check dir scans (listdir/scandir) stay outside repo/sealed
            forbidden_dirs = []
            for ev in dir_events:
                d_arg = ev["args"][0] if ev["args"] else None
                if isinstance(d_arg, str):
                    rp = os.path.realpath(d_arg if os.path.isabs(d_arg) else os.path.join(iso_real, d_arg))
                    if "/research/" in rp or "referee_sealed" in rp or "r6_sealed" in rp:
                        forbidden_dirs.append(rp)

            # Check bytecode in job_dir and pycache_prefix
            bc_job = find_bytecode(job_dir)
            bc_pfx = os.listdir(pfx_dir)

            # Check outputs
            out_files = sorted(os.listdir(os.path.join(job_dir, "out"))) if os.path.isdir(os.path.join(job_dir, "out")) else []
            dec_ok = False
            kfg_ok = False
            if out_files == sorted([f"decode_{job_name}.json", f"kfg_{job_name}.json"]):
                with open(os.path.join(job_dir, "out", f"decode_{job_name}.json")) as fh:
                    dec = json.load(fh)
                with open(os.path.join(job_dir, "out", f"kfg_{job_name}.json")) as fh:
                    kfg = json.load(fh)
                dec_ok = bool(dec["job_flags"]["complete"] and dec["job_flags"]["canary_ok"] and not dec["job_flags"]["kf_alarm"])
                kfg_ok = bool(not kfg["alarm"] and kfg["decode_commitment_sha256"] == dec["commitment_sha256"])

            run_ok = (
                proc.returncode == 0
                and len(forbidden_opens) == 0
                and len(forbidden_imports) == 0
                and len(forbidden_dirs) == 0
                and len(subproc_events) == 0
                and len(socket_events) == 0
                and len(bc_job) == 0
                and len(bc_pfx) == 0
                and dec_ok
                and kfg_ok
            )
            all_iso_ok = all_iso_ok and run_ok
            iso_runs[f"job_{job_name}"] = {
                "returncode": proc.returncode,
                "pre_entries_count": len(pre_entries),
                "out_files": out_files,
                "decode_ok": dec_ok,
                "kfg_ok": kfg_ok,
                "total_events": len(events),
                "open_events_count": len(open_events),
                "iso_dir_opens": sorted(set(iso_opens)),
                "forbidden_opens": forbidden_opens,
                "import_events_count": len(import_events),
                "forbidden_imports": forbidden_imports,
                "dir_events_count": len(dir_events),
                "forbidden_dirs": forbidden_dirs,
                "subprocess_events": subproc_events,
                "socket_events": socket_events,
                "bytecode_in_iso_dir": bc_job,
                "bytecode_in_pycache_prefix": bc_pfx,
                "ok": run_ok,
            }

        # =====================================================================
        # 2. Independently test w16 s4f_analyst.py c3_check on adversarial mutations
        # =====================================================================
        guide_ref_dir = os.path.join(R6, "w16_campaign_v4_3_1/USER_PACKAGE/guide/ref")
        sys.path.insert(0, guide_ref_dir)
        s4f_rel = "w16_campaign_v4_3_1/USER_PACKAGE/guide/ref/s4f_analyst.py"
        s4f_path = os.path.join(R6, s4f_rel)
        s4f_sha = sha256_file(s4f_path)
        assert s4f_sha == c431["pins"][s4f_rel]
        with open(s4f_path, "rb") as fh:
            raw_s4f = fh.read()
        spec_s4f = importlib.util.spec_from_file_location("s4f_analyst_v431", s4f_path)
        s4f = importlib.util.module_from_spec(spec_s4f)
        sys.modules["s4f_analyst_v431"] = s4f
        exec(compile(raw_s4f, s4f_path, "exec"), s4f.__dict__)

        # Build clean base directory for Job A (both pre-run and post-run)
        base_pre = os.path.join(TMP_ISO, "c3_base_pre")
        base_post = os.path.join(TMP_ISO, "job_A")  # already has out/decode_A.json & out/kfg_A.json!
        os.makedirs(base_pre, exist_ok=True)
        exp_A = {}
        for m in fixed_members:
            src = os.path.join(R6, m["source"].split()[0])
            shutil.copyfile(src, os.path.join(base_pre, m["file"]))
            exp_A[m["file"]] = (src, m["sha256"])
        shutil.copyfile(cpath, os.path.join(base_pre, "campaign_v4_3_1.json"))
        exp_A["campaign_v4_3_1.json"] = (cpath, CAMPAIGN_SHA)
        shutil.copyfile(shot_paths_synth["A"], os.path.join(base_pre, "shots_A.json"))
        exp_A["shots_A.json"] = (shot_paths_synth["A"], shot_shas["A"])

        # Sanity: clean pre & clean post must return [] (0 problems)
        probs_clean_pre = s4f.c3_check(base_pre, exp_A, after=False, job="A")
        probs_clean_post = s4f.c3_check(base_post, exp_A, after=True, job="A")

        c3_tests = []
        c3_failures = 0

        def run_c3_mutation(name: str, base_src: str, after: bool, mutate_fn):
            nonlocal c3_failures
            work = os.path.join(TMP_ISO, f"mut_{name}")
            shutil.rmtree(work, ignore_errors=True)
            shutil.copytree(base_src, work)
            mutate_fn(work)
            probs = s4f.c3_check(work, exp_A, after=after, job="A")
            refused = len(probs) > 0
            if not refused:
                c3_failures += 1
            c3_tests.append({"mutation": name, "after": after, "refused": refused, "probs": probs})
            shutil.rmtree(work, ignore_errors=True)

        # Extra files
        run_c3_mutation("extra_txt_pre", base_pre, False,
                        lambda d: open(os.path.join(d, "extra.txt"), "w").write("hi"))
        run_c3_mutation("extra_sealed_pre", base_pre, False,
                        lambda d: open(os.path.join(d, "sealed_map.json"), "w").write("{}"))
        run_c3_mutation("extra_txt_post", base_post, True,
                        lambda d: open(os.path.join(d, "extra.txt"), "w").write("hi"))

        # Symlinks (extra symlink, replaced allowed file symlink, symlink inside out/)
        ext_target = os.path.join(TMP_ISO, "ext_target.txt")
        with open(ext_target, "w") as fh:
            fh.write("external")
        run_c3_mutation("extra_symlink_pre", base_pre, False,
                        lambda d: os.symlink(ext_target, os.path.join(d, "link.json")))
        run_c3_mutation("replace_allowed_with_symlink", base_pre, False,
                        lambda d: (os.remove(os.path.join(d, "analyst.py")),
                                   os.symlink(os.path.join(R6, "w10_tools/analyst/analyst.py"), os.path.join(d, "analyst.py"))))
        run_c3_mutation("symlink_in_out_post", base_post, True,
                        lambda d: (os.remove(os.path.join(d, "out", "decode_A.json")),
                                   os.symlink(ext_target, os.path.join(d, "out", "decode_A.json"))))

        # Bytecode (__pycache__, .pyc, .pyo, top-level and inside out/)
        run_c3_mutation("pycache_dir_pre", base_pre, False,
                        lambda d: os.makedirs(os.path.join(d, "__pycache__")))
        run_c3_mutation("pycache_in_out_post", base_post, True,
                        lambda d: os.makedirs(os.path.join(d, "out", "__pycache__")))
        run_c3_mutation("pyc_file_pre", base_pre, False,
                        lambda d: open(os.path.join(d, "analyst.pyc"), "wb").write(b"\x00"))
        run_c3_mutation("pyo_file_pre", base_pre, False,
                        lambda d: open(os.path.join(d, "analyst.pyo"), "wb").write(b"\x00"))
        run_c3_mutation("pyc_in_out_post", base_post, True,
                        lambda d: open(os.path.join(d, "out", "x.pyc"), "wb").write(b"\x00"))

        # Modified file (1-byte tamper on EVERY SINGLE ONE of the 8 allowed files!)
        for fname in sorted(exp_A):
            def _tamper(d, fn=fname):
                with open(os.path.join(d, fn), "ab") as fh:
                    fh.write(b" ")
            run_c3_mutation(f"modified_{fname}", base_pre, False, _tamper)

        # Missing file
        run_c3_mutation("missing_kfg_v41", base_pre, False,
                        lambda d: os.remove(os.path.join(d, "kfg_v41.py")))
        run_c3_mutation("missing_shots_A", base_pre, False,
                        lambda d: os.remove(os.path.join(d, "shots_A.json")))

        # Unexpected directory & FIFO special file
        run_c3_mutation("unexpected_subdir_pre", base_pre, False,
                        lambda d: os.makedirs(os.path.join(d, "out")))
        run_c3_mutation("unexpected_subdir_post", base_post, True,
                        lambda d: os.makedirs(os.path.join(d, "other_dir")))
        run_c3_mutation("fifo_special_file", base_pre, False,
                        lambda d: os.mkfifo(os.path.join(d, "pipe_file")))

        # Post-run out/ tampering (extra file in out/, missing kfg_A.json in out/)
        run_c3_mutation("extra_file_in_out_post", base_post, True,
                        lambda d: open(os.path.join(d, "out", "leak.json"), "w").write("{}"))
        run_c3_mutation("missing_kfg_in_out_post", base_post, True,
                        lambda d: os.remove(os.path.join(d, "out", "kfg_A.json")))

        c3_all_ok = (len(probs_clean_pre) == 0 and len(probs_clean_post) == 0 and c3_failures == 0)
        h6_met = all_iso_ok and c3_all_ok

        out = {
            "part": "V-eval7 H6 Analyst Isolation & s4f_analyst.py c3_check Verification",
            "campaign_sha256": CAMPAIGN_SHA,
            "allowlist_sha256": ALLOWLIST_SHA,
            "s4f_analyst_sha256": s4f_sha,
            "isolated_audit_hook_runs": iso_runs,
            "isolated_runs_all_ok": all_iso_ok,
            "c3_check_tests": {
                "clean_pre_probs": probs_clean_pre,
                "clean_post_probs": probs_clean_post,
                "n_mutations": len(c3_tests),
                "n_refused": len(c3_tests) - c3_failures,
                "failures": c3_failures,
                "cases": c3_tests,
                "all_ok": c3_all_ok,
            },
            "verdict": "MET" if h6_met else "NOT_MET",
            "elapsed_seconds": round(time.time() - t0, 2),
        }

        with open(os.path.join(OUT_DIR, "v5_h6_isolation.json"), "w", encoding="utf-8") as fh:
            json.dump(out, fh, indent=2, sort_keys=True)

        print(f"H6={out['verdict']}  iso_A={iso_runs['job_A']['ok']} iso_B={iso_runs['job_B']['ok']} "
              f"forbidden_opens=({len(iso_runs['job_A']['forbidden_opens'])},{len(iso_runs['job_B']['forbidden_opens'])}) "
              f"c3_clean=({len(probs_clean_pre)},{len(probs_clean_post)}) "
              f"c3_mutations_refused={len(c3_tests) - c3_failures}/{len(c3_tests)} elapsed={out['elapsed_seconds']}s")
        return 0 if h6_met else 1
    finally:
        shutil.rmtree(TMP_ISO, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
