"""h6_run.py -- H6 verifier (V-eval3 part H6, MILESTONE_H criterion H6 "analyst isolation").  Own code.

Run:  /Users/topamini/code/양자연구/.venv/bin/python -I h6_run.py <scratch base dir>

1. pin checks: allow-list v4 <-> campaign_v4.json pins <-> files (w10 analyst package, w9 originals, analyst view);
2. stage ONLY the allow-list files (+ frozen campaign_v4.json + synthetic shot files) into fresh EMPTY directories;
3. run analyze() there under the verifier's own sys.addaudithook + sys.setprofile harness (h6_audit_driver.py), with
   python -I -B, three load modes (exec-by-path, import, CLI) and two runtimes (R1 = project venv; R2 = a venv in the
   scratch directory with a byte copy of the same numpy, so that NO path of the repository is part of the process);
   dyld library loads are logged with DYLD_PRINT_LIBRARIES;
4. classify every open / import / exec / compile / listdir / write / process / network event and every executed
   Python function; the closure must contain only allow-listed files, the stdlib and numpy;
5. tamper tests: each pinned file altered -> analyze must raise before any decision, write no decode file, and never
   execute altered rule code;
6. side-by-side: the producer analyst run in place (repository paths) must give the same commitments;
7. static checks (h6_static.py).
Synthetic data: one CONSTANT synthetic key for every target/KAT table; decode files stay in the scratch run
directories, which are deleted at the end; only aggregated, role-level numbers are written to results.json.
"""
from __future__ import annotations

import base64
import datetime
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import h6lib as L          # noqa: E402
import h6_static as S      # noqa: E402

PY_R1 = "/Users/topamini/code/양자연구/.venv/bin/python"
ALLOWED_IN_DIR = {"analyst.py", "rule_s_v3.py", "prereg_rule_s_v3.json", "analyst_view.json", "campaign_v4.json",
                  "shots_A.json", "shots_B.json"}
FORBIDDEN_MODULE_NAMES = {"qiskit", "qiskit_aer", "qiskit_ibm_runtime", "scipy", "dmsim", "decoder", "w8lib", "w10lib",
                          "w11lib", "w11sim", "w4lib", "compile_hdirect", "compile_strict", "referee", "circuit_audit",
                          "export_shots", "leakscan", "budget", "mqt", "sympy", "pandas", "rule_s", "vlib", "ev2lib"}
RULE_MARKER = "H6_RULE_TAMPER_EXECUTED"


def now():
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def make_r2_runtime(base):
    """venv outside the repository (base interpreter = the uv CPython 3.11 behind the project venv) + byte copy of the
    project venv's numpy package (same version; no download)."""
    vdir = os.path.join(base, "rt_R2_venv311")
    py = os.path.join(vdir, "bin", "python")
    if not os.path.exists(py):
        info = json.loads(subprocess.check_output([PY_R1, "-I", "-c",
                                                   "import sys,json,numpy,os;print(json.dumps(dict(base=sys.base_prefix,"
                                                   "np=os.path.dirname(numpy.__file__))))"]))
        base_py = os.path.join(info["base"], "bin", "python3.11")
        subprocess.check_call([base_py, "-I", "-m", "venv", "--without-pip", vdir])
        site = os.path.join(vdir, "lib", "python3.11", "site-packages")
        shutil.copytree(info["np"], os.path.join(site, "numpy"), symlinks=True,
                        ignore=shutil.ignore_patterns("__pycache__", "tests"))
    chk = json.loads(subprocess.check_output([py, "-I", "-c", "import sys,json,numpy;print(json.dumps(dict(prefix=sys.prefix,"
                                                              "base=sys.base_prefix,np=numpy.__version__,f=numpy.__file__)))"]))
    chk["inside_repo"] = any(os.path.realpath(chk[k]).startswith(os.path.realpath(L.REPO)) for k in ("prefix", "base", "f"))
    return py, chk


def sandbox_prefix():
    """macOS sandbox-exec profile: deny every file read/write under the repository (NFC and NFD spellings of the path)
    and all network access; everything else allowed."""
    import unicodedata
    r1 = unicodedata.normalize("NFC", L.REPO)
    r2 = unicodedata.normalize("NFD", L.REPO)
    prof = (f'(version 1)(allow default)(deny network*)'
            f'(deny file-read* file-write* (subpath "{r1}") (subpath "{r2}"))')
    return ["/usr/bin/sandbox-exec", "-p", prof], prof


def run_audited(py, harness_driver, adir, mode, log_path, exp_sha, shots, wrapper=None):
    env = {"PATH": "/usr/bin:/bin", "HOME": os.environ.get("HOME", "/tmp"), "DYLD_PRINT_LIBRARIES": "1",
           "LC_ALL": "en_US.UTF-8"}
    t0 = time.time()
    p = subprocess.run((wrapper or []) + [py, "-I", "-B", harness_driver, mode, adir, log_path, exp_sha or "-"] + shots, cwd=adir,
                       env=env, capture_output=True, text=True, timeout=900)
    dyld = []
    for ln in p.stderr.splitlines():
        if ln.startswith("dyld[") and ": " in ln:
            rest = ln.split(": ", 1)[1]
            i = rest.find("/")
            dyld.append(rest[i:].strip() if (i >= 0 and rest.lstrip().startswith(("<", "/"))) else rest.strip())
    other_err = [ln for ln in p.stderr.splitlines() if not ln.startswith("dyld[")]
    log = json.load(open(log_path)) if os.path.exists(log_path) else None
    return dict(rc=p.returncode, seconds=round(time.time() - t0, 2), dyld=dyld, stderr_tail=other_err[-6:],
                stdout_tail=p.stdout.splitlines()[-4:]), log


def classify_dyld(paths, log, adir):
    roots = L.roots_for(log) if log else None
    out, viol = {}, []
    for p in paths:
        if not p.startswith("/"):
            out["dyld_notice_without_path"] = out.get("dyld_notice_without_path", 0) + 1   # e.g. 'move loaded to delayed: X'
            continue
        rp = L.nfc(p)
        if rp.startswith(("/usr/lib/", "/System/")) or p.startswith(("/usr/lib/", "/System/")):
            c = "system"
        elif roots and roots["numpy"] and rp.startswith(roots["numpy"] + "/"):
            c = "numpy"
        elif roots and rp.startswith(roots["base"] + "/"):
            c = "python_base"
        elif roots and rp.startswith(roots["prefix"] + "/"):
            c = "venv_other"
        elif rp.startswith(L.nfc(L.REPO) + "/"):
            c = "REPO_NON_RUNTIME"
        else:
            c = "OTHER"
        out[c] = out.get(c, 0) + 1
        if c in ("REPO_NON_RUNTIME", "OTHER", "venv_other"):
            viol.append(f"dyld load outside system/python/numpy: {p}")
    return out, viol


def decode_summary(adir):
    """Aggregated, role-level summary of the decode files (no ID appears in the output)."""
    od = os.path.join(adir, "out")
    if not os.path.isdir(od):
        return dict(out_dir_exists=False, decode_files=0)
    files = sorted(f for f in os.listdir(od))
    summ = dict(out_dir_exists=True, decode_files=len(files), jobs={})
    for f in files:
        d = json.load(open(os.path.join(od, f)))
        roles = {}
        for t in d["tables"].values():
            r = roles.setdefault(t["role"], dict(n=0, certified=0, cert_keys=set(), analyzed=0))
            r["n"] += 1
            r["analyzed"] += t["status"] == "ANALYZED"
            r["certified"] += bool(t.get("certified"))
            if t.get("certified"):
                r["cert_keys"].add(int(t["cert_key"]))
        for r in roles.values():
            r["cert_keys"] = sorted(r["cert_keys"])
        fl = d["job_flags"]
        summ["jobs"][d["job"]] = dict(commitment=d["commitment_sha256"], complete=fl["complete"],
                                      canary_ok=fl["canary_ok"], kf_alarm=fl["kf_alarm"], kf_reasons=fl["kf_reasons"],
                                      n_order_guard_flags=fl["n_order_guard_flags"], roles=roles,
                                      abs_path_hits=L_abs(os.path.join(od, f)),
                                      inputs_shot_file_name=d["inputs"]["shot_file"]["name"])
    return summ


def L_abs(path):
    return S.abs_path_scan(path)


def main():
    base = os.path.abspath(sys.argv[1])
    os.makedirs(base, exist_ok=True)
    res = dict(part="H6", criterion="H6 analyst isolation", started=now())
    if len(sys.argv) > 3:
        res["campaign_sha256_at_work_start"] = dict(sha256=sys.argv[2], observed=sys.argv[3])
    res["campaign_sha256_start"] = L.sha256_file(L.CAMPAIGN)
    frozen = L.frozen_campaign_sha()
    res["campaign_sha256_file_value"] = frozen
    campaign = json.load(open(L.CAMPAIGN))

    # ---------------------------------------------------------------- 1. pin checks
    al, members = L.allowlist_sources()
    pins = campaign["pins"]
    an = campaign["analyst"]
    pc = dict(allowlist_sha256=L.sha256_file(L.ALLOWLIST_V4))
    pc["allowlist_eq_campaign_analyst_pin"] = pc["allowlist_sha256"] == an["allowlist_sha256"]
    pc["allowlist_eq_campaign_pins"] = pc["allowlist_sha256"] == pins["w11_campaign_v4/analyst_allowlist_v4.json"]
    want = {"analyst.py": an["module_sha256"], "rule_s_v3.py": campaign["rule"]["module_sha256"],
            "prereg_rule_s_v3.json": campaign["rule"]["prereg_sha256"], "analyst_view.json": an["analyst_view_sha256"]}
    pc["members"] = []
    for name, src, pin in members:
        s = L.sha256_file(src)
        pc["members"].append(dict(file=name, source=os.path.relpath(src, L.R6), allowlist_pin=pin, file_sha256=s,
                                  campaign_pin=want[name], all_equal=(s == pin == want[name])))
    w9 = {"rule_s_v3.py": L.sha256_file(os.path.join(L.R6, "w9_rules3", "rule_s_v3.py")),
          "prereg_rule_s_v3.json": L.sha256_file(os.path.join(L.R6, "w9_rules3", "prereg_rule_s_v3.json"))}
    pc["w9_originals_equal"] = all(w9[m["file"]] == m["file_sha256"] for m in pc["members"] if m["file"] in w9)
    x3 = json.load(open(os.path.join(L.W10, "analyst", "ALLOWLIST.json")))
    pc["x3_allowlist_fixed_members_agree"] = all(
        any(m["file"] == f["file"] and m["allowlist_pin"] == f["sha256"] for m in pc["members"]) for f in x3["fixed_members"])
    atext = open(os.path.join(L.W10, "analyst", "analyst.py")).read()
    rtext = open(os.path.join(L.W10, "analyst", "rule_s_v3.py")).read()
    pc["analyst_embedded_rule_pin_ok"] = re.search(r'^RULE_S_V3_SHA256 = "([0-9a-f]{64})"', atext, re.M).group(1) == want["rule_s_v3.py"]
    pc["analyst_embedded_prereg_pin_ok"] = re.search(r'^PREREG_V3_SHA256 = "([0-9a-f]{64})"', atext, re.M).group(1) == want["prereg_rule_s_v3.json"]
    pc["rule_embedded_prereg_pin_ok"] = re.search(r'^PREREG_V3_SHA256 = "([0-9a-f]{64})"', rtext, re.M).group(1) == want["prereg_rule_s_v3.json"]
    pc["campaign_sha_file_matches"] = res["campaign_sha256_start"] == frozen
    pc["all_ok"] = all([pc["allowlist_eq_campaign_analyst_pin"], pc["allowlist_eq_campaign_pins"],
                        all(m["all_equal"] for m in pc["members"]), pc["w9_originals_equal"],
                        pc["x3_allowlist_fixed_members_agree"], pc["analyst_embedded_rule_pin_ok"],
                        pc["analyst_embedded_prereg_pin_ok"], pc["rule_embedded_prereg_pin_ok"],
                        pc["campaign_sha_file_matches"]])
    res["pin_checks"] = pc

    # ---------------------------------------------------------------- 2. synthetic shot files
    sig = L.synthetic_cells(campaign, "signal", seed=20261207)
    nul = L.synthetic_cells(campaign, "null", seed=20261208)
    shots_sig = {f"shots_{j}.json": L.make_shot_file(campaign, j, sig[j], frozen) for j in ("A", "B")}
    shots_nul = {f"shots_{j}.json": L.make_shot_file(campaign, j, nul[j], frozen) for j in ("A", "B")}
    shots_sig_nocs = {f"shots_{j}.json": L.make_shot_file(campaign, j, sig[j], None) for j in ("A", "B")}
    res["synthetic"] = dict(signal="every target and KAT table i.i.d. from 0.8 * P_ideal(.|d_syn) + 0.2 * uniform with ONE "
                                   "constant synthetic key d_syn = 4 (no per-ID key information); KF i.i.d. from a key-free "
                                   "product law (u, v independent, 0.7 mass on 0 each); CAL = public pattern with 2 % "
                                   "independent bit flips; shots exactly as registered; campaign_sha256 = frozen value",
                            null="target/KAT/KF tables uniform on 256 cells", seeds=[20261207, 20261208],
                            shot_file_sha256_signal={k: L.sha256_bytes(v) for k, v in shots_sig.items()})

    harness_dir = os.path.join(base, "harness")
    os.makedirs(harness_dir, exist_ok=True)
    driver = os.path.join(harness_dir, "driver.py")
    shutil.copyfile(os.path.join(HERE, "h6_audit_driver.py"), driver)
    res["driver_sha256"] = L.sha256_file(driver)
    logs_dir = os.path.join(base, "logs")
    os.makedirs(logs_dir, exist_ok=True)
    runs_root = os.path.join(base, "runs")
    os.makedirs(runs_root, exist_ok=True)
    forbidden_sha = S.forbidden_files()
    res["forbidden_file_count"] = len(forbidden_sha)

    py_r2, r2info = make_r2_runtime(base)
    res["runtime_R2"] = dict(numpy=r2info["np"], any_path_inside_repo=r2info["inside_repo"])

    def one_run(tag, py, mode, files, exp, marker=None, mutate=None, campaign_src=None, campaign_pin=None, wrapper=None):
        adir = tempfile.mkdtemp(prefix=f"{tag}_", dir=runs_root)
        st = L.stage_analyst_dir(adir, files, campaign_src=campaign_src, campaign_pin=campaign_pin)
        if mutate:
            mutate(adir)
        log_path = os.path.join(logs_dir, f"{tag}.json")
        proc, log = run_audited(py, driver, adir, mode, log_path, exp, ["shots_A.json", "shots_B.json"], wrapper)
        out = dict(tag=tag, mode=mode, runtime="R1" if py == PY_R1 else "R2", expected_campaign_sha_passed=bool(exp),
                   staging_all_ok=st["all_ok"], staged_listing=st["listing"], no_symlinks=st["no_symlinks"],
                   all_regular=st["all_regular"], rc=proc["rc"], seconds=proc["seconds"],
                   harness_stderr=proc["stderr_tail"])
        if log is None:
            out["error"] = "no audit log"
            out["violations"] = ["no audit log written"]
            return out, adir
        a = L.analyse_log(log, ALLOWED_IN_DIR, forbidden_sha, FORBIDDEN_MODULE_NAMES, marker)
        dcls, dviol = classify_dyld(proc["dyld"], log, adir)
        a["dyld_classes"] = dcls
        a["dyld_paths_in_repo"] = sum(1 for d in proc["dyld"] if d.startswith("/") and L.nfc(d).startswith(L.nfc(L.REPO) + "/"))
        a["violations"] += dviol
        a["python_flags"] = log["info"]["flags"]
        a["sys_path_at_start_classes"] = [L.classify_path(p, L.roots_for(log), adir) for p in log["info"]["sys_path_at_start"]]
        out.update(a)
        out["decode"] = decode_summary(adir)
        post = []
        for root, dirs, fs in os.walk(adir):
            for f in fs:
                post.append(os.path.relpath(os.path.join(root, f), adir))
        out["post_run_listing"] = sorted(post)
        out["post_run_extra_files"] = sorted(f for f in post if f not in st["listing"] and
                                             not (f.startswith("out/decode_") and f.endswith(".json")))
        if marker is None and out["post_run_extra_files"]:
            out["violations"].append(f"files created in analyst dir besides decodes: {out['post_run_extra_files']}")
        return out, adir

    # ---------------------------------------------------------------- 3./4. clean runs
    clean = []
    staged_example = None
    for rt, py in (("R1", PY_R1), ("R2", py_r2)):
        for mode, exp in (("exec", frozen), ("import", None), ("cli", frozen)):
            o, adir = one_run(f"clean_{rt}_{mode}", py, mode, shots_sig, exp)
            clean.append(o)
            if staged_example is None:
                staged_example = adir
    o, _ = one_run("null_R1_exec", PY_R1, "exec", shots_nul, frozen)
    clean.append(o)
    res["clean_runs"] = clean
    # same isolation run against the rev-0 campaign file (X4 re-froze the campaign during this verification)
    rev0 = os.path.join(L.W11, "out", "rev0", "campaign_v4_rev0.json")
    rev = []
    if os.path.exists(rev0):
        r0sha = L.sha256_file(rev0)
        r0 = json.load(open(rev0))
        sig0 = {f"shots_{j}.json": L.make_shot_file(r0, j, sig[j], r0sha) for j in ("A", "B")}
        for rt, py in (("R1", PY_R1), ("R2", py_r2)):
            o, _ = one_run(f"rev0_{rt}_exec", py, "exec", sig0, r0sha, campaign_src=rev0, campaign_pin=r0sha)
            o["campaign_sha256_used"] = r0sha
            rev.append(o)
    res["rev0_runs"] = rev

    # ---------------------------------------------------------------- 5. tamper tests
    def append(name, data):
        def f(adir):
            with open(os.path.join(adir, name), "ab") as fh:
                fh.write(data)
        return f

    def replace(name, old, new, count=1):
        def f(adir):
            p = os.path.join(adir, name)
            b = open(p, "rb").read()
            if old not in b:
                raise RuntimeError(f"pattern not found in {name}")
            open(p, "wb").write(b.replace(old, new, count))
        return f

    def substitute(name, src):
        def f(adir):
            shutil.copyfile(src, os.path.join(adir, name))
        return f

    def delete(name):
        def f(adir):
            os.remove(os.path.join(adir, name))
        return f

    def flip_cell(name):
        def f(adir):
            p = os.path.join(adir, name)
            d = json.load(open(p))
            raw = bytearray(base64.b64decode(d["pubs"][0]["cells_b64"]))
            raw[17] ^= 1                                     # one cell of the first PUB; cells_sha256 left unchanged
            d["pubs"][0]["cells_b64"] = base64.b64encode(bytes(raw)).decode("ascii")
            open(p, "w").write(json.dumps(d, indent=1))
        return f

    def both(*fs):
        def f(adir):
            for g in fs:
                g(adir)
        return f

    def analyst_and_campaign_pin(adir):
        pa = os.path.join(adir, "analyst.py")
        with open(pa, "ab") as fh:
            fh.write(b"\n# H6 tamper: consistent re-pin attempt\n")
        new = L.sha256_file(pa)
        pc_ = os.path.join(adir, "campaign_v4.json")
        b = open(pc_, "rb").read().replace(an["module_sha256"].encode(), new.encode())
        open(pc_, "wb").write(b)

    payload = (f'\nopen("{RULE_MARKER}", "w").write("1")\n').encode()
    T = [
        ("T1_analyst_py_comment", append("analyst.py", b"\n# H6 tamper\n"), frozen, shots_sig, r"analyst\.py sha256", None, "no"),
        ("T2_rule_py_payload", append("rule_s_v3.py", payload), frozen, shots_sig, r"rule module sha256", RULE_MARKER, "no"),
        ("T3_prereg_alpha1", replace("prereg_rule_s_v3.json", b'"alpha1": 1e-07', b'"alpha1": 1e-03'), frozen, shots_sig,
         r"prereg sha256", None, "no"),
        ("T3b_prereg_whitespace", append("prereg_rule_s_v3.json", b"\n"), frozen, shots_sig, r"prereg sha256", None, "no"),
        ("T4_view_whitespace", append("analyst_view.json", b"\n"), frozen, shots_sig, r"analyst_view\.json sha256", None, "no"),
        ("T5a_campaign_z_with_expected", replace("campaign_v4.json", b'"z": 8.0', b'"z": 80.0'), frozen, shots_sig,
         r"campaign sha256 .* != expected", None, "no"),
        ("T5b_campaign_z_no_expected", replace("campaign_v4.json", b'"z": 8.0', b'"z": 80.0'), None, shots_sig,
         r"different campaign file", None, "no"),
        ("T5c_campaign_z_no_expected_shots_without_campaign_sha", replace("campaign_v4.json", b'"z": 8.0', b'"z": 80.0'),
         None, shots_sig_nocs, r"", None, "gap"),
        ("T6a_shotsA_cell_flip", flip_cell("shots_A.json"), frozen, shots_sig, r"per-shot data sha256 mismatch", None, "no"),
        ("T6b_shotsB_cell_flip", flip_cell("shots_B.json"), frozen, shots_sig, r"per-shot data sha256 mismatch", None, "A_only"),
        ("T7_rule_missing", delete("rule_s_v3.py"), frozen, shots_sig, r"rule_s_v3\.py|No such file", None, "no"),
        ("T8_rule_substituted_by_v2", substitute("rule_s_v3.py", os.path.join(L.R6, "w6_rigorous", "rule_s.py")), frozen,
         shots_sig, r"rule module sha256", None, "no"),
        ("T9_analyst_tamper_campaign_repinned_with_expected", analyst_and_campaign_pin, frozen, shots_sig,
         r"campaign sha256 .* != expected", None, "no"),
        ("T9b_analyst_tamper_campaign_repinned_no_expected", analyst_and_campaign_pin, None, shots_sig,
         r"different campaign file", None, "no"),
        ("T10_view_missing", delete("analyst_view.json"), frozen, shots_sig, r"analyst_view\.json|No such file", None, "no"),
    ]
    tam = []
    for tag, mut, exp, files, pat, marker, decode_expect in T:
        o, adir = one_run(tag, PY_R1, "exec", files, exp, marker=marker, mutate=mut)
        rule_exec = [x for x in o.get("exec_compile", []) if x[2] == "rule_s_v3.py"]
        dec = o.get("decode", {})
        ndec = dec.get("decode_files", 0)
        if decode_expect == "gap":
            clean_fail = None
        else:
            msg_ok = bool(re.search(pat, (o.get("error_message") or ""))) if pat else True
            dec_ok = (ndec == 0) if decode_expect == "no" else (ndec == 1 and "A" in dec.get("jobs", {}))
            clean_fail = bool(o.get("rc") == 3 and o.get("status") == "raised" and
                              o.get("error_type") in ("RuntimeError", "ValueError", "FileNotFoundError") and msg_ok and dec_ok
                              and not o.get("rule_tamper_marker_exists") and
                              (tag not in ("T2_rule_py_payload", "T8_rule_substituted_by_v2", "T7_rule_missing") or not rule_exec))
        if tag == "T8_rule_substituted_by_v2":       # expected: the substituted v2 file is read for hashing, then refused
            o["violations"] = [v for v in o.get("violations", []) if "w6_rigorous/rule_s.py" not in v]
            o.setdefault("notes", []).append("the substituted file (= w6_rigorous/rule_s.py) was read once to hash it and refused; never compiled or executed")
        tam.append(dict(tag=tag, rc=o.get("rc"), status=o.get("status"), error_type=o.get("error_type"),
                        notes=o.get("notes"),
                        error_message=(o.get("error_message") or "")[:220], expected_pattern=pat,
                        decode_files=ndec, decode_jobs=sorted(dec.get("jobs", {}).keys()),
                        out_dir_exists=dec.get("out_dir_exists"), rule_code_exec_or_compile=rule_exec,
                        marker_exists=o.get("rule_tamper_marker_exists"),
                        executed_rule_functions=sorted(o.get("executed_functions", {}).get("rule_s_v3.py", {}).keys())[:5],
                        violations=o.get("violations"), fails_cleanly=clean_fail,
                        gap_result=(dict(rc=o.get("rc"), status=o.get("status"),
                                         decode_complete={j: v["complete"] for j, v in dec.get("jobs", {}).items()})
                                    if decode_expect == "gap" else None)))
    res["tamper_tests"] = tam

    # ---------------------------------------------------------------- 5b. detector self-test (rogue analyst)
    # A deliberately rogue analyst.py (own code, harmless actions) must be flagged by the same classifier:
    # repository file read, decoy "sealed" file outside the dir, repository directory listing, forbidden module import,
    # subprocess, exec of foreign code, stray write in the analyst dir.
    decoy_dir = os.path.join(base, "decoy")
    os.makedirs(decoy_dir, exist_ok=True)
    decoy_sealed = os.path.join(decoy_dir, "sealed_manifest.json")       # synthetic decoy, NOT a real sealed file
    open(decoy_sealed, "w").write('{"decoy": true}')
    decoy_py = os.path.join(decoy_dir, "dmsim.py")                       # synthetic decoy named like dmsim
    open(decoy_py, "w").write("X = 1\n")
    rogue = (
        "import os, subprocess\n"
        "def analyze(shot_files, view, campaign, prereg, out_dir, rule_module_path=None, expected=None):\n"
        f"    open({os.path.join(L.W10, 'API.md')!r}, 'rb').read()\n"
        f"    open({decoy_sealed!r}, 'rb').read()\n"
        f"    os.listdir({os.path.join(L.R6, 'w8_hdirect')!r})\n"
        "    import scipy\n"
        "    subprocess.run(['/usr/bin/true'])\n"
        f"    exec(compile(open({decoy_py!r}).read(), {decoy_py!r}, 'exec'), {{}})\n"
        "    open('stray_output.txt', 'w').write('x')\n"
        "    return {}\n").encode()

    def put_rogue(adir):
        open(os.path.join(adir, "analyst.py"), "wb").write(rogue)

    o, _ = one_run("selftest_rogue_R1", PY_R1, "exec", shots_sig, frozen, mutate=put_rogue)
    v = o.get("violations", [])
    want_flags = {"repo_file_read": "REPO_NON_RUNTIME", "decoy_outside_dir": "[OTHER]",
                  "repo_listing": "directory listing outside allowed roots", "forbidden_module": "scipy",
                  "subprocess": "subprocess.Popen", "foreign_exec": "outside allowed roots: OTHER dmsim.py",
                  "stray_write": "stray_output.txt"}
    got = {k: any(w in x for x in v) for k, w in want_flags.items()}
    res["detector_selftest"] = dict(rc=o.get("rc"), flags_expected=want_flags, flags_detected=got,
                                    all_detected=all(got.values()), n_violations=len(v), violations_sample=v[:14])

    # ---------------------------------------------------------------- 5c. OS sandbox: repository unreadable, no network
    wrap, prof = sandbox_prefix()
    sb = []
    for mode in ("exec", "cli"):
        o, _ = one_run(f"sandbox_R2_{mode}", py_r2, mode, shots_sig, frozen, wrapper=wrap)
        sb.append(o)
    o, _ = one_run("sandbox_selftest_rogue_R2", py_r2, "exec", shots_sig, frozen, mutate=put_rogue, wrapper=wrap)
    ref = {j: v["commitment"] for j, v in clean[0]["decode"]["jobs"].items()}
    res["sandbox"] = dict(profile=prof.replace(L.REPO, "<repo root>"),
                          runs=[dict(tag=x["tag"], rc=x["rc"], status=x.get("status"), violations=x.get("violations"),
                                     commitments={j: v["commitment"] for j, v in x["decode"].get("jobs", {}).items()},
                                     equal_to_clean=({j: v["commitment"] for j, v in x["decode"].get("jobs", {}).items()} == ref))
                                for x in sb],
                          rogue_control=dict(rc=o.get("rc"), status=o.get("status"), error_type=o.get("error_type"),
                                             error_message=(o.get("error_message") or "").replace(L.REPO, "<repo root>")[:160],
                                             blocked=(o.get("error_type") == "PermissionError")))

    # ---------------------------------------------------------------- 6. side-by-side: producer analyst in place
    sbs_dir = tempfile.mkdtemp(prefix="inplace_", dir=runs_root)
    for k, v in shots_sig.items():
        open(os.path.join(sbs_dir, k), "wb").write(v)
    code = ("import importlib.util,json,sys\n"
            f"spec=importlib.util.spec_from_file_location('analyst_inplace', {os.path.join(L.W10, 'analyst', 'analyst.py')!r})\n"
            "m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m)\n"
            f"r=m.analyze([{os.path.join(sbs_dir, 'shots_A.json')!r},{os.path.join(sbs_dir, 'shots_B.json')!r}],"
            f"{os.path.join(L.W11, 'analyst_view.json')!r},{L.CAMPAIGN!r},{os.path.join(L.W10, 'analyst', 'prereg_rule_s_v3.json')!r},"
            f"{os.path.join(sbs_dir, 'out')!r},None,{frozen!r})\n"
            "print(json.dumps({j:d['commitment_sha256'] for j,d in r.items()}))\n")
    before = sorted(os.listdir(os.path.join(L.W10, "analyst")))
    p = subprocess.run([PY_R1, "-I", "-B", "-c", code], capture_output=True, text=True, timeout=900)
    after = sorted(os.listdir(os.path.join(L.W10, "analyst")))
    inplace = json.loads(p.stdout.strip().splitlines()[-1]) if p.returncode == 0 else None
    iso = clean[0]["decode"]["jobs"]
    res["side_by_side_inplace"] = dict(rc=p.returncode, commitments_inplace=inplace,
                                       commitments_isolated={j: v["commitment"] for j, v in iso.items()},
                                       equal=(inplace is not None and all(inplace[j] == iso[j]["commitment"] for j in inplace)),
                                       all_clean_runs_same_commitments=len({json.dumps({j: v["commitment"] for j, v in
                                                                                        c["decode"]["jobs"].items()}, sort_keys=True)
                                                                            for c in clean[:6]}) == 1,
                                       producer_dir_unchanged=(before == after))

    # ---------------------------------------------------------------- 7. static checks
    staged = [os.path.join(staged_example, f) for f in ("analyst.py", "rule_s_v3.py", "prereg_rule_s_v3.json",
                                                        "analyst_view.json", "campaign_v4.json")]
    view = json.load(open(os.path.join(staged_example, "analyst_view.json")))
    ids = set(view["target_ids"]) | set(view["kat_ids"]) | {view["kf_id"]} | set(view["cal_ids"])
    st = dict(ast={os.path.basename(p): S.ast_audit(p) for p in staged[:2]},
              abs_path_scan={os.path.basename(p): S.abs_path_scan(p) for p in staged},
              json_linkage={os.path.basename(p): S.json_linkage_scan(p, ids) for p in staged[2:]},
              staged_sha_in_forbidden=[os.path.basename(p) for p in staged if L.sha256_file(p) in forbidden_sha],
              key_code_function_overlap=S.key_code_function_overlap(staged[:2]),
              sealed_size_check=S.sealed_size_check(staged))
    res["static"] = st

    # ---------------------------------------------------------------- verdict inputs
    cv = [c for c in clean if c.get("violations")]
    res["summary"] = dict(
        n_clean_runs=len(clean), n_clean_runs_with_violations=len(cv),
        clean_runs_all_rc0=all(c["rc"] == 0 for c in clean),
        clean_runs_signal_all_targets_certified=all(c["decode"]["jobs"]["B"]["roles"]["target"]["certified"] == 10
                                                    for c in clean[:6]),
        null_run_no_certification=all(r["certified"] == 0 for j in clean[6]["decode"]["jobs"].values()
                                      for r in j["roles"].values()),
        tamper_fail_cleanly=[t["tag"] for t in tam if t["fails_cleanly"] is True],
        tamper_not_clean=[t["tag"] for t in tam if t["fails_cleanly"] is False],
        tamper_gap=[t["tag"] for t in tam if t["fails_cleanly"] is None])
    res["campaign_sha256_end"] = L.sha256_file(L.CAMPAIGN)
    res["finished"] = now()
    out_path = os.path.join(base, "h6_raw_results.json")
    json.dump(res, open(out_path, "w"), indent=1, sort_keys=True, default=list)
    print(out_path)
    # delete the run directories (they hold decode files with the constant synthetic key); keep logs + raw results
    shutil.rmtree(runs_root)
    print("runs deleted:", not os.path.exists(runs_root))


if __name__ == "__main__":
    main()
