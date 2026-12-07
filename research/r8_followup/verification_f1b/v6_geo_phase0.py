"""V-F1b / RE-GEO: Phase-0 ibm_fez m=3, t=3 run (d = 6) — structure of the dependence and their S1/S2 applied to it.

usage: python -I v6_geo_phase0.py <external_repo_dir> <out.json>
"""
import json
import math
import os
import sys

import numpy as np

sys.path.insert(0, __file__.rsplit("/", 1)[0])
import vgeo_lib as L  # noqa: E402
import v2_geo_core as C  # noqa: E402


def profile_llr(T, P):
    """max_eta sum T log(eta P + (1-eta) B) - sum T log B, B = empirical product of marginals."""
    N = T.sum()
    B = np.outer(T.sum(axis=1), T.sum(axis=0)) / N ** 2
    sel = T > 0
    best = (-np.inf, 0.0)
    for eta in np.linspace(0, 1, 2001):
        q = eta * P + (1 - eta) * B
        val = float(np.sum(T[sel] * (np.log(q[sel]) - np.log(B[sel]))))
        if val > best[0]:
            best = (val, float(eta))
    return best


def main(repo, out):
    blob = json.load(open(os.path.join(repo, "results/_ibm_4bit_counts.json")))
    n, t, d = 7, 3, 6
    M = 1 << t
    u, v, r = L.parse_full(blob["counts"], t, 3)
    T = np.bincount(u * M + v, minlength=M * M).reshape(M, M).astype(float)
    O = {"N": int(len(u)), "meta": blob.get("meta"), "table_u_by_v": T.astype(int).tolist(), "MI_nats": float(L.mutual_info_counts(T)),
         "count_u4_v0": int(T[4, 0]), "mean_cell": float(T.mean())}
    laws = {j: L.exact_law_uvr(n, j, t).sum(axis=2) for j in range(1, n)}
    emp = T / T.sum()
    O["TV_to_ideal"] = {j: float(0.5 * np.abs(emp - laws[j]).sum()) for j in laws}
    llr = {j: profile_llr(T, laws[j]) for j in laws}
    O["profile_LLR"] = {j: {"llr": v[0], "eta_hat": v[1]} for j, v in llr.items()}
    O["argmax_key_LLR"] = max(llr, key=lambda j: llr[j][0])
    # their S1 (t = 3 tables) with their seed, every +-d class; and S2 with rev=False per class
    sq, nll = L.s1_tables(n, t)
    jr, kr = C.reduced_jk(blob["counts"], t, 3, n)
    s1 = {}
    for dd in (0, 1, 2, 3):
        cls = {dd, (n - dd) % n}
        s1[str(sorted(cls))] = {"p_sq": C.s1_test(jr, kr, n, t, cls, sq)[1], "p_LR": C.s1_test(jr, kr, n, t, cls, nll)[1]}
    jf, kf = C.s2_parse(blob["counts"], t)
    s2 = {}
    for dd in (1, 2, 3):
        obs, p, nm = C.s2_test(jf, kf, n, M, False, dd)
        s2[str(sorted({dd, n - dd}))] = {"dclass": obs, "null_mean": nm, "p": p}
    O["their_S1_applied_t3"] = s1
    O["their_S2_applied_t3"] = s2
    json.dump(O, open(out, "w"), indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o))
    print({k: O[k] for k in ("N", "MI_nats", "count_u4_v0", "mean_cell", "TV_to_ideal", "argmax_key_LLR")})
    print(O["profile_LLR"])
    print("S1", s1)
    print("S2", s2)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
