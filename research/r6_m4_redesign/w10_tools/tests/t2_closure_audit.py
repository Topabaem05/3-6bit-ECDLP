"""t2_closure_audit.py -- import/open closure audit of the analyst package (MILESTONE_H criterion H6; track X3).

Procedure:
  1. Build an ISOLATED interpreter: a fresh venv (no pip) whose only third-party package is numpy (a symlink to the
     installed numpy in a separate directory, added by a .pth file).  scipy, qiskit, qiskit-aer, dmsim and every repo
     module are therefore NOT importable there.
  2. Build a synthetic campaign (fresh random IDs) and simulate jobs A and B; export the shots.
  3. Create an EMPTY directory and copy into it ONLY the allow-listed files: analyst.py, rule_s_v3.py,
     prereg_rule_s_v3.json, analyst_view.json, the campaign file and the two shot files.  The sealed map stays in another
     temporary directory.
  4. Run analyze() there with python -I -B under sys.addaudithook (events: import, open, compile, exec, os.listdir,
     os.scandir, glob.glob, subprocess.Popen, os.system, socket.*) and sys.setprofile (every executed code file).
  5. Check the closure: opened files are allow-listed inputs, outputs in out_dir, the Python standard library or numpy;
     imported modules are stdlib, numpy or the two analyst modules; executed code files likewise; no path of the repo,
     no referee_sealed, no network/subprocess event.  Repeat with the full research interpreter (qiskit/scipy
     installed) to show they are not imported even when available.  Commitments of both runs must be equal.
  6. Write analyst/ALLOWLIST.json (members + sha256, runtime requirements).
Output: out/t2_closure_audit.json (aggregate; no IDs), analyst/ALLOWLIST.json
Run: /Users/topamini/code/양자연구/.venv/bin/python -I tests/t2_closure_audit.py
"""
import json
import os
import shutil
import subprocess
import sys
import sysconfig
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
W10 = os.path.dirname(HERE)
sys.path.insert(0, W10)
import numpy as np  # noqa: E402
import w10lib as W  # noqa: E402

DRIVER = r'''
import sys, os, json
adir, outp = sys.argv[1], sys.argv[2]
events, code_files, rec = [], set(), [True]
NET = ("socket.", "subprocess.Popen", "os.system", "os.exec", "os.spawn", "os.posix_spawn", "urllib.Request", "http.")
def hook(ev, args):
    if not rec[0]:
        return
    if ev == "import":
        events.append(["import", str(args[0]), None if args[1] is None else str(args[1])])
    elif ev == "open":
        events.append(["open", str(args[0]), str(args[1])])
    elif ev in ("compile", "exec"):
        events.append([ev, str(args[1]) if ev == "compile" and len(args) > 1 else "<code>", None])
    elif ev in ("os.listdir", "os.scandir", "glob.glob"):
        events.append([ev, str(args[0]), None])
    elif ev.startswith(NET):
        events.append(["NETWORK_OR_PROCESS", ev, str(args)[:200]])
sys.addaudithook(hook)
def prof(frame, event, arg):
    if event == "call":
        code_files.add(frame.f_code.co_filename)
mods0 = set(sys.modules)
sys.setprofile(prof)
import importlib.util
spec = importlib.util.spec_from_file_location("analyst_isolated", os.path.join(adir, "analyst.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
res = mod.analyze([os.path.join(adir, "shots_A.json"), os.path.join(adir, "shots_B.json")],
                  os.path.join(adir, "analyst_view.json"), os.path.join(adir, "campaign_v4.json"),
                  os.path.join(adir, "prereg_rule_s_v3.json"), os.path.join(adir, "out"))
sys.setprofile(None)
rec[0] = False
mods1 = set(sys.modules)
import numpy
out = dict(events=events, code_files=sorted(code_files), new_modules=sorted(mods1 - mods0),
           commitments={j: d["commitment_sha256"] for j, d in res.items()}, numpy_version=numpy.__version__,
           numpy_dir=os.path.dirname(numpy.__file__), python=sys.version, executable=sys.executable,
           stdlib=__import__("sysconfig").get_paths()["stdlib"], platstdlib=__import__("sysconfig").get_paths()["platstdlib"],
           base_prefix=sys.base_prefix, prefix=sys.prefix,
           scipy_importable=importlib.util.find_spec("scipy") is not None,
           qiskit_importable=importlib.util.find_spec("qiskit") is not None)
with open(outp, "w") as fh:
    json.dump(out, fh)
'''

FORBIDDEN_MODULES = ("qiskit", "qiskit_aer", "scipy", "dmsim", "r1lib", "decoder", "proxies", "w7lib", "w6lib", "w5lib",
                     "w4lib", "w8lib", "rule_s", "campaign_tools", "compile_strict", "referee", "circuit_audit",
                     "leakscan", "w10lib", "mqt")


def build_isolated_python(root):
    venv = os.path.join(root, "venv_numpy_only")
    subprocess.run([sys.executable, "-m", "venv", "--without-pip", venv], check=True)
    py = os.path.join(venv, "bin", "python")
    sp = subprocess.run([py, "-I", "-c", "import sysconfig; print(sysconfig.get_paths()['purelib'])"],
                        check=True, capture_output=True, text=True).stdout.strip()
    npo = os.path.join(root, "numpy_only")
    os.makedirs(npo)
    os.symlink(os.path.dirname(np.__file__), os.path.join(npo, "numpy"))
    with open(os.path.join(sp, "numpy_only.pth"), "w") as fh:
        fh.write(npo + "\n")
    chk = subprocess.run([py, "-I", "-c", "import importlib.util as u; print([u.find_spec(m) is not None for m in "
                                          "('numpy','scipy','qiskit','qiskit_aer')])"],
                         check=True, capture_output=True, text=True).stdout.strip()
    return py, npo, chk


def classify(path, info, adir, npo):
    rp = os.path.realpath(path)
    roots = dict(analyst_dir=os.path.realpath(adir), numpy=os.path.realpath(info["numpy_dir"]),
                 numpy_link=os.path.realpath(npo) if npo else None,
                 stdlib=os.path.realpath(info["stdlib"]), platstdlib=os.path.realpath(info["platstdlib"]))
    for name, r in roots.items():
        if r and (rp == r or rp.startswith(r + os.sep)):
            return name
    if path.startswith("<") or path in ("", "."):
        return "builtin"
    if rp.startswith(os.path.realpath(os.path.join(info["prefix"], "lib"))):
        return "venv_site_packages"
    return "OTHER"


def audit(py, adir, npo, tag, tmp):
    drv = os.path.join(tmp, f"driver_{tag}.py")
    with open(drv, "w") as fh:
        fh.write(DRIVER)
    outp = os.path.join(tmp, f"audit_{tag}.json")
    env = {k: v for k, v in os.environ.items() if k in ("PATH", "HOME", "TMPDIR")}
    env.update(OMP_NUM_THREADS="2", OPENBLAS_NUM_THREADS="2", VECLIB_MAXIMUM_THREADS="2")
    t0 = time.time()
    subprocess.run([py, "-I", "-B", drv, adir, outp], check=True, cwd=adir, env=env)
    info = json.load(open(outp))
    allow_in = {"analyst.py", "rule_s_v3.py", "prereg_rule_s_v3.json", "analyst_view.json", "campaign_v4.json",
                "shots_A.json", "shots_B.json"}
    opened = {}
    viol = []
    for ev, a, b in info["events"]:
        if ev == "open":
            cls = classify(a, info, adir, npo)
            base = os.path.relpath(os.path.realpath(a), os.path.realpath(adir)) if cls == "analyst_dir" else None
            if cls == "analyst_dir":
                ok = base in allow_in or (base.startswith("out" + os.sep) and base.endswith(".json") and "w" in b) or \
                    base in (".", "out") or base.startswith("__pycache__")
                key = base if not base.startswith("out" + os.sep) else "out/<decode files>"
            else:
                ok = cls in ("numpy", "numpy_link", "stdlib", "platstdlib", "builtin") or a.startswith("/dev/")
                key = cls
            opened[key] = opened.get(key, 0) + 1
            if not ok:
                viol.append(["open", cls, os.path.basename(a)])
            if "referee_sealed" in a or "r6_m4_redesign" in a or "research" + os.sep in os.path.realpath(a):
                viol.append(["open_forbidden_path", cls, os.path.basename(a)])
        elif ev == "NETWORK_OR_PROCESS":
            viol.append(["network_or_process", a, ""])
    attempted = {a for ev, a, b in info["events"] if ev == "import"}
    loaded = set(info["new_modules"])
    imported = sorted(loaded)
    stdlib_names = set(sys.stdlib_module_names)
    third = sorted({m for m in imported if m.split(".")[0] not in stdlib_names})
    attempted_not_loaded = sorted(attempted - loaded - set(sys.builtin_module_names))
    allowed_third = {m for m in third if m.split(".")[0] == "numpy" or m in ("analyst_isolated", "rule_s_v3_pinned")}
    bad_mod = sorted(set(third) - allowed_third)
    forb = sorted(m for m in imported if m.split(".")[0] in FORBIDDEN_MODULES)
    forb_attempt = sorted(m for m in attempted if m.split(".")[0] in FORBIDDEN_MODULES)
    forb = sorted(set(forb) | set(forb_attempt))
    code_cls = {}
    bad_code = []
    for f in info["code_files"]:
        cls = classify(f, info, adir, npo)
        if cls == "analyst_dir":
            cls = "analyst_dir:" + os.path.basename(f)
        code_cls[cls] = code_cls.get(cls, 0) + 1
        if not (cls.startswith("analyst_dir:") and os.path.basename(f) in ("analyst.py", "rule_s_v3.py")) and \
                cls not in ("numpy", "numpy_link", "stdlib", "platstdlib", "builtin"):
            bad_code.append([cls, os.path.basename(f)])
    return dict(tag=tag, python=info["python"].split()[0], numpy_version=info["numpy_version"],
                scipy_importable=info["scipy_importable"], qiskit_importable=info["qiskit_importable"],
                n_events=len(info["events"]), opened_by_class=opened, open_violations=viol,
                third_party_modules_top=sorted({m.split(".")[0] for m in third}), disallowed_modules=bad_mod,
                n_modules_loaded=len(loaded), import_attempts_that_failed=attempted_not_loaded,
                forbidden_modules_imported=forb, code_files_by_class=code_cls, code_violations=bad_code,
                commitments=info["commitments"], sec=round(time.time() - t0, 1),
                closure_ok=not viol and not bad_mod and not forb and not bad_code)


t0 = time.time()
res = {}
tmp = tempfile.mkdtemp(prefix="x3_t2_")
try:
    fx = W.build_fixture(os.path.join(tmp, "fx"), W.seed_of("t2"))
    rng = np.random.default_rng(W.seed_of("t2-rng"))
    for job in ("A", "B"):
        J = [j for j in fx["campaign_obj"]["jobs"] if j["name"] == job][0]
        prs, ids = W.simulate_job(fx, J, "K-median", "none", rng)
        W.EX.export_shots(prs, ids, os.path.join(tmp, "fx", f"shots_{job}.json"), job, campaign_path=fx["campaign"])
    adir = os.path.join(tmp, "analyst_clean")
    os.makedirs(adir)
    for src, dst in ((os.path.join(W.ANALYST_DIR, "analyst.py"), "analyst.py"),
                     (os.path.join(W.ANALYST_DIR, "rule_s_v3.py"), "rule_s_v3.py"),
                     (os.path.join(W.ANALYST_DIR, "prereg_rule_s_v3.json"), "prereg_rule_s_v3.json"),
                     (fx["view"], "analyst_view.json"), (fx["campaign"], "campaign_v4.json"),
                     (os.path.join(tmp, "fx", "shots_A.json"), "shots_A.json"),
                     (os.path.join(tmp, "fx", "shots_B.json"), "shots_B.json")):
        shutil.copy(src, os.path.join(adir, dst))
    res["clean_dir_listing_before"] = sorted(os.listdir(adir))
    py_iso, npo, chk = build_isolated_python(tmp)
    res["isolated_interpreter"] = dict(find_spec_numpy_scipy_qiskit_aer=chk)
    r_iso = audit(py_iso, adir, npo, "isolated_numpy_only", tmp)
    shutil.rmtree(os.path.join(adir, "out"))
    r_full = audit(sys.executable, adir, None, "full_research_venv", tmp)
    res["runs"] = [r_iso, r_full]
    res["same_commitments_both_runs"] = r_iso["commitments"] == r_full["commitments"]
    # referee comparison (outside the clean dir): the analysis is usable
    decs = {j: json.load(open(os.path.join(adir, "out", f"decode_{j}.json"))) for j in ("A", "B")}
    verdict = W.RF.campaign_referee(decs, fx["sealed"], fx["campaign_obj"])
    res["referee_outcome_of_clean_run"] = dict(outcome=verdict["outcome"], n_correct=verdict["n_certified_correct"],
                                               n_false=verdict["n_false_reported"])
    print(json.dumps({k: v for k, v in r_iso.items() if k != "commitments"}, indent=1))
    print("full venv closure", r_full["closure_ok"], "same commitments", res["same_commitments_both_runs"],
          res["referee_outcome_of_clean_run"])
finally:
    shutil.rmtree(tmp, ignore_errors=True)

# ------------------------------------------------------------------- allow-list file
members = []
for f in ("analyst.py", "rule_s_v3.py", "prereg_rule_s_v3.json"):
    p = os.path.join(W.ANALYST_DIR, f)
    members.append(dict(file=f, sha256=W.sha(p), kind="code" if f.endswith(".py") else "pre-registration"))
allow = dict(
    title="R6 campaign v4 analyst allow-list (track X3)",
    rule="The analyst receives ONLY these files (copied into an empty directory) and runs analyst.analyze() with "
         "python -I -B.  Nothing else from the repository; no sealed map; no circuit file; no noise model.",
    fixed_members=members,
    per_campaign_members=[
        dict(file="campaign_v4.json", sha256="pinned by the registration (published before data)"),
        dict(file="analyst_view.json", sha256="pinned inside campaign_v4.json (analyst.analyst_view_sha256)"),
        dict(file="shots_<job>.json", sha256="per-PUB cells_sha256 inside; file sha256 published by the operator")],
    outputs="out_dir/decode_<job>.json (commitment_sha256 published before the referee opens the sealed map)",
    runtime=dict(python=">= 3.11 standard library", third_party=["numpy (tested 2.4.6)"],
                 not_needed=["scipy", "qiskit", "qiskit-aer", "W2 decoder", "dmsim"]),
    rule_module_pins=dict(rule_s_v3_py=W.A.RULE_S_V3_SHA256, prereg_rule_s_v3_json=W.A.PREREG_V3_SHA256,
                          equal_to_w9_rules3_originals=(W.sha(os.path.join(W.R6, "w9_rules3", "rule_s_v3.py")) ==
                                                        W.A.RULE_S_V3_SHA256 and
                                                        W.sha(os.path.join(W.R6, "w9_rules3", "prereg_rule_s_v3.json")) ==
                                                        W.A.PREREG_V3_SHA256)),
    closure_audit="tests/t2_closure_audit.py -> out/t2_closure_audit.json")
W.dumpj(allow, os.path.join(W.ANALYST_DIR, "ALLOWLIST.json"))
res["allowlist_sha256"] = W.sha(os.path.join(W.ANALYST_DIR, "ALLOWLIST.json"))
res["allowlist_members"] = members
res["all_ok"] = bool(all(r["closure_ok"] for r in res["runs"]) and res["same_commitments_both_runs"] and
                     res["runs"][0]["scipy_importable"] is False and res["runs"][0]["qiskit_importable"] is False and
                     res["referee_outcome_of_clean_run"]["n_false"] == 0)
res["sec"] = round(time.time() - t0, 1)
W.dumpj(res, os.path.join(W10, "out", "t2_closure_audit.json"))
print("ALL_OK", res["all_ok"], "sec", res["sec"])
