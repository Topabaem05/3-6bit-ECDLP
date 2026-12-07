#!/usr/bin/env python3
"""v4_h2def_seals_burn_enum.py -- Independent V-eval6 verifier for H2-d, H2-e, H2-f on Frozen Campaign v4.3.

Tests on FROZEN w15_campaign_v4_3/campaign_v4_3.json (668b8444...):
1. Re-blind derivation (`reblind_v4x.py prepare`) + `derive_check.py --mode public` + `--mode psi --mode operator`
   (with SIGMA `chmod 000`), plus independent verification of allowed differences, permissions (0600/0700),
   disjoint IDs, and 64-hex token classification.
2. PSI/SIGMA separation (`referee_sigma/* chmod 000`) through a full Stopped Attempt (`ws_stopped`):
   preflight -> readback -> backend -> layout -> prepare A/B -> hardened ISA audit A/B -> s4p_order check ->
   P1 probe -> PRE pre-job -> Job A submit/fetch/analyst/refetch/gate (RUN_B) -> close-out `s4g_referee final` ->
   `s6_package.py` -> confirms `sigma_seal: closed`, `verdict_due: false`, `hygiene_findings: 0`,
   `leakscan_exit: 0`, `instance.burned: false`, `return/SHA256SUMS` publishable-only, S1 public-only inventory,
   S2 split audit receipts.
3. Unburned instance reuse: `s0_preflight` ACCEPTS a new attempt on `inst_main` (with `--prior-attempt-ws ws_stopped`)
   while SIGMA is still `chmod 000`.
4. Full Happy Path (`ws_happy`) on `inst_main` with SIGMA `chmod 000` all the way through Job B submit/fetch/analyst/
   order verify/refetch -> verifies `targets_job_submission_intent` IMMEDIATELY burns `inst_main` (`USE_LEDGER.jsonl`
   mode 0600, no ID/key) and `s0_preflight` REFUSES a new attempt!
   Then calls `s4g_referee final` with SIGMA STILL `chmod 000`: verifies first SIGMA read hits `PermissionError`
   AFTER `dupblock_B.json` is published and AFTER `sigma_seal_opened` is recorded in `USE_LEDGER.jsonl`.
   Then restores `chmod 0600`, runs `s4g_referee final` (verifies `success`, 10/10 certified, 0 false, p=1/3628800)
   and `s6_package.py` (verifies `hygiene_findings == 0`, `leakscan_exit == 0`), and verifies `s0_preflight` REFUSES
   a new attempt (both via `USE_LEDGER.jsonl` and via defense-in-depth `--prior-attempt-ws` when ledger is absent).
5. Independent `--record-burn` test on fresh throwaway instance `inst_burn_rb` -> `s0_preflight` REFUSES new attempt!
6. Full `10! * 2! = 7,257,600` C++ CommonCrypto SHA-256 sigma-enumeration (43,545,600 SHA-256 evals) + per-ID circuit
   and ISA/QPY hash scan over:
   - ALL public files of `inst_main`
   - ALL publishable files of `ws_stopped/return/`
   - ALL publishable files of `ws_happy/return/`
   - 6 synthetic unsalted positive controls -> confirms 100% unique recovery on every positive control and 0 hits on
     all real public files!
7. Deletes `/tmp/v43_eval6_h1h2_sigma` completely in `finally`.

NEVER reads repo `referee_sealed/`; NEVER prints or writes any file-ID -> key mapping.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import re
import shutil
import stat
import subprocess
import sys

R6 = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
PY = "/Users/topamini/code/양자연구/.venv/bin/python"
V43_PATH = os.path.join(R6, "w15_campaign_v4_3", "campaign_v4_3.json")
V43_SHA = "668b8444aa1ed8e2acc5078b9cdb19bd6738a88a9ead205f667c228e5935fb48"
PKG = os.path.join(R6, "w15_campaign_v4_3", "USER_PACKAGE")
REF = os.path.join(PKG, "guide", "ref")
SEC = os.path.join(PKG, "secrets")
LAUNCHER = os.path.join(REF, "verified_run.py")
CPP_SRC = os.path.join(R6, "verification", "v_eval6_parts", "H1H2", "v5_sigma_enum.cpp")
OUT_JSON = os.path.join(R6, "verification", "v_eval6_parts", "H1H2", "out", "v4_h2def_seals_burn_enum.json")

ENV_CLEAN = {
    "PATH": "/usr/bin:/bin",
    "HOME": os.environ.get("HOME", "/tmp"),
    "PYTHONDONTWRITEBYTECODE": "1",
    "OMP_NUM_THREADS": "2",
    "VECLIB_MAXIMUM_THREADS": "2",
    "OPENBLAS_NUM_THREADS": "2",
}

HEX_GE12 = re.compile(r"(?<![0-9a-f])[0-9a-f]{12,64}(?![0-9a-f])")
HEX64 = re.compile(r"\b[0-9a-f]{64}\b")
FILE_ID_RX = re.compile(r"(?m)^// file id: (?P<id>[A-Za-z0-9]+)$")


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(p: str) -> str:
    with open(p, "rb") as fh:
        return sha256_bytes(fh.read())


def canonical(obj) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("ascii")


def dump_bytes(obj) -> bytes:
    return (json.dumps(obj, indent=1, ensure_ascii=False, allow_nan=False) + "\n").encode("utf-8")


def load_mod(path: str, name: str):
    with open(path, "rb") as fh:
        raw = fh.read()
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    exec(compile(raw, path, "exec"), mod.__dict__)
    return mod


def call_chain(stub: str | None, script: str, args: list[str], cwd: str, expect: int | None = 0) -> tuple[int, str]:
    cmd = [PY, "-I", "-B", LAUNCHER]
    if stub:
        cmd += ["--stub-path", stub]
    cmd += [os.path.join(REF, script)] + args
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=cwd, env=ENV_CLEAN)
    out = (r.stdout + "\n" + r.stderr).strip()
    if expect is not None and r.returncode != expect:
        raise RuntimeError(f"Step failed: {script} {args} -> rc={r.returncode} (expected {expect})\n{out[-1200:]}")
    return r.returncode, out


def call_sec(script: str, args: list[str], cwd: str, expect: int | None = 0) -> tuple[int, str]:
    cmd = [PY, "-I", "-B", LAUNCHER, os.path.join(SEC, script)] + args
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=cwd, env=ENV_CLEAN)
    out = (r.stdout + "\n" + r.stderr).strip()
    if expect is not None and r.returncode != expect:
        raise RuntimeError(f"Sec step failed: {script} {args} -> rc={r.returncode} (expected {expect})\n{out[-1200:]}")
    return r.returncode, out


def readback(ws: str, name: str, cwd: str) -> str:
    rb = os.path.join(ws, "readback")
    os.makedirs(rb, exist_ok=True)
    dst = os.path.join(rb, name)
    shutil.copyfile(os.path.join(ws, "publish", name), dst)
    call_chain(None, "s5_publish.py", ["--ws", ws, "readback", "--downloaded", dst], cwd=cwd, expect=0)
    return dst


def chmod_sigma(inst_dir: str, mode: int) -> None:
    sd = os.path.join(inst_dir, "referee_sigma")
    for f in sorted(os.listdir(sd)):
        os.chmod(os.path.join(sd, f), mode)


def extract_hex_tokens(paths: list[str]) -> tuple[set[str], int]:
    """Collect all lowercase hex runs of length 12..64 from the given files/dirs."""
    files = []
    for p in paths:
        if os.path.isdir(p):
            for dp, _dn, fs in os.walk(p):
                for f in sorted(fs):
                    files.append(os.path.join(dp, f))
        elif os.path.isfile(p):
            files.append(p)
    toks = set()
    for fp in files:
        txt = open(fp, "rb").read().decode("utf-8", errors="ignore").lower()
        for m in HEX_GE12.findall(txt):
            toks.add(m)
            if len(m) > 12:
                # Keep full token (matching checks full or prefix up to token len)
                pass
    return toks, len(files)


def write_len_bytes(fh, b: bytes) -> None:
    fh.write(f"{len(b)}\n".encode("ascii"))
    fh.write(b)
    fh.write(b"\n")


def run_attempt_through_gate_A(ws: str, stub: str, inst_dir: str, derived_sha: str, cwd: str,
                               prior_ws: str | None = None) -> tuple[str, list[str]]:
    """Run chain R from s0_preflight through Job A gate (RUN_B) with SIGMA chmod 000!"""
    pf_args = ["--ws", ws, "--rehearsal", "--instance", inst_dir, "--campaign-sha256", derived_sha]
    if prior_ws:
        pf_args += ["--prior-attempt-ws", prior_ws]
    call_chain(stub, "s0_preflight.py", pf_args, cwd=cwd, expect=0)
    readback(ws, "RUN_FILES.sha256", cwd=cwd)
    rfh = sha256_file(os.path.join(ws, "publish", "RUN_FILES.sha256"))
    call_chain(stub, "api_smoke.py", ["--ws", ws, "offline"], cwd=cwd, expect=0)
    call_chain(stub, "s2_backend.py", ["--ws", ws, "--backend", "ibm_kingston"], cwd=cwd, expect=0)
    snaps = sorted(f for f in os.listdir(os.path.join(ws, "operator")) if f.startswith("calib_ibm_kingston"))
    call_chain(stub, "s4a_layout.py", ["--ws", ws, "--snapshot", os.path.join(ws, "operator", snaps[-1])], cwd=cwd, expect=0)
    call_chain(stub, "s4b_prepare.py", ["--ws", ws, "--backend", "ibm_kingston"], cwd=cwd, expect=0)
    call_chain(stub, "s4c_audit.py", ["--ws", ws, "--job", "A"], cwd=cwd, expect=0)
    call_chain(stub, "s4c_audit.py", ["--ws", ws, "--job", "B"], cwd=cwd, expect=0)
    call_chain(stub, "s4p_order.py", ["--ws", ws, "check"], cwd=cwd, expect=0)
    # Probe P1
    call_chain(stub, "s3_probe.py", ["--ws", ws, "declare", "--set", "P1"], cwd=cwd, expect=0)
    call_chain(stub, "s3_probe.py", ["--ws", ws, "build", "--job", "P1", "--backend", "ibm_kingston"], cwd=cwd, expect=0)
    call_chain(stub, "s3_probe.py", ["--ws", ws, "submit", "--job", "P1", "--backend", "ibm_kingston",
                                     "--confirm", "P1", "--public-run-files", rfh], cwd=cwd, expect=0)
    call_chain(stub, "s3_probe.py", ["--ws", ws, "fetch", "--job", "P1"], cwd=cwd, expect=0)
    # Pre-job PRE
    call_chain(stub, "s3c_calib.py", ["--ws", ws, "build", "--backend", "ibm_kingston"], cwd=cwd, expect=0)
    call_chain(stub, "s4c_audit.py", ["--ws", ws, "--job", "PRE"], cwd=cwd, expect=0)
    call_chain(stub, "s3c_calib.py", ["--ws", ws, "submit", "--backend", "ibm_kingston",
                                      "--confirm", "PRE", "--public-run-files", rfh], cwd=cwd, expect=0)
    call_chain(stub, "s3c_calib.py", ["--ws", ws, "fetch"], cwd=cwd, expect=0)
    call_chain(stub, "s3c_calib.py", ["--ws", ws, "evaluate"], cwd=cwd, expect=0)
    # Job A
    call_chain(stub, "s4d_submit.py", ["--ws", ws, "plan", "--job", "A"], cwd=cwd, expect=0)
    call_chain(stub, "s4d_submit.py", ["--ws", ws, "submit", "--job", "A", "--confirm", "A",
                                       "--public-run-files", rfh], cwd=cwd, expect=0)
    call_chain(stub, "s4e_fetch.py", ["--ws", ws, "fetch", "--job", "A"], cwd=cwd, expect=0)
    call_chain(stub, "s4f_analyst.py", ["--ws", ws, "prepare", "--job", "A"], cwd=cwd, expect=0)
    call_chain(stub, "s4f_analyst.py", ["--ws", ws, "run", "--job", "A"], cwd=cwd, expect=0)
    cA = readback(ws, "commitments_A.txt", cwd=cwd)
    sA = readback(ws, "shots_A.sha256", cwd=cwd)
    call_chain(stub, "s4g_referee.py", ["--ws", ws, "refetch", "--job", "A", "--public-file", sA], cwd=cwd, expect=0)
    call_chain(stub, "s4g_referee.py", ["--ws", ws, "gate", "--public-file", cA, "--public-file", sA], cwd=cwd, expect=0)
    return rfh, ["--public-file", cA, "--public-file", sA]


def main():
    root = "/tmp/v43_eval6_h1h2_sigma"
    if os.path.exists(root):
        # Ensure any chmod 000 files from interrupted runs are writable before rmtree
        for dp, _dn, fs in os.walk(root):
            for f in fs:
                try:
                    os.chmod(os.path.join(dp, f), 0o600)
                except OSError:
                    pass
        shutil.rmtree(root)
    os.makedirs(root, mode=0o700)

    c43 = json.load(open(V43_PATH))
    assert sha256_file(V43_PATH) == V43_SHA
    STUB = load_mod(os.path.join(REF, "stub_runtime_src.py"), "v4_stub_src")
    HW = load_mod(os.path.join(REF, "hwlib.py"), "v4_hwlib")

    res = {
        "registration_sha256": V43_SHA,
        "reblind_and_derive_check": {},
        "seal_separation_stopped_attempt": {},
        "unburned_instance_reuse": {},
        "happy_path_and_burn_rules": {},
        "record_burn_test": {},
        "sigma_enumeration_7257600": {},
        "per_id_and_isa_hash_scan": {},
    }

    inst_main = os.path.join(root, "inst_main")
    try:
        # ------------------------------------------------------------------
        # 1. Re-blind prepare against FROZEN campaign_v4_3.json + derive_check
        # ------------------------------------------------------------------
        call_sec("reblind_v4x.py", [
            "prepare", "--registration", V43_PATH, "--registration-sha256", V43_SHA, "--out", inst_main
        ], cwd=root, expect=0)

        inst_meta = json.load(open(os.path.join(inst_main, "INSTANCE.json")))
        derived_sha = inst_meta["derived_sha256"]
        D = json.load(open(os.path.join(inst_main, "public", "campaign_reblinded.json")))

        # Check seal permissions (0700 dirs, 0600 files)
        perm_ok = True
        for dname in ("operator", "referee_psi", "referee_sigma"):
            dp = os.path.join(inst_main, dname)
            if (os.stat(dp).st_mode & 0o777) != 0o700:
                perm_ok = False
        for rel in (
            "referee_psi/psi_map.json", "referee_psi/psi_secret.json", "referee_psi/pub_order_seed.json",
            "referee_sigma/sigma_map.json", "referee_sigma/sigma_secret.json",
            "operator/manifest_secret.json",
        ):
            fp = os.path.join(inst_main, rel)
            if (os.stat(fp).st_mode & 0o777) != 0o600:
                perm_ok = False

        # derive_check --mode public
        rc_pub, out_pub = call_sec("derive_check.py", ["--instance", inst_main], cwd=root, expect=0)

        # LOCK SIGMA SEAL (chmod 000) NOW!
        chmod_sigma(inst_main, 0)

        # derive_check --mode psi --mode operator WITH SIGMA chmod 000!
        rc_po, out_po = call_sec("derive_check.py", ["--instance", inst_main, "--mode", "psi", "--mode", "operator"],
                                 cwd=root, expect=0)

        res["reblind_and_derive_check"] = {
            "prepare_ok": True,
            "derived_sha256": derived_sha,
            "seal_permissions_0600_0700_ok": perm_ok,
            "derive_check_public_ok": (rc_pub == 0 and "PASS" in out_pub),
            "derive_check_psi_operator_with_sigma_000_ok": (rc_po == 0 and "PASS" in out_po),
            "reblinding_keys_count": len(D.get("reblinding", {})),
            "reblinding_keys_exact": (
                sorted(D.get("reblinding", {}).keys()) == sorted(c43["reblind_derivation"]["reblinding_block_keys"])
            ),
            "no_unsalted_manifest_field": ("operator_manifest_sha256" not in D.get("reblinding", {})),
        }

        # ------------------------------------------------------------------
        # 2. Stopped Attempt (`ws_stopped`) with SIGMA chmod 000 throughout!
        # ------------------------------------------------------------------
        stub_stop = os.path.join(root, "stub_stopped")
        os.makedirs(stub_stop)
        STUB.write(stub_stop, {"version": "0.51.0", "pending_reads": {}, "usage_pending_reads": {}})
        ws_stopped = os.path.join(root, "ws_stopped")

        rfh_stop, pf_A_stop = run_attempt_through_gate_A(ws_stopped, stub_stop, inst_main, derived_sha, cwd=root)

        # Check gate A succeeded with RUN_B / SUBMIT
        gate_A_stop = json.load(open(os.path.join(ws_stopped, "publish", "gate_A.json")))
        assert gate_A_stop["gate_action"] == "RUN_B", f"Unexpected gate A: {gate_A_stop}"

        # Close-out WITHOUT running Job B (SIGMA STILL chmod 000!)
        call_chain(stub_stop, "s4g_referee.py", ["--ws", ws_stopped, "final"] + pf_A_stop, cwd=root, expect=0)
        # Package return archive (SIGMA STILL chmod 000!)
        call_chain(stub_stop, "s6_package.py", ["--ws", ws_stopped], cwd=root, expect=0)

        out_stop = json.load(open(os.path.join(ws_stopped, "publish", "outcome.json")))
        hyg_stop = json.load(open(os.path.join(ws_stopped, "return", "sigma_hygiene.json")))
        preflight_stop = json.load(open(os.path.join(ws_stopped, "operator", "preflight.json")))
        audA_stop = json.load(open(os.path.join(ws_stopped, "operator", "audit_receipt_A.json")))
        audB_stop = json.load(open(os.path.join(ws_stopped, "operator", "audit_receipt_B.json")))
        sums_top = open(os.path.join(ws_stopped, "return", "SHA256SUMS")).read()
        opened_map_exists_stop = os.path.exists(os.path.join(ws_stopped, "referee_sealed", "opened_map.json"))

        # Check S1 (no plain manifest sha in preflight.json), S2 (no isa_manifest_sha256 in public audit receipts),
        # S3 (sigma closed), S5 (top-level SHA256SUMS publishable-only)
        plain_opman_sha = sha256_file(os.path.join(inst_main, "operator", "manifest.json"))
        s1_clean = (
            preflight_stop["run_files"].get("form") == "public"
            and plain_opman_sha not in json.dumps(preflight_stop).lower()
        )
        s2_clean = (
            "isa_manifest_sha256" not in audA_stop
            and "isa_manifest_sha256" not in audB_stop
            and os.path.isfile(os.path.join(ws_stopped, "operator", "isa", "audit_binding_A.json"))
            and os.path.isfile(os.path.join(ws_stopped, "operator", "isa", "audit_binding_B.json"))
        )
        s5_sums_clean = (
            "operator_side/" not in sums_top
            and "referee_sealed/" not in sums_top
            and os.path.isfile(os.path.join(ws_stopped, "return", "operator_side", "SHA256SUMS"))
            and os.path.isfile(os.path.join(ws_stopped, "return", "referee_sealed", "SHA256SUMS"))
        )

        res["seal_separation_stopped_attempt"] = {
            "sigma_chmod_000_throughout": True,
            "gate_A_action": gate_A_stop["gate_action"],
            "outcome": out_stop["outcome"],
            "sigma_seal_field": out_stop.get("sigma_seal"),
            "sigma_seal_closed": str(out_stop.get("sigma_seal", "")).startswith("closed"),
            "opened_map_written": opened_map_exists_stop,
            "verdict_due": hyg_stop["verdict_due"],
            "sigma_seal_opened": hyg_stop["sigma_seal_opened"],
            "hygiene_findings": hyg_stop["hygiene"]["n_findings"],
            "leakscan_exit": hyg_stop["leakscan_exit"],
            "instance_burned": hyg_stop["instance"]["burned"],
            "instance_reusable": hyg_stop["instance"]["reusable_for_a_new_attempt"],
            "S1_preflight_public_only": s1_clean,
            "S2_audit_receipt_split": s2_clean,
            "S5_sha256sums_split": s5_sums_clean,
            "all_ok": (
                gate_A_stop["gate_action"] == "RUN_B"
                and out_stop["outcome"] == "no-conclusion"
                and str(out_stop.get("sigma_seal", "")).startswith("closed")
                and not opened_map_exists_stop
                and hyg_stop["verdict_due"] is False
                and hyg_stop["sigma_seal_opened"] is False
                and hyg_stop["hygiene"]["n_findings"] == 0
                and hyg_stop["leakscan_exit"] == 0
                and hyg_stop["instance"]["burned"] is False
                and hyg_stop["instance"]["reusable_for_a_new_attempt"] is True
                and s1_clean and s2_clean and s5_sums_clean
            ),
        }

        # ------------------------------------------------------------------
        # 3. Unburned instance reuse test (with --prior-attempt-ws ws_stopped, SIGMA STILL 000!)
        # ------------------------------------------------------------------
        ws_reuse = os.path.join(root, "ws_reuse_check")
        rc_reuse, out_reuse = call_chain(
            None, "s0_preflight.py",
            ["--ws", ws_reuse, "--rehearsal", "--instance", inst_main,
             "--campaign-sha256", derived_sha, "--prior-attempt-ws", ws_stopped],
            cwd=root, expect=0,
        )
        res["unburned_instance_reuse"] = {
            "preflight_accepts_unburned_instance_with_prior_ws": (rc_reuse == 0),
        }

        # ------------------------------------------------------------------
        # 4. Full Happy Path (`ws_happy`) with SIGMA 000 until final unseal + Burn rules
        # ------------------------------------------------------------------
        stub_happy = os.path.join(root, "stub_happy")
        os.makedirs(stub_happy)
        STUB.write(stub_happy, {"version": "0.51.0", "pending_reads": {}, "usage_pending_reads": {}})
        ws_happy = os.path.join(root, "ws_happy")

        rfh_happy, pf_A_happy = run_attempt_through_gate_A(ws_happy, stub_happy, inst_main, derived_sha, cwd=root)
        # Release order seed (PSI seal only; SIGMA STILL 000!)
        call_chain(stub_happy, "s4p_order.py", ["--ws", ws_happy, "release"], cwd=root, expect=0)
        # Submit Job B (SIGMA STILL 000!) -> MUST BURN INSTANCE via targets_job_submission_intent!
        call_chain(stub_happy, "s4d_submit.py", ["--ws", ws_happy, "submit", "--job", "B", "--confirm", "B",
                                                 "--public-run-files", rfh_happy], cwd=root, expect=0)

        ledger_p = os.path.join(inst_main, "USE_LEDGER.jsonl")
        ledger_mode_ok = (os.stat(ledger_p).st_mode & 0o777) == 0o600
        ledger_after_jobB = [json.loads(x) for x in open(ledger_p) if x.strip()]
        has_jobB_burn = any(u.get("kind") == "targets_job_submission_intent" and u.get("burn") for u in ledger_after_jobB)
        # Verify USE_LEDGER.jsonl contains NO new IDs!
        ledger_txt_after_jobB = open(ledger_p).read()
        all_new_ids = {p["id"] for j in D["jobs"] for p in j["pubs"] if p["role"] in ("target", "kat", "kf")}
        ledger_no_ids = all(nid not in ledger_txt_after_jobB for nid in all_new_ids)

        # New attempt preflight MUST be REFUSED right after Job B submission intent!
        ws_ref_jobB = os.path.join(root, "ws_refused_jobB")
        rc_ref_jobB, out_ref_jobB = call_chain(
            None, "s0_preflight.py",
            ["--ws", ws_ref_jobB, "--rehearsal", "--instance", inst_main, "--campaign-sha256", derived_sha],
            cwd=root, expect=1,
        )

        # Continue Job B fetch -> analyst -> order verify -> refetch (SIGMA STILL 000!)
        call_chain(stub_happy, "s4e_fetch.py", ["--ws", ws_happy, "fetch", "--job", "B"], cwd=root, expect=0)
        call_chain(stub_happy, "s4f_analyst.py", ["--ws", ws_happy, "prepare", "--job", "B"], cwd=root, expect=0)
        call_chain(stub_happy, "s4f_analyst.py", ["--ws", ws_happy, "run", "--job", "B"], cwd=root, expect=0)
        call_chain(stub_happy, "s4p_order.py", ["--ws", ws_happy, "verify"], cwd=root, expect=0)
        cB = readback(ws_happy, "commitments_B.txt", cwd=cwd if False else root)
        sB = readback(ws_happy, "shots_B.sha256", cwd=root)
        call_chain(stub_happy, "s4g_referee.py", ["--ws", ws_happy, "refetch", "--job", "B", "--public-file", sB],
                   cwd=root, expect=0)
        pf_AB = pf_A_happy + ["--public-file", cB, "--public-file", sB]

        # Attempt s4g final while SIGMA is STILL chmod 000 -> MUST hit PermissionError AFTER dupblock_B + burn record!
        rc_locked_final, out_locked_final = call_chain(
            stub_happy, "s4g_referee.py", ["--ws", ws_happy, "final"] + pf_AB, cwd=root, expect=1,
        )
        dupblock_before_sigma = os.path.isfile(os.path.join(ws_happy, "publish", "dupblock_B.json"))
        ledger_after_sigma_try = [json.loads(x) for x in open(ledger_p) if x.strip()]
        has_sigma_burn = any(u.get("kind") == "sigma_seal_opened" and u.get("burn") for u in ledger_after_sigma_try)

        # Now unlock SIGMA (chmod 0600) and run final + s6_package!
        chmod_sigma(inst_main, 0o600)
        call_chain(stub_happy, "s4g_referee.py", ["--ws", ws_happy, "final"] + pf_AB, cwd=root, expect=0)
        call_chain(stub_happy, "s6_package.py", ["--ws", ws_happy], cwd=root, expect=0)

        out_happy = json.load(open(os.path.join(ws_happy, "publish", "outcome.json")))
        hyg_happy = json.load(open(os.path.join(ws_happy, "return", "sigma_hygiene.json")))

        # Verify s0_preflight REFUSES after SIGMA open!
        ws_ref_sigma = os.path.join(root, "ws_refused_sigma")
        rc_ref_sigma, out_ref_sigma = call_chain(
            None, "s0_preflight.py",
            ["--ws", ws_ref_sigma, "--rehearsal", "--instance", inst_main, "--campaign-sha256", derived_sha],
            cwd=root, expect=1,
        )

        # Defense in depth: copy inst_main WITHOUT USE_LEDGER.jsonl and pass --prior-attempt-ws ws_happy -> MUST REFUSE!
        inst_no_ledger = os.path.join(root, "inst_no_ledger")
        shutil.copytree(inst_main, inst_no_ledger)
        os.remove(os.path.join(inst_no_ledger, "USE_LEDGER.jsonl"))
        ws_ref_did = os.path.join(root, "ws_refused_defense_in_depth")
        rc_ref_did, out_ref_did = call_chain(
            None, "s0_preflight.py",
            ["--ws", ws_ref_did, "--rehearsal", "--instance", inst_no_ledger,
             "--campaign-sha256", derived_sha, "--prior-attempt-ws", ws_happy],
            cwd=root, expect=1,
        )

        res["happy_path_and_burn_rules"] = {
            "all_steps_before_final_passed_with_sigma_000": True,
            "use_ledger_mode_0600": ledger_mode_ok,
            "use_ledger_contains_no_ids": ledger_no_ids,
            "jobB_intent_burned_instance": has_jobB_burn,
            "preflight_refused_after_jobB_intent": (rc_ref_jobB != 0 and "BURNED" in out_ref_jobB),
            "locked_final_hit_permission_error": (rc_locked_final != 0 and "PermissionError" in out_locked_final),
            "dupblock_B_published_before_sigma_open": dupblock_before_sigma,
            "sigma_open_burn_recorded_before_read": has_sigma_burn,
            "happy_outcome": out_happy["outcome"],
            "happy_certified_correct": out_happy["n_certified_correct"],
            "happy_false_reported": out_happy["n_false_reported"],
            "happy_randomisation_p": (out_happy.get("randomisation") or {}).get("p"),
            "happy_hygiene_findings": hyg_happy["hygiene"]["n_findings"],
            "happy_leakscan_exit": hyg_happy["leakscan_exit"],
            "happy_instance_burned": hyg_happy["instance"]["burned"],
            "preflight_refused_after_sigma_open": (rc_ref_sigma != 0 and "BURNED" in out_ref_sigma),
            "preflight_refused_defense_in_depth_without_ledger": (rc_ref_did != 0 and "BURNED" in out_ref_did),
            "all_ok": (
                ledger_mode_ok and ledger_no_ids and has_jobB_burn
                and rc_ref_jobB != 0 and "BURNED" in out_ref_jobB
                and rc_locked_final != 0 and "PermissionError" in out_locked_final
                and dupblock_before_sigma and has_sigma_burn
                and out_happy["outcome"] == "success"
                and out_happy["n_certified_correct"] == 10
                and out_happy["n_false_reported"] == 0
                and hyg_happy["hygiene"]["n_findings"] == 0
                and hyg_happy["leakscan_exit"] == 0
                and hyg_happy["instance"]["burned"] is True
                and rc_ref_sigma != 0 and "BURNED" in out_ref_sigma
                and rc_ref_did != 0 and "BURNED" in out_ref_did
            ),
        }

        # ------------------------------------------------------------------
        # 5. Independent --record-burn test on fresh instance
        # ------------------------------------------------------------------
        inst_rb = os.path.join(root, "inst_burn_rb")
        call_sec("reblind_v4x.py", [
            "prepare", "--registration", V43_PATH, "--registration-sha256", V43_SHA, "--out", inst_rb
        ], cwd=root, expect=0)
        rb_sha = json.load(open(os.path.join(inst_rb, "INSTANCE.json")))["derived_sha256"]
        ws_rb1 = os.path.join(root, "ws_rb1")
        call_chain(None, "s0_preflight.py", [
            "--ws", ws_rb1, "--rehearsal", "--instance", inst_rb, "--campaign-sha256", rb_sha
        ], cwd=root, expect=0)
        rc_burn, out_burn = call_chain(None, "s6_package.py", [
            "--ws", ws_rb1, "--record-burn", "independent verifier test release"
        ], cwd=root, expect=0)
        rb_ledger = [json.loads(x) for x in open(os.path.join(inst_rb, "USE_LEDGER.jsonl")) if x.strip()]
        has_rb_burn = any(u.get("kind") == "user_recorded_release" and u.get("burn") for u in rb_ledger)
        ws_rb2 = os.path.join(root, "ws_rb2")
        rc_rb2, out_rb2 = call_chain(None, "s0_preflight.py", [
            "--ws", ws_rb2, "--rehearsal", "--instance", inst_rb, "--campaign-sha256", rb_sha
        ], cwd=root, expect=1)
        res["record_burn_test"] = {
            "record_burn_exit": rc_burn,
            "ledger_recorded_user_release_burn": has_rb_burn,
            "preflight_refused_after_record_burn": (rc_rb2 != 0 and "BURNED" in out_rb2),
            "all_ok": (rc_burn == 0 and has_rb_burn and rc_rb2 != 0 and "BURNED" in out_rb2),
        }

        # ------------------------------------------------------------------
        # 6. Full 10! * 2! = 7,257,600 C++ CommonCrypto SHA-256 Enumeration
        # ------------------------------------------------------------------
        enum_bin = os.path.join(root, "sigma_enum_bin")
        r_cc = subprocess.run(
            ["clang++", "-O3", "-std=c++17", "-pthread", CPP_SRC, "-o", enum_bin],
            capture_output=True, text=True,
        )
        assert r_cc.returncode == 0, f"clang++ failed: {r_cc.stderr}"

        # Collect public hex tokens (>=12 hex chars) from the 3 real groups
        toks_inst, n_files_inst = extract_hex_tokens([
            os.path.join(inst_main, "INSTANCE.json"),
            os.path.join(inst_main, "public"),
        ])
        toks_stop, n_files_stop = extract_hex_tokens([
            os.path.join(ws_stopped, "return", "public"),
            os.path.join(ws_stopped, "return", "SHA256SUMS"),
            os.path.join(ws_stopped, "return", "leakscan_public.json"),
            os.path.join(ws_stopped, "return", "sigma_hygiene.json"),
        ])
        toks_happy, n_files_happy = extract_hex_tokens([
            os.path.join(ws_happy, "return", "public"),
            os.path.join(ws_happy, "return", "SHA256SUMS"),
            os.path.join(ws_happy, "return", "leakscan_public.json"),
            os.path.join(ws_happy, "return", "sigma_hygiene.json"),
        ])

        # Compute positive control hashes from our throwaway inst_main private files (in memory, NEVER printing keys!)
        opman_raw = open(os.path.join(inst_main, "operator", "manifest.json"), "rb").read()
        opman_obj = json.loads(opman_raw.decode("utf-8"))
        pos_op_dump = sha256_bytes(opman_raw)
        pos_op_dump_p16 = pos_op_dump[:16]
        pos_op_canon = sha256_bytes(canonical(opman_obj))

        sigma_raw = open(os.path.join(inst_main, "referee_sigma", "sigma_map.json"), "rb").read()
        sigma_obj = json.loads(sigma_raw.decode("utf-8"))
        pos_sigma_dump = sha256_bytes(sigma_raw)
        pos_sigma_canon = sha256_bytes(canonical(sigma_obj))

        # Construct v4.2-style full run-file digest wrapper using ws_stopped's real inventory!
        cfg_stop = HW.load_config(ws_stopped, verify=False)
        inv_pub_stop = HW.inventory(cfg_stop, D, ws_stopped)
        inv_v42 = {k: v for k, v in inv_pub_stop.items() if not k.startswith("INSTANCE:")}
        for k in ("analyst_view", "allowlist"):
            inv_v42[cfg_stop[k]] = sha256_file(HW.rp(cfg_stop, cfg_stop[k]))
        man_key = cfg_stop["manifest"]
        sentinel = "X" * 64
        inv_v42[man_key] = sentinel
        inv_str = "".join(f"{k}:{v}\n" for k, v in sorted(inv_v42.items()))
        inv_prefix, inv_suffix = inv_str.split(sentinel)
        pos_v42_inv = sha256_bytes((inv_prefix + pos_op_dump + inv_suffix).encode("utf-8"))

        # Build templates strictly from PUBLIC files (campaign_v4_3, w8_hdirect/qasm/, inst_main/public/campaign_reblinded.json)
        t_ids = sorted({p["id"] for j in D["jobs"] for p in j["pubs"] if p["role"] == "target"})
        k_ids = sorted({p["id"] for j in D["jobs"] for p in j["pubs"] if p["role"] == "kat"})
        f_ids = sorted({p["id"] for j in D["jobs"] for p in j["pubs"] if p["role"] == "kf"})
        assert len(t_ids) == 10 and len(k_ids) == 2 and len(f_ids) == 1
        all_13 = sorted(t_ids + k_ids + f_ids)
        role_of = {i: "target" for i in t_ids}
        role_of.update({i: "kat" for i in k_ids})
        role_of[f_ids[0]] = "kf"

        # Base w8 circuits by role (from PUBLIC w8_hdirect/qasm/manifest.json + campaign_v4_3.json!)
        w8_man = json.load(open(os.path.join(R6, "w8_hdirect", "qasm", "manifest.json")))
        base_roles = {p["id"]: p["role"] for j in c43["jobs"] for p in j["pubs"] if p["role"] in ("target", "kat", "kf")}
        base_texts = {"target": [], "kat": [], "kf": []}
        for row in w8_man["circuits"]:
            if row["id"] in base_roles:
                txt = open(os.path.join(R6, "w8_hdirect", row["file"]), encoding="utf-8").read()
                base_texts[base_roles[row["id"]]].append(txt)
        assert len(base_texts["target"]) == 10 and len(base_texts["kat"]) == 2 and len(base_texts["kf"]) == 1

        # Precompute candidate per-ID circuit SHA-256 matrix
        t_hashes = [
            [sha256_bytes(FILE_ID_RX.sub(f"// file id: {nid}", bt).encode("utf-8")) for bt in base_texts["target"]]
            for nid in t_ids
        ]
        k_hashes = [
            [sha256_bytes(FILE_ID_RX.sub(f"// file id: {nid}", bt).encode("utf-8")) for bt in base_texts["kat"]]
            for nid in k_ids
        ]
        f_hash = sha256_bytes(FILE_ID_RX.sub(f"// file id: {f_ids[0]}", base_texts["kf"][0]).encode("utf-8"))

        # Split OP_DUMP, OP_CANON, ID_LINES around 13 unique 64-char markers
        markers13 = [f"@@HASH_SLOT_{i:02d}@@" + "Z" * 48 for i in range(13)]
        dummy_rows = [
            dict(id=nid, file=f"circuits/{nid}.qasm", sha256=markers13[i], role=role_of[nid])
            for i, nid in enumerate(all_13)
        ]
        opman_skel = {k: v for k, v in w8_man.items() if k != "circuits"}
        opman_skel.update(
            note="OPERATOR manifest of a re-blinded instance (reblind_v4x v2; per-ID circuit hashes: operator "
                 "side only, never published before the final verdict; its public trace is the SALTED "
                 "operator_manifest_commitment_sha256)",
            circuits=dummy_rows,
        )
        op_dump_str = dump_bytes(opman_skel).decode("utf-8")
        op_canon_str = canonical(opman_skel).decode("ascii")
        id_lines_str = "".join(f"{nid}:{markers13[i]}\n" for i, nid in enumerate(all_13))

        def split_by_markers(s: str, ms: list[str]) -> list[bytes]:
            parts = []
            cur = s
            for m in ms:
                head, cur = cur.split(m, 1)
                parts.append(head.encode("utf-8"))
            parts.append(cur.encode("utf-8"))
            return parts

        op_dump_parts = split_by_markers(op_dump_str, markers13)
        op_canon_parts = split_by_markers(op_canon_str, markers13)
        id_lines_parts = split_by_markers(id_lines_str, markers13)

        # SIGMA_DUMP & SIGMA_CANON templates (10 key markers)
        markers10 = [900001 + i for i in range(10)]
        sigma_skel = dict(
            format="r6-reblind-v4x-sigma/1",
            seal="SIGMA (target assignment; opened only by the final verdict)",
            circuits={nid: dict(role="target", key=markers10[i]) for i, nid in enumerate(t_ids)},
        )
        sigma_dump_parts = split_by_markers(dump_bytes(sigma_skel).decode("utf-8"), [str(m) for m in markers10])
        sigma_canon_parts = split_by_markers(canonical(sigma_skel).decode("ascii"), [str(m) for m in markers10])

        # JOINT_CANON template (12 variable key markers in sorted ID order; KF key is null)
        markers12 = []
        joint_circs = {}
        mi = 0
        for nid in all_13:
            if role_of[nid] == "kf":
                joint_circs[nid] = dict(role="kf", key=None)
            else:
                mk = 910001 + mi
                mi += 1
                markers12.append(str(mk))
                joint_circs[nid] = dict(role=role_of[nid], key=mk)
        joint_skel = dict(format="r6-reblind-v4x-sealed/1", circuits=joint_circs)
        joint_canon_parts = split_by_markers(canonical(joint_skel).decode("ascii"), markers12)

        # Write spec file in /tmp and run C++ enumerator!
        groups_spec = [
            ("inst_public", sorted(toks_inst)),
            ("stopped_return_public", sorted(toks_stop)),
            ("happy_return_public", sorted(toks_happy)),
            ("POSCTRL_op_dump", [pos_op_dump]),
            ("POSCTRL_op_dump_prefix16", [pos_op_dump_p16]),
            ("POSCTRL_op_canon", [pos_op_canon]),
            ("POSCTRL_v42_inv", [pos_v42_inv]),
            ("POSCTRL_sigma_dump", [pos_sigma_dump]),
            ("POSCTRL_sigma_canon", [pos_sigma_canon]),
        ]
        spec_path = os.path.join(root, "enum_spec.bin")
        with open(spec_path, "wb") as fh:
            fh.write(f"{len(groups_spec)}\n".encode("ascii"))
            for gname, gtoks in groups_spec:
                fh.write(f"GROUP {gname} {len(gtoks)}\n".encode("ascii"))
                for t in gtoks:
                    fh.write((t + "\n").encode("ascii"))

            def write_sec(name: str, parts: list[bytes]):
                fh.write(f"SECTION {name} {len(parts)}\n".encode("ascii"))
                for p in parts:
                    write_len_bytes(fh, p)

            write_sec("OP_DUMP", op_dump_parts)
            write_sec("OP_CANON", op_canon_parts)
            write_sec("ID_LINES", id_lines_parts)
            write_sec("INV_WRAP", [inv_prefix.encode("utf-8"), inv_suffix.encode("utf-8")])
            write_sec("SIGMA_DUMP", sigma_dump_parts)
            write_sec("SIGMA_CANON", sigma_canon_parts)
            write_sec("JOINT_CANON", joint_canon_parts)

            fh.write(b"SECTION SLOT_META\n")
            t_pos = {nid: i for i, nid in enumerate(t_ids)}
            k_pos = {nid: i for i, nid in enumerate(k_ids)}
            for nid in all_13:
                if role_of[nid] == "target":
                    fh.write(f"T {t_pos[nid]}\n".encode("ascii"))
                elif role_of[nid] == "kat":
                    fh.write(f"K {k_pos[nid]}\n".encode("ascii"))
                else:
                    fh.write(b"F 0\n")

            fh.write(b"SECTION CIRCUIT_HASHES\n")
            for row in t_hashes:
                fh.write((" ".join(row) + "\n").encode("ascii"))
            for row in k_hashes:
                fh.write((" ".join(row) + "\n").encode("ascii"))
            fh.write((f_hash + "\n").encode("ascii"))

            kk = sorted(c43["kat_key_set"])
            fh.write(f"SECTION KAT_KEYS {kk[0]} {kk[1]}\n".encode("ascii"))

        r_enum = subprocess.run([enum_bin, spec_path], capture_output=True, text=True)
        assert r_enum.returncode == 0, f"sigma_enum_bin failed: {r_enum.stderr}"
        enum_out = json.loads(r_enum.stdout)

        # ------------------------------------------------------------------
        # 7. Per-ID delivered circuit hashes + ISA/QPY/referee_sealed hashes check
        #    plus exhaustive 64-hex token classification on inst_main public files
        # ------------------------------------------------------------------
        cal_public_pins = {c43["pins"][rel].lower() for rel in c43["calibration"]["circuits"].values()}
        per_id_forbidden = set()
        for row in t_hashes:
            per_id_forbidden.update(row)
        for row in k_hashes:
            per_id_forbidden.update(row)
        per_id_forbidden.add(f_hash)
        # Add ISA/QPY/referee_sealed hashes from both ws_stopped and ws_happy
        # Separate out the 4 frozen public CALA..CALD delivered QASM pins (which are public in campaign_v4_3.json!)
        hw_forb_all = set()
        for ws_x in (ws_stopped, ws_happy):
            cfg_x = HW.load_config(ws_x, verify=False)
            for h_val in HW.sigma_dependent_digests(cfg_x, D, ws_x).keys():
                hw_forb_all.add(h_val.lower())
        overlap_with_frozen_v43 = hw_forb_all & {h.lower() for h in HEX64.findall(open(V43_PATH).read())}
        overlap_strictly_cal = (overlap_with_frozen_v43 <= cal_public_pins)
        per_id_forbidden |= (hw_forb_all - cal_public_pins)

        def check_forbidden_against(toks: set[str]) -> int:
            hits = 0
            for t in toks:
                if len(t) == 64:
                    if t in per_id_forbidden:
                        hits += 1
                else:
                    if any(f.startswith(t) for f in per_id_forbidden):
                        hits += 1
            return hits

        per_id_hits = {
            "n_forbidden_reblinded_and_private_digests": len(per_id_forbidden),
            "hw_sigma_dependent_overlap_with_frozen_v43_count": len(overlap_with_frozen_v43),
            "hw_sigma_dependent_overlap_strictly_cal_pins": overlap_strictly_cal,
            "inst_public_hits": check_forbidden_against(toks_inst),
            "stopped_return_public_hits": check_forbidden_against(toks_stop),
            "happy_return_public_hits": check_forbidden_against(toks_happy),
            "posctrl_exact_hit": (pos_op_dump in per_id_forbidden),
        }

        # Exhaustive 64-hex classification of inst_main public files (INSTANCE.json + public/*)
        frozen_hex64 = {h.lower() for h in HEX64.findall(open(V43_PATH).read())}
        pub_file_hex64 = {
            V43_SHA,
            derived_sha,
            sha256_file(os.path.join(inst_main, "public", "analyst_view.json")),
            sha256_file(os.path.join(inst_main, "public", "analyst_allowlist.json")),
            D["job_b_pub_order"]["registered_ids_sha256"],
        }
        rb_blk = D["reblinding"]
        salted_commit_hex64 = {
            rb_blk["sigma_commitment_sha256"],
            rb_blk["psi_commitment_sha256"],
            rb_blk["operator_manifest_commitment_sha256"],
            rb_blk["job_b_pub_order_commitment_sha256"],
        }
        inst_hex64 = {t for t in toks_inst if len(t) == 64}
        unclassified_hex64 = sorted(inst_hex64 - frozen_hex64 - pub_file_hex64 - salted_commit_hex64)
        hex64_classification = {
            "n_distinct_hex64_in_inst_public": len(inst_hex64),
            "n_from_frozen_v43": len(inst_hex64 & frozen_hex64),
            "n_public_derived_file_or_ids": len((inst_hex64 - frozen_hex64) & pub_file_hex64),
            "n_salted_or_seeded_commitments": len((inst_hex64 - frozen_hex64 - pub_file_hex64) & salted_commit_hex64),
            "n_unclassified": len(unclassified_hex64),
            "all_classified": (len(unclassified_hex64) == 0),
        }

        enum_groups = enum_out["groups"]
        real_zero = (
            enum_groups["inst_public"]["total_hits"] == 0
            and enum_groups["stopped_return_public"]["total_hits"] == 0
            and enum_groups["happy_return_public"]["total_hits"] == 0
        )
        pos_all_unique = (
            enum_groups["POSCTRL_op_dump"]["total_hits"] == 1
            and enum_groups["POSCTRL_op_dump"]["by_family"].get("op_dump") == 1
            and enum_groups["POSCTRL_op_dump_prefix16"]["total_hits"] == 1
            and enum_groups["POSCTRL_op_dump_prefix16"]["by_family"].get("op_dump") == 1
            and enum_groups["POSCTRL_op_canon"]["total_hits"] == 1
            and enum_groups["POSCTRL_op_canon"]["by_family"].get("op_canon") == 1
            and enum_groups["POSCTRL_v42_inv"]["total_hits"] == 1
            and enum_groups["POSCTRL_v42_inv"]["by_family"].get("v42_inv_digest") == 1
            and enum_groups["POSCTRL_sigma_dump"]["total_hits"] == 1
            and enum_groups["POSCTRL_sigma_dump"]["by_family"].get("sigma_dump") == 1
            and enum_groups["POSCTRL_sigma_canon"]["total_hits"] == 1
            and enum_groups["POSCTRL_sigma_canon"]["by_family"].get("sigma_canon") == 1
        )
        per_id_zero = (
            overlap_strictly_cal
            and per_id_hits["inst_public_hits"] == 0
            and per_id_hits["stopped_return_public_hits"] == 0
            and per_id_hits["happy_return_public_hits"] == 0
            and per_id_hits["posctrl_exact_hit"]
            and hex64_classification["all_classified"]
        )

        res["sigma_enumeration_7257600"] = {
            "files_scanned": {
                "inst_public": n_files_inst,
                "stopped_return_public": n_files_stop,
                "happy_return_public": n_files_happy,
            },
            "hex_tokens_extracted": {
                "inst_public": len(toks_inst),
                "stopped_return_public": len(toks_stop),
                "happy_return_public": len(toks_happy),
            },
            "cpp_enum_result": enum_out,
            "real_public_zero_hits": real_zero,
            "posctrl_all_6_unique_recovery": pos_all_unique,
            "all_ok": (real_zero and pos_all_unique),
        }
        res["per_id_and_isa_hash_scan"] = per_id_hits
        res["inst_public_hex64_classification"] = hex64_classification

        h2d_ok = (
            all(res["reblind_and_derive_check"][k] for k in (
                "prepare_ok", "seal_permissions_0600_0700_ok", "derive_check_public_ok",
                "derive_check_psi_operator_with_sigma_000_ok", "reblinding_keys_exact", "no_unsalted_manifest_field"
            ))
            and res["seal_separation_stopped_attempt"]["all_ok"]
            and res["unburned_instance_reuse"]["preflight_accepts_unburned_instance_with_prior_ws"]
            and res["happy_path_and_burn_rules"]["all_ok"]
            and res["record_burn_test"]["all_ok"]
        )
        h2ef_ok = (real_zero and pos_all_unique and per_id_zero)

        res["summary"] = {
            "H2d_verdict": "MET" if h2d_ok else "NOT MET",
            "H2ef_verdict": "MET" if h2ef_ok else "NOT MET",
            "n_joint_perms_enumerated": enum_out["n_joint_perms"],
            "total_sha256_evaluated": enum_out["total_sha256_evaluated"],
            "enum_elapsed_s": round(enum_out["elapsed_s"], 2),
            "inst_public_hits": enum_groups["inst_public"]["total_hits"],
            "stopped_return_public_hits": enum_groups["stopped_return_public"]["total_hits"],
            "happy_return_public_hits": enum_groups["happy_return_public"]["total_hits"],
            "posctrl_all_6_unique": pos_all_unique,
        }
    finally:
        # Ensure writable before rmtree so chmod 000 files never get left behind!
        for dp, _dn, fs in os.walk(root):
            for f in fs:
                try:
                    os.chmod(os.path.join(dp, f), 0o600)
                except OSError:
                    pass
        shutil.rmtree(root, ignore_errors=True)

    with open(OUT_JSON, "w") as fh:
        json.dump(res, fh, indent=2, sort_keys=True)
    print(json.dumps(res["summary"], indent=2))


if __name__ == "__main__":
    main()
