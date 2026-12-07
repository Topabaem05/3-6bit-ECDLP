#!/usr/bin/env python3
"""Independent V-eval6 H8 Test 4: Hardened ISA Audit (s4c_audit.py) & C2 Module Hash Pinning."""
from __future__ import annotations

import copy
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
TMP_DIR = "/tmp/v43_eval6_h8_audit"
OUT_JSON = os.path.join(R6, "verification/v_eval6_parts/H8/out/t4_isa_audit.json")


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(p: str) -> str:
    with open(p, "rb") as fh:
        return sha256_bytes(fh.read())


def sha256_text(s: str) -> str:
    return sha256_bytes(s.encode("utf-8"))


def load_json(p: str):
    with open(p) as fh:
        return json.load(fh)


def dump_json(obj, p: str):
    with open(p, "w") as fh:
        json.dump(obj, fh, indent=1, sort_keys=True)


def load_mod(path: str, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    with open(path, "rb") as fh:
        exec(compile(fh.read(), path, "exec"), mod.__dict__)
    return mod


def run_cli(script_path: str, args: list[str], stub: str | None = None, expect: int | None = 0):
    cmd = [PY, "-I", "-B", LAUNCHER]
    if stub:
        cmd += ["--stub-path", stub]
    cmd += [script_path] + args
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
        raise RuntimeError(
            f"CLI failed ({os.path.basename(script_path)} {' '.join(args)}): exit={r.returncode} expected={expect}\n{out[-1200:]}"
        )
    return r.returncode, out


def update_isa_manifest_for(ws: str, job: str, cid: str, new_qasm_text: str):
    if job == "PRE":
        qpath = os.path.join(ws, "operator/calib/isa", f"{cid}.qasm")
        with open(qpath, "w") as fh:
            fh.write(new_qasm_text)
        plan_p = os.path.join(ws, "operator/calib/calib_plan.json")
        plan = load_json(plan_p)
        plan["circuits"][cid]["isa_qasm_sha256"] = sha256_text(new_qasm_text)
        plan["isa_digest"] = sha256_text(
            "\n".join(sorted(plan["circuits"][c]["isa_qasm_sha256"] for c in plan["ids"]))
        )
        dump_json(plan, plan_p)
    else:
        qpath = os.path.join(ws, "operator/isa", f"{cid}.qasm")
        with open(qpath, "w") as fh:
            fh.write(new_qasm_text)
        man_p = os.path.join(ws, "operator/isa/isa_manifest.json")
        man = load_json(man_p)
        man["circuits"][cid]["isa_qasm_sha256"] = sha256_text(new_qasm_text)
        dump_json(man, man_p)


def main() -> int:
    if os.path.exists(TMP_DIR):
        shutil.rmtree(TMP_DIR)
    os.makedirs(TMP_DIR, mode=0o700)

    try:
        # 1. Create throwaway re-blinded instance & prepare ISA circuits for PRE, A, B
        inst = os.path.join(TMP_DIR, "inst")
        run_cli(os.path.join(PKG, "secrets/reblind_v4x.py"), [
            "prepare", "--registration", REG_V43, "--registration-sha256", REG_V43_SHA, "--out", inst
        ])
        derived_sha = load_json(os.path.join(inst, "INSTANCE.json"))["derived_sha256"]
        campaign = load_json(os.path.join(inst, "public/campaign_reblinded.json"))

        STUB = load_mod(os.path.join(G, "stub_runtime_src.py"), "stub_src_t4")
        stub = os.path.join(TMP_DIR, "stub")
        os.makedirs(stub)
        STUB.write(stub, {"version": "0.51.0", "pending_reads": {}, "usage_pending_reads": {}})

        ws_clean = os.path.join(TMP_DIR, "ws_clean")
        run_cli(os.path.join(G, "s0_preflight.py"), [
            "--ws", ws_clean, "--rehearsal", "--instance", inst, "--campaign-sha256", derived_sha
        ], stub=stub)
        run_cli(os.path.join(G, "s2_backend.py"), ["--ws", ws_clean, "--backend", "ibm_kingston"], stub=stub)
        snap = sorted(f for f in os.listdir(os.path.join(ws_clean, "operator")) if f.startswith("calib_ibm_kingston"))[-1]
        run_cli(os.path.join(G, "s4a_layout.py"), [
            "--ws", ws_clean, "--snapshot", os.path.join(ws_clean, "operator", snap)
        ], stub=stub)
        run_cli(os.path.join(G, "s4b_prepare.py"), ["--ws", ws_clean, "--backend", "ibm_kingston"], stub=stub)
        run_cli(os.path.join(G, "s3c_calib.py"), ["--ws", ws_clean, "build", "--backend", "ibm_kingston"], stub=stub)

        # Clean audits on PRE, A, B
        clean_results = {}
        for job in ("PRE", "A", "B"):
            rc, _ = run_cli(os.path.join(G, "s4c_audit.py"), ["--ws", ws_clean, "--job", job], stub=stub, expect=0)
            rec = load_json(os.path.join(ws_clean, "operator", f"audit_receipt_{job}.json"))
            want_verdict = "ALL_CIRCUITS_MATCH" if job == "PRE" else "ALL_CIRCUITS_MATCH_SEALED_KEYS"
            s2_ok = ("isa_manifest_sha256" in rec) if job == "PRE" else (
                "isa_manifest_sha256" not in rec
                and os.path.exists(os.path.join(ws_clean, "operator/isa", f"audit_binding_{job}.json"))
            )
            clean_results[job] = {
                "ok": (
                    rc == 0
                    and rec["verdict"] == want_verdict
                    and rec["hardened"]["verdict"] == "SUBMIT_ALLOWED"
                    and rec["hardened"]["n_alarm"] == 0
                    and rec["registered"]["ok"] is True
                    and s2_ok
                ),
                "verdict": rec["verdict"],
                "hardened_verdict": rec["hardened"]["verdict"],
                "n_circuits": rec["hardened"]["n"],
                "n_alarm": rec["hardened"]["n_alarm"],
                "s2_receipt_hygiene_ok": s2_ok,
            }

        # Identify IDs and placement
        man = load_json(os.path.join(ws_clean, "operator/isa/isa_manifest.json"))
        placement = [int(q) for q in man["placement"]]  # local 0..4 -> physical
        ctrl_phys = placement[1]  # control_local=3 is index 1 of [2,3,4,16,23]
        non_ctrl_phys = placement[0]
        foreign_phys = next(q for q in range(60) if q not in placement)

        pubs_A = {p["role"]: [] for p in campaign["jobs"][0]["pubs"]}
        for p in campaign["jobs"][0]["pubs"]:
            pubs_A[p["role"]].append(p["id"])
        pubs_B = {p["role"]: [] for p in campaign["jobs"][1]["pubs"]}
        for p in campaign["jobs"][1]["pubs"]:
            pubs_B[p["role"]].append(p["id"])

        kat0, kat1 = pubs_A["kat"][0], pubs_A["kat"][1]
        kf_id = pubs_A["kf"][0]
        tgt0, tgt1 = pubs_B["target"][0], pubs_B["target"][1]

        def run_fault(name: str, job: str, mutate_fn, expect_refused_before_audit: bool = False):
            ws_f = os.path.join(TMP_DIR, f"ws_fault_{name}")
            shutil.copytree(ws_clean, ws_f)
            # Remove clean receipt so we prove the fault run wrote a non-clean receipt (or refused)
            for fn in (f"operator/audit_receipt_{job}.json", f"operator/isa/audit_binding_{job}.json",
                       f"referee_sealed/audit_{job}.json"):
                fp = os.path.join(ws_f, fn)
                if os.path.exists(fp):
                    os.remove(fp)
            mutate_fn(ws_f)
            rc, out = run_cli(os.path.join(G, "s4c_audit.py"), ["--ws", ws_f, "--job", job], stub=stub, expect=1)
            rp_path = os.path.join(ws_f, "operator", f"audit_receipt_{job}.json")
            if expect_refused_before_audit:
                ok = (rc == 1) and (not os.path.exists(rp_path)) and ("REFUSED:" in out)
                return {"ok": ok, "exit": rc, "refused_before_audit": True, "msg": out[-220:]}
            rec = load_json(rp_path)
            # Also verify submit/plan refuses when audit failed (for A/B)
            submit_refused = None
            if job in ("A", "B"):
                rc_p, out_p = run_cli(os.path.join(G, "s4d_submit.py"), [
                    "--ws", ws_f, "plan", "--job", job
                ], stub=stub, expect=1)
                submit_refused = (rc_p == 1)
            ok = (
                rc == 1
                and rec["verdict"] == "CIRCUIT_KEY_MISMATCH"
                and rec["hardened"]["verdict"] == "SUBMIT_REFUSED"
                and rec["hardened"]["n_alarm"] >= 1
                and (submit_refused in (None, True))
            )
            return {
                "ok": ok,
                "job": job,
                "exit": rc,
                "verdict": rec["verdict"],
                "hardened_verdict": rec["hardened"]["verdict"],
                "registered_ok": rec["registered"]["ok"],
                "n_alarm": rec["hardened"]["n_alarm"],
                "failed_checks": rec["hardened"]["failed_checks"],
                "submit_plan_refused": submit_refused,
            }

        faults = {}

        # Fault 1: Swapped PUB circuits (2 targets in Job B)
        def m_swap_targets(ws_f):
            t0 = open(os.path.join(ws_f, "operator/isa", f"{tgt0}.qasm")).read()
            t1 = open(os.path.join(ws_f, "operator/isa", f"{tgt1}.qasm")).read()
            update_isa_manifest_for(ws_f, "B", tgt0, t1)
            update_isa_manifest_for(ws_f, "B", tgt1, t0)
        faults["swapped_pub_targets_B"] = run_fault("swapped_pub_targets_B", "B", m_swap_targets)

        # Fault 2: Swapped KAT circuits in Job A
        def m_swap_kats(ws_f):
            t0 = open(os.path.join(ws_f, "operator/isa", f"{kat0}.qasm")).read()
            t1 = open(os.path.join(ws_f, "operator/isa", f"{kat1}.qasm")).read()
            update_isa_manifest_for(ws_f, "A", kat0, t1)
            update_isa_manifest_for(ws_f, "A", kat1, t0)
        faults["swapped_pub_kats_A"] = run_fault("swapped_pub_kats_A", "A", m_swap_kats)

        # Fault 3: Dropped 1 CZ gate in target B
        def m_drop_cz_tgt(ws_f):
            t = open(os.path.join(ws_f, "operator/isa", f"{tgt0}.qasm")).read()
            t2, n = re.subn(r"^\s*cz\s+\$\d+\s*,\s*\$\d+\s*;\s*$", "", t, count=1, flags=re.M)
            assert n == 1
            update_isa_manifest_for(ws_f, "B", tgt0, t2)
        faults["dropped_cz_target_B"] = run_fault("dropped_cz_target_B", "B", m_drop_cz_tgt)

        # Fault 4: Dropped 1 CZ gate in KF (Job A) — hardened catches even if registered law stays product!
        def m_drop_cz_kf(ws_f):
            t = open(os.path.join(ws_f, "operator/isa", f"{kf_id}.qasm")).read()
            t2, n = re.subn(r"^\s*cz\s+\$\d+\s*,\s*\$\d+\s*;\s*$", "", t, count=1, flags=re.M)
            assert n == 1
            update_isa_manifest_for(ws_f, "A", kf_id, t2)
        faults["dropped_cz_kf_A"] = run_fault("dropped_cz_kf_A", "A", m_drop_cz_kf)

        # Fault 5: Dropped 1 CZ gate in KF0 (PRE)
        def m_drop_cz_kf0(ws_f):
            t = open(os.path.join(ws_f, "operator/calib/isa/KF0.qasm")).read()
            t2, n = re.subn(r"^\s*cz\s+\$\d+\s*,\s*\$\d+\s*;\s*$", "", t, count=1, flags=re.M)
            assert n == 1
            update_isa_manifest_for(ws_f, "PRE", "KF0", t2)
        faults["dropped_cz_kf0_PRE"] = run_fault("dropped_cz_kf0_PRE", "PRE", m_drop_cz_kf0)

        # Fault 6: Wrong qubit layout (foreign qubit outside T5 placement)
        def m_foreign_qubit(ws_f):
            t = open(os.path.join(ws_f, "operator/isa", f"{kat0}.qasm")).read()
            t2 = t.replace(f"${non_ctrl_phys}", f"${foreign_phys}", 1)
            assert t2 != t
            update_isa_manifest_for(ws_f, "A", kat0, t2)
        faults["wrong_qubit_layout_foreign_A"] = run_fault("wrong_qubit_layout_foreign_A", "A", m_foreign_qubit)

        # Fault 7: Non-T5 edge CZ (placement[0] and placement[4] are NOT connected in T5!)
        def m_bad_edge(ws_f):
            t = open(os.path.join(ws_f, "operator/isa", f"{kat0}.qasm")).read()
            t2, n = re.subn(
                r"cz\s+\$\d+\s*,\s*\$\d+;",
                f"cz ${placement[0]}, ${placement[4]};",
                t,
                count=1,
            )
            assert n == 1
            update_isa_manifest_for(ws_f, "A", kat0, t2)
        faults["non_t5_edge_cz_A"] = run_fault("non_t5_edge_cz_A", "A", m_bad_edge)

        # Fault 8: Measurement on non-control qubit
        def m_bad_measure(ws_f):
            t = open(os.path.join(ws_f, "operator/isa", f"{kat0}.qasm")).read()
            t2 = t.replace(f"measure ${ctrl_phys};", f"measure ${non_ctrl_phys};", 1)
            assert t2 != t
            update_isa_manifest_for(ws_f, "A", kat0, t2)
        faults["wrong_control_measure_A"] = run_fault("wrong_control_measure_A", "A", m_bad_measure)

        # Fault 9: Non-native gate (h) injected
        def m_nonnative(ws_f):
            t = open(os.path.join(ws_f, "operator/isa", f"{kat0}.qasm")).read()
            lines = t.splitlines()
            # Insert after last bit declaration
            ins_idx = max(i for i, ln in enumerate(lines) if ln.startswith("bit[")) + 1
            lines.insert(ins_idx, f"h ${ctrl_phys};")
            update_isa_manifest_for(ws_f, "A", kat0, "\n".join(lines) + "\n")
        faults["non_native_gate_A"] = run_fault("non_native_gate_A", "A", m_nonnative)

        # Fault 10: CAL bit flip in CALC (Job A)
        def m_cal_calc(ws_f):
            t = open(os.path.join(ws_f, "operator/isa/CALC.qasm")).read()
            t2 = t.replace(f"ca[0] = measure ${ctrl_phys};", f"x ${ctrl_phys};\nca[0] = measure ${ctrl_phys};", 1)
            assert t2 != t
            update_isa_manifest_for(ws_f, "A", "CALC", t2)
        faults["cal_bitflip_CALC_A"] = run_fault("cal_bitflip_CALC_A", "A", m_cal_calc)

        # Fault 11: CAL bit flip in CALT (PRE)
        def m_cal_calt(ws_f):
            t = open(os.path.join(ws_f, "operator/calib/isa/CALT.qasm")).read()
            t2 = t.replace(f"ca[0] = measure ${ctrl_phys};", f"x ${ctrl_phys};\nca[0] = measure ${ctrl_phys};", 1)
            assert t2 != t
            update_isa_manifest_for(ws_f, "PRE", "CALT", t2)
        faults["cal_bitflip_CALT_PRE"] = run_fault("cal_bitflip_CALT_PRE", "PRE", m_cal_calt)

        # Fault 12: Raw ISA file tamper without updating isa_manifest.json -> immediate REFUSED
        def m_raw_tamper(ws_f):
            qp = os.path.join(ws_f, "operator/isa", f"{kat0}.qasm")
            with open(qp, "a") as fh:
                fh.write("// tampered\n")
        faults["raw_isa_tamper_after_prepare"] = run_fault(
            "raw_isa_tamper_after_prepare", "A", m_raw_tamper, expect_refused_before_audit=True
        )

        # ==============================================================================
        # C2: hwlib.load_hardened module hash tamper tests (in throwaway mirror /tmp!)
        # ==============================================================================
        H = load_mod(os.path.join(G, "hwlib.py"), "hwlib_t4")
        c43 = load_json(REG_V43)
        hfiles = list(c43["hardware_package"]["hardened_audit"]["files"])
        tamper_r6 = os.path.join(TMP_DIR, "tamper_r6")
        for rel in hfiles:
            dst = os.path.join(tamper_r6, rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copyfile(os.path.join(R6, rel), dst)

        cfg_clean = {"r6_dir": tamper_r6, "hardened_audit": {"files": list(hfiles)}}
        c2_tests = {}

        # C2-0: Clean load_hardened succeeds
        A_mod, acfg_obj, REG_mod, codes_map = H.load_hardened(cfg_clean, c43)
        c2_tests["clean_load_hardened"] = {
            "ok": (len(codes_map) == len(hfiles) and acfg_obj.get("format") == "w12-isa-audit-config/1"),
            "n_files": len(codes_map),
        }

        # C2-1..7: Corrupt 1 byte in each of the 7 hardened-audit files -> MUST raise SystemExit
        for rel in hfiles:
            fp = os.path.join(tamper_r6, rel)
            orig = open(fp, "rb").read()
            try:
                with open(fp, "wb") as fh:
                    fh.write(orig + b"\n")
                try:
                    H.load_hardened(cfg_clean, c43)
                    c2_tests[f"tamper_{os.path.basename(rel)}"] = {"ok": False, "error": "DID NOT REFUSE"}
                except SystemExit as exc:
                    msg = str(exc)
                    c2_tests[f"tamper_{os.path.basename(rel)}"] = {
                        "ok": ("REFUSED:" in msg and "pin" in msg),
                        "msg": msg[:180],
                    }
            finally:
                with open(fp, "wb") as fh:
                    fh.write(orig)

        # C2-8: Corrupted isa_audit.py pin removed from campaign pins -> REFUSED
        c43_nopin = copy.deepcopy(c43)
        c43_nopin["pins"].pop("w13_campaign_v4_1/package/audit_tests/isa_audit.py")
        try:
            H.load_hardened(cfg_clean, c43_nopin)
            c2_tests["unpinned_isa_audit"] = {"ok": False, "error": "DID NOT REFUSE"}
        except SystemExit as exc:
            c2_tests["unpinned_isa_audit"] = {"ok": "REFUSED:" in str(exc), "msg": str(exc)[:180]}

        # C2-9: Vendor circuit_audit_w10.py disagrees with w10_tools/referee/circuit_audit.py pin -> REFUSED
        c43_badvendor = copy.deepcopy(c43)
        c43_badvendor["pins"]["w10_tools/referee/circuit_audit.py"] = "0" * 64
        try:
            H.load_hardened(cfg_clean, c43_badvendor)
            c2_tests["vendor_vs_registered_pin_mismatch"] = {"ok": False, "error": "DID NOT REFUSE"}
        except SystemExit as exc:
            c2_tests["vendor_vs_registered_pin_mismatch"] = {"ok": "REFUSED:" in str(exc), "msg": str(exc)[:180]}

        all_ok = (
            all(v["ok"] for v in clean_results.values())
            and all(v["ok"] for v in faults.values())
            and all(v["ok"] for v in c2_tests.values())
        )
        out = {
            "test": "t4_isa_audit",
            "ok": all_ok,
            "clean_audits": clean_results,
            "fault_injections": faults,
            "c2_load_hardened": c2_tests,
            "counts": {
                "clean": f"{sum(v['ok'] for v in clean_results.values())}/{len(clean_results)}",
                "faults_caught": f"{sum(v['ok'] for v in faults.values())}/{len(faults)}",
                "c2": f"{sum(v['ok'] for v in c2_tests.values())}/{len(c2_tests)}",
            },
        }
        with open(OUT_JSON, "w") as fh:
            json.dump(out, fh, indent=1)
        print(json.dumps({"ok": all_ok, "counts": out["counts"]}, indent=2))
        return 0 if all_ok else 1
    finally:
        if os.path.exists(TMP_DIR):
            shutil.rmtree(TMP_DIR)


if __name__ == "__main__":
    sys.exit(main())
