"""kf_build.py -- key-free control circuit KF (SPEC_v4 section 1) for the H-direct / T5 / (4,4) campaign.

KF uses the SAME stage template as the targets (compile_hdirect.assemble: H, block, phase corrections on earlier
bits of the same register, H, mid-circuit measure, conditional X reset), the same layout (T5, control $3), and
oracle blocks replaced by timing-matched blocks that act as the IDENTITY ON THE REGISTER:

  block(s) = rz(alpha_s) on the control   (virtual, error-free, zero duration: a fixed phase kick)
             + n_s CZ gates, all touching the control, in units
                 V(a,b)   = cz(1,a) x(1) cz(1,b) x(1) cz(1,a) x(1) cz(1,b) x(1)                 (4 CZ, 4 x)
                 W(a,b,c) = cz(1,a) x(1) cz(1,b) x(1) cz(1,c) x(1) cz(1,a) x(1) cz(1,b) x(1) cz(1,c) x(1)   (6 CZ)
               (every edge used an even number of times, every X count even => the product is a Pauli Z string)
             + virtual rz(pi) corrections that cancel that Z string (computed numerically and verified).
  The whole block equals e^{i phi} * rz(alpha_s)_control (x) I_register exactly, on all 32 basis states.

Why a phase kick instead of a pure identity (KF0, alpha = 0, reported as a diagnostic only):
  with a pure identity the control returns to |0> in every stage and the ideal law is the point mass at (0,0).
  Under the SPEC section 6 readout model (record flipped, state kept, conditional reset on the RECORD) a readout
  error on ca[3] leaves the control in |1> at the start of stage b0, which then deterministically sets cb[0] = 1:
  KF0's noisy law has strong key-free u-v dependence created by the model itself, and the KF independence test of
  the v4 gate would reject it.  With the kick alpha_s = 2 pi 2^(3-s) phi, phi = 1/32 (a fixed, key-free eigenphase)
  the b0 outcome is a fair coin whatever the control's initial Z-basis state is (the kick moves the X-basis component
  into Y before the final H), so that coupling vanishes; the ideal law is F_16(phi -+ u/16) x F_16(phi -+ v/16), a
  product of the two register marginals.
Timing match: CZ per stage [4, 8, 20, 34, 66, 66, 66, 66] (total 330 = target median; targets: a-stages 4/9/20/33,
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

KF_PHI = 1.0 / 32.0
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


def kf_alphas(phi=KF_PHI, ma=4, mb=4):
    a = [2 * math.pi * 2 ** (ma - 1 - s) * phi for s in range(ma)]
    b = [2 * math.pi * 2 ** (mb - 1 - s) * phi for s in range(mb)]
    return a, b


def build_kf(phi=KF_PHI):
    """Returns (ops, blocks).  phi = 0 gives KF0 (pure identity blocks, diagnostic only)."""
    al_a, al_b = kf_alphas(phi)
    blocks = []
    j = 0
    for s, n in enumerate(KF_CZ):
        alpha = al_a[s] if s < 4 else al_b[s - 4]
        b, j = kf_block(n, alpha, j, KF_NX[s])
        blocks.append(b)
    ops = C.assemble(blocks[:4], blocks[4:])
    return ops, blocks


def verify_kf_blocks(blocks, phi=KF_PHI):
    """Each block must be exactly e^{i phi} rz(alpha_s) on the control (x) I on the register (all 32 basis states)."""
    al_a, al_b = kf_alphas(phi)
    out = []
    for s, b in enumerate(blocks):
        alpha = al_a[s] if s < 4 else al_b[s - 4]
        U = L.full_unitary(b)
        Rz = L.gate_matrix(("rz", L.CONTROL, alpha))
        V = Rz.conj().T @ U
        ph = V[0, 0] / abs(V[0, 0])
        dev = float(np.abs(V - ph * np.eye(32)).max())
        out.append(dict(stage=s, cz=L.cz_count(b), cz_depth=L.cz_depth(b), n_x_control=sum(
            1 for o in b if o[0] == "x" and o[1] == L.CONTROL), max_abs_dev=dev, ok=dev < 1e-12,
            edges_ok=L.edges_ok(b), native_ok=L.native_ok(b)))
    return out


def kf_ideal_law(phi=KF_PHI, sign=+1):
    u = np.arange(16)
    pa = L.fejer(16, sign * phi - u / 16.0)
    return np.outer(pa, pa)
