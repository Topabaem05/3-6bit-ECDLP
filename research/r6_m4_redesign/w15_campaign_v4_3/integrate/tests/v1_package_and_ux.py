#!/usr/bin/env python3
"""v1_package_and_ux.py -- Verification #1 on integrated Campaign v4.3 USER_PACKAGE + DRAFT registration.

Tests:
  Part A: tools/check_user_package.py (--show on real USER_PACKAGE; negative controls R1-R5 on a /tmp mirror)
  Part B: s5_publish.py readback-instance (4 positive + 5 negative controls, zero writes inside real repo)
  Part C: rehearsal_v42.py --phase stubenv + r6stub manual flow (G3, G4, G5/m3, G7, G8 + v4.3 F8 6-stat report)

All scratch lives strictly under --scratch (e.g. /tmp/v43_integrate_v1), outside the repository.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time

PY = sys.executable
HERE = os.path.dirname(os.path.abspath(__file__))
INT = os.path.dirname(HERE)
W15 = os.path.dirname(INT)
R6 = os.path.dirname(W15)
PKG = os.path.join(W15, "USER_PACKAGE")
REG = os.path.join(W15, "campaign_v4_3_DRAFT.json")
REG_SHA_FILE = os.path.join(W15, "campaign_v4_3_DRAFT.sha256")
V42_REG = os.path.join(R6, "w14_campaign_v4_2", "campaign_v4_2.json")
V42_SHA = "6a727ddac8c7ee1c7619869e24a977f2681a53b5a1e8ab922ef6bca896527df3"
NAMES = ("campaign_reblinded.json", "analyst_view.json", "analyst_allowlist.json", "COMMITMENTS.txt")


def sha_file(p: str) -> str:
    with open(p, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def build_mirror(mroot: str) -> tuple[str, str, str]:
    """Create a symlink mirror of research/r6_m4_redesign outside the repo with a real byte copy of USER_PACKAGE."""
    if os.path.exists(mroot):
        shutil.rmtree(mroot)
    mr6 = os.path.join(mroot, "research", "r6_m4_redesign")
    pkg_rel = "w15_campaign_v4_3/USER_PACKAGE"
    mpkg = os.path.join(mr6, pkg_rel)
    for dp, dn, fs in os.walk(R6, followlinks=False):
        rel = os.path.relpath(dp, R6)
        dn[:] = [
            d for d in dn
            if d != "__pycache__"
            and not (rel == "." and d == "verification")
            and os.path.join(rel, d).replace("./", "") != pkg_rel
        ]
        os.makedirs(os.path.join(mr6, rel), exist_ok=True)
        for f in fs:
            if not f.endswith((".pyc", ".pyo")):
                os.symlink(os.path.join(dp, f), os.path.join(mr6, rel, f))
    shutil.copytree(PKG, mpkg, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo"))
    mreg = os.path.join(mr6, "w15_campaign_v4_3", "campaign_v4_3_DRAFT.json")
    return mr6, mpkg, mreg


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--scratch", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    t0 = time.time()

    scr = os.path.abspath(a.scratch)
    os.makedirs(scr, exist_ok=True)
    tmp_dir = os.path.join(scr, "tmp")
    pfx = os.path.join(scr, "empty_pycache")
    os.makedirs(tmp_dir, exist_ok=True)
    os.makedirs(pfx, exist_ok=True)
    os.chmod(pfx, 0o700)

    env = {
        "PATH": "/usr/bin:/bin",
        "HOME": scr,
        "TMPDIR": tmp_dir,
        "OMP_NUM_THREADS": "2",
        "VECLIB_MAXIMUM_THREADS": "2",
        "OPENBLAS_NUM_THREADS": "2",
        "PYTHONDONTWRITEBYTECODE": "1",
    }

    def run_py(args: list[str], pyflags: tuple[str, ...] = ("-I", "-B"), pfx_dir: str | None = pfx) -> tuple[int, str]:
        cmd = [PY, *pyflags] + (["-X", f"pycache_prefix={pfx_dir}"] if pfx_dir else []) + args
        r = subprocess.run(cmd, capture_output=True, text=True, env=env, cwd=scr)
        return r.returncode, r.stdout + r.stderr

    reg_sha = open(REG_SHA_FILE).read().split()[0]
    assert sha_file(REG) == reg_sha

    # ========================================================================= Part A: check_user_package
    part_a = {}
    real_chk = os.path.join(PKG, "tools", "check_user_package.py")

    def case_a(name: str, chk_path: str, want_rc: int, want_text: list[str], args: list[str],
               pyflags: tuple[str, ...] = ("-I", "-B"), pfx_dir: str | None = pfx) -> None:
        rc, out = run_py([chk_path] + args, pyflags=pyflags, pfx_dir=pfx_dir)
        ok = rc == want_rc and all(t in out for t in want_text)
        part_a[name] = dict(ok=ok, rc=rc, want_rc=want_rc, tail=out.strip().splitlines()[-4:])
        print(f"[{'ok' if ok else 'FAIL'}] A/{name}: rc={rc}")

    case_a("C1_real_clean_OK", real_chk, 0, ["PACKAGE OK", "36 regular files checked against 36 pins"],
           ["--registration", REG, "--registration-sha256", reg_sha])
    case_a("C2_real_show_numbers", real_chk, 0, [
        "REGISTERED NUMBERS", '"max_reads": 30', '"t1_min_us": 176.6', '"t2_min_us": 90.6',
        '"F8_do_not_start_counts"', '"first_1": 41', '"fresh_1": 357',
    ], ["--registration", REG, "--registration-sha256", reg_sha, "--show"])

    # Mirror for negative controls (zero writes inside real repo!)
    mroot = os.path.join(scr, "mirror")
    mr6, mpkg, mreg = build_mirror(mroot)
    mchk = os.path.join(mpkg, "tools", "check_user_package.py")
    mv42 = os.path.join(mr6, "w14_campaign_v4_2", "campaign_v4_2.json")

    case_a("C3_mirror_clean_OK", mchk, 0, ["PACKAGE OK"],
           ["--registration", mreg, "--registration-sha256", reg_sha])
    case_a("N1_wrong_reg_sha_R1", mchk, 1, ["R1 registration sha256"],
           ["--registration", mreg, "--registration-sha256", "0" * 64])
    case_a("N2_v42_reg_R2", mchk, 1, ["R2 the registration's operator package"],
           ["--registration", mv42, "--registration-sha256", V42_SHA])

    extra = os.path.join(mpkg, "guide", "ref", "s9_extra.py")
    open(extra, "w").write("print('unpinned')\n")
    case_a("N3_extra_unpinned_file_R3", mchk, 1, ["R3 file not pinned", "s9_extra.py"],
           ["--registration", mreg, "--registration-sha256", reg_sha])
    os.remove(extra)

    tgt = os.path.join(mpkg, "guide", "OPERATOR_GUIDE_KO.md")
    orig = open(tgt, "rb").read()
    open(tgt, "ab").write(b"\n<!-- tamper -->\n")
    case_a("N4_edited_file_R3", mchk, 1, ["R3 file differs from its pin", "OPERATOR_GUIDE_KO.md"],
           ["--registration", mreg, "--registration-sha256", reg_sha])
    open(tgt, "wb").write(orig)

    pc = os.path.join(mpkg, "guide", "ref", "__pycache__")
    os.makedirs(pc)
    open(os.path.join(pc, "hwlib.cpython-311.pyc"), "wb").write(b"\x00" * 16)
    case_a("N5_pycache_and_pyc_R4", mchk, 1, ["R4 bytecode directory", "R4 bytecode file"],
           ["--registration", mreg, "--registration-sha256", reg_sha])
    shutil.rmtree(pc)

    ln = os.path.join(mpkg, "secrets", "link_to_rule.json")
    os.symlink(os.path.join(mpkg, "secrets", "REBLIND_V4X_RULE.json"), ln)
    case_a("N6_symlink_R4", mchk, 1, ["R4 not a regular file"],
           ["--registration", mreg, "--registration-sha256", reg_sha])
    os.remove(ln)

    case_a("N7_without_B_and_prefix_R5", mchk, 1, ["R5 run this check"],
           ["--registration", mreg, "--registration-sha256", reg_sha], pyflags=("-I",), pfx_dir=None)

    nonempty_pfx = os.path.join(scr, "nonempty_pycache")
    os.makedirs(nonempty_pfx, exist_ok=True)
    open(os.path.join(nonempty_pfx, "stale.pyc"), "wb").write(b"\x00")
    case_a("N8_nonempty_pycache_prefix_R5", mchk, 1, ["R5 pycache_prefix directory"],
           ["--registration", mreg, "--registration-sha256", reg_sha], pfx_dir=nonempty_pfx)

    case_a("C4_mirror_clean_after_restores", mchk, 0, ["PACKAGE OK"],
           ["--registration", mreg, "--registration-sha256", reg_sha])

    # ========================================================================= Part B: readback-instance
    part_b = {}
    inst = os.path.join(scr, "inst")
    rc, out = run_py([os.path.join(PKG, "secrets", "reblind_v4x.py"), "prepare",
                      "--registration", REG, "--registration-sha256", reg_sha, "--out", inst])
    assert rc == 0, out[-1200:]
    derived = json.load(open(os.path.join(inst, "INSTANCE.json")))["derived_sha256"]

    rb0 = os.path.join(scr, "rb0")
    os.makedirs(rb0, exist_ok=True)
    for n in NAMES:
        shutil.copyfile(os.path.join(inst, "public", n), os.path.join(rb0, n))

    s5 = os.path.join(PKG, "guide", "ref", "s5_publish.py")
    ms5 = os.path.join(mpkg, "guide", "ref", "s5_publish.py")

    def case_b(name: str, script: str, want_rc: int, want: list[str], args: list[str]) -> None:
        rc, out = run_py([script, "readback-instance"] + args)
        ok = rc == want_rc and all(t in out for t in want)
        part_b[name] = dict(ok=ok, rc=rc, want_rc=want_rc, tail=out.strip().splitlines()[-3:])
        print(f"[{'ok' if ok else 'FAIL'}] B/{name}: rc={rc}")

    for n in NAMES:
        want = ["READ-BACK OK"] + ([f"--campaign-sha256 {derived}"] if n == "campaign_reblinded.json" else [])
        case_b(f"C_{n}", s5, 0, want, ["--instance", inst, "--downloaded", os.path.join(rb0, n)])

    bad = os.path.join(rb0, "COMMITMENTS.txt")
    open(bad, "a").write("x\n")
    case_b("N1_changed_download_fails", s5, 1, ["READ-BACK FAILED"], ["--instance", inst, "--downloaded", bad])
    case_b("N2_local_inside_INST_refused", s5, 1, ["inside $INST"],
           ["--instance", inst, "--downloaded", os.path.join(inst, "public", "analyst_view.json")])

    # Test inside-repo refusal using the mirror repo (zero writes in real repo!)
    minst = os.path.join(scr, "minst")
    rc, out = run_py([os.path.join(mpkg, "secrets", "reblind_v4x.py"), "prepare",
                      "--registration", mreg, "--registration-sha256", reg_sha, "--out", minst])
    assert rc == 0, out[-1200:]
    in_mrepo = os.path.join(mr6, "w15_campaign_v4_3", "tmp_rb_probe")
    os.makedirs(in_mrepo, exist_ok=True)
    shutil.copyfile(os.path.join(minst, "public", "analyst_view.json"), os.path.join(in_mrepo, "analyst_view.json"))
    case_b("N3_download_inside_repo_refused", ms5, 1, ["inside the research repository"],
           ["--instance", minst, "--downloaded", os.path.join(in_mrepo, "analyst_view.json")])
    shutil.rmtree(in_mrepo)

    other = os.path.join(rb0, "RUN_FILES.sha256")
    open(other, "w").write("0" * 64 + "\n")
    case_b("N4_unknown_name_refused", s5, 1, ["is not one of the instance's public files"],
           ["--instance", inst, "--downloaded", other])
    case_b("N5_missing_instance_refused", s5, 1, ["REFUSED"],
           ["--downloaded", os.path.join(rb0, "analyst_view.json")])

    # ========================================================================= Part C: stubenv + UX + F8 probe
    part_c = {}
    G = os.path.join(PKG, "guide", "ref")
    stub_base = os.path.join(scr, "stub_base")
    rc, out = run_py([os.path.join(G, "rehearsal_v42.py"), "--base", stub_base,
                      "--registration", REG, "--registration-sha256", reg_sha, "--phase", "stubenv"])
    m = re.search(r'r6stub\(\)\s*\{\s*"\$PY"\s+-I\s+-B\s+(\S+)\s+--stub-path\s+(\S+)\s+"\$@";\s*\}', out)
    ok_g3 = rc == 0 and m is not None and "STUB ENV READY" in out
    part_c["G3_stubenv_prints_verified_r6stub"] = dict(ok=ok_g3, rc=rc, matched_fn=bool(m),
                                                       tail=out.strip().splitlines()[-3:])
    print(f"[{'ok' if ok_g3 else 'FAIL'}] C/G3_stubenv_prints_verified_r6stub: rc={rc}")
    assert m is not None, out
    launcher_path, stub_dir = m.group(1), m.group(2)

    def run_stub(args: list[str]) -> tuple[int, str]:
        cmd = [PY, "-I", "-B", launcher_path, "--stub-path", stub_dir] + args
        r = subprocess.run(cmd, capture_output=True, text=True, env=env, cwd=scr)
        return r.returncode, r.stdout + r.stderr

    # G4 (a): non-rehearsal workspace via r6stub -> clear STUB refusal
    ws_hw_stub = os.path.join(scr, "ws_hw_stub")
    rc, out = run_stub([os.path.join(G, "s0_preflight.py"), "--ws", ws_hw_stub,
                        "--instance", inst, "--campaign-sha256", derived])
    ok_g4a = (rc == 1 and "the imported qiskit_ibm_runtime is the rehearsal STUB" in out
              and "guide 1.1" in out and "guide 1.2 (d)" in out and not os.path.exists(ws_hw_stub))
    part_c["G4_stub_without_rehearsal_clear_refusal"] = dict(ok=ok_g4a, rc=rc, tail=out.strip().splitlines()[-3:])
    print(f"[{'ok' if ok_g4a else 'FAIL'}] C/G4_stub_without_rehearsal_clear_refusal: rc={rc}")

    # G4 (b): non-rehearsal workspace in research venv (no qiskit-ibm-runtime) -> clear refusal
    ws_hw_novenv = os.path.join(scr, "ws_hw_novenv")
    rc, out = run_py([os.path.join(G, "s0_preflight.py"), "--ws", ws_hw_novenv,
                      "--instance", inst, "--campaign-sha256", derived])
    ok_g4b = (rc == 1 and "qiskit-ibm-runtime is not installed" in out
              and "guide 1.1" in out and not os.path.exists(ws_hw_novenv))
    part_c["G4_missing_runtime_clear_refusal"] = dict(ok=ok_g4b, rc=rc, tail=out.strip().splitlines()[-3:])
    print(f"[{'ok' if ok_g4b else 'FAIL'}] C/G4_missing_runtime_clear_refusal: rc={rc}")

    # G3 manual preflight via r6stub with --rehearsal
    ws = os.path.join(scr, "ws_manual")
    rc, out = run_stub([os.path.join(G, "s0_preflight.py"), "--ws", ws, "--rehearsal",
                        "--instance", inst, "--campaign-sha256", derived])
    ok_g3_pf = rc == 0 and "PREFLIGHT OK" in out
    part_c["G3_r6stub_preflight_rehearsal_OK"] = dict(ok=ok_g3_pf, rc=rc, tail=out.strip().splitlines()[-2:])
    print(f"[{'ok' if ok_g3_pf else 'FAIL'}] C/G3_r6stub_preflight_rehearsal_OK: rc={rc}")

    # G5 / G7: s5_publish list
    rc, out = run_stub([os.path.join(G, "s5_publish.py"), "--ws", ws, "list"])
    ok_g5 = (rc == 0 and all(f in out for f in (
        "campaign_reblinded.json", "analyst_view.json", "analyst_allowlist.json", "COMMITMENTS.txt",
        "refetch_A.json", "refetch_B.json", "r6py $G/s5_publish.py")) and "$PY -I" not in out)
    part_c["G5_s5_publish_list"] = dict(ok=ok_g5, rc=rc, n_lines=len(out.strip().splitlines()))
    print(f"[{'ok' if ok_g5 else 'FAIL'}] C/G5_s5_publish_list: rc={rc}")

    # m3: shots_PRE.sha256 readback record-only
    sh_pre = os.path.join(ws, "publish", "shots_PRE.sha256")
    open(sh_pre, "w").write("0" * 64 + "  shots_PRE.json\n")
    rb = os.path.join(ws, "readback")
    os.makedirs(rb, exist_ok=True)
    shutil.copyfile(sh_pre, os.path.join(rb, "shots_PRE.sha256"))
    rc, out = run_stub([os.path.join(G, "s5_publish.py"), "--ws", ws, "readback",
                        "--downloaded", os.path.join(rb, "shots_PRE.sha256")])
    ok_m3 = rc == 0 and "READ-BACK OK" in out and "record only" in out and "--public-file" not in out
    part_c["m3_shots_PRE_readback_record_only"] = dict(ok=ok_m3, rc=rc, tail=out.strip().splitlines()[-2:])
    print(f"[{'ok' if ok_m3 else 'FAIL'}] C/m3_shots_PRE_readback_record_only: rc={rc}")

    # G8 + F8 6-stat check: s3_probe P1 fetch & P2 skip
    rf_sha = sha_file(os.path.join(ws, "publish", "RUN_FILES.sha256"))
    for cmd_args in (
        [os.path.join(G, "s3_probe.py"), "--ws", ws, "declare", "--set", "P1,P2"],
        [os.path.join(G, "s3_probe.py"), "--ws", ws, "build", "--job", "P1", "--backend", "ibm_kingston", "--qubit", "38"],
        [os.path.join(G, "s3_probe.py"), "--ws", ws, "submit", "--job", "P1", "--backend", "ibm_kingston",
         "--confirm", "P1", "--public-run-files", rf_sha],
    ):
        rc, out = run_stub(cmd_args)
        assert rc == 0, out[-1200:]

    rc, out = run_stub([os.path.join(G, "s3_probe.py"), "--ws", ws, "fetch", "--job", "P1"])
    p1_pub_path = os.path.join(ws, "publish", "probe_P1.json")
    p1_op_path = os.path.join(ws, "operator", "probe", "P1_report.json")
    p1_pub_sha = sha_file(p1_pub_path)
    p1_op_sha = sha_file(p1_op_path)
    p1_op_rep = json.load(open(p1_op_path))
    f8_blk = ((p1_op_rep.get("report") or {}).get("checks") or {}).get("F8_mcm_readout_control") or {}
    f8_counts = f8_blk.get("counts") or {}
    has_6_stats = (
        sorted(f8_counts.keys()) == ["first_0", "first_1", "fresh_0", "fresh_1", "pooled_0", "pooled_1"]
        and f8_blk.get("do_not_start_counts", {}).get("first_1") == 41
        and f8_blk.get("other_placement_counts", {}).get("fresh_1") == 250
    )
    ok_g8_p1 = (rc == 0 and f"PUBLISH NOW: publish/probe_P1.json (sha256 {p1_pub_sha})" in out
                and p1_pub_sha != p1_op_sha and has_6_stats)
    part_c["G8_and_F8_probe_P1_fetch"] = dict(
        ok=ok_g8_p1, rc=rc, publish_sha=p1_pub_sha, operator_sha_differs=p1_pub_sha != p1_op_sha,
        has_6_f8_stats=has_6_stats, f8_counts=f8_counts, tail=out.strip().splitlines()[-2:])
    print(f"[{'ok' if ok_g8_p1 else 'FAIL'}] C/G8_and_F8_probe_P1_fetch: rc={rc}")

    rc, out = run_stub([os.path.join(G, "s3_probe.py"), "--ws", ws, "skip", "--job", "P2"])
    p2_pub_sha = sha_file(os.path.join(ws, "publish", "probe_P2.json"))
    ok_g8_p2 = rc == 0 and f"PUBLISH NOW: publish/probe_P2.json (sha256 {p2_pub_sha})" in out
    part_c["G8_probe_P2_skip"] = dict(ok=ok_g8_p2, rc=rc, publish_sha=p2_pub_sha, tail=out.strip().splitlines()[-2:])
    print(f"[{'ok' if ok_g8_p2 else 'FAIL'}] C/G8_probe_P2_skip: rc={rc}")

    # G7: pycache_prefix empty and no leftover r6_pyc_* temp dirs
    left_tmp = [d for d in os.listdir(tmp_dir) if d.startswith("r6_pyc_")]
    ok_g7 = len(os.listdir(pfx)) == 0 and len(left_tmp) == 0
    part_c["G7_pycache_and_tmpdir_clean"] = dict(ok=ok_g7, pycache_files=len(os.listdir(pfx)), left_tmp=len(left_tmp))
    print(f"[{'ok' if ok_g7 else 'FAIL'}] C/G7_pycache_and_tmpdir_clean")

    # Summary
    n_a, ok_a = len(part_a), sum(v["ok"] for v in part_a.values())
    n_b, ok_b = len(part_b), sum(v["ok"] for v in part_b.values())
    n_c, ok_c = len(part_c), sum(v["ok"] for v in part_c.values())
    summary = dict(
        format="v43-integrate-v1/1",
        python=sys.version.split()[0],
        draft_sha256=reg_sha,
        part_a_check_user_package=dict(n_cases=n_a, n_ok=ok_a, ok=ok_a == n_a, cases=part_a),
        part_b_readback_instance=dict(n_cases=n_b, n_ok=ok_b, ok=ok_b == n_b, cases=part_b),
        part_c_stubenv_and_ux=dict(n_cases=n_c, n_ok=ok_c, ok=ok_c == n_c, cases=part_c),
        n_total=n_a + n_b + n_c,
        n_ok=ok_a + ok_b + ok_c,
        ok=(ok_a == n_a and ok_b == n_b and ok_c == n_c),
        seconds=round(time.time() - t0, 2),
    )
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w", encoding="utf-8") as fh:
        json.dump(summary, fh, indent=1, ensure_ascii=False)
    print(json.dumps({
        "ok": summary["ok"],
        "A": f"{ok_a}/{n_a}",
        "B": f"{ok_b}/{n_b}",
        "C": f"{ok_c}/{n_c}",
        "seconds": summary["seconds"],
    }, indent=1))
    return 0 if summary["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
