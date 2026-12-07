"""kf_build.py -- key-free control circuit KF (SPEC_v4 section 1) for the H-direct / T5 / (4,4) campaign.

KF uses the SAME stage template as the targets (compile_hdirect.assemble: H, block, phase corrections on earlier
bits of the same register, H, mid-circuit measure, conditional X reset), the same layout (T5, control $3), and
oracle blocks replaced by timing-matched blocks that act as the IDENTITY ON THE REGISTER:

  block(s) = [rz(alpha_s) on the control]  (virtual, error-free, zero duration: a fixed phase kick; b-stages only)
             + n_s CZ gates, all touching the control, in units
                 V(a,b)   = cz(1,a) x(1) cz(1,b) x(1) cz(1,a) x(1) cz(1,b) x(1)                 (4 CZ)
                 W(a,b,c) = cz(1,a) x(1) cz(1,b) x(1) cz(1,c) x(1) cz(1,a) x(1) cz(1,b) x(1) cz(1,c) x(1)   (6 CZ)
               (x(1) after some CZs, see KF_NX; every edge used an even number of times and every X count even, so
               the product is a Pauli Z string)
             + virtual rz(pi) corrections that cancel that Z string (computed numerically and verified).
  The whole block equals e^{i phi} * rz(alpha_s)_control (x) I_register exactly, on all 32 basis states.

Delivered KF: a-stages pure identity (phi_a = 0), b-stages kick alpha_s = 2 pi 2^(3-s) phi_b, phi_b = 1/32.
Ideal law = delta(u = 0) x F_16(1/32 - v/16): the product of the two register marginals.
Why this choice (all three variants were simulated, s5 / s9):
  * KF0 (no kick anywhere): ideal law = point mass at (0,0).  Under the SPEC section 6 readout model (record flipped,
    state kept, conditional reset on the RECORD) a readout error on ca[3] leaves the control in |1> at the start of
    b0, which then sets cb[0] = 1: KF0's noisy law has model-intrinsic key-free u-v dependence (MI 2e-3 - 2e-2
    nats/shot).  The kick in b0 makes cb[0] a fair coin whatever the control's initial Z-basis state is (the kick
    turns the X-basis component into Y before the final H), so that coupling vanishes (MI <= ~2e-6 nats/shot).
  * KF-sym (kick 1/32 in both registers): product law too, but key 1 has a strictly positive pair-statistic margin
    under it, so key 1 passes its 9 pair tests in ~100 % of 8,192-shot tables; only the independence test then
    blocks a KF "certification".  With phi_a = 0 the a-marginal is symmetric under u -> -u, which makes
    E[f_j] = E[f_{11-j}] for the rule-S statistic: no key has a positive margin (max ~1e-5, negative growth), and
    the gate's sensitivity to an injected Shor-like dependence is higher (s9).
Timing match (identical for all variants, the kick is virtual): CZ per stage [4, 8, 20, 34, 66, 66, 66, 66] (total 330 = target median; targets: a-stages 4/9/20/33,
b-stages 60-74, key average 66.2), x gates on the control per stage KF_NX (each unit ends with one x; the rest are
spread), chosen so that the K-median ASAP time of every stage measurement matches the key-averaged target value
within 52 ns (reported by s1_compile_deliver.py).
The units alternate partners so that no two identical CZs are adjacent in the DAG (InverseCancellation at
optimization_level 1 cannot remove them; x(1) between same-edge CZs also blocks CommutativeCancellation).
"""
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import compile_hdirect as C  # noqa: E402  (template + QASM emitter only)
import w8lib as L  # noqa: E402

KF_PHI_A = 0.0          # a-stage blocks: pure identity (no kick)
KF_PHI_B = 1.0 / 32.0   # b-stage blocks: fixed key-free kick, makes cb[0] a fair coin
KF_PHI = KF_PHI_B
KF_CZ = [4, 8, 20, 34, 66, 66, 66, 66]
# x(1) gates per block, fitted (s1 / logs) so that the K-median ASAP time of every stage measurement matches the
# key-averaged target measurement time within 52 ns
KF_NX = [2, 2, 16, 34, 62, 60, 60, 62]
PARTNERS = [0, 2, 3]


def _units(n):
    """Split n (even, >= 4) into units of 4 and 6 CZ."""
    assert n % 2 == 0 and n >= 4
    sizes = []
    while n > 0:
        if n % 4 == 0:
            sizes.append(4)
            n -= 4
        else:
            sizes.append(6)
            n -= 6
    return sizes


def raw_block(n_cz, n_x=None, start=0):
    """n_cz CZ (even) in units of 4 / 6, each unit ends with x(1); the remaining n_x - n_units x gates (n_x even)
    are spread evenly over the other CZ positions.  Partners cycle over local 0, 2, 3."""
    sizes = _units(n_cz)
    if n_x is None:
        n_x = n_cz
    assert n_x % 2 == 0 and len(sizes) <= n_x <= n_cz, (n_cz, n_x, len(sizes))
    seqs = []
    j = start
    for sz in sizes:
        k = sz // 2
        seqs.append([PARTNERS[(j + i) % 3] for i in range(3 if sz == 6 else 2)] * 2)
        j += 1
    # positions (unit index, cz index) that may carry an extra x: all but the last CZ of each unit
    free = [(u, i) for u, seq in enumerate(seqs) for i in range(len(seq) - 1)]
    extra = n_x - len(sizes)
    pick = set()
    if extra > 0:
        step = len(free) / extra
        pick = {free[int(step * t + step / 2)] for t in range(extra)}
        assert len(pick) == extra
    ops = []
    for u, seq in enumerate(seqs):
        for i, r in enumerate(seq):
            ops.append(("cz", L.CONTROL, r))
            if i == len(seq) - 1 or (u, i) in pick:
                ops.append(("x", L.CONTROL))
    return ops, j


def correct_to_identity(ops):
    """Append virtual rz(pi) gates so that the block is exactly e^{i phi} I (block must be a Z string up to phase)."""
    U = L.full_unitary(ops)
    dia = np.diag(U)
    off = U - np.diag(dia)
    assert np.abs(off).max() < 1e-12, "block is not diagonal"
    ph = dia[0]
    sgn = np.real_if_close(dia / ph)
    assert np.allclose(np.abs(sgn), 1) and np.allclose(np.imag(sgn), 0)
    sgn = np.real(sgn)
    zs = []
    for q in range(5):
        if sgn[1 << q] < 0:
            zs.append(q)
    # check it is exactly the Z string on zs
    idx = np.arange(32)
    pred = np.ones(32)
    for q in zs:
        pred *= np.where((idx >> q) & 1, -1.0, 1.0)
    assert np.allclose(sgn, pred), "residual is not a pure Z string"
    return ops + [("rz", q, math.pi) for q in zs], zs


def kf_block(n_cz, alpha, start=0, n_x=None):
    raw, j = raw_block(n_cz, n_x, start)
    blk, zs = correct_to_identity(raw)
    out = ([("rz", L.CONTROL, float(alpha))] if alpha != 0 else []) + blk
    return out, j


def kf_alphas(phi_a=None, phi_b=None, ma=4, mb=4):
    phi_a = KF_PHI_A if phi_a is None else phi_a
    phi_b = KF_PHI_B if phi_b is None else phi_b
    a = [2 * math.pi * 2 ** (ma - 1 - s) * phi_a for s in range(ma)]
    b = [2 * math.pi * 2 ** (mb - 1 - s) * phi_b for s in range(mb)]
    return a, b


def build_kf(phi_a=None, phi_b=None):
    """Returns (ops, blocks).  Default = delivered KF (phi_a = 0, phi_b = 1/32).  build_kf(0, 0) = KF0 (pure identity
    blocks, diagnostic only); build_kf(1/32, 1/32) = KF-sym (kick in both registers, diagnostic only)."""
    al_a, al_b = kf_alphas(phi_a, phi_b)
    blocks = []
    j = 0
    for s, n in enumerate(KF_CZ):
        alpha = al_a[s] if s < 4 else al_b[s - 4]
        b, j = kf_block(n, alpha, j, KF_NX[s])
        blocks.append(b)
    ops = C.assemble(blocks[:4], blocks[4:])
    return ops, blocks


def verify_kf_blocks(blocks, phi_a=None, phi_b=None):
    """Each block must be exactly e^{i phi} rz(alpha_s) on the control (x) I on the register (all 32 basis states)."""
    al_a, al_b = kf_alphas(phi_a, phi_b)
    out = []
    for s, b in enumerate(blocks):
        alpha = al_a[s] if s < 4 else al_b[s - 4]
        U = L.full_unitary(b)
        Rz = L.gate_matrix(("rz", L.CONTROL, alpha))
        V = Rz.conj().T @ U
        ph = V[0, 0] / abs(V[0, 0])
        dev = float(np.abs(V - ph * np.eye(32)).max())
        out.append(dict(stage=s, kick=alpha, cz=L.cz_count(b), cz_depth=L.cz_depth(b), n_x_control=sum(
            1 for o in b if o[0] == "x" and o[1] == L.CONTROL), max_abs_dev=dev, ok=dev < 1e-12,
            edges_ok=L.edges_ok(b), native_ok=L.native_ok(b)))
    return out


def kf_marginals(phi_a=None, phi_b=None):
    """Ideal register marginals of the template with fixed kicks: F_16(phi - u/16) (phi = 0 -> point mass at 0)."""
    phi_a = KF_PHI_A if phi_a is None else phi_a
    phi_b = KF_PHI_B if phi_b is None else phi_b
    u = np.arange(16)
    return L.fejer(16, phi_a - u / 16.0), L.fejer(16, phi_b - u / 16.0)


def kf_ideal_law(phi_a=None, phi_b=None):
    pa, pb = kf_marginals(phi_a, phi_b)
    return np.outer(pa, pb)
