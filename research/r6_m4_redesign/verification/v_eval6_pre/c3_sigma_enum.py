"""Independent Check 3: Full 10! * 2! = 7,257,600 sigma-enumeration on a stopped
attempt's return package + SIGMA-closed & burned-instance reuse refusal verification.

Workflow (all throwaway artifacts strictly under /tmp/v43_eval6_pre_sigma/, deleted in finally):
  1. Re-blind campaign_v4_3_DRAFT.json via USER_PACKAGE/secrets/reblind_v4x.py into /tmp/v43_eval6_pre_sigma/inst.
  2. Set up stub runtime via rehearsal_v42.py --phase stubenv with control.json injecting a
     KF fault on Job A (copy_pub KAT->KF), so Job A runs, exports, analyses (KF-G alarm),
     refetches (MATCH), and hits a genuine GATE STOP (never submitting Job B!).
  3. Run ALL guide steps through verified_run.py up to Gate STOP (including s4b_prepare ISA
     for all 17 circuits, s4c_audit for A and B, P1, PRE, Job A submit/fetch/analyst/refetch/gate).
  4. chmod 000 $INST/referee_sigma/* BEFORE running s4g_referee.py final and s6_package.py
     to prove at the OS kernel level that SIGMA stays closed!
     Verify outcome.json outcome=='no-conclusion', sigma_seal starts with 'closed',
     sigma_hygiene.json sigma_seal_opened==False & n_findings==0 & leakscan_exit==0,
     and no opened_map.json exists.
  5. Restore chmod 600 on referee_sigma/* and test instance reuse & burn refusal:
     - Unburned reuse after Gate STOP: s0_preflight.py on ws2 -> ALLOWED (rc=0).
     - Burn via s6_package.py --record-burn: s0_preflight.py on ws3 -> REFUSED (rc!=0, ws3 not created).
     - Burn via targets_job_submission_intent on a second instance (and --prior-attempt-ws
       defense-in-depth with intent_B.json): s0_preflight.py -> REFUSED (rc!=0).
  6. Compile and run our independent C++ exhaustive 7,257,600-assignment enumerator across:
     - operator/manifest.json (dump format AND canonical format)
     - v4.2-style run-files digests (chained from operator/manifest.json plain sha256:
       both full-path manifest key and INSTANCE:manifest.json key)
     - operator/isa/isa_manifest.json (dump format AND canonical format)
     - referee_sigma/sigma_map.json (dump & canonical, 10! = 3,628,800)
     - v1 joint sealed_map (canonical, 7,257,600)
     - per-ID delivered circuit hashes (105 pairs) and per-ID ISA QASM/QPY hashes (26 pairs)
     First run POSITIVE CONTROL on synthetic known-unsalted digests from the real operator/referee
     files and prove EXACT recovery of the true 10/10 target + 2/2 KAT assignment for EVERY template!
     Then run against EVERY hex substring (>=12 chars) harvested from ALL files in $INST/public/
     AND ALL publishable files in $WS1/return/ (public/, SHA256SUMS, leakscan_public.json,
     sigma_hygiene.json) and prove 0 hits / 0 recoverable across all 7,257,600 assignments!
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import time

R6 = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
PY = "/Users/topamini/code/양자연구/.venv/bin/python"
PKG = os.path.join(R6, "w15_campaign_v4_3", "USER_PACKAGE")
G = os.path.join(PKG, "guide", "ref")
REG = os.path.join(R6, "w15_campaign_v4_3", "campaign_v4_3_DRAFT.json")
CPP_SRC = os.path.join(R6, "verification", "v_eval6_pre", "c3_sigma_enum_core.cpp")
OUT_PATH = os.path.join(R6, "verification", "v_eval6_pre", "c3_sigma_enum_out.json")
TMP_ROOT = "/tmp/v43_eval6_pre_sigma"

ENV_CLEAN = {
    "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
    "HOME": os.environ.get("HOME", "/tmp"),
    "PYTHONDONTWRITEBYTECODE": "1",
    "OMP_NUM_THREADS": "2",
    "VECLIB_MAXIMUM_THREADS": "2",
    "OPENBLAS_NUM_THREADS": "2",
}

FILE_ID_RX = re.compile(r"(?m)^// file id: [A-Za-z0-9]+$")
HEX_RUN_RX = re.compile(r"(?<![0-9a-f])[0-9a-f]{12,}(?![0-9a-f])")


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(path: str) -> str:
    with open(path, "rb") as fh:
        return sha256_bytes(fh.read())


def run_cmd(cmd: list[str], expect_ok: bool = True, timeout: int = 300) -> dict:
    p = subprocess.run(cmd, env=ENV_CLEAN, capture_output=True, text=True, timeout=timeout)
    res = {
        "rc": p.returncode,
        "stdout": p.stdout,
        "stderr": p.stderr,
    }
    if expect_ok and p.returncode != 0:
        raise RuntimeError(f"Command failed (rc={p.returncode}): {' '.join(cmd)}\nSTDOUT:\n{p.stdout}\nSTDERR:\n{p.stderr}")
    return res


def r6stub_cmd(stub_path: str, script: str, args: list[str]) -> list[str]:
    return [PY, "-I", "-B", os.path.join(G, "verified_run.py"), "--stub-path", stub_path, script] + args


def dump_bytes_reblind(obj) -> bytes:
    return (json.dumps(obj, indent=1, ensure_ascii=False, allow_nan=False) + "\n").encode("utf-8")


def dump_bytes_hwlib(obj) -> bytes:
    return json.dumps(obj, indent=1, sort_keys=True, default=str, ensure_ascii=False).encode("utf-8")


def canonical_bytes(obj) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("ascii")


def write_spec_bin(path: str, targets_hex: list[str], templates: list[dict]) -> None:
    def put_str(fh, s: bytes):
        fh.write(struct.pack("<I", len(s)))
        fh.write(s)

    with open(path, "wb") as fh:
        fh.write(struct.pack("<I", len(targets_hex)))
        for hx in targets_hex:
            p48 = int(hx[:12], 16)
            fh.write(struct.pack("<Q", p48))
            put_str(fh, hx.encode("ascii"))
        fh.write(struct.pack("<I", len(templates)))
        for tpl in templates:
            put_str(fh, tpl["name"].encode("utf-8"))
            put_str(fh, tpl["header"])
            put_str(fh, tpl["footer"])
            slots = tpl["slots"]
            fh.write(struct.pack("<I", len(slots)))
            for sl in slots:
                fh.write(struct.pack("<I", sl["kind"]))
                put_str(fh, sl["id"].encode("utf-8"))
                fh.write(struct.pack("<I", len(sl["chunks"])))
                for ck in sl["chunks"]:
                    put_str(fh, ck)
            chained = tpl.get("chained", [])
            fh.write(struct.pack("<I", len(chained)))
            for ch in chained:
                put_str(fh, ch["name"].encode("utf-8"))
                put_str(fh, ch["prefix"])
                put_str(fh, ch["suffix"])


def build_json_list_template(name: str, skeleton_prefix: bytes, skeleton_suffix: bytes,
                             sorted_ids: list[str], roles_by_id: dict[str, str],
                             row_bytes_fn, sep: bytes, chained=None) -> dict:
    """Build slot template for a JSON array of per-ID objects."""
    slots = []
    for idx, cid in enumerate(sorted_ids):
        trailer = sep if idx + 1 < len(sorted_ids) else b""
        role = roles_by_id[cid]
        if role == "target":
            chunks = [row_bytes_fn(cid, "target", k) + trailer for k in range(1, 11)]
            slots.append({"kind": 1, "id": cid, "chunks": chunks})
        elif role == "kat":
            chunks = [row_bytes_fn(cid, "kat", k) + trailer for k in (2, 3)]
            slots.append({"kind": 2, "id": cid, "chunks": chunks})
        else:
            chunks = [row_bytes_fn(cid, role, None) + trailer]
            slots.append({"kind": 0, "id": cid, "chunks": chunks})
    return {
        "name": name,
        "header": skeleton_prefix,
        "footer": skeleton_suffix,
        "slots": slots,
        "chained": chained or [],
    }


def harvest_publishable_hexes(paths: list[str]) -> tuple[list[str], list[str], int]:
    """Harvest ALL >=12-char lowercase hex runs from every file under paths."""
    files = []
    for p in paths:
        if os.path.isdir(p):
            for dp, _dn, fs in os.walk(p):
                for f in sorted(fs):
                    files.append(os.path.join(dp, f))
        elif os.path.isfile(p):
            files.append(p)
    hex_set = set()
    hex64_set = set()
    for fp in files:
        with open(fp, "rb") as fh:
            txt = fh.read().decode("utf-8", errors="ignore").lower()
        for tok in HEX_RUN_RX.findall(txt):
            hex_set.add(tok)
            if len(tok) == 64:
                hex64_set.add(tok)
    return sorted(hex_set), sorted(hex64_set), len(files)


def main():
    t0 = time.time()
    if os.path.exists(TMP_ROOT):
        shutil.rmtree(TMP_ROOT)
    os.makedirs(TMP_ROOT, mode=0o700)

    try:
        reg_sha = sha256_file(REG)
        inst_dir = os.path.join(TMP_ROOT, "inst")
        stub_base = os.path.join(TMP_ROOT, "stub_base")
        ws1 = os.path.join(TMP_ROOT, "ws_gate_stop")
        ws2 = os.path.join(TMP_ROOT, "ws_reuse_unburned")
        ws3 = os.path.join(TMP_ROOT, "ws_reuse_burned")
        rb1 = os.path.join(ws1, "readback")

        # ------------------------------------------------------------------ 1. Reblind instance
        run_cmd([
            PY, "-I", "-B", os.path.join(PKG, "secrets", "reblind_v4x.py"),
            "prepare", "--registration", REG, "--registration-sha256", reg_sha, "--out", inst_dir,
        ])
        inst_meta = json.load(open(os.path.join(inst_dir, "INSTANCE.json")))
        inst_sha = inst_meta["derived_sha256"]
        derived_reg = json.load(open(os.path.join(inst_dir, "public", "campaign_reblinded.json")))

        # Public ID lists from derived registration (strictly public info!)
        target_ids = sorted(p["id"] for p in derived_reg["jobs"][1]["pubs"] if p["role"] == "target")
        kat_ids = sorted(p["id"] for p in derived_reg["jobs"][0]["pubs"] if p["role"] == "kat")
        kf_ids = sorted(p["id"] for p in derived_reg["jobs"][0]["pubs"] if p["role"] == "kf")
        assert len(target_ids) == 10 and len(kat_ids) == 2 and len(kf_ids) == 1
        kf_id = kf_ids[0]

        # ------------------------------------------------------------------ 2. Stub runtime setup (Gate STOP via KF fault)
        r_se = run_cmd([
            PY, "-I", "-B", os.path.join(G, "rehearsal_v42.py"),
            "--base", stub_base, "--registration", REG, "--registration-sha256", reg_sha,
            "--phase", "stubenv",
        ])
        stub_path = os.path.join(stub_base, "stubs", "manual")
        assert os.path.isdir(os.path.join(stub_path, "qiskit_ibm_runtime")), f"Stub not found at {stub_path}: {r_se['stdout']}"
        # Inject copy_pub on Job A: copy KAT[0] outcomes into KF -> triggers KF-G alarm & Gate STOP!
        ctl_path = os.path.join(stub_path, "control.json")
        ctl = json.load(open(ctl_path))
        ctl["copy_pub"] = {"A": {"from": kat_ids[0], "to": kf_id}}
        with open(ctl_path, "w") as fh:
            json.dump(ctl, fh, indent=1)

        # ------------------------------------------------------------------ 3. Run full Gate STOP attempt
        run_cmd(r6stub_cmd(stub_path, os.path.join(G, "s0_preflight.py"), [
            "--ws", ws1, "--rehearsal", "--instance", inst_dir, "--campaign-sha256", inst_sha,
        ]))
        rf_sha = sha256_file(os.path.join(ws1, "publish", "RUN_FILES.sha256"))
        run_cmd(r6stub_cmd(stub_path, os.path.join(G, "s2_backend.py"), ["--ws", ws1, "--backend", "ibm_kingston"]))
        snaps = sorted(f for f in os.listdir(os.path.join(ws1, "operator")) if f.startswith("calib_ibm_kingston_") and f.endswith(".json"))
        assert snaps, "No calibration snapshot written by s2_backend.py"
        snap_path = os.path.join(ws1, "operator", snaps[-1])
        run_cmd(r6stub_cmd(stub_path, os.path.join(G, "s4a_layout.py"), ["--ws", ws1, "--snapshot", snap_path, "--pick", "1"]))
        run_cmd(r6stub_cmd(stub_path, os.path.join(G, "s4b_prepare.py"), ["--ws", ws1, "--backend", "ibm_kingston"]))
        run_cmd(r6stub_cmd(stub_path, os.path.join(G, "s4c_audit.py"), ["--ws", ws1, "--job", "A"]))
        run_cmd(r6stub_cmd(stub_path, os.path.join(G, "s4c_audit.py"), ["--ws", ws1, "--job", "B"]))

        # Probe P1
        run_cmd(r6stub_cmd(stub_path, os.path.join(G, "s3_probe.py"), ["--ws", ws1, "declare", "--set", "P1"]))
        run_cmd(r6stub_cmd(stub_path, os.path.join(G, "s3_probe.py"), ["--ws", ws1, "build", "--job", "P1", "--backend", "ibm_kingston"]))
        run_cmd(r6stub_cmd(stub_path, os.path.join(G, "s3_probe.py"), [
            "--ws", ws1, "submit", "--job", "P1", "--backend", "ibm_kingston", "--confirm", "P1", "--public-run-files", rf_sha,
        ]))
        run_cmd(r6stub_cmd(stub_path, os.path.join(G, "s3_probe.py"), ["--ws", ws1, "fetch", "--job", "P1"]))

        # Pre-job PRE
        run_cmd(r6stub_cmd(stub_path, os.path.join(G, "s3c_calib.py"), ["--ws", ws1, "build", "--backend", "ibm_kingston"]))
        run_cmd(r6stub_cmd(stub_path, os.path.join(G, "s4c_audit.py"), ["--ws", ws1, "--job", "PRE"]))
        run_cmd(r6stub_cmd(stub_path, os.path.join(G, "s3c_calib.py"), [
            "--ws", ws1, "submit", "--backend", "ibm_kingston", "--confirm", "PRE", "--public-run-files", rf_sha,
        ]))
        run_cmd(r6stub_cmd(stub_path, os.path.join(G, "s3c_calib.py"), ["--ws", ws1, "fetch"]))
        run_cmd(r6stub_cmd(stub_path, os.path.join(G, "s3c_calib.py"), ["--ws", ws1, "evaluate"]))

        # Job A -> analyst -> refetch -> GATE STOP!
        run_cmd(r6stub_cmd(stub_path, os.path.join(G, "s4d_submit.py"), [
            "--ws", ws1, "submit", "--job", "A", "--confirm", "A", "--public-run-files", rf_sha,
        ]))
        run_cmd(r6stub_cmd(stub_path, os.path.join(G, "s4e_fetch.py"), ["--ws", ws1, "fetch", "--job", "A"]))
        run_cmd(r6stub_cmd(stub_path, os.path.join(G, "s4f_analyst.py"), ["--ws", ws1, "prepare", "--job", "A"]))
        run_cmd(r6stub_cmd(stub_path, os.path.join(G, "s4f_analyst.py"), ["--ws", ws1, "run", "--job", "A"]))
        os.makedirs(rb1, exist_ok=True)
        for fn in ("shots_A.sha256", "commitments_A.txt"):
            shutil.copy2(os.path.join(ws1, "publish", fn), os.path.join(rb1, fn))
        run_cmd(r6stub_cmd(stub_path, os.path.join(G, "s4g_referee.py"), [
            "--ws", ws1, "refetch", "--job", "A", "--public-file", os.path.join(rb1, "shots_A.sha256"),
        ]))
        run_cmd(r6stub_cmd(stub_path, os.path.join(G, "s4g_referee.py"), [
            "--ws", ws1, "gate",
            "--public-file", os.path.join(rb1, "commitments_A.txt"),
            "--public-file", os.path.join(rb1, "shots_A.sha256"),
        ]))
        gate_a = json.load(open(os.path.join(ws1, "publish", "gate_A.json")))
        assert gate_a["gate_action"] == "STOP" and gate_a["next"] == "STOP", f"Expected Gate STOP, got {gate_a}"

        # ------------------------------------------------------------------ 4. chmod 000 SIGMA seal -> final & s6_package
        sigma_files = [
            os.path.join(inst_dir, "referee_sigma", "sigma_map.json"),
            os.path.join(inst_dir, "referee_sigma", "sigma_secret.json"),
        ]
        for sf in sigma_files:
            os.chmod(sf, 0o000)
        try:
            run_cmd(r6stub_cmd(stub_path, os.path.join(G, "s4g_referee.py"), [
                "--ws", ws1, "final",
                "--public-file", os.path.join(rb1, "commitments_A.txt"),
                "--public-file", os.path.join(rb1, "shots_A.sha256"),
            ]))
            run_cmd(r6stub_cmd(stub_path, os.path.join(G, "s6_package.py"), ["--ws", ws1]))
        finally:
            for sf in sigma_files:
                os.chmod(sf, 0o600)

        outcome = json.load(open(os.path.join(ws1, "publish", "outcome.json")))
        hyg = json.load(open(os.path.join(ws1, "return", "sigma_hygiene.json")))
        opened_map_exists = os.path.exists(os.path.join(ws1, "referee_sealed", "opened_map.json"))
        sigma_closed_ok = (
            outcome.get("outcome") == "no-conclusion"
            and str(outcome.get("sigma_seal", "")).startswith("closed")
            and hyg.get("sigma_seal_opened") is False
            and hyg.get("verdict_due") is False
            and hyg.get("leakscan_exit") == 0
            and hyg["hygiene"]["n_findings"] == 0
            and not opened_map_exists
        )
        assert sigma_closed_ok, f"SIGMA closed check failed: outcome={outcome}, hyg={hyg}"

        # ------------------------------------------------------------------ 5. Instance reuse & burn refusal checks
        # 5a. Unburned instance after Gate STOP: reuse allowed
        r_reuse_ok = run_cmd(r6stub_cmd(stub_path, os.path.join(G, "s0_preflight.py"), [
            "--ws", ws2, "--rehearsal", "--instance", inst_dir, "--campaign-sha256", inst_sha,
            "--prior-attempt-ws", ws1,
        ]), expect_ok=False)
        assert r_reuse_ok["rc"] == 0, f"Unburned reuse should succeed: {r_reuse_ok}"

        # 5b. Burn via s6_package --record-burn -> ws3 refused!
        run_cmd(r6stub_cmd(stub_path, os.path.join(G, "s6_package.py"), [
            "--ws", ws1, "--record-burn", "eval6_pre_independent_burn_test",
        ]))
        r_burn_refused = run_cmd(r6stub_cmd(stub_path, os.path.join(G, "s0_preflight.py"), [
            "--ws", ws3, "--rehearsal", "--instance", inst_dir, "--campaign-sha256", inst_sha,
        ]), expect_ok=False)
        burn_refused_ok = (r_burn_refused["rc"] != 0) and (not os.path.exists(ws3))
        assert burn_refused_ok, f"Burned instance reuse was NOT refused: {r_burn_refused}"

        # 5c. Defense-in-depth burn check via --prior-attempt-ws with intent_B.json (even on unburned ledger!)
        inst2_dir = os.path.join(TMP_ROOT, "inst2")
        run_cmd([
            PY, "-I", "-B", os.path.join(PKG, "secrets", "reblind_v4x.py"),
            "prepare", "--registration", REG, "--registration-sha256", reg_sha, "--out", inst2_dir,
        ])
        inst2_sha = json.load(open(os.path.join(inst2_dir, "INSTANCE.json")))["derived_sha256"]
        ws_b1 = os.path.join(TMP_ROOT, "ws_b1")
        ws_b2 = os.path.join(TMP_ROOT, "ws_b2")
        run_cmd(r6stub_cmd(stub_path, os.path.join(G, "s0_preflight.py"), [
            "--ws", ws_b1, "--rehearsal", "--instance", inst2_dir, "--campaign-sha256", inst2_sha,
        ]))
        # Plant intent_B.json in ws_b1 without touching USE_LEDGER.jsonl
        with open(os.path.join(ws_b1, "operator", "intent_B.json"), "w") as fh:
            json.dump({"job": "B", "state": "submitting"}, fh)
        r_prior_burn = run_cmd(r6stub_cmd(stub_path, os.path.join(G, "s0_preflight.py"), [
            "--ws", ws_b2, "--rehearsal", "--instance", inst2_dir, "--campaign-sha256", inst2_sha,
            "--prior-attempt-ws", ws_b1,
        ]), expect_ok=False)
        prior_burn_refused_ok = (r_prior_burn["rc"] != 0) and (not os.path.exists(ws_b2))
        assert prior_burn_refused_ok, f"Prior-ws intent_B burn was NOT refused: {r_prior_burn}"

        # ------------------------------------------------------------------ 6. Build independent 7,257,600 enumerator templates
        # Load public base circuits & exposed w8 map (strictly public repo info)
        w8_man = json.load(open(os.path.join(R6, "w8_hdirect", "qasm", "manifest.json")))
        w8_sealed = json.load(open(os.path.join(R6, "w8_hdirect", "referee_sealed", "sealed_manifest.json")))
        base_text_by_rolekey = {}
        for row in w8_man["circuits"]:
            cid = row["id"]
            info = w8_sealed["circuits"][cid]
            role = info.get("role") or row.get("role")
            key = info["key"]
            txt = open(os.path.join(R6, "w8_hdirect", row["file"]), "r", encoding="utf-8").read()
            base_text_by_rolekey[(role, key)] = txt

        def delivered_sha(nid: str, role: str, key) -> str:
            nt = FILE_ID_RX.sub(f"// file id: {nid}", base_text_by_rolekey[(role, key)])
            return sha256_bytes(nt.encode("utf-8"))

        # Load REAL operator/manifest.json, operator/isa/isa_manifest.json, sigma_map.json, psi_map.json
        # ONLY for: (a) positive control validation, (b) getting the unordered ISA set & metadata timestamps
        # (an attacker who reproduces transpilation on the public backend+layout+seed knows the unordered ISA set!).
        real_opman_bytes = open(os.path.join(inst_dir, "operator", "manifest.json"), "rb").read()
        real_opman = json.loads(real_opman_bytes.decode("utf-8"))
        real_sigma = json.load(open(os.path.join(inst_dir, "referee_sigma", "sigma_map.json")))
        real_psi = json.load(open(os.path.join(inst_dir, "referee_psi", "psi_map.json")))
        real_isaman_bytes = open(os.path.join(ws1, "operator", "isa", "isa_manifest.json"), "rb").read()
        real_isaman = json.loads(real_isaman_bytes.decode("utf-8"))

        true_tgt_assign = {cid: real_sigma["circuits"][cid]["key"] for cid in target_ids}
        true_kat_assign = {cid: real_psi["circuits"][cid]["key"] for cid in kat_ids}

        # Map (role, key) -> (isa_qasm_sha256, qpy_sha256) from the transpiled ISA set (simulating attacker who transpiles base circuits)
        isa_by_rolekey = {}
        for cid, row in real_isaman["circuits"].items():
            if cid in true_tgt_assign:
                rk = ("target", true_tgt_assign[cid])
            elif cid in true_kat_assign:
                rk = ("kat", true_kat_assign[cid])
            elif cid == kf_id:
                rk = ("kf", None)
            else:
                rk = ("cal", cid)
            isa_by_rolekey[rk] = row

        # Roles by ID for the 13 reblinded circuits
        rb_ids = sorted(target_ids + kat_ids + [kf_id])
        rb_roles = {cid: ("target" if cid in target_ids else ("kat" if cid in kat_ids else "kf")) for cid in rb_ids}

        # --- Template 1: operator/manifest.json (dump format) + chained v4.2 run-files digests ---
        opman_shell = {k: v for k, v in real_opman.items() if k != "circuits"}
        opman_shell["circuits"] = ["__SENTINEL__"]
        opman_dump_shell = dump_bytes_reblind(opman_shell)
        s_tok = b'[\n  "__SENTINEL__"\n ]'
        assert s_tok in opman_dump_shell
        op_hdr, op_ftr = opman_dump_shell.split(s_tok, 1)
        op_hdr = op_hdr + b"[\n"
        op_ftr = b"\n ]" + op_ftr

        def opman_dump_row(cid, role, key):
            obj = dict(id=cid, file=f"circuits/{cid}.qasm", sha256=delivered_sha(cid, role, key), role=role)
            lines = json.dumps(obj, indent=1, ensure_ascii=False, allow_nan=False).splitlines()
            return "\n".join("  " + ln for ln in lines).encode("utf-8")

        # Chained v4.2 run-files digests (from preflight.json public inventory + plain manifest sha256)
        pf = json.load(open(os.path.join(ws1, "operator", "preflight.json")))
        pub_inv = dict(pf["run_files"]["sha256"])
        cfg1 = json.load(open(os.path.join(ws1, "run_config.json")))
        chained_rf = []
        # Variant A: hwlib.sigma_dependent_digests v4.2 full-path form
        full_inv = {k: v for k, v in pub_inv.items() if not k.startswith("INSTANCE:")}
        for k_cfg in ("analyst_view", "allowlist"):
            full_inv[cfg1[k_cfg]] = sha256_file(cfg1[k_cfg])
        full_inv[cfg1["manifest"]] = "__MANSHA__"
        rf_a_str = "".join(f"{k}:{v}\n" for k, v in sorted(full_inv.items()))
        rf_a_pre, rf_a_suf = rf_a_str.split("__MANSHA__")
        chained_rf.append({"name": "run_files_v42_fullpath", "prefix": rf_a_pre.encode(), "suffix": rf_a_suf.encode()})
        # Variant B: INSTANCE:manifest.json key form
        inst_inv = {k: v for k, v in pub_inv.items() if k != "INSTANCE:operator manifest (salted commitment)"}
        inst_inv["INSTANCE:manifest.json"] = "__MANSHA__"
        rf_b_str = "".join(f"{k}:{v}\n" for k, v in sorted(inst_inv.items()))
        rf_b_pre, rf_b_suf = rf_b_str.split("__MANSHA__")
        chained_rf.append({"name": "run_files_v42_instkey", "prefix": rf_b_pre.encode(), "suffix": rf_b_suf.encode()})

        tpl_opman_dump = build_json_list_template(
            "opman_dump", op_hdr, op_ftr, rb_ids, rb_roles, opman_dump_row, b",\n", chained=chained_rf
        )

        # --- Template 2: operator/manifest.json (canonical format) ---
        opman_canon_shell = canonical_bytes(opman_shell)
        c_tok = b'["__SENTINEL__"]'
        assert c_tok in opman_canon_shell
        oc_hdr, oc_ftr = opman_canon_shell.split(c_tok, 1)
        oc_hdr = oc_hdr + b"["
        oc_ftr = b"]" + oc_ftr

        def opman_canon_row(cid, role, key):
            obj = dict(id=cid, file=f"circuits/{cid}.qasm", sha256=delivered_sha(cid, role, key), role=role)
            return canonical_bytes(obj)

        tpl_opman_canon = build_json_list_template(
            "opman_canonical", oc_hdr, oc_ftr, rb_ids, rb_roles, opman_canon_row, b","
        )

        # --- Template 3 & 4: operator/isa/isa_manifest.json (dump & canonical) ---
        isa_ids = sorted(real_isaman["circuits"].keys())
        isa_roles = {cid: rb_roles.get(cid, "cal") for cid in isa_ids}
        isa_shell = {k: v for k, v in real_isaman.items() if k != "circuits"}
        isa_shell["circuits"] = {"__SENTINEL__": 0}

        # Dump format (sort_keys=True, indent=1)
        isa_dump_shell = dump_bytes_hwlib(isa_shell)
        id_tok = b'{\n  "__SENTINEL__": 0\n }'
        assert id_tok in isa_dump_shell
        id_hdr, id_ftr = isa_dump_shell.split(id_tok, 1)
        id_hdr = id_hdr + b"{\n"
        id_ftr = b"\n }" + id_ftr

        def isaman_dump_row(cid, role, key):
            if role == "cal":
                row = dict(isa_by_rolekey[("cal", cid)])
            else:
                row = dict(isa_by_rolekey[(role, key)])
                row["delivered_sha256"] = delivered_sha(cid, role, key)
            entry_json = json.dumps({cid: row}, indent=1, sort_keys=True, default=str, ensure_ascii=False)
            inner = entry_json.splitlines()[1:-1]  # drop outer { and }
            return "\n".join(" " + ln for ln in inner).encode("utf-8")

        tpl_isaman_dump = build_json_list_template(
            "isaman_dump", id_hdr, id_ftr, isa_ids, isa_roles, isaman_dump_row, b",\n"
        )

        # Canonical format
        isa_canon_shell = canonical_bytes(isa_shell)
        ic_tok = b'{"__SENTINEL__":0}'
        assert ic_tok in isa_canon_shell
        ic_hdr, ic_ftr = isa_canon_shell.split(ic_tok, 1)
        ic_hdr = ic_hdr + b"{"
        ic_ftr = b"}" + ic_ftr

        def isaman_canon_row(cid, role, key):
            if role == "cal":
                row = dict(isa_by_rolekey[("cal", cid)])
            else:
                row = dict(isa_by_rolekey[(role, key)])
                row["delivered_sha256"] = delivered_sha(cid, role, key)
            return (json.dumps(cid, ensure_ascii=True) + ":").encode("ascii") + canonical_bytes(row)

        tpl_isaman_canon = build_json_list_template(
            "isaman_canonical", ic_hdr, ic_ftr, isa_ids, isa_roles, isaman_canon_row, b","
        )

        # --- Template 5 & 6: sigma_map.json (dump & canonical, 10! = 3,628,800) ---
        sig_shell = {k: v for k, v in real_sigma.items() if k != "circuits"}
        sig_shell["circuits"] = {"__SENTINEL__": 0}
        sd_shell = dump_bytes_reblind(sig_shell)
        sd_hdr, sd_ftr = sd_shell.split(id_tok, 1)
        sd_hdr = sd_hdr + b"{\n"
        sd_ftr = b"\n }" + sd_ftr

        def sig_dump_row(cid, role, key):
            entry_json = json.dumps({cid: dict(role=role, key=key)}, indent=1, ensure_ascii=False)
            inner = entry_json.splitlines()[1:-1]
            return "\n".join(" " + ln for ln in inner).encode("utf-8")

        tpl_sigma_dump = build_json_list_template(
            "sigma_map_dump", sd_hdr, sd_ftr, target_ids, {c: "target" for c in target_ids}, sig_dump_row, b",\n"
        )

        sc_shell = canonical_bytes(sig_shell)
        sc_hdr, sc_ftr = sc_shell.split(ic_tok, 1)
        sc_hdr = sc_hdr + b"{"
        sc_ftr = b"}" + sc_ftr

        def sig_canon_row(cid, role, key):
            return (json.dumps(cid, ensure_ascii=True) + ":").encode("ascii") + canonical_bytes(dict(role=role, key=key))

        tpl_sigma_canon = build_json_list_template(
            "sigma_map_canonical", sc_hdr, sc_ftr, target_ids, {c: "target" for c in target_ids}, sig_canon_row, b","
        )

        # --- Template 7: v1 joint map (canonical, 7,257,600) ---
        joint_shell = {"circuits": {"__SENTINEL__": 0}}
        jc_shell = canonical_bytes(joint_shell)
        jc_hdr, jc_ftr = jc_shell.split(ic_tok, 1)
        jc_hdr = jc_hdr + b"{"
        jc_ftr = b"}" + jc_ftr
        tpl_joint_canon = build_json_list_template(
            "joint_map_canonical", jc_hdr, jc_ftr, rb_ids, rb_roles, sig_canon_row, b","
        )

        templates = [
            tpl_opman_dump,
            tpl_opman_canon,
            tpl_isaman_dump,
            tpl_isaman_canon,
            tpl_sigma_dump,
            tpl_sigma_canon,
            tpl_joint_canon,
        ]

        # Compile C++ enumerator into /tmp/v43_eval6_pre_sigma/enum_core
        bin_path = os.path.join(TMP_ROOT, "enum_core")
        run_cmd(["clang++", "-O3", "-std=c++17", "-pthread", CPP_SRC, "-o", bin_path])

        # ------------------------------------------------------------------ 7. Positive control (synthetic unsalted digests)
        syn_opman_dump = sha256_bytes(real_opman_bytes)
        syn_opman_canon = sha256_bytes(canonical_bytes(real_opman))
        syn_rf_a = sha256_bytes((rf_a_pre + syn_opman_dump + rf_a_suf).encode())
        syn_rf_b = sha256_bytes((rf_b_pre + syn_opman_dump + rf_b_suf).encode())
        syn_isaman_dump = sha256_bytes(real_isaman_bytes)
        syn_isaman_canon = sha256_bytes(canonical_bytes(real_isaman))
        syn_sigma_dump = sha256_file(os.path.join(inst_dir, "referee_sigma", "sigma_map.json"))
        syn_sigma_canon = sha256_bytes(canonical_bytes(real_sigma))
        joint_real = {"circuits": {**real_sigma["circuits"], **real_psi["circuits"]}}
        syn_joint_canon = sha256_bytes(canonical_bytes(joint_real))

        synthetic_targets = [
            syn_opman_dump, syn_opman_canon, syn_rf_a, syn_rf_b,
            syn_isaman_dump, syn_isaman_canon,
            syn_sigma_dump, syn_sigma_canon, syn_joint_canon,
        ]
        pos_spec = os.path.join(TMP_ROOT, "pos_spec.bin")
        write_spec_bin(pos_spec, synthetic_targets, templates)
        t_pos0 = time.time()
        r_pos = run_cmd([bin_path, pos_spec, "2"])
        t_pos = time.time() - t_pos0
        pos_out = json.loads(r_pos["stdout"])

        # Verify EVERY synthetic digest was recovered with the EXACT true assignment!
        recovered_by_tpl = {}
        for tr in pos_out["templates"]:
            for h in tr["hits"]:
                # Map option indices back to keys (target: idx+1; kat: (2,3)[idx])
                rec_t = {cid: idx + 1 for cid, idx in h["assignment"].items() if cid in target_ids}
                rec_k = {cid: (2, 3)[idx] for cid, idx in h["assignment"].items() if cid in kat_ids}
                exact_t = (rec_t == true_tgt_assign)
                exact_k = (rec_k == true_kat_assign) if rec_k else True
                recovered_by_tpl[h["template"]] = {
                    "digest_matches": h["digest"] in synthetic_targets,
                    "exact_target_sigma_recovered": exact_t,
                    "exact_kat_psi_recovered": exact_k,
                }
        expected_pos_names = {
            "opman_dump", "run_files_v42_fullpath", "run_files_v42_instkey",
            "opman_canonical", "isaman_dump", "isaman_canonical",
            "sigma_map_dump", "sigma_map_canonical", "joint_map_canonical",
        }
        pos_ok = (
            set(recovered_by_tpl.keys()) == expected_pos_names
            and all(v["digest_matches"] and v["exact_target_sigma_recovered"] and v["exact_kat_psi_recovered"]
                    for v in recovered_by_tpl.values())
        )
        assert pos_ok, f"Positive control failed! {recovered_by_tpl}"

        # ------------------------------------------------------------------ 8. REAL scan of instance public dir + stopped return package
        publishable_paths = [
            os.path.join(inst_dir, "public"),
            os.path.join(ws1, "return", "public"),
            os.path.join(ws1, "return", "SHA256SUMS"),
            os.path.join(ws1, "return", "leakscan_public.json"),
            os.path.join(ws1, "return", "sigma_hygiene.json"),
        ]
        all_hexes, hex64s, n_pub_files = harvest_publishable_hexes(publishable_paths)
        real_spec = os.path.join(TMP_ROOT, "real_spec.bin")
        write_spec_bin(real_spec, all_hexes, templates)
        t_real0 = time.time()
        r_real = run_cmd([bin_path, real_spec, "2"])
        t_real = time.time() - t_real0
        real_out = json.loads(r_real["stdout"])
        total_real_hits = sum(tr["n_hits"] for tr in real_out["templates"])

        # ------------------------------------------------------------------ 9. Per-ID delivered & ISA QASM/QPY digest check
        per_id_candidates = {}
        for cid in target_ids:
            for k in range(1, 11):
                per_id_candidates[delivered_sha(cid, "target", k)] = f"delivered(target,{cid},k={k})"
        for cid in kat_ids:
            for k in (2, 3):
                per_id_candidates[delivered_sha(cid, "kat", k)] = f"delivered(kat,{cid},k={k})"
        per_id_candidates[delivered_sha(kf_id, "kf", None)] = f"delivered(kf,{kf_id})"
        for cid, row in real_isaman["circuits"].items():
            if cid in rb_roles:
                per_id_candidates[row["isa_qasm_sha256"]] = f"isa_qasm({rb_roles[cid]})"
                per_id_candidates[row["qpy_sha256"]] = f"isa_qpy({rb_roles[cid]})"

        per_id_hits = []
        for hx in all_hexes:
            for cand, lbl in per_id_candidates.items():
                if cand.startswith(hx):
                    per_id_hits.append({"hex_len": len(hx), "label": lbl})

        # Verify total leaves checked == 7,257,600 for every 10!*2! template and 3,628,800 for 10! templates
        leaf_counts = {tr["name"]: {"leaves": tr["leaves_checked"], "chained": tr["chained_checked"], "hits": tr["n_hits"]}
                       for tr in real_out["templates"]}
        expected_leaves = {
            "opman_dump": 7_257_600,
            "opman_canonical": 7_257_600,
            "isaman_dump": 7_257_600,
            "isaman_canonical": 7_257_600,
            "sigma_map_dump": 3_628_800,
            "sigma_map_canonical": 3_628_800,
            "joint_map_canonical": 7_257_600,
        }
        counts_ok = all(leaf_counts[k]["leaves"] == v for k, v in expected_leaves.items())
        assert counts_ok, f"Unexpected leaf counts: {leaf_counts}"

        out = {
            "check": "C3_sigma_enum_independent",
            "elapsed_s": round(time.time() - t0, 3),
            "stopped_attempt": {
                "stop_point": "Gate STOP (Job A KF copy_pub fault -> KF_G_ALARM)",
                "gate_A_action": gate_a["gate_action"],
                "gate_A_reasons": gate_a["gate_reasons"],
                "outcome": outcome["outcome"],
                "outcome_sigma_seal": outcome["sigma_seal"],
                "sigma_chmod_000_during_final_and_s6": True,
                "opened_map_exists": opened_map_exists,
                "sigma_hygiene_verdict_due": hyg["verdict_due"],
                "sigma_hygiene_sigma_seal_opened": hyg["sigma_seal_opened"],
                "sigma_hygiene_n_findings": hyg["hygiene"]["n_findings"],
                "sigma_hygiene_leakscan_exit": hyg["leakscan_exit"],
                "sigma_closed_ok": sigma_closed_ok,
            },
            "instance_reuse_and_burn": {
                "unburned_reuse_after_gate_stop_rc": r_reuse_ok["rc"],
                "burned_via_record_burn_refused": burn_refused_ok,
                "burned_via_record_burn_rc": r_burn_refused["rc"],
                "burned_via_prior_ws_intent_B_refused": prior_burn_refused_ok,
                "burned_via_prior_ws_intent_B_rc": r_prior_burn["rc"],
            },
            "positive_control_7257600": {
                "elapsed_s": round(t_pos, 3),
                "n_synthetic_digests": len(synthetic_targets),
                "all_recovered_exact_sigma": pos_ok,
                "by_template": recovered_by_tpl,
            },
            "exhaustive_scan_public_and_return": {
                "elapsed_s": round(t_real, 3),
                "n_publishable_files_scanned": n_pub_files,
                "n_unique_hex_runs_ge12": len(all_hexes),
                "n_unique_hex64": len(hex64s),
                "by_template": leaf_counts,
                "total_exhaustive_hits": total_real_hits,
                "per_id_candidates_checked": len(per_id_candidates),
                "per_id_hits": per_id_hits,
                "n_recoverable": total_real_hits + len(per_id_hits),
            },
            "all_passed": (
                sigma_closed_ok
                and r_reuse_ok["rc"] == 0
                and burn_refused_ok
                and prior_burn_refused_ok
                and pos_ok
                and counts_ok
                and total_real_hits == 0
                and len(per_id_hits) == 0
            ),
        }
        with open(OUT_PATH, "w", encoding="utf-8") as fh:
            json.dump(out, fh, indent=2, sort_keys=True)

        print("=== CHECK 3 SUMMARY ===")
        print(f"Stopped attempt (Gate STOP, chmod 000 SIGMA): sigma_closed_ok={sigma_closed_ok}")
        print(f"  outcome.sigma_seal = {outcome['sigma_seal']!r}")
        print(f"Instance reuse: unburned_rc={r_reuse_ok['rc']}, record_burn_refused={burn_refused_ok}, prior_intentB_refused={prior_burn_refused_ok}")
        print(f"Positive control (9 synthetic unsalted digests, 7.26M enum): all_recovered_exact_sigma={pos_ok} ({t_pos:.2f}s)")
        print(f"Publishable files scanned: {n_pub_files} files, {len(all_hexes)} hex runs (>=12), {len(hex64s)} hex64")
        print(f"Exhaustive 7,257,600 scan hits: {total_real_hits} ({t_real:.2f}s), per-ID hits: {len(per_id_hits)}")
        print(f"ALL PASSED: {out['all_passed']}")
    finally:
        # Ensure permissions allow rmtree even if an exception occurred while chmod 000
        for root, _dirs, files in os.walk(TMP_ROOT):
            for f in files:
                try:
                    os.chmod(os.path.join(root, f), 0o600)
                except OSError:
                    pass
        if os.path.exists(TMP_ROOT):
            shutil.rmtree(TMP_ROOT)
        assert not os.path.exists(TMP_ROOT), f"Failed to delete {TMP_ROOT}"


if __name__ == "__main__":
    main()
