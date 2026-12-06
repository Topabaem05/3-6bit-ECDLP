"""Goal 6a: noise feasibility of the ACTUAL QASM circuit (exact branch density-matrix
simulation of all 15,952 lines, 2^8 classical records, no sampling error).

ALL noise numbers are ASSUMPTIONS (Heron-r2-class), swept on a grid:
  e2 (CZ average gate infidelity)  in {1e-3, 2e-3, 3e-3, 5e-3}
  e1 (sx/x average gate infidelity) = 2e-4
  e_ro (assignment error of every MCM and of the final measurement) in {1e-2, 2e-2}
  T1 in {150, 300} us, T2 in {100, 200} us (thermal relaxation during gates and idle gaps)
  timing 'fast'  : CZ 68 ns, sx 32 ns, measure 0.5 us, feed-forward 0.5 us
  timing 'slow'  : CZ 84 ns, sx 36 ns, measure 1.6 us, feed-forward 2.0 us
Depolarizing channels are uniform Pauli channels with total prob (d+1)/d * e (d=2,4).
Primary model is ADDITIVE (relaxation on top of e1/e2). Sensitivity variant 'budgeted'
subtracts the relaxation infidelity from e1/e2 (qiskit-aer from_backend convention).

Decoders (blind, from (u,v) only):
  'ideal'  : candidate models P(u,v|d) with no noise (eta = 1)
  'eta'    : eta*P(u,v|d) + (1-eta)/256 with eta fitted on the d*=7 noisy distribution
             (oracle calibration -> optimistic for the decoder)
Per setting: TVD(noisy, uniform), TVD(noisy, ideal), eta, expected LLR gap per shot to the
closest competitor, shots for the expected gap to reach tau_cert = 16.118 nats, and
Monte-Carlo P(ML correct), P(certified), P(false certified) with 8,192 shots (2,000 trials).
"""
import itertools
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
import r1lib as L  # noqa: E402
import dmsim  # noqa: E402

TRIALS = int(os.environ.get("R1_TRIALS", 2000))
SHOTS = 8192
ops, _ = L.parse_qasm(L.ORIG_QASM)
TIMINGS = {
    "fast": dict(t1q=32e-9, t2q=68e-9, t_meas=0.5e-6, t_ff=0.5e-6),
    "slow": dict(t1q=36e-9, t2q=84e-9, t_meas=1.6e-6, t_ff=2.0e-6),
}
E2 = [1e-3, 2e-3, 3e-3, 5e-3]
ERO = [1e-2, 2e-2]
T1S = [150e-6, 300e-6]
T2S = [100e-6, 200e-6]
E1 = 2e-4
P7 = L.ideal_dist(7)


def analyse(P256, seed):
    Q = dmsim.record_to_uv(P256)
    eta = L.fit_eta(Q, P7)
    rng = np.random.default_rng(seed)
    out = dict(tvd_uniform=L.tvd(Q, L.UNIFORM_UV), tvd_ideal=L.tvd(Q, P7), eta_fit=eta,
               residual_tvd_vs_eta_model=L.tvd(Q, eta * P7 + (1 - eta) * L.UNIFORM_UV))
    out["dec_ideal"] = L.decode_metrics(Q, L.ideal_models(1.0), shots=SHOTS, trials=TRIALS, rng=rng)
    out["dec_eta"] = L.decode_metrics(Q, L.ideal_models(max(eta, 1e-12)), shots=SHOTS, trials=TRIALS, rng=rng)
    return out


def run(nz):
    t0 = time.time()
    sim = dmsim.BranchDM(nz).run_ops(ops)
    P = sim.probs256()
    return P, max(sim.time), time.time() - t0


rows = []
dists = {}
seed = 100
for variant in ("additive", "budgeted"):
    for tname, tm in TIMINGS.items():
        if variant == "budgeted" and tname != "fast":
            continue
        for e2, ero, T1, T2 in itertools.product(E2, ERO, T1S, T2S):
            nz = dmsim.Noise(e1=E1, e2=e2, e_ro=ero, T1=T1, T2=T2, budget_relax=(variant == "budgeted"), **tm)
            P, Tend, sec = run(nz)
            seed += 1
            key = f"{variant}|{tname}|e2={e2}|ro={ero}|T1={T1*1e6:.0f}|T2={T2*1e6:.0f}"
            dists[key] = P
            r = dict(variant=variant, timing=tname, e2=e2, e1=E1, e_ro=ero, T1_us=T1 * 1e6, T2_us=T2 * 1e6,
                     duration_us=Tend * 1e6, sim_seconds=round(sec, 2), total_prob=float(P.sum()))
            r.update(analyse(P, seed))
            rows.append(r)
            print(f"{key}: TVDu={r['tvd_uniform']:.4f} eta={r['eta_fit']:.5f} "
                  f"eta-dec: gap={r['dec_eta']['min_expected_gap_per_shot']:.2e} n_tau={r['dec_eta']['shots_for_expected_gap_tau']:.3g} "
                  f"Pml={r['dec_eta']['p_ml_correct']:.3f} Pcert={r['dec_eta']['p_certified']:.3f} | ideal-dec Pml={r['dec_ideal']['p_ml_correct']:.3f} "
                  f"Pcert={r['dec_ideal']['p_certified']:.3f} Pfalse={r['dec_ideal']['p_false_certified']:.3f}", flush=True)

# ---- ablations at a representative setting
base = dict(e1=E1, e2=2e-3, e_ro=1e-2, T1=300e-6, T2=200e-6, **TIMINGS["fast"])
abl_defs = {
    "all_noise": {},
    "gate_depol_only": dict(e_ro=0.0, T1=None, T2=None),
    "relaxation_only(gates+idle)": dict(e1=0.0, e2=0.0, e_ro=0.0),
    "relaxation_gates_only(no idle)": dict(e1=0.0, e2=0.0, e_ro=0.0, idle_relax=False),
    "readout_mcm_only": dict(e1=0.0, e2=0.0, T1=None, T2=None),
    "all_but_idle_relax": dict(idle_relax=False),
    "all_but_e2": dict(e2=0.0),
    "noiseless": dict(e1=0.0, e2=0.0, e_ro=0.0, T1=None, T2=None),
}
abl = {}
for name, ch in abl_defs.items():
    kw = dict(base)
    kw.update(ch)
    P, Tend, sec = run(dmsim.Noise(**kw))
    seed += 1
    a = analyse(P, seed)
    abl[name] = dict(tvd_uniform=a["tvd_uniform"], eta_fit=a["eta_fit"],
                     eta_dec_shots_tau=a["dec_eta"]["shots_for_expected_gap_tau"],
                     eta_dec_p_ml=a["dec_eta"]["p_ml_correct"])
    print("ablation", name, abl[name], flush=True)

# ---- pure-noise baseline for the decoders (uniform data)
rng = np.random.default_rng(999)
base_u = dict(ideal=L.decode_metrics(L.UNIFORM_UV, L.ideal_models(1.0), shots=SHOTS, trials=TRIALS, rng=rng),
              eta_0p007=L.decode_metrics(L.UNIFORM_UV, L.ideal_models(0.007), shots=SHOTS, trials=TRIALS, rng=rng))

np.savez_compressed(os.path.join(L.HERE, "data_noise_P256.npz"), **{k.replace("|", "__"): v for k, v in dists.items()})
out = dict(assumptions=dict(E2=E2, E1=E1, ERO=ERO, T1_us=[t * 1e6 for t in T1S], T2_us=[t * 1e6 for t in T2S], timings=TIMINGS,
                            depolarizing_convention="uniform Pauli prob = (d+1)/d * average infidelity",
                            mcm_model="recorded bit flipped w.p. e_ro, state collapses to true outcome; conditional reset/feed-forward uses record"),
           shots_per_key=SHOTS, trials=TRIALS, rows=rows, ablations=abl, pure_noise_decoder_baseline=base_u)
with open(os.path.join(L.HERE, "out_s6_noise.json"), "w") as fh:
    json.dump(out, fh, indent=1, default=float)
print("saved")
