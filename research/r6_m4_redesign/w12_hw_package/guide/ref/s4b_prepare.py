"""s4b_prepare.py -- guide step 4.2: transpile every registered circuit ONCE for the chosen placement (ISA circuits).

Usage:
  $PY -I s4b_prepare.py --ws $WS --backend ibm_kingston [--level 1]
  $PY -I s4b_prepare.py --ws $WS --fake                       # offline rehearsal

For every circuit ID of every registered job (targets, KATs, KF, CALA..CALD; v4.1: whatever the amended campaign lists):
  delivered QASM (sha256 = operator manifest / pin) -> qiskit.qasm3.loads -> transpile(backend, initial_layout =
  T5 placement from layout_choice.json, optimization_level 0 or 1 ONLY, qubits_initially_zero=False) -> checks:
  CZ count unchanged, only the 5 placed physical qubits used, registers ca[4] and cb[4] kept by name
  -> OpenQASM 3 text (what the referee audits) + QPY (what is submitted; QASM3 of the QPY circuit must hash to the
  same sha256).
Writes OPERATOR-SIDE files only: $WS/operator/isa/<ID>.qasm, <ID>.qpy and $WS/operator/isa/isa_manifest.json
(per-ID sha256; never give these to the analyst).  Job B reuses these exact files; re-running this script after
Job A means a NEW audit before Job B (registration operator_procedure item 3).
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hwlib as H  # noqa: E402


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
    P = H.ws_paths(ws)
    man_path = os.path.join(P["isa"], "isa_manifest.json")
    if os.path.exists(man_path) and not a.force:
        raise SystemExit("REFUSED: an ISA set already exists (Job B must reuse it unchanged). Use --force only "
                         "before Job A or together with a new audit.")
    backend = H.fake_heavy_hex_backend() if a.fake else H.runtime_service(cfg).backend(a.backend)
    lc = H.load_json(a.layout or os.path.join(P["operator"], "layout_choice.json"))
    emb = tuple(lc["choice"]["embedding"])
    if lc["backend"] != backend.name and not a.fake:
        raise SystemExit("REFUSED: layout_choice.json was made for another backend")
    level = cfg["transpile"]["optimization_level"] if a.level is None else a.level
    if level not in (0, 1):
        raise SystemExit("REFUSED: the registration allows optimization_level 0 or 1 only")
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
        lay = H.layout_list(qc.num_qubits, cfg["local_qubits"], emb, backend.num_qubits, used)
        t = transpile(qc, backend=backend, initial_layout=lay, optimization_level=level,
                      seed_transpiler=cfg["transpile"]["seed_transpiler"], qubits_initially_zero=False)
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
        ok = (cz0 == cz1) and set(used_phys) <= set(emb) and regs.get("ca") == 4 and regs.get("cb") == 4 and same
        rows[cid] = dict(isa_qasm_sha256=H.sha256_text(isa_text), qpy_sha256=H.sha256_file(b_path),
                         delivered_sha256=H.sha256_text(txt), cz_unchanged=cz0 == cz1, qubits_in_placement=set(used_phys) <= set(emb),
                         registers_ok=regs.get("ca") == 4 and regs.get("cb") == 4, qpy_roundtrip_same_qasm=same, ok=ok)
        if not ok:
            bad.append(cid)
    set_digest = H.sha256_text("\n".join(sorted(r["isa_qasm_sha256"] for r in rows.values())))
    man = dict(format="r6-hw-isa-manifest/1", side="OPERATOR ONLY (per-ID circuit hashes; never to the analyst)",
               time_utc=H.now_utc(), campaign_sha256=csha, backend=backend.name, placement=list(emb),
               optimization_level=level, seed_transpiler=cfg["transpile"]["seed_transpiler"],
               qubits_initially_zero=False, circuits=rows, isa_set_digest=set_digest, n=len(rows), n_bad=len(bad))
    sha = H.dump_json(man, man_path)
    H.say(f"ISA circuits: {len(rows)} prepared on {backend.name} placement {emb} level {level}; "
          f"CZ unchanged {sum(r['cz_unchanged'] for r in rows.values())}/{len(rows)}, "
          f"in placement {sum(r['qubits_in_placement'] for r in rows.values())}/{len(rows)}, "
          f"QPY==QASM {sum(r['qpy_roundtrip_same_qasm'] for r in rows.values())}/{len(rows)}")
    H.say(f"ISA set digest {set_digest}  ->  {man_path} sha256 {sha}")
    if bad:
        H.say(f"PREPARE FAILED for {len(bad)} circuit(s): do not submit")
        return 1
    H.say("PREPARE OK (next: referee audit s4c_audit.py --job <first job>)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
