#!/usr/bin/env python3
"""V4 (independent code path; no r3lib): p=7 controlled translation oracles.

  * own EC/labels, own *unidirectional* transformation-based synthesis (Miller-Maslov-Dueck basic algorithm,
    written from scratch; identity completion only, no completion search) -> MCT gate list;
  * controlled oracle = every gate gets the control wire (qubit 4);
  * lowered with qiskit transpile (opt 3, basis cz/rz/sx/x, qubits_initially_zero=False) for all-to-all and for the
    package T-subgraph ($2-$3-$4, $3-$16-$23 relabelled 0..4);
  * verification with qiskit.quantum_info.Operator.from_circuit (uses the transpiler layout) compared to the
    permutation matrix up to ONE global phase (different verifier from the researcher's Aer statevector check);
  * pitfall check: the same circuits lowered with the qiskit default qubits_initially_zero=True.

usage: python -I v4_independent_p7_oracles.py -> verification/out/v4_p7.json
"""
import json
import os

import numpy as np
from qiskit import QuantumCircuit, transpile
from qiskit.circuit.library import MCXGate
from qiskit.quantum_info import Operator
from qiskit.transpiler import CouplingMap

HERE = os.path.dirname(os.path.abspath(__file__))
os.makedirs(os.path.join(HERE, "out"), exist_ok=True)
P, A, B = 7, 2, 6


def add(p1, p2):
    if p1 is None:
        return p2
    if p2 is None:
        return p1
    if p1[0] == p2[0] and (p1[1] + p2[1]) % P == 0:
        return None
    if p1 == p2:
        s = (3 * p1[0] ** 2 + A) * pow(2 * p1[1], P - 2, P) % P
    else:
        s = (p2[1] - p1[1]) * pow((p2[0] - p1[0]) % P, P - 2, P) % P
    x = (s * s - p1[0] - p2[0]) % P
    return (x, (s * (p1[0] - x) - p1[1]) % P)


def mul(k, pt):
    acc = None
    for _ in range(k):
        acc = add(acc, pt)
    return acc


pts = sorted((x, y) for x in range(P) for y in range(P) if (y * y - x ** 3 - A * x - B) % P == 0)
LAB = {None: 0, **{pt: i + 1 for i, pt in enumerate(pts)}}
INV = {v: k for k, v in LAB.items()}
n = 4
G, Q = (1, 3), (3, 2)
consts = [("[8]G", mul(8, G)), ("[4]G", mul(4, G)), ("[2]G", mul(2, G)), ("[1]G", G),
          ("[8]Q", mul(8, Q)), ("[4]Q", mul(4, Q)), ("[2]Q", mul(2, Q)), ("[1]Q", Q)]


def table(C):
    f = list(range(16))
    for l in range(11):
        f[l] = LAB[add(INV[l], C)]
    return f


def mmd_basic(f):
    """Basic (output-side) MMD: returns gates (controls tuple, target) in circuit order."""
    f = list(f)
    gates_rev = []

    def apply(g, vals):
        ctr, t = g
        return [v ^ (1 << t) if all(v >> c & 1 for c in ctr) else v for v in vals]

    for i in range(16):
        if f[i] == i:
            continue
        cur = f[i]
        seq = []
        for t in range(n):  # bits that i has and cur lacks: controls = ones of cur
            if (i >> t & 1) and not (cur >> t & 1):
                g = (tuple(c for c in range(n) if cur >> c & 1), t)
                seq.append(g)
                cur ^= 1 << t
        for t in range(n):  # bits that cur has and i lacks: controls = ones of i
            if (cur >> t & 1) and not (i >> t & 1):
                g = (tuple(c for c in range(n) if i >> c & 1), t)
                seq.append(g)
                cur ^= 1 << t
        for g in seq:
            f = apply(g, f)
            gates_rev.append(g)
        assert f[i] == i
    assert f == list(range(16))
    return list(reversed(gates_rev))  # f = g_K^-1 ... ; MCT gates are self-inverse


def sim(gates, x):
    for ctr, t in gates:
        if all(x >> c & 1 for c in ctr):
            x ^= 1 << t
    return x


def controlled_circuit(gates):
    qc = QuantumCircuit(5)
    for ctr, t in gates:
        cs = list(ctr) + [4]
        qc.append(MCXGate(len(cs)), cs + [t])
    return qc


def perm_matrix(f):
    U = np.zeros((32, 32))
    for x in range(32):
        y = (x & 16) | f[x & 15] if x & 16 else x
        U[y, x] = 1
    return U


def equal_up_to_global_phase(U, V):
    idx = np.unravel_index(np.argmax(abs(V)), V.shape)
    ph = U[idx] / V[idx]
    return bool(abs(abs(ph) - 1) < 1e-8 and np.allclose(U, ph * V, atol=1e-7))


T5 = CouplingMap([[0, 1], [1, 0], [1, 2], [2, 1], [1, 3], [3, 1], [3, 4], [4, 3]])
rows = []
tot = {"a2a": 0, "T5": 0}
for name, C in consts:
    f = table(C)
    g = mmd_basic(f)
    assert all(sim(g, x) == f[x] for x in range(16))
    qc = controlled_circuit(g)
    V = perm_matrix(f)
    row = {"stage": name, "label_C": LAB[C], "mct_gates": len(g)}
    for tag, cm in (("a2a", None), ("T5", T5)):
        best = None
        for seed in (1, 2, 3):
            tq = transpile(qc, basis_gates=["cz", "rz", "sx", "x"], coupling_map=cm, optimization_level=3,
                           seed_transpiler=seed, qubits_initially_zero=False)
            cz = tq.count_ops().get("cz", 0)
            if best is None or cz < best[0]:
                best = (cz, tq)
        cz, tq = best
        ok = equal_up_to_global_phase(Operator.from_circuit(tq).data, V)
        row[tag] = {"cz": int(cz), "depth2q": int(tq.depth(lambda i: i.operation.num_qubits == 2)), "operator_equal": ok}
        tot[tag] += cz
    tz = transpile(qc, basis_gates=["cz", "rz", "sx", "x"], optimization_level=3, seed_transpiler=1)  # default True
    row["default_qubits_initially_zero_True_operator_equal"] = equal_up_to_global_phase(Operator.from_circuit(tz).data, V)
    row["default_True_cz"] = int(tz.count_ops().get("cz", 0))
    rows.append(row)
    print(row, flush=True)
out = {"stages": rows, "totals_cz": tot, "all_operator_equal": all(r["a2a"]["operator_equal"] and r["T5"]["operator_equal"] for r in rows),
       "pitfall_stages_wrong_with_default_True": [r["stage"] for r in rows if not r["default_qubits_initially_zero_True_operator_equal"]]}
print(json.dumps({k: out[k] for k in ("totals_cz", "all_operator_equal", "pitfall_stages_wrong_with_default_True")}))
json.dump(out, open(os.path.join(HERE, "out", "v4_p7.json"), "w"), indent=1)
