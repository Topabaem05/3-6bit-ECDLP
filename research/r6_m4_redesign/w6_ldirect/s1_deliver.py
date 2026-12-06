"""s1_deliver.py -- blinded delivery of the milestone design L-direct / T5 / (4,4): 10 targets + 2 KATs.

Referee side (this script): forms the public inputs Q = [d]G (d = 1..10) and the KAT inputs [k]G (k = 3, 2, as W5)
with the verifier's own EC code, then calls compile_strict.compile_public(p, a, b, G, Q) with COORDINATES ONLY.
Blinding as W5: opaque IDs (targets L01..L10, KATs LK1/LK2, random permutation from os.urandom via secrets),
QASM headers without Q / d / k / CZ, ops JSON without any key-bearing field, mapping only in referee_sealed/,
analyst view with IDs, roles and (m_a, m_b) only.  A re-run reuses the sealed mapping (files do not change).
Also checks that the compiled ops are bit-identical to W4's evaluated L-direct_T5_m44_d<d> circuits.
Outputs: qasm/<ID>.qasm, ops/<ID>.json, qasm/manifest.json (operator view, no CZ), analyst_view.json,
         referee_sealed/sealed_manifest.json, out/s1_deliver.json
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s1_deliver.py
"""
import importlib
import json
import os
import re
import secrets
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import w6lib as L  # noqa: E402
import compile_strict as CS  # noqa: E402

SEALED = os.path.join(HERE, "referee_sealed", "sealed_manifest.json")
W4OPS = os.path.join(L.R6, "w4_eval", "circuits", "ops")
KAT_KEYS = (3, 2)
DEC = os.path.join(L.R6, "w2_decoder", "decoder.py")


def make_ids():
    if os.path.exists(SEALED):
        s = json.load(open(SEALED))
        return {i: (v["role"], v["key"]) for i, v in s["circuits"].items()}, "reused existing sealed manifest"
    rnd = secrets.SystemRandom()
    ds = list(range(1, 11))
    rnd.shuffle(ds)
    ks = list(KAT_KEYS)
    rnd.shuffle(ks)
    ids = {f"L{j + 1:02d}": ("target", d) for j, d in enumerate(ds)}
    ids.update({f"LK{j + 1}": ("kat", k) for j, k in enumerate(ks)})
    return ids, "new random permutation (secrets.SystemRandom)"


def header(cid, role):
    return [
        f"R6/W6b circuit {cid} (role: {role}) -- E(F_7): y^2 = x^3 + 2x + 6, r = 11, G = (1,3)",
        "design: L-direct (W1a full-domain blocks, selected by their EC translation permutation); layout T5; (m_a, m_b) = (4,4)",
        "the public input point is withheld from this header for blinding (referee_sealed/ holds it)",
        "records: ca[i] -> record bit i, cb[i] -> record bit 4+i; u = sum ca[i] 2^i, v = sum cb[i] 2^i (LSB-first)",
        "physical qubits $2,$3,$4,$16,$23 = local 0..4, control = $3 (package T5 default; remap before any use)",
        "simulation-verified only; nothing was submitted to IBM.",
    ]


def leak_scan(text, Q, key):
    """Very conservative scan of a delivered artifact for key-bearing content."""
    hits = []
    pats = [r"key_d", r'"d"\s*:', r'"k"\s*:', r'"key"\s*:', r'"Q"\s*:', r"\bd\s*=\s*\d", r"\bk\s*=\s*\d",
            r"\[\d+\]Q", r"\[\d+\]G", r'"cz"\s*:', r"constant", r"table", r"register_qubits"]
    for p in pats:
        if re.search(p, text):
            hits.append(p)
    qs = [f"({Q[0]},{Q[1]})", f"({Q[0]}, {Q[1]})", f"[{Q[0]}, {Q[1]}]", f"[{Q[0]},{Q[1]}]"]
    if tuple(Q) != L.G:
        hits += [q for q in qs if q in text]
    return hits


def main():
    ids, id_source = make_ids()
    os.makedirs(os.path.join(HERE, "qasm"), exist_ok=True)
    os.makedirs(os.path.join(HERE, "ops"), exist_ok=True)
    sealed = dict(warning="REFEREE ONLY. Do not give this file, qasm/ or ops/ to whoever runs the blind decoder.",
                  id_source=id_source, design=dict(policy="L-direct", layout="T5", ma=4, mb=4),
                  compiler="research/r6_m4_redesign/w6_ldirect/compile_strict.py",
                  compiler_sha256=L.sha256_file(os.path.join(HERE, "compile_strict.py")),
                  library_sha256=CS.LIB_SHA256, circuits={})
    manifest = dict(note="Operator manifest (no Q, no d, no k, no CZ). The analyst receives analyst_view.json and the "
                         "count tables only.", design=dict(policy="L-direct", layout="T5", ma=4, mb=4),
                    physical_qubits_local0to4=L.T5_PHYS, control_physical=3, circuits=[])
    rows = []
    for cid in sorted(ids):
        role, key = ids[cid]
        Q = L.v_mul(key, L.G)                       # referee: public input point
        importlib.reload(CS)                        # fresh compiler state per circuit
        res = CS.compile_public(7, 2, 6, L.G, Q)
        ops = res["ops"]
        qtxt = CS.emit_qasm3(ops, header(cid, role))
        qpath = os.path.join(HERE, "qasm", f"{cid}.qasm")
        with open(qpath, "w") as fh:
            fh.write(qtxt)
        opsj = dict(id=cid, role=role, policy="L-direct", layout="T5", ma=4, mb=4, control_local=CS.CONTROL,
                    physical_qubits_local0to4=L.T5_PHYS,
                    record_convention="ca[i] -> record bit i, cb[i] -> record bit 4+i",
                    op_format="('rz',q,theta) ('sx',q) ('x',q) ('cz',a,b) ('measure',q,(reg,i)) ('if',(reg,i),[ops])",
                    ops=[["if", list(o[1]), [list(x) for x in o[2]]] if o[0] == "if" else
                         (["measure", o[1], list(o[2])] if o[0] == "measure" else list(o)) for o in ops])
        opath = os.path.join(HERE, "ops", f"{cid}.json")
        with open(opath, "w") as fh:
            json.dump(opsj, fh, indent=0)
        # W4 identity (targets and KATs: W4 file of the same key)
        w4 = json.load(open(os.path.join(W4OPS, f"L-direct_T5_m44_d{key}.json")))
        same_w4 = L.ops_exact_equal(ops, L.to_ops(w4["ops"]))
        same_w4_assign = list(w4["register_qubits"]) == res["register_qubits"]
        # round trip: ops JSON and QASM text give back the same ops
        rt_json = L.ops_exact_equal(L.to_ops(json.load(open(opath))["ops"]), ops)
        rt_qasm = L.ops_exact_equal(L.load_qasm_ops(qpath)[0], ops)
        leaks = leak_scan(qtxt, Q, key) + leak_scan(open(opath).read(), Q, key)
        sealed["circuits"][cid] = dict(role=role, key=key, Q=list(Q), qasm=f"qasm/{cid}.qasm",
                                       qasm_sha256=L.sha256_file(qpath), ops=f"ops/{cid}.json",
                                       ops_sha256=L.sha256_file(opath), cz=L.cz_count(ops), cz_depth=L.cz_depth(ops),
                                       register_qubits=res["register_qubits"], assignment_cost=res["assignment_cost"],
                                       stages=res["stages"], identical_to_w4=same_w4,
                                       w4_file=f"w4_eval/circuits/ops/L-direct_T5_m44_d{key}.json",
                                       compiler_counts=dict(CS.COUNTS))
        manifest["circuits"].append(dict(id=cid, role=role, file=f"qasm/{cid}.qasm", sha256=L.sha256_file(qpath),
                                         ops_file=f"ops/{cid}.json", ops_sha256=L.sha256_file(opath)))
        rows.append(dict(id=cid, role=role, identical_to_w4_ops=same_w4, identical_to_w4_assignment=same_w4_assign,
                         roundtrip_ops_json=rt_json, roundtrip_qasm3_loads=rt_qasm, leak_hits=leaks,
                         compiler_counts=dict(CS.COUNTS), cz=L.cz_count(ops)))
        print(cid, role, "W4-identical", same_w4, same_w4_assign, "rt", rt_json, rt_qasm, "leaks", leaks,
              dict(CS.COUNTS), flush=True)
    os.makedirs(os.path.dirname(SEALED), exist_ok=True)
    L.dumpj(sealed, SEALED)
    L.dumpj(manifest, os.path.join(HERE, "qasm", "manifest.json"))
    targets = sorted(c for c in ids if ids[c][0] == "target")
    kats = sorted(c for c in ids if ids[c][0] == "kat")
    L.dumpj(dict(note="Everything the blind analyst may see before unsealing: opaque IDs, roles, (m_a, m_b). "
                      "No Q, no d, no k, no circuit files, no CZ counts.",
                 design=dict(ma=4, mb=4), targets=targets, kats=kats,
                 record_convention="ca[i] -> record bit i, cb[i] -> record bit 4+i; u = sum ca[i] 2^i, v = sum cb[i] 2^i",
                 decoder=dict(module="research/r6_m4_redesign/w2_decoder/decoder.py", sha256=L.sha256_file(DEC),
                              certification="SPEC section 9 rule S (pre-registered elsewhere); rule R diagnostic only")),
            os.path.join(HERE, "analyst_view.json"))
    # KAT files equal the target file of the same key (as in W5)
    by_key = {}
    for c, (role, k) in ids.items():
        by_key.setdefault(k, []).append(c)
    def ops_of(c):
        return L.to_ops(json.load(open(os.path.join(HERE, "ops", f"{c}.json")))["ops"])
    kat_equal = {c: L.ops_exact_equal(ops_of(c), ops_of([t for t in by_key[ids[c][1]] if ids[t][0] == "target"][0]))
                 for c in kats}
    # analyst-view / manifest leak scan
    av = open(os.path.join(HERE, "analyst_view.json")).read()
    mf = open(os.path.join(HERE, "qasm", "manifest.json")).read()
    av_leaks = [p for p in (r'"Q"', r'"d"', r'"k"', r'"key"', r'"cz"') if re.search(p, av) or re.search(p, mf)]
    summary = dict(rows=rows, all_identical_to_w4=all(r["identical_to_w4_ops"] for r in rows),
                   all_assignment_identical_to_w4=all(r["identical_to_w4_assignment"] for r in rows),
                   all_roundtrip=all(r["roundtrip_ops_json"] and r["roundtrip_qasm3_loads"] for r in rows),
                   any_leak=any(r["leak_hits"] for r in rows) or bool(av_leaks), analyst_manifest_leaks=av_leaks,
                   kat_ops_equal_to_target_of_same_key=kat_equal, id_source=id_source,
                   library_sha256=CS.LIB_SHA256, compiler_sha256=sealed["compiler_sha256"])
    L.dumpj(summary, os.path.join(HERE, "out", "s1_deliver.json"))
    print({k: v for k, v in summary.items() if k != "rows"})


if __name__ == "__main__":
    main()
