"""ck_v1_aer.py -- checker's own qiskit-aer cross-check of the heterogeneous model (out/ck_v1_aer.json).

Construction differs from the producer's v1_aer.py: explicit Kraus instructions for every noise event of the ASAP
schedule (own scheduler, the same timing rules as ck_lib.Sim), and the asymmetric readout through Aer's NATIVE
ReadoutError (per qubit assignment matrix), relying on Aer's semantics that the recorded bit is flipped while the
state collapses to the true outcome and that if_test conditions on the recorded bit.
Device: the producer's extreme heterogeneous device of v1_aer.json (for direct comparison) + law-level re-computation
of the producer's negative-control numbers (TVD / expected LLR to the wrong placements, eta* of d5).
Usage: OMP_NUM_THREADS=2 python -I -B ck_v1_aer.py [shots]
"""
import math
import os
import sys
import time

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402

import ck_lib as K  # noqa: E402

DEV = K.Dev([120e-6, 60e-6, 300e-6, 40e-6, 200e-6], [100e-6, 50e-6, 150e-6, 30e-6, 250e-6],
            [5e-4, 1e-3, 2e-4, 3e-3, 1e-4], [0.01, 0.02, 0.03, 0.04, 0.05], [0.05, 0.08, 0.02, 0.1, 0.03],
            {(0, 1): 4e-3, (1, 2): 1e-3, (1, 3): 1.5e-2, (3, 4): 6e-3})


def wrong_perm(d):
    p = [1, 2, 3, 4, 0]
    e = [d.e2[x] for x in K.EDGES][::-1]
    return K.Dev([d.T1[i] for i in p], [d.T2[i] for i in p], [d.e1[i] for i in p], d.e01, d.e10,
                 {x: e[i] for i, x in enumerate(K.EDGES)})


def wrong_asym(d):
    return K.Dev(d.T1, d.T2, d.e1, d.e10, d.e01, d.e2)


def kraus_relax(t, T1, T2):
    g = 1 - math.exp(-t / T1)
    lam = 1 - math.exp(-t / T2) ** 2 / (1 - g) if g < 1 else 1.0   # pure dephasing so that coherence = exp(-t/T2)
    # amplitude damping then phase damping
    A0 = np.array([[1, 0], [0, math.sqrt(1 - g)]], complex)
    A1 = np.array([[0, math.sqrt(g)], [0, 0]], complex)
    # coherence after AD: sqrt(1-g); need total exp(-t/T2) -> PD factor f = exp(-t/T2)/sqrt(1-g)
    f = math.exp(-t / T2) / math.sqrt(1 - g)
    P0 = np.array([[1, 0], [0, f]], complex)
    P1 = np.array([[0, 0], [0, math.sqrt(max(0.0, 1 - f * f))]], complex)
    return [P @ A for P in (P0, P1) for A in (A0, A1)]


def kraus_dep1(p):
    return [math.sqrt(1 - p) * K._PI] + [math.sqrt(p / 3) * M for M in (K._PX, K._PY, K._PZ)]


def kraus_dep2(p):
    Ps = (K._PI, K._PX, K._PY, K._PZ)
    out = []
    for i, A in enumerate(Ps):
        for j, B in enumerate(Ps):
            w = (1 - p) if (i == 0 and j == 0) else p / 15
            out.append(math.sqrt(w) * np.kron(A, B))
    return out


def aer_circuit(ops, d):
    from qiskit import ClassicalRegister, QuantumCircuit, QuantumRegister
    from qiskit.quantum_info import Kraus
    qr = QuantumRegister(5, "q")
    ca = ClassicalRegister(4, "ca")
    cb = ClassicalRegister(4, "cb")
    qc = QuantumCircuit(qr, ca, cb)
    t = [0.0] * 5
    bt = {}
    clb = lambda reg, i: (ca if reg == "ca" else cb)[i]  # noqa: E731

    def relax(q, dt):
        if dt > 1e-15:
            qc.append(Kraus(kraus_relax(dt, d.T1[q], d.T2[q])), [qr[q]])

    def g1(o, target):
        q = o[1]
        if o[0] == "rz":
            target.rz(o[2], qr[q])
            return 0.0
        (target.x if o[0] == "x" else target.sx)(qr[q])
        target.append(Kraus(kraus_dep1(1.5 * d.e1[q])), [qr[q]])
        target.append(Kraus(kraus_relax(d.t1q, d.T1[q], d.T2[q])), [qr[q]])
        return d.t1q

    for o in ops:
        k = o[0]
        if k in ("rz", "sx", "x"):
            t[o[1]] += g1(o, qc)
        elif k == "cz":
            a, b = o[1], o[2]
            t0 = max(t[a], t[b])
            relax(a, t0 - t[a])
            relax(b, t0 - t[b])
            qc.cz(qr[a], qr[b])
            e = d.e2[tuple(sorted((a, b)))]
            qc.append(Kraus(kraus_dep2(1.25 * e)), [qr[a], qr[b]])
            relax(a, d.t2q)
            relax(b, d.t2q)
            t[a] = t[b] = t0 + d.t2q
        elif k == "measure":
            q = o[1]
            qc.measure(qr[q], clb(*o[2]))
            t[q] += d.tm
            bt[o[2]] = t[q]
        elif k == "if":
            body = o[2]
            q = body[0][1]
            fresh = abs(bt[o[1]] - t[q]) < 1e-15
            t0 = max(t[q], bt[o[1]] + d.tff) if fresh else t[q]
            relax(q, t0 - t[q])
            dur = sum(d.t1q for g in body if g[0] != "rz")
            with qc.if_test((clb(*o[1]), 1)) as else_:
                for g in body:
                    g1(g, qc)
            if dur > 0:
                with else_:
                    qc.append(Kraus(kraus_relax(dur, d.T1[q], d.T2[q])), [qr[q]])
            t[q] = t0 + dur
    return qc


def run_aer(ops, d, shots, seed):
    from qiskit_aer import AerSimulator
    from qiskit_aer.noise import NoiseModel, ReadoutError
    nm = NoiseModel()
    for q in range(5):
        nm.add_readout_error(ReadoutError([[1 - d.e01[q], d.e01[q]], [d.e10[q], 1 - d.e10[q]]]), [q])
    sim = AerSimulator(method="density_matrix", noise_model=nm, seed_simulator=seed, max_parallel_threads=1,
                       shot_branching_enable=False)   # branching + ReadoutError gave a wrong law (TVD 0.92 on CALT)
    qc = aer_circuit(ops, d)
    res = sim.run(qc, shots=shots).result()
    cnt = np.zeros(256)
    for key, n in res.get_counts().items():
        parts = key.split()
        bstr, astr = parts[0], parts[1]          # registers printed last-created first: "cb ca"
        cnt[16 * int(astr, 2) + int(bstr, 2)] += n
    return cnt


def tvd(a, b):
    return 0.5 * float(np.abs(np.asarray(a) - np.asarray(b)).sum())


def kl(P, W):
    m = P > 0
    return float((P[m] * (np.log(P[m]) - np.log(np.maximum(W[m], 1e-300)))).sum())


def main():
    shots = int(sys.argv[1]) if len(sys.argv) > 1 else 200000
    C = K.circuits()
    rng = np.random.default_rng(K.seed_of("v1aer"))
    out = dict(device=DEV.to_dict(), shots=shots, rows={})
    for nm, seed in (("CALT", 11), ("KF", 22), ("d5", 33)):
        t0 = time.time()
        P = K.law(C[nm], DEV)
        Pw1 = K.law(C[nm], wrong_perm(DEV))
        Pw2 = K.law(C[nm], wrong_asym(DEV))
        row = dict(tvd_law_vs_wrong_perm=tvd(P, Pw1), tvd_law_vs_wrong_asym=tvd(P, Pw2),
                   expected_llr_if_correct_perm=shots * kl(P, Pw1), expected_llr_if_correct_asym=shots * kl(P, Pw2))
        if nm == "d5":
            row["eta_star_law"] = K.eta_star(P, 5)
        try:
            cnt = run_aer(C[nm], DEV, shots, seed)
            emp = cnt / cnt.sum()
            null = np.array([tvd(rng.multinomial(shots, P) / shots, P) for _ in range(200)])
            tv = tvd(emp, P)
            m = cnt > 0
            row.update(tvd_aer_vs_law=tv, null_q99=float(np.quantile(null, 0.99)), p_value=float((null >= tv).mean()),
                       llr_correct_vs_wrong_perm=float((cnt[m] * (np.log(P[m]) - np.log(Pw1[m]))).sum()),
                       llr_correct_vs_wrong_asym=float((cnt[m] * (np.log(P[m]) - np.log(Pw2[m]))).sum()))
            if nm == "d5":
                row["eta_hat_aer"] = K.eta_star(emp, 5)
        except Exception as ex:  # noqa: BLE001
            row["aer_error"] = repr(ex)
        row["sec"] = time.time() - t0
        out["rows"][nm] = row
        print(nm, row, flush=True)
        K.dumpj(out, os.path.join(HERE, "out", "ck_v1_aer.json"))
    out["pass"] = all(r.get("p_value", 0) > 0.01 and r.get("llr_correct_vs_wrong_asym", 0) > 10 for r in out["rows"].values())
    K.dumpj(out, os.path.join(HERE, "out", "ck_v1_aer.json"))
    print("pass", out["pass"])


if __name__ == "__main__":
    main()
