"""vp2lib.py -- V-proof2 (R6, adversarial review of rule S v3 / THEOREM_v4).

Independent implementation of the rule S v3 DECISION, written from
  * w6_rigorous/THEOREM.md  section 0, 0.0, 0.1   (statistic, pair e-values, split, independence e-value, decision)
  * w9_rules3/THEOREM_v4.md section 1             (D0 key-tie rule)
  * w9_rules3/prereg_rule_s_v3.json                (all constants are read from this file; its sha256 is checked)
It does NOT import rule_s.py, rule_s_v3.py, decoder.py or any other producer module.

Deliberate differences of route (so that agreement is evidence, not a copy):
  * ideal reference marginals use the product formula F_M(x) = prod_j cos^2(pi 2^j x) (THEOREM.md 0.1), not sin/sin;
  * eta profile: plain bisection on the concave score to machine precision (no Newton);
  * theta grid built as lo * (hi/lo)^(k/(K-1)), pair e-values via an explicit (pair, theta) tensor;
  * independence denominator via per-register counts and math-style xlogx;
  * alpha can be overridden (loose-alpha calibration only; the frozen rule is alpha1 = alpha2 = 1e-7).

Simulation helpers (law loading, sampling) live here too.  Nothing here reads sealed files or file-ID maps.
"""
from __future__ import annotations

import hashlib
import json
import math
import os

import numpy as np

ROOT = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
PREREG_PATH = os.path.join(ROOT, "w9_rules3", "prereg_rule_s_v3.json")
PREREG_SHA256 = "f579e5e86a787014c5846b6491b0872a82f5faac54503eede167866f5a7d297d"   # task statement f579e5e8...297d
R = 11
NK = 10
MA = MB = 16
NCELL = 256
DESIGN_H = "H-direct/T5/(4,4)"
DESIGN_L = "L-direct/T5/(4,4)"


def sha256_file(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def read_prereg(path=PREREG_PATH):
    raw = open(path, "rb").read()
    sha = hashlib.sha256(raw).hexdigest()
    if sha != PREREG_SHA256:
        raise RuntimeError(f"prereg sha256 {sha} != {PREREG_SHA256}")
    return json.loads(raw.decode("utf-8")), sha


# ----------------------------------------------------------------------------------------------- public models
def visibility_kernel(V, phases, m=4):
    """A_V(u | phi) = prod_{s=0}^{m-1} 1/2 (1 + V_s cos(2 pi 2^{m-1-s} (phi - u/2^m))); rows = phases, cols = u."""
    M = 2 ** m
    ph = np.asarray(phases, dtype=float).reshape(-1, 1)
    u = np.arange(M, dtype=float).reshape(1, -1)
    K = np.ones((ph.shape[0], M))
    for s in range(m):
        K = K * (0.5 + 0.5 * float(V[s]) * np.cos(2.0 * np.pi * (2.0 ** (m - 1 - s)) * (ph - u / M)))
    return K


def vis_law(j, Va, Vb):
    """m^vis_j(u, v) = (1/11) sum_k A_Va(u | k/11) A_Vb(v | k j / 11), flattened x = 16 u + v."""
    ks = np.arange(R)
    Aa = visibility_kernel(Va, ks / R)                    # (11, 16)
    Ab = visibility_kernel(Vb, ((ks * j) % R) / R)        # (11, 16)
    P = np.einsum("ku,kv->uv", Aa, Ab) / R
    return P.reshape(-1)


def fejer_product(x, m=4):
    """F_M(x) via the product formula prod_{j=0}^{m-1} cos^2(pi 2^j x)."""
    x = np.asarray(x, dtype=float)
    out = np.ones_like(x)
    for j in range(m):
        out = out * np.cos(np.pi * (2.0 ** j) * x) ** 2
    return out


def ideal_marginal_u():
    """marginal of the ideal law P(u, v | d) over u (key-independent): (1/11) sum_k F_16(k/11 - u/16)."""
    ks = np.arange(R).reshape(-1, 1)
    u = np.arange(MA).reshape(1, -1)
    return fejer_product(ks / R - u / MA).sum(0) / R


def ideal_law(d):
    """ideal P(u, v | d) by the product formula (for simulations only)."""
    ks = np.arange(R).reshape(-1, 1)
    u = np.arange(MA).reshape(1, -1)
    Fu = fejer_product(ks / R - u / MA)
    Fv = fejer_product(((ks * d) % R) / R - u / MB)
    return (Fu.T @ Fv / R).reshape(-1)


def dcenter(F):
    """uniform double centring of rows of F (n, 256) viewed as 16x16."""
    A = np.asarray(F, dtype=float).reshape(-1, MA, MB)
    rowm = A.mean(axis=2, keepdims=True)
    colm = A.mean(axis=1, keepdims=True)
    allm = A.mean(axis=(1, 2), keepdims=True)
    return (A - rowm - colm + allm).reshape(-1, NCELL)


def lse(a, axis):
    a = np.asarray(a, dtype=float)
    m = np.max(a, axis=axis, keepdims=True)
    m = np.where(np.isfinite(m), m, 0.0)
    return (m + np.log(np.sum(np.exp(a - m), axis=axis, keepdims=True))).squeeze(axis)


# ----------------------------------------------------------------------------------------------- the rule
class Rule:
    """Rule S v3 decision (independent implementation).  alpha1/alpha2 default to the prereg values."""

    def __init__(self, design, alpha1=None, alpha2=None, prereg_path=PREREG_PATH):
        pre, sha = read_prereg(prereg_path)
        self.prereg_sha256 = sha
        cfg = pre["rule"]
        g = cfg["geometry"]
        assert int(g["r"]) == R and int(g["ma"]) == 4 and int(g["mb"]) == 4
        self.design = design
        vis = cfg["designs"][design]
        self.Va, self.Vb = [float(x) for x in vis["Va"]], [float(x) for x in vis["Vb"]]
        st = cfg["statistic"]
        assert st["family"] == "llr_etamix" and st["model"] == "vis" and st["center"] == "uniform"
        self.eta0 = float(st["eta0"])
        tg = cfg["theta_grid"]
        assert tg["kind"] == "geometric"
        K, lo, hi = int(tg["K"]), float(tg["lo"]), float(tg["hi"])
        self.theta = np.array([lo * (hi / lo) ** (k / (K - 1)) for k in range(K)])
        self.K = K
        self.alpha1 = float(cfg["alpha1"]) if alpha1 is None else float(alpha1)
        self.alpha2 = float(cfg["alpha2"]) if alpha2 is None else float(alpha2)
        self.thr1 = -math.log(self.alpha1)
        self.thr2 = -math.log(self.alpha2)
        ind = cfg["independence"]
        self.num, self.den = int(ind["split"]["num"]), int(ind["split"]["den"])
        self.tie_rel = float(ind["d0_key_selection"]["tie_rel_tol"])
        self.comps = []
        for c in ind["components"]:
            assert c["kind"] == "fitted_single" and c["model"] == "vis" and c["Va"] == "design"
            assert c.get("smooth_reference", "ideal_marginals") == "ideal_marginals"
            self.comps.append(dict(background=c["background"], eps=float(c["eps"]),
                                   s=float(c["smooth_pseudocounts"]), w=float(c.get("weight", 1.0))))
        wsum = sum(c["w"] for c in self.comps)
        for c in self.comps:
            c["logw"] = math.log(c["w"] / wsum)
        # models
        self.M = np.array([vis_law(j, self.Va, self.Vb) for j in range(1, R)])      # (10, 256) m^vis_j
        self.ref = ideal_marginal_u()                                                  # (16,) (same for u and v)
        F = np.log(self.eta0 * self.M + (1.0 - self.eta0) / NCELL)
        self.f = dcenter(F)                                                            # (10, 256)
        # pair increments
        Y = np.zeros((NK, NK, NCELL))
        b = np.ones((NK, NK))
        for j in range(NK):
            for i in range(NK):
                if i == j:
                    continue
                diff = self.f[j] - self.f[i]
                b[j, i] = np.max(self.f[i] - self.f[j])
                Y[j, i] = diff / b[j, i]
        self.b = b
        self.Y = Y
        lf = np.log1p(self.theta[None, None, :, None] * np.clip(Y[:, :, None, :], -1.0, None))  # (10,10,K,256)
        self.LF = lf
        self.offdiag = ~np.eye(NK, dtype=bool)

    # ---------------- split
    def n0n1(self, N):
        n0 = int(np.sum((np.arange(int(N)) % self.den) < self.num))
        return n0, int(N) - n0

    def split_cells(self, cells):
        cells = np.asarray(cells, dtype=np.int64)
        t = np.arange(cells.size)
        in0 = (t % self.den) < self.num
        d0 = np.bincount(cells[in0], minlength=NCELL)
        d1 = np.bincount(cells[~in0], minlength=NCELL)
        return d0 + d1, d0, d1

    # ---------------- pair e-values
    def pair_logE(self, full):
        """full (T, 256) -> (T, 10, 10) log E_ji (diag nan)."""
        full = np.asarray(full, dtype=float).reshape(-1, NCELL)
        S = np.einsum("tx,jikx->tjik", full, self.LF) - math.log(self.K)
        L = lse(S, axis=3)
        L[:, ~self.offdiag] = np.nan
        return L

    # ---------------- independence
    def background(self, comp, c0):
        T = c0.shape[0]
        if comp["background"] == "uniform":
            return np.full((T, NCELL), 1.0 / NCELL)
        assert comp["background"] == "product_d0"
        C = c0.reshape(T, MA, MB)
        a0 = C.sum(axis=2)
        b0 = C.sum(axis=1)
        n0 = C.sum(axis=(1, 2)).reshape(-1, 1)
        s = comp["s"]
        pa = (a0 + s * self.ref[None, :]) / (n0 + s)
        pb = (b0 + s * self.ref[None, :]) / (n0 + s)
        return np.einsum("tu,tv->tuv", pa, pb).reshape(T, NCELL)

    def profile(self, c0, B, iters=200):
        """exact profile ML of eta in [0, 1] per (table, key) by bisection on the score -> (eta, loglik) (T, 10)."""
        T = c0.shape[0]
        D = self.M[None, :, :] - B[:, None, :]                  # (T, 10, 256)
        c = c0[:, None, :]
        Bb = B[:, None, :]

        def score(e):
            return np.sum(c * D / (Bb + e[:, :, None] * D), axis=2)

        zero = np.zeros((T, NK))
        one = np.ones((T, NK))
        g0 = score(zero)
        g1 = score(one)
        lo, hi = zero.copy(), one.copy()
        for _ in range(iters):
            mid = 0.5 * (lo + hi)
            gm = score(mid)
            pos = gm > 0
            lo = np.where(pos, mid, lo)
            hi = np.where(pos, hi, mid)
            if np.all((hi - lo) <= 0) or np.all(np.nextafter(lo, 2.0) >= hi):
                break
        eta = 0.5 * (lo + hi)
        eta = np.where(g0 <= 0, 0.0, np.where(g1 >= 0, 1.0, eta))
        ll = np.sum(c * np.log(Bb + eta[:, :, None] * D), axis=2)
        return eta, ll

    def choose(self, ll):
        """v3 tie rule: smallest key whose loglik is within tie_rel * max(1, |Lmax|) of Lmax (0-based index)."""
        Lmax = ll.max(axis=1)
        tol = self.tie_rel * np.maximum(1.0, np.abs(Lmax))
        T = ll.shape[0]
        out = np.empty(T, dtype=np.int64)
        size = np.empty(T, dtype=np.int64)
        for t in range(T):
            tied = [j for j in range(NK) if ll[t, j] >= Lmax[t] - tol[t]]
            out[t] = tied[0]
            size[t] = len(tied)
        return out, size

    def fit_d0(self, c0):
        """per component: log Qhat (T, 256), chosen key (0-based), eta, tie-set size, gap info."""
        c0 = np.asarray(c0, dtype=float).reshape(-1, NCELL)
        res = []
        for comp in self.comps:
            B = self.background(comp, c0)
            eta, ll = self.profile(c0, B)
            k, size = self.choose(ll)
            e = eta[np.arange(len(k)), k]
            Qh = (1.0 - comp["eps"]) * (e[:, None] * self.M[k] + (1.0 - e[:, None]) * B) + comp["eps"] / NCELL
            # relative gap of the closest key outside / inside the tie set (diagnostic of tie robustness)
            Lmax = ll.max(axis=1, keepdims=True)
            rel = (Lmax - ll) / np.maximum(1.0, np.abs(Lmax))
            res.append(dict(logQ=np.log(Qh), key=k, eta=e, size=size, rel=rel))
        return res

    @staticmethod
    def xlogx(counts):
        """sum_i c_i log(c_i / n) per row (0 log 0 = 0)."""
        c = np.asarray(counts, dtype=float)
        n = c.sum(axis=1, keepdims=True)
        with np.errstate(divide="ignore", invalid="ignore"):
            t = c * (np.log(c) - np.log(n))
        t[c == 0] = 0.0
        return t.sum(axis=1)

    def denom(self, c1):
        C = np.asarray(c1, dtype=float).reshape(-1, MA, MB)
        return self.xlogx(C.sum(axis=2)) + self.xlogx(C.sum(axis=1))

    def logEI(self, c0, c1, fits=None):
        c1 = np.asarray(c1, dtype=float).reshape(-1, NCELL)
        fits = self.fit_d0(c0) if fits is None else fits
        nums = np.stack([comp["logw"] + np.sum(c1 * fit["logQ"], axis=1)
                         for comp, fit in zip(self.comps, fits)], axis=1)
        num = lse(nums, axis=1)
        n1 = c1.sum(axis=1)
        den = np.where(n1 > 0, self.denom(c1), 0.0)
        return num - den, fits

    # ---------------- decision
    def decide_parts(self, LE, LI, thr1=None, thr2=None):
        thr1 = self.thr1 if thr1 is None else thr1
        thr2 = self.thr2 if thr2 is None else thr2
        Lm = np.nanmin(LE, axis=2)                               # min over i != j
        passes = Lm >= thr1
        npass = passes.sum(axis=1)
        dhat = np.argmax(Lm, axis=1) + 1                         # first max = smallest key
        indep = LI >= thr2
        cert = (npass == 1) & passes[np.arange(len(dhat)), dhat - 1] & indep
        return dict(certified=cert, cert_key=np.where(cert, dhat, 0), d_hat=dhat, n_pass=npass, passes=passes,
                    indep=indep, Lm=Lm, LI=LI)

    def decide(self, full, d0, d1):
        full = np.asarray(full, dtype=float).reshape(-1, NCELL)
        d0 = np.asarray(d0, dtype=float).reshape(-1, NCELL)
        d1 = np.asarray(d1, dtype=float).reshape(-1, NCELL)
        assert np.array_equal(full, d0 + d1)
        LE = self.pair_logE(full)
        LI, fits = self.logEI(d0, d1)
        out = self.decide_parts(LE, LI)
        out["LE"] = LE
        out["d0_key"] = np.stack([f["key"] + 1 for f in fits], axis=1)
        out["d0_eta"] = np.stack([f["eta"] for f in fits], axis=1)
        out["d0_size"] = np.stack([f["size"] for f in fits], axis=1)
        out["d0_rel"] = [f["rel"] for f in fits]
        return out

    # ---------------- population quantities (simulation only)
    def Ef(self, Q):
        return self.f @ np.asarray(Q, dtype=float).reshape(-1)


# ----------------------------------------------------------------------------------------------- simulation helpers
def seed_of(tag):
    return int.from_bytes(hashlib.sha256(("v_proof2|" + tag).encode()).digest()[:8], "little")


def rng_of(tag):
    return np.random.default_rng(seed_of(tag))


def split_sizes(N, num=2, den=8):
    return (N // den) * num + min(N % den, num), N - ((N // den) * num + min(N % den, num))


def sample_tables(Q, N, T, rng, num=2, den=8):
    """i.i.d. shots from Q with the index split: D0 ~ Mult(n0, Q), D1 ~ Mult(n1, Q) independent."""
    Q = np.clip(np.asarray(Q, dtype=float).reshape(-1), 0.0, None)
    Q = Q / Q.sum()
    n0, n1 = split_sizes(int(N), num, den)
    d0 = rng.multinomial(n0, Q, size=T) if n0 > 0 else np.zeros((T, NCELL), dtype=np.int64)
    d1 = rng.multinomial(n1, Q, size=T) if n1 > 0 else np.zeros((T, NCELL), dtype=np.int64)
    return d0 + d1, d0, d1


def mirror_v_index():
    u, v = np.divmod(np.arange(NCELL), MB)
    return u * MB + ((-v) % MB)


def mirror_u_index():
    u, v = np.divmod(np.arange(NCELL), MB)
    return ((-u) % MA) * MB + v


def swap_index():
    u, v = np.divmod(np.arange(NCELL), MB)
    return v * MB + u


def marg_product(Q):
    Q = np.asarray(Q, dtype=float).reshape(MA, MB)
    return np.outer(Q.sum(1), Q.sum(0)).reshape(-1)


def wilson(k, n, z=1.959963984540054):
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, c - h), min(1.0, c + h))


def load_key_laws():
    """Key-indexed noisy laws (keys 1..10) from producer npz files (indexed by TRUE KEY, no file IDs):
    H-direct: W4 s2_noise.npz (SPEC 6 settings) + W9 e3_hdirect_laws.npz (K-median x1.25..x6);
    L-direct: W6a s4_ldirect_laws.npz.  Returns {(design, setting): (10, 256) array (row = key - 1)}."""
    out = {}
    z = np.load(os.path.join(ROOT, "w4_eval", "out", "s2_noise.npz"), allow_pickle=False)
    for s in ["K-median", "K-layered", "K-good", "K-slow", "K-mcm3", "K-mcm5"]:
        out[("H", s)] = np.array([z[f"H-direct|T5|4,4|{d}|{s}"].reshape(-1) for d in range(1, R)])
    z = np.load(os.path.join(ROOT, "w9_rules3", "out", "e3_hdirect_laws.npz"), allow_pickle=False)
    for f in ["1.25", "1.5", "2", "2.5", "3", "4", "6"]:
        out[("H", f"K-median-x{f}")] = np.array([z[f"H-direct|T5|4,4|{d}|K-median-x{f}"].reshape(-1)
                                                 for d in range(1, R)])
    z = np.load(os.path.join(ROOT, "w6_rigorous", "out", "s4_ldirect_laws.npz"), allow_pickle=False)
    for s in ["K-median", "K-layered", "K-good", "K-slow", "K-mcm3", "K-mcm5", "K-median-x1.5", "K-median-x2",
              "K-median-x2.5", "K-median-x3", "K-median-x4"]:
        out[("L", s)] = np.array([z[f"L-direct|T5|4,4|{d}|{s}"].reshape(-1) for d in range(1, R)])
    for k in out:
        out[k] = np.clip(out[k], 0, None)
        out[k] = out[k] / out[k].sum(1, keepdims=True)
    return out


def load_kf_laws():
    """KF (key-free control) dmsim laws of X1 (w8_hdirect).  The KF id is the public analyst-view id (KF has no key);
    only the KF entries are read.  Also the diagnostic KF0 / KF-sym laws.  Returns {name|setting: (256,)}."""
    view = json.load(open(os.path.join(ROOT, "w8_hdirect", "analyst_view.json")))
    kf = view["kf_id"]
    out = {}
    z = np.load(os.path.join(ROOT, "w8_hdirect", "out", "laws_dmsim.npz"), allow_pickle=False)
    for name in z.files:
        if name.split("|")[0] == kf:
            out["KF|" + name.split("|", 1)[1]] = np.asarray(z[name], dtype=float).reshape(-1)
    z = np.load(os.path.join(ROOT, "w8_hdirect", "out", "kf0_laws_dmsim.npz"), allow_pickle=False)
    for name in z.files:
        out[name] = np.asarray(z[name], dtype=float).reshape(-1)
    for k in out:
        out[k] = np.clip(out[k], 0, None)
        out[k] = out[k] / out[k].sum()
    return out
