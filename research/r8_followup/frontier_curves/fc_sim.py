"""fc_sim.py -- n-qubit generalisation of the R1 exact branch density-matrix simulator (dmsim.BranchDM) for the
semiclassical Shor-ECDLP circuits of F-B, plus a PROXY circuit builder.

The noise model is the R1/SPEC one, unchanged: depolarising after sx/x (p = 1.5 e1) and cz (p = 1.25 e2), thermal
relaxation during gates and ASAP idle gaps, symmetric assignment error on every mid-circuit measurement (state collapses
to the true outcome, feed-forward acts on the recorded bit), feed-forward latency after a fresh measurement.
Superoperator helpers are imported read-only from research/r1_qasm_audit/dmsim.py; the class below is dmsim.BranchDM
with N -> n qubits and nbits record bits (record bit of ca[i] = i, of cb[i] = m_a + i).

Extra instructions (proxy only):
  ('perm', ctrl, reg_qubits, table)  ideal controlled permutation |c, l> -> |c, table[l]^c>, noise-free, zero time
  ('n1', q)                          noise of one sx gate (depolarising + relaxation for t1q) without its unitary
Proxy block for a stage with n_cz CZ and n_1q one-qubit gates = ('perm', ...) followed by n_cz/2 identity CZ pairs
cycling over the layout edges (the W4 padding recipe) interleaved with n_1q ('n1', q) noise ops.
"""
from __future__ import annotations

import math
import sys

import numpy as np

sys.path.insert(0, "/Users/topamini/code/양자연구/research/r1_qasm_audit")
import dmsim as DM  # noqa: E402
import r1lib as RL  # noqa: E402

ID1 = DM.ID1

SETTINGS = {
    # SPEC section 6 / REPORT section 0.3 (assumptions)
    "K-median": dict(e1=2.5e-4, e2=2.0e-3, e_ro=1.5e-2, T1=265e-6, T2=136e-6, t_meas=0.6e-6, t_ff=0.6e-6),
    "K-good": dict(e1=2.0e-4, e2=1.0e-3, e_ro=1.0e-2, T1=300e-6, T2=200e-6, t_meas=0.6e-6, t_ff=0.6e-6),
    "K-layered": dict(e1=2.5e-4, e2=3.35e-3, e_ro=1.5e-2, T1=265e-6, T2=136e-6, t_meas=0.6e-6, t_ff=0.6e-6),
}


def scaled(name, f):
    """K-median x f style scaling (REPORT 0.3): e1, e2, e_ro x f, T1, T2 / f."""
    s = dict(SETTINGS[name])
    s["e1"] *= f
    s["e2"] *= f
    s["e_ro"] *= f
    s["T1"] /= f
    s["T2"] /= f
    return s


def make_noise(s):
    return DM.Noise(e1=s["e1"], e2=s["e2"], e_ro=s["e_ro"], T1=s["T1"], T2=s["T2"], t1q=32e-9, t2q=68e-9,
                    t_meas=s["t_meas"], t_ff=s["t_ff"])


class BranchDMn:
    def __init__(self, noise, n, ma, mb):
        self.nz = noise
        self.n = n
        self.ma, self.mb = ma, mb
        self.nbits = ma + mb
        self.R = np.zeros((1,) + (2,) * (2 * n), dtype=complex)
        self.R[(0,) * (2 * n + 1)] = 1.0
        self.rec = np.zeros(1, dtype=np.int64)
        self.pend = [ID1.copy() for _ in range(n)]
        self.time = [0.0] * n
        self.bit_time = {}
        nz = noise
        self._relax_cache = {}
        self.p1 = 1.5 * nz.e1
        self.p2 = 1.25 * nz.e2
        self.D1 = DM.dep1_sop(self.p1)
        self.D2 = DM.dep2_sop(self.p2)
        self.RL1 = self.relax(nz.t1q)
        self.RL2 = self.relax(nz.t2q)
        self.CZN = DM.compose2(DM.compose2(DM.kron_sop(self.RL2, self.RL2), self.D2), DM.CZ_SOP)
        self.N1 = DM.compose1(self.RL1, self.D1)

    def bitpos(self, reg_i):
        reg, i = reg_i
        return i + (self.ma if reg == "cb" else 0)

    def relax(self, t):
        if not self.nz.relax_on or t <= 0:
            return ID1
        key = round(t * 1e12)
        S = self._relax_cache.get(key)
        if S is None:
            S = DM.relax_sop(t, self.nz.T1, self.nz.T2)
            self._relax_cache[key] = S
        return S

    def _ax(self, q):
        return 1 + (self.n - 1 - q), 1 + self.n + (self.n - 1 - q)

    def _apply1(self, R, S, q):
        ar, ac = self._ax(q)
        T = np.tensordot(S, R, axes=([2, 3], [ar, ac]))
        return np.moveaxis(T, [0, 1], [ar, ac])

    def _apply2(self, R, S, a, b):
        ara, aca = self._ax(a)
        arb, acb = self._ax(b)
        T = np.tensordot(S, R, axes=([4, 5, 6, 7], [ara, arb, aca, acb]))
        return np.moveaxis(T, [0, 1, 2, 3], [ara, arb, aca, acb])

    def idle_to(self, q, t):
        dt = t - self.time[q]
        if dt > 1e-15:
            if self.nz.idle_relax:
                self.pend[q] = DM.compose1(self.relax(dt), self.pend[q])
            self.time[q] = t

    def flush(self, q):
        if not np.allclose(self.pend[q], ID1, atol=0, rtol=0):
            self.R = self._apply1(self.R, self.pend[q], q)
        self.pend[q] = ID1.copy()

    def gate1(self, op):
        q = op[1]
        S = DM.unitary_sop_1q(RL.op_matrix_1q(op))
        if op[0] == "rz":
            self.pend[q] = DM.compose1(S, self.pend[q])
            return
        S = DM.compose1(self.RL1, DM.compose1(self.D1, S))
        self.pend[q] = DM.compose1(S, self.pend[q])
        self.time[q] += self.nz.t1q

    def noise1(self, q):
        self.pend[q] = DM.compose1(self.N1, self.pend[q])
        self.time[q] += self.nz.t1q

    def cz(self, a, b):
        t0 = max(self.time[a], self.time[b])
        self.idle_to(a, t0)
        self.idle_to(b, t0)
        S = DM.compose2(self.CZN, DM.kron_sop(self.pend[a], self.pend[b]))
        self.R = self._apply2(self.R, S, a, b)
        self.pend[a] = ID1.copy()
        self.pend[b] = ID1.copy()
        self.time[a] = self.time[b] = t0 + self.nz.t2q

    def perm(self, ctrl, regq, table):
        qs = [ctrl] + list(regq)
        t0 = max(self.time[q] for q in qs)
        for q in qs:
            self.idle_to(q, t0)
            self.flush(q)
        n = self.n
        D = 1 << n
        idx = np.arange(D)
        c = (idx >> ctrl) & 1
        lab = np.zeros(D, dtype=np.int64)
        for i, q in enumerate(regq):
            lab |= ((idx >> q) & 1) << i
        new_lab = np.where(c == 1, np.asarray(table)[lab], lab)
        out = idx.copy()
        for i, q in enumerate(regq):
            out &= ~(1 << q)
            out |= ((new_lab >> i) & 1) << q
        Pinv = np.empty(D, dtype=np.int64)
        Pinv[out] = idx
        B = self.R.shape[0]
        R = self.R.reshape(B, D, D)
        R = R[:, Pinv][:, :, Pinv]
        self.R = R.reshape(self.R.shape)

    def measure(self, q, b):
        self.flush(q)
        t0 = self.time[q]
        ar, ac = self._ax(q)
        idx0 = [slice(None)] * (2 * self.n + 1)
        R0 = np.zeros_like(self.R)
        R1 = np.zeros_like(self.R)
        sl0 = list(idx0)
        sl0[ar] = 0
        sl0[ac] = 0
        sl1 = list(idx0)
        sl1[ar] = 1
        sl1[ac] = 1
        R0[tuple(sl0)] = self.R[tuple(sl0)]
        R1[tuple(sl1)] = self.R[tuple(sl1)]
        e = self.nz.e_ro
        self.R = np.concatenate([(1 - e) * R0 + e * R1, e * R0 + (1 - e) * R1], axis=0)
        self.rec = np.concatenate([self.rec, self.rec | (1 << b)])
        self.time[q] = t0 + self.nz.t_meas
        self.bit_time[b] = self.time[q]

    def cond(self, b, body):
        qs = {op[1] for op in body}
        assert len(qs) == 1 and all(op[0] in ("rz", "sx", "x") for op in body)
        q = qs.pop()
        self.flush(q)
        bt = self.bit_time[b]
        fresh = abs(bt - self.time[q]) < 1e-15
        t0 = max(self.time[q], bt + self.nz.t_ff) if fresh else self.time[q] + self.nz.t_if_old
        self.idle_to(q, t0)
        self.flush(q)
        S_body = ID1
        dur = 0.0
        for op in body:
            S = DM.unitary_sop_1q(RL.op_matrix_1q(op))
            if op[0] != "rz":
                S = DM.compose1(self.RL1, DM.compose1(self.D1, S))
                dur += self.nz.t1q
            S_body = DM.compose1(S, S_body)
        S_idle = self.relax(dur)
        m = ((self.rec >> b) & 1) == 1
        if m.any():
            self.R[m] = self._apply1(self.R[m], S_body, q)
        if (~m).any() and dur > 0:
            self.R[~m] = self._apply1(self.R[~m], S_idle, q)
        self.time[q] = t0 + dur

    def run_ops(self, ops):
        for op in ops:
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
        for q in range(self.n):
            self.flush(q)
        return self

    def probs(self):
        B = self.R.shape[0]
        D = 1 << self.n
        tr = np.real(np.einsum("bii->b", self.R.reshape(B, D, D)))
        P = np.zeros(1 << self.nbits)
        np.add.at(P, self.rec, tr)
        return P

    def law_uv(self):
        P = self.probs()
        Ma, Mb = 1 << self.ma, 1 << self.mb
        rec = np.arange(1 << self.nbits)
        u = rec & (Ma - 1)
        v = rec >> self.ma
        Q = np.zeros((Ma, Mb))
        np.add.at(Q, (u, v), P)
        return Q

    def duration(self):
        return max(self.time)


# ------------------------------------------------------------------ circuits
H_OPS = lambda q: [("rz", q, math.pi / 2), ("sx", q), ("rz", q, math.pi / 2)]


def stage_tail(ctrl, reg, i, done_bits):
    """phase corrections from earlier bits of the same register, H, measure, conditional reset.
    done_bits: list of (reg, t) earlier bits in this register."""
    ops = []
    for (rg, t) in done_bits:
        ops.append(("if", (rg, t), [("rz", ctrl, -math.pi / (2 ** (i - t)))]))
    ops += H_OPS(ctrl)
    ops.append(("measure", ctrl, (reg, i)))
    ops.append(("if", (reg, i), [("x", ctrl)]))
    return ops


def proxy_block(ctrl, regq, table, n_cz, n_1q, edges):
    ops = [("perm", ctrl, list(regq), list(map(int, table)))]
    npairs = int(round(n_cz / 2))
    n1 = int(round(n_1q))
    k1 = 0
    for p in range(npairs):
        a, b = edges[p % len(edges)]
        ops.append(("cz", a, b))
        ops.append(("cz", a, b))
        # distribute the one-qubit-gate noise evenly over the block (on the qubits just used)
        target = int(round((p + 1) * n1 / max(npairs, 1)))
        while k1 < target:
            ops.append(("n1", a if k1 % 2 == 0 else b))
            k1 += 1
    while k1 < n1:
        ops.append(("n1", ctrl))
        k1 += 1
    return ops


def proxy_circuit(r, ma, mb, d, stage_cz, stage_1q, layout, perm_of_k):
    """semiclassical QPE proxy: a-stages constants [2^(ma-1-s)]G, b-stages [2^(mb-1-s) d]G (d used ONLY to build the
    simulated public input; the decoder never sees it).  perm_of_k(k) -> label table of pi_[k]G (length 2^L)."""
    ctrl = layout["ctrl"]
    regq = layout["reg"]
    edges = layout["edges"]
    ops = []
    si = 0
    for reg, m, mult in (("ca", ma, 1), ("cb", mb, d)):
        done = []
        for i in range(m):
            k = (pow(2, m - 1 - i, r) * mult) % r
            ops += H_OPS(ctrl)
            ops += proxy_block(ctrl, regq, perm_of_k(k), stage_cz[si], stage_1q[si], edges)
            ops += stage_tail(ctrl, reg, i, done)
            done.append((reg, i))
            si += 1
    return ops


def simulate(ops, setting, n, ma, mb):
    sim = BranchDMn(make_noise(setting), n, ma, mb)
    sim.run_ops(ops)
    return sim.law_uv(), sim.duration()
