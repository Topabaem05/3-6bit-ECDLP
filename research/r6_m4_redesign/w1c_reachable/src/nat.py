#!/usr/bin/env python3
"""nat.py - driver for the C++ numerical native search (src/inst) + polishing + exact verification.

A problem is (stage, layout, register assignment).  Physical basis index bit q = local qubit q (r1lib convention).
"""
from __future__ import annotations

import math
import os
import subprocess
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import w1c_lib as L  # noqa: E402
import r1lib  # noqa: E402

INST = os.path.join(os.path.dirname(os.path.abspath(__file__)), "inst")


def problem_columns(st, layout, rq):
    ctrl = L.LAYOUTS[layout]["control"]
    cols = []
    for c in (0, 1):
        for l, t in zip(st["domain"], st["image"]):
            cols.append((L.enc(c, l, ctrl, rq), L.enc(c, t if c else l, ctrl, rq)))
    return cols


def required_qubits(cols):
    req = set()
    for x, y in cols:
        d = x ^ y
        for q in range(5):
            if d >> q & 1:
                req.add(q)
    return sorted(req)


def _header(mode, cols, layout, nthreads=14, restarts=4, maxsweeps=400, seed=1):
    lay = L.LAYOUTS[layout]
    s = f"{mode} {nthreads} {restarts} {maxsweeps} {seed}\n{len(cols)}\n"
    s += "\n".join(f"{x} {y}" for x, y in cols) + "\n"
    s += f"{len(lay['edges'])}\n" + "\n".join(f"{a} {b}" for a, b in lay["edges"]) + "\n"
    s += f"{lay['control']}\n"
    req = required_qubits(cols)
    s += f"{len(req)} " + " ".join(map(str, req)) + "\n"
    return s


def parse_sol(line):
    parts = line.strip().split(" ", 4)
    n = int(parts[1].split("=")[1])
    f = float(parts[2].split("=")[1])
    rest = line.strip().split(" skel=", 1)[1]
    skel_s, gates_s = rest.split(" gates=", 1)
    skel = [tuple(int(v) for v in e.split("-")) for e in skel_s.split(",")] if skel_s else []
    gates = []
    for g in gates_s.split(";"):
        v = [float(t) for t in g.split()]
        gates.append(np.array([[v[0] + 1j * v[1], v[2] + 1j * v[3]], [v[4] + 1j * v[5], v[6] + 1j * v[7]]]))
    return {"n": n, "f": f, "skel": skel, "gates": gates}


def run(mode, cols, layout, extra, nthreads=14, restarts=4, maxsweeps=400, seed=1, timeout=1000):
    inp = _header(mode, cols, layout, nthreads, restarts, maxsweeps, seed) + extra
    p = subprocess.run([INST], input=inp, capture_output=True, text=True, timeout=timeout)
    sols, info = [], []
    for ln in p.stdout.splitlines():
        if ln.startswith("SOL"):
            sols.append(parse_sol(ln))
        else:
            info.append(ln)
    return sols, info


def exhaust(cols, layout, nmin=0, nmax=8, maxsol=4, tlimit=600, **kw):
    return run("exhaust", cols, layout, f"{nmin} {nmax} {maxsol} {tlimit}\n", **kw)


def beam(cols, layout, width=16, nmax=40, tlimit=600, quick=0, skel=None, gates=None, **kw):
    ex = f"{width} {nmax} {tlimit} {quick}\n"
    if skel is not None:
        ex += _skel_block(list(skel), gates)
    return run("beam", cols, layout, ex, **kw)


def _skel_block(skel, gates=None):
    ex = f"{len(skel)}\n" + "".join(f"{a} {b}\n" for a, b in skel)
    if gates is None:
        ex += "0\n"
    else:
        ex += "1\n" + "\n".join(" ".join(repr(float(v)) for z in (g[0, 0], g[0, 1], g[1, 0], g[1, 1]) for v in (z.real, z.imag))
                                for g in gates) + "\n"
    return ex


def grow(cols, layout, skel=(), gates=None, width=2, nmax=200, tlimit=900, quick=40, sample=0, **kw):
    return run("grow", cols, layout, f"{width} {nmax} {tlimit} {quick} {sample}\n" + _skel_block(list(skel), gates), **kw)


def prune(cols, layout, skel, gates=None, tlimit=600, **kw):
    return run("prune", cols, layout, f"{tlimit} " + _skel_block(skel, gates), **kw)


def inst(cols, layout, skel, gates=None, **kw):
    return run("inst", cols, layout, "0 " + _skel_block(skel, gates), **kw)


# ----------------------------------------------------------------------------- polishing and native conversion
def u3(t, p, l):
    c, s = math.cos(t / 2), math.sin(t / 2)
    return np.array([[c, -np.exp(1j * l) * s], [np.exp(1j * p) * s, np.exp(1j * (p + l)) * c]])


def u3_params(U):
    """(theta, phi, lam) with U = e^{i a} u3(theta, phi, lam)."""
    from qiskit.synthesis import OneQubitEulerDecomposer
    th, ph, la = OneQubitEulerDecomposer("U3").angles(U)
    return [th, ph, la]


def slot_qubits(skel):
    qs = list(range(5))
    for a, b in skel:
        qs += [a, b]
    return qs


def apply_seq(skel, mats, X):
    """X: (32, N) columns.  Apply the slot/CZ sequence."""
    A = X.copy()
    qs = slot_qubits(skel)
    k = 0

    def g1(A, M, q):
        return r1lib.apply_1q(A, M, q, 5)
    for q in range(5):
        A = g1(A, mats[k], q)
        k += 1
    for a, b in skel:
        A = r1lib.apply_cz(A, a, b, 5)
        A = g1(A, mats[k], a)
        k += 1
        A = g1(A, mats[k], b)
        k += 1
    assert k == len(qs)
    return A


def polish(skel, gates, cols, iters=50):
    from scipy.optimize import least_squares
    N = len(cols)
    X = np.zeros((32, N), dtype=complex)
    Y = np.zeros((32, N), dtype=complex)
    for i, (x, y) in enumerate(cols):
        X[x, i] = 1
        Y[y, i] = 1
    p0 = []
    for g in gates:
        p0 += u3_params(g)
    A = apply_seq(skel, [u3(*p0[3 * i:3 * i + 3]) for i in range(len(gates))], X)
    tr = np.vdot(Y.ravel(), A.ravel())
    p0.append(float(np.angle(tr)))
    p0 = np.array(p0)

    def resid(p):
        mats = [u3(*p[3 * i:3 * i + 3]) for i in range(len(gates))]
        A = apply_seq(skel, mats, X)
        R = (A - np.exp(1j * p[-1]) * Y).ravel()
        return np.concatenate([R.real, R.imag])
    r0 = np.max(np.abs(resid(p0)))
    # MINPACK lm segfaults on the largest (a3) problems in this scipy build -> trf there
    if len(p0) <= 150:
        sol = least_squares(resid, p0, method="lm", xtol=1e-15, ftol=1e-15, gtol=1e-15, max_nfev=iters * (len(p0) + 1))
    else:
        sol = least_squares(resid, p0, method="trf", xtol=1e-15, ftol=1e-15, gtol=1e-15, max_nfev=200)
    p = sol.x
    r1 = np.max(np.abs(resid(p)))
    mats = [u3(*p[3 * i:3 * i + 3]) for i in range(len(gates))]
    return mats, float(r0), float(r1)


def to_native_ops(skel, mats, simplify=True):
    """Slot/CZ sequence -> native ops (rz, sx, x, cz).  Each slot via ZSXX Euler decomposition (global phase dropped)."""
    from qiskit.synthesis import OneQubitEulerDecomposer
    dec = OneQubitEulerDecomposer("ZSXX")
    ops = []
    k = 0

    def emit(M, q):
        qc = dec(M)
        for ins in qc.data:
            nm = ins.operation.name
            if nm == "rz":
                th = float(ins.operation.params[0])
                if abs(math.remainder(th, 4 * math.pi)) > 1e-13:
                    ops.append(("rz", q, th))
            elif nm in ("sx", "x"):
                ops.append((nm, q))
            else:
                raise ValueError(nm)
    for q in range(5):
        emit(mats[k], q)
        k += 1
    for a, b in skel:
        ops.append(("cz", a, b))
        emit(mats[k], a)
        k += 1
        emit(mats[k], b)
        k += 1
    if simplify:
        ops = simplify_1q(ops)
    return ops


def simplify_1q(ops):
    """Merge 1q runs between CZs (qiskit Optimize1qGatesDecomposition, rz/sx/x), CZs untouched."""
    from qiskit import QuantumCircuit
    from qiskit.transpiler import PassManager
    from qiskit.transpiler.passes import Optimize1qGatesDecomposition
    qc = QuantumCircuit(5)
    for o in ops:
        if o[0] == "rz":
            qc.rz(o[2], o[1])
        elif o[0] == "sx":
            qc.sx(o[1])
        elif o[0] == "x":
            qc.x(o[1])
        else:
            qc.cz(o[1], o[2])
    out = PassManager([Optimize1qGatesDecomposition(basis=["rz", "sx", "x"])]).run(qc)
    res = []
    for ins in out.data:
        q = [out.find_bit(b).index for b in ins.qubits]
        nm = ins.operation.name
        if nm == "rz":
            res.append(("rz", q[0], float(ins.operation.params[0])))
        elif nm in ("sx", "x"):
            res.append((nm, q[0]))
        elif nm == "cz":
            res.append(("cz", q[0], q[1]))
        else:
            raise ValueError(nm)
    return res


def realise(sol, cols, st, layout, rq):
    """Polish a numerical solution, convert to native ops, verify exactly.  Returns (ops, ver)."""
    mats, r0, r1 = polish(sol["skel"], sol["gates"], cols)
    ops = to_native_ops(sol["skel"], mats)
    ver = L.verify_domain_block(ops, st, layout, rq)
    ver["polish_resid_before"] = r0
    ver["polish_resid_after"] = r1
    return ops, ver
