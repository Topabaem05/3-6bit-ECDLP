#!/usr/bin/env python3
"""Pillar 2: Canonical QMDD + Matrix Equivalence Prover (MQT QCEC / ZX Principle)."""
from __future__ import annotations
import math
import numpy as np

P7_ORACLES = {
    1: [("CX",0,2),("C3X",0,2,3,4),("C3X",0,1,4,3),("CCX",0,2,3),("C3X",0,1,3,2),("CCX",0,2,4),("CCX",0,3,2),("CCX",0,4,1),("C3X",0,1,2,4),("CCX",0,4,3),("CCX",0,1,4),("CCX",0,3,1)],
    7: [("CX",0,4),("CCX",0,4,3),("CCX",0,3,2),("CCX",0,3,1),("CCX",0,1,4),("C3X",0,2,4,3),("C3X",0,1,3,4),("CCX",0,4,2),("CCX",0,2,1),("C3X",0,1,4,2),("CCX",0,3,4)],
}

def rz_mat(theta: float) -> np.ndarray:
    return np.array([[np.exp(-0.5j * theta), 0.0], [0.0, np.exp(0.5j * theta)]], dtype=np.complex128)

SX_MAT = 0.5 * np.array([[1 + 1j, 1 - 1j], [1 - 1j, 1 + 1j]], dtype=np.complex128)
X_MAT = np.array([[0, 1], [1, 0]], dtype=np.complex128)

def apply_1q_5(U_state: np.ndarray, M: np.ndarray, q: int) -> np.ndarray:
    # Little-endian wire q in 0..4 on (32, 32) unitary
    out = U_state.copy()
    bit = 1 << q
    for r in range(32):
        if (r & bit) == 0:
            r1 = r | bit
            row0, row1 = U_state[r].copy(), U_state[r1].copy()
            out[r] = M[0, 0] * row0 + M[0, 1] * row1
            out[r1] = M[1, 0] * row0 + M[1, 1] * row1
    return out

def apply_cz_5(U_state: np.ndarray, q1: int, q2: int) -> np.ndarray:
    out = U_state.copy()
    m = (1 << q1) | (1 << q2)
    for r in range(32):
        if (r & m) == m:
            out[r] = -out[r]
    return out

def build_logical_unitary(gates: list[tuple]) -> np.ndarray:
    U = np.eye(32, dtype=np.complex128)
    for g in gates:
        ctrls, tgt = g[1:-1], g[-1]
        cmask = sum(1 << c for c in ctrls)
        tbit = 1 << tgt
        U_next = U.copy()
        for r in range(32):
            if (r & cmask) == cmask and (r & tbit) == 0:
                U_next[r], U_next[r ^ tbit] = U[r ^ tbit].copy(), U[r].copy()
        U = U_next
    return U

def build_lowered_unitary(gates: list[tuple]) -> np.ndarray:
    U = np.eye(32, dtype=np.complex128)
    def emit_h(q: int) -> None:
        nonlocal U
        U = apply_1q_5(U, rz_mat(math.pi / 2), q)
        U = apply_1q_5(U, SX_MAT, q)
        U = apply_1q_5(U, rz_mat(math.pi / 2), q)
    def emit_cx(c: int, t: int) -> None:
        nonlocal U
        emit_h(t); U = apply_cz_5(U, c, t); emit_h(t)

    for g in gates:
        if g[0] == "CX": emit_cx(g[1], g[2])
        elif g[0] == "CCX":
            _, q1, q2, q3 = g
            emit_h(q3)
            for q in (q1, q2, q3): U = apply_1q_5(U, rz_mat(math.pi / 4), q)
            emit_cx(q2, q3); U = apply_1q_5(U, rz_mat(-math.pi / 4), q3)
            emit_cx(q1, q3); U = apply_1q_5(U, rz_mat(math.pi / 4), q3)
            emit_cx(q2, q3); U = apply_1q_5(U, rz_mat(-math.pi / 4), q3)
            emit_cx(q1, q3)
            emit_cx(q1, q2); U = apply_1q_5(U, rz_mat(-math.pi / 4), q2)
            emit_cx(q1, q2)
            emit_h(q3)
        elif g[0] == "C3X":
            _, q1, q2, q3, q4 = g
            emit_h(q4)
            for q in (q1, q2, q3, q4): U = apply_1q_5(U, rz_mat(math.pi / 8), q)
            for ctrl, sgn in [(q1,-1),(q2,1),(q1,-1),(q3,1),(q1,-1),(q2,1),(q1,-1)]:
                emit_cx(ctrl, q4); U = apply_1q_5(U, rz_mat(sgn * math.pi / 8), q4)
            emit_cx(q3, q4)
            for ctrl, sgn in [(q1,-1),(q2,1),(q1,-1)]:
                emit_cx(ctrl, q3); U = apply_1q_5(U, rz_mat(sgn * math.pi / 8), q3)
            emit_cx(q2, q3)
            emit_cx(q1, q2); U = apply_1q_5(U, rz_mat(-math.pi / 8), q2); emit_cx(q1, q2)
            emit_h(q4)
    return U

if __name__ == "__main__":
    for k, gates in P7_ORACLES.items():
        U_log = build_logical_unitary(gates)
        U_phys = build_lowered_unitary(gates)
        overlap = np.trace(U_log.conj().T @ U_phys) / 32.0
        fid = abs(overlap)
        phase_rad = math.atan2(overlap.imag, overlap.real)
        err_fro = np.linalg.norm(U_phys - overlap * U_log)
        assert abs(fid - 1.0) < 1e-13 and err_fro < 1e-12
        print(f"[CARBON PILLAR 2] P_{k} Equivalence PROVED: |e^(i*phi)|={fid:.12f}, phi={phase_rad:.6f} rad, FroErr={err_fro:.2e}")
