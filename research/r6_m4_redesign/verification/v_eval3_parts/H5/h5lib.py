"""h5lib.py -- V-eval3 part H5 (false-certification control): the verifier's OWN code.

Contents
  * ideal Shor-ECDLP law (own Fejer formula) and the stage-visibility model (THEOREM.md section 0.1)
  * MyRuleS3: own implementation of rule S v3, written from THEOREM.md 0.0-0.1, THEOREM_v4.md section 1 and the
    constants of prereg_rule_s_v3.json (read from the file, sha256 checked).  Different code structure from the
    producer's rule_s_v3.py (own eta solver: bracketed Newton with convergence test; own pair-test layout).
  * own exact branch density-matrix simulator (SPEC section 6 semantics: depolarizing after sx/x/cz, T1/T2
    relaxation during gates and idle gaps of an ASAP schedule, record flips with e_ro, feed-forward latency t_ff)
  * own noiseless branch state-vector simulator (used to identify which key a delivered circuit carries; the result
    stays in memory and is never written next to a file ID)

Rules honoured: no file-ID -> key mapping is written anywhere; per-key data are stored only in key order.
"""
from __future__ import annotations

import hashlib
import json
import math
import os

import numpy as np

ROOT = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
PREREG = os.path.join(ROOT, "w9_rules3", "prereg_rule_s_v3.json")
PREREG_SHA = "f579e5e86a787014c5846b6491b0872a82f5faac54503eede167866f5a7d297d"
CAMPAIGN = os.path.join(ROOT, "w11_campaign_v4", "campaign_v4.json")
DESIGN = "H-direct/T5/(4,4)"
R = 11
M = 16
NC = 256
KEYS = list(range(1, 11))
SETTING_ORDER = ["K-median", "K-layered", "K-good", "K-slow", "K-mcm3", "K-mcm5",
                 "K-median-x1.5", "K-median-x2", "K-median-x2.5"]


def sha256_file(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


# ============================================================================ ideal law and visibility model
def fej(Mm, x):
    x = np.asarray(x, float)
    y = x - np.floor(x + 0.5)
    out = np.empty_like(y)
    small = np.abs(y) < 1e-12
    out[small] = 1.0
    s = y[~small]
    out[~small] = (np.sin(math.pi * Mm * s) / (Mm * np.sin(math.pi * s))) ** 2
    return out


def ideal_uv(d):
    """P[u, v | d] = (1/11) sum_k F16(k/11 - u/16) F16(kd/11 - v/16)."""
    P = np.zeros((M, M))
    u = np.arange(M)
    for k in range(R):
        P += np.outer(fej(M, k / R - u / M), fej(M, ((k * d) % R) / R - u / M))
    return P / R


def kernel(phi, V):
    """A_V(u | phi) = prod_s 1/2 (1 + V_s cos(2 pi 2^(3-s) (phi - u/16))), u = 0..15."""
    u = np.arange(M)
    A = np.ones(M)
    for s in range(4):
        A = A * 0.5 * (1.0 + V[s] * np.cos(2 * math.pi * (2 ** (3 - s)) * (phi - u / M)))
    return A


def vis_law(j, Va, Vb):
    P = np.zeros((M, M))
    for k in range(R):
        P += np.outer(kernel(k / R, Va), kernel(((k * j) % R) / R, Vb))
    return P / R


# ============================================================================ own rule S v3
class MyRuleS3:
    def __init__(self, prereg_path=PREREG, design=DESIGN):
        raw = open(prereg_path, "rb").read()
        sha = hashlib.sha256(raw).hexdigest()
        if sha != PREREG_SHA:
            raise RuntimeError("prereg sha256 mismatch: " + sha)
        pre = json.loads(raw)
        rule = pre["rule"]
        self.prereg_sha = sha
        self.alpha1, self.alpha2 = float(rule["alpha1"]), float(rule["alpha2"])
        self.t1, self.t2 = math.log(1 / self.alpha1), math.log(1 / self.alpha2)
        V = rule["designs"][design]
        self.Va, self.Vb = np.array(V["Va"], float), np.array(V["Vb"], float)
        st = rule["statistic"]
        assert st["family"] == "llr_etamix" and st["model"] == "vis" and st["center"] == "uniform"
        e0 = float(st["eta0"])
        self.mvis = np.array([vis_law(j, self.Va, self.Vb).ravel() for j in KEYS])     # (10, 256)
        F = np.log(e0 * self.mvis + (1 - e0) / NC).reshape(10, M, M)
        F = F - F.mean(2, keepdims=True) - F.mean(1, keepdims=True) + F.mean((1, 2), keepdims=True)
        self.f = F.reshape(10, NC)
        tg = rule["theta_grid"]
        assert tg["kind"] == "geometric"
        self.theta = np.exp(np.linspace(math.log(tg["lo"]), math.log(tg["hi"]), int(tg["K"])))
        self.K = len(self.theta)
        # pair layout: block for candidate j holds the 9 opponents i != j in increasing order
        self.opp = np.array([[i for i in range(10) if i != j] for j in range(10)])      # (10, 9)
        Y = np.zeros((10, 9, NC))
        bmat = np.zeros((10, 9))
        for j in range(10):
            for a, i in enumerate(self.opp[j]):
                diff = self.f[j] - self.f[i]
                b = np.max(self.f[i] - self.f[j])
                bmat[j, a] = b
                Y[j, a] = diff / b
        self.b, self.Y = bmat, Y
        # log(1 + theta Y): (256, 10*9*K)
        LT = np.log1p(self.theta[None, None, :, None] * Y[:, :, None, :])                # (10, 9, K, 256)
        self.LT = np.ascontiguousarray(LT.reshape(-1, NC).T)
        ind = rule["independence"]
        self.num, self.den = int(ind["split"]["num"]), int(ind["split"]["den"])
        self.tie = float(ind["d0_key_selection"]["tie_rel_tol"])
        comps = ind["components"]
        assert [c["background"] for c in comps] == ["uniform", "product_d0"]
        for c in comps:
            assert c["kind"] == "fitted_single" and c["model"] == "vis" and c["Va"] == "design"
        self.eps = [float(c["eps"]) for c in comps]
        self.s_pc = float(comps[1]["smooth_pseudocounts"])
        assert comps[1]["smooth_reference"] == "ideal_marginals"
        P1 = ideal_uv(1)
        self.ra, self.rb = P1.sum(1), P1.sum(0)
        self.wc = np.full(len(comps), 1.0 / len(comps))

    # ---------------------------------------------------------------- sizes
    def sizes(self, N):
        q, r = divmod(N, self.den)
        n0 = q * self.num + min(r, self.num)
        return n0, N - n0

    # ---------------------------------------------------------------- pair tests
    def pair_minlog(self, full):
        """full (T,256) -> min over opponents of log E_{j,i}: (T, 10), and the full (T,10,9) array."""
        S = np.asarray(full, float) @ self.LT                                 # (T, 10*9*K)
        S = S.reshape(len(S), 10, 9, self.K)
        mx = S.max(3, keepdims=True)
        LE = mx[..., 0] + np.log(np.exp(S - mx).mean(3))                     # equal weights 1/K
        return LE.min(2), LE

    # ---------------------------------------------------------------- independence test
    @staticmethod
    def eta_profile(c0, B, P, it_max=80):
        """maximise sum_x c0 log(B + eta (P_j - B)) over eta in [0,1] for each table and key.
        c0 (T,256); B (T,256) or (256,); P (10,256).  Bracketed Newton, run to convergence."""
        T = c0.shape[0]
        B = np.broadcast_to(B, (T, NC))
        c0 = np.asarray(c0, float)
        # score at the bracket ends: g(eta) = sum_x c0 (P - B) / (B + eta (P - B))
        g0 = (c0[:, None, :] * (P[None, :, :] / B[:, None, :] - 1.0)).sum(2)          # eta = 0
        g1 = (c0[:, None, :] * (1.0 - B[:, None, :] / P[None, :, :])).sum(2)          # eta = 1
        e = np.where(g0 <= 0, 0.0, np.where(g1 >= 0, 1.0, 0.5)).ravel()
        lo = np.zeros(T * 10)
        hi = np.ones(T * 10)
        idx = np.flatnonzero(((g0 > 0) & (g1 < 0)).ravel())                       # interior maxima only
        for _ in range(it_max):
            if idx.size == 0:
                break
            ti, ki = idx // 10, idx % 10
            Bx = B[ti]
            Dx = P[ki] - Bx
            q = Dx / (Bx + e[idx, None] * Dx)
            w = c0[ti] * q
            g = w.sum(1)
            h = (w * q).sum(1)
            lo[idx] = np.where(g > 0, e[idx], lo[idx])
            hi[idx] = np.where(g < 0, e[idx], hi[idx])
            new = e[idx] + np.where(h > 0, g / np.where(h > 0, h, 1.0), 0.0)
            bad = (new <= lo[idx]) | (new >= hi[idx]) | (h <= 0)
            new = np.where(bad, 0.5 * (lo[idx] + hi[idx]), new)
            conv = (np.abs(new - e[idx]) <= 1e-13) | (g == 0)
            e[idx] = new
            idx = idx[~conv]
        e = e.reshape(T, 10)
        ll = (c0[:, None, :] * np.log(B[:, None, :] + e[..., None] * (P[None, :, :] - B[:, None, :]))).sum(2)
        return e, ll

    def log_EI(self, c0, c1, want_fit=False):
        c0 = np.asarray(c0, float)
        c1 = np.asarray(c1, float)
        T = len(c0)
        n0 = c0.sum(1)
        A0 = c0.reshape(T, M, M)
        pa = (A0.sum(2) + self.s_pc * self.ra) / (n0[:, None] + self.s_pc)
        pb = (A0.sum(1) + self.s_pc * self.rb) / (n0[:, None] + self.s_pc)
        Bs = [np.full(NC, 1.0 / NC), (pa[:, :, None] * pb[:, None, :]).reshape(T, NC)]
        logs = []
        fits = []
        for c, B in enumerate(Bs):
            e, ll = self.eta_profile(c0, B, self.mvis)
            Lmax = ll.max(1)
            tol = self.tie * np.maximum(1.0, np.abs(Lmax))
            tied = ll >= (Lmax - tol)[:, None]
            k0 = np.argmax(tied, axis=1)                                   # smallest tied key (0-based)
            es = e[np.arange(T), k0]
            Bt = np.broadcast_to(B, (T, NC))
            Q = (1 - self.eps[c]) * (es[:, None] * self.mvis[k0] + (1 - es[:, None]) * Bt) + self.eps[c] / NC
            logs.append((c1 * np.log(Q)).sum(1))
            fits.append((k0 + 1, es, tied.sum(1), Q))
        L = np.stack(logs, 1) + np.log(self.wc)[None, :]
        mx = L.max(1)
        num = mx + np.log(np.exp(L - mx[:, None]).sum(1))
        n1 = c1.sum(1)
        A1 = c1.reshape(T, M, M)

        def xlx(a):
            with np.errstate(divide="ignore", invalid="ignore"):
                return np.where(a > 0, a * np.log(np.where(a > 0, a, 1.0) / n1[:, None]), 0.0).sum(1)

        den = xlx(A1.sum(2)) + xlx(A1.sum(1))
        LI = num - den
        return (LI, fits) if want_fit else LI

    # ---------------------------------------------------------------- decision
    def decide(self, full, c0, c1):
        mn, LE = self.pair_minlog(full)
        LI = self.log_EI(c0, c1)
        passes = mn >= self.t1
        npass = passes.sum(1)
        dhat = np.argmax(mn, axis=1) + 1                                   # smallest key on ties
        cert = (npass == 1) & passes[np.arange(len(mn)), dhat - 1] & (LI >= self.t2)
        return dict(minlog=mn, LE=LE, LI=LI, passes=passes, npass=npass, dhat=dhat, cert=cert,
                    cert_key=np.where(cert, dhat, 0))


def sample_tables(Q, N, T, rng, n0):
    Q = np.clip(np.asarray(Q, float).ravel(), 0, None)
    Q = Q / Q.sum()
    d0 = rng.multinomial(n0, Q, size=T)
    d1 = rng.multinomial(N - n0, Q, size=T)
    return d0 + d1, d0, d1


# ============================================================================ circuits
def load_ops(fid):
    with open(os.path.join(ROOT, "w8_hdirect", "ops", fid + ".json")) as fh:
        return json.load(fh)["ops"]


def roles():
    v = json.load(open(os.path.join(ROOT, "w11_campaign_v4", "analyst_view.json")))
    return v["target_ids"], v["kat_ids"], v["kf_id"]


def recbit(reg):
    return int(reg[1]) + (4 if reg[0] == "cb" else 0)


def u1(op):
    if op[0] == "rz":
        t = float(op[2])
        return np.diag([np.exp(-0.5j * t), np.exp(0.5j * t)])
    if op[0] == "sx":
        return 0.5 * np.array([[1 + 1j, 1 - 1j], [1 - 1j, 1 + 1j]])
    if op[0] == "x":
        return np.array([[0, 1], [1, 0]], complex)
    raise ValueError(op)


def sv_noiseless(ops):
    """branch state vectors: psi (B, 32), records (B,).  Returns P[u, v]."""
    psi = np.zeros((1, 32), complex)
    psi[0, 0] = 1
    rec = np.zeros(1, np.int64)

    def app1(ps, U, q):
        Bn = ps.shape[0]
        t = ps.reshape(Bn, 2 ** (4 - q), 2, 2 ** q)
        t = np.einsum("ij,bajc->baic", U, t)
        return t.reshape(Bn, 32)

    idx = np.arange(32)

    def appcz(ps, a, b):
        ph = np.where(((idx >> a) & 1) & ((idx >> b) & 1), -1.0, 1.0)
        return ps * ph[None, :]

    for op in ops:
        k = op[0]
        if k == "cz":
            psi = appcz(psi, op[1], op[2])
        elif k in ("rz", "sx", "x"):
            psi = app1(psi, u1(op), op[1])
        elif k == "measure":
            q, b = op[1], recbit(op[2])
            m1 = ((idx >> q) & 1) == 1
            p0, p1 = psi * (~m1)[None, :], psi * m1[None, :]
            psi = np.concatenate([p0, p1], 0)
            rec = np.concatenate([rec, rec | (1 << b)])
        elif k == "if":
            b = recbit(op[1])
            sel = ((rec >> b) & 1) == 1
            for o in op[2]:
                psi[sel] = app1(psi[sel], u1(o), o[1])
        else:
            raise ValueError(op)
    p = (np.abs(psi) ** 2).sum(1)
    P = np.zeros(256)
    np.add.at(P, rec, p)
    return rec_to_uv(P)


def rec_to_uv(P256):
    r = np.arange(256)
    out = np.zeros((M, M))
    np.add.at(out, (r & 15, r >> 4), P256)
    return out


# ---------------------------------------------------------------- own exact branch density-matrix simulator
_KM = dict(e2=2.0e-3, e1=2.5e-4, e_ro=1.5e-2, T1=265e-6, T2=136e-6, t2q=68e-9, t1q=32e-9, t_meas=0.6e-6,
           t_ff=0.6e-6)


def settings():
    S = {"K-median": dict(_KM), "K-layered": dict(_KM, e2=3.35e-3),
         "K-good": dict(_KM, e2=1.0e-3, e1=2.0e-4, e_ro=1.0e-2, T1=300e-6, T2=200e-6),
         "K-slow": dict(_KM, t_meas=1.6e-6, t_ff=2.0e-6),
         "K-mcm3": dict(_KM, e_ro=3e-2), "K-mcm5": dict(_KM, e_ro=5e-2)}
    for f in (1.5, 2.0, 2.5):
        S["K-median-x%g" % f] = dict(_KM, e1=_KM["e1"] * f, e2=_KM["e2"] * f, e_ro=min(0.5, _KM["e_ro"] * f),
                                     T1=_KM["T1"] / f, T2=_KM["T2"] / f)
    return S


PX = {"I": np.eye(2, dtype=complex), "X": np.array([[0, 1], [1, 0]], complex),
      "Y": np.array([[0, -1j], [1j, 0]]), "Z": np.diag([1.0 + 0j, -1.0])}


def ch1_from_kraus(Ks):
    """superoperator S[i, j, k, l]: rho'[i, j] = sum S[i, j, k, l] rho[k, l]."""
    return sum(np.einsum("ik,jl->ijkl", K, K.conj()) for K in Ks)


def ch2_from_kraus(Ks):
    """two-qubit superoperator over (a, b) with basis index 2*bit_a + bit_b; shape (2,)*8 =
    [ia', ib', ja', jb', ia, ib, ja, jb] (rho'[(ia',ib'),(ja',jb')])."""
    S = 0
    for K in Ks:
        K4 = K.reshape(2, 2, 2, 2)
        S = S + np.einsum("abcd,efgh->abefcdgh", K4, K4.conj())
    return S


def comp1(S2, S1):
    return (S2.reshape(4, 4) @ S1.reshape(4, 4)).reshape(2, 2, 2, 2)


def comp2(S2, S1):
    return (S2.reshape(16, 16) @ S1.reshape(16, 16)).reshape((2,) * 8)


def kron2(Sa, Sb):
    """S_a (x) S_b as a 2-qubit superop in the layout of ch2_from_kraus."""
    return np.einsum("ijkl,mnop->imjnkolp", Sa, Sb)


I1 = ch1_from_kraus([np.eye(2, dtype=complex)])


def relax1(t, T1, T2):
    if t <= 0 or T1 is None:
        return I1
    g = 1 - math.exp(-t / T1)
    c = math.exp(-t / T2)
    S = np.zeros((2, 2, 2, 2), complex)
    S[0, 0, 0, 0] = 1
    S[0, 0, 1, 1] = g
    S[1, 1, 1, 1] = 1 - g
    S[0, 1, 0, 1] = c
    S[1, 0, 1, 0] = c
    return S


class MyDM:
    """exact branch DM; R (B, 32, 32); qubit q = bit q of the basis index."""

    def __init__(self, prm=None):
        self.prm = prm
        self.R = np.zeros((1, 32, 32), complex)
        self.R[0, 0, 0] = 1
        self.rec = np.zeros(1, np.int64)
        self.pend = [I1.copy() for _ in range(5)]
        self.t = [0.0] * 5
        self.bt = {}
        if prm is None:
            self.T1 = self.T2 = None
            p1 = p2 = 0.0
            self.ero = 0.0
            self.t1q, self.t2q, self.tm, self.tff = 32e-9, 68e-9, 0.6e-6, 0.6e-6
        else:
            self.T1, self.T2 = prm["T1"], prm["T2"]
            p1, p2 = 1.5 * prm["e1"], 1.25 * prm["e2"]
            self.ero = prm["e_ro"]
            self.t1q, self.t2q, self.tm, self.tff = prm["t1q"], prm["t2q"], prm["t_meas"], prm["t_ff"]
        self.D1 = ch1_from_kraus([math.sqrt(1 - p1) * PX["I"]] + [math.sqrt(p1 / 3) * PX[k] for k in "XYZ"])
        K2 = []
        for a in "IXYZ":
            for b in "IXYZ":
                w = (1 - p2) if a + b == "II" else p2 / 15
                K2.append(math.sqrt(w) * np.kron(PX[a], PX[b]))
        D2 = ch2_from_kraus(K2)
        CZ = ch2_from_kraus([np.diag([1, 1, 1, -1]).astype(complex)])
        RL2 = self.rl(self.t2q)
        self.CZN = comp2(kron2(RL2, RL2), comp2(D2, CZ))
        self.RL1 = self.rl(self.t1q)

    def rl(self, t):
        return relax1(t, self.T1, self.T2)

    def _ap1(self, R, S, q):
        Bn = R.shape[0]
        A, C = 2 ** (4 - q), 2 ** q
        X = R.reshape(Bn, A, 2, C, A, 2, C)
        Y = np.einsum("ijkl,bakcmld->baicmjd", S, X, optimize=False)
        return Y.reshape(Bn, 32, 32)

    def _ap2(self, R, S, a, b):
        Bn = R.shape[0]
        X = R.reshape((Bn,) + (2,) * 10)      # axes 1..5 = rows q4..q0, 6..10 = cols q4..q0
        ra, rb = 1 + (4 - a), 1 + (4 - b)
        ca, cb = 6 + (4 - a), 6 + (4 - b)
        Y = np.tensordot(S, X, axes=([4, 5, 6, 7], [ra, rb, ca, cb]))   # out axes: ia', ib', ja', jb', rest
        Y = np.moveaxis(Y, [0, 1, 2, 3], [ra, rb, ca, cb])
        return Y.reshape(Bn, 32, 32)

    def idle(self, q, t):
        dt = t - self.t[q]
        if dt > 1e-15:
            self.pend[q] = comp1(self.rl(dt), self.pend[q])
            self.t[q] = t

    def flush(self, q):
        if not np.array_equal(self.pend[q], I1):
            self.R = self._ap1(self.R, self.pend[q], q)
        self.pend[q] = I1.copy()

    def run(self, ops):
        for op in ops:
            k = op[0]
            if k == "rz":
                U = u1(op)
                self.pend[op[1]] = comp1(ch1_from_kraus([U]), self.pend[op[1]])
            elif k in ("sx", "x"):
                q = op[1]
                S = comp1(self.RL1, comp1(self.D1, ch1_from_kraus([u1(op)])))
                self.pend[q] = comp1(S, self.pend[q])
                self.t[q] += self.t1q
            elif k == "cz":
                a, b = op[1], op[2]
                t0 = max(self.t[a], self.t[b])
                self.idle(a, t0)
                self.idle(b, t0)
                S = comp2(self.CZN, kron2(self.pend[a], self.pend[b]))
                self.R = self._ap2(self.R, S, a, b)
                self.pend[a], self.pend[b] = I1.copy(), I1.copy()
                self.t[a] = self.t[b] = t0 + self.t2q
            elif k == "measure":
                q, bit = op[1], recbit(op[2])
                self.flush(q)
                m1 = ((np.arange(32) >> q) & 1) == 1
                P1 = np.outer(m1, m1)
                P0 = np.outer(~m1, ~m1)
                R0, R1 = self.R * P0[None], self.R * P1[None]
                e = self.ero
                self.R = np.concatenate([(1 - e) * R0 + e * R1, e * R0 + (1 - e) * R1], 0)
                self.rec = np.concatenate([self.rec, self.rec | (1 << bit)])
                self.t[q] += self.tm
                self.bt[bit] = self.t[q]
            elif k == "if":
                bit = recbit(op[1])
                body = op[2]
                qs = {o[1] for o in body}
                assert len(qs) == 1
                q = qs.pop()
                self.flush(q)
                fresh = abs(self.bt[bit] - self.t[q]) < 1e-15
                t0 = max(self.t[q], self.bt[bit] + self.tff) if fresh else self.t[q]
                self.idle(q, t0)
                self.flush(q)
                Sb = I1
                dur = 0.0
                for o in body:
                    S = ch1_from_kraus([u1(o)])
                    if o[0] != "rz":
                        S = comp1(self.RL1, comp1(self.D1, S))
                        dur += self.t1q
                    Sb = comp1(S, Sb)
                sel = ((self.rec >> bit) & 1) == 1
                if sel.any():
                    self.R[sel] = self._ap1(self.R[sel], Sb, q)
                if (~sel).any() and dur > 0:
                    self.R[~sel] = self._ap1(self.R[~sel], self.rl(dur), q)
                self.t[q] = t0 + dur
            else:
                raise ValueError(op)
        for q in range(5):
            self.flush(q)
        p = np.real(np.einsum("bii->b", self.R))
        P = np.zeros(256)
        np.add.at(P, self.rec, p)
        return rec_to_uv(P)


def mutual_info(P):
    P = np.asarray(P, float).reshape(M, M)
    P = P / P.sum()
    pa, pb = P.sum(1), P.sum(0)
    Q = np.outer(pa, pb)
    m = P > 0
    return float((P[m] * np.log(P[m] / Q[m])).sum())


def wilson_hi(k, n, z=1.959963984540054):
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return min(1.0, c + h)
