"""s0_preflight.py -- guide step 0/1: workspace, run configuration, environment and registration checks.

Usage:
  $PY -I s0_preflight.py --ws $WS                       # first time: writes $WS/run_config.json (v4 rev 1 defaults)
  $PY -I s0_preflight.py --ws $WS --config-template F   # amendment (v4.1 etc.): start from a template file
  $PY -I s0_preflight.py --ws $WS --recheck             # later: re-run the checks with the existing config

Checks (no network, no credentials):
  * the workspace is OUTSIDE the research repository and outside any git work tree;
  * Python >= 3.11; qiskit, numpy, qiskit_qasm3_import present; qiskit_aer and qiskit_ibm_runtime versions recorded;
  * campaign sha256 == expected (6763d569...1d1a for v4 rev 1), revision log ends with it, every registration pin
    matches the file on disk, every delivered circuit matches the operator manifest, CAL circuits match their pins.
Writes $WS/operator/preflight.json.  Prints counts only (never per-ID circuit hashes, never keys).
w13 fix 5: also records the sha256 of every reference script and every package file chain R executes or reads
(hardened ISA audit, KF-G, calibration pre-job circuits; hwlib.inventory_files) and writes
$WS/publish/RUN_FILES.sha256 = registration sha256 + those files.  PUBLISH that file (with the registration sha256)
BEFORE any data; every later step re-hashes the files (hwlib.verify_inventory) and the first QPU job of the run needs
--public-run-files <sha256 of RUN_FILES.sha256 as read back from the public record>.
"""
import argparse
import importlib
import json
import os
import platform
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hwlib as H  # noqa: E402


def versions():
    out = dict(python=sys.version.split()[0], platform=platform.platform())
    for m in ("qiskit", "numpy", "qiskit_aer", "qiskit_qasm3_import", "qiskit_ibm_runtime", "scipy"):
        try:
            mod = importlib.import_module(m)
            out[m] = getattr(mod, "__version__", "present")
        except Exception:
            out[m] = None
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--ws", required=True, help="run workspace OUTSIDE the repository, e.g. ~/r6_hw_run_YYYYMMDD")
    ap.add_argument("--config-template", default=None, help="JSON overriding run_config defaults (amendments)")
    ap.add_argument("--recheck", action="store_true")
    ap.add_argument("--allow-inside-repo", action="store_true", help=argparse.SUPPRESS)   # self-test only
    a = ap.parse_args(argv)
    ws = os.path.abspath(os.path.expanduser(a.ws))
    cfg_path = os.path.join(ws, "run_config.json")
    if a.recheck or os.path.exists(cfg_path):
        cfg = H.load_config(ws, verify=False)
    else:
        cfg = json.loads(json.dumps(H.DEFAULT_CONFIG))
        if a.config_template:
            tpl = H.load_json(a.config_template)
            for k, v in tpl.items():
                cfg[k] = v
    problems = H.check_workspace(ws, cfg, allow_inside_repo=a.allow_inside_repo)
    H.make_workspace(ws)
    if not os.path.exists(cfg_path):
        H.dump_json(cfg, cfg_path)
    v = versions()
    reg, campaign = H.verify_registration(cfg)
    v41_problems = []
    if cfg.get("v41"):
        vb = cfg["v41"]
        for key in ("kfg", "pub_order", "calib_prejob"):
            if key not in vb:
                v41_problems.append(f"v41 block lacks {key}")
        if vb.get("kfg", {}).get("enabled") and not os.path.exists(H.rp(cfg, vb["kfg"]["module"])):
            v41_problems.append("KF-G module missing")
        if vb.get("calib_prejob", {}).get("manifest") and not os.path.exists(H.rp(cfg, vb["calib_prejob"]["manifest"])):
            v41_problems.append("calibration pre-job manifest missing")
        for j in vb.get("pub_order", {}).get("jobs", []):
            if j not in [x["name"] for x in campaign["jobs"]] or j == H.first_job(campaign):
                v41_problems.append(f"PUB-order job {j} is not a registered later job")
    run_files = H.write_run_files(ws, cfg, reg["campaign_sha256"], cfg["campaign"]) if not v41_problems else None
    env_ok = (tuple(int(x) for x in v["python"].split(".")[:2]) >= (3, 11) and v["qiskit"] is not None
              and v["numpy"] is not None and v["qiskit_qasm3_import"] is not None)
    out = dict(step="s0_preflight", time_utc=H.now_utc(), ws=ws, workspace_problems=problems, versions=v,
               env_ok=env_ok, runtime_installed=v["qiskit_ibm_runtime"] is not None,
               registration=reg, protocol=cfg.get("protocol"), amendment=cfg.get("amendment"),
               v41=cfg.get("v41"), v41_problems=v41_problems, run_files=run_files,
               ok=bool(env_ok and reg["ok"] and not problems and not v41_problems))
    sha = H.dump_json(out, os.path.join(ws, "operator", "preflight.json"))
    H.say(f"workspace          : {ws}" + (f"  PROBLEMS: {problems}" if problems else "  (outside the repository)"))
    H.say(f"python / qiskit    : {v['python']} / {v['qiskit']}   numpy {v['numpy']}   qasm3_import {v['qiskit_qasm3_import']}")
    H.say(f"qiskit-aer         : {v['qiskit_aer']}   qiskit-ibm-runtime: {v['qiskit_ibm_runtime']}")
    H.say(f"campaign sha256    : {reg['campaign_sha256']}  (expected {cfg['campaign_sha256']})  revision {reg['revision']}")
    H.say(f"revision log ends  : {reg.get('revision_log_last_sha256')}  match={reg.get('revision_log_matches')}")
    H.say(f"pins               : {reg['pins_ok']}/{reg['pins_total']} match"
          + (f"  MISMATCH: {reg['pins_bad']}" if reg["pins_bad"] else ""))
    H.say(f"delivered circuits : {reg['manifest_ok']}/{reg['manifest_total']} match the operator manifest")
    H.say(f"CAL circuits       : {reg['cal_ok']}/{reg['cal_total']} match their pins")
    if cfg.get("amendment"):
        H.say(f"AMENDMENT          : {cfg['amendment']}")
    if cfg.get("v41"):
        H.say(f"v4.1 features      : KF-G {cfg['v41'].get('kfg', {}).get('enabled')}, PUB order "
              f"{H.pub_order_jobs(cfg)}, calibration pre-job required "
              f"{cfg['v41'].get('calib_prejob', {}).get('required')}" + (f"  PROBLEMS: {v41_problems}" if v41_problems else ""))
    if run_files:
        H.say(f"run files          : {len(run_files['sha256'])} hashed (scripts, hardened audit, v4.1 files); set digest "
              f"{run_files['digest']}")
        H.say(f"PUBLISH NOW        : publish/RUN_FILES.sha256 (sha256 {run_files['publish_file_sha256']}) together with the "
              "registration sha256, BEFORE any data; later pass that sha256, read back from the public record, as "
              "--public-run-files")
    H.say(f"PREFLIGHT {'OK' if out['ok'] else 'FAILED'}  ->  {os.path.join(ws, 'operator', 'preflight.json')}  sha256 {sha}")
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
