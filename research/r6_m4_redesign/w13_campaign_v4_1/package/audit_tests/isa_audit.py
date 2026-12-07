"""isa_audit.py -- per-job delivery audit on TRANSPILED (ISA) circuits: an independent, configurable re-implementation
plus a wrapper of the registered audit (w10_tools/referee/circuit_audit.py, vendor copy, sha256 = campaign pin).

REFEREE-SIDE CODE.  It computes the record law of circuits and compares it with the sealed key, so it must never be
given to the analyst.  It never writes anything; callers decide what to store (aggregates only outside referee_sealed/).

What the audit checks for ONE circuit (ISA OpenQASM 3 text exported from exactly the submitted circuit):
  parse         own parser of the ISA subset (physical qubits $k only, rz/sx/x/cz/id, measure, if/else on one bit or a
                whole register, barrier, delay).  Anything else fails closed.
  native        every gate is in the configured ISA gate set.
  E1_qubits     the circuit touches only the 5 physical qubits of the chosen T5 placement.
  E2_edges      every two-qubit gate is a CZ on one of the 4 T5 edges under the exact local -> physical map.
  E3_control    every measurement is on the control (hub) qubit.
  C1_cz_count   number of CZ (inside if-blocks too) = the pinned delivered count (registered operator rule).
  C2_cz_sequence  for every local qubit, the ordered list of its CZ partners = the pinned list (canonical CZ DAG;
                the transpiler may print commuting CZs on disjoint pairs in another program order).  Hardening: same
                two-qubit noise skeleton as the pinned circuit.
  R_registered  the REGISTERED audit (vendor copy of circuit_audit.audit_qasm_text) on the same text: exact noiseless
                law vs the sealed key (key-free control: product law).  Not defined for CAL circuits (see config).
  L1_expected_law  own exact law vs the expected law of the role (key law; KF: pinned law and product; CAL: pattern).
  L2_pinned_law own exact law of the ISA text vs own exact law of the pinned delivered circuit.
  S_instrument  full instrument equality with the pinned circuit: for every record r the Kraus operator K_r (32 x 32,
                all input states, i.e. qubits_initially_zero=False semantics) agrees up to one phase per r.  Same
                semantics -> same noiseless behaviour for every input; catches law-invisible logical changes.
The configuration (audit_config.json) selects roles, expected-law kinds, tolerances and the checks that are REQUIRED
for a pass.  New roles (e.g. a v4.1 frame-randomised target with sealed key c*d mod 11) need only a config entry and a
sealed spec {role, key}; no code change.
"""
from __future__ import annotations

import ast
import json
import math
import os
import re

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_CONFIG = os.path.join(HERE, "audit_config.json")


class AuditError(Exception):
    """Fail-closed condition (unsupported construct, unknown record bit, foreign qubit in instrument mode, ...)."""


# ============================================================================================== config
def load_config(path=DEFAULT_CONFIG):
    with open(path) as fh:
        cfg = json.load(fh)
    if cfg.get("format") != "w12-isa-audit-config/1":
        raise AuditError("unknown audit config format")
    return cfg


# ============================================================================================== expressions
_ALLOWED_NAMES = {"pi": math.pi, "tau": 2 * math.pi, "euler": math.e}


def safe_eval(expr):
    s = expr.strip().replace("π", "pi").replace("τ", "tau")
    node = ast.parse(s, mode="eval")

    def ev(n):
        if isinstance(n, ast.Expression):
            return ev(n.body)
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)) and not isinstance(n.value, bool):
            return float(n.value)
        if isinstance(n, ast.Name) and n.id in _ALLOWED_NAMES:
            return _ALLOWED_NAMES[n.id]
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, (ast.USub, ast.UAdd)):
            v = ev(n.operand)
            return -v if isinstance(n.op, ast.USub) else v
        if isinstance(n, ast.BinOp) and isinstance(n.op, (ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Pow)):
            a, b = ev(n.left), ev(n.right)
            if isinstance(n.op, ast.Add):
                return a + b
            if isinstance(n.op, ast.Sub):
                return a - b
            if isinstance(n.op, ast.Mult):
                return a * b
            if isinstance(n.op, ast.Div):
                return a / b
            return a ** b
        raise AuditError(f"unsupported parameter expression: {expr!r}")
    return float(ev(node))


# ============================================================================================== program model
# ops: ("g", name, params(tuple), qubits(tuple))  ("m", q, (reg, idx))  ("reset", q)  ("barrier", qubits)
#      ("delay", qubits, arg)  ("if", cond, then_ops, else_ops|None); cond = ("bit", reg, idx, val) | ("reg", reg, val)
class Program:
    def __init__(self, ops, cregs):
        self.ops = ops
        self.cregs = cregs            # list of (name, size) in declaration order

    def flat(self):
        """Every op in program order, including the ops inside if/else blocks (blocks after their header)."""
        out = []

        def rec(ops):
            for o in ops:
                out.append(o)
                if o[0] == "if":
                    rec(o[2])
                    if o[3]:
                        rec(o[3])
        rec(self.ops)
        return out


_RE = {
    "openqasm": re.compile(r"^OPENQASM\s+[\d.]+$"),
    "include": re.compile(r'^include\s+"[^"]*"$'),
    "bitreg": re.compile(r"^bit\[(\d+)\]\s+([A-Za-z_]\w*)$"),
    "bit1": re.compile(r"^bit\s+([A-Za-z_]\w*)$"),
    "creg": re.compile(r"^creg\s+([A-Za-z_]\w*)\[(\d+)\]$"),
    "meas_assign": re.compile(r"^([A-Za-z_]\w*)\[(\d+)\]\s*=\s*measure\s+\$(\d+)$"),
    "meas_assign1": re.compile(r"^([A-Za-z_]\w*)\s*=\s*measure\s+\$(\d+)$"),
    "meas_arrow": re.compile(r"^measure\s+\$(\d+)\s*->\s*([A-Za-z_]\w*)\[(\d+)\]$"),
    "reset": re.compile(r"^reset\s+\$(\d+)$"),
    "barrier": re.compile(r"^barrier(\s+.*)?$"),
    "delay": re.compile(r"^delay\[([^\]]*)\]\s+(.*)$"),
    "gate": re.compile(r"^([A-Za-z_]\w*)\s*(?:\((.*)\))?\s+(\$\d+(?:\s*,\s*\$\d+)*)$"),
    "if": re.compile(r"^if\s*\((.*)\)$"),
}


def _qubits(s):
    out = []
    for t in s.split(","):
        t = t.strip()
        m = re.fullmatch(r"\$(\d+)", t)
        if not m:
            raise AuditError(f"non-physical qubit operand {t!r} (ISA circuits use $k)")
        out.append(int(m.group(1)))
    return tuple(out)


def _strip_comments(text):
    text = re.sub(r"/\*.*?\*/", " ", text, flags=re.S)
    return "\n".join(line.split("//", 1)[0] for line in text.splitlines())


def _items(text):
    items, buf = [], []
    for ch in _strip_comments(text):
        if ch == ";":
            items.append(("stmt", "".join(buf).strip()))
            buf = []
        elif ch == "{":
            items.append(("open", "".join(buf).strip()))
            buf = []
        elif ch == "}":
            if "".join(buf).strip():
                raise AuditError("statement without ';' before '}'")
            items.append(("close", ""))
            buf = []
        else:
            buf.append(ch)
    if "".join(buf).strip():
        raise AuditError("trailing text without ';'")
    return items


def _cond(s, cregs):
    sizes = dict(cregs)
    s = s.strip()
    m = re.fullmatch(r"!\s*([A-Za-z_]\w*)\[(\d+)\]", s)
    if m:
        return ("bit", m.group(1), int(m.group(2)), 0)
    m = re.fullmatch(r"([A-Za-z_]\w*)\[(\d+)\]", s)
    if m:
        return ("bit", m.group(1), int(m.group(2)), 1)
    m = re.fullmatch(r"([A-Za-z_]\w*)\[(\d+)\]\s*==\s*(true|false|1|0)", s)
    if m:
        return ("bit", m.group(1), int(m.group(2)), 1 if m.group(3) in ("true", "1") else 0)
    m = re.fullmatch(r"!\s*([A-Za-z_]\w*)", s)
    if m and sizes.get(m.group(1)) == 1:
        return ("bit", m.group(1), 0, 0)
    m = re.fullmatch(r"([A-Za-z_]\w*)", s)
    if m and sizes.get(m.group(1)) == 1:
        return ("bit", m.group(1), 0, 1)
    m = re.fullmatch(r"([A-Za-z_]\w*)\s*==\s*(\d+)", s)
    if m:
        if sizes.get(m.group(1)) == 1:
            return ("bit", m.group(1), 0, int(m.group(2)))
        return ("reg", m.group(1), int(m.group(2)))
    raise AuditError(f"unsupported condition {s!r}")


def parse_qasm3(text):
    """Own parser of the ISA OpenQASM 3 subset -> Program.  Fails closed (AuditError) on anything else."""
    items = _items(text)
    cregs = []
    pos = [0]

    def stmt(s):
        if not s:
            return None
        if _RE["openqasm"].match(s) or _RE["include"].match(s):
            return None
        m = _RE["bitreg"].match(s)
        if m:
            cregs.append((m.group(2), int(m.group(1))))
            return None
        m = _RE["bit1"].match(s)
        if m:
            cregs.append((m.group(1), 1))
            return None
        m = _RE["creg"].match(s)
        if m:
            cregs.append((m.group(1), int(m.group(2))))
            return None
        m = _RE["meas_assign"].match(s)
        if m:
            return ("m", int(m.group(3)), (m.group(1), int(m.group(2))))
        m = _RE["meas_assign1"].match(s)
        if m:
            return ("m", int(m.group(2)), (m.group(1), 0))
        m = _RE["meas_arrow"].match(s)
        if m:
            return ("m", int(m.group(1)), (m.group(2), int(m.group(3))))
        m = _RE["reset"].match(s)
        if m:
            return ("reset", int(m.group(1)))
        m = _RE["barrier"].match(s)
        if m:
            q = m.group(1)
            return ("barrier", _qubits(q) if q and q.strip() else ())
        m = _RE["delay"].match(s)
        if m:
            return ("delay", _qubits(m.group(2)), m.group(1).strip())
        if s.startswith(("qubit", "qreg", "gate ", "def ", "defcal", "cal ", "input", "output", "let ", "const ",
                         "while", "for ", "switch", "box", "opaque", "extern")):
            raise AuditError(f"unsupported statement {s.split()[0]!r}")
        m = _RE["gate"].match(s)
        if m:
            name = m.group(1)
            params = tuple(safe_eval(p) for p in m.group(2).split(",")) if m.group(2) is not None and m.group(2).strip() else ()
            return ("g", name, params, _qubits(m.group(3)))
        raise AuditError(f"unsupported statement {s!r}")

    def block():
        ops = []
        while pos[0] < len(items):
            kind, s = items[pos[0]]
            pos[0] += 1
            if kind == "stmt":
                o = stmt(s)
                if o is not None:
                    ops.append(o)
            elif kind == "open":
                m = _RE["if"].match(s)
                if not m:
                    raise AuditError(f"unsupported block header {s!r}")
                cond = _cond(m.group(1), cregs)
                then_ops = block()
                else_ops = None
                if pos[0] < len(items) and items[pos[0]] == ("open", "else"):
                    pos[0] += 1
                    else_ops = block()
                ops.append(("if", cond, then_ops, else_ops))
            elif kind == "close":
                return ops
        return ops

    ops = block()
    if pos[0] != len(items):
        raise AuditError("unbalanced braces")
    return Program(ops, cregs)


def from_qiskit(circ):
    """qiskit QuantumCircuit (loaded or transpiled; qubit index = physical index) -> Program.  Used to check that the
    exported text describes exactly the submitted circuit object (round-trip fidelity)."""
    cregs = [(r.name, r.size) for r in circ.cregs]

    def bitkey(c, cmap):
        c = cmap.get(c, c)
        loc = circ.find_bit(c)
        if not loc.registers:
            raise AuditError("clbit outside any classical register")
        reg, idx = loc.registers[0]
        return (reg.name, idx)

    def conv(sub, qmap, cmap):
        ops = []
        for ins in sub.data:
            op, name = ins.operation, ins.operation.name
            qs = tuple(circ.find_bit(qmap.get(q, q)).index for q in ins.qubits)
            if name == "measure":
                ops.append(("m", qs[0], bitkey(ins.clbits[0], cmap)))
            elif name == "reset":
                ops.append(("reset", qs[0]))
            elif name == "barrier":
                ops.append(("barrier", qs))
            elif name == "delay":
                ops.append(("delay", qs, f"{op.params[0]}{op.unit}"))
            elif name == "if_else":
                cond = op.condition
                if not isinstance(cond, tuple):
                    raise AuditError("expression conditions are not supported")
                tgt, val = cond
                if type(tgt).__name__ == "Clbit":
                    reg, idx = bitkey(tgt, cmap)
                    c = ("bit", reg, idx, int(bool(val)))
                else:
                    c = ("reg", tgt.name, int(val))
                outer_q = [qmap.get(q, q) for q in ins.qubits]
                outer_c = [cmap.get(x, x) for x in ins.clbits]
                bl = []
                for blk in op.blocks:
                    if blk is None:
                        bl.append(None)
                        continue
                    qm = {bq: outer_q[i] for i, bq in enumerate(blk.qubits)}
                    cm = {bc: outer_c[i] for i, bc in enumerate(blk.clbits)}
                    bl.append(conv(blk, qm, cm))
                ops.append(("if", c, bl[0], bl[1] if len(bl) > 1 else None))
            else:
                ops.append(("g", name, tuple(float(p) for p in op.params), qs))
        return ops
    return Program(conv(circ, {}, {}), cregs)


def emit_qasm3(prog):
    """Program -> OpenQASM 3 text in the style of qiskit.qasm3.dumps (exact float repr for angles)."""
    out = ["OPENQASM 3.0;", 'include "stdgates.inc";']
    for name, size in prog.cregs:
        out.append(f"bit[{size}] {name};")

    def cond_s(c):
        if c[0] == "bit":
            return f"{c[1]}[{c[2]}] == {'true' if c[3] else 'false'}"
        return f"{c[1]} == {c[2]}"

    def em(o, ind):
        k = o[0]
        if k == "g":
            ps = "(" + ", ".join(repr(float(p)) for p in o[2]) + ")" if o[2] else ""
            return [f"{ind}{o[1]}{ps} " + ", ".join(f"${q}" for q in o[3]) + ";"]
        if k == "m":
            return [f"{ind}{o[2][0]}[{o[2][1]}] = measure ${o[1]};"]
        if k == "reset":
            return [f"{ind}reset ${o[1]};"]
        if k == "barrier":
            return [f"{ind}barrier " + ", ".join(f"${q}" for q in o[1]) + ";"] if o[1] else [f"{ind}barrier;"]
        if k == "delay":
            return [f"{ind}delay[{o[2]}] " + ", ".join(f"${q}" for q in o[1]) + ";"]
        if k == "if":
            lines = [f"{ind}if ({cond_s(o[1])}) {{"]
            for oo in o[2]:
                lines += em(oo, ind + "  ")
            if o[3]:
                lines.append(f"{ind}}} else {{")
                for oo in o[3]:
                    lines += em(oo, ind + "  ")
            return lines + [f"{ind}}}"]
        raise AuditError(f"cannot emit {o!r}")
    for o in prog.ops:
        out += em(o, "")
    return "\n".join(out) + "\n"


def programs_equal(a, b, atol=1e-12):
    """Exact structural equality of two Programs (angles to atol)."""
    if a.cregs != b.cregs:
        return False

    def eq(x, y):
        if len(x) != len(y):
            return False
        for o, p in zip(x, y):
            if o[0] != p[0]:
                return False
            if o[0] == "g":
                if o[1] != p[1] or o[3] != p[3] or len(o[2]) != len(p[2]):
                    return False
                if any(abs(u - v) > atol for u, v in zip(o[2], p[2])):
                    return False
            elif o[0] == "if":
                if o[1] != p[1] or not eq(o[2], p[2]) or not eq(o[3] or [], p[3] or []):
                    return False
            elif o != p:
                return False
        return True
    return eq(a.ops, b.ops)


# ============================================================================================== simulator
_S2 = 1 / math.sqrt(2)


def gate_matrix(name, params):
    if name == "rz":
        t = params[0]
        return np.diag([np.exp(-0.5j * t), np.exp(0.5j * t)])
    if name == "p":
        return np.diag([1, np.exp(1j * params[0])]).astype(complex)
    if name == "sx":
        return 0.5 * np.array([[1 + 1j, 1 - 1j], [1 - 1j, 1 + 1j]])
    if name == "sxdg":
        return 0.5 * np.array([[1 - 1j, 1 + 1j], [1 + 1j, 1 - 1j]])
    if name == "x":
        return np.array([[0, 1], [1, 0]], complex)
    if name == "y":
        return np.array([[0, -1j], [1j, 0]], complex)
    if name == "z":
        return np.diag([1, -1]).astype(complex)
    if name == "h":
        return np.array([[_S2, _S2], [_S2, -_S2]], complex)
    if name == "s":
        return np.diag([1, 1j])
    if name == "sdg":
        return np.diag([1, -1j])
    if name == "t":
        return np.diag([1, np.exp(0.25j * math.pi)])
    if name == "tdg":
        return np.diag([1, np.exp(-0.25j * math.pi)])
    if name == "id":
        return np.eye(2, dtype=complex)
    if name == "rx":
        c, s = math.cos(params[0] / 2), math.sin(params[0] / 2)
        return np.array([[c, -1j * s], [-1j * s, c]])
    if name == "ry":
        c, s = math.cos(params[0] / 2), math.sin(params[0] / 2)
        return np.array([[c, -s], [s, c]], complex)
    raise AuditError(f"unknown gate {name!r}")


class Sim:
    """Exact branch simulator.  psi: (B, D, R) unnormalised, D = 2^n local states, R = D (instrument / Choi mode:
    column j = K_r |j>) or 1 (law mode: input |0..0>).  rec: (B,) record integers (bit positions from bitpos)."""

    def __init__(self, n, choi):
        self.n, self.D = n, 1 << n
        self.R = self.D if choi else 1
        self.psi = np.zeros((1, self.D, self.R), complex)
        if choi:
            self.psi[0] = np.eye(self.D)
        else:
            self.psi[0, 0, 0] = 1.0
        self.rec = np.zeros(1, np.int64)
        self.written = set()
        self.dup_write = False
        idx = np.arange(self.D)
        self.bit = [((idx >> q) & 1).astype(bool) for q in range(n)]
        self.i0 = [idx[~self.bit[q]] for q in range(n)]
        self.i1 = [idx[self.bit[q]] for q in range(n)]

    def _apply(self, sel, fn):
        if sel is None:
            self.psi = fn(self.psi)
        elif sel.any():
            self.psi[sel] = fn(self.psi[sel])

    def g1(self, U, q, sel):
        if abs(U[0, 1]) < 1e-15 and abs(U[1, 0]) < 1e-15:
            ph = np.where(self.bit[q], U[1, 1], U[0, 0])
            self._apply(sel, lambda A: A * ph[None, :, None])
            return
        i0, i1 = self.i0[q], self.i1[q]

        def f(A):
            A0, A1 = A[:, i0, :], A[:, i1, :]
            out = np.empty_like(A)
            out[:, i0, :] = U[0, 0] * A0 + U[0, 1] * A1
            out[:, i1, :] = U[1, 0] * A0 + U[1, 1] * A1
            return out
        self._apply(sel, f)

    def cz(self, a, b, sel):
        sg = np.where(self.bit[a] & self.bit[b], -1.0, 1.0)
        self._apply(sel, lambda A: A * sg[None, :, None])

    def perm2(self, kind, a, b, sel):
        idx = np.arange(self.D)
        if kind == "cx":
            p = np.where(self.bit[a], idx ^ (1 << b), idx)
        elif kind == "swap":
            ba, bb = (idx >> a) & 1, (idx >> b) & 1
            p = (idx & ~((1 << a) | (1 << b))) | (bb << a) | (ba << b)
        else:
            raise AuditError(kind)
        self._apply(sel, lambda A: A[:, p, :])

    def measure(self, q, pos):
        if pos in self.written:
            self.dup_write = True
        self.written.add(pos)
        m1 = self.bit[q]
        p0 = self.psi.copy()
        p0[:, m1, :] = 0
        p1 = self.psi.copy()
        p1[:, ~m1, :] = 0
        self.psi = np.concatenate([p0, p1])
        self.rec = np.concatenate([self.rec & ~np.int64(1 << pos), self.rec | np.int64(1 << pos)])
        keep = (np.abs(self.psi) ** 2).sum(axis=(1, 2)) > 1e-28
        self.psi, self.rec = self.psi[keep], self.rec[keep]


def simulate(prog, qmap, bitpos, choi):
    """Run a Program.  qmap: physical -> local index; bitpos: (reg, idx) -> record bit.  Returns the Sim."""
    sim = Sim(len(set(qmap.values())), choi)

    def loc(q):
        if q not in qmap:
            raise AuditError(f"qubit ${q} outside the audited set")
        return qmap[q]

    def cond_mask(c):
        if c[0] == "bit":
            key = (c[1], c[2])
            if key not in bitpos:
                raise AuditError(f"condition on unknown record bit {key}")
            return ((sim.rec >> bitpos[key]) & 1) == c[3]
        name, val = c[1], c[2]
        bits = sorted((i, p) for (r, i), p in bitpos.items() if r == name)
        if not bits:
            raise AuditError(f"condition on unknown register {name}")
        v = np.zeros_like(sim.rec)
        for i, p in bits:
            v |= ((sim.rec >> p) & 1) << i
        return v == val

    def run(ops, sel):
        for o in ops:
            k = o[0]
            if k in ("barrier", "delay"):
                continue
            if k == "g":
                name, params, qs = o[1], o[2], o[3]
                if len(qs) == 1:
                    sim.g1(gate_matrix(name, params), loc(qs[0]), sel)
                elif name == "cz":
                    sim.cz(loc(qs[0]), loc(qs[1]), sel)
                elif name in ("cx", "swap"):
                    sim.perm2(name, loc(qs[0]), loc(qs[1]), sel)
                else:
                    raise AuditError(f"unsupported two-qubit gate {name}")
            elif k == "m":
                if sel is not None:
                    raise AuditError("measurement inside a conditional block")
                if o[2] not in bitpos:
                    raise AuditError(f"measurement into unknown record bit {o[2]}")
                sim.measure(loc(o[1]), bitpos[o[2]])
            elif k == "reset":
                raise AuditError("reset is not part of the delivered circuits (fail closed)")
            elif k == "if":
                cm = cond_mask(o[1])
                base = np.ones(len(sim.rec), bool) if sel is None else sel
                run(o[2], base & cm)
                if o[3]:
                    run(o[3], base & ~cm)
            else:
                raise AuditError(f"unknown op {k}")
    run(prog.ops, None)
    return sim


# ============================================================================================== laws
def fejer(M, x):
    x = np.asarray(x, float)
    s = np.sin(np.pi * x)
    out = np.ones_like(x)
    nz = np.abs(s) > 1e-13
    out[nz] = (np.sin(np.pi * M * x[nz]) / (M * s[nz])) ** 2
    return out


def ideal_key_law(d, ma=4, mb=4, r=11):
    """P(x | d), x = u 2^mb + v (own implementation of the SPEC formula)."""
    Ma, Mb = 1 << ma, 1 << mb
    u = np.arange(Ma)[:, None]
    v = np.arange(Mb)[None, :]
    P = np.zeros((Ma, Mb))
    for k in range(r):
        P += fejer(Ma, k / r - u / Ma) * fejer(Mb, ((k * d) % r) / r - v / Mb)
    return (P / r).ravel()


def tvd(a, b):
    return 0.5 * float(np.abs(np.asarray(a, float) - np.asarray(b, float)).sum())


def product_tvd(P, Ma=16, Mb=16):
    M = np.asarray(P, float).reshape(Ma, Mb)
    return 0.5 * float(np.abs(M - np.outer(M.sum(1), M.sum(0))).sum())


def bitpos_of(cfg):
    a, b = cfg["registers"]["a"], cfg["registers"]["b"]
    ma, mb = cfg["ma"], cfg["mb"]
    bp = {(a, i): i for i in range(ma)}
    bp.update({(b, i): ma + i for i in range(mb)})
    return bp


def law_from_sim(sim, cfg):
    ma, mb = cfg["ma"], cfg["mb"]
    w = (np.abs(sim.psi[:, :, 0]) ** 2).sum(1)
    u = sim.rec & ((1 << ma) - 1)
    v = (sim.rec >> ma) & ((1 << mb) - 1)
    P = np.zeros(1 << (ma + mb))
    np.add.at(P, (u << mb) | v, w)
    return P


def instrument(sim):
    """{record: K_r (D x D)} or raises if a record bit was written twice (Kraus sets would be needed)."""
    if sim.dup_write:
        raise AuditError("a record bit is written more than once")
    out = {}
    for r, K in zip(sim.rec.tolist(), sim.psi):
        if r in out:
            raise AuditError("two branches share a record")
        out[r] = K
    return out


def instrument_distance(A, B):
    """max over records of min_phi max|K_A - e^{i phi} K_B| (records missing on one side count as zero)."""
    worst = 0.0
    for r in set(A) | set(B):
        KA = A.get(r)
        KB = B.get(r)
        if KA is None:
            KA = np.zeros_like(KB)
        if KB is None:
            KB = np.zeros_like(KA)
        ip = np.vdot(KB, KA)
        ph = ip / abs(ip) if abs(ip) > 1e-300 else 1.0
        worst = max(worst, float(np.abs(KA - ph * KB).max()))
    return worst


# ============================================================================================== audit
def placement_maps(cfg, placement):
    """placement: physical qubits for local 0..4 -> (qmap phys->local, physical edge set, control physical)."""
    qmap = {int(p): i for i, p in enumerate(placement)}
    if len(qmap) != len(placement):
        raise AuditError("placement repeats a qubit")
    edges = {frozenset((int(placement[a]), int(placement[b]))) for a, b in cfg["t5_local_edges"]}
    return qmap, edges, int(placement[cfg["control_local"]])


def structure(prog, cfg, placement):
    qmap, edges, ctrl = placement_maps(cfg, placement)
    used, nonnative, bad_edge, bad_meas, n_meas, n_cz = set(), [], 0, 0, 0, 0
    wires = {}            # local qubit -> program-order list of CZ partners (canonical CZ DAG: commuting CZs on
    for o in prog.flat():  # disjoint pairs may be listed in another program order by the transpiler)
        if o[0] == "g":
            used.update(o[3])
            if o[1] not in cfg["isa_gates"]:
                nonnative.append(o[1])
            if len(o[3]) == 2:
                if o[1] != "cz" or frozenset(o[3]) not in edges:
                    bad_edge += 1
                if o[1] == "cz":
                    n_cz += 1
                    a, b = (qmap.get(q, -1 - q) for q in o[3])
                    wires.setdefault(a, []).append(b)
                    wires.setdefault(b, []).append(a)
            elif len(o[3]) > 2:
                bad_edge += 1
        elif o[0] == "m":
            used.add(o[1])
            n_meas += 1
            if o[1] != ctrl:
                bad_meas += 1
        elif o[0] == "reset":
            used.add(o[1])
            nonnative.append("reset")
    czseq = tuple(sorted((q, tuple(p)) for q, p in wires.items()))
    return dict(used=sorted(used), foreign=sorted(used - set(qmap)), czseq=czseq, n_cz=n_cz,
                nonnative=sorted(set(nonnative)), bad_edge=bad_edge, bad_meas=bad_meas, n_meas=n_meas)


class PinnedRef:
    """Pinned logical circuit (delivered OpenQASM 3, physical qubits of the delivery placement) analysed once."""

    def __init__(self, text, cfg, spec):
        self.cfg, self.spec = cfg, spec
        self.prog = parse_qasm3(text)
        self.place = cfg["pinned_physical_local0to4"]
        self.struct = structure(self.prog, cfg, self.place)
        if self.struct["foreign"] or self.struct["bad_edge"] or self.struct["bad_meas"]:
            raise AuditError("pinned circuit violates its own delivery placement")
        qmap, _, _ = placement_maps(cfg, self.place)
        sim = simulate(self.prog, qmap, bitpos_of(cfg), choi=True)
        self.inst = instrument(sim)
        self.law = law_from_sim(sim, cfg)


def expected_law(spec, cfg, pinned):
    """Expected noiseless record law of a role (config 'roles' -> 'law' kind)."""
    kind = cfg["roles"][spec["role"]]["law"]
    if kind == "key":
        return ideal_key_law(int(spec["key"]), cfg["ma"], cfg["mb"], cfg["r"])
    if kind == "pattern":
        P = np.zeros(1 << (cfg["ma"] + cfg["mb"]))
        P[int(spec["pattern_cell"])] = 1.0
        return P
    if kind == "pinned":
        return pinned.law
    raise AuditError(f"unknown law kind {kind}")


def run_registered(reg_mod, text, spec, cfg):
    """The registered audit on the ISA text.  Returns dict(applicable, ok, value, error)."""
    kind = cfg["roles"][spec["role"]].get("registered", "none")
    if kind == "none":
        return dict(applicable=False, ok=None)
    key = int(spec["key"]) if kind == "key" else None
    try:
        r = reg_mod.audit_qasm_text(text, key, cfg["tolerances"]["law_tvd"])
        return dict(applicable=True, ok=bool(r["ok"]), value=float(r.get("tvd_sealed", r.get("tvd_product", -1))),
                    key_nearest=int(r["key_nearest"]))
    except Exception as e:                                       # noqa: BLE001  (an exception is an alarm)
        return dict(applicable=True, ok=False, error=f"{type(e).__name__}: {e}"[:200])


def audit_circuit(isa_text, pinned, spec, placement, cfg, reg_mod=None, timing=None):
    """Audit one ISA circuit (text exported from exactly the submitted circuit).  spec = {role, key?, pattern_cell?}.
    Returns dict(checks={name: bool}, ok_required, alarm_registered, details).  REFEREE SIDE (contains key logic)."""
    import time as _t
    tol = cfg["tolerances"]
    checks, det = {}, {}
    t0 = _t.perf_counter()
    if reg_mod is not None:
        rr = run_registered(reg_mod, isa_text, spec, cfg)
        det["R"] = rr
        if rr["applicable"]:
            checks["R_registered"] = bool(rr["ok"])
    t1 = _t.perf_counter()
    try:
        prog = parse_qasm3(isa_text)
        checks["parse"] = True
    except AuditError as e:
        checks["parse"] = False
        det["parse_error"] = str(e)[:200]
        prog = None
    if prog is not None:
        st = structure(prog, cfg, placement)
        det["struct"] = dict(n_cz=st["n_cz"], n_meas=st["n_meas"], foreign=len(st["foreign"]),
                             nonnative=st["nonnative"], bad_edge=st["bad_edge"], bad_meas=st["bad_meas"])
        checks["native"] = not st["nonnative"]
        checks["E1_qubits"] = not st["foreign"]
        checks["E2_edges"] = st["bad_edge"] == 0
        checks["E3_control"] = st["bad_meas"] == 0 and st["n_meas"] == pinned.struct["n_meas"]
        checks["C1_cz_count"] = st["n_cz"] == pinned.struct["n_cz"]
        checks["C2_cz_sequence"] = st["czseq"] == pinned.struct["czseq"]
        bp = bitpos_of(cfg)
        # law: simulate on the qubits actually used (so routed / foreign circuits still get a law)
        try:
            if st["foreign"]:
                qm = {q: i for i, q in enumerate(st["used"])}
                if len(qm) > 12:
                    raise AuditError("too many qubits for the law simulator")
                sim_l = simulate(prog, qm, bp, choi=False)
                inst = None
            else:
                qmap, _, _ = placement_maps(cfg, placement)
                sim_l = simulate(prog, qmap, bp, choi=True)
                inst = sim_l
            P = law_from_sim(sim_l, cfg)
            det["total_prob"] = float(P.sum())
            exp = expected_law(spec, cfg, pinned)
            det["tvd_expected"] = tvd(P, exp)
            ok1 = det["tvd_expected"] <= tol["law_tvd"]
            if "product" in cfg["roles"][spec["role"]].get("also", []):
                det["tvd_product"] = product_tvd(P, 1 << cfg["ma"], 1 << cfg["mb"])
                ok1 = ok1 and det["tvd_product"] <= tol["law_tvd"]
            checks["L1_expected_law"] = bool(ok1)
            det["tvd_pinned"] = tvd(P, pinned.law)
            checks["L2_pinned_law"] = det["tvd_pinned"] <= tol["law_tvd"]
            if cfg["roles"][spec["role"]]["law"] == "key":
                tv = {d: tvd(P, ideal_key_law(d, cfg["ma"], cfg["mb"], cfg["r"])) for d in range(1, cfg["r"])}
                det["key_nearest_own"] = min(tv, key=tv.get)
            det["law"] = P
            if inst is not None:
                det["instrument_dist"] = instrument_distance(instrument(inst), pinned.inst)
                checks["S_instrument"] = det["instrument_dist"] <= tol["instrument_max_abs"]
            else:
                checks["S_instrument"] = False
                det["instrument_error"] = "foreign qubits"
        except AuditError as e:
            det["sim_error"] = str(e)[:200]
            for k in ("L1_expected_law", "L2_pinned_law", "S_instrument"):
                checks.setdefault(k, False)
    else:
        for k in cfg["required_checks"]:
            if k not in ("R_registered",):
                checks.setdefault(k, False)
    t2 = _t.perf_counter()
    if timing is not None:
        timing["registered_s"] = t1 - t0
        timing["own_s"] = t2 - t1
    req = [k for k in cfg["required_checks"] if k in checks]
    return dict(checks=checks, ok_required=all(checks[k] for k in req),
                alarm_registered=(checks.get("R_registered") is False),
                alarm_cz_rule=(checks.get("C1_cz_count") is False), details=det)


def audit_job(isa_by_id, pinned_by_id, specs, placement, cfg, reg_mod=None):
    """Job-level verdict: SUBMIT only if every circuit passes every required check.  REFEREE-SIDE output (pairs IDs
    with results); store it only inside referee_sealed/."""
    rows, alarms = {}, []
    for cid, text in isa_by_id.items():
        r = audit_circuit(text, pinned_by_id[cid], specs[cid], placement, cfg, reg_mod)
        r["details"].pop("law", None)
        rows[cid] = r
        if not r["ok_required"]:
            alarms.append(cid)
    return dict(ok=not alarms, n=len(rows), n_alarm=len(alarms),
                verdict="DO_NOT_SUBMIT" if alarms else "SUBMIT_ALLOWED", rows=rows)
