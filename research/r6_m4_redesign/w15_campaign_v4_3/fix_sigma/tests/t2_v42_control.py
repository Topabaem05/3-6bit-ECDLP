"""t2_v42_control.py -- fix_sigma POSITIVE CONTROL on the PINNED v4.2 chain (read only; executed from its pinned place
with -I -B, writing only into --base outside the repository).

  1. a throw-away re-blinded instance of the FROZEN v4.2 registration (registered v2 tool, pinned bytes)
  2. the pinned v4.2 rehearsal, phase happy (stub runtime; nothing goes to IBM)  -> verdict attempt 'happy'
  3. a STOPPED attempt: copy of the happy checkpoint T1 (after preflight, backend, layout, ISA, audits; before any QPU
     job) closed out with the pinned v4.2 s4g_referee final + s6_package  -> return package of a stopped attempt
  4. reuse: a NEW workspace on the SAME instance after both (v4.2 has no reuse rule)
Afterwards tests/t3_enum_all.py enumerates all 7,257,600 assignments over the publishable parts of both return packages
(the same families as for the fixed chain): the control must FIND the v4.2 leaks (H2-f).
Prints counts only (no ID, no key).

  $PY -I -B tests/t2_v42_control.py --base <scratch outside the repository> --out out/t2_v42_control.json
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
FS = os.path.dirname(HERE)
R6 = os.path.abspath(os.path.join(FS, "..", ".."))
W14 = os.path.join(R6, "w14_campaign_v4_2")
CHAIN = os.path.join(W14, "integrate", "chain")
REF = os.path.join(CHAIN, "guide", "ref")
REG = os.path.join(W14, "campaign_v4_2.json")
REG_SHA = "6a727ddac8c7ee1c7619869e24a977f2681a53b5a1e8ab922ef6bca896527df3"
PY = sys.executable
ENV = {"PATH": "/usr/bin:/bin", "HOME": os.environ.get("HOME", "/tmp"), "OMP_NUM_THREADS": "1",
       "PYTHONDONTWRITEBYTECODE": "1"}


def sha(p):
    with open(p, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def run(args, cwd):
    r = subprocess.run([PY, "-I", "-B", *args], capture_output=True, text=True, cwd=cwd, env=ENV)
    return r.returncode, (r.stdout + r.stderr).strip()


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    base = os.path.abspath(a.base)
    assert not base.startswith(os.path.realpath(R6)) and not base.startswith(R6)
    assert sha(REG) == REG_SHA
    pins0 = {f: sha(os.path.join(REF, f)) for f in sorted(os.listdir(REF)) if f.endswith(".py")}
    if os.path.exists(base):
        shutil.rmtree(base)
    os.makedirs(base)
    t0 = time.time()
    res = dict(chain="w14_campaign_v4_2/integrate/chain (pinned v4.2, read only)", registration_sha256=REG_SHA)
    inst = os.path.join(base, "inst42")
    rc, o = run([os.path.join(CHAIN, "secrets", "reblind_v4x.py"), "prepare", "--registration", REG,
                 "--registration-sha256", REG_SHA, "--out", inst], base)
    res["instance_made"] = rc == 0
    dsha = json.load(open(os.path.join(inst, "INSTANCE.json")))["derived_sha256"]
    rc, o = run([os.path.join(REF, "rehearsal_v42.py"), "--base", os.path.join(base, "run"), "--registration", REG,
                 "--registration-sha256", REG_SHA, "--instance", inst, "--phase", "happy", "--out",
                 os.path.join(base, "rehearsal_happy.json")], base)
    rh = json.load(open(os.path.join(base, "rehearsal_happy.json")))
    res["v42_happy"] = dict(exit=rc, outcome=rh.get("happy", {}).get("result", {}).get("outcome"),
                            steps_ok=rh.get("happy", {}).get("steps_ok"))
    # stopped attempt: checkpoint T1 (before any QPU job) closed out and packaged with the pinned v4.2 scripts
    ws = os.path.join(base, "run", "ws", "stopped_T1")
    shutil.copytree(os.path.join(base, "run", "ckpt", "T1", "ws"), ws)
    rc1, o1 = run([os.path.join(REF, "s4g_referee.py"), "--ws", ws, "final"], base)
    rc2, o2 = run([os.path.join(REF, "s6_package.py"), "--ws", ws], base)
    ev = [json.loads(x)["step"] for x in open(os.path.join(ws, "operator", "events.jsonl")) if x.strip()]
    res["v42_stopped_attempt"] = dict(closeout_exit=rc1, package_exit=rc2,
                                      package_line=[ln for ln in o2.splitlines() if "package" in ln][-1:],
                                      sigma_seal_opened_by_closeout_or_package="sigma_seal_opened" in ev,
                                      return_public_has_preflight=os.path.exists(os.path.join(ws, "return", "public",
                                                                                               "preflight.json")))
    # plain operator-manifest sha256 in the stopped attempt's publishable files (leak-scan code: file names only)
    h = sha(os.path.join(inst, json.load(open(os.path.join(inst, "INSTANCE.json")))["operator"]["manifest"]))
    pub = [os.path.join(ws, "return", "public"), os.path.join(ws, "return", "SHA256SUMS")]
    hits = []
    for p in pub:
        for dp, _dn, fs in (os.walk(p) if os.path.isdir(p) else [(os.path.dirname(p), [], [os.path.basename(p)])]):
            for f in fs:
                if h.encode() in open(os.path.join(dp, f), "rb").read():
                    hits.append(os.path.relpath(os.path.join(dp, f), ws))
    res["v42_stopped_files_with_plain_manifest_sha256"] = sorted(hits)
    # reuse: a new workspace on the same instance (after a verdict attempt that opened SIGMA and submitted Job B)
    ws2 = os.path.join(base, "run", "ws", "reuse_attempt")
    rc3, o3 = run([os.path.join(REF, "s0_preflight.py"), "--ws", ws2, "--rehearsal", "--instance", inst,
                   "--campaign-sha256", dsha, "--prior-attempt-ws", ws], base)
    res["v42_reuse_of_burned_instance_preflight_exit"] = rc3
    res["v42_reuse_last_line"] = (o3.splitlines() or [""])[-1][:60]
    res["pinned_v42_files_unchanged"] = pins0 == {f: sha(os.path.join(REF, f)) for f in pins0}
    res["registration_sha256_end"] = sha(REG)
    res["sec"] = round(time.time() - t0, 1)
    res["workspaces"] = dict(happy=os.path.join(base, "run", "ws", "happy"), stopped=ws, instance=inst)
    with open(a.out, "w") as fh:
        json.dump(res, fh, indent=1)
    print(json.dumps({k: v for k, v in res.items() if k != "workspaces"}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
