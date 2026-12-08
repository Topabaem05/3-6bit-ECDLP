"""s4b_prepare.py -- guide step 4.2: transpile every registered circuit ONCE for the chosen placement (ISA circuits).

Usage:
  $PY -I s4b_prepare.py --ws $WS --backend ibm_kingston [--level 1]
  $PY -I s4b_prepare.py --ws $WS --fake                       # offline rehearsal

For every circuit ID of every registered job (targets, KATs, KF, CALA..CALD; v4.1: whatever the amended campaign lists):
  delivered QASM (sha256 = operator manifest / pin) -> qiskit.qasm3.loads -> transpile(backend, initial_layout =
  T5 placement from layout_choice.json, optimization_level 0 or 1 ONLY, qubits_initially_zero=False) -> checks:
  CZ count unchanged, only the 5 placed physical qubits used, registers ca[4] and cb[4] kept by name, and (hardening,
  audit_tests F1/F4) only native names rz/sx/x/cz/measure/if_else/barrier (no `id`, no fractional gates: the
  registered audit cannot parse them), CZ only on the 4 placed T5 edges, measurements only on the control qubit
  -> OpenQASM 3 text (what the referee audits) + QPY (what is submitted; QASM3 of the QPY circuit must hash to the
  same sha256).
Writes OPERATOR-SIDE files only: $WS/operator/isa/<ID>.qasm, <ID>.qpy and $WS/operator/isa/isa_manifest.json
(per-ID sha256; never give these to the analyst).  Job B reuses these exact files; re-running this script after
Job A means a NEW audit before Job B (registration operator_procedure item 3).
"""
# v4.3 (H-D8 item 2): run only verified bytes
if __name__ == "__main__" and "__r6_verified__" not in globals():
    import os as _os, sys as _sys
    _os.execv(_sys.executable, [_sys.executable, "-I", "-B", _os.path.join(_os.path.dirname(
        _os.path.abspath(__file__)), "verified_run.py"), _os.path.abspath(__file__)] + _sys.argv[1:])
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hwlib as H  # noqa: E402


# v4.4 (defect A1): the transpiler may emit the identity gate `id` (benign; 13 of 447 variants); the registered audit and
# the referee circuit audit already map `id` to I_2 (audit_config.json isa_gates, circuit_audit GATES_1Q).  Its count is
# recorded per circuit (id_gate_count) and in the manifest.
# `delay` (v4.4): the PRE_ZZ probe idles the control's neighbours with delay[32ns]; the hardened ISA audit and the vendored circuit audit
# parse it (idle, no unitary).
ALLOWED_OPS = {"rz", "sx", "x", "cz", "id", "measure", "if_else", "barrier", "delay"}


def structure_check(circ, emb, st):
    """Hardening (blocks only; audit_tests F1/F4 recommendations): only native names (`id` is allowed and counted; no
    fractional gates, which the registered audit cannot parse), CZ only on the 4 placed T5 edges, measurements only on the control."""
    m = dict(zip(st["local_qubits"], emb))
    edges = {tuple(sorted((m[u], m[v]))) for u, v in st["local_edges"]}
    ctrl = m[st["control_local"]]
    bad_ops, bad_cz, bad_meas, n_id = set(), 0, 0, 0

    def walk(c, qmap):
        nonlocal bad_cz, bad_meas, n_id
        for ci in c.data:
            qs = [qmap[c.find_bit(q).index] for q in ci.qubits]
            name = ci.operation.name
            if name not in ALLOWED_OPS:
                bad_ops.add(name)
            if name == "id":
                n_id += 1
            if name == "cz" and tuple(sorted(qs)) not in edges:
                bad_cz += 1
            if name == "measure" and qs[0] != ctrl:
                bad_meas += 1
            for blk in getattr(ci.operation, "blocks", ()) or ():
                walk(blk, {i: qs[i] for i in range(len(qs))})

    walk(circ, {i: i for i in range(circ.num_qubits)})
    return dict(ops_native=not bad_ops, non_native_ops=sorted(bad_ops), cz_on_placed_edges=bad_cz == 0,
                measure_on_control_only=bad_meas == 0, id_gate_count=n_id)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--ws", required=True)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--backend")
    g.add_argument("--fake", action="store_true")
    ap.add_argument("--level", type=int, default=None, choices=[0, 1])
    ap.add_argument("--layout", default=None, help="layout_choice.json (default: $WS/operator/layout_choice.json)")
    ap.add_argument("--force", action="store_true", help="overwrite an existing ISA set (requires a new audit)")
    a = ap.parse_args(argv)
    import qiskit.qasm3 as Q3
    from qiskit import qpy, transpile
    ws = os.path.abspath(os.path.expanduser(a.ws))
    cfg = H.load_config(ws)
    campaign, csha, _ = H.load_campaign(cfg)
    st = H.settings(campaign)
    P = H.ws_paths(ws)
    man_path = os.path.join(P["isa"], "isa_manifest.json")
    if os.path.exists(man_path) and not a.force:
        raise SystemExit("REFUSED: an ISA set already exists (Job B must reuse it unchanged). Use --force only "
                         "before Job A (it voids the audit receipts: audit again).")
    if a.force and (os.path.exists(H.intent_path(ws, "A")) or os.path.exists(H.record_path(ws, "A"))):
        raise SystemExit("REFUSED: Job A was (or may have been) submitted: the ISA set is fixed for Job B")
    if not a.fake:
        H.runtime_check(cfg, campaign, submitting=False)
    backend = H.fake_heavy_hex_backend() if a.fake else H.runtime_service(cfg).backend(a.backend)
    lc = H.load_json(a.layout or os.path.join(P["operator"], "layout_choice.json"))
    emb = tuple(lc["choice"]["embedding"])
    if lc["backend"] != backend.name and not a.fake:
        raise SystemExit("REFUSED: layout_choice.json was made for another backend")
    level = st["transpile"]["default_level"] if a.level is None else a.level
    if level not in st["transpile"]["levels_allowed"]:
        raise SystemExit(f"REFUSED: the registration allows optimization_level {st['transpile']['levels_allowed']} only")
    ids = []
    for j in campaign["jobs"]:
        for p in j["pubs"]:
            if str(p["id"]) not in ids:
                ids.append(str(p["id"]))
    rows, bad = {}, []
    for cid in ids:
        txt = H.read_delivered(cfg, campaign, cid)
        qc = Q3.loads(txt)
        used = H.used_qubits(qc)
        lay = H.layout_list(qc.num_qubits, st["local_qubits"], emb, backend.num_qubits, used)
        t = transpile(qc, backend=backend, initial_layout=lay, optimization_level=level,
                      seed_transpiler=st["transpile"]["seed_transpiler"],
                      qubits_initially_zero=st["transpile"]["qubits_initially_zero"])
        cz0, cz1 = H.cz_count(qc), H.cz_count(t)
        used_phys = sorted(H.used_qubits(t))
        regs = H.register_shape(t)
        isa_text = Q3.dumps(t)
        q_path = os.path.join(P["isa"], f"{cid}.qasm")
        with open(q_path, "w") as fh:
            fh.write(isa_text)
        b_path = os.path.join(P["isa"], f"{cid}.qpy")
        with open(b_path, "wb") as fh:
            qpy.dump(t, fh)
        with open(b_path, "rb") as fh:
            back = qpy.load(fh)[0]
        same = Q3.dumps(back) == isa_text
        sc = structure_check(t, emb, st)
        ok = (cz0 == cz1) and set(used_phys) <= set(emb) and regs.get("ca") == 4 and regs.get("cb") == 4 and same \
            and sc["ops_native"] and sc["cz_on_placed_edges"] and sc["measure_on_control_only"]
        rows[cid] = dict(isa_qasm_sha256=H.sha256_text(isa_text), qpy_sha256=H.sha256_file(b_path),
                         delivered_sha256=H.sha256_text(txt), cz_unchanged=cz0 == cz1, qubits_in_placement=set(used_phys) <= set(emb),
                         registers_ok=regs.get("ca") == 4 and regs.get("cb") == 4, qpy_roundtrip_same_qasm=same, ok=ok,
                         **sc)
        if not ok:
            bad.append(cid)
    set_digest = H.sha256_text("\n".join(sorted(r["isa_qasm_sha256"] for r in rows.values())))
    man = dict(format="r6-hw-isa-manifest/1", side="OPERATOR ONLY (per-ID circuit hashes; never to the analyst)",
               time_utc=H.now_utc(), campaign_sha256=csha, backend=backend.name, placement=list(emb),
               optimization_level=level, seed_transpiler=st["transpile"]["seed_transpiler"],
               qubits_initially_zero=False, circuits=rows, isa_set_digest=set_digest, n=len(rows), n_bad=len(bad),
               id_gates_allowed=True, id_gate_count_total=sum(r["id_gate_count"] for r in rows.values()),
               audit_log="the identity gate `id` is an allowed native name (v4.4); id_gate_count is recorded per circuit")
    sha = H.dump_json(man, man_path)
    H.say(f"ISA circuits: {len(rows)} prepared on {backend.name} placement {emb} level {level}; "
          f"CZ unchanged {sum(r['cz_unchanged'] for r in rows.values())}/{len(rows)}, "
          f"in placement {sum(r['qubits_in_placement'] for r in rows.values())}/{len(rows)}, "
          f"QPY==QASM {sum(r['qpy_roundtrip_same_qasm'] for r in rows.values())}/{len(rows)}, "
          f"native ops {sum(r['ops_native'] for r in rows.values())}/{len(rows)}, "
          f"CZ on placed edges {sum(r['cz_on_placed_edges'] for r in rows.values())}/{len(rows)}, "
          f"measure on control {sum(r['measure_on_control_only'] for r in rows.values())}/{len(rows)}, "
          f"id gates {sum(r['id_gate_count'] for r in rows.values())}")
    H.say(f"ISA set digest {set_digest}  ->  {man_path} sha256 {sha}")
    H.event(ws, "prepare", ok=not bad, level=level, n_bad=len(bad))
    if bad:
        H.say(f"PREPARE FAILED for {len(bad)} circuit(s): do not submit (registered retry: --force --level 0, then "
              "audit again; OPERATOR_GUIDE_KO.md section 9)")
        return 1
    H.say("PREPARE OK (next: referee audit s4c_audit.py --job <first job>)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
