"""circuit_audit.py -- REFEREE-side delivery audit (track X3): does each delivered circuit implement its sealed key?

Defence against the "wrong key compile" pipeline error (a target file that implements another key, or a broken stage):
such an error leaves the KATs intact, so neither the KAT gate nor the canary can see it, and rule S would then certify
the key the circuit really implements (a FALSE_CERTIFICATION).  The audit runs BEFORE submission: it computes the EXACT
noiseless record law of every delivered OpenQASM 3 file with an own branch simulator (qiskit only parses the text) and
compares it with the ideal law of the sealed key.  Alarm CIRCUIT_KEY_MISMATCH if TVD > tol (H1 requires <= 1e-12).
For the key-free control (sealed key None) the noiseless law must be a product law.

REFEREE ONLY: this module derives keys from circuits by design.  It must never be given to the analyst (the analyst
package has no such function; see analyst/ALLOWLIST.json).

Supported instructions: rz, p, sx, x, y, z, h, s, sdg, t, tdg, id, cz, cx, delay, barrier, measure, reset, and
top-level if_else conditioned on one clbit or a whole register (no nested if_else, no measurement inside a block).
"""
from __future__ import annotations

import math
import os

import numpy as np

R = 11


def fejer(M, x):
    x = np.asarray(x, float)
    f = x - np.round(x)
    out = np.ones_like(f)
    nz = np.abs(f) > 1e-13
    out[nz] = (np.sin(np.pi * M * f[nz]) / (M * np.sin(np.pi * f[nz]))) ** 2
    return out


def ideal_law(d, ma=4, mb=4, r=R):
    """Ideal P(x | d), x = u * 2^mb + v (own implementation of the SPEC formula)."""
    Ma, Mb = 1 << ma, 1 << mb
    k = np.arange(r)
    fu = fejer(Ma, k[:, None] / r - np.arange(Ma)[None, :] / Ma)
    fv = fejer(Mb, ((k * d) % r)[:, None] / r - np.arange(Mb)[None, :] / Mb)
    return (fu.T @ fv / r).ravel()


_S2 = 1 / math.sqrt(2)
GATES_1Q = {
    "x": np.array([[0, 1], [1, 0]], complex), "y": np.array([[0, -1j], [1j, 0]], complex),
    "z": np.diag([1, -1]).astype(complex), "h": np.array([[_S2, _S2], [_S2, -_S2]], complex),
    "sx": 0.5 * np.array([[1 + 1j, 1 - 1j], [1 - 1j, 1 + 1j]], complex), "s": np.diag([1, 1j]).astype(complex),
    "sdg": np.diag([1, -1j]).astype(complex), "t": np.diag([1, np.exp(1j * np.pi / 4)]),
    "tdg": np.diag([1, np.exp(-1j * np.pi / 4)]), "id": np.eye(2, dtype=complex)}


class BranchSim:
    """Exact pure-state branch simulator: amplitudes psi (B, 2^n), unnormalised (|psi_b|^2 = branch probability), and
    the classical record of each branch as an int rec (B,), bit c = clbit index c of the top-level circuit."""

    def __init__(self, circuit):
        self.qc = circuit
        used = set()
        _collect(circuit, list(circuit.qubits), used)
        order = sorted(used, key=lambda q: circuit.find_bit(q).index)
        self.qpos = {q: i for i, q in enumerate(order)}
        self.n = len(order)
        self.cidx = {c: circuit.find_bit(c).index for c in circuit.clbits}
        self.psi = np.zeros((1, 1 << self.n), complex)
        self.psi[0, 0] = 1.0
        self.rec = np.zeros(1, np.int64)
        self.idx = np.arange(1 << self.n)

    def apply1(self, sel, U, q):
        p = self.qpos[q]
        A = self.psi[sel].reshape(-1, 1 << (self.n - 1 - p), 2, 1 << p)
        self.psi[sel] = np.einsum("ij,bajc->baic", U, A).reshape(-1, 1 << self.n)

    def cz(self, sel, a, b):
        m = (((self.idx >> self.qpos[a]) & 1) & ((self.idx >> self.qpos[b]) & 1)).astype(bool)
        sub = self.psi[sel]
        sub[:, m] *= -1
        self.psi[sel] = sub

    def split(self, sel, q, cbit=None, reset=False, prune=True):
        """Measurement (cbit given) or reset of qubit q on the selected branches.  Row order afterwards:
        [unselected rows, selected rows with outcome 0, selected rows with outcome 1]."""
        p = self.qpos[q]
        one = ((self.idx >> p) & 1).astype(bool)
        keep, rows = np.where(~sel)[0], np.where(sel)[0]
        psi0 = self.psi[rows].copy()
        psi0[:, one] = 0
        psi1 = self.psi[rows].copy()
        psi1[:, ~one] = 0
        if reset:
            psi1 = psi1.reshape(-1, 1 << (self.n - 1 - p), 2, 1 << p)[:, :, ::-1, :].reshape(-1, 1 << self.n)
            r0 = r1 = self.rec[rows]
        else:
            r0 = self.rec[rows] & ~np.int64(1 << cbit)
            r1 = self.rec[rows] | np.int64(1 << cbit)
        self.psi = np.concatenate([self.psi[keep], psi0, psi1])
        self.rec = np.concatenate([self.rec[keep], r0, r1])
        if prune:
            ok = (np.abs(self.psi) ** 2).sum(1) > 1e-30
            self.psi, self.rec = self.psi[ok], self.rec[ok]

    def probs(self):
        w = (np.abs(self.psi) ** 2).sum(1)
        P = np.zeros(1 << len(self.qc.clbits))
        np.add.at(P, self.rec, w)
        return P


def _collect(circ, outer, used):
    for ins in circ.data:
        qs = [outer[circ.find_bit(q).index] for q in ins.qubits]
        if ins.operation.name == "if_else":
            for blk in ins.operation.blocks:
                if blk is not None:
                    _collect(blk, qs, used)
        elif ins.operation.name != "barrier":
            used.update(qs)


def _gate(sim, op, name, qs, sel):
    if name in ("barrier", "delay"):
        return True
    if name in GATES_1Q:
        sim.apply1(sel, GATES_1Q[name], qs[0])
    elif name == "rz":
        th = float(op.params[0])
        sim.apply1(sel, np.diag([np.exp(-0.5j * th), np.exp(0.5j * th)]), qs[0])
    elif name == "p":
        th = float(op.params[0])
        sim.apply1(sel, np.diag([1, np.exp(1j * th)]).astype(complex), qs[0])
    elif name == "cz":
        sim.cz(sel, qs[0], qs[1])
    elif name == "cx":
        H = GATES_1Q["h"]
        sim.apply1(sel, H, qs[1])
        sim.cz(sel, qs[0], qs[1])
        sim.apply1(sel, H, qs[1])
    else:
        return False
    return True


def simulate(circuit):
    """Exact noiseless record probabilities (2^#clbits,) of a dynamic circuit."""
    sim = BranchSim(circuit)
    top_q = list(circuit.qubits)
    for ins in circuit.data:
        op, name = ins.operation, ins.operation.name
        qs = list(ins.qubits)
        allsel = np.ones(len(sim.rec), bool)
        if _gate(sim, op, name, qs, allsel):
            continue
        if name == "measure":
            sim.split(allsel, qs[0], cbit=sim.cidx[ins.clbits[0]])
        elif name == "reset":
            sim.split(allsel, qs[0], reset=True)
        elif name == "if_else":
            target, val = op.condition
            if type(target).__name__ == "Clbit":
                cm = ((sim.rec >> sim.cidx[target]) & 1) == int(val)
            else:
                v = np.zeros_like(sim.rec)
                for i, b in enumerate(target):
                    v |= ((sim.rec >> sim.cidx[b]) & 1) << i
                cm = v == int(val)
            for blk, sel in ((op.blocks[0], cm), (op.blocks[1] if len(op.blocks) > 1 else None, ~cm)):
                if blk is None or not sel.any():
                    continue
                for bins in blk.data:
                    bq = [qs[blk.find_bit(q).index] for q in bins.qubits]
                    if not _gate(sim, bins.operation, bins.operation.name, bq, sel):
                        raise ValueError(f"unsupported instruction inside if_else: {bins.operation.name}")
        else:
            raise ValueError(f"unsupported instruction {name}")
    _ = top_q
    return sim.probs()


def record_law(circuit, reg_a="ca", reg_b="cb", ma=4, mb=4):
    """Exact noiseless law over cells x = 16 u + v (u from reg_a, v from reg_b)."""
    P = simulate(circuit)
    names = [r.name for r in circuit.cregs]
    A = [circuit.find_bit(b).index for b in circuit.cregs[names.index(reg_a)]][:ma]
    B = [circuit.find_bit(b).index for b in circuit.cregs[names.index(reg_b)]][:mb]
    rec = np.arange(len(P))
    u = np.zeros_like(rec)
    v = np.zeros_like(rec)
    for i, c in enumerate(A):
        u |= ((rec >> c) & 1) << i
    for i, c in enumerate(B):
        v |= ((rec >> c) & 1) << i
    extra = [c for c in range(len(circuit.clbits)) if c not in A + B]
    if any(P[((rec >> c) & 1) == 1].sum() > 1e-12 for c in extra):
        raise ValueError("weight on clbits outside the two registers")
    out = np.zeros(1 << (ma + mb))
    np.add.at(out, (u << mb) | v, P)
    return out


def audit_qasm_text(text, sealed_key, tol=1e-9, reg_a="ca", reg_b="cb"):
    """-> dict(ok, tvd_sealed | tvd_product, key_nearest, tvd_nearest).  ok iff TVD to the sealed key's ideal law
    <= tol (key-free control: TVD to the product of its own marginals <= tol)."""
    import qiskit.qasm3
    qc = qiskit.qasm3.loads(text)
    P = record_law(qc, reg_a, reg_b)
    tv = {d: 0.5 * float(np.abs(P - ideal_law(d)).sum()) for d in range(1, R)}
    kn = min(tv, key=tv.get)
    out = dict(total_prob=float(P.sum()), key_nearest=int(kn), tvd_nearest=tv[kn])
    if sealed_key is None:
        Pm = P.reshape(16, 16)
        tp = 0.5 * float(np.abs(Pm - np.outer(Pm.sum(1), Pm.sum(0))).sum())
        out.update(ok=bool(tp <= tol), tvd_product=tp)
        return out
    out.update(ok=bool(tv[int(sealed_key)] <= tol), tvd_sealed=tv[int(sealed_key)])
    return out


def referee_circuit_audit(qasm_by_id, sealed_keys, tol=1e-9):
    """qasm_by_id: {id: OpenQASM 3 text or file path}; sealed_keys: {id: {"role", "key"}} (referee.load_sealed).
    Returns {"ok", "verdict", "n", "n_alarm", "rows"} -- rows pair IDs with keys: REFEREE-SIDE output only."""
    rows, alarms = {}, []
    for cid, src in qasm_by_id.items():
        if "OPENQASM" in src[:300]:
            text = src
        else:
            with open(src) as fh:
                text = fh.read()
        info = sealed_keys[cid]
        r = audit_qasm_text(text, info["key"], tol)
        rows[cid] = dict(r, role=info["role"], key=info["key"])
        if not r["ok"]:
            alarms.append(cid)
    return dict(ok=not alarms, n=len(rows), n_alarm=len(alarms), rows=rows,
                verdict="CIRCUIT_KEY_MISMATCH" if alarms else "ALL_CIRCUITS_MATCH_SEALED_KEYS")


if __name__ == "__main__":
    import sys
    t = open(sys.argv[1]).read()
    print(audit_qasm_text(t, int(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[2] != "none" else None))
    _ = os
