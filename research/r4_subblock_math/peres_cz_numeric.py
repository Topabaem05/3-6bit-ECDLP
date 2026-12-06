#!/usr/bin/env python3
"""R4 / Goal 1 supplement - NUMERICAL EVIDENCE (not proof) on the CZ count of the Peres gate.
The proof of min CZ(Peres) = 5 is in m1_adder_real_gates.py (Shende-Markov reduction + explicit 5-CNOT circuit).
Here: for k CZ gates on 3 qubits (every placement sequence over pairs {01,02,12}) interleaved with arbitrary U3 layers,
maximise |Tr(V^dag U)|/8 by BFGS from random starts. Peres with k=4 should stay < 1; Peres with k=5 (NC-derived
placement) should reach 1. Toffoli with k=5 as a known-negative control (Shende-Markov: 6 needed).
Run: .venv/bin/python -I peres_cz_numeric.py [budget_sec]   (writes out/peres_cz_numeric.json)
"""
from __future__ import annotations

import itertools
import json
import pathlib
import sys
import time

import numpy as np
from scipy.optimize import minimize

HERE = pathlib.Path(__file__).resolve().parent
PAIRS = [(0, 1), (0, 2), (1, 2)]


def u3(t, p, l):
    c, s = np.cos(t / 2), np.sin(t / 2)
    return np.array([[c, -np.exp(1j * l) * s], [np.exp(1j * p) * s, np.exp(1j * (p + l)) * c]])


def kron3(a, b, c):  # little-endian: qubit0 = a (least significant)
    return np.kron(c, np.kron(b, a))


CZD = {}
for (i, j) in PAIRS:
    d = np.ones(8, complex)
    for x in range(8):
        if (x >> i) & 1 and (x >> j) & 1:
            d[x] = -1
    CZD[(i, j)] = d


def perm(f):
    M = np.zeros((8, 8), complex)
    for x in range(8):
        M[f(x), x] = 1
    return M


CCX = perm(lambda x: x ^ ((((x >> 0) & 1) & ((x >> 1) & 1)) << 2))
CX01 = perm(lambda x: x ^ (((x >> 0) & 1) << 1))
PERES = CX01 @ CCX


def build(params, struct):
    k = len(struct)
    P = params.reshape(k + 1, 3, 3)
    U = kron3(*(u3(*P[0, q]) for q in range(3)))
    for i, pr in enumerate(struct):
        U = CZD[pr][:, None] * U
        U = kron3(*(u3(*P[i + 1, q]) for q in range(3))) @ U
    return U


def best_fid(target, struct, restarts, rng):
    best = 0.0
    for _ in range(restarts):
        x0 = rng.uniform(-np.pi, np.pi, 9 * (len(struct) + 1))
        f = lambda x: 1 - abs(np.trace(target.conj().T @ build(x, struct))) / 8
        r = minimize(f, x0, method="BFGS", options={"maxiter": 400, "gtol": 1e-10})
        best = max(best, 1 - r.fun)
        if best > 1 - 1e-9:
            break
    return best


def main():
    budget = float(sys.argv[1]) if len(sys.argv) > 1 else 240.0
    rng = np.random.default_rng(7)
    t0 = time.time()
    res = {"note": "numerical evidence only; proof in m1_adder_real_gates.py"}
    # positive control: Peres with the NC-derived 5-CNOT placement b-t, a-t, b-t, a-t, a-b  (a=0,b=1,t=2)
    res["peres_k5_nc_placement_best_fidelity"] = best_fid(PERES, [(1, 2), (0, 2), (1, 2), (0, 2), (0, 1)], 20, rng)
    # Peres k=4: all 81 placements
    k4 = {}
    for struct in itertools.product(PAIRS, repeat=4):
        if time.time() - t0 > budget:
            break
        k4["-".join(f"{a}{b}" for a, b in struct)] = best_fid(PERES, list(struct), 3, rng)
    res["peres_k4_structures_tried"] = len(k4)
    res["peres_k4_max_fidelity"] = max(k4.values()) if k4 else None
    res["peres_k4_all_81_tried"] = len(k4) == 81
    # negative control: Toffoli with the same 5-placement (Toffoli needs 6)
    res["toffoli_k5_nc_placement_best_fidelity"] = best_fid(CCX, [(1, 2), (0, 2), (1, 2), (0, 2), (0, 1)], 10, rng)
    res["sec"] = round(time.time() - t0, 1)
    (HERE / "out").mkdir(exist_ok=True)
    (HERE / "out" / "peres_cz_numeric.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
