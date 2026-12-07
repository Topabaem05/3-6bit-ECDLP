"""ev2lib.py -- V-eval2 own library (R6 / M4 redesign, final verification of MILESTONE A-G).

Written for this verification.  It does NOT import dmsim, r1lib, w4lib, w5lib, w6lib, w7lib, rule_s or compile_strict.
(Exact density matrices are delegated to the V-eval verifier library vlib.DM, which itself is independent of dmsim;
 every event list fed to it comes from MY scheduler `sched` below, not from vlib.schedule.)

Contents
  * curve data (SPEC): p = 7, a = 2, b = 6, G = (1,3), r = 11, multiples kG
  * load_qasm2(path)     qiskit.qasm3.loads -> own walker -> ops on local qubits 0..4 (T5: $2,$3,$4,$16,$23)
                         ops: ('rz',q,th) ('sx',q) ('x',q) ('cz',a,b) ('meas',q,rb) ('if',rb,[gate ops]);
                         rb = record bit (ca[i] -> i, cb[i] -> 4+i)
  * ideal_uv(d)          own Fejer formula P[u,v|d]; ideal256(d) on records rec = u + 16 v
  * sv_noiseless(ops)    own noiseless branch simulator (dict record -> 32-dim state, explicit 32x32 matrices)
  * sched(ops, prm)      own ASAP schedule of the SPEC section 6 model -> event list (vlib.DM vocabulary) + duration
  * dm_law(ops, prm)     exact law = vlib.DM(prm).run(sched(...)) -> 256 record probabilities
  * aer_circuit2(...)    qiskit-aer circuit from MY event list: explicit depolarizing / thermal-relaxation
                         instructions, readout error by an ANCILLA COIN + two conditional X (no NoiseModel ReadoutError)
  * MyRuleS              own implementation of frozen rule S (THEOREM.md section 0 / 0.0 / 0.1, prereg v2)
"""
from __future__ import annotations

import json
import math

import numpy as np
from scipy.special import logsumexp

ROOT = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
VEVAL = ROOT + "/verification/v_eval"
PREREG = ROOT + "/w6_rigorous/prereg_rule_s.json"
PHYS = [2, 3, 4, 16, 23]
P_, A_, B_ = 7, 2, 6
R = 11
G = (1, 3)
MULT = {1: (1, 3), 2: (2, 2), 3: (5, 1), 4: (3, 5), 5: (4, 1), 6: (4, 6), 7: (3, 2), 8: (5, 6), 9: (2, 5), 10: (1, 4)}
IDS = ["L01", "L02", "L03", "L04", "L05", "L06", "L07", "L08", "L09", "L10", "LK1", "LK2"]
TARGETS = IDS[:10]

# SPEC section 6 / 8 noise settings (ASSUMPTIONS), plus W5 degradation (all error rates x f, T1/T2 / f)
SET = {"K-median": dict(e2=2.0e-3, e1=2.5e-4, e_ro=1.5e-2, T1=265e-6, T2=136e-6, t2q=68e-9, t1q=32e-9,
                        t_meas=0.6e-6, t_ff=0.6e-6)}
SET["K-layered"] = dict(SET["K-median"], e2=3.35e-3)
SET["K-good"] = dict(e2=1.0e-3, e1=2.0e-4, e_ro=1.0e-2, T1=300e-6, T2=200e-6, t2q=68e-9, t1q=32e-9,
                     t_meas=0.6e-6, t_ff=0.6e-6)
SET["K-slow"] = dict(SET["K-median"], t_meas=1.6e-6, t_ff=2.0e-6)
SET["K-mcm3"] = dict(SET["K-median"], e_ro=3e-2)
SET["K-mcm5"] = dict(SET["K-median"], e_ro=5e-2)


def degraded(f):
    b = SET["K-median"]
    return dict(b, e2=b["e2"] * f, e1=b["e1"] * f, e_ro=b["e_ro"] * f, T1=b["T1"] / f, T2=b["T2"] / f)


# ------------------------------------------------------------------ curve arithmetic (referee side only)
def ec_add(P, Q):
    if P is None:
        return Q
    if Q is None:
        return P
    (x1, y1), (x2, y2) = P, Q
    if x1 == x2 and (y1 + y2) % P_ == 0:
        return None
    if P == Q:
        lam = (3 * x1 * x1 + A_) * pow(2 * y1, -1, P_) % P_
    else:
        lam = (y2 - y1) * pow(x2 - x1, -1, P_) % P_
    x3 = (lam * lam - x1 - x2) % P_
    return (x3, (lam * (x1 - x3) - y1) % P_)


def points_lex():
    pts = sorted((x, y) for x in range(P_) for y in range(P_) if (y * y - x ** 3 - A_ * x - B_) % P_ == 0)
    return [None] + pts


def translation_perm(C):
    """lexicographic label l -> label(P_l + C), l = 0..10."""
    pts = points_lex()
    lab = {P: i for i, P in enumerate(pts)}
    return [lab[ec_add(pts[l], C)] for l in range(11)]


def mul(k, P):
    out = None
    for _ in range(k % R):
        out = ec_add(out, P)
    return out


# ------------------------------------------------------------------ QASM3 -> ops (own walker)
def load_qasm2(path):
    from qiskit import qasm3
    qc = qasm3.loads(open(path).read())
    lmap = {p: i for i, p in enumerate(PHYS)}
    info = dict(n_meas=0, n_if=0, names=set(), bad=[])

    def phys(q):
        return qc.find_bit(q).index

    def recbit(cl):
        loc = qc.find_bit(cl)
        regs = loc.registers
        assert len(regs) == 1, regs
        reg, i = regs[0]
        if reg.name == "ca":
            return i
        if reg.name == "cb":
            return 4 + i
        raise ValueError("unknown classical register " + reg.name)

    def gate(nm, prm, qs):
        info["names"].add(nm)
        if nm == "rz":
            return ("rz", qs[0], float(prm[0]))
        if nm in ("sx", "x"):
            return (nm, qs[0])
        if nm == "cz":
            return ("cz", qs[0], qs[1])
        info["bad"].append(nm)
        raise ValueError("non-native gate " + nm)

    ops = []
    for ins in qc.data:
        op = ins.operation
        nm = op.name
        if nm == "barrier":
            continue
        qs = [lmap[phys(q)] for q in ins.qubits]
        if nm == "measure":
            info["n_meas"] += 1
            ops.append(("meas", qs[0], recbit(ins.clbits[0])))
        elif nm == "if_else":
            info["n_if"] += 1
            cond = op.condition
            cl, val = cond
            assert val is True or val == 1, "condition value"
            assert len(op.blocks) == 1 or op.blocks[1] is None, "else branch present"
            body = op.blocks[0]
            inner = {body.qubits[j]: qs[j] for j in range(len(ins.qubits))}
            ops.append(("if", recbit(cl), [gate(c.operation.name, c.operation.params, [inner[q] for q in c.qubits])
                                           for c in body.data]))
        else:
            ops.append(gate(nm, op.params, qs))
    used = sorted({phys(q) for ins in qc.data for q in ins.qubits})
    info["phys_used"] = used
    info["names"] = sorted(info["names"])
    return ops, info


# ------------------------------------------------------------------ ideal law (own)
def _fejer(M, x):
    x = np.asarray(x, float)
    fr = x - np.round(x)
    out = np.ones_like(fr)
    nz = np.abs(fr) > 1e-14
    out[nz] = (np.sin(np.pi * M * fr[nz]) / (M * np.sin(np.pi * fr[nz]))) ** 2
    return out


def ideal_uv(d, ma=4, mb=4):
    Ma, Mb = 1 << ma, 1 << mb
    P = np.zeros((Ma, Mb))
    for k in range(R):
        fa = _fejer(Ma, k / R - np.arange(Ma) / Ma)
        fb = _fejer(Mb, ((k * d) % R) / R - np.arange(Mb) / Mb)
        P += np.outer(fa, fb)
    return P / R


def uv_from_rec(p256):
    p = np.asarray(p256, float)
    return np.array([[p[u + 16 * v] for v in range(16)] for u in range(16)])


def rec_from_uv(P):
    out = np.zeros(256)
    for u in range(16):
        for v in range(16):
            out[u + 16 * v] = P[u, v]
    return out


def tvd(a, b):
    return 0.5 * float(np.abs(np.asarray(a, float) - np.asarray(b, float)).sum())


# ------------------------------------------------------------------ 1Q / full 32x32 matrices
def u1(op):
    if op[0] == "rz":
        t = op[2]
        return np.diag([np.exp(-0.5j * t), np.exp(0.5j * t)])
    if op[0] == "sx":
        return 0.5 * np.array([[1 + 1j, 1 - 1j], [1 - 1j, 1 + 1j]])
    if op[0] == "x":
        return np.array([[0, 1], [1, 0]], complex)
    raise ValueError(op)


def full1(U, q, n=5):
    """embed a 1Q matrix on qubit q (basis index bit q = qubit q) into 2^n x 2^n via kron (MSB first)."""
    out = np.array([[1.0 + 0j]])
    for k in range(n - 1, -1, -1):
        out = np.kron(out, U if k == q else np.eye(2))
    return out


def fullcz(a, b, n=5):
    idx = np.arange(1 << n)
    return np.diag(np.where(((idx >> a) & 1) & ((idx >> b) & 1), -1.0, 1.0)).astype(complex)


def op_matrix(op, n=5):
    if op[0] == "cz":
        return fullcz(op[1], op[2], n)
    return full1(u1(op), op[1], n)


def block_unitary(ops, n=5):
    U = np.eye(1 << n, dtype=complex)
    for op in ops:
        if op[0] == "cz":
            idx = np.arange(1 << n)
            s = np.where(((idx >> op[1]) & 1) & ((idx >> op[2]) & 1), -1.0, 1.0)
            U = s[:, None] * U
        else:
            U = full1(u1(op), op[1], n) @ U
    return U


# ------------------------------------------------------------------ noiseless branch simulator (own)
def sv_noiseless(ops):
    br = {0: np.eye(32, dtype=complex)[:, 0].copy()}
    cache = {}
    for op in ops:
        k = op[0]
        if k in ("rz", "sx", "x", "cz"):
            key = op
            if key not in cache:
                cache[key] = op_matrix(op)
            M = cache[key]
            for r in br:
                br[r] = M @ br[r]
        elif k == "meas":
            q, b = op[1], op[2]
            mask = ((np.arange(32) >> q) & 1).astype(bool)
            nb = {}
            for r, psi in br.items():
                p0, p1 = psi * (~mask), psi * mask
                if np.vdot(p0, p0).real > 0:
                    nb[r] = nb.get(r, 0) + p0
                if np.vdot(p1, p1).real > 0:
                    rr = r | (1 << b)
                    nb[rr] = nb.get(rr, 0) + p1
            br = nb
        elif k == "if":
            for r in br:
                if (r >> op[1]) & 1:
                    for g in op[2]:
                        br[r] = op_matrix(g) @ br[r]
        else:
            raise ValueError(op)
    p = np.zeros(256)
    for r, psi in br.items():
        p[r] += np.vdot(psi, psi).real
    return p


# ------------------------------------------------------------------ own ASAP schedule (SPEC section 6 semantics)
def sched(ops, prm, pess=False):
    """Events in vlib.DM vocabulary:
       ('g1', op)               sx/x: gate + 1Q depolarizing (lambda = 2 e1) + T1/T2 relaxation for t1q; rz: virtual
       ('cz', a, b)             gate + 2Q depolarizing (lambda = 4/3 e2) + relaxation t2q on both qubits
       ('idle', q, dt)          T1/T2 relaxation while waiting (only when a qubit must wait for a partner / latency)
       ('meas', q, rb)          projective, assignment error e_ro on the RECORDED bit; qubit busy t_meas
       ('if', rb, body)         body on the recorded bit (1Q depolarizing in the executed branch only)
       ('relax', q, dt)         relaxation during the body duration (both branches)
    Latency: an `if` on the bit just measured on the same qubit waits until meas_end + t_ff; older bits: 0
    (pess=True: older bits also cost t_ff, and every stage starts with a barrier of all 5 qubits)."""
    t = [0.0] * 5
    bt = {}
    ev = []
    stage_start = True
    for op in ops:
        k = op[0]
        if pess and stage_start and k != "if":
            t0 = max(t)
            for q in range(5):
                if t0 - t[q] > 1e-15:
                    ev.append(("idle", q, t0 - t[q]))
                t[q] = t0
            stage_start = False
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
            ev.append(("meas", q, b))
            t[q] += prm["t_meas"]
            bt[b] = t[q]
        elif k == "if":
            b, body = op[1], op[2]
            qs = {g[1] for g in body}
            assert len(qs) == 1
            q = qs.pop()
            fresh = abs(bt[b] - t[q]) < 1e-15
            if fresh:
                t0 = max(t[q], bt[b] + prm["t_ff"])
            else:
                t0 = t[q] + (prm["t_ff"] if pess else 0.0)
            if t0 - t[q] > 1e-15:
                ev.append(("idle", q, t0 - t[q]))
            nreal = sum(1 for g in body if g[0] != "rz")
            assert nreal <= 1
            ev.append(("if", b, body))
            dur = nreal * prm["t1q"]
            if dur > 0:
                ev.append(("relax", q, dur))
            t[q] = t0 + dur
            if fresh and any(g[0] == "x" for g in body):
                stage_start = True      # conditional reset ends a stage
        else:
            raise ValueError(op)
    return ev, max(t)


def dm_law(ops, prm, pess=False):
    import sys
    if VEVAL not in sys.path:
        sys.path.insert(0, VEVAL)
    import vlib
    ev, dur = sched(ops, prm, pess=pess)
    return vlib.DM(prm).run(ev).probs256(), dur


# ------------------------------------------------------------------ qiskit-aer circuit (own construction)
def aer_circuit2(ops, prm, noise=True, coin="quantum"):
    """6 qubits: local 0..4 + ancilla 5 (readout coin).  Registers: 'rec' (8 bits, record), 'flip' (8 bits, coin).
    Readout error, coin c ~ Bernoulli(e_ro) on the ancilla:
      coin="classical": ry + measure the ancilla -> flip[b]; if (flip[b]) X(q); measure q -> rec[b]; if (flip[b]) X(q)
      coin="quantum":   reset; ry; full dephasing (Z with prob 1/2) -> mixed coin; CX(coin -> q); measure q -> rec[b];
                        CX(coin -> q)   (one branch split per measurement instead of two)
    => the record is the true outcome XOR c, and the post-measurement state is the TRUE outcome (SPEC semantics).
    All noise is explicit qiskit-aer instructions at MY schedule positions; coin, its X / CX and dephasing are
    noiseless helper operations (no NoiseModel, no ReadoutError)."""
    from qiskit import ClassicalRegister, QuantumCircuit, QuantumRegister
    from qiskit_aer.noise import depolarizing_error, pauli_error, thermal_relaxation_error
    qr = QuantumRegister(6, "q")
    rec = ClassicalRegister(8, "rec")
    flip = ClassicalRegister(8, "flip")
    qc = QuantumCircuit(qr, rec, flip)
    ev, dur = sched(ops, prm)
    T1, T2 = prm["T1"], prm["T2"]
    dep1 = depolarizing_error(2.0 * prm["e1"], 1)
    dep2 = depolarizing_error(4.0 / 3.0 * prm["e2"], 2)
    cache = {}

    def rl(dt):
        key = round(dt * 1e14)
        if key not in cache:
            cache[key] = thermal_relaxation_error(T1, T2, dt)
        return cache[key]

    def g(c, op):
        if op[0] == "rz":
            c.rz(op[2], op[1])
        elif op[0] == "sx":
            c.sx(op[1])
        else:
            c.x(op[1])

    th = 2.0 * math.asin(math.sqrt(prm["e_ro"]))
    deph = pauli_error([("Z", 0.5), ("I", 0.5)])
    for e in ev:
        k = e[0]
        if k == "g1":
            g(qc, e[1])
            if noise and e[1][0] != "rz":
                qc.append(dep1, [e[1][1]])
                qc.append(rl(prm["t1q"]), [e[1][1]])
        elif k == "cz":
            qc.cz(e[1], e[2])
            if noise:
                qc.append(dep2, [e[1], e[2]])
                qc.append(rl(prm["t2q"]), [e[1]])
                qc.append(rl(prm["t2q"]), [e[2]])
        elif k in ("idle", "relax"):
            if noise:
                qc.append(rl(e[2]), [e[1]])
        elif k == "meas":
            q, b = e[1], e[2]
            if noise and prm["e_ro"] > 0 and coin in ("quantum", "wrong_post"):
                qc.reset(5)
                qc.ry(th, 5)
                qc.append(deph, [5])
                qc.cx(5, q)
                qc.measure(q, rec[b])
                if coin == "quantum":           # 'wrong_post' (negative control): post-state = recorded bit
                    qc.cx(5, q)
            elif noise and prm["e_ro"] > 0:
                qc.reset(5)
                qc.ry(th, 5)
                qc.measure(5, flip[b])
                with qc.if_test((flip[b], 1)):
                    qc.x(q)
                qc.measure(q, rec[b])
                with qc.if_test((flip[b], 1)):
                    qc.x(q)
            else:
                qc.measure(q, rec[b])
        elif k == "if":
            with qc.if_test((rec[e[1]], 1)):
                for gg in e[2]:
                    g(qc, gg)
                    if noise and gg[0] != "rz":
                        qc.append(dep1, [gg[1]])
        else:
            raise ValueError(e)
    return qc, dur


def memory_to_cells(mem):
    """Aer memory strings 'flip rec' (register added last printed first) -> per-shot cells x = 16u + v."""
    out = np.empty(len(mem), np.int64)
    for i, s in enumerate(mem):
        r = int(s.split(" ")[-1], 2)          # 'rec' register = last token
        u, v = r & 15, r >> 4
        out[i] = 16 * u + v
    return out


# ------------------------------------------------------------------ rule S (own implementation)
def _A_vis(V, phi):
    u = np.arange(16)
    out = np.ones(16)
    for s in range(4):
        out = out * 0.5 * (1.0 + V[s] * np.cos(2 * np.pi * (2 ** (3 - s)) * (phi - u / 16.0)))
    return out


def vis_law(j, Va, Vb):
    P = np.zeros((16, 16))
    for k in range(R):
        P += np.outer(_A_vis(Va, k / R), _A_vis(Vb, ((k * j) % R) / R))
    return P / R


def dcenter(F):
    F = np.asarray(F, float).reshape(16, 16)
    return F - F.mean(axis=1, keepdims=True) - F.mean(axis=0, keepdims=True) + F.mean()


class MyRuleS:
    """Frozen rule S v2 (prereg sha256 d1dcf0c4...).  Cells x = 16u + v.  Decisions on count tables."""

    def __init__(self, design="L-direct/T5/(4,4)", prereg=PREREG, alpha1=None, alpha2=None):
        doc = json.load(open(prereg))
        rule = doc["rule"]
        st = rule["statistic"]
        assert (st["family"], st["model"], st["center"], st["eta0"]) == ("llr_etamix", "vis", "uniform", 0.5)
        Va = np.array(rule["designs"][design]["Va"])
        Vb = np.array(rule["designs"][design]["Vb"])
        self.m = np.array([vis_law(j, Va, Vb).ravel() for j in range(1, 11)])
        self.f = np.array([dcenter(np.log(0.5 * self.m[j] + 0.5 / 256)).ravel() for j in range(10)])
        b = np.ones((10, 10))
        Y = np.zeros((10, 10, 256))
        for j in range(10):
            for i in range(10):
                if i != j:
                    b[j, i] = (self.f[i] - self.f[j]).max()
                    Y[j, i] = (self.f[j] - self.f[i]) / b[j, i]
        self.b, self.Y = b, Y
        tg = rule["theta_grid"]
        K = tg["K"]
        self.theta = np.exp(np.linspace(math.log(tg["lo"]), math.log(tg["hi"]), K))
        self.L = np.log1p(self.theta[None, None, :, None] * Y[:, :, None, :]).reshape(10 * 10 * K, 256)
        self.K = K
        ind = rule["independence"]
        self.num, self.den = ind["split"]["num"], ind["split"]["den"]
        self.comps = ind["components"]
        assert len(self.comps) == 2 and [c["background"] for c in self.comps] == ["uniform", "product_d0"]
        P1 = ideal_uv(1)
        self.ia, self.ib = P1.sum(1), P1.sum(0)
        self.a1 = rule["alpha1"] if alpha1 is None else alpha1
        self.a2 = rule["alpha2"] if alpha2 is None else alpha2
        self.t1, self.t2 = math.log(1 / self.a1), math.log(1 / self.a2)

    def split_sizes(self, N):
        n0 = self.num * (N // self.den) + min(N % self.den, self.num)
        return n0, N - n0

    def pair_log_e(self, full):
        full = np.atleast_2d(np.asarray(full, float))
        S = (full @ self.L.T).reshape(len(full), 10, 10, self.K)
        out = logsumexp(S, axis=3) - math.log(self.K)
        idx = np.arange(10)
        out[:, idx, idx] = np.inf
        return out

    def _fit(self, d0, bg):
        """profile ML over key (1..10) and eta in [0,1] of sum d0 log(eta m + (1-eta) bg); safeguarded Newton."""
        T = len(d0)
        bestll = np.full(T, -np.inf)
        bestk = np.zeros(T, int)
        beste = np.zeros(T)
        for k in range(10):
            mk = self.m[k][None, :]
            df = mk - bg

            def grad(e):
                q = e[:, None] * mk + (1 - e[:, None]) * bg
                return (d0 * df / q).sum(1), -(d0 * df * df / (q * q)).sum(1)
            g0, _ = grad(np.zeros(T))
            g1, _ = grad(np.ones(T))
            eta = np.where(g0 <= 0, 0.0, np.where(g1 >= 0, 1.0, 0.5))
            inner = (g0 > 0) & (g1 < 0)
            lo, hi = np.zeros(T), np.ones(T)
            for _ in range(60):
                if not inner.any():
                    break
                gg, hh = grad(eta)
                lo = np.where(inner & (gg > 0), eta, lo)
                hi = np.where(inner & (gg <= 0), eta, hi)
                with np.errstate(divide="ignore", invalid="ignore"):
                    newt = eta - gg / hh
                ok = np.isfinite(newt) & (newt > lo) & (newt < hi)
                cand = np.where(ok, newt, 0.5 * (lo + hi))
                eta = np.where(inner, cand, eta)
            q = eta[:, None] * mk + (1 - eta[:, None]) * bg
            ll = np.where(d0 > 0, d0 * np.log(q), 0.0).sum(1)
            better = ll > bestll + 1e-9 * np.maximum(1.0, np.abs(np.where(np.isfinite(bestll), bestll, 0)))
            bestll = np.where(better, ll, bestll)
            bestk = np.where(better, k, bestk)
            beste = np.where(better, eta, beste)
        return bestk, beste

    def log_e_indep(self, d0, d1):
        d0 = np.atleast_2d(np.asarray(d0, float))
        d1 = np.atleast_2d(np.asarray(d1, float))
        T = len(d1)
        n0 = d0.sum(1)
        n1 = d1.sum(1)
        a1 = d1.reshape(T, 16, 16).sum(2)
        b1 = d1.reshape(T, 16, 16).sum(1)
        with np.errstate(divide="ignore", invalid="ignore"):
            den = (np.where(a1 > 0, a1 * np.log(a1 / n1[:, None]), 0).sum(1)
                   + np.where(b1 > 0, b1 * np.log(b1 / n1[:, None]), 0).sum(1))
        terms = []
        for c in self.comps:
            if c["background"] == "uniform":
                bg = np.full((T, 256), 1 / 256)
            else:
                cc = c["smooth_pseudocounts"]
                a0 = d0.reshape(T, 16, 16).sum(2)
                b0 = d0.reshape(T, 16, 16).sum(1)
                pa = (a0 + cc * self.ia) / (n0[:, None] + cc)
                pb = (b0 + cc * self.ib) / (n0[:, None] + cc)
                bg = (pa[:, :, None] * pb[:, None, :]).reshape(T, 256)
            k, eta = self._fit(d0, bg)
            eps = c["eps"]
            Qh = (1 - eps) * (eta[:, None] * self.m[k] + (1 - eta[:, None]) * bg) + eps / 256
            terms.append((d1 * np.log(Qh)).sum(1) + math.log(1.0 / len(self.comps)))
        out = logsumexp(np.array(terms), axis=0) - den
        return np.where(n1 > 0, out, 0.0)

    def decide(self, full, d0, d1):
        P = self.pair_log_e(full)
        pm = P.min(axis=2)                       # (T, 10): min over i != j
        passes = pm >= self.t1
        npass = passes.sum(1)
        LI = self.log_e_indep(d0, d1)
        cert = (npass == 1) & (LI >= self.t2)
        key = np.where(cert, passes.argmax(1) + 1, 0)
        return dict(pair_min=pm, n_pass=npass, log_EI=LI, certified=cert, cert_key=key,
                    d_hat=pm.argmax(1) + 1)

    def margins(self, Q_uv, d):
        e = self.f @ np.asarray(Q_uv, float).ravel()
        mm = np.array([e[d - 1] - e[j] if j != d - 1 else np.inf for j in range(10)])
        return float(mm.min()), int(mm.argmin() + 1)

    def cells_to_tables(self, cells):
        cells = np.asarray(cells, np.int64)
        t = np.arange(len(cells))
        in0 = (t % self.den) < self.num
        full = np.bincount(cells, minlength=256).astype(float)
        d0 = np.bincount(cells[in0], minlength=256).astype(float)
        return full, d0, full - d0


def sample_tables(Q_uv, N, T, rng, num=2, den=8):
    """i.i.d. shots split by index: D0 ~ Mult(n0, Q), D1 ~ Mult(n1, Q) independent."""
    Q = np.asarray(Q_uv, float).ravel()
    Q = np.clip(Q, 0, None)
    Q = Q / Q.sum()
    n0 = num * (N // den) + min(N % den, num)
    d0 = rng.multinomial(n0, Q, size=T).astype(float)
    d1 = rng.multinomial(N - n0, Q, size=T).astype(float)
    return d0 + d1, d0, d1


def wilson(k, n, z=1.959964):
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, c - h), min(1.0, c + h))


def sha256(path):
    import hashlib
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def dump(obj, path):
    def conv(o):
        if isinstance(o, (np.integer,)):
            return int(o)
        if isinstance(o, (np.floating,)):
            return float(o)
        if isinstance(o, np.ndarray):
            return o.tolist()
        if isinstance(o, set):
            return sorted(o)
        raise TypeError(type(o))
    with open(path, "w") as fh:
        json.dump(obj, fh, indent=1, default=conv, ensure_ascii=False)
