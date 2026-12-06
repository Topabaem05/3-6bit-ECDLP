#!/usr/bin/env python3
"""Practical CZ counts of the 4-bit inverter circuits after Qiskit compilation (all-to-all, basis cz/rz/sx/x,
optimization_level=3, 10 seeds), to put the library-level "CZ-cost" (CCX=6, CX=1, X=0) of R4-08/R4-10 in
context. Exactness of each compiled circuit is checked against the permutation (up to global phase).
Run: /Users/topamini/code/양자연구/.venv/bin/python -I v_inverter_transpile.py   (writes v_inverter_transpile.json)
"""
from __future__ import annotations
import json, pathlib
import numpy as np
from qiskit import QuantumCircuit, transpile
from qiskit.quantum_info import Operator

HERE = pathlib.Path(__file__).resolve().parent
CIRCS = {
    "F11_12G_pkg": [("X",1),("X",2),("CCX",1,2,3),("CX",0,1),("X",3),("CCX",1,3,0),("CX",3,2),("CX",0,1),("CCX",1,2,3),("X",1),("X",2),("X",3)],
    "F11_10G_R4": [("CX",1,0),("CX",1,3),("CX",2,1),("CCX",1,2,3),("CX",3,2),("CCX",0,3,1),("CCX",1,2,3),("CX",2,1),("CX",1,3),("CX",1,0)],
    "F13_17G_pkg": [("CX",0,2),("CX",0,3),("CX",1,0),("X",3),("CCX",2,3,1),("CX",3,0),("CCX",0,1,2),("CX",2,1),("X",3),("CCX",1,3,0),("CX",1,3),("X",3),("CCX",2,3,1),("CX",0,2),("CX",2,3),("X",0),("X",2)],
    "F13_16G_html": [("X",0),("X",3),("CCX",3,0,2),("X",0),("CX",1,0),("CX",0,3),("X",2),("CCX",3,2,1),("X",3),("CCX",2,1,3),("CCX",3,0,2),("X",1),("CCX",2,1,0),("X",1),("CX",0,3),("CX",3,2)],
    "F13_11G_R4": [("CX",1,0),("CX",3,2),("CX",1,3),("CCX",0,2,1),("CCX",1,3,2),("CX",2,0),("CCX",0,2,3),("CX",1,3),("CCX",2,3,1),("CCX",1,2,0),("CX",3,2)],
}


def qc_of(g):
    qc = QuantumCircuit(4)
    for x in g:
        if x[0] == "X": qc.x(x[1])
        elif x[0] == "CX": qc.cx(x[1], x[2])
        else: qc.ccx(x[1], x[2], x[3])
    return qc


def main():
    res = {}
    for name, g in CIRCS.items():
        qc = qc_of(g)
        U = Operator(qc).data
        best = None
        for s in range(10):
            t = transpile(qc, basis_gates=["cz", "rz", "sx", "x"], optimization_level=3, seed_transpiler=s)
            V = Operator(t).data
            k = np.argmax(np.abs(U.ravel()))
            ph = V.ravel()[k] / U.ravel()[k]
            exact = bool(np.allclose(V, ph * U, atol=1e-8))
            c = int(t.count_ops().get("cz", 0))
            d = t.depth(lambda ci: ci.operation.num_qubits == 2)
            if exact and (best is None or c < best[0]):
                best = (c, d)
        nccx = sum(1 for x in g if x[0] == "CCX"); ncx = sum(1 for x in g if x[0] == "CX")
        res[name] = {"gates": len(g), "ccx": nccx, "cx": ncx, "library_cz_cost": 6 * nccx + ncx,
                     "qiskit_min_cz_10seeds": best[0], "qiskit_2q_depth_at_min": best[1]}
    (HERE / "v_inverter_transpile.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
