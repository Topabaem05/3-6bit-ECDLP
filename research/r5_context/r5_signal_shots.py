#!/usr/bin/env python3
"""R5: (1) shots needed for the package's own certification rule under a global-depolarizing
noise ASSUMPTION, for E(F_7) r=11, d*=7, 4+4 semiclassical phase bits (M4 setting);
(2) independent recomputation of the Pillar-4 'canary' TVD values that the workbench HTML
partly hard-codes (0.9866 etc.).

Model (ASSUMPTION, optimistic): p_obs = eta * p_ideal(d) + (1-eta)/256, with
p_ideal(u,v|d) = (1/r) sum_k F16(k/r - u/16) F16(d k/r - v/16)   (exact ideal semiclassical-QPE
distribution from |O> = uniform mixture of eigenmodes), F16 = Fejer kernel.
Coherent errors, drift, leakage, crosstalk are NOT modelled (they make things worse).
Outputs out/signal.json.  Usage: python -I r5_signal_shots.py
"""
import json, math, pathlib
import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
r, M, D = 11, 16, 7
TAU = 13.815510557964274 + math.log(r - 1)  # package's tau_cert(11)

def fejer(M, delta):
    f = delta - np.round(delta)
    out = np.ones_like(f, dtype=float)
    nz = np.abs(f) > 1e-12
    out[nz] = (np.sin(np.pi * M * f[nz]) / (M * np.sin(np.pi * f[nz]))) ** 2
    return out

u = np.arange(M)
def p_ideal(d):
    P = np.zeros((M, M))  # P[v,u]
    for k in range(r):
        P += np.outer(fejer(M, (d * k % r) / r - u / M), fejer(M, k / r - u / M))
    return P / r

def canary(phi_u, phi_v):
    return np.outer(fejer(M, phi_v - u / M), fejer(M, phi_u - u / M))

def kl(p, q):
    m = p > 0
    return float(np.sum(p[m] * np.log(p[m] / q[m])))

res = {"tau_cert_11": TAU, "model": "global depolarizing mixture (assumption)"}
P = {d: p_ideal(d) for d in range(r)}
assert all(abs(P[d].sum() - 1) < 1e-12 for d in range(r))
U = np.full((M, M), 1 / M**2)
chi2 = float(np.sum(P[D]**2 / U) - 1)
res["chi2_pideal_vs_uniform"] = chi2
rows = []
# eta scenarios from out/qasm_timing.json-type estimates
for label, eta in [("ideal eta=1", 1.0), ("roadmap M4 145 CZ, e=2e-3 (eta~0.748)", 0.748),
                   ("roadmap M2 673 CZ (eta~0.26)", 0.26), ("actual QASM 2412 CZ only, e=2e-3 (eta~8.0e-3)", 7.996e-3),
                   ("actual QASM CZ+SX+readout, e=2e-3 (eta~1.8e-3)", 1.821e-3),
                   ("actual QASM CZ only, e=3.35e-3 layered (eta~3.1e-4)", 3.077e-4)]:
    pd = eta * P[D] + (1 - eta) * U
    kl_u = kl(pd, U)
    kl_alt = min(kl(pd, eta * P[dd] + (1 - eta) * U) for dd in range(1, r) if dd != D)
    n_tau = TAU / kl_u
    n_alt = math.log(r - 1) / kl_alt
    rows.append(dict(scenario=label, eta=eta, kl_vs_uniform_nats_per_shot=kl_u,
                     min_kl_vs_wrong_key=kl_alt, shots_for_mean_LLR_ge_tau=n_tau,
                     shots_order_to_separate_keys=n_alt))
res["shots_needed"] = rows
res["planned_shots_per_key_M4"] = 40960 / 5  # JOB-02/03: 40,960 shots for 5 keys (incl. K=16 twirls)

# Canary TVDs (Pillar 4). Flipping the sign of all feed-forward corrections on a register
# turns phase phi into -phi for that register (sin^2 symmetry), proved in RESULTS.md.
tvd = lambda a, b: 0.5 * float(np.abs(a - b).sum())
c_clean = canary(1 / r, D / r)
c_1a = canary(1 / r, -D / r)       # only cb flipped
c_1b = canary(-1 / r, -D / r)      # both flipped
res["canary"] = {
    "tvd_fault1A_cb_only": tvd(c_clean, c_1a),
    "tvd_fault1B_both": tvd(c_clean, c_1b),
    "html_hardcoded_fault1A_canary": 0.9866,
    "doc_claim_fault1B_canary": 0.9866,
    "full_dist_tvd_fault1B_vs_clean": tvd(P[D], (lambda: sum(np.outer(fejer(M, -(D*k % r)/r - u/M), fejer(M, -k/r - u/M)) for k in range(r))/r)()),
    "full_dist_tvd_fault1A_vs_clean(=d->r-d)": tvd(P[D], P[r - D]),
}
out = HERE / "out" / "signal.json"
out.write_text(json.dumps(res, indent=2))
print(json.dumps(res, indent=1))
