"""Goal 6b: would a circuit at the CLAIMED M4 level (145 CZ, 2Q depth 88) be feasible?

No 145-CZ circuit is provided, so two approximate models are used (both ASSUMPTIONS):
 (a) global-depolarizing formula: F = (1-p2)^Ncz (1-p1)^N1q prod_q (1-p_relax(t_q)) (1-e_ro)^7,
     Q = F P_d + (1-F) U, then the final measured bit (cb[3]) is flipped w.p. e_ro.
     p_relax(t) = (1-exp(-t/T2))/2 + (1-exp(-t/T1))/4 (Pauli-twirled relaxation).
 (b) semi-exact dynamic model: ideal controlled-permutation oracles, exact H / MCM / conditional
     reset / feed-forward corrections with assignment error e_ro and feed-forward latency,
     per-stage 5-qubit global depolarizing lambda_s = 1-(1-p2)^ncz_s (1-p1)^n1q_s, and thermal
     relaxation of all 5 qubits over the stage's coherent duration plus idle during MCM.
Both models are CALIBRATED against the exact gate-level simulation of the actual file
(s6 results) by evaluating them at the actual resources (2412 CZ, per-stage 2Q depths).
Decoders: noise-aware exact model of the same approximation for every candidate d
(best case), and the eta-fitted global-depolarizing model.
Also: visibility eta* needed for the eta-model decoder to reach tau_cert within 8,192 shots.
"""
import itertools
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
import r1lib as L  # noqa: E402
import dmsim  # noqa: E402

TRIALS = int(os.environ.get("R1_TRIALS", 2000))
SHOTS = 8192
S5 = json.load(open(os.path.join(L.HERE, "out_s5_resources.json")))
S6 = json.load(open(os.path.join(L.HERE, "out_s6_noise.json")))
ACT_CZ = S5["cz_total"]
ACT_D2 = S5["depth_2q"]
ACT_SX = S5["sx_total"]
ACT_CZ_STAGE = list(S5["cz_per_stage"].values())
ACT_D2_STAGE = list(S5["depth_2q_per_stage"].values())
CLAIM_CZ, CLAIM_D2 = 145, 88
SX_PER_CZ = ACT_SX / ACT_CZ
TIMINGS = {
    "fast": dict(t1q=32e-9, t2q=68e-9, t_meas=0.5e-6, t_ff=0.5e-6),
    "slow": dict(t1q=36e-9, t2q=84e-9, t_meas=1.6e-6, t_ff=2.0e-6),
}
# coherent time per 2Q layer from the actual schedule (critical path minus MCM/feed-forward)
DUR = {"fast": S5["durations"]["fast"]["critical_path_us"] * 1e-6, "slow": S5["durations"]["slow"]["critical_path_us"] * 1e-6}
TAU_LAYER = {k: (DUR[k] - 8 * (TIMINGS[k]["t_meas"] + TIMINGS[k]["t_ff"])) / ACT_D2 for k in TIMINGS}
E2 = [1e-3, 2e-3, 3e-3, 5e-3]
ERO = [1e-2, 2e-2]
T1S = [150e-6, 300e-6]
T2S = [100e-6, 200e-6]
E1 = 2e-4
REGQ = [0, 2, 3, 4]


def p_relax(t, T1, T2):
    return (1 - math.exp(-t / T2)) / 2 + (1 - math.exp(-t / T1)) / 4


def flip_final_bit(P, e):
    Pf = P.copy()
    Pf = (1 - e) * Pf + e * Pf[:, np.arange(16) ^ 8]
    return Pf


# ---------------------------------------------------------------- model (a)
def model_a(d, ncz, n1q, tcoh, timing, e2, ero, T1, T2):
    tm = TIMINGS[timing]
    t_reg = tcoh + 8 * (tm["t_meas"] + tm["t_ff"])
    F = (1 - 1.25 * e2) ** ncz * (1 - 1.5 * E1) ** n1q
    F *= (1 - p_relax(t_reg, T1, T2)) ** 4 * (1 - p_relax(tcoh, T1, T2))
    F *= (1 - ero) ** 7
    P = F * L.ideal_dist(d) + (1 - F) * L.UNIFORM_UV
    return flip_final_bit(P, ero), F


# ---------------------------------------------------------------- model (b)
def sidx(c, lab):
    return (c << L.CTRL) | sum(((lab >> j) & 1) << REGQ[j] for j in range(4))


def cperm_unitary(C):
    U = np.zeros((32, 32), dtype=complex)
    for c in (0, 1):
        for lab in range(16):
            tgt = (L.LABEL_OF[L.ec_add(L.POINT_OF[lab], C)] if (c and lab <= 10) else lab)
            U[sidx(c, tgt), sidx(c, lab)] = 1
    return U


H_OPS = [("rz", L.CTRL, math.pi / 2), ("sx", L.CTRL), ("rz", L.CTRL, math.pi / 2)]


def model_b(d, ncz_stage, n1q_stage, tcoh_stage, timing, e2, ero, T1, T2):
    Qk = L.ec_mul(d, L.G_PT)
    pts = [L.ec_mul(8, L.G_PT), L.ec_mul(4, L.G_PT), L.ec_mul(2, L.G_PT), L.G_PT,
           L.ec_mul(8, Qk), L.ec_mul(4, Qk), L.ec_mul(2, Qk), Qk]
    nz = dmsim.Noise(e1=E1, e2=e2, e_ro=ero, T1=T1, T2=T2, **TIMINGS[timing])
    sim = dmsim.BranchDM(nz)
    p1, p2 = 1.5 * E1, 1.25 * e2
    for s in range(8):
        i = s % 4
        b0 = 0 if s < 4 else 4
        t0 = max(sim.time)
        for q in range(5):
            sim.idle_to(q, t0)
        for op in H_OPS:
            sim.gate1(op)
        sim.full_unitary(cperm_unitary(pts[s]))
        lam = 1 - (1 - p2) ** ncz_stage[s] * (1 - p1) ** n1q_stage[s]
        sim.global_depolarize(lam)
        t1 = max(sim.time)
        for q in range(5):
            sim.idle_to(q, t1 + tcoh_stage[s])
        for t in range(i):
            sim.cond(b0 + t, [("rz", L.CTRL, -math.pi / 2 ** (i - t))])
        for op in H_OPS:
            sim.gate1(op)
        sim.measure(L.CTRL, b0 + i)
        sim.cond(b0 + i, [("x", L.CTRL)])
    for q in range(5):
        sim.flush(q)
    return dmsim.record_to_uv(sim.probs256())


def evaluate(models_by_d, seed):
    Q = models_by_d[7]
    eta = L.fit_eta(Q, L.ideal_dist(7))
    rng = np.random.default_rng(seed)
    return dict(tvd_uniform=L.tvd(Q, L.UNIFORM_UV), tvd_ideal=L.tvd(Q, L.ideal_dist(7)), eta_fit=eta,
                dec_noise_aware=L.decode_metrics(Q, models_by_d, shots=SHOTS, trials=TRIALS, rng=rng),
                dec_eta=L.decode_metrics(Q, L.ideal_models(max(eta, 1e-12)), shots=SHOTS, trials=TRIALS, rng=rng))


res = dict(tau_layer_us={k: v * 1e6 for k, v in TAU_LAYER.items()}, sx_per_cz=SX_PER_CZ)

# validation: model (b) noiseless == ideal
Pb0 = model_b(7, [0] * 8, [0] * 8, [0.0] * 8, "fast", 0.0, 0.0, 1e9, 1e9)
res["model_b_noiseless_tvd_vs_ideal"] = L.tvd(Pb0, L.ideal_dist(7))

# eta* for the eta-model decoder (pure global depolarizing world)
eta_rows = []
for eta in [0.3, 0.2, 0.15, 0.1, 0.08, 0.06, 0.05, 0.04, 0.03, 0.02, 0.01, 0.005, 0.002, 0.001]:
    Mods = L.ideal_models(eta)
    m = L.decode_metrics(Mods[7], Mods, shots=SHOTS, trials=1000, rng=np.random.default_rng(int(eta * 1e6)))
    eta_rows.append(dict(eta=eta, gap=m["min_expected_gap_per_shot"], shots_tau=m["shots_for_expected_gap_tau"],
                         p_ml_8192=m["p_ml_correct"], p_cert_8192=m["p_certified"]))
res["eta_scan_pure_depolarizing"] = eta_rows
# bisection for shots_tau == 8192
lo, hi = 0.001, 0.3
for _ in range(40):
    mid = math.sqrt(lo * hi)
    Mods = L.ideal_models(mid)
    q = Mods[7].ravel()
    g = min(float(q @ (np.log(Mods[7].ravel()) - np.log(Mods[d].ravel()))) for d in range(1, 11) if d != 7)
    if L.TAU_CERT / g > SHOTS:
        lo = mid
    else:
        hi = mid
res["eta_star_for_expected_gap_tau_at_8192"] = hi

# calibration + claimed level over the grid
s6_index = {(r["variant"], r["timing"], r["e2"], r["e_ro"], round(r["T1_us"]), round(r["T2_us"])): r for r in S6["rows"]}
rows = []
seed = 1
for timing in TIMINGS:
    tl = TAU_LAYER[timing]
    for e2, ero, T1, T2 in itertools.product(E2, ERO, T1S, T2S):
        row = dict(timing=timing, e2=e2, e_ro=ero, T1_us=T1 * 1e6, T2_us=T2 * 1e6)
        exact = s6_index.get(("additive", timing, e2, ero, round(T1 * 1e6), round(T2 * 1e6)))
        if exact:
            row["exact_actual"] = dict(eta_fit=exact["eta_fit"], tvd_uniform=exact["tvd_uniform"],
                                       shots_tau_eta=exact["dec_eta"]["shots_for_expected_gap_tau"],
                                       p_ml_eta=exact["dec_eta"]["p_ml_correct"])
        for level, ncz, d2, nczs, d2s in (("actual", ACT_CZ, ACT_D2, ACT_CZ_STAGE, ACT_D2_STAGE),
                                          ("claimed", CLAIM_CZ, CLAIM_D2, [CLAIM_CZ / 8] * 8, [CLAIM_D2 / 8] * 8)):
            n1q = ncz * SX_PER_CZ
            tcoh = d2 * tl
            ma = {d: model_a(d, ncz, n1q, tcoh, timing, e2, ero, T1, T2)[0] for d in range(1, 11)}
            Fa = model_a(7, ncz, n1q, tcoh, timing, e2, ero, T1, T2)[1]
            seed += 1
            ea = evaluate(ma, seed)
            ea["F"] = Fa
            mb = {d: model_b(d, nczs, [c * SX_PER_CZ for c in nczs], [x * tl for x in d2s], timing, e2, ero, T1, T2)
                  for d in range(1, 11)}
            seed += 1
            eb = evaluate(mb, seed)
            row[f"{level}_model_a"] = ea
            row[f"{level}_model_b"] = eb
        rows.append(row)
        print(f"{timing} e2={e2} ro={ero} T1={T1*1e6:.0f} T2={T2*1e6:.0f} | exact-actual eta={row.get('exact_actual', {}).get('eta_fit', float('nan')):.5f} "
              f"| actual a: eta={row['actual_model_a']['eta_fit']:.5f} b: eta={row['actual_model_b']['eta_fit']:.5f} "
              f"| claimed a: F={row['claimed_model_a']['F']:.3f} eta={row['claimed_model_a']['eta_fit']:.3f} n_tau(aware)={row['claimed_model_a']['dec_noise_aware']['shots_for_expected_gap_tau']:.3g} "
              f"Pcert={row['claimed_model_a']['dec_noise_aware']['p_certified']:.3f} "
              f"| claimed b: eta={row['claimed_model_b']['eta_fit']:.3f} n_tau(aware)={row['claimed_model_b']['dec_noise_aware']['shots_for_expected_gap_tau']:.3g} "
              f"Pcert={row['claimed_model_b']['dec_noise_aware']['p_certified']:.3f}", flush=True)
res["rows"] = rows
with open(os.path.join(L.HERE, "out_s7_claimed_level.json"), "w") as fh:
    json.dump(res, fh, indent=1, default=float)
print(json.dumps({k: v for k, v in res.items() if k != "rows"}, indent=1, default=float))
