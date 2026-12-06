#!/usr/bin/env python3
"""R4 / Goal 3 (optional) - an independent, straightforward reversible modular adder on 4+4+2 qubits.

(a, b, z=0, c=0) -> (a, (a+b) mod p, 0, 0) for a, b in 0..p-1, p in {11, 13}.  Wires: a = q0..q3, b = q4..q7, z = q8, c = q9.
  1. Cuccaro ripple-carry adder (carry-in ancilla c, high bit z): (z,b) <- a + b
  2. flag c <- [(z,b) >= p]                       (constant comparator, multi-controlled X with polarities)
  3. controlled constant add of 16-p to b (mod 16) when c = 1, then clear z with z ^= c AND [b >= 16-p]
  4. uncompute c with a Cuccaro comparator: c ^= [b < a]  (z used as clean carry-in)
Executed: exhaustive classical check on all p^2 canonical inputs (+ ancilla return), gate counts by type, and a CZ count
from Qiskit transpile (basis cz/rz/sx/x, optimization_level=3, all-to-all, MCX decomposed by Qiskit without extra
ancilla). This is ONE construction (an upper bound for comparison), not an optimum.
The package's claimed 59G/129CZ (F11) and 65G/153CZ (F13) adders are not supplied, so they cannot be checked.
Run: .venv/bin/python -I m3_modadder_construction.py     (writes out/m3_modadder.json)
"""
from __future__ import annotations

import json
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
A, B, Z, C = [0, 1, 2, 3], [4, 5, 6, 7], 8, 9


def MCX(ctrls, t):
    """ctrls: list of (qubit, polarity) ; polarity 1 = control on |1>, 0 = on |0>."""
    return ("MCX", tuple(ctrls), t)


def cx(c, t):
    return MCX([(c, 1)], t)


def ccx(a, b, t):
    return MCX([(a, 1), (b, 1)], t)


def maj(x, y, z):
    return [cx(z, y), cx(z, x), ccx(x, y, z)]


def uma(x, y, z):
    return [ccx(x, y, z), cx(z, x), cx(x, y)]


def cuccaro_add():
    g = maj(C, B[0], A[0]) + maj(A[0], B[1], A[1]) + maj(A[1], B[2], A[2]) + maj(A[2], B[3], A[3])
    g += [cx(A[3], Z)]
    g += uma(A[2], B[3], A[3]) + uma(A[1], B[2], A[2]) + uma(A[0], B[1], A[1]) + uma(C, B[0], A[0])
    return g


def ge_const_terms(nbits_vals, K, width_bits):
    """Disjoint product terms (as polarity lists over b bits) for [b >= K], b given as bit wires (LSB first)."""
    terms = []
    n = len(width_bits)
    # standard: b >= K  <=>  exists i: b_i=1, K_i=0, and higher bits equal to K's
    for i in range(n - 1, -1, -1):
        if (K >> i) & 1:
            continue
        t = [(width_bits[i], 1)]
        for j in range(n - 1, i, -1):
            t.append((width_bits[j], (K >> j) & 1))
        terms.append(t)
    terms.append([(width_bits[j], (K >> j) & 1) for j in range(n - 1, -1, -1)])  # b == K
    return terms


def construction(p):
    g = cuccaro_add()
    # 2. c <- [(z,b) >= p] ; (z,b) <= 2p-2 < 32. 5-bit comparison with constant p.
    for t in ge_const_terms(None, p, B + [Z]):
        g.append(MCX(t, C))
    # 3a. controlled add K = 16-p to b (mod 16): for each set bit j of K, controlled increment of b[j..3]
    K = 16 - p
    for j in range(4):
        if (K >> j) & 1:
            for top in range(3, j - 1, -1):  # carry chain from the top bit down
                ctrls = [(C, 1)] + [(B[i], 1) for i in range(j, top)]
                g.append(MCX(ctrls, B[top]))
    # 3b. clear z: z ^= c AND [b >= 16-p]
    for t in ge_const_terms(None, K, B):
        g.append(MCX([(C, 1)] + t, Z))
    # 4. c ^= [b < a]  <=>  carry-out of a + ~b ; z is a clean carry-in
    g += [MCX([], B[i]) for i in range(4)]  # X on b
    chain = maj(Z, B[0], A[0]) + maj(A[0], B[1], A[1]) + maj(A[1], B[2], A[2]) + maj(A[2], B[3], A[3])
    g += chain + [cx(A[3], C)] + list(reversed(chain))
    g += [MCX([], B[i]) for i in range(4)]
    return g


def simulate(g, x):
    for _, ctrls, t in g:
        if all(((x >> q) & 1) == pol for q, pol in ctrls):
            x ^= 1 << t
    return x


def count(g):
    cnt = {}
    for _, ctrls, _t in g:
        k = len(ctrls)
        name = {0: "X", 1: "CX", 2: "CCX"}.get(k, f"C{k}X")
        cnt[name] = cnt.get(name, 0) + 1
    neg = sum(1 for _, ctrls, _t in g for q, pol in ctrls if pol == 0)
    return cnt, neg


def transpile_cz(g):
    from qiskit import QuantumCircuit, transpile
    from qiskit.circuit.library import MCXGate
    qc = QuantumCircuit(10)
    for _, ctrls, t in g:
        if not ctrls:
            qc.x(t)
            continue
        ctrl_state = "".join(str(pol) for _, pol in reversed(ctrls))
        qc.append(MCXGate(len(ctrls), ctrl_state=ctrl_state), [q for q, _ in ctrls] + [t])
    best = None
    for seed in range(5):
        tq = transpile(qc, basis_gates=["cz", "rz", "sx", "x"], optimization_level=3, seed_transpiler=seed)
        c = tq.count_ops().get("cz", 0)
        d = tq.depth(filter_function=lambda i: i.operation.num_qubits == 2)
        if best is None or c < best[0]:
            best = (c, d)
    return {"cz": best[0], "depth_2q": best[1]}


def main():
    res = {}
    for p, claim in ((11, {"gates": 59, "cz": 129}), (13, {"gates": 65, "cz": 153})):
        g = construction(p)
        ok, anc = True, True
        for a in range(p):
            for b in range(p):
                x = sum(((a >> i) & 1) << A[i] for i in range(4)) | sum(((b >> i) & 1) << B[i] for i in range(4))
                y = simulate(g, x)
                ya = sum(((y >> A[i]) & 1) << i for i in range(4))
                yb = sum(((y >> B[i]) & 1) << i for i in range(4))
                if ya != a or yb != (a + b) % p:
                    ok = False
                if (y >> Z) & 1 or (y >> C) & 1:
                    anc = False
        cnt, neg = count(g)
        nct_cz_if_ccx6 = cnt.get("CX", 0) + 6 * cnt.get("CCX", 0)
        res[f"p{p}"] = {"truth_table_all_p2_inputs": ok, "ancillas_returned_to_0": anc, "gates_total": len(g),
                        "counts": cnt, "negative_controls_(each_needs_2_X)": neg,
                        "qiskit_transpiled": transpile_cz(g), "claimed": claim,
                        "arith_possible_(CCX,CX,X)_decompositions_of_claim": [
                            (k, claim["cz"] - 6 * k, claim["gates"] - k - (claim["cz"] - 6 * k))
                            for k in range(0, 40)
                            if claim["cz"] - 6 * k >= 0 and claim["gates"] - k - (claim["cz"] - 6 * k) >= 0]}
        print(p, json.dumps(res[f"p{p}"]))
    (HERE / "out").mkdir(exist_ok=True)
    (HERE / "out" / "m3_modadder.json").write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
