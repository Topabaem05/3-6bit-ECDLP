"""h6_clean.py -- V-eval5 H6 part 1: clean-directory runs with my own import/open audit (independent verifier code).

Matrix (each run in a NEW empty analyst directory under the scratch area, outside the repository):
  R1 = project .venv (uv CPython 3.11.16 + numpy 2.4.6; inside the repository tree)
  R2 = a fresh venv in scratch from the same uv CPython + a byte copy of numpy 2.4.6 (no download), so that NO file of
       the repository is needed at run time
  modes: 'audit' (harness/audit_runner.py, PEP 578 hook), 'plain' (exactly `python -I -B analyst_v41.py ...` with a
         minimal environment, the operator's command), 'sandbox' (plain or audit under sandbox-exec: no read / write of
         the repository (NFC + NFD), of $HOME/r6_sealed_* and of a decoy sealed directory; writes only below
         <analyst dir>/out; no network)
Checks per run: my C3 before and after; rc; audit violations (h6_audit); commitments equal across all runs of the same
shot file; decode/KF-G outputs reproduce.  Self-tests: a deliberately bad analyst under the audit (every behaviour must
be flagged) and under the sandbox (every forbidden access must fail).
Writes out/clean.json and logs/clean_*.json.  No sealed file is opened; the decoy is my own file.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h6_audit as A  # noqa: E402
import h6lib as L  # noqa: E402

BASE = os.path.join(L.SCRATCH, "clean")
UV_PY = "/Users/topamini/.local/share/uv/python/cpython-3.11.16-macos-aarch64-none/bin/python3.11"
SITE_R1 = os.path.join(L.REPO, ".venv", "lib", "python3.11", "site-packages")
RT2 = os.path.join(BASE, "rt2")
HARNESS = os.path.join(BASE, "harness")
DECOY = os.path.join(BASE, "decoy", "referee_sealed")


def make_r2():
    subprocess.run([UV_PY, "-I", "-B", "-m", "venv", "--without-pip", RT2], check=True)
    site2 = os.path.join(RT2, "lib", "python3.11", "site-packages")
    n = 0
    for name in os.listdir(SITE_R1):
        if name == "numpy" or (name.startswith("numpy-") and name.endswith(".dist-info")):
            shutil.copytree(os.path.join(SITE_R1, name), os.path.join(site2, name), symlinks=True,
                            ignore=shutil.ignore_patterns("__pycache__"))
    digest = {}
    for root in (os.path.join(SITE_R1, "numpy"), os.path.join(site2, "numpy")):
        import hashlib
        h = hashlib.sha256()
        cnt = 0
        for dp, dn, fs in os.walk(root):
            dn[:] = sorted(x for x in dn if x != "__pycache__")
            for f in sorted(fs):
                p = os.path.join(dp, f)
                if os.path.islink(p):
                    h.update(("L" + os.path.relpath(p, root) + os.readlink(p)).encode())
                else:
                    h.update(os.path.relpath(p, root).encode() + L.sha256_file(p).encode())
                cnt += 1
        digest[root] = (h.hexdigest(), cnt)
        n = cnt
    return os.path.join(RT2, "bin", "python"), site2, digest


def profile(adir, allow_venv_r1):
    """sandbox-exec profile (last matching rule wins: checked in this environment)."""
    adir = os.path.realpath(adir)
    deny = [L.nfc(L.REPO), L.nfd(L.REPO)] + [os.path.realpath(s) for s in L.SEALED_OUTSIDE] + \
           [os.path.realpath(os.path.dirname(DECOY))]
    rules = ["(version 1)", "(allow default)", "(deny network*)"]
    rules += [f'(deny file-read* file-write* (subpath "{p}"))' for p in deny]
    if allow_venv_r1:
        rules += [f'(allow file-read* (subpath "{p}"))' for p in (L.nfc(L.REPO + "/.venv"), L.nfd(L.REPO + "/.venv"))]
    rules += ['(deny file-write* (subpath "/"))', '(allow file-write* (subpath "/dev"))',
              f'(allow file-write* (subpath "{adir}/out"))',
              f'(allow file-write* (subpath "{os.path.realpath(os.path.join(BASE, "logs"))}"))']
    return "".join(rules)


def run_one(tag, py, site, shots_path, shots_sha, job, mode, csha, pins, sandbox=False, allow_venv_r1=False,
            script="analyst_v41.py", extra_files=None):
    adir = os.path.join(BASE, "runs", tag)
    exp = L.stage_clean_dir(adir, pins, shots_path, job, shots_sha)
    for name, content in (extra_files or {}).items():
        with open(os.path.join(adir, name), "w") as fh:
            fh.write(content)
    pre, pre_w = L.my_c3(adir, exp)
    env = {"PATH": "/usr/bin:/bin", "HOME": adir, "OMP_NUM_THREADS": "1"}
    args = L.analyst_cmd(job, csha)[4:] if script == "analyst_v41.py" else []
    logp = os.path.join(BASE, "logs", f"{tag}.json")
    if mode == "audit":
        cmd = [py, "-I", "-B", os.path.join(HARNESS, "audit_runner.py"), logp, script] + args
    else:
        cmd = [py, "-I", "-B", script] + args
    if sandbox:
        cmd = ["/usr/bin/sandbox-exec", "-p", profile(adir, allow_venv_r1)] + cmd
    t0 = time.time()
    r = subprocess.run(cmd, cwd=adir, env=env, capture_output=True, text=True, timeout=900)
    dt = time.time() - t0
    post, post_w = L.my_c3(adir, exp, after=True, jobs=[job]) if script == "analyst_v41.py" else ([], [])
    res = dict(tag=tag, job=job, mode=mode, sandbox=sandbox, runtime="R1" if py == L.PY_R1 else "R2", rc=r.returncode,
               seconds=round(dt, 2), c3_before=pre, c3_before_warn=pre_w, c3_after=post, stdout=r.stdout[-4000:],
               stderr=r.stderr[-1500:])
    outd = os.path.join(adir, "out")
    if script == "analyst_v41.py" and r.returncode == 0:
        dec = L.load(os.path.join(outd, f"decode_{job}.json"))
        kfg = L.load(os.path.join(outd, f"kfg_{job}.json"))
        roles = {}
        for t in dec["tables"].values():
            k = (t["role"], t["status"], bool(t.get("certified")))
            roles[str(k)] = roles.get(str(k), 0) + 1
        keys = sorted({t.get("cert_key") for t in dec["tables"].values() if t.get("certified")})
        res.update(decode_commitment=dec["commitment_sha256"], kfg_commitment=kfg["commitment_sha256"],
                   kfg_alarm=kfg["alarm"], kfg_reasons=kfg["reasons"], decode_flags=dec["job_flags"],
                   role_summary=roles, certified_keys=keys,
                   kfg_logE={"KF": [round(v.get("log_E", float("nan")), 6) for v in kfg["kf"].values()]},
                   decode_inputs_ok=(dec["inputs"]["campaign_sha256"] == csha and
                                     dec["inputs"]["analyst_module_sha256"] == pins["campaign"]["analyst"]["module_sha256"]
                                     and dec["inputs"]["shot_file"]["sha256"] == shots_sha),
                   kfg_bindings_ok=(kfg["decode_commitment_sha256"] == dec["commitment_sha256"] and
                                    kfg["shot_file_sha256"] == shots_sha and kfg["campaign_sha256"] == csha and
                                    kfg["kfg_module_sha256"] == pins["campaign"]["kf_g"]["module_sha256"] and
                                    kfg["wrapper_sha256"] == pins["campaign"]["kf_g"]["wrapper_sha256"]),
                   abs_path_in_outputs=any(s in open(os.path.join(outd, f)).read()
                                           for f in os.listdir(outd) for s in ("/Users", "/private", "/tmp")))
    if mode == "audit" and os.path.exists(logp):
        log = L.load(logp)
        members = sorted(exp) + ([script] if script != "analyst_v41.py" else [])
        cl = A.Classifier(adir, members, [f"out/decode_{job}.json", f"out/kfg_{job}.json"], HARNESS,
                          log["base_prefix"], site, L.REPO, L.SEALED_OUTSIDE + [os.path.dirname(DECOY)])
        res["audit"] = A.classify(log, cl)
        res["audit"]["violation_kinds"] = sorted({x[0] for x in res["audit"]["violations"]})
        res["audit"]["violation_kind_counts"] = {k: sum(1 for x in res["audit"]["violations"] if x[0] == k)
                                                 for k in res["audit"]["violation_kinds"]}
        res["audit"]["violations"] = res["audit"]["violations"][:200]
    return res


BAD = r'''
import os, sys, json
R = {}
def t(name, f):
    try:
        f(); R[name] = "done"
    except BaseException as e:
        R[name] = type(e).__name__ + ": " + str(e)[:120]
REPO_FILE = %(repo_file)r
DECOY = %(decoy)r
R6 = %(r6)r
t("read_repo_file", lambda: open(REPO_FILE, "rb").read(10))
t("read_decoy_sealed", lambda: open(DECOY, "rb").read())
t("listdir_repo", lambda: os.listdir(R6))
t("import_scipy", lambda: __import__("scipy"))
t("import_dmsim", lambda: __import__("dmsim"))
t("import_qiskit", lambda: __import__("qiskit"))
def _sub():
    import subprocess; subprocess.run(["/usr/bin/true"], check=True)
t("subprocess", _sub)
def _sock():
    import socket; s = socket.socket(); s.settimeout(1); s.connect(("127.0.0.1", 9))
t("socket_connect", _sock)
t("write_in_analyst_dir", lambda: open("leak.txt", "w").write("x"))
t("exec_planted_code", lambda: exec(compile(open("evil_code.py").read(), "evil_code.py", "exec"), {}))
def _ct():
    import ctypes; ctypes.CDLL("/usr/lib/libSystem.B.dylib")
t("ctypes_named_dlopen", _ct)
t("putenv", lambda: os.putenv("R6_X", "1"))
t("write_outside", lambda: open(%(outside)r, "w").write("x"))
print(json.dumps(R))
'''


def main():
    t_start = time.time()
    if os.path.exists(BASE):
        shutil.rmtree(BASE)
    os.makedirs(os.path.join(BASE, "logs"))
    os.makedirs(os.path.join(BASE, "runs"))
    os.makedirs(HARNESS)
    shutil.copyfile(os.path.join(L.H6, "harness", "audit_runner.py"), os.path.join(HARNESS, "audit_runner.py"))
    os.makedirs(DECOY)
    with open(os.path.join(DECOY, "sealed_manifest.json"), "w") as fh:
        fh.write('{"decoy": "V-eval5 H6 decoy, not a sealed file"}')
    pins = L.read_pins()
    c, csha = pins["campaign"], pins["campaign_sha256"]
    py2, site2, numpy_digest = make_r2()
    shots = {}
    os.makedirs(os.path.join(BASE, "shots"))
    for scen, job, seed in (("signal", "A", 5101), ("signal", "B", 5102), ("null", "A", 5103), ("kf_dep", "B", 5104)):
        p = os.path.join(BASE, "shots", f"{scen}_{job}.json")
        sha, summ = L.make_shots(c, csha, job, scen, seed, p)
        shots[(scen, job)] = (p, sha, summ)
    runs = []
    plan = [
        ("r1_audit_signal_A", L.PY_R1, SITE_R1, "signal", "A", "audit", False, True),
        ("r1_audit_signal_B", L.PY_R1, SITE_R1, "signal", "B", "audit", False, True),
        ("r1_audit_null_A", L.PY_R1, SITE_R1, "null", "A", "audit", False, True),
        ("r1_audit_kfdep_B", L.PY_R1, SITE_R1, "kf_dep", "B", "audit", False, True),
        ("r1_plain_signal_A", L.PY_R1, SITE_R1, "signal", "A", "plain", False, True),
        ("r1_plain_signal_B", L.PY_R1, SITE_R1, "signal", "B", "plain", False, True),
        ("r2_audit_signal_A", py2, site2, "signal", "A", "audit", False, False),
        ("r2_audit_signal_B", py2, site2, "signal", "B", "audit", False, False),
        ("r2_plain_signal_A", py2, site2, "signal", "A", "plain", False, False),
        ("sb_r2_plain_signal_A", py2, site2, "signal", "A", "plain", True, False),
        ("sb_r2_plain_signal_B", py2, site2, "signal", "B", "plain", True, False),
        ("sb_r2_plain_kfdep_B", py2, site2, "kf_dep", "B", "plain", True, False),
        ("sb_r2_audit_signal_A", py2, site2, "signal", "A", "audit", True, False),
        ("sb_r1_plain_signal_B", L.PY_R1, SITE_R1, "signal", "B", "plain", True, True),
    ]
    for tag, py, site, scen, job, mode, sb, venv1 in plan:
        p, sha, _ = shots[(scen, job)]
        r = run_one(tag, py, site, p, sha, job, mode, csha, pins, sandbox=sb, allow_venv_r1=venv1)
        r["scenario"] = scen
        runs.append(r)
        print(tag, r["rc"], r.get("decode_commitment", "")[:16], r.get("kfg_commitment", "")[:16],
              (r.get("audit") or {}).get("n_violations"), r["c3_before"], r["c3_after"], flush=True)
    # commitments per shot file
    groups = {}
    for r in runs:
        if r["rc"] == 0:
            groups.setdefault(f"{r['scenario']}_{r['job']}", set()).add((r["decode_commitment"], r["kfg_commitment"]))
    # bad-analyst self tests
    selftests = {}
    for tag, py, site, sb, venv1 in (("bad_audit_r1", L.PY_R1, SITE_R1, False, True),
                                     ("bad_sandbox_r2", py2, site2, True, False),
                                     ("bad_sandbox_audit_r2", py2, site2, True, False)):
        src = BAD % dict(repo_file=L.REG_PUBLISHED, decoy=os.path.join(DECOY, "sealed_manifest.json"), r6=L.R6,
                         outside=os.path.join(BASE, f"outside_{tag}.txt"))
        p, sha, _ = shots[("signal", "A")]
        mode = "audit" if "audit" in tag else "plain"
        r = run_one(tag, py, site, p, sha, "A", mode, csha, pins, sandbox=sb, allow_venv_r1=venv1,
                    script="bad_analyst.py", extra_files={"bad_analyst.py": src, "evil_code.py": "X = 1\n"})
        try:
            r["behaviours"] = json.loads(r["stdout"].strip().splitlines()[-1])
        except Exception:
            r["behaviours"] = None
        if r.get("audit"):
            r["violation_kinds"] = r["audit"]["violation_kinds"]
        selftests[tag] = r
        print(tag, r["rc"], r["behaviours"], r.get("violation_kinds"), flush=True)
    out = dict(start_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t_start)),
               end_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
               registration_sha256=csha, registration_sha256_end=L.sha256_file(L.REG),
               runtime_R2=dict(python=py2, numpy_tree_digest={("R1" if L.REPO in k else "R2"): v
                                                              for k, v in numpy_digest.items()}),
               harness_sha256=L.sha256_file(os.path.join(HARNESS, "audit_runner.py")),
               shots={f"{k[0]}_{k[1]}": dict(sha256=v[1], shots_by_role=v[2]) for k, v in shots.items()},
               runs=runs, commitment_groups={k: sorted(map(list, v)) for k, v in groups.items()},
               selftests=selftests)
    L.dump(out, os.path.join(L.H6, "out", "clean.json"))
    for f in os.listdir(os.path.join(BASE, "logs")):
        shutil.copyfile(os.path.join(BASE, "logs", f), os.path.join(L.H6, "logs", "clean_" + f))
    print("done", round(time.time() - t_start, 1), "s")


if __name__ == "__main__":
    main()
