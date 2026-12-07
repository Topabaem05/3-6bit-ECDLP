"""G4b - SECOND (post hoc) rule-S-style analysis in the index geometry (s_j, s_k) in Z_n x Z_n.

Why a second analysis: in g4 (geometry = full-width (u, v), 4096 cells for t = 6) the
universal-inference independence e-value E_I is dominated by the over-fit of the D1
marginal MLE (64 + 64 free cells against n1 <= 768 shots), so log E_I < 0 on every run,
including the 230-shot emulator run whose pair tests pass. This analysis was defined
AFTER seeing that result. It is the only additional geometry we evaluate. To keep the
per-claim false-certification bound <= 1e-6 over BOTH analyses (union bound), this
analysis gets the remaining budget:
  bound_2 = min(2.5e-7, 0.99 (1e-6 - bound_1)),  alpha1' = alpha2' = bound_2/(K-1)
  (n = 7: bound_1 = 5e-7, alpha' = 5e-8, total 7.5e-7; n = 31: bound_1 = 9e-7, total <= 1e-6).

Usage:
  python -I g4b_rule_s_index.py <external_repo_dir> <out_json>
"""
from __future__ import annotations

import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import geo_lib as L  # noqa: E402
from g4_rule_s_geo import RUNS, POOLS  # noqa: E402  (same run list, our own module)

SPLIT_SEED0 = 20261208


def index_laws(n, t):
    M = 1 << t
    s = L.s2_index(np.arange(M), n, t)
    Pm = np.zeros((M, n))
    Pm[np.arange(M), s] = 1.0  # u -> s(u) aggregation matrix
    keys = list(range(1, n))
    out = []
    for d in keys:
        P = L.exact_law_uv(n, t, d)
        out.append((Pm.T @ P @ Pm).ravel())
    return keys, np.array(out), s


def budget(n):
    K = n - 1
    a1 = min(1e-7, 9e-7 / (K - 1))
    bound1 = max(1e-7, (K - 1) * a1)
    bound2 = min(2.5e-7, 0.99 * (1e-6 - bound1))
    a = bound2 / (K - 1)
    return bound1, bound2, a


def selftest(rs, P, keys, d, N, reps, rng, mix_eta=None):
    """certification counts on simulated index-geometry samples (pre-data power/validity check)."""
    ncell = P.shape[1]
    law = P[keys.index(d)] if mix_eta is None else mix_eta * P[keys.index(d)] + (1 - mix_eta) / ncell
    ok = wrong = 0
    for rep in range(reps):
        cells = rng.choice(ncell, size=N, p=law / law.sum())
        dec, _, _ = rs.decide(cells, 10_000 + rep)
        if dec["certified"]:
            ok += dec["certified_key"] == d
            wrong += dec["certified_key"] != d
    return {"N": N, "reps": reps, "eta": mix_eta, "certified_correct": int(ok), "certified_wrong": int(wrong)}


def main(repo, out):
    res = {"geometry": "index (s_j, s_k), s = round(x n / M) mod n (half-to-even)", "runs": {}, "pooled": {}, "selftest": {}}
    rules, cache = {}, {}
    rng = np.random.default_rng(424242)
    for (n, t) in sorted({(r[2], r[3]) for r in RUNS}):
        keys, P, s = index_laws(n, t)
        b1, b2, a = budget(n)
        rs = L.RuleSGeo(P, keys, n, n, a, a)
        rules[(n, t)] = (rs, s, keys, P, b1, b2)
        if n == 7 and t == 6:
            res["selftest"]["n7_t6"] = [
                selftest(rs, P, keys, 6, 230, 40, rng),
                selftest(rs, P, keys, 6, 230, 40, rng, mix_eta=0.43),
                selftest(rs, P, keys, 6, 294, 40, rng, mix_eta=0.43),
                selftest(rs, P, keys, 3, 1024, 40, rng, mix_eta=0.2),
                {"uniform_N4096": sum(int(rs.decide(rng.integers(0, n * n, 4096), 20_000 + q)[0]["certified"]) for q in range(40)), "reps": 40},
            ]
            print("selftest n7 t6:", res["selftest"]["n7_t6"])
    for idx, (lab, rel, n, t, ptw, d_true, kind) in enumerate(RUNS):
        rs, s, keys, P, b1, b2 = rules[(n, t)]
        _, counts = L.load_counts(os.path.join(repo, rel))
        u, v, _ = L.expand_shots(counts, t, ptw)
        cells = s[u] * n + s[v]
        cache[lab] = cells
        dec, LE, LI = rs.decide(cells, SPLIT_SEED0 + idx)
        res["runs"][lab] = dict(platform_kind=kind, N=int(len(cells)), n=n, d_true=d_true, alpha=rs.alpha1,
                                bound_this_analysis=rs.bound, bound_g4=b1, bound_total_per_claim=b1 + rs.bound,
                                decision=dec, true_key_min_pair_log_e=dec["min_pair_log_e_by_key"][str(d_true)])
        print(f"{lab:18s} N={len(cells):5d} cert={dec['certified']} key={dec['certified_key']} d_hat={dec['d_hat']} "
              f"minpair(true)={dec['min_pair_log_e_by_key'][str(d_true)]:.2f}/{rs.thr1:.2f} logEI={dec['log_EI']:.2f}/{rs.thr2:.2f} "
              f"pass_keys={dec['n_keys_passing_pairs']}")
    for pname, labs in POOLS.items():
        rs = rules[(7, 6)][0]
        cfull = sum(np.bincount(cache[l], minlength=49).astype(float) for l in labs)
        LE = rs.pair_log_e(cfull)
        LIp = sum(res["runs"][l]["decision"]["log_EI"] for l in labs)
        dec_prod = rs.decide_from(LE, LIp)
        dec_iid, _, _ = rs.decide(np.concatenate([cache[l] for l in labs]), SPLIT_SEED0 + 100 + len(pname))
        res["pooled"][pname] = {"runs": labs, "N": int(cfull.sum()), "decision_product_EI": dec_prod,
                                "decision_concat_iid_sensitivity": dec_iid}
        print(f"POOL {pname:16s} cert(prodEI)={dec_prod['certified']} key={dec_prod['certified_key']} minpair6={dec_prod['min_pair_log_e_by_key']['6']:.2f} "
              f"logEI_prod={LIp:.2f} | concat-iid cert={dec_iid['certified']} key={dec_iid['certified_key']} logEI={dec_iid['log_EI']:.2f}")
    json.dump(res, open(out, "w"), indent=1)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
