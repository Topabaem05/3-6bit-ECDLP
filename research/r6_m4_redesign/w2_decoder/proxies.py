"""proxies.py -- structured noisy outcome distributions for the W2 studies (placeholders until W4's real ones).

dynamic_proxy(): semi-exact dynamic-circuit model on 5 qubits built on R1's verified exact branch density-matrix
simulator (../../r1_qasm_audit/dmsim.py, BranchDM):
  * every stage = H on the control, the IDEAL controlled translation c-pi_C (exact 32x32 permutation in
    lexicographic labels, identity completion on labels 11..15), gate noise, thermal relaxation of all five
    qubits over the stage's coherent duration, same-register phase corrections conditioned on the RECORDED
    bits, H, mid-circuit measurement with assignment error e_ro, conditional X reset (feed-forward latency).
  * gate noise variants: 'global' = 5-qubit global depolarizing per stage (R1 s7 model (b));
                         'local'  = independent 1Q depolarizing on each qubit, weighted by the CZ participation
                                    of the T5 layout in the package file (structured: Pauli errors on the point
                                    register propagate through the later oracles).
  * swap=True builds the a/b register-swap failure (a-stages use multiples of Q, b-stages multiples of G).
All noise numbers are ASSUMPTIONS (SPEC section 6).  Records: ca[i] -> bit i, cb[i] -> bit 4+i.
"""
from __future__ import annotations

import math
import os
import sys

import numpy as np

R1 = "/Users/topamini/code/양자연구/research/r1_qasm_audit"
if R1 not in sys.path:
    sys.path.insert(0, R1)
import dmsim  # noqa: E402
import r1lib as L  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import decoder as DEC  # noqa: E402

CTRL = L.CTRL            # local qubit 1 (hub of T5)
REGQ = [0, 2, 3, 4]      # register bit j -> local qubit (package encoding, R1-verified)
# CZ share per local qubit in the package file (edge counts (1,3) 1078, (0,1) 557, (1,2) 512, (3,4) 265; sum 2412)
_EDGE_SHARE = {(1, 3): 1078 / 2412, (0, 1): 557 / 2412, (1, 2): 512 / 2412, (3, 4): 265 / 2412}
PART = np.zeros(5)
for (a, b), w in _EDGE_SHARE.items():
    PART[a] += w
    PART[b] += w
SX_PER_CZ = 4634 / 2412

SETTINGS = {
    "K-median": dict(e2=2.0e-3, e1=2.5e-4, e_ro=1.5e-2, T1=265e-6, T2=136e-6, t2q=68e-9, t1q=32e-9, t_meas=0.6e-6, t_ff=0.6e-6),
    "K-layered": dict(e2=3.35e-3, e1=2.5e-4, e_ro=1.5e-2, T1=265e-6, T2=136e-6, t2q=68e-9, t1q=32e-9, t_meas=0.6e-6, t_ff=0.6e-6),
    "K-good": dict(e2=1.0e-3, e1=2.0e-4, e_ro=1.0e-2, T1=300e-6, T2=200e-6, t2q=68e-9, t1q=32e-9, t_meas=0.6e-6, t_ff=0.6e-6),
    "K-slow": dict(e2=2.0e-3, e1=2.5e-4, e_ro=1.5e-2, T1=265e-6, T2=136e-6, t2q=68e-9, t1q=32e-9, t_meas=1.6e-6, t_ff=2.0e-6),
    "noiseless": dict(e2=0.0, e1=0.0, e_ro=0.0, T1=None, T2=None, t2q=68e-9, t1q=32e-9, t_meas=0.6e-6, t_ff=0.6e-6),
}


def sidx(c, lab):
    return (c << CTRL) | sum(((lab >> j) & 1) << REGQ[j] for j in range(4))


_CU = {}


def cperm_unitary(C):
    key = C
    if key in _CU:
        return _CU[key]
    U = np.zeros((32, 32), dtype=complex)
    for c in (0, 1):
        for lab in range(16):
            tgt = L.LABEL_OF[L.ec_add(L.POINT_OF[lab], C)] if (c and lab <= 10) else lab
            U[sidx(c, tgt), sidx(c, lab)] = 1
    _CU[key] = U
    return U


H_OPS = [("rz", CTRL, math.pi / 2), ("sx", CTRL), ("rz", CTRL, math.pi / 2)]


def stage_constants(d, ma, mb, swap=False):
    G = L.G_PT
    Q = L.ec_mul(d, G)
    A = [L.ec_mul(2 ** (ma - 1 - s), G) for s in range(ma)]
    Bc = [L.ec_mul(2 ** (mb - 1 - s), Q) for s in range(mb)]
    if swap:   # a-register gets multiples of Q (same count ma), b-register multiples of G
        A = [L.ec_mul(2 ** (ma - 1 - s), Q) for s in range(ma)]
        Bc = [L.ec_mul(2 ** (mb - 1 - s), G) for s in range(mb)]
    return A, Bc


def dynamic_proxy(d, ma, mb, cz_stage=0.0, setting="K-median", variant="local", swap=False, depth_ratio=0.95,
                  t_layer=None, return_records=False):
    """Outcome distribution P[u, v] (and optionally the 256-record vector) of the semi-exact noisy
    dynamic circuit for key d.  cz_stage = CZ count per stage (scalar or list over the ma+mb stages)."""
    st = dict(SETTINGS[setting])
    nz = dmsim.Noise(e1=st["e1"], e2=st["e2"], e_ro=st["e_ro"], T1=st["T1"], T2=st["T2"], t1q=st["t1q"],
                     t2q=st["t2q"], t_meas=st["t_meas"], t_ff=st["t_ff"])
    sim = dmsim.BranchDM(nz)
    A, Bc = stage_constants(d, ma, mb, swap)
    consts = [(C, 0, i) for i, C in enumerate(A)] + [(C, 4, i) for i, C in enumerate(Bc)]
    ns = len(consts)
    cz = np.broadcast_to(np.asarray(cz_stage, float), (ns,))
    tl = (st["t2q"] + st["t1q"]) if t_layer is None else t_layer
    p2 = 1.25 * st["e2"]
    p1 = 1.5 * st["e1"]
    for s, (C, b0, i) in enumerate(consts):
        t0 = max(sim.time)
        for q in range(5):
            sim.idle_to(q, t0)
        for op in H_OPS:
            sim.gate1(op)
        sim.full_unitary(cperm_unitary(C))
        ncz = float(cz[s])
        if ncz > 0:
            if variant == "global":
                lam = 1 - (1 - p2) ** ncz * (1 - p1) ** (ncz * SX_PER_CZ)
                sim.global_depolarize(lam)
            elif variant == "local":
                for q in range(5):
                    nq = PART[q] * ncz
                    pq = 1 - (1 - 0.8 * p2) ** nq * (1 - p1) ** (nq * SX_PER_CZ / 2)
                    if pq > 0:
                        sim.R = sim._apply1(sim.R, dmsim.dep1_sop(min(pq, 0.75)), q)
            else:
                raise ValueError(variant)
            t1 = max(sim.time)
            for q in range(5):
                sim.idle_to(q, t1 + depth_ratio * ncz * tl)
        for t in range(i):
            sim.cond(b0 + t, [("rz", CTRL, -math.pi / 2 ** (i - t))])
        for op in H_OPS:
            sim.gate1(op)
        sim.measure(CTRL, b0 + i)
        sim.cond(b0 + i, [("x", CTRL)])
    for q in range(5):
        sim.flush(q)
    P256 = sim.probs256()
    Puv = DEC.records_to_uv(P256, ma, mb, strict=True, tol=1e-9)
    if return_records:
        return Puv, P256, max(sim.time)
    return Puv


def semiclassical_k_model(d, ma, mb, swap=False, r=11):
    """Independent textbook check: per eigenmode k a single control qubit with phase kicks
    exp(2 pi i k c / r), corrections rz(-pi/2^(s-t)), H, measure.  Returns P[u, v]."""
    Ma, Mb = 1 << ma, 1 << mb
    P = np.zeros((Ma, Mb))
    ca = [2 ** (ma - 1 - s) for s in range(ma)]
    cb = [(2 ** (mb - 1 - s)) * d % r for s in range(mb)]
    if swap:
        ca = [(2 ** (ma - 1 - s)) * d % r for s in range(ma)]
        cb = [2 ** (mb - 1 - s) for s in range(mb)]

    def reg_probs(k, cs, m):
        out = np.zeros(1 << m)
        for x in range(1 << m):
            p = 1.0
            for s in range(m):
                phi = 2 * math.pi * k * cs[s] / r
                th = sum(-math.pi / 2 ** (s - t) for t in range(s) if (x >> t) & 1)
                p0 = math.cos((phi + th) / 2) ** 2
                p *= p0 if ((x >> s) & 1) == 0 else 1 - p0
            out[x] = p
        return out

    for k in range(r):
        P += np.outer(reg_probs(k, ca, ma), reg_probs(k, cb, mb)) / r
    return P
