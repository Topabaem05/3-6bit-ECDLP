"""e13_isa.py -- V-eval3 (H8 operator path): transpile the 13 delivered circuits to a synthetic T5 target
(physical $2,$3,$4,$16,$23, edges of the package subgraph, basis rz/sx/x/cz + measure + if_else) at optimization
levels 0..3 with qubits_initially_zero=False, export with qiskit.qasm3.dumps, reload with the own walker, and check
(a) CZ count unchanged, (b) own noiseless law of the ISA circuit vs the law of the delivered circuit (TVD).
Aggregate counts only.
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import v3lib as L


def main():
    import qiskit.qasm3 as q3
    from qiskit import transpile
    from qiskit.transpiler import CouplingMap, Target
    from qiskit.circuit.library import CZGate, RZGate, SXGate, XGate
    from qiskit.circuit import Measure, IfElseOp, Parameter
    from qiskit.transpiler import InstructionProperties
    nq = 24
    edges = [(2, 3), (3, 4), (3, 16), (16, 23)]
    tgt = Target(num_qubits=nq)
    th = Parameter("t")
    tgt.add_instruction(RZGate(th), {(q,): None for q in range(nq)})
    tgt.add_instruction(SXGate(), {(q,): None for q in range(nq)})
    tgt.add_instruction(XGate(), {(q,): None for q in range(nq)})
    tgt.add_instruction(CZGate(), {e: None for a, b in edges for e in ((a, b), (b, a))})
    tgt.add_instruction(Measure(), {(q,): None for q in range(nq)})
    tgt.add_instruction(IfElseOp, name="if_else")
    man = L.loadj(os.path.join(L.W8, "qasm", "manifest.json"))
    res = {lvl: dict(cz_unchanged=0, max_tvd=0.0, files=0, errors=0) for lvl in range(4)}
    for c in man["circuits"]:
        txt = open(os.path.join(L.W8, c["file"])).read()
        ops = L.qasm_ops(txt)
        P0 = L.sv_law(ops)
        qc = q3.loads(txt)
        for lvl in range(4):
            try:
                isa = transpile(qc, target=tgt, optimization_level=lvl, qubits_initially_zero=False,
                                initial_layout=list(range(qc.num_qubits)), seed_transpiler=1)
                t2 = q3.dumps(isa)
                o2 = L.qasm_ops(t2)
                P1 = L.sv_law(o2)
                res[lvl]["files"] += 1
                res[lvl]["cz_unchanged"] += int(L.cz_count(o2) == L.cz_count(ops))
                res[lvl]["max_tvd"] = max(res[lvl]["max_tvd"], L.tvd(P0, P1))
            except Exception as ex:  # noqa
                res[lvl]["errors"] += 1
                res[lvl]["last_error"] = repr(ex)[:200]
    L.dumpj(dict(levels=res), os.path.join(L.V3, "out", "e13_isa.json"))
    print(res)


if __name__ == "__main__":
    main()
