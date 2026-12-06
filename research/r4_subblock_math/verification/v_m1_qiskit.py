#!/usr/bin/env python3
"""Independent check of R4-01/02/05 (M1 F_7 adder) using Qiskit Operators (different code path from
m1_adder_real_gates.py, which builds unitaries by hand).

Gate list: the 52-gate M1_ADDER_8Q list, re-typed here from pillar1 (compared against an ast parse of the
original file read as data, never executed). MARG(c1,c2,t) realised with
  (a) qiskit RCCXGate on (c1,c2,t), (b) RCCXGate on (c2,c1,t),
  (c) own 3-CX Ry(+-pi/4) Margolus  Ry(pi/4)t CX(c1,t) Ry(pi/4)t CX(c2,t) Ry(-pi/4)t CX(c1,t) Ry(-pi/4)t,
  (d) plain CCX.
PERES(c1,c2,t) = CCX(c1,c2,t) then CX(c1,c2).
Checks on the full 256x256 Operator: the 49 canonical inputs map to |a, (a+b)%7, anc=00> with one common
phase; b=7 behaviour; phase pattern of each MARG realisation vs the pillar model (-1 only on c1=0,c2=1,t=1).
CZ count: transpile to {cz,rz,sx,x}, all-to-all, optimization_level=3, several seeds.
Run: /Users/topamini/code/양자연구/.venv/bin/python -I v_m1_qiskit.py   (writes v_m1_qiskit.json)
"""
from __future__ import annotations
import ast, json, pathlib
import numpy as np
from qiskit import QuantumCircuit, transpile
from qiskit.circuit.library import RCCXGate
from qiskit.quantum_info import Operator

HERE = pathlib.Path(__file__).resolve().parent
ORIG = pathlib.Path("/Users/topamini/code/양자연구/original/shor_ecdlp_m1_m9_carbon_verified/verification_pillars/pillar1_exhaustive_audit.py")

M1 = [
    ("X",0),("X",3),("MARG",0,3,6),("X",6),("X",0),("X",3),
    ("CX",1,4),("CX",1,6),("MARG",6,4,1),("CX",2,5),("CX",2,1),("MARG",5,1,7),
    ("CX",2,7),("CX",2,1),("CX",1,5),("MARG",6,4,1),("CX",1,6),("CX",6,4),
    ("X",0),("X",3),("X",6),("MARG",0,3,6),("X",0),("X",3),("CX",0,3),("X",3),
    ("X",7),("X",3),("X",4),("MARG",7,3,6),("PERES",6,4,5),("MARG",7,3,6),("CX",7,3),("X",7),("X",5),
    ("MARG",0,3,6),("CX",1,4),("CX",1,6),("MARG",6,4,1),("CX",2,5),("CX",2,1),("CX",2,7),
    ("MARG",5,1,7),("CX",2,1),("CX",2,5),("MARG",6,4,1),("CX",1,6),("CX",1,4),("MARG",0,3,6),("X",3),("X",4),("X",5),
]


def orig_list():
    tree = ast.parse(ORIG.read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == "M1_ADDER_8Q":
            return [tuple(x) for x in ast.literal_eval(node.value)]


def marg(qc, c1, c2, t, kind):
    if kind == "rccx_c1c2":
        qc.append(RCCXGate(), [c1, c2, t])
    elif kind == "rccx_c2c1":
        qc.append(RCCXGate(), [c2, c1, t])
    elif kind == "own_ry":
        qc.ry(np.pi / 4, t); qc.cx(c1, t); qc.ry(np.pi / 4, t); qc.cx(c2, t)
        qc.ry(-np.pi / 4, t); qc.cx(c1, t); qc.ry(-np.pi / 4, t)
    elif kind == "ccx":
        qc.ccx(c1, c2, t)


def build(kind):
    qc = QuantumCircuit(8)
    for g in M1:
        if g[0] == "X": qc.x(g[1])
        elif g[0] == "CX": qc.cx(g[1], g[2])
        elif g[0] == "MARG": marg(qc, g[1], g[2], g[3], kind)
        elif g[0] == "PERES": qc.ccx(g[1], g[2], g[3]); qc.cx(g[1], g[2])
    return qc


def marg_phase_pattern(kind):
    qc = QuantumCircuit(3)
    marg(qc, 0, 1, 2, kind)          # c1=q0, c2=q1, t=q2
    U = Operator(qc).data
    pat = {}
    for s in range(8):
        c1, c2, t = s & 1, (s >> 1) & 1, (s >> 2) & 1
        out = s ^ ((c1 & c2) << 2)
        amp = U[out, s]
        pat[f"c1={c1},c2={c2},t={t}"] = [round(float(amp.real), 6), round(float(amp.imag), 6)]
    model = {f"c1={s&1},c2={(s>>1)&1},t={(s>>2)&1}": [(-1.0 if ((s & 1) == 0 and (s >> 1) & 1 and (s >> 2) & 1) else 1.0), 0.0]
             for s in range(8)}
    return pat, pat == model


def main():
    res = {"gate_list_matches_original": orig_list() == M1,
           "counts": {k: sum(1 for g in M1 if g[0] == k) for k in ("X", "CX", "MARG", "PERES")}}
    res["logical_cz_formula_CX+3MARG+5PERES"] = res["counts"]["CX"] + 3 * res["counts"]["MARG"] + 5 * res["counts"]["PERES"]
    for kind in ("rccx_c1c2", "rccx_c2c1", "own_ry", "ccx"):
        pat, eq = marg_phase_pattern(kind)
        U = Operator(build(kind)).data
        ok_truth = ok_anc = 0
        phases = []
        offnorm = 0.0
        for a in range(7):
            for b in range(7):
                inp = a | (b << 3)
                col = U[:, inp]
                exp = a | (((a + b) % 7) << 3)
                ok_truth += int(abs(abs(col[exp]) - 1) < 1e-9)
                ok_anc += int((int(np.argmax(np.abs(col))) >> 6) == 0)
                phases.append(np.angle(col[exp]))
                offnorm = max(offnorm, float(np.linalg.norm(np.delete(col, exp))))
        ph = np.array(phases)
        rel = float(np.max(np.abs(np.angle(np.exp(1j * (ph - ph[0]))))))
        b7 = []
        for a in range(7):
            inp = a | (7 << 3)
            out = int(np.argmax(np.abs(U[:, inp])))
            b7.append({"a": a, "out_a": out & 7, "out_b": (out >> 3) & 7, "q6": (out >> 6) & 1, "q7": (out >> 7) & 1,
                       "prob": round(float(abs(U[out, inp]) ** 2), 9)})
        entry = {"marg_phase_pattern": pat, "marg_equals_pillar_model": eq,
                 "truth_49": ok_truth, "anc00_49": ok_anc, "max_rel_phase_rad": rel, "max_offbasis_norm": offnorm,
                 "b7_rows": b7}
        if kind in ("rccx_c1c2", "own_ry"):
            czs = []
            for seed in range(5):
                tq = transpile(build(kind), basis_gates=["cz", "rz", "sx", "x"], optimization_level=3, seed_transpiler=seed)
                czs.append(int(tq.count_ops().get("cz", 0)))
            entry["transpiled_cz_all_to_all_seeds0-4"] = czs
        res[kind] = entry
    # Peres alone: Qiskit transpile CZ count
    pq = QuantumCircuit(3); pq.ccx(0, 1, 2); pq.cx(0, 1)
    res["peres_transpiled_cz"] = [int(transpile(pq, basis_gates=["cz", "rz", "sx", "x"], optimization_level=3, seed_transpiler=s).count_ops().get("cz", 0)) for s in range(5)]
    (HERE / "v_m1_qiskit.json").write_text(json.dumps(res, indent=1))
    print(json.dumps({k: (v if not isinstance(v, dict) or "b7_rows" not in v else {kk: vv for kk, vv in v.items() if kk != "b7_rows"}) for k, v in res.items()}, indent=1))


if __name__ == "__main__":
    main()
