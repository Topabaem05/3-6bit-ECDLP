"""referee_isa_audit.py -- REFEREE tool: per-job delivery audit on exactly the ISA circuits that will be submitted.
Simulation / offline only: it never contacts IBM, needs no credentials and does not import qiskit-ibm-runtime.

Operator side (before EACH job):  export every transpiled circuit of the job as OpenQASM 3 with
    export_isa(isa_by_id, isa_dir)          # writes <ID>.qasm = qiskit.qasm3.dumps(circuit), returns sha256 per file
and hand the directory and the chosen T5 placement (local 0..4 -> physical qubits) to the referee.
Referee side:
    python -I referee_isa_audit.py --job A --isa-dir DIR --placement p0,p1,p2,p3,p4 \
        --sealed <path to the sealed map> --out-sealed <referee_sealed/...json> --out-public <public.json> \
        [--campaign <registration file> --campaign-sha256 HEX | --campaign-sha256-file F] \
        [--manifest <operator manifest> [--manifest-base DIR]]
Checks (audit_config.json): the REGISTERED audit (vendor copy of w10_tools/referee/circuit_audit.py, sha256 = campaign
pin), the registered CZ-count rule, placement checks, CZ skeleton, own exact laws and full instrument equality with
the pinned delivered circuit (KF: pinned law and product law; CALA..CALD and any other CAL: pattern cell).  Verdict
SUBMIT_ALLOWED only if every circuit of the job passes every required check; otherwise DO_NOT_SUBMIT (no conclusion;
fix and re-register).
The sealed output pairs IDs with results (store it under referee_sealed/ only).  The public output has counts, the
verdict and one combined sha256 over the audited ISA files -- no ID, no key.

w13 fix (check RESULTS 3-4): the CLI no longer reads the rev-1 registration and the w8 delivery manifest at fixed
paths.  --campaign/--campaign-sha256(-file) select ANY registration (rev 1, a re-blinded derived registration, or a
v4.1 amendment), the sha256 is mandatory whenever --campaign is given, and --manifest/--manifest-base select the
operator manifest whose `circuits` list ({id, file, sha256}) names the delivered (or renamed) circuits; CAL circuits
come from the manifest if listed there, else from the registration's calibration block (pinned).  The registered audit
module is used only if the given registration pins the same w10 circuit_audit.py bytes as the vendor copy.
Without these arguments the behaviour is the w12 one (rev 1 + w8 manifest).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common as C  # noqa: E402
import isa_audit as A  # noqa: E402

AUDIT_PIN = "w10_tools/referee/circuit_audit.py"


def export_isa(isa_by_id, isa_dir):
    """OPERATOR: write <ID>.qasm (qiskit.qasm3.dumps of exactly the circuit object to be submitted); return sha256s."""
    import qiskit.qasm3 as Q3
    os.makedirs(isa_dir, exist_ok=True)
    out = {}
    for cid, circ in isa_by_id.items():
        txt = Q3.dumps(circ)
        p = os.path.join(isa_dir, f"{cid}.qasm")
        with open(p, "w") as fh:
            fh.write(txt)
        out[cid] = C.sha256_bytes(txt.encode())
    return out


class Registration:
    """A registration file read ONCE: bytes hashed, compared with the expected sha256, then parsed."""

    def __init__(self, path=None, expected_sha256=None):
        if path is None:                                          # w12 behaviour: frozen rev 1
            self.path, self.sha256, self.data = C.CAMPAIGN, C.CAMPAIGN_SHA256, C.campaign()
            return
        if not expected_sha256 or len(expected_sha256) != 64:
            raise SystemExit("REFUSED: --campaign needs --campaign-sha256 HEX or --campaign-sha256-file F")
        with open(path, "rb") as fh:
            raw = fh.read()
        sha = C.sha256_bytes(raw)
        if sha != expected_sha256.lower():
            raise SystemExit(f"REFUSED: registration sha256 {sha} != expected {expected_sha256}")
        self.path, self.sha256, self.data = os.path.abspath(path), sha, json.loads(raw.decode("utf-8"))


def registered_audit_for(reg):
    """Vendor copy of the registered audit, only if `reg` pins exactly those bytes."""
    want = reg.data.get("pins", {}).get(AUDIT_PIN)
    vp = os.path.join(C.VENDOR, "circuit_audit_w10.py")
    if want is None or C.sha256_file(vp) != want:
        raise SystemExit("REFUSED: the registration does not pin the vendor copy of w10 circuit_audit.py")
    return C.load_mod(vp, "circuit_audit_registered_cli", want)


def delivered_texts(reg, manifest_path=None, manifest_base=None):
    """{id: delivered OpenQASM 3 text}: circuits of the operator manifest (sha256 checked per file) + CAL circuits of
    the registration's calibration block (pinned) unless the manifest lists them already."""
    out = {}
    if manifest_path is None:
        out.update(C.delivered_texts())                          # w8 manifest (pinned by rev 1)
    else:
        man = C.loadj(manifest_path)
        base = manifest_base or os.path.dirname(os.path.abspath(manifest_path))
        drs = man.get("derived_registration_sha256")
        if drs is not None and drs != reg.sha256:
            raise SystemExit("REFUSED: the operator manifest belongs to another registration")
        for c in man["circuits"]:
            p = os.path.join(base, c["file"])
            with open(p, "rb") as fh:
                raw = fh.read()
            if C.sha256_bytes(raw) != c["sha256"]:
                raise SystemExit("REFUSED: a delivered circuit differs from its manifest sha256")
            out[str(c["id"])] = raw.decode("utf-8")
    pins = reg.data.get("pins", {})
    for name, rel in reg.data.get("calibration", {}).get("circuits", {}).items():
        if name in out:
            continue
        p = os.path.join(C.R6, rel)
        if pins.get(rel) is None or C.sha256_file(p) != pins[rel]:
            raise SystemExit("REFUSED: a calibration circuit differs from its registration pin")
        out[name] = open(p).read()
    return out


def load_specs(sealed_path, reg):
    s = C.loadj(sealed_path)
    specs = {cid: dict(role=v["role"], key=(int(v["key"]) if v.get("key") else None)) for cid, v in s["circuits"].items()}
    for nm, bits in reg.data["calibration"]["patterns"].items():
        specs[nm] = dict(role="cal", pattern_cell=C.pattern_cell(bits))
    return specs


def run(job, isa_dir, placement, sealed_path, config_path=A.DEFAULT_CONFIG, registered=True, campaign_path=None,
        campaign_sha256=None, manifest_path=None, manifest_base=None):
    cfg = A.load_config(config_path)
    reg = Registration(campaign_path, campaign_sha256)
    jobs = {j["name"]: j for j in reg.data["jobs"]}
    if job not in jobs:
        raise SystemExit(f"job {job} is not registered")
    ids = [str(p["id"]) for p in jobs[job]["pubs"]]
    specs = load_specs(sealed_path, reg)
    pinned_text = delivered_texts(reg, manifest_path, manifest_base)
    missing_spec = [c for c in ids if c not in specs]
    missing_text = [c for c in ids if c not in pinned_text]
    if missing_spec or missing_text:
        raise SystemExit(f"REFUSED: {len(missing_spec)} circuit(s) of the job have no sealed spec and "
                         f"{len(missing_text)} no delivered circuit (wrong --sealed / --manifest for this registration?)")
    unknown_roles = sorted({specs[c]["role"] for c in ids} - set(cfg["roles"]))
    if unknown_roles:
        raise SystemExit(f"REFUSED: role(s) {unknown_roles} are not configured in the audit config")
    pins, isa, shas = {}, {}, {}
    for cid in ids:
        p = os.path.join(isa_dir, f"{cid}.qasm")
        if not os.path.exists(p):
            raise SystemExit("an ISA file of the job is missing")
        isa[cid] = open(p).read()
        shas[cid] = C.sha256_bytes(isa[cid].encode())
        pins[cid] = A.PinnedRef(pinned_text[cid], cfg, specs[cid])
    reg_mod = registered_audit_for(reg) if registered else None
    res = A.audit_job(isa, pins, {c: specs[c] for c in ids}, placement, cfg, reg_mod)
    combined = hashlib.sha256("".join(f"{c}:{shas[c]}\n" for c in sorted(ids)).encode()).hexdigest()
    sealed = dict(job=job, placement=list(placement), campaign_sha256=reg.sha256, verdict=res["verdict"],
                  isa_sha256=shas, combined_isa_sha256=combined,
                  rows={c: dict(role=specs[c]["role"], key=specs[c].get("key"), checks=r["checks"],
                                ok=r["ok_required"]) for c, r in res["rows"].items()})
    failed = {}
    for r in res["rows"].values():
        for k, v in r["checks"].items():
            if not v:
                failed[k] = failed.get(k, 0) + 1
    by_role = {}
    for c in ids:
        rr = by_role.setdefault(specs[c]["role"], dict(n=0, n_alarm=0))
        rr["n"] += 1
        rr["n_alarm"] += int(not res["rows"][c]["ok_required"])
    public = dict(job=job, campaign_sha256=reg.sha256, verdict=res["verdict"], n_circuits=res["n"],
                  n_alarm=res["n_alarm"], failed_checks=failed, by_role=by_role, combined_isa_sha256=combined,
                  required_checks=list(cfg["required_checks"]),
                  audit_code_sha256=dict(isa_audit=C.sha256_file(os.path.join(HERE, "isa_audit.py")),
                                         cli=C.sha256_file(os.path.abspath(__file__)),
                                         config=C.sha256_file(config_path),
                                         registered_circuit_audit=C.sha256_file(os.path.join(C.VENDOR, "circuit_audit_w10.py"))))
    return sealed, public


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--job", required=True)
    ap.add_argument("--isa-dir", required=True)
    ap.add_argument("--placement", required=True, help="physical qubits of local 0..4, e.g. 2,3,4,16,23 (control = 2nd)")
    ap.add_argument("--sealed", required=True)
    ap.add_argument("--out-sealed", required=True)
    ap.add_argument("--out-public", required=True)
    ap.add_argument("--config", default=A.DEFAULT_CONFIG)
    ap.add_argument("--campaign", default=None, help="registration file (default: frozen rev 1)")
    ap.add_argument("--campaign-sha256", default=None)
    ap.add_argument("--campaign-sha256-file", default=None, help="shasum-format file holding the expected sha256")
    ap.add_argument("--manifest", default=None, help="operator manifest ({circuits: [{id, file, sha256}]})")
    ap.add_argument("--manifest-base", default=None, help="directory the manifest's file paths are relative to "
                                                          "(default: the manifest's directory)")
    a = ap.parse_args(argv)
    if "referee_sealed" not in os.path.abspath(a.out_sealed).split(os.sep):
        raise SystemExit("--out-sealed must be inside a referee_sealed/ directory (it pairs IDs with keys)")
    exp = a.campaign_sha256
    if a.campaign_sha256_file:
        f = open(a.campaign_sha256_file).read().split()[0].lower()
        if exp and exp.lower() != f:
            raise SystemExit("REFUSED: --campaign-sha256 and --campaign-sha256-file disagree")
        exp = f
    if (exp or a.manifest) and not a.campaign:
        raise SystemExit("REFUSED: --campaign-sha256 / --manifest need --campaign")
    placement = [int(x) for x in a.placement.split(",")]
    sealed, public = run(a.job, a.isa_dir, placement, a.sealed, a.config, campaign_path=a.campaign,
                         campaign_sha256=exp, manifest_path=a.manifest, manifest_base=a.manifest_base)
    C.dumpj(sealed, a.out_sealed)
    C.dumpj(public, a.out_public)
    print(json.dumps(public))
    sys.exit(0 if public["verdict"] == "SUBMIT_ALLOWED" else 2)


if __name__ == "__main__":
    main()
