"""h1lib.py -- V-eval3 part H1 (independent verifier) shared code.

Written from SPEC.md sections 2, 3, 6, 8 and SPEC_v4.md only.  No producer code is imported here.
  * own EC arithmetic over E(F_7): y^2 = x^3 + 2x + 6, G = (1,3), r = 11
  * own OpenQASM 3 loader (qiskit.qasm3.loads + own walker over QuantumCircuit.data)
  * own ideal law (Fejer formula, SPEC preamble)
  * own noiseless branch state-vector simulator for the dynamic circuit
  * own 32x32 unitary builder (row-tensor application, little endian: basis bit q = local qubit q)
  * own branch density-matrix simulator implementing the SPEC section 6 noise semantics (closed-form channels)
  * MI / TVD helpers
"""
import math
import os

import numpy as np

P_FIELD, A_COEF, B_COEF = 7, 2, 6
G0 = (1, 3)
R_ORDER = 11
PHYS = [2, 3, 4, 16, 23]          # T5 physical qubits -> local 0..4
CTRL = 1                          # local control
EDGES = {(0, 1), (1, 2), (1, 3), (3, 4)}
MA = MB = 4
ROOT = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
W8 = os.path.join(ROOT, "w8_hdirect")
W11 = os.path.join(ROOT, "w11_campaign_v4")
HERE = os.path.dirname(os.path.abspath(__file__))


# ------------------------------------------------------------------ elliptic curve (verifier side)
def curve_points():
    pts = sorted((x, y) for x in range(P_FIELD) for y in range(P_FIELD)
                 if (y * y - x ** 3 - A_COEF * x - B_COEF) % P_FIELD == 0)
    return [None] + pts


POINTS = curve_points()
LABEL = {pt: i for i, pt in enumerate(POINTS)}


def ec_add(P1, P2):
    if P1 is None:
        return P2
    if P2 is None:
        return P1
    (x1, y1), (x2, y2) = P1, P2
    p = P_FIELD
    if x1 == x2 and (y1 + y2) % p == 0:
        return None
    if P1 == P2:
        lam = (3 * x1 * x1 + A_COEF) * pow(2 * y1 % p, p - 2, p) % p
    else:
        lam = (y2 - y1) * pow((x2 - x1) % p, p - 2, p) % p
    x3 = (lam * lam - x1 - x2) % p
    return (x3, (lam * (x1 - x3) - y1) % p)


def ec_mul(k, Pt):
    out = None
    for _ in range(k % R_ORDER):
        out = ec_add(out, Pt)
    return out


def translation(C):
    """label l -> label(P_l + C), l = 0..10"""
    return [LABEL[ec_add(POINTS[l], C)] for l in range(11)]


def a_domain(s, G=G0):
    """reachable register labels before a-stage s (SPEC section 8): {[j 2^(MA-s)]G : j < 2^s}"""
    return sorted({LABEL[ec_mul(j * 2 ** (MA - s), G)] for j in range(2 ** s)})


def stage_constants(G, Q):
    a = [ec_mul(2 ** (MA - 1 - s), G) for s in range(MA)]
    b = [ec_mul(2 ** (MB - 1 - s), Q) for s in range(MB)]
    return a, b


# ------------------------------------------------------------------ QASM 3 loader
def load_qasm3(path):
    """returns (ops, info).  ops in the r1lib tuple format with LOCAL qubits; info has gate counts and qubit use."""
    from qiskit import qasm3
    with open(path) as fh:
        txt = fh.read()
    qc = qasm3.loads(txt)
    p2l = {p: i for i, p in enumerate(PHYS)}
    info = dict(phys_used=set(), gates={}, cregs=[(c.name, c.size) for c in qc.cregs], bad=[])

    def qidx(circ, q):
        return circ.find_bit(q).index

    def clref(circ, cb):
        regs = circ.find_bit(cb).registers
        if len(regs) != 1:
            info["bad"].append("clbit in %d registers" % len(regs))
        reg, i = regs[0]
        return (reg.name, i)

    def walk(circ, qmap):
        out = []
        for ins in circ.data:
            op = ins.operation
            name = op.name
            info["gates"][name] = info["gates"].get(name, 0) + 1
            qs = [qmap[qidx(circ, q)] for q in ins.qubits]
            for q in qs:
                info["phys_used"].add(q)
            loc = [p2l.get(q, None) for q in qs]
            if any(l is None for l in loc):
                info["bad"].append("qubit outside T5: %s" % qs)
                continue
            if name == "rz":
                out.append(("rz", loc[0], float(op.params[0])))
            elif name in ("sx", "x"):
                out.append((name, loc[0]))
            elif name == "cz":
                out.append(("cz", loc[0], loc[1]))
            elif name == "measure":
                out.append(("measure", loc[0], clref(circ, ins.clbits[0])))
            elif name == "if_else":
                cond = op.condition
                if not (hasattr(cond[0], "_register") or True):
                    pass
                cbit, val = cond
                if not (val is True or val == 1):
                    info["bad"].append("condition value %r" % (val,))
                try:
                    ref = clref(circ, cbit)
                except Exception:  # register condition
                    info["bad"].append("register condition")
                    continue
                true_body, false_body = op.params[0], op.params[1]
                if false_body is not None and len(false_body.data) > 0:
                    info["bad"].append("else branch present")
                sub_map = {bi: qs[bi] for bi in range(len(ins.qubits))}
                body = walk(true_body, sub_map)
                out.append(("if", ref, body))
            elif name == "barrier":
                info["bad"].append("barrier")
            else:
                info["bad"].append("gate " + name)
        return out

    top_map = {i: i for i in range(qc.num_qubits)}
    ops = walk(qc, top_map)
    comments = [l for l in txt.splitlines() if l.strip().startswith("//")]
    body = [l for l in txt.splitlines() if not l.strip().startswith("//")]
    info["comments"] = comments
    info["body_lines"] = body
    info["text"] = txt
    return ops, info


def bitpos(ref):
    reg, i = ref
    return i if reg == "ca" else 4 + i


# ------------------------------------------------------------------ ideal law
def fejer(M, x):
    s = math.sin(math.pi * x)
    if abs(s) < 1e-13:
        return 1.0
    return (math.sin(math.pi * M * x) / (M * s)) ** 2


def ideal_law(d, ma=MA, mb=MB):
    Ma, Mb = 2 ** ma, 2 ** mb
    Pm = np.zeros((Ma, Mb))
    for u in range(Ma):
        for v in range(Mb):
            Pm[u, v] = sum(fejer(Ma, k / R_ORDER - u / Ma) * fejer(Mb, (k * d) / R_ORDER - v / Mb)
                           for k in range(R_ORDER)) / R_ORDER
    return Pm


def law_from_probs256(p256):
    Pm = np.zeros((16, 16))
    for rec in range(256):
        Pm[rec & 15, rec >> 4] += p256[rec]
    return Pm


def tvd(P1, P2):
    return 0.5 * float(np.abs(np.asarray(P1) - np.asarray(P2)).sum())


def mutual_info(Pm):
    Pm = np.asarray(Pm, float)
    Pm = Pm / Pm.sum()
    pa = Pm.sum(1)
    pb = Pm.sum(0)
    prod = np.outer(pa, pb)
    m = Pm > 0
    return float((Pm[m] * np.log(Pm[m] / prod[m])).sum())


def product_dev(Pm):
    Pm = np.asarray(Pm, float)
    prod = np.outer(Pm.sum(1), Pm.sum(0))
    return float(np.abs(Pm - prod).max()), tvd(Pm, prod)


# ------------------------------------------------------------------ gates
SQ2 = 1 / math.sqrt(2)
SX = 0.5 * np.array([[1 + 1j, 1 - 1j], [1 - 1j, 1 + 1j]])
XM = np.array([[0, 1], [1, 0]], dtype=complex)


def gate2x2(op):
    if op[0] == "rz":
        t = op[2]
        return np.array([[np.exp(-0.5j * t), 0], [0, np.exp(0.5j * t)]])
    if op[0] == "sx":
        return SX
    if op[0] == "x":
        return XM
    raise ValueError(op)


def _apply_1q_rows(M, g, q):
    """M: (32, k) matrix; apply g on qubit q to the row index."""
    k = M.shape[1]
    T = M.reshape((2,) * 5 + (k,))
    ax = 4 - q
    T = np.tensordot(g, T, axes=([1], [ax]))
    T = np.moveaxis(T, 0, ax)
    return T.reshape(32, k)


IDX = np.arange(32)


def _cz_sign(a, b):
    return np.where(((IDX >> a) & 1) & ((IDX >> b) & 1), -1.0, 1.0)


def block_unitary(ops):
    """own builder: U = product of gates applied to the rows of the identity."""
    U = np.eye(32, dtype=complex)
    for op in ops:
        if op[0] == "cz":
            U = _cz_sign(op[1], op[2])[:, None] * U
        elif op[0] in ("rz", "sx", "x"):
            U = _apply_1q_rows(U, gate2x2(op), op[1])
        else:
            raise ValueError(op)
    return U


# ------------------------------------------------------------------ noiseless dynamic-circuit simulator
def sim_noiseless(ops):
    """exact branch simulation; returns probs over the 256 records (bit i = ca[i], bit 4+i = cb[i]).
    Branch states are the columns of a (32, n_branches) matrix (unnormalised; |column|^2 = branch probability)."""
    S = np.zeros((32, 1), dtype=complex)
    S[0, 0] = 1.0
    rec = np.zeros(1, dtype=np.int64)
    mbits = set()

    def apply_gate(M, op):
        if op[0] == "cz":
            return _cz_sign(op[1], op[2])[:, None] * M
        return _apply_1q_rows(M, gate2x2(op), op[1])

    for op in ops:
        k = op[0]
        if k in ("rz", "sx", "x", "cz"):
            S = apply_gate(S, op)
        elif k == "measure":
            q, b = op[1], bitpos(op[2])
            if b in mbits:
                raise ValueError("bit measured twice")
            mbits.add(b)
            m1 = ((IDX >> q) & 1).astype(bool)
            S0 = S.copy()
            S0[m1, :] = 0
            S1 = S.copy()
            S1[~m1, :] = 0
            S = np.concatenate([S0, S1], axis=1)
            rec = np.concatenate([rec, rec | (1 << b)])
        elif k == "if":
            b = bitpos(op[1])
            if b not in mbits:
                raise ValueError("condition on unmeasured bit")
            m = ((rec >> b) & 1).astype(bool)
            if m.any():
                sub = S[:, m]
                for o in op[2]:
                    sub = apply_gate(sub, o)
                S[:, m] = sub
        else:
            raise ValueError(op)
    p = np.zeros(256)
    np.add.at(p, rec, np.real((S.conj() * S).sum(0)))
    return p


# ------------------------------------------------------------------ noise settings (SPEC section 6 / 8; ASSUMPTIONS)
BASE = dict(e1=2.5e-4, e2=2.0e-3, ero=1.5e-2, T1=265e-6, T2=136e-6, t1q=32e-9, t2q=68e-9, tm=0.6e-6, tff=0.6e-6)


def setting(name):
    s = dict(BASE)
    if name == "K-median":
        pass
    elif name == "K-layered":
        s["e2"] = 3.35e-3
    elif name == "K-good":
        s.update(e2=1.0e-3, e1=2.0e-4, ero=1.0e-2, T1=300e-6, T2=200e-6)
    elif name == "K-slow":
        s.update(tm=1.6e-6, tff=2.0e-6)
    elif name == "K-mcm3":
        s["ero"] = 3e-2
    elif name == "K-mcm5":
        s["ero"] = 5e-2
    elif name.startswith("K-median-x"):
        f = float(name.split("x")[-1])
        s.update(e1=s["e1"] * f, e2=s["e2"] * f, ero=s["ero"] * f, T1=s["T1"] / f, T2=s["T2"] / f)
    elif name == "noiseless":
        s.update(e1=0.0, e2=0.0, ero=0.0, T1=None, T2=None)
    else:
        raise ValueError(name)
    return s


SETTINGS9 = ["K-median", "K-layered", "K-good", "K-slow", "K-mcm3", "K-mcm5",
             "K-median-x1.5", "K-median-x2", "K-median-x2.5"]


# ------------------------------------------------------------------ own branch density-matrix simulator
class DM:
    """Branch density matrices rho[b] (32x32) with records rec[b].  Noise semantics of SPEC section 6
    (additive model): sx/x -> U, 1Q depolarizing p1 = 1.5 e1, relaxation t1q; rz virtual; cz -> idle relaxation
    of both qubits up to the common start, CZ, 2Q depolarizing p2 = 1.25 e2, relaxation t2q on both;
    measure -> projective, record flipped with prob e_ro (state kept), duration t_meas; conditional on a fresh bit
    waits until bit time + t_ff (idle relaxation), old-bit conditionals have no latency; untaken branches idle for
    the body duration.  Channels are applied in closed form (partial traces / element updates), not as
    superoperators."""

    def __init__(self, s):
        self.s = s
        self.rho = np.zeros((1, 32, 32), dtype=complex)
        self.rho[0, 0, 0] = 1.0
        self.rec = np.zeros(1, dtype=np.int64)
        self.t = [0.0] * 5
        self.bt = {}
        self.relax_on = s["T1"] is not None
        self.p1 = 1.5 * s["e1"]
        self.p2 = 1.25 * s["e2"]

    # --- channels
    def _view(self, q):
        H, L = 2 ** (4 - q), 2 ** q
        return self.rho.reshape(-1, H, 2, L, H, 2, L)

    def relax(self, q, dt, mask=None):
        if not self.relax_on or dt <= 1e-18:
            return
        g = 1.0 - math.exp(-dt / self.s["T1"])
        c = math.exp(-dt / self.s["T2"])
        V = self._view(q)
        if mask is None:
            sel = slice(None)
        else:
            sel = mask
        V00 = V[sel, :, 0, :, :, 0, :]
        V11 = V[sel, :, 1, :, :, 1, :]
        V[sel, :, 0, :, :, 0, :] = V00 + g * V11
        V[sel, :, 1, :, :, 1, :] = (1.0 - g) * V11
        V[sel, :, 0, :, :, 1, :] *= c
        V[sel, :, 1, :, :, 0, :] *= c

    def dep1(self, q, p, mask=None):
        if p <= 0:
            return
        V = self._view(q)
        sel = slice(None) if mask is None else mask
        tr = V[sel, :, 0, :, :, 0, :] + V[sel, :, 1, :, :, 1, :]
        V[sel] *= (1.0 - 4.0 * p / 3.0)
        V[sel, :, 0, :, :, 0, :] += (2.0 * p / 3.0) * tr
        V[sel, :, 1, :, :, 1, :] += (2.0 * p / 3.0) * tr

    def dep2(self, a, b, p):
        if p <= 0:
            return
        B = self.rho.shape[0]
        T = self.rho.reshape((B,) + (2,) * 10)
        ra, rb = 1 + 4 - a, 1 + 4 - b
        ca, cb = 6 + 4 - a, 6 + 4 - b
        # partial trace over a, b (keep dims): sum_{i,j} T[.., a=i, b=j, .., a'=i, b'=j]
        tr = 0
        for i in (0, 1):
            for j in (0, 1):
                idx = [slice(None)] * 11
                idx[ra], idx[ca], idx[rb], idx[cb] = i, i, j, j
                tr = tr + T[tuple(idx)]
        T *= (1.0 - 16.0 * p / 15.0)
        for i in (0, 1):
            for j in (0, 1):
                idx = [slice(None)] * 11
                idx[ra], idx[ca], idx[rb], idx[cb] = i, i, j, j
                T[tuple(idx)] += (4.0 * p / 15.0) * tr

    def unitary1(self, g, q, mask=None):
        B = self.rho.shape[0]
        sel = slice(None) if mask is None else mask
        R = self.rho[sel]
        n = R.shape[0]
        # rows
        X = R.transpose(1, 0, 2).reshape(32, n * 32)
        X = _apply_1q_rows(X, g, q).reshape(32, n, 32).transpose(1, 0, 2)
        # columns: rho g^dagger
        Y = X.transpose(2, 0, 1).reshape(32, n * 32)
        Y = _apply_1q_rows(Y, g.conj(), q).reshape(32, n, 32).transpose(1, 2, 0)
        self.rho[sel] = Y

    def czu(self, a, b):
        s = _cz_sign(a, b)
        self.rho *= s[None, :, None] * s[None, None, :]

    # --- ops
    def gate1(self, op, mask=None, advance=True):
        q = op[1]
        self.unitary1(gate2x2(op), q, mask)
        if op[0] != "rz":
            self.dep1(q, self.p1, mask)
            self.relax(q, self.s["t1q"], mask)
            if advance:
                self.t[q] += self.s["t1q"]

    def cz(self, a, b):
        t0 = max(self.t[a], self.t[b])
        self.relax(a, t0 - self.t[a])
        self.relax(b, t0 - self.t[b])
        self.czu(a, b)
        self.dep2(a, b, self.p2)
        self.relax(a, self.s["t2q"])
        self.relax(b, self.s["t2q"])
        self.t[a] = self.t[b] = t0 + self.s["t2q"]

    def measure(self, q, bit):
        m1 = ((IDX >> q) & 1).astype(bool)
        R0 = self.rho.copy()
        R0[:, m1, :] = 0
        R0[:, :, m1] = 0
        R1 = self.rho.copy()
        R1[:, ~m1, :] = 0
        R1[:, :, ~m1] = 0
        e = self.s["ero"]
        self.rho = np.concatenate([(1 - e) * R0 + e * R1, e * R0 + (1 - e) * R1], axis=0)
        self.rec = np.concatenate([self.rec, self.rec | (1 << bit)])
        self.t[q] += self.s["tm"]
        self.bt[bit] = self.t[q]

    def cond(self, bit, body):
        qs = {o[1] for o in body}
        assert len(qs) == 1
        q = qs.pop()
        bt = self.bt[bit]
        fresh = abs(bt - self.t[q]) < 1e-15
        t0 = max(self.t[q], bt + self.s["tff"]) if fresh else self.t[q]
        self.relax(q, t0 - self.t[q])
        m = ((self.rec >> bit) & 1).astype(bool)
        dur = sum(self.s["t1q"] for o in body if o[0] != "rz")
        if m.any():
            for o in body:
                self.gate1(o, mask=m, advance=False)
        if (~m).any() and dur > 0:
            self.relax(q, dur, mask=~m)
        self.t[q] = t0 + dur

    def run(self, ops):
        for op in ops:
            k = op[0]
            if k == "cz":
                self.cz(op[1], op[2])
            elif k in ("rz", "sx", "x"):
                self.gate1(op)
            elif k == "measure":
                self.measure(op[1], bitpos(op[2]))
            elif k == "if":
                self.cond(bitpos(op[1]), op[2])
            else:
                raise ValueError(op)
        return self

    def probs256(self):
        tr = np.real(np.einsum("bii->b", self.rho))
        p = np.zeros(256)
        np.add.at(p, self.rec, tr)
        return p


def schedule_times(ops, s):
    """ASAP times (same semantics as DM, no state): returns (measure times list, end time)."""
    t = [0.0] * 5
    bt = {}
    mt = []
    for op in ops:
        k = op[0]
        if k == "cz":
            t0 = max(t[op[1]], t[op[2]])
            t[op[1]] = t[op[2]] = t0 + s["t2q"]
        elif k in ("sx", "x"):
            t[op[1]] += s["t1q"]
        elif k == "rz":
            pass
        elif k == "measure":
            t[op[1]] += s["tm"]
            bt[bitpos(op[2])] = t[op[1]]
            mt.append(t[op[1]])
        elif k == "if":
            q = op[2][0][1]
            b = bitpos(op[1])
            fresh = abs(bt[b] - t[q]) < 1e-15
            t0 = max(t[q], bt[b] + s["tff"]) if fresh else t[q]
            t[q] = t0 + sum(s["t1q"] for o in op[2] if o[0] != "rz")
    return mt, max(t)
