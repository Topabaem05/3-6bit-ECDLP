#!/usr/bin/env python3
"""s8_independent_check.py - independent re-check of every block JSON in blocks/ (does not use w1a_lib.verify_block).

* parses only the JSON (ops list), builds a qiskit QuantumCircuit (qubit q = local q, little endian as in r1lib),
  gets the 32x32 matrix with qiskit.quantum_info.Operator;
* rebuilds pi_C from the JSON 'constant.point' with its own affine EC addition on y^2 = x^3 + 2x + 6 over F_7 and the
  lexicographic labels; the expected unitary uses the completion recorded in the JSON (c=0 and c=1);
* checks: native gate set, every cz on a layout edge, control qubit / register qubits as declared, frames identity,
  one global phase (max |U - e^{i phi} P|), CZ count and CZ depth (qiskit depth filtered to 2-qubit gates).
Negative controls: (a) drop one cz from a block, (b) claim the wrong constant; both must fail."""
import glob, json, math, os, sys
import numpy as np
from qiskit import QuantumCircuit
from qiskit.quantum_info import Operator

HERE = os.path.dirname(os.path.abspath(__file__))
EDGES = {"T5": {(0, 1), (1, 2), (1, 3), (3, 4)}, "path5": {(0, 1), (1, 2), (2, 3), (3, 4)}}
CTRL = {"T5": 1, "path5": 2}
p, a = 7, 2
pts = sorted((x, y) for x in range(p) for y in range(p) if (y * y - x ** 3 - a * x - 6) % p == 0)
lab = {None: 0}
lab.update({P: i + 1 for i, P in enumerate(pts)})
pt = {v: k for k, v in lab.items()}


def add(P, Q):
    if P is None:
        return Q
    if Q is None:
        return P
    if P[0] == Q[0] and (P[1] + Q[1]) % p == 0:
        return None
    if P == Q:
        l = (3 * P[0] ** 2 + a) * pow(2 * P[1], -1, p) % p
    else:
        l = (Q[1] - P[1]) * pow(Q[0] - P[0], -1, p) % p
    x = (l * l - P[0] - Q[0]) % p
    return (x, (l * (P[0] - x) - P[1]) % p)


def check(blk, ops=None, point=None):
    ops = blk["ops"] if ops is None else ops
    C = tuple(blk["constant"]["point"] if point is None else point)
    layout = blk["layout"]
    ctrl = blk["control"]
    rq = blk["register_qubits"]
    assert ctrl == CTRL[layout] and sorted(rq + [ctrl]) == [0, 1, 2, 3, 4]
    assert blk["frame_in"] == list(range(16)) and blk["frame_out"] == list(range(16))
    qc = QuantumCircuit(5)
    for o in ops:
        if o[0] == "rz":
            qc.rz(float(o[2]), int(o[1]))
        elif o[0] == "sx":
            qc.sx(int(o[1]))
        elif o[0] == "x":
            qc.x(int(o[1]))
        elif o[0] == "cz":
            assert tuple(sorted((int(o[1]), int(o[2])))) in EDGES[layout], "off-edge cz"
            qc.cz(int(o[1]), int(o[2]))
        else:
            raise AssertionError("non-native op")
    U = Operator(qc).data
    f1 = [lab[add(pt[l], C)] for l in range(11)] + list(blk["verified"]["completion_c1"])
    f0 = list(range(11)) + list(blk["verified"]["completion_c0"])
    P = np.zeros((32, 32))

    def enc(c, f):
        x = c << ctrl
        for i in range(4):
            x |= ((f >> i) & 1) << rq[i]
        return x
    for f in range(16):
        P[enc(0, f0[f]), enc(0, f)] = 1
        P[enc(1, f1[f]), enc(1, f)] = 1
    tr = np.vdot(P.ravel(), U.ravel())
    dev = float(np.max(np.abs(U - tr / abs(tr) * P)))
    cz = sum(1 for o in ops if o[0] == "cz")
    dep = qc.depth(lambda ins: ins.operation.num_qubits == 2)
    return dev, cz, dep


def main():
    files = sorted(glob.glob(os.path.join(HERE, "blocks", "*.json")) + glob.glob(os.path.join(HERE, "blocks", "common_*", "*.json")))
    worst = 0.0
    rows = []
    for f in files:
        blk = json.load(open(f))
        dev, cz, dep = check(blk)
        assert cz == blk["cz"] and dep == blk["cz_depth"], (f, cz, blk["cz"], dep, blk["cz_depth"])
        worst = max(worst, dev)
        rows.append((os.path.relpath(f, HERE), cz, dep, dev))
    assert worst < 1e-9, worst
    # negative controls
    blk = json.load(open(files[0]))
    i = next(j for j, o in enumerate(blk["ops"]) if o[0] == "cz")
    dev_a, _, _ = check(blk, ops=blk["ops"][:i] + blk["ops"][i + 1:])
    other = [P for P in pts if list(P) != blk["constant"]["point"]][0]
    dev_b, _, _ = check(blk, point=other)
    print(f"{len(files)} block files OK, worst max_abs_dev = {worst:.2e}; negative controls: dropped cz -> {dev_a:.3f}, wrong constant -> {dev_b:.3f}")
    json.dump({"n_files": len(files), "worst_dev": worst, "neg_dropped_cz_dev": dev_a, "neg_wrong_constant_dev": dev_b,
               "rows": rows}, open(os.path.join(HERE, "out/s8_independent_check.json"), "w"), indent=1)
    assert dev_a > 0.1 and dev_b > 0.1


if __name__ == "__main__":
    main()
