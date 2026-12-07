"""s7_markov.py -- analytic (moment / Markov) bound on wrong-key certification for every factorised cell.

SIMULATION-FREE (exact laws only).  For i.i.d. rows from law Q and the frozen pair e-process of rule S v3,
  E_{j,i}(N) = sum_theta w_theta prod_{t<=N} (1 + theta Y_ji(x_t)),   w_theta = 1/12,  Y_ji = (f_j - f_i) / b_ji >= -1,
  E[E_{j,i}(N)] = sum_theta w_theta (1 + theta mu_ji)^N,   mu_ji = E_Q[Y_ji].
Certifying key j needs E_{j,i}(N) >= 1/alpha1 for every i != j, so by Markov's inequality at the fixed N = N_T
  P(j certified) <= alpha1 * min_{i != j} sum_theta w_theta (1 + theta mu_ji)^N            (no confidence level).
For a target with true key d:  q_d <= sum_{j != d} alpha1 min_i sum_theta w_theta (1 + theta mu_ji)^N.
(If j is not a weak f-maximiser some mu_ji < 0 and the term is <= alpha1; this reproduces the Ville / class-(ii) bound.)
The bound is tight only when the wrong key's margin is ~0, i.e. at the start of a danger window, where the Monte-Carlo
upper limit (0 events in 10,000 tables -> 4.5e-4) is the weak point; elsewhere s4's Monte-Carlo factor is tighter.
The same bound applies to a KAT key k: P(KAT k PASS) <= P(k certified) <= alpha1 min_i sum_theta w (1 + theta mu_ki)^N.
Combined upper bound per cell:  min(u2, m2)^2 min(u3, m3)^2 uk^2 * min(q_MC_upper, q_markov_all_targets)  (u = s4's
Clopper-Pearson upper limits, m = Markov bounds; s4's Bonferroni level is kept, conservative when a factor is analytic).
Output: out/s7_markov.json.   Run: /Users/topamini/code/양자연구/.venv/bin/python -I -B s7_markov.py
"""
import math
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402
import stresslib as S  # noqa: E402


def markov_q(Q, d):
    rs = S.rule()
    mu = rs.Y @ np.asarray(Q, float).ravel()                  # (90,) mean of normalised pair increments
    w = np.exp(rs.logw)
    N = S.N_T
    with np.errstate(over="ignore"):
        lm = np.log1p(np.outer(mu, rs.theta))                  # (90, K)
        mom = np.log((w[None, :] * np.exp(N * lm - (N * lm).max(1, keepdims=True))).sum(1)) + (N * lm).max(1)
    logb = {}
    for p, (j, i) in enumerate(rs.pairs):
        logb.setdefault(j, []).append(mom[p])
    tot = 0.0
    per = {}
    for j in range(10):
        if j == d - 1:
            continue
        lb = math.log(rs.alpha1) + min(logb[j])
        per[j + 1] = math.exp(min(lb, 0.0))
        tot += per[j + 1]
    return min(1.0, tot), per


def markov_cert(Q, j):
    """alpha1 * min_i sum_theta w (1 + theta mu_ji)^N: Markov bound on P(rule S certifies key j) (i.i.d. rows)."""
    rs = S.rule()
    mu = rs.Y @ np.asarray(Q, float).ravel()
    w = np.exp(rs.logw)
    best = None
    for p, (a, i) in enumerate(rs.pairs):
        if a != j - 1:
            continue
        lm = S.N_T * np.log1p(rs.theta * mu[p])
        lv = np.log((w * np.exp(lm - lm.max())).sum()) + lm.max()
        best = lv if best is None else min(best, lv)
    return math.exp(min(math.log(rs.alpha1) + best, 0.0))


def main():
    cells = S.loadj(os.path.join(S.OUT, "s4_factorized.json"))["cells"]
    out = []
    for c in cells:
        nl = S.NoisyLaws(S.spec_by_variant(c["variant"]), c["eps"], c["setting"])
        qm = 0.0
        per_t = []
        for d in S.KEYS:
            q, per = markov_q(nl.law("target", d), d)
            qm += q
            per_t.append(q)
        qm = min(1.0, qm)
        f = c["factors_upper"]
        m2 = markov_cert(nl.law("kat", 2), 2)
        m3 = markov_cert(nl.law("kat", 3), 3)
        ub2 = min(f["kat2"], m2) ** 2 * min(f["kat3"], m3) ** 2 * f["kf"] ** 2 * min(f["q"], qm)
        best = min(ub2, c["analytic"]["analytic_bound"]) if c["analytic"]["analytic_bound"] is not None else ub2
        out.append(dict(setting=c["setting"], variant=c["variant"], eps=c["eps"], point_estimate=c["point_estimate"],
                        q_mc_upper=f["q"], q_markov=qm, q_markov_by_target_key_order=per_t,
                        kat_pass_mc_upper=[f["kat2"], f["kat3"]], kat_pass_markov=[m2, m3],
                        upper_s4=c["best_upper_bound"], upper_combined=best))
    out.sort(key=lambda r: -r["upper_combined"])
    # ---- every cell of the s3 main grid (K-median, K-layered): rigorous analytic bound without sampling
    #      KAT f-max lost -> alpha1^2;  otherwise q_markov summed over the 10 targets (<= 9e-6 in class (ii));
    #      danger cells -> the combined bound of the factorised cell above (same eps)
    comb = {(r["setting"], r["variant"], round(r["eps"], 4)): r["upper_combined"] for r in out}
    grid = []
    for st in ("K-median", "K-layered"):
        for spec in S.family_specs():
            for e in S.EPS_GRID:
                nl = S.NoisyLaws(spec, e, st)
                fm = {d: S.margin_profile(nl.law("target", d), d)["fmax"] for d in S.KEYS}
                kat_lost = any(fm[k] != k for k in S.KAT_KEYS)
                wrong = [d for d in S.KEYS if fm[d] != d]
                qm = min(1.0, sum(markov_q(nl.law("target", d), d)[0] for d in S.KEYS))
                if kat_lost:
                    cls, ub = "KAT_FMAX_LOST", min(1e-14, qm)
                elif not wrong:
                    cls, ub = "CLASS_II_ALL", min(qm, 9e-6)
                else:
                    cls, ub = "DANGER", comb.get((st, spec["variant"], round(e, 4)))
                grid.append(dict(setting=st, variant=spec["variant"], eps=e, analytic_class=cls, q_markov=qm,
                                 upper=ub))
    gmax = max((g for g in grid if g["upper"] is not None), key=lambda g: g["upper"])
    le = [r for r in out if r["eps"] <= 0.2 + 1e-12]
    res = dict(cells=out, grid_cells=grid, grid_max_upper=gmax,
               grid_missing_upper=[g for g in grid if g["upper"] is None],
               max_upper_combined_eps_le_0p2=le[0] if le else None,
               n_cells_upper_above_1e6=sum(r["upper_combined"] > 1e-6 for r in out),
               cells_upper_above_1e6=[r for r in out if r["upper_combined"] > 1e-6],
               note="analytic Markov bound at fixed N_T on the frozen pair e-processes (i.i.d. rows); per-key in KEY "
                    "order; no file IDs")
    S.dumpj(res, os.path.join(S.OUT, "s7_markov.json"))
    print("cells with combined upper > 1e-6:", res["n_cells_upper_above_1e6"])
    for r in res["cells_upper_above_1e6"]:
        print("  ", r["setting"], r["variant"], r["eps"], "point %.3g" % r["point_estimate"],
              "upper %.3g" % r["upper_combined"], "q_mc %.3g q_markov %.3g" % (r["q_mc_upper"], r["q_markov"]))
    print("grid (K-median, K-layered) max analytic/combined upper:", gmax, "missing:", len(res["grid_missing_upper"]))
    if le:
        r = le[0]
        print("max combined upper for eps <= 0.2:", r["setting"], r["variant"], r["eps"], "%.3g" % r["upper_combined"],
              "q_mc %.3g q_markov %.3g" % (r["q_mc_upper"], r["q_markov"]))


if __name__ == "__main__":
    main()
