"""h3h5lib.py -- V-eval5 H3/H5 independent verifier library (campaign v4.2).

Own implementation (written from SPEC.md sections 6 and 8, THEOREM.md section 0, prereg_rule_s_v3.json, the
registration text campaign_v4_2.json and THEOREM_v4_2.md).  The producer modules are imported ONLY by the comparison
scripts (s2_compare.py, s6_code_check.py), never here.

Contents
  * QASM3 parser (regex; rz, sx, x, h, cz, measure, one-level if)
  * exact branch density-matrix simulator (per classical record; SPEC section 6 additive model)
  * ideal (Fejer product formula) and visibility-model laws
  * rule S v3 (vectorised over tables), order guard, canary, KAT verdict, KF-G, pre-job statistics
  * PUB-order HMAC Fisher-Yates, commitment, verify
  * v4.2 rule (a) duplicate-key block, outcome, rule (b) exact randomisation p-value by rook numbers, Ryser permanent
    and (in s5) full enumeration
No file-ID -> key mapping is written by anything in this module.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import math
import os
import re
from fractions import Fraction
from itertools import combinations

import numpy as np

R6 = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
REG = os.path.join(R6, "w14_campaign_v4_2", "campaign_v4_2.json")
PHYS = [2, 3, 4, 16, 23]          # local 0..4
CTRL_LOCAL = 1                    # $3


def sha256_file(p):
    with open(p, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


# ====================================================================================== noise settings (SPEC 6, 8)
_KM = dict(e2=2.0e-3, e1=2.5e-4, e_ro=1.5e-2, T1=265e-6, T2=136e-6, t2q=68e-9, t1q=32e-9, t_meas=0.6e-6, t_ff=0.6e-6)
SETTINGS = {
    "K-median": dict(_KM),
    "K-layered": dict(_KM, e2=3.35e-3),
    "K-good": dict(e2=1.0e-3, e1=2.0e-4, e_ro=1.0e-2, T1=300e-6, T2=200e-6, t2q=68e-9, t1q=32e-9, t_meas=0.6e-6,
                   t_ff=0.6e-6),
    "K-slow": dict(_KM, t_meas=1.6e-6, t_ff=2.0e-6),
    "K-mcm3": dict(_KM, e_ro=3e-2),
    "K-mcm5": dict(_KM, e_ro=5e-2),
}
for _f in (1.5, 2.0, 2.5):      # SPEC/W5 degradation: e1, e2, e_ro x f; T1, T2 / f
    SETTINGS[f"K-median-x{_f:g}"] = dict(_KM, e1=_KM["e1"] * _f, e2=_KM["e2"] * _f, e_ro=min(0.5, _KM["e_ro"] * _f),
                                         T1=_KM["T1"] / _f, T2=_KM["T2"] / _f)
SETTING_ORDER = ["K-median", "K-layered", "K-median-x1.5", "K-good", "K-slow", "K-mcm3", "K-mcm5", "K-median-x2",
                 "K-median-x2.5"]


# ====================================================================================== QASM3 parser
_re_gate = re.compile(r"^(rz|sx|x|h)\s*(?:\(([^)]*)\))?\s+(\$\d+|q\[\d+\])\s*;$")
_re_cz = re.compile(r"^cz\s+(\$\d+|q\[\d+\])\s*,\s*(\$\d+|q\[\d+\])\s*;$")
_re_meas1 = re.compile(r"^measure\s+(\$\d+|q\[\d+\])\s*->\s*(ca|cb)\[(\d)\]\s*;$")
_re_meas2 = re.compile(r"^(ca|cb)\[(\d)\]\s*=\s*measure\s+(\$\d+|q\[\d+\])\s*;$")
_re_if = re.compile(r"^if\s*\(\s*(ca|cb)\[(\d)\]\s*(?:==\s*true)?\s*\)\s*\{$")


def _qubit(tok, virtual_map):
    if tok.startswith("$"):
        return PHYS.index(int(tok[1:]))
    return virtual_map[int(tok[2:-1])]


def _angle(s):
    s = s.strip().replace("pi", repr(math.pi))
    if not re.fullmatch(r"[0-9eE+\-*/. ()]+", s):
        raise ValueError(f"angle {s!r}")
    return float(eval(s, {"__builtins__": {}}, {}))


def parse_qasm(path, virtual_map=None):
    """-> list of ops: ('rz', q, th), ('sx', q), ('x', q), ('cz', a, b), ('m', q, bit), ('if', bit, [ops]).
    bit = i (ca[i]) or 4 + i (cb[i]).  h -> rz(pi/2) sx rz(pi/2).  virtual q[k] -> virtual_map[k] (local index)."""
    vm = virtual_map or {0: CTRL_LOCAL}
    ops, stack = [], None
    with open(path) as fh:
        lines = [ln.split("//")[0].strip() for ln in fh]
    for ln in lines:
        if not ln or ln.startswith(("OPENQASM", "include", "bit[", "qubit[")):
            continue
        if ln == "}":
            if stack is None:
                raise ValueError("unbalanced }")
            ops.append(stack)
            stack = None
            continue
        m = _re_if.match(ln)
        if m:
            if stack is not None:
                raise ValueError("nested if")
            stack = ("if", int(m.group(2)) + (4 if m.group(1) == "cb" else 0), [])
            continue
        tgt = stack[2] if stack is not None else ops
        m = _re_gate.match(ln)
        if m:
            g, arg, q = m.group(1), m.group(2), _qubit(m.group(3), vm)
            if g == "rz":
                tgt.append(("rz", q, _angle(arg)))
            elif g == "h":
                tgt += [("rz", q, math.pi / 2), ("sx", q), ("rz", q, math.pi / 2)]
            else:
                tgt.append((g, q))
            continue
        m = _re_cz.match(ln)
        if m:
            tgt.append(("cz", _qubit(m.group(1), vm), _qubit(m.group(2), vm)))
            continue
        m = _re_meas1.match(ln)
        if m:
            tgt.append(("m", _qubit(m.group(1), vm), int(m.group(3)) + (4 if m.group(2) == "cb" else 0)))
            continue
        m = _re_meas2.match(ln)
        if m:
            tgt.append(("m", _qubit(m.group(3), vm), int(m.group(2)) + (4 if m.group(1) == "cb" else 0)))
            continue
        raise ValueError(f"unparsed line: {ln!r}")
    if stack is not None:
        raise ValueError("unterminated if")
    return ops


# ====================================================================================== exact branch DM simulator
_IDX = np.arange(32)
_BIT = [((_IDX >> q) & 1) for q in range(5)]
_SX = 0.5 * np.array([[1 + 1j, 1 - 1j], [1 - 1j, 1 + 1j]])
_X = np.array([[0, 1], [1, 0]], dtype=complex)


def _full1(U, q):
    """32x32 matrix of a 1-qubit unitary on local qubit q (basis index bit q = qubit q)."""
    M = np.zeros((32, 32), dtype=complex)
    for i in range(32):
        bi = (i >> q) & 1
        for b in (0, 1):
            j = (i & ~(1 << q)) | (b << q)
            M[j, i] += U[b, bi]
    return M


_FULL = {(g, q): _full1(U, q) for g, U in (("sx", _SX), ("x", _X)) for q in range(5)}


class Sim:
    """Exact per-record density matrices, SPEC section 6 additive model:
    sx/x: unitary, then 1Q depolarising with Pauli probability 1.5 e1 (lambda = 2 e1 towards I/2), then T1/T2
    relaxation for t1q; rz: virtual (no time, no error); cz: idle relaxation of both qubits to the later clock, CZ,
    2Q depolarising with Pauli probability 1.25 e2 (lambda = 4/3 e2 towards I/4), relaxation t2q on both;
    measure: projective, record flipped with e_ro, t_meas added to the qubit clock without relaxation;
    if on a just-measured bit: idle t_ff first; body on the 1-branches (gate noise), relaxation of the body duration
    on the 0-branches."""

    def __init__(self, s):
        self.s = s
        self.rho = np.zeros((1, 32, 32), dtype=complex)
        self.rho[0, 0, 0] = 1.0
        self.rec = np.zeros(1, dtype=np.int64)
        self.t = [0.0] * 5
        self.bit_t = {}
        self.lam1 = 2.0 * s["e1"]
        self.lam2 = (4.0 / 3.0) * s["e2"]

    # ---- channels (index-array form)
    def relax(self, q, dt, sel=None):
        if dt <= 0:
            return
        g = 1.0 - math.exp(-dt / self.s["T1"])
        coh = math.exp(-dt / self.s["T2"])
        R = self.rho if sel is None else self.rho[sel]
        b = _BIT[q]
        i1 = _IDX | (1 << q)
        F = np.where((b[:, None] == 0) & (b[None, :] == 0), 1.0,
                     np.where((b[:, None] == 1) & (b[None, :] == 1), 1.0 - g, coh))
        m00 = ((b[:, None] == 0) & (b[None, :] == 0)).astype(float)
        out = R * F[None] + g * R[:, i1[:, None], i1[None, :]] * m00[None]
        if sel is None:
            self.rho = out
        else:
            self.rho[sel] = out

    def dep1(self, q, sel=None):
        lam = self.lam1
        if lam == 0:
            return
        R = self.rho if sel is None else self.rho[sel]
        b = _BIT[q]
        i0 = _IDX & ~(1 << q)
        i1 = _IDX | (1 << q)
        same = (b[:, None] == b[None, :]).astype(float)
        T = 0.5 * (R[:, i0[:, None], i0[None, :]] + R[:, i1[:, None], i1[None, :]]) * same[None]
        out = (1.0 - lam) * R + lam * T
        if sel is None:
            self.rho = out
        else:
            self.rho[sel] = out

    def dep2(self, a, c):
        lam = self.lam2
        if lam == 0:
            return
        R = self.rho
        same = ((_BIT[a][:, None] == _BIT[a][None, :]) & (_BIT[c][:, None] == _BIT[c][None, :])).astype(float)
        T = 0.0
        for va in (0, 1):
            for vc in (0, 1):
                ii = (_IDX & ~(1 << a) & ~(1 << c)) | (va << a) | (vc << c)
                T = T + R[:, ii[:, None], ii[None, :]]
        self.rho = (1.0 - lam) * R + lam * 0.25 * T * same[None]

    def unitary1(self, g, q, sel=None):
        U = _FULL[(g, q)]
        if sel is None:
            self.rho = U @ self.rho @ U.conj().T
        else:
            self.rho[sel] = U @ self.rho[sel] @ U.conj().T

    def rz(self, q, th, sel=None):
        z = np.where(_BIT[q] == 0, 1.0, -1.0)
        ph = np.exp(-0.5j * th * z)
        F = ph[:, None] * ph.conj()[None, :]
        if sel is None:
            self.rho = self.rho * F[None]
        else:
            self.rho[sel] = self.rho[sel] * F[None]

    def cz(self, a, c):
        t0 = max(self.t[a], self.t[c])
        self.relax(a, t0 - self.t[a])
        self.relax(c, t0 - self.t[c])
        s = np.where((_BIT[a] & _BIT[c]) == 1, -1.0, 1.0)
        self.rho = self.rho * (s[:, None] * s[None, :])[None]
        self.dep2(a, c)
        self.relax(a, self.s["t2q"])
        self.relax(c, self.s["t2q"])
        self.t[a] = self.t[c] = t0 + self.s["t2q"]

    def gate1(self, op, sel=None):
        if op[0] == "rz":
            self.rz(op[1], op[2], sel)
            return 0.0
        self.unitary1(op[0], op[1], sel)
        self.dep1(op[1], sel)
        self.relax(op[1], self.s["t1q"], sel)
        return self.s["t1q"]

    def measure(self, q, bit):
        e = self.s["e_ro"]
        b = _BIT[q]
        m0 = (b[:, None] == 0) & (b[None, :] == 0)
        m1 = (b[:, None] == 1) & (b[None, :] == 1)
        R0 = self.rho * m0[None]
        R1 = self.rho * m1[None]
        self.rho = np.concatenate([(1 - e) * R0 + e * R1, e * R0 + (1 - e) * R1], axis=0)
        self.rec = np.concatenate([self.rec, self.rec | (1 << bit)])
        self.t[q] += self.s["t_meas"]
        self.bit_t[bit] = self.t[q]

    def cond(self, bit, body):
        qs = {op[1] for op in body}
        if len(qs) != 1:
            raise ValueError("conditional body must act on one qubit")
        q = qs.pop()
        bt = self.bit_t[bit]
        if abs(bt - self.t[q]) < 1e-15:              # measured immediately before: feed-forward latency
            t0 = max(self.t[q], bt + self.s["t_ff"])
        else:
            t0 = self.t[q]
        self.relax(q, t0 - self.t[q])
        sel1 = ((self.rec >> bit) & 1) == 1
        dur = 0.0
        if sel1.any():
            for op in body:
                dur += self.gate1(op, sel1)
        else:
            dur = sum(self.s["t1q"] for op in body if op[0] != "rz")
        if (~sel1).any() and dur > 0:
            self.relax(q, dur, ~sel1)
        self.t[q] = t0 + dur

    def run(self, ops):
        for op in ops:
            k = op[0]
            if k == "cz":
                self.cz(op[1], op[2])
            elif k in ("rz", "sx", "x"):
                d = self.gate1(op)
                self.t[op[1]] += d
            elif k == "m":
                self.measure(op[1], op[2])
            elif k == "if":
                self.cond(op[1], op[2])
            else:
                raise ValueError(op)
        return self

    def law(self):
        """P over cells x = 16 u + v (u = ca bits, v = cb bits)."""
        tr = np.real(np.einsum("bii->b", self.rho))
        P = np.zeros(256)
        x = 16 * (self.rec & 15) + (self.rec >> 4)
        np.add.at(P, x, tr)
        return P

    def duration(self):
        return max(self.t)


def exact_law(ops, setting):
    s = SETTINGS[setting] if isinstance(setting, str) else setting
    sim = Sim(s).run(ops)
    return sim.law(), sim.duration(), float(np.real(np.einsum("bii->", sim.rho)))


NOISELESS = dict(e1=0.0, e2=0.0, e_ro=0.0, T1=1e300, T2=1e300, t2q=68e-9, t1q=32e-9, t_meas=0.6e-6, t_ff=0.6e-6)


# ====================================================================================== ideal / visibility laws
def fejer_prod(M, x):
    """F_M(x) via the product formula prod_{j < log2 M} cos^2(pi 2^j x)."""
    x = np.asarray(x, float)
    out = np.ones_like(x)
    for j in range(int(round(math.log2(M)))):
        out = out * np.cos(np.pi * (2 ** j) * x) ** 2
    return out


def ideal_law(d, r=11, M=16):
    k = np.arange(r)
    u = np.arange(M)
    A = fejer_prod(M, k[:, None] / r - u[None, :] / M)            # (r, 16)
    B = fejer_prod(M, ((k * d) % r)[:, None] / r - u[None, :] / M)
    return (A.T @ B / r).ravel()                                  # index 16 u + v


def stage_kernel(V, phi, m=4):
    M = 1 << m
    u = np.arange(M)
    out = np.ones((len(phi), M))
    for s in range(m):
        out *= 0.5 * (1 + V[s] * np.cos(2 * np.pi * (2 ** (m - 1 - s)) * (np.asarray(phi)[:, None] - u[None, :] / M)))
    return out


def vis_law(j, Va, Vb, r=11):
    k = np.arange(r)
    A = stage_kernel(Va, k / r)
    B = stage_kernel(Vb, ((k * j) % r) / r)
    return (A.T @ B / r).ravel()


# ====================================================================================== rule S v3 (own)
class RuleS3:
    def __init__(self, prereg_path=os.path.join(R6, "w9_rules3", "prereg_rule_s_v3.json"),
                 expected_sha="f579e5e86a787014c5846b6491b0872a82f5faac54503eede167866f5a7d297d",
                 design="H-direct/T5/(4,4)"):
        if sha256_file(prereg_path) != expected_sha:
            raise RuntimeError("prereg sha256 mismatch")
        cfg = json.load(open(prereg_path))["rule"]
        self.alpha1, self.alpha2 = float(cfg["alpha1"]), float(cfg["alpha2"])
        self.thr1, self.thr2 = math.log(1 / self.alpha1), math.log(1 / self.alpha2)
        V = cfg["designs"][design]
        self.Va, self.Vb = np.array(V["Va"]), np.array(V["Vb"])
        st = cfg["statistic"]
        assert st["family"] == "llr_etamix" and st["center"] == "uniform" and st["model"] == "vis"
        eta0 = float(st["eta0"])
        self.mvis = np.array([vis_law(j, self.Va, self.Vb) for j in range(1, 11)])          # (10, 256)
        F = np.log(eta0 * self.mvis + (1 - eta0) / 256.0).reshape(10, 16, 16)
        F = F - F.mean(2, keepdims=True) - F.mean(1, keepdims=True) + F.mean((1, 2), keepdims=True)
        self.f = F.reshape(10, 256)
        tg = cfg["theta_grid"]
        assert tg["kind"] == "geometric"
        K = int(tg["K"])
        self.theta = np.array([tg["lo"] * (tg["hi"] / tg["lo"]) ** (i / (K - 1)) for i in range(K)])
        self.logw = np.full(K, -math.log(K))
        rows, self.b = [], np.zeros((10, 10))
        for j in range(10):
            for i in range(10):
                if i == j:
                    continue
                Y = self.f[j] - self.f[i]
                bji = float(np.max(self.f[i] - self.f[j]))
                self.b[j, i] = bji
                Yn = Y / bji
                rows.append(np.log1p(self.theta[:, None] * Yn[None, :]))
        self.LT = np.concatenate(rows, axis=0)                                            # (90 * K, 256)
        self.K = K
        ind = cfg["independence"]
        self.num, self.den = int(ind["split"]["num"]), int(ind["split"]["den"])
        self.tie = float(ind["d0_key_selection"]["tie_rel_tol"])
        comps = ind["components"]
        self.comp_bg = [c["background"] for c in comps]
        self.eps = [float(c["eps"]) for c in comps]
        self.pseudo = [float(c["smooth_pseudocounts"]) for c in comps]
        P1 = ideal_law(1).reshape(16, 16)
        self.ref_a, self.ref_b = P1.sum(1), P1.sum(0)

    # ---------------- pair tests
    def pair_min(self, full):
        """full (T, 256) -> Lmin (T, 10) = min_i log E_ji."""
        S = np.asarray(full, float) @ self.LT.T                                          # (T, 90 K)
        S = S.reshape(len(S), 90, self.K) + self.logw
        m = S.max(2, keepdims=True)
        L = (m[..., 0] + np.log(np.exp(S - m).sum(2))).reshape(len(S), 10, 9)
        return L.min(2)

    # ---------------- independence
    @staticmethod
    def eta_profile(c0, B, Mj, iters=200):
        """argmax_{eta in [0,1]} sum c0 log(B + eta (Mj - B)); c0 (T,256), B (T,256), Mj (10,256) -> eta, ll (T,10).
        Bisection on the (decreasing) score until the bracket is below 1e-15 (iters cap)."""
        D = Mj[None, :, :] - B[:, None, :]                                               # (T,10,256)
        c = c0[:, None, :]

        def score(e):
            return (c * D / (B[:, None, :] + e[..., None] * D)).sum(2)

        T = c0.shape[0]
        lo, hi = np.zeros((T, 10)), np.ones((T, 10))
        s0, s1 = score(lo), score(hi)
        for _ in range(iters):
            mid = 0.5 * (lo + hi)
            g = score(mid)
            lo = np.where(g > 0, mid, lo)
            hi = np.where(g > 0, hi, mid)
            if np.max(hi - lo) < 1e-15:
                break
        eta = 0.5 * (lo + hi)
        eta = np.where(s0 <= 0, 0.0, np.where(s1 >= 0, 1.0, eta))
        ll = (c * np.log(B[:, None, :] + eta[..., None] * D)).sum(2)
        return eta, ll

    def log_EI(self, d0, d1):
        d0 = np.asarray(d0, float)
        d1 = np.asarray(d1, float)
        T = d0.shape[0]
        n0, n1 = d0.sum(1), d1.sum(1)
        comps = []
        for bgk, eps, s in zip(self.comp_bg, self.eps, self.pseudo):
            if bgk == "uniform":
                B = np.full((T, 256), 1 / 256.0)
            else:
                C0 = d0.reshape(T, 16, 16)
                pa = (C0.sum(2) + s * self.ref_a) / (n0 + s)[:, None]
                pb = (C0.sum(1) + s * self.ref_b) / (n0 + s)[:, None]
                B = (pa[:, :, None] * pb[:, None, :]).reshape(T, 256)
            eta, ll = self.eta_profile(d0, B, self.mvis)
            Lmax = ll.max(1, keepdims=True)
            tol = self.tie * np.maximum(1.0, np.abs(Lmax))
            tied = ll >= Lmax - tol
            k0 = np.argmax(tied, axis=1)                                                  # smallest tied key
            e = eta[np.arange(T), k0]
            Q = (1 - eps) * (B + e[:, None] * (self.mvis[k0] - B)) + eps / 256.0
            comps.append((d1 * np.log(Q)).sum(1))
        num = np.logaddexp(comps[0], comps[1]) - math.log(2.0)
        C1 = d1.reshape(T, 16, 16)
        a1, b1 = C1.sum(2), C1.sum(1)
        with np.errstate(divide="ignore", invalid="ignore"):
            den = np.where(a1 > 0, a1 * np.log(a1 / n1[:, None]), 0).sum(1) + \
                np.where(b1 > 0, b1 * np.log(b1 / n1[:, None]), 0).sum(1)
        return num - den

    def decide(self, d0, d1):
        """d0, d1 (T,256) -> dict(cert (T,) bool, key (T,) 1..10 or 0, dhat, npass, Lmin, LI)."""
        d0 = np.asarray(d0, float)
        d1 = np.asarray(d1, float)
        Lm = self.pair_min(d0 + d1)
        passes = Lm >= self.thr1
        npass = passes.sum(1)
        dhat = np.argmax(Lm, axis=1)
        LI = self.log_EI(d0, d1)
        cert = (npass == 1) & passes[np.arange(len(Lm)), dhat] & (LI >= self.thr2)
        return dict(cert=cert, key=np.where(cert, dhat + 1, 0), dhat=dhat + 1, npass=npass, Lmin=Lm, LI=LI,
                    passes=passes)


# ====================================================================================== table-level helpers
def split_mask(N, num=2, den=8):
    return (np.arange(N) % den) < num


def counts_split(cells, num=2, den=8):
    m = split_mask(cells.shape[-1], num, den)
    return (np.apply_along_axis(np.bincount, -1, cells[..., m], minlength=256),
            np.apply_along_axis(np.bincount, -1, cells[..., ~m], minlength=256))


def bincount_rows(cells):
    """cells (T, N) ints in 0..255 -> (T, 256) counts."""
    T = cells.shape[0]
    off = (np.arange(T) * 256)[:, None]
    return np.bincount((cells + off).ravel(), minlength=256 * T).reshape(T, 256)


def order_guard_rows(cells, z=8.0, frac=0.01):
    """Vectorised order guard on (T, N) row-ordered tables -> flag (T,) and max margin (T,)."""
    T, N = cells.shape
    flag = np.zeros(T, bool)
    marg = np.full(T, -np.inf)
    for arr in (cells, cells >> 4, cells & 15):
        A = (arr[:, 1:] == arr[:, :-1]).sum(1)
        c = bincount_rows(arr).astype(float)
        E = (c * (c - 1)).sum(1) / N
        thr = E + z * np.sqrt(E + 1.0) + frac * N
        flag |= A > thr
        marg = np.maximum(marg, A - thr)
    return flag, marg


def pattern_cell(bits):
    b = [int(c) for c in bits]
    return 16 * sum(b[i] << i for i in range(4)) + sum(b[4 + i] << i for i in range(4))


def inv11(k):
    return pow(int(k), -1, 11)


def kat_verdict(cert_key, k):
    if cert_key == k:
        return "PASS"
    if cert_key and cert_key == inv11(k):
        return "SWAP_ALARM"
    if cert_key:
        return "PIPELINE_ERROR"
    return "NOT_CERTIFIED"


def kfg_logE(d0, d1, lams=(0.1, 0.3, 0.5, 0.8)):
    """KF-G as in the registration text (kf_g.statistic)."""
    d0 = np.asarray(d0, float)
    d1 = np.asarray(d1, float)
    T = d0.shape[0]
    n0, n1 = d0.sum(1), d1.sum(1)
    C0 = d0.reshape(T, 16, 16)
    emp = (d0 + 0.5) / (n0 + 128)[:, None]
    pa = (C0.sum(2) + 0.5) / (n0 + 8)[:, None]
    pb = (C0.sum(1) + 0.5) / (n0 + 8)[:, None]
    prod = (pa[:, :, None] * pb[:, None, :]).reshape(T, 256)
    terms = np.stack([(d1 * np.log(l * emp + (1 - l) * prod)).sum(1) for l in lams], 1)
    m = terms.max(1)
    num = m + np.log(np.mean(np.exp(terms - m[:, None]), 1))
    C1 = d1.reshape(T, 16, 16)
    a1, b1 = C1.sum(2), C1.sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        den = np.where(a1 > 0, a1 * np.log(a1 / n1[:, None]), 0).sum(1) + \
            np.where(b1 > 0, b1 * np.log(b1 / n1[:, None]), 0).sum(1)
    return num - den


# pre-job statistics from the registration definitions
def _bits_of_cell(x):
    u, v = x >> 4, x & 15
    return [(u >> i) & 1 for i in range(4)] + [(v >> i) & 1 for i in range(4)]


_CELLBITS = np.array([_bits_of_cell(x) for x in range(256)])


def prejob_vectors():
    u, v = np.arange(256) >> 4, np.arange(256) & 15
    leak = (np.isin(u, [8, 12, 14, 15]) & (v == 15)).astype(int)

    def iso(pattern, cycles):
        e = _CELLBITS ^ np.array([int(c) for c in pattern])
        out = np.zeros(256, int)
        for i in cycles:
            out += ((e[:, i] == 1) & (e[:, i - 1] == 0) & (e[:, i + 1] == 0)).astype(int)
        return out

    return dict(S_leak=leak, S_q0=iso("00000000", range(1, 7)), S_q1=iso("10101010", (1, 3, 5)))


# ====================================================================================== PUB order (own)
PO_DOMAIN = b"r6-campaign-v4.1|job-B-pub-order|v1"


def po_ids_digest(ids):
    return hashlib.sha256(json.dumps([str(i) for i in ids], separators=(",", ":")).encode()).hexdigest()


def po_commit(seed_hex, ids):
    return hashlib.sha256(PO_DOMAIN + b"|commit|" + po_ids_digest(ids).encode() + b"|" + bytes.fromhex(seed_hex)
                          ).hexdigest()


def po_below(key, n, i):
    lim = (1 << 64) - ((1 << 64) % n)
    ctr = 0
    while True:
        w = hmac.new(key, PO_DOMAIN + b"|draw|" + str(i).encode() + b"|" + str(ctr).encode(), hashlib.sha256).digest()
        for k in range(4):
            x = int.from_bytes(w[8 * k:8 * k + 8], "big")
            if x < lim:
                return x % n
        ctr += 1


def po_order(seed_hex, ids):
    key = bytes.fromhex(seed_hex)
    out = list(ids)
    for i in range(len(out) - 1, 0, -1):
        j = po_below(key, i + 1, i)
        out[i], out[j] = out[j], out[i]
    return out


def po_verify(seed_hex, commit_hex, ids, submitted, returned):
    rs = []
    if po_commit(seed_hex, ids) != commit_hex:
        rs.append("COMMIT")
    if sorted(submitted) != sorted(ids):
        rs.append("IDSET")
    elif list(submitted) != po_order(seed_hex, ids):
        rs.append("ORDER")
    if list(returned) != list(submitted):
        rs.append("RETURNED")
    return rs


# ====================================================================================== v4.2 rules (own)
def rule_a(C):
    """C: sequence of certified keys (0 = none) per target -> (C', blocked mask, duplicate keys)."""
    C = list(int(c) for c in C)
    mult = {}
    for c in C:
        if c:
            mult[c] = mult.get(c, 0) + 1
    dup = {k for k, m in mult.items() if m >= 2}
    Cp = [0 if c in dup else c for c in C]
    return Cp, [c in dup for c in C], sorted(dup)


def outcome_v42(C, sigma):
    """Per-target statuses and campaign outcome of a valid Job B after rule (a) (registration outcome_table)."""
    Cp, blk, dup = rule_a(C)
    st = []
    for c, cp, b, s in zip(C, Cp, blk, sigma):
        if b:
            st.append("BLOCKED_DUPLICATE")
        elif cp == 0:
            st.append("NOT_CERTIFIED")
        elif cp == s:
            st.append("CERTIFIED_CORRECT")
        else:
            st.append("FALSE_CERTIFICATION")
    nok = st.count("CERTIFIED_CORRECT")
    nfl = st.count("FALSE_CERTIFICATION")
    n = len(C)
    if nfl:
        out = "failure-false-certification"
    elif nok == n:
        out = "success"
    elif nok:
        out = "partial (DUPLICATE_KEY)" if any(blk) else "partial"
    else:
        out = "no-conclusion"
    fr = sum(1 for c, b, s in zip(C, blk, sigma) if b and c != s)
    cr = sum(1 for c, b, s in zip(C, blk, sigma) if b and c == s)
    return dict(Cp=Cp, status=st, outcome=out, n_correct=nok, n_false=nfl, n_blocked=sum(blk), dup=bool(dup),
                n_false_removed=fr, n_correct_removed=cr)


def esym(ms):
    e = [1] + [0] * len(ms)
    for m in ms:
        for j in range(len(ms), 0, -1):
            e[j] += e[j - 1] * m
    return e


def null_counts_rook(c, n=10):
    """N_h, h = 0..n, by rook numbers r_j = e_j(m) and binomial inversion (THEOREM_v4_2 (B2.4)-(B2.6))."""
    ms = [sum(1 for x in c if x == k) for k in range(1, n + 1)]
    r = esym(ms)
    return [sum((-1) ** (j - h) * math.comb(j, h) * r[j] * math.factorial(n - j) for j in range(h, n + 1))
            for h in range(n + 1)]


def null_counts_ryser_gray(c, n=10):
    """N_h by Ryser's formula with a Gray-code walk over column subsets (own variant): per(A) =
    (-1)^n sum_S (-1)^{|S|} prod_i rowsum_i(S); A[i][k] = x if c_i == k + 1 else 1; polynomial arithmetic in x."""
    col = [(x - 1) if x else -1 for x in c]
    # row sums are (a_i + b_i x): a_i = #cols in S that are not col_i, b_i = [col_i in S]
    total = [0] * (n + 1)
    inS = [False] * n
    size = 0
    for g in range(1, 1 << n):
        # Gray code: flip bit position of lowest set bit of g
        k = (g & -g).bit_length() - 1
        inS[k] = not inS[k]
        size += 1 if inS[k] else -1
        poly = [1]
        for ci in col:
            b = 1 if (ci >= 0 and inS[ci]) else 0
            a = size - b
            nxt = [0] * (len(poly) + 1)
            for d, v in enumerate(poly):
                if v:
                    nxt[d] += v * a
                    nxt[d + 1] += v * b
            poly = nxt
        sgn = -1 if ((n - size) % 2) else 1
        for d, v in enumerate(poly):
            if d <= n:
                total[d] += sgn * v
    return total


_PCACHE = {}


def pvalue_exact(Cp, sigma, n=10):
    """Exact p = #{s : M(Cp, s) >= M_obs} / n!; both methods must agree and sum to n!, else 'NOT COMPUTED'."""
    M = sum(1 for c, s in zip(Cp, sigma) if c and c == s)
    keycls = tuple(sorted((sum(1 for x in Cp if x == k) for k in range(1, n + 1)), reverse=True))
    if keycls not in _PCACHE:
        a = null_counts_rook(Cp, n)
        b = null_counts_ryser_gray(Cp, n)
        ok = a == b and sum(a) == math.factorial(n) and min(a) >= 0
        _PCACHE[keycls] = (a if ok else None)
    N = _PCACHE[keycls]
    r = sum(1 for c in Cp if c)
    if N is None:
        return dict(M=M, r=r, p="NOT COMPUTED", p_frac=None, p_float=None)
    tail = sum(N[M:])
    p = Fraction(tail, math.factorial(n))
    return dict(M=M, r=r, p=f"{p.numerator}/{p.denominator}", p_frac=p, p_float=float(p))


# ====================================================================================== R5 budget model
def r5_usage(pubs, model, overhead_per_pub=True):
    """pubs: list of (shots, duration_s); model: dict(overhead_s, rep_delay_s)."""
    ov = model["overhead_s"] * (len(pubs) if overhead_per_pub else 1)
    return ov + sum(n * (model["rep_delay_s"] + d) for n, d in pubs)


def schedule_duration(ops, s):
    """Timing-only pass with the same clock rules as Sim (no density matrices)."""
    t = [0.0] * 5
    bit_t = {}
    for op in ops:
        k = op[0]
        if k == "cz":
            t0 = max(t[op[1]], t[op[2]]) + s["t2q"]
            t[op[1]] = t[op[2]] = t0
        elif k in ("sx", "x"):
            t[op[1]] += s["t1q"]
        elif k == "m":
            t[op[1]] += s["t_meas"]
            bit_t[op[2]] = t[op[1]]
        elif k == "if":
            q = op[2][0][1]
            bt = bit_t[op[1]]
            t0 = max(t[q], bt + s["t_ff"]) if abs(bt - t[q]) < 1e-15 else t[q]
            t[q] = t0 + sum(s["t1q"] for o in op[2] if o[0] != "rz")
    return max(t)
