"""V4 (independent check of R1-G4 and R1-G6b decoder statements).

* KL(P_7 || P_d) with vlib.ideal (amplitude-based), closest competitor, tau/KL
* Monte-Carlo with a different RNG/seed and own likelihood code: P(ML=7), P(certified) vs shots
* R1-G6b: eta=1 ("ideal-model") decoder fed with pure uniform data: winner histogram and
  false-certification rate at 8,192 shots; plus the same with a MISSPECIFIED eta0
  (eta0 = 2x, 1x, 0.5x the true visibility) on eta-model data, to see where the
  P_FP guarantee breaks.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
import vlib as V  # noqa: E402

rng = np.random.default_rng(424242)
P = {d: V.ideal(d).ravel() for d in range(1, 11)}
U = np.full(256, 1 / 256)
res = {"tau": V.TAU}
KL = {d: float(np.sum(P[7] * np.log(P[7] / P[d]))) for d in range(1, 11) if d != 7}
dmin = min(KL, key=KL.get)
res["KL_7_vs_d"] = KL
res["closest"] = dmin
res["KL_min"] = KL[dmin]
res["shots_expected_gap_tau"] = V.TAU / KL[dmin]
allmin = {}
for ds in range(1, 11):
    kl = {d: float(np.sum(P[ds] * np.log(P[ds] / P[d]))) for d in range(1, 11) if d != ds}
    allmin[ds] = min(kl.values())
res["KL_min_per_key"] = allmin


def mc(Qtrue, models, n, trials, truth=7):
    logM = np.log(np.stack([models[d] for d in range(1, 11)]))
    cnt = rng.multinomial(n, Qtrue, size=trials)
    LL = cnt @ logM.T
    order = np.argsort(LL, axis=1)
    best = order[:, -1] + 1
    gap = LL[np.arange(trials), order[:, -1]] - LL[np.arange(trials), order[:, -2]]
    ok = best == truth
    cert = gap >= V.TAU
    hist = {int(d): int((best == d).sum()) for d in range(1, 11)}
    return dict(p_ml=float(ok.mean()), p_cert=float((ok & cert).mean()), p_false_cert=float((~ok & cert).mean()), hist=hist)


res["mc_ideal_d7"] = {n: mc(P[7], P, n, 20000) for n in (1, 4, 8, 12, 16)}

# R1-G6b: eta=1 decoder on uniform data
res["eta1_decoder_on_uniform_8192"] = mc(U, P, 8192, 4000)
geo = {d: float(np.mean(np.log(P[d]))) for d in range(1, 11)}
res["mean_log_P_d_under_uniform(cross-entropy ranking)"] = geo

# misspecified eta0: true data = eta*P7+(1-eta)U, decoder models eta0*P_d+(1-eta0)U
mis = {}
for eta in (0.0075, 0.02):
    Q = eta * P[7] + (1 - eta) * U
    for f in (4.0, 2.0, 1.0, 0.5):
        eta0 = min(1.0, f * eta)
        M = {d: eta0 * P[d] + (1 - eta0) * U for d in range(1, 11)}
        mis[f"eta_true={eta},eta0={eta0:.4g}"] = mc(Q, M, 8192, 4000)
res["misspecified_eta0_8192"] = mis

print(json.dumps(res, indent=1))
json.dump(res, open(os.path.join(V.HERE, "out_v4_blind_ml.json"), "w"), indent=1)
