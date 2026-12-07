"""run_analyst.py -- PRE-RUN allow-list check + staged execution of the pinned blind analyst (w12, item 5).

Closes H6 remark 2 (the analyst's own sha256 check runs inside the code it checks) and H6 remark 1 / issue (1)
(campaign sha256 optional in analyze()).  This script is run by the OPERATOR (not by the analyst code) and hashes
every file BEFORE anything in the analyst directory is executed:

  1. expected campaign sha256: MANDATORY (--campaign-sha256 HEX or --campaign-sha256-file PATH);
  2. the analyst directory must contain regular files only (no symlink, no sub-directory, no hidden file) and
     exactly the allow-listed members: the fixed members of the allow-list (analyst.py, rule_s_v3.py, the prereg,
     analyst_view.json), the campaign file, and shots_<job>.json for registered jobs; anything else is refused
     (e.g. a planted json.py / numpy.py);
  3. allow-list sha256 = campaign.analyst.allowlist_sha256; every fixed member = its allow-list sha256 = its
     registration pin (analyst.module_sha256, rule.module_sha256, rule.prereg_sha256, analyst.analyst_view_sha256);
     the campaign file = the expected sha256; every shot file = the operator manifest sha256, belongs to this
     campaign and job, has verified circuit metadata ids and the registered PUB order;
  4. the verified BYTES are written into a fresh private staging directory and only those bytes are executed
     (python -I -B, standard library + numpy, a minimal environment); the driver re-hashes the analyst module before
     it executes it and records every file opened (audit hook); opened files outside the staging directory, the
     interpreter's prefixes and numpy are refused;
  5. after the run: staged inputs unchanged, every decode's input hashes = the verified hashes, every commitment
     recomputes; only then are decode_<job>.json, commitments.json (to publish BEFORE the referee opens the sealed
     map) and preflight_record.json written to --out (all jobs or none).
--check-only stops after step 3 (e.g. to check the frozen package before any data exist).

Run: /Users/topamini/code/양자연구/.venv/bin/python -I -B run_analyst.py --analyst-dir DIR --allowlist ALLOW.json
       --campaign-sha256-file campaign_v4.sha256 --manifest operator_manifest.json --out OUT
Nothing here submits anything to IBM or needs credentials.
"""
from __future__ import annotations

import datetime
import importlib.util
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import sysconfig
import tempfile

_HERE = os.path.dirname(os.path.abspath(__file__))
_TOOLS = os.path.dirname(_HERE)


def _common(name):
    key = f"w12_common_{name}"
    mod = sys.modules.get(key)
    if mod is None:
        spec = importlib.util.spec_from_file_location(key, os.path.join(_TOOLS, "common", f"{name}.py"))
        mod = importlib.util.module_from_spec(spec)
        sys.modules[key] = mod
        spec.loader.exec_module(mod)
    return mod


P = _common("pinning")
CM = _common("commitment")
PinError = P.PinError
SHOT_FORMAT = "r6-campaign-v4-shots/1"
MANIFEST_FORMAT = "r6-campaign-v4-operator-manifest/1"
COMMITMENTS_FORMAT = "r6-campaign-v4-commitments/1"
PREFLIGHT_FORMAT = "r6-campaign-v4-preflight/1"
SHOT_NAME = re.compile(r"shots_([A-Za-z0-9]+)\.json")


class PreflightRefused(RuntimeError):
    def __init__(self, problems):
        self.problems = sorted(set(problems))
        super().__init__("preflight refused: " + ", ".join(self.problems))


DRIVER = r'''
import hashlib, json, os, sys, types
A = json.loads(sys.argv[1])
opened = []
def _hook(ev, args):
    if ev == "open":
        try:
            opened.append([str(args[0]), str(args[1])])
        except Exception:
            pass
sys.addaudithook(_hook)
with open(A["analyst"], "rb") as fh:
    raw = fh.read()
if hashlib.sha256(raw).hexdigest() != A["analyst_sha256"]:
    print(json.dumps({"ok": False, "error": "STAGED_ANALYST_CHANGED"}))
    sys.exit(3)
mod = types.ModuleType("analyst_pinned")
mod.__file__ = A["analyst"]
exec(compile(raw, A["analyst"], "exec"), mod.__dict__)
res = mod.analyze(A["shots"], A["view"], A["campaign"], A["prereg"], A["out"], rule_module_path=A["rule"],
                  expected_campaign_sha256=A["campaign_sha256"])
import numpy
print(json.dumps({"ok": True, "commitments": {j: d["commitment_sha256"] for j, d in res.items()},
                  "opened": opened, "numpy_dir": os.path.dirname(numpy.__file__), "numpy_version": numpy.__version__,
                  "prefixes": [sys.prefix, sys.base_prefix, sys.exec_prefix], "python": sys.version.split()[0]}))
'''


def _now():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _read_dir(d):
    """{name: bytes} of a flat directory of regular files; anything else is a problem."""
    files, prob = {}, []
    for e in sorted(os.scandir(d), key=lambda e: e.name):
        if e.name.startswith("."):
            prob.append("HIDDEN_FILE_IN_ANALYST_DIR")
            continue
        st = os.lstat(e.path)
        if stat.S_ISLNK(st.st_mode):
            prob.append("SYMLINK_IN_ANALYST_DIR")
            continue
        if not stat.S_ISREG(st.st_mode):
            prob.append("NON_REGULAR_ENTRY_IN_ANALYST_DIR")
            continue
        with open(e.path, "rb") as fh:
            files[e.name] = fh.read()
    return files, prob


def check(analyst_dir, allowlist_path, expected_campaign_sha256, manifest_path=None, require_shots=True):
    """Steps 1-3.  Returns the verified plan (bytes in memory) or raises PreflightRefused / PinError."""
    exp = P.parse_sha256(expected_campaign_sha256)
    files, prob = _read_dir(analyst_dir)
    al_raw = P.read_bytes(allowlist_path)
    al_sha = P.sha256_bytes(al_raw)
    al = json.loads(al_raw.decode("utf-8"))
    camp_name = "campaign_v4.json"
    for m in al.get("per_campaign_members", []):
        f = str(m.get("file", ""))
        if "campaign" in f and f.endswith(".json") and not SHOT_NAME.fullmatch(f):
            camp_name = f
    if camp_name not in files:
        raise PreflightRefused(prob + ["CAMPAIGN_FILE_MISSING"])
    if P.sha256_bytes(files[camp_name]) != exp:
        raise PreflightRefused(prob + ["CAMPAIGN_SHA256_MISMATCH"])
    campaign = json.loads(files[camp_name].decode("utf-8"))
    an, rule = campaign.get("analyst", {}), campaign.get("rule", {})
    if al_sha != an.get("allowlist_sha256"):
        prob.append("ALLOWLIST_SHA256_NOT_REGISTERED")
    roles = {an.get("module_file", "analyst.py"): ("analyst", an.get("module_sha256")),
             rule.get("module_file", "rule_s_v3.py"): ("rule", rule.get("module_sha256")),
             rule.get("prereg_file", "prereg_rule_s_v3.json"): ("prereg", rule.get("prereg_sha256")),
             an.get("analyst_view_file", "analyst_view.json"): ("view", an.get("analyst_view_sha256"))}
    fixed = {str(m["file"]): str(m["sha256"]) for m in al.get("fixed_members", [])}
    package = {}
    for name, (role, pin) in roles.items():
        if name not in files:
            prob.append(f"PACKAGE_FILE_MISSING:{role}")
            continue
        sha = P.sha256_bytes(files[name])
        if not pin or sha != pin:
            prob.append(f"PACKAGE_SHA256_NOT_REGISTERED:{role}")
        if name in fixed and fixed[name] != sha:
            prob.append(f"PACKAGE_SHA256_NOT_ALLOWLISTED:{role}")
        package[role] = sha
    for name, sha in fixed.items():
        if name not in roles and (name not in files or P.sha256_bytes(files[name]) != sha):
            prob.append("FIXED_MEMBER_MISSING_OR_CHANGED")
    jobs = {j["name"]: j for j in campaign["jobs"]}
    shots, man = {}, None
    shot_names = [n for n in files if SHOT_NAME.fullmatch(n)]
    if shot_names:
        if manifest_path is None:
            raise PreflightRefused(prob + ["OPERATOR_MANIFEST_REQUIRED_FOR_SHOT_FILES"])
        man = json.loads(P.read_bytes(manifest_path).decode("utf-8"))
        if man.get("format") != MANIFEST_FORMAT or man.get("campaign_sha256") != exp:
            prob.append("MANIFEST_FORMAT_OR_CAMPAIGN")
    for name in shot_names:
        job = SHOT_NAME.fullmatch(name).group(1)
        raw = files[name]
        sha = P.sha256_bytes(raw)
        rec = ((man or {}).get("jobs") or {}).get(job)
        if job not in jobs:
            prob.append("SHOT_FILE_FOR_UNREGISTERED_JOB")
            continue
        if rec is None or rec.get("shot_file") != name or rec.get("shot_file_sha256") != sha:
            prob.append(f"SHOT_FILE_NOT_IN_OPERATOR_MANIFEST:{job}")
        try:
            sf = json.loads(raw.decode("utf-8"))
        except ValueError:
            prob.append(f"SHOT_FILE_NOT_JSON:{job}")
            continue
        if sf.get("format") != SHOT_FORMAT or sf.get("job") != job:
            prob.append(f"SHOT_FILE_FORMAT_OR_JOB:{job}")
        if sf.get("campaign_sha256") != exp:
            prob.append(f"SHOT_FILE_CAMPAIGN_SHA256:{job}")
        if not sf.get("pubs") or not all(p.get("metadata_id_checked") is True for p in sf["pubs"]):
            prob.append(f"SHOT_FILE_METADATA_ID_NOT_VERIFIED:{job}")
        if [str(p.get("id")) for p in sf.get("pubs", [])] != [str(p["id"]) for p in jobs[job]["pubs"]]:
            prob.append(f"SHOT_FILE_PUB_ORDER_NOT_REGISTERED:{job}")
        shots[job] = dict(name=name, sha256=sha)
    allowed = set(roles) | set(fixed) | {camp_name} | set(shot_names)
    if set(files) - allowed:
        prob.append("FILE_NOT_ON_ALLOWLIST")
    if require_shots and not shots:
        prob.append("NO_SHOT_FILE")
    if prob:
        raise PreflightRefused(prob)
    order = [n for n in jobs if n in shots]
    return dict(files=files, campaign_name=camp_name, campaign_sha256=exp, allowlist_sha256=al_sha, package=package,
                roles={role: name for name, (role, _) in roles.items()}, shots=shots, job_order=order)


def _allowed_roots(stage, info):
    roots = [stage] + list(info.get("prefixes", [])) + [info.get("numpy_dir", "")]
    for k in ("stdlib", "platstdlib", "purelib", "platlib"):
        roots.append(sysconfig.get_paths().get(k, ""))
    roots = [os.path.realpath(r) for r in roots if r]
    return roots


def _outside(path, roots):
    if path.isdigit() or path.startswith("/dev/"):
        return False
    rp = os.path.realpath(path)
    return not any(rp == r or rp.startswith(r + os.sep) for r in roots)


def run(analyst_dir, allowlist_path, expected_campaign_sha256, manifest_path, out_dir, timeout_s=900,
        python=None):
    """Steps 1-5.  Returns the preflight record; writes decodes, commitments.json, preflight_record.json to out_dir
    only if every check passed (all jobs or none)."""
    plan = check(analyst_dir, allowlist_path, expected_campaign_sha256, manifest_path, require_shots=True)
    for j in plan["job_order"]:
        if os.path.exists(os.path.join(out_dir, f"decode_{j}.json")):
            raise PreflightRefused([f"OUTPUT_EXISTS:{j}"])
    root = tempfile.mkdtemp(prefix="w12_analyst_stage_")
    os.chmod(root, 0o700)
    stage, sout = os.path.join(root, "in"), os.path.join(root, "out")
    os.mkdir(stage, 0o700)
    os.mkdir(sout, 0o700)
    try:
        for name, raw in plan["files"].items():
            fd = os.open(os.path.join(stage, name), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o400)
            with os.fdopen(fd, "wb") as fh:
                fh.write(raw)
        R = plan["roles"]
        args = dict(analyst=os.path.join(stage, R["analyst"]), analyst_sha256=plan["package"]["analyst"],
                    view=os.path.join(stage, R["view"]), campaign=os.path.join(stage, plan["campaign_name"]),
                    prereg=os.path.join(stage, R["prereg"]), rule=os.path.join(stage, R["rule"]),
                    shots=[os.path.join(stage, plan["shots"][j]["name"]) for j in plan["job_order"]], out=sout,
                    campaign_sha256=plan["campaign_sha256"])
        env = {"OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1", "PATH": "/usr/bin:/bin"}
        pr = subprocess.run([python or sys.executable, "-I", "-B", "-c", DRIVER, json.dumps(args)], cwd=stage,
                            env=env, capture_output=True, text=True, timeout=timeout_s)
        last = (pr.stdout.strip().splitlines() or ["{}"])[-1]
        try:
            info = json.loads(last)
        except ValueError:
            info = {}
        if pr.returncode != 0 or not info.get("ok"):
            tail = (pr.stderr or "").strip().splitlines()[-1:] or [info.get("error", "no output")]
            raise PreflightRefused([f"ANALYST_RUN_FAILED: {tail[0][:300]}"])
        prob = []
        for name, raw in plan["files"].items():
            if P.sha256_file(os.path.join(stage, name)) != P.sha256_bytes(raw):
                prob.append("STAGED_INPUT_CHANGED_DURING_RUN")
        roots = _allowed_roots(root, info)
        outside = sorted({p for p, _ in info.get("opened", []) if _outside(p, roots)})
        if outside:
            prob.append(f"OPEN_OUTSIDE_ALLOWED_ROOTS:{len(outside)}")
        staged_reads = sorted({os.path.basename(p) for p, m in info.get("opened", [])
                               if os.path.realpath(p).startswith(os.path.realpath(stage) + os.sep)})
        decodes, dec_raw = {}, {}
        for j in plan["job_order"]:
            p = os.path.join(sout, f"decode_{j}.json")
            if not os.path.exists(p):
                prob.append(f"DECODE_MISSING:{j}")
                continue
            raw = P.read_bytes(p)
            d = json.loads(raw.decode("utf-8"))
            inp = d.get("inputs", {})
            want = dict(campaign_sha256=plan["campaign_sha256"], analyst_view_sha256=plan["package"]["view"],
                        prereg_sha256=plan["package"]["prereg"], rule_module_sha256=plan["package"]["rule"],
                        analyst_module_sha256=plan["package"]["analyst"])
            for k, v in want.items():
                if inp.get(k) != v:
                    prob.append(f"DECODE_INPUT_{k.upper()}:{j}")
            if (inp.get("shot_file") or {}).get("sha256") != plan["shots"][j]["sha256"]:
                prob.append(f"DECODE_INPUT_SHOT_FILE:{j}")
            if CM.recompute_commitment(d) != d.get("commitment_sha256") or \
                    info["commitments"].get(j) != d.get("commitment_sha256"):
                prob.append(f"DECODE_COMMITMENT:{j}")
            decodes[j], dec_raw[j] = d, raw
        if set(os.listdir(sout)) - {f"decode_{j}.json" for j in plan["job_order"]}:
            prob.append("UNEXPECTED_ANALYST_OUTPUT")
        if prob:
            raise PreflightRefused(prob)
        record = dict(format=PREFLIGHT_FORMAT, campaign_sha256=plan["campaign_sha256"],
                      allowlist_sha256=plan["allowlist_sha256"], package_sha256=plan["package"],
                      shot_file_sha256={j: plan["shots"][j]["sha256"] for j in plan["job_order"]},
                      commitments={j: decodes[j]["commitment_sha256"] for j in plan["job_order"]},
                      decode_file_sha256={j: P.sha256_bytes(dec_raw[j]) for j in plan["job_order"]},
                      runner=dict(run_analyst_sha256=P.sha256_file(os.path.abspath(__file__)),
                                  pinning_sha256=P.sha256_file(P.__file__), commitment_sha256=P.sha256_file(CM.__file__)),
                      runtime=dict(python=info.get("python"), numpy=info.get("numpy_version"), flags="-I -B"),
                      audit=dict(n_open_events=len(info.get("opened", [])), n_outside_allowed_roots=0,
                                 staged_files_read=staged_reads),
                      utc=_now())
        os.makedirs(out_dir, exist_ok=True)
        tmpd = tempfile.mkdtemp(prefix=".w12_out_", dir=out_dir)
        try:
            for j in plan["job_order"]:
                with open(os.path.join(tmpd, f"decode_{j}.json"), "wb") as fh:
                    fh.write(dec_raw[j])
            com = dict(format=COMMITMENTS_FORMAT, campaign_sha256=plan["campaign_sha256"],
                       commitments=record["commitments"],
                       note="publish this file (or its sha256) BEFORE the referee opens any sealed map")
            with open(os.path.join(tmpd, "commitments.json"), "w") as fh:
                json.dump(com, fh, indent=1, sort_keys=True)
            with open(os.path.join(tmpd, "preflight_record.json"), "w") as fh:
                json.dump(record, fh, indent=1, sort_keys=True)
            for name in sorted(os.listdir(tmpd)):
                os.replace(os.path.join(tmpd, name), os.path.join(out_dir, name))
        finally:
            shutil.rmtree(tmpd, ignore_errors=True)
        record["commitments_file_sha256"] = P.sha256_file(os.path.join(out_dir, "commitments.json"))
        return record
    finally:
        shutil.rmtree(root, ignore_errors=True)


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description="pre-run allow-list check + staged run of the pinned analyst")
    ap.add_argument("--analyst-dir", required=True)
    ap.add_argument("--allowlist", required=True)
    P.add_cli_args(ap)
    ap.add_argument("--manifest", default=None)
    ap.add_argument("--out", default=None)
    ap.add_argument("--check-only", action="store_true")
    ap.add_argument("--timeout", type=float, default=900.0)
    a = ap.parse_args(argv)
    try:
        exp = P.cli_expected(a)
        if a.check_only:
            plan = check(a.analyst_dir, a.allowlist, exp, a.manifest, require_shots=False)
            print(json.dumps(dict(ok=True, check_only=True, campaign_sha256=plan["campaign_sha256"],
                                  allowlist_sha256=plan["allowlist_sha256"], package_sha256=plan["package"],
                                  shot_jobs=plan["job_order"]), indent=1, sort_keys=True))
            return 0
        if not a.out:
            print("REFUSED: --out is required")
            return 2
        rec = run(a.analyst_dir, a.allowlist, exp, a.manifest, a.out, a.timeout)
        print(json.dumps(dict(ok=True, commitments=rec["commitments"], campaign_sha256=rec["campaign_sha256"]),
                         indent=1, sort_keys=True))
        return 0
    except (PreflightRefused, PinError) as e:
        print(f"REFUSED: {e}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
