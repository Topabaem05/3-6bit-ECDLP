"""rule_g.py -- checker's own generalisation of the frozen rule S v3 (w9_rules3/rule_s_v3.py + prereg_rule_s_v3.json)
to prime r and (m_a, m_b).  Written independently for the frontier_std check (it does not import the producer's
rule_sg_v3.py, fc_rules.py or rule_sr.py).

What is generalised (everything else is the v3 definition):
  keys 1..r-1, ordered pairs (j, i), i != j; cells 2^ma x 2^mb (x = u * Mb + v);
  alpha1(r) = 9e-7 / (r - 2) (= 1e-7 at r = 11), alpha2 = 1e-7;
  visibility vectors Va (ma entries), Vb (mb entries) given by the caller;
  smoothing reference marginals = marginals of the ideal law P(u, v | 1) for this r, ma, mb.
v3 definition kept:
  statistic f_j = double-centred log(0.5 m^vis_j + 0.5 / ncell); Y_ji = (f_j - f_i) / b_ji, b_ji = max(-min_x(f_j - f_i));
  pair e-value E_ji = mean over 12 geometric theta in [0.05, 0.95] of prod_x (1 + theta Y_ji(x))^{n_x};
  pass_j iff min_i log E_ji >= ln(1/alpha1); d_hat = argmax_j min_i log E_ji;
  independence: split t mod 8 < 2 -> D0; two 'fitted_single' components (uniform background; D0 marginal product
  smoothed with 16 pseudo-counts towards the reference marginals), eta profiled on D0 (40 safeguarded Newton steps),
  D0 key choice with the v3 TIE RULE (tol = 1e-9 max(1, |L_max|), smallest tied key),
  Qhat = 0.99 (B + eta (m^vis_d0 - B)) + 0.01 / ncell, E_I = mean of the two component likelihoods on D1 over the D1
  product-MLE likelihood;
  certified iff exactly one key passes, it is d_hat, and log E_I >= ln(1/alpha2).
Also: KF-G (kfg_v41 generalised: add-1/2 joint law (n0 + ncell/2), add-1/2 marginals (n0 + M/2), lambdas 0.1 0.3 0.5 0.8).
"""
from __future__ import annotations

import math

import numpy as np

THETA = np.geomspace(0.05, 0.95, 12)
LOGW_T = np.log(np.full(12, 1.0 / 12.0))
ETA0 = 0.5
SMOOTH = 16.0
EPS = 0.01
TIE_REL_TOL = 1e-9
ETA_ITERS = 40
SPLIT = (2, 8)
KFG_LAMBDAS = (0.1, 0.3, 0.5, 0.8)
ALPHA_KF = 1e-3


# ------------------------------------------------------------------ laws
def fejer(M, x):
    x = np.asarray(x, dtype=float)
    f = x - np.round(x)
    out = np.ones_like(f)
    nz = np.abs(f) > 1e-13
    out[nz] = (np.sin(np.pi * M * f[nz]) / (M * np.sin(np.pi * f[nz]))) ** 2
    return out


def ideal_law(d, r, ma, mb):
    """P[u, v | d] = (1/r) sum_k F_Ma(k/r - u/Ma) F_Mb(k d / r - v / Mb)."""
    Ma, Mb = 1 << ma, 1 << mb
    k = np.arange(r)
    A = fejer(Ma, k[:, None] / r - np.arange(Ma)[None, :] / Ma)
    Bv = fejer(Mb, ((k * d) % r)[:, None] / r - np.arange(Mb)[None, :] / Mb)
    return A.T @ Bv / r


def kernel(m, phi, V):
    M = 1 << m
    u = np.arange(M)
    out = np.ones((len(phi), M))
    for s in range(m):
        out *= 0.5 * (1.0 + float(V[s]) * np.cos(2 * np.pi * (2 ** (m - 1 - s)) * (np.asarray(phi)[:, None] - u[None, :] / M)))
    return out


def vis_law(d, r, ma, mb, Va, Vb):
    k = np.arange(r)
    A = kernel(ma, k / r, Va)
    Bv = kernel(mb, ((k * d) % r) / r, Vb)
    return A.T @ Bv / r


def dcenter(F, Ma, Mb):
    A = np.asarray(F, float).reshape(-1, Ma, Mb)
    return (A - A.mean(2, keepdims=True) - A.mean(1, keepdims=True) + A.mean((1, 2), keepdims=True)).reshape(len(A), -1)


def lse(a, axis):
    m = np.max(a, axis=axis, keepdims=True)
    m = np.where(np.isfinite(m), m, 0.0)
    return np.squeeze(m, axis=axis) + np.log(np.sum(np.exp(a - m), axis=axis))


def xlogx_n(c, n):
    c = np.asarray(c, float)
    n = np.asarray(n, float)[:, None]
    with np.errstate(divide="ignore", invalid="ignore"):
        t = np.where(c > 0, c * (np.log(np.where(c > 0, c, 1.0)) - np.log(np.maximum(n, 1e-300))), 0.0)
    return t.sum(1)


class RuleG:
    def __init__(self, r, ma, mb, Va, Vb, alpha1=None, alpha2=1e-7):
        self.r, self.ma, self.mb = int(r), int(ma), int(mb)
        self.Ma, self.Mb = 1 << ma, 1 << mb
        self.nc = self.Ma * self.Mb
        self.K = r - 1
        self.alpha1 = 9e-7 / (r - 2) if alpha1 is None else float(alpha1)
        self.alpha2 = float(alpha2)
        self.thr1 = math.log(1.0 / self.alpha1)
        self.thr2 = math.log(1.0 / self.alpha2)
        self.Va, self.Vb = np.asarray(Va, float), np.asarray(Vb, float)
        self.Pv = np.array([vis_law(j, r, ma, mb, Va, Vb).ravel() for j in range(1, r)])
        P1 = ideal_law(1, r, ma, mb)
        self.ref_a, self.ref_b = P1.sum(1), P1.sum(0)
        self.f = dcenter(np.log(ETA0 * self.Pv + (1 - ETA0) / self.nc), self.Ma, self.Mb)
        K = self.K
        self.jj = np.repeat(np.arange(K), K - 1)
        self.ii = np.array([i for j in range(K) for i in range(K) if i != j])
        Y = self.f[self.jj] - self.f[self.ii]
        b = np.maximum(-Y.min(1), 1e-300)
        self.Y = Y / b[:, None]
        LF = np.log1p(THETA[None, :, None] * np.maximum(self.Y[:, None, :], -1.0))   # (npairs, 12, nc)
        self.LF3 = LF
        self.LFm = LF.reshape(-1, self.nc)

    # ------------------------------------------------------------ sizes
    @staticmethod
    def sizes(N):
        num, den = SPLIT
        q, rr = divmod(int(N), den)
        n0 = q * num + min(rr, num)
        return n0, int(N) - n0

    # ------------------------------------------------------------ pair tests
    def pair_log_e(self, full):
        full = np.asarray(full, float).reshape(-1, self.nc)
        T = full.shape[0]
        S = (full @ self.LFm.T).reshape(T, len(self.jj), len(THETA)) + LOGW_T
        L = lse(S, 2)                                   # (T, npairs), pair order j-major
        return L.reshape(T, self.K, self.K - 1)         # [t, j, competitor index]

    # ------------------------------------------------------------ independence
    def _profile(self, c0, B):
        T = c0.shape[0]
        K = self.K
        Dm = self.Pv[None, :, :] - B[:, None, :]
        c = c0[:, None, :]

        def score(eta):
            den = B[:, None, :] + eta[:, :, None] * Dm
            q = Dm / den
            return (c * q).sum(2), -(c * q * q).sum(2)

        lo = np.zeros((T, K))
        hi = np.ones((T, K))
        g_lo, _ = score(lo)
        g_hi, _ = score(hi)
        eta = np.full((T, K), 0.5)
        for _ in range(ETA_ITERS):
            g, h = score(eta)
            lo = np.where(g > 0, eta, lo)
            hi = np.where(g <= 0, eta, hi)
            new = eta - g / np.where(h < 0, h, -1e300)
            bad = (new <= lo) | (new >= hi) | ~np.isfinite(new)
            eta = np.where(bad, 0.5 * (lo + hi), new)
        eta = np.where(g_lo <= 0, 0.0, np.where(g_hi >= 0, 1.0, eta))
        ll = (c * np.log(B[:, None, :] + eta[:, :, None] * Dm)).sum(2)
        return eta, ll

    def _bg_prod(self, c0):
        T = c0.shape[0]
        n0 = c0.sum(1)
        C = c0.reshape(T, self.Ma, self.Mb)
        pa = (C.sum(2) + SMOOTH * self.ref_a[None]) / (n0 + SMOOTH)[:, None]
        pb = (C.sum(1) + SMOOTH * self.ref_b[None]) / (n0 + SMOOTH)[:, None]
        return (pa[:, :, None] * pb[:, None, :]).reshape(T, self.nc)

    def log_e_indep(self, d0, d1, diag=False):
        c0 = np.asarray(d0, float).reshape(-1, self.nc)
        c1 = np.asarray(d1, float).reshape(-1, self.nc)
        T = c1.shape[0]
        comps = []
        keys0, ties = [], []
        for bg in ("uniform", "product_d0"):
            if bg == "uniform":
                B = np.broadcast_to(np.full(self.nc, 1.0 / self.nc), c0.shape)
            else:
                B = self._bg_prod(c0)
            eta, ll = self._profile(c0, B)
            if not np.all(np.isfinite(ll)):
                raise ValueError("non-finite D0 log-likelihood")
            Lmax = ll.max(1, keepdims=True)
            tol = TIE_REL_TOL * np.maximum(1.0, np.abs(Lmax))
            tied = ll >= Lmax - tol
            k0 = np.argmax(tied, axis=1)                # smallest tied key (v3 rule)
            keys0.append(k0 + 1)
            ties.append(tied.sum(1))
            e = eta[np.arange(T), k0]
            Qh = (1 - EPS) * (B + e[:, None] * (self.Pv[k0] - B)) + EPS / self.nc
            comps.append((c1 * np.log(Qh)).sum(1))
        num = lse(np.stack(comps, 1) + np.log(0.5), 1)
        C1 = c1.reshape(T, self.Ma, self.Mb)
        n1 = c1.sum(1)
        den = xlogx_n(C1.sum(2), n1) + xlogx_n(C1.sum(1), n1)
        LI = num - den
        if diag:
            return LI, np.stack(keys0, 1), np.stack(ties, 1)
        return LI

    # ------------------------------------------------------------ decision
    def decide(self, full, d0, d1):
        LE = self.pair_log_e(full)
        Lm = LE.min(2)                                  # (T, K)
        LI = self.log_e_indep(d0, d1)
        T = Lm.shape[0]
        passes = Lm >= self.thr1
        npass = passes.sum(1)
        dhat = np.argmax(Lm, axis=1) + 1
        cert = (npass == 1) & passes[np.arange(T), dhat - 1] & (LI >= self.thr2)
        return dict(dhat=dhat, cert=cert, LI=LI, Lm=Lm, npass=npass)

    # ------------------------------------------------------------ population quantities (simulation only)
    def margins_all(self, Q):
        """for a law Q (ncell,) returns E_Q[f] (K,)."""
        return self.f @ np.asarray(Q, float).ravel()

    def margin(self, Q, d):
        Ef = self.margins_all(Q)
        o = [(Ef[d - 1] - Ef[j], j + 1) for j in range(self.K) if j != d - 1]
        return min(o)

    def growth(self, Q, d):
        """weakest true-key pair test: min over competitors of the best-theta expected log growth per shot."""
        G = self.LF3[(d - 1) * (self.K - 1):d * (self.K - 1)] @ np.asarray(Q, float).ravel()   # (K-1, 12)
        best = G.max(1)
        k = int(best.argmin())
        comp = [i for i in range(self.K) if i != d - 1][k] + 1
        return float(best[k]), comp


# ------------------------------------------------------------------ KF-G generalised
def kfg_log_e(d0, d1, Ma, Mb, lams=KFG_LAMBDAS):
    d0 = np.atleast_2d(np.asarray(d0, float))
    d1 = np.atleast_2d(np.asarray(d1, float))
    T = d0.shape[0]
    nc = Ma * Mb
    n0, n1 = d0.sum(1), d1.sum(1)
    C0 = d0.reshape(T, Ma, Mb)
    a0 = (C0.sum(2) + 0.5) / (n0[:, None] + Ma / 2.0)
    b0 = (C0.sum(1) + 0.5) / (n0[:, None] + Mb / 2.0)
    prod = (a0[:, :, None] * b0[:, None, :]).reshape(T, nc)
    emp = (d0 + 0.5) / (n0[:, None] + nc / 2.0)
    C1 = d1.reshape(T, Ma, Mb)
    den = xlogx_n(C1.sum(2), n1) + xlogx_n(C1.sum(1), n1)
    nums = np.stack([(d1 * np.log(l * emp + (1 - l) * prod)).sum(1) for l in lams], 1)
    m = nums.max(1)
    return m + np.log(np.exp(nums - m[:, None]).mean(1)) - den


# ------------------------------------------------------------------ visibility fit (W6a / FR-C objective, own code)
def fit_vis(Q, d, r, ma, mb):
    """min over (Va, Vb, eta) in (0,1) (logit parametrisation) of KL(Q || eta m^vis_d + (1 - eta) Prod(Q))."""
    from scipy.optimize import minimize
    Q = np.asarray(Q, float).reshape(1 << ma, 1 << mb)
    Bq = np.outer(Q.sum(1), Q.sum(0)).ravel()
    q = Q.ravel()
    k = np.arange(r)
    pb = ((k * d) % r) / r
    lq = np.log(np.clip(q, 1e-300, None))

    def unpack(x):
        s = 1.0 / (1.0 + np.exp(-x))
        return s[:ma], s[ma:ma + mb], s[-1]

    def obj(x):
        Va, Vb, e = unpack(x)
        m = (kernel(ma, k / r, Va).T @ kernel(mb, pb, Vb) / r).ravel()
        mix = np.clip(e * m + (1 - e) * Bq, 1e-300, None)
        return float((q * (lq - np.log(mix))).sum())

    res = minimize(obj, np.r_[np.full(ma + mb, 1.0), 0.0], method="L-BFGS-B")
    Va, Vb, e = unpack(res.x)
    return Va, Vb, float(e), float(res.fun)
