"""T1: reconstruct the TEYGU Exp-1 problem and its ideal law (simulation only).

usage: python -I t1_reconstruct.py <LIVE_QPU_RESULTS.json> <out.json>
"""
from __future__ import annotations

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # our own directory only

import numpy as np

import teygu_model as tm


def main(res_path: str, out_path: str) -> None:
    res = json.loads(open(res_path, encoding="utf-8").read())
    rows = res["exp1_live_q_only_ef13_blind"]["rows"]

    pts = tm.ec_points()
    G = pts[1]
    assert len(pts) == 7
    # group index of each enumeration label
    label_to_index = {}
    for i, pt in enumerate(pts):
        k = next(k for k in range(7) if tm.ec_mul(k, G) == pt)
        label_to_index[i] = k
    labels_equal_index = all(label_to_index[i] == i for i in range(7))

    # check published (Q, d) pairs
    q_checks = []
    for r in rows:
        Q = tuple(r["public_Q"])
        q_checks.append({"blind_idx": r["blind_idx"], "true_d": r["true_d"], "Q": list(Q),
                         "Q_equals_dG": tm.ec_mul(r["true_d"], G) == Q,
                         "Q_label": pts.index(Q)})

    # ideal laws (own simulation) vs TEYGU templates (re-implemented)
    T = tm.teygu_templates()
    logt = tm.teygu_logtemplates(T)
    F = tm.f_matrix(logt)
    ideal = {d: tm.ideal_joint_law(d) for d in tm.KEYS}
    max_dev = max(float(np.max(np.abs(ideal[d].sum(axis=2) - T[d]))) for d in tm.KEYS)
    p_st7 = {d: float(ideal[d][:, :, 7].sum()) for d in tm.KEYS}
    p00 = {d: float(ideal[d][0, 0, :].sum()) for d in tm.KEYS}
    norm15 = {d: float(np.exp(logt[d]).sum() - np.exp(logt[d][0, 0])) for d in tm.KEYS}

    # single-cell decoding map with tie diagnostics
    cell_map = []
    reach = {d: 0 for d in tm.KEYS}
    near_ties = []
    for ci, (u, v) in enumerate(tm.CELLS15):
        sc = F[ci]
        best = int(np.argmax(sc)) + 1
        reach[best] += 1
        srt = np.sort(sc)[::-1]
        gap = float(srt[0] - srt[1])
        tied = [int(k) + 1 for k in np.where(np.abs(sc - sc.max()) < 1e-12)[0]]
        if len(tied) > 1:
            near_ties.append({"cell": [u, v], "tied_keys": tied, "chosen": best})
        cell_map.append({"cell": [u, v], "decoded_d": best, "gap_top1_top2": gap,
                         "f": [float(x) for x in sc]})

    # ideal statistics per key (noiseless)
    per_key = {}
    q = {d: tm.filtered_uv_law(ideal[d]) for d in tm.KEYS}
    for d in tm.KEYS:
        qd = q[d]
        exp_score = qd @ F  # expected per-shot score for each candidate
        diffs = {j: float(exp_score[d - 1] - exp_score[j - 1]) for j in tm.KEYS if j != d}
        top2 = min(diffs, key=diffs.get)
        ss = float(sum(qd[ci] for ci, c in enumerate(cell_map) if c["decoded_d"] == d))
        per_key[d] = {
            "ideal_single_shot_hit": ss,
            "ideal_expected_margin_min": diffs[top2],
            "ideal_runner_up": top2,
            "decoder_consistent_at_ideal": all(v > 0 for v in diffs.values()),
            "ideal_P_uv00": p00[d],
            "ideal_P_st7": p_st7[d],
            "KL_to_other_keys_filtered": {j: tm.kl(qd, q[j]) for j in tm.KEYS if j != d},
            "chernoff_to_other_keys_filtered": {j: tm.chernoff_information(qd, q[j]) for j in tm.KEYS if j != d},
        }

    # mutual information with a uniform prior over the 6 keys
    joint_full = np.stack([ideal[d].reshape(-1) for d in tm.KEYS]) / 6.0  # (6, 128)
    joint_uv = np.stack([ideal[d].sum(axis=2).reshape(-1) for d in tm.KEYS]) / 6.0
    joint_st = np.stack([ideal[d].sum(axis=(0, 1)) for d in tm.KEYS]) / 6.0
    joint_uvf = np.stack([q[d] for d in tm.KEYS]) / 6.0
    mi = {
        "I_key_full_7bit": tm.mutual_information(joint_full),
        "I_key_uv": tm.mutual_information(joint_uv),
        "I_key_st_only": tm.mutual_information(joint_st),
        "I_key_uv_filtered": tm.mutual_information(joint_uvf),
        "H_key": float(np.log(6)),
    }
    # u-v dependence in the ideal law (what an independence test would look for)
    uv_mi_ideal = {d: tm.mutual_information(ideal[d].sum(axis=2)) for d in tm.KEYS}
    st_marg = {d: [float(x) for x in ideal[d].sum(axis=(0, 1))] for d in tm.KEYS}

    out = {
        "curve": "y^2 = x^3 + 7 over F_13",
        "points_enumeration_order": [None if p is None else list(p) for p in pts],
        "group_order": len(pts),
        "G": list(G),
        "label_to_group_index": label_to_index,
        "labels_equal_group_index": labels_equal_index,
        "published_Q_checks": q_checks,
        "registers": {"a_qubits": 2, "b_qubits": 2, "point_qubits": 3, "M_a": 4, "M_b": 4,
                      "log2_N": float(np.log2(7))},
        "max_abs_dev_own_sim_vs_teygu_template": max_dev,
        "template_T00_by_key": {d: float(T[d][0, 0]) for d in tm.KEYS},
        "smoothed_template_mass_on_15_cells_by_key": norm15,
        "single_cell_decode_map": cell_map,
        "cells_decoding_to_each_key": reach,
        "exact_float_ties_in_single_cell_map": near_ties,
        "ideal_per_key": per_key,
        "mutual_information_nats": mi,
        "ideal_uv_mutual_information_by_key": uv_mi_ideal,
        "ideal_point_register_marginal_by_key": st_marg,
    }
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2, default=str)
    # brief console summary
    print("labels==group index:", labels_equal_index, "label->index:", label_to_index)
    print("Q checks:", [c["Q_equals_dG"] for c in q_checks])
    print("max dev own sim vs template:", max_dev)
    print("cells decoding to keys:", reach, "ties:", near_ties)
    for d in tm.KEYS:
        pk = per_key[d]
        print(d, "ss=%.4f margin=%.5f runner=%d cons=%s P00=%.4f" % (
            pk["ideal_single_shot_hit"], pk["ideal_expected_margin_min"], pk["ideal_runner_up"],
            pk["decoder_consistent_at_ideal"], pk["ideal_P_uv00"]))
    print("MI:", mi)
    print("uv MI ideal:", uv_mi_ideal)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
