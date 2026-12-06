#!/usr/bin/env python3
"""w1c_lib.py - shared helpers for R6/W1c (R-variant a-stages: exact only on the reachable domain D_k).

Only public data is used: the curve, G and points [k]G derived from G by EC arithmetic.  Q and d are never used.
Imports (read-only): r1lib (R1) for unitary_of / EC arithmetic / lexicographic labels.
Wire convention for logical circuits: wires 0..3 = label bits b0..b3, wire 4 = control c.
"""
from __future__ import annotations

import itertools
import json
import math
import os
import sys

import numpy as np

R1 = "/Users/topamini/code/양자연구/research/r1_qasm_audit"
if R1 not in sys.path:
    sys.path.insert(0, R1)
import r1lib  # noqa: E402

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
G = (1, 3)
LABEL = dict(r1lib.LABEL_OF)          # point -> lexicographic label (None = O -> 0)
POINT = dict(r1lib.POINT_OF)
assert [POINT[i] for i in range(1, 11)] == [(1, 3), (1, 4), (2, 2), (2, 5), (3, 2), (3, 5), (4, 1), (4, 6), (5, 1), (5, 6)]


def kG(k):
    return r1lib.ec_mul(k % 11, G)


def add(P, Q):
    return r1lib.ec_add(P, Q)


def stages(m_a):
    """List of dicts for a-stages k = 0..m_a-1: constant C_k = [2^(m_a-1-k)]G, domain D_k = {[j 2^(m_a-k)]G : j < 2^k}.
    Everything is derived from G by EC addition/doubling only."""
    out = []
    for k in range(m_a):
        ck = 2 ** (m_a - 1 - k)
        C = kG(ck)
        step = kG(2 ** (m_a - k))
        D = []
        P = None
        for j in range(2 ** k):
            D.append(P)
            P = add(P, step)
        dom = [LABEL[P] for P in D]
        img = [LABEL[add(P, C)] for P in D]
        out.append({"m_a": m_a, "k": k, "stage": f"a{k}", "c_mult": ck, "C": C, "C_label": LABEL[C],
                    "domain": dom, "image": img, "dom_mults": [(j * 2 ** (m_a - k)) % 11 for j in range(2 ** k)]})
    return out


def target_pairs(st):
    """Domain columns as (input_wordvalue, output_wordvalue) over 5 logical wires (bit 4 = control)."""
    pr = []
    for c in (0, 1):
        for l, t in zip(st["domain"], st["image"]):
            pr.append(((c << 4) | l, (c << 4) | (t if c else l)))
    return pr


# ----------------------------------------------------------------------------- layouts
LAYOUTS = {
    "T5": {"edges": [(0, 1), (1, 2), (1, 3), (3, 4)], "control": 1, "reg_pos": [0, 2, 3, 4]},
    "path5": {"edges": [(0, 1), (1, 2), (2, 3), (3, 4)], "control": 2, "reg_pos": [0, 1, 3, 4]},
}
for _L in LAYOUTS.values():
    _L["edgeset"] = {tuple(sorted(e)) for e in _L["edges"]}


def assignments(layout):
    return [list(p) for p in itertools.permutations(LAYOUTS[layout]["reg_pos"])]


# ----------------------------------------------------------------------------- ops utilities
def cz_count(ops):
    return sum(1 for o in ops if o[0] == "cz")


def cz_depth(ops, nq=5):
    lvl = [0] * nq
    for o in ops:
        if o[0] == "cz":
            m = max(lvl[o[1]], lvl[o[2]]) + 1
            lvl[o[1]] = lvl[o[2]] = m
    return max(lvl)


def ops_to_json(ops):
    return [[o[0], int(o[1]), float(o[2])] if o[0] == "rz" else ([o[0], int(o[1]), int(o[2])] if o[0] == "cz" else [o[0], int(o[1])]) for o in ops]


def ops_from_json(js):
    out = []
    for o in js:
        if o[0] == "rz":
            out.append(("rz", int(o[1]), float(o[2])))
        elif o[0] == "cz":
            out.append(("cz", int(o[1]), int(o[2])))
        else:
            out.append((o[0], int(o[1])))
    return out


def check_native_and_edges(ops, layout):
    es = LAYOUTS[layout]["edgeset"]
    for o in ops:
        if o[0] not in ("rz", "sx", "x", "cz"):
            return False, f"non-native {o}"
        if o[0] == "cz":
            if tuple(sorted((o[1], o[2]))) not in es:
                return False, f"cz off-edge {o}"
        qs = [o[1], o[2]] if o[0] == "cz" else [o[1]]
        if not all(0 <= int(q) < 5 for q in qs):
            return False, f"bad qubit {o}"
    return True, "ok"


def enc(c, f, control, rq):
    x = c << control
    for i in range(4):
        if f >> i & 1:
            x |= 1 << rq[i]
    return x


def verify_domain_block(ops, st, layout, register_qubits, tol=1e-8, U=None):
    """Exact 32x32 check (SPEC section 2 + section 8 R-variant): for every c in {0,1} and every label l in D_k,
    U |c>|l> = e^{i phi} |c>|pi_C^c(l)>, one phi for all 2|D_k| columns.  Other columns unconstrained.
    Lexicographic frame at input and output (frame_in = frame_out = identity)."""
    ok_e, msg = check_native_and_edges(ops, layout)
    if not ok_e:
        return {"ok": False, "reason": msg}
    control = LAYOUTS[layout]["control"]
    if U is None:
        U = r1lib.unitary_of(ops, 5)
    rq = list(register_qubits)
    amps = []
    for c in (0, 1):
        for l, t in zip(st["domain"], st["image"]):
            x = enc(c, l, control, rq)
            y = enc(c, t if c else l, control, rq)
            amps.append((U[:, x], y))
    ref = amps[0][0][amps[0][1]]
    if abs(ref) < 0.5:
        return {"ok": False, "reason": "first domain column wrong", "max_abs_dev": 1.0}
    ph = ref / abs(ref)
    dev = 0.0
    for col, y in amps:
        e = np.zeros(32, dtype=complex)
        e[y] = ph
        dev = max(dev, float(np.max(np.abs(col - e))))
    return {"ok": bool(dev < tol), "max_abs_dev": dev, "global_phase_rad": float(np.angle(ph)),
            "n_columns": len(amps)}


def write_block_json(path, ops, st, layout, register_qubits, ver, generator, extra=None):
    blk = {
        "policy": "L-direct",
        "variant": "R (reachable-domain exactness, SPEC section 8)",
        "key_d": None,
        "m_a": st["m_a"],
        "stage": st["stage"],
        "constant": {"name": f"[{st['c_mult']}]G", "point": list(st["C"])},
        "domain": list(st["domain"]),
        "domain_points": [list(POINT[l]) if l else None for l in st["domain"]],
        "domain_multiples_of_G": list(st["dom_mults"]),
        "layout": layout,
        "control": LAYOUTS[layout]["control"],
        "register_qubits": [int(q) for q in register_qubits],
        "frame_in": list(range(16)),
        "frame_out": list(range(16)),
        "ops": ops_to_json(ops),
        "cz": cz_count(ops),
        "cz_depth": cz_depth(ops),
        "verified": {"max_abs_dev": ver["max_abs_dev"],
                     "method": "exact 32x32 unitary (r1lib.unitary_of); the 2|D_k| domain columns |c>|l>, l in D_k, "
                               "equal e^{i phi}|c>|pi_C^c(l)> with ONE phi; other columns unconstrained (SPEC section 8)",
                     "global_phase_rad": ver.get("global_phase_rad")},
        "generator": generator,
    }
    if extra:
        blk.update(extra)
    with open(path, "w") as fh:
        json.dump(blk, fh, indent=1)
    return blk


if __name__ == "__main__":
    for m in (2, 3, 4):
        for st in stages(m):
            print(m, st["stage"], "C=", f"[{st['c_mult']}]G", st["C"], "label", st["C_label"],
                  "D=", st["domain"], "->", st["image"], "mults", st["dom_mults"])
