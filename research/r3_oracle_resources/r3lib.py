#!/usr/bin/env python3
"""r3lib.py - Track R3 shared library (self-contained; does not import anything from original/).

Contents
  * Affine elliptic-curve arithmetic over F_p (point at infinity = None).
  * Prime-order curve search, lexicographic ("lookup") labelling O->0, points -> 1..r-1.
  * Translation permutations pi_C(label(P)) = label(P + C) on 2^n labels with completion of unused labels.
  * Transformation-based reversible synthesis (Miller-Maslov-Dueck 2003), uni- and bidirectional,
    with optional control-line reduction.  Output: list of MCT gates (control_mask, target).
  * Exact classical verification of gate lists, construction of the CONTROLLED oracle as a qiskit circuit,
    lowering to {cz, rz, sx, x}, and exact unitary verification of the lowered circuit (qiskit-aer).
"""
from __future__ import annotations

import math
import random
from functools import lru_cache

import numpy as np

# ----------------------------------------------------------------------------- EC arithmetic

def is_on_curve(P, a, b, p):
    if P is None:
        return True
    x, y = P
    return (y * y - (x * x * x + a * x + b)) % p == 0


def ec_add(P, Q, a, p):
    if P is None:
        return Q
    if Q is None:
        return P
    x1, y1 = P
    x2, y2 = Q
    if x1 == x2 and (y1 + y2) % p == 0:
        return None
    if P == Q:
        lam = (3 * x1 * x1 + a) * pow(2 * y1, -1, p) % p
    else:
        lam = (y2 - y1) * pow(x2 - x1, -1, p) % p
    x3 = (lam * lam - x1 - x2) % p
    y3 = (lam * (x1 - x3) - y1) % p
    return (x3, y3)


def ec_mul(k, P, a, p):
    R = None
    Q = P
    while k > 0:
        if k & 1:
            R = ec_add(R, Q, a, p)
        Q = ec_add(Q, Q, a, p)
        k >>= 1
    return R


def curve_points(a, b, p):
    """All affine points, sorted lexicographically by (x, y)."""
    sq = {}
    for y in range(p):
        sq.setdefault(y * y % p, []).append(y)
    pts = []
    for x in range(p):
        rhs = (x * x * x + a * x + b) % p
        for y in sq.get(rhs, []):
            pts.append((x, y))
    pts.sort()
    return pts


def is_prime(n):
    if n < 2:
        return False
    for q in range(2, int(n ** 0.5) + 1):
        if n % q == 0:
            return False
    return True


def find_prime_order_curve(p, r, must_contain=None, a_range=None):
    """Smallest (a, b) (lexicographic) with 4a^3+27b^2 != 0, #E(F_p) = r (r prime) and optional point on curve."""
    assert is_prime(r)
    for a in (a_range if a_range is not None else range(p)):
        for b in range(p):
            if (4 * a ** 3 + 27 * b ** 2) % p == 0:
                continue
            if must_contain is not None and not is_on_curve(must_contain, a, b, p):
                continue
            if len(curve_points(a, b, p)) + 1 == r:
                return a, b
    return None


class Curve:
    """Prime-order curve with lexicographic lookup labelling: label(O)=0, i-th point (sorted) -> i+1."""

    def __init__(self, p, a, b, G=None, d=None, name=None):
        self.p, self.a, self.b = p, a, b
        self.pts = curve_points(a, b, p)
        self.r = len(self.pts) + 1
        assert is_prime(self.r), f"#E={self.r} not prime"
        self.n = math.ceil(math.log2(self.r))
        self.G = G if G is not None else self.pts[0]
        assert is_on_curve(self.G, a, b, p)
        assert ec_mul(self.r, self.G, a, p) is None
        self.d = d
        self.Q = ec_mul(d, self.G, a, p) if d is not None else None
        self.name = name or f"E(F_{p}): y^2=x^3+{a}x+{b}"
        self.label = {None: 0}
        for i, P in enumerate(self.pts):
            self.label[P] = i + 1
        self.point_of = {v: k for k, v in self.label.items()}

    def mul(self, k, P):
        return ec_mul(k, P, self.a, self.p)

    def add(self, P, Q):
        return ec_add(P, Q, self.a, self.p)

    def translation_table(self, C, completion="identity", rng=None):
        """pi_C on {0..2^n-1}: pi(label(P)) = label(P+C) for valid labels; completion for labels >= r."""
        N = 1 << self.n
        f = np.arange(N, dtype=np.int64)
        for P, l in self.label.items():
            f[l] = self.label[self.add(P, C)]
        if completion == "identity":
            pass
        elif completion == "random":
            rng = rng or random.Random(0)
            tail = list(range(self.r, N))
            rng.shuffle(tail)
            f[self.r:] = tail
        else:
            raise ValueError(completion)
        assert sorted(f.tolist()) == list(range(N))
        return f

    def dl_add_table(self, c, completion="identity"):
        """Hypothetical discrete-log labelling label(kG)=k: '+[c]G' is x -> x+c mod r on {0..r-1}."""
        N = 1 << self.n
        f = np.arange(N, dtype=np.int64)
        for x in range(self.r):
            f[x] = (x + c) % self.r
        return f


# ----------------------------------------------------------------------------- MMD synthesis

def _popcount(x):
    return bin(int(x)).count("1")


def _apply_gate_values(vals, cmask, t):
    """Apply MCT gate (controls cmask, target bit t) to an array of values."""
    fire = (vals & cmask) == cmask
    return np.where(fire, vals ^ (1 << t), vals)


def _transform_seq(src, dst, n, reduce_controls):
    """MCT gates (cmask, t) mapping value src -> dst while leaving every value < dst unchanged (src >= dst)."""
    gates = []
    cur = int(src)
    # step 1: set bits that dst has and cur lacks
    for t in range(n):
        bit = 1 << t
        if (dst & bit) and not (cur & bit):
            ones = cur  # bit t is 0 in cur
            S = _choose_controls(ones, dst, reduce_controls)
            gates.append((S, t))
            cur ^= bit
    # step 2: clear bits that cur has and dst lacks
    for t in range(n):
        bit = 1 << t
        if (cur & bit) and not (dst & bit):
            if reduce_controls:
                S = _choose_controls(cur & ~bit, dst, True)
            else:
                S = dst  # standard MMD: controls = ones(dst)
            gates.append((S, t))
            cur ^= bit
    assert cur == dst
    return gates


def _choose_controls(ones, dst, reduce_controls):
    """Control set S subset of `ones`.  Safe iff int(S) >= dst (then no value < dst contains S)."""
    if not reduce_controls:
        return ones
    S = 0
    bits = [1 << t for t in range(ones.bit_length()) if ones >> t & 1]
    for bt in sorted(bits, reverse=True):
        if S >= dst:
            break
        S |= bt
    assert S >= dst and (S & ~ones) == 0
    return S


def mmd_synthesize(f, n, bidirectional=True, reduce_controls=False):
    """Transformation-based synthesis.  Returns gate list in circuit order (first applied first)."""
    f = np.array(f, dtype=np.int64).copy()
    N = 1 << n
    out_gates = []  # applied to output side, in creation order
    in_gates = []   # applied to input side (f <- f o h), in creation order
    for i in range(N):
        if f[i] == i:
            continue
        j = int(f[i])
        k = int(np.nonzero(f == i)[0][0])
        use_out = (not bidirectional) or (_popcount(i ^ j) <= _popcount(i ^ k))
        if use_out:
            for (S, t) in _transform_seq(j, i, n, reduce_controls):
                f = _apply_gate_values(f, S, t)
                out_gates.append((S, t))
        else:
            seq = _transform_seq(k, i, n, reduce_controls)  # maps k -> i
            # need h with h(i) = k:  h = g1 o g2 o ... o gm  (gm applied first)
            idx = np.arange(N, dtype=np.int64)
            hv = idx
            for (S, t) in reversed(seq):
                hv = _apply_gate_values(hv, S, t)
            f = f[hv]
            # record input-side gates in the order they act on the input: gm first ... g1 last
            in_gates.append(list(reversed(seq)))
        assert f[i] == i
    assert np.array_equal(f, np.arange(N))
    # identity = Gout o f o H  =>  f = Gout^-1 o H^-1.
    # H = h_1 o h_2 o ... (h_last applied first to x);  H^-1 = h_1^-1 ... applied order: h_1^-1 first? -> derive:
    # H(x) = h_1(h_2(...h_L(x))), so H^-1(y) = h_L^-1(...h_1^-1(y)): apply h_1^-1 first, ..., h_L^-1 last.
    circuit = []
    for h in in_gates:
        # h as an ordered list acts on input in that order; h^-1 is the reversed list
        circuit.extend(reversed(h))
    # Gout = g_K o ... o g_1 (g_1 applied first to f-values); Gout^-1 applies g_K first ... g_1 last.
    circuit.extend(reversed(out_gates))
    return circuit


def simulate_gates(gates, n):
    vals = np.arange(1 << n, dtype=np.int64)
    for (S, t) in gates:
        vals = _apply_gate_values(vals, S, t)
    return vals


def verify_gates(gates, f, n):
    return bool(np.array_equal(simulate_gates(gates, n), np.asarray(f)))


# ----------------------------------------------------------------------------- cost model & qiskit lowering

BASIS = ["cz", "rz", "sx", "x"]


def twoq_depth(qc):
    return qc.depth(lambda ins: ins.operation.num_qubits == 2)


@lru_cache(maxsize=None)
def mcx_cost(k, n_idle):
    """CZ count of one k-control MCX after qiskit transpile (opt 3, all-to-all, qubits_initially_zero=False),
    with n_idle extra wires in an unknown state (usable only as DIRTY auxiliaries)."""
    if k == 0:
        return 0
    from qiskit import QuantumCircuit, transpile
    from qiskit.circuit.library import MCXGate
    w = k + 1 + n_idle
    qc = QuantumCircuit(w)
    qc.append(MCXGate(k), list(range(k + 1)))
    tq = transpile(qc, basis_gates=BASIS, optimization_level=3, seed_transpiler=1, qubits_initially_zero=False)
    return int(tq.count_ops().get("cz", 0))


def proxy_cost(gates, n, spare=0, controlled=True):
    """Sum of per-gate CZ costs on an (n + 1 + spare)-wire controlled oracle (no cross-gate optimisation).
    All idle wires (data, control, spare) are dirty."""
    tot = 0
    w = n + (1 if controlled else 0) + spare
    for (S, t) in gates:
        k = _popcount(S) + (1 if controlled else 0)
        tot += mcx_cost(k, w - k - 1)
    return tot


def controlled_oracle_circuit(gates, n, spare=0):
    """Qubits 0..n-1 = label bits (bit t <-> qubit t), qubit n = control, qubits n+1.. = spare (dirty)."""
    from qiskit import QuantumCircuit
    from qiskit.circuit.library import MCXGate
    w = n + 1 + spare
    qc = QuantumCircuit(w)
    ctrl = n
    for (S, t) in gates:
        controls = [q for q in range(n) if S >> q & 1] + [ctrl]
        qc.append(MCXGate(len(controls)), controls + [t])
    return qc


def lower(qc, coupling_map=None, seeds=(1,), initial_layout=None):
    """Transpile to {cz,rz,sx,x}, opt level 3; best (fewest CZ, then 2Q depth) over seeds."""
    from qiskit import transpile
    best = None
    for s in seeds:
        # qubits_initially_zero=False: the oracle must be exact on ARBITRARY inputs (superpositions after stage 1),
        # so the synthesis may not treat not-yet-touched wires as clean |0> ancillas.
        tq = transpile(qc, basis_gates=BASIS, coupling_map=coupling_map, optimization_level=3,
                       seed_transpiler=s, initial_layout=initial_layout, qubits_initially_zero=False)
        key = (tq.count_ops().get("cz", 0), twoq_depth(tq))
        if best is None or key < best[0]:
            best = (key, tq, s)
    (cz, d2), tq, s = best
    return {"cz": int(cz), "depth2q": int(d2), "seed": s, "circuit": tq}


# ----------------------------------------------------------------------------- exact verification of lowered circuits

def _compact_active(tq):
    """Return (circuit on active qubits only, list of original physical indices)."""
    from qiskit import QuantumCircuit
    active = sorted({tq.find_bit(q).index for ins in tq.data for q in ins.qubits})
    pos = {p: i for i, p in enumerate(active)}
    qc = QuantumCircuit(len(active))
    for ins in tq.data:
        qc.append(ins.operation, [pos[tq.find_bit(q).index] for q in ins.qubits])
    return qc, active


def verify_lowered(tq, f_ctrl, w_virtual, max_full=12, n_samples=64, rng_seed=7, clean_mask=0):
    """Check the lowered circuit implements U|x> = e^{i phi}|f_ctrl(x)> on the w_virtual virtual qubits.

    f_ctrl: permutation table over 2^w_virtual (virtual-qubit little-endian indexing).
    Uses tq.layout (initial + final layout).  Ancilla physical qubits start in |0> and must end in |0>.
    If the active physical register is small, checks ALL basis inputs + a uniform superposition (phase check);
    otherwise a random subset.  Returns dict(ok, mode, n_inputs, max_err).
    """
    from qiskit_aer import AerSimulator
    from qiskit import QuantumCircuit
    sim = AerSimulator(method="statevector")
    qc_act, active = _compact_active(tq)
    pos = {p: i for i, p in enumerate(active)}
    N = 1 << w_virtual
    lay = tq.layout
    if lay is None:
        init = list(range(w_virtual))
        fin = list(range(w_virtual))
    else:
        vq = lay.input_qubit_mapping  # virtual Qubit -> index in original circuit
        init_map = lay.initial_layout.get_virtual_bits()  # virtual Qubit -> physical
        init = [None] * w_virtual
        for v, idx in vq.items():
            if idx < w_virtual:
                init[idx] = init_map[v]
        fin = lay.final_index_layout(filter_ancillas=True)[:w_virtual]
    # virtual qubits that were never touched may be absent from active set; add them as idle
    for p in set(init) | set(fin):
        if p not in pos:
            pos[p] = len(pos)
            active.append(p)
            qc_new = QuantumCircuit(len(active))
            qc_new.compose(qc_act, qubits=list(range(qc_act.num_qubits)), inplace=True)
            qc_act = qc_new
    A = len(active)
    if A > 22:
        return {"ok": None, "mode": f"skipped (active={A})"}
    full = A <= max_full
    rng = random.Random(rng_seed)
    allowed = [x for x in range(N) if (x & clean_mask) == 0]  # clean ancillas start in |0>
    xs = allowed if full else rng.sample(allowed, min(n_samples, len(allowed)))

    def phys_index(x, mapping):
        idx = 0
        for v in range(w_virtual):
            if x >> v & 1:
                idx |= 1 << pos[mapping[v]]
        return idx

    circs = []
    for x in xs:
        c = QuantumCircuit(A)
        for v in range(w_virtual):
            if x >> v & 1:
                c.x(pos[init[v]])
        c.compose(qc_act, inplace=True)
        c.save_statevector()
        circs.append(c)
    # random-phase superposition over the allowed inputs (detects relative phases between basis states)
    nrng = np.random.default_rng(rng_seed)
    psi_in = np.zeros(1 << A, dtype=complex)
    psi_out = np.zeros(1 << A, dtype=complex)
    amps = np.exp(2j * np.pi * nrng.random(len(allowed))) / math.sqrt(len(allowed))
    for a_x, x in zip(amps, allowed):
        psi_in[phys_index(x, init)] = a_x
        psi_out[phys_index(int(f_ctrl[x]), fin)] += a_x
    c = QuantumCircuit(A)
    c.initialize(psi_in, list(range(A)))
    c.compose(qc_act, inplace=True)
    c.save_statevector()
    circs.append(c)
    res = sim.run(circs, shots=1).result()
    max_err = 0.0
    phases = []
    for i, x in enumerate(xs):
        sv = np.asarray(res.get_statevector(i))
        tgt = phys_index(int(f_ctrl[x]), fin)
        amp = sv[tgt]
        max_err = max(max_err, 1 - abs(amp) ** 2)
        phases.append(amp)
    sv = np.asarray(res.get_statevector(len(xs)))
    fid = abs(np.vdot(psi_out, sv)) ** 2
    ok = max_err < 1e-6 and fid > 1 - 1e-6  # float round-off over >1e3 resynthesised blocks reaches ~1e-9
    return {"ok": bool(ok), "mode": ("exhaustive" if full else f"sampled({len(xs)})") + ("" if not clean_mask else " (clean-ancilla inputs only)"),
            "n_inputs": len(xs),
            "max_basis_err": float(max_err), "superposition_fidelity": float(fid), "active_qubits": A}


def controlled_table(f, n, spare=0):
    """Permutation table of the controlled oracle on w=n+1+spare virtual qubits (ctrl = qubit n)."""
    w = n + 1 + spare
    N = 1 << w
    tab = np.arange(N, dtype=np.int64)
    mask = (1 << n) - 1
    for x in range(N):
        if x >> n & 1:
            tab[x] = (x & ~mask) | int(f[x & mask])
    return tab


# ----------------------------------------------------------------------------- coupling maps

def heavy_hex(distance=5):
    from qiskit.transpiler import CouplingMap
    return CouplingMap.from_heavy_hex(distance)


def kingston_T5():
    """The 5-qubit T-subgraph used by the package QASM, relabelled $2->0, $3->1, $4->2, $16->3, $23->4."""
    from qiskit.transpiler import CouplingMap
    return CouplingMap([[0, 1], [1, 0], [1, 2], [2, 1], [1, 3], [3, 1], [3, 4], [4, 3]])
