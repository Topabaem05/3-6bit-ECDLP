"""t3_readback_instance.py -- s5_publish.py readback-instance (guide 0.4 (1); V-eval5 G5 / m1): correct and incorrect
cases on a throw-away re-blinded instance of the TRIAL registration (scratch, outside the repository).

Cases: four correct downloads (OK; the derived registration prints the s0_preflight --campaign-sha256 value equal to
INSTANCE.json derived_sha256); changed download (READ-BACK FAILED); "download" inside $INST (refused); download inside
the research repository (refused); unknown file name (refused); missing --instance (refused).
Usage: python -I -B t3_readback_instance.py --scratch <dir> --instance <inst dir to create> --out <json>
"""
import argparse
import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FP = os.path.dirname(HERE)
PKG = os.path.join(FP, "trial", "USER_PACKAGE")
REG = os.path.join(FP, "trial", "campaign_v4_3_TRIAL.json")
PY = sys.executable
NAMES = ("campaign_reblinded.json", "analyst_view.json", "analyst_allowlist.json", "COMMITMENTS.txt")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scratch", required=True)
    ap.add_argument("--instance", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    pfx = os.path.join(a.scratch, "t3_empty_pycache")
    os.makedirs(pfx, exist_ok=True)
    base = [PY, "-I", "-B", "-X", f"pycache_prefix={pfx}"]
    env = {"PATH": "/usr/bin:/bin", "HOME": a.scratch}

    def run(*args):
        r = subprocess.run(base + list(args), capture_output=True, text=True, env=env)
        return r.returncode, r.stdout + r.stderr

    sha = open(REG[:-5] + ".sha256").read().split()[0]
    inst = os.path.abspath(a.instance)
    if os.path.exists(inst):
        shutil.rmtree(inst)
    rc, out = run(os.path.join(PKG, "secrets", "reblind_v4x.py"), "prepare", "--registration", REG,
                  "--registration-sha256", sha, "--out", inst)
    assert rc == 0, out[-800:]
    derived = json.load(open(os.path.join(inst, "INSTANCE.json")))["derived_sha256"]
    rb0 = os.path.join(a.scratch, "t3_rb0")
    if os.path.exists(rb0):
        shutil.rmtree(rb0)
    os.makedirs(rb0)
    for n in NAMES:                                      # stand-in for "download the public copy"
        shutil.copyfile(os.path.join(inst, "public", n), os.path.join(rb0, n))
    s5 = os.path.join(PKG, "guide", "ref", "s5_publish.py")
    res = {}

    def case(name, want_rc, want, *args):
        rc, out = run(s5, "readback-instance", *args)
        ok = rc == want_rc and all(t in out for t in want)
        res[name] = dict(ok=ok, rc=rc, want_rc=want_rc, tail=out.strip().splitlines()[-2:])
        print(f"[{'ok' if ok else 'FAIL'}] {name}: rc {rc}")

    for n in NAMES:
        want = ["READ-BACK OK"] + ([f"--campaign-sha256 {derived}"] if n == "campaign_reblinded.json" else [])
        case(f"C_{n}", 0, want, "--instance", inst, "--downloaded", os.path.join(rb0, n))
    bad = os.path.join(rb0, "COMMITMENTS.txt")
    open(bad, "a").write("x\n")
    case("N1_changed_download_fails", 1, ["READ-BACK FAILED"], "--instance", inst, "--downloaded", bad)
    case("N2_local_file_inside_INST_refused", 1, ["inside $INST"], "--instance", inst, "--downloaded",
         os.path.join(inst, "public", "analyst_view.json"))
    inrepo = os.path.join(FP, "trial", "t3_rb_inside_repo")
    os.makedirs(inrepo, exist_ok=True)
    shutil.copyfile(os.path.join(inst, "public", "analyst_view.json"), os.path.join(inrepo, "analyst_view.json"))
    case("N3_download_inside_repository_refused", 1, ["inside the research repository"], "--instance", inst,
         "--downloaded", os.path.join(inrepo, "analyst_view.json"))
    shutil.rmtree(inrepo)
    other = os.path.join(rb0, "RUN_FILES.sha256")
    open(other, "w").write("0" * 64 + "\n")
    case("N4_unknown_name_refused", 1, ["is not one of the instance's public files"], "--instance", inst,
         "--downloaded", other)
    case("N5_missing_instance_refused", 1, ["needs --instance"], "--downloaded", os.path.join(rb0, "analyst_view.json"))
    out = dict(format="fix-package-t3/1", derived_sha256_matches_instance=True, cases=res, n_cases=len(res),
               n_ok=sum(1 for v in res.values() if v["ok"]), inside_repo_probe_removed=not os.path.exists(inrepo))
    out["ok"] = out["n_ok"] == out["n_cases"] and out["inside_repo_probe_removed"]
    json.dump(out, open(a.out, "w"), indent=1)
    print(json.dumps({k: v for k, v in out.items() if k != "cases"}, indent=1))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
