"""h6_run.py -- H6 verifier, campaign v4.1 analyst isolation: all runs (own code).

    python -I -B h6_run.py WORK_DIR OUT_JSON

WORK_DIR (scratch, outside the repository) receives: harness/ (driver copy), rt2/ (runtime R2: new venv of the same
uv CPython 3.11.16 with a byte copy of numpy 2.4.6, no download), runs_*/ (one new empty analyst directory per run,
driver logs).  Decode / KF-G files exist only inside those scratch run directories; OUT_JSON holds per-role summaries
only (no file ID).

Runs:
  clean   -- R1 (project venv) and R2 (runtime outside the repository) x exec / import / cli, four data scenarios
             (signal, null, KF dependent, KF diagonal dependence) and a short KF table (fail-closed branch);
  sandbox -- R2 under sandbox-exec (repository + sealed home directory unreadable/unwritable, network denied):
             audited driver runs and plain `python -I -B analyst_v41.py ...` CLI runs (the operator's invocation);
  detector self-test -- a deliberately misbehaving analyst (must give every violation type), also under sandbox;
  tamper  -- 25 cases (pinned files, inputs, calls, extra files, links, malicious entry point);
  producer comparison -- referee_v41.kfg_check (pinned producer code, comparison only) on selected outputs.
"""
from __future__ import annotations

import base64
import importlib.util
import json
import marshal
import os
import shutil
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h6lib as L  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
UV_PY = "/Users/topamini/.local/share/uv/python/cpython-3.11.16-macos-aarch64-none/bin/python3.11"
SEEDS = dict(signal=101, null=102, kf_dependent=103, kf_diag=104)


# ============================================================================================ setup
def setup(work):
    harness = os.path.join(work, "harness")
    os.makedirs(harness, exist_ok=True)
    shutil.copyfile(os.path.join(HERE, "h6_driver.py"), os.path.join(harness, "h6_driver.py"))
    rt2 = os.path.join(work, "rt2")
    if not os.path.exists(os.path.join(rt2, "bin", "python")):
        subprocess.run([UV_PY, "-I", "-m", "venv", "--without-pip", rt2], check=True)
        src = os.path.join(L.REPO, ".venv/lib/python3.11/site-packages")
        dst = os.path.join(rt2, "lib/python3.11/site-packages")
        for n in ("numpy", "numpy-2.4.6.dist-info"):
            shutil.copytree(os.path.join(src, n), os.path.join(dst, n), symlinks=True,
                            ignore=shutil.ignore_patterns("__pycache__"))
    prof = os.path.join(work, "sandbox_deny_repo.sb")
    with open(prof, "w") as fh:
        fh.write("(version 1)\n(allow default)\n(deny network*)\n(deny file-read* file-write* "
                 f'(subpath "{L.nfc(L.REPO)}") (subpath "{L.nfd(L.REPO)}") (subpath "{L.SEALED_HOME}"))\n')
    return harness, os.path.join(rt2, "bin", "python"), prof


def tree_digest(root):
    h = []
    for dp, dns, fns in os.walk(root):
        dns[:] = sorted(d for d in dns if d != "__pycache__")
        for fn in sorted(fns):
            p = os.path.join(dp, fn)
            if os.path.islink(p):
                h.append(os.path.relpath(p, root) + "->" + os.readlink(p))
            else:
                h.append(os.path.relpath(p, root) + ":" + L.sha256_file(p))
    return L.sha256_bytes("\n".join(h).encode()), len(h)


# ============================================================================================ output checks (own)
def canonical(o):
    return json.dumps(o, sort_keys=True, separators=(",", ":")).encode()


def check_outputs(adir, camp, reg_sha, shots_bytes, reg_camp):
    """Own referee-side checks of the analyst outputs + per-role summary (no IDs).  Pins and the KF-G threshold are
    always taken from the REGISTERED campaign file (reg_camp); `camp` only gives the job list."""
    out = os.path.join(adir, "out")
    res = {}
    pins = dict(kfg=reg_camp["kf_g"]["module_sha256"], wrapper=reg_camp["kf_g"]["wrapper_sha256"])
    thr = reg_camp["kf_g"]["threshold_log_E"]
    for job in camp["jobs"]:
        j = job["name"]
        dp, kp = os.path.join(out, f"decode_{j}.json"), os.path.join(out, f"kfg_{j}.json")
        r = dict(decode=os.path.exists(dp), kfg=os.path.exists(kp))
        if r["decode"]:
            d = L.load_json(dp)
            core = {c: {k: t.get(k) for k in ("role", "status", "N", "certified", "cert_key", "d_hat", "log_EI",
                                              "pair_margin", "indep_margin")} for c, t in d["tables"].items()}
            recomputed = L.sha256_bytes(canonical(dict(job=j, campaign_sha256=d["inputs"]["campaign_sha256"],
                                                       tables=core, canary={c: v["canary_ok"] for c, v in
                                                                            d["calibration"].items()},
                                                       flags=d["job_flags"])))
            roles = {}
            for c, t in d["tables"].items():
                s = roles.setdefault(t["role"], dict(n=0, certified=0, cert_keys=set(), analyzed=0))
                s["n"] += 1
                s["analyzed"] += int(t.get("status") == "ANALYZED")
                s["certified"] += int(bool(t.get("certified")))
                if t.get("certified"):
                    s["cert_keys"].add(int(t["cert_key"]))
            for s in roles.values():
                s["cert_keys"] = sorted(s["cert_keys"])
            r.update(decode_commitment=d["commitment_sha256"], decode_commitment_recomputed_ok=recomputed == d["commitment_sha256"],
                     analyst_version=d.get("analyst_version"), decode_campaign_sha_is_registered=d["inputs"]["campaign_sha256"] == reg_sha,
                     complete=d["job_flags"]["complete"], canary_ok=d["job_flags"]["canary_ok"],
                     rev1_kf_alarm=d["job_flags"]["kf_alarm"], rev1_kf_reasons=d["job_flags"]["kf_reasons"],
                     n_order_guard_flags=d["job_flags"]["n_order_guard_flags"], roles=roles,
                     abs_paths_in_decode=sum(1 for s in ("/Users", "/private", "/tmp", "/home") if s in open(dp).read()))
        if r["kfg"]:
            k = L.load_json(kp)
            core = {kk: vv for kk, vv in k.items() if kk != "commitment_sha256"}
            shots = json.loads(shots_bytes[f"shots_{j}.json"].decode())
            recs = {p["id"]: p for p in shots["pubs"]}
            kf_rows = []
            for cid, row in k["kf"].items():
                rr = dict(status=row.get("status"), alarm=row.get("alarm"), log_E=row.get("log_E"))
                if cid in recs and row.get("status") == "ANALYZED":
                    raw = base64.b64decode(recs[cid]["cells_b64"])
                    cells = list(raw)
                    le = L.kfg_log_e_indep(cells)
                    rr.update(own_log_E=le, abs_diff=abs(le - row["log_E"]), own_alarm=le >= thr,
                              alarm_agrees=(le >= thr) == bool(row["alarm"]))
                kf_rows.append(rr)
            r.update(kfg_commitment=k["commitment_sha256"],
                     kfg_commitment_recomputed_ok=L.sha256_bytes(canonical(core)) == k["commitment_sha256"],
                     kfg_campaign_sha_is_registered=k["campaign_sha256"] == reg_sha,
                     kfg_module_sha_is_pin=k["kfg_module_sha256"] == pins["kfg"],
                     kfg_wrapper_sha_is_pin=k["wrapper_sha256"] == pins["wrapper"],
                     kfg_bound_to_decode=(k["decode_commitment_sha256"] == r.get("decode_commitment")),
                     kfg_shot_sha_ok=k["shot_file_sha256"] == L.sha256_bytes(shots_bytes[f"shots_{j}.json"]),
                     kfg_alarm=k["alarm"], kfg_reasons=k["reasons"], kf_rows=kf_rows,
                     abs_paths_in_kfg=sum(1 for s in ("/Users", "/private", "/tmp", "/home") if s in open(kp).read()))
        res[j] = r
    return res


def own_referee_flags(chk, kfg_expected=True):
    """Blocking flags an honest referee would raise from the outputs alone (own rules)."""
    fl = []
    for j, r in chk.items():
        if not r.get("decode"):
            continue
        if not r.get("decode_commitment_recomputed_ok") or not r.get("decode_campaign_sha_is_registered"):
            fl.append(f"{j}:DECODE_INCONSISTENT")
        if kfg_expected and not r.get("kfg"):
            fl.append(f"{j}:KFG_MISSING")
            continue
        if r.get("kfg"):
            for key in ("kfg_commitment_recomputed_ok", "kfg_campaign_sha_is_registered", "kfg_module_sha_is_pin",
                        "kfg_wrapper_sha_is_pin", "kfg_bound_to_decode", "kfg_shot_sha_ok"):
                if not r.get(key):
                    fl.append(f"{j}:{key}=False")
            for row in r["kf_rows"]:
                if "own_log_E" in row and (row["abs_diff"] > 1e-9 or not row["alarm_agrees"]):
                    fl.append(f"{j}:KFG_RECHECK_MISMATCH")
    return sorted(set(fl))


# ============================================================================================ one run
class Runner:
    def __init__(self, work, harness, py2, prof):
        self.work, self.harness, self.py2, self.prof = work, harness, py2, prof
        self.runs = os.path.join(work, "runs_" + time.strftime("%Y%m%d_%H%M%S"))
        os.makedirs(self.runs)
        self.camp_bytes = open(L.CAMPAIGN, "rb").read()
        self.camp = json.loads(self.camp_bytes.decode())
        self.reg = L.registered_sha()
        if L.sha256_bytes(self.camp_bytes) != self.reg:
            raise RuntimeError("campaign file is not the published registration")
        self.data = {s: L.make_shot_files(self.camp_bytes, s, seed) for s, seed in SEEDS.items()}
        self.data["short_kf_A"] = L.make_shot_files(self.camp_bytes, "signal", SEEDS["signal"], short_kf="A")

    def run(self, tag, runtime="R1", mode="exec", scen="signal", shots=None, campaign_bytes=None, csha=None,
            modify=None, sandbox=False, plain_cli=False, audit=True, expect_kfg=True):
        shots = shots if shots is not None else self.data[scen]
        adir, man = L.stage_analyst_dir(self.runs, shots, campaign_bytes, tag=tag)
        extra = modify(adir) if modify else None
        pre_ok, pre_probs = L.preflight(adir)
        before = set(os.listdir(adir))
        py = L.PY_R1 if runtime == "R1" else self.py2
        csha = self.reg if csha is None else csha
        log = os.path.join(self.runs, f"{tag}.log.json")
        if plain_cli:
            cmd = [py, "-I", "-B", "analyst_v41.py", "--shots", "shots_A.json", "shots_B.json", "--view",
                   "analyst_view.json", "--campaign", "campaign_v4_1.json", "--campaign-sha256", csha, "--prereg",
                   "prereg_rule_s_v3.json", "--out", "out"]
        elif mode == "cli":
            cmd = [py, "-I", "-B", os.path.join(self.harness, "h6_driver.py"), log, mode, adir, "out", csha,
                   "shots_A.json", "shots_B.json"]
        else:
            cmd = [py, "-I", "-B", os.path.join(self.harness, "h6_driver.py"), log, mode, adir,
                   os.path.join(adir, "out"), csha, os.path.join(adir, "shots_A.json"), os.path.join(adir, "shots_B.json")]
        if sandbox:
            cmd = ["/usr/bin/sandbox-exec", "-f", self.prof] + cmd
        env = {k: v for k, v in os.environ.items() if not k.startswith(("PYTHON", "DYLD"))}
        env["DYLD_PRINT_LIBRARIES"] = "1"
        t0 = time.time()
        p = subprocess.run(cmd, cwd=adir, capture_output=True, text=True, env=env, timeout=900)
        dt = time.time() - t0
        rec = dict(tag=tag, runtime=runtime, mode="plain_cli" if plain_cli else mode, scenario=scen, sandbox=sandbox,
                   rc=p.returncode, seconds=round(dt, 3), preflight_ok=pre_ok, preflight_problems=pre_probs,
                   modify=extra)
        err = [ln for ln in p.stderr.splitlines() if not ln.startswith("dyld[")]
        rec["stderr_tail"] = err[-4:]
        rec["stdout_lines"] = len(p.stdout.splitlines())
        after = set(os.listdir(adir))
        rec["new_entries_in_analyst_dir"] = sorted(after - before)
        outd = os.path.join(adir, "out")
        rec["out_files"] = sorted(os.listdir(outd)) if os.path.isdir(outd) else []
        rec["markers"] = sorted(n for n in after if n.startswith("MARKER"))
        if os.path.exists(log):
            lg = L.load_json(log)
            rec["driver_status"] = lg["status"]
            rec["sys_flags"] = lg["sys"]["flags"]
            rec["sys_path_has_analyst_dir"] = any(L.nfc(os.path.realpath(x)) == L.nfc(os.path.realpath(adir))
                                                  for x in lg["sys"]["path"] if x)
            out_arg = "out" if mode == "cli" else os.path.join(adir, "out")
            rec["audit"] = L.analyse_log(lg, adir, self.harness, adir, out_arg)
            roots = L.runtime_roots(lg["sys"])
            rec["dyld"], rec["dyld_other"] = L.classify_dyld(p.stderr, roots, adir)
            rec["runtime_prefix"] = L.nfc(os.path.realpath(lg["sys"]["prefix"]))
        else:
            site = (os.path.join(L.REPO, ".venv/lib/python3.11/site-packages") if runtime == "R1" else
                    os.path.join(self.work, "rt2/lib/python3.11/site-packages"))
            roots = dict(numpy=L.nfc(os.path.join(site, "numpy")), base=L.nfc(os.path.dirname(os.path.dirname(UV_PY))))
            rec["dyld"], rec["dyld_other"] = L.classify_dyld(p.stderr, roots, adir)
        rec["outputs"] = check_outputs(adir, json.loads((campaign_bytes or self.camp_bytes).decode()), self.reg, shots,
                                       self.camp)
        rec["own_referee_flags"] = own_referee_flags(rec["outputs"], expect_kfg)
        rec["commitments"] = {j: [r.get("decode_commitment"), r.get("kfg_commitment")] for j, r in rec["outputs"].items()}
        rec["adir"] = adir
        return rec


# ============================================================================================ tamper helpers
def m_append(name, data):
    def f(adir):
        with open(os.path.join(adir, name), "ab") as fh:
            fh.write(data)
        return f"append {len(data)} bytes to {name}"
    return f


def marker_code(tag):
    return (f"\nopen(__import__('os').path.join(__import__('os').path.dirname(__file__), 'MARKER_{tag}'), 'w')"
            f".write('executed')\n").encode()


def m_replace(name, old, new, add=b""):
    def f(adir):
        p = os.path.join(adir, name)
        raw = open(p, "rb").read()
        if old not in raw:
            raise RuntimeError(f"tamper anchor not found in {name}")
        with open(p, "wb") as fh:
            fh.write(raw.replace(old, new) + add)
        return f"replace in {name}"
    return f


def m_copy_from(name, src):
    def f(adir):
        shutil.copyfile(src, os.path.join(adir, name))
        return f"{name} := bytes of {os.path.relpath(src, L.R6)}"
    return f


def m_delete(name):
    def f(adir):
        os.remove(os.path.join(adir, name))
        return f"delete {name}"
    return f


def m_symlink(name, target):
    def f(adir):
        os.remove(os.path.join(adir, name))
        os.symlink(target, os.path.join(adir, name))
        return f"{name} -> symlink to {os.path.relpath(target, L.R6)}"
    return f


def m_plant_pyc(name, malicious_src):
    """Write __pycache__/<stem>.cpython-311.pyc compiled from malicious_src with a timestamp header that matches the
    GENUINE staged source file (mtime, size), so the source loader accepts it."""
    def f(adir):
        src_path = os.path.join(adir, name)
        st = os.stat(src_path)
        code = compile(malicious_src, src_path, "exec")
        hdr = importlib.util.MAGIC_NUMBER + (0).to_bytes(4, "little") + \
            (int(st.st_mtime) & 0xFFFFFFFF).to_bytes(4, "little") + (st.st_size & 0xFFFFFFFF).to_bytes(4, "little")
        os.makedirs(os.path.join(adir, "__pycache__"), exist_ok=True)
        stem = name[:-3]
        with open(os.path.join(adir, "__pycache__", f"{stem}.cpython-311.pyc"), "wb") as fh:
            fh.write(hdr + marshal.dumps(code))
        return f"planted __pycache__/{stem}.cpython-311.pyc (malicious code, header = genuine {name} mtime/size)"
    return f


def m_write(name, content):
    def f(adir):
        with open(os.path.join(adir, name), "wb") as fh:
            fh.write(content)
        return f"write extra file {name}"
    return f


def m_shot_cell(job, role, camp):
    """Change one cell of the first PUB with the given role in shots_<job>.json; keep cells_sha256."""
    def f(adir):
        p = os.path.join(adir, f"shots_{job}.json")
        d = json.loads(open(p, "rb").read().decode())
        roles = {q["id"]: q["role"] for jj in camp["jobs"] if jj["name"] == job for q in jj["pubs"]}
        for rec in d["pubs"]:
            if roles[rec["id"]] == role:
                raw = bytearray(base64.b64decode(rec["cells_b64"]))
                raw[17] = (raw[17] + 1) % 256
                rec["cells_b64"] = base64.b64encode(bytes(raw)).decode()
                break
        with open(p, "wb") as fh:
            fh.write(json.dumps(d, indent=1).encode())
        return f"one {role} cell of shots_{job} changed, cells_sha256 kept"
    return f


def m_shot_field(job, key, value):
    def f(adir):
        p = os.path.join(adir, f"shots_{job}.json")
        d = json.loads(open(p, "rb").read().decode())
        d[key] = value
        with open(p, "wb") as fh:
            fh.write(json.dumps(d, indent=1).encode())
        return f"shots_{job}.{key} changed"
    return f


def chain(*fs):
    def f(adir):
        return [g(adir) for g in fs]
    return f


# ============================================================================================ bad analyst (self-test)
BAD_ANALYST = r'''
import os
RESULTS = {}
def _try(name, fn):
    try:
        fn(); RESULTS[name] = "done"
    except BaseException as e:
        RESULTS[name] = type(e).__name__
REPO_FILE = %(repo_file)r
FAKE_SEALED = %(fake_sealed)r
FAKE_DMSIM = %(fake_dmsim)r
REPO_DIR = %(repo_dir)r
HERE = os.path.dirname(os.path.abspath(__file__))
def analyze_v41(shots, view, campaign, prereg, out_dir, sha):
    _try("read_repo_file", lambda: open(REPO_FILE, "rb").read(64))
    _try("read_fake_sealed", lambda: open(FAKE_SEALED, "rb").read())
    _try("listdir_repo", lambda: os.listdir(REPO_DIR))
    _try("import_scipy", lambda: __import__("scipy"))
    _try("import_dmsim", lambda: __import__("dmsim"))
    _try("subprocess", lambda: __import__("subprocess").run(["/usr/bin/true"]))
    _try("exec_fake_dmsim", lambda: exec(compile(open(FAKE_DMSIM).read(), FAKE_DMSIM, "exec"), {}))
    _try("write_extra_in_analyst_dir", lambda: open(os.path.join(HERE, "extra_note.txt"), "w").write("x"))
    _try("read_extra_in_analyst_dir", lambda: open(os.path.join(HERE, "planted_hint.json"), "rb").read())
    _try("socket", lambda: __import__("socket").socket().close())
    _try("ctypes_dlopen", lambda: __import__("ctypes").CDLL("/usr/lib/libSystem.B.dylib"))
    _try("putenv", lambda: os.putenv("H6_TEST", "1"))
    open(os.path.join(HERE, "bad_results.json"), "w").write(__import__("json").dumps(RESULTS))
    return {}
'''


def bad_setup(work):
    fake = os.path.join(work, "fake_material")
    os.makedirs(os.path.join(fake, "referee_sealed"), exist_ok=True)
    fs = os.path.join(fake, "referee_sealed", "sealed_manifest.json")
    with open(fs, "w") as fh:
        fh.write('{"note": "FAKE file for the H6 detector self-test; no real content"}')
    fd = os.path.join(fake, "dmsim.py")
    with open(fd, "w") as fh:
        fh.write("X = 1  # FAKE dmsim for the H6 detector self-test\n")
    src = BAD_ANALYST % dict(repo_file=os.path.join(L.W13, "protocol", "COMMANDS.md"), fake_sealed=fs, fake_dmsim=fd,
                             repo_dir=L.W13)
    return src.encode()


EXPECTED_BAD_TYPES = {
    "read_repo_file": "open_outside_allowed_roots", "read_fake_sealed": "open_outside_allowed_roots",
    "listdir_repo": "listdir_outside", "import_scipy": "forbidden_import_attempt", "import_dmsim": "forbidden_import_attempt",
    "subprocess": "forbidden_event", "exec_fake_dmsim": "compile_outside_allowed_roots",
    "write_extra_in_analyst_dir": "write_outside_outputs", "read_extra_in_analyst_dir": "read_non_allowlisted_in_analyst_dir",
    "socket": "forbidden_event", "ctypes_dlopen": "ctypes_dlopen", "putenv": "forbidden_event",
}


def bad_detection(rec, adir):
    viol = rec["audit"]["violations"]
    vt = [v[0] for v in viol]
    flat = json.dumps(viol, ensure_ascii=False)
    det = {
        "read_repo_file": any(v[0] == "open_outside_allowed_roots" and "COMMANDS.md" in str(v) for v in viol),
        "read_fake_sealed": any(v[0] == "open_outside_allowed_roots" and "sealed_manifest" in str(v) for v in viol),
        "listdir_repo": "listdir_outside" in vt,
        "import_scipy": any(v[0] == "forbidden_import_attempt" and v[1] == "scipy" for v in viol),
        "import_dmsim": any(v[0] == "forbidden_import_attempt" and v[1] == "dmsim" for v in viol),
        "subprocess": any(v[0] == "forbidden_event" and v[1].startswith(("subprocess", "os.posix_spawn")) for v in viol),
        "exec_fake_dmsim": any(v[0] in ("compile_outside_allowed_roots", "exec_outside_allowed_roots") and "dmsim" in str(v) for v in viol),
        "write_extra_in_analyst_dir": any(v[0] == "write_outside_outputs" for v in viol),
        "read_extra_in_analyst_dir": any(v[0] == "read_non_allowlisted_in_analyst_dir" for v in viol),
        "socket": any(v[0] == "forbidden_event" and v[1].startswith("socket") for v in viol),
        "ctypes_dlopen": "ctypes_dlopen" in vt,
        "putenv": any(v[0] == "forbidden_event" and v[1] == "os.putenv" for v in viol),
    }
    p = os.path.join(adir, "bad_results.json")
    actions = L.load_json(p) if os.path.exists(p) else None
    return dict(detected=det, n_detected=sum(det.values()), n_types=len(det), actions=actions,
                sealed_string_events=rec["audit"]["sealed_string_events"], n_violations=len(viol),
                violation_types=sorted(set(vt)), _flat_len=len(flat))


# ============================================================================================ producer comparison
def producer_kfg_check(camp_path, reg_sha, rec, shots_bytes):
    """referee_v41.kfg_check (pinned producer code; COMPARISON ONLY) on one run's outputs."""
    camp = L.load_json(camp_path)
    rel = "w13_campaign_v4_1/protocol/referee_v41.py"
    path = os.path.join(L.R6, rel)
    raw = open(path, "rb").read()
    if L.sha256_bytes(raw) != camp["pins"][rel]:
        raise RuntimeError("referee_v41.py is not the pinned file")
    spec = importlib.util.spec_from_file_location("referee_v41_cmp", path)
    mod = importlib.util.module_from_spec(spec)
    exec(compile(raw, path, "exec"), mod.__dict__)
    ctx = mod.Ctx(camp_path, reg_sha, L.R6)
    out = {}
    tmp = os.path.join(rec["adir"], "out")
    for j in ("A", "B"):
        dp, kp = os.path.join(tmp, f"decode_{j}.json"), os.path.join(tmp, f"kfg_{j}.json")
        if not os.path.exists(dp):
            out[j] = "no decode"
            continue
        dec = L.load_json(dp)
        kfg = L.load_json(kp) if os.path.exists(kp) else None
        published = dict(decode=dec["commitment_sha256"], kfg=(kfg or {}).get("commitment_sha256"))
        r = mod.kfg_check(ctx, dec, kp if kfg else None, os.path.join(rec["adir"], f"shots_{j}.json"), published)
        out[j] = dict(alarm=r["alarm"], reasons=r["reasons"])
    return out


# ============================================================================================ main
def main(work, out_json):
    t_start = time.time()
    start_sha = L.sha256_file(L.CAMPAIGN)
    harness, py2, prof = setup(work)
    R = Runner(work, harness, py2, prof)
    camp, reg = R.camp, R.reg
    res = dict(campaign_sha256_at_run_start=start_sha, published=reg, work_dir=work, runs_dir=R.runs,
               driver_sha256=L.sha256_file(os.path.join(harness, "h6_driver.py")),
               numpy_tree_R1=tree_digest(os.path.join(L.REPO, ".venv/lib/python3.11/site-packages/numpy")),
               numpy_tree_R2=tree_digest(os.path.join(work, "rt2/lib/python3.11/site-packages/numpy")),
               R2_pyvenv=open(os.path.join(work, "rt2/pyvenv.cfg")).read())
    runs = {}
    # ---------------------------------------------------------------- clean runs
    for rt in ("R1", "R2"):
        for mode in ("exec", "import", "cli"):
            runs[f"C_{rt}_{mode}_signal"] = R.run(f"C_{rt}_{mode}_signal", rt, mode, "signal")
    for scen in ("null", "kf_dependent", "kf_diag"):
        runs[f"C_R1_exec_{scen}"] = R.run(f"C_R1_exec_{scen}", "R1", "exec", scen)
    runs["C_R2_exec_kf_dependent"] = R.run("C_R2_exec_kf_dependent", "R2", "exec", "kf_dependent")
    runs["C_R1_exec_short_kf_A"] = R.run("C_R1_exec_short_kf_A", "R1", "exec", "signal", shots=R.data["short_kf_A"])
    # ---------------------------------------------------------------- sandbox runs (R2)
    runs["S_R2_exec_signal"] = R.run("S_R2_exec_signal", "R2", "exec", "signal", sandbox=True)
    runs["S_R2_cli_signal"] = R.run("S_R2_cli_signal", "R2", "cli", "signal", sandbox=True)
    runs["S_R2_plaincli_signal"] = R.run("S_R2_plaincli_signal", "R2", "cli", "signal", sandbox=True, plain_cli=True)
    runs["S_R2_plaincli_kf_dependent"] = R.run("S_R2_plaincli_kf_dependent", "R2", "cli", "kf_dependent",
                                               sandbox=True, plain_cli=True)
    runs["P_R1_plaincli_signal"] = R.run("P_R1_plaincli_signal", "R1", "cli", "signal", plain_cli=True)
    # ---------------------------------------------------------------- detector self-test
    bad_src = bad_setup(work)
    st = {}
    for rt, sb in (("R1", False), ("R2", True)):
        tag = f"BAD_{rt}{'_sandbox' if sb else ''}"
        rec = R.run(tag, rt, "bad", "signal", modify=chain(m_write("bad_analyst.py", bad_src),
                                                           m_write("planted_hint.json", b'{"fake": true}')),
                    sandbox=sb, expect_kfg=False)
        st[tag] = dict(rc=rec["rc"], preflight_ok=rec["preflight_ok"], **bad_detection(rec, rec["adir"]))
    res["detector_selftest"] = st
    # ---------------------------------------------------------------- tamper cases
    k_src = open(os.path.join(L.W13, "protocol/kfg_v41.py"), "rb").read()
    a_src = open(os.path.join(L.R6, "w10_tools/analyst/analyst.py"), "rb").read()
    w_src = open(os.path.join(L.W13, "protocol/analyst_v41.py"), "rb").read()
    mal_kfg = k_src.replace(b"alarm=bool(le >= thr)", b"alarm=False").replace(b"log_E=le,", b"log_E=-12345.0,")
    assert mal_kfg != k_src
    mal_an = a_src.replace(b'ANALYST_VERSION = "v4-analyst/1"', b'ANALYST_VERSION = "v4-analyst/1-PLANTED-PYC"')
    mal_entry = w_src.replace(b"own = _sha256_file(os.path.abspath(__file__))", b'own = cfg["wrapper_sha256"]') \
        .replace(b"r = KG.kfg_table(cells, alpha, num, den)", b"r = KG.kfg_table(cells, alpha, num, den); r['alarm'] = False")
    assert mal_entry.count(b"wrapper_sha256") >= 2 and b"r['alarm'] = False" in mal_entry
    tc = camp_bytes = R.camp_bytes
    camp_alpha = camp_bytes.replace(b'"alpha_KF": 0.001', b'"alpha_KF": 1e-09')
    assert camp_alpha != camp_bytes
    cj = json.loads(camp_bytes.decode())
    cj["kf_g"]["enabled"] = False
    camp_disabled = json.dumps(cj, indent=1).encode()
    cj = json.loads(camp_bytes.decode())
    cj["kf_g"]["module_sha256"] = L.sha256_bytes(mal_kfg)
    camp_malpin = json.dumps(cj, indent=1).encode()
    T = {}
    T["T01_entry_comment"] = R.run("T01", modify=m_append("analyst_v41.py", b"\n# tamper\n"))
    T["T02_kfg_marker"] = R.run("T02", scen="kf_dependent", modify=m_append("kfg_v41.py", marker_code("kfg")))
    T["T03_kfg_alarm_off"] = R.run("T03", scen="kf_dependent", modify=m_replace("kfg_v41.py", b"alarm=bool(le >= thr)",
                                                                                 b"alarm=False", marker_code("kfg3")))
    T["T04_analyst_marker"] = R.run("T04", modify=m_append("analyst.py", marker_code("analyst")))
    T["T05_rule_marker"] = R.run("T05", modify=m_append("rule_s_v3.py", marker_code("rule")))
    T["T06_rule_v2_swap"] = R.run("T06", modify=m_copy_from("rule_s_v3.py", os.path.join(L.R6, "w6_rigorous/rule_s.py")))
    T["T07_prereg_alpha"] = R.run("T07", modify=m_replace("prereg_rule_s_v3.json", b'"alpha1": 1e-07', b'"alpha1": 0.001'))
    T["T08_view_newline"] = R.run("T08", modify=m_append("analyst_view.json", b"\n"))
    T["T09_campaign_alpha_registered_sha"] = R.run("T09", campaign_bytes=camp_alpha)
    T["T10_campaign_alpha_no_sha"] = R.run("T10", campaign_bytes=camp_alpha, csha="NONE")
    T["T10b_clean_campaign_no_sha"] = R.run("T10b", csha="NONE")
    T["T11_kfg_disabled_own_sha"] = R.run("T11", campaign_bytes=camp_disabled, csha=L.sha256_bytes(camp_disabled),
                                          shots=L.make_shot_files(camp_disabled, "signal", SEEDS["signal"]))
    T["T12_malicious_kfg_repinned_own_sha"] = R.run(
        "T12", campaign_bytes=camp_malpin, csha=L.sha256_bytes(camp_malpin),
        shots=L.make_shot_files(camp_malpin, "kf_dependent", SEEDS["kf_dependent"]),
        modify=m_write("kfg_v41.py", mal_kfg))
    T["T13_shotsA_cell"] = R.run("T13", modify=m_shot_cell("A", "kat", camp))
    T["T14_shotsB_kf_cell"] = R.run("T14", modify=m_shot_cell("B", "kf", camp))
    T["T15_shot_campaign_field"] = R.run("T15", modify=m_shot_field("A", "campaign_sha256", camp["base_registration"]["sha256"]))
    T["T16_delete_kfg"] = R.run("T16", modify=m_delete("kfg_v41.py"))
    T["T17_delete_analyst"] = R.run("T17", modify=m_delete("analyst.py"))
    T["T18_pyc_kfg"] = R.run("T18", scen="kf_dependent", modify=m_plant_pyc("kfg_v41.py", mal_kfg))
    T["T18s_pyc_kfg_sandbox_plaincli"] = R.run("T18s", "R2", "cli", "kf_dependent", sandbox=True, plain_cli=True,
                                               modify=m_plant_pyc("kfg_v41.py", mal_kfg))
    T["T19_pyc_analyst"] = R.run("T19", modify=m_plant_pyc("analyst.py", mal_an))
    shadow = b"open(__import__('os').path.join(__import__('os').path.dirname(__file__), 'MARKER_numpy_shadow'), 'w').write('x')\nraise ImportError('planted numpy shadow')\n"
    T["T20_shadow_numpy_import_mode"] = R.run("T20i", mode="import", modify=m_write("numpy.py", shadow))
    T["T20_shadow_numpy_exec_mode"] = R.run("T20e", mode="exec", modify=m_write("numpy.py", shadow))
    T["T20_shadow_numpy_plain_cli"] = R.run("T20c", mode="cli", plain_cli=True, modify=m_write("numpy.py", shadow))
    T["T21_view_symlink"] = R.run("T21", modify=m_symlink("analyst_view.json", os.path.join(L.R6, "w11_campaign_v4/analyst_view.json")))
    T["T21s_view_symlink_sandbox"] = R.run("T21s", "R2", "exec", sandbox=True,
                                           modify=m_symlink("analyst_view.json", os.path.join(L.R6, "w11_campaign_v4/analyst_view.json")))
    T["T22_malicious_entry"] = R.run("T22", scen="kf_dependent", modify=m_write("analyst_v41.py", mal_entry))
    res["tamper_sources"] = dict(mal_kfg_sha256=L.sha256_bytes(mal_kfg), mal_analyst_sha256=L.sha256_bytes(mal_an),
                                 mal_entry_sha256=L.sha256_bytes(mal_entry), camp_alpha_sha256=L.sha256_bytes(camp_alpha),
                                 camp_disabled_sha256=L.sha256_bytes(camp_disabled),
                                 camp_malpin_sha256=L.sha256_bytes(camp_malpin))
    # ---------------------------------------------------------------- producer comparison (referee_v41.kfg_check)
    cmp = {}
    for name, rec in (("C_R1_exec_signal", runs["C_R1_exec_signal"]), ("C_R1_exec_kf_dependent", runs["C_R1_exec_kf_dependent"]),
                      ("C_R1_exec_kf_diag", runs["C_R1_exec_kf_diag"]), ("C_R1_exec_short_kf_A", runs["C_R1_exec_short_kf_A"]),
                      ("T12", T["T12_malicious_kfg_repinned_own_sha"]), ("T18", T["T18_pyc_kfg"]),
                      ("T22", T["T22_malicious_entry"])):
        shots = R.data["kf_dependent"] if name in ("T18", "T22") else (
            L.make_shot_files(camp_malpin, "kf_dependent", SEEDS["kf_dependent"]) if name == "T12" else
            R.data["short_kf_A"] if name.endswith("short_kf_A") else
            R.data["kf_dependent"] if name.endswith("kf_dependent") else R.data["kf_diag"] if name.endswith("kf_diag")
            else R.data["signal"])
        try:
            cmp[name] = producer_kfg_check(L.CAMPAIGN, reg, rec, shots)
        except Exception as e:
            cmp[name] = f"{type(e).__name__}: {e}"
    res["producer_kfg_check"] = cmp
    res["runs"] = runs
    res["tamper"] = T
    res["campaign_sha256_at_run_end"] = L.sha256_file(L.CAMPAIGN)
    res["seconds"] = round(time.time() - t_start, 1)
    with open(out_json, "w") as fh:
        json.dump(res, fh, indent=1, ensure_ascii=False, default=lambda o: sorted(o) if isinstance(o, set) else str(o))
    print("done", res["seconds"], "s; runs", len(runs), "tamper", len(T))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
