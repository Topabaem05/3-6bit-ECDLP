"""nativelib (W1b): native templates on 5 local qubits, exact verification against SPEC section 2.

Native ops: ('rz', q, theta) ('sx', q) ('x', q) ('cz', a, b), little-endian local qubits (r1lib convention).
Every template below is checked exactly (32x32 unitary) by selftest(); cost = number of cz ops.
"""
import math, sys, functools
import numpy as np

sys.path.insert(0, "/Users/topamini/code/양자연구/research/r1_qasm_audit")
import r1lib as R1  # noqa: E402

sys.path.insert(0, "/Users/topamini/code/양자연구/research/r6_m4_redesign/w1b_conj/src")
import models as MD  # noqa: E402

PI = math.pi


def H(q):
    return [("rz", q, PI / 2), ("sx", q), ("rz", q, PI / 2)]


def CXn(c, t):
    """CX on an edge (1 CZ)."""
    return H(t) + [("cz", c, t)] + H(t)


def path_between(layout, u, v):
    from collections import deque
    A = MD.adj(layout); prev = {u: None}; dq = deque([u])
    while dq:
        x = dq.popleft()
        for y in sorted(A[x]):
            if y not in prev:
                prev[y] = x; dq.append(y)
    p = [v]
    while p[-1] != u:
        p.append(prev[p[-1]])
    return p[::-1]


LRCX = {1: [(0, 1)],
        2: [(0, 1), (1, 2), (0, 1), (1, 2)],
        3: [(0, 1), (1, 2), (2, 3), (1, 2), (0, 1), (1, 2), (2, 3), (1, 2)],
        4: [(0, 1), (1, 2), (2, 3), (3, 4), (2, 3), (1, 2), (0, 1), (1, 2), (2, 3), (3, 4), (2, 3), (1, 2)]}


def CX_any(layout, c, t):
    """CX(c->t) for any pair: long-range with dirty intermediates (4(L-1) CZ)."""
    p = path_between(layout, c, t)
    ops = []
    for (i, j) in LRCX[len(p) - 1]:
        ops += CXn(p[i], p[j])
    return ops


def SWAPn(a, b):
    return CXn(a, b) + CXn(b, a) + CXn(a, b)


@functools.lru_cache(None)
def _ccz_line_template():
    """8-CZ CCZ on the line 0-1-2 with NO net qubit permutation: CNOT+phase (phase-polynomial) circuit.
    The CNOT sequence is the exact minimum (BFS) over CNOT+phase circuits on the line that visit all 7 parities and
    return to the identity map (8; 7 only if a final wire permutation is allowed; 6 on a triangle)."""
    from collections import deque
    n = 3; edges = [(0, 1), (1, 2)]
    start = (1, 2, 4); full = 127
    vis = lambda st: functools.reduce(lambda v, r: v | (1 << (r - 1)), st, 0)
    s0 = (start, vis(start)); prev = {s0: None}; dq = deque([s0]); goal = None
    moves = edges + [(b, a) for a, b in edges]
    while dq:
        st, v = dq.popleft()
        if v == full and st == start:
            goal = (st, v); break
        for c, t in moves:
            r = list(st); r[t] ^= r[c]; r = tuple(r); s2 = (r, v | vis(r))
            if s2 not in prev:
                prev[s2] = ((st, v), (c, t)); dq.append(s2)
    seq = []; s2 = goal
    while prev[s2] is not None:
        p, m = prev[s2]; seq.append(m); s2 = p
    seq = seq[::-1]
    # phase polynomial of x0 x1 x2: (1/4)[x0+x1+x2 - x0^x1 - x1^x2 - x0^x2 + x0^x1^x2], times pi
    sign = {p: (1 if bin(p).count("1") % 2 == 1 else -1) for p in range(1, 8)}
    done = set(); ops = []; st = list(start)
    def phase_here():
        for w in range(3):
            p = st[w]
            if p not in done:
                done.add(p); ops.append(("rz", w, sign[p] * PI / 4))
    phase_here()
    for (c, t) in seq:
        ops.extend(CXn(c, t)); st[t] ^= st[c]; phase_here()
    assert len(done) == 7 and st == [1, 2, 4]
    return tuple(ops)


@functools.lru_cache(None)
def _ccx_mid_template():
    """8-CZ CCX(0,2 -> 1) on the line 0-1-2 (no net permutation) = H_1 CCZ H_1."""
    return tuple(H(1) + list(_ccz_line_template()) + H(1))


@functools.lru_cache(None)
def _rccx_mid_template():
    """qiskit RCCX(0,2 -> 1) (relative-phase Toffoli, 3 CZ), target in the middle."""
    from qiskit import QuantumCircuit, transpile
    qc = QuantumCircuit(3); qc.rccx(0, 2, 1)
    from qiskit.transpiler import CouplingMap
    line = CouplingMap([[0, 1], [1, 0], [1, 2], [2, 1]])
    tq = transpile(qc, basis_gates=["cz", "rz", "sx", "x"], coupling_map=line, optimization_level=1, initial_layout=[0, 1, 2],
                   qubits_initially_zero=False)
    return tuple(qiskit_to_ops(tq))


def qiskit_to_ops(tq):
    ops = []
    for ins in tq.data:
        n = ins.operation.name; qs = [tq.find_bit(q).index for q in ins.qubits]
        if n == "rz":
            ops.append(("rz", qs[0], float(ins.operation.params[0])))
        elif n in ("sx", "x"):
            ops.append((n, qs[0]))
        elif n == "cz":
            ops.append(("cz", qs[0], qs[1]))
        elif n in ("barrier", "delay"):
            continue
        else:
            raise ValueError(n)
    return ops


def relabel(ops, mp):
    out = []
    for o in ops:
        if o[0] == "cz":
            out.append(("cz", mp[o[1]], mp[o[2]]))
        elif o[0] == "rz":
            out.append(("rz", mp[o[1]], o[2]))
        else:
            out.append((o[0], mp[o[1]]))
    return out


def inverse_ops(ops):
    out = []
    for o in reversed(ops):
        if o[0] == "rz":
            out.append(("rz", o[1], -o[2]))
        elif o[0] == "sx":  # sx^dag = rz(pi) sx rz(pi) up to global phase -> use sxdg = rz(-pi/2)... keep exact: sx^3 = sx^dag
            out += [("rz", o[1], PI), ("sx", o[1]), ("rz", o[1], PI)]  # sx^dag up to global phase
        else:
            out.append(o)
    return out


def CCX_path(a, m, b, t):
    """CCX on a path a-m-b (m middle), target t in {a,m,b}; controls are the other two. 8 CZ."""
    base = relabel(list(_ccx_mid_template()), {0: a, 1: m, 2: b})  # CCX(a,b -> m)
    if t == m:
        return base
    # CCX(x,m -> t) with t an end: = H_t H_m CCX(a,b->m) H_m H_t   (CCZ symmetry)
    return H(t) + H(m) + base + H(m) + H(t)


def RCCX_path(a, m, b):
    return relabel(list(_rccx_mid_template()), {0: a, 1: m, 2: b})


def CCX_template(layout, ctrls, t):
    """exact CCX(ctrls -> t) on physical qubits, best template of models.ccx_options."""
    trip = [ctrls[0], ctrls[1], t]
    cost, desc = MD.ccx_options(layout, trip)[0]
    kind = desc[0]
    A = MD.adj(layout)
    if kind == "path":
        for m in trip:
            o = [x for x in trip if x != m]
            if all(x in A[m] for x in o):
                ops = CCX_path(o[0], m, o[1], t)
                break
    elif kind == "hub":
        h = desc[1]
        a, b = ctrls
        # CCX(a,b->t) = CX(h->t) RCCX^dag(a,b->h) CX(h->t) RCCX(a,b->h)   (time order: RCCX first)
        r = RCCX_path(a, h, b)
        ops = r + CXn(h, t) + inverse_ops(r) + CXn(h, t)
    elif kind == "hubbridge":
        h, nb, tp = desc[1], desc[2], desc[3]
        r = RCCX_path(nb[0], h, nb[1])
        core = r + CX_any(layout, h, tp) + inverse_ops(r) + CX_any(layout, h, tp)  # = CCX(nb0, nb1 -> tp)
        if t == tp:
            ops = core
        else:  # target is one of nb: CCX(nb_other, tp -> t) = H_t H_tp CCX(nb0,nb1->tp) H_tp H_t
            ops = H(t) + H(tp) + core + H(tp) + H(t)
    elif kind == "swap":
        swaps = desc[1]
        pos = {q: q for q in range(5)}  # logical(original position) -> current physical
        pre = []
        for (a, b) in swaps:
            pre += SWAPn(a, b)
            for k, v in pos.items():
                if v == a:
                    pos[k] = b
                elif v == b:
                    pos[k] = a
        tr = [pos[x] for x in trip]
        inner = CCX_template(layout, (tr[0], tr[1]), tr[2])
        post = []
        for (a, b) in reversed(swaps):
            post += SWAPn(a, b)
        ops = pre + inner + post
    else:
        raise ValueError(kind)
    assert sum(1 for o in ops if o[0] == "cz") == cost, (desc, sum(1 for o in ops if o[0] == "cz"), cost)
    return ops


# ------------------------------------------------------------------ permutation / unitary checks
def unitary(ops):
    return R1.unitary_of(ops, 5)


def perm_unitary_check(U, perm32, care_mask=None):
    """U must equal e^{i phi} * P (P|x> = |perm32[x]>) on every column; returns (max_abs_dev, phi)."""
    P = np.zeros((32, 32), dtype=complex)
    for x in range(32):
        P[perm32[x], x] = 1
    # global phase from the largest overlap
    ph = np.vdot(P.ravel(), U.ravel()) / 32
    phi = np.angle(ph)
    dev = np.max(np.abs(U - np.exp(1j * phi) * P))
    return float(dev), float(phi)


def classical_perm_of_gate(kind, qubits):
    """32-entry permutation of a reversible gate on local qubits."""
    perm = list(range(32))
    for x in range(32):
        if kind == "CX":
            c, t = qubits
            perm[x] = x ^ (((x >> c) & 1) << t)
        elif kind == "CCX":
            a, b, t = qubits
            perm[x] = x ^ ((((x >> a) & 1) & ((x >> b) & 1)) << t)
        elif kind == "SWAP":
            a, b = qubits
            ba, bb = (x >> a) & 1, (x >> b) & 1
            y = x & ~((1 << a) | (1 << b))
            perm[x] = y | (ba << b) | (bb << a)
    return perm


def selftest():
    res = {}
    for lay in ("T5", "path5"):
        E = MD.LAYOUTS[lay]["edges"]
        for (a, b) in E:
            for (c, t) in ((a, b), (b, a)):
                U = unitary(CXn(c, t)); dev, _ = perm_unitary_check(U, classical_perm_of_gate("CX", (c, t)))
                assert dev < 1e-9
        for c in range(5):
            for t in range(5):
                if c != t:
                    ops = CX_any(lay, c, t)
                    dev, _ = perm_unitary_check(unitary(ops), classical_perm_of_gate("CX", (c, t)))
                    assert dev < 1e-9, (lay, c, t, dev)
                    res[f"{lay} CX({c},{t})"] = sum(1 for o in ops if o[0] == "cz")
        import itertools
        for trip in itertools.combinations(range(5), 3):
            for t in trip:
                ctrls = tuple(x for x in trip if x != t)
                ops = CCX_template(lay, ctrls, t)
                dev, _ = perm_unitary_check(unitary(ops), classical_perm_of_gate("CCX", (ctrls[0], ctrls[1], t)))
                assert dev < 1e-9, (lay, trip, t, dev)
                res[f"{lay} CCX({ctrls[0]},{ctrls[1]}->{t})"] = sum(1 for o in ops if o[0] == "cz")
    return res


if __name__ == "__main__":
    import json
    r = selftest()
    print(json.dumps(r, indent=0))
    print("selftest OK", len(r))
