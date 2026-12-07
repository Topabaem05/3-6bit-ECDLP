"""s8_ldirect_redeliver.py -- OPTIONAL (task item 9, report-only): re-deliver the L-direct / T5 / (4,4) fallback
circuits (M4R design, W6b) under NEW random opaque IDs, with their exact dmsim laws.

The ops are copied from W6b's delivered ops (w6_ldirect/ops/*.json, produced by w6_ldirect/compile_strict.py from
coordinates only); W6b's sealed manifest is read referee-side only to know each file's role and key.
Outputs: ldirect/qasm/<ID>.qasm, ldirect/ops/<ID>.json, ldirect/manifest.json (ID, role, sha256),
         ldirect/analyst_view.json (target / KAT IDs, KAT key set), referee_sealed/ldirect_sealed_manifest.json,
         out/ldirect_laws_dmsim.npz ('<ID>|<setting>', OPERATOR / REFEREE side), out/s8_ldirect.json (key-free).
No KF is built for L-direct (its timing differs: 61-62.5 us).  Re-running reuses the sealed IDs.
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s8_ldirect_redeliver.py
"""
import json
import os
import secrets
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import compile_hdirect as C  # noqa: E402  (QASM emitter only)
import w8lib as L  # noqa: E402

W6B = os.path.join(L.R6, "w6_ldirect")
SEALED = os.path.join(HERE, "referee_sealed", "ldirect_sealed_manifest.json")
ALPH = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
HEADER = ["R6 campaign v4 fallback circuit: L-direct / T5 / (4,4) dynamic circuit, record ca[0..3] cb[0..3]",
          "physical qubits $2,$3,$4,$16,$23 (control $3); native gates rz sx x cz"]


def main():
    t0 = time.time()
    w6s = json.load(open(os.path.join(W6B, "referee_sealed", "sealed_manifest.json")))["circuits"]
    prim = json.load(open(os.path.join(HERE, "referee_sealed", "sealed_manifest.json")))["circuits"]
    items = [(v["role"], v["key"], k) for k, v in w6s.items()]
    if os.path.exists(SEALED):
        sealed = json.load(open(SEALED))
        new_of = {(v["role"], v["key"]): cid for cid, v in sealed["circuits"].items()}
    else:
        used = set(prim)
        order = [(r, k) for r, k, _ in items]
        secrets.SystemRandom().shuffle(order)
        new_of = {}
        for rk in order:
            while True:
                s = "W8" + "".join(secrets.choice(ALPH) for _ in range(4))
                if s not in used:
                    used.add(s)
                    new_of[rk] = s
                    break
    os.makedirs(os.path.join(HERE, "ldirect", "qasm"), exist_ok=True)
    os.makedirs(os.path.join(HERE, "ldirect", "ops"), exist_ok=True)
    circ = {}
    laws = {}
    eq_w6 = 0
    tv_max = 0.0
    law_diff = 0.0
    w6laws = np.load(os.path.join(W6B, "out", "laws_dmsim.npz"))
    for role, key, wid in items:
        cid = new_of[(role, key)]
        ops = L.to_ops(json.load(open(os.path.join(W6B, "ops", wid + ".json")))["ops"])
        txt = C.emit_qasm3(ops, HEADER + ["file id: " + cid])
        with open(os.path.join(HERE, "ldirect", "qasm", cid + ".qasm"), "w") as fh:
            fh.write(txt)
        L.dumpj(dict(id=cid, ops=L.ops_json(ops)), os.path.join(HERE, "ldirect", "ops", cid + ".json"), indent=None)
        back = L.load_qasm_ops(os.path.join(HERE, "ldirect", "qasm", cid + ".qasm"))[0]
        eq_w6 += int(L.ops_exact_equal(back, ops))
        P0 = L.p256_to_uv(L.sv_p256(back))
        tv_max = max(tv_max, L.tvd(P0, L.fejer_joint(key)))
        for s in L.SETTING_ORDER:
            P, _ = L.dm_law(ops, s)
            laws[f"{cid}|{s}"] = P
            law_diff = max(law_diff, L.tvd(P, w6laws[f"{wid}|{s}"]))
        circ[cid] = dict(role=role, key=key, w6b_id=wid, qasm=f"ldirect/qasm/{cid}.qasm",
                         sha256=L.sha256_file(os.path.join(HERE, "ldirect", "qasm", cid + ".qasm")),
                         cz=L.cz_count(ops))
    ids = sorted(circ)
    L.dumpj(dict(note="REFEREE ONLY: L-direct fallback re-delivery (new IDs).", circuits={c: circ[c] for c in ids}),
            SEALED)
    L.dumpj(dict(note="Operator manifest, L-direct / T5 / (4,4) fallback (report-only; no key, no Q, no CZ).",
                 circuits=[dict(id=c, role=circ[c]["role"], file=f"ldirect/qasm/{c}.qasm", sha256=circ[c]["sha256"])
                           for c in ids]), os.path.join(HERE, "ldirect", "manifest.json"))
    L.dumpj(dict(note="Analyst view of the L-direct fallback: IDs and roles only; KAT key set {2, 3}, per-ID KAT "
                      "keys sealed.", target_ids=[c for c in ids if circ[c]["role"] == "target"],
                 kat_ids=[c for c in ids if circ[c]["role"] == "kat"], kat_key_set=[2, 3]),
            os.path.join(HERE, "ldirect", "analyst_view.json"))
    np.savez_compressed(os.path.join(HERE, "out", "ldirect_laws_dmsim.npz"), **laws)
    out = dict(n_files=len(ids), roles={r: sum(1 for c in ids if circ[c]["role"] == r) for r in ("target", "kat")},
               qasm_roundtrip_equal_w6b_ops=eq_w6, noiseless_max_tvd_vs_ideal=tv_max,
               laws_max_tvd_vs_w6b_laws=law_diff, n_laws=len(laws), ids_disjoint_from_primary=not (set(ids) & set(prim)),
               note="report-only fallback; out/ldirect_laws_dmsim.npz is operator/referee-side",
               seconds=time.time() - t0)
    L.dumpj(out, os.path.join(HERE, "out", "s8_ldirect.json"))
    print(out)


if __name__ == "__main__":
    main()
