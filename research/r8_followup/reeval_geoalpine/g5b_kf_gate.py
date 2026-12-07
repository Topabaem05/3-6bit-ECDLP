"""G5b - does a key-free-circuit (KF) gate stop the key-free dependent laws N4/N5 of g5?

Usage:
  python -I g5b_kf_gate.py <out_json> [reps]

Our v4 protocol (research/r6_m4_redesign/SPEC_v4.md, THEOREM_v4.md section 2) runs a KF
circuit (oracle replaced by identity of the same duration) before any target and STOPs if
the KF data certify any key or give an independence e-value >= 1/alpha2. A KEY-FREE noise
mechanism (one that does not depend on the oracle) produces the same dependence in the KF
data. Here we apply that gate, in the index geometry of g4b (same rule, same alpha), to
KF data drawn from the N4 (copy) and N5 (mirror) laws with NO key signal, at N = 512 and
N = 8192 (the v4 KF shot count). This is an illustration in THIS geometry, not a statement
about the r = 11 design of our project.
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


def main(out, reps=200):
    keys, P, _ = index_laws(7, 6)
    _, _, a = budget(7)
    rs = L.RuleSGeo(P, keys, 7, 7, a, a)
    rng = np.random.default_rng(8080)
    res = {"reps": reps, "rows": {}}
    for sc in ("N4", "N5"):
        for eps in (0.05, 0.1, 0.2):
            for N in (512, 8192):
                stop = cert_any = ei = 0
                for q in range(reps):
                    u = rng.integers(0, M6, N)
                    v = rng.integers(0, M6, N)
                    m = rng.random(N) < eps
                    v = np.where(m, u if sc == "N4" else (M6 - u) % M6, v)
                    dec, _, LI = rs.decide(S_IDX[u] * 7 + S_IDX[v], 90_000 + q)
                    c = bool(dec["certified"])
                    e = bool(LI >= rs.thr2)
                    cert_any += c
                    ei += e
                    stop += c or e
                key = f"{sc}_eps{eps}_N{N}"
                res["rows"][key] = {"KF_stop": stop, "KF_certifies_a_key": cert_any, "KF_EI_over_threshold": ei, "reps": reps,
                                    "stop_rate": stop / reps, "stop_wilson95": L.wilson(stop, reps)}
                print(key, res["rows"][key], flush=True)
    json.dump(res, open(out, "w"), indent=1)


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 200)
