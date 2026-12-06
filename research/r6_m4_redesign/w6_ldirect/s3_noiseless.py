"""s3_noiseless.py -- MILESTONE criterion C for the 12 delivered files, two independent paths:
  path A: ops/<ID>.json -> R1 dmsim.run_statevector_branches -> W2 records_to_uv  vs  W2 ideal_joint(key, 4, 4)
  path B: qasm/<ID>.qasm -> qiskit.qasm3.loads -> own walker (w6lib.load_qasm_ops) -> own branch state-vector
          simulator (w6lib.sv_records)  vs  W2 ideal_joint(key, 4, 4)
also: structural checks (5 qubits, native gates, CZ only on T5 edges, measurements only on the control, record
bookkeeping strict), |A - B| per record, and negative controls (wrong key, first CZ removed, ca<->cb swap).
Output: out/s3_noiseless.json
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s3_noiseless.py
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import w6lib as L  # noqa: E402

sys.path.insert(0, os.path.join(L.ROOT, "r1_qasm_audit"))
sys.path.insert(0, os.path.join(L.R6, "w2_decoder"))
import dmsim  # noqa: E402
import decoder as D  # noqa: E402

SEALED = json.load(open(os.path.join(HERE, "referee_sealed", "sealed_manifest.json")))


def structure(ops):
    flat = []
    for o in ops:
        flat += [o] + (o[2] if o[0] == "if" else [])
    native = all(o[0] in ("rz", "sx", "x", "cz", "measure", "if") for o in flat)
    edges = all(tuple(sorted(o[1:])) in L.T5_EDGES for o in flat if o[0] == "cz")
    meas_ctrl = all(o[1] == L.CONTROL for o in flat if o[0] == "measure")
    qubits = {o[1] for o in flat if o[0] != "if"} | {o[2] for o in flat if o[0] == "cz"}
    meas = [tuple(o[2]) for o in ops if o[0] == "measure"]
    book = meas == [("ca", i) for i in range(4)] + [("cb", i) for i in range(4)]
    return dict(native=native, cz_on_t5_edges=edges, measure_only_control=meas_ctrl, n_qubits=len(qubits),
                record_bookkeeping=book)


def main():
    rows = {}
    worst_A = worst_B = worst_AB = 0.0
    for cid, info in sorted(SEALED["circuits"].items()):
        k = info["key"]
        ideal = D.ideal_joint(k, 4, 4)
        ops_json = L.to_ops(json.load(open(os.path.join(HERE, info["ops"])))["ops"])
        pA = dmsim.run_statevector_branches(ops_json)
        uvA = D.records_to_uv(pA, 4, 4, strict=True)
        ops_q, _ = L.load_qasm_ops(os.path.join(HERE, info["qasm"]))
        pB = L.sv_records(ops_q)
        uvB = L.rec_to_uv(pB)
        st = structure(ops_q)
        tA, tB, tAB = L.tvd(uvA, ideal), L.tvd(uvB, ideal), float(np.abs(pA - pB).max())
        worst_A, worst_B, worst_AB = max(worst_A, tA), max(worst_B, tB), max(worst_AB, tAB)
        # negative controls
        wrong = min(L.tvd(uvA, D.ideal_joint(j, 4, 4)) for j in range(1, 11) if j != k)
        first = next(i for i, o in enumerate(ops_q) if o[0] == "cz")
        p_nocz = L.sv_records(ops_q[:first] + ops_q[first + 1:])
        sw = np.zeros(256)
        for r in range(256):
            sw[((r & 15) << 4) | (r >> 4)] += pB[r]
        uv_sw = L.rec_to_uv(sw)
        rows[cid] = dict(role=info["role"], tvd_A_dmsim_vs_W2ideal=tA, tvd_B_qasm3loads_ownsim_vs_W2ideal=tB,
                         max_record_diff_A_B=tAB, ops_json_equal_qasm_ops=L.ops_exact_equal(ops_json, ops_q),
                         structure=st, neg_wrong_key_min_tvd=wrong, neg_first_cz_removed_tvd=L.tvd(L.rec_to_uv(p_nocz), ideal),
                         neg_ca_cb_swap_tvd=L.tvd(uv_sw, ideal),
                         neg_ca_cb_swap_vs_inverse_key_tvd=L.tvd(uv_sw, D.ideal_joint(D.inverse_mod(k), 4, 4)))
        print(cid, f"A {tA:.2e} B {tB:.2e} |A-B| {tAB:.1e}", st, f"wrong {wrong:.3f}", flush=True)
    summ = dict(files=len(rows), max_tvd_A=worst_A, max_tvd_B=worst_B, max_record_diff_A_B=worst_AB,
                all_le_1e12=bool(worst_A <= 1e-12 and worst_B <= 1e-12),
                all_structure_ok=all(all(v for kk, v in r["structure"].items() if kk != "n_qubits")
                                     and r["structure"]["n_qubits"] == 5 for r in rows.values()),
                min_neg_wrong_key=min(r["neg_wrong_key_min_tvd"] for r in rows.values()),
                min_neg_first_cz=min(r["neg_first_cz_removed_tvd"] for r in rows.values()),
                min_neg_swap=min(r["neg_ca_cb_swap_tvd"] for r in rows.values()),
                max_swap_vs_inverse=max(r["neg_ca_cb_swap_vs_inverse_key_tvd"] for r in rows.values()))
    L.dumpj(dict(summary=summ, files=rows), os.path.join(HERE, "out", "s3_noiseless.json"))
    print(summ)


if __name__ == "__main__":
    main()
