#!/usr/bin/env python3
"""Goal 4 - HYPOTHESIS test: discrete-log labelling label(kG) = k.

Under that (d-DEPENDENT) labelling, '+[c]G' is x -> x + c (mod r) and '+[c]Q' is x -> x + c*d (mod r): building the
Q-stages requires knowing the secret d.  We cost controlled modular CONSTANT adders on m = n+1 qubits:

  (I)  Beauregard (2003) single-controlled phi-ADD(a) MOD r, Draper (exact) QFT, data register kept in Fourier space
       between stages (no per-stage entry/exit QFT; the data register is never measured).  Qubits: n+1 data, 1 clean
       ancilla, 1 control  = n+3.   Verified exactly (all x < r, ctrl in {0,1}, + random-phase superposition).
  (Ia) same with approximate QFT (rotations below pi/2^k dropped) - NOT exact; fidelity reported.
  (II) published Toffoli-based controlled constant modular adder (RNSL 2017 Table 1, interpolation fit):
       16 n log2(n) - 26.9 n Toffolis, 2n+1 qubits (n dirty ancillas); CZ = Toffolis x {4 (meas.-assisted / relative
       phase, optimistic), 6 (exact Toffoli)} - ESTIMATE, fit not validated at tiny n.
  (III) for small n (4..7) the DL permutation "x -> x+c mod r" is also synthesised with the SAME MMD+qiskit pipeline as
       the lookup oracles (per-gate proxy CZ) for an apples-to-apples encoding comparison.

usage:  python -I g4_dl_label_adders.py   -> out/g4_dl_adders.json
"""
from __future__ import annotations

import json
import math
import os
import random
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from r3lib import BASIS, twoq_depth, heavy_hex, mmd_synthesize, verify_gates, proxy_cost  # noqa: E402

OUT = os.path.join(HERE, "out")
os.makedirs(OUT, exist_ok=True)


def qft_noswap(qc, qs, approx_k=None, inverse=False):
    """Textbook QFT without final swaps: afterwards qubit qs[j] holds |0> + e^{2 pi i x / 2^(j+1)} |1>.
    approx_k: drop controlled rotations with angle < pi / 2^approx_k (approximate QFT)."""
    m = len(qs)
    ops = []
    for j in reversed(range(m)):
        ops.append(("h", j))
        for k in reversed(range(j)):
            if approx_k is not None and (j - k) > approx_k:
                continue
            ops.append(("cp", math.pi / 2 ** (j - k), k, j))
    if inverse:
        ops = ops[::-1]
    for op in ops:
        if op[0] == "h":
            qc.h(qs[op[1]])
        else:
            ang = -op[1] if inverse else op[1]
            qc.cp(ang, qs[op[2]], qs[op[3]])


def phi_add(qc, qs, a, ctrl=None):
    """Add constant a (mod 2^m) in the Fourier basis of qft_noswap: phase 2 pi a / 2^(j+1) on qubit j."""
    m = len(qs)
    for j in range(m):
        ang = (2 * math.pi * a / 2 ** (j + 1)) % (2 * math.pi)
        if abs(ang) < 1e-15 or abs(ang - 2 * math.pi) < 1e-15:
            continue
        if ctrl is None:
            qc.p(ang, qs[j])
        else:
            qc.cp(ang, ctrl, qs[j])


def beauregard_stage(n, r, a, approx_k=None):
    """One semiclassical stage: controlled (x -> x + a mod r) acting on the Fourier-space data register.
    qubits: b[0..n] = 0..n (b[n] = overflow MSB), anc = n+1 (clean |0>), ctl = n+2."""
    from qiskit import QuantumCircuit
    m = n + 1
    b = list(range(m))
    anc, ctl = m, m + 1
    qc = QuantumCircuit(m + 2)
    phi_add(qc, b, a, ctrl=ctl)
    phi_add(qc, b, -r)
    qft_noswap(qc, b, approx_k, inverse=True)
    qc.cx(b[n], anc)
    qft_noswap(qc, b, approx_k)
    phi_add(qc, b, r, ctrl=anc)
    phi_add(qc, b, -a, ctrl=ctl)
    qft_noswap(qc, b, approx_k, inverse=True)
    qc.x(b[n])
    qc.cx(b[n], anc)
    qc.x(b[n])
    qft_noswap(qc, b, approx_k)
    phi_add(qc, b, a, ctrl=ctl)
    return qc


def lower(qc, cm=None, seeds=(1,)):
    from qiskit import transpile
    best = None
    for s in seeds:
        tq = transpile(qc, basis_gates=BASIS, coupling_map=cm, optimization_level=3, seed_transpiler=s,
                       qubits_initially_zero=False)
        key = (tq.count_ops().get("cz", 0), twoq_depth(tq))
        if best is None or key < best[0]:
            best = (key, tq)
    return best[0][0], best[0][1], best[1]


def verify_stage(n, r, a, approx_k=None, sample=None, seed=3):
    """Simulate QFT . stage . QFT^dagger on basis inputs (x<r, ctl) and a random-phase superposition."""
    from qiskit import QuantumCircuit, transpile
    from qiskit_aer import AerSimulator
    m = n + 1
    stage = beauregard_stage(n, r, a, approx_k)
    full = QuantumCircuit(m + 2)
    qft_noswap(full, list(range(m)))
    full.compose(stage, inplace=True)
    qft_noswap(full, list(range(m)), inverse=True)
    full = transpile(full, basis_gates=["u", "cx"], optimization_level=1)
    sim = AerSimulator(method="statevector")
    ctl_bit = 1 << (m + 1)
    inputs = [(x, c) for c in (0, 1) for x in range(r)]
    if sample is not None and sample < len(inputs):
        inputs = random.Random(seed).sample(inputs, sample)
    circs = []
    for x, c in inputs:
        q = QuantumCircuit(m + 2)
        for j in range(m):
            if x >> j & 1:
                q.x(j)
        if c:
            q.x(m + 1)
        q.compose(full, inplace=True)
        q.save_statevector()
        circs.append(q)
    rng = np.random.default_rng(seed)
    psi_in = np.zeros(1 << (m + 2), complex)
    psi_out = np.zeros(1 << (m + 2), complex)
    allin = [(x, c) for c in (0, 1) for x in range(r)]
    amps = np.exp(2j * np.pi * rng.random(len(allin))) / math.sqrt(len(allin))
    for amp, (x, c) in zip(amps, allin):
        psi_in[x | (ctl_bit if c else 0)] = amp
        y = (x + a) % r if c else x
        psi_out[y | (ctl_bit if c else 0)] += amp
    q = QuantumCircuit(m + 2)
    q.initialize(psi_in, list(range(m + 2)))
    q.compose(full, inplace=True)
    q.save_statevector()
    circs.append(q)
    res = sim.run(circs, shots=1).result()
    worst = 0.0
    for i, (x, c) in enumerate(inputs):
        sv = np.asarray(res.get_statevector(i))
        y = (x + a) % r if c else x
        worst = max(worst, 1 - abs(sv[y | (ctl_bit if c else 0)]) ** 2)
    sv = np.asarray(res.get_statevector(len(inputs)))
    fid = abs(np.vdot(psi_out, sv)) ** 2
    return {"ok": bool(worst < 1e-6 and fid > 1 - 1e-6), "n_basis_inputs": len(inputs), "max_basis_infidelity": worst,
            "superposition_fidelity": float(fid)}


def rnsl_ctrl_add_const(n):
    t = 16 * n * math.log2(n) - 26.9 * n
    return {"toffoli_fit": round(t, 1), "qubits": 2 * n + 1, "cz_at_4_per_toffoli": round(4 * t), "cz_at_6_per_toffoli": round(6 * t)}


PKG = {499: ("M8", 9, 12, 1596, 685), 983: ("M9", 10, 13, 1811, 792)}


def main():
    t0 = time.time()
    res = {"description": __doc__, "adders": [], "mmd_dl_vs_lookup": []}
    hh = heavy_hex(5)
    cases = [(11, 4), (19, 5), (59, 6), (113, 7), (241, 8), (499, 9), (983, 10)]
    for r, n in cases:
        dvals = {499: 317, 983: 619, 241: 173, 113: 73, 59: 37, 19: 12, 11: 7}
        d = dvals[r]
        consts = [pow(2, j, r) for j in reversed(range(n))] + [(pow(2, j) * d) % r for j in reversed(range(n))]
        # cost depends weakly on the constant; lower 3 representative constants exactly, report mean/min/max
        reps = [consts[0], consts[n - 1], consts[n]]
        rows = []
        for a in reps:
            qc = beauregard_stage(n, r, a)
            cz_a, d_a, _ = lower(qc, None, seeds=(1, 2))
            cz_h, d_h, _ = lower(qc, hh, seeds=(1, 2))
            qa = beauregard_stage(n, r, a, approx_k=max(2, math.ceil(math.log2(n)) + 1))
            cza_a, da_a, _ = lower(qa, None)
            ver = verify_stage(n, r, a, sample=None if n <= 9 else 600)
            vera = verify_stage(n, r, a, approx_k=max(2, math.ceil(math.log2(n)) + 1), sample=300)
            rows.append({"a": a, "exact_all_to_all": {"cz": cz_a, "depth2q": d_a}, "exact_heavy_hex_d5": {"cz": cz_h, "depth2q": d_h},
                         "aqft_all_to_all": {"cz": cza_a, "depth2q": da_a, "approx_k": max(2, math.ceil(math.log2(n)) + 1)},
                         "verify_exact": ver, "verify_aqft": vera})
            print(r, n, a, rows[-1], flush=True)
        stages = 2 * n
        ent = {"r": r, "n": n, "qubits_total": n + 3, "d_used_for_Q_constants": d, "stage_constants": consts,
               "lowered_representatives": rows}
        mean = lambda key, f: sum(rw[key][f] for rw in rows) / len(rows)  # noqa: E731
        ent["per_stage_mean"] = {"exact_all_to_all_cz": mean("exact_all_to_all", "cz"), "exact_all_to_all_d2": mean("exact_all_to_all", "depth2q"),
                                 "exact_heavy_hex_cz": mean("exact_heavy_hex_d5", "cz"), "exact_heavy_hex_d2": mean("exact_heavy_hex_d5", "depth2q"),
                                 "aqft_all_to_all_cz": mean("aqft_all_to_all", "cz")}
        ent["rnsl_toffoli_ctrl_add_const_modp"] = rnsl_ctrl_add_const(n)
        ent["per_run_2n_stages"] = {k: v * stages for k, v in ent["per_stage_mean"].items()}
        if r in PKG:
            ms, _, mcm, cz_claim, d_claim = PKG[r]
            ent["package"] = {"milestone": ms, "mcm_per_run": mcm, "claimed_cz_per_run": cz_claim, "claimed_depth2q_per_run": d_claim,
                              "claimed_cz_per_stage": round(cz_claim / mcm, 1)}
            ent["per_run_at_pkg_mcm"] = {k: v * mcm for k, v in ent["per_stage_mean"].items()}
            ent["per_run_at_pkg_mcm"]["rnsl_cz_4"] = mcm * ent["rnsl_toffoli_ctrl_add_const_modp"]["cz_at_4_per_toffoli"]
            ent["per_run_at_pkg_mcm"]["rnsl_cz_6"] = mcm * ent["rnsl_toffoli_ctrl_add_const_modp"]["cz_at_6_per_toffoli"]
        res["adders"].append(ent)

    # (III) DL permutation via MMD vs lookup (same proxy model), small n
    for r, n in cases[:4]:
        d = {11: 7, 19: 12, 59: 37, 113: 73}[r]
        consts = [pow(2, j, r) for j in reversed(range(n))] + [(pow(2, j) * d) % r for j in reversed(range(n))]
        costs = []
        for c in consts:
            N = 1 << n
            f = np.arange(N)
            f[:r] = (np.arange(r) + c) % r
            best = None
            for bid in (True, False):
                for red in (False, True):
                    g = mmd_synthesize(f, n, bid, red)
                    assert verify_gates(g, f, n)
                    pc = proxy_cost(g, n, spare=0)
                    best = pc if best is None else min(best, pc)
            costs.append(best)
        res["mmd_dl_vs_lookup"].append({"r": r, "n": n, "dl_mmd_proxy_cz_per_stage_mean": sum(costs) / len(costs),
                                        "dl_mmd_proxy_cz_min": min(costs), "dl_mmd_proxy_cz_max": max(costs)})
        print("MMD DL", r, n, res["mmd_dl_vs_lookup"][-1], flush=True)
    res["elapsed_s"] = round(time.time() - t0, 1)
    with open(os.path.join(OUT, "g4_dl_adders.json"), "w") as fh:
        json.dump(res, fh, indent=1)


if __name__ == "__main__":
    main()
