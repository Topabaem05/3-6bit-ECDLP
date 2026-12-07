"""V-F1b: independent rule-S style certification library (written from THEOREM.md section 0 /
prereg_rule_s_v3.json definitions, not from any producer script).

Geometry: cells x = (u, v) on an A x B grid, flattened x = u*B + v.
Candidate laws m[j] (K x C), keys are labels keys[0..K-1].

Pair statistic (default): f_j = DC[ log(eta0 * m_j + (1 - eta0)/C) ], DC = uniform double centring.
b_ji = max_x (f_i - f_j); Y_ji = (f_j - f_i)/b_ji >= -1.
Pair e-value: E_ji = sum_k w_k prod_t (1 + theta_k Y_ji(x_t)), theta geometric 12 pts 0.05..0.95, w_k = 1/12.
Independence e-value (split universal inference), two components (uniform background, D0 product
background smoothed toward reference marginals with 16 pseudo-counts), D0 profile ML over (key, eta),
smallest-key tie rule, Qhat = 0.99*[eta m_d0 + (1-eta) B] + 0.01/C, denominator = D1 product MLE.
Certify j iff min_i log E_ji >= log(1/alpha1) for j only, and log E_I >= log(1/alpha2).
"""
from __future__ import annotations

import math
import numpy as np

THETAS = 0.05 * (0.95 / 0.05) ** (np.arange(12) / 11.0)
LOGW = math.log(1.0 / 12.0)


def double_centre(F, A, B):
    """F: (K, A*B). Uniform double centring on the A x B grid."""
    G = F.reshape(F.shape[0], A, B)
    G = G - G.mean(axis=2, keepdims=True) - G.mean(axis=1, keepdims=True) + G.mean(axis=(1, 2), keepdims=True)
    return G.reshape(F.shape[0], A * B)


def logsumexp(a, axis=None):
    a = np.asarray(a, dtype=float)
    m = np.max(a, axis=axis, keepdims=True)
    m = np.where(np.isfinite(m), m, 0.0)
    out = np.log(np.sum(np.exp(a - m), axis=axis, keepdims=True)) + m
    return np.squeeze(out, axis=axis) if axis is not None else float(out.ravel()[0])


class RuleS:
    def __init__(self, m, A, B, keys, alpha1=1e-7, alpha2=1e-7, eta0=0.5, f=None, centre=True,
                 ref_marg=None):
        self.m = np.asarray(m, dtype=float)
        self.K, self.C = self.m.shape
        assert self.C == A * B
        self.A, self.B = A, B
        self.keys = list(keys)
        self.alpha1, self.alpha2 = alpha1, alpha2
        if f is None:
            f = np.log(eta0 * self.m + (1.0 - eta0) / self.C)
            if centre:
                f = double_centre(f, A, B)
        self.f = np.asarray(f, dtype=float)
        K = self.K
        # b_ji = max_x (f_i - f_j); log(1 + theta Y_ji(x)) is evaluated lazily on observed cells
        self.b = np.full((K, K), np.nan)
        for j in range(K):
            for i in range(K):
                if i == j:
                    continue
                b = float(np.max(self.f[i] - self.f[j]))
                assert b > 0, (j, i, b)
                self.b[j, i] = b
        if ref_marg is None:
            M3 = self.m.reshape(K, A, B)
            ref_marg = (M3.sum(axis=2).mean(axis=0), M3.sum(axis=1).mean(axis=0))
        self.ref_a, self.ref_b = ref_marg

    # ---------------- pair e-values
    def pair_log_e(self, counts):
        """counts: (C,) -> (K, K) log E_ji (diagonal +inf)."""
        c = np.asarray(counts, dtype=float)
        idx = np.nonzero(c)[0]
        cv = c[idx]
        fx = self.f[:, idx]                                   # (K, n_obs)
        K = self.K
        out = np.full((K, K), np.inf)
        for j in range(K):
            Y = (fx[j][None, :] - fx) / np.where(np.isnan(self.b[j]), 1.0, self.b[j])[:, None]   # (K, n_obs)
            S = np.einsum("kix,x->ik", np.log1p(THETAS[:, None, None] * Y[None, :, :]), cv) + LOGW   # (K, 12)
            row = logsumexp(S, axis=1)
            row[j] = np.inf
            out[j] = row
        return out

    # ---------------- independence e-value
    @staticmethod
    def _profile_eta(n0, mj, Bg, iters=80):
        """argmax_eta in [0,1] of sum n0 log(eta mj + (1-eta) Bg); returns (L, eta)."""
        sel = n0 > 0
        if not np.any(sel):
            return 0.0, 0.5
        n, a, b = n0[sel], mj[sel], Bg[sel]

        def score(e):
            den = e * a + (1 - e) * b
            with np.errstate(divide="ignore", invalid="ignore"):
                return float(np.sum(n * (a - b) / den))

        def ll(e):
            den = e * a + (1 - e) * b
            with np.errstate(divide="ignore"):
                return float(np.sum(n * np.log(den)))
        if score(0.0) <= 0:
            return ll(0.0), 0.0
        s1 = score(1.0)
        if np.isfinite(s1) and s1 >= 0:
            return ll(1.0), 1.0
        lo, hi = 0.0, 1.0
        for _ in range(iters):
            mid = 0.5 * (lo + hi)
            if score(mid) > 0:
                lo = mid
            else:
                hi = mid
        e = 0.5 * (lo + hi)
        return ll(e), e

    def log_e_indep(self, n0, n1, return_fit=False):
        n0 = np.asarray(n0, dtype=float)
        n1 = np.asarray(n1, dtype=float)
        A, B, C = self.A, self.B, self.C
        N0 = n0.sum()
        a0 = n0.reshape(A, B).sum(axis=1)
        b0 = n0.reshape(A, B).sum(axis=0)
        pa = (a0 + 16 * self.ref_a) / (N0 + 16)
        pb = (b0 + 16 * self.ref_b) / (N0 + 16)
        backgrounds = [np.full(C, 1.0 / C), np.outer(pa, pb).ravel()]
        ells, fits = [], []
        for Bg in backgrounds:
            res = [self._profile_eta(n0, self.m[j], Bg) for j in range(self.K)]
            Ls = np.array([r[0] for r in res])
            Lmax = Ls.max()
            tol = 1e-9 * max(1.0, abs(Lmax))
            jsel = int(np.nonzero(Ls >= Lmax - tol)[0][0])
            eta = res[jsel][1]
            Qh = 0.99 * (eta * self.m[jsel] + (1 - eta) * Bg) + 0.01 / C
            ells.append(float(np.sum(n1 * np.log(Qh))))
            fits.append((self.keys[jsel], eta))
        N1 = n1.sum()
        a1 = n1.reshape(A, B).sum(axis=1)
        b1 = n1.reshape(A, B).sum(axis=0)
        with np.errstate(divide="ignore", invalid="ignore"):
            den = float(np.sum(np.where(a1 > 0, a1 * np.log(a1 / N1), 0.0)) +
                        np.sum(np.where(b1 > 0, b1 * np.log(b1 / N1), 0.0)))
        num = logsumexp(np.array(ells) + math.log(0.5))
        val = num - den
        return (val, fits) if return_fit else val

    # ---------------- decision
    def decide(self, full, n0, n1):
        PL = self.pair_log_e(full)
        minpair = PL.min(axis=1)
        thr1 = math.log(1 / self.alpha1)
        thr2 = math.log(1 / self.alpha2)
        A_set = [self.keys[j] for j in range(self.K) if minpair[j] >= thr1]
        lei, fits = self.log_e_indep(n0, n1, return_fit=True)
        cert = A_set[0] if (len(A_set) == 1 and lei >= thr2) else None
        dhat = self.keys[int(np.argmax(minpair))]
        return {"certified": cert, "A_set": A_set, "min_pair_log_e": {self.keys[j]: float(minpair[j]) for j in range(self.K)},
                "log_e_indep": float(lei), "d0_fits": fits, "dhat": dhat, "thr1": thr1, "thr2": thr2}


def split_counts_random(cells, C, rng, num=2, den=8):
    """Counts only (no shot order): random order, then t mod den < num -> D0."""
    cells = np.asarray(cells)
    perm = rng.permutation(len(cells))
    t = np.arange(len(cells))
    d0 = cells[perm[(t % den) < num]]
    d1 = cells[perm[(t % den) >= num]]
    return np.bincount(cells, minlength=C), np.bincount(d0, minlength=C), np.bincount(d1, minlength=C)


def wilson(k, n, z=1.96):
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, c - h), min(1.0, c + h))
