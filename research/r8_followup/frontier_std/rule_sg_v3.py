"""rule_sg_v3.py -- rule S v3 generalised to a prime subgroup order r and registers (m_a, m_b)  ("rule S-g v3").

CANONICAL IMPLEMENTATION OF THIS TRACK (frontier_std).  It is the frozen r = 11 rule S v3
(r6_m4_redesign/w9_rules3/rule_s_v3.py + prereg_rule_s_v3.json, MILESTONE_H H-D4) with exactly these changes:
  * keys 1..r-1 instead of 1..10; ordered pair tests (r-1)(r-2), r-2 per key;
  * cells 2^ma x 2^mb (x = u * Mb + v) instead of 16 x 16;
  * alpha1(r) = 9e-7 / (r - 2) (r = 11: 1e-7, the registered value), alpha2 = 1e-7  -> per-key bound
    max(alpha2, (r-2) alpha1) = 9e-7 under class (i)/(ii) (FR-S THEOREM_F, theorems 2', 4');
  * the visibility vectors Va (length ma), Vb (length mb) are constructor arguments (r = 11: the registered H-direct
    design values); the ideal reference marginals are those of P(u, v | 1) at (r, ma, mb);
  * SWAP alarm key = k^-1 mod r (KAT keys must satisfy k not in {1, r-1}).
Everything else is the v3 code: statistic llr_etamix (eta0 = 0.5) on the visibility model, uniform double centring,
normalised pair increments, theta grid geometric 0.05..0.95 (12 points, equal weights), independence test with the
two 'fitted_single' components (uniform / D0-product background, pseudo-count 16 towards the ideal marginals,
eps 0.01, equal weights), index split t mod 8 < 2 -> D0, safeguarded Newton eta solver (40 iterations), and the
**D0 key-tie rule of v3**: L_max = max_j L_j, tol = 1e-9 * max(1, |L_max|), d0 = smallest j with L_j >= L_max - tol.
Decision: certify j iff all r-2 pair tests (j, i) reach log(1/alpha1), no other key passes, log E_I >= log(1/alpha2).

At r = 11, (4, 4), the registered visibilities and alpha1 = 1e-7 this module must reproduce rule_s_v3.RuleS
decision for decision (t0_selftest.py checks every pair log-e, log E_I, D0 key, tie size and decision on random,
simulated and constructed-tie tables).

Simulation helpers margins()/growth() take a law and are for simulation only.
"""
from __future__ import annotations

import math
from functools import lru_cache

import numpy as np

ALPHA2 = 1e-7
BETA_KEY = 9e-7
TIE_REL_TOL = 1e-9
ETA_ITERS = 40
THETA_SPEC = dict(kind="geometric", lo=0.05, hi=0.95, K=12)
SPLIT = (2, 8)
ETA0 = 0.5
INDEP_COMPONENTS = (
    dict(background="uniform", eps=0.01, smooth_pseudocounts=16.0, smooth_reference="ideal_marginals", weight=1.0),
    dict(background="product_d0", eps=0.01, smooth_pseudocounts=16.0, smooth_reference="ideal_marginals", weight=1.0),
)


def alpha1_of(r):
    return BETA_KEY / (r - 2)


# ============================================================================ ideal law (verbatim W2 formula)
def fejer(M: int, x) -> np.ndarray:
    x = np.asarray(x, dtype=float)
    f = x - np.round(x)
    out = np.ones_like(f)
    nz = np.abs(f) > 1e-13
    out[nz] = (np.sin(np.pi * M * f[nz]) / (M * np.sin(np.pi * f[nz]))) ** 2
    return out


@lru_cache(maxsize=None)
def _ideal_joint_cached(d: int, ma: int, mb: int, r: int) -> np.ndarray:
    Ma, Mb = 1 << ma, 1 << mb
    k = np.arange(r)
    fu = fejer(Ma, k[:, None] / r - np.arange(Ma)[None, :] / Ma)
    fv = fejer(Mb, ((k * d) % r)[:, None] / r - np.arange(Mb)[None, :] / Mb)
    P = fu.T @ fv / r
    P.setflags(write=False)
    return P


def ideal_joint(d, ma, mb, r):
    return _ideal_joint_cached(int(d) % r, int(ma), int(mb), int(r))


def ideal_models(r, ma, mb):
    return np.array([ideal_joint(j, ma, mb, r).ravel() for j in range(1, r)], dtype=float)


def stage_kernel(m, phi, V):
    M = 1 << m
    u = np.arange(M)
    out = np.ones((len(phi), M))
    for s in range(m):
        j = m - 1 - s
        out *= 0.5 * (1.0 + float(V[s]) * np.cos(2 * np.pi * (2 ** j) * (np.asarray(phi)[:, None] - u[None, :] / M)))
    return out


def vis_models(Va, Vb, r, ma, mb):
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


def theta_grid(spec=THETA_SPEC):
    th = np.geomspace(spec["lo"], spec["hi"], int(spec["K"]))
    w = np.ones(len(th)) / len(th)
    with np.errstate(divide="ignore"):
        return th, np.log(w)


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


def tie_select(ll, rel_tol=TIE_REL_TOL):
    """v3 D0 key choice: (chosen 0-based index (T,), tie-set size (T,))."""
    ll = np.asarray(ll, dtype=float)
    if not np.all(np.isfinite(ll)):
        raise ValueError("non-finite D0 log-likelihood (Qhat must stay > 0)")
    m = ll.max(axis=1, keepdims=True)
    tol = float(rel_tol) * np.maximum(1.0, np.abs(m))
    tied = ll >= m - tol
    return np.argmax(tied, axis=1), tied.sum(1)


class RuleSgV3:
    def __init__(self, r, ma, mb, Va, Vb, alpha1=None, alpha2=ALPHA2, tie_rel_tol=TIE_REL_TOL):
        self.r, self.ma, self.mb = int(r), int(ma), int(mb)
        if len(Va) != self.ma or len(Vb) != self.mb:
            raise ValueError("visibility vectors must have lengths ma, mb")
        self.Va, self.Vb = [float(x) for x in Va], [float(x) for x in Vb]
        self.K = self.r - 1
        self.keys = list(range(1, self.r))
        self.Ma, self.Mb = 1 << self.ma, 1 << self.mb
        self.ncell = self.Ma * self.Mb
        self.alpha1 = float(alpha1_of(self.r) if alpha1 is None else alpha1)
        self.alpha2 = float(alpha2)
        self.thr1 = math.log(1.0 / self.alpha1)
        self.thr2 = math.log(1.0 / self.alpha2)
        self.Pideal = ideal_models(self.r, self.ma, self.mb)
        self.pa_ref = self.Pideal[0].reshape(self.Ma, self.Mb).sum(1)
        self.pb_ref = self.Pideal[0].reshape(self.Ma, self.Mb).sum(0)
        # ---- pair statistic (v3: llr_etamix on the vis model, uniform double centring, normalised)
        Pv = vis_models(self.Va, self.Vb, self.r, self.ma, self.mb)
        self.Pvis = Pv
        self.f = double_center(np.log(ETA0 * Pv + (1.0 - ETA0) / self.ncell), self.Ma, self.Mb)
        K = self.K
        self.pairs = [(j, i) for j in range(K) for i in range(K) if i != j]
        Y = np.array([self.f[j] - self.f[i] for j, i in self.pairs])
        b = np.maximum(-Y.min(1), 1e-300)
        self.b = b
        self.Y = Y / b[:, None]
        if self.Y.min() < -1.0 - 1e-12:
            raise ValueError("pair increments must satisfy Y >= -1")
        self.theta, self.logw = theta_grid()
        self.nth = len(self.theta)
        with np.errstate(divide="ignore"):
            LF = np.log1p(self.theta[None, :, None] * np.maximum(self.Y[:, None, :], -1.0))
        self.LF = LF.reshape(len(self.pairs) * self.nth, self.ncell)
        self.jj = np.array([p[0] for p in self.pairs])
        self.ii = np.array([p[1] for p in self.pairs])
        # ---- independence
        self.split_num, self.split_den = SPLIT
        self.tie_rel_tol = float(tie_rel_tol)
        self.eta_iters = ETA_ITERS
        self.components = [dict(c) for c in INDEP_COMPONENTS]
        w = np.array([c["weight"] for c in self.components], float)
        self.comp_weights = w / w.sum()
        for c in self.components:
            c["_laws"] = Pv

    # ---------------------------------------------------------------- split
    def split_sizes(self, N):
        q, rr = divmod(int(N), self.split_den)
        n0 = q * self.split_num + min(rr, self.split_num)
        return n0, int(N) - n0

    def split_index(self, N):
        t = np.arange(int(N))
        return (t % self.split_den) < self.split_num

    def counts_from_cells(self, cells):
        cells = np.asarray(cells, dtype=np.int64)
        m0 = self.split_index(len(cells))
        full = np.bincount(cells, minlength=self.ncell)
        d0 = np.bincount(cells[m0], minlength=self.ncell)
        return full, d0, full - d0

    # ---------------------------------------------------------------- pair tests
    def pair_log_e(self, full):
        full = np.atleast_2d(np.asarray(full, dtype=float)).reshape(-1, self.ncell)
        T = full.shape[0]
        S = full @ self.LF.T
        S = S.reshape(T, len(self.pairs), self.nth) + self.logw[None, None, :]
        L = _logsumexp(S, axis=2)
        out = np.full((T, self.K, self.K), np.nan)
        out[:, self.jj, self.ii] = L
        return out

    # ---------------------------------------------------------------- independence
    def _background_d0(self, c0, comp):
        T = c0.shape[0]
        n0 = c0.sum(1)
        C = c0.reshape(T, self.Ma, self.Mb)
        a0, b0 = C.sum(2), C.sum(1)
        if comp.get("smooth_reference", "ideal_marginals") == "uniform":
            ra, rb = np.full(self.Ma, 1.0 / self.Ma), np.full(self.Mb, 1.0 / self.Mb)
        else:
            ra, rb = self.pa_ref, self.pb_ref
        s = float(comp.get("smooth_pseudocounts", 16.0))
        pa = (a0 + s * ra[None, :]) / (n0 + s)[:, None]
        pb = (b0 + s * rb[None, :]) / (n0 + s)[:, None]
        return (pa[:, :, None] * pb[:, None, :]).reshape(T, self.ncell)

    def profile_eta(self, c0, B, Pm, iters=ETA_ITERS):
        T = c0.shape[0]
        K = Pm.shape[0]
        B = np.broadcast_to(B, c0.shape)
        Dm = Pm[None, :, :] - B[:, None, :]
        c = c0[:, None, :]

        def score(eta):
            den = B[:, None, :] + eta[:, :, None] * Dm
            rr = Dm / den
            return (c * rr).sum(2), -(c * rr * rr).sum(2)

        lo, hi = np.zeros((T, K)), np.ones((T, K))
        g0, _ = score(lo)
        g1, _ = score(hi)
        eta = np.full((T, K), 0.5)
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

    def d0_fit(self, comp, c0):
        T = c0.shape[0]
        if comp.get("background", "product_d0") == "uniform":
            B = np.broadcast_to(np.full(self.ncell, 1.0 / self.ncell), c0.shape)
        else:
            B = self._background_d0(c0, comp)
        eta, ll = self.profile_eta(c0, B, comp["_laws"], iters=self.eta_iters)
        best, tsize = tie_select(ll, self.tie_rel_tol)
        return dict(B=B, eta=eta, ll=ll, key0=best, tie_size=tsize, eta_sel=eta[np.arange(T), best])

    def component_loglik(self, comp, c0, c1, return_fit=False):
        fit = self.d0_fit(comp, c0)
        B, best, e = fit["B"], fit["key0"], fit["eta_sel"]
        Pm = comp["_laws"]
        eps = float(comp.get("eps", 0.01))
        Q = (1.0 - eps) * (B + e[:, None] * (Pm[best] - B)) + eps / self.ncell
        out = (c1 * np.log(Q)).sum(1)
        return (out, fit) if return_fit else out

    def log_e_indep(self, d0, d1, return_fit=False):
        c0 = np.atleast_2d(np.asarray(d0, dtype=float)).reshape(-1, self.ncell)
        c1 = np.atleast_2d(np.asarray(d1, dtype=float)).reshape(-1, self.ncell)
        T = c1.shape[0]
        n1 = c1.sum(1)
        C = c1.reshape(T, self.Ma, self.Mb)
        parts = [self.component_loglik(c, c0, c1, return_fit=True) for c in self.components]
        num = np.stack([p[0] for p in parts], axis=1)
        num = _logsumexp(num + np.log(self.comp_weights)[None, :], axis=1)
        den = _xlogx_over_n(C.sum(2), n1) + _xlogx_over_n(C.sum(1), n1)
        LI = num - den
        if not return_fit:
            return LI
        fit = dict(d0_key=np.stack([p[1]["key0"] + 1 for p in parts], axis=1),
                   d0_eta=np.stack([p[1]["eta_sel"] for p in parts], axis=1),
                   d0_tie_size=np.stack([p[1]["tie_size"] for p in parts], axis=1))
        return LI, fit

    # ---------------------------------------------------------------- decision
    def decide_from_parts(self, LE, LI):
        T = LE.shape[0]
        Lm = np.where(np.isnan(LE), np.inf, LE).min(2)
        passes = Lm >= self.thr1
        npass = passes.sum(1)
        d_hat = np.argmax(Lm, axis=1) + 1
        indep = LI >= self.thr2
        certified = (npass == 1) & passes[np.arange(T), d_hat - 1] & indep
        return dict(d_hat=d_hat, certified=certified, cert_key=np.where(certified, d_hat, 0), passes=passes,
                    n_pass=npass, pair_min_log_e=Lm, log_EI=LI, indep_reject=indep,
                    pair_margin=Lm[np.arange(T), d_hat - 1] - self.thr1, indep_margin=LI - self.thr2)

    def decide_batch(self, full, d0, d1, return_pairs=False, check=True):
        full = np.asarray(full, dtype=float).reshape(-1, self.ncell)
        d0 = np.asarray(d0, dtype=float).reshape(-1, self.ncell)
        d1 = np.asarray(d1, dtype=float).reshape(-1, self.ncell)
        if check:
            if np.any(full < 0) or np.any(d0 < 0) or np.any(d1 < 0):
                raise ValueError("counts must be >= 0")
            if not np.array_equal(full, d0 + d1):
                raise ValueError("full counts must equal D0 + D1")
            n0e, n1e = self.split_sizes(int(full[0].sum()))
            if not (np.all(d0.sum(1) == n0e) and np.all(d1.sum(1) == n1e)):
                raise ValueError("D0/D1 sizes do not match the index split")
        LE = self.pair_log_e(full)
        LI, fit = self.log_e_indep(d0, d1, return_fit=True)
        out = self.decide_from_parts(LE, LI)
        out.update(**fit)
        if return_pairs:
            out["pair_log_e"] = LE
        return out

    def kat_verdict(self, cert_key, k):
        """0 PASS, 1 SWAP_ALARM (certifies k^-1 mod r), 2 PIPELINE_ERROR (another key), 3 NOT_CERTIFIED."""
        ck = np.asarray(cert_key)
        kinv = pow(int(k), -1, self.r)
        v = np.full(ck.shape, 3, int)
        v[ck == k] = 0
        v[(ck != 0) & (ck == kinv) & (ck != k)] = 1
        v[(ck != 0) & (ck != k) & (ck != kinv)] = 2
        return v

    # ---------------------------------------------------------------- SIMULATION ONLY
    def margins_all(self, Q):
        """E_Q[f_j] for all j (K,)."""
        return self.f @ np.asarray(Q, float).ravel()

    def margin(self, Q, d):
        Ef = self.margins_all(Q)
        return min((float(Ef[d - 1] - Ef[j]), j + 1) for j in range(self.K) if j != d - 1)

    def growth(self, Q, d):
        G = self.LF.reshape(len(self.pairs), self.nth, self.ncell) @ np.asarray(Q, float).ravel()
        rows = [p for p, (a, b) in enumerate(self.pairs) if a == d - 1]
        best = G[rows].max(1)
        return float(best.min()), int(self.ii[rows][int(best.argmin())] + 1)


def fit_vis_pooled(laws, r, ma, mb):
    """Per-stage visibilities fitted to a set of laws {d: Q} (W6a/FR-C method: per key minimise
    KL(Q || eta m^vis_d + (1 - eta) B_Q) over (Va, Vb, eta), then average Va, Vb over keys)."""
    from scipy.optimize import minimize
    Vas, Vbs, etas = [], [], []
    k = np.arange(r)
    for d, Q in laws.items():
        Q = np.asarray(Q, float).reshape(1 << ma, 1 << mb)
        B = np.outer(Q.sum(1), Q.sum(0)).ravel()
        q = Q.ravel()
        phi_b = ((k * int(d)) % r) / r

        def unpack(x):
            return 1 / (1 + np.exp(-x[:ma])), 1 / (1 + np.exp(-x[ma:ma + mb])), 1 / (1 + np.exp(-x[-1]))

        def fobj(x):
            Va, Vb, e = unpack(x)
            A = stage_kernel(ma, k / r, Va)
            Bm = stage_kernel(mb, phi_b, Vb)
            m = (A.T @ Bm / r).ravel()
            mix = np.clip(e * m + (1 - e) * B, 1e-300, None)
            return float((q * np.log(np.clip(q, 1e-300, None) / mix)).sum())

        res = minimize(fobj, np.r_[np.full(ma + mb, 1.0), 0.0], method="L-BFGS-B")
        Va, Vb, e = unpack(res.x)
        Vas.append(Va)
        Vbs.append(Vb)
        etas.append(float(e))
    return np.mean(Vas, axis=0), np.mean(Vbs, axis=0), etas
