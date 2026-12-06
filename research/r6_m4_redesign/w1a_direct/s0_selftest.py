#!/usr/bin/env python3
"""s0_selftest.py - self-tests of the W1a tools (correct and incorrect cases in isolated fixtures).
1. Howell-form canonical reduction over Z/4Z: reduce(a) == reduce(a + l) for random l in L, reduce(l) == 0 (1,000 checks).
2. relphase.analyse on a lifted optimal circuit: the chosen relative-phase circuit equals the exact one up to a global
   phase; dropping the rz corrections must break it (negative control).
3. verify_block: accepts a correct lowered block, rejects (a) a block with one CZ removed, (b) the right block checked
   against a wrong constant, (c) a block with an extra relative phase rz(pi/2) on one register qubit."""
import json, math, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from w1a_lib import *          # noqa
import relphase as RP          # noqa
from splitlib import best_split  # noqa

out = {}
rng = np.random.default_rng(1)
n = 0
for trial in range(20):
    gens = rng.integers(0, 4, size=(int(rng.integers(1, 12)), 10)) * rng.integers(0, 2, size=(1, 10))
    M = RP.Z4Module(gens)
    for _ in range(50):
        a = rng.integers(0, 4, 10)
        l = (rng.integers(0, 4, len(gens)) @ gens) % 4
        assert np.array_equal(M.reduce(a), M.reduce(a + l)) and not M.reduce(l).any()
        n += 1
out["howell_checks"] = n

# 2. relphase on the first optimal BFS witness for k=2
from qiskit.quantum_info import Operator
w = [json.loads(l) for l in open(os.path.join(HERE, "cand/bfs_wit_s0_400.jsonl")) if '"wit"' in l and '"k2"' in l][0]
g = w["gates"]
m = best_split(g, topn=1)[0][1]
hl = RP.lift(g, m)
r = RP.analyse(hl)
U0 = Operator(RP.build_qiskit(hl)).data
U1 = Operator(RP.build_qiskit(hl, [tuple(c) for c in r["choice"]], r["corrections"])).data
U2 = Operator(RP.build_qiskit(hl, [tuple(c) for c in r["choice"]], [])).data
def dev(A, B):
    t = np.vdot(B.ravel(), A.ravel())
    return float(np.max(np.abs(A - t / abs(t) * B)))
out["relphase_exact_cost"], out["relphase_cost"] = r["exact_cost"], r["best_cost"]
out["relphase_dev_with_corrections"] = dev(U1, U0)
out["relphase_dev_without_corrections"] = dev(U2, U0)
assert out["relphase_dev_with_corrections"] < 1e-9
assert out["relphase_dev_without_corrections"] > 0.1 or not r["corrections"]

# 3. verify_block on a written block
b = json.load(open(os.path.join(HERE, "blocks", "common_T5", "block_k2.json")))
ops = load_block_ops(b)
ok = verify_block(ops, kG(2), "T5", b["register_qubits"])
i = next(j for j, o in enumerate(ops) if o[0] == "cz")
bad_a = verify_block(ops[:i] + ops[i + 1:], kG(2), "T5", b["register_qubits"])
bad_b = verify_block(ops, kG(3), "T5", b["register_qubits"])
bad_c = verify_block(ops + [("rz", b["register_qubits"][0], math.pi / 2)], kG(2), "T5", b["register_qubits"])
out["verify_correct"] = ok["ok"]
out["verify_rejects"] = [not bad_a["ok"], not bad_b["ok"], not bad_c["ok"]]
assert ok["ok"] and all(out["verify_rejects"])
print(json.dumps(out))
json.dump(out, open(os.path.join(HERE, "out/s0_selftest.json"), "w"), indent=1)
