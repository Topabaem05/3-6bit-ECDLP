#!/usr/bin/env python3
"""endtoend.py - end-to-end checks of a chain of R-variant a-stage blocks (one layout, one register assignment).

(1) Branch-state check (own simulator): the semiclassical a-register circuit (H, block, phase corrections, H, measure,
    conditional X reset; SPEC section 0 / package QASM pattern) is run with the R-variant blocks and, separately, with the
    IDEAL full controlled-translation permutation (32x32, identity completion).  For every measurement record the
    unnormalised branch state must agree up to ONE global phase for all records -> max deviation reported.
(2) Distribution check (r1 dmsim.run_statevector_branches, independent code path): the a-record marginal equals the ideal
    P(u) = (1/r) sum_k F_{M_a}(k/r - u/M_a) (TVD reported).
Only public data (G and its multiples) is used.
"""
from __future__ import annotations

import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import w1c_lib as L  # noqa: E402
import r1lib  # noqa: E402
import dmsim  # noqa: E402

H_OPS = lambda q: [("rz", q, math.pi / 2), ("sx", q), ("rz", q, math.pi / 2)]  # noqa: E731


def ideal_block_matrix(st, layout, rq):
    """Exact full controlled translation by C (lexicographic labels, labels 11..15 fixed) as a 32x32 permutation."""
    ctrl = L.LAYOUTS[layout]["control"]
    C = st["C"]
    pi = [L.LABEL[L.add(L.POINT[l], C)] for l in range(11)] + list(range(11, 16))
    U = np.zeros((32, 32))
    used = set()
    for c in (0, 1):
        for f in range(16):
            x = L.enc(c, f, ctrl, rq)
            y = L.enc(c, pi[f] if c else f, ctrl, rq)
            U[y, x] = 1
            used.add(x)
    # spectator qubit (none: 5 qubits = control + 4 register)
    assert len(used) == 32
    return U.astype(complex)


def circuit_ops(blocks_ops, m_a, ctrl):
    """r1lib/dmsim ops for the a-register only: stages s = 0..m_a-1 with block ops blocks_ops[s]."""
    ops = []
    for s in range(m_a):
        ops += H_OPS(ctrl)
        ops += list(blocks_ops[s])
        for t in range(s):
            ops.append(("if", ("ca", t), [("rz", ctrl, -math.pi / 2 ** (s - t))]))
        ops += H_OPS(ctrl)
        ops.append(("measure", ctrl, ("ca", s)))
        ops.append(("if", ("ca", s), [("x", ctrl)]))
    return ops


def branch_states(stage_units, m_a, ctrl):
    """Own simulator: stage_units[s] is a 32x32 matrix for the block of stage s.  Returns {record: state}."""
    def mat_of(ops):
        return r1lib.unitary_of(ops, 5)
    Hm = mat_of(H_OPS(ctrl))
    Xm = mat_of([("x", ctrl)])
    states = {0: np.eye(32, dtype=complex)[:, 0]}
    for s in range(m_a):
        new = {}
        for rec, psi in states.items():
            psi = Hm @ psi
            psi = stage_units[s] @ psi
            corr = [("rz", ctrl, -math.pi / 2 ** (s - t)) for t in range(s) if rec >> t & 1]
            if corr:
                psi = mat_of(corr) @ psi
            psi = Hm @ psi
            sel = (np.arange(32) >> ctrl) & 1
            for b in (0, 1):
                ph = psi * (sel == b)
                if b:
                    ph = Xm @ ph
                new[rec | (b << s)] = ph
        states = new
    return states


def ideal_marginal(m_a, r=11):
    M = 2 ** m_a
    return np.array([sum(r1lib.fejer(M, k / r - u / M) for k in range(r)) / r for u in range(M)])


def check_chain(blocks_ops, m_a, layout, rq):
    ctrl = L.LAYOUTS[layout]["control"]
    sts = L.stages(m_a)
    mine = branch_states([r1lib.unitary_of(o, 5) for o in blocks_ops], m_a, ctrl)
    ideal = branch_states([ideal_block_matrix(st, layout, rq) for st in sts], m_a, ctrl)
    # one global phase over all records
    num = sum(np.vdot(ideal[k], mine[k]) for k in ideal)
    ph = num / abs(num)
    dev = max(float(np.max(np.abs(mine[k] - ph * ideal[k]))) for k in ideal)
    norm_check = sum(float(np.vdot(v, v).real) for v in mine.values())
    # dmsim distribution
    probs = dmsim.run_statevector_branches(circuit_ops(blocks_ops, m_a, ctrl))
    M = 2 ** m_a
    marg = np.zeros(M)
    for rec in range(256):
        marg[rec & (M - 1)] += probs[rec]
        if probs[rec] > 1e-14:
            assert rec >> m_a == 0
    tvd = 0.5 * float(np.abs(marg - ideal_marginal(m_a)).sum())
    # register support after the a-stages equals D_{m_a} = {[j]G : j < 2^m_a}
    supp = set()
    for v in mine.values():
        for idx in np.nonzero(np.abs(v) > 1e-9)[0]:
            lab = sum(((idx >> rq[i]) & 1) << i for i in range(4))
            supp.add(int(lab))
    expect = sorted({L.LABEL[L.kG(j)] for j in range(2 ** m_a)})
    return {"branch_max_abs_dev_vs_ideal": dev, "global_phase_rad": float(np.angle(ph)), "total_prob": norm_check,
            "a_marginal_tvd_vs_ideal": tvd, "final_register_support": sorted(supp), "expected_support": expect,
            "support_ok": sorted(supp) == expect, "n_records": len(mine)}
