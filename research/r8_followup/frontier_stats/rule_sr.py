"""rule_sr.py -- F1 / FR-S: rule S generalised to a prime subgroup order r (keys 1..r-1) and general (m_a, m_b).

Statement and proofs: THEOREM_F.md (addendum to research/r6_m4_redesign/w6_rigorous/THEOREM.md).
At r = 11, (m_a, m_b) = (4, 4) and the frozen design visibilities this module reproduces the frozen rule S v2
(rule_s.py + prereg_rule_s.json) exactly (f0_selftest.py checks f, b, every pair log-e, log E_I and every decision).

Blindness contract (unchanged): decision functions receive only counts (or per-shot cells), r, (m_a, m_b) and
pre-registered constants.  They never receive Q, the true key or a noise model.

Contents
  ideal_laws(r, ma, mb)            SPEC formula P(u, v | j) = (1/r) sum_k F_Ma(k/r - u/Ma) F_Mb(kj/r - v/Mb)
  vis_laws(r, Va, Vb)              per-stage visibility model (len(Va) = m_a, len(Vb) = m_b)
  stat_vis(...)                    f_j = C[log(eta0 m^vis_j + (1 - eta0)/(Ma Mb))]  (C = uniform double centring)
  stat_candidate(cmap, r)          f_j = 1{c(x) = j}  (rule C: indicator of a key-blind candidate map)
  cand_round(r, ma, mb)            candidate map d~ = round(v r/Mb) * round(u r/Ma)^-1 mod r  (0 = no candidate)
  cand_map(laws)                   candidate map d~ = argmax_j m_j(x)  (ties -> smallest key)
  alpha_alloc(r)                   alpha1(r) = 9e-7/(r-2), alpha2 = 1e-7  -> per-key bound 9e-7 for every r
  RuleSR                           pair tests + universal-inference independence test + decision
  rand_evalue / rand_pvalue        randomisation e-value / p-value of the candidate hit count (THEOREM_F thm 7)
"""
from __future__ import annotations

import math

import numpy as np

BETA_KEY = 9e-7      # per-key false-certification target of the class-(ii) part ( (r-2) alpha1 )
ALPHA2 = 1e-7        # independence level (class (i))
PRIMES = [11, 13, 17, 19, 23, 29, 31]


def mstages(r):
    return int(math.ceil(math.log2(r)))


def alpha_alloc(r, beta=BETA_KEY, alpha2=ALPHA2):
    """(alpha1, alpha2) with (r - 2) alpha1 = beta.  Per-key bound = max(beta, alpha2)."""
    return beta / (r - 2), alpha2


# ============================================================================ candidate laws
def fejer(M, x):
    """F_M(x) = (sin(pi M x) / (M sin(pi x)))^2, period 1, F_M(0) = 1 (same code path as W2 decoder.fejer)."""
    x = np.asarray(x, dtype=float)
    f = x - np.round(x)
    out = np.ones_like(f)
    nz = np.abs(f) > 1e-13
    out[nz] = (np.sin(np.pi * M * f[nz]) / (M * np.sin(np.pi * f[nz]))) ** 2
    return out


def ideal_laws(r, ma, mb):
    """(r-1, Ma*Mb) ideal laws P(x | j), x = u*Mb + v, j = 1..r-1."""
    Ma, Mb = 1 << ma, 1 << mb
    k = np.arange(r)
    fu = fejer(Ma, k[:, None] / r - np.arange(Ma)[None, :] / Ma)
    out = []
    for j in range(1, r):
        fv = fejer(Mb, ((k * j) % r)[:, None] / r - np.arange(Mb)[None, :] / Mb)
        out.append((fu.T @ fv / r).ravel())
    return np.array(out)


def stage_kernel(m, phi, V):
    """A_V(u | phi) = prod_s 1/2 (1 + V_s cos(2 pi 2^(m-1-s) (phi - u/M))): (len(phi), 2^m)."""
    M = 1 << m
    u = np.arange(M)
    out = np.ones((len(phi), M))
    for s in range(m):
        j = m - 1 - s
        out *= 0.5 * (1.0 + float(V[s]) * np.cos(2 * np.pi * (2 ** j) * (np.asarray(phi)[:, None] - u[None, :] / M)))
    return out


def vis_laws(r, Va, Vb):
    """(r-1, Ma*Mb) visibility-model laws (the same Va, Vb for every candidate key: d-symmetric)."""
    ma, mb = len(Va), len(Vb)
    k = np.arange(r)
    A = stage_kernel(ma, k / r, Va)
    out = []
    for j in range(1, r):
        Bm = stage_kernel(mb, ((k * j) % r) / r, Vb)
        out.append((A.T @ Bm / r).ravel())
    return np.array(out)


def double_center(F, Ma, Mb):
    A = np.asarray(F, float).reshape(-1, Ma, Mb)
    H = A - A.mean(2, keepdims=True) - A.mean(1, keepdims=True) + A.mean((1, 2), keepdims=True)
    return H.reshape(len(A), Ma * Mb)


def stat_vis(r, Va, Vb, eta0=0.5, center=True):
    P = vis_laws(r, Va, Vb)
    n = P.shape[1]
    F = np.log(eta0 * P + (1.0 - eta0) / n)
    if center:
        F = double_center(F, 1 << len(Va), 1 << len(Vb))
    return F


def cand_round(r, ma, mb):
    """key-blind rounding candidate map on the grid: (Ma*Mb,) ints in 0..r-1, 0 = no candidate (k^ = 0 or d~ = 0)."""
    Ma, Mb = 1 << ma, 1 << mb
    u = np.arange(Ma)[:, None]
    v = np.arange(Mb)[None, :]
    kh = np.rint(u * r / Ma).astype(int) % r
    lh = np.rint(v * r / Mb).astype(int) % r
    inv = np.zeros(r, dtype=int)
    for a in range(1, r):
        inv[a] = pow(a, -1, r)
    d = (lh * inv[kh]) % r
    d = np.where(kh == 0, 0, d)
    return np.broadcast_to(d, (Ma, Mb)).ravel().copy()


def cand_map(laws, ties="none", rtol=1e-9):
    """key-blind MAP candidate map: argmax_j laws[j-1, x].  ties = "none": a cell whose maximum is not unique (within
    rtol) gives no candidate (0); ties = "smallest": smallest maximising key.  Keys j and r - j tie EXACTLY on the
    lines u in {0, M_a/2} and v in {0, M_b/2} (the kernels are even), so "smallest" moves that noise mass to the
    smaller key of every pair {j, r - j} (biased candidate distribution; f4_candidate.py part A)."""
    laws = np.asarray(laws, float)
    c = np.argmax(laws, axis=0) + 1
    if ties == "smallest":
        return c
    mx = laws.max(0)
    nmax = (laws >= mx[None, :] * (1 - rtol)).sum(0)
    return np.where(nmax > 1, 0, c)


def stat_candidate(cmap, r):
    """indicator statistic f_j(x) = 1{c(x) = j}: (r-1, ncell)."""
    return np.array([(cmap == j).astype(float) for j in range(1, r)])


def theta_grid(lo=0.05, hi=0.95, K=12):
    th = np.geomspace(lo, hi, K)
    return th, np.full(K, math.log(1.0 / K))


def _logsumexp(a, axis):
    m = np.max(a, axis=axis, keepdims=True)
    m = np.where(np.isfinite(m), m, 0.0)
    return np.squeeze(m, axis=axis) + np.log(np.sum(np.exp(a - m), axis=axis))


def _xlogx_over_n(c, n):
    c = np.asarray(c, dtype=float)
    n = np.asarray(n, dtype=float)[:, None]
    with np.errstate(divide="ignore", invalid="ignore"):
        t = np.where(c > 0, c * (np.log(np.where(c > 0, c, 1.0)) - np.log(np.maximum(n, 1e-300))), 0.0)
    return t.sum(1)


# ============================================================================ pair part
class PairTests:
    """all (r-1)(r-2) ordered pair e-values of one statistic family f (r-1, ncell)."""

    def __init__(self, f, theta=None, normalize=True):
        self.f = np.asarray(f, float)
        self.nk, self.ncell = self.f.shape
        self.pairs = [(j, i) for j in range(self.nk) for i in range(self.nk) if i != j]
        self.jj = np.array([p[0] for p in self.pairs])
        self.ii = np.array([p[1] for p in self.pairs])
        Y = self.f[self.jj] - self.f[self.ii]
        if normalize:
            b = np.maximum(-Y.min(1), 1e-300)
        else:
            b = np.ones(len(self.pairs))
        self.b = b
        self.Y = Y / b[:, None]
        assert self.Y.min() >= -1.0 - 1e-12
        self.theta, self.logw = theta_grid() if theta is None else theta
        self.K = len(self.theta)
        with np.errstate(divide="ignore"):
            LF = np.log1p(self.theta[None, :, None] * np.maximum(self.Y[:, None, :], -1.0))
        self.LF = LF.reshape(len(self.pairs) * self.K, self.ncell)

    def log_e(self, full):
        """(T, ncell) counts -> (T, nk, nk) log E_ji (diagonal nan)."""
        full = np.atleast_2d(np.asarray(full, dtype=float)).reshape(-1, self.ncell)
        T = full.shape[0]
        S = (full @ self.LF.T).reshape(T, len(self.pairs), self.K) + self.logw[None, None, :]
        L = _logsumexp(S, axis=2)
        out = np.full((T, self.nk, self.nk), np.nan)
        out[:, self.jj, self.ii] = L
        return out

    def min_log_e(self, full):
        """(T, nk): min_i log E_ji for every candidate j."""
        LE = self.log_e(full)
        return np.where(np.isnan(LE), np.inf, LE).min(2), LE


def candidate_min_log_e_top2(h, theta=None):
    """rule C pass statistic WITHOUT key enumeration: h (T, nk) candidate counts ->
    min_i log E_ji = log sum_k w_k (1+th_k)^h_j (1-th_k)^(max_{i != j} h_i)   (THEOREM_F lemma 8.2)."""
    th, lw = theta_grid() if theta is None else theta
    h = np.asarray(h, float)
    T, nk = h.shape
    srt = np.sort(h, axis=1)
    top1, top2 = srt[:, -1], srt[:, -2]
    comp = np.where(h == top1[:, None], np.where((h == top1[:, None]).sum(1, keepdims=True) > 1, top1[:, None],
                                                 top2[:, None]), top1[:, None])
    A = h[:, :, None] * np.log1p(th)[None, None, :] + comp[:, :, None] * np.log1p(-th)[None, None, :] + lw
    return _logsumexp(A, axis=2)


# ============================================================================ independence part
class Independence:
    """frozen-v2 independence e-value generalised: index split t mod den < num -> D0; two fitted_single components
    (background uniform; background = D0 marginal product smoothed with s pseudocounts towards the ideal marginals),
    profile-ML key and eta on D0, Qhat = (1-eps)[B + eta (m_d0 - B)] + eps/ncell; denominator = D1 product MLE."""

    def __init__(self, r, ma, mb, Va, Vb, num=2, den=8, eps=0.01, smooth=16.0, weights=(0.5, 0.5),
                 backgrounds=("uniform", "product_d0")):
        self.r, self.ma, self.mb = r, ma, mb
        self.Ma, self.Mb = 1 << ma, 1 << mb
        self.ncell = self.Ma * self.Mb
        self.num, self.den = int(num), int(den)
        self.eps, self.smooth = float(eps), float(smooth)
        self.laws = vis_laws(r, Va, Vb)
        P0 = ideal_laws(r, ma, mb)[0].reshape(self.Ma, self.Mb)
        self.pa_ref, self.pb_ref = P0.sum(1), P0.sum(0)
        self.backgrounds = list(backgrounds)
        w = np.asarray(weights, float)
        self.logcw = np.log(w / w.sum())

    def split_sizes(self, N):
        q, rr = divmod(int(N), self.den)
        n0 = q * self.num + min(rr, self.num)
        return n0, int(N) - n0

    def _background_d0(self, c0):
        T = c0.shape[0]
        n0 = c0.sum(1)
        C = c0.reshape(T, self.Ma, self.Mb)
        a0, b0 = C.sum(2), C.sum(1)
        s = self.smooth
        pa = (a0 + s * self.pa_ref[None, :]) / (n0 + s)[:, None]
        pb = (b0 + s * self.pb_ref[None, :]) / (n0 + s)[:, None]
        return (pa[:, :, None] * pb[:, None, :]).reshape(T, self.ncell)

    @staticmethod
    def profile_eta(c0, B, Pm, iters=40):
        T = c0.shape[0]
        nk = Pm.shape[0]
        B = np.broadcast_to(B, c0.shape)
        Dm = Pm[None, :, :] - B[:, None, :]
        c = c0[:, None, :]

        def score(eta):
            den = B[:, None, :] + eta[:, :, None] * Dm
            r = Dm / den
            return (c * r).sum(2), -(c * r * r).sum(2)

        lo, hi = np.zeros((T, nk)), np.ones((T, nk))
        g0, _ = score(lo)
        g1, _ = score(hi)
        eta = np.full((T, nk), 0.5)
        for _ in range(iters):
            g, h = score(eta)
            lo = np.where(g > 0, eta, lo)
            hi = np.where(g <= 0, eta, hi)
            new = eta - g / np.where(h < 0, h, -1e300)
            bad = (new <= lo) | (new >= hi) | ~np.isfinite(new)
            eta = np.where(bad, 0.5 * (lo + hi), new)
        eta = np.where(g0 <= 0, 0.0, np.where(g1 >= 0, 1.0, eta))
        ll = (c * np.log(B[:, None, :] + eta[:, :, None] * Dm)).sum(2)
        return eta, ll

    def comp_loglik(self, bg, c0, c1, iters=40):
        T = c1.shape[0]
        if bg == "uniform":
            B = np.broadcast_to(np.full(self.ncell, 1.0 / self.ncell), c0.shape)
        else:
            B = self._background_d0(c0)
        eta, ll = self.profile_eta(c0, B, self.laws, iters)
        best = np.argmax(ll, axis=1)
        e = eta[np.arange(T), best]
        Q = (1.0 - self.eps) * (B + e[:, None] * (self.laws[best] - B)) + self.eps / self.ncell
        return (c1 * np.log(Q)).sum(1)

    def log_e(self, d0, d1, chunk=64, iters=40):
        c0 = np.atleast_2d(np.asarray(d0, dtype=float)).reshape(-1, self.ncell)
        c1 = np.atleast_2d(np.asarray(d1, dtype=float)).reshape(-1, self.ncell)
        out = np.empty(c1.shape[0])
        for s in range(0, c1.shape[0], chunk):
            a, b = c0[s:s + chunk], c1[s:s + chunk]
            T = b.shape[0]
            n1 = b.sum(1)
            C = b.reshape(T, self.Ma, self.Mb)
            num = np.stack([self.comp_loglik(bg, a, b, iters) for bg in self.backgrounds], axis=1)
            num = _logsumexp(num + self.logcw[None, :], axis=1)
            den = _xlogx_over_n(C.sum(2), n1) + _xlogx_over_n(C.sum(1), n1)
            out[s:s + chunk] = num - den
        return out


# ============================================================================ the generalised rule
class RuleSR:
    """generalised rule S.  stat: "vis" (frozen family with visibilities Va, Vb) or "cand_round" / "cand_map"
    (rule C indicator statistics).  alpha1 default alpha_alloc(r)."""

    def __init__(self, r, Va, Vb, stat="vis", alpha1=None, alpha2=ALPHA2, eta0=0.5, indep=True):
        self.r = int(r)
        self.ma, self.mb = len(Va), len(Vb)
        self.Ma, self.Mb = 1 << self.ma, 1 << self.mb
        self.ncell = self.Ma * self.Mb
        self.Va, self.Vb = list(Va), list(Vb)
        self.alpha1 = alpha_alloc(r)[0] if alpha1 is None else float(alpha1)
        self.alpha2 = float(alpha2)
        self.thr1 = math.log(1.0 / self.alpha1)
        self.thr2 = math.log(1.0 / self.alpha2)
        if stat == "vis":
            f = stat_vis(r, Va, Vb, eta0)
        elif stat == "cand_round":
            f = stat_candidate(cand_round(r, self.ma, self.mb), r)
        elif stat == "cand_map":
            f = stat_candidate(cand_map(vis_laws(r, Va, Vb)), r)
        else:
            raise ValueError(stat)
        self.stat = stat
        self.pt = PairTests(f, normalize=(stat == "vis"))     # indicator statistics: b = 1 (Y in {-1, 0, 1})
        self.ind = Independence(r, self.ma, self.mb, Va, Vb) if indep else None

    def decide_from_parts(self, Lm, LI, thr1=None, thr2=None):
        thr1 = self.thr1 if thr1 is None else thr1
        thr2 = self.thr2 if thr2 is None else thr2
        T = Lm.shape[0]
        passes = Lm >= thr1
        npass = passes.sum(1)
        d_hat = np.argmax(Lm, axis=1) + 1
        indep = LI >= thr2
        certified = (npass == 1) & passes[np.arange(T), d_hat - 1] & indep
        return dict(d_hat=d_hat, certified=certified, cert_key=np.where(certified, d_hat, 0), n_pass=npass,
                    passes=passes, indep_reject=indep)

    def decide(self, full, d0, d1):
        full = np.asarray(full, float).reshape(-1, self.ncell)
        Lm, LE = self.pt.min_log_e(full)
        LI = self.ind.log_e(d0, d1)
        out = self.decide_from_parts(Lm, LI)
        out.update(pair_min_log_e=Lm, pair_log_e=LE, log_EI=LI)
        return out


# ============================================================================ randomisation (key-blind) e-/p-values
def rand_evalue(h, d):
    """THEOREM_F thm 7: h (nk,) candidate counts over the key set K (one entry per (shot, candidate) in K), d the
    referee's key.  E = |K| h_d / sum_k h_k  (E = 0 if no candidate).  E[E | data] = 1 under H0R."""
    h = np.asarray(h, float)
    s = h.sum()
    return 0.0 if s <= 0 else len(h) * h[d - 1] / s


def rand_pvalue(h, d):
    """rank p-value #{k in K : h_k >= h_d} / |K| (valid under H0R; minimum 1/|K|)."""
    h = np.asarray(h, float)
    return float((h >= h[d - 1]).sum()) / len(h)


def unique_top_evalue(h, d):
    """E = |K| 1{h_d > h_k for all k != d}: E[E | data] <= 1 under H0R; maximum |K|."""
    h = np.asarray(h, float)
    o = np.delete(h, d - 1)
    return float(len(h)) if h[d - 1] > (o.max() if len(o) else -1) else 0.0


# ============================================================================ data models for power studies
def extend_profile(V4, m):
    """per-stage visibilities for m stages from a fitted 4-stage profile: linear interpolation over the normalised
    stage position s/(m-1) (m = 4 returns V4 unchanged)."""
    V4 = np.asarray(V4, float)
    if m == len(V4):
        return V4.copy()
    x4 = np.linspace(0, 1, len(V4))
    return np.interp(np.linspace(0, 1, m), x4, V4)


def model_laws(r, Va, Vb, eta):
    """Q_d = eta m^vis_d + (1 - eta) pa x pb (pa, pb = key-independent model marginals): (r-1, ncell)."""
    P = vis_laws(r, Va, Vb)
    Ma, Mb = 1 << len(Va), 1 << len(Vb)
    A = P[0].reshape(Ma, Mb)
    B = np.outer(A.sum(1), A.sum(0)).ravel()
    Q = eta * P + (1.0 - eta) * B[None, :]
    return Q / Q.sum(1, keepdims=True)


def wilson(k, n, z=1.959963984540054):
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, c - h), min(1.0, c + h))
