"""vlib.py -- V-eval independent library (R6 / M4 redesign).

Written from scratch for the verification; it does NOT import dmsim, r1lib or w4lib.
  * load_qasm(path): qiskit.qasm3.loads -> own op list on 5 local qubits (physical qubits sorted -> local 0..4)
      ops: ('rz', q, th) ('sx', q) ('x', q) ('cz', a, b) ('meas', q, recbit) ('if', recbit, [gate ops])
      recbit: ca[i] -> i, cb[i] -> 4 + i  (dmsim / SPEC convention)
  * fejer_joint(d, ma, mb): own implementation of the SPEC ideal P(u, v | d)
  * sv_branches(ops): own noiseless branch state-vector simulator -> 256-record probabilities
  * schedule(ops, prm): own ASAP schedule -> event list (gates with their noise, idle gaps, measurements)
  * dm_branches(ops, prm): own exact branch density-matrix simulator of the SPEC section 6 model
      (formulated with partial traces / matrix-element updates, not Kraus/superoperator tensors)
  * aer_circuit(ops, prm): 5-qubit qiskit circuit with EXPLICIT qiskit-aer noise instructions
      (qiskit_aer.noise.depolarizing_error / thermal_relaxation_error) at the scheduled places, single 8-bit
      classical register 'rec' (rec[i] = record bit i), plus aer_noise_model(prm) for the readout error.
Noise semantics reproduced (SPEC section 6; all ASSUMPTIONS):
  sx/x: gate, then 1Q depolarizing with Pauli probability 1.5*e1, then T1/T2 relaxation for t1q; rz virtual.
  cz: idle relaxation of both qubits up to t0 = max(time_a, time_b), gate, 2Q depolarizing with Pauli prob
      1.25*e2, then relaxation t2q on both.
  measure: at the qubit's current time (ASAP), assignment error e_ro on the recorded bit, state collapses to the
      true outcome; the qubit is busy for t_meas (no relaxation applied during t_meas to the measured qubit).
  if on a bit measured immediately before on the same qubit: idle (relaxation) until bit_time + t_ff, then body
      (body acts on the RECORDED bit); if on an older bit: no latency (t_if_old = 0) unless prm['t_if_old'].
"""
from __future__ import annotations

import math

import numpy as np

SETTINGS = {  # SPEC sections 6 and 8 (assumptions)
    "K-median": dict(e2=2.0e-3, e1=2.5e-4, e_ro=1.5e-2, T1=265e-6, T2=136e-6, t2q=68e-9, t1q=32e-9, t_meas=0.6e-6, t_ff=0.6e-6),
}
SETTINGS["K-layered"] = dict(SETTINGS["K-median"], e2=3.35e-3)
SETTINGS["K-good"] = dict(e2=1.0e-3, e1=2.0e-4, e_ro=1.0e-2, T1=300e-6, T2=200e-6, t2q=68e-9, t1q=32e-9, t_meas=0.6e-6, t_ff=0.6e-6)
SETTINGS["K-slow"] = dict(SETTINGS["K-median"], t_meas=1.6e-6, t_ff=2.0e-6)
SETTINGS["K-mcm3"] = dict(SETTINGS["K-median"], e_ro=3e-2)
SETTINGS["K-mcm5"] = dict(SETTINGS["K-median"], e_ro=5e-2)
R = 11


# ------------------------------------------------------------------ ideal distribution (own)
def fejer_joint(d, ma, mb, r=R):
    Ma, Mb = 1 << ma, 1 << mb

    def F(M, x):
        s = np.sin(np.pi * x)
        out = np.ones_like(x)
        nz = np.abs(s) > 1e-13
        out[nz] = (np.sin(np.pi * M * x[nz]) / (M * s[nz])) ** 2
        return out
    u = np.arange(Ma)[:, None]
    v = np.arange(Mb)[None, :]
    P = np.zeros((Ma, Mb))
    for k in range(r):
        P += F(Ma, np.broadcast_to(k / r - u / Ma, (Ma, Mb)).astype(float)) * \
            F(Mb, np.broadcast_to(((k * d) % r) / r - v / Mb, (Ma, Mb)).astype(float))
    return P / r


def rec_to_uv(p256, ma, mb, tol=1e-9):
    p256 = np.asarray(p256, float)
    P = np.zeros((1 << ma, 1 << mb))
    for rec in range(256):
        a, b = rec & 15, rec >> 4
        if (a >> ma) or (b >> mb):
            if p256[rec] > tol:
                raise ValueError(f"weight {p256[rec]} on unused record bit (rec {rec})")
            continue
        P[a, b] += p256[rec]
    return P


# ------------------------------------------------------------------ QASM3 loading (own walker)
def load_qasm(path_or_text, phys=None):
    from qiskit import qasm3
    txt = open(path_or_text).read() if "\n" not in path_or_text else path_or_text
    qc = qasm3.loads(txt)
    used = set()
    for ci in qc.data:
        for q in ci.qubits:
            used.add(qc.find_bit(q).index)
    if phys is None:
        phys = sorted(used)
    assert len(phys) == 5 and used <= set(phys), (phys, used)
    lmap = {p: i for i, p in enumerate(phys)}

    def rb(cl):
        loc = qc.find_bit(cl)
        (reg, i), = loc.registers
        return i + (4 if reg.name == "cb" else 0) if reg.name in ("ca", "cb") else None

    def conv(ci, qmap):
        op = ci.operation
        nm = op.name
        qs = [qmap(q) for q in ci.qubits]
        if nm == "rz":
            return ("rz", qs[0], float(op.params[0]))
        if nm in ("sx", "x"):
            return (nm, qs[0])
        if nm == "cz":
            return ("cz", qs[0], qs[1])
        raise ValueError(f"non-native gate {nm}")

    ops = []
    for ci in qc.data:
        op = ci.operation
        nm = op.name
        top = lambda q: lmap[qc.find_bit(q).index]  # noqa: E731
        if nm == "measure":
            ops.append(("meas", top(ci.qubits[0]), rb(ci.clbits[0])))
        elif nm == "if_else":
            cl, val = op.condition
            assert val in (True, 1) and len(op.blocks) == 1, "unexpected condition / else block"
            body = op.blocks[0]
            inner = {body.qubits[j]: top(ci.qubits[j]) for j in range(len(ci.qubits))}
            ops.append(("if", rb(cl), [conv(c, lambda q: inner[q]) for c in body.data]))
        elif nm == "barrier":
            continue
        else:
            ops.append(conv(ci, top))
    return ops, phys, qc


# ------------------------------------------------------------------ 1Q matrices
def U1(op):
    if op[0] == "rz":
        t = op[2]
        return np.diag([np.exp(-0.5j * t), np.exp(0.5j * t)])
    if op[0] == "sx":
        return 0.5 * np.array([[1 + 1j, 1 - 1j], [1 - 1j, 1 + 1j]])
    if op[0] == "x":
        return np.array([[0, 1], [1, 0]], dtype=complex)
    raise ValueError(op)


# ------------------------------------------------------------------ noiseless branch state vectors (own)
def _ap1_sv(psi, U, q):  # psi (32, B), basis bit q = qubit q
    B = psi.shape[1]
    t = psi.reshape(1 << (4 - q), 2, 1 << q, B)
    t = np.einsum("ij,ajcb->aicb", U, t)
    return t.reshape(32, B)


_IDX = np.arange(32)


def sv_branches(ops):
    psi = np.zeros((32, 1), complex)
    psi[0, 0] = 1
    rec = np.zeros(1, np.int64)
    for op in ops:
        k = op[0]
        if k == "cz":
            s = np.where(((_IDX >> op[1]) & 1) & ((_IDX >> op[2]) & 1), -1.0, 1.0)
            psi = psi * s[:, None]
        elif k in ("rz", "sx", "x"):
            psi = _ap1_sv(psi, U1(op), op[1])
        elif k == "meas":
            q, b = op[1], op[2]
            m1 = ((_IDX >> q) & 1).astype(bool)
            psi = np.concatenate([psi * (~m1)[:, None], psi * m1[:, None]], axis=1)
            rec = np.concatenate([rec, rec | (1 << b)])
        elif k == "if":
            sel = ((rec >> op[1]) & 1) == 1
            if sel.any():
                sub = psi[:, sel]
                for g in op[2]:
                    sub = _ap1_sv(sub, U1(g), g[1])
                psi[:, sel] = sub
        else:
            raise ValueError(op)
    p = np.zeros(256)
    np.add.at(p, rec, (np.abs(psi) ** 2).sum(0))
    return p


# ------------------------------------------------------------------ schedule (own ASAP)
def schedule(ops, prm, measure_relax=False):
    """Event list: ('g1', op, noisy), ('cz', a, b), ('idle', q, dt), ('meas', q, b), ('if', b, body), ('relax', q, dt).
    noisy g1 / cz events carry their own gate noise + gate-duration relaxation when simulated."""
    t = [0.0] * 5
    bt = {}
    ev = []
    t_old = prm.get("t_if_old", 0.0)
    for op in ops:
        k = op[0]
        if k == "rz":
            ev.append(("g1", op))
        elif k in ("sx", "x"):
            ev.append(("g1", op))
            t[op[1]] += prm["t1q"]
        elif k == "cz":
            a, b = op[1], op[2]
            t0 = max(t[a], t[b])
            for q in (a, b):
                if t0 - t[q] > 1e-15:
                    ev.append(("idle", q, t0 - t[q]))
            ev.append(("cz", a, b))
            t[a] = t[b] = t0 + prm["t2q"]
        elif k == "meas":
            q, b = op[1], op[2]
            if measure_relax:
                ev.append(("idle", q, prm["t_meas"]))  # pessimistic variant: relaxation BEFORE the collapse
            ev.append(("meas", q, b))
            t[q] += prm["t_meas"]
            bt[b] = t[q]
        elif k == "if":
            b, body = op[1], op[2]
            qs = {g[1] for g in body}
            assert len(qs) == 1
            q = qs.pop()
            fresh = abs(bt[b] - t[q]) < 1e-15
            t0 = max(t[q], bt[b] + prm["t_ff"]) if fresh else t[q] + t_old
            if t0 - t[q] > 1e-15:
                ev.append(("idle", q, t0 - t[q]))
            dur = sum(prm["t1q"] for g in body if g[0] != "rz")
            assert len([g for g in body if g[0] != "rz"]) <= 1
            ev.append(("if", b, body))
            if dur > 0:
                ev.append(("relax", q, dur))  # identical channel in both branches (after the body)
            t[q] = t0 + dur
        else:
            raise ValueError(op)
    return ev, max(t)


# ------------------------------------------------------------------ exact branch density matrices (own)
class DM:
    def __init__(self, prm):
        self.p = prm
        self.R = np.zeros((1, 32, 32), complex)
        self.R[0, 0, 0] = 1.0
        self.rec = np.zeros(1, np.int64)
        self.lam1 = 2.0 * prm["e1"]          # depolarizing parameter = (4/3) * Pauli prob (1.5 e1)
        self.lam2 = (16.0 / 15.0) * 1.25 * prm["e2"]

    @staticmethod
    def _v(R, q):  # view (B, A, 2, C, A, 2, C)
        B = R.shape[0]
        A, C = 1 << (4 - q), 1 << q
        return R.reshape(B, A, 2, C, A, 2, C)

    def unitary1(self, U, q, R=None):
        R = self.R if R is None else R
        v = self._v(R, q)
        v = np.einsum("ij,bajcdke,lk->baicdle", U, v, U.conj(), optimize=True)
        return v.reshape(R.shape)

    def depol1(self, q, lam, R=None):
        R = self.R if R is None else R
        v = self._v(R, q)
        tr = v[:, :, 0, :, :, 0, :] + v[:, :, 1, :, :, 1, :]          # partial trace over q
        out = (1 - lam) * v
        out[:, :, 0, :, :, 0, :] += 0.5 * lam * tr
        out[:, :, 1, :, :, 1, :] += 0.5 * lam * tr
        return out.reshape(R.shape)

    def relax(self, q, dt, R=None):
        R = self.R if R is None else R
        if dt <= 0:
            return R
        g = 1 - math.exp(-dt / self.p["T1"])
        c = math.exp(-dt / self.p["T2"])
        v = self._v(R, q).copy()
        v[:, :, 0, :, :, 0, :] += g * v[:, :, 1, :, :, 1, :]
        v[:, :, 1, :, :, 1, :] *= (1 - g)
        v[:, :, 0, :, :, 1, :] *= c
        v[:, :, 1, :, :, 0, :] *= c
        return v.reshape(R.shape)

    def cz(self, a, b):
        s = np.where(((_IDX >> a) & 1) & ((_IDX >> b) & 1), -1.0, 1.0)
        self.R = self.R * s[None, :, None] * s[None, None, :]
        # 2Q depolarizing: (1 - lam) rho + lam Tr_ab(rho) (x) I/4
        lam = self.lam2
        B = self.R.shape[0]
        lo, hi = min(a, b), max(a, b)
        v = self.R.reshape(B, 1 << (4 - hi), 2, 1 << (hi - lo - 1), 2, 1 << lo,
                           1 << (4 - hi), 2, 1 << (hi - lo - 1), 2, 1 << lo)
        tr = sum(v[:, :, i, :, j, :, :, i, :, j, :] for i in (0, 1) for j in (0, 1))
        out = (1 - lam) * v
        for i in (0, 1):
            for j in (0, 1):
                out[:, :, i, :, j, :, :, i, :, j, :] += 0.25 * lam * tr
        self.R = out.reshape(self.R.shape)
        for q in (a, b):
            self.R = self.relax(q, self.p["t2q"])

    def gate1(self, op, R=None, noisy=True):
        R = self.R if R is None else R
        R = self.unitary1(U1(op), op[1], R)
        if op[0] != "rz" and noisy:
            R = self.depol1(op[1], self.lam1, R)
            R = self.relax(op[1], self.p["t1q"], R)
        return R

    def meas(self, q, b):
        m1 = ((_IDX >> q) & 1).astype(bool)
        P0 = self.R * (~m1)[None, :, None] * (~m1)[None, None, :]
        P1 = self.R * m1[None, :, None] * m1[None, None, :]
        e = self.p["e_ro"]
        self.R = np.concatenate([(1 - e) * P0 + e * P1, e * P0 + (1 - e) * P1], axis=0)
        self.rec = np.concatenate([self.rec, self.rec | (1 << b)])

    def cond(self, b, body):
        sel = ((self.rec >> b) & 1) == 1
        if sel.any():
            sub = self.R[sel]
            for g in body:
                sub = self.unitary1(U1(g), g[1], sub)
                if g[0] != "rz":
                    sub = self.depol1(g[1], self.lam1, sub)   # relaxation of the body is a separate event
            self.R[sel] = sub

    def run(self, events):
        for e in events:
            k = e[0]
            if k == "g1":
                op = e[1]
                if op[0] == "rz":
                    self.R = self.unitary1(U1(op), op[1])
                else:
                    self.R = self.gate1(op)
            elif k == "cz":
                self.cz(e[1], e[2])
            elif k in ("idle", "relax"):
                self.R = self.relax(e[1], e[2])
            elif k == "meas":
                self.meas(e[1], e[2])
            elif k == "if":
                self.cond(e[1], e[2])
            else:
                raise ValueError(e)
        return self

    def probs256(self):
        tr = np.real(np.einsum("bii->b", self.R))
        p = np.zeros(256)
        np.add.at(p, self.rec, tr)
        return p


def dm_branches(ops, prm, measure_relax=False):
    ev, dur = schedule(ops, prm, measure_relax=measure_relax)
    return DM(prm).run(ev).probs256(), dur


# ------------------------------------------------------------------ qiskit-aer circuit with explicit noise
def aer_circuit(ops, prm, measure_relax=False, noise=True):
    from qiskit import ClassicalRegister, QuantumCircuit, QuantumRegister
    from qiskit_aer.noise import depolarizing_error, thermal_relaxation_error
    qr = QuantumRegister(5, "q")
    cr = ClassicalRegister(8, "rec")
    qc = QuantumCircuit(qr, cr)
    ev, dur = schedule(ops, prm, measure_relax=measure_relax)
    T1, T2 = prm["T1"], prm["T2"]
    lam1 = 2.0 * prm["e1"]
    lam2 = (16.0 / 15.0) * 1.25 * prm["e2"]
    dep1 = depolarizing_error(lam1, 1)
    dep2 = depolarizing_error(lam2, 2)
    rl1 = thermal_relaxation_error(T1, T2, prm["t1q"])
    rl2 = thermal_relaxation_error(T1, T2, prm["t2q"])
    cache = {}

    def relax(dt):
        key = round(dt * 1e13)
        if key not in cache:
            cache[key] = thermal_relaxation_error(T1, T2, dt)
        return cache[key]

    def emit1(c, op):
        q = op[1]
        if op[0] == "rz":
            c.rz(op[2], q)
        elif op[0] == "sx":
            c.sx(q)
        else:
            c.x(q)

    for e in ev:
        k = e[0]
        if k == "g1":
            emit1(qc, e[1])
            if noise and e[1][0] != "rz":
                qc.append(dep1, [e[1][1]])
                qc.append(rl1, [e[1][1]])
        elif k == "cz":
            qc.cz(e[1], e[2])
            if noise:
                qc.append(dep2, [e[1], e[2]])
                qc.append(rl2, [e[1]])
                qc.append(rl2, [e[2]])
        elif k in ("idle", "relax"):
            if noise:
                qc.append(relax(e[2]), [e[1]])
        elif k == "meas":
            qc.measure(e[1], cr[e[2]])
        elif k == "if":
            body = e[2]
            with qc.if_test((cr[e[1]], 1)):
                for g in body:
                    emit1(qc, g)
                    if noise and g[0] != "rz":
                        qc.append(dep1, [g[1]])
    return qc, dur


def aer_noise_model(prm):
    from qiskit_aer.noise import NoiseModel, ReadoutError
    nm = NoiseModel()
    e = prm["e_ro"]
    nm.add_all_qubit_readout_error(ReadoutError([[1 - e, e], [e, 1 - e]]))
    return nm


def counts_to_p256(counts):
    p = np.zeros(256)
    for k, v in counts.items():
        p[int(k.replace(" ", ""), 2)] += v
    return p


def tvd(a, b):
    return 0.5 * float(np.abs(np.asarray(a, float) - np.asarray(b, float)).sum())
