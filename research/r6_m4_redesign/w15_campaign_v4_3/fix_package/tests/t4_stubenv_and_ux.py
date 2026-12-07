"""t4_stubenv_and_ux.py -- verify G3 (--phase stubenv), G4 (clear refusal messages for stub / missing runtime),
G5/m3 (s5_publish list shows instance files + refetch + r6py; readback of shots_PRE.sha256 is record-only), and
G8 (s3_probe fetch & skip print PUBLISH NOW with the exact sha256 of publish/probe_<J>.json).

Runs entirely in --scratch outside the repository; deletes its own scratch workspaces at exit.
Usage: python -I -B t4_stubenv_and_ux.py --scratch <dir> --out <json>
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FP = os.path.dirname(HERE)
PKG = os.path.join(FP, "trial", "USER_PACKAGE")
REG = os.path.join(FP, "trial", "campaign_v4_3_TRIAL.json")
G = os.path.join(PKG, "guide", "ref")
PY = sys.executable


def sha_file(p):
    with open(p, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scratch", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    scr = os.path.abspath(a.scratch)
    pfx = os.path.join(scr, "empty_pycache")
    os.makedirs(pfx, exist_ok=True)
    base = [PY, "-I", "-B", "-X", f"pycache_prefix={pfx}"]
    env = {"PATH": "/usr/bin:/bin", "HOME": scr, "OMP_NUM_THREADS": "2",
           "VECLIB_MAXIMUM_THREADS": "2", "OPENBLAS_NUM_THREADS": "2", "PYTHONDONTWRITEBYTECODE": "1"}

    def run(*cmd):
        r = subprocess.run(list(cmd), capture_output=True, text=True, env=env)
        return r.returncode, r.stdout + r.stderr

    reg_sha = open(REG[:-5] + ".sha256").read().split()[0]
    inst = os.path.join(scr, "inst")
    rc, out = run(*base, os.path.join(PKG, "secrets", "reblind_v4x.py"), "prepare",
                  "--registration", REG, "--registration-sha256", reg_sha, "--out", inst)
    assert rc == 0, out[-800:]
    derived = json.load(open(os.path.join(inst, "INSTANCE.json")))["derived_sha256"]

    res = {}

    # 1. G3: --phase stubenv
    stub_base = os.path.join(scr, "stub_base")
    rc, out = run(*base, os.path.join(G, "rehearsal_v42.py"), "--base", stub_base, "--phase", "stubenv")
    m = re.search(r'r6stub\(\)\s*\{\s*"\$PY"\s+-I\s+-B\s+-X\s+pycache_prefix=(\S+)\s+(\S+)\s+(\S+)\s+"\$@";\s*\}', out)
    ok_g3 = rc == 0 and m is not None and "STUB ENV READY" in out
    res["G3_stubenv_prints_r6stub"] = dict(ok=ok_g3, rc=rc, matched_fn=bool(m), tail=out.strip().splitlines()[-3:])
    print(f"[{'ok' if ok_g3 else 'FAIL'}] G3_stubenv_prints_r6stub: rc {rc}")
    assert m is not None, out
    stub_pfx, runner, stub_dir = m.group(1), m.group(2), m.group(3)
    stub_base_cmd = [PY, "-I", "-B", "-X", f"pycache_prefix={stub_pfx}", runner, stub_dir]

    # 2. G4 (a): non-rehearsal workspace through stub -> clear refusal message (not "STUB 0.51.0 != registered pin 0.51.0")
    ws_hw_stub = os.path.join(scr, "ws_hw_stub")
    rc, out = run(*stub_base_cmd, os.path.join(G, "s0_preflight.py"), "--ws", ws_hw_stub,
                  "--instance", inst, "--campaign-sha256", derived)
    ok_g4a = (rc == 1 and "the imported qiskit_ibm_runtime is the rehearsal STUB" in out
              and "guide 1.1" in out and "guide 1.2 (d)" in out and not os.path.exists(ws_hw_stub))
    res["G4_stub_without_rehearsal_clear_refusal"] = dict(ok=ok_g4a, rc=rc, tail=out.strip().splitlines()[-3:])
    print(f"[{'ok' if ok_g4a else 'FAIL'}] G4_stub_without_rehearsal_clear_refusal: rc {rc}")

    # 3. G4 (b) / G2: non-rehearsal workspace in research venv (no qiskit-ibm-runtime) -> clear refusal message
    ws_hw_novenv = os.path.join(scr, "ws_hw_novenv")
    rc, out = run(*base, os.path.join(G, "s0_preflight.py"), "--ws", ws_hw_novenv,
                  "--instance", inst, "--campaign-sha256", derived)
    ok_g4b = (rc == 1 and "qiskit-ibm-runtime is not installed" in out
              and "guide 1.1" in out and not os.path.exists(ws_hw_novenv))
    res["G4_missing_runtime_clear_refusal"] = dict(ok=ok_g4b, rc=rc, tail=out.strip().splitlines()[-3:])
    print(f"[{'ok' if ok_g4b else 'FAIL'}] G4_missing_runtime_clear_refusal: rc {rc}")

    # 4. G3 continued: preflight with --rehearsal through printed r6stub works
    ws = os.path.join(scr, "ws_manual")
    rc, out = run(*stub_base_cmd, os.path.join(G, "s0_preflight.py"), "--ws", ws, "--rehearsal",
                  "--instance", inst, "--campaign-sha256", derived)
    ok_g3_pf = rc == 0 and "PREFLIGHT OK" in out
    res["G3_r6stub_preflight_rehearsal_OK"] = dict(ok=ok_g3_pf, rc=rc, tail=out.strip().splitlines()[-2:])
    print(f"[{'ok' if ok_g3_pf else 'FAIL'}] G3_r6stub_preflight_rehearsal_OK: rc {rc}")

    # 5. G5 / G7: s5_publish list includes instance 4 files, refetch_{A,B}, and prints r6py (not $PY -I)
    rc, out = run(*stub_base_cmd, os.path.join(G, "s5_publish.py"), "--ws", ws, "list")
    ok_g5_list = (rc == 0 and all(f in out for f in (
        "campaign_reblinded.json", "analyst_view.json", "analyst_allowlist.json", "COMMITMENTS.txt",
        "refetch_A.json", "refetch_B.json", "r6py $G/s5_publish.py")) and "$PY -I" not in out)
    res["G5_s5_publish_list_instance_refetch_r6py"] = dict(ok=ok_g5_list, rc=rc,
                                                           n_lines=len(out.strip().splitlines()))
    print(f"[{'ok' if ok_g5_list else 'FAIL'}] G5_s5_publish_list_instance_refetch_r6py: rc {rc}")

    # 6. m3: s5_publish readback of shots_PRE.sha256 says "record only" (not "--public-file")
    sh_pre = os.path.join(ws, "publish", "shots_PRE.sha256")
    open(sh_pre, "w").write("0" * 64 + "  shots_PRE.json\n")
    rb = os.path.join(ws, "readback")
    os.makedirs(rb, exist_ok=True)
    shutil.copyfile(sh_pre, os.path.join(rb, "shots_PRE.sha256"))
    rc, out = run(*stub_base_cmd, os.path.join(G, "s5_publish.py"), "--ws", ws, "readback",
                  "--downloaded", os.path.join(rb, "shots_PRE.sha256"))
    ok_m3 = rc == 0 and "READ-BACK OK" in out and "record only" in out and "--public-file" not in out
    res["m3_shots_PRE_readback_record_only"] = dict(ok=ok_m3, rc=rc, tail=out.strip().splitlines()[-2:])
    print(f"[{'ok' if ok_m3 else 'FAIL'}] m3_shots_PRE_readback_record_only: rc {rc}")

    # 7. G8: s3_probe fetch P1 and skip P2 print PUBLISH NOW with exact publish/probe_<J>.json sha256
    rf_sha = sha_file(os.path.join(ws, "publish", "RUN_FILES.sha256"))
    rc, out = run(*stub_base_cmd, os.path.join(G, "s3_probe.py"), "--ws", ws, "declare", "--set", "P1,P2")
    assert rc == 0, out
    rc, out = run(*stub_base_cmd, os.path.join(G, "s3_probe.py"), "--ws", ws, "build", "--job", "P1",
                  "--backend", "ibm_kingston", "--qubit", "38")
    assert rc == 0, out
    rc, out = run(*stub_base_cmd, os.path.join(G, "s3_probe.py"), "--ws", ws, "submit", "--job", "P1",
                  "--backend", "ibm_kingston", "--confirm", "P1", "--public-run-files", rf_sha)
    assert rc == 0, out
    rc, out = run(*stub_base_cmd, os.path.join(G, "s3_probe.py"), "--ws", ws, "fetch", "--job", "P1")
    p1_pub_sha = sha_file(os.path.join(ws, "publish", "probe_P1.json"))
    p1_op_sha = sha_file(os.path.join(ws, "operator", "probe", "P1_report.json"))
    ok_g8_p1 = (rc == 0 and f"PUBLISH NOW: publish/probe_P1.json (sha256 {p1_pub_sha})" in out
                and p1_pub_sha != p1_op_sha)
    res["G8_probe_P1_fetch_PUBLISH_NOW_sha"] = dict(ok=ok_g8_p1, rc=rc, publish_sha=p1_pub_sha,
                                                    operator_sha_differs=p1_pub_sha != p1_op_sha,
                                                    tail=out.strip().splitlines()[-2:])
    print(f"[{'ok' if ok_g8_p1 else 'FAIL'}] G8_probe_P1_fetch_PUBLISH_NOW_sha: rc {rc}")

    rc, out = run(*stub_base_cmd, os.path.join(G, "s3_probe.py"), "--ws", ws, "skip", "--job", "P2")
    p2_pub_sha = sha_file(os.path.join(ws, "publish", "probe_P2.json"))
    ok_g8_p2 = rc == 0 and f"PUBLISH NOW: publish/probe_P2.json (sha256 {p2_pub_sha})" in out
    res["G8_probe_P2_skip_PUBLISH_NOW_sha"] = dict(ok=ok_g8_p2, rc=rc, publish_sha=p2_pub_sha,
                                                   tail=out.strip().splitlines()[-2:])
    print(f"[{'ok' if ok_g8_p2 else 'FAIL'}] G8_probe_P2_skip_PUBLISH_NOW_sha: rc {rc}")

    # 8. G7: pycache prefixes remain empty
    pyc_empty = (len(os.listdir(pfx)) == 0 and len(os.listdir(stub_pfx)) == 0)
    res["G7_pycache_prefixes_empty"] = dict(ok=pyc_empty)
    print(f"[{'ok' if pyc_empty else 'FAIL'}] G7_pycache_prefixes_empty")

    summary = dict(format="fix-package-t4/1", python=sys.version.split()[0], cases=res,
                   n_cases=len(res), n_ok=sum(1 for v in res.values() if v["ok"]))
    summary["ok"] = summary["n_ok"] == summary["n_cases"]
    with open(a.out, "w") as fh:
        json.dump(summary, fh, indent=1, ensure_ascii=False)
    print(json.dumps({k: v for k, v in summary.items() if k != "cases"}, indent=1))
    return 0 if summary["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
