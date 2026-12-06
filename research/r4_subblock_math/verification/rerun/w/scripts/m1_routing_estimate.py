#!/usr/bin/env python3
"""R4 / Goal 1b - plausibility estimate for the M1 claim "137 physical CZ / 114 2Q depth".

The package gives no routed M1 circuit and no layout, so the claim cannot be checked directly.
This script builds the 52-gate adder with real gates (Margolus = real Barenco Ry(+-pi/4) 3-CX form,
Peres = 5-CNOT form), checks it with qiskit Operator against the classical truth table, and transpiles it with
Qiskit (basis cz, rz, sx, x) to: (a) all-to-all connectivity, (b) a heavy-hex coupling map
(CouplingMap.from_heavy_hex(3), same topology family as Heron r2; NOT the real ibm_kingston calibration).
Output = ranges over transpiler seeds. This is an ESTIMATE (category c), not a reproduction.
Run: .venv/bin/python -I m1_routing_estimate.py   (writes out/m1_routing.json)
"""
from __future__ import annotations

import json
import math
import pathlib
import statistics

import numpy as np
from qiskit import QuantumCircuit, transpile
from qiskit.quantum_info import Operator
from qiskit.transpiler import CouplingMap

HERE = pathlib.Path(__file__).resolve().parent
M1_ADDER_8Q = [
    ("X",0),("X",3),("MARG",0,3,6),("X",6),("X",0),("X",3),
    ("CX",1,4),("CX",1,6),("MARG",6,4,1),("CX",2,5),("CX",2,1),("MARG",5,1,7),
    ("CX",2,7),("CX",2,1),("CX",1,5),("MARG",6,4,1),("CX",1,6),("CX",6,4),
    ("X",0),("X",3),("X",6),("MARG",0,3,6),("X",0),("X",3),("CX",0,3),("X",3),
    ("X",7),("X",3),("X",4),("MARG",7,3,6),("PERES",6,4,5),("MARG",7,3,6),("CX",7,3),("X",7),("X",5),
    ("MARG",0,3,6),("CX",1,4),("CX",1,6),("MARG",6,4,1),("CX",2,5),("CX",2,1),("CX",2,7),
    ("MARG",5,1,7),("CX",2,1),("CX",2,5),("MARG",6,4,1),("CX",1,6),("CX",1,4),("MARG",0,3,6),("X",3),("X",4),("X",5),
]


def build_circuit() -> QuantumCircuit:
    qc = QuantumCircuit(8)
    a = math.pi / 4
    for g in M1_ADDER_8Q:
        if g[0] == "X":
            qc.x(g[1])
        elif g[0] == "CX":
            qc.cx(g[1], g[2])
        elif g[0] == "MARG":  # real Margolus: -1 exactly on |c1=0,c2=1,t=1> (verified in m1_adder_real_gates.py)
            c1, c2, t = g[1], g[2], g[3]
            qc.ry(a, t); qc.cx(c1, t); qc.ry(a, t); qc.cx(c2, t); qc.ry(-a, t); qc.cx(c1, t); qc.ry(-a, t)
        elif g[0] == "PERES":  # NC Toffoli with its final CX(c1,c2) cancelled against Peres' CX
            c1, c2, t = g[1], g[2], g[3]
            qc.h(t); qc.cx(c2, t); qc.tdg(t); qc.cx(c1, t); qc.t(t); qc.cx(c2, t); qc.tdg(t); qc.cx(c1, t)
            qc.t(c2); qc.t(t); qc.h(t); qc.cx(c1, c2); qc.t(c1); qc.tdg(c2)
    return qc


def check_unitary(qc: QuantumCircuit) -> bool:
    U = Operator(qc).data  # qiskit little-endian, same as ours
    ph0 = None
    for a in range(7):
        for b in range(7):
            idx = a | (b << 3)
            out = a | (((a + b) % 7) << 3)
            amp = U[out, idx]
            if abs(abs(amp) - 1) > 1e-9:
                return False
            ph0 = amp if ph0 is None else ph0
            if abs(amp - ph0) > 1e-9:
                return False
    return True


def twoq_depth(qc: QuantumCircuit) -> int:
    return qc.depth(filter_function=lambda inst: inst.operation.num_qubits == 2)


def stats(xs):
    return {"min": min(xs), "median": statistics.median(xs), "max": max(xs)}


def main():
    qc = build_circuit()
    res = {"real_gate_adder_unitary_correct": check_unitary(qc)}
    res["untranspiled_cx"] = qc.count_ops().get("cx", 0)
    seeds = list(range(20))
    basis = ["cz", "rz", "sx", "x"]
    for name, cmap in [("all_to_all", None), ("heavy_hex_d3", CouplingMap.from_heavy_hex(3)),
                       ("line_8", CouplingMap.from_line(8))]:
        czs, deps = [], []
        for s in seeds:
            t = transpile(qc, basis_gates=basis, coupling_map=cmap, optimization_level=3, seed_transpiler=s)
            czs.append(t.count_ops().get("cz", 0))
            deps.append(twoq_depth(t))
        res[name] = {"cz": stats(czs), "depth_2q": stats(deps), "n_seeds": len(seeds)}
        print(name, res[name])
    res["claimed"] = {"logical_cz": 61, "physical_cz": 137, "depth_2q": 114}
    print("real-gate adder unitary correct:", res["real_gate_adder_unitary_correct"], "| untranspiled CX:", res["untranspiled_cx"])
    (HERE / "out").mkdir(exist_ok=True)
    (HERE / "out" / "m1_routing.json").write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
