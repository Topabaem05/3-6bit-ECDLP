"""V-synth independent verification library (R6 / M4 redesign).

Written from scratch for the adversarial verifier; it does NOT import r1lib, dmsim, r3lib or any
producer code.  Conventions follow SPEC section 3: local qubits 0..4, little-endian (basis index bit q
= qubit q), ops ('rz', q, theta) ('sx', q) ('x', q) ('cz', a, b).

Unitary builder: tensor/einsum propagation of all 32 basis columns at once (a different code path
from r1lib.unitary_of, which applies 2x2 / diagonal updates on index slices).
"""
from __future__ import annotations

import math
import numpy as np

# ---------------------------------------------------------------- curve E: y^2 = x^3 + 2x + 6 over F_7
PMOD, CA, CB = 7, 2, 6
O = None


def on_curve(P):
    if P is None:
        return True
    x, y = P
    return (y * y - (x ** 3 + CA * x + CB)) % PMOD == 0


def inv_mod(a, m=PMOD):
    a %= m
    for t in range(1, m):
        if (a * t) % m == 1:
            return t
    raise ZeroDivisionError(a)


def add(P, Q):
    if P is None:
        return Q
    if Q is None:
        return P
    x1, y1 = P
    x2, y2 = Q
    if x1 == x2 and (y1 + y2) % PMOD == 0:
        return None
    if P == Q:
        lam = (3 * x1 * x1 + CA) * inv_mod(2 * y1) % PMOD
    else:
        lam = (y2 - y1) * inv_mod(x2 - x1) % PMOD
    x3 = (lam * lam - x1 - x2) % PMOD
    y3 = (lam * (x1 - x3) - y1) % PMOD
    return (x3, y3)


def mul(k, P):
    R = None
    for _ in range(k):
        R = add(R, P)
    return R


def double_n(P, n):
    """[2^n]P by repeated doubling (no scalar multiples of G needed)."""
    R = P
    for _ in range(n):
        R = add(R, R)
    return R


AFFINE = sorted((x, y) for x in range(PMOD) for y in range(PMOD) if on_curve((x, y)))
assert len(AFFINE) == 10
LABEL_OF = {None: 0}
for i, P in enumerate(AFFINE):
    LABEL_OF[P] = i + 1
POINT_OF = {v: k for k, v in LABEL_OF.items()}
G = (1, 3)
assert on_curve(G)


def translation(C):
    """pi_C as a list over labels 0..10: label(P_l + C)."""
    return [LABEL_OF[add(POINT_OF[l], C)] for l in range(11)]


def as_point(p):
    if p is None:
        return None
    return (int(p[0]), int(p[1]))


# ---------------------------------------------------------------- layouts
EDGES = {
    "T5": {frozenset(e) for e in [(0, 1), (1, 2), (1, 3), (3, 4)]},
    "path5": {frozenset(e) for e in [(0, 1), (1, 2), (2, 3), (3, 4)]},
}

# ---------------------------------------------------------------- gates
_SX = 0.5 * np.array([[1 + 1j, 1 - 1j], [1 - 1j, 1 + 1j]], dtype=complex)
_X = np.array([[0, 1], [1, 0]], dtype=complex)


def _rz(t):
    return np.array([[np.exp(-0.5j * t), 0], [0, np.exp(0.5j * t)]], dtype=complex)


N = 5


def unitary(ops, n=N):
    """32x32 unitary of a native op list via einsum on a rank-(n+1) tensor.

    Tensor T has axes (q_{n-1}, ..., q_0, column).  Qubit q lives on axis n-1-q.
    """
    dim = 1 << n
    T = np.eye(dim, dtype=complex).reshape((2,) * n + (dim,))
    letters = "abcdefghij"[: n + 1]
    for op in ops:
        name = op[0]
        if name in ("rz", "sx", "x"):
            q = int(op[1])
            M = _rz(float(op[2])) if name == "rz" else (_SX if name == "sx" else _X)
            ax = n - 1 - q
            src = letters
            dst = letters[:ax] + "z" + letters[ax + 1:]
            T = np.einsum("z" + letters[ax] + "," + src + "->" + dst.replace("z", "Z"),
                          M.reshape(2, 2)[:, :].T.T, T) if False else _apply1(T, M, ax)
        elif name == "cz":
            a, b = int(op[1]), int(op[2])
            if a == b:
                raise ValueError("cz on identical qubits")
            idx = [slice(None)] * (n + 1)
            idx[n - 1 - a] = 1
            idx[n - 1 - b] = 1
            T[tuple(idx)] *= -1.0
        else:
            raise ValueError(f"non-native op {op!r}")
    return T.reshape(dim, dim)


def _apply1(T, M, ax):
    # contract M (out,in) with axis ax of T, put result back on axis ax
    T2 = np.tensordot(M, T, axes=([1], [ax]))  # new axis 0 = out
    return np.moveaxis(T2, 0, ax)


# ---------------------------------------------------------------- op-list checks
def check_ops(ops, layout):
    """Return (problems, cz_count, cz_depth)."""
    problems = []
    edges = EDGES[layout]
    depth = [0] * N
    cz = 0
    for i, op in enumerate(ops):
        name = op[0]
        if name not in ("rz", "sx", "x", "cz"):
            problems.append(f"op{i}: non-native {name}")
            continue
        if name == "cz":
            if len(op) != 3:
                problems.append(f"op{i}: bad arity")
                continue
            a, b = op[1], op[2]
            if not (isinstance(a, int) and isinstance(b, int)) or not (0 <= a < N and 0 <= b < N):
                problems.append(f"op{i}: bad qubits {op}")
                continue
            if frozenset((a, b)) not in edges:
                problems.append(f"op{i}: cz({a},{b}) not on a {layout} edge")
            cz += 1
            d = max(depth[a], depth[b]) + 1
            depth[a] = depth[b] = d
        else:
            want = 3 if name == "rz" else 2
            if len(op) != want:
                problems.append(f"op{i}: bad arity {op}")
                continue
            q = op[1]
            if not isinstance(q, int) or not (0 <= q < N):
                problems.append(f"op{i}: bad qubit {op}")
            if name == "rz" and not math.isfinite(float(op[2])):
                problems.append(f"op{i}: non-finite angle")
    return problems, cz, max(depth)


# ---------------------------------------------------------------- SPEC section 2 / section 8 check
def basis_index(c, f, control, rq):
    x = c << control
    for i in range(4):
        if (f >> i) & 1:
            x |= 1 << rq[i]
    return x


def split_index(x, control, rq):
    c = (x >> control) & 1
    f = 0
    for i in range(4):
        f |= ((x >> rq[i]) & 1) << i
    return c, f


def spec_check(U, C, control, rq, frame_in, frame_out, domain=None, tol=1e-9):
    """Check a stage block unitary against SPEC section 2 (domain=None) or section 8 (domain = labels).

    Returns dict with ok flag, max deviation, global phase, completion info and problems.
    Section 2: all 32 columns: used columns map exactly, dc columns permute among dc states,
    control preserved, ONE global phase over all 32 columns.
    Section 8: only the 2|domain| columns (c, frame label in domain) are constrained, ONE phase.
    """
    problems = []
    if sorted([control] + list(rq)) != [0, 1, 2, 3, 4]:
        return {"ok": False, "problems": ["control/register qubits are not a partition of 0..4"]}
    if sorted(frame_in) != list(range(16)) or sorted(frame_out) != list(range(16)):
        return {"ok": False, "problems": ["frame is not a permutation of 0..15"]}
    pi = translation(C)
    inv_out = [0] * 16
    for f, l in enumerate(frame_out):
        inv_out[l] = f
    targets = {}  # column -> expected row (or None for dc to be determined)
    cols = []
    for x in range(32):
        c, f = split_index(x, control, rq)
        l = frame_in[f]
        if domain is not None:
            if l in domain:
                lp = pi[l] if c else l
                targets[x] = basis_index(c, inv_out[lp], control, rq)
                cols.append(x)
            continue
        if l <= 10:
            lp = pi[l] if c else l
            targets[x] = basis_index(c, inv_out[lp], control, rq)
        else:
            # completion: map to the dominant row; must be dc state with same control
            y = int(np.argmax(np.abs(U[:, x])))
            cy, fy = split_index(y, control, rq)
            if cy != c:
                problems.append(f"dc column {x}: control changed")
            if frame_out[fy] <= 10:
                problems.append(f"dc column {x}: mixes with used label {frame_out[fy]}")
            targets[x] = y
        cols.append(x)
    # one global phase: phase estimate from the sum of target entries
    s = sum(U[targets[x], x] for x in cols)
    phi = float(np.angle(s)) if abs(s) > 1e-12 else 0.0
    ph = np.exp(1j * phi)
    maxdev = 0.0
    for x in cols:
        col = U[:, x].copy()
        col[targets[x]] -= ph
        maxdev = max(maxdev, float(np.max(np.abs(col))))
    # completion permutation must be a bijection on dc states
    completion = {}
    if domain is None:
        rows = [targets[x] for x in cols]
        if len(set(rows)) != 32:
            problems.append("column targets are not a permutation")
        for c in (0, 1):
            m = {}
            for f in range(16):
                if frame_in[f] >= 11:
                    x = basis_index(c, f, control, rq)
                    cy, fy = split_index(targets[x], control, rq)
                    m[frame_in[f]] = frame_out[fy]
            completion[c] = m
    ok = (maxdev < tol) and not problems
    return {"ok": ok, "max_abs_dev": maxdev, "global_phase": phi, "problems": problems,
            "completion": completion, "targets": targets, "constrained_columns": len(cols)}


def domain_D(m_a, k):
    """D_k for a-stage k of m_a stages, computed from G only (SPEC section 8)."""
    step = 1 << (m_a - k)
    pts = []
    P = None
    stepP = mul(step, G)
    for j in range(1 << k):
        pts.append(P)
        P = add(P, stepP)
    return sorted(LABEL_OF[p] for p in pts)


def a_constant(m_a, k):
    return double_n(G, m_a - 1 - k)
