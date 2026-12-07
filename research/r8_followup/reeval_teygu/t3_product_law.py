"""T3: summary-only evidence of u-v dependence (substitute for the independence test, which
needs raw counts that TEYGU did not publish).

Idea.  For key d let V(d) = max over product laws p = p_a x p_b on the 4x4 (u,v) grid of
min_{j != d} E_p[f_d - f_j], with f = TEYGU's template log-scores (f identical on cell (0,0),
so conditioning on (u,v) != (0,0) only rescales E_p by 1/(1 - p(0,0)) and keeps its sign).
If V(d) < 0, every product law gives some competitor j(p) an expected advantage of at least
c = -V(d) over d.  The decoder reported d with margin m >= 0, i.e. T_j = mean_t (f_d - f_j)(x_t) >= m
for all j.  Under H0 "kept (u,v) shots i.i.d. from some product law", Hoeffding + a union over j:
    P(d wins with margin >= m) <= sum_j exp(-2 n_f (m + c)^2 / R_j^2),  R_j = range of f_d - f_j.
n_f (shots with st < 7 and (u,v) != (0,0)) is not published; the bound is reported as a function
of n_f (CONDITIONAL on the stated n_f).

usage: python -I t3_product_law.py <LIVE_QPU_RESULTS.json> <out.json> [restarts]
"""
from __future__ import annotations

import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # our own directory only

import numpy as np
from scipy.optimize import linprog

import teygu_model as tm


def h_mats(logt, d):
    return {j: (logt[d] - logt[j]) for j in tm.KEYS if j != d}  # 4x4 each, zero at (0,0)


def lp_best_marginal(A_rows):
    """max_t s.t. t <= A_j . p  for all j, p in simplex(4).  A_rows: list of 4-vectors."""
    k = len(A_rows)
    # variables: p0..p3, t ; minimise -t
    c = np.zeros(5)
    c[4] = -1.0
    A_ub = np.zeros((k, 5))
    for r, a in enumerate(A_rows):
        A_ub[r, :4] = -a
        A_ub[r, 4] = 1.0
    res = linprog(c, A_ub=A_ub, b_ub=np.zeros(k), A_eq=np.array([[1, 1, 1, 1, 0.0]]), b_eq=[1.0],
                  bounds=[(0, None)] * 4 + [(None, None)], method="highs")
    return res.x[:4], -res.fun


def max_min_product(H, restarts, rng):
    """Alternating LP ascent for max_{pa,pb} min_j pa^T H_j pb with random restarts."""
    best_val, best = -np.inf, None
    Hs = list(H.values())
    for _ in range(restarts):
        pb = rng.dirichlet(np.ones(4) * rng.choice([0.3, 1.0, 3.0]))
        val_old = -np.inf
        for _it in range(200):
            pa, _ = lp_best_marginal([Hj @ pb for Hj in Hs])
            pb, val = lp_best_marginal([Hj.T @ pa for Hj in Hs])
            if val - val_old < 1e-13:
                break
            val_old = val
        if val > best_val:
            best_val, best = val, (pa.copy(), pb.copy())
    # also all 16 deterministic (vertex) pairs
    for u in range(4):
        for v in range(4):
            val = min(Hj[u, v] for Hj in Hs)
            if val > best_val:
                pa = np.eye(4)[u]
                pb = np.eye(4)[v]
                best_val, best = val, (pa, pb)
    return best_val, best


def main(res_path, out_path, restarts):
    rng = np.random.default_rng(7)
    res = json.loads(open(res_path, encoding="utf-8").read())
    rows = res["exp1_live_q_only_ef13_blind"]["rows"]
    T = tm.teygu_templates()
    logt = tm.teygu_logtemplates(T)
    out = {"method": __doc__.strip().splitlines()[0], "keys": {}, "rows": []}
    V = {}
    for d in tm.KEYS:
        H = h_mats(logt, d)
        val, (pa, pb) = max_min_product(H, restarts, rng)
        # random-search cross-check
        best_rs = -np.inf
        for _ in range(20000):
            a = rng.dirichlet(np.ones(4) * 0.5)
            b = rng.dirichlet(np.ones(4) * 0.5)
            best_rs = max(best_rs, min(float(a @ Hj @ b) for Hj in H.values()))
        R = {j: float(max(Hj[u, v] for (u, v) in tm.CELLS15) - min(Hj[u, v] for (u, v) in tm.CELLS15))
             for j, Hj in H.items()}
        V[d] = val
        out["keys"][str(d)] = {"V_max_min_over_product_laws": val, "argmax_pa": pa.tolist(), "argmax_pb": pb.tolist(),
                               "random_search_best": best_rs, "ranges_R_j": R}
    for r in rows:
        d = r["true_d"]
        m_lo = max(r["ml_margin_top1_vs_top2"] - 5e-6, 0.0)
        forb = r["forbidden_111_filtered_pct"]
        n_kept = math.floor(4096 * (1 - (forb + 0.005) / 100.0))
        entry = {"blind_idx": r["blind_idx"], "true_d": d, "margin_lo": m_lo, "n_kept_lower": n_kept,
                 "V": V[d]}
        if V[d] < 0:
            c = -V[d]
            Rj = out["keys"][str(d)]["ranges_R_j"]
            pv = {}
            for frac in (0.25, 0.5, 0.83, 0.94):
                n = math.floor(frac * n_kept)
                p = sum(math.exp(-2 * n * (m_lo + c) ** 2 / Rj[j] ** 2) for j in Rj)
                pv[str(frac)] = {"n_f": n, "p_bound": min(1.0, p)}
            entry["hoeffding_p_bound_by_n_f_fraction_of_kept"] = pv
            entry["n_f_needed_for_p_le_1e-6"] = math.ceil(max(Rj.values()) ** 2 * math.log(len(Rj) / 1e-6) / (2 * (m_lo + c) ** 2))
        else:
            entry["note"] = "some product law makes this key the expected winner; no summary-only dependence evidence"
        out["rows"].append(entry)
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2)
    for d in tm.KEYS:
        k = out["keys"][str(d)]
        print(d, "V=%.5f (random search %.5f)" % (k["V_max_min_over_product_laws"], k["random_search_best"]), "pa", np.round(k["argmax_pa"], 3), "pb", np.round(k["argmax_pb"], 3))
    for e in out["rows"]:
        print(json.dumps(e))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 300)
