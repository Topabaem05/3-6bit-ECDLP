"""V8: independent re-analysis of the decoding metrics of R1-G6a from the 96 noisy
distributions (r1's ../data_noise_P256.npz, which v6b reproduced to ~1e-15).

Own code for: eta fit (grid + golden refinement, KL criterion), TVD to uniform / ideal,
eta-decoder expected gap per shot and shots to tau, Monte-Carlo P(ML), P(cert) at 8192
(own RNG), the 'ideal (eta=1) decoder' false-certification rate, and a structure check of
the residual Q - (eta P7 + (1-eta) U): how much of it is d-independent (u-marginal, v-marginal,
bias toward the all-zero record from T1 decay).
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
import vlib as V  # noqa: E402

Z = np.load(os.path.join(os.path.dirname(V.HERE), "data_noise_P256.npz"))
P = {d: V.ideal(d).ravel() for d in range(1, 11)}
U = np.full(256, 1 / 256)
rng = np.random.default_rng(31337)


def rec_to_uv(pr):
    Q = np.zeros((16, 16))
    for r in range(256):
        Q[r & 15, r >> 4] += pr[r]
    return Q.ravel()


def kl(q, m):
    return float(np.sum(q * (np.log(q) - np.log(m))))


def fit_eta(q):
    grid = np.linspace(0, 0.2, 2001)
    vals = [kl(q, e * P[7] + (1 - e) * U) for e in grid]
    i = int(np.argmin(vals))
    lo, hi = grid[max(0, i - 1)], grid[min(len(grid) - 1, i + 1)]
    for _ in range(60):
        a, b = lo + (hi - lo) / 3, hi - (hi - lo) / 3
        if kl(q, a * P[7] + (1 - a) * U) < kl(q, b * P[7] + (1 - b) * U):
            hi = b
        else:
            lo = a
    return 0.5 * (lo + hi)


def mc(q, models, n=8192, trials=1000, truth=7):
    logM = np.log(np.stack([models[d] for d in range(1, 11)]))
    c = rng.multinomial(n, q, size=trials)
    LL = c @ logM.T
    o = np.argsort(LL, 1)
    best = o[:, -1] + 1
    gap = LL[np.arange(trials), o[:, -1]] - LL[np.arange(trials), o[:, -2]]
    ok = best == truth
    return float(ok.mean()), float((ok & (gap >= V.TAU)).mean()), float((~ok & (gap >= V.TAU)).mean())


rows = []
for key in Z.files:
    q = rec_to_uv(Z[key])
    q = q / q.sum()
    eta = fit_eta(q)
    Meta = {d: eta * P[d] + (1 - eta) * U for d in range(1, 11)}
    gaps = {d: float(q @ (np.log(Meta[7]) - np.log(Meta[d]))) for d in range(1, 11) if d != 7}
    g = min(gaps.values())
    resid = q - Meta[7]
    Q2 = q.reshape(16, 16)
    um, vm = Q2.sum(1), Q2.sum(0)
    # part of the residual explained by product of marginals (d-independent to first order)
    prod = np.outer(um, vm).ravel()
    row = dict(key=key, tvd_uniform=V.tvd(q, U), tvd_ideal7=V.tvd(q, P[7]), eta=eta,
               eta_gap_per_shot=g, eta_shots_tau=V.TAU / g if g > 0 else float("inf"),
               resid_tvd=0.5 * float(np.abs(resid).sum()),
               tvd_q_vs_product_of_marginals=V.tvd(q, prod),
               tvd_umarg_uniform=V.tvd(um, np.full(16, 1 / 16)), tvd_vmarg_uniform=V.tvd(vm, np.full(16, 1 / 16)),
               p_record_all_zero=float(Z[key][0]), p_u0=float(um[0]), p_v0=float(vm[0]))
    rows.append(row)

out = {"n": len(rows)}
for var in ("additive", "budgeted"):
    g = [r for r in rows if r["key"].startswith(var)]
    out[var] = dict(n=len(g),
                    eta_range=[min(r["eta"] for r in g), max(r["eta"] for r in g)],
                    tvd_uniform_range=[min(r["tvd_uniform"] for r in g), max(r["tvd_uniform"] for r in g)],
                    eta_shots_tau_min=min(r["eta_shots_tau"] for r in g),
                    resid_tvd_max=max(r["resid_tvd"] for r in g),
                    tvd_q_vs_product_of_marginals_max=max(r["tvd_q_vs_product_of_marginals"] for r in g))
best = max(rows, key=lambda r: r["eta"])
out["best_setting"] = best
# Monte-Carlo at a few settings (own RNG) for the eta-decoder and the eta=1 decoder
sel = ["additive__fast__e2=0.001__ro=0.01__T1=300__T2=200", "budgeted__fast__e2=0.001__ro=0.01__T1=300__T2=200",
       "additive__slow__e2=0.005__ro=0.02__T1=150__T2=100"]
mcs = {}
for key in sel:
    q = rec_to_uv(Z[key])
    q = q / q.sum()
    eta = fit_eta(q)
    Meta = {d: eta * P[d] + (1 - eta) * U for d in range(1, 11)}
    mcs[key] = dict(eta=eta, eta_decoder=dict(zip(("p_ml", "p_cert", "p_false_cert"), mc(q, Meta, trials=2000))),
                    eta1_decoder=dict(zip(("p_ml", "p_cert", "p_false_cert"), mc(q, P, trials=2000))))
out["monte_carlo_8192"] = mcs
out["rows"] = rows
json.dump(out, open(os.path.join(V.HERE, "out_v8_metrics.json"), "w"), indent=1, default=float)
print(json.dumps({k: v for k, v in out.items() if k != "rows"}, indent=1, default=float))
