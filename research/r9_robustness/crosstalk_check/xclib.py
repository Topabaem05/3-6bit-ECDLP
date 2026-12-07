"""xclib.py -- r9 crosstalk CHECKER: own exact branch density-matrix simulator with global-time crosstalk.

Independent of the producer's xtlib.py (not read).  Model definitions follow the producer's RESULTS.md section 1
(ZZ on the 4 T5 edges, static spectator shifts, measurement-induced dephasing, spill-over depolarising, drive phase),
re-implemented here in a different way:

  * own ASAP schedule with the dmsim (SPEC section 6) semantics: per-qubit clocks; a cz waits for the later partner
    (idle relaxation); a conditional on a freshly measured bit waits until meas_end + t_ff (idle relaxation);
    rz virtual; no relaxation on the measured qubit during t_meas.
  * global time line: every gate acts INSTANTANEOUSLY at the MIDPOINT of its interval (U, then the gate's own
    depolarising channel, then its relaxation lump, exactly the dmsim order); between consecutive instants the
    simulator advances in slices of at most MAX_SLICE: idle relaxation of the idling qubits (cz / feed-forward waits)
    first, then all diagonal Hamiltonian phases of the slice (ZZ on each T5 edge that is not inside its own cz,
    static spectator shifts).  This is a Lie splitting with fine slices -- NOT the producer's "lump the ZZ phase
    before the next non-diagonal gate" scheme, so the two implementations differ in the ordering of ZZ versus
    T1 relaxation (second order).
  * density matrices are (B, 32, 32) arrays (basis index bit q = local qubit q), channels are applied as in-place
    operations on reshaped views (no superoperator tensors as in dmsim).

Conventions: H_ZZ / hbar = 2 pi zeta |11><11| on an edge (|11> gets exp(-i 2 pi zeta t)); a spectator in |1> shifts
its T5 neighbour by H / hbar = 2 pi zeta_spec |1><1|; drive phase = rz(delta) on the T5 neighbours of every sx
(rz(4 delta) for every x incl. the conditional reset in the branch where it acts), rz(delta) on the other T5
neighbours of both cz qubits; spill-over = 1Q depolarising with Pauli probability c * p1 (sx, x) or c * p2 (cz) on the
same neighbours (p1 = 1.5 e1, p2 = 1.25 e2 as dmsim); measurement-induced dephasing = phase flip with probability
p_md on the control's T5 neighbours (locals 0, 2, 3; optionally also 4) at every control measurement.
"""
from __future__ import annotations

import math

import numpy as np

NQ = 5
CTRL = 1
EDGES = [(0, 1), (1, 2), (1, 3), (3, 4)]
NBR = {q: sorted({b for a, b in EDGES if a == q} | {a for a, b in EDGES if b == q}) for q in range(NQ)}
IDX = np.arange(32)
BIT = np.array([(IDX >> q) & 1 for q in range(NQ)])          # BIT[q, i]
MAX_SLICE = 50e-9

KM = dict(e2=2.0e-3, e1=2.5e-4, e_ro=1.5e-2, T1=265e-6, T2=136e-6, t2q=68e-9, t1q=32e-9, t_meas=0.6e-6, t_ff=0.6e-6)


def setting(f=1.0):
    """K-median scaled by f (w8lib convention: e1, e2, e_ro times f (e_ro capped at 0.5); T1, T2 divided by f)."""
    s = dict(KM)
    s.update(e1=KM["e1"] * f, e2=KM["e2"] * f, e_ro=min(0.5, KM["e_ro"] * f), T1=KM["T1"] / f, T2=KM["T2"] / f)
    return s


def bitpos(reg_i):
    reg, i = reg_i
    return i + (4 if reg == "cb" else 0)


# ------------------------------------------------------------------------------------------------ channels
def _view(rho, q):
    B = rho.shape[0]
    hi, lo = 1 << (NQ - 1 - q), 1 << q
    return rho.reshape(B, hi, 2, lo, hi, 2, lo)


def ch_relax(rho, q, t, T1, T2):
    if t <= 0 or T1 is None:
        return
    g = 1.0 - math.exp(-t / T1)
    coh = math.exp(-t / T2)
    r = _view(rho, q)
    r[:, :, 0, :, :, 0, :] += g * r[:, :, 1, :, :, 1, :]
    r[:, :, 1, :, :, 1, :] *= (1.0 - g)
    r[:, :, 0, :, :, 1, :] *= coh
    r[:, :, 1, :, :, 0, :] *= coh


def ch_dep1(rho, q, p):
    if p <= 0:
        return
    r = _view(rho, q)
    a = r[:, :, 0, :, :, 0, :].copy()
    b = r[:, :, 1, :, :, 1, :]
    r[:, :, 0, :, :, 0, :] = (1 - 2 * p / 3) * a + (2 * p / 3) * b
    r[:, :, 1, :, :, 1, :] = (2 * p / 3) * a + (1 - 2 * p / 3) * b
    lam = 1 - 4 * p / 3
    r[:, :, 0, :, :, 1, :] *= lam
    r[:, :, 1, :, :, 0, :] *= lam


def ch_phaseflip(rho, q, p):
    if p <= 0:
        return
    r = _view(rho, q)
    r[:, :, 0, :, :, 1, :] *= (1 - 2 * p)
    r[:, :, 1, :, :, 0, :] *= (1 - 2 * p)


def ch_unitary1(rho, q, U):
    r = _view(rho, q)
    a0 = r[:, :, 0].copy()
    a1 = r[:, :, 1].copy()
    r[:, :, 0] = U[0, 0] * a0 + U[0, 1] * a1
    r[:, :, 1] = U[1, 0] * a0 + U[1, 1] * a1
    Uc = U.conj()
    c0 = r[:, :, :, :, :, 0].copy()
    c1 = r[:, :, :, :, :, 1].copy()
    r[:, :, :, :, :, 0] = Uc[0, 0] * c0 + Uc[0, 1] * c1
    r[:, :, :, :, :, 1] = Uc[1, 0] * c0 + Uc[1, 1] * c1


def ch_dep2(rho, a, b, p):
    """uniform 2Q Pauli channel, total Pauli probability p:  (1 - 16p/15) rho + (16p/15) Tr_ab(rho) x I/4."""
    if p <= 0:
        return
    B = rho.shape[0]
    R = rho.reshape((B,) + (2,) * 10)
    ra, rb = 1 + (NQ - 1 - a), 1 + (NQ - 1 - b)
    ca, cb = ra + NQ, rb + NQ
    tr = 0
    for x in (0, 1):
        for y in (0, 1):
            ix = [slice(None)] * 11
            ix[ra] = ix[ca] = x
            ix[rb] = ix[cb] = y
            tr = tr + R[tuple(ix)]
    R *= (1 - 16 * p / 15)
    for x in (0, 1):
        for y in (0, 1):
            ix = [slice(None)] * 11
            ix[ra] = ix[ca] = x
            ix[rb] = ix[cb] = y
            R[tuple(ix)] += (16 * p / 15) * 0.25 * tr


def rz_mat(t):
    return np.array([[np.exp(-0.5j * t), 0], [0, np.exp(0.5j * t)]], dtype=complex)


SXM = 0.5 * np.array([[1 + 1j, 1 - 1j], [1 - 1j, 1 + 1j]], dtype=complex)
XMAT = np.array([[0, 1], [1, 0]], dtype=complex)
CZSIGN = {}
for _a, _b in [(a, b) for a in range(NQ) for b in range(NQ) if a != b]:
    s = 1 - 2 * (BIT[_a] & BIT[_b])
    CZSIGN[(_a, _b)] = (s[:, None] * s[None, :]).astype(float)


def phase_mat(phi):
    """rho_ij *= exp(i (phi_i - phi_j)) for a diagonal unitary diag(exp(i phi))."""
    return np.exp(1j * (phi[:, None] - phi[None, :]))


def u1(op):
    if op[0] == "rz":
        return rz_mat(op[2])
    if op[0] == "sx":
        return SXM
    if op[0] == "x":
        return XMAT
    raise ValueError(op)


# ------------------------------------------------------------------------------------------------ schedule
def schedule(ops, nz, md_pos=0.5, gf=0.5):
    """dmsim-semantics ASAP schedule.  Returns (instants, idle, czint, T_end):
    instants: list of (time, seq, kind, payload); idle[q]: list of (t0, t1) idle-relaxation intervals;
    czint[edge]: list of (t0, t1) intervals of that edge's cz (ZZ of that edge switched off)."""
    t = [0.0] * NQ
    bit_time = {}
    inst, idle = [], {q: [] for q in range(NQ)}
    czint = {e: [] for e in EDGES}
    t1q, t2q = nz["t1q"], nz["t2q"]
    for k, op in enumerate(ops):
        kd = op[0]
        if kd == "rz":
            inst.append((t[op[1]], k, "rz", op))
        elif kd in ("sx", "x"):
            q = op[1]
            inst.append((t[q] + gf * t1q, k, "g1", op))
            t[q] += t1q
        elif kd == "cz":
            a, b = op[1], op[2]
            t0 = max(t[a], t[b])
            for q in (a, b):
                if t0 - t[q] > 1e-15:
                    idle[q].append((t[q], t0))
            inst.append((t0 + gf * t2q, k, "cz", op))
            e = (min(a, b), max(a, b))
            czint[e].append((t0, t0 + t2q))
            t[a] = t[b] = t0 + t2q
        elif kd == "measure":
            q, b = op[1], bitpos(op[2])
            inst.append((t[q] + 0.5 * nz["t_meas"], k, "meas", (q, b)))
            inst.append((t[q] + md_pos * nz["t_meas"], k + 0.5, "md", q))
            t[q] += nz["t_meas"]
            bit_time[b] = t[q]
        elif kd == "if":
            b = bitpos(op[1])
            body = op[2]
            qs = {o[1] for o in body}
            assert len(qs) == 1
            q = qs.pop()
            bt = bit_time[b]
            fresh = abs(bt - t[q]) < 1e-15
            t0 = max(t[q], bt + nz["t_ff"]) if fresh else t[q]
            if t0 - t[q] > 1e-15:
                idle[q].append((t[q], t0))
            dur = sum(t1q for o in body if o[0] != "rz")
            inst.append((t0 + gf * dur, k, "if", (b, q, body, dur)))
            t[q] = t0 + dur
        else:
            raise ValueError(op)
    inst.sort(key=lambda z: (z[0], z[1]))
    return inst, idle, czint, max(t)


def _overlap(ints, a, b):
    s = 0.0
    for x, y in ints:
        if y <= a:
            continue
        if x >= b:
            break
        s += min(y, b) - max(x, a)
    return s


class _Cursor:
    """overlap of a sorted interval list with monotonically advancing windows."""

    def __init__(self, ints):
        self.ints = sorted(ints)
        self.i = 0

    def overlap(self, a, b):
        while self.i < len(self.ints) and self.ints[self.i][1] <= a:
            self.i += 1
        s = 0.0
        j = self.i
        while j < len(self.ints) and self.ints[j][0] < b:
            x, y = self.ints[j]
            s += min(y, b) - max(x, a)
            j += 1
        return max(s, 0.0)


# ------------------------------------------------------------------------------------------------ simulator
def simulate(ops, nz, xt=None, max_slice=MAX_SLICE):
    """Exact branch density matrices.  nz: noise dict (e1, e2, e_ro, T1, T2, t1q, t2q, t_meas, t_ff; T1 None = no
    relaxation).  xt: crosstalk dict with optional keys
        zz: {edge: zeta_Hz}   shift: {q: zeta_Hz}   p_md: float   md_q: list   spill: c   drive: delta (rad)
    Returns P256 (record probabilities, bit ca[i] -> i, cb[i] -> 4 + i)."""
    xt = xt or {}
    zz = {tuple(sorted(e)): float(z) for e, z in xt.get("zz", {}).items() if z}
    shift = {int(q): float(z) for q, z in xt.get("shift", {}).items() if z}
    p_md = float(xt.get("p_md", 0.0))
    md_q = list(xt.get("md_q", [0, 2, 3]))
    c_sp = float(xt.get("spill", 0.0))
    dlt = float(xt.get("drive", 0.0))
    T1, T2 = nz.get("T1"), nz.get("T2")
    p1, p2 = 1.5 * nz["e1"], 1.25 * nz["e2"]
    e_ro = nz["e_ro"]
    md_pos = float(xt.get("md_pos", 0.5))
    nb_cond = bool(xt.get("nb_cond", True))
    inst, idle, czint, T_end = schedule(ops, nz, md_pos, float(xt.get("gf", 0.5)))
    idle_c = {q: _Cursor(idle[q]) for q in range(NQ)}
    cz_c = {e: _Cursor(czint[e]) for e in zz}
    rho = np.zeros((1, 32, 32), dtype=complex)
    rho[0, 0, 0] = 1.0
    rec = np.zeros(1, dtype=np.int64)
    tcur = 0.0
    zzmask = {e: (BIT[e[0]] & BIT[e[1]]).astype(float) for e in zz}
    diag_on = bool(zz or shift)

    def advance(rho, t_to):
        nonlocal tcur
        while t_to - tcur > 1e-15:
            t_next = min(t_to, tcur + max_slice) if diag_on else t_to
            a, b = tcur, t_next
            for q in range(NQ):
                dt = idle_c[q].overlap(a, b)
                if dt > 1e-15:
                    ch_relax(rho, q, dt, T1, T2)
            if diag_on:
                phi = np.zeros(32)
                for e, z in zz.items():
                    act = (b - a) - cz_c[e].overlap(a, b)
                    if act > 0:
                        phi -= 2 * math.pi * z * act * zzmask[e]
                for q, z in shift.items():
                    phi -= 2 * math.pi * z * (b - a) * BIT[q]
                rho *= phase_mat(phi)[None]
            tcur = t_next
        return rho

    def neighbour_effects(rho, srcs, kind):
        """spill-over / drive phase on the T5 neighbours of the source qubits (a gate of type kind)."""
        nb = sorted(set().union(*[NBR[s] for s in srcs]) - set(srcs))
        if c_sp:
            p = c_sp * (p2 if kind == "cz" else p1)
            for n in nb:
                ch_dep1(rho, n, p)
        if dlt:
            th = 4 * dlt if kind == "x" else dlt
            for n in nb:
                ch_unitary1(rho, n, rz_mat(th))

    for (tm, k, kind, pl) in inst:
        rho = advance(rho, tm)
        if kind == "rz":
            ch_unitary1(rho, pl[1], rz_mat(pl[2]))
        elif kind == "g1":
            q = pl[1]
            ch_unitary1(rho, q, u1(pl))
            ch_dep1(rho, q, p1)
            neighbour_effects(rho, [q], pl[0])
            ch_relax(rho, q, nz["t1q"], T1, T2)
        elif kind == "cz":
            a, b = pl[1], pl[2]
            rho *= CZSIGN[(a, b)][None]
            ch_dep2(rho, a, b, p2)
            neighbour_effects(rho, [a, b], "cz")
            ch_relax(rho, a, nz["t2q"], T1, T2)
            ch_relax(rho, b, nz["t2q"], T1, T2)
        elif kind == "meas":
            q, bpos = pl
            m0 = ((BIT[q][:, None] == 0) & (BIT[q][None, :] == 0)).astype(float)
            m1 = ((BIT[q][:, None] == 1) & (BIT[q][None, :] == 1)).astype(float)
            R0 = rho * m0[None]
            R1 = rho * m1[None]
            rho = np.concatenate([(1 - e_ro) * R0 + e_ro * R1, e_ro * R0 + (1 - e_ro) * R1], axis=0)
            rec = np.concatenate([rec, rec | (1 << bpos)])
        elif kind == "md":
            if p_md and pl == CTRL:
                for n in md_q:
                    ch_phaseflip(rho, n, p_md)
        elif kind == "if":
            bpos, q, body, dur = pl
            m = ((rec >> bpos) & 1) == 1
            if m.any():
                sub = rho[m]
                for o in body:
                    ch_unitary1(sub, q, u1(o))
                    if o[0] != "rz":
                        ch_dep1(sub, q, p1)
                        if nb_cond:
                            neighbour_effects(sub, [q], o[0])
                        ch_relax(sub, q, nz["t1q"], T1, T2)
                rho[m] = sub
            if (~m).any() and dur > 0:
                sub = rho[~m]
                ch_relax(sub, q, dur, T1, T2)
                rho[~m] = sub
    B = rho.shape[0]
    tr = np.real(np.einsum("bii->b", rho))
    P = np.zeros(256)
    np.add.at(P, rec, tr)
    return P


def p256_to_cells(P256):
    """law over cells x = 16 u + v, u = record bits ca[0..3] (LSB first), v = cb[0..3]."""
    out = np.zeros(256)
    for r in range(256):
        u, v = r & 15, r >> 4
        out[16 * u + v] += P256[r]
    return out


# ------------------------------------------------------------------------------------------------ scenarios
SPECTATORS = {0: 1, 2: 1, 4: 2}           # T5 local -> number of outside heavy-hex neighbours ($1; $5; $22, $24)


def spectator_configs(p_th):
    """(weight, {local: k excited}) for the 12 configurations (k0 in 0..1, k2 in 0..1, k4 in 0..2)."""
    out = []
    for k0 in range(2):
        for k2 in range(2):
            for k4 in range(3):
                w = 1.0
                for n, k in ((1, k0), (1, k2), (2, k4)):
                    w *= math.comb(n, k) * p_th ** k * (1 - p_th) ** (n - k)
                out.append((w, {0: k0, 2: k2, 4: k4}))
    return out


MD_POS_DEFAULT = 0.0   # primary: dephasing at the START of the control measurement (matches the producer's laws)
GF_DEFAULT = 0.0       # primary: instantaneous gate actions ordered at the gate START (matches the producer's laws)
SPEC_WMIN = 1e-5       # spectator configurations below this weight are dropped (see law())


def law(ops, nz, sc):
    """Cell law (256,) of a circuit under a scenario sc: dict(zz_khz (uniform) or zz_edges {edge: kHz},
    spec_khz, p_th, p_md, md_q, spill, drive)."""
    zz = {}
    if sc.get("zz_khz"):
        zz = {e: sc["zz_khz"] * 1e3 for e in EDGES}
    if sc.get("zz_edges"):
        zz = {tuple(e): z * 1e3 for e, z in sc["zz_edges"].items()}
    base = dict(zz=zz, p_md=sc.get("p_md", 0.0), md_q=sc.get("md_q", [0, 2, 3]), spill=sc.get("spill", 0.0),
                drive=sc.get("drive", 0.0), md_pos=sc.get("md_pos", MD_POS_DEFAULT), nb_cond=sc.get("nb_cond", True),
                gf=sc.get("gf", GF_DEFAULT))
    if sc.get("spec_khz") and sc.get("p_th"):
        # configurations with weight < SPEC_WMIN are dropped and the rest renormalised (dropped mass <= 4e-5 for the
        # p_th values used here, i.e. a law error <= 4e-5 in TVD); added 2026-12-08 because the machine was
        # overloaded (the first two spectator scenarios, spec_3kHz / spec_10kHz, used all 12 configurations)
        tot = np.zeros(256)
        cf = [(w, cfg) for w, cfg in spectator_configs(sc["p_th"]) if w >= SPEC_WMIN]
        wsum = sum(w for w, _ in cf)
        for w, cfg in cf:
            xt = dict(base, shift={q: k * sc["spec_khz"] * 1e3 for q, k in cfg.items() if k})
            tot += (w / wsum) * p256_to_cells(simulate(ops, nz, xt))
        return tot
    return p256_to_cells(simulate(ops, nz, base))
