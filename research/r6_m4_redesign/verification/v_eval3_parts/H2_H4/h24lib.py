"""h24lib.py -- own helpers of verifier part H2_H4 (V-eval3).  Written from SPEC/SPEC_v4/prereg text only.

Contents
  * sha256 helpers, canonical JSON sha256 (sort_keys, separators (",", ":")) as written in prereg v3 / rule_s_v3 text
  * E(F_7): y^2 = x^3 + 2x + 6, G = (1, 3), own point arithmetic
  * ideal Shor-ECDLP law P(u, v | d) = (1/r) sum_k F_16(k/r - u/16) F_16(k d / r - v/16)  (own Fejer formula)
  * a minimal OpenQASM 3 reader for the delivered native-gate files (rz, sx, x, cz, measure, if (bit == true) {...})
    and an exact branch state-vector simulator (all 2^8 measurement records, 5 qubits)
  * derive_roles_keys(): ID -> key for keyed circuits, 'KF' for the key-free control.  IN MEMORY ONLY: nothing that
    pairs an ID with a key is ever written to disk or printed by any script of this part.
Simulation only; nothing goes to IBM.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import re

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
R6 = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
R = 11
P_FIELD = 7
CURVE_A, CURVE_B = 2, 6
G = (1, 3)


# ------------------------------------------------------------------------------------------------ hashing
def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(path: str) -> str:
    with open(path, "rb") as fh:
        return sha256_bytes(fh.read())


def canonical_sha256(obj) -> str:
    return sha256_bytes(json.dumps(obj, sort_keys=True, separators=(",", ":")).encode())


def rel(path: str) -> str:
    return os.path.relpath(os.path.abspath(path), R6)


# ------------------------------------------------------------------------------------------------ E(F_7)
def on_curve(P):
    if P is None:
        return True
    x, y = P
    return (y * y - (x ** 3 + CURVE_A * x + CURVE_B)) % P_FIELD == 0


def ec_add(P, Q):
    p = P_FIELD
    if P is None:
        return Q
    if Q is None:
        return P
    (x1, y1), (x2, y2) = P, Q
    if x1 == x2 and (y1 + y2) % p == 0:
        return None
    if P == Q:
        lam = (3 * x1 * x1 + CURVE_A) * pow(2 * y1, -1, p) % p
    else:
        lam = (y2 - y1) * pow(x2 - x1, -1, p) % p
    x3 = (lam * lam - x1 - x2) % p
    return (x3, (lam * (x1 - x3) - y1) % p)


def ec_mul(k, P=G):
    out = None
    for _ in range(int(k) % R):
        out = ec_add(out, P)
    return out


def group_check():
    pts = [None] + [(x, y) for x in range(P_FIELD) for y in range(P_FIELD) if on_curve((x, y))]
    mult = [ec_mul(k) for k in range(R)]
    return dict(n_points=len(pts), order_G=next(k for k in range(1, 20) if ec_mul(k) is None) if ec_mul(R) is None else None,
                multiples_distinct=len({m for m in mult}) == R)


# ------------------------------------------------------------------------------------------------ ideal law
def fejer(M, x):
    x = np.asarray(x, dtype=float)
    f = x - np.round(x)
    out = np.ones_like(f)
    nz = np.abs(f) > 1e-14
    out[nz] = (np.sin(math.pi * M * f[nz]) / (M * np.sin(math.pi * f[nz]))) ** 2
    return out


def ideal_law(d, ma=4, mb=4):
    """P[u, v] for key d (u: a-register record, v: b-register record)."""
    Ma, Mb = 1 << ma, 1 << mb
    P = np.zeros((Ma, Mb))
    for k in range(R):
        fu = fejer(Ma, k / R - np.arange(Ma) / Ma)
        fv = fejer(Mb, ((k * d) % R) / R - np.arange(Mb) / Mb)
        P += np.outer(fu, fv)
    return P / R


# ------------------------------------------------------------------------------------------------ QASM reader
_RZ = re.compile(r"^rz\(([^)]*)\)\s+\$(\d+);$")
_G1 = re.compile(r"^(sx|x)\s+\$(\d+);$")
_CZ = re.compile(r"^cz\s+\$(\d+),\s*\$(\d+);$")
_MEAS = re.compile(r"^measure\s+\$(\d+)\s*->\s*(ca|cb)\[(\d)\];$")
_IF = re.compile(r"^if\s*\(\s*(ca|cb)\[(\d)\]\s*==\s*true\s*\)\s*\{$")


def parse_qasm(path):
    """-> list of ops: ('rz', q, theta) / ('sx', q) / ('x', q) / ('cz', a, b) / ('measure', q, bit) /
    ('if', bit, [ops]).  bit index: ca[i] -> i, cb[i] -> 4 + i.  Raises on anything unknown."""
    with open(path) as fh:
        lines = [ln.strip() for ln in fh]
    ops, stack = [], []
    cur = ops
    for ln in lines:
        if not ln or ln.startswith("//") or ln.startswith("OPENQASM") or ln.startswith("include") or ln.startswith("bit["):
            continue
        m = _RZ.match(ln)
        if m:
            th = m.group(1).replace("pi", repr(math.pi))
            if not re.fullmatch(r"[0-9eE+\-*/. ()]+", th.replace(repr(math.pi), "1")):
                raise ValueError(f"unexpected rz angle {th!r}")
            cur.append(("rz", int(m.group(2)), float(eval(th, {"__builtins__": {}}))))
            continue
        m = _G1.match(ln)
        if m:
            cur.append((m.group(1), int(m.group(2))))
            continue
        m = _CZ.match(ln)
        if m:
            cur.append(("cz", int(m.group(1)), int(m.group(2))))
            continue
        m = _MEAS.match(ln)
        if m:
            cur.append(("measure", int(m.group(1)), (0 if m.group(2) == "ca" else 4) + int(m.group(3))))
            continue
        m = _IF.match(ln)
        if m:
            body = []
            cur.append(("if", (0 if m.group(1) == "ca" else 4) + int(m.group(2)), body))
            stack.append(cur)
            cur = body
            continue
        if ln == "}":
            cur = stack.pop()
            continue
        raise ValueError(f"unparsed line {ln!r} in {path}")
    if stack:
        raise ValueError("unbalanced braces")
    return ops


def qubits_of(ops, acc=None):
    acc = set() if acc is None else acc
    for o in ops:
        if o[0] == "if":
            qubits_of(o[2], acc)
        elif o[0] == "cz":
            acc |= {o[1], o[2]}
        else:
            acc.add(o[1])
    return acc


def count_cz(ops):
    n = 0
    for o in ops:
        if o[0] == "if":
            n += count_cz(o[2])
        elif o[0] == "cz":
            n += 1
    return n


_SX = 0.5 * np.array([[1 + 1j, 1 - 1j], [1 - 1j, 1 + 1j]])
_X = np.array([[0, 1], [1, 0]], dtype=complex)


def simulate(ops, nbits=8):
    """Exact noiseless outcome law over the 8-bit record (index = sum bit_i 2^i), all qubits start in |0>."""
    qs = sorted(qubits_of(ops))
    pos = {q: i for i, q in enumerate(qs)}
    n = len(qs)
    # state array: (branches, 2, 2, ..., 2); branch records: (branches, nbits) int
    psi = np.zeros((1,) + (2,) * n, dtype=complex)
    psi[(0,) * (n + 1)] = 1.0
    rec = np.zeros((1, nbits), dtype=np.int8)

    def apply1(psi, U, q, mask=None):
        ax = 1 + pos[q]
        new = np.moveaxis(np.tensordot(U, np.moveaxis(psi, ax, 0), axes=(1, 0)), 0, ax)
        if mask is None:
            return new
        out = psi.copy()
        out[mask] = new[mask]
        return out

    def apply_cz(psi, a, b, mask=None):
        out = psi.copy()
        idx = [slice(None)] * (n + 1)
        idx[1 + pos[a]] = 1
        idx[1 + pos[b]] = 1
        if mask is None:
            out[tuple(idx)] *= -1
        else:
            sub = out[tuple(idx)]
            sub[mask] *= -1
            out[tuple(idx)] = sub
        return out

    def run(ops, psi, rec, mask=None):
        for o in ops:
            k = o[0]
            if k == "rz":
                th = o[2]
                U = np.diag([np.exp(-0.5j * th), np.exp(0.5j * th)])
                psi = apply1(psi, U, o[1], mask)
            elif k == "sx":
                psi = apply1(psi, _SX, o[1], mask)
            elif k == "x":
                psi = apply1(psi, _X, o[1], mask)
            elif k == "cz":
                psi = apply_cz(psi, o[1], o[2], mask)
            elif k == "measure":
                if mask is not None:
                    raise ValueError("measure inside if: not expected")
                ax = 1 + pos[o[1]]
                p0 = np.take(psi, [0], axis=ax)
                p1 = np.take(psi, [1], axis=ax)
                z = np.zeros_like(p0)
                s0 = np.concatenate([p0, z], axis=ax)
                s1 = np.concatenate([z, p1], axis=ax)
                psi = np.concatenate([s0, s1], axis=0)
                r0 = rec.copy()
                r1 = rec.copy()
                r1[:, o[2]] = 1
                rec = np.concatenate([r0, r1], axis=0)
                # drop zero-weight branches
                w = np.sum(np.abs(psi.reshape(psi.shape[0], -1)) ** 2, axis=1)
                keep = w > 1e-30
                psi, rec = psi[keep], rec[keep]
            elif k == "if":
                cond = rec[:, o[1]] == 1
                m2 = cond if mask is None else (mask & cond)
                if m2.any():
                    psi, rec = run(o[2], psi, rec, m2)
            else:
                raise ValueError(k)
        return psi, rec

    psi, rec = run(ops, psi, rec)
    w = np.sum(np.abs(psi.reshape(psi.shape[0], -1)) ** 2, axis=1)
    law = np.zeros(1 << nbits)
    idx = (rec.astype(np.int64) * (1 << np.arange(nbits))).sum(1)
    np.add.at(law, idx, w)
    return law


def law_uv(law8):
    """8-bit record law (bit i = ca[i] for i < 4, cb[i-4] otherwise) -> P[u, v]."""
    P = np.zeros((16, 16))
    for r in range(256):
        u, v = r & 15, (r >> 4) & 15
        P[u, v] += law8[r]
    return P


def classify_law(P, tol=1e-9):
    """-> (key or 'KF' or None, min TVD to a keyed law, product-law TVD)."""
    tv = {d: 0.5 * np.abs(P - ideal_law(d)).sum() for d in range(1, R)}
    best = min(tv, key=tv.get)
    prod = np.outer(P.sum(1), P.sum(0))
    tvp = 0.5 * np.abs(P - prod).sum()
    if tv[best] < tol:
        return best, tv[best], tvp, sorted(tv.values())[1]
    if tvp < tol:
        return "KF", tv[best], tvp, None
    return None, tv[best], tvp, None


def derive_roles_keys(qasm_dir=None, ids=None):
    """Simulate every delivered QASM file (noiseless) and return (mapping, stats).  mapping: {id: key | 'KF'}.
    IN MEMORY ONLY.  stats: aggregated numbers without IDs."""
    qasm_dir = qasm_dir or os.path.join(R6, "w8_hdirect", "qasm")
    ids = ids or sorted(f[:-5] for f in os.listdir(qasm_dir) if f.endswith(".qasm"))
    mapping, tvs, tvps, gaps, cz = {}, [], [], [], {}
    for cid in ids:
        ops = parse_qasm(os.path.join(qasm_dir, cid + ".qasm"))
        law = simulate(ops)
        P = law_uv(law)
        lab, tv, tvp, gap = classify_law(P)
        if lab is None:
            raise RuntimeError("a delivered circuit matches neither a keyed law nor a product law")
        mapping[cid] = lab
        cz[cid] = count_cz(ops)
        if lab == "KF":
            tvps.append(tvp)
        else:
            tvs.append(tv)
            gaps.append(gap)
    stats = dict(n_files=len(ids), n_keyed=len(tvs), n_kf=len(tvps), max_tvd_keyed=max(tvs) if tvs else None,
                 min_second_best_tvd=min(gaps) if gaps else None, max_tvd_kf_to_product=max(tvps) if tvps else None)
    return mapping, cz, stats


def dumpj(obj, path):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w") as fh:
        json.dump(obj, fh, indent=1, ensure_ascii=False, default=_jd)


def _jd(o):
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, np.bool_):
        return bool(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, (set, tuple)):
        return list(o)
    raise TypeError(type(o).__name__)
