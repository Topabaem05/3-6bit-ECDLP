"""vlib: helpers for the ADVERSARIAL re-verification of track R1.

Written independently of r1lib.py / dmsim.py (no import from them, no shared code).
Different code paths on purpose:
  * the QASM is loaded with qiskit.qasm3 (24-qubit circuit), qubits are mapped with
    circuit.find_bit(), and stage unitaries come from qiskit.quantum_info.Operator
    (r1 used a hand-written regex parser and numpy kernels);
  * local qubit order is DIFFERENT from r1: local 0 = $3 (control), 1 = $2, 2 = $4,
    3 = $16, 4 = $23 (r1 used 0=$2, 1=$3, 2=$4, 3=$16, 4=$23);
  * the ideal Shor-ECDLP distribution is computed from QPE amplitudes
    A(u) = (1/M) sum_j exp(2 pi i j (phi - u/M)) instead of the Fejer closed form.
The original package file is only READ.
"""
from __future__ import annotations

import math
import os
import re

import numpy as np

ORIG_QASM = ("/Users/topamini/code/양자연구/original/shor_ecdlp_m1_m9_carbon_verified/"
             "quantum_circuits_and_decoders/heron_r2_gate_exact_ef7_d7.qasm")
HERE = os.path.dirname(os.path.abspath(__file__))
LOCAL_OF_PHYS = {3: 0, 2: 1, 4: 2, 16: 3, 23: 4}   # control first
PHYS_OF_LOCAL = {v: k for k, v in LOCAL_OF_PHYS.items()}
REG_LOCAL = [1, 2, 3, 4]                            # register qubits $2,$4,$16,$23

# --------------------------------------------------------------- curve arithmetic
PMOD, ACO, BCO = 7, 2, 6


def pts_on_curve():
    return [(x, y) for x in range(PMOD) for y in range(PMOD) if (y * y - x ** 3 - ACO * x - BCO) % PMOD == 0]


def add(P, Q):
    """Affine addition; None = point at infinity (independent re-implementation)."""
    if P is None:
        return Q
    if Q is None:
        return P
    if P[0] == Q[0] and (P[1] + Q[1]) % PMOD == 0:
        return None
    if P == Q:
        num, den = 3 * P[0] ** 2 + ACO, 2 * P[1]
    else:
        num, den = Q[1] - P[1], Q[0] - P[0]
    lam = num * pow(den % PMOD, PMOD - 2, PMOD) % PMOD   # Fermat inverse
    x3 = (lam * lam - P[0] - Q[0]) % PMOD
    return (x3, (lam * (P[0] - x3) - P[1]) % PMOD)


def mul(k, P):
    R = None
    for _ in range(k):
        R = add(R, P)
    return R


G = (1, 3)
R_ORD = 11


# --------------------------------------------------------------- QASM loading via qiskit
def patched_text():
    """Return (patched_text, n_replaced, changed_line_numbers). Line-based patch, only in
    lines whose stripped form starts with 'if (' and contains '== 1)'."""
    src = open(ORIG_QASM, encoding="utf-8").read()
    lines = src.split("\n")
    changed = []
    for i, ln in enumerate(lines):
        s = ln.strip()
        if s.startswith("if (") and "== 1)" in s:
            lines[i] = ln.replace("== 1)", "== true)")
            changed.append(i + 1)
    return "\n".join(lines), len(changed), changed


def load_qiskit():
    from qiskit import qasm3
    txt, _, _ = patched_text()
    return qasm3.loads(txt)


def flatten(qc):
    """Flatten the loaded circuit into a list of items using LOCAL qubit indices:
       ('u', name, params, [q...])         unitary gate
       ('m', q, clbit_name)                measurement, clbit_name like 'ca[0]'
       ('if', clbit_name, [items...])      body of an if (only unitary items)
    """
    def cname(cl):
        loc = qc.find_bit(cl)
        reg, idx = loc.registers[0]
        return f"{reg.name}[{idx}]"

    def lq(q, circ):
        return LOCAL_OF_PHYS[circ.find_bit(q).index]

    items = []
    for inst in qc.data:
        op = inst.operation
        if op.name == "measure":
            items.append(("m", lq(inst.qubits[0], qc), cname(inst.clbits[0])))
        elif op.name == "if_else":
            cond = op.condition
            assert cond[1] in (1, True)
            body = op.blocks[0]
            assert op.blocks[1] is None if len(op.blocks) > 1 else True
            sub = []
            for bi in body.data:
                # qubits of the body map to the outer instruction's qubits positionally
                outer = [inst.qubits[body.find_bit(q).index] for q in bi.qubits]
                sub.append(("u", bi.operation.name, [float(p) for p in bi.operation.params],
                            [LOCAL_OF_PHYS[qc.find_bit(q).index] for q in outer]))
            items.append(("if", cname(cond[0]), sub))
        elif op.name in ("barrier",):
            continue
        else:
            items.append(("u", op.name, [float(p) for p in op.params], [lq(q, qc) for q in inst.qubits]))
    return items


def circuit_of(uitems, n=5):
    from qiskit import QuantumCircuit
    c = QuantumCircuit(n)
    for _, name, params, qs in uitems:
        getattr(c, name)(*params, *qs)
    return c


def operator_of(uitems, n=5):
    from qiskit.quantum_info import Operator
    return Operator(circuit_of(uitems, n)).data


# --------------------------------------------------------------- ideal distribution
def qpe_prob(phi, M=16):
    j = np.arange(M)
    u = np.arange(M)
    A = np.exp(2j * np.pi * np.outer(phi - u / M, j)).sum(axis=1) / M
    return np.abs(A) ** 2


def ideal(d, r=R_ORD, M=16):
    P = np.zeros((M, M))
    for k in range(r):
        P += np.outer(qpe_prob(k / r, M), qpe_prob(((k * d) % r) / r, M)) / r
    return P


def tvd(a, b):
    return 0.5 * float(np.abs(np.asarray(a, float) - np.asarray(b, float)).sum())


TAU = math.log(1e6) + math.log(R_ORD - 1)
