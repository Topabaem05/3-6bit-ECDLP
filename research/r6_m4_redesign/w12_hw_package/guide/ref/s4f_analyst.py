"""s4f_analyst.py -- guide steps 4.6 / 4.9: the blind analysis in an EMPTY directory with the allow-list files only.

Usage:
  $PY -I s4f_analyst.py --ws $WS prepare --job A    # makes $WS/analyst_A/ with the allow-list files + shots_A.json
  $PY -I s4f_analyst.py --ws $WS run     --job A    # runs the PINNED analyst there with python -I -B (same machine)
  $PY -I s4f_analyst.py --ws $WS record  --job A --decode /path/decode_A.json   # separate analyst: file the result

A separate analyst (recommended, guide 0.2) receives only the prepared directory and runs the printed command
themselves.  Either way the commitment_sha256 of decode_<job>.json is PUBLISHED before the referee opens the sealed
map ($WS/publish/commitment_<job>.txt is the record you publish).
The run passes --campaign-sha256 explicitly (verifier open issue 4: the analyst checks the registration hash only
when it is given).
"""
import argparse
import os
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hwlib as H  # noqa: E402


def adir(ws, job):
    return os.path.join(ws, f"analyst_{job}")


def prepare(cfg, ws, job, campaign, csha, cpath):
    P = H.ws_paths(ws)
    d = adir(ws, job)
    if os.path.exists(d) and os.listdir(d):
        raise SystemExit(f"REFUSED: {d} is not empty (the analyst directory must start empty)")
    os.makedirs(d, exist_ok=True)
    allow = H.load_json(H.rp(cfg, cfg["allowlist"]))
    copied = []
    for m in allow["fixed_members"]:
        src = H.rp(cfg, m["source"].split()[0])
        if H.sha256_file(src) != m["sha256"]:
            raise SystemExit(f"REFUSED: allow-list member {m['file']} differs from its pinned sha256")
        shutil.copyfile(src, os.path.join(d, m["file"]))
        copied.append(m["file"])
    shutil.copyfile(cpath, os.path.join(d, os.path.basename(cpath)))
    if H.sha256_file(os.path.join(d, os.path.basename(cpath))) != csha:
        raise SystemExit("REFUSED: campaign copy differs")
    copied.append(os.path.basename(cpath))
    sp = os.path.join(P["handoff"], f"shots_{job}.json")
    pub = open(os.path.join(P["publish"], f"shots_{job}.sha256")).read().split()[0]
    if H.sha256_file(sp) != pub:
        raise SystemExit("REFUSED: shot file differs from the published sha256")
    shutil.copyfile(sp, os.path.join(d, f"shots_{job}.json"))
    copied.append(f"shots_{job}.json")
    names = {m["file"]: m["file"] for m in allow["fixed_members"]}
    cmd = ["python", "-I", "-B", names.get("analyst.py", "analyst.py"), "--shots", f"shots_{job}.json",
           "--view", "analyst_view.json", "--campaign", os.path.basename(cpath),
           "--prereg", "prereg_rule_s_v3.json", "--out", "out", "--campaign-sha256", csha]
    H.dump_json(dict(job=job, files=sorted(copied), command=" ".join(cmd), time_utc=H.now_utc()),
                os.path.join(P["operator"], f"analyst_{job}_prepared.json"))
    return d, cmd, copied


def record(cfg, ws, job, decode_path, csha):
    """Separate analyst: file the returned decode and the commitment record (the analyst publishes the commitment)."""
    P = H.ws_paths(ws)
    dec = H.load_json(decode_path)
    if dec.get("job") != job or dec.get("inputs", {}).get("campaign_sha256") != csha:
        raise SystemExit("REFUSED: the returned decode is not for this job / campaign")
    dst = os.path.join(P["handoff"], f"decode_{job}.json")
    if os.path.exists(dst):
        raise SystemExit("REFUSED: a decode for this job is already filed")
    shutil.copyfile(decode_path, dst)
    com = dec["commitment_sha256"]
    with open(os.path.join(P["publish"], f"commitment_{job}.txt"), "w") as fh:
        fh.write(f"job {job} commitment_sha256 {com} decode_file_sha256 {H.sha256_file(dst)} "
                 f"campaign_sha256 {csha} time_utc {H.now_utc()}\n")
    return com


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--ws", required=True)
    ap.add_argument("cmd", choices=["prepare", "run", "record"])
    ap.add_argument("--job", required=True)
    ap.add_argument("--python", default=sys.executable, help="interpreter for the analyst (stdlib + numpy suffice)")
    ap.add_argument("--decode", default=None, help="record: decode_<job>.json returned by a separate analyst")
    a = ap.parse_args(argv)
    ws = os.path.abspath(os.path.expanduser(a.ws))
    cfg = H.load_config(ws)
    campaign, csha, cpath = H.load_campaign(cfg)
    P = H.ws_paths(ws)
    if a.cmd == "prepare":
        d, cmd, copied = prepare(cfg, ws, a.job, campaign, csha, cpath)
        H.say(f"analyst directory {d}: {len(copied)} files ({', '.join(sorted(copied))})")
        H.say("analyst command (run inside that directory):\n  cd " + d + " && " + " ".join(cmd))
        return 0
    if a.cmd == "record":
        if not a.decode:
            raise SystemExit("record needs --decode <decode_<job>.json returned by the analyst>")
        com = record(cfg, ws, a.job, a.decode, csha)
        H.say(f"filed decode_{a.job}.json; commitment {com} (the analyst publishes it; check it is public)")
        return 0
    d = adir(ws, a.job)
    prep = H.load_json(os.path.join(P["operator"], f"analyst_{a.job}_prepared.json"))
    extra = sorted(set(os.listdir(d)) - set(prep["files"]) - {"out"})
    if extra:
        raise SystemExit(f"REFUSED: unexpected files in the analyst directory: {extra}")
    cmd = prep["command"].split()
    cmd[0] = a.python
    env = {"PATH": "/usr/bin:/bin", "HOME": d, "OMP_NUM_THREADS": "1"}
    r = subprocess.run(cmd, cwd=d, env=env, capture_output=True, text=True)
    log = os.path.join(P["operator"], f"analyst_{a.job}_run.log")
    with open(log, "w") as fh:
        fh.write(r.stdout + "\n--- stderr ---\n" + r.stderr)
    if r.returncode != 0:
        H.say(r.stderr[-2000:])
        raise SystemExit(f"ANALYST FAILED (exit {r.returncode}); log {log}")
    dec_path = os.path.join(d, "out", f"decode_{a.job}.json")
    dec = H.load_json(dec_path)
    com = dec["commitment_sha256"]
    with open(os.path.join(P["publish"], f"commitment_{a.job}.txt"), "w") as fh:
        fh.write(f"job {a.job} commitment_sha256 {com} decode_file_sha256 {H.sha256_file(dec_path)} "
                 f"campaign_sha256 {csha} time_utc {H.now_utc()}\n")
    shutil.copyfile(dec_path, os.path.join(P["handoff"], f"decode_{a.job}.json"))
    H.say(r.stdout.strip())
    H.say(f"PUBLISH NOW: commitment of job {a.job} = {com}  ({os.path.join(P['publish'], f'commitment_{a.job}.txt')})")
    H.say(f"job flags: complete={dec['job_flags']['complete']} canary_ok={dec['job_flags'].get('canary_ok')} "
          f"kf_alarm={dec['job_flags'].get('kf_alarm')} order_guard_flags={dec['job_flags'].get('n_order_guard_flags')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
