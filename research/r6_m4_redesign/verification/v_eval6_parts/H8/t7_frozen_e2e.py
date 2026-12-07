#!/usr/bin/env python3
"""Independent V-eval6 H8 Test 7: Frozen v4.3 End-to-End Happy + Fault Chain Check (s0_preflight -> s6_package)."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys

R6 = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
REG_V43 = os.path.join(R6, "w15_campaign_v4_3/campaign_v4_3.json")
REG_V43_SHA = "668b8444aa1ed8e2acc5078b9cdb19bd6738a88a9ead205f667c228e5935fb48"
PKG = os.path.join(R6, "w15_campaign_v4_3/USER_PACKAGE")
G = os.path.join(PKG, "guide/ref")
LAUNCHER = os.path.join(G, "verified_run.py")
PY = sys.executable
TMP_DIR = "/tmp/v43_eval6_h8_e2e"
OUT_JSON = os.path.join(R6, "verification/v_eval6_parts/H8/out/t7_frozen_e2e.json")


def sha256_file(p: str) -> str:
    with open(p, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def load_json(p: str):
    with open(p) as fh:
        return json.load(fh)


def load_mod(path: str, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    with open(path, "rb") as fh:
        exec(compile(fh.read(), path, "exec"), mod.__dict__)
    return mod


def run_raw(cmd: list[str], expect: int | None = 0):
    env = {
        "PATH": "/usr/bin:/bin",
        "OMP_NUM_THREADS": "2",
        "VECLIB_MAXIMUM_THREADS": "2",
        "OPENBLAS_NUM_THREADS": "2",
        "HOME": os.environ.get("HOME", "/tmp"),
        "PYTHONDONTWRITEBYTECODE": "1",
    }
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=TMP_DIR, env=env)
    out = (r.stdout + "\n" + r.stderr).strip()
    if expect is not None and r.returncode != expect:
        raise RuntimeError(f"Command failed (exit={r.returncode}, expect={expect}): {' '.join(cmd[-6:])}\n{out[-1200:]}")
    return r.returncode, out


def run_cli(script_path: str, args: list[str], stub: str | None = None, expect: int | None = 0):
    cmd = [PY, "-I", "-B", LAUNCHER]
    if stub:
        cmd += ["--stub-path", stub]
    cmd += [script_path] + args
    return run_raw(cmd, expect=expect)


def readback_step(ws: str, name: str, stub: str | None = None) -> str:
    rb = os.path.join(ws, "readback")
    os.makedirs(rb, exist_ok=True)
    dst = os.path.join(rb, name)
    shutil.copyfile(os.path.join(ws, "publish", name), dst)
    run_cli(os.path.join(G, "s5_publish.py"), ["--ws", ws, "readback", "--downloaded", dst], stub=stub, expect=0)
    return dst


def main() -> int:
    if os.path.exists(TMP_DIR):
        shutil.rmtree(TMP_DIR)
    os.makedirs(TMP_DIR, mode=0o700)

    sigma_chmod_restore = []
    try:
        # 1. check_user_package.py --show on frozen registration:
        #    (a) refused without -X pycache_prefix=<empty 0700 dir> (R5), (b) PACKAGE OK with it!
        rc_pkg_no_pfx, out_pkg_no_pfx = run_raw([
            PY, "-I", "-B", os.path.join(PKG, "tools/check_user_package.py"),
            "--registration", REG_V43, "--registration-sha256", REG_V43_SHA, "--show"
        ], expect=1)
        pyc_dir = os.path.join(TMP_DIR, "empty_pyc_prefix")
        os.makedirs(pyc_dir, mode=0o700)
        rc_pkg, out_pkg = run_raw([
            PY, "-I", "-B", "-X", f"pycache_prefix={pyc_dir}",
            os.path.join(PKG, "tools/check_user_package.py"),
            "--registration", REG_V43, "--registration-sha256", REG_V43_SHA, "--show"
        ], expect=0)
        pkg_check = {
            "ok": (
                rc_pkg_no_pfx == 1
                and "PACKAGE REFUSED" in out_pkg_no_pfx
                and rc_pkg == 0
                and "PACKAGE OK" in out_pkg
                and "36" in out_pkg
                and len(os.listdir(pyc_dir)) == 0
            ),
            "refused_without_pycache_prefix": rc_pkg_no_pfx == 1,
            "exit_with_pycache_prefix": rc_pkg,
            "pycache_prefix_still_empty": len(os.listdir(pyc_dir)) == 0,
            "summary_line": (out_pkg.splitlines() or [""])[-1][:240],
        }

        # 2. Re-blind throwaway instance 1 from frozen v4.3 + verify derive_check & H7 circuit invariance
        inst1 = os.path.join(TMP_DIR, "inst1")
        run_cli(os.path.join(PKG, "secrets/reblind_v4x.py"), [
            "prepare", "--registration", REG_V43, "--registration-sha256", REG_V43_SHA, "--out", inst1
        ], expect=0)
        inst1_meta = load_json(os.path.join(inst1, "INSTANCE.json"))
        d1_sha = inst1_meta["derived_sha256"]

        derive_modes = {}
        for mode in ("public", "psi", "operator"):
            rc_d, _ = run_cli(os.path.join(PKG, "secrets/derive_check.py"), [
                "--instance", inst1, "--mode", mode
            ], expect=0)
            derive_modes[mode] = (rc_d == 0)

        # Verify H7 re-blind circuit invariance: every re-blinded circuit differs from w8 base ONLY on "// file id:" line
        base_man = load_json(os.path.join(R6, "w8_hdirect/qasm/manifest.json"))
        rx_id = re.compile(r"(?m)^// file id: [A-Za-z0-9]+$")
        base_bodies = {}
        for e in base_man["circuits"]:
            txt = open(os.path.join(R6, "w8_hdirect", e["file"])).read()
            body = rx_id.sub("", txt)
            base_bodies.setdefault(e["role"], set()).add(hashlib.sha256(body.encode()).hexdigest())
        inst_man = load_json(os.path.join(inst1, "operator/manifest.json"))
        reblind_body_matches = 0
        for e in inst_man["circuits"]:
            txt = open(os.path.join(inst1, "operator", e["file"])).read()
            body_h = hashlib.sha256(rx_id.sub("", txt).encode()).hexdigest()
            if body_h in base_bodies.get(e["role"], set()) and txt.count(f"// file id: {e['id']}") == 1:
                reblind_body_matches += 1
        reblind_invariance_ok = (reblind_body_matches == len(inst_man["circuits"]) == 13)

        # s5_publish readback-instance on all 4 public instance files
        rb0 = os.path.join(TMP_DIR, "rb0")
        os.makedirs(rb0)
        pub_dir = os.path.join(inst1, "public")
        rc_rb0 = 0
        for fn in ("campaign_reblinded.json", "analyst_view.json", "analyst_allowlist.json", "COMMITMENTS.txt"):
            dst = os.path.join(rb0, fn)
            shutil.copyfile(os.path.join(pub_dir, fn), dst)
            rc_i, _ = run_cli(os.path.join(G, "s5_publish.py"), [
                "readback-instance", "--instance", inst1, "--downloaded", dst
            ], expect=0)
            rc_rb0 |= rc_i

        # 3. Full Happy Path: s0_preflight -> s6_package
        STUB = load_mod(os.path.join(G, "stub_runtime_src.py"), "stub_src_t7")
        stub1 = os.path.join(TMP_DIR, "stub1")
        os.makedirs(stub1)
        STUB.write(stub1, {
            "version": "0.51.0",
            "pending_reads": {"P1": 1, "A": 1},
            "usage_pending_reads": {"P1": 1, "PRE": 1},
        })

        ws1 = os.path.join(TMP_DIR, "ws_happy")
        steps_happy = []

        def step(tag, script, args, expect=0):
            rc, _ = run_cli(os.path.join(G, script), args, stub=stub1, expect=expect)
            steps_happy.append({"tag": tag, "script": script, "exit": rc, "expected": expect, "ok": rc == expect})

        step("s0_preflight", "s0_preflight.py", ["--ws", ws1, "--rehearsal", "--instance", inst1, "--campaign-sha256", d1_sha])
        rfh1 = sha256_file(readback_step(ws1, "RUN_FILES.sha256", stub1))
        step("api_smoke_offline", "api_smoke.py", ["--ws", ws1, "offline"])
        step("api_smoke_account", "api_smoke.py", ["--ws", ws1, "account"])
        step("s2_backend_list", "s2_backend.py", ["--ws", ws1, "--list"])
        step("s2_backend_kingston", "s2_backend.py", ["--ws", ws1, "--backend", "ibm_kingston"])
        snap1 = sorted(f for f in os.listdir(os.path.join(ws1, "operator")) if f.startswith("calib_ibm_kingston"))[-1]
        step("s4a_layout", "s4a_layout.py", ["--ws", ws1, "--snapshot", os.path.join(ws1, "operator", snap1)])
        step("s4b_prepare", "s4b_prepare.py", ["--ws", ws1, "--backend", "ibm_kingston"])
        step("s4c_audit_A", "s4c_audit.py", ["--ws", ws1, "--job", "A"])
        step("s4c_audit_B", "s4c_audit.py", ["--ws", ws1, "--job", "B"])
        step("s4p_order_check", "s4p_order.py", ["--ws", ws1, "check"])

        # Probes P1, P1b, P2
        step("s3_probe_declare", "s3_probe.py", ["--ws", ws1, "declare", "--set", "P1,P1b,P2"])
        for pj in ("P1", "P1b", "P2"):
            step(f"s3_probe_build_{pj}", "s3_probe.py", ["--ws", ws1, "build", "--job", pj, "--backend", "ibm_kingston"])
        step("s3_probe_submit_P1", "s3_probe.py", [
            "--ws", ws1, "submit", "--job", "P1", "--backend", "ibm_kingston", "--confirm", "P1", "--public-run-files", rfh1
        ])
        step("s3_probe_fetch_P1_pending", "s3_probe.py", ["--ws", ws1, "fetch", "--job", "P1"], expect=3)
        step("s3_probe_fetch_P1_usage_pending", "s3_probe.py", ["--ws", ws1, "fetch", "--job", "P1"], expect=4)
        step("s3_probe_usage_P1_pass", "s3_probe.py", ["--ws", ws1, "usage", "--job", "P1"], expect=0)
        for pj in ("P1b", "P2"):
            step(f"s3_probe_submit_{pj}", "s3_probe.py", [
                "--ws", ws1, "submit", "--job", pj, "--backend", "ibm_kingston", "--confirm", pj, "--public-run-files", rfh1
            ])
            step(f"s3_probe_fetch_{pj}", "s3_probe.py", ["--ws", ws1, "fetch", "--job", pj])

        # Calibration Pre-Job PRE
        step("s3c_calib_build", "s3c_calib.py", ["--ws", ws1, "build", "--backend", "ibm_kingston"])
        step("s4c_audit_PRE", "s4c_audit.py", ["--ws", ws1, "--job", "PRE"])
        step("s3c_calib_submit", "s3c_calib.py", [
            "--ws", ws1, "submit", "--backend", "ibm_kingston", "--confirm", "PRE", "--public-run-files", rfh1
        ])
        step("s3c_calib_fetch_usage_pending", "s3c_calib.py", ["--ws", ws1, "fetch"], expect=4)
        step("s3c_calib_eval_refused_pending", "s3c_calib.py", ["--ws", ws1, "evaluate"], expect=1)
        step("s3c_calib_usage_complete", "s3c_calib.py", ["--ws", ws1, "usage"])
        step("s3c_calib_evaluate_START", "s3c_calib.py", ["--ws", ws1, "evaluate"])

        # Job A
        step("s4d_plan_A", "s4d_submit.py", ["--ws", ws1, "plan", "--job", "A"])
        step("s4d_submit_A", "s4d_submit.py", ["--ws", ws1, "submit", "--job", "A", "--confirm", "A", "--public-run-files", rfh1])
        step("s4e_fetch_A_pending", "s4e_fetch.py", ["--ws", ws1, "fetch", "--job", "A"], expect=3)
        step("s4e_fetch_A_done", "s4e_fetch.py", ["--ws", ws1, "fetch", "--job", "A"])
        step("s4f_prepare_A", "s4f_analyst.py", ["--ws", ws1, "prepare", "--job", "A"])
        step("s4f_run_A", "s4f_analyst.py", ["--ws", ws1, "run", "--job", "A"])
        rb1_cA = readback_step(ws1, "commitments_A.txt", stub1)
        rb1_sA = readback_step(ws1, "shots_A.sha256", stub1)
        step("s4g_refetch_A", "s4g_referee.py", ["--ws", ws1, "refetch", "--job", "A", "--public-file", rb1_sA])
        step("s4g_gate_A", "s4g_referee.py", ["--ws", ws1, "gate", "--public-file", rb1_cA, "--public-file", rb1_sA])
        nxtB = load_json(os.path.join(ws1, "operator/next_cap_B.json"))

        # Job B
        step("s4p_order_release", "s4p_order.py", ["--ws", ws1, "release"])
        step("s4d_submit_B", "s4d_submit.py", ["--ws", ws1, "submit", "--job", "B", "--confirm", "B", "--public-run-files", rfh1])
        step("s4e_fetch_B", "s4e_fetch.py", ["--ws", ws1, "fetch", "--job", "B"])
        step("s4f_prepare_B", "s4f_analyst.py", ["--ws", ws1, "prepare", "--job", "B"])
        step("s4f_run_B", "s4f_analyst.py", ["--ws", ws1, "run", "--job", "B"])
        rb1_cB = readback_step(ws1, "commitments_B.txt", stub1)
        rb1_sB = readback_step(ws1, "shots_B.sha256", stub1)
        step("s4p_order_verify", "s4p_order.py", ["--ws", ws1, "verify"])
        step("s4g_refetch_B", "s4g_referee.py", ["--ws", ws1, "refetch", "--job", "B", "--public-file", rb1_sB])
        step("s4g_final", "s4g_referee.py", [
            "--ws", ws1, "final",
            "--public-file", rb1_cA, "--public-file", rb1_sA,
            "--public-file", rb1_cB, "--public-file", rb1_sB,
        ])
        step("s4p_order_open", "s4p_order.py", ["--ws", ws1, "open"])
        step("s6_package", "s6_package.py", ["--ws", ws1])
        step("s0_preflight_recheck", "s0_preflight.py", ["--ws", ws1, "--recheck"])

        out1 = load_json(os.path.join(ws1, "publish/outcome.json"))
        hy1 = load_json(os.path.join(ws1, "return/sigma_hygiene.json"))
        lk1 = load_json(os.path.join(ws1, "return/leakscan_public.json"))

        # Verify burned-instance refusal on inst1 after final verdict!
        ws1_reuse = os.path.join(TMP_DIR, "ws_happy_reuse")
        rc_burn, out_burn = run_cli(os.path.join(G, "s0_preflight.py"), [
            "--ws", ws1_reuse, "--rehearsal", "--instance", inst1, "--campaign-sha256", d1_sha
        ], stub=stub1, expect=1)

        happy_summary = {
            "ok": (
                all(s["ok"] for s in steps_happy)
                and nxtB.get("action") == "SUBMIT"
                and out1["outcome"] == "success"
                and out1["n_certified_correct"] == 10
                and out1["n_false_reported"] == 0
                and out1["randomisation"]["p"] == "1/3628800"
                and hy1["hygiene"]["n_findings"] == 0
                and hy1["leakscan_exit"] == 0
                and lk1.get("n_findings", lk1.get("findings_count", 0)) == 0
                and rc_burn == 1
                and "BURNED" in out_burn.upper()
            ),
            "n_steps": len(steps_happy),
            "n_steps_ok": sum(s["ok"] for s in steps_happy),
            "gate_next_action": nxtB.get("action"),
            "rolled_cap_B_s": nxtB.get("cap_s"),
            "outcome": out1["outcome"],
            "n_certified_correct": out1["n_certified_correct"],
            "n_false_reported": out1["n_false_reported"],
            "randomisation_p": out1["randomisation"]["p"],
            "sigma_hygiene_findings": hy1["hygiene"]["n_findings"],
            "leakscan_exit": hy1["leakscan_exit"],
            "burned_instance_refused": (rc_burn == 1 and "BURNED" in out_burn.upper()),
        }

        # 4. Stopped-Attempt Fault Chain (inst2 -> Job A canary fault -> Gate STOP -> Close-out & Package with SIGMA chmod 000)
        inst2 = os.path.join(TMP_DIR, "inst2")
        run_cli(os.path.join(PKG, "secrets/reblind_v4x.py"), [
            "prepare", "--registration", REG_V43, "--registration-sha256", REG_V43_SHA, "--out", inst2
        ], expect=0)
        d2_sha = load_json(os.path.join(inst2, "INSTANCE.json"))["derived_sha256"]

        stub2 = os.path.join(TMP_DIR, "stub2")
        os.makedirs(stub2)
        # Inject canary failure on CALA in Job A (modal cell shifted to 0 -> triggers CANARY_FAILURE -> gate STOP)
        STUB.write(stub2, {
            "version": "0.51.0",
            "pending_reads": {},
            "usage_pending_reads": {},
            "inject": {"A": [{"pub": "CALA", "frac": 0.9, "cell": 0}]},
        })
        ws2 = os.path.join(TMP_DIR, "ws_stop")
        run_cli(os.path.join(G, "s0_preflight.py"), [
            "--ws", ws2, "--rehearsal", "--instance", inst2, "--campaign-sha256", d2_sha
        ], stub=stub2)
        rfh2 = sha256_file(readback_step(ws2, "RUN_FILES.sha256", stub2))
        run_cli(os.path.join(G, "s2_backend.py"), ["--ws", ws2, "--backend", "ibm_kingston"], stub=stub2)
        snap2 = sorted(f for f in os.listdir(os.path.join(ws2, "operator")) if f.startswith("calib_ibm_kingston"))[-1]
        run_cli(os.path.join(G, "s4a_layout.py"), ["--ws", ws2, "--snapshot", os.path.join(ws2, "operator", snap2)], stub=stub2)
        run_cli(os.path.join(G, "s4b_prepare.py"), ["--ws", ws2, "--backend", "ibm_kingston"], stub=stub2)
        run_cli(os.path.join(G, "s4c_audit.py"), ["--ws", ws2, "--job", "A"], stub=stub2)
        run_cli(os.path.join(G, "s4c_audit.py"), ["--ws", ws2, "--job", "B"], stub=stub2)
        run_cli(os.path.join(G, "s3_probe.py"), ["--ws", ws2, "declare", "--set", "P1"], stub=stub2)
        run_cli(os.path.join(G, "s3_probe.py"), ["--ws", ws2, "build", "--job", "P1", "--backend", "ibm_kingston"], stub=stub2)
        run_cli(os.path.join(G, "s3_probe.py"), [
            "--ws", ws2, "submit", "--job", "P1", "--backend", "ibm_kingston", "--confirm", "P1", "--public-run-files", rfh2
        ], stub=stub2)
        run_cli(os.path.join(G, "s3_probe.py"), ["--ws", ws2, "fetch", "--job", "P1"], stub=stub2)
        run_cli(os.path.join(G, "s3c_calib.py"), ["--ws", ws2, "build", "--backend", "ibm_kingston"], stub=stub2)
        run_cli(os.path.join(G, "s4c_audit.py"), ["--ws", ws2, "--job", "PRE"], stub=stub2)
        run_cli(os.path.join(G, "s3c_calib.py"), [
            "--ws", ws2, "submit", "--backend", "ibm_kingston", "--confirm", "PRE", "--public-run-files", rfh2
        ], stub=stub2)
        run_cli(os.path.join(G, "s3c_calib.py"), ["--ws", ws2, "fetch"], stub=stub2)
        run_cli(os.path.join(G, "s3c_calib.py"), ["--ws", ws2, "evaluate"], stub=stub2)
        run_cli(os.path.join(G, "s4d_submit.py"), [
            "--ws", ws2, "submit", "--job", "A", "--confirm", "A", "--public-run-files", rfh2
        ], stub=stub2)
        run_cli(os.path.join(G, "s4e_fetch.py"), ["--ws", ws2, "fetch", "--job", "A"], stub=stub2)
        run_cli(os.path.join(G, "s4f_analyst.py"), ["--ws", ws2, "prepare", "--job", "A"], stub=stub2)
        run_cli(os.path.join(G, "s4f_analyst.py"), ["--ws", ws2, "run", "--job", "A"], stub=stub2)
        rb2_cA = readback_step(ws2, "commitments_A.txt", stub2)
        rb2_sA = readback_step(ws2, "shots_A.sha256", stub2)
        run_cli(os.path.join(G, "s4g_referee.py"), ["--ws", ws2, "refetch", "--job", "A", "--public-file", rb2_sA], stub=stub2)
        run_cli(os.path.join(G, "s4g_referee.py"), [
            "--ws", ws2, "gate", "--public-file", rb2_cA, "--public-file", rb2_sA
        ], stub=stub2)
        g2 = load_json(os.path.join(ws2, "publish/gate_A.json"))

        # Make SIGMA physically unreadable (chmod 000) before close-out final and s6_package!
        sig_dir2 = os.path.join(inst2, "referee_sigma")
        for fn in os.listdir(sig_dir2):
            fp = os.path.join(sig_dir2, fn)
            sigma_chmod_restore.append((fp, os.stat(fp).st_mode & 0o777))
            os.chmod(fp, 0)

        run_cli(os.path.join(G, "s4g_referee.py"), [
            "--ws", ws2, "final", "--public-file", rb2_cA, "--public-file", rb2_sA
        ], stub=stub2, expect=0)
        run_cli(os.path.join(G, "s6_package.py"), ["--ws", ws2], stub=stub2, expect=0)

        # Restore SIGMA permissions
        for fp, mode in sigma_chmod_restore:
            os.chmod(fp, mode)
        sigma_chmod_restore.clear()

        out2 = load_json(os.path.join(ws2, "publish/outcome.json"))
        hy2 = load_json(os.path.join(ws2, "return/sigma_hygiene.json"))
        opened2 = os.path.exists(os.path.join(ws2, "referee_sealed/opened_map.json"))

        # Verify inst2 is STILL REUSABLE (SIGMA was never opened, Job B never submitted)
        ws2_reuse = os.path.join(TMP_DIR, "ws_stop_reuse")
        rc_reuse_ok, _ = run_cli(os.path.join(G, "s0_preflight.py"), [
            "--ws", ws2_reuse, "--rehearsal", "--instance", inst2, "--campaign-sha256", d2_sha
        ], stub=stub2, expect=0)

        # Record user burn -> subsequent preflight on inst2 MUST BE REFUSED!
        run_cli(os.path.join(G, "s6_package.py"), [
            "--ws", ws2, "--record-burn", "V-eval6 H8 test burn"
        ], stub=stub2, expect=0)
        ws2_after_burn = os.path.join(TMP_DIR, "ws_stop_after_burn")
        rc_after_burn, out_after_burn = run_cli(os.path.join(G, "s0_preflight.py"), [
            "--ws", ws2_after_burn, "--rehearsal", "--instance", inst2, "--campaign-sha256", d2_sha
        ], stub=stub2, expect=1)

        stopped_summary = {
            "ok": (
                g2["gate_action"] == "STOP"
                and "CANARY_FAILURE" in g2["gate_reasons"]
                and out2["outcome"] == "no-conclusion"
                and out2["n_false_reported"] == 0
                and str(out2.get("sigma_seal", "")).startswith("closed")
                and (not opened2)
                and hy2["hygiene"]["n_findings"] == 0
                and hy2["leakscan_exit"] == 0
                and rc_reuse_ok == 0
                and rc_after_burn == 1
                and "BURNED" in out_after_burn.upper()
            ),
            "gate_action": g2["gate_action"],
            "gate_reasons": g2["gate_reasons"],
            "outcome": out2["outcome"],
            "n_false_reported": out2["n_false_reported"],
            "sigma_seal_status": out2.get("sigma_seal"),
            "opened_map_exists": opened2,
            "sigma_chmod_000_during_final_and_package": True,
            "sigma_hygiene_findings": hy2["hygiene"]["n_findings"],
            "leakscan_exit": hy2["leakscan_exit"],
            "reusable_before_burn": rc_reuse_ok == 0,
            "refused_after_record_burn": (rc_after_burn == 1 and "BURNED" in out_after_burn.upper()),
        }

        all_ok = (
            pkg_check["ok"]
            and all(derive_modes.values())
            and reblind_invariance_ok
            and rc_rb0 == 0
            and happy_summary["ok"]
            and stopped_summary["ok"]
        )
        out = {
            "test": "t7_frozen_e2e",
            "ok": all_ok,
            "check_user_package": pkg_check,
            "reblind_and_derive_check": {
                "derive_modes": derive_modes,
                "readback_instance_ok": rc_rb0 == 0,
                "h7_reblind_circuit_body_invariance": f"{reblind_body_matches}/13",
                "h7_reblind_invariance_ok": reblind_invariance_ok,
            },
            "happy_path": happy_summary,
            "stopped_fault_chain": stopped_summary,
        }
        with open(OUT_JSON, "w") as fh:
            json.dump(out, fh, indent=1)
        print(json.dumps({
            "ok": all_ok,
            "pkg_check": pkg_check["ok"],
            "reblind_invariance": f"{reblind_body_matches}/13",
            "happy_ok": happy_summary["ok"],
            "happy_steps": f"{happy_summary['n_steps_ok']}/{happy_summary['n_steps']}",
            "happy_outcome": f"{happy_summary['outcome']} {happy_summary['n_certified_correct']}/10 false={happy_summary['n_false_reported']} p={happy_summary['randomisation_p']}",
            "stopped_ok": stopped_summary["ok"],
            "stopped_sigma_closed": not stopped_summary["opened_map_exists"],
        }, indent=2))
        return 0 if all_ok else 1
    finally:
        for fp, mode in sigma_chmod_restore:
            try:
                os.chmod(fp, mode)
            except OSError:
                pass
        if os.path.exists(TMP_DIR):
            shutil.rmtree(TMP_DIR)


if __name__ == "__main__":
    sys.exit(main())
