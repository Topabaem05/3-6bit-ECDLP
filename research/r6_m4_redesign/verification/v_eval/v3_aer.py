"""v3_aer.py -- MILESTONE G path: qiskit-aer (NOT dmsim) re-simulation of exported OpenQASM 3 files.

Each job: qiskit.qasm3.loads(file) -> vlib.load_qasm (own walker) -> vlib.aer_circuit: 5-qubit circuit with
if_else feed-forward and EXPLICIT qiskit-aer noise instructions (depolarizing_error, thermal_relaxation_error) at the
places given by the V-eval ASAP schedule (gate noise, gate-duration relaxation, idle relaxation, feed-forward latency),
readout (assignment) error through qiskit_aer NoiseModel (the conditional reset acts on the recorded bit; checked).
Setting: K-median (SPEC section 6, assumptions).

Jobs (argv): P:T01..P:T10 (W5 primary_m44 final files), K:K01/K:K02 (W5 KAT files),
             LM:<d> (L-merged T5 (4,4), v0 export), LD:<d> (W4 L-direct_T5_m44_d<d>.qasm),
             SV:<Tid>:<chunk> (statevector-trajectory method, 700,000 shots, for direct chunked P(cert)).
             SVLD:<d>:<chunk> (statevector-trajectory method on the W4 L-direct file, 700,000 shots).
             A suffix '#n' (e.g. LD:4#2) re-runs the same circuit with a different seed.
Output: out/aer/<job>.npz (p256 counts, shots, seconds, method, seed, file sha256)
Run: /Users/topamini/code/양자연구/.venv/bin/python -I v3_aer.py [--shots S] JOB [JOB ...]
"""
import hashlib
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import vlib as V  # noqa: E402

R6 = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
args = sys.argv[1:]
SHOTS = 120_000
if args and args[0] == "--shots":
    SHOTS = int(args[1])
    args = args[2:]
THREADS = int(os.environ.get("VEVAL_THREADS", "10"))


def path_of(job):
    job = job.split("#")[0]  # 'JOB#n' = same circuit, different seed (replicate run)
    kind, rest = job.split(":", 1)
    if kind == "P":
        return os.path.join(R6, "w5_campaign/qasm/primary_m44", rest + ".qasm"), "density_matrix"
    if kind == "K":
        return os.path.join(R6, "w5_campaign/qasm/primary_m44", rest + ".qasm"), "density_matrix"
    if kind == "LM":
        return os.path.join(HERE, "circuits", f"L-merged_T5_m44_d{rest}.qasm"), "density_matrix"
    if kind == "LD":
        return os.path.join(R6, "w4_eval/circuits/qasm3", f"L-direct_T5_m44_d{rest}.qasm"), "density_matrix"
    if kind == "SVLD":
        dd, _ = rest.split(":")
        return os.path.join(R6, "w4_eval/circuits/qasm3", f"L-direct_T5_m44_d{dd}.qasm"), "statevector"
    if kind == "SV":
        tid, _ = rest.split(":")
        return os.path.join(R6, "w5_campaign/qasm/primary_m44", tid + ".qasm"), "statevector"
    raise ValueError(job)


from qiskit_aer import AerSimulator  # noqa: E402

prm = V.SETTINGS["K-median"]
for job in args:
    out = os.path.join(HERE, "out", "aer", job.replace(":", "_").replace("#", "_r") + ".npz")
    if os.path.exists(out):
        print("skip", job, flush=True)
        continue
    path, method = path_of(job)
    sha = hashlib.sha256(open(path, "rb").read()).hexdigest()
    ops, phys, _ = V.load_qasm(path)
    qa, dur = V.aer_circuit(ops, prm)
    shots = 700_000 if method == "statevector" else SHOTS
    seed = int(hashlib.sha256(job.encode()).hexdigest()[:8], 16)
    sim = AerSimulator(method=method, noise_model=V.aer_noise_model(prm), seed_simulator=seed,
                       max_parallel_threads=THREADS)
    t0 = time.time()
    if method == "statevector":
        # memory=True keeps the per-shot order so that disjoint consecutive chunks are independent tables
        res = sim.run(qa, shots=shots, memory=True).result()
        mem = res.get_memory()
        recs = np.array([int(m.replace(" ", ""), 2) for m in mem], dtype=np.uint8)
        p = np.bincount(recs, minlength=256).astype(float)
        np.savez(out, p256=p, recs=recs, shots=shots, seconds=time.time() - t0, method=method, seed=seed,
                 src=path, sha256=sha, duration_s=dur, phys=np.array(phys))
    else:
        res = sim.run(qa, shots=shots).result()
        p = V.counts_to_p256(res.get_counts())
        np.savez(out, p256=p, shots=shots, seconds=time.time() - t0, method=method, seed=seed, src=path, sha256=sha,
                 duration_s=dur, phys=np.array(phys))
    print(job, method, shots, f"{time.time() - t0:.0f}s", flush=True)
