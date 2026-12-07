"""G5c - joint behaviour of our rule-S-style decision (target, key 6) and the KF gate under the
key-free laws N4 (copy) and N5 (mirror), index geometry of g4b, N = 8192 for both
(the v4 shot count).  Target and KF data are independent draws from the same key-free law
(target: law mixed with NO key signal, i.e. the worst case where the device carries no key
information at all).

Usage:
  python -I g5c_target_vs_kf.py <out_json> [reps]
Reports per law: P(target certifies some key), P(target certifies a WRONG key),
P(KF does not stop), and the count of replicates where the target certifies a wrong key AND
the KF gate does not stop (the reported false certification of a gated protocol).
KAT gates are NOT simulated here.
"""
from __future__ import annotations

import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import geo_lib as L  # noqa: E402
from g4b_rule_s_index import index_laws, budget  # noqa: E402

M6 = 64
S_IDX = L.s2_index(np.arange(M6), 7, 6)


def draw(sc, eps, N, rng):
    u = rng.integers(0, M6, N)
    v = rng.integers(0, M6, N)
    m = rng.random(N) < eps
    v = np.where(m, u if sc == "N4" else (M6 - u) % M6, v)
    return S_IDX[u] * 7 + S_IDX[v]


def main(out, reps=200):
    keys, P, _ = index_laws(7, 6)
    _, _, a = budget(7)
    rs = L.RuleSGeo(P, keys, 7, 7, a, a)
    rng = np.random.default_rng(9191)
    res = {"reps": reps, "N": 8192, "true_key": 6, "rows": {}}
    for sc in ("N4", "N5"):
        for eps in (0.02, 0.05, 0.1):
            t_cert = t_wrong = kf_pass = joint_wrong = joint_any = 0
            for q in range(reps):
                dt, _, _ = rs.decide(draw(sc, eps, 8192, rng), 100_000 + q)
                dk, _, LIk = rs.decide(draw(sc, eps, 8192, rng), 200_000 + q)
                kf_ok = (not dk["certified"]) and (LIk < rs.thr2)
                c = bool(dt["certified"])
                w = c and dt["certified_key"] != 6
                t_cert += c
                t_wrong += w
                kf_pass += kf_ok
                joint_wrong += w and kf_ok
                joint_any += c and kf_ok
            key = f"{sc}_eps{eps}"
            res["rows"][key] = {"target_certifies_any": t_cert, "target_certifies_wrong": t_wrong, "KF_passes": kf_pass,
                                "wrong_and_KF_passes": joint_wrong, "any_and_KF_passes": joint_any,
                                "wrong_and_KF_passes_clopper95_upper": L.clopper_upper(joint_wrong, reps)}
            print(key, res["rows"][key], flush=True)
    json.dump(res, open(out, "w"), indent=1)


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 200)
