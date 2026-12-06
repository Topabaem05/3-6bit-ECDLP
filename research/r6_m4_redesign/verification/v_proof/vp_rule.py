"""vp_rule.py -- V-proof's OWN implementation of rule S (R6 / M4 redesign).

Written from THEOREM.md (w6_rigorous) and prereg_rule_s.json ONLY.  It does NOT import rule_s.py, decoder.py,
dmsim or any W-track module.  Every formula below is my reading of THEOREM.md section 0 / 0.0 / 0.1:

  ideal law      P(u,v|j) = (1/11) sum_k F_16(k/11 - u/16) F_16(kj/11 - v/16)
  vis model      A_V(u|phi) = prod_{s=0}^{3} 1/2 (1 + V_s cos(2 pi 2^{3-s} (phi - u/16)))
                 m_j(u,v)  = (1/11) sum_k A_Va(u|k/11) A_Vb(v|kj/11)
  statistic      f_j = DC[ log(0.5 m_j + 0.5/256) ],  DC = uniform double centering
  pair scale     b_ji = max_x (f_i - f_j);  Y_ji = (f_j - f_i)/b_ji >= -1
  theta grid     geometric, 12 points, 0.05 .. 0.95, equal weights
  pair e-value   E_ji = (1/12) sum_k prod_t (1 + theta_k Y_ji(x_t))
  split          t mod 8 < 2 -> D0
  independence   two components (uniform background / D0-product background smoothed toward the ideal marginals with
                 16 pseudo-counts); per component profile ML over (d0 in 1..10, eta in [0,1]) of
                 sum_{x in D0} log(eta m_d0 + (1-eta) bg) ; Qhat_c = 0.99 [eta m_d0 + (1-eta) bg] + 0.01/256
                 E_I = 1/2 sum_c prod_{D1} Qhat_c / prod_{D1} phat_a(u) phat_b(v)   (D1 empirical marginals)
  decision       A_j = all 9 log E_ji >= log(1/alpha1);  certify j iff A_j, no other A_k, log E_I >= log(1/alpha2)

Choices that THEOREM.md / prereg do NOT pin down (recorded as under-specification, see RESULTS.md):
  U1 eta optimiser / grid       -> I use exact maximisation on [0,1] (concave; bisection on the derivative, 80 steps)
  U2 likelihood inside the fit  -> the bracket eta m + (1-eta) bg (not the 0.99/0.01-smoothed Qhat)
  U3 tie in d0                  -> smallest key
  U4 "ideal_marginals"          -> marginals of the ideal law P(u,v|j) (d-independent), not of the vis model
  U5 smoothing formula          -> ptilde_a(u) = (a0(u) + 16 ia(u)) / (n0 + 16)
"""
from __future__ import annotations

import json
import math

import numpy as np
from scipy.special import logsumexp

R = 11
M = 16
PREREG = "/Users/topamini/code/양자연구/research/r6_m4_redesign/w6_rigorous/prereg_rule_s.json"


def fejer(Mm, x):
    x = np.asarray(x, dtype=float)
    s = np.sin(np.pi * x)
    out = np.ones_like(x)
    nz = np.abs(s) > 1e-12
    out[nz] = (np.sin(np.pi * Mm * x[nz]) / (Mm * s[nz])) ** 2
    return out


def ideal(j):
    u = np.arange(M)[:, None]
    v = np.arange(M)[None, :]
    P = np.zeros((M, M))
    for k in range(R):
        P += fejer(M, k / R - u / M + 0 * v) * fejer(M, ((k * j) % R) / R - v / M + 0 * u)
    return P / R


def A_vis(V, phi):
    """A_V(u | phi) for u = 0..15 (vector)."""
    u = np.arange(M)
    out = np.ones(M)
    m = 4
    for s in range(m):
        out = out * 0.5 * (1.0 + V[s] * np.cos(2 * np.pi * (2 ** (m - 1 - s)) * (phi - u / M)))
    return out


def vis_model(j, Va, Vb):
    P = np.zeros((M, M))
    for k in range(R):
        P += np.outer(A_vis(Va, k / R), A_vis(Vb, ((k * j) % R) / R))
    return P / R


def double_center(F):
    return F - F.mean(1, keepdims=True) - F.mean(0, keepdims=True) + F.mean()


class MyRuleS:
    def __init__(self, design="L-direct/T5/(4,4)", alpha1=None, alpha2=None, prereg=PREREG):
        pr = json.load(open(prereg))["rule"]
        self.pr = pr
        des = pr["designs"][design]
        self.Va = np.array(des["Va"], float)
        self.Vb = np.array(des["Vb"], float)
        self.alpha1 = pr["alpha1"] if alpha1 is None else alpha1
        self.alpha2 = pr["alpha2"] if alpha2 is None else alpha2
        st = pr["statistic"]
        assert st["family"] == "llr_etamix" and st["model"] == "vis" and st["center"] == "uniform"
        eta0 = st["eta0"]
        # models (rows = key 1..10, flattened x = 16u+v)
        self.m = np.array([vis_model(j, self.Va, self.Vb).ravel() for j in range(1, 11)])
        self.ideal = np.array([ideal(j).ravel() for j in range(1, 11)])
        F = np.log(eta0 * self.m + (1 - eta0) / 256.0)
        self.f = np.array([double_center(F[j].reshape(M, M)).ravel() for j in range(10)])
        # pair scales and increments
        self.b = np.full((10, 10), np.nan)
        self.Y = np.zeros((10, 10, 256))
        for j in range(10):
            for i in range(10):
                if i == j:
                    continue
                self.b[j, i] = np.max(self.f[i] - self.f[j])
                self.Y[j, i] = (self.f[j] - self.f[i]) / self.b[j, i]
        tg = pr["theta_grid"]
        assert tg["kind"] == "geometric"
        K = tg["K"]
        self.theta = tg["lo"] * (tg["hi"] / tg["lo"]) ** (np.arange(K) / (K - 1))
        self.logw = np.full(K, -math.log(K))
        # log(1 + theta Y) table: (10, 10, K, 256)
        self.L = np.log1p(self.theta[None, None, :, None] * self.Y[:, :, None, :])
        ind = pr["independence"]
        self.num, self.den = ind["split"]["num"], ind["split"]["den"]
        self.comps = ind["components"]
        ia = self.ideal.reshape(10, M, M).sum(2)
        ib = self.ideal.reshape(10, M, M).sum(1)
        assert np.abs(ia - ia[0]).max() < 1e-12 and np.abs(ib - ib[0]).max() < 1e-12  # d-independent marginals
        self.ia, self.ib = ia[0], ib[0]
        self.t1 = math.log(1.0 / self.alpha1)
        self.t2 = math.log(1.0 / self.alpha2)

    # ---------------------------------------------------------------- split sizes
    def split_sizes(self, N):
        n0 = self.num * (N // self.den) + min(N % self.den, self.num)
        return n0, N - n0

    # ---------------------------------------------------------------- pair tests
    def pair_log_e(self, full):
        """full (T,256) counts -> (T,10,10) log E_ji (diag nan)."""
        full = np.atleast_2d(np.asarray(full, float))
        S = (full @ self.L.reshape(-1, 256).T).reshape(full.shape[0], 10, 10, -1)  # log prod per theta
        out = logsumexp(S + self.logw[None, None, None, :], axis=3)
        idx = np.arange(10)
        out[:, idx, idx] = np.nan
        return out

    # ---------------------------------------------------------------- independence
    def _bg(self, comp, d0):
        T = d0.shape[0]
        if comp["background"] == "uniform":
            return np.full((T, 256), 1.0 / 256)
        assert comp["background"] == "product_d0" and comp["smooth_reference"] == "ideal_marginals"
        c = comp["smooth_pseudocounts"]
        n0 = d0.sum(1, keepdims=True)
        a0 = d0.reshape(T, M, M).sum(2)
        b0 = d0.reshape(T, M, M).sum(1)
        pa = (a0 + c * self.ia[None, :]) / (n0 + c)
        pb = (b0 + c * self.ib[None, :]) / (n0 + c)
        return (pa[:, :, None] * pb[:, None, :]).reshape(T, 256)

    def _fit(self, d0, bg, iters=80):
        """profile ML over (key, eta in [0,1]) of sum_x d0_x log(eta m_k + (1-eta) bg). Returns (key_idx, eta)."""
        T = d0.shape[0]
        best_ll = np.full(T, -np.inf)
        best_k = np.zeros(T, int)
        best_eta = np.zeros(T)
        all_ll = np.zeros((T, 10))
        for k in range(10):
            mk = self.m[k][None, :]
            diff = mk - bg

            def dL(eta):
                den = eta[:, None] * mk + (1 - eta[:, None]) * bg
                return (d0 * diff / den).sum(1)
            lo = np.zeros(T)
            hi = np.ones(T)
            g0 = dL(lo)
            g1 = dL(hi)
            eta = np.where(g0 <= 0, 0.0, np.where(g1 >= 0, 1.0, np.nan))
            todo = np.isnan(eta)
            if todo.any():
                l, h = lo[todo], hi[todo]
                dd, bb, df = d0[todo], bg[todo], diff[todo]
                for _ in range(iters):
                    mid = 0.5 * (l + h)
                    den = mid[:, None] * mk + (1 - mid[:, None]) * bb
                    g = (dd * df / den).sum(1)
                    pos = g > 0
                    l = np.where(pos, mid, l)
                    h = np.where(pos, h, mid)
                eta[todo] = 0.5 * (l + h)
            q = eta[:, None] * mk + (1 - eta[:, None]) * bg
            ll = np.where(d0 > 0, d0 * np.log(q), 0.0).sum(1)
            all_ll[:, k] = ll
            tol = 1e-12 * np.maximum(1.0, np.abs(np.where(np.isfinite(best_ll), best_ll, 0.0)))
            better = (ll > best_ll + tol) | ~np.isfinite(best_ll)  # strict -> ties keep smaller key
            best_ll = np.where(better, ll, best_ll)
            best_k = np.where(better, k, best_k)
            best_eta = np.where(better, eta, best_eta)
        srt = np.sort(all_ll, 1)
        self._last_gaps.append(srt[:, -1] - srt[:, -2])  # gap best - second best key (0 = exact tie)
        return best_k, best_eta

    def qhats(self, d0):
        d0 = np.atleast_2d(np.asarray(d0, float))
        out = []
        self._last_gaps = []
        for comp in self.comps:
            assert comp["kind"] == "fitted_single" and comp["model"] == "vis"
            bg = self._bg(comp, d0)
            k, eta = self._fit(d0, bg)
            eps = comp["eps"]
            Q = (1 - eps) * (eta[:, None] * self.m[k] + (1 - eta[:, None]) * bg) + eps / 256.0
            out.append(Q)
        return out

    def log_e_indep(self, d0, d1):
        d0 = np.atleast_2d(np.asarray(d0, float))
        d1 = np.atleast_2d(np.asarray(d1, float))
        T = d1.shape[0]
        n1 = d1.sum(1)
        a1 = d1.reshape(T, M, M).sum(2)
        b1 = d1.reshape(T, M, M).sum(1)
        with np.errstate(divide="ignore", invalid="ignore"):
            den = np.where(a1 > 0, a1 * np.log(a1 / n1[:, None]), 0.0).sum(1) + \
                np.where(b1 > 0, b1 * np.log(b1 / n1[:, None]), 0.0).sum(1)
        Qs = self.qhats(d0)
        w = 1.0 / len(Qs)
        nums = np.array([(d1 * np.log(Q)).sum(1) for Q in Qs])  # (C,T)
        num = logsumexp(nums + math.log(w), axis=0)
        out = num - den
        out[n1 == 0] = 0.0
        return out

    # ---------------------------------------------------------------- decision
    def decide_batch(self, full, d0, d1):
        full = np.atleast_2d(np.asarray(full, float))
        P = self.pair_log_e(full)
        Pm = np.where(np.isnan(P), np.inf, P).min(2)  # (T,10) min over i != j
        passes = Pm >= self.t1
        npass = passes.sum(1)
        LI = self.log_e_indep(d0, d1)
        ind = LI >= self.t2
        key = np.where(npass == 1, passes.argmax(1) + 1, 0)
        cert = (npass == 1) & ind
        dhat = Pm.argmax(1) + 1
        return dict(pair_log_e=P, pair_min=Pm, passes=passes, n_pass=npass, log_EI=LI, indep=ind,
                    certified=cert, cert_key=np.where(cert, key, 0), d_hat=dhat)

    # ---------------------------------------------------------------- helpers
    def counts_from_cells(self, cells):
        cells = np.asarray(cells, int)
        t = np.arange(len(cells))
        in0 = (t % self.den) < self.num
        full = np.bincount(cells, minlength=256).astype(float)
        d0 = np.bincount(cells[in0], minlength=256).astype(float)
        return full, d0, full - d0

    def margins(self, Q, d):
        """min_j E_Q[f_d - f_j] and per-j array (Q flattened 256)."""
        Q = np.asarray(Q, float).ravel()
        e = self.f @ Q
        mm = np.array([e[d - 1] - e[j] for j in range(10)])
        mm[d - 1] = np.inf
        return float(mm.min()), int(mm.argmin() + 1), mm


def sample_split(Q, N, T, rng, num=2, den=8):
    n0 = num * (N // den) + min(N % den, num)
    n1 = N - n0
    Q = np.asarray(Q, float).ravel()
    Q = Q / Q.sum()
    d0 = rng.multinomial(n0, Q, size=T).astype(float)
    d1 = rng.multinomial(n1, Q, size=T).astype(float)
    return d0 + d1, d0, d1


def wilson(k, n, z=1.959964):
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, c - h), min(1.0, c + h))
