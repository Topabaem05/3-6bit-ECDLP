"""s4f_analyst.py -- guide steps 4.6 / 4.9: the blind analysis with the REGISTERED entry point analyst_v44.analyze (analyst_v44.py)
(rev-1 decode + KF-G file) in a directory that holds EXACTLY the allow-list (V-eval4 condition C3).

Usage (roles by directory on one machine: $WS/analyst_<job>/ is the analyst's directory):
  $PY -I s4f_analyst.py --ws $WS prepare --job A     # copy exactly the allowed files (sha256-checked), nothing else
  $PY -I s4f_analyst.py --ws $WS run     --job A     # C3 check -> python -I -B analyst_v44.py -> C3 check -> record
  Optional separate analyst (U-4):
  $PY -I s4f_analyst.py --ws $WS pack    --job A     # handoff/analyst_A.tar for the other person + the command
  $PY -I s4f_analyst.py --ws $WS record  --job A --decode <decode_A.json> --kfg <kfg_A.json>   # file their result

C3: before and after the run the directory must contain only regular files: the allow-list fixed members (sha256 =
allow-list, which is pinned by the registration), the registration file (sha256 = registration) and shots_<job>.json
(sha256 = the published value); no symlink, no subdirectory, no __pycache__, no .pyc.  After the run exactly one new
subdirectory out/ with decode_<job>.json and kfg_<job>.json may exist.  The run uses python -I -B with a minimal
environment and -X pycache_prefix=<fresh empty directory> (v4.3, H-D8 item 2: no cached bytecode is read, also not
one planted between the C3 check and the interpreter's import); the command is rebuilt from the registration and
must equal the prepared one.  Both commitments go into publish/commitments_<job>.txt: PUBLISH it before the referee step.
"""
# v4.3 (H-D8 item 2): run only verified bytes
if __name__ == "__main__" and "__r6_verified__" not in globals():
    import os as _os, sys as _sys
    _os.execv(_sys.executable, [_sys.executable, "-I", "-B", _os.path.join(_os.path.dirname(
        _os.path.abspath(__file__)), "verified_run.py"), _os.path.abspath(__file__)] + _sys.argv[1:])
import argparse
import os
import shutil
import stat
import subprocess
import sys
import tarfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hwlib as H  # noqa: E402


def adir(ws, job):
    return os.path.join(ws, f"analyst_{job}")


def resolve_source(cfg, src):
    s = src.split()[0]
    if s.startswith("INSTANCE:"):
        return os.path.join(cfg["instance"], s[len("INSTANCE:"):])
    return H.rp(cfg, s)


def expected_files(cfg, campaign, ws, job):
    P = H.ws_paths(ws)
    allow = H.load_json(H.rp(cfg, cfg["allowlist"]))
    exp = {}
    for m in allow["fixed_members"]:
        src = resolve_source(cfg, m["source"]) if m["file"] != "analyst_view.json" else H.rp(cfg, cfg["analyst_view"])
        exp[m["file"]] = (src, m["sha256"])
    if exp["analyst_view.json"][1] != campaign["analyst"]["analyst_view_sha256"]:
        raise SystemExit("REFUSED: the allow-list's analyst view is not the registered one")
    cname = os.path.basename(H.rp(cfg, cfg["campaign"]))
    exp[cname] = (H.rp(cfg, cfg["campaign"]), cfg["campaign_sha256"])
    sp = os.path.join(P["handoff"], f"shots_{job}.json")
    pub = open(os.path.join(P["publish"], f"shots_{job}.sha256")).read().split()[0]
    exp[f"shots_{job}.json"] = (sp, pub)
    return exp, cname


def c3_check(d, exp, after=False, job=None):
    """V-eval4 C3: exactly the allowed regular files (sha256-checked); after the run only out/ with two files."""
    probs = []
    names = sorted(os.listdir(d))
    for n in names:
        p = os.path.join(d, n)
        if os.path.islink(p):
            probs.append(f"symlink {n}")
        elif not (stat.S_ISREG(os.lstat(p).st_mode) or stat.S_ISDIR(os.lstat(p).st_mode)):
            probs.append(f"not a regular file {n}")
        elif os.path.isdir(p):
            if not (after and n == "out"):
                probs.append(f"directory {n}")
        elif n not in exp:
            probs.append(f"unexpected file {n}")
        elif H.sha256_file(p) != exp[n][1]:
            probs.append(f"{n} differs from its registered / published sha256")
    for n in exp:
        if n not in names:
            probs.append(f"missing {n}")
    for dp, dn, fs in os.walk(d):
        for x in dn + fs:
            if x == "__pycache__" or x.endswith((".pyc", ".pyo")):
                probs.append(f"bytecode {os.path.relpath(os.path.join(dp, x), d)}")
    if after:
        out = os.path.join(d, "out")
        got = sorted(os.listdir(out)) if os.path.isdir(out) else []
        if got != sorted([f"decode_{job}.json", f"kfg_{job}.json"]):
            probs.append(f"out/ holds {got}")
        for x in got:
            if not os.path.isfile(os.path.join(out, x)) or os.path.islink(os.path.join(out, x)):
                probs.append(f"out/{x} is not a regular file")
    return sorted(set(probs))


def analyst_command(job, cname, csha):
    """The registered analyst command (inside the analyst directory); `run` rebuilds it (v4.3: never read from an
    unchecked file)."""
    return ["python", "-I", "-B", "analyst_v44.py", "--shots", f"shots_{job}.json", "--view", "analyst_view.json",
            "--campaign", cname, "--campaign-sha256", csha, "--prereg", "prereg_rule_s_v4.json", "--out", "out"]


def commit_record(cfg, ws, job, dec_path, kfg_path):
    P = H.ws_paths(ws)
    dec, kfg = H.load_json(dec_path), H.load_json(kfg_path)
    if dec.get("job") != job or kfg.get("job") != job or kfg.get("decode_commitment_sha256") != dec["commitment_sha256"]:
        raise SystemExit("REFUSED: decode / KF-G files are not a matching pair for this job")
    for src, name in ((dec_path, f"decode_{job}.json"), (kfg_path, f"kfg_{job}.json")):
        dst = os.path.join(P["handoff"], name)
        if os.path.exists(dst):
            raise SystemExit(f"REFUSED: {name} is already filed")
        shutil.copyfile(src, dst)
    line = (f"job {job} decode_commitment_sha256 {dec['commitment_sha256']} kfg_commitment_sha256 "
            f"{kfg['commitment_sha256']} decode_file_sha256 {H.sha256_file(dec_path)} kfg_file_sha256 "
            f"{H.sha256_file(kfg_path)} campaign_sha256 {cfg['campaign_sha256']} time_utc {H.now_utc()}\n")
    with open(os.path.join(P["publish"], f"commitments_{job}.txt"), "w") as fh:
        fh.write(line)
    H.event(ws, "analyst_commitments", job=job, decode=dec["commitment_sha256"], kfg=kfg["commitment_sha256"])
    return dec, kfg


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--ws", required=True)
    ap.add_argument("cmd", choices=["prepare", "run", "pack", "record"])
    ap.add_argument("--job", required=True, choices=["A", "B"])
    ap.add_argument("--python", default=sys.executable)
    ap.add_argument("--decode", default=None)
    ap.add_argument("--kfg", default=None)
    a = ap.parse_args(argv)
    ws = os.path.abspath(os.path.expanduser(a.ws))
    cfg = H.load_config(ws)
    campaign, csha, _ = H.load_campaign(cfg)
    P = H.ws_paths(ws)
    d = adir(ws, a.job)
    exp, cname = expected_files(cfg, campaign, ws, a.job)
    if a.cmd == "prepare":
        if os.path.exists(d) and os.listdir(d):
            raise SystemExit(f"REFUSED: {d} is not empty (the analyst directory starts empty)")
        os.makedirs(d, exist_ok=True)
        for name, (src, sha) in exp.items():
            if H.sha256_file(src) != sha:
                raise SystemExit(f"REFUSED: source of {name} differs from its registered / published sha256")
            shutil.copyfile(src, os.path.join(d, name))
        probs = c3_check(d, exp)
        if probs:
            raise SystemExit(f"REFUSED (C3): {probs}")
        cmd = analyst_command(a.job, cname, csha)
        H.dump_json(dict(job=a.job, files={n: s for n, (_p, s) in exp.items()}, command=cmd, time_utc=H.now_utc()),
                    os.path.join(P["operator"], f"analyst_{a.job}_prepared.json"))
        H.say(f"analyst directory {d}: {len(exp)} files, exactly the allow-list + registration + shots_{a.job}.json")
        H.say("command (inside that directory): " + " ".join(cmd))
        return 0
    if a.cmd == "pack":
        probs = c3_check(d, exp)
        if probs:
            raise SystemExit(f"REFUSED (C3): {probs}")
        tp = os.path.join(P["handoff"], f"analyst_{a.job}.tar")
        with tarfile.open(tp, "w") as tf:
            for n in sorted(exp):
                tf.add(os.path.join(d, n), arcname=f"analyst_{a.job}/{n}")
        prep = H.load_json(os.path.join(P["operator"], f"analyst_{a.job}_prepared.json"))
        want = analyst_command(a.job, cname, csha)
        if prep.get("command") != want:
            raise SystemExit("REFUSED: the prepared analyst command differs from the registered command (v4.3)")
        H.say(f"hand {tp} (sha256 {H.sha256_file(tp)}) to the analyst; they run in the unpacked directory: "
              + " ".join(want) + f"  and return out/decode_{a.job}.json and out/kfg_{a.job}.json")
        return 0
    if a.cmd == "record":
        if not (a.decode and a.kfg):
            raise SystemExit("record needs --decode and --kfg")
        if os.path.exists(d):                          # v4.3 (H6 K26): never file a result from a C3-failing dir
            probs = c3_check(d, exp, after=os.path.exists(os.path.join(d, "out")), job=a.job)
            if probs:
                raise SystemExit(f"REFUSED (C3, before record): {probs}")
        dec, kfg = commit_record(cfg, ws, a.job, a.decode, a.kfg)
        H.say(f"filed; PUBLISH publish/commitments_{a.job}.txt (decode {dec['commitment_sha256']}, KF-G "
              f"{kfg['commitment_sha256']})")
        return 0
    probs = c3_check(d, exp)
    if probs:
        raise SystemExit(f"REFUSED (C3, before the run): {probs}")
    prep = H.load_json(os.path.join(P["operator"], f"analyst_{a.job}_prepared.json"))
    want = analyst_command(a.job, cname, csha)
    if prep.get("command") != want:
        raise SystemExit("REFUSED: the prepared analyst command differs from the registered command (v4.3)")
    env = {"PATH": "/usr/bin:/bin", "HOME": d, "OMP_NUM_THREADS": "1"}
    pfx = H.fresh_pycache_dir()                     # v4.3 (H-D8 item 2): no cached bytecode is read
    try:
        cmd = [a.python, "-I", "-B", "-X", f"pycache_prefix={pfx}"] + want[3:]
        r = subprocess.run(cmd, cwd=d, env=env, capture_output=True, text=True)
        pfx_left = os.listdir(pfx)
    finally:
        shutil.rmtree(pfx, ignore_errors=True)
    if pfx_left:
        raise SystemExit("REFUSED (integrity): the analyst run wrote bytecode (-B ignored?)")
    with open(os.path.join(P["operator"], f"analyst_{a.job}_run.log"), "w") as fh:
        fh.write(r.stdout + "\n--- stderr ---\n" + r.stderr)
    if r.returncode != 0:
        H.say(r.stderr[-1500:])
        raise SystemExit(f"ANALYST FAILED (exit {r.returncode})")
    probs = c3_check(d, exp, after=True, job=a.job)
    if probs:
        raise SystemExit(f"REFUSED (C3, after the run): {probs}")
    dec, kfg = commit_record(cfg, ws, a.job, os.path.join(d, "out", f"decode_{a.job}.json"),
                             os.path.join(d, "out", f"kfg_{a.job}.json"))
    H.say(r.stdout.strip())
    H.say(f"PUBLISH NOW: publish/commitments_{a.job}.txt  (decode {dec['commitment_sha256']}, KF-G "
          f"{kfg['commitment_sha256']}); flags complete={dec['job_flags']['complete']} "
          f"canary_ok={dec['job_flags'].get('canary_ok')} kf_alarm={dec['job_flags'].get('kf_alarm')} "
          f"kfg_alarm={kfg['alarm']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
