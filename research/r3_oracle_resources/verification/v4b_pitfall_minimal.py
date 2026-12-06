#!/usr/bin/env python3
"""V4b: minimal, self-contained reproduction of the qiskit `qubits_initially_zero` pitfall (independent of r3lib):
an MCX whose idle wires have not been touched yet is lowered with the default qubits_initially_zero=True and with
False; the lowered circuits are compared with Operator.from_circuit (exact unitary, all inputs).
usage: python -I v4b_pitfall_minimal.py -> verification/out/v4b_pitfall.json"""
import json, os
import numpy as np
from qiskit import QuantumCircuit, transpile
from qiskit.circuit.library import MCXGate
from qiskit.quantum_info import Operator
HERE = os.path.dirname(os.path.abspath(__file__))
res = []
for k, w in ((3, 5), (4, 6), (5, 8), (6, 9)):
    qc = QuantumCircuit(w)
    qc.append(MCXGate(k), list(range(k + 1)))      # wires k+1..w-1 untouched
    qc.cx(w - 1, 0)                                # ...but they carry data afterwards
    ref = Operator(qc)
    row = {"k_controls": k, "wires": w}
    for flag in (True, False):
        tq = transpile(qc, basis_gates=["cz", "rz", "sx", "x"], optimization_level=3, seed_transpiler=1,
                       qubits_initially_zero=flag)
        U = Operator.from_circuit(tq)
        row[f"qiz={flag}"] = {"cz": int(tq.count_ops().get("cz", 0)), "equiv_all_inputs": bool(U.equiv(ref))}
    res.append(row); print(row)
json.dump(res, open(os.path.join(HERE, "out", "v4b_pitfall.json"), "w"), indent=1)
