"""s4_noiseless.py -- H1 noiseless exactness of all 13 delivered files (10 targets, 2 KATs, KF).

Path A: qasm/<ID>.qasm -> qiskit.qasm3.loads -> own walker (w8lib.load_qasm_ops) -> own dense-matrix branch
        state-vector simulator (w8lib.sv_p256) -> P[u, v].
Path B: ops/<ID>.json -> R1 dmsim.run_statevector_branches -> P[u, v].
Path C: ops/<ID>.json -> R1 dmsim.BranchDM with all noise parameters 0 (density-matrix code path) -> P[u, v].
Reference: targets / KATs: the ideal law of the sealed key, own Fejer formula (w8lib.fejer_joint), cross-checked
           against W2 decoder.ideal_joint; KF: delta(u = 0) x F_16(1/32 - v/16) (product of its register marginals).
Negative controls: nearest other-key ideal law; first CZ removed; ca <-> cb record swap (equals the d^-1 law, so KATs
with k != k^-1 are needed); KF: KF0 point mass; KF product structure (MI = 0, TVD to the product of its marginals).
Outputs: out/s4_noiseless.json (aggregates, key-free), referee_sealed/s4_noiseless_by_id.json (per ID, with key)
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s4_noiseless.py
"""
import json
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kf_build as K  # noqa: E402
import w8lib as L  # noqa: E402

sys.path.insert(0, os.path.join(L.ROOT, "r1_qasm_audit"))
sys.path.insert(0, os.path.join(L.R6, "w2_decoder"))
import dmsim  # noqa: E402
import decoder as D  # noqa: E402


def swap_records(P):
    return P.T.copy()


def main():
    t0 = time.time()
    sealed = json.load(open(os.path.join(HERE, "referee_sealed", "sealed_manifest.json")))
    by_id = {}
    agg = dict(targets=[], kats=[], kf=None)
    fej_vs_w2 = max(L.tvd(L.fejer_joint(d), D.ideal_joint(d, 4, 4)) for d in range(1, 11))
    for cid in sorted(sealed["circuits"]):
        info = sealed["circuits"][cid]
        opsA, qc = L.load_qasm_ops(os.path.join(HERE, info["qasm"]))
        opsB = L.to_ops(json.load(open(os.path.join(HERE, info["ops"])))["ops"])
        PA = L.p256_to_uv(L.sv_p256(opsA))
        PB = L.p256_to_uv(dmsim.run_statevector_branches(opsB))
        PC = L.p256_to_uv(dmsim.BranchDM(dmsim.Noise()).run_ops(opsB).probs256())
        struct = dict(qubits_used=sorted({qc.find_bit(q).index for ci in qc.data for q in ci.qubits}), native=all(o[0] in L.NATIVE or o[0] in ("measure", "if") for o in opsA),
                      cz_on_edges=L.edges_ok([o for o in opsA if o[0] == "cz"]),
                      n_measure=sum(1 for o in opsA if o[0] == "measure"),
                      measure_on_control_only=all(o[1] == L.CONTROL for o in opsA if o[0] == "measure"),
                      if_bodies_on_control_only=all(all(g[1] == L.CONTROL for g in o[2]) for o in opsA if o[0] == "if"),
                      record_order=[o[2] for o in opsA if o[0] == "measure"] ==
                      [("ca", i) for i in range(4)] + [("cb", i) for i in range(4)],
                      ops_A_equal_B=L.ops_exact_equal(opsA, opsB))
        row = dict(role=info["role"], struct=struct, tvd_A_B=L.tvd(PA, PB), tvd_A_C=L.tvd(PA, PC))
        if info["role"] == "kf":
            ref = K.kf_ideal_law()
            row.update(tvd_A_ref=L.tvd(PA, ref), tvd_B_ref=L.tvd(PB, ref), tvd_C_ref=L.tvd(PC, ref),
                       mi_noiseless=L.mutual_information(PA), tvd_to_product_of_marginals=L.product_tvd(PA),
                       marginal_a_tvd_vs_ideal=L.tvd(PA.sum(1), K.kf_marginals()[0]),
                       marginal_b_tvd_vs_ideal=L.tvd(PA.sum(0), K.kf_marginals()[1]),
                       ideal_marginal_a=K.kf_marginals()[0], ideal_marginal_b=K.kf_marginals()[1],
                       kf0_point_mass=float(L.p256_to_uv(L.sv_p256(K.build_kf(0.0, 0.0)[0]))[0, 0]),
                       top_cells=sorted(((float(PA[u, v]), int(u), int(v)) for u in range(16) for v in range(16)),
                                        reverse=True)[:4])
            agg["kf"] = row
        else:
            d = info["key"]
            ref = L.fejer_joint(d)
            others = min(L.tvd(PA, L.fejer_joint(e)) for e in range(1, 11) if e != d)
            opsX = list(opsA)
            i = next(j for j, o in enumerate(opsX) if o[0] == "cz")
            noCZ = L.p256_to_uv(L.sv_p256(opsX[:i] + opsX[i + 1:]))
            sw = swap_records(PA)
            row.update(key=d, tvd_A_ref=L.tvd(PA, ref), tvd_B_ref=L.tvd(PB, ref), tvd_C_ref=L.tvd(PC, ref),
                       tvd_A_W2=L.tvd(PA, D.ideal_joint(d, 4, 4)), nearest_other_key_tvd=others,
                       first_cz_removed_tvd=L.tvd(noCZ, ref), swap_vs_true=L.tvd(sw, ref),
                       swap_vs_inverse_key=L.tvd(sw, L.fejer_joint(L.inv_mod(d))))
            (agg["targets"] if info["role"] == "target" else agg["kats"]).append(row)
        by_id[cid] = row
        print("file done (per-file numbers only in referee_sealed/)", flush=True)
    rows = agg["targets"] + agg["kats"]
    allrows = rows + [agg["kf"]]
    out = dict(
        n_files=len(by_id), fejer_vs_W2_ideal_max_tvd=fej_vs_w2,
        max_tvd_vs_reference=dict(path_A_qasm3_own=max(r["tvd_A_ref"] for r in allrows),
                                  path_B_dmsim_sv=max(r["tvd_B_ref"] for r in allrows),
                                  path_C_dmsim_dm_zero_noise=max(r["tvd_C_ref"] for r in allrows)),
        max_tvd_between_paths=dict(A_B=max(r["tvd_A_B"] for r in allrows), A_C=max(r["tvd_A_C"] for r in allrows)),
        all_le_1e_12=all(max(r["tvd_A_ref"], r["tvd_B_ref"], r["tvd_C_ref"]) <= 1e-12 for r in allrows),
        structure_all_ok=all(all(v for k, v in r["struct"].items() if k not in ("qubits_used", "n_measure"))
                             and r["struct"]["n_measure"] == 8 and (r["struct"]["qubits_used"] == L.T5_PHYS or
                                                                    (r["role"] == "kf" and set(r["struct"]["qubits_used"])
                                                                     <= set(L.T5_PHYS)))
                             for r in allrows),
        kf_qubits_used=agg["kf"]["struct"]["qubits_used"],
        targets_cover_keys_1_to_10=sorted(r["key"] for r in agg["targets"]) == list(range(1, 11)),
        kat_keys=sorted(r["key"] for r in agg["kats"]),
        negative_controls=dict(nearest_other_key_tvd_min=min(r["nearest_other_key_tvd"] for r in rows),
                               first_cz_removed_tvd_min=min(r["first_cz_removed_tvd"] for r in rows),
                               swap_vs_true_min_for_keys_not_1_10=min(r["swap_vs_true"] for r in rows
                                                                      if r["key"] not in (1, 10)),
                               swap_vs_inverse_key_max=max(r["swap_vs_inverse_key"] for r in rows)),
        kf={k: agg["kf"][k] for k in ("tvd_A_ref", "tvd_B_ref", "tvd_C_ref", "mi_noiseless",
                                      "tvd_to_product_of_marginals", "marginal_a_tvd_vs_ideal", "marginal_b_tvd_vs_ideal",
                                      "ideal_marginal_a", "ideal_marginal_b",
                                      "kf0_point_mass", "top_cells")},
        seconds=time.time() - t0)
    L.dumpj(out, os.path.join(HERE, "out", "s4_noiseless.json"))
    L.dumpj(dict(note="REFEREE ONLY (per-ID rows with key)", rows=by_id),
            os.path.join(HERE, "referee_sealed", "s4_noiseless_by_id.json"))
    print({k: out[k] for k in ("max_tvd_vs_reference", "max_tvd_between_paths", "all_le_1e_12", "structure_all_ok",
                               "targets_cover_keys_1_to_10", "kat_keys", "negative_controls")})
    print("KF", out["kf"])


if __name__ == "__main__":
    main()
