"""h2truth.py -- V-eval4 / H2: OWN QASM parser + branch state-vector simulator of the delivered dynamic circuits.

Purpose: the leak search needs, IN MEMORY ONLY, the relation file ID -> key of the delivered circuits.  It is computed
here from the operator-side QASM files with an independent simulator (no producer code) and is NEVER written to disk,
printed, or returned to a caller that writes it.  Callers may only write aggregates (counts, booleans).

Supported subset (checked: everything else raises): OPENQASM 3.0 header, include, bit[4] ca/cb, rz(theta) $q, sx $q,
x $q, cz $a, $b, measure $q -> ca[i]/cb[i], if (ca[i] == true) { ... } (one level, single-bit conditions).
Semantics: all qubits start in |0> (delivered circuits; the audit's qubits_initially_zero=False instrument semantics
are not needed for the noiseless law of the delivered circuit), projective measurement, classical feed-forward.
"""
from __future__ import annotations

import math
import re

import numpy as np

R = 11
M = 16
P_FIELD, A_CURVE, B_CURVE = 7, 2, 6         # E(F_7): y^2 = x^3 + 2x + 6, G = (1, 3), |G| = 11 (checked below)
G = (1, 3)

_RZ = re.compile(r"^rz\(([^)]*)\)\s+\$(\d+)$")
_G1 = re.compile(r"^(sx|x)\s+\$(\d+)$")
_CZ = re.compile(r"^cz\s+\$(\d+),\s*\$(\d+)$")
_MS = re.compile(r"^measure\s+\$(\d+)\s*->\s*(ca|cb)\[(\d)\]$")
_IF = re.compile(r"^if\s*\(\s*(ca|cb)\[(\d)\]\s*==\s*(true|1)\s*\)\s*\{$")


def _num(s):
    s = s.strip()
    if not re.fullmatch(r"-?[0-9.eE+-]+", s):
        raise ValueError(f"unsupported angle expression {s!r}")
    return float(s)


def parse(text):
    """-> list of ops: ('rz', q, th) ('sx', q) ('x', q) ('cz', a, b) ('m', q, bit) ('if', bit, [ops])."""
    lines = []
    for ln in text.splitlines():
        ln = ln.split("//", 1)[0].strip()
        if ln:
            lines.append(ln)
    ops, stack = [], []
    cur = ops
    for ln in lines:
        if ln.startswith("OPENQASM") or ln.startswith("include") or re.fullmatch(r"bit\[4\]\s+(ca|cb);", ln):
            continue
        if ln == "}":
            if not stack:
                raise ValueError("unbalanced }")
            cur = stack.pop()
            continue
        m = _IF.match(ln)
        if m:
            if stack:
                raise ValueError("nested if not supported")
            bit = (0 if m.group(1) == "ca" else 4) + int(m.group(2))
            blk = []
            cur.append(("if", bit, blk))
            stack.append(cur)
            cur = blk
            continue
        if not ln.endswith(";"):
            raise ValueError(f"unsupported line {ln!r}")
        s = ln[:-1].strip()
        m = _RZ.match(s)
        if m:
            cur.append(("rz", int(m.group(2)), _num(m.group(1))))
            continue
        m = _G1.match(s)
        if m:
            cur.append((m.group(1), int(m.group(2))))
            continue
        m = _CZ.match(s)
        if m:
            cur.append(("cz", int(m.group(1)), int(m.group(2))))
            continue
        m = _MS.match(s)
        if m:
            cur.append(("m", int(m.group(1)), (0 if m.group(2) == "ca" else 4) + int(m.group(3))))
            continue
        raise ValueError(f"unsupported statement {s!r}")
    if stack:
        raise ValueError("unclosed if")
    return ops


def qubits_of(ops):
    s = set()
    for o in ops:
        if o[0] == "if":
            s |= qubits_of(o[2])
        elif o[0] == "cz":
            s |= {o[1], o[2]}
        else:
            s.add(o[1])
    return s


def count(ops, kind):
    n = 0
    for o in ops:
        if o[0] == "if":
            n += count(o[2], kind)
        elif o[0] == kind:
            n += 1
    return n


SX = 0.5 * np.array([[1 + 1j, 1 - 1j], [1 - 1j, 1 + 1j]])
XM = np.array([[0, 1], [1, 0]], dtype=complex)


def _g1(psi, U, k, n):
    psi = psi.reshape((2,) * n)
    psi = np.moveaxis(np.tensordot(U, psi, axes=([1], [k])), 0, k)
    return psi.reshape(-1)


def simulate(text, phys=None):
    """Noiseless record law (256,) of a delivered circuit; x = 16 u + v, u = sum ca[i] 2^i, v = sum cb[i] 2^i."""
    ops = parse(text)
    qs = sorted(qubits_of(ops) | set(phys or []))
    loc = {q: i for i, q in enumerate(qs)}
    n = len(qs)
    psi0 = np.zeros(2 ** n, complex)
    psi0[0] = 1.0
    branches = {(): (psi0, {})}            # key: tuple of (bit, value) in measurement order -> (state, bits)

    def apply(op, st, bits):
        k = op[0]
        if k == "rz":
            th = op[2]
            U = np.diag([np.exp(-0.5j * th), np.exp(0.5j * th)])
            return [(_g1(st, U, loc[op[1]], n), bits)]
        if k == "sx":
            return [(_g1(st, SX, loc[op[1]], n), bits)]
        if k == "x":
            return [(_g1(st, XM, loc[op[1]], n), bits)]
        if k == "cz":
            a, b = loc[op[1]], loc[op[2]]
            t = st.reshape((2,) * n).copy()
            idx = [slice(None)] * n
            idx[a] = 1
            idx[b] = 1
            t[tuple(idx)] *= -1
            return [(t.reshape(-1), bits)]
        if k == "m":
            a = loc[op[1]]
            t = st.reshape((2,) * n)
            out = []
            for val in (0, 1):
                idx = [slice(None)] * n
                idx[a] = 1 - val
                u = t.copy()
                u[tuple(idx)] = 0
                u = u.reshape(-1)
                if np.vdot(u, u).real > 1e-30:
                    nb = dict(bits)
                    if op[2] in nb:
                        raise ValueError("record bit written twice")
                    nb[op[2]] = val
                    out.append((u, nb))
            return out
        if k == "if":
            if op[1] not in bits:
                raise ValueError("condition on an unwritten bit")
            if bits[op[1]] != 1:
                return [(st, bits)]
            cur = [(st, bits)]
            for o in op[2]:
                nxt = []
                for s2, b2 in cur:
                    nxt += apply(o, s2, b2)
                cur = nxt
            return cur
        raise ValueError(k)

    cur = [(psi0, {})]
    for op in ops:
        nxt = []
        for st, bits in cur:
            nxt += apply(op, st, bits)
        cur = nxt
    law = np.zeros(256)
    for st, bits in cur:
        if sorted(bits) != list(range(8)):
            raise ValueError("not all 8 record bits written")
        u = sum(bits[i] << i for i in range(4))
        v = sum(bits[4 + i] << i for i in range(4))
        law[16 * u + v] += np.vdot(st, st).real
    return law, dict(n_qubits=n, qubits=qs, cz=count(ops, "cz"), meas=count(ops, "m"))


# ------------------------------------------------------------------ ideal laws (own)
def fejer(delta):
    d = np.asarray(delta, float)
    t = np.arange(M)
    z = np.exp(2j * np.pi * np.multiply.outer(d, t)).mean(-1)
    return np.abs(z) ** 2


def key_law(d, sign=+1):
    """(1/r) sum_j F(u/16 - j/11) F(v/16 - sign j d / 11)."""
    u = np.arange(M) / M
    P = np.zeros((M, M))
    for j in range(R):
        P += np.outer(fejer(u - j / R), fejer(u - (sign * j * d % R) / R))
    return (P / R).reshape(-1)


def kf_law_registered():
    """Delivered KF law per H-D6 item (5): delta(u = 0) x F16(1/32 - v/16)."""
    P = np.zeros((M, M))
    P[0, :] = fejer(1.0 / 32 - np.arange(M) / M)
    return P.reshape(-1)


def tvd(a, b):
    return 0.5 * float(np.abs(np.asarray(a) - np.asarray(b)).sum())


def product_tvd(P):
    Q = np.asarray(P).reshape(M, M)
    return tvd(Q, np.outer(Q.sum(1), Q.sum(0)))


# ------------------------------------------------------------------ curve (for point-form leak checks)
def ec_add(P, Q):
    if P is None:
        return Q
    if Q is None:
        return P
    (x1, y1), (x2, y2) = P, Q
    p = P_FIELD
    if x1 == x2 and (y1 + y2) % p == 0:
        return None
    if P == Q:
        lam = (3 * x1 * x1 + A_CURVE) * pow(2 * y1, -1, p) % p
    else:
        lam = (y2 - y1) * pow(x2 - x1, -1, p) % p
    x3 = (lam * lam - x1 - x2) % p
    return (x3, (lam * (x1 - x3) - y1) % p)


def mul(k, P=G):
    out = None
    for _ in range(k % R):
        out = ec_add(out, P)
    return out


def order_of_G():
    k, P = 1, G
    while P is not None:
        P = ec_add(P, G)
        k += 1
    return k


def classify(laws):
    """laws: {id: law}.  Returns (keys {id: d or None}, convention sign, diagnostics).  In memory only."""
    best = {}
    for sign in (+1, -1):
        lk = {d: key_law(d, sign) for d in range(1, R)}
        for cid, P in laws.items():
            ds = sorted(((tvd(P, lk[d]), d) for d in lk))
            best.setdefault(cid, {})[sign] = ds
    return best
