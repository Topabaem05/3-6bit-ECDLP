"""V-F1b / RE-GEO: pass rates of their registered decision (S1 p_LR < 0.05, S2 p < 0.05) and of our rule-S (analysis B
geometry, index space) under KEY-FREE laws; plus target + KF-gate overlap.

Laws on full-width (u, v), t = 6, M = 64 (j = u, k = v):
  N1 uniform i.i.d.; N4 copy: with prob eps v = u, else independent uniform; N5 mirror: with prob eps v = (64-u) mod 64.
usage: python -I v5_geo_nulls.py <out.json> [reps=400] [n_perm=999] [rs_reps=200] [kf_reps=200]
"""
from __future__ import annotations

import json
import math
import sys
import time

import numpy as np

sys.path.insert(0, __file__.rsplit("/", 1)[0])
import vgeo_lib as L  # noqa: E402
import vrs  # noqa: E402

n, t, M = 7, 6, 64


def draw(law, N, eps, rng):
    u = rng.integers(0, M, N)
    v = rng.integers(0, M, N)
    if law in ("N4", "N5"):
        m = rng.random(N) < eps
        v = np.where(m, u if law == "N4" else (M - u) % M, v)
    return u, v


def their_tests(u, v, sq, nll, rng, n_perm):
    a, b = u % n, v % n
    sj, sk = L.index_map(u, n, M), L.index_map(v, n, M)
    N = len(u)
    P = np.argsort(rng.random((n_perm, N)), axis=1)
    off = (np.arange(n_perm) * 49)[:, None]
    T1 = np.bincount((off + a[None, :] * 7 + b[P]).ravel(), minlength=n_perm * 49).reshape(n_perm, 49).astype(float)
    T2 = np.bincount((off + sj[None, :] * 7 + sk[P]).ravel(), minlength=n_perm * 49).reshape(n_perm, 7, 7).astype(float)
    T1o = np.bincount(a * 7 + b, minlength=49).astype(float)
    T2o = np.bincount(sj * 7 + sk, minlength=49).reshape(7, 7).astype(float)
    dc = {6, 1}
    out = {}
    for name, tab in (("S1_sq", sq), ("S1_LR", nll)):
        obs = L.best_dc_z((tab @ T1o)[None, :] / N, dc)[0]
        nul = L.best_dc_z((T1 @ tab.T) / N, dc)
        out[name] = (1 + int(np.sum(nul <= obs + 1e-12))) / (1 + n_perm)
    obs = L.s2_dclass_frac_from_table(T2o, n, 6)
    nul = L.s2_dclass_frac_from_table(T2, n, 6)
    out["S2"] = (1 + int(np.sum(nul >= obs - 1e-12))) / (1 + n_perm)
    return out


def main(out, reps=400, n_perm=999, rs_reps=200, kf_reps=200):
    t0 = time.time()
    rng = np.random.default_rng(777)
    sq, nll = L.s1_tables(n, t)
    Pj = np.array([L.exact_law_uvr(n, j, t).sum(axis=2) for j in range(1, n)])
    PjB = np.array([L.pushforward_index(Pj[i], n, M) for i in range(n - 1)])
    rsB = vrs.RuleS(PjB.reshape(6, 49), 7, 7, keys=list(range(1, 7)), alpha1=5e-8, alpha2=5e-8,
                    ref_marg=(PjB[0].sum(axis=1), PjB[0].sum(axis=0)))
    thr2 = math.log(1 / 5e-8)
    O = {"reps": reps, "n_perm": n_perm, "rs_reps": rs_reps, "their_rule": {}, "rule_s_B": {}, "target_plus_KF": {}}
    plan = [("N1", 294, None), ("N1", 512, None), ("N4", 512, 0.05), ("N4", 512, 0.10), ("N4", 512, 0.20),
            ("N5", 294, 0.05), ("N5", 512, 0.10), ("N5", 512, 0.20)]
    for law, N, eps in plan:
        key = f"{law}_N{N}" + (f"_eps{eps}" if eps else "")
        cnt = {"S1_LR": 0, "S1_sq": 0, "S2": 0, "S1_LR_and_S2": 0}
        rs_cnt = {"cert_6": 0, "cert_other": 0, "cert_other_keys": {}}
        for r in range(reps):
            u, v = draw(law, N, eps, rng)
            p = their_tests(u, v, sq, nll, rng, n_perm)
            cnt["S1_LR"] += p["S1_LR"] < 0.05
            cnt["S1_sq"] += p["S1_sq"] < 0.05
            cnt["S2"] += p["S2"] < 0.05
            cnt["S1_LR_and_S2"] += (p["S1_LR"] < 0.05) and (p["S2"] < 0.05)
            if r < rs_reps:
                cells = L.index_map(u, n, M) * 7 + L.index_map(v, n, M)
                full, n0, n1 = vrs.split_counts_random(cells, 49, rng)
                dec = rsB.decide(full, n0, n1)
                c = dec["certified"]
                if c == 6:
                    rs_cnt["cert_6"] += 1
                elif c is not None:
                    rs_cnt["cert_other"] += 1
                    rs_cnt["cert_other_keys"][c] = rs_cnt["cert_other_keys"].get(c, 0) + 1
        O["their_rule"][key] = {k: {"count": int(v), "rate": v / reps, "wilson95": L.wilson(int(v), reps)} for k, v in cnt.items()}
        O["rule_s_B"][key] = {**rs_cnt, "reps": min(reps, rs_reps)}
        print(key, {k: round(v / reps, 3) for k, v in cnt.items()}, rs_cnt, flush=True)
    # ---------------- target + KF gate, both 8192 shots from the same key-free law
    for law, eps in (("N4", 0.05), ("N4", 0.10), ("N4", 0.02), ("N5", 0.05)):
        key = f"{law}_N8192_eps{eps}"
        wrong = kfpass = both = cert6 = 0
        for _ in range(kf_reps):
            u, v = draw(law, 8192, eps, rng)
            cells = L.index_map(u, n, M) * 7 + L.index_map(v, n, M)
            dec = rsB.decide(*vrs.split_counts_random(cells, 49, rng))
            c = dec["certified"]
            w = c is not None and c != 6
            wrong += w
            cert6 += c == 6
            u2, v2 = draw(law, 8192, eps, rng)
            cells2 = L.index_map(u2, n, M) * 7 + L.index_map(v2, n, M)
            full, n0, n1 = vrs.split_counts_random(cells2, 49, rng)
            kf_dec = rsB.decide(full, n0, n1)
            stop = (kf_dec["certified"] is not None) or (kf_dec["log_e_indep"] >= thr2)
            kfpass += not stop
            both += w and (not stop)
        O["target_plus_KF"][key] = {"reps": kf_reps, "target_wrong_cert": wrong, "target_cert_6": cert6, "KF_pass": kfpass,
                                    "both_wrong_and_pass": both, "both_rate": both / kf_reps, "both_wilson95": L.wilson(both, kf_reps)}
        print(key, O["target_plus_KF"][key], flush=True)
    O["elapsed_sec"] = time.time() - t0
    json.dump(O, open(out, "w"), indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o))
    print("elapsed", O["elapsed_sec"])


if __name__ == "__main__":
    a = sys.argv
    main(a[1], *(int(x) for x in a[2:]))
