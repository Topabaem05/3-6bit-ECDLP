"""t1_kf_law.py -- numbers behind the corrected Proposition 2 and Lemma K of THEOREM_v4_1.md (exact arithmetic, no MC).

Usage: python -I -B t1_kf_law.py out/t1_kf_law.json
 (1) delivered KF ideal law L_KF(u,v) = 1[u=0] F_16(1/32 - v/16): normalisation, product form, P(v=0), TVD to the
     KF0 point mass delta_(0,0); Fejer product formula = closed form = A_V with V = 1.
 (2) noisy dmsim KF laws (9 settings, read in place by role 'kf'): TVD to L_KF, mutual information, P(u=0),
     TVD to the product of its marginals; same for the diagnostic KF0 laws.
 (3) Lemma K (near-product bound): rho* = min over product laws pi' of max_x P(x)/pi'(x) (convex program), and the
     resulting factor rho*^{n1}, n1 = 6,144: vacuous or not.
"""
from __future__ import annotations

import math
import os
import sys

import numpy as np
from scipy.optimize import minimize

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tlib as T  # noqa: E402


def rho_true_marginals(P):
    pi = np.outer(P.sum(1), P.sum(0))
    m = P > 0
    return float((P[m] / pi[m]).max())


def rho_opt(P):
    """min_{a,b laws} max_{x: P>0} P(x)/(a(u) b(v)), solved in log space: min s s.t. log P - la - lb <= s,
    logsumexp(la) <= 0, logsumexp(lb) <= 0 (convex).  Returns (rho*, check) with check = the max ratio recomputed
    at the returned normalised (a, b) (so the reported value is achieved by an explicit product law)."""
    lp = np.log(np.where(P > 0, P, 1.0))
    mask = (P > 0).ravel()
    la0, lb0 = np.log(P.sum(1)), np.log(P.sum(0))
    s0 = float((lp - la0[:, None] - lb0[None, :]).ravel()[mask].max())
    z0 = np.concatenate([la0, lb0, [s0]])

    def cons_cells(z):
        la, lb, s = z[:16], z[16:32], z[32]
        return (s - (lp - la[:, None] - lb[None, :])).ravel()[mask]

    def lse(v):
        m = v.max()
        return m + math.log(np.exp(v - m).sum())

    cons = [dict(type="ineq", fun=cons_cells),
            dict(type="ineq", fun=lambda z: -lse(z[:16])),
            dict(type="ineq", fun=lambda z: -lse(z[16:32]))]
    r = minimize(lambda z: z[32], z0, constraints=cons, method="SLSQP", options=dict(maxiter=500, ftol=1e-14))
    la, lb = r.x[:16], r.x[16:32]
    a = np.exp(la - lse(la))          # renormalise: can only increase a, b, so the ratio below is an upper value
    b = np.exp(lb - lse(lb))
    ratio = (P / np.outer(a, b))[P > 0].max()
    return float(ratio), bool(r.success), float(math.exp(s0))


def main(out):
    v = np.arange(16)
    L = T.kf_ideal_law()
    fe_prod = T.fejer(1 / 32 - v / 16)
    fe_closed = T.fejer_closed(1 / 32 - v / 16)
    a1 = T.a_vis(v, 1 / 32, [1, 1, 1, 1])
    point = np.zeros((16, 16)); point[0, 0] = 1
    ideal = dict(
        sum=float(L.sum()),
        is_product_exact=float(np.abs(L - np.outer(L.sum(1), L.sum(0))).max()),
        p_u0=float(L.sum(1)[0]),
        p_v=[float(x) for x in L[0]],
        p_v0=float(L[0, 0]), p_v1=float(L[0, 1]), p_v01=float(L[0, 0] + L[0, 1]),
        F16_at_1_32=float(T.fejer(1 / 32)),
        tvd_to_KF0_point_mass=T.tvd(L, point),
        fejer_product_vs_closed_maxdiff=float(np.abs(fe_prod - fe_closed).max()),
        fejer_vs_A_V1_maxdiff=float(np.abs(fe_prod - a1).max()),
        sum_over_v_any_phi_maxdev=float(max(abs(T.fejer(p - v / 16).sum() - 1) for p in np.linspace(0, 1, 97))),
        symmetric_in_v_about_1_over_2=float(np.abs(T.fejer(1 / 32 - v / 16) - T.fejer(1 / 32 - (1 - v) / 16)).max()),
    )
    noisy, noisy0 = {}, {}
    kf = T.kf_laws()
    kf0 = T.kf0_laws()
    for s in T.SETTINGS:
        for name, P, tgt in (("KF", kf[s], noisy), ("KF0", kf0[s], noisy0)):
            pi = np.outer(P.sum(1), P.sum(0))
            r_true = rho_true_marginals(P)
            r_opt, ok, r0 = rho_opt(P)
            r_best = min(r_true, r_opt)
            tgt[s] = dict(
                tvd_to_ideal_LKF=T.tvd(P, L) if name == "KF" else T.tvd(P, point),
                mutual_info_nats=T.mutual_info(P),
                tvd_to_product_of_marginals=T.tvd(P, pi),
                p_u0=float(P.sum(1)[0]),
                min_cell=float(P.min()),
                rho_true_marginals_minus_1=r_true - 1,
                rho_opt_minus_1=r_opt - 1, rho_opt_solver_success=ok,
                log10_factor_rho_pow_n1=T.N1 * math.log10(r_best),
                markov_bound_alpha2=min(1.0, T.ALPHA * r_best ** T.N1) if T.N1 * math.log10(r_best) < 300 else 1.0,
                markov_bound_alphaKF=min(1.0, T.ALPHA_KF * r_best ** T.N1) if T.N1 * math.log10(r_best) < 300 else 1.0,
            )
    need = math.log(10) / T.N1     # rho - 1 needed for a factor <= 10
    summ = dict(
        KF_mi_range=[min(d["mutual_info_nats"] for d in noisy.values()), max(d["mutual_info_nats"] for d in noisy.values())],
        KF_rho_opt_minus_1_range=[min(d["rho_opt_minus_1"] for d in noisy.values()),
                                  max(d["rho_opt_minus_1"] for d in noisy.values())],
        KF_rho_true_minus_1_range=[min(d["rho_true_marginals_minus_1"] for d in noisy.values()),
                                   max(d["rho_true_marginals_minus_1"] for d in noisy.values())],
        KF_min_log10_factor=min(d["log10_factor_rho_pow_n1"] for d in noisy.values()),
        KF_tvd_to_ideal_range=[min(d["tvd_to_ideal_LKF"] for d in noisy.values()),
                               max(d["tvd_to_ideal_LKF"] for d in noisy.values())],
        KF_p_u0_range=[min(d["p_u0"] for d in noisy.values()), max(d["p_u0"] for d in noisy.values())],
        KF0_mi_range=[min(d["mutual_info_nats"] for d in noisy0.values()), max(d["mutual_info_nats"] for d in noisy0.values())],
        rho_minus_1_needed_for_factor_10=need,
        lemma_K_vacuous_for_all_KF_settings=all(d["markov_bound_alphaKF"] >= 1.0 for d in noisy.values()),
        lemma_K_bound_alpha2_min=min(d["markov_bound_alpha2"] for d in noisy.values()),
        n1=T.N1,
    )
    res = dict(ideal_delivered_KF=ideal, noisy_KF=noisy, noisy_KF0=noisy0, summary=summ,
               note="KF laws read in place by the registered role 'kf' (no ID written); KF0 = diagnostic pure-identity circuit")
    T.dump(res, out)
    print("ideal:", {k: ideal[k] for k in ("sum", "p_v0", "p_v01", "tvd_to_KF0_point_mass", "is_product_exact")})
    print("summary:", summ)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(T.OUT, "t1_kf_law.json"))
