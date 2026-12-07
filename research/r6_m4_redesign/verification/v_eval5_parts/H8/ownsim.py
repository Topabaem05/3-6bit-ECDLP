"""ownsim.py -- OWN exact noiseless law of a dynamic circuit (branching state vector over the qubits it uses).

Supports the vocabulary of the delivered / ISA circuits: rz, sx, sxdg, x, z, h, cz, id, delay, barrier, measure,
reset, if_else (conditions: (Clbit, val), (ClassicalRegister, val), or classical expr trees of Var / Value /
Unary(NOT) / Binary(AND, OR, EQUAL, NOT_EQUAL, BIT_AND, BIT_OR, BIT_XOR)).
Returns the law of the record cell x = 16 u + v with u = sum ca[i] 2^i, v = sum cb[i] 2^i (registers by NAME).
Branches whose probability is below `prune` are dropped (default 0: exact).
Own code: no producer module is imported.
"""
from __future__ import annotations

import math

import numpy as np

SX = 0.5 * np.array([[1 + 1j, 1 - 1j], [1 - 1j, 1 + 1j]])
SXDG = SX.conj().T
X = np.array([[0, 1], [1, 0]], dtype=complex)
Z = np.array([[1, 0], [0, -1]], dtype=complex)
Hm = np.array([[1, 1], [1, -1]], dtype=complex) / math.sqrt(2)


def rz(t):
    return np.array([[np.exp(-0.5j * t), 0], [0, np.exp(0.5j * t)]])


class Unsupported(Exception):
    pass


def _used_qubits(circ, out=None, qmap=None):
    out = set() if out is None else out
    for ci in circ.data:
        qs = [circ.find_bit(q).index if qmap is None else qmap[circ.find_bit(q).index] for q in ci.qubits]
        out.update(qs)
        for blk in getattr(ci.operation, "blocks", ()) or ():
            _used_qubits(blk, out, {i: qs[i] for i in range(len(qs))})
    return out


class Sim:
    def __init__(self, circ, prune=0.0):
        self.c = circ
        self.prune = prune
        used = sorted(_used_qubits(circ))
        self.loc = {q: i for i, q in enumerate(used)}
        self.n = len(used)
        if self.n > 12:
            raise Unsupported(f"{self.n} active qubits")
        self.ncl = circ.num_clbits
        regs = {r.name: r for r in circ.cregs}
        if "ca" not in regs or "cb" not in regs:
            raise Unsupported("registers ca / cb not found by name")
        self.ca = [circ.find_bit(b).index for b in regs["ca"]]
        self.cb = [circ.find_bit(b).index for b in regs["cb"]]

    # ------------------------------------------------------------------ state ops
    def _apply1(self, psi, U, q):
        n = self.n
        psi = psi.reshape([2] * n)
        ax = n - 1 - q                     # qubit 0 = least significant
        psi = np.moveaxis(psi, ax, 0)
        psi = np.tensordot(U, psi, axes=([1], [0]))
        psi = np.moveaxis(psi, 0, ax)
        return psi.reshape(-1)

    def _cz(self, psi, a, b):
        idx = np.arange(1 << self.n)
        mask = ((idx >> a) & 1) & ((idx >> b) & 1)
        out = psi.copy()
        out[mask == 1] *= -1
        return out

    def _measure(self, psi, q):
        idx = np.arange(1 << self.n)
        bit = (idx >> q) & 1
        p1 = float(np.sum(np.abs(psi[bit == 1]) ** 2))
        p0 = max(0.0, 1.0 - p1)
        out = []
        for v, p in ((0, p0), (1, p1)):
            if p <= 1e-300:
                continue
            ph = psi.copy()
            ph[bit != v] = 0
            ph /= math.sqrt(p)
            out.append((v, p, ph))
        return out

    # ------------------------------------------------------------------ classical
    def _cond_value(self, cond, cl, cmap, circ):
        from qiskit.circuit import Clbit, ClassicalRegister
        if isinstance(cond, tuple):
            tgt, val = cond
            if isinstance(tgt, Clbit):
                return int(cl[cmap[circ.find_bit(tgt).index]]) == int(val)
            if isinstance(tgt, ClassicalRegister):
                v = sum(int(cl[cmap[circ.find_bit(b).index]]) << i for i, b in enumerate(tgt))
                return v == int(val)
            raise Unsupported(f"condition target {type(tgt).__name__}")
        return bool(self._expr(cond, cl, cmap, circ))

    def _expr(self, e, cl, cmap, circ):
        from qiskit.circuit import Clbit, ClassicalRegister
        from qiskit.circuit.classical import expr as E
        if isinstance(e, E.Var):
            v = e.var
            if isinstance(v, Clbit):
                return int(cl[cmap[circ.find_bit(v).index]])
            if isinstance(v, ClassicalRegister):
                return sum(int(cl[cmap[circ.find_bit(b).index]]) << i for i, b in enumerate(v))
            raise Unsupported("standalone classical variable")
        if isinstance(e, E.Value):
            return int(e.value)
        if isinstance(e, E.Cast):
            return self._expr(e.operand, cl, cmap, circ)
        if isinstance(e, E.Unary):
            x = self._expr(e.operand, cl, cmap, circ)
            if e.op == E.Unary.Op.LOGIC_NOT:
                return int(not x)
            if e.op == E.Unary.Op.BIT_NOT:
                return ~x
            raise Unsupported(f"unary {e.op}")
        if isinstance(e, E.Binary):
            a = self._expr(e.left, cl, cmap, circ)
            b = self._expr(e.right, cl, cmap, circ)
            O = E.Binary.Op
            table = {O.BIT_AND: lambda: a & b, O.BIT_OR: lambda: a | b, O.BIT_XOR: lambda: a ^ b,
                     O.LOGIC_AND: lambda: int(bool(a) and bool(b)), O.LOGIC_OR: lambda: int(bool(a) or bool(b)),
                     O.EQUAL: lambda: int(a == b), O.NOT_EQUAL: lambda: int(a != b), O.LESS: lambda: int(a < b),
                     O.LESS_EQUAL: lambda: int(a <= b), O.GREATER: lambda: int(a > b),
                     O.GREATER_EQUAL: lambda: int(a >= b)}
            if e.op not in table:
                raise Unsupported(f"binary {e.op}")
            return table[e.op]()
        raise Unsupported(f"expr {type(e).__name__}")

    # ------------------------------------------------------------------ walk
    def _run(self, circ, branches, qmap, cmap):
        for ci in circ.data:
            op = ci.operation
            name = op.name
            qs = [qmap[circ.find_bit(q).index] for q in ci.qubits]
            cs = [cmap[circ.find_bit(c).index] for c in ci.clbits]
            if name in ("barrier", "delay", "id"):
                continue
            if name == "if_else":
                new = []
                tb, fb = op.blocks[0], (op.blocks[1] if len(op.blocks) > 1 else None)
                for br in branches:
                    p, psi, cl = br
                    take = self._cond_value(op.condition, cl, cmap, circ)
                    blk = tb if take else fb
                    if blk is None:
                        new.append(br)
                        continue
                    bq = {i: qs[i] for i in range(len(qs))}
                    bc = {i: cs[i] for i in range(len(cs))}
                    new.extend(self._run(blk, [br], bq, bc))
                branches = new
                continue
            if name == "measure":
                q = self.loc[qs[0]]
                new = []
                for p, psi, cl in branches:
                    for v, pv, ph in self._measure(psi, q):
                        pp = p * pv
                        if pp <= self.prune:
                            continue
                        c2 = list(cl)
                        c2[cs[0]] = v
                        new.append((pp, ph, tuple(c2)))
                branches = new
                continue
            if name == "reset":
                q = self.loc[qs[0]]
                new = []
                for p, psi, cl in branches:
                    for v, pv, ph in self._measure(psi, q):
                        if v:
                            ph = self._apply1(ph, X, q)
                        new.append((p * pv, ph, cl))
                branches = new
                continue
            if name == "cz":
                a, b = self.loc[qs[0]], self.loc[qs[1]]
                branches = [(p, self._cz(psi, a, b), cl) for p, psi, cl in branches]
                continue
            if name == "rz":
                U = rz(float(op.params[0]))
            elif name == "sx":
                U = SX
            elif name == "sxdg":
                U = SXDG
            elif name == "x":
                U = X
            elif name == "z":
                U = Z
            elif name == "h":
                U = Hm
            else:
                raise Unsupported(f"operation {name}")
            q = self.loc[qs[0]]
            branches = [(p, self._apply1(psi, U, q), cl) for p, psi, cl in branches]
        return branches

    def law(self):
        psi0 = np.zeros(1 << self.n, dtype=complex)
        psi0[0] = 1.0
        br = self._run(self.c, [(1.0, psi0, tuple([0] * self.ncl))], {i: i for i in range(self.c.num_qubits)},
                       {i: i for i in range(self.ncl)})
        P = np.zeros(256)
        for p, _psi, cl in br:
            u = sum(cl[b] << i for i, b in enumerate(self.ca))
            v = sum(cl[b] << i for i, b in enumerate(self.cb))
            P[16 * u + v] += p
        return P


def law_of(circ, prune=0.0):
    return Sim(circ, prune).law()


def law_of_qasm(text, prune=0.0):
    import qiskit.qasm3 as Q3
    return law_of(Q3.loads(text), prune)


# ---------------------------------------------------------------------------------- own ideal Shor-ECDLP law
def fejer(M, x):
    x = np.asarray(x, float)
    f = x - np.round(x)
    out = np.ones_like(f)
    nz = np.abs(f) > 1e-13
    out[nz] = (np.sin(np.pi * M * f[nz]) / (M * np.sin(np.pi * f[nz]))) ** 2
    return out


def ideal_law(d, r=11, Ma=16, Mb=16):
    """P(u, v | d) = (1/r) sum_k F_Ma(k/r - u/Ma) F_Mb(k d / r - v/Mb), flattened x = 16 u + v (own derivation of the
    semiclassical Shor-ECDLP record law for the point register a + d b mod r)."""
    k = np.arange(r)
    u = np.arange(Ma)
    v = np.arange(Mb)
    fu = fejer(Ma, k[:, None] / r - u[None, :] / Ma)
    fv = fejer(Mb, ((k * d) % r)[:, None] / r - v[None, :] / Mb)
    return (fu.T @ fv / r).ravel()


def tvd(p, q):
    return 0.5 * float(np.abs(np.asarray(p) - np.asarray(q)).sum())
