"""physlib.py -- R6 / kf_gap / physics: extended exact branch density-matrix simulator for the recycled-control
semiclassical circuit (H-direct / T5 / (4,4), KF, KF0, CAL-type circuits).

PhysBranchDM subclasses R1 dmsim.BranchDM (imported read-only, never modified) and adds hardware mechanisms that
SPEC section 6 / dmsim do NOT contain.  All parameters are ASSUMPTIONS supplied by the caller; with every extra
parameter at its default the simulator reproduces dmsim exactly (checked in p1_selftest.py).

Extra mechanisms (all incoherent unless stated):
  * asymmetric assignment error: P(record 1 | true 0) = e01, P(record 0 | true 1) = e10 (state collapses to the true
    outcome, the conditional reset acts on the RECORD -- the dmsim semantics, i.e. every assignment error is a
    failed reset).
  * non-QND post-measurement flip ("record right, state wrong"): after the record is assigned and before the
    conditional X, the control flips 0 -> 1 with prob q0 and 1 -> 0 with prob q1.  Optional restriction to some
    stage boundaries (record bit indices, 3 = the a -> b boundary ca[3] -> b0).
  * leakage of the control to |2>: per CZ that touches the control (from |1>_c, prob pL_cz) and per measurement
    (from the collapsed outcome-1 part, prob pL_meas).  The leaked sector RL has the shape of R; its control slot is a
    placeholder |0><0|.  In RL: register gates act normally; a CZ with the leaked control acts on the partner as
    `leak_cz` ('dephase' = full Z dephasing, 'none', or ('phase', phi)); 1Q gates and the conditional X do not act on
    |2>; a measurement records 1 with prob p21 and leaves |2>; |2> decays to |1> with time constant T_L (transfer to
    R with the control in |1>, evaluated at the control's CZ / measure / conditional events).
  * register -> control readout crosstalk: the assignment error of the control grows by kappa per excited
    register neighbour of the control (T5 neighbours of local 1: locals 0, 2, 3).  Implemented as the exact POVM
    (it partially dephases those neighbours).
  * spectator Stark phase: coherent rz(theta) on every register qubit at every control measurement.
  * imperfect shot initialisation: independent bit flip at t = 0 on the control (p_init_c) and on each register
    qubit (p_init_r).
Classical record index (dmsim): ca[i] -> bit i, cb[i] -> bit 4+i.  u = rec & 15, v = rec >> 4, cell = 16u + v.
"""
from __future__ import annotations

import math
import os
import sys
from dataclasses import dataclass, field

import numpy as np

ROOT = "/Users/topamini/code/양자연구/research"
R6 = os.path.join(ROOT, "r6_m4_redesign")
for _p in (os.path.join(ROOT, "r1_qasm_audit"), os.path.join(R6, "w8_hdirect"), os.path.join(R6, "w9_rules3")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import dmsim  # noqa: E402  (read-only import)
import r1lib as RL1  # noqa: E402

N = 5
ID1 = dmsim.ID1 if hasattr(dmsim, "ID1") else np.eye(4, dtype=complex)
CONTROL = 1
NEIGHBOURS = (0, 2, 3)  # T5 register neighbours of the control (local 1)


@dataclass
class PhysExtra:
    e01: float | None = None      # P(rec 1 | true 0); None -> dmsim e_ro
    e10: float | None = None      # P(rec 0 | true 1); None -> dmsim e_ro
    q0: float = 0.0               # non-QND flip 0 -> 1 after readout, before conditional X
    q1: float = 0.0               # non-QND flip 1 -> 0
    qnd_bits: tuple | None = None  # record bit indices after which q0/q1 act (None = all 8)
    pL_cz: float = 0.0            # control leakage per CZ touching the control (from |1>_c)
    pL_meas: float = 0.0          # control leakage per measurement (from the outcome-1 part)
    p21: float = 0.9              # P(record 1 | control in |2>)
    T_L: float | None = None      # |2> -> |1> decay time (s); None -> T1 / 2; math.inf -> no decay
    leak_cz: object = "dephase"   # effect of a CZ with the leaked control on the partner
    kappa: float = 0.0            # extra assignment error per excited register neighbour
    stark: float = 0.0            # coherent rz angle on each register qubit at each control measurement
    p_init_c: float = 0.0
    p_init_r: float = 0.0
    control: int = CONTROL

    @property
    def leak_on(self):
        return self.pL_cz > 0 or self.pL_meas > 0


def _sop1(Ks):
    return dmsim.sop_from_kraus_1q([np.asarray(K, dtype=complex) for K in Ks])


def bitflip_sop(p):
    return _sop1([math.sqrt(1 - p) * np.eye(2), math.sqrt(p) * np.array([[0, 1], [1, 0]])])


def nonqnd_sop(q0, q1):
    return _sop1([np.diag([math.sqrt(1 - q0), math.sqrt(1 - q1)]),
                  math.sqrt(q0) * np.array([[0, 0], [1, 0]]),
                  math.sqrt(q1) * np.array([[0, 1], [0, 0]])])


DEPHASE_SOP = _sop1([math.sqrt(0.5) * np.eye(2), math.sqrt(0.5) * np.diag([1, -1])])


class PhysBranchDM(dmsim.BranchDM):
    def __init__(self, noise: dmsim.Noise, extra: PhysExtra | None = None):
        super().__init__(noise)
        self.x = extra or PhysExtra()
        x = self.x
        self.c = x.control
        self.RL = np.zeros_like(self.R)
        self.tL = 0.0
        if x.T_L is None:
            self.TL = (noise.T1 / 2.0) if noise.T1 is not None else math.inf
        else:
            self.TL = x.T_L
        if x.leak_cz == "dephase":
            self.LEAKCZ = DEPHASE_SOP
        elif x.leak_cz == "none":
            self.LEAKCZ = ID1.copy()
        else:
            kind, phi = x.leak_cz
            assert kind == "phase"
            self.LEAKCZ = dmsim.unitary_sop_1q(np.diag([1, np.exp(1j * phi)]))
        self.NQ = nonqnd_sop(x.q0, x.q1) if (x.q0 > 0 or x.q1 > 0) else None
        self.STARK = (dmsim.unitary_sop_1q(RL1.op_matrix_1q(("rz", 0, x.stark))) if x.stark != 0 else None)
        self.stats.update(leak_in=0.0, leak_decay=0.0)
        # imperfect initialisation
        if x.p_init_c > 0:
            self.R = self._apply1(self.R, bitflip_sop(x.p_init_c), self.c)
        if x.p_init_r > 0:
            for q in range(N):
                if q != self.c:
                    self.R = self._apply1(self.R, bitflip_sop(x.p_init_r), q)

    # ------------------------------------------------------------------ helpers
    def _cslice(self, a, b):
        """index tuple selecting control row a / column b (all branches, all other qubits)."""
        ar, ac = self._ax(self.c)
        s = [slice(None)] * 11
        s[ar] = a
        s[ac] = b
        return tuple(s)

    def _move_R_to_RL(self, frac):
        """leak: K_leak = sqrt(frac)|2><1|, K_stay = |0><0| + sqrt(1-frac)|1><1| on the control."""
        if frac <= 0:
            return
        s11 = self._cslice(1, 1)
        s00 = self._cslice(0, 0)
        add = frac * self.R[s11]
        self.RL[s00] += add
        self.R[s11] *= (1.0 - frac)
        sq = math.sqrt(1.0 - frac)
        self.R[self._cslice(0, 1)] *= sq
        self.R[self._cslice(1, 0)] *= sq

    def _decay(self, t):
        """|2> -> |1> transfer RL -> R (control |1>) for the control time elapsed since the last update."""
        dt = t - self.tL
        if dt > 0:
            self.tL = t
            if self.x.leak_on and math.isfinite(self.TL):
                p = 1.0 - math.exp(-dt / self.TL)
                if p > 0:
                    assert np.array_equal(self.pend[self.c], ID1), "control pending ops must be flushed first"
                    s00 = self._cslice(0, 0)
                    self.R[self._cslice(1, 1)] += p * self.RL[s00]
                    self.RL[s00] *= (1.0 - p)

    # ------------------------------------------------------------------ overrides
    def flush(self, q):
        if not np.array_equal(self.pend[q], ID1):
            self.R = self._apply1(self.R, self.pend[q], q)
            if q != self.c and self.x.leak_on:
                self.RL = self._apply1(self.RL, self.pend[q], q)
        self.pend[q] = ID1.copy()

    def cz(self, a, b):
        if self.c not in (a, b):
            if self.x.leak_on:
                t0 = max(self.time[a], self.time[b])
                self.idle_to(a, t0)
                self.idle_to(b, t0)
                S = dmsim.compose2(self.CZN, dmsim.kron_sop(self.pend[a], self.pend[b]))
                self.R = self._apply2(self.R, S, a, b)
                self.RL = self._apply2(self.RL, S, a, b)
                self.pend[a] = ID1.copy()
                self.pend[b] = ID1.copy()
                self.time[a] = self.time[b] = t0 + self.nz.t2q
                self.stats["n2q"] += 1
            else:
                super().cz(a, b)
            return
        if not self.x.leak_on:
            super().cz(a, b)
            return
        p = b if a == self.c else a
        t0 = max(self.time[a], self.time[b])
        self.idle_to(a, t0)
        self.idle_to(b, t0)
        # control: flush its pending ops into R, then |2> -> |1> transfer at t0
        self.R = self._apply1(self.R, self.pend[self.c], self.c)
        self.pend[self.c] = ID1.copy()
        self._decay(t0)
        # leaked sector: partner gets its pending ops, relaxation over t2q and the leaked-CZ effect
        Sp = dmsim.compose1(self.LEAKCZ, dmsim.compose1(self.RL2, self.pend[p]))
        S = dmsim.compose2(self.CZN, dmsim.kron_sop(self.pend[a], self.pend[b]))
        self.R = self._apply2(self.R, S, a, b)
        self.RL = self._apply1(self.RL, Sp, p)
        self.pend[a] = ID1.copy()
        self.pend[b] = ID1.copy()
        self.time[a] = self.time[b] = t0 + self.nz.t2q
        self.stats["n2q"] += 1
        self._move_R_to_RL(self.x.pL_cz)

    def _record_weights(self, o):
        """sqrt-weight arrays W_r for true outcome o: dict r -> array broadcastable to R (crosstalk POVM)."""
        x = self.x
        e0 = self.nz.e_ro if x.e01 is None else x.e01
        e1 = self.nz.e_ro if x.e10 is None else x.e10
        e = e0 if o == 0 else e1
        if x.kappa == 0:
            perr = e
            return {o: 1.0 - perr, 1 - o: perr}, False
        shape = [1] * 11
        axes = []
        for q in NEIGHBOURS:
            ar, ac = self._ax(q)
            axes.append((ar, ac))
        # number of excited neighbours for row and column configurations
        nrow = np.zeros([1] * 11)
        ncol = np.zeros([1] * 11)
        for ar, ac in axes:
            sh = [1] * 11
            sh[ar] = 2
            nrow = nrow + np.arange(2).reshape(sh)
            sh = [1] * 11
            sh[ac] = 2
            ncol = ncol + np.arange(2).reshape(sh)
        er = np.clip(e + x.kappa * nrow, 0.0, 1.0)
        ec = np.clip(e + x.kappa * ncol, 0.0, 1.0)
        w_wrong = np.sqrt(er * ec)
        w_right = np.sqrt((1 - er) * (1 - ec))
        return {o: w_right, 1 - o: w_wrong}, True

    def measure(self, q, b):
        if q != self.c:
            raise ValueError("only the control is measured in these circuits")
        x = self.x
        # control: flush, then |2> -> |1> transfer at the measurement time
        self.R = self._apply1(self.R, self.pend[q], q)
        self.pend[q] = ID1.copy()
        t0 = self.time[q]
        self._decay(t0)
        if x.kappa != 0:
            # the crosstalk POVM is diagonal in the neighbours' Z basis: apply their pending (earlier) ops first.
            # (ASAP approximation: a neighbour whose pending ops end after t0 gets the POVM after them.)
            for r in NEIGHBOURS:
                self.flush(r)
        R0 = np.zeros_like(self.R)
        R1 = np.zeros_like(self.R)
        s00 = self._cslice(0, 0)
        s11 = self._cslice(1, 1)
        R0[s00] = self.R[s00]
        R1[s11] = self.R[s11]
        W0, arr0 = self._record_weights(0)
        W1, arr1 = self._record_weights(1)
        rec0 = W0[0] * R0 + W1[0] * R1
        rec1 = W0[1] * R0 + W1[1] * R1
        self.R = np.concatenate([rec0, rec1], axis=0)
        if x.leak_on:
            L0 = (1.0 - x.p21) * self.RL
            L1 = x.p21 * self.RL
            self.RL = np.concatenate([L0, L1], axis=0)
        else:
            self.RL = np.concatenate([self.RL, self.RL], axis=0)
        self.rec = np.concatenate([self.rec, self.rec | (1 << b)])
        # leakage during readout of the outcome-1 part
        if x.pL_meas > 0:
            self._move_R_to_RL(x.pL_meas)
        # non-QND flip (record right, state wrong) before the conditional reset
        if self.NQ is not None and (x.qnd_bits is None or b in x.qnd_bits):
            self.R = self._apply1(self.R, self.NQ, q)
        # coherent spectator Stark phase on the register qubits
        if self.STARK is not None:
            for r in range(N):
                if r != q:
                    self.pend[r] = dmsim.compose1(self.STARK, self.pend[r])
        self.time[q] = t0 + self.nz.t_meas
        self.bit_time[b] = self.time[q]

    def cond(self, b, body):
        qs = {op[1] for op in body}
        assert len(qs) == 1 and all(op[0] in ("rz", "sx", "x") for op in body)
        q = qs.pop()
        assert q == self.c
        self.flush(q)
        bt = self.bit_time[b]
        fresh = abs(bt - self.time[q]) < 1e-15
        t0 = max(self.time[q], bt + self.nz.t_ff) if fresh else self.time[q] + self.nz.t_if_old
        self.idle_to(q, t0)
        self.flush(q)
        self._decay(t0)
        S_body = ID1
        dur = 0.0
        for op in body:
            S = dmsim.unitary_sop_1q(RL1.op_matrix_1q(op))
            if op[0] != "rz":
                S = dmsim.compose1(self.RL1, dmsim.compose1(self.D1, S))
                dur += self.nz.t1q
            S_body = dmsim.compose1(S, S_body)
        S_idle = self.relax(dur)
        m = ((self.rec >> b) & 1) == 1
        if m.any():
            self.R[m] = self._apply1(self.R[m], S_body, q)
        if (~m).any() and dur > 0:
            self.R[~m] = self._apply1(self.R[~m], S_idle, q)
        self.time[q] = t0 + dur

    def run_ops(self, ops):
        super().run_ops(ops)
        return self

    def probs256(self):
        B = self.R.shape[0]
        tr = np.real(np.einsum("bii->b", self.R.reshape(B, 32, 32)))
        trL = np.real(np.einsum("bii->b", self.RL.reshape(B, 32, 32)))
        P = np.zeros(256)
        np.add.at(P, self.rec, tr + trL)
        return P

    def leaked_mass(self):
        B = self.RL.shape[0]
        return float(np.real(np.einsum("bii->b", self.RL.reshape(B, 32, 32))).sum())


# ---------------------------------------------------------------------------------------------- harness helpers
SETTINGS = {
    "K-median": dict(e2=2.0e-3, e1=2.5e-4, e_ro=1.5e-2, T1=265e-6, T2=136e-6, t2q=68e-9, t1q=32e-9, t_meas=0.6e-6,
                     t_ff=0.6e-6),
}
SETTINGS["K-layered"] = dict(SETTINGS["K-median"], e2=3.35e-3)
SETTINGS["K-mcm3"] = dict(SETTINGS["K-median"], e_ro=3e-2)
SETTINGS["K-mcm5"] = dict(SETTINGS["K-median"], e_ro=5e-2)
SETTINGS["K-slow"] = dict(SETTINGS["K-median"], t_meas=1.6e-6, t_ff=2.0e-6)
SETTINGS["K-good"] = dict(e2=1.0e-3, e1=2.0e-4, e_ro=1.0e-2, T1=300e-6, T2=200e-6, t2q=68e-9, t1q=32e-9,
                          t_meas=0.6e-6, t_ff=0.6e-6)
for _f in (1.5, 2.0, 2.5):
    _k = SETTINGS["K-median"]
    SETTINGS[f"K-median-x{_f:g}"] = dict(_k, e1=_k["e1"] * _f, e2=_k["e2"] * _f, e_ro=min(0.5, _k["e_ro"] * _f),
                                         T1=_k["T1"] / _f, T2=_k["T2"] / _f)


def noise(setting, **ov):
    s = dict(SETTINGS[setting])
    s.update(ov)
    return dmsim.Noise(e1=s["e1"], e2=s["e2"], e_ro=s["e_ro"], T1=s["T1"], T2=s["T2"], t1q=s["t1q"], t2q=s["t2q"],
                       t_meas=s["t_meas"], t_ff=s["t_ff"])


def p256_to_uv(p):
    P = np.zeros((16, 16))
    r = np.arange(256)
    np.add.at(P, (r & 15, r >> 4), p)
    return P


def law(ops, setting="K-median", extra=None, noise_override=None, return_sim=False):
    nz = noise(setting, **(noise_override or {}))
    sim = PhysBranchDM(nz, extra).run_ops(ops)
    P = p256_to_uv(sim.probs256())
    if return_sim:
        return P, sim
    return P


def mi(P):
    P = np.asarray(P, float).reshape(16, 16)
    P = P / P.sum()
    B = np.outer(P.sum(1), P.sum(0))
    m = P > 0
    return float((P[m] * np.log(P[m] / B[m])).sum())


def tvd_product(P):
    P = np.asarray(P, float).reshape(16, 16)
    P = P / P.sum()
    return 0.5 * float(np.abs(P - np.outer(P.sum(1), P.sum(0))).sum())


# ---------------------------------------------------------------------------------------------- circuits
_G = (1, 3)


def target_ops(d):
    """H-direct / T5 / (4,4) circuit of key d via the coordinate-only compiler (w8_hdirect/compile_hdirect.py,
    read-only).  The harness forms the public input Q = [d]G; no delivered file / file ID is used."""
    import compile_hdirect as C
    import w8lib as L
    Q = L.v_mul(d, _G)
    return C.compile_public(7, 2, 6, _G, tuple(Q))["ops"]


def kf_ops(variant="KF"):
    import kf_build as K
    if variant == "KF":
        return K.build_kf()[0]
    if variant == "KF0":
        return K.build_kf(0.0, 0.0)[0]
    if variant == "KFsym":
        return K.build_kf(1.0 / 32, 1.0 / 32)[0]
    raise ValueError(variant)


def import_rule():
    import rule_s_v3 as S3
    return S3.RuleS(design="H-direct/T5/(4,4)"), S3


def key_advantage(rs, P):
    """max_j min_{i != j} E_P[f_j - f_i] (a positive value means key j passes its 9 pair tests at large N)."""
    Ef = rs.f @ np.asarray(P, float).ravel()
    best = (-np.inf, None)
    for j in range(10):
        v = min(Ef[j] - Ef[i] for i in range(10) if i != j)
        if v > best[0]:
            best = (float(v), j + 1)
    return best


def f_maximiser(rs, P):
    Ef = rs.f @ np.asarray(P, float).ravel()
    return int(np.argmax(Ef)) + 1
