#!/usr/bin/env python3
"""Independent V-eval6 H8 Test 3: C1 Decode Integrity & F13 Export Fidelity on Frozen v4.3."""
from __future__ import annotations

import base64
import copy
import hashlib
import importlib.util
import json
import os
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
TMP_DIR = "/tmp/v43_eval6_h8_c1f13"
OUT_JSON = os.path.join(R6, "verification/v_eval6_parts/H8/out/t3_c1_f13_integrity.json")


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(p: str) -> str:
    with open(p, "rb") as fh:
        return sha256_bytes(fh.read())


def load_json(p: str):
    with open(p) as fh:
        return json.load(fh)


def dump_json(obj, p: str):
    with open(p, "w") as fh:
        json.dump(obj, fh, indent=1, sort_keys=True)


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


def load_mod(path: str, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    with open(path, "rb") as fh:
        exec(compile(fh.read(), path, "exec"), mod.__dict__)
    return mod


def readback_copy(ws: str, name: str) -> str:
    rb = os.path.join(ws, "readback")
    os.makedirs(rb, exist_ok=True)
    dst = os.path.join(rb, name)
    shutil.copyfile(os.path.join(ws, "publish", name), dst)
    return dst


def flip_one_bit_in_shots(ws: str, job: str, stub: str, pub_index: int = 0) -> None:
    """Flip 1 bit of shot 0 in pub `pub_index` of handoff/shots_<job>.json, update cells_sha256,
    re-run pinned analyst_v41 (so C1 stays 100% consistent!), and update publish/readback hashes."""
    sp = os.path.join(ws, "handoff", f"shots_{job}.json")
    s = load_json(sp)
    pub = s["pubs"][pub_index]
    raw = bytearray(base64.b64decode(pub["cells_b64"]))
    raw[0] ^= 0x01  # EXACTLY 1-bit flip in 1 shot!
    pub["cells_b64"] = base64.b64encode(bytes(raw)).decode("ascii")
    pub["cells_sha256"] = sha256_bytes(bytes(raw))
    with open(sp, "w") as fh:
        json.dump(s, fh, indent=1)
    # Re-write publish/shots_<job>.sha256 to match the edited local shot file
    new_sha = sha256_file(sp)
    with open(os.path.join(ws, "publish", f"shots_{job}.sha256"), "w") as fh:
        fh.write(f"{new_sha}  shots_{job}.json\n")
    # Remove old analyst_<job> and decode/kfg/commitments so s4f_analyst runs cleanly on the 1-bit-edited file
    an_dir = os.path.join(ws, f"analyst_{job}")
    if os.path.exists(an_dir):
        shutil.rmtree(an_dir)
    for fn in (f"decode_{job}.json", f"kfg_{job}.json"):
        fp = os.path.join(ws, "handoff", fn)
        if os.path.exists(fp):
            os.remove(fp)
    prep = os.path.join(ws, "operator", f"analyst_{job}_prepared.json")
    if os.path.exists(prep):
        os.remove(prep)
    run_cli(os.path.join(G, "s4f_analyst.py"), ["--ws", ws, "prepare", "--job", job], stub=stub)
    run_cli(os.path.join(G, "s4f_analyst.py"), ["--ws", ws, "run", "--job", job], stub=stub)
    # Update readback copies to reflect the new published values
    readback_copy(ws, f"shots_{job}.sha256")
    readback_copy(ws, f"commitments_{job}.txt")


def main() -> int:
    if os.path.exists(TMP_DIR):
        shutil.rmtree(TMP_DIR)
    os.makedirs(TMP_DIR, mode=0o700)

    try:
        # 0. Build fresh throwaway re-blinded instance from frozen v4.3 registration
        inst = os.path.join(TMP_DIR, "inst")
        run_cli(os.path.join(PKG, "secrets/reblind_v4x.py"), [
            "prepare", "--registration", REG_V43, "--registration-sha256", REG_V43_SHA, "--out", inst
        ])
        inst_meta = load_json(os.path.join(inst, "INSTANCE.json"))
        derived_sha = inst_meta["derived_sha256"]
        derived_reg = os.path.join(inst, "public/campaign_reblinded.json")
        derived_view = os.path.join(inst, "public/analyst_view.json")

        # Write stub runtime (0 pending reads for fast deterministic testing)
        STUB = load_mod(os.path.join(G, "stub_runtime_src.py"), "stub_src_t3")
        stub = os.path.join(TMP_DIR, "stub")
        os.makedirs(stub)
        STUB.write(stub, {"version": "0.51.0", "pending_reads": {}, "usage_pending_reads": {}})

        ws = os.path.join(TMP_DIR, "ws_base")
        run_cli(os.path.join(G, "s0_preflight.py"), [
            "--ws", ws, "--rehearsal", "--instance", inst, "--campaign-sha256", derived_sha
        ], stub=stub)
        rfh = sha256_file(readback_copy(ws, "RUN_FILES.sha256"))
        run_cli(os.path.join(G, "s2_backend.py"), ["--ws", ws, "--backend", "ibm_kingston"], stub=stub)
        snap = sorted(f for f in os.listdir(os.path.join(ws, "operator")) if f.startswith("calib_ibm_kingston"))[-1]
        run_cli(os.path.join(G, "s4a_layout.py"), ["--ws", ws, "--snapshot", os.path.join(ws, "operator", snap)], stub=stub)
        run_cli(os.path.join(G, "s4b_prepare.py"), ["--ws", ws, "--backend", "ibm_kingston"], stub=stub)
        run_cli(os.path.join(G, "s4c_audit.py"), ["--ws", ws, "--job", "A"], stub=stub)
        run_cli(os.path.join(G, "s4c_audit.py"), ["--ws", ws, "--job", "B"], stub=stub)
        run_cli(os.path.join(G, "s3_probe.py"), ["--ws", ws, "declare", "--set", "P1"], stub=stub)
        run_cli(os.path.join(G, "s3_probe.py"), ["--ws", ws, "build", "--job", "P1", "--backend", "ibm_kingston"], stub=stub)
        run_cli(os.path.join(G, "s3_probe.py"), [
            "--ws", ws, "submit", "--job", "P1", "--backend", "ibm_kingston", "--confirm", "P1", "--public-run-files", rfh
        ], stub=stub)
        run_cli(os.path.join(G, "s3_probe.py"), ["--ws", ws, "fetch", "--job", "P1"], stub=stub)
        run_cli(os.path.join(G, "s3c_calib.py"), ["--ws", ws, "build", "--backend", "ibm_kingston"], stub=stub)
        run_cli(os.path.join(G, "s4c_audit.py"), ["--ws", ws, "--job", "PRE"], stub=stub)
        run_cli(os.path.join(G, "s3c_calib.py"), [
            "--ws", ws, "submit", "--backend", "ibm_kingston", "--confirm", "PRE", "--public-run-files", rfh
        ], stub=stub)
        run_cli(os.path.join(G, "s3c_calib.py"), ["--ws", ws, "fetch"], stub=stub)
        run_cli(os.path.join(G, "s3c_calib.py"), ["--ws", ws, "evaluate"], stub=stub)

        # Job A through analyst
        run_cli(os.path.join(G, "s4d_submit.py"), [
            "--ws", ws, "submit", "--job", "A", "--confirm", "A", "--public-run-files", rfh
        ], stub=stub)
        run_cli(os.path.join(G, "s4e_fetch.py"), ["--ws", ws, "fetch", "--job", "A"], stub=stub)
        run_cli(os.path.join(G, "s4f_analyst.py"), ["--ws", ws, "prepare", "--job", "A"], stub=stub)
        run_cli(os.path.join(G, "s4f_analyst.py"), ["--ws", ws, "run", "--job", "A"], stub=stub)
        rb_cA = readback_copy(ws, "commitments_A.txt")
        rb_sA = readback_copy(ws, "shots_A.sha256")

        f13_tests = {}

        # F13-1: Gate MUST REFUSE before refetch_A.json exists, without writing anything!
        ev_before = len(open(os.path.join(ws, "operator/events.jsonl")).readlines())
        rc, out = run_cli(os.path.join(G, "s4g_referee.py"), [
            "--ws", ws, "gate", "--public-file", rb_cA, "--public-file", rb_sA
        ], stub=stub, expect=1)
        ev_after = len(open(os.path.join(ws, "operator/events.jsonl")).readlines())
        f13_tests["gate_refused_before_refetch_A"] = {
            "ok": (
                rc == 1
                and "REFUSED (nothing written" in out
                and not os.path.exists(os.path.join(ws, "publish/gate_A.json"))
                and not os.path.exists(os.path.join(ws, "operator/next_cap_B.json"))
                and ev_before == ev_after
            ),
            "exit": rc,
            "events_unchanged": ev_before == ev_after,
            "gate_A_written": os.path.exists(os.path.join(ws, "publish/gate_A.json")),
            "next_cap_B_written": os.path.exists(os.path.join(ws, "operator/next_cap_B.json")),
            "msg": out[-240:],
        }

        # Clone ws before refetch A for the 1-bit Job A tamper test
        ws_a1bit = os.path.join(TMP_DIR, "ws_a_1bit")
        shutil.copytree(ws, ws_a1bit)
        stub_a1bit = os.path.join(TMP_DIR, "stub_a1bit")
        shutil.copytree(stub, stub_a1bit)

        # F13-2: Matching refetch A passes and gate allows B
        rc_rfA, _ = run_cli(os.path.join(G, "s4g_referee.py"), [
            "--ws", ws, "refetch", "--job", "A", "--public-file", rb_sA
        ], stub=stub, expect=0)
        rfA_doc = load_json(os.path.join(ws, "publish/refetch_A.json"))
        rc_gA, _ = run_cli(os.path.join(G, "s4g_referee.py"), [
            "--ws", ws, "gate", "--public-file", rb_cA, "--public-file", rb_sA
        ], stub=stub, expect=0)
        gA_doc = load_json(os.path.join(ws, "publish/gate_A.json"))
        f13_tests["refetch_A_match_passes_gate"] = {
            "ok": rc_rfA == 0 and rfA_doc["match"] is True and rc_gA == 0 and gA_doc["gate_action"] == "RUN_B" and gA_doc["next"] == "SUBMIT",
            "refetch_match": rfA_doc["match"],
            "gate_action": gA_doc["gate_action"],
            "next": gA_doc["next"],
            "export_fidelity_ok": gA_doc["export_fidelity_ok"],
        }

        # F13-5: 1-bit shot tamper on Job A -> refetch A fails (exit 1, match=False) -> gate STOP EXPORT_FIDELITY_MISMATCH
        flip_one_bit_in_shots(ws_a1bit, "A", stub_a1bit, pub_index=0)
        rc_rfA_bad, _ = run_cli(os.path.join(G, "s4g_referee.py"), [
            "--ws", ws_a1bit, "refetch", "--job", "A",
            "--public-file", os.path.join(ws_a1bit, "readback/shots_A.sha256")
        ], stub=stub_a1bit, expect=1)
        rfA_bad = load_json(os.path.join(ws_a1bit, "publish/refetch_A.json"))
        run_cli(os.path.join(G, "s4g_referee.py"), [
            "--ws", ws_a1bit, "gate",
            "--public-file", os.path.join(ws_a1bit, "readback/commitments_A.txt"),
            "--public-file", os.path.join(ws_a1bit, "readback/shots_A.sha256"),
        ], stub=stub_a1bit, expect=0)
        gA_bad = load_json(os.path.join(ws_a1bit, "publish/gate_A.json"))
        f13_tests["one_bit_shot_diff_job_A"] = {
            "ok": (
                rc_rfA_bad == 1
                and rfA_bad["match"] is False
                and rfA_bad["reexport_sha256"] != rfA_bad["published_sha256"]
                and gA_bad["gate_action"] == "STOP"
                and "EXPORT_FIDELITY_MISMATCH" in gA_bad["gate_reasons"]
                and gA_bad["export_fidelity_ok"] is False
            ),
            "refetch_exit": rc_rfA_bad,
            "refetch_match": rfA_bad["match"],
            "gate_action": gA_bad["gate_action"],
            "gate_reasons": gA_bad["gate_reasons"],
            "export_fidelity_ok": gA_bad["export_fidelity_ok"],
        }

        # Advance main ws through Job B analyst
        run_cli(os.path.join(G, "s4p_order.py"), ["--ws", ws, "release"], stub=stub)
        run_cli(os.path.join(G, "s4d_submit.py"), [
            "--ws", ws, "submit", "--job", "B", "--confirm", "B", "--public-run-files", rfh
        ], stub=stub)
        run_cli(os.path.join(G, "s4e_fetch.py"), ["--ws", ws, "fetch", "--job", "B"], stub=stub)
        run_cli(os.path.join(G, "s4f_analyst.py"), ["--ws", ws, "prepare", "--job", "B"], stub=stub)
        run_cli(os.path.join(G, "s4f_analyst.py"), ["--ws", ws, "run", "--job", "B"], stub=stub)
        rb_cB = readback_copy(ws, "commitments_B.txt")
        rb_sB = readback_copy(ws, "shots_B.sha256")

        # F13-3: final MUST REFUSE before refetch_B.json exists, without writing anything or opening SIGMA!
        ev_before_B = len(open(os.path.join(ws, "operator/events.jsonl")).readlines())
        rc_fin_ref, out_fin_ref = run_cli(os.path.join(G, "s4g_referee.py"), [
            "--ws", ws, "final",
            "--public-file", rb_cA, "--public-file", rb_sA,
            "--public-file", rb_cB, "--public-file", rb_sB,
        ], stub=stub, expect=1)
        ev_after_B = len(open(os.path.join(ws, "operator/events.jsonl")).readlines())
        f13_tests["final_refused_before_refetch_B"] = {
            "ok": (
                rc_fin_ref == 1
                and "REFUSED (nothing written" in out_fin_ref
                and not os.path.exists(os.path.join(ws, "publish/outcome.json"))
                and not os.path.exists(os.path.join(ws, "referee_sealed/opened_map.json"))
                and ev_before_B == ev_after_B
            ),
            "exit": rc_fin_ref,
            "events_unchanged": ev_before_B == ev_after_B,
            "outcome_written": os.path.exists(os.path.join(ws, "publish/outcome.json")),
            "opened_map_written": os.path.exists(os.path.join(ws, "referee_sealed/opened_map.json")),
            "msg": out_fin_ref[-240:],
        }

        # Clone ws before refetch B for the 1-bit Job B tamper test & C1 in-process tests
        ws_b1bit = os.path.join(TMP_DIR, "ws_b_1bit")
        shutil.copytree(ws, ws_b1bit)
        stub_b1bit = os.path.join(TMP_DIR, "stub_b1bit")
        shutil.copytree(stub, stub_b1bit)

        # F13-4: Matching refetch B -> final succeeds (10/10, 0 false)
        rc_rfB, _ = run_cli(os.path.join(G, "s4g_referee.py"), [
            "--ws", ws, "refetch", "--job", "B", "--public-file", rb_sB
        ], stub=stub, expect=0)
        rfB_doc = load_json(os.path.join(ws, "publish/refetch_B.json"))
        rc_fin, _ = run_cli(os.path.join(G, "s4g_referee.py"), [
            "--ws", ws, "final",
            "--public-file", rb_cA, "--public-file", rb_sA,
            "--public-file", rb_cB, "--public-file", rb_sB,
        ], stub=stub, expect=0)
        fin_doc = load_json(os.path.join(ws, "publish/outcome.json"))
        f13_tests["refetch_B_match_passes_final"] = {
            "ok": (
                rc_rfB == 0
                and rfB_doc["match"] is True
                and rc_fin == 0
                and fin_doc["outcome"] == "success"
                and fin_doc["n_certified_correct"] == 10
                and fin_doc["n_false_reported"] == 0
                and fin_doc["export"]["A"]["ok"] is True
                and fin_doc["export"]["B"]["ok"] is True
            ),
            "refetch_match": rfB_doc["match"],
            "outcome": fin_doc["outcome"],
            "n_certified_correct": fin_doc["n_certified_correct"],
            "n_false_reported": fin_doc["n_false_reported"],
            "p": fin_doc["randomisation"]["p"],
        }

        # F13-6: 1-bit shot tamper on Job B (re-analyzed so C1 passes!) -> refetch B mismatch -> final INVALID no-conclusion
        flip_one_bit_in_shots(ws_b1bit, "B", stub_b1bit, pub_index=0)
        rc_rfB_bad, _ = run_cli(os.path.join(G, "s4g_referee.py"), [
            "--ws", ws_b1bit, "refetch", "--job", "B",
            "--public-file", os.path.join(ws_b1bit, "readback/shots_B.sha256"),
        ], stub=stub_b1bit, expect=1)
        rfB_bad = load_json(os.path.join(ws_b1bit, "publish/refetch_B.json"))
        run_cli(os.path.join(G, "s4g_referee.py"), [
            "--ws", ws_b1bit, "final",
            "--public-file", os.path.join(ws_b1bit, "readback/commitments_A.txt"),
            "--public-file", os.path.join(ws_b1bit, "readback/shots_A.sha256"),
            "--public-file", os.path.join(ws_b1bit, "readback/commitments_B.txt"),
            "--public-file", os.path.join(ws_b1bit, "readback/shots_B.sha256"),
        ], stub=stub_b1bit, expect=0)
        fin_bad = load_json(os.path.join(ws_b1bit, "publish/outcome.json"))
        f13_tests["one_bit_shot_diff_job_B"] = {
            "ok": (
                rc_rfB_bad == 1
                and rfB_bad["match"] is False
                and fin_bad["outcome"] == "no-conclusion"
                and fin_bad["n_false_reported"] == 0
                and fin_bad["export"]["B"]["ok"] is False
                and "EXPORT_FIDELITY_MISMATCH" in fin_bad["export"]["B"]["reasons"]
                and fin_bad["trail"][-1]["validity"] == "INVALID"
            ),
            "refetch_exit": rc_rfB_bad,
            "refetch_match": rfB_bad["match"],
            "outcome": fin_bad["outcome"],
            "n_false_reported": fin_bad["n_false_reported"],
            "export_B": fin_bad["export"]["B"],
            "trail_last_validity": fin_bad["trail"][-1]["validity"],
        }

        # ==============================================================================
        # Direct in-process API tests for referee_v42.export_check & referee_v42.check_decode (C1)
        # ==============================================================================
        RV42 = load_mod(os.path.join(PKG, "protocol42/referee_v42.py"), "rv42_t3")
        ctx = RV42.Ctx42(derived_reg, derived_sha, R6, derived_view)

        decA = load_json(os.path.join(ws, "handoff/decode_A.json"))
        decB = load_json(os.path.join(ws, "handoff/decode_B.json"))
        kfgA = load_json(os.path.join(ws, "handoff/kfg_A.json"))
        kfgB = load_json(os.path.join(ws, "handoff/kfg_B.json"))
        shotA = os.path.join(ws, "handoff/shots_A.json")
        shotB = os.path.join(ws, "handoff/shots_B.json")
        sA_sha = sha256_file(shotA)
        sB_sha = sha256_file(shotB)
        pubA = {"decode": decA["commitment_sha256"], "kfg": kfgA["commitment_sha256"]}
        pubB = {"decode": decB["commitment_sha256"], "kfg": kfgB["commitment_sha256"]}
        psi_map = load_json(os.path.join(inst, "referee_psi/psi_map.json"))
        sigma_map = load_json(os.path.join(inst, "referee_sigma/sigma_map.json"))
        seed_blk = load_json(os.path.join(inst, "referee_psi/pub_order_seed.json"))
        seed_blk = seed_blk.get("pub_order", seed_blk)
        sub_B = load_json(os.path.join(ws, "publish/submission_B.json"))

        # F13 direct export_check unit tests
        f13_api = {}
        ec_ok = RV42.export_check("A", rfA_doc, sA_sha)
        f13_api["valid_match"] = {"ok": ec_ok["ok"] is True and ec_ok["reasons"] == [], "res": ec_ok}
        ec_none = RV42.export_check("A", None, sA_sha)
        f13_api["missing_refetch"] = {"ok": (not ec_none["ok"]) and "EXPORT_FIDELITY_NOT_CHECKED" in ec_none["reasons"], "reasons": ec_none["reasons"]}
        ec_job = RV42.export_check("B", rfA_doc, sA_sha)
        f13_api["wrong_job"] = {"ok": (not ec_job["ok"]) and "EXPORT_FIDELITY_RECORD_OF_ANOTHER_JOB" in ec_job["reasons"], "reasons": ec_job["reasons"]}
        rf_err = dict(rfA_doc, state="ERROR")
        ec_st = RV42.export_check("A", rf_err, sA_sha)
        f13_api["state_not_done"] = {"ok": (not ec_st["ok"]) and "EXPORT_FIDELITY_REFETCH_FAILED" in ec_st["reasons"], "reasons": ec_st["reasons"]}
        rf_jid = dict(rfA_doc, ibm_job_id="stub-OTHER-99")
        ec_jid = RV42.export_check("A", rf_jid, sA_sha)
        f13_api["job_id_mismatch"] = {"ok": (not ec_jid["ok"]) and "EXPORT_FIDELITY_JOB_ID" in ec_jid["reasons"], "reasons": ec_jid["reasons"]}
        rf_sha = dict(rfA_doc, reexport_sha256="0" * 64)
        ec_sha = RV42.export_check("A", rf_sha, sA_sha)
        f13_api["sha256_mismatch"] = {"ok": (not ec_sha["ok"]) and "EXPORT_FIDELITY_MISMATCH" in ec_sha["reasons"], "reasons": ec_sha["reasons"]}

        # C1 decode integrity tests
        c1_tests = {}

        # C1-1: Valid Job A & Job B pass
        rA_ok = RV42.check_decode(ctx, "A", decA, shotA, pubA, sA_sha, reproduce=True)
        rB_ok = RV42.check_decode(ctx, "B", decB, shotB, pubB, sB_sha, reproduce=True)
        c1_tests["valid_A_and_B_pass"] = {
            "ok": rA_ok["ok"] and rB_ok["ok"] and not rA_ok["reasons"] and not rB_ok["reasons"],
            "A_ok": rA_ok["ok"], "B_ok": rB_ok["ok"],
        }

        # C1-2: Modified decode commitment
        d_mod_com = copy.deepcopy(decB)
        d_mod_com["commitment_sha256"] = ("0" if d_mod_com["commitment_sha256"][0] != "0" else "1") + d_mod_com["commitment_sha256"][1:]
        r = RV42.check_decode(ctx, "B", d_mod_com, shotB, pubB, sB_sha, reproduce=True)
        c1_tests["modified_decode_commitment"] = {
            "ok": (not r["ok"]) and "DECODE_INTEGRITY_COMMITMENT_RECOMPUTE" in r["reasons"],
            "reasons": r["reasons"],
        }

        # C1-3: Modified d_hat / cert_key after publish (old commitment untouched)
        tid0 = RV42.target_ids(ctx, "B")[0]
        d_mod_dhat = copy.deepcopy(decB)
        old_k = int(d_mod_dhat["tables"][tid0]["d_hat"])
        new_k = (old_k % 10) + 1
        d_mod_dhat["tables"][tid0]["d_hat"] = new_k
        d_mod_dhat["tables"][tid0]["cert_key"] = new_k
        r = RV42.check_decode(ctx, "B", d_mod_dhat, shotB, pubB, sB_sha, reproduce=True)
        c1_tests["modified_d_hat_after_publish"] = {
            "ok": (
                (not r["ok"])
                and "DECODE_INTEGRITY_COMMITMENT_RECOMPUTE" in r["reasons"]
                and "DECODE_INTEGRITY_NOT_THE_PUBLIC_COMMITMENT" in r["reasons"]
            ),
            "reasons": r["reasons"],
        }

        # C1-4: Forged d_hat WITH recomputed & re-published commitment (rogue analyst caught by reproduction!)
        d_forged = copy.deepcopy(d_mod_dhat)
        forged_com = RV42.recompute_decode_commitment(ctx, d_forged)
        d_forged["commitment_sha256"] = forged_com
        pubB_forged = {"decode": forged_com, "kfg": kfgB["commitment_sha256"]}
        r = RV42.check_decode(ctx, "B", d_forged, shotB, pubB_forged, sB_sha, reproduce=True)
        # Also verify full unseal verdict -> no-conclusion, 0 false certs!
        pre_f = RV42.preseal(
            ctx, {"A": decA, "B": d_forged}, {"A": shotA, "B": shotB},
            {"A": pubA, "B": pubB_forged}, {"A": sA_sha, "B": sB_sha},
            refetch={"A": rfA_doc, "B": rfB_doc},
        )
        res_f = RV42.unseal(
            ctx, pre_f, {"A": decA, "B": d_forged}, {"A": kfgA, "B": kfgB},
            {"A": shotA, "B": shotB}, psi_map, lambda: sigma_map, seed_blk, sub_B,
            {"A": pubA, "B": pubB_forged},
        )
        c1_tests["forged_d_hat_republished_caught_by_reproduction"] = {
            "ok": (
                (not r["ok"])
                and "DECODE_INTEGRITY_NOT_REPRODUCED" in r["reasons"]
                and res_f["outcome"] == "no-conclusion"
                and res_f["n_false_reported"] == 0
            ),
            "reasons": r["reasons"],
            "unseal_outcome": res_f["outcome"],
            "n_false_reported": res_f["n_false_reported"],
        }

        # C1-5: Mismatched shots hash (published_shots_sha256 wrong, and edited disk shot file)
        r_pub_s = RV42.check_decode(ctx, "B", decB, shotB, pubB, "f" * 64, reproduce=True)
        shotB_copy = os.path.join(TMP_DIR, "shots_B_tampered.json")
        shutil.copyfile(shotB, shotB_copy)
        with open(shotB_copy, "a") as fh:
            fh.write("\n")  # 1-byte change on disk
        r_disk_s = RV42.check_decode(ctx, "B", decB, shotB_copy, pubB, sB_sha, reproduce=True)
        c1_tests["mismatched_shots_hash"] = {
            "ok": (
                (not r_pub_s["ok"]) and "DECODE_INTEGRITY_SHOT_FILE" in r_pub_s["reasons"]
                and (not r_disk_s["ok"]) and "DECODE_INTEGRITY_SHOT_FILE" in r_disk_s["reasons"]
            ),
            "pub_mismatch_reasons": r_pub_s["reasons"],
            "disk_mismatch_reasons": r_disk_s["reasons"],
        }

        # C1-6: Mismatched registration hash in decode.inputs
        d_reg = copy.deepcopy(decB)
        d_reg["inputs"]["campaign_sha256"] = "a" * 64
        r = RV42.check_decode(ctx, "B", d_reg, shotB, pubB, sB_sha, reproduce=True)
        c1_tests["mismatched_registration_hash"] = {
            "ok": (not r["ok"]) and "DECODE_INTEGRITY_INPUTS:campaign_sha256" in r["reasons"],
            "reasons": r["reasons"],
        }

        # C1-7: Mismatched rule_module_sha256 / analyst_module_sha256
        d_rm = copy.deepcopy(decA)
        d_rm["inputs"]["rule_module_sha256"] = "b" * 64
        r = RV42.check_decode(ctx, "A", d_rm, shotA, pubA, sA_sha, reproduce=True)
        c1_tests["mismatched_rule_module_hash"] = {
            "ok": (not r["ok"]) and "DECODE_INTEGRITY_INPUTS:rule_module_sha256" in r["reasons"],
            "reasons": r["reasons"],
        }

        # C1-8: Missing public decode commitment
        r = RV42.check_decode(ctx, "A", decA, shotA, {}, sA_sha, reproduce=True)
        c1_tests["missing_public_commitment"] = {
            "ok": (not r["ok"]) and "DECODE_INTEGRITY_NO_PUBLIC_COMMITMENT" in r["reasons"],
            "reasons": r["reasons"],
        }

        # C1-9: Forged KF-G file (altered log_E with recomputed & republished kfg commitment -> caught by referee recheck!)
        kfgA_forged = copy.deepcopy(kfgA)
        kf_id = next(iter(kfgA_forged["kf"]))
        kfgA_forged["kf"][kf_id]["log_E"] = float(kfgA_forged["kf"][kf_id]["log_E"]) + 0.5
        core_k = {kk: vv for kk, vv in kfgA_forged.items() if kk != "commitment_sha256"}
        kfgA_forged["commitment_sha256"] = sha256_bytes(json.dumps(core_k, sort_keys=True, separators=(",", ":")).encode())
        pubA_kforged = {"decode": decA["commitment_sha256"], "kfg": kfgA_forged["commitment_sha256"]}
        g_kf = RV42.gate(ctx, decA, kfgA_forged, shotA, psi_map, pubA_kforged, sA_sha, refetch_A=rfA_doc)
        c1_tests["forged_kfg_file_logE_republished"] = {
            "ok": g_kf["action"] == "STOP" and "KF_G_RECHECK_MISMATCH" in g_kf["reasons"],
            "gate_action": g_kf["action"],
            "gate_reasons": g_kf["reasons"],
        }

        # C1-10: Forged KF-G file (tampered commitment without updating)
        kfgA_badcom = copy.deepcopy(kfgA)
        kfgA_badcom["commitment_sha256"] = "c" * 64
        g_kfc = RV42.gate(ctx, decA, kfgA_badcom, shotA, psi_map, pubA, sA_sha, refetch_A=rfA_doc)
        c1_tests["forged_kfg_commitment"] = {
            "ok": (
                g_kfc["action"] == "STOP"
                and "KF_G_COMMITMENT_MISMATCH" in g_kfc["reasons"]
                and "KF_G_NOT_THE_PUBLISHED_COMMITMENT" in g_kfc["reasons"]
            ),
            "gate_action": g_kfc["action"],
            "gate_reasons": g_kfc["reasons"],
        }

        # C1-11: Forged KF-G file on Job B (mismatched decode_commitment_sha256 + recomputed) -> Job B INVALID
        kfgB_forged = copy.deepcopy(kfgB)
        kfgB_forged["decode_commitment_sha256"] = "d" * 64
        core_kb = {kk: vv for kk, vv in kfgB_forged.items() if kk != "commitment_sha256"}
        kfgB_forged["commitment_sha256"] = sha256_bytes(json.dumps(core_kb, sort_keys=True, separators=(",", ":")).encode())
        pubB_kforged = {"decode": decB["commitment_sha256"], "kfg": kfgB_forged["commitment_sha256"]}
        pre_kb = RV42.preseal(
            ctx, {"A": decA, "B": decB}, {"A": shotA, "B": shotB},
            {"A": pubA, "B": pubB_kforged}, {"A": sA_sha, "B": sB_sha},
            refetch={"A": rfA_doc, "B": rfB_doc},
        )
        res_kb = RV42.unseal(
            ctx, pre_kb, {"A": decA, "B": decB}, {"A": kfgA, "B": kfgB_forged},
            {"A": shotA, "B": shotB}, psi_map, lambda: sigma_map, seed_blk, sub_B,
            {"A": pubA, "B": pubB_kforged},
        )
        c1_tests["forged_kfg_B_inconsistent_invalidates_B"] = {
            "ok": (
                res_kb["outcome"] == "no-conclusion"
                and res_kb["n_false_reported"] == 0
                and res_kb["trail"][-1]["validity"] == "INVALID"
                and "KF_REPLICA_KF_G_FILE_INCONSISTENT" in res_kb["trail"][-1]["reasons"]
            ),
            "outcome": res_kb["outcome"],
            "validity": res_kb["trail"][-1]["validity"],
            "reasons": res_kb["trail"][-1]["reasons"],
        }

        # C1-12: Missing KF-G file on Job A -> gate STOP
        g_kmiss = RV42.gate(ctx, decA, None, shotA, psi_map, pubA, sA_sha, refetch_A=rfA_doc)
        c1_tests["missing_kfg_file_A"] = {
            "ok": g_kmiss["action"] == "STOP" and "KF_G_FILE_MISSING" in g_kmiss["reasons"],
            "gate_action": g_kmiss["action"],
            "gate_reasons": g_kmiss["reasons"],
        }

        all_ok = (
            all(v["ok"] for v in f13_tests.values())
            and all(v["ok"] for v in f13_api.values())
            and all(v["ok"] for v in c1_tests.values())
        )
        out = {
            "test": "t3_c1_f13_integrity",
            "ok": all_ok,
            "f13_cli": f13_tests,
            "f13_api": f13_api,
            "c1_tests": c1_tests,
            "counts": {
                "f13_cli": f"{sum(v['ok'] for v in f13_tests.values())}/{len(f13_tests)}",
                "f13_api": f"{sum(v['ok'] for v in f13_api.values())}/{len(f13_api)}",
                "c1": f"{sum(v['ok'] for v in c1_tests.values())}/{len(c1_tests)}",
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
