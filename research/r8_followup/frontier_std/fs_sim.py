"""fs_sim.py -- proxy laws for ALL keys and for a key-free control (KF) of the H-direct-like design at prime r.

Model = FR-C proxy (frontier_curves/fc_sim.py, unchanged physics): per stage an ideal controlled permutation pi_C
(noise-free, zero time) followed by kappa x (stage CZ budget) identity-CZ-pair noise cycling over the layout edges and
2.2 x kappa x budget one-qubit-gate noise; SPEC section 6 noise (depolarising, relaxation in gates and ASAP idles,
symmetric MCM assignment error, feed-forward latency); kappa fitted by FR-C at r = 11 (H-direct, per setting).

Only change here: a speed-up.  Two identical consecutive CZs on the same edge (the proxy's identity pairs) are applied
as ONE composed two-qubit superoperator (CZN o CZN o pending).  This is exact: after the first CZ both qubits share the
same clock, so the second CZ has no idle and no pending one-qubit map.  t0_selftest.py checks max |law difference|
against the unmodified fc_sim.BranchDMn.

KF proxy (key-free control, as w8_hdirect/kf_build.py): the same stage template and the same per-stage noise budget,
the controlled permutation replaced by the identity on the register; a-stages no kick, b-stage s a virtual
rz(2 pi 2^(mb-1-s) phi_b) on the control with phi_b = 1/2^(mb+1) (r = 11: 1/32).  Ideal law delta(u=0) x F_Mb(phi_b - v/Mb).
"""
from __future__ import annotations

import fs_lib as FS  # noqa: F401  (sets sys.path, disables bytecode)

import math  # noqa: E402

import numpy as np  # noqa: E402

import dmsim as DM  # noqa: E402
import fc_sim as S  # noqa: E402


class BranchDMfast(S.BranchDMn):
    def __init__(self, noise, n, ma, mb):
        super().__init__(noise, n, ma, mb)
        self.CZN2 = DM.compose2(self.CZN, self.CZN)

    def czpair(self, a, b):
        t0 = max(self.time[a], self.time[b])
        self.idle_to(a, t0)
        self.idle_to(b, t0)
        Sop = DM.compose2(self.CZN2, DM.kron_sop(self.pend[a], self.pend[b]))
        self.R = self._apply2(self.R, Sop, a, b)
        self.pend[a] = S.ID1.copy()
        self.pend[b] = S.ID1.copy()
        self.time[a] = self.time[b] = t0 + 2 * self.nz.t2q

    def run_ops(self, ops):
        i = 0
        n = len(ops)
        while i < n:
            op = ops[i]
            if op[0] == "cz" and i + 1 < n and ops[i + 1][0] == "cz" and ops[i + 1][1] == op[1] and ops[i + 1][2] == op[2]:
                self.czpair(op[1], op[2])
                i += 2
                continue
            S.BranchDMn.run_ops(self, [op]) if False else self._one(op)
            i += 1
        for q in range(self.n):
            self.flush(q)
        return self

    def _one(self, op):
        k = op[0]
        if k == "cz":
            self.cz(op[1], op[2])
        elif k in ("rz", "sx", "x"):
            self.gate1(op)
        elif k == "n1":
            self.noise1(op[1])
        elif k == "perm":
            self.perm(op[1], op[2], op[3])
        elif k == "measure":
            b = op[2] if isinstance(op[2], int) else self.bitpos(op[2])
            self.measure(op[1], b)
        elif k == "if":
            b = op[1] if isinstance(op[1], int) else self.bitpos(op[1])
            self.cond(b, op[2])
        else:
            raise ValueError(op)


def perm_fn(r):
    C = FS.curve_of(r)
    L = (r - 1).bit_length()
    N = 1 << L

    def pk(k):
        return np.concatenate([C.perm(C.mul(k)), np.arange(r, N)])
    return pk


def kf_circuit(r, ma, mb, stage_cz, stage_1q, layout):
    """Proxy KF: identity register blocks, b-stage virtual kicks (see module docstring)."""
    ctrl, regq, edges = layout["ctrl"], layout["reg"], layout["edges"]
    L = len(regq)
    ident = list(range(1 << L))
    phi_b = 1.0 / (1 << (mb + 1))
    ops = []
    si = 0
    for reg, m in (("ca", ma), ("cb", mb)):
        done = []
        for i in range(m):
            ops += S.H_OPS(ctrl)
            if reg == "cb":
                ops.append(("rz", ctrl, 2 * math.pi * (2 ** (m - 1 - i)) * phi_b))
            ops += S.proxy_block(ctrl, regq, ident, stage_cz[si], stage_1q[si], edges)
            ops += S.stage_tail(ctrl, reg, i, done)
            done.append((reg, i))
            si += 1
    return ops


def build_ops(r, ma, mb, d, B, kappa):
    """d = key (1..r-1) or 'KF'."""
    L = (r - 1).bit_length()
    lay = FS.LAYS[L]
    bud = FS.stage_budgets(r, ma, mb, B)
    scz = [kappa * b for b in bud]
    s1q = [FS.ONEQ * kappa * b for b in bud]
    if d == "KF":
        return kf_circuit(r, ma, mb, scz, s1q, lay), L + 1, bud
    return S.proxy_circuit(r, ma, mb, int(d), scz, s1q, lay, perm_fn(r)), L + 1, bud


def simulate_law(r, ma, mb, d, B, kappa, setting, scale, fast=True):
    ops, nq, bud = build_ops(r, ma, mb, d, B, kappa)
    noise = S.make_noise(FS.setting_params(setting, scale))
    sim = (BranchDMfast if fast else S.BranchDMn)(noise, nq, ma, mb)
    sim.run_ops(ops)
    return sim.law_uv(), sim.duration(), float(sum(bud))


def kf_ideal(ma, mb):
    import fc_lib as F
    Mb = 1 << mb
    phi_b = 1.0 / (1 << (mb + 1))
    pv = F.fejer(Mb, phi_b - np.arange(Mb) / Mb)
    Q = np.zeros((1 << ma, Mb))
    Q[0] = pv
    return Q
