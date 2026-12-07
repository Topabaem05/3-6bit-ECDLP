# sim_ideal.py — independent reconstruction (own code) of the circuit described in
# arXiv:2507.10592 (5-bit, ORDER=32, P_IDX=1, Q_IDX=23) and qubits.work experiment76 (6-bit,
# ORDER=64, P_IDX=11, Q_IDX=14). The downloaded code is NOT executed; this file re-implements the
# published structure (H on a,b; controlled "+const mod M" on p for const = IDX*2^i mod M; QFT(do_swaps=False)
# on a and b; measure a -> c[0:n], b -> c[n:2n]) and then applies the published parsing
#   a_val = int(key[n:][::-1], 2), b_val = int(key[:n][::-1], 2)
# to the exact noiseless output distribution.
# Usage: python -I sim_ideal.py OUT_JSON
import sys, json, itertools
import numpy as np
from qiskit import QuantumCircuit, QuantumRegister
from qiskit.circuit.library import UnitaryGate
from qiskit.quantum_info import Statevector

try:
    from qiskit.circuit.library import QFT  # deprecated in 2.x but present
    def qft_noswap(n):
        return QFT(n, do_swaps=False).to_gate()
except Exception:  # pragma: no cover
    QFT = None


def qft_noswap_manual(n):
    """QFT without final swaps, built with the same recursion as qiskit's QFT (inverse=False)."""
    qc = QuantumCircuit(n)
    for j in reversed(range(n)):
        qc.h(j)
        for k in reversed(range(j)):
            qc.cp(np.pi / 2 ** (j - k), j, k)
    return qc.to_gate(label="qft_ns")


def add_const_gate(c, M):
    n = int(np.log2(M))
    mat = np.zeros((M, M))
    for x in range(M):
        mat[(x + c) % M, x] = 1
    return UnitaryGate(mat, label=f"+{c}")


def build(n, P_IDX, Q_IDX, qft_builder):
    M = 2 ** n
    a = QuantumRegister(n, "a"); b = QuantumRegister(n, "b"); p = QuantumRegister(n, "p")
    qc = QuantumCircuit(a, b, p)
    qc.h(a); qc.h(b)
    for i in range(n):
        c = (P_IDX * (1 << i)) % M
        if c:
            qc.append(add_const_gate(c, M).control(), [a[i], *p])
    for i in range(n):
        c = (Q_IDX * (1 << i)) % M
        if c:
            qc.append(add_const_gate(c, M).control(), [b[i], *p])
    qc.append(qft_builder(n), list(a))
    qc.append(qft_builder(n), list(b))
    return qc


def law_in_published_coordinates(n, P_IDX, Q_IDX, qft_builder):
    """Exact probability of each (a_val, b_val) after the published parsing."""
    M = 2 ** n
    qc = build(n, P_IDX, Q_IDX, qft_builder)
    sv = Statevector.from_instruction(qc)
    probs = sv.probabilities(qargs=list(range(2 * n)))  # index = sum_q bit_q 2^q over qubits 0..2n-1
    # clbit i <- qubit i (a[i] -> c[i], b[i] -> c[n+i]); get_counts key = c[2n-1] ... c[0]
    P = np.zeros((M, M))
    for idx, pr in enumerate(probs):
        if pr < 1e-15:
            continue
        key = format(idx, f"0{2*n}b")  # leftmost = highest clbit, as in qiskit counts keys
        a_val = int(key[n:][::-1], 2)
        b_val = int(key[:n][::-1], 2)
        P[a_val, b_val] += pr
    return P


def main(out):
    res = {}
    for label, n, P_IDX, Q_IDX in [("5bit", 5, 1, 23), ("6bit", 6, 11, 14)]:
        M = 2 ** n
        builders = [("qiskit_QFT_do_swaps_False", qft_noswap)] if QFT is not None else []
        builders.append(("manual_QFT_noswap", qft_noswap_manual))
        laws = {}
        for bname, bld in builders:
            laws[bname] = law_in_published_coordinates(n, P_IDX, Q_IDX, bld)
        names = list(laws)
        P = laws[names[0]]
        maxdiff = max(float(np.abs(laws[x] - P).max()) for x in names)
        support = [(int(u), int(v)) for u, v in zip(*np.nonzero(P > 1e-12))]
        # which line v = s*u (mod M) is the support?
        Pinv = pow(P_IDX, -1, M)
        s_dl = (Q_IDX * Pinv) % M
        lines = [s for s in range(M) if all(v == (s * u) % M for u, v in support)]
        # published decode k = -a * b^{-1} on cells with odd b
        dec = {}
        for (u, v) in support:
            if v % 2 == 1:
                k = (-u * pow(v, -1, M)) % M
                dec[k] = dec.get(k, 0.0) + float(P[u, v])
        res[label] = {
            "n": n, "M": M, "P_IDX": P_IDX, "Q_IDX": Q_IDX,
            "discrete_log_of_Q_IDX_wrt_P_IDX": s_dl,
            "builders": names, "max_abs_diff_between_builders": maxdiff,
            "support_size": len(support), "support_prob_each": sorted(set(round(float(P[u, v]), 12) for u, v in support)),
            "support_is_line_v_eq_s_u_for_s": lines,
            "total_prob_on_odd_b": float(P[:, 1::2].sum()),
            "published_decode_distribution_on_odd_b": {str(k): v for k, v in sorted(dec.items())},
            "support_cells": support,
        }
        print(label, {k: res[label][k] for k in res[label] if k != "support_cells"})
    json.dump(res, open(out, "w"), indent=1)


if __name__ == "__main__":
    main(sys.argv[1])
