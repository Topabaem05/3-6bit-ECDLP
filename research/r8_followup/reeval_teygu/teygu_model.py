"""Shared model code for the RE-TEYGU re-evaluation (our own code, not TEYGU's).

Everything here is re-derived from the text of TEYGU's run_live_ibm_stage8_metal.py
(git blob 58138ff66b252b7b2721768abcd9891c191177a8, commit 8e8210f), which was read as
text and never executed.  The functions below are independent re-implementations.

Conventions (from the TEYGU text, lines 111-136 and 410-430):
  7 measured qubits, Qiskit little-endian.  val = int(bitstring, 2).
  u  = val & 3        (register "a", 2 qubits, after inverse QFT_4)
  v  = (val >> 2) & 3 (register "b", 2 qubits, after inverse QFT_4)
  st = (val >> 4) & 7 (point register, label = enumeration order of E(F_13) points)
Decoder (lines 139-165): per key d, template T_d(u,v); T_d[0,0] := 0;
  ts_d = 0.85*T_d + 0.15/16 ; score_d = sum_cells emp(u,v) * log(ts_d + 1e-12),
  emp over shots with st < 7 and (u,v) != (0,0); argmax with first-max tie-break (d = 1..6).
"""
from __future__ import annotations

import math

import numpy as np

P_FIELD = 13
MA = 4  # 2-qubit register a
MB = 4  # 2-qubit register b
N_ORDER = 7
KEYS = list(range(1, N_ORDER))
CELLS15 = [(u, v) for u in range(MA) for v in range(MB) if not (u == 0 and v == 0)]


# ---------------------------------------------------------------- curve
def ec_points(p: int = P_FIELD):
    pts = [None]
    for x in range(p):
        rhs = (x * x * x + 7) % p
        for y in range(p):
            if (y * y) % p == rhs:
                pts.append((x, y))
    return pts


def ec_add(P, Q, p: int = P_FIELD):
    if P is None:
        return Q
    if Q is None:
        return P
    x1, y1 = P
    x2, y2 = Q
    if x1 == x2 and (y1 + y2) % p == 0:
        return None
    if P == Q:
        lam = (3 * x1 * x1) * pow(2 * y1, -1, p) % p
    else:
        lam = (y2 - y1) * pow(x2 - x1, -1, p) % p
    x3 = (lam * lam - x1 - x2) % p
    return (x3, (lam * (x1 - x3) - y1) % p)


def ec_mul(k: int, P, p: int = P_FIELD):
    R = None
    for _ in range(k):
        R = ec_add(R, P, p)
    return R


# ---------------------------------------------------------------- ideal law (own statevector)
def ideal_joint_law(d: int) -> np.ndarray:
    """Return P[u, v, st] (4 x 4 x 8) of the TEYGU Exp-1 circuit for key d.

    Own re-simulation of the circuit described in the text: |a>|[a]G> (a = 0..3) prepared,
    H on b, controlled +[2^j]Q permutations on the enumerated point labels (label 7 fixed),
    inverse QFT_4 on a and on b (QFT|j> = 1/2 sum_k e^{2 pi i jk/4}|k>, inverse = conj).
    """
    pts = ec_points()
    lab = {pt: i for i, pt in enumerate(pts)}
    G = pts[1]
    Q = ec_mul(d, G)
    psi = np.zeros((MA, MB, 8), dtype=complex)
    for a in range(MA):
        s = lab[ec_mul(a, G)]
        for b in range(MB):
            psi[a, b, s] = 0.5 * 0.5  # 1/sqrt(4) for a, H^{x2} on b gives 1/2
    for j in range(2):
        S = ec_mul(1 << j, Q)
        perm = np.arange(8)
        for i in range(7):
            perm[i] = lab[ec_add(pts[i], S)]
        new = psi.copy()
        for a in range(MA):
            for b in range(MB):
                if (b >> j) & 1:
                    new[a, b, :] = 0
                    for i in range(8):
                        new[a, b, perm[i]] += psi[a, b, i]
        psi = new
    k = np.arange(4)
    Finv = np.exp(-2j * math.pi * np.outer(k, k) / 4) / 2.0  # inverse QFT_4 matrix [out, in]
    psi = np.einsum("ua,abs->ubs", Finv, psi)
    psi = np.einsum("vb,ubs->uvs", Finv, psi)
    P = np.abs(psi) ** 2
    return P


# ---------------------------------------------------------------- TEYGU template / decoder (re-implemented)
def teygu_templates() -> dict:
    """Re-implementation of build_collision_templates(N=7, Ma=4, Mb=4) from the text."""
    templates = {}
    for d in KEYS:
        amp = np.zeros((N_ORDER, MA, MB), dtype=complex)
        for a in range(MA):
            for b in range(MB):
                amp[(a + b * d) % N_ORDER, a, b] = 1.0 / math.sqrt(MA * MB)
        qft = np.fft.ifft2(amp, axes=(1, 2), norm="ortho")
        templates[d] = np.sum(np.abs(qft) ** 2, axis=0)
    return templates


def teygu_logtemplates(templates: dict) -> dict:
    """f_d(u,v) = log(0.85*T_d' + 0.15/16 + 1e-12) with T_d'[0,0] = 0 (as in decode_remnants_ml)."""
    out = {}
    for d in KEYS:
        t = templates[d].copy()
        t[0, 0] = 0.0
        ts = 0.85 * t + 0.15 / (MA * MB)
        out[d] = np.log(ts + 1e-12)
    return out


def f_matrix(logt: dict) -> np.ndarray:
    """15 x 6 matrix F[c, d-1] = f_d(cell c) over the 15 cells (u,v) != (0,0)."""
    F = np.zeros((len(CELLS15), len(KEYS)))
    for ci, (u, v) in enumerate(CELLS15):
        for di, d in enumerate(KEYS):
            F[ci, di] = logt[d][u, v]
    return F


def decode_counts(counts15: np.ndarray, F: np.ndarray) -> np.ndarray:
    """argmax_d sum_c counts[c] f_d(c); first-max tie-break (np.argmax) -> key index 1..6.
    counts15 shape (..., 15).  Normalisation by n_f does not change the argmax."""
    sc = counts15 @ F
    return np.argmax(sc, axis=-1) + 1


def filtered_uv_law(P: np.ndarray) -> np.ndarray:
    """Law of (u,v) given st < 7 and (u,v) != (0,0), as a 15-vector over CELLS15."""
    m = P[:, :, :7].sum(axis=2)
    q = np.array([m[u, v] for (u, v) in CELLS15])
    return q / q.sum()


def kl(p: np.ndarray, q: np.ndarray) -> float:
    m = p > 0
    return float(np.sum(p[m] * np.log(p[m] / q[m])))


def chernoff_information(p: np.ndarray, q: np.ndarray, grid: int = 2001) -> float:
    best = 0.0
    for lam in np.linspace(0.0, 1.0, grid):
        val = -math.log(float(np.sum(p ** lam * q ** (1 - lam))))
        best = max(best, val)
    return best


def mutual_information(joint: np.ndarray) -> float:
    """I(X;Y) in nats for a 2-D joint array."""
    j = joint / joint.sum()
    px = j.sum(axis=1, keepdims=True)
    py = j.sum(axis=0, keepdims=True)
    m = j > 0
    return float(np.sum(j[m] * np.log(j[m] / (px @ py)[m])))


def growth_rate(Y_vals: np.ndarray, probs: np.ndarray, thetas: np.ndarray) -> tuple[float, float]:
    """max over theta grid of E[log(1 + theta Y)]; returns (rate, argmax theta)."""
    best, bt = -np.inf, None
    for th in thetas:
        r = float(np.sum(probs * np.log1p(th * Y_vals)))
        if r > best:
            best, bt = r, float(th)
    return best, bt


THETA_GRID = np.geomspace(0.05, 0.95, 12)  # same shape as our frozen rule-S grid
