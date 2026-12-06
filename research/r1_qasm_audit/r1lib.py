"""r1lib: self-contained helpers for track R1 (QASM audit).

Nothing here imports or executes code from the original package. The QASM file is
only read as text and parsed by a small, restricted parser written for the subset
of OpenQASM 3 that the file uses (rz, sx, x, cz, measure, if-blocks).
"""
from __future__ import annotations

import ast
import math
import operator
import os
import re
from functools import lru_cache

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ORIG_PKG = "/Users/topamini/code/양자연구/original/shor_ecdlp_m1_m9_carbon_verified"
ORIG_QASM = os.path.join(ORIG_PKG, "quantum_circuits_and_decoders", "heron_r2_gate_exact_ef7_d7.qasm")
PATCH_DIR = os.path.join(HERE, "patched")
PATCHED_QASM = os.path.join(PATCH_DIR, "heron_r2_gate_exact_ef7_d7.patched_bool.qasm")
PATCHED_5Q_QASM = os.path.join(PATCH_DIR, "heron_r2_gate_exact_ef7_d7.patched_bool.remap5q.qasm")

# physical qubit -> local index (little-endian bit position in 32-dim vectors)
PHYS = [2, 3, 4, 16, 23]
IDX = {q: i for i, q in enumerate(PHYS)}
CTRL = IDX[3]  # local index 1

# ----------------------------------------------------------------- safe expression eval
_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
        ast.Div: operator.truediv, ast.USub: operator.neg, ast.UAdd: operator.pos}


def safe_eval(expr: str) -> float:
    def ev(node):
        if isinstance(node, ast.Expression):
            return ev(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return float(node.value)
        if isinstance(node, ast.Name) and node.id == "pi":
            return math.pi
        if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
            return _OPS[type(node.op)](ev(node.left), ev(node.right))
        if isinstance(node, ast.UnaryOp) and type(node.op) in _OPS:
            return _OPS[type(node.op)](ev(node.operand))
        raise ValueError(f"unsupported expression: {expr!r}")
    return ev(ast.parse(expr, mode="eval"))


# ----------------------------------------------------------------- parser
RE_RZ = re.compile(r"^rz\((.+)\)\s+\$(\d+);$")
RE_1Q = re.compile(r"^(sx|x)\s+\$(\d+);$")
RE_CZ = re.compile(r"^cz\s+\$(\d+),\s*\$(\d+);$")
RE_MEAS = re.compile(r"^measure\s+\$(\d+)\s*->\s*(ca|cb)\[(\d)\];$")
RE_IF = re.compile(r"^if\s*\(\s*(ca|cb)\[(\d)\]\s*==\s*(1|true)\s*\)\s*\{$")
RE_STAGE = re.compile(r"^// === Stage (ca|cb)\[(\d)\]: Controlled \+P_(\d+) \((\d+),(\d+)\) ===$")


def parse_qasm(path: str = ORIG_QASM):
    """Return (ops, stages).

    ops: list of tuples
      ('rz', q, theta) ('sx', q) ('x', q) ('cz', q1, q2)   (q = local index 0..4)
      ('measure', q, (reg, i))
      ('if', (reg, i), [ops...])
    stages: list of dicts {reg, i, label, point, op_start, line}
    """
    ops = []
    stages = []
    stack = [ops]
    with open(path, encoding="utf-8") as fh:
        lines = fh.read().split("\n")
    for ln, raw in enumerate(lines, start=1):
        s = raw.strip()
        if not s:
            continue
        m = RE_STAGE.match(s)
        if m:
            stages.append(dict(reg=m.group(1), i=int(m.group(2)), label=int(m.group(3)),
                               point=(int(m.group(4)), int(m.group(5))), op_start=len(ops), line=ln))
            continue
        if s.startswith("//") or s.startswith("OPENQASM") or s.startswith("include") or s.startswith("bit["):
            continue
        m = RE_RZ.match(s)
        if m:
            stack[-1].append(("rz", IDX[int(m.group(2))], safe_eval(m.group(1))))
            continue
        m = RE_1Q.match(s)
        if m:
            stack[-1].append((m.group(1), IDX[int(m.group(2))]))
            continue
        m = RE_CZ.match(s)
        if m:
            stack[-1].append(("cz", IDX[int(m.group(1))], IDX[int(m.group(2))]))
            continue
        m = RE_MEAS.match(s)
        if m:
            stack[-1].append(("measure", IDX[int(m.group(1))], (m.group(2), int(m.group(3)))))
            continue
        m = RE_IF.match(s)
        if m:
            body = []
            stack[-1].append(("if", (m.group(1), int(m.group(2))), body))
            stack.append(body)
            continue
        if s == "}":
            stack.pop()
            continue
        raise ValueError(f"line {ln}: unparsed statement {s!r}")
    assert len(stack) == 1
    return ops, stages


# ----------------------------------------------------------------- matrices
def rz_mat(t):
    return np.array([[np.exp(-0.5j * t), 0], [0, np.exp(0.5j * t)]], dtype=complex)


SX = 0.5 * np.array([[1 + 1j, 1 - 1j], [1 - 1j, 1 + 1j]], dtype=complex)
XM = np.array([[0, 1], [1, 0]], dtype=complex)
HM = np.array([[1, 1], [1, -1]], dtype=complex) / math.sqrt(2)
CZ_DIAG = np.array([1, 1, 1, -1], dtype=complex)


def op_matrix_1q(op):
    if op[0] == "rz":
        return rz_mat(op[2])
    if op[0] == "sx":
        return SX
    if op[0] == "x":
        return XM
    raise ValueError(op)


def apply_1q(U, M, q, n=5):
    """Left-multiply a (2^n x K) matrix (rows = state index) by gate M on qubit q."""
    D = 1 << n
    T = U.reshape([2] * n + [-1])
    ax = n - 1 - q  # little-endian: bit q is axis n-1-q in C-order reshape
    T = np.moveaxis(T, ax, 0)
    sh = T.shape
    T = (M @ T.reshape(2, -1)).reshape(sh)
    T = np.moveaxis(T, 0, ax)
    return T.reshape(D, -1)


def apply_cz(U, q1, q2, n=5):
    idx = np.arange(1 << n)
    mask = ((idx >> q1) & 1) & ((idx >> q2) & 1)
    U = U.copy()
    U[mask == 1] *= -1
    return U


def unitary_of(ops, n=5):
    U = np.eye(1 << n, dtype=complex)
    for op in ops:
        if op[0] == "cz":
            U = apply_cz(U, op[1], op[2], n)
        elif op[0] in ("rz", "sx", "x"):
            U = apply_1q(U, op_matrix_1q(op), op[1], n)
        else:
            raise ValueError(f"non-unitary op in block: {op}")
    return U


# ----------------------------------------------------------------- curve E(F_7): y^2 = x^3 + 2x + 6
P_MOD, A_CO, B_CO = 7, 2, 6
O = None


def on_curve(P):
    if P is None:
        return True
    x, y = P
    return (y * y - (x ** 3 + A_CO * x + B_CO)) % P_MOD == 0


def ec_add(P, Q):
    p = P_MOD
    if P is None:
        return Q
    if Q is None:
        return P
    (x1, y1), (x2, y2) = P, Q
    if x1 == x2 and (y1 + y2) % p == 0:
        return None
    if P == Q:
        lam = (3 * x1 * x1 + A_CO) * pow(2 * y1, -1, p) % p
    else:
        lam = (y2 - y1) * pow(x2 - x1, -1, p) % p
    x3 = (lam * lam - x1 - x2) % p
    y3 = (lam * (x1 - x3) - y1) % p
    return (x3, y3)


def ec_mul(k, P):
    R = None
    A = P
    while k > 0:
        if k & 1:
            R = ec_add(R, A)
        A = ec_add(A, A)
        k >>= 1
    return R


def curve_points():
    pts = [(x, y) for x in range(P_MOD) for y in range(P_MOD) if on_curve((x, y))]
    return sorted(pts)  # lexicographic by (x, y)


# Hypothesised label encoding: 0 = O, 1..10 = lexicographic points
LEX_POINTS = curve_points()
LABEL_OF = {None: 0}
LABEL_OF.update({P: i + 1 for i, P in enumerate(LEX_POINTS)})
POINT_OF = {v: k for k, v in LABEL_OF.items()}
G_PT = (1, 3)
R_ORDER = 11


# ----------------------------------------------------------------- Shor-ECDLP ideal distribution
def fejer(M, x):
    f = x - round(x)
    if abs(f) < 1e-15:
        return 1.0
    return (math.sin(math.pi * M * f) / (M * math.sin(math.pi * f))) ** 2


@lru_cache(maxsize=None)
def ideal_dist(d, r=11, M=16):
    """P[u, v] = (1/r) sum_k F_M(k/r - u/M) F_M(k d / r - v/M)."""
    P = np.zeros((M, M))
    for k in range(r):
        fu = np.array([fejer(M, k / r - u / M) for u in range(M)])
        fv = np.array([fejer(M, (k * d % r) / r - v / M) for v in range(M)])
        P += np.outer(fu, fv) / r
    P.setflags(write=False)
    return P


def tvd(P, Q):
    return 0.5 * float(np.abs(np.asarray(P) - np.asarray(Q)).sum())


TAU_CERT = 13.815510557964274 + math.log(10)  # r = 11 -> ln(r-1)


# ----------------------------------------------------------------- decoding metrics (shared)
UNIFORM_UV = np.full((16, 16), 1 / 256)


def fit_eta(Q, P):
    """KL(Q || eta P + (1-eta) U) minimiser over eta in [0, 1] (oracle calibration on d*)."""
    from scipy.optimize import minimize_scalar
    q = np.asarray(Q).ravel()
    p = np.asarray(P).ravel()

    def f(eta):
        m = eta * p + (1 - eta) / p.size
        return float(np.sum(q * (np.log(np.maximum(q, 1e-300)) - np.log(m))))
    r = minimize_scalar(f, bounds=(0.0, 1.0), method="bounded", options=dict(xatol=1e-10))
    return float(r.x)


def decode_metrics(Q, models, d_star=7, shots=8192, trials=2000, rng=None, tau=None):
    """Q: true outcome distribution (16x16); models: {d: 16x16 model distribution}.

    Returns expected per-shot LLR gap of d_star over each competitor under Q, shots for the
    expected gap to reach tau, and Monte-Carlo P(ML correct), P(certified) at `shots`."""
    tau = TAU_CERT if tau is None else tau
    rng = np.random.default_rng(1) if rng is None else rng
    q = np.asarray(Q).ravel()
    q = q / q.sum()
    ds = sorted(models)
    logM = np.stack([np.log(np.asarray(models[d]).ravel()) for d in ds])  # (D, 256)
    gaps = {d: float(q @ (logM[ds.index(d_star)] - logM[ds.index(d)])) for d in ds if d != d_star}
    dmin = min(gaps, key=gaps.get)
    g = gaps[dmin]
    counts = rng.multinomial(shots, q, size=trials)
    LL = counts @ logM.T
    best = np.array(ds)[LL.argmax(1)]
    srt = np.sort(LL, 1)
    gap_obs = srt[:, -1] - srt[:, -2]
    ok = best == d_star
    cert = gap_obs >= tau
    return dict(min_expected_gap_per_shot=g, closest_competitor=dmin,
                shots_for_expected_gap_tau=(tau / g if g > 0 else float("inf")),
                p_ml_correct=float(ok.mean()), p_certified=float((ok & cert).mean()),
                p_false_certified=float((~ok & cert).mean()),
                winner_histogram={int(d): int((best == d).sum()) for d in ds if (best == d).any()},
                shots=shots, trials=trials)


def ideal_models(eta=1.0):
    return {d: eta * ideal_dist(d) + (1 - eta) * UNIFORM_UV for d in range(1, 11)}
