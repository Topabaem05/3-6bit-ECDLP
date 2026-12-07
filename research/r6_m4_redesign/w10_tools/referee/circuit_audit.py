"""circuit_audit.py -- REFEREE-side delivery audit (track X3): does each delivered circuit implement its sealed key?

Defence against the "wrong key compile" pipeline error (a target file that implements another key, or a broken stage):
such an error leaves the KATs intact, so neither the KAT gate nor the canary can see it, and rule S would then certify
the key the circuit really implements (a FALSE_CERTIFICATION).  The audit runs BEFORE submission: it computes the EXACT
noiseless record law of every delivered OpenQASM 3 file with an own branch simulator (qiskit only parses the text) and
compares it with the ideal law of the sealed key.  Alarm CIRCUIT_KEY_MISMATCH if TVD > tol (H1 requires <= 1e-12).

REFEREE ONLY: this module derives keys from circuits by design.  It must never be given to the analyst (the analyst
package has no such function; see analyst/ALLOWLIST.json).

Supported instructions: rz, sx, x, cz, h, cx, s, sdg, t, tdg, z, y, id, delay, barrier, measure, if_else on one clbit
or a whole register (condition (clbit, value) / (creg, value)).  reset is supported (incoherent split).
"""
from __future__ import annotations

import json
import math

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
    Ma, Mb = 1 << ma, 1 << mb
    k = np.arange(r)
    fu = fejer(Ma, k[:, None] / r - np.arange(Ma)[None, :] / Ma)
    fv = fejer(Mb, ((k * d) % r)[:, None] / r - np.arange(Mb)[None, :] / Mb)
    return (fu.T @ fv / r).ravel()


_S2 = 1 / math.sqrt(2)
GATES_1Q = {
    "x": np.array([[0, 1], [1, 0]], complex), "y": np.array([[0, -1j], [1j, 0]], complex),
    "z": np.diag([1, -1]).astype(complex), "h": np.array([[_S2, _S2], [_S2, -_S2]], complex),
    "sx": 0.5 * np.array([[1 + 1j, 1 - 1j], [1 - 1j, 1 + 1j]], complex), "s": np.diag([1, 1j]),
    "sdg": np.diag([1, -1j]), "t": np.diag([1, np.exp(1j * np.pi / 4)]), "tdg": np.diag([1, np.exp(-1j * np.pi / 4)]),
    "id": np.eye(2, dtype=complex)}


class BranchSim:
    """Exact pure-state branch simulator.  State: amplitudes (B, 2^n) for B branches (unnormalised: |psi_b|^2 = branch
    probability) and the classical record of each branch as an int (B,), bit c = clbit index c of the circuit."""

    def __init__(self, circuit):
        self.qc = circuit
        used = set()
        self._collect(circuit, list(circuit.qubits), used)
        self.qpos = {q: i for i, q in enumerate(sorted(used, key=lambda q: circuit.find_bit(q).index))}
        self.n = len(self.qpos)
        self.cidx = {c: circuit.find_bit(c).index for c in circuit.clbits}
        self.psi = np.zeros((1, 1 << self.n), complex)
        self.psi[0, 0] = 1.0
        self.rec = np.zeros(1, np.int64)

    def _collect(self, circ, outer, used):
        for ins in circ.data:
            qs = [outer[circ.find_bit(q).index] for q in ins.qubits]
            if ins.operation.name == "if_else":
                for blk in ins.operation.blocks:
                    if blk is not None:
                        self._collect(blk, qs, used)
            elif ins.operation.name not in ("barrier",):
                used.update(qs)

    # ------------------------------------------------------------------ primitives on a branch subset
    def _apply1(self, sel, U, q):
        p = self.qpos[q]
        A = self.psi[sel].reshape(-1, 1 << (self.n - 1 - p), 2, 1 << p)
        self.psi[sel] = np.einsum("ij,bajc->baic", U, A).reshape(-1, 1 << self.n)

    def _cz(self, sel, a, b):
        pa, pb = self.qpos[a], self.qpos[b]
        idx = np.arange(1 << self.n)
        m = (((idx >> pa) & 1) & ((idx >> pb) & 1)).astype(bool)
        sub = self.psi[sel]
        sub[:, m] *= -1
        self.psi[sel] = sub

    def _cx(self, sel, c, t):
        H = GATES_1Q["h"]
        self._apply1(sel, H, t)
        self._cz(sel, c, t)
        self._apply1(sel, H, t)

    def _measure(self, sel, q, cbit):
        p = self.qpos[q]
        idx = np.arange(1 << self.n)
        one = ((idx >> p) & 1).astype(bool)
        keep = np.where(~sel)[0]
        rows = np.where(sel)[0]
        psi0 = self.psi[rows].copy()
        psi0[:, one] = 0
        psi1 = self.psi[rows].copy()
        psi1[:, ~one] = 0
        r0 = self.rec[rows] & ~(1 << cbit)
        r1 = self.rec[rows] | (1 << cbit)
        self.psi = np.concatenate([self.psi[keep], psi0, psi1])
        self.rec = np.concatenate([self.rec[keep], r0, r1])
        self._prune()

    def _reset(self, sel, q):
        p = self.qpos[q]
        idx = np.arange(1 << self.n)
        one = ((idx >> p) & 1).astype(bool)
        keep = np.where(~sel)[0]
        rows = np.where(sel)[0]
        psi0 = self.psi[rows].copy()
        psi0[:, one] = 0
        psi1 = self.psi[rows].copy()
        psi1[:, ~one] = 0
        psi1 = psi1.reshape(-1, 1 << (self.n - 1 - p), 2, 1 << p)[:, :, ::-1, :].reshape(-1, 1 << self.n)
        self.psi = np.concatenate([self.psi[keep], psi0, psi1])
        self.rec = np.concatenate([self.rec[keep], self.rec[rows], self.rec[rows]])
        self._prune()

    def _prune(self, eps=1e-30):
        w = (np.abs(self.psi) ** 2).sum(1)
        ok = w > eps
        self.psi, self.rec = self.psi[ok], self.rec[ok]

    def _cond(self, cond, cmap):
        target, val = cond
        if hasattr(target, "_register") or type(target).__name__ == "Clbit":
            c = cmap[target]
            return ((self.rec >> c) & 1) == int(val)
        bits = [cmap[b] for b in target]                       # ClassicalRegister
        v = np.zeros_like(self.rec)
        for i, c in enumerate(bits):
            v |= ((self.rec >> c) & 1) << i
        return v == int(val)

    # ------------------------------------------------------------------ interpreter
    def run_block(self, circ, qmap, cmap, sel):
        for ins in circ.data:
            op = ins.operation
            name = op.name
            qs = [qmap[circ.find_bit(q).index] for q in ins.qubits]
            cs = [cmap[circ.find_bit(c).index] for c in ins.clbits]
            if name in ("barrier", "delay"):
                continue
            if not sel.any():
                continue
            if name in GATES_1Q:
                self._apply1(sel, GATES_1Q[name], qs[0])
            elif name == "rz":
                th = float(op.params[0])
                self._apply1(sel, np.diag([np.exp(-0.5j * th), np.exp(0.5j * th)]), qs[0])
            elif name == "p":
                th = float(op.params[0])
                self._apply1(sel, np.diag([1, np.exp(1j * th)]), qs[0])
            elif name == "cz":
                self._cz(sel, qs[0], qs[1])
            elif name == "cx":
                self._cx(sel, qs[0], qs[1])
            elif name == "measure":
                n_before = len(self.rec)
                self._measure(sel, qs[0], cs[0])
                sel = self._resel(sel, n_before)
            elif name == "reset":
                n_before = len(self.rec)
                self._reset(sel, qs[0])
                sel = self._resel(sel, n_before)
            elif name == "if_else":
                inner_c = {b: cs[i] for i, b in enumerate(op.blocks[0].clbits)}
                inner_c.update({b: cmap_full for b, cmap_full in ()})
                cond = op.condition
                target, val = cond
                cmask = self._cond_outer(target, val, circ, cmap)
                tsel = sel & cmask
                fsel = sel & ~cmask
                tb, fb = op.blocks[0], (op.blocks[1] if len(op.blocks) > 1 else None)
                nb = len(self.rec)
                self.run_block(tb, {i: qs[i] for i in range(len(qs))},
                               {i: cs[i] for i in range(len(cs))}, tsel)
                fsel = self._resel(fsel, nb, grow_false=True)
                if fb is not None:
                    nb2 = len(self.rec)
                    self.run_block(fb, {i: qs[i] for i in range(len(qs))}, {i: cs[i] for i in range(len(cs))}, fsel)
                sel = np.ones(len(self.rec), bool) if sel.all() else self._full_sel_after(sel)
            else:
                raise ValueError(f"unsupported instruction {name}")
        return sel

    def _resel(self, sel, n_before, grow_false=False):
        # after a split the kept (unselected) rows come first, then 2x the selected rows
        n_sel = int(sel.sum()) if len(sel) == n_before else None
        if len(self.rec) == len(sel):
            return sel
        return np.ones(len(self.rec), bool) if sel.all() else None

    def _full_sel_after(self, sel):
        return np.ones(len(self.rec), bool)

    def _cond_outer(self, target, val, circ, cmap):
        if type(target).__name__ == "Clbit":
            c = cmap[circ.find_bit(target).index]
            return ((self.rec >> c) & 1) == int(val)
        v = np.zeros_like(self.rec)
        for i, b in enumerate(target):
            v |= ((self.rec >> cmap[circ.find_bit(b).index]) & 1) << i
        return v == int(val)

    def probs(self, ncl=None):
        ncl = len(self.qc.clbits) if ncl is None else ncl
        w = (np.abs(self.psi) ** 2).sum(1)
        P = np.zeros(1 << ncl)
        np.add.at(P, self.rec, w)
        return P


def record_law(circuit, reg_a="ca", reg_b="cb", ma=4, mb=4):
    """Exact noiseless law over cells x = 16 u + v (u from reg_a, v from reg_b) of a dynamic circuit.

    The simulation is done branch-wise with ALL branches selected at every top-level step (the delivered circuits
    apply measurements and conditionals to every shot), which keeps the bookkeeping exact."""
    sim = BranchSim(circuit)
    qmap = {i: q for i, q in enumerate(circuit.qubits)}
    cmap = {i: circuit.find_bit(c).index for i, c in enumerate(circuit.clbits)}
    _run_all(sim, circuit, qmap, cmap)
    P = sim.probs()
    A = [circuit.find_bit(b).index for b in circuit.cregs[[r.name for r in circuit.cregs].index(reg_a)]]
    B = [circuit.find_bit(b).index for b in circuit.cregs[[r.name for r in circuit.cregs].index(reg_b)]]
    out = np.zeros(1 << (ma + mb))
    rec = np.arange(len(P))
    u = np.zeros_like(rec)
    v = np.zeros_like(rec)
    for i, c in enumerate(A[:ma]):
        u |= ((rec >> c) & 1) << i
    for i, c in enumerate(B[:mb]):
        v |= ((rec >> c) & 1) << i
    np.add.at(out, (u << mb) | v, P)
    extra = [c for c in range(len(circuit.clbits)) if c not in A[:ma] + B[:mb]]
    if extra and any(P[((rec >> c) & 1) == 1].sum() > 1e-12 for c in extra):
        raise ValueError("weight on clbits outside the two registers")
    return out


def _run_all(sim, circ, qmap, cmap, mask_fn=None):
    """Top-level interpreter with explicit branch masks (handles nested if_else and splits inside blocks)."""
    for ins in circ.data:
        op = ins.operation
        name = op.name
        qs = [qmap[circ.find_bit(q).index] for q in ins.qubits]
        cs = [cmap[circ.find_bit(c).index] for c in ins.clbits]
        sel = np.ones(len(sim.rec), bool) if mask_fn is None else mask_fn()
        _exec(sim, op, name, qs, cs, sel, circ, ins)


def _exec(sim, op, name, qs, cs, sel, circ, ins):
    if name in ("barrier", "delay"):
        return
    if not sel.any():
        return
    if name in GATES_1Q:
        sim._apply1(sel, GATES_1Q[name], qs[0])
    elif name == "rz":
        th = float(op.params[0])
        sim._apply1(sel, np.diag([np.exp(-0.5j * th), np.exp(0.5j * th)]), qs[0])
    elif name == "p":
        th = float(op.params[0])
        sim._apply1(sel, np.diag([1, np.exp(1j * th)]), qs[0])
    elif name == "cz":
        sim._cz(sel, qs[0], qs[1])
    elif name == "cx":
        sim._cx(sel, qs[0], qs[1])
    elif name == "measure":
        _split(sim, sel, lambda s: sim._measure(s, qs[0], cs[0]))
    elif name == "reset":
        _split(sim, sel, lambda s: sim._reset(s, qs[0]))
    elif name == "if_else":
        target, val = op.condition
        if type(target).__name__ == "Clbit":
            c = cs[list(ins.clbits).index(target)] if target in ins.clbits else sim.cidx[target]
            cm = ((sim.rec >> c) & 1) == int(val)
        else:
            v = np.zeros_like(sim.rec)
            for i, b in enumerate(target):
                v |= ((sim.rec >> sim.cidx[b]) & 1) << i
            cm = v == int(val)
        tag = np.zeros(len(sim.rec), np.int8)                 # 1 = true branch, 2 = false branch, 0 = untouched
        tag[sel & cm] = 1
        tag[sel & ~cm] = 2
        for which, blk in ((1, op.blocks[0]), (2, op.blocks[1] if len(op.blocks) > 1 else None)):
            if blk is None:
                continue
            bq = {i: qs[i] for i in range(len(qs))}
            bc = {i: cs[i] for i in range(len(cs))}
            holder = dict(tag=tag)
            for bins in blk.data:
                bqs = [bq[blk.find_bit(q).index] for q in bins.qubits]
                bcs = [bc[blk.find_bit(c).index] for c in bins.clbits]
                s = holder["tag"] == which
                before = len(sim.rec)
                _exec_tagged(sim, bins.operation, bins.operation.name, bqs, bcs, s, blk, bins, holder)
            tag = holder["tag"]
    else:
        raise ValueError(f"unsupported instruction {name}")


def _exec_tagged(sim, op, name, qs, cs, sel, circ, ins, holder):
    if name in ("measure", "reset"):
        tag = holder["tag"]
        keep = np.where(~sel)[0]
        rows = np.where(sel)[0]
        n_keep = len(keep)
        if name == "measure":
            sim._measure(sel, qs[0], cs[0])
        else:
            sim._reset(sel, qs[0])
        # _measure orders rows as [unselected..., selected(0)..., selected(1)...] then prunes; rebuild tags robustly
        holder["tag"] = _retag(sim, tag, keep, rows)
        return
    if name == "if_else":
        raise ValueError("nested if_else is not supported by the audit simulator")
    _exec(sim, op, name, qs, cs, sel, circ, ins)


def _split(sim, sel, fn):
    fn(sel)


def _retag(sim, tag, keep, rows):
    # Re-derive tags after a split + prune: we cannot track pruned rows, so we forbid pruning inside blocks by
    # recomputing without pruning (prune threshold 1e-30 rarely removes rows; if it did, fall back to an error).
    n_expected = len(keep) + 2 * len(rows)
    if len(sim.rec) != n_expected:
        raise ValueError("branch pruning inside an if_else block; audit simulator cannot track tags")
    return np.concatenate([tag[keep], tag[rows], tag[rows]])


def audit_qasm_text(text, sealed_key, tol=1e-9, reg_a="ca", reg_b="cb"):
    """-> dict(ok, tvd_sealed, key_nearest, tvd_nearest).  ok iff TVD to the sealed key's ideal law <= tol."""
    import qiskit.qasm3
    qc = qiskit.qasm3.loads(text)
    P = record_law(qc, reg_a, reg_b)
    tv = {d: 0.5 * float(np.abs(P - ideal_law(d)).sum()) for d in range(1, R)}
    kn = min(tv, key=tv.get)
    out = dict(total_prob=float(P.sum()), key_nearest=int(kn), tvd_nearest=tv[kn])
    if sealed_key is None:                      # key-free control: noiseless law must be a product law
        Pm = P.reshape(16, 16)
        prod = np.outer(Pm.sum(1), Pm.sum(0))
        out.update(ok=bool(0.5 * np.abs(Pm - prod).sum() <= tol), tvd_product=float(0.5 * np.abs(Pm - prod).sum()))
        return out
    out.update(ok=bool(tv[int(sealed_key)] <= tol), tvd_sealed=tv[int(sealed_key)])
    return out


def referee_circuit_audit(qasm_by_id, sealed, tol=1e-9):
    """qasm_by_id: {id: OpenQASM 3 text or path}.  Returns {"ok": bool, "rows": {id: ...}, "alarms": [...]}
    (rows pair IDs with keys: REFEREE-SIDE output)."""
    from referee import load_sealed  # noqa: F401  (same directory, imported by the caller's sys.path)
    keys = load_sealed(sealed)
    rows, alarms = {}, []
    for cid, src in qasm_by_id.items():
        text = src if "OPENQASM" in src[:200] else open(src).read()
        info = keys[cid]
        r = audit_qasm_text(text, info["key"], tol)
        rows[cid] = dict(r, role=info["role"], key=info["key"])
        if not r["ok"]:
            alarms.append(cid)
    return dict(ok=not alarms, n=len(rows), n_alarm=len(alarms), alarms=sorted(alarms), rows=rows,
                verdict="CIRCUIT_KEY_MISMATCH" if alarms else "ALL_CIRCUITS_MATCH_SEALED_KEYS")
