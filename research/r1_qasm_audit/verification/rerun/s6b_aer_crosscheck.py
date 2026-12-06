"""Goal 6 validation: cross-check the own branch density-matrix noise simulator (dmsim)
against qiskit-aer noisy shot simulation of the patched 5-qubit QASM.

Noise for the check (ASSUMED; weak gate noise so the output stays far from uniform, and a
large MCM assignment error so that its propagation through the conditional reset and
feed-forward corrections is clearly visible):
  depolarizing e1 = 2e-4 on sx/x, e2 = 2e-4 on cz; readout/MCM assignment error 3e-2;
  thermal relaxation T1 = 300 us, T2 = 200 us during gates only (t_sx = 32 ns, t_cz = 68 ns);
  idle relaxation OFF in both (Aer has no schedule here).
Discrimination test: Aer is compared with (i) dmsim with MCM-error propagation and
(ii) an alternative model in which assignment errors only flip the 8 recorded bits
classically (no effect on reset / feed-forward).
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
import r1lib as L  # noqa: E402
import dmsim  # noqa: E402

SHOTS = int(os.environ.get("R1_AER_NOISY_SHOTS", 20_000))
e1, e2, ero, T1, T2, t1q, t2q = 2e-4, 2e-4, 3e-2, 300e-6, 200e-6, 32e-9, 68e-9
res = dict(assumptions=dict(e1=e1, e2=e2, e_ro=ero, T1=T1, T2=T2, t1q=t1q, t2q=t2q, idle_relax=False), shots=SHOTS)

ops, _ = L.parse_qasm(L.ORIG_QASM)
t0 = time.time()
nz = dmsim.Noise(e1=e1, e2=e2, e_ro=ero, T1=T1, T2=T2, t1q=t1q, t2q=t2q, idle_relax=False)
P_own = dmsim.BranchDM(nz).run_ops(ops).probs256()
res["own_seconds"] = round(time.time() - t0, 2)

from qiskit import qasm3  # noqa: E402
from qiskit_aer import AerSimulator  # noqa: E402
from qiskit_aer.noise import NoiseModel, ReadoutError, depolarizing_error, thermal_relaxation_error  # noqa: E402

lam1 = 1.5 * e1 * 4 / 3      # Pauli prob 1.5 e1 -> qiskit depolarizing parameter (Pauli prob = 3/4 lam)
lam2 = 1.25 * e2 * 16 / 15   # Pauli prob 1.25 e2 -> lam (Pauli prob = 15/16 lam)
nm = NoiseModel(basis_gates=["rz", "sx", "x", "cz"])
err1 = depolarizing_error(lam1, 1).compose(thermal_relaxation_error(T1, T2, t1q))
err2 = depolarizing_error(lam2, 2).compose(
    thermal_relaxation_error(T1, T2, t2q).expand(thermal_relaxation_error(T1, T2, t2q)))
nm.add_all_qubit_quantum_error(err1, ["sx", "x"])
nm.add_all_qubit_quantum_error(err2, ["cz"])
nm.add_all_qubit_readout_error(ReadoutError([[1 - ero, ero], [ero, 1 - ero]]))
qc5 = qasm3.loads(open(L.PATCHED_5Q_QASM, encoding="utf-8").read())
sim = AerSimulator(method="statevector", noise_model=nm, seed_simulator=4242)
t0 = time.time()
counts = sim.run(qc5, shots=SHOTS, shot_branching_enable=True).result().get_counts()
res["aer_seconds"] = round(time.time() - t0, 1)
Pc = np.zeros(256)
for k, v in counts.items():
    Pc[int(k.replace(" ", ""), 2)] += v
Pe = Pc / Pc.sum()
res["tvd_aer_vs_own"] = L.tvd(Pe, P_own)
rng = np.random.default_rng(5)
null = [L.tvd(rng.multinomial(SHOTS, P_own) / SHOTS, P_own) for _ in range(300)]
res["null_tvd_mean"] = float(np.mean(null))
res["null_tvd_q95"] = float(np.quantile(null, 0.95))
res["percentile_in_null"] = float(np.mean(np.array(null) <= res["tvd_aer_vs_own"]))
from scipy.stats import chisquare  # noqa: E402
chi = chisquare(Pc, P_own / P_own.sum() * SHOTS)
res["chi2"] = float(chi.statistic)
res["chi2_pvalue"] = float(chi.pvalue)
# sensitivity reference: how different would the distribution be without MCM-error propagation?
nz2 = dmsim.Noise(e1=e1, e2=e2, e_ro=0.0, T1=T1, T2=T2, t1q=t1q, t2q=t2q, idle_relax=False)
P_noro = dmsim.BranchDM(nz2).run_ops(ops).probs256()
res["tvd_own_with_vs_without_readout_error"] = L.tvd(P_own, P_noro)
res["tvd_aer_vs_own_without_readout_error"] = L.tvd(Pe, P_noro)
# alternative model: classical flips of the 8 recorded bits only
P_cf = P_noro.copy()
for b in range(8):
    P_cf = (1 - ero) * P_cf + ero * P_cf[np.arange(256) ^ (1 << b)]
res["tvd_own_propagating_vs_classical_flip_model"] = L.tvd(P_own, P_cf)
res["tvd_aer_vs_classical_flip_model"] = L.tvd(Pe, P_cf)
chi_cf = chisquare(Pc, P_cf / P_cf.sum() * SHOTS)
res["chi2_vs_classical_flip_model"] = float(chi_cf.statistic)
res["chi2_pvalue_vs_classical_flip_model"] = float(chi_cf.pvalue)
Q = dmsim.record_to_uv(P_own)
res["own_tvd_uniform"] = L.tvd(Q, L.UNIFORM_UV)
res["own_eta_fit"] = L.fit_eta(Q, L.ideal_dist(7))
print(json.dumps(res, indent=1))
with open(os.path.join(L.HERE, "out_s6b_aer_crosscheck.json"), "w") as fh:
    json.dump(res, fh, indent=1)
