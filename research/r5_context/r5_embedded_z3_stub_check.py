#!/usr/bin/env python3
"""R5: run a verbatim re-typed copy of the z3 stub that the workbench HTML embeds as
'verification_pillars/pillar3_z3_sat_subblocks.py' (EMBEDDED_ARCHIVE_FILES.z3_p3), plus a corrected
version, against the same 12-gate F_11 inverter. Shows whether the embedded stub can actually verify.
Output: out/z3_stub_check.json.  Usage: python -I r5_embedded_z3_stub_check.py
"""
import json, pathlib
from z3 import BitVec, Solver, And, Or, ULT, unsat, ZeroExt, URem, Extract

HERE = pathlib.Path(__file__).resolve().parent
GATES = [("X",1),("X",2),("CCX",1,2,3),("CX",0,1),("X",3),("CCX",1,3,0),
         ("CX",3,2),("CX",0,1),("CCX",1,2,3),("X",1),("X",2),("X",3)]

def apply(w):
    w = list(w)
    for g in GATES:
        if g[0] == "X": w[g[1]] = w[g[1]] ^ 1
        elif g[0] == "CX": w[g[2]] = w[g[2]] ^ w[g[1]]
        elif g[0] == "CCX": w[g[3]] = w[g[3]] ^ (w[g[1]] & w[g[2]])
    return w

def stub_as_embedded():
    s = Solver(); x = BitVec("x", 4)
    w = apply([((x >> i) & 1) for i in range(4)])
    y = (w[0]) | (w[1] << 1) | (w[2] << 2) | (w[3] << 3)
    s.add(ULT(x, 11))
    s.add(Or(And(x == 0, y != 0), And(x != 0, (x * y) % 11 != 1)))
    r = s.check()
    return r == unsat, (str(s.model()) if r != unsat else None)

def corrected():
    s = Solver(); x = BitVec("x", 4)
    w = apply([((x >> i) & 1) for i in range(4)])
    y = (w[0]) | (w[1] << 1) | (w[2] << 2) | (w[3] << 3)
    X8, Y8 = ZeroExt(4, x), ZeroExt(4, y)          # 8-bit: no overflow of x*y (<=100)
    s.add(ULT(x, 11))
    s.add(Or(And(x == 0, y != 0), And(x != 0, URem(X8 * Y8, 11) != 1)))
    r = s.check()
    return r == unsat, (str(s.model()) if r != unsat else None)

def truth_table():
    out = {}
    for x in range(11):
        w = apply([(x >> i) & 1 for i in range(4)])
        out[x] = sum(b << i for i, b in enumerate(w))
    ok = all((x == 0 and y == 0) or (x != 0 and x * y % 11 == 1) for x, y in out.items())
    return out, ok

tt, ok = truth_table()
a = stub_as_embedded(); b = corrected()
res = {"truth_table_x_to_y": tt, "circuit_is_correct_F11_inverse_by_enumeration": ok,
       "embedded_stub_returns_unsat(=verified)": a[0], "embedded_stub_counterexample": a[1],
       "corrected_8bit_unsigned_returns_unsat": b[0], "corrected_counterexample": b[1]}
(HERE / "out/z3_stub_check.json").write_text(json.dumps(res, indent=2))
print(json.dumps(res, indent=1))
