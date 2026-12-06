#!/usr/bin/env python3
"""w1a_lib.py - shared helpers for R6/W1a (policy L-direct, controlled translations c-pi_C in lexicographic labels).

Imports (read-only) from earlier verified tracks:
  r1lib (R1): unitary_of / apply_1q / apply_cz (little-endian, local qubits 0..4), EC arithmetic for E(F_7).
  r3lib (R3): Curve, MMD synthesis, controlled_oracle_circuit.
Nothing here computes or uses d = log_G(Q): constants are given as public points C = [k]G (a-stages) or [2^j]Q (b-stages);
the lookup table pi_C is built from EC addition with C only.
"""
from __future__ import annotations

import itertools
import json
import math
import os
import sys
from collections import deque

import numpy as np

R1 = "/Users/topamini/code/양자연구/research/r1_qasm_audit"
R3 = "/Users/topamini/code/양자연구/research/r3_oracle_resources"
for _p in (R1, R3):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import r1lib  # noqa: E402
import r3lib  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
PY = "/Users/topamini/code/양자연구/.venv/bin/python"

# ----------------------------------------------------------------------------- curve, labels, constants
CURVE = r3lib.Curve(7, 2, 6, G=(1, 3))
assert CURVE.r == 11 and CURVE.n == 4
LABEL = dict(CURVE.label)          # point -> lexicographic label (O = None -> 0)
POINT = {v: k for k, v in LABEL.items()}
G = (1, 3)
assert [POINT[i] for i in range(1, 11)] == [(1, 3), (1, 4), (2, 2), (2, 5), (3, 2), (3, 5), (4, 1), (4, 6), (5, 1), (5, 6)]


def kG(k):
    return CURVE.mul(k % 11, G)


def pi_used(C):
    """pi_C on used labels 0..10 (list of 11 ints): pi(label P) = label(P + C)."""
    return [LABEL[CURVE.add(POINT[l], C)] for l in range(11)]


def full_table(C, completion):
    """16-entry permutation: used labels by EC translation, labels 11..15 by `completion` (tuple of 5 images)."""
    f = pi_used(C) + list(completion)
    assert sorted(f) == list(range(16))
    return f


COMPLETIONS = [tuple(p) for p in itertools.permutations(range(11, 16))]  # 120


def perm_sign(f):
    seen = [False] * len(f)
    s = 0
    for i in range(len(f)):
        if not seen[i]:
            j, L = i, 0
            while not seen[j]:
                seen[j] = True
                j = f[j]
                L += 1
            s += L - 1
    return -1 if s % 2 else 1


# k -> constant name / point; both a-stage ([2^j]G) and b-stage ([2^j]Q) constants are some [k]G, k = 1..10.
CONSTS = {k: {"k": k, "name": f"[{k}]G", "point": list(kG(k)), "label": LABEL[kG(k)]} for k in range(1, 11)}

# ----------------------------------------------------------------------------- layouts
LAYOUTS = {
    "T5": {"edges": [(0, 1), (1, 2), (1, 3), (3, 4)], "control": 1, "reg_pos": [0, 2, 3, 4]},
    "path5": {"edges": [(0, 1), (1, 2), (2, 3), (3, 4)], "control": 2, "reg_pos": [0, 1, 3, 4]},
}
for _L in LAYOUTS.values():
    _L["edgeset"] = {tuple(sorted(e)) for e in _L["edges"]}


def coupling_map(layout):
    from qiskit.transpiler import CouplingMap
    es = LAYOUTS[layout]["edges"]
    return CouplingMap([list(e) for e in es] + [[b, a] for a, b in es])


def assignments(layout):
    """All 24 register-bit -> physical-qubit assignments: list of [q_bit0, q_bit1, q_bit2, q_bit3]."""
    return [list(p) for p in itertools.permutations(LAYOUTS[layout]["reg_pos"])]


# ----------------------------------------------------------------------------- ops utilities
NATIVE = {"rz", "sx", "x", "cz"}


def ops_from_qiskit(tq):
    """Physical-qubit ops list from a transpiled circuit (5 physical qubits).  Global phase is dropped (allowed)."""
    ops = []
    for ins in tq.data:
        name = ins.operation.name
        qs = [tq.find_bit(q).index for q in ins.qubits]
        if name == "rz":
            ops.append(("rz", qs[0], float(ins.operation.params[0])))
        elif name in ("sx", "x"):
            ops.append((name, qs[0]))
        elif name == "cz":
            ops.append(("cz", qs[0], qs[1]))
        elif name in ("barrier", "delay", "id"):
            continue
        else:
            raise ValueError(f"non-native op {name}")
    return ops


def cz_count(ops):
    return sum(1 for o in ops if o[0] == "cz")


def cz_depth(ops, nq=5):
    lvl = [0] * nq
    for o in ops:
        if o[0] == "cz":
            m = max(lvl[o[1]], lvl[o[2]]) + 1
            lvl[o[1]] = lvl[o[2]] = m
    return max(lvl)


def inverse_ops(ops):
    """Exact inverse (up to a global phase) in the native set: rz(t)->rz(-t), sx -> rz(pi) sx rz(pi), x->x, cz->cz."""
    out = []
    for o in reversed(ops):
        if o[0] == "rz":
            out.append(("rz", o[1], -o[2]))
        elif o[0] == "sx":
            out += [("rz", o[1], math.pi), ("sx", o[1]), ("rz", o[1], math.pi)]
        else:
            out.append(o)
    return out


def ops_to_qiskit(ops, nq=5):
    from qiskit import QuantumCircuit
    qc = QuantumCircuit(nq)
    for o in ops:
        if o[0] == "rz":
            qc.rz(o[2], o[1])
        elif o[0] == "sx":
            qc.sx(o[1])
        elif o[0] == "x":
            qc.x(o[1])
        elif o[0] == "cz":
            qc.cz(o[1], o[2])
        else:
            raise ValueError(o)
    return qc


def simplify_1q(ops, nq=5):
    """Re-optimise single-qubit runs (Optimize1qGatesDecomposition to rz/sx/x) without touching CZs."""
    from qiskit.transpiler import PassManager
    from qiskit.transpiler.passes import Optimize1qGatesDecomposition
    qc = ops_to_qiskit(ops, nq)
    pm = PassManager([Optimize1qGatesDecomposition(basis=["rz", "sx", "x"])])
    return ops_from_qiskit(pm.run(qc))


# ----------------------------------------------------------------------------- exact verification (SPEC section 2)

def check_native_and_edges(ops, layout):
    es = LAYOUTS[layout]["edgeset"]
    for o in ops:
        if o[0] not in NATIVE:
            return False, f"non-native {o}"
        if o[0] == "cz" and tuple(sorted((o[1], o[2]))) not in es:
            return False, f"cz off-edge {o}"
        for q in o[1:3 if o[0] == "cz" else 2]:
            if not (0 <= int(q) < 5):
                return False, f"bad qubit {o}"
    return True, "ok"


def verify_block(ops, C, layout, register_qubits, control=None, tol=1e-8):
    """Exact 32x32 check of |c>|f> -> e^{i phi}|c>|pi_C^c(f)> for used labels f <= 10 (lexicographic frame, identity in/out),
    with ONE global phase for all 32 basis states; labels 11..15 may be permuted among themselves (per control value),
    never mixed with used labels.  Returns dict(ok, max_abs_dev, completion_c0, completion_c1, phase)."""
    control = LAYOUTS[layout]["control"] if control is None else control
    ok_e, msg = check_native_and_edges(ops, layout)
    if not ok_e:
        return {"ok": False, "reason": msg}
    U = r1lib.unitary_of(ops, 5)
    pu = pi_used(C)
    rq = list(register_qubits)

    def enc(c, f):
        x = c << control
        for i in range(4):
            if f >> i & 1:
                x |= 1 << rq[i]
        return x

    # read off the permutation realised by U
    expected = np.zeros((32, 32), dtype=complex)
    comp = {0: [None] * 5, 1: [None] * 5}
    for c in (0, 1):
        for f in range(16):
            x = enc(c, f)
            col = U[:, x]
            if f <= 10:
                g = pu[f] if c else f
                y = enc(c, g)
            else:
                y = int(np.argmax(np.abs(col)))
                # decode y; must keep c and land on an unused label
                cy = y >> control & 1
                gy = sum(((y >> rq[i]) & 1) << i for i in range(4))
                if cy != c or gy <= 10 or enc(cy, gy) != y:
                    return {"ok": False, "reason": f"unused label {f} (c={c}) mapped to state {y}"}
                comp[c][f - 11] = gy
            expected[y, x] = 1.0
    for c in (0, 1):
        if sorted(comp[c]) != list(range(11, 16)):
            return {"ok": False, "reason": f"completion c={c} not a permutation: {comp[c]}"}
    # one global phase: phi from the largest overlap
    tr = np.vdot(expected.ravel(), U.ravel())
    ph = tr / abs(tr) if abs(tr) > 1e-12 else 1.0
    dev = float(np.max(np.abs(U - ph * expected)))
    return {"ok": bool(dev < tol), "max_abs_dev": dev, "completion_c0": comp[0], "completion_c1": comp[1],
            "global_phase_rad": float(np.angle(ph))}


# ----------------------------------------------------------------------------- placement restoration

def swap_route(layout, cur, want):
    """Shortest sequence of edge swaps turning arrangement `cur` (tuple: phys -> virtual) into `want`."""
    es = LAYOUTS[layout]["edges"]
    cur, want = tuple(cur), tuple(want)
    if cur == want:
        return []
    prev = {cur: None}
    dq = deque([cur])
    while dq:
        s = dq.popleft()
        for (a, b) in es:
            t = list(s)
            t[a], t[b] = t[b], t[a]
            t = tuple(t)
            if t not in prev:
                prev[t] = (s, (a, b))
                if t == want:
                    path = []
                    while prev[t] is not None:
                        s0, e = prev[t]
                        path.append(e)
                        t = s0
                    return path[::-1]
                dq.append(t)
    raise RuntimeError("unreachable")


# ----------------------------------------------------------------------------- block JSON

def stage_label(reg, j):
    return f"{reg}{j}"


def write_block_json(path, ops, k, layout, register_qubits, ver, generator, policy="L-direct", stage=None,
                     key_d=None, extra=None):
    C = kG(k)
    blk = {
        "policy": policy,
        "key_d": key_d,
        "stage": stage,
        "constant": {"name": f"[{k}]G", "point": list(C)},
        "layout": layout,
        "control": LAYOUTS[layout]["control"],
        "register_qubits": [int(q) for q in register_qubits],
        "frame_in": list(range(16)),
        "frame_out": list(range(16)),
        "ops": [[o[0], int(o[1]), float(o[2])] if o[0] == "rz" else ([o[0], int(o[1]), int(o[2])] if o[0] == "cz" else [o[0], int(o[1])]) for o in ops],
        "cz": cz_count(ops),
        "cz_depth": cz_depth(ops),
        "verified": {"max_abs_dev": ver["max_abs_dev"], "method": "exact 32x32 unitary (r1lib.unitary_of), all 32 basis states, one global phase; "
                     "used labels exact, labels 11..15 permuted among themselves",
                     "completion_c0": ver["completion_c0"], "completion_c1": ver["completion_c1"]},
        "generator": generator,
    }
    if extra:
        blk.update(extra)
    with open(path, "w") as fh:
        json.dump(blk, fh, indent=1)
    return blk


def load_block_ops(blk):
    out = []
    for o in blk["ops"]:
        if o[0] == "rz":
            out.append(("rz", int(o[1]), float(o[2])))
        elif o[0] == "cz":
            out.append(("cz", int(o[1]), int(o[2])))
        else:
            out.append((o[0], int(o[1])))
    return out


# ----------------------------------------------------------------------------- lowering of a high-level circuit
BASIS = ["cz", "rz", "sx", "x"]


def lower_hl(qc, layout, assign, seeds=(1,), opt=3, C=None, verify=True):
    """Lower a 5-virtual-qubit circuit (virtual 0..3 = label bits 0..3, virtual 4 = control) onto `layout` with
    register bit i placed on physical assign[i] and the control on the layout's control qubit.
    Any net routing permutation is undone with edge swaps followed by a routing-free re-optimisation, so the block
    ends in its starting placement.  Returns best (fewest CZ, then CZ depth) verified result or None."""
    from qiskit import transpile
    cm = coupling_map(layout)
    ctrl = LAYOUTS[layout]["control"]
    init = [int(a) for a in assign] + [ctrl]
    best = None
    for s in seeds:
        tq = transpile(qc, basis_gates=BASIS, coupling_map=cm, optimization_level=opt, seed_transpiler=s,
                       initial_layout=init, qubits_initially_zero=False)
        lay = tq.layout
        final = lay.final_index_layout() if lay is not None else init
        ops = ops_from_qiskit(tq)
        nswap = 0
        if list(final) != init:
            cur = [None] * 5
            want = [None] * 5
            for v, p in enumerate(final):
                cur[p] = v
            for v, p in enumerate(init):
                want[p] = v
            path = swap_route(layout, cur, want)
            nswap = len(path)
            qc2 = ops_to_qiskit(ops)
            for (a, b) in path:
                qc2.swap(a, b)
            tq2 = transpile(qc2, basis_gates=BASIS, coupling_map=cm, optimization_level=opt, seed_transpiler=s,
                            initial_layout=list(range(5)), routing_method="none", qubits_initially_zero=False)
            f2 = tq2.layout.final_index_layout() if tq2.layout is not None else list(range(5))
            if list(f2) != list(range(5)):
                continue
            ops = ops_from_qiskit(tq2)
        key = (cz_count(ops), cz_depth(ops))
        if best is not None and key >= best["key"]:
            continue
        rec = {"key": key, "ops": ops, "seed": s, "restore_swaps": nswap, "assign": list(assign)}
        if verify and C is not None:
            v = verify_block(ops, C, layout, assign)
            if not v["ok"]:
                rec["verify_fail"] = v
                continue
            rec["ver"] = v
        best = rec
    return best


def polish(ops, layout, C, assign, seeds=(1, 2, 3), rounds=3):
    """Routing-free re-optimisation passes (opt level 3 on the already-mapped circuit); keeps a result only if it
    verifies exactly and does not increase (CZ, CZ depth)."""
    from qiskit import transpile
    cm = coupling_map(layout)
    best = (cz_count(ops), cz_depth(ops), ops)
    for _ in range(rounds):
        improved = False
        for s in seeds:
            tq = transpile(ops_to_qiskit(best[2]), basis_gates=BASIS, coupling_map=cm, optimization_level=3, seed_transpiler=s,
                           initial_layout=list(range(5)), routing_method="none", qubits_initially_zero=False)
            f = tq.layout.final_index_layout() if tq.layout is not None else list(range(5))
            if list(f) != list(range(5)):
                continue
            o2 = ops_from_qiskit(tq)
            key = (cz_count(o2), cz_depth(o2))
            if key < best[:2] and verify_block(o2, C, layout, assign)["ok"]:
                best = (key[0], key[1], o2)
                improved = True
        if not improved:
            break
    return best[2]
