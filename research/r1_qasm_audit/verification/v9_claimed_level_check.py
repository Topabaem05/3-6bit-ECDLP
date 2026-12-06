"""V9 (independent arithmetic check of R1-G6c, model (a) only).

Global-depolarizing estimate for a HYPOTHETICAL circuit at the claimed M4 level
(145 CZ, 2Q depth 88). Re-derived from the R1 description with own code:
  F = (1-1.25 e2)^145 (1-1.5 e1)^(145*sx_per_cz) (1-p_relax(t_reg))^4 (1-p_relax(t_coh)) (1-e_ro)^7
  t_coh = 88 * tau_layer, tau_layer = (critical path - 8 (t_meas + t_ff)) / 2317 (from v5),
  t_reg = t_coh + 8 (t_meas + t_ff),  p_relax(t) = (1-e^{-t/T2})/2 + (1-e^{-t/T1})/4.
Then Q_d = F P_d + (1-F) U with the final measured bit flipped w.p. e_ro, and the
noise-aware decoder's expected gap KL(Q_7 || Q_d) -> shots for tau.  ALL inputs ASSUMED.
Also: the eta needed so that an eta-model decoder reaches tau within 8,192 shots (bisection).
"""
import itertools
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
import vlib as V  # noqa: E402

v5 = json.load(open(os.path.join(V.HERE, "out_v5_resources.json")))
SXPC = 4634 / 2412
TIM = {"fast": (0.5e-6, 0.5e-6, v5["critical_path_us"]["fast"] * 1e-6),
       "slow": (1.6e-6, 2.0e-6, v5["critical_path_us"]["slow"] * 1e-6)}
U = np.full((16, 16), 1 / 256)


def prelax(t, T1, T2):
    return (1 - math.exp(-t / T2)) / 2 + (1 - math.exp(-t / T1)) / 4


def flip_last(P, e):
    return (1 - e) * P + e * P[:, np.arange(16) ^ 8]


rows = []
for tn, e2, ero, T1, T2 in itertools.product(TIM, [1e-3, 2e-3, 3e-3, 5e-3], [1e-2, 2e-2], [150e-6, 300e-6], [100e-6, 200e-6]):
    tm, tff, crit = TIM[tn]
    tau_layer = (crit - 8 * (tm + tff)) / 2317
    tcoh = 88 * tau_layer
    treg = tcoh + 8 * (tm + tff)
    F = (1 - 1.25 * e2) ** 145 * (1 - 1.5 * 2e-4) ** (145 * SXPC) * (1 - prelax(treg, T1, T2)) ** 4 \
        * (1 - prelax(tcoh, T1, T2)) * (1 - ero) ** 7
    Q = {d: flip_last(F * V.ideal(d) + (1 - F) * U, ero).ravel() for d in range(1, 11)}
    kl = min(float(Q[7] @ (np.log(Q[7]) - np.log(Q[d]))) for d in range(1, 11) if d != 7)
    rows.append(dict(timing=tn, e2=e2, e_ro=ero, T1=T1, T2=T2, F=F, KL_min=kl, shots_tau=V.TAU / kl))


def shots_eta(eta):
    M = {d: (eta * V.ideal(d) + (1 - eta) * U).ravel() for d in range(1, 11)}
    return V.TAU / min(float(M[7] @ (np.log(M[7]) - np.log(M[d]))) for d in range(1, 11) if d != 7)


lo, hi = 1e-3, 0.3
for _ in range(60):
    mid = math.sqrt(lo * hi)
    if shots_eta(mid) > 8192:
        lo = mid
    else:
        hi = mid
out = dict(F_range=[min(r["F"] for r in rows), max(r["F"] for r in rows)],
           shots_tau_range=[min(r["shots_tau"] for r in rows), max(r["shots_tau"] for r in rows)],
           eta_star_8192=hi, rows=rows)
print(json.dumps({k: v for k, v in out.items() if k != "rows"}, indent=1))
json.dump(out, open(os.path.join(V.HERE, "out_v9_claimed_level.json"), "w"), indent=1)
