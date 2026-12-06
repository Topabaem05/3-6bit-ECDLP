"""Goal 4: blind maximum-likelihood decoding from (u, v) samples only.

The decoder sees only shot records (u, v) and the public r = 11; it never evaluates
[d]G == Q. Candidate models are the ideal distributions P(u,v | d), d = 1..10.
  * KL(P_d* || P_d) for all pairs: expected per-shot log-likelihood gap
  * shots for the EXPECTED gap to reach tau_cert = 13.8155 + ln(10) = 16.118 nats
  * Monte-Carlo: P(ML picks d*) and P(gap to runner-up >= tau_cert) vs. number of shots
"""
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
import r1lib as L  # noqa: E402

rng = np.random.default_rng(7)
TRIALS = int(os.environ.get("R1_TRIALS", 20000))
res = {"tau_cert": L.TAU_CERT}
P = {d: L.ideal_dist(d).ravel() for d in range(1, 11)}
logP = {d: np.log(P[d]) for d in P}
res["min_prob_any_cell"] = float(min(P[d].min() for d in P))

KL = np.zeros((11, 11))
for a in range(1, 11):
    for b in range(1, 11):
        KL[a, b] = float(np.sum(P[a] * (logP[a] - logP[b])))
rows = []
for ds in range(1, 11):
    comp = min((d for d in range(1, 11) if d != ds), key=lambda d: KL[ds, d])
    rows.append(dict(d_star=ds, closest_competitor=comp, KL_min_nats_per_shot=KL[ds, comp],
                     shots_expected_gap_ge_tau=L.TAU_CERT / KL[ds, comp]))
res["per_key"] = rows
res["KL_matrix_d7_row"] = {d: KL[7, d] for d in range(1, 11) if d != 7}


def mc(ds, n, trials=TRIALS):
    counts = rng.multinomial(n, P[ds], size=trials)            # (trials, 256)
    LL = np.stack([counts @ logP[d] for d in range(1, 11)], 1)  # (trials, 10)
    best = LL.argmax(1) + 1
    srt = np.sort(LL, 1)
    gap = srt[:, -1] - srt[:, -2]
    ok = best == ds
    return float(ok.mean()), float((ok & (gap >= L.TAU_CERT)).mean())


grid = [1, 2, 3, 4, 6, 8, 12, 16, 24, 32, 48, 64, 96, 128, 256, 8192]
mc_rows = {}
for ds in (7,):
    mc_rows[ds] = [dict(zip(("shots", "p_ml_correct", "p_certified"), (n,) + mc(ds, n))) for n in grid]
res["monte_carlo_d7"] = mc_rows[7]
# all keys at 8192 and at a small budget
res["all_keys_at_64_shots"] = {ds: dict(zip(("p_ml_correct", "p_certified"), mc(ds, 64, 5000))) for ds in range(1, 11)}
res["all_keys_at_8192_shots"] = {ds: dict(zip(("p_ml_correct", "p_certified"), mc(ds, 8192, 2000))) for ds in range(1, 11)}
# shots for 99% certification for d*=7 (search)
n99 = None
for n in range(8, 400, 2):
    if mc(7, n, 4000)[1] >= 0.99:
        n99 = n
        break
res["shots_for_99pct_certified_d7"] = n99

print(json.dumps(res, indent=1, default=float))
with open(os.path.join(L.HERE, "out_s4_blind_ml.json"), "w") as fh:
    json.dump(res, fh, indent=1, default=float)
