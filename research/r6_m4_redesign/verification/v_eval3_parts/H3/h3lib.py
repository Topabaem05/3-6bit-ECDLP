"""h3lib.py -- V-eval3 part H3 (end-to-end performance of campaign v4), own library.

Written for this verification.  It does NOT import dmsim, r1lib, w8lib, w11sim, rule_s_v3 or analyst (those are
imported only by the separate comparison scripts e2_*).  Contents:

  * parse_qasm_text(text)      own regex parser of the delivered OpenQASM 3 subset -> op list on T5 local qubits
  * walk_qasm3(text)           second path: qiskit.qasm3.loads + own instruction walker (same op list expected)
  * schedule(ops, prm)         own ASAP schedule following the SPEC section 6 semantics
  * BranchRho                  own exact branch density-matrix simulator (block-index formulation)
  * law256(ops, prm)           exact 256-record law (record bits ca[i] -> i, cb[i] -> 4+i), cell x = 16u + v
  * fejer_law(d)               own SPEC ideal law P(u, v | d)
  * RuleS3                     own implementation of rule S v3 (THEOREM.md 0, 0.0, 0.1; THEOREM_v4.md 1; prereg v3)
  * protocol helpers           order guard, canary, KAT verdict (campaign_v4.json text)

Noise model (ASSUMPTIONS, SPEC section 6): rz virtual / error-free; sx, x: U, then 1Q depolarizing with Pauli
probability 1.5 e1, then T1/T2 relaxation for t1q; cz: idle relaxation of both qubits to max(time), CZ, 2Q depolarizing
with Pauli probability 1.25 e2, relaxation t2q on both; measure: collapse to the true outcome, the RECORDED bit is
flipped with probability e_ro, the measured qubit is busy for t_meas without relaxation; if on a bit measured immediately
before on the same qubit: idle relaxation until bit_time + t_ff, then the body acts in the branches whose RECORDED bit is 1
(gate noise as above), the other branches relax for the body duration; if on an older bit: no latency.
"""
from __future__ import annotations

import math
import re

import numpy as np

R = 11
MA = MB = 4
NCELL = 256

# ----------------------------------------------------------------------------------------- noise settings (SPEC 6/8)
BASE = {
    "K-median": dict(e2=2.0e-3, e1=2.5e-4, e_ro=1.5e-2, T1=265e-6, T2=136e-6, t2q=68e-9, t1q=32e-9,
                     t_meas=0.6e-6, t_ff=0.6e-6),
}
BASE["K-layered"] = dict(BASE["K-median"], e2=3.35e-3)
BASE["K-good"] = dict(e2=1.0e-3, e1=2.0e-4, e_ro=1.0e-2, T1=300e-6, T2=200e-6, t2q=68e-9, t1q=32e-9,
                      t_meas=0.6e-6, t_ff=0.6e-6)
BASE["K-slow"] = dict(BASE["K-median"], t_meas=1.6e-6, t_ff=2.0e-6)
BASE["K-mcm3"] = dict(BASE["K-median"], e_ro=3e-2)
BASE["K-mcm5"] = dict(BASE["K-median"], e_ro=5e-2)


def setting(name):
    """'K-median-xF': e1, e2, e_ro multiplied by F (e_ro capped at 0.5), T1 and T2 divided by F (W5 definition)."""
    if name in BASE:
        return dict(BASE[name])
    m = re.fullmatch(r"(K-[a-z0-9]+)-x([0-9.]+)", name)
    if not m:
        raise KeyError(name)
    s = dict(BASE[m.group(1)])
    f = float(m.group(2))
    s.update(e1=s["e1"] * f, e2=s["e2"] * f, e_ro=min(0.5, s["e_ro"] * f), T1=s["T1"] / f, T2=s["T2"] / f)
    return s


SCENARIOS = ["K-median", "K-layered", "K-median-x1.5", "K-good", "K-slow", "K-mcm3", "K-mcm5", "K-median-x2",
             "K-median-x2.5"]

# ----------------------------------------------------------------------------------------- QASM -> ops
T5_PHYS = [2, 3, 4, 16, 23]           # local 0..4; control $3 -> local 1 (hub)
PHYS2LOC = {p: i for i, p in enumerate(T5_PHYS)}
T5_EDGES = {(0, 1), (1, 2), (1, 3), (3, 4)}


def _recbit(reg, i):
    if reg == "ca":
        return int(i)
    if reg == "cb":
        return 4 + int(i)
    raise ValueError(reg)


_num = re.compile(r"^[0-9eE+\-*/. ()pi]+$")


def _angle(s):
    s = s.strip()
    if not _num.match(s):
        raise ValueError("unexpected angle " + s)
    return float(eval(s, {"__builtins__": {}}, {"pi": math.pi}))   # only digits, pi and + - * / ( ) reach eval


def parse_qasm_text(text):
    """Own parser of the delivered subset.  ops: ('rz', q, th) ('sx', q) ('x', q) ('cz', a, b) ('meas', q, bit)
    ('if', bit, [gate ops])."""
    lines = [ln.split("//")[0].strip() for ln in text.splitlines()]
    lines = [ln for ln in lines if ln]
    ops, stack = [], None
    re_rz = re.compile(r"^rz\((.+)\)\s+\$(\d+);$")
    re_1 = re.compile(r"^(sx|x)\s+\$(\d+);$")
    re_cz = re.compile(r"^cz\s+\$(\d+),\s*\$(\d+);$")
    re_m = re.compile(r"^measure\s+\$(\d+)\s*->\s*(ca|cb)\[(\d)\];$")
    re_if = re.compile(r"^if\s*\(\s*(ca|cb)\[(\d)\]\s*(==\s*true)?\s*\)\s*\{$")
    for ln in lines:
        if ln.startswith("OPENQASM") or ln.startswith("include") or ln.startswith("bit["):
            continue
        m = re_if.match(ln)
        if m:
            assert stack is None
            stack = (_recbit(m.group(1), m.group(2)), [])
            continue
        if ln == "}":
            ops.append(("if", stack[0], stack[1]))
            stack = None
            continue
        tgt = ops if stack is None else stack[1]
        m = re_rz.match(ln)
        if m:
            tgt.append(("rz", PHYS2LOC[int(m.group(2))], _angle(m.group(1))))
            continue
        m = re_1.match(ln)
        if m:
            tgt.append((m.group(1), PHYS2LOC[int(m.group(2))]))
            continue
        m = re_cz.match(ln)
        if m:
            assert stack is None
            tgt.append(("cz", PHYS2LOC[int(m.group(1))], PHYS2LOC[int(m.group(2))]))
            continue
        m = re_m.match(ln)
        if m:
            assert stack is None
            tgt.append(("meas", PHYS2LOC[int(m.group(1))], _recbit(m.group(2), m.group(3))))
            continue
        raise ValueError("unparsed line: " + ln)
    assert stack is None
    return ops


def walk_qasm3(text):
    """Second path: qiskit.qasm3.loads, then walk the QuantumCircuit data with own code."""
    import qiskit.qasm3 as q3
    qc = q3.loads(text)
    # physical qubit $n is qubit index n in the loaded circuit
    def loc(qb):
        return PHYS2LOC[qc.find_bit(qb).index]

    def rb(clbit):
        reg, idx = qc.find_bit(clbit).registers[0]
        return _recbit(reg.name, idx)

    def gate(ci):
        n = ci.operation.name
        if n == "rz":
            return ("rz", loc(ci.qubits[0]), float(ci.operation.params[0]))
        if n in ("sx", "x"):
            return (n, loc(ci.qubits[0]))
        if n == "cz":
            return ("cz", loc(ci.qubits[0]), loc(ci.qubits[1]))
        raise ValueError(n)

    ops = []
    for ci in qc.data:
        n = ci.operation.name
        if n == "measure":
            ops.append(("meas", loc(ci.qubits[0]), rb(ci.clbits[0])))
        elif n == "if_else":
            cond = ci.operation.condition
            bit, val = cond
            assert val in (True, 1)
            body = ci.operation.blocks[0]
            assert len(ci.operation.blocks) == 1 or ci.operation.blocks[1] is None
            inner = []
            for cj in body.data:
                # map body qubits to outer qubits
                qmap = {bq: oq for bq, oq in zip(body.qubits, ci.qubits)}
                nm = cj.operation.name
                q = PHYS2LOC[qc.find_bit(qmap[cj.qubits[0]]).index]
                if nm == "rz":
                    inner.append(("rz", q, float(cj.operation.params[0])))
                elif nm in ("sx", "x"):
                    inner.append((nm, q))
                else:
                    raise ValueError(nm)
            ops.append(("if", rb(bit), inner))
        else:
            ops.append(gate(ci))
    return ops


def ops_equal(a, b, tol=1e-12):
    if len(a) != len(b):
        return False
    for x, y in zip(a, b):
        if x[0] != y[0]:
            return False
        if x[0] == "if":
            if x[1] != y[1] or not ops_equal(x[2], y[2], tol):
                return False
        elif x[0] == "rz":
            if x[1] != y[1] or abs(x[2] - y[2]) > tol:
                return False
        elif tuple(x) != tuple(y):
            return False
    return True


# ----------------------------------------------------------------------------------------- schedule (own)
def schedule(ops, prm):
    """-> (events, duration).  events: ('u', q, U, noisy) ('cz', a, b) ('rel', q, dt) ('meas', q, bit)
    ('if', bit, q, [U list with noisy flags], dur)."""
    t = [0.0] * 5
    btime = {}
    ev = []
    for op in ops:
        k = op[0]
        if k == "rz":
            ev.append(("u", op[1], U1(op), False))
        elif k in ("sx", "x"):
            ev.append(("u", op[1], U1(op), True))
            t[op[1]] += prm["t1q"]
        elif k == "cz":
            a, b = op[1], op[2]
            assert (min(a, b), max(a, b)) in T5_EDGES
            t0 = max(t[a], t[b])
            for q in (a, b):
                if t0 - t[q] > 1e-15:
                    ev.append(("rel", q, t0 - t[q]))
                t[q] = t0
            ev.append(("cz", a, b))
            t[a] = t[b] = t0 + prm["t2q"]
        elif k == "meas":
            q, bit = op[1], op[2]
            ev.append(("meas", q, bit))
            t[q] += prm["t_meas"]
            btime[bit] = t[q]
        elif k == "if":
            bit, body = op[1], op[2]
            qs = {g[1] for g in body}
            assert len(qs) == 1
            q = qs.pop()
            fresh = abs(btime[bit] - t[q]) < 1e-15
            t0 = max(t[q], btime[bit] + prm["t_ff"]) if fresh else t[q] + prm.get("t_if_old", 0.0)
            if t0 - t[q] > 1e-15:
                ev.append(("rel", q, t0 - t[q]))
            dur = prm["t1q"] * sum(1 for g in body if g[0] != "rz")
            ev.append(("if", bit, q, [(U1(g), g[0] != "rz") for g in body], dur))
            t[q] = t0 + dur
        else:
            raise ValueError(op)
    return ev, max(t)


def U1(op):
    if op[0] == "rz":
        th = op[2]
        return np.array([[np.exp(-0.5j * th), 0], [0, np.exp(0.5j * th)]])
    if op[0] == "sx":
        return 0.5 * np.array([[1 + 1j, 1 - 1j], [1 - 1j, 1 + 1j]])
    if op[0] == "x":
        return np.array([[0, 1], [1, 0]], dtype=complex)
    raise ValueError(op)


# ----------------------------------------------------------------------------------------- branch density matrices (own)
_I32 = np.arange(32)
_IDX1 = {q: (_I32[((_I32 >> q) & 1) == 0], _I32[((_I32 >> q) & 1) == 0] | (1 << q)) for q in range(5)}


def _idx2(a, b):
    base = _I32[(((_I32 >> a) & 1) == 0) & (((_I32 >> b) & 1) == 0)]
    return [base | (i << a) | (j << b) for i in (0, 1) for j in (0, 1)]


_IDX2 = {(a, b): _idx2(a, b) for a in range(5) for b in range(5) if a != b}


class BranchRho:
    """rho[branch] (B, 32, 32); basis index bit q = local qubit q.  rec[branch] = recorded 8-bit integer."""

    def __init__(self, prm):
        self.p = prm
        self.rho = np.zeros((1, 32, 32), complex)
        self.rho[0, 0, 0] = 1.0
        self.rec = np.zeros(1, np.int64)
        self.p1 = 1.5 * prm["e1"]
        self.p2 = 1.25 * prm["e2"]

    # --- 1Q pieces on an arbitrary stack r (B, 32, 32)
    @staticmethod
    def _unitary(r, U, q):
        i0, i1 = _IDX1[q]
        # rows
        a0 = r[:, i0, :]
        a1 = r[:, i1, :]
        n0 = U[0, 0] * a0 + U[0, 1] * a1
        n1 = U[1, 0] * a0 + U[1, 1] * a1
        r = r.copy()
        r[:, i0, :] = n0
        r[:, i1, :] = n1
        # columns (multiply by U^dagger on the right)
        Uc = U.conj()
        b0 = r[:, :, i0]
        b1 = r[:, :, i1]
        m0 = b0 * Uc[0, 0] + b1 * Uc[0, 1]
        m1 = b0 * Uc[1, 0] + b1 * Uc[1, 1]
        r[:, :, i0] = m0
        r[:, :, i1] = m1
        return r

    def _depol1(self, r, q):
        p = self.p1
        if p == 0:
            return r
        lam = 4.0 * p / 3.0
        i0, i1 = _IDX1[q]
        r = r.copy()
        d00 = r[:, i0[:, None], i0[None, :]]
        d11 = r[:, i1[:, None], i1[None, :]]
        tr = 0.5 * (d00 + d11)
        r[:, i0[:, None], i0[None, :]] = (1 - lam) * d00 + lam * tr
        r[:, i1[:, None], i1[None, :]] = (1 - lam) * d11 + lam * tr
        r[:, i0[:, None], i1[None, :]] *= (1 - lam)
        r[:, i1[:, None], i0[None, :]] *= (1 - lam)
        return r

    def _relax(self, r, q, dt):
        if dt <= 0:
            return r
        g = 1.0 - math.exp(-dt / self.p["T1"])
        c = math.exp(-dt / self.p["T2"])
        i0, i1 = _IDX1[q]
        r = r.copy()
        d11 = r[:, i1[:, None], i1[None, :]]
        r[:, i0[:, None], i0[None, :]] += g * d11
        r[:, i1[:, None], i1[None, :]] = (1 - g) * d11
        r[:, i0[:, None], i1[None, :]] *= c
        r[:, i1[:, None], i0[None, :]] *= c
        return r

    def _gate(self, r, U, q, noisy):
        r = self._unitary(r, U, q)
        if noisy:
            r = self._depol1(r, q)
            r = self._relax(r, q, self.p["t1q"])
        return r

    def cz(self, a, b):
        s = np.where(((_I32 >> a) & 1) & ((_I32 >> b) & 1), -1.0, 1.0)
        r = self.rho * s[None, :, None] * s[None, None, :]
        p = self.p2
        if p > 0:
            lam = 16.0 * p / 15.0
            blocks = _IDX2[(a, b)]
            diag = [r[:, ix[:, None], ix[None, :]] for ix in blocks]
            tr = 0.25 * sum(diag)
            r = r * (1 - lam)
            for ix, dg in zip(blocks, diag):
                r[:, ix[:, None], ix[None, :]] = (1 - lam) * dg + lam * tr
        r = self._relax(r, a, self.p["t2q"])
        r = self._relax(r, b, self.p["t2q"])
        self.rho = r

    def meas(self, q, bit):
        m1 = ((_I32 >> q) & 1).astype(bool)
        P0 = self.rho * (~m1)[None, :, None] * (~m1)[None, None, :]
        P1 = self.rho * m1[None, :, None] * m1[None, None, :]
        e = self.p["e_ro"]
        self.rho = np.concatenate([(1 - e) * P0 + e * P1, e * P0 + (1 - e) * P1], axis=0)
        self.rec = np.concatenate([self.rec, self.rec | (1 << bit)])

    def run(self, events):
        for e in events:
            k = e[0]
            if k == "u":
                self.rho = self._gate(self.rho, e[2], e[1], e[3])
            elif k == "cz":
                self.cz(e[1], e[2])
            elif k == "rel":
                self.rho = self._relax(self.rho, e[1], e[2])
            elif k == "meas":
                self.meas(e[1], e[2])
            elif k == "if":
                bit, q, body, dur = e[1], e[2], e[3], e[4]
                sel = ((self.rec >> bit) & 1) == 1
                if sel.any():
                    sub = self.rho[sel]
                    for U, noisy in body:
                        sub = self._gate(sub, U, q, noisy)
                    self.rho[sel] = sub
                if (~sel).any() and dur > 0:
                    self.rho[~sel] = self._relax(self.rho[~sel], q, dur)
            else:
                raise ValueError(e)
        return self

    def law(self):
        tr = np.real(np.einsum("bii->b", self.rho))
        p = np.zeros(256)
        np.add.at(p, self.rec, tr)
        return p


def rec_to_cell(p_rec):
    """record integer (bits 0..3 = ca, 4..7 = cb) -> cell x = 16 u + v."""
    out = np.zeros(256)
    r = np.arange(256)
    u = r & 15
    v = r >> 4
    np.add.at(out, 16 * u + v, p_rec)
    return out


def law256(ops, prm):
    ev, dur = schedule(ops, prm)
    p = BranchRho(prm).run(ev).law()
    return rec_to_cell(p), dur


ZERO = dict(e2=0.0, e1=0.0, e_ro=0.0, T1=1e300, T2=1e300, t2q=68e-9, t1q=32e-9, t_meas=0.6e-6, t_ff=0.6e-6)


# ----------------------------------------------------------------------------------------- ideal law (own)
def _fejer(M, x):
    x = np.asarray(x, float)
    s = np.sin(np.pi * x)
    out = np.ones_like(x)
    nz = np.abs(s) > 1e-13
    out[nz] = (np.sin(np.pi * M * x[nz]) / (M * s[nz])) ** 2
    return out


def fejer_law(d):
    u = np.arange(16)
    P = np.zeros((16, 16))
    for k in range(R):
        P += np.outer(_fejer(16, k / R - u / 16), _fejer(16, (k * d % R) / R - u / 16))
    return (P / R).reshape(256)


def tvd(a, b):
    return 0.5 * float(np.abs(np.asarray(a) - np.asarray(b)).sum())


# ----------------------------------------------------------------------------------------- rule S v3 (own)
def _lse(a, axis):
    m = np.max(a, axis=axis, keepdims=True)
    return np.squeeze(m, axis) + np.log(np.sum(np.exp(a - m), axis=axis))


class RuleS3:
    """Own implementation of rule S v3 for one design, constants read from the prereg v3 JSON dict."""

    def __init__(self, prereg, design="H-direct/T5/(4,4)"):
        rule = prereg["rule"]
        self.alpha1, self.alpha2 = float(rule["alpha1"]), float(rule["alpha2"])
        self.thr1, self.thr2 = math.log(1.0 / self.alpha1), math.log(1.0 / self.alpha2)
        V = rule["designs"][design]
        self.Va, self.Vb = np.array(V["Va"], float), np.array(V["Vb"], float)
        st = rule["statistic"]
        assert st["family"] == "llr_etamix" and st["model"] == "vis" and st["center"] == "uniform"
        self.eta0 = float(st["eta0"])
        tg = rule["theta_grid"]
        assert tg["kind"] == "geometric"
        K = int(tg["K"])
        self.theta = float(tg["lo"]) * (float(tg["hi"]) / float(tg["lo"])) ** (np.arange(K) / (K - 1))
        self.logw = np.full(K, -math.log(K))
        ind = rule["independence"]
        self.num, self.den = int(ind["split"]["num"]), int(ind["split"]["den"])
        self.comps = ind["components"]
        self.tie_tol = float(ind["d0_key_selection"]["tie_rel_tol"])
        # laws
        self.m = self.vis_laws(self.Va, self.Vb)                         # (10, 256)
        F = np.log(self.eta0 * self.m + (1 - self.eta0) / NCELL).reshape(10, 16, 16)
        F = F - F.mean(2, keepdims=True) - F.mean(1, keepdims=True) + F.mean((1, 2), keepdims=True)
        self.f = F.reshape(10, NCELL)
        # pair increments
        self.pairs = [(j, i) for j in range(10) for i in range(10) if i != j]
        Y = np.zeros((len(self.pairs), NCELL))
        for n, (j, i) in enumerate(self.pairs):
            b = np.max(self.f[i] - self.f[j])
            assert b > 0
            Y[n] = (self.f[j] - self.f[i]) / b
        self.Y = Y
        self.LY = np.log1p(self.theta[None, :, None] * Y[:, None, :])     # (90, K, 256)
        self.LYm = self.LY.reshape(-1, NCELL).T.copy()                       # (256, 90K)
        # reference marginals for the product_d0 smoothing (ideal marginals, key independent)
        P1 = fejer_law(1).reshape(16, 16)
        self.ref_a, self.ref_b = P1.sum(1), P1.sum(0)

    @staticmethod
    def stage_kernel(V, phi):
        """A_V(u | phi) for u = 0..15 (rows) and phi array (cols)."""
        u = np.arange(16)[:, None] / 16.0
        out = np.ones((16, np.size(phi)))
        for s in range(4):
            out *= 0.5 * (1 + V[s] * np.cos(2 * np.pi * (2 ** (3 - s)) * (np.asarray(phi)[None, :] - u)))
        return out

    def vis_laws(self, Va, Vb):
        ks = np.arange(R)
        Aa = self.stage_kernel(Va, ks / R)            # (16, 11)
        m = np.zeros((10, 16, 16))
        for j in range(1, 11):
            Ab = self.stage_kernel(Vb, (ks * j % R) / R)
            m[j - 1] = Aa @ Ab.T / R
        return m.reshape(10, NCELL)

    def d0_mask(self, N):
        return (np.arange(N) % self.den) < self.num

    # ---------------- pair tests
    def pair_min(self, full):
        """full (T, 256) -> min_i log E_ji (T, 10)."""
        S = full @ self.LYm                                             # (T, 90K)
        T = full.shape[0]
        S = S.reshape(T, len(self.pairs), len(self.theta)) + self.logw
        L = _lse(S, axis=2)                                              # (T, 90)
        out = np.full((T, 10), np.inf)
        for n, (j, i) in enumerate(self.pairs):
            out[:, j] = np.minimum(out[:, j], L[:, n])
        return out

    # ---------------- independence
    @staticmethod
    def profile(c0, B, M, iters=60):
        """max over eta in [0,1] of sum c0 log(eta M_j + (1-eta) B) for every key: c0 (T,256), B (T,256), M (10,256)
        -> eta (T,10), L (T,10).  Own solver: bracketed Newton on the concave score, bisection when Newton leaves
        the bracket; boundary cases eta = 0 (score(0) <= 0) and eta = 1 (score(1) >= 0)."""
        D = M[None, :, :] - B[:, None, :]                  # (T, 10, 256)
        C = c0[:, None, :]
        Bx = B[:, None, :]

        def sc(eta):
            q = Bx + eta[:, :, None] * D
            r = D / q
            return (C * r).sum(2), (C * r * r).sum(2)

        T = c0.shape[0]
        lo = np.zeros((T, 10))
        hi = np.ones((T, 10))
        s0, _ = sc(lo)
        s1, _ = sc(hi)
        eta = np.full((T, 10), 0.5)
        for _ in range(iters):
            g, h = sc(eta)
            lo = np.where(g > 0, eta, lo)
            hi = np.where(g > 0, hi, eta)
            step = np.where(h > 0, g / np.maximum(h, 1e-300), 0.0)
            new = eta + step
            out = ~((new > lo) & (new < hi)) | (h <= 0)
            new = np.where(out, 0.5 * (lo + hi), new)
            if np.max(np.abs(new - eta)) < 1e-15:
                eta = new
                break
            eta = new
        eta = np.where(s0 <= 0, 0.0, np.where(s1 >= 0, 1.0, eta))
        L = (C * np.log(Bx + eta[:, :, None] * D)).sum(2)
        return eta, L

    def tie_pick(self, L):
        Lmax = L.max(1)
        tol = self.tie_tol * np.maximum(1.0, np.abs(Lmax))
        ok = L >= (Lmax - tol)[:, None]
        return np.argmax(ok, axis=1)                       # first (smallest) key in the tied set (0-based)

    def background(self, comp, c0):
        T = c0.shape[0]
        if comp["background"] == "uniform":
            return np.full((T, NCELL), 1.0 / NCELL)
        assert comp["background"] == "product_d0" and comp["smooth_reference"] == "ideal_marginals"
        s = float(comp["smooth_pseudocounts"])
        C = c0.reshape(T, 16, 16)
        n0 = c0.sum(1)[:, None]
        pa = (C.sum(2) + s * self.ref_a[None, :]) / (n0 + s)
        pb = (C.sum(1) + s * self.ref_b[None, :]) / (n0 + s)
        return (pa[:, :, None] * pb[:, None, :]).reshape(T, NCELL)

    def log_EI(self, c0, c1):
        T = c0.shape[0]
        terms = []
        for comp in self.comps:
            assert comp["kind"] == "fitted_single" and comp["model"] == "vis"
            assert comp["Va"] == "design" and comp["Vb"] == "design"
            B = self.background(comp, c0)
            eta, L = self.profile(c0, B, self.m)
            k = self.tie_pick(L)
            e = eta[np.arange(T), k]
            eps = float(comp["eps"])
            Q = (1 - eps) * (e[:, None] * self.m[k] + (1 - e[:, None]) * B) + eps / NCELL
            terms.append((c1 * np.log(Q)).sum(1))
        num = _lse(np.stack(terms, 1) + math.log(1.0 / len(self.comps)), axis=1)
        C1 = c1.reshape(T, 16, 16)
        n1 = c1.sum(1)

        def xlx(a):
            with np.errstate(divide="ignore", invalid="ignore"):
                return np.where(a > 0, a * np.log(a / n1[:, None]), 0.0).sum(1)

        return num - xlx(C1.sum(2)) - xlx(C1.sum(1))

    def decide(self, full, c0):
        """full, c0: (T, 256) counts (c1 = full - c0).  Returns dict of arrays."""
        full = np.asarray(full, float)
        c0 = np.asarray(c0, float)
        c1 = full - c0
        Lm = self.pair_min(full)
        passes = Lm >= self.thr1
        npass = passes.sum(1)
        dhat = np.argmax(Lm, axis=1) + 1                 # first max = smallest key on ties
        LI = self.log_EI(c0, c1)
        indep = LI >= self.thr2
        cert = (npass == 1) & passes[np.arange(len(dhat)), dhat - 1] & indep
        return dict(dhat=dhat, cert=cert, key=np.where(cert, dhat, 0), npass=npass, LI=LI, indep=indep,
                    pmin=Lm[np.arange(len(dhat)), dhat - 1], Lm=Lm)

    def margins(self, Q, d):
        """class (ii) margin min_j E_Q[f_d - f_j] (unnormalised and normalised by b_jd)."""
        e = self.f @ Q
        raw = min(e[d - 1] - e[j] for j in range(10) if j != d - 1)
        nrm = min((e[d - 1] - e[j]) / np.max(self.f[d - 1] - self.f[j]) for j in range(10) if j != d - 1)
        return float(raw), float(nrm)


# ----------------------------------------------------------------------------------------- protocol pieces (campaign_v4.json)
def order_guard_flag(cells, z, frac):
    """cells (T, N) int.  For x, u, v: A = adjacent equal rows, E = sum_c c (c-1) / N; flag iff A > E + z sqrt(E+1) + frac N.
    -> flag (T,) bool, max over x/u/v of (A - threshold) (T,)."""
    T, N = cells.shape
    worst = np.full(T, -np.inf)
    for arr, nb in ((cells, 256), (cells >> 4, 16), (cells & 15, 16)):
        A = np.count_nonzero(arr[:, 1:] == arr[:, :-1], axis=1)
        off = (np.arange(T) * nb)[:, None]
        c = np.bincount((arr + off).ravel(), minlength=T * nb).reshape(T, nb).astype(float)
        E = (c * (c - 1)).sum(1) / N
        thr = E + z * np.sqrt(E + 1.0) + frac * N
        worst = np.maximum(worst, A - thr)
    return worst > 0, worst


def pattern_cell(bits):
    b = [int(c) for c in bits]
    u = sum(b[i] << i for i in range(4))
    v = sum(b[4 + i] << i for i in range(4))
    return 16 * u + v


def kat_verdict(cert_key, k):
    if cert_key == 0:
        return "NOT_CERTIFIED"
    if cert_key == k:
        return "PASS"
    if cert_key == pow(k, -1, R):
        return "SWAP_ALARM"
    return "PIPELINE_ERROR"


def wilson(k, n, z=1.959963984540054):
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, c - h), min(1.0, c + h))
