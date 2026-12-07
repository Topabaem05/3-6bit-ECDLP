"""h3lib.py -- V-eval4 / H3: independent implementation of the campaign v4.1 protocol (simulation only).

Written for this verification.  Imports numpy and the standard library only; NO producer module is imported here
(producer code is imported only by the comparison scripts e2_*.py, never by the protocol code).

Contents
  parse_qasm        own regex parser for the OpenQASM-3 subset of the delivered circuits
  SCEN              SPEC section 6 / 8 noise settings (+ W5 x_f degradation) -- ASSUMPTIONS
  BranchSim         own exact branch density-matrix simulator with the SPEC section 6 (dmsim) noise semantics,
                    written with partial-trace / element-wise channel formulas (no superoperator tensors)
  ideal_law         own Fejer formula
  RuleS             own rule S v3 (THEOREM.md 0.0-0.1, THEOREM_v4 1, prereg v3 constants read from the file)
  kfg_log_e         own KF-G (campaign_v4_1.json kf_g block)
  order_guard_*     own row-order guard (campaign order_guard block)
  PubOrder          own Job B PUB-order randomisation (job_b_pub_order block)
  prejob_*          own pre-job statistics (calibration_prejob block)
No file-ID -> key mapping is ever written by this module.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import math
import os
import re

import numpy as np

R6 = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
CAMPAIGN_REL = "w13_campaign_v4_1/campaign_v4_1.json"
CAMPAIGN_SHA_START = "ef50bd3bdf0bb0cd68f60a208567c87181887bc99ba0879d20271517f4a56487"
PREREG_REL = "w9_rules3/prereg_rule_s_v3.json"
PHYS_T5 = (2, 3, 4, 16, 23)          # local qubit 0..4 (SPEC section 3); control $3 = local 1
R = 11
NC = 256


def sha256_file(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def load_campaign(expected=CAMPAIGN_SHA_START):
    p = os.path.join(R6, CAMPAIGN_REL)
    with open(p, "rb") as fh:
        raw = fh.read()
    got = hashlib.sha256(raw).hexdigest()
    if expected is not None and got != expected:
        raise RuntimeError(f"campaign_v4_1.json sha256 {got} != expected {expected}")
    return json.loads(raw.decode("utf-8")), got


def load_prereg(campaign):
    p = os.path.join(R6, PREREG_REL)
    got = sha256_file(p)
    if got != campaign["rule"]["prereg_sha256"]:
        raise RuntimeError("prereg sha256 differs from the registration pin")
    with open(p) as fh:
        return json.load(fh)


def inv11(k):
    return pow(int(k), -1, R)


# ============================================================================== QASM parser (own)
_P_RZ = re.compile(r"^rz\(\s*([-+]?[0-9.]+(?:[eE][-+]?[0-9]+)?)\s*\)\s+\$(\d+)\s*;$")
_P_SX = re.compile(r"^sx\s+\$(\d+)\s*;$")
_P_X = re.compile(r"^x\s+\$(\d+)\s*;$")
_P_CZ = re.compile(r"^cz\s+\$(\d+)\s*,\s*\$(\d+)\s*;$")
_P_M = re.compile(r"^measure\s+\$(\d+)\s*->\s*(ca|cb)\[(\d)\]\s*;$")
_P_IF = re.compile(r"^if\s*\(\s*(ca|cb)\[(\d)\]\s*(?:==\s*true\s*)?\)\s*\{$")


def _bit(reg, i):
    i = int(i)
    if not 0 <= i < 4:
        raise ValueError("bit index")
    return i + (4 if reg == "cb" else 0)


def parse_qasm(text, phys=PHYS_T5):
    """-> list of ops: ('rz', q, th) ('sx', q) ('x', q) ('cz', a, b) ('meas', q, bit) ('if', bit, [ops]).
    q are local indices 0..4 (phys order); bit = record bit (ca[i] -> i, cb[i] -> 4+i)."""
    loc = {p: i for i, p in enumerate(phys)}
    lines = [ln.split("//")[0].strip() for ln in text.splitlines()]
    lines = [ln for ln in lines if ln]
    if not lines[0].startswith("OPENQASM 3"):
        raise ValueError("not OpenQASM 3")
    body = []
    seen_regs = set()
    for ln in lines[1:]:
        if ln.startswith("include "):
            continue
        m = re.match(r"^bit\[4\]\s+(ca|cb)\s*;$", ln)
        if m:
            seen_regs.add(m.group(1))
            continue
        body.append(ln)
    if seen_regs != {"ca", "cb"}:
        raise ValueError("registers")

    def one(ln):
        m = _P_RZ.match(ln)
        if m:
            return ("rz", loc[int(m.group(2))], float(m.group(1)))
        m = _P_SX.match(ln)
        if m:
            return ("sx", loc[int(m.group(1))])
        m = _P_X.match(ln)
        if m:
            return ("x", loc[int(m.group(1))])
        m = _P_CZ.match(ln)
        if m:
            a, b = loc[int(m.group(1))], loc[int(m.group(2))]
            if a == b:
                raise ValueError("cz on one qubit")
            return ("cz", a, b)
        m = _P_M.match(ln)
        if m:
            return ("meas", loc[int(m.group(1))], _bit(m.group(2), m.group(3)))
        raise ValueError(f"unparsed line: {ln!r}")

    ops, k = [], 0
    while k < len(body):
        ln = body[k]
        m = _P_IF.match(ln)
        if m:
            b = _bit(m.group(1), m.group(2))
            inner = []
            k += 1
            while body[k] != "}":
                inner.append(one(body[k]))
                k += 1
            if not inner:
                raise ValueError("empty if body")
            ops.append(("if", b, inner))
        else:
            ops.append(one(ln))
        k += 1
    return ops


def op_stats(ops):
    n = dict(cz=0, sx=0, x=0, rz=0, meas=0, ifs=0)
    for o in ops:
        if o[0] == "if":
            n["ifs"] += 1
            for p in o[2]:
                n[p[0]] += 1
        else:
            n[o[0]] += 1
    return n


# ============================================================================== noise settings (ASSUMPTIONS)
_KM = dict(e2=2.0e-3, e1=2.5e-4, e_ro=1.5e-2, T1=265e-6, T2=136e-6, t2q=68e-9, t1q=32e-9, t_meas=0.6e-6, t_ff=0.6e-6)
SCEN = {
    "K-median": dict(_KM),
    "K-layered": dict(_KM, e2=3.35e-3),
    "K-good": dict(_KM, e2=1.0e-3, e1=2.0e-4, e_ro=1.0e-2, T1=300e-6, T2=200e-6),
    "K-slow": dict(_KM, t_meas=1.6e-6, t_ff=2.0e-6),
    "K-mcm3": dict(_KM, e_ro=3e-2),
    "K-mcm5": dict(_KM, e_ro=5e-2),
}
for _f in (1.5, 2.0, 2.5):   # x_f (W5 definition, SPEC_v4 H3 wording): e1, e2, e_ro x f (e_ro <= 0.5); T1, T2 / f
    SCEN[f"K-median-x{_f:g}"] = dict(_KM, e1=_KM["e1"] * _f, e2=_KM["e2"] * _f, e_ro=min(0.5, _KM["e_ro"] * _f),
                                     T1=_KM["T1"] / _f, T2=_KM["T2"] / _f)
SCEN_ORDER = ["K-median", "K-layered", "K-median-x1.5", "K-good", "K-slow", "K-mcm3", "K-mcm5",
              "K-median-x2", "K-median-x2.5"]

# ============================================================================== simulator (own)
_IDX = np.arange(32)
_SX = 0.5 * np.array([[1 + 1j, 1 - 1j], [1 - 1j, 1 + 1j]])


def _sl(q, rb, cb, extra=None):
    """index tuple into the (B, 2,2,2,2,2, 2,2,2,2,2) view: row bit of qubit q = rb, column bit = cb.
    In the reshape of a 32-index, axis 1 + (4 - q) carries bit q (bit 4 first)."""
    s = [slice(None)] * 11
    s[1 + 4 - q] = rb
    s[6 + 4 - q] = cb
    if extra is not None:
        q2, r2, c2 = extra
        s[1 + 4 - q2] = r2
        s[6 + 4 - q2] = c2
    return tuple(s)


class BranchSim:
    """Exact per-record density matrices.  Noise semantics = SPEC section 6 additive model (as defined by the R1
    dmsim description): rz virtual & error-free; sx/x: unitary -> 1Q uniform Pauli (p = 1.5 e1) -> T1/T2 for t1q;
    cz: idle both qubits to the later one -> CZ -> 2Q uniform Pauli (p = 1.25 e2) -> T1/T2 for t2q on both;
    measure: collapse to the true outcome, record bit flipped with prob e_ro, qubit busy t_meas (no relaxation on it);
    if(bit) right after that bit's measurement on the same qubit: idle until bit time + t_ff, body on record-bit-1
    branches (each non-rz op with its 1Q noise), the other branches relax for the body duration; an 'old' bit has no
    latency.  Per-qubit ASAP clocks; idle relaxation only when a qubit waits.  nz=None: noiseless."""

    def __init__(self, nz=None):
        self.nz = nz
        self.rho = np.zeros((1, 32, 32), dtype=complex)
        self.rho[0, 0, 0] = 1.0
        self.rec = np.zeros(1, dtype=np.int64)
        self.t = [0.0] * 5
        self.bt = {}
        if nz is not None:
            self.p1, self.p2, self.ero = 1.5 * nz["e1"], 1.25 * nz["e2"], nz["e_ro"]
        else:
            self.p1 = self.p2 = self.ero = 0.0

    # ------------------------------------------------------------------ channels on an array (B, 32, 32)
    @staticmethod
    def _unitary1(rho, U, q):
        v = rho.reshape((-1,) + (2,) * 10)
        ar, ac = 1 + 4 - q, 6 + 4 - q
        a0, a1 = np.take(v, 0, axis=ar), np.take(v, 1, axis=ar)
        v = np.stack([U[0, 0] * a0 + U[0, 1] * a1, U[1, 0] * a0 + U[1, 1] * a1], axis=ar)
        b0, b1 = np.take(v, 0, axis=ac), np.take(v, 1, axis=ac)
        Uc = U.conj()
        v = np.stack([b0 * Uc[0, 0] + b1 * Uc[0, 1], b0 * Uc[1, 0] + b1 * Uc[1, 1]], axis=ac)
        return np.ascontiguousarray(v).reshape(rho.shape)

    @staticmethod
    def _rz(rho, q, th):
        ph = np.where((_IDX >> q) & 1, np.exp(0.5j * th), np.exp(-0.5j * th))
        return rho * (ph[:, None] * ph.conj()[None, :])

    @staticmethod
    def _x(rho, q):
        p = _IDX ^ (1 << q)
        return rho[:, p][:, :, p]

    @staticmethod
    def _cz(rho, a, b):
        s = 1.0 - 2.0 * (((_IDX >> a) & 1) & ((_IDX >> b) & 1))
        return rho * (s[:, None] * s[None, :])

    @staticmethod
    def _dep1(rho, p, q):
        """uniform Pauli channel, total Pauli prob p: rho -> (1 - 4p/3) rho + (4p/3) (I/2 x Tr_q rho)."""
        if p <= 0:
            return rho
        lam = 4.0 * p / 3.0
        v = rho.reshape((-1,) + (2,) * 10)
        T = v[_sl(q, 0, 0)] + v[_sl(q, 1, 1)]
        out = (1.0 - lam) * v
        out[_sl(q, 0, 0)] += 0.5 * lam * T
        out[_sl(q, 1, 1)] += 0.5 * lam * T
        return out.reshape(rho.shape)

    @staticmethod
    def _dep2(rho, p, a, b):
        """uniform 2Q Pauli channel (15 non-identity Paulis, total prob p): rho -> (1 - 16p/15) rho + (16p/15) I/4 x Tr_ab."""
        if p <= 0:
            return rho
        lam = 16.0 * p / 15.0
        v = rho.reshape((-1,) + (2,) * 10)
        T = sum(v[_sl(a, i, i, (b, j, j))] for i in (0, 1) for j in (0, 1))
        out = (1.0 - lam) * v
        for i in (0, 1):
            for j in (0, 1):
                out[_sl(a, i, i, (b, j, j))] += 0.25 * lam * T
        return out.reshape(rho.shape)

    def _relax(self, rho, q, dt):
        """amplitude damping (g = 1 - exp(-dt/T1)) + coherence factor exp(-dt/T2), in place on a fresh array."""
        nz = self.nz
        if nz is None or dt <= 1e-15:
            return rho
        g = 1.0 - math.exp(-dt / nz["T1"])
        c = math.exp(-dt / nz["T2"])
        v = rho.reshape((-1,) + (2,) * 10)
        v[_sl(q, 0, 0)] += g * v[_sl(q, 1, 1)]
        v[_sl(q, 1, 1)] *= (1.0 - g)
        v[_sl(q, 0, 1)] *= c
        v[_sl(q, 1, 0)] *= c
        return rho

    def _gate1_on(self, rho, op):
        k, q = op[0], op[1]
        if k == "rz":
            return self._rz(rho, q, op[2]), 0.0
        rho = self._x(rho, q) if k == "x" else self._unitary1(rho, _SX, q)
        if self.nz is None:
            return rho, 0.0
        rho = self._dep1(rho, self.p1, q)
        rho = self._relax(rho.copy(), q, self.nz["t1q"])
        return rho, self.nz["t1q"]

    # ------------------------------------------------------------------ ops
    def gate1(self, op):
        self.rho, dt = self._gate1_on(self.rho, op)
        self.t[op[1]] += dt

    def cz(self, a, b):
        if self.nz is not None:
            t0 = max(self.t[a], self.t[b])
            for q in (a, b):
                dt = t0 - self.t[q]
                if dt > 1e-15:
                    self.rho = self._relax(self.rho, q, dt)
                    self.t[q] = t0
        self.rho = self._cz(self.rho, a, b)
        if self.nz is not None:
            self.rho = self._dep2(self.rho, self.p2, a, b)
            self.rho = self._relax(self.rho, a, self.nz["t2q"])
            self.rho = self._relax(self.rho, b, self.nz["t2q"])
            self.t[a] = self.t[b] = max(self.t[a], self.t[b]) + self.nz["t2q"]

    def meas(self, q, bit):
        one = ((_IDX >> q) & 1).astype(bool)
        k0 = (~one)[:, None] & (~one)[None, :]
        k1 = one[:, None] & one[None, :]
        R0, R1 = self.rho * k0, self.rho * k1
        e = self.ero
        self.rho = np.concatenate([(1.0 - e) * R0 + e * R1, e * R0 + (1.0 - e) * R1], axis=0)
        self.rec = np.concatenate([self.rec, self.rec | (1 << bit)])
        if self.nz is not None:
            self.t[q] += self.nz["t_meas"]
        self.bt[bit] = self.t[q]

    def cond(self, bit, body):
        qs = {o[1] for o in body}
        if len(qs) != 1 or any(o[0] not in ("rz", "sx", "x") for o in body):
            raise ValueError("conditional body must be 1Q ops on one qubit")
        q = qs.pop()
        if self.nz is not None:
            fresh = abs(self.bt[bit] - self.t[q]) < 1e-15
            t0 = max(self.t[q], self.bt[bit] + self.nz["t_ff"]) if fresh else self.t[q]
            dt = t0 - self.t[q]
            if dt > 1e-15:
                self.rho = self._relax(self.rho, q, dt)
            self.t[q] = t0
        m = ((self.rec >> bit) & 1) == 1
        dur = 0.0
        if m.any():
            sub = self.rho[m]
            for o in body:
                sub, d = self._gate1_on(sub, o)
                dur += d
            self.rho[m] = sub
        else:
            dur = sum(self.nz["t1q"] for o in body if o[0] != "rz") if self.nz is not None else 0.0
        if self.nz is not None and dur > 0 and (~m).any():
            self.rho[~m] = self._relax(self.rho[~m], q, dur)
        self.t[q] += dur

    def run(self, ops):
        for o in ops:
            k = o[0]
            if k == "cz":
                self.cz(o[1], o[2])
            elif k in ("rz", "sx", "x"):
                self.gate1(o)
            elif k == "meas":
                self.meas(o[1], o[2])
            elif k == "if":
                self.cond(o[1], o[2])
            else:
                raise ValueError(o)
        return self

    def law_cells(self):
        """P(x), x = 16 u + v, u = record bits 0..3 (ca), v = record bits 4..7 (cb)."""
        tr = np.real(np.einsum("bii->b", self.rho))
        prec = np.zeros(256)
        np.add.at(prec, self.rec, tr)
        r = np.arange(256)
        cells = 16 * (r & 15) + (r >> 4)
        P = np.zeros(256)
        P[cells] = prec
        return P

    def duration(self):
        return max(self.t)


def exact_law(ops, nz):
    s = BranchSim(nz).run(ops)
    P = s.law_cells()
    return P, s.duration(), float(np.max(np.abs(np.imag(np.einsum("bii->b", s.rho)))))


# ============================================================================== ideal laws (own)
def fejer(M, x):
    x = np.asarray(x, dtype=float)
    s = np.sin(np.pi * x)
    out = np.ones_like(x)
    nzm = np.abs(s) > 1e-12
    out[nzm] = (np.sin(np.pi * M * x[nzm]) / (M * s[nzm])) ** 2
    return out


def ideal_law(d, M=16):
    k = np.arange(R)[:, None]
    u = np.arange(M)[None, :]
    A = fejer(M, k / R - u / M)                       # (11, 16)
    Bm = fejer(M, ((k * d) % R) / R - u / M)          # (11, 16)
    return (A.T @ Bm / R).ravel()                     # x = 16 u + v


def pattern_cell(bits):
    b = [int(c) for c in bits]
    return 16 * sum(b[i] << i for i in range(4)) + sum(b[4 + i] << i for i in range(4))


# ============================================================================== rule S v3 (own)
def _lse(a, axis):
    m = np.max(a, axis=axis, keepdims=True)
    return np.squeeze(m, axis=axis) + np.log(np.sum(np.exp(a - m), axis=axis))


def _xlogx_n(c, n):
    c = np.asarray(c, float)
    with np.errstate(divide="ignore", invalid="ignore"):
        t = np.where(c > 0, c * np.log(np.where(c > 0, c, 1.0) / n[:, None]), 0.0)
    return t.sum(1)


def vis_laws(Va, Vb, M=16):
    """m^vis_j (10, 256): (1/11) sum_k A_Va(u | k/11) A_Vb(v | k j / 11), A_V(u|phi) = prod_s 1/2 (1 + V_s cos(2 pi
    2^(m-1-s) (phi - u/M)))  (THEOREM.md 0.1; stage s = 0 measured first)."""
    m = int(round(math.log2(M)))

    def A(phi, V):
        u = np.arange(M)[None, :]
        out = np.ones((len(phi), M))
        for s in range(m):
            out = out * 0.5 * (1.0 + V[s] * np.cos(2.0 * np.pi * (2 ** (m - 1 - s)) * (phi[:, None] - u / M)))
        return out

    k = np.arange(R)
    Aa = A(k / R, Va)
    return np.array([(Aa.T @ A(((k * j) % R) / R, Vb) / R).ravel() for j in range(1, 11)])


class RuleS:
    def __init__(self, prereg, design="H-direct/T5/(4,4)"):
        rule = prereg["rule"]
        assert prereg["version"] == 3 and rule["geometry"]["r"] == 11 and rule["geometry"]["ma"] == 4
        dv = rule["designs"][design]
        self.Va, self.Vb = np.array(dv["Va"], float), np.array(dv["Vb"], float)
        self.thr1 = math.log(1.0 / float(rule["alpha1"]))
        self.thr2 = math.log(1.0 / float(rule["alpha2"]))
        st = rule["statistic"]
        assert st["family"] == "llr_etamix" and st["center"] == "uniform" and st["model"] == "vis"
        assert st["Va"] == "design" and st["Vb"] == "design" and "normalize" not in st
        self.mvis = vis_laws(self.Va, self.Vb)
        e0 = float(st["eta0"])
        F = np.log(e0 * self.mvis + (1.0 - e0) / NC).reshape(10, 16, 16)
        H = F - F.mean(2, keepdims=True) - F.mean(1, keepdims=True) + F.mean((1, 2), keepdims=True)
        self.f = H.reshape(10, NC)
        tg = rule["theta_grid"]
        assert tg["kind"] == "geometric"
        K = int(tg["K"])
        self.theta = np.exp(math.log(tg["lo"]) + np.arange(K) / (K - 1) * (math.log(tg["hi"]) - math.log(tg["lo"])))
        self.K = K
        rows, self.b = [], np.zeros((10, 10))
        for j in range(10):
            for i in range(10):
                if i == j:
                    continue
                bji = float(np.max(self.f[i] - self.f[j]))
                self.b[j, i] = bji
                Y = (self.f[j] - self.f[i]) / bji
                for th in self.theta:
                    rows.append(np.log1p(th * Y))
        self.LF = np.array(rows)                             # (90*K, 256), pair order (j, i) row-major, i != j
        ind = rule["independence"]
        self.num, self.den = int(ind["split"]["num"]), int(ind["split"]["den"])
        self.tie_tol = float(ind["d0_key_selection"]["tie_rel_tol"])
        self.comps = []
        P1 = ideal_law(1).reshape(16, 16)
        self.ref_a, self.ref_b = P1.sum(1), P1.sum(0)
        for c in ind["components"]:
            assert c["kind"] == "fitted_single" and c["model"] == "vis" and c["Va"] == "design"
            assert "weight" not in c
            self.comps.append(dict(bg=c["background"], eps=float(c["eps"]), ps=float(c["smooth_pseudocounts"]),
                                   ref=c["smooth_reference"]))
        assert len(self.comps) == 2

    # ---------------------------------------------------------------- split
    def split_mask(self, N):
        return (np.arange(N) % self.den) < self.num

    # ---------------------------------------------------------------- pair tests
    def pair_min(self, full):
        """full (M, 256) -> Lmin (M, 10): min_i log E_ji over i != j."""
        S = (np.asarray(full, float) @ self.LF.T).reshape(-1, 90, self.K)
        L = _lse(S, axis=2) - math.log(self.K)             # equal weights 1/K
        return L.reshape(-1, 10, 9).min(2)

    # ---------------------------------------------------------------- independence
    def _bg(self, c0, comp):
        M = c0.shape[0]
        if comp["bg"] == "uniform":
            return np.full((M, NC), 1.0 / NC)
        assert comp["bg"] == "product_d0" and comp["ref"] == "ideal_marginals"
        n0 = c0.sum(1)
        C = c0.reshape(M, 16, 16)
        s = comp["ps"]
        pa = (C.sum(2) + s * self.ref_a[None, :]) / (n0 + s)[:, None]
        pb = (C.sum(1) + s * self.ref_b[None, :]) / (n0 + s)[:, None]
        return (pa[:, :, None] * pb[:, None, :]).reshape(M, NC)

    @staticmethod
    def profile(c0, Bg, Pm):
        """max over eta in [0,1] of sum_x c0 log(Bg + eta (Pm_j - Bg)) for every key j: (eta, ll) of shape (M, 10).
        Own solver: endpoint tests, 26 bisection steps on the decreasing score, then 10 bracketed Newton steps."""
        M = c0.shape[0]
        D = Pm[None, :, :] - Bg[:, None, :]                 # (M, 10, 256)
        c = c0[:, None, :]
        B = Bg[:, None, :]

        def g(eta):
            return (c * D / (B + eta[:, :, None] * D)).sum(2)

        lo, hi = np.zeros((M, 10)), np.ones((M, 10))
        g0, g1 = g(lo), g(hi)
        for _ in range(26):
            mid = 0.5 * (lo + hi)
            gm = g(mid)
            lo = np.where(gm > 0, mid, lo)
            hi = np.where(gm > 0, hi, mid)
        eta = 0.5 * (lo + hi)
        for _ in range(10):
            den = B + eta[:, :, None] * D
            r = D / den
            gg = (c * r).sum(2)
            hh = -(c * r * r).sum(2)
            lo = np.where(gg > 0, eta, lo)
            hi = np.where(gg > 0, hi, eta)
            with np.errstate(divide="ignore", invalid="ignore"):
                nw = eta - gg / hh
            ok = np.isfinite(nw) & (nw > lo) & (nw < hi)
            eta = np.where(ok, nw, 0.5 * (lo + hi))
        eta = np.where(g0 <= 0, 0.0, np.where(g1 >= 0, 1.0, eta))
        ll = (c * np.log(B + eta[:, :, None] * D)).sum(2)
        return eta, ll

    def tie_pick(self, ll):
        m = ll.max(1, keepdims=True)
        tol = self.tie_tol * np.maximum(1.0, np.abs(m))
        tied = ll >= m - tol
        return np.argmax(tied, axis=1), tied.sum(1)

    def log_ei(self, d0, d1, return_fit=False):
        d0 = np.asarray(d0, float)
        d1 = np.asarray(d1, float)
        M = d0.shape[0]
        parts, keys = [], []
        for comp in self.comps:
            Bg = self._bg(d0, comp)
            eta, ll = self.profile(d0, Bg, self.mvis)
            j, _ = self.tie_pick(ll)
            e = eta[np.arange(M), j]
            Q = (1.0 - comp["eps"]) * (Bg + e[:, None] * (self.mvis[j] - Bg)) + comp["eps"] / NC
            parts.append((d1 * np.log(Q)).sum(1))
            keys.append(j + 1)
        num = _lse(np.stack(parts, 1) + math.log(0.5), axis=1)
        n1 = d1.sum(1)
        C = d1.reshape(M, 16, 16)
        den = _xlogx_n(C.sum(2), n1) + _xlogx_n(C.sum(1), n1)
        LI = num - den
        return (LI, np.stack(keys, 1)) if return_fit else LI

    def decide(self, full, d0, d1):
        """-> dict(certified (M,) bool, d_hat (M,) 1..10, cert_key, Lmin (M,10), LI (M,), n_pass)."""
        Lm = self.pair_min(full)
        LI = self.log_ei(d0, d1)
        passes = Lm >= self.thr1
        npass = passes.sum(1)
        dh = np.argmax(Lm, axis=1)                          # first max -> smaller key on ties
        cert = (npass == 1) & passes[np.arange(len(dh)), dh] & (LI >= self.thr2)
        return dict(certified=cert, d_hat=dh + 1, cert_key=np.where(cert, dh + 1, 0), Lmin=Lm, LI=LI,
                    n_pass=npass, indep_reject=LI >= self.thr2)

    def margins(self, Q, d):
        """class (ii) margin: min_{j != d} E_Q[f_d - f_j] / b_jd (normalised)."""
        E = self.f @ Q
        return min((E[d - 1] - E[j]) / self.b[j, d - 1] for j in range(10) if j != d - 1)


# ============================================================================== KF-G (own, kf_g block)
KFG_LAMBDAS = (0.1, 0.3, 0.5, 0.8)


def kfg_log_e(d0, d1, lams=KFG_LAMBDAS):
    d0 = np.atleast_2d(np.asarray(d0, float))
    d1 = np.atleast_2d(np.asarray(d1, float))
    M = d0.shape[0]
    n0, n1 = d0.sum(1), d1.sum(1)
    C0 = d0.reshape(M, 16, 16)
    pa = (C0.sum(2) + 0.5) / (n0 + 8.0)[:, None]
    pb = (C0.sum(1) + 0.5) / (n0 + 8.0)[:, None]
    prod = (pa[:, :, None] * pb[:, None, :]).reshape(M, NC)
    emp = (d0 + 0.5) / (n0 + 128.0)[:, None]
    nums = np.stack([(d1 * np.log(l * emp + (1.0 - l) * prod)).sum(1) for l in lams], 1)
    num = _lse(nums, axis=1) - math.log(len(lams))
    C1 = d1.reshape(M, 16, 16)
    den = _xlogx_n(C1.sum(2), n1) + _xlogx_n(C1.sum(1), n1)
    return num - den


# ============================================================================== order guard, canary (own)
def order_guard_batch(X, z, frac):
    """X (M, N) cells in row order -> flag (M,) bool (any of x, u, v: A > E + z sqrt(E+1) + frac N)."""
    X = np.asarray(X)
    M, N = X.shape
    flag = np.zeros(M, bool)
    for arr, ncat in ((X, 256), (X >> 4, 16), (X & 15, 16)):
        A = np.count_nonzero(arr[:, 1:] == arr[:, :-1], axis=1)
        c = _rowcount(arr, ncat)
        E = (c * (c - 1.0)).sum(1) / N
        flag |= A > E + z * np.sqrt(E + 1.0) + frac * N
    return flag


def counts_batch(X, mask0):
    """X (M, N) -> full, d0, d1 (M, 256) float with the registered row split mask0 (N,)."""
    full = _rowcount(X, NC)
    d0 = _rowcount(X[:, mask0], NC)
    return full, d0, full - d0


def _rowcount(X, ncat):
    """per-row category counts (M, ncat) float, via one offset bincount."""
    X = np.asarray(X, dtype=np.int64)
    M = X.shape[0]
    off = (np.arange(M, dtype=np.int64) * ncat)[:, None]
    return np.bincount((X + off).ravel(), minlength=M * ncat).reshape(M, ncat).astype(float)


def sample_cells(law, M, N, rng):
    cdf = np.cumsum(np.clip(np.asarray(law, float), 0.0, None))
    cdf /= cdf[-1]
    cdf[-1] = 2.0
    return np.searchsorted(cdf, rng.random((M, N)), side="right").astype(np.int64)


# ============================================================================== Job B PUB order (own)
PO_DOMAIN = b"r6-campaign-v4.1|job-B-pub-order|v1"


def po_ids_digest(ids):
    ids = [str(i) for i in ids]
    assert ids and len(set(ids)) == len(ids)
    return hashlib.sha256(json.dumps(ids, separators=(",", ":")).encode()).hexdigest()


def po_commit(seed_hex, ids):
    s = bytes.fromhex(seed_hex)
    assert len(s) == 32
    return hashlib.sha256(PO_DOMAIN + b"|commit|" + po_ids_digest(ids).encode() + b"|" + s).hexdigest()


def po_uniform(key, n, i):
    """unbiased integer in [0, n): 64-bit big-endian words of HMAC-SHA256(seed, DOMAIN|draw|i|ctr), reject >= limit."""
    limit = (1 << 64) - ((1 << 64) % n)
    ctr = 0
    while True:
        dg = hmac.new(key, PO_DOMAIN + b"|draw|" + str(i).encode() + b"|" + str(ctr).encode(), hashlib.sha256).digest()
        for w in range(4):
            val = int.from_bytes(dg[8 * w: 8 * w + 8], "big")
            if val < limit:
                return val % n
        ctr += 1


def po_derive(seed_hex, ids):
    key = bytes.fromhex(seed_hex)
    out = [str(i) for i in ids]
    po_ids_digest(out)
    for i in range(len(out) - 1, 0, -1):          # Fisher-Yates, i = n-1 .. 1, j uniform in [0, i]
        j = po_uniform(key, i + 1, i)
        out[i], out[j] = out[j], out[i]
    return out


def po_verify(seed_hex, commitment_hex, reg, submitted, returned):
    reasons = []
    if po_commit(seed_hex, reg) != commitment_hex:
        reasons.append("PUB_ORDER_COMMITMENT_MISMATCH")
    if sorted(submitted) != sorted(reg):
        reasons.append("PUB_ORDER_ID_SET_MISMATCH")
    elif list(submitted) != po_derive(seed_hex, reg):
        reasons.append("PUB_ORDER_MISMATCH")
    if returned is not None and list(returned) != list(submitted):
        reasons.append("PUB_ORDER_RETURNED_METADATA_MISMATCH")
    return reasons


def po_reorder(results_by_position, returned_ids, submitted, reg):
    """operator: results in submitted order with metadata ids -> registered order (by metadata id)."""
    if list(returned_ids) != list(submitted):
        raise ValueError("returned metadata order differs from submitted order")
    by = dict(zip(returned_ids, results_by_position))
    return [by[i] for i in reg]


# ============================================================================== pre-job statistics (own)
_BITS = np.array([[((x >> 4) >> i) & 1 for i in range(4)] + [((x & 15) >> i) & 1 for i in range(4)]
                  for x in range(256)])          # record bits b0..b7 of cell x (ca[0..3], cb[0..3])


def prejob_h(rule_name, rule):
    """per-cell count vector h (256,) of the registered statistic, built from the registered definition text."""
    if rule_name == "S_leak":
        u, v = np.arange(256) >> 4, np.arange(256) & 15
        return (np.isin(u, (8, 12, 14, 15)) & (v == 15)).astype(float)
    if rule_name == "S_q0":
        pat, pos = "00000000", range(1, 7)
    elif rule_name == "S_q1":
        pat, pos = "10101010", (1, 3, 5)
    else:
        raise KeyError(rule_name)
    e = _BITS ^ np.array([int(c) for c in pat])
    h = np.zeros(256)
    for i in pos:
        h += (e[:, i] == 1) & (e[:, i - 1] == 0) & (e[:, i + 1] == 0)
    return h


def wilson(k, n, z=1.959963984540054):
    if n == 0:
        return [0.0, 1.0]
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return [max(0.0, c - h), min(1.0, c + h)]
