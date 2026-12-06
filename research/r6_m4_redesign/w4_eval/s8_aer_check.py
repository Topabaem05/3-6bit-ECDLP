"""s8_aer_check.py -- W4 self-check of dmsim against qiskit-aer on the RECOMMENDED design's exported QASM3
(not a substitute for the independent V-eval re-simulation of MILESTONE criterion G).

Model for the comparison (both simulators): K-median gate noise (uniform Pauli 1.5 e1 on sx/x, 1.25 e2 on cz),
thermal relaxation T1/T2 DURING gates only (Aer applies no idle noise without explicit delays, so dmsim is run with
idle_relax=False), assignment error e_ro on every measurement with the conditional reset / corrections acting on the
recorded bit.  Aer: density_matrix method, qasm3.loads of circuits/qasm3/H-direct_T5_m44_d{d}.qasm.
Compared: TVD of the 256-record distributions (vs multinomial null), eta, decoder P(cert) at N = 512..2048 (rule R,
2,000 trials) on dmsim vs Aer-estimated distributions.
Output: out/s8_aer_check.json
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s8_aer_check.py [shots]
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
import w4lib as W  # noqa: E402

SHOTS = int(sys.argv[1]) if len(sys.argv) > 1 else 200_000
KEYS = [7, 3]
s = W.SETTINGS["K-median"]
from qiskit import qasm3  # noqa: E402
from qiskit_aer import AerSimulator  # noqa: E402
from qiskit_aer.noise import NoiseModel, ReadoutError, depolarizing_error, thermal_relaxation_error  # noqa: E402

lam1 = 1.5 * s["e1"] * 4 / 3
lam2 = 1.25 * s["e2"] * 16 / 15
nm = NoiseModel(basis_gates=["rz", "sx", "x", "cz"])
err1 = depolarizing_error(lam1, 1).compose(thermal_relaxation_error(s["T1"], s["T2"], s["t1q"]))
err2 = depolarizing_error(lam2, 2).compose(
    thermal_relaxation_error(s["T1"], s["T2"], s["t2q"]).expand(thermal_relaxation_error(s["T1"], s["T2"], s["t2q"])))
nm.add_all_qubit_quantum_error(err1, ["sx", "x"])
nm.add_all_qubit_quantum_error(err2, ["cz"])
ero = s["e_ro"]
nm.add_all_qubit_readout_error(ReadoutError([[1 - ero, ero], [ero, 1 - ero]]))
res = dict(shots=SHOTS, model="K-median gates + relaxation during gates only, MCM assignment error; idle relaxation OFF in both")
t0 = time.time()
for d in KEYS:
    path = os.path.join(W.HERE, "circuits", "qasm3", f"H-direct_T5_m44_d{d}.qasm")
    # parse the exported file (R1 parser) and re-emit it on 5 compact qubits $0..$4 (= local 0..4) for Aer
    ops = W.parse_qasm3_r1(path, "T5")
    W.LAYOUTS["_local5"] = dict(phys=[0, 1, 2, 3, 4])
    qc5 = qasm3.loads(W.to_qasm3(ops, "_local5"))
    assert qc5.num_qubits == 5
    nz = W.noise_of("K-median")
    nz.idle_relax = False
    P_own = W.dmsim.BranchDM(nz).run_ops(ops).probs256()
    sim = AerSimulator(method="density_matrix", noise_model=nm, seed_simulator=1000 + d)
    t1 = time.time()
    counts = sim.run(qc5, shots=SHOTS).result().get_counts()
    Pc = np.zeros(256)
    for k, v in counts.items():
        cbbits, cabits = k.split(" ") if " " in k else (k[:4], k[4:])
        Pc[int(cabits, 2) | (int(cbbits, 2) << 4)] += v
    Pe = Pc / Pc.sum()
    rng = np.random.default_rng(5)
    null = [W.tvd(rng.multinomial(SHOTS, P_own) / SHOTS, P_own) for _ in range(200)]
    Qown = W.D.records_to_uv(P_own, 4, 4, strict=True, tol=1e-9)
    Qaer = W.D.records_to_uv(Pe, 4, 4, strict=True, tol=1e-9)
    P = W.D.ideal_joint(d, 4, 4)
    pc = {}
    for N in (512, 768, 1024, 2048):
        eo = W.D.evaluate(Qown, d, 4, 4, N, trials=2000, rng=np.random.default_rng(N))
        ea = W.D.evaluate(Qaer, d, 4, 4, N, trials=2000, rng=np.random.default_rng(N))
        pc[N] = dict(p_cert_dmsim=eo["p_cert"], p_cert_aer=ea["p_cert"], diff=ea["p_cert"] - eo["p_cert"])
    res[f"d{d}"] = dict(tvd_aer_vs_dmsim=W.tvd(Pe, P_own), null_tvd_mean=float(np.mean(null)), null_tvd_q95=float(np.quantile(null, 0.95)),
                        eta_dmsim=W.fit_eta_uniform(Qown, P), eta_aer=W.fit_eta_uniform(Qaer, P), p_cert=pc,
                        aer_seconds=time.time() - t1)
    print(d, res[f"d{d}"], flush=True)
res["sec"] = time.time() - t0
W.dumpj(res, os.path.join(W.HERE, "out", "s8_aer_check.json"))
