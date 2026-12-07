"""referee_isa_audit.py -- REFEREE tool: per-job delivery audit on exactly the ISA circuits that will be submitted.
Simulation / offline only: it never contacts IBM, needs no credentials and does not import qiskit-ibm-runtime.

Operator side (before EACH job):  export every transpiled circuit of the job as OpenQASM 3 with
    export_isa(isa_by_id, isa_dir)          # writes <ID>.qasm = qiskit.qasm3.dumps(circuit), returns sha256 per file
and hand the directory and the chosen T5 placement (local 0..4 -> physical qubits) to the referee.
Referee side:
    python -I referee_isa_audit.py --job A --isa-dir DIR --placement p0,p1,p2,p3,p4 \
        --sealed <path to the sealed manifest> --out-sealed <referee_sealed/...json> --out-public <public.json>
Checks (audit_config.json): the REGISTERED audit (vendor copy of w10_tools/referee/circuit_audit.py, sha256 = campaign
pin), the registered CZ-count rule, placement checks, CZ skeleton, own exact laws and full instrument equality with
the pinned delivered circuit (CALA..CALD: pattern cell).  Verdict SUBMIT_ALLOWED only if every circuit of the job
passes every required check; otherwise DO_NOT_SUBMIT (no conclusion; fix and re-register).
The sealed output pairs IDs with results (store it under referee_sealed/ only).  The public output has counts, the
verdict and one combined sha256 over the audited ISA files -- no ID, no key.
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


def load_specs(sealed_path):
    s = C.loadj(sealed_path)
    camp = C.campaign()
    specs = {cid: dict(role=v["role"], key=(int(v["key"]) if v.get("key") else None)) for cid, v in s["circuits"].items()}
    for nm, bits in camp["calibration"]["patterns"].items():
        specs[nm] = dict(role="cal", pattern_cell=C.pattern_cell(bits))
    return specs


def run(job, isa_dir, placement, sealed_path, config_path=A.DEFAULT_CONFIG, registered=True):
    cfg = A.load_config(config_path)
    camp = C.campaign()
    jobs = {j["name"]: j for j in camp["jobs"]}
    if job not in jobs:
        raise SystemExit(f"job {job} is not registered")
    ids = [p["id"] for p in jobs[job]["pubs"]]
    specs = load_specs(sealed_path)
    pinned_text = C.delivered_texts()
    pinned_text.update(C.cal_texts())
    pins, isa, shas = {}, {}, {}
    for cid in ids:
        p = os.path.join(isa_dir, f"{cid}.qasm")
        if not os.path.exists(p):
            raise SystemExit("an ISA file of the job is missing")
        isa[cid] = open(p).read()
        shas[cid] = C.sha256_bytes(isa[cid].encode())
        pins[cid] = A.PinnedRef(pinned_text[cid], cfg, specs[cid])
    reg = C.registered_audit() if registered else None
    res = A.audit_job(isa, pins, {c: specs[c] for c in ids}, placement, cfg, reg)
    combined = hashlib.sha256("".join(f"{c}:{shas[c]}\n" for c in sorted(ids)).encode()).hexdigest()
    sealed = dict(job=job, placement=list(placement), campaign_sha256=C.CAMPAIGN_SHA256, verdict=res["verdict"],
                  isa_sha256=shas, combined_isa_sha256=combined,
                  rows={c: dict(role=specs[c]["role"], key=specs[c].get("key"), checks=r["checks"],
                                ok=r["ok_required"]) for c, r in res["rows"].items()})
    failed = {}
    for r in res["rows"].values():
        for k, v in r["checks"].items():
            if not v:
                failed[k] = failed.get(k, 0) + 1
    public = dict(job=job, campaign_sha256=C.CAMPAIGN_SHA256, verdict=res["verdict"], n_circuits=res["n"],
                  n_alarm=res["n_alarm"], failed_checks=failed, combined_isa_sha256=combined,
                  audit_code_sha256=dict(isa_audit=C.sha256_file(os.path.join(HERE, "isa_audit.py")),
                                         config=C.sha256_file(config_path),
                                         registered_circuit_audit=C.sha256_file(os.path.join(C.VENDOR, "circuit_audit_w10.py"))))
    return sealed, public


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--job", required=True)
    ap.add_argument("--isa-dir", required=True)
    ap.add_argument("--placement", required=True, help="physical qubits of local 0..4, e.g. 2,3,4,16,23 (control = 2nd)")
    ap.add_argument("--sealed", required=True)
    ap.add_argument("--out-sealed", required=True)
    ap.add_argument("--out-public", required=True)
    ap.add_argument("--config", default=A.DEFAULT_CONFIG)
    a = ap.parse_args()
    if "referee_sealed" not in os.path.abspath(a.out_sealed).split(os.sep):
        raise SystemExit("--out-sealed must be inside a referee_sealed/ directory (it pairs IDs with keys)")
    placement = [int(x) for x in a.placement.split(",")]
    sealed, public = run(a.job, a.isa_dir, placement, a.sealed, a.config)
    C.dumpj(sealed, a.out_sealed)
    C.dumpj(public, a.out_public)
    print(json.dumps(public))
    sys.exit(0 if public["verdict"] == "SUBMIT_ALLOWED" else 2)


if __name__ == "__main__":
    main()
