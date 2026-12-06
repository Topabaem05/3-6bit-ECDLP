"""v11_analytic.py -- criterion F, analytic part: what W2's numbers are, and a rough feasibility estimate for a
finite-sample alternative (NOT a verification of any existing rule; an ESTIMATE for the next design iteration).

1. Constants of W2 rule R: TAU, 9*Phi_bar(5.2) (Vuong CLT), 10*Phi_bar(sqrt(2 TAU)) (Chernoff boundary chi-square).
   Both are asymptotic approximations, not finite-sample upper bounds (SPEC 8: rigorous only in split/predictive form).
2. Per key (own exact distributions of the delivered files, K-median and K-layered): W2 projection (limit decision,
   margin per shot), misspec_certificate (CLT approximation), dispersion phi.
3. Feasibility of a split + empirical-Bernstein rule (Maurer & Pontil 2009, one-sided): fixed models m_dhat, m_e (nuisance
   eta, B taken from the population projection, i.e. as if fitted on a separate split), per-shot X = log m_dhat - log m_e,
   range b, variance s2, mean mu under the true law; smallest n with sqrt(2 s2 L / n) + 7 b L / (3 (n - 1)) < mu,
   L = ln(2 * 9 / 1e-6) (union over 9 competitors). Rough; ignores the fluctuation of the sample variance.
Output: out/v11_analytic.json
Run: /Users/topamini/code/양자연구/.venv/bin/python -I v11_analytic.py
"""
import json
import math
import os
import sys

import numpy as np
from scipy.stats import norm

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, "/Users/topamini/code/양자연구/research/r6_m4_redesign/w2_decoder")
import vlib as V  # noqa: E402
import decoder as D  # noqa: E402

EX = np.load(os.path.join(HERE, "out", "v2_exact.npz"))
const = dict(TAU=D.TAU, vuong_9_phibar_5p2=9 * float(norm.sf(5.2)),
             chernoff_10_phibar_sqrt2tau=10 * float(norm.sf(math.sqrt(2 * D.TAU))))
L = math.log(2 * 9 / 1e-6)
rows = []
for setting in ("K-median", "K-layered"):
    for d in range(1, 11):
        Q = EX[f"H-direct|T5|4,4|{d}|{setting}"]
        Q = Q / Q.sum()
        pr = D.projection(Q, 4, 4)
        mc = D.misspec_certificate(Q, d, 4, 4, rule="R")
        ds = D.dispersion(Q, d, 4, 4)
        B = np.outer(Q.sum(1), Q.sum(0)).ravel()
        e = pr["runner_up"]
        md = pr["eta_star"][d] * V.fejer_joint(d, 4, 4).ravel() + (1 - pr["eta_star"][d]) * B
        me = pr["eta_star"][e] * V.fejer_joint(e, 4, 4).ravel() + (1 - pr["eta_star"][e]) * B
        X = np.log(md) - np.log(me)
        q = Q.ravel()
        mu = float((q * X).sum())
        s2 = float((q * (X - mu) ** 2).sum())
        b = float(X.max() - X.min())
        n = 2
        while n < 10 ** 7 and math.sqrt(2 * s2 * L / n) + 7 * b * L / (3 * (n - 1)) >= mu:
            n = int(n * 1.02) + 1
        rows.append(dict(setting=setting, d=d, limit_decision=pr["limit_decision"], margin_per_shot=pr["margin_per_shot"],
                         runner_up=e, eta_star=pr["eta_star"][d], misspec_certificate=mc["p_false_cert_max"], misspec_max_drift_wrong=mc["max_drift_wrong"],
                         phi=ds.get("phi"), fixed_model_mu=mu, fixed_model_var=s2, fixed_model_range=b, n_emp_bernstein=n))
        print(setting, d, pr["limit_decision"], round(pr["margin_per_shot"], 4), round(mu, 4), round(s2, 4), round(b, 3), n, flush=True)
out = dict(constants=const, L=L, rows=rows,
           worst_n_emp_bernstein={s: max(r["n_emp_bernstein"] for r in rows if r["setting"] == s) for s in ("K-median", "K-layered")})
json.dump(out, open(os.path.join(HERE, "out", "v11_analytic.json"), "w"), indent=1, default=float)
print(json.dumps(dict(constants=const, worst=out["worst_n_emp_bernstein"]), indent=1))
