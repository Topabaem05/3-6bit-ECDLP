"""dmsim: exact branch-tracking simulators for the 5-qubit dynamic circuit.

* run_statevector_branches(ops): noiseless; one unnormalised statevector per classical
  record (2^8 = 256 records at the end).
* BranchDM: density matrix per classical record with
    - uniform Pauli (depolarizing) channels after sx/x (1Q) and cz (2Q)
    - thermal relaxation (T1 amplitude damping + pure dephasing to T2) during every gate
      and during every idle gap, using an ASAP schedule on the 5 qubits
    - symmetric assignment error on every (mid-circuit) measurement: the recorded bit is
      flipped with prob e_ro while the state collapses to the true outcome; the
      conditional reset / feed-forward then acts on the (possibly wrong) record
    - feed-forward latency before a conditional block whose bit was just measured
  All noise parameters are ASSUMPTIONS supplied by the caller.

Classical record index: ca[i] -> bit i, cb[i] -> bit 4+i.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

import r1lib as L

N = 5
PAULI = {
    "I": np.eye(2, dtype=complex),
    "X": np.array([[0, 1], [1, 0]], dtype=complex),
    "Y": np.array([[0, -1j], [1j, 0]], dtype=complex),
    "Z": np.array([[1, 0], [0, -1]], dtype=complex),
}


def bitpos(reg_i):
    reg, i = reg_i
    return i + (4 if reg == "cb" else 0)


# ------------------------------------------------------------------ noiseless branches
def run_statevector_branches(ops, psi0=None):
    psi = np.zeros((32, 1), dtype=complex)
    if psi0 is None:
        psi[0, 0] = 1.0
    else:
        psi[:, 0] = psi0
    rec = np.zeros(1, dtype=np.int64)

    def apply_seq(Psi, seq):
        for op in seq:
            if op[0] == "cz":
                Psi = L.apply_cz(Psi, op[1], op[2])
            else:
                Psi = L.apply_1q(Psi, L.op_matrix_1q(op), op[1])
        return Psi

    pending = []
    for op in ops:
        if op[0] in ("rz", "sx", "x", "cz"):
            pending.append(op)
            continue
        psi = apply_seq(psi, pending)
        pending = []
        if op[0] == "measure":
            q, b = op[1], bitpos(op[2])
            sel = (np.arange(32) >> q) & 1
            p0 = psi * (sel == 0)[:, None]
            p1 = psi * (sel == 1)[:, None]
            psi = np.concatenate([p0, p1], axis=1)
            rec = np.concatenate([rec, rec | (1 << b)])
        elif op[0] == "if":
            b = bitpos(op[1])
            m = ((rec >> b) & 1) == 1
            if m.any():
                psi[:, m] = apply_seq(psi[:, m], op[2])
    psi = apply_seq(psi, pending)
    probs = np.zeros(256)
    np.add.at(probs, rec, np.sum(np.abs(psi) ** 2, axis=0))
    return probs


def record_to_uv(probs256, lsb_first=True):
    """P[u, v] with u from ca bits, v from cb bits (LSB-first: ca[0] is bit 0 of u)."""
    P = np.zeros((16, 16))
    for rec in range(256):
        a, b = rec & 15, rec >> 4
        if not lsb_first:
            a = int(f"{a:04b}"[::-1], 2)
            b = int(f"{b:04b}"[::-1], 2)
        P[a, b] += probs256[rec]
    return P


# ------------------------------------------------------------------ superoperators
def sop_from_kraus_1q(Ks):
    return sum(np.einsum("ab,cd->acbd", K, K.conj()) for K in Ks)  # [ro, co, ri, ci]


def sop_from_kraus_2q(Ks):
    S = 0
    for K in Ks:
        K4 = K.reshape(2, 2, 2, 2)  # [ra_o, rb_o, ra_i, rb_i]  (a = first qubit = MSB of K)
        S = S + np.einsum("abef,cdgh->abcdefgh", K4, K4.conj())
    return S  # [ra_o, rb_o, ca_o, cb_o, ra_i, rb_i, ca_i, cb_i]


def compose1(S2, S1):  # S2 after S1
    return (S2.reshape(4, 4) @ S1.reshape(4, 4)).reshape(2, 2, 2, 2)


def compose2(S2, S1):
    return (S2.reshape(16, 16) @ S1.reshape(16, 16)).reshape((2,) * 8)


def kron_sop(Sa, Sb):
    return np.einsum("aceg,bdfh->abcdefgh", Sa, Sb)


ID1 = sop_from_kraus_1q([np.eye(2, dtype=complex)])


def relax_sop(t, T1, T2):
    """Zero-temperature thermal relaxation for duration t (seconds)."""
    if t <= 0 or (T1 is None and T2 is None):
        return ID1
    g = 1.0 - math.exp(-t / T1)
    coh = math.exp(-t / T2)
    S = np.zeros((2, 2, 2, 2), dtype=complex)
    S[0, 0, 0, 0] = 1.0
    S[0, 0, 1, 1] = g
    S[1, 1, 1, 1] = 1.0 - g
    S[0, 1, 0, 1] = coh
    S[1, 0, 1, 0] = coh
    return S


def relax_avg_infidelity(t, T1, T2):
    """Average gate infidelity of the 1Q relaxation channel (for budgeting)."""
    if t <= 0:
        return 0.0
    g = 1.0 - math.exp(-t / T1)
    coh = math.exp(-t / T2)
    # process fidelity F_pro = (|1 + sqrt-terms|) : for this channel F_pro = (1 + (1-g) + 2 coh)/4
    Fpro = (2.0 - g + 2.0 * coh) / 4.0
    return (2 * (1 - Fpro)) / 3.0


def dep1_sop(p_pauli):
    Ks = [math.sqrt(1 - p_pauli) * PAULI["I"]] + [math.sqrt(p_pauli / 3) * PAULI[k] for k in "XYZ"]
    return sop_from_kraus_1q(Ks)


def dep2_sop(p_pauli):
    Ks = []
    for a in "IXYZ":
        for b in "IXYZ":
            w = (1 - p_pauli) if a + b == "II" else p_pauli / 15
            Ks.append(math.sqrt(w) * np.kron(PAULI[a], PAULI[b]))
    return sop_from_kraus_2q(Ks)


def unitary_sop_1q(U):
    return sop_from_kraus_1q([U])


CZ_SOP = sop_from_kraus_2q([np.diag([1, 1, 1, -1]).astype(complex)])


@dataclass
class Noise:
    e1: float = 0.0          # 1Q average gate infidelity (sx, x)
    e2: float = 0.0          # 2Q average gate infidelity (cz)
    e_ro: float = 0.0        # assignment error of each (mid-circuit) measurement
    T1: float | None = None  # seconds
    T2: float | None = None
    t1q: float = 32e-9
    t2q: float = 68e-9
    t_meas: float = 0.5e-6
    t_ff: float = 0.5e-6     # feed-forward latency after a fresh measurement
    t_if_old: float = 0.0    # extra latency of a conditional on an old bit
    budget_relax: bool = False  # True: subtract relaxation infidelity from e1/e2 (Aer from_backend style)
    idle_relax: bool = True

    @property
    def relax_on(self):
        return self.T1 is not None and self.T2 is not None


class BranchDM:
    def __init__(self, noise: Noise):
        self.nz = noise
        self.R = np.zeros((1,) + (2,) * 10, dtype=complex)
        self.R[(0,) * 11] = 1.0
        self.rec = np.zeros(1, dtype=np.int64)
        self.pend = [ID1.copy() for _ in range(N)]
        self.time = [0.0] * N
        self.bit_time = {}
        self.stats = dict(n2q=0, n1q=0, idle_time=[0.0] * N)
        nz = noise
        self._relax_cache = {}
        r1 = relax_avg_infidelity(nz.t1q, nz.T1, nz.T2) if nz.relax_on else 0.0
        r2 = 2 * relax_avg_infidelity(nz.t2q, nz.T1, nz.T2) if nz.relax_on else 0.0  # approx
        e1 = max(0.0, nz.e1 - r1) if nz.budget_relax else nz.e1
        e2 = max(0.0, nz.e2 - r2) if nz.budget_relax else nz.e2
        self.p1 = 1.5 * e1    # avg infidelity -> uniform Pauli prob (d=2): p = (d+1)/d r
        self.p2 = 1.25 * e2   # d=4
        self.D1 = dep1_sop(self.p1)
        self.D2 = dep2_sop(self.p2)
        self.RL1 = self.relax(nz.t1q)
        self.RL2 = self.relax(nz.t2q)
        self.CZN = compose2(compose2(kron_sop(self.RL2, self.RL2), self.D2), CZ_SOP)

    # ---------------------------------------------------------------- helpers
    def relax(self, t):
        if not self.nz.relax_on or t <= 0:
            return ID1
        key = round(t * 1e12)
        S = self._relax_cache.get(key)
        if S is None:
            S = relax_sop(t, self.nz.T1, self.nz.T2)
            self._relax_cache[key] = S
        return S

    @staticmethod
    def _ax(q):
        return 1 + (N - 1 - q), 1 + N + (N - 1 - q)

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
                self.pend[q] = compose1(self.relax(dt), self.pend[q])
            self.stats["idle_time"][q] += dt
            self.time[q] = t

    def flush(self, q):
        if not np.allclose(self.pend[q], ID1, atol=0, rtol=0):
            self.R = self._apply1(self.R, self.pend[q], q)
        self.pend[q] = ID1.copy()

    # ---------------------------------------------------------------- ops
    def gate1(self, op):
        q = op[1]
        U = L.op_matrix_1q(op)
        S = unitary_sop_1q(U)
        if op[0] == "rz":
            self.pend[q] = compose1(S, self.pend[q])  # virtual, error-free, zero duration
            return
        S = compose1(self.RL1, compose1(self.D1, S))
        self.pend[q] = compose1(S, self.pend[q])
        self.time[q] += self.nz.t1q
        self.stats["n1q"] += 1

    def cz(self, a, b):
        t0 = max(self.time[a], self.time[b])
        self.idle_to(a, t0)
        self.idle_to(b, t0)
        S = compose2(self.CZN, kron_sop(self.pend[a], self.pend[b]))
        self.R = self._apply2(self.R, S, a, b)
        self.pend[a] = ID1.copy()
        self.pend[b] = ID1.copy()
        self.time[a] = self.time[b] = t0 + self.nz.t2q
        self.stats["n2q"] += 1

    def measure(self, q, b):
        self.flush(q)
        t0 = self.time[q]
        ar, ac = self._ax(q)
        idx0 = [slice(None)] * 11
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
        rec0 = (1 - e) * R0 + e * R1
        rec1 = e * R0 + (1 - e) * R1
        self.R = np.concatenate([rec0, rec1], axis=0)
        self.rec = np.concatenate([self.rec, self.rec | (1 << b)])
        self.time[q] = t0 + self.nz.t_meas
        self.bit_time[b] = self.time[q]

    def cond(self, b, body):
        qs = {op[1] for op in body}
        assert len(qs) == 1 and all(op[0] in ("rz", "sx", "x") for op in body)
        q = qs.pop()
        self.flush(q)
        bt = self.bit_time[b]
        fresh = abs(bt - self.time[q]) < 1e-15  # measured immediately before
        t0 = max(self.time[q], bt + self.nz.t_ff) if fresh else self.time[q] + self.nz.t_if_old
        # the latency is idle time for the conditioned qubit
        self.idle_to(q, t0)
        self.flush(q)
        S_body = ID1
        dur = 0.0
        for op in body:
            S = unitary_sop_1q(L.op_matrix_1q(op))
            if op[0] != "rz":
                S = compose1(self.RL1, compose1(self.D1, S))
                dur += self.nz.t1q
            S_body = compose1(S, S_body)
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
            elif k == "measure":
                self.measure(op[1], bitpos(op[2]))
            elif k == "if":
                self.cond(bitpos(op[1]), op[2])
            else:
                raise ValueError(op)
        for q in range(N):
            self.flush(q)
        return self

    # generic extra instructions for idealised/hypothetical circuits
    def full_unitary(self, U):
        for q in range(N):
            self.flush(q)
        Ut = U.reshape((2,) * 10)
        B = self.R.shape[0]
        R = self.R.reshape(B, 32, 32)
        R = np.einsum("ij,bjk,lk->bil", U, R, U.conj())
        self.R = R.reshape(self.R.shape)

    def global_depolarize(self, lam):
        for q in range(N):
            self.flush(q)
        B = self.R.shape[0]
        R = self.R.reshape(B, 32, 32)
        tr = np.einsum("bii->b", R)
        R = (1 - lam) * R + lam * tr[:, None, None] * np.eye(32)[None] / 32
        self.R = R.reshape(self.R.shape)

    def probs256(self):
        B = self.R.shape[0]
        tr = np.real(np.einsum("bii->b", self.R.reshape(B, 32, 32)))
        P = np.zeros(256)
        np.add.at(P, self.rec, tr)
        return P
