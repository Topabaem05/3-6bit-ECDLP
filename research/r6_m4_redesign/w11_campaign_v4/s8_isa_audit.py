"""s8_isa_audit.py -- the registered pre-submission delivery audit applied to TRANSPILED (ISA) circuits (task items 5/9).

Simulation only.  The frozen operator procedure requires X3's circuit_audit on the delivered QASM files AND on the
transpiled ISA circuits.  X3 tested only the delivered files.  Here, for the 13 delivered circuits (10 targets, 2 KATs,
KF; read operator-side from w8_hdirect/qasm/):
  qiskit.qasm3.loads -> transpile (synthetic coupling map with the T5 edges on physical qubits $2,$3,$4,$16,$23, basis
  rz/sx/x/cz/measure/if_else, trivial layout, optimization_level 0 and 1, qubits_initially_zero=False)
  -> qiskit.qasm3.dumps -> w10_tools/referee/circuit_audit.audit_qasm_text(text, sealed key)
Checks: audit OK on every ISA circuit, CZ count unchanged, and two mutations of the ISA circuit are caught (first CZ
removed; one rz angle on a register qubit changed by 0.3 rad in a b-stage).  Also levels 2/3 for the record (X1 found
that they remove CZs).  Aggregates by role and key only (no IDs).
Output: out/s8_isa_audit.json
Run: OMP_NUM_THREADS=1 /Users/topamini/code/양자연구/.venv/bin/python -I s8_isa_audit.py [workers]
"""
import os
import sys
import time
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import w11lib as L  # noqa: E402

PHYS = [2, 3, 4, 16, 23]
EDGES = [(2, 3), (3, 4), (3, 16), (16, 23)]


def count_cz(circ):
    n = 0
    for ci in circ.data:
        if ci.operation.name == "cz":
            n += 1
        for blk in getattr(ci.operation, "blocks", ()) or ():
            n += count_cz(blk)
    return n


def mutate(circ, kind):
    """Copy of the ISA circuit with one deliberate error."""
    from qiskit.circuit import QuantumCircuit
    qc = circ.copy_empty_like()
    done = False
    rz_seen = 0
    for ci in circ.data:
        op, qargs, cargs = ci.operation, ci.qubits, ci.clbits
        if not done and kind == "drop_first_cz" and op.name == "cz":
            done = True
            continue
        if not done and kind == "rz_register_b" and op.name == "rz":
            q = circ.find_bit(qargs[0]).index
            if q != 3:                                   # not the control ($3)
                rz_seen += 1
                if rz_seen == 400:                       # deep in the circuit (b-stages)
                    from qiskit.circuit.library import RZGate
                    qc.append(RZGate(float(op.params[0]) + 0.3), qargs, cargs)
                    done = True
                    continue
        qc.append(op, qargs, cargs)
    assert isinstance(qc, QuantumCircuit)
    return qc, done


def job(args):
    cid, role, key = args
    import qiskit.qasm3 as Q3
    from qiskit import transpile
    from qiskit.transpiler import CouplingMap
    AU = L.load_mod(os.path.join(L.W10, "referee", "circuit_audit.py"), "circuit_audit_s8")
    with open(os.path.join(L.W8, "qasm", cid + ".qasm")) as fh:
        txt = fh.read()
    qc = Q3.loads(txt)
    n = qc.num_qubits
    cm = CouplingMap([list(e) for e in EDGES] + [[b, a] for a, b in EDGES])
    for q in range(n):
        if q not in cm.physical_qubits:
            cm.add_physical_qubit(q)
    cz0 = count_cz(qc)
    out = dict(role=role, key=key, cz_delivered=cz0, levels={})
    a0 = AU.audit_qasm_text(txt, key)
    out["audit_delivered_ok"] = bool(a0["ok"])
    for lv in (0, 1, 2, 3):
        t = transpile(qc, coupling_map=cm, basis_gates=["rz", "sx", "x", "cz", "measure", "if_else"],
                      initial_layout=list(range(n)), optimization_level=lv, seed_transpiler=11,
                      qubits_initially_zero=False)
        isa = Q3.dumps(t)
        a = AU.audit_qasm_text(isa, key)
        row = dict(cz=count_cz(t), cz_unchanged=count_cz(t) == cz0, audit_ok=bool(a["ok"]),
                   tvd_sealed=float(a.get("tvd_sealed", a.get("tvd_product"))))
        if lv == 1:
            for kind in ("drop_first_cz", "rz_register_b"):
                m, done = mutate(t, kind)
                am = AU.audit_qasm_text(Q3.dumps(m), key)
                row[f"mutation_{kind}"] = dict(applied=done, audit_alarm=not bool(am["ok"]),
                                               tvd_sealed=float(am.get("tvd_sealed", am.get("tvd_product"))))
        out["levels"][str(lv)] = row
    return out


def main():
    nw = int(sys.argv[1]) if len(sys.argv) > 1 else 6
    t0 = time.time()
    truth = L.sealed_truth()
    with Pool(nw) as pool:
        rows = pool.map(job, [(cid, v["role"], v["key"]) for cid, v in sorted(truth.items())])
    rows.sort(key=lambda r: ({"target": 0, "kat": 1, "kf": 2}[r["role"]], r["key"] or 0))
    summ = {}
    for lv in ("0", "1", "2", "3"):
        rr = [r["levels"][lv] for r in rows]
        summ[lv] = dict(audit_ok=sum(x["audit_ok"] for x in rr), cz_unchanged=sum(x["cz_unchanged"] for x in rr),
                        n=len(rr), max_tvd_ok=max([x["tvd_sealed"] for x in rr if x["audit_ok"]], default=None))
    muts = [r["levels"]["1"] for r in rows]
    mut = {k: dict(applied=sum(m[f"mutation_{k}"]["applied"] for m in muts),
                   alarms=sum(m[f"mutation_{k}"]["audit_alarm"] and m[f"mutation_{k}"]["applied"] for m in muts))
           for k in ("drop_first_cz", "rz_register_b")}
    out = dict(purpose="registered pre-submission audit on transpiled ISA circuits (synthetic T5 coupling map)",
               delivered_audit_ok=sum(r["audit_delivered_ok"] for r in rows), n=len(rows), by_level=summ, mutations_level1=mut,
               rows_by_role_and_key=[dict(role=r["role"], key=r["key"], cz_delivered=r["cz_delivered"],
                                          cz_by_level={lv: r["levels"][lv]["cz"] for lv in r["levels"]},
                                          audit_ok_by_level={lv: r["levels"][lv]["audit_ok"] for lv in r["levels"]},
                                          mutations_level1={k: r["levels"]["1"][f"mutation_{k}"]
                                                            for k in ("drop_first_cz", "rz_register_b")})
                                     for r in rows],
               note="rows sorted by role then key (no IDs); synthetic coupling map, not the real ibm_kingston target",
               sec=round(time.time() - t0, 1))
    L.dumpj(out, os.path.join(L.OUT, "s8_isa_audit.json"))
    print("delivered ok", out["delivered_audit_ok"], "/", out["n"], "| by level", summ, "| mutations", mut, "| sec", out["sec"])


if __name__ == "__main__":
    main()
