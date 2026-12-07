"""faults.py -- OWN fault / noise-family transforms on record laws P (256 cells, x = 16 u + v), shared by the stub
runtime (chain end-to-end runs) and the vectorised campaign emulation (t5).  No producer code.

Families (definitions follow kf_gap/stress/RESULTS.md section 1.2 and the V-eval4 H8 list, re-implemented here):
  cellmap mixes   Q = (1 - eps) P + eps * push(P, g), g: cell -> cell
      copy:C      v <- C u mod 16 (C = 1 copy_id, 15 copy_neg = mirror, 10 copy_mul10, 2 copy_mul2)
      copy:rev    v <- 4-bit reverse of u
      map:a,b     v <- a u + b mod 16
      vneg        v <- -v mod 16                      (construction C1 / C2 kind)
      u5          u <- 5 u + 5 mod 16
      vplus5      v <- v + 5 mod 16                   (construction C4)
      point0      x <- 0 (leak to |00>)
  exact-law families (kf_gap/stress exact npz, key-indexed): n3_all, n3_cross, n2f_all, n2f_cross at a grid eps
Scopes: all PUBs (common mode), targets only, key-dependent (circuit-dependent: keys not in the KAT set), KF only,
Job B slots (submitted positions) only.
"""
from __future__ import annotations

import numpy as np

U = np.arange(256) >> 4
V = np.arange(256) & 15


def _rev4(x):
    return ((x & 1) << 3) | ((x & 2) << 1) | ((x & 4) >> 1) | ((x & 8) >> 3)


def cellmap(name):
    """name -> integer array g (256,) of target cells."""
    if name.startswith("copy:"):
        a = name.split(":")[1]
        if a == "rev":
            return 16 * U + _rev4(U)
        C = int(a)
        return 16 * U + (C * U) % 16
    if name.startswith("map:"):
        a, b = (int(t) for t in name.split(":")[1].split(","))
        return 16 * U + (a * U + b) % 16
    if name == "vneg":
        return 16 * U + (-V) % 16
    if name == "u5":
        return 16 * ((5 * U + 5) % 16) + V
    if name == "vplus5":
        return 16 * U + (V + 5) % 16
    if name in ("transpose", "msb", "rev8", "rot8p", "rot8m"):
        r = U + 16 * V                                   # 8-bit record: bit i = ca[i] (i < 4), bit 4+i = cb[i]
        if name == "transpose":
            r2 = V + 16 * U
        elif name == "msb":
            r2 = _rev4(U) + 16 * _rev4(V)
        elif name == "rev8":
            r2 = sum(((r >> i) & 1) << (7 - i) for i in range(8))
        elif name == "rot8p":
            r2 = ((r << 1) | (r >> 7)) & 255
        else:
            r2 = ((r >> 1) | (r << 7)) & 255
        return 16 * (r2 & 15) + (r2 >> 4)
    if name == "point0":
        return np.zeros(256, dtype=np.int64)
    raise ValueError(name)


def push(P, g):
    out = np.zeros(256)
    np.add.at(out, g, P)
    return out


def mix(P, name, eps):
    P = np.asarray(P, float)
    return (1.0 - eps) * P + eps * push(P, cellmap(name))


def flip_bits(P, f):
    """independent record-bit flips with probability f on each of the 8 bits."""
    if f <= 0:
        return np.asarray(P, float)
    Q = np.asarray(P, float)
    for b in range(8):
        Q = (1 - f) * Q + f * Q[np.arange(256) ^ (1 << (b if b < 4 else b))]
    return Q


def normalise(P):
    P = np.clip(np.asarray(P, float), 0.0, None)
    return P / P.sum()


def sample_cells(P, n, rng):
    """n i.i.d. cells from law P (row order = draw order)."""
    c = np.cumsum(normalise(P))
    c[-1] = 1.0
    return np.searchsorted(c, rng.random(n), side="right").astype(np.int64)
