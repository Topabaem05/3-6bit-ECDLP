"""h1lib.py -- independent verifier library for criterion H1 re-check under campaign v4.1 (V-eval4 part H1).

Written by this verifier.  No producer module is imported here.  Contents:
  * sha256 helpers, JSON dump
  * own OpenQASM 3 subset parser (rz/sx/x/cz/measure/if) -> op tuples on LOCAL qubits
  * qiskit.qasm3.loads -> op tuples (second parse path)
  * own branch state-vector simulator (record-tracking) -> exact 256-cell law, cell = 16 u + v
  * deferred-measurement simulator on qiskit Statevector (record bits copied to ancillas) -> exact law (third path)
  * own block unitary (32 x 32) and qiskit Operator unitary (second unitary path)
  * own EC arithmetic on y^2 = x^3 + a x + b over F_p; ideal Shor laws (Fejer form and direct amplitude form)
Conventions: local qubits 0..4 = physical PHYS; basis index = sum_i bit_i 2^i (little endian, same as qiskit);
rz(t) = diag(e^{-it/2}, e^{it/2}); sx = (1/2)[[1+i, 1-i], [1-i, 1+i]]; record ca[0..3] -> u = sum ca[i] 2^i,
cb[0..3] -> v = sum cb[i] 2^i, cell x = 16 u + v.
"""
from __future__ import annotations

import cmath
import hashlib
import json
import math
import os
import re

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))      # research/r6_m4_redesign
OUT = os.path.join(HERE, "out")
LOGS = os.path.join(HERE, "logs")
REG_V41 = os.path.join(ROOT, "w13_campaign_v4_1", "campaign_v4_1.json")
REG_V4 = os.path.join(ROOT, "w11_campaign_v4", "campaign_v4.json")
REG_V4_SHA = "6763d569c79bbfc72678d102eec6465304a1d7f13d51843f3609706c6b241d1a"
N_LOCAL = 5


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def rp(rel):
    return os.path.join(ROOT, rel)


def loadj(path):
    with open(path) as fh:
        return json.load(fh)


def _clean(o):
    if isinstance(o, dict):
        return {str(k): _clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_clean(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, np.bool_):
        return bool(o)
    if isinstance(o, np.ndarray):
        return _clean(o.tolist())
    return o


def dumpj(obj, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as fh:
        json.dump(_clean(obj), fh, indent=1, ensure_ascii=False)
        fh.write("\n")


# ------------------------------------------------------------------------------------------------ parsing (own)
_RE_RZ = re.compile(r"^rz\(\s*([^)]*)\)\s+\$(\d+)\s*;$")
_RE_1Q = re.compile(r"^(sx|x)\s+\$(\d+)\s*;$")
_RE_CZ = re.compile(r"^cz\s+\$(\d+)\s*,\s*\$(\d+)\s*;$")
_RE_MEAS = re.compile(r"^measure\s+\$(\d+)\s*->\s*(ca|cb)\[(\d+)\]\s*;$")
_RE_IF = re.compile(r"^if\s*\(\s*(ca|cb)\[(\d+)\]\s*==\s*true\s*\)\s*\{$")
_RE_BIT = re.compile(r"^bit\[(\d+)\]\s+(ca|cb)\s*;$")


def _angle(s):
    s = s.strip()
    if not re.fullmatch(r"[-+0-9.eE]+", s):
        raise ValueError("non-literal angle " + s)
    return float(s)


def parse_qasm_own(text, phys):
    """Own line parser for the delivered QASM 3 subset.  Returns (ops, info).  Raises on anything unexpected."""
    p2l = {p: i for i, p in enumerate(phys)}
    ops, stack = [], []
    regs = {}
    header_ok = False
    used_phys = set()
    for raw in text.splitlines():
        line = raw.split("//", 1)[0].strip()
        if not line:
            continue
        if line == "OPENQASM 3.0;":
            header_ok = True
            continue
        if line == 'include "stdgates.inc";':
            continue
        m = _RE_BIT.match(line)
        if m:
            regs[m.group(2)] = int(m.group(1))
            continue
        tgt = stack[-1][2] if stack else ops
        m = _RE_IF.match(line)
        if m:
            body = []
            stack.append(("if", (m.group(1), int(m.group(2))), body))
            continue
        if line == "}":
            if not stack:
                raise ValueError("unbalanced }")
            op = stack.pop()
            (stack[-1][2] if stack else ops).append(op)
            continue

        def loc(pq):
            pq = int(pq)
            used_phys.add(pq)
            if pq not in p2l:
                raise ValueError(f"qubit ${pq} outside the placement")
            return p2l[pq]
        m = _RE_RZ.match(line)
        if m:
            tgt.append(("rz", loc(m.group(2)), _angle(m.group(1))))
            continue
        m = _RE_1Q.match(line)
        if m:
            tgt.append((m.group(1), loc(m.group(2))))
            continue
        m = _RE_CZ.match(line)
        if m:
            tgt.append(("cz", loc(m.group(1)), loc(m.group(2))))
            continue
        m = _RE_MEAS.match(line)
        if m:
            tgt.append(("measure", loc(m.group(1)), (m.group(2), int(m.group(3)))))
            continue
        raise ValueError("unparsed line: " + line)
    if stack:
        raise ValueError("unclosed if")
    if not header_ok:
        raise ValueError("no OPENQASM 3.0 header")
    return ops, dict(registers=regs, used_phys=sorted(used_phys))


def parse_qasm_qiskit(text, phys):
    """Second parse path: qiskit.qasm3.loads, then walk circuit.data (IfElseOp handled)."""
    import qiskit.qasm3 as Q3
    qc = Q3.loads(text)
    p2l = {p: i for i, p in enumerate(phys)}

    def qidx(circ, q):
        return circ.find_bit(q).index

    def cname(circ, c):
        regs = circ.find_bit(c).registers
        if len(regs) != 1:
            raise ValueError("clbit in %d registers" % len(regs))
        r, i = regs[0]
        return (r.name, int(i))

    def walk(circ, data, top):
        out = []
        for inst in data:
            op = inst.operation
            name = op.name
            qs = [qidx(top, q) if circ is top else qidx(top, q) for q in inst.qubits]
            lq = [p2l[q] for q in qs]
            if name == "rz":
                out.append(("rz", lq[0], float(op.params[0])))
            elif name in ("sx", "x"):
                out.append((name, lq[0]))
            elif name == "cz":
                out.append(("cz", lq[0], lq[1]))
            elif name == "measure":
                out.append(("measure", lq[0], cname(top, inst.clbits[0])))
            elif name == "if_else":
                cond = op.condition
                clbit, val = cond
                if val not in (1, True):
                    raise ValueError("condition value %r" % (val,))
                if len(op.blocks) > 1 and op.blocks[1] is not None and len(op.blocks[1].data):
                    raise ValueError("else branch present")
                body = op.blocks[0]
                # map body qubits/clbits to outer ones
                qmap = {bq: inst.qubits[k] for k, bq in enumerate(body.qubits)}
                inner = []
                for bi in body.data:
                    nm = bi.operation.name
                    lqq = [p2l[qidx(top, qmap[q])] for q in bi.qubits]
                    if nm == "rz":
                        inner.append(("rz", lqq[0], float(bi.operation.params[0])))
                    elif nm in ("sx", "x"):
                        inner.append((nm, lqq[0]))
                    elif nm == "cz":
                        inner.append(("cz", lqq[0], lqq[1]))
                    else:
                        raise ValueError("unexpected op in if body: " + nm)
                out.append(("if", cname(top, clbit), inner))
            elif name == "barrier":
                continue
            else:
                raise ValueError("unexpected op " + name)
        return out
    return walk(qc, qc.data, qc), dict(num_qubits=qc.num_qubits, num_clbits=qc.num_clbits)


def ops_equal(a, b, tol=0.0):
    if len(a) != len(b):
        return False
    for x, y in zip(a, b):
        if x[0] != y[0]:
            return False
        if x[0] == "rz":
            if x[1] != y[1] or abs(x[2] - y[2]) > tol:
                return False
        elif x[0] == "if":
            if x[1] != y[1] or not ops_equal(x[2], y[2], tol):
                return False
        elif x != y:
            return False
    return True


def flatten_count(ops, name):
    n = 0
    for o in ops:
        if o[0] == name:
            n += 1
        elif o[0] == "if":
            n += flatten_count(o[2], name)
    return n


# ------------------------------------------------------------------------------------------------ gates (own)
SX = 0.5 * np.array([[1 + 1j, 1 - 1j], [1 - 1j, 1 + 1j]], dtype=complex)
XM = np.array([[0, 1], [1, 0]], dtype=complex)


def rz_m(t):
    return np.array([[cmath.exp(-0.5j * t), 0], [0, cmath.exp(0.5j * t)]], dtype=complex)


_IDX = np.arange(1 << N_LOCAL)


def _bit(q):
    return (_IDX >> q) & 1


def apply_1q(S, q, M):
    """S: (B, 32) rows are states.  Apply 2x2 M on local qubit q."""
    B = S.shape[0]
    T = S.reshape(B, (1 << N_LOCAL) >> (q + 1), 2, 1 << q)
    T = np.einsum("ab,xibj->xiaj", M, T)
    return T.reshape(B, 1 << N_LOCAL)


def apply_cz(S, a, b):
    sgn = np.where((_bit(a) & _bit(b)) == 1, -1.0, 1.0)
    return S * sgn[None, :]


def apply_gate(S, o):
    if o[0] == "rz":
        return apply_1q(S, o[1], rz_m(o[2]))
    if o[0] == "sx":
        return apply_1q(S, o[1], SX)
    if o[0] == "x":
        return apply_1q(S, o[1], XM)
    if o[0] == "cz":
        return apply_cz(S, o[1], o[2])
    raise ValueError(o)


# ------------------------------------------------------------------------------------------------ simulator 1 (own)
def sim_branch(ops, init_index=0):
    """Exact branch simulation.  Each branch = (record dict as tuple of 8 bits with -1 unknown, state).  Returns the
    256-cell law (cell = 16 u + v) and the total probability."""
    order = [("ca", i) for i in range(4)] + [("cb", i) for i in range(4)]
    pos = {k: j for j, k in enumerate(order)}
    rec = np.full((1, 8), -1, dtype=np.int64)
    S = np.zeros((1, 1 << N_LOCAL), dtype=complex)
    S[0, init_index] = 1.0
    for o in ops:
        if o[0] == "measure":
            q, key = o[1], o[2]
            j = pos[key]
            b = _bit(q)
            S0 = S * (b == 0)[None, :]
            S1 = S * (b == 1)[None, :]
            r0, r1 = rec.copy(), rec.copy()
            r0[:, j] = 0
            r1[:, j] = 1
            S = np.concatenate([S0, S1])
            rec = np.concatenate([r0, r1])
            keep = (np.abs(S) ** 2).sum(1) > 1e-30
            S, rec = S[keep], rec[keep]
        elif o[0] == "if":
            j = pos[o[1]]
            if (rec[:, j] < 0).any():
                raise ValueError("condition on an unmeasured bit")
            sel = rec[:, j] == 1
            if sel.any():
                T = S[sel]
                for oo in o[2]:
                    T = apply_gate(T, oo)
                S = S.copy()
                S[sel] = T
        else:
            S = apply_gate(S, o)
    if (rec < 0).any():
        raise ValueError("record incomplete")
    pr = (np.abs(S) ** 2).sum(1)
    law = np.zeros(256)
    u = (rec[:, :4] * (1 << np.arange(4))).sum(1)
    v = (rec[:, 4:] * (1 << np.arange(4))).sum(1)
    np.add.at(law, 16 * u + v, pr)
    return law, float(pr.sum())


# ------------------------------------------------------------------------------------------------ simulator 2 (qiskit SV)
def sim_deferred_qiskit(ops):
    """Deferred-measurement simulation on qiskit Statevector: 5 local qubits + 8 record ancillas.
    measure q -> bit k  ==>  cx(q, anc_k);  if (bit k) {g}  ==>  controlled-g with control anc_k.
    Returns the 256-cell law from the ancilla marginal."""
    from qiskit import QuantumCircuit
    from qiskit.quantum_info import Statevector
    order = [("ca", i) for i in range(4)] + [("cb", i) for i in range(4)]
    anc = {k: N_LOCAL + j for j, k in enumerate(order)}
    qc = QuantumCircuit(N_LOCAL + 8)
    for o in ops:
        if o[0] == "rz":
            qc.rz(o[2], o[1])
        elif o[0] == "sx":
            qc.sx(o[1])
        elif o[0] == "x":
            qc.x(o[1])
        elif o[0] == "cz":
            qc.cz(o[1], o[2])
        elif o[0] == "measure":
            qc.cx(o[1], anc[o[2]])
        elif o[0] == "if":
            c = anc[o[1]]
            for g in o[2]:
                if g[0] == "x":
                    qc.cx(c, g[1])
                elif g[0] == "rz":
                    qc.crz(g[2], c, g[1])
                elif g[0] == "sx":
                    qc.csx(c, g[1])
                elif g[0] == "cz":
                    qc.ccz(c, g[1], g[2])
                else:
                    raise ValueError(g)
        else:
            raise ValueError(o)
    sv = Statevector.from_label("0" * (N_LOCAL + 8))
    sv = sv.evolve(qc)
    p = sv.probabilities(qargs=[anc[k] for k in order])   # index = sum_j bit_j 2^j over 'order'
    law = np.zeros(256)
    for idx in range(256):
        u = idx & 15
        v = (idx >> 4) & 15
        law[16 * u + v] += p[idx]
    return law


# ------------------------------------------------------------------------------------------------ unitaries
def unitary_own(ops):
    S = np.eye(1 << N_LOCAL, dtype=complex)      # rows = input basis states
    for o in ops:
        S = apply_gate(S, o)
    return S.T                                    # column j = U|j>


def unitary_qiskit(ops):
    from qiskit import QuantumCircuit
    from qiskit.quantum_info import Operator
    qc = QuantumCircuit(N_LOCAL)
    for o in ops:
        if o[0] == "rz":
            qc.rz(o[2], o[1])
        elif o[0] == "sx":
            qc.sx(o[1])
        elif o[0] == "x":
            qc.x(o[1])
        elif o[0] == "cz":
            qc.cz(o[1], o[2])
        else:
            raise ValueError(o)
    return Operator(qc).data


# ------------------------------------------------------------------------------------------------ stage slicing
def is_H(seq, c):
    return (len(seq) == 3 and seq[0][0] == "rz" and seq[0][1] == c and abs(seq[0][2] - math.pi / 2) < 1e-12
            and seq[1] == ("sx", c) and seq[2][0] == "rz" and seq[2][1] == c and abs(seq[2][2] - math.pi / 2) < 1e-12)


def slice_stages(ops, control=1):
    """Split into 8 stages using the template H . block . [if-phase corrections] . H . measure . if-reset.
    Returns list of dict(reg, idx, block, corrections, problems)."""
    stages, cur = [], []
    i = 0
    while i < len(ops):
        o = ops[i]
        if o[0] == "measure":
            nxt = ops[i + 1] if i + 1 < len(ops) else None
            probs = []
            if o[1] != control:
                probs.append("measure not on control")
            if not (nxt and nxt[0] == "if" and nxt[1] == o[2] and nxt[2] == [("x", control)]):
                probs.append("no conditional reset after measure")
            body = cur
            if not is_H(body[:3], control):
                probs.append("stage does not start with H on control")
            if not is_H(body[-3:], control):
                probs.append("stage does not end with H on control")
            mid = body[3:-3]
            corr = []
            while mid and mid[-1][0] == "if":
                corr.insert(0, mid.pop())
            for c in corr:
                if not (c[1][0] == o[2][0] and c[1][1] < o[2][1] and len(c[2]) == 1 and c[2][0][0] == "rz"
                        and c[2][0][1] == control):
                    probs.append("bad phase correction")
            want = [(o[2][0], t, -math.pi / 2 ** (o[2][1] - t)) for t in range(o[2][1])]
            got = [(c[1][0], c[1][1], c[2][0][2]) for c in corr]
            if len(want) != len(got) or any(w[0] != g[0] or w[1] != g[1] or abs(w[2] - g[2]) > 1e-12
                                             for w, g in zip(want, got)):
                probs.append("phase corrections differ from the semiclassical QFT set")
            if any(x[0] in ("if", "measure") for x in mid):
                probs.append("control flow inside block")
            stages.append(dict(reg=o[2][0], idx=o[2][1], block=mid, corrections=got, problems=probs))
            cur = []
            i += 2
            continue
        cur.append(o)
        i += 1
    if cur:
        stages.append(dict(reg=None, idx=None, block=cur, corrections=[], problems=["trailing ops"]))
    return stages


# ------------------------------------------------------------------------------------------------ EC (own)
def ec_points(p, a, b):
    pts = [None] + sorted((x, y) for x in range(p) for y in range(p) if (y * y - x ** 3 - a * x - b) % p == 0)
    return pts


def ec_add(p, a, P, R):
    if P is None:
        return R
    if R is None:
        return P
    (x1, y1), (x2, y2) = P, R
    if x1 == x2 and (y1 + y2) % p == 0:
        return None
    if P == R:
        lam = (3 * x1 * x1 + a) * pow(2 * y1, p - 2, p) % p
    else:
        lam = (y2 - y1) * pow((x2 - x1) % p, p - 2, p) % p
    x3 = (lam * lam - x1 - x2) % p
    return (x3, (lam * (x1 - x3) - y1) % p)


def ec_mul(p, a, k, P):
    R = None
    for _ in range(k):
        R = ec_add(p, a, R, P)
    return R


# ------------------------------------------------------------------------------------------------ ideal laws
def fejer(N, x):
    x = np.asarray(x, dtype=float)
    out = np.ones_like(x)
    fr = x - np.round(x)
    nz = np.abs(fr) > 1e-15
    out[nz] = (np.sin(math.pi * N * fr[nz]) / (N * np.sin(math.pi * fr[nz]))) ** 2
    return out


def ideal_law_fejer(d, r=11, M=16):
    u = np.arange(M)
    P = np.zeros((M, M))
    for k in range(r):
        P += np.outer(fejer(M, k / r - u / M), fejer(M, (k * d % r) / r - u / M))
    P /= r
    return P.reshape(-1)          # index 16 u + v


def ideal_law_direct(d, r=11, M=16):
    """sum_z |(1/M^2) sum_{a,b: a + b d = z mod r} exp(-2 pi i (a u + b v)/M)|^2 (direct amplitudes)."""
    a = np.arange(M)
    P = np.zeros((M, M))
    for z in range(r):
        A = np.zeros((M, M), dtype=complex)
        for aa in range(M):
            for bb in range(M):
                if (aa + bb * d) % r == z:
                    A += np.outer(np.exp(-2j * math.pi * aa * a / M), np.exp(-2j * math.pi * bb * a / M))
        P += np.abs(A / M ** 2) ** 2
    return P.reshape(-1)


def kf_law(phi_a, phi_b, M=16):
    u = np.arange(M)
    return np.outer(fejer(M, phi_a - u / M), fejer(M, phi_b - u / M)).reshape(-1)


def tvd(p, q):
    return 0.5 * float(np.abs(np.asarray(p) - np.asarray(q)).sum())


def point_mass(cell):
    z = np.zeros(256)
    z[cell] = 1.0
    return z
