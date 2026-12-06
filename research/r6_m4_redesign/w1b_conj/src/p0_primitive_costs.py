"""P0: native CZ cost of Toffoli-type primitives on 3-qubit paths (upper bounds via qiskit, exactness check).
Line a - m - b (edges (a,m),(m,b)). Reports best CZ count over seeds for CCX with target middle / end,
CCZ, and the 8-CZ dirty-helper Toffoli used in the model."""
import json, sys, numpy as np
from qiskit import QuantumCircuit, transpile
from qiskit.quantum_info import Operator
from qiskit.transpiler import CouplingMap
BASIS = ["cz", "rz", "sx", "x"]
line = CouplingMap([[0, 1], [1, 0], [1, 2], [2, 1]])
def best(qc, cmap, seeds=range(40)):
    out = None
    for s in seeds:
        tq = transpile(qc, basis_gates=BASIS, coupling_map=cmap, optimization_level=3, seed_transpiler=s,
                       initial_layout=list(range(qc.num_qubits)), qubits_initially_zero=False, routing_method="sabre")
        cz = tq.count_ops().get("cz", 0)
        if out is None or cz < out[0]:
            out = (cz, tq)
    return out
res = {}
for name, (a, b, t) in {"ccx_target_middle": (0, 2, 1), "ccx_target_end": (0, 1, 2)}.items():
    qc = QuantumCircuit(3); qc.ccx(a, b, t)
    cz, tq = best(qc, line)
    # exactness incl. final layout permutation
    ok = Operator.from_circuit(tq).equiv(Operator(qc))
    res[name] = {"cz_upper_bound_qiskit": int(cz), "equiv": bool(ok)}
qc = QuantumCircuit(3); qc.ccz(0, 1, 2)
cz, tq = best(qc, line); res["ccz_line"] = {"cz_upper_bound_qiskit": int(cz), "equiv": bool(Operator.from_circuit(tq).equiv(Operator(qc)))}
print(json.dumps(res, indent=1))
