"""t2_package_check.py -- correct and incorrect cases of tools/check_user_package.py on a SEPARATE throw-away package
(fix_package/trial_neg/USER_PACKAGE + its trial registration), built by assemble_user_package.py and deleted at the end.

Cases: clean (OK); wrong registration sha (R1); v4.2 frozen registration (R2); extra unpinned file (R3); edited file
(R3); __pycache__ with a .pyc (R4); symbolic link (R4); run without -B / pycache prefix (R5); --show prints the
registered numbers.  Usage: python -I -B t2_package_check.py --scratch <dir outside the repo> --out <json>
"""
import argparse
import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FP = os.path.dirname(HERE)
R6 = os.path.abspath(os.path.join(FP, "..", ".."))
PY = sys.executable


def run(args, pyflags=("-I", "-B"), pfx=None):
    cmd = [PY, *pyflags] + (["-X", f"pycache_prefix={pfx}"] if pfx else []) + args
    r = subprocess.run(cmd, capture_output=True, text=True, env={"PATH": "/usr/bin:/bin"})
    return r.returncode, (r.stdout + r.stderr)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scratch", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    pfx = os.path.join(a.scratch, "t2_empty_pycache")
    os.makedirs(pfx, exist_ok=True)
    neg = os.path.join(FP, "trial_neg")
    if os.path.exists(neg):
        shutil.rmtree(neg)
    os.makedirs(neg)
    pkg = os.path.join(neg, "USER_PACKAGE")
    reg = os.path.join(neg, "campaign_TRIAL_NEG.json")
    rc, out = run([os.path.join(FP, "assemble_user_package.py"), "--out", pkg, "--registration-out", reg,
                   "--report", os.path.join(a.scratch, "t2_assemble.json")])
    assert rc == 0, out
    sha = open(reg[:-5] + ".sha256").read().split()[0]
    chk = os.path.join(pkg, "tools", "check_user_package.py")
    res = {}

    def case(name, want_rc, want_text, args=None, pyflags=("-I", "-B"), use_pfx=True):
        rc, out = run([chk] + (args or ["--registration", reg, "--registration-sha256", sha]), pyflags,
                      pfx if use_pfx else None)
        ok = rc == want_rc and all(t in out for t in want_text)
        res[name] = dict(ok=ok, rc=rc, want_rc=want_rc, tail=out.strip().splitlines()[-3:])
        print(f"[{'ok' if ok else 'FAIL'}] {name}: rc {rc}")

    case("C1_clean_package_OK", 0, ["PACKAGE OK"])
    case("C2_show_prints_registered_numbers", 0, ["REGISTERED NUMBERS", '"max_reads": 30', '"caps_s"'],
         args=["--registration", reg, "--registration-sha256", sha, "--show"])
    case("N1_wrong_registration_sha_R1", 1, ["R1 registration sha256"],
         args=["--registration", reg, "--registration-sha256", "0" * 64])
    v42 = os.path.join(R6, "w14_campaign_v4_2", "campaign_v4_2.json")
    case("N2_v42_registration_does_not_pin_this_package_R2", 1, ["R2 the registration's operator package"],
         args=["--registration", v42, "--registration-sha256",
               "6a727ddac8c7ee1c7619869e24a977f2681a53b5a1e8ab922ef6bca896527df3"])
    extra = os.path.join(pkg, "guide", "ref", "s9_extra.py")
    open(extra, "w").write("print('not pinned')\n")
    case("N3_extra_unpinned_file_R3", 1, ["R3 file not pinned", "s9_extra.py"])
    os.remove(extra)
    tgt = os.path.join(pkg, "guide", "OPERATOR_GUIDE_KO.md")
    orig = open(tgt, "rb").read()
    open(tgt, "ab").write(b"\n<!-- edited -->\n")
    case("N4_edited_file_R3", 1, ["R3 file differs from its pin", "OPERATOR_GUIDE_KO.md"])
    open(tgt, "wb").write(orig)
    pc = os.path.join(pkg, "guide", "ref", "__pycache__")
    os.makedirs(pc)
    open(os.path.join(pc, "hwlib.cpython-311.pyc"), "wb").write(b"\x00" * 16)
    case("N5_pycache_and_pyc_R4", 1, ["R4 bytecode directory", "R4 bytecode file"])
    shutil.rmtree(pc)
    ln = os.path.join(pkg, "secrets", "link_to_rule.json")
    os.symlink(os.path.join(pkg, "secrets", "REBLIND_V4X_RULE.json"), ln)
    case("N6_symlink_R4", 1, ["R4 not a regular file"])
    os.remove(ln)
    case("N7_without_B_and_prefix_R5", 1, ["R5 run this check"], pyflags=("-I",), use_pfx=False)
    case("C3_clean_again_after_restores", 0, ["PACKAGE OK"])
    shutil.rmtree(neg)
    out = dict(format="fix-package-t2/1", python=sys.version.split()[0], cases=res,
               n_cases=len(res), n_ok=sum(1 for v in res.values() if v["ok"]),
               throwaway_package_deleted=not os.path.exists(neg))
    out["ok"] = out["n_ok"] == out["n_cases"] and out["throwaway_package_deleted"]
    json.dump(out, open(a.out, "w"), indent=1, ensure_ascii=False)
    print(json.dumps({k: v for k, v in out.items() if k != "cases"}, indent=1))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
