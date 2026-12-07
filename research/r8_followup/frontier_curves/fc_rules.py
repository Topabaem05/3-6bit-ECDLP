"""fc_rules.py -- rule S generalised to prime r and (m_a, m_b) ("rule S-g").  Same construction as the frozen
R6/W6a rule S v2 (research/r6_m4_redesign/w6_rigorous/THEOREM.md section 0.0, prereg_rule_s.json):
  statistic  f_j = double-centred log(0.5 m^vis_j + 0.5 / ncell), j = 1..r-1, m^vis = per-stage visibility model;
  pair tests b_ji = max_x (f_i - f_j); theta grid 12 geometric points 0.05..0.95, equal weights;
  independence: index split t mod 8 < 2 -> D0; two fitted components (uniform / D0-product background, pseudo-count 16
             towards the ideal marginals), Qhat = 0.99 [eta m^vis_d0 + (1 - eta) B] + 0.01 / ncell;
  decision   certify j iff all r-2 pair tests (j, i) reject at alpha1, no other key passes, E_I >= 1/alpha2.
Guarantee (THEOREM.md, proofs carry over verbatim with 9 -> r-2): per key P(false certification) <= max(alpha2,
(r-2) alpha1).  Default here: alpha1 = 9e-7 / (r-2) (keeps the r = 11 bound 9e-7 for every r), alpha2 = 1e-7.
For r = 11, (4,4) and alpha1 = 1e-7 this reproduces rule_s.py (checked in s5_rules_check.py).
Simulation-only helpers: sample_split, n90 by Monte-Carlo log-bisection.
"""
from __future__ import annotations

import hashlib
import math

import numpy as np

import fc_lib as F

THETA = np.geomspace(0.05, 0.95, 12)
LOGW = np.log(np.full(12, 1.0 / 12))


def _lse(a, axis):
    m = np.max(a, axis=axis, keepdims=True)
    m = np.where(np.isfinite(m), m, 0.0)
    return np.squeeze(m, axis=axis) + np.log(np.sum(np.exp(a - m), axis=axis))


def _xlogx(c, n):
    c = np.asarray(c, float)
    n = np.asarray(n, float)[:, None]
    with np.errstate(divide="ignore", invalid="ignore"):
        t = np.where(c > 0, c * (np.log(np.where(c > 0, c, 1.0)) - np.log(np.maximum(n, 1e-300))), 0.0)
    return t.sum(1)


class RuleSg:
    def __init__(self, r, ma, mb, Va, Vb, alpha1=None, alpha2=1e-7, split=(2, 8)):
        self.r, self.ma, self.mb = r, ma, mb
        self.Ma, self.Mb = 1 << ma, 1 << mb
        self.n = self.Ma * self.Mb
        self.K = r - 1
        self.alpha1 = alpha1 if alpha1 is not None else 9e-7 / (r - 2)
        self.alpha2 = alpha2
        self.thr1 = math.log(1 / self.alpha1)
        self.thr2 = math.log(1 / self.alpha2)
        self.Pv = F.vis_models(Va, Vb, r, ma, mb)
        self.Pv = np.clip(self.Pv, 0, None)
        Pid = F.ideal_models(r, ma, mb)
        self.pa_ref = Pid[0].reshape(self.Ma, self.Mb).sum(1)
        self.pb_ref = Pid[0].reshape(self.Ma, self.Mb).sum(0)
        f = F.double_center(np.log(0.5 * self.Pv + 0.5 / self.n), self.Ma, self.Mb)
        self.f = f
        K = self.K
        self.jj, self.ii = np.where(~np.eye(K, dtype=bool))
        Y = f[self.jj] - f[self.ii]
        b = np.maximum(-Y.min(1), 1e-300)
        self.Y = Y / b[:, None]
        LF = np.log1p(THETA[None, :, None] * np.maximum(self.Y[:, None, :], -1.0))
        self.LF = LF.reshape(len(self.jj) * len(THETA), self.n)
        self.split = split

    # ---------------------------------------------------------------- pair tests
    def pair_min(self, full):
        """(T, K) min over i of log E_{j,i}."""
        T = full.shape[0]
        S = (full @ self.LF.T).reshape(T, len(self.jj), len(THETA)) + LOGW[None, None, :]
        L = _lse(S, 2)
        out = np.full((T, self.K, self.K), np.inf)
        out[:, self.jj, self.ii] = L
        return out.min(2)

    def margin(self, Q, d):
        Ef = self.f @ np.asarray(Q, float).ravel()
        return float(min(Ef[d - 1] - Ef[j] for j in range(self.K) if j != d - 1))

    def growth(self, Q, d):
        G = self.LF.reshape(len(self.jj), len(THETA), self.n) @ np.asarray(Q, float).ravel()
        rows = np.where(self.jj == d - 1)[0]
        best = G[rows].max(1)
        return float(best.min()), int(self.ii[rows][best.argmin()] + 1)

    # ---------------------------------------------------------------- independence
    def _bg_d0(self, c0):
        T = c0.shape[0]
        n0 = c0.sum(1)
        C = c0.reshape(T, self.Ma, self.Mb)
        s = 16.0
        pa = (C.sum(2) + s * self.pa_ref[None]) / (n0 + s)[:, None]
        pb = (C.sum(1) + s * self.pb_ref[None]) / (n0 + s)[:, None]
        return (pa[:, :, None] * pb[:, None, :]).reshape(T, self.n)

    def _profile(self, c0, B, iters=40):
        T = c0.shape[0]
        K = self.K
        B = np.broadcast_to(B, c0.shape)
        Pm = self.Pv
        lo, hi = np.zeros((T, K)), np.ones((T, K))

        def score(eta):
            den = B[:, None, :] + eta[:, :, None] * (Pm[None] - B[:, None, :])
            rr = (Pm[None] - B[:, None, :]) / den
            return (c0[:, None, :] * rr).sum(2), -(c0[:, None, :] * rr * rr).sum(2)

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
        ll = (c0[:, None, :] * np.log(np.clip(B[:, None, :] + eta[:, :, None] * (Pm[None] - B[:, None, :]), 1e-300, None))).sum(2)
        return eta, ll

    def log_e_indep(self, d0, d1):
        T = d1.shape[0]
        n1 = d1.sum(1)
        U = np.full(self.n, 1.0 / self.n)
        parts = []
        for bg in ("uniform", "product_d0"):
            B = np.broadcast_to(U, d0.shape) if bg == "uniform" else self._bg_d0(d0)
            eta, ll = self._profile(d0, B)
            best = np.argmax(ll, axis=1)
            e = eta[np.arange(T), best]
            Q = 0.99 * (B + e[:, None] * (self.Pv[best] - B)) + 0.01 / self.n
            parts.append((d1 * np.log(Q)).sum(1))
        num = _lse(np.stack(parts, 1) + np.log(0.5), 1)
        C = d1.reshape(T, self.Ma, self.Mb)
        den = _xlogx(C.sum(2), n1) + _xlogx(C.sum(1), n1)
        return num - den

    def decide(self, full, d0, d1):
        Lm = self.pair_min(full.astype(float))
        LI = self.log_e_indep(d0.astype(float), d1.astype(float))
        T = Lm.shape[0]
        passes = Lm >= self.thr1
        npass = passes.sum(1)
        d_hat = np.argmax(Lm, axis=1) + 1
        cert = (npass == 1) & passes[np.arange(T), d_hat - 1] & (LI >= self.thr2)
        return d_hat, cert, LI, Lm

    def sizes(self, N):
        num, den = self.split
        q, rr = divmod(int(N), den)
        n0 = q * num + min(rr, num)
        return n0, int(N) - n0


def sample_split(Q, n0, n1, T, rng):
    Q = np.clip(np.asarray(Q, float).ravel(), 0, None)
    Q = Q / Q.sum()
    d0 = rng.multinomial(n0, Q, size=T) if n0 > 0 else np.zeros((T, Q.size), np.int64)
    d1 = rng.multinomial(n1, Q, size=T)
    return d0 + d1, d0, d1


def seed_of(s):
    return int(hashlib.sha256(s.encode()).hexdigest()[:12], 16)


def p_cert(rule, Q, d, N, trials, tag, chunk=500):
    rng = np.random.default_rng(seed_of(tag))
    ok = false = 0
    done = 0
    n0, n1 = rule.sizes(N)
    while done < trials:
        m = min(chunk, trials - done)
        full, d0, d1 = sample_split(Q, n0, n1, m, rng)
        dh, cert, _, _ = rule.decide(full, d0, d1)
        ok += int((cert & (dh == d)).sum())
        false += int((cert & (dh != d)).sum())
        done += m
    return ok / trials, false


def n_quantile(rule, Q, d, target=0.9, trials=600, tag="", n_lo=64, n_max=1 << 23, rel=0.04):
    """smallest N (log-bisection) with P(certified & correct) >= target; inf if not reached by n_max.
    Monte-Carlo with `trials` tables per point (common seed per point)."""
    false_total = 0
    N = n_lo
    p, f = p_cert(rule, Q, d, N, trials, f"{tag}|{N}")
    false_total += f
    while p < target:
        lo = N
        N *= 2
        if N > n_max:
            return math.inf, false_total
        p, f = p_cert(rule, Q, d, N, trials, f"{tag}|{N}")
        false_total += f
    hi = N
    lo = max(n_lo, hi // 2) if hi > n_lo else n_lo
    if hi == n_lo:
        return hi, false_total
    while hi / lo > 1 + rel:
        mid = int(round(math.sqrt(lo * hi)))
        p, f = p_cert(rule, Q, d, mid, trials, f"{tag}|{mid}")
        false_total += f
        if p >= target:
            hi = mid
        else:
            lo = mid
    return hi, false_total


def fit_vis(Q, d, r, ma, mb):
    """per-stage visibilities fitted to one law (as W6a s1_visfit: KL(Q || eta m^vis_d + (1-eta) B_Q))."""
    from scipy.optimize import minimize
    Q = np.asarray(Q, float).reshape(1 << ma, 1 << mb)
    B = np.outer(Q.sum(1), Q.sum(0)).ravel()
    q = Q.ravel()
    k = np.arange(r)
    phi_b = ((k * d) % r) / r

    def unpack(x):
        return 1 / (1 + np.exp(-x[:ma])), 1 / (1 + np.exp(-x[ma:ma + mb])), 1 / (1 + np.exp(-x[-1]))

    def fobj(x):
        Va, Vb, e = unpack(x)
        A = F.stage_kernel(ma, k / r, Va)
        Bm = F.stage_kernel(mb, phi_b, Vb)
        m = (A.T @ Bm / r).ravel()
        mix = np.clip(e * m + (1 - e) * B, 1e-300, None)
        return float((q * np.log(np.clip(q, 1e-300, None) / mix)).sum())

    res = minimize(fobj, np.r_[np.full(ma + mb, 1.0), 0.0], method="L-BFGS-B")
    Va, Vb, e = unpack(res.x)
    return Va, Vb, float(e), float(res.fun)
