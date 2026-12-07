"""v1_aer.py -- independent (not dmsim, not HBranchDM) re-simulation of a strongly HETEROGENEOUS device with qiskit-aer.

Purpose: check that hlib.HBranchDM puts every per-qubit / per-edge parameter and the asymmetric readout on the right
qubit, gate and record bit.  One fixed extreme device (below; every qubit / edge different, control readout
P(1|0) = 2 %, P(0|1) = 8 %).  Circuits: target key 5 (all four edges), KF (control edges only), CALT (readout only).
Aer construction (own code): the ASAP event list of w8_hdirect/w8lib.schedule (W8's implementation of the SPEC
section 6 semantics, timings homogeneous), explicit noise instructions per event with the PER-QUBIT / PER-EDGE values
(qiskit-aer depolarizing_error 2 e1 / 4/3 e2, thermal_relaxation_error(T1_q, T2_q, dt)); asymmetric readout with one
noiseless ancilla: reset(anc); X with prob min(e01, e10) on anc; a 2-qubit Kraus channel on (q, anc) that flips anc
with prob x when q is in the state with the larger error (x = |e10 - e01| / (1 - 2 min)); CX(anc -> q); measure q;
CX(anc -> q).  Record = true outcome XOR flip, post-measurement state = true outcome, feed-forward on the record.
No NoiseModel, no ReadoutError.  AerSimulator(method='density_matrix', shot branching).
Comparison: TVD(Aer counts, HBranchDM law) against the multinomial null at the same N (300 draws), and the TVD to two
WRONG-placement laws (negative controls: qubit parameters permuted; readout asymmetry reversed), which must be far
outside the null.
Run: OMP_NUM_THREADS=2 python -I -B v1_aer.py [shots] [budget_s per circuit]
"""
import os
import sys
import time

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402

import hlib as H  # noqa: E402

DEV = H.HNoise(T1=[120e-6, 60e-6, 300e-6, 40e-6, 200e-6], T2=[100e-6, 50e-6, 150e-6, 30e-6, 250e-6],
               e1=[5e-4, 1e-3, 2e-4, 3e-3, 1e-4], e01=[0.01, 0.02, 0.03, 0.04, 0.05], e10=[0.05, 0.08, 0.02, 0.1, 0.03],
               e2={(0, 1): 4e-3, (1, 2): 1e-3, (1, 3): 1.5e-2, (3, 4): 6e-3})


def wrong_perm(nz):
    """negative control 1: per-qubit parameters of local qubits rotated (0->1->2->3->4->0), edges reversed in order."""
    p = [1, 2, 3, 4, 0]
    e = list(nz.e2.values())[::-1]
    return H.HNoise(T1=[nz.T1[i] for i in p], T2=[nz.T2[i] for i in p], e1=[nz.e1[i] for i in p],
                    e01=list(nz.e01), e10=list(nz.e10), e2={k: e[i] for i, k in enumerate(nz.e2)})


def wrong_asym(nz):
    """negative control 2: readout asymmetry reversed (P(1|0) <-> P(0|1))."""
    return H.HNoise(T1=list(nz.T1), T2=list(nz.T2), e1=list(nz.e1), e01=list(nz.e10), e10=list(nz.e01), e2=dict(nz.e2))


def aer_circuit(ops, nz):
    from qiskit import ClassicalRegister, QuantumCircuit, QuantumRegister
    from qiskit_aer.noise import depolarizing_error, kraus_error, pauli_error, thermal_relaxation_error
    qr = QuantumRegister(6, "q")
    rec = ClassicalRegister(8, "rec")
    qc = QuantumCircuit(qr, rec)
    prm = dict(t1q=nz.t1q, t2q=nz.t2q, t_meas=nz.t_meas, t_ff=nz.t_ff)
    ev, dur = H.L8.schedule(ops, prm)
    dep1 = [depolarizing_error(2.0 * nz.e1[q], 1) for q in range(5)]
    dep2 = {e: depolarizing_error(4.0 / 3.0 * v, 2) for e, v in nz.e2.items()}
    cache = {}

    def rl(q, dt):
        k = (q, round(dt * 1e14))
        if k not in cache:
            cache[k] = thermal_relaxation_error(nz.T1[q], nz.T2[q], dt)
        return cache[k]

    def readout_ops(q):
        e01, e10 = nz.e01[q], nz.e10[q]
        lo = min(e01, e10)
        x = abs(e10 - e01) / (1 - 2 * lo)
        hi_state = 1 if e10 >= e01 else 0
        coin = pauli_error([("X", lo), ("I", 1 - lo)])
        # Kraus on (q, anc), qiskit little-endian: index = q + 2 anc
        K0 = np.eye(4, dtype=complex)
        K1 = np.zeros((4, 4), dtype=complex)
        for anc in (0, 1):
            K0[hi_state + 2 * anc, hi_state + 2 * anc] = np.sqrt(1 - x)
            K1[hi_state + 2 * (1 - anc), hi_state + 2 * anc] = np.sqrt(x)
        return coin, kraus_error([K0, K1])

    ro = {q: readout_ops(q) for q in range(5)}

    def g(o):
        if o[0] == "rz":
            qc.rz(o[2], o[1])
        elif o[0] == "sx":
            qc.sx(o[1])
        else:
            qc.x(o[1])

    for e in ev:
        k = e[0]
        if k == "g1":
            g(e[1])
            if e[1][0] != "rz":
                qc.append(dep1[e[1][1]], [e[1][1]])
                qc.append(rl(e[1][1], prm["t1q"]), [e[1][1]])
        elif k == "cz":
            a, b = e[1], e[2]
            qc.cz(a, b)
            qc.append(dep2[tuple(sorted((a, b)))], [a, b])
            qc.append(rl(a, prm["t2q"]), [a])
            qc.append(rl(b, prm["t2q"]), [b])
        elif k in ("idle", "relax"):
            qc.append(rl(e[1], e[2]), [e[1]])
        elif k == "meas":
            q, b = e[1], e[2]
            coin, kr = ro[q]
            qc.reset(5)
            qc.append(coin, [5])
            qc.append(kr, [q, 5])
            qc.cx(5, q)
            qc.measure(q, rec[b])
            qc.cx(5, q)
        elif k == "if":
            with qc.if_test((rec[e[1]], 1)):
                for gg in e[2]:
                    g(gg)
                    if gg[0] != "rz":
                        qc.append(dep1[gg[1]], [gg[1]])
        else:
            raise ValueError(e)
    return qc


def aer_counts(ops, nz, shots, seed):
    from qiskit_aer import AerSimulator
    qc = aer_circuit(ops, nz)
    sim = AerSimulator(method="density_matrix", shot_branching_enable=True, shot_branching_sampling_enable=True,
                       seed_simulator=seed, max_parallel_threads=2)
    res = sim.run(qc, shots=shots).result()
    cnt = np.zeros(256, np.int64)
    for s, n in res.get_counts().items():
        r = int(s.replace(" ", ""), 2)            # record r = ca bits 0..3 | cb bits 4..7
        cnt[16 * (r & 15) + (r >> 4)] += n
    return cnt


def aer_counts_budget(ops, nz, shots, seed, budget_s, chunk=10000):
    """Aer counts in chunks of `chunk` shots (seeds spaced 1e7 apart) until `shots` or the time budget is reached."""
    t0 = time.time()
    cnt = np.zeros(256, np.int64)
    k = 0
    while cnt.sum() < shots and (k == 0 or time.time() - t0 < budget_s):
        cnt += aer_counts(ops, nz, min(chunk, shots - int(cnt.sum())), seed + k * 10_000_000)
        k += 1
    return cnt


def llr(cnt, P, W):
    """total log-likelihood ratio (nats) of the counts for law P against law W; > 0 favours P."""
    m = cnt > 0
    return float((cnt[m] * (np.log(np.maximum(P[m], 1e-300)) - np.log(np.maximum(W[m], 1e-300)))).sum())


def kl(P, W):
    m = P > 0
    return float((P[m] * (np.log(P[m]) - np.log(np.maximum(W[m], 1e-300)))).sum())


def main():
    shots = int(sys.argv[1]) if len(sys.argv) > 1 else 200000
    budget = float(sys.argv[2]) if len(sys.argv) > 2 else 240.0
    C = H.circuits()
    out = dict(device=DEV.as_dict(), shots=shots, rows={})
    rng = np.random.default_rng(12345)
    for nm, seed in (("CALT", 10_000_000), ("KF", 30_000_000), ("d5", 50_000_000)):
        t0 = time.time()
        P = H.h_law(C[nm], DEV)[0]
        Pw1 = H.h_law(C[nm], wrong_perm(DEV))[0]
        Pw2 = H.h_law(C[nm], wrong_asym(DEV))[0]
        cnt = aer_counts_budget(C[nm], DEV, shots, seed, budget)
        n = int(cnt.sum())
        emp = cnt / n
        tv = H.L8.tvd(emp, P)
        null = np.array([H.L8.tvd(rng.multinomial(n, P) / n, P) for _ in range(300)])
        null_llr = [llr(rng.multinomial(n, P), P, Pw1) for _ in range(100)]
        row = dict(tvd_aer_vs_hbranch=tv, null_mean=float(null.mean()), null_q99=float(np.quantile(null, 0.99)),
                   p_value=float((null >= tv).mean()), tvd_aer_vs_wrong_perm=H.L8.tvd(emp, Pw1),
                   tvd_aer_vs_wrong_asym=H.L8.tvd(emp, Pw2), tvd_law_vs_wrong_perm=H.L8.tvd(P, Pw1),
                   tvd_law_vs_wrong_asym=H.L8.tvd(P, Pw2), shots=n,
                   llr_correct_vs_wrong_perm=llr(cnt, P, Pw1), llr_correct_vs_wrong_asym=llr(cnt, P, Pw2),
                   expected_llr_if_correct_perm=n * kl(P, Pw1), expected_llr_if_wrong_perm=-n * kl(Pw1, P),
                   null_llr_perm_q01=float(np.quantile(null_llr, 0.01)),
                   expected_llr_if_correct_asym=n * kl(P, Pw2), expected_llr_if_wrong_asym=-n * kl(Pw2, P),
                   sec=time.time() - t0)
        if nm.startswith("d"):
            row["eta_star_law"] = H.eta_star(P, 5)[0]
            row["eta_hat_aer"] = H.eta_star(emp, 5)[0]
            row["eta_star_wrong_perm"] = H.eta_star(Pw1, 5)[0]
            row["eta_star_wrong_asym"] = H.eta_star(Pw2, 5)[0]
        out["rows"][nm] = row
        print(nm, {k: (round(v, 5) if isinstance(v, float) else v) for k, v in row.items()}, flush=True)
    rows = out["rows"].values()
    # pass: Aer agrees with HBranchDM (TVD inside the multinomial null) AND the data reject both wrong placements
    # (log-likelihood ratio for the correct law above the 1 % quantile of its own null and > 10 nats)
    out["pass"] = bool(all(r["tvd_aer_vs_hbranch"] <= r["null_q99"] for r in rows) and
                       all(r["llr_correct_vs_wrong_perm"] > max(10.0, r["null_llr_perm_q01"]) and
                           r["llr_correct_vs_wrong_asym"] > 10.0 for r in rows))
    H.dumpj(out, os.path.join(H.OUT, "v1_aer.json"))
    print("pass", out["pass"])


if __name__ == "__main__":
    main()
