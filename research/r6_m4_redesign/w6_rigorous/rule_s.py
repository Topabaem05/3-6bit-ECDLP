"""rule_s.py -- R6/W6a: finite-sample rigorous certification "rule S" (SPEC section 9) for E(F_7) Shor-ECDLP, r = 11.

Blindness contract (same as W2): the decision functions receive ONLY record counts (or per-shot cells), r = 11,
(m_a, m_b) and the pre-registered parameters.  They never receive Q, the true key or a noise model.

Rule S (see THEOREM.md for the statement and the proofs)
  statistic   f_j(x), j = 1..10, x = (u, v): a d-symmetric public function of the ideal laws P(x | j) (W2 ideal_joint).
              Families: "posterior"   f_j = P_j / sum_k P_k                     (SPEC section 9 default)
                        "tempered"    f_j = P_j^beta / sum_k P_k^beta
                        "etamix_post" f_j = m_j / sum_k m_k,  m_j = eta0 P_j + (1 - eta0) / (Ma Mb)
                        "llr_etamix"  f_j = log m_j
  pair tests  for every ordered pair (j, i), j != i:  Y_ji(x) = (f_j(x) - f_i(x)) / b_ji  with the public constant
              b_ji = max_x (f_i(x) - f_j(x)) > 0 ("normalize": true), or b_ji = 1 ("normalize": false, posterior only,
              exactly the SPEC section 9 form).  Then Y_ji >= -1 on every cell.
              e-value  E_ji = sum_k w_k prod_t (1 + theta_k Y_ji(x_t)),  theta_k in [0, 1),  sum_k w_k = 1.
              H0_ji: E_Q[f_j - f_i] <= 0.  Reject iff log E_ji >= log(1/alpha1).
  independence test (universal inference, split):  D0 / D1 fixed by the shot index (t mod den < num -> D0).
              Qhat = strictly positive law fitted on D0 only:
                 (1 - eps) * [eta_hat P_{d0} + (1 - eta_hat) Bhat] + eps * uniform
                 Bhat = product of the D0 marginals smoothed with s pseudo-counts towards the public ideal marginals,
                 d0, eta_hat = profile maximum likelihood on D0 (eta in [0, 1], safeguarded Newton).
              log E_I = sum_{x in D1} log Qhat(x) - sum_u a1_u log(a1_u / n1) - sum_v b1_v log(b1_v / n1).
              Reject iff log E_I >= log(1/alpha2).
  decision    key j passes iff all 9 tests (j, i) reject.  Certify j iff j passes, it is the ONLY key that passes,
              and the independence test rejects.  d_hat = argmax_j min_i log E_ji (ties -> smallest key) is reported
              whether or not anything is certified.

All arithmetic is in the log domain (log1p, logsumexp): no overflow for any N.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
W2 = "/Users/topamini/code/양자연구/research/r6_m4_redesign/w2_decoder"
if W2 not in sys.path:
    sys.path.insert(0, W2)
import decoder as D  # noqa: E402  (W2: ideal_joint, ideal_marginals; read-only import)

R = 11
KEYS = list(range(1, R))
PREREG_PATH = os.path.join(HERE, "prereg_rule_s.json")


# ============================================================================ statistic families
def ideal_models(ma=4, mb=4):
    """(10, Ma*Mb) ideal laws P(x | j), x = u * Mb + v (row-major [u, v])."""
    return np.array([D.ideal_joint(j, ma, mb).ravel() for j in KEYS], dtype=float)


def family_matrix(stat: dict, ma=4, mb=4):
    """f (10, ncell) for a statistic specification dict."""
    P = ideal_models(ma, mb)
    n = P.shape[1]
    fam = stat["family"]
    if fam == "posterior":
        return P / P.sum(0)
    if fam == "tempered":
        A = P ** float(stat["beta"])
        return A / A.sum(0)
    if fam == "etamix_post":
        e = float(stat["eta0"])
        A = e * P + (1.0 - e) / n
        return A / A.sum(0)
    if fam == "llr_etamix":
        e = float(stat["eta0"])
        return np.log(e * P + (1.0 - e) / n)
    raise ValueError(fam)


def theta_grid(spec: dict):
    """(theta (K,), log weights (K,)) of the pre-registered mixture; weights sum to 1."""
    kind = spec["kind"]
    if kind == "uniform":
        th = np.linspace(spec["lo"], spec["hi"], int(spec["K"]))
    elif kind == "geometric":
        th = np.geomspace(spec["lo"], spec["hi"], int(spec["K"]))
    elif kind == "list":
        th = np.asarray(spec["values"], dtype=float)
    else:
        raise ValueError(kind)
    if not (np.all(th >= 0) and np.all(th < 1)):
        raise ValueError("theta must lie in [0, 1)")
    w = np.asarray(spec.get("weights", np.ones(len(th))), dtype=float)
    w = w / w.sum()
    return th, np.log(w)


def _logsumexp(a, axis):
    m = np.max(a, axis=axis, keepdims=True)
    m = np.where(np.isfinite(m), m, 0.0)
    return np.squeeze(m, axis=axis) + np.log(np.sum(np.exp(a - m), axis=axis))


def _xlogx_over_n(c, n):
    """sum_i c_i log(c_i / n) with 0 log 0 = 0; c (T, k), n (T,)."""
    c = np.asarray(c, dtype=float)
    n = np.asarray(n, dtype=float)[:, None]
    with np.errstate(divide="ignore", invalid="ignore"):
        t = np.where(c > 0, c * (np.log(c) - np.log(np.maximum(n, 1e-300))), 0.0)
    return t.sum(1)


# ============================================================================ the rule
class RuleS:
    def __init__(self, prereg=None, ma=4, mb=4):
        if prereg is None:
            prereg = PREREG_PATH
        if isinstance(prereg, str):
            with open(prereg) as fh:
                prereg = json.load(fh)
        cfg = prereg.get("rule", prereg)
        self.cfg = cfg
        self.ma, self.mb = int(ma), int(mb)
        self.Ma, self.Mb = 1 << self.ma, 1 << self.mb
        self.ncell = self.Ma * self.Mb
        self.alpha1 = float(cfg["alpha1"])
        self.alpha2 = float(cfg["alpha2"])
        self.thr1 = math.log(1.0 / self.alpha1)
        self.thr2 = math.log(1.0 / self.alpha2)
        self.P = ideal_models(self.ma, self.mb)
        pa, pb = D.ideal_marginals(self.ma, self.mb)
        self.pa_ref, self.pb_ref = np.asarray(pa, float), np.asarray(pb, float)
        # pair statistic
        self.f = family_matrix(cfg["statistic"], self.ma, self.mb)
        self.normalize = bool(cfg["statistic"].get("normalize", True))
        self.pairs = [(j, i) for j in range(10) for i in range(10) if i != j]     # 0-based key indices
        Y = np.array([self.f[j] - self.f[i] for j, i in self.pairs])               # (90, ncell)
        if self.normalize:
            b = np.maximum(-Y.min(1), 1e-300)
        else:
            b = np.ones(len(self.pairs))
            if Y.min() < -1:
                raise ValueError("un-normalised statistic must satisfy Y >= -1")
        self.b = b
        self.Y = Y / b[:, None]
        assert self.Y.min() >= -1.0 - 1e-12
        self.theta, self.logw = theta_grid(cfg["theta_grid"])
        K = len(self.theta)
        self.K = K
        # log factors (90*K, ncell): log(1 + theta_k Y_p(x)); theta < 1 and Y >= -1 -> argument > 0
        LF = np.log1p(self.theta[None, :, None] * self.Y[:, None, :])
        self.LF = LF.reshape(len(self.pairs) * K, self.ncell)
        # split rule and D0 estimator
        sp = cfg["split"]
        self.split_num, self.split_den = int(sp["num"]), int(sp["den"])
        est = cfg["d0_estimator"]
        self.eps = float(est["eps"])
        self.smooth = float(est["smooth_pseudocounts"])
        self.smooth_ref = est.get("smooth_reference", "ideal_marginals")
        self.key_choice = est.get("key_choice", "profile_ml")
        self.mix = est.get("mixture", "best_key")
        self.newton_iter = int(est.get("newton_iter", 30))

    # ---------------------------------------------------------------- split
    def split_sizes(self, N):
        """(n0, n1) for N shots under the index rule t mod den < num -> D0 (t = 0..N-1)."""
        q, r = divmod(int(N), self.split_den)
        n0 = q * self.split_num + min(r, self.split_num)
        return n0, int(N) - n0

    def split_index(self, N):
        t = np.arange(int(N))
        return (t % self.split_den) < self.split_num

    def counts_from_cells(self, cells):
        """per-shot cell indices (x = u*Mb + v, in shot order) -> (full, D0, D1) count vectors."""
        cells = np.asarray(cells, dtype=np.int64)
        m0 = self.split_index(len(cells))
        full = np.bincount(cells, minlength=self.ncell)
        d0 = np.bincount(cells[m0], minlength=self.ncell)
        return full, d0, full - d0

    # ---------------------------------------------------------------- pair tests
    def pair_log_e(self, full):
        """full (T, ncell) counts -> (T, 10, 10) log E_ji (diagonal = nan)."""
        full = np.atleast_2d(np.asarray(full, dtype=float)).reshape(-1, self.ncell)
        T = full.shape[0]
        S = full @ self.LF.T                                     # (T, 90*K)
        S = S.reshape(T, len(self.pairs), self.K) + self.logw[None, None, :]
        L = _logsumexp(S, axis=2)                                # (T, 90)
        out = np.full((T, 10, 10), np.nan)
        jj = np.array([p[0] for p in self.pairs])
        ii = np.array([p[1] for p in self.pairs])
        out[:, jj, ii] = L
        return out

    def pair_log_e_sequential(self, cells, j):
        """anytime path: cells (n,) in shot order, candidate key j (1..10) -> (n, 9) running log E_{j,i}
        for i != j (i ascending) after each shot."""
        cells = np.asarray(cells, dtype=np.int64)
        idx = [p for p, (a, b) in enumerate(self.pairs) if a == j - 1]
        LF = self.LF.reshape(len(self.pairs), self.K, self.ncell)[idx]       # (9, K, ncell)
        steps = LF[:, :, cells]                                               # (9, K, n)
        cum = np.cumsum(steps, axis=2) + self.logw[None, :, None]
        return _logsumexp(cum, axis=1).T                                      # (n, 9)

    # ---------------------------------------------------------------- D0 estimator and independence test
    def _profile_eta(self, c0, B):
        """c0 (T, ncell) counts, B (T, ncell) > 0 -> eta_hat (T, 10) in [0, 1], loglik (T, 10)."""
        P = self.P                                                            # (10, ncell)
        T = c0.shape[0]
        Dm = P[None, :, :] - B[:, None, :]                                    # (T, 10, ncell)
        c = c0[:, None, :]
        lo = np.zeros((T, 10))
        hi = np.ones((T, 10))

        def score(eta):
            den = B[:, None, :] + eta[:, :, None] * Dm
            g = (c * Dm / den).sum(2)
            h = -(c * (Dm / den) ** 2).sum(2)
            return g, h

        g0, _ = score(lo)
        g1, _ = score(hi)
        eta = np.full((T, 10), 0.5)
        for _ in range(self.newton_iter):
            g, h = score(eta)
            lo = np.where(g > 0, eta, lo)
            hi = np.where(g <= 0, eta, hi)
            step = np.where(h < 0, -g / np.where(h < 0, h, -1.0), 0.0)
            new = eta + step
            bad = (new <= lo) | (new >= hi) | ~np.isfinite(new)
            eta = np.where(bad, 0.5 * (lo + hi), new)
        eta = np.where(g0 <= 0, 0.0, np.where(g1 >= 0, 1.0, eta))
        mix = B[:, None, :] + eta[:, :, None] * Dm
        ll = (c * np.log(mix)).sum(2)
        return eta, ll

    def fit_qhat(self, d0):
        """D0 counts (T, ncell) -> Qhat (T, ncell) > 0, d0 key (T,), eta_hat (T,)."""
        c0 = np.atleast_2d(np.asarray(d0, dtype=float)).reshape(-1, self.ncell)
        T = c0.shape[0]
        n0 = c0.sum(1)
        C = c0.reshape(T, self.Ma, self.Mb)
        a0, b0 = C.sum(2), C.sum(1)
        if self.smooth_ref == "uniform":
            ra, rb = np.full(self.Ma, 1.0 / self.Ma), np.full(self.Mb, 1.0 / self.Mb)
        else:
            ra, rb = self.pa_ref, self.pb_ref
        s = self.smooth
        pa = (a0 + s * ra[None, :]) / (n0 + s)[:, None]
        pb = (b0 + s * rb[None, :]) / (n0 + s)[:, None]
        B = (pa[:, :, None] * pb[:, None, :]).reshape(T, self.ncell)
        eta, ll = self._profile_eta(c0, B)
        best = np.argmax(ll, axis=1)
        if self.mix == "bma":
            w = np.exp(ll - ll.max(1, keepdims=True))
            w /= w.sum(1, keepdims=True)
            core = (w[:, :, None] * (B[:, None, :] + eta[:, :, None] * (self.P[None] - B[:, None, :]))).sum(1)
        else:
            e = eta[np.arange(T), best]
            core = B + e[:, None] * (self.P[best] - B)
        Q = (1.0 - self.eps) * core + self.eps / self.ncell
        return Q, best + 1, eta[np.arange(T), best]

    def log_e_indep(self, d1, qhat):
        """D1 counts (T, ncell), Qhat (T, ncell) fitted on D0 only -> log E_I (T,)."""
        c1 = np.atleast_2d(np.asarray(d1, dtype=float)).reshape(-1, self.ncell)
        T = c1.shape[0]
        n1 = c1.sum(1)
        C = c1.reshape(T, self.Ma, self.Mb)
        num = (c1 * np.log(qhat)).sum(1)
        den = _xlogx_over_n(C.sum(2), n1) + _xlogx_over_n(C.sum(1), n1)
        return num - den

    # ---------------------------------------------------------------- decision
    def decide_from_parts(self, LE, LI):
        """LE (T,10,10) pair log-e-values, LI (T,) log E_I -> decision arrays."""
        T = LE.shape[0]
        Lm = np.where(np.isnan(LE), np.inf, LE).min(2)          # (T, 10): worst pair of each candidate
        passes = Lm >= self.thr1
        npass = passes.sum(1)
        d_hat = np.argmax(Lm, axis=1) + 1                       # ties -> smallest key
        indep = LI >= self.thr2
        certified = (npass == 1) & passes[np.arange(T), d_hat - 1] & indep
        cert_key = np.where(certified, d_hat, 0)
        return dict(d_hat=d_hat, certified=certified, cert_key=cert_key, passes=passes, n_pass=npass,
                    pair_min_log_e=Lm, log_EI=LI, indep_reject=indep,
                    pair_margin=Lm[np.arange(T), d_hat - 1] - self.thr1, indep_margin=LI - self.thr2)

    def decide_batch(self, full, d0, d1, return_pairs=True):
        """Vectorised rule S on T tables: full = D0 + D1 counts, each (T, ncell) or (T, Ma, Mb)."""
        full = np.asarray(full, dtype=float).reshape(-1, self.ncell)
        d0 = np.asarray(d0, dtype=float).reshape(-1, self.ncell)
        d1 = np.asarray(d1, dtype=float).reshape(-1, self.ncell)
        if not np.allclose(full, d0 + d1):
            raise ValueError("full counts must equal D0 + D1")
        LE = self.pair_log_e(full)
        Q, k0, e0 = self.fit_qhat(d0)
        LI = self.log_e_indep(d1, Q)
        out = self.decide_from_parts(LE, LI)
        out.update(d0_key=k0, d0_eta=e0, N=full.sum(1), n0=d0.sum(1), n1=d1.sum(1))
        if return_pairs:
            out["pair_log_e"] = LE
        return out

    def decide(self, full, d0, d1):
        """Single table -> plain dict (JSON-friendly)."""
        r = self.decide_batch(full, d0, d1)
        LE = r["pair_log_e"][0]
        return dict(d_hat=int(r["d_hat"][0]), certified=bool(r["certified"][0]), cert_key=int(r["cert_key"][0]),
                    n_pass=int(r["n_pass"][0]), passes=[KEYS[k] for k in np.where(r["passes"][0])[0]],
                    log_EI=float(r["log_EI"][0]), indep_reject=bool(r["indep_reject"][0]),
                    pair_margin=float(r["pair_margin"][0]), indep_margin=float(r["indep_margin"][0]),
                    d0_key=int(r["d0_key"][0]), d0_eta=float(r["d0_eta"][0]),
                    pair_log_e={f"{j+1},{i+1}": float(LE[j, i]) for j in range(10) for i in range(10) if i != j},
                    thresholds=dict(pair=self.thr1, indep=self.thr2), N=int(r["N"][0]), n0=int(r["n0"][0]),
                    n1=int(r["n1"][0]))

    def decide_cells(self, cells):
        """per-shot cells in shot order -> decision (split by the pre-registered index rule)."""
        full, d0, d1 = self.counts_from_cells(cells)
        return self.decide(full, d0, d1)

    # ---------------------------------------------------------------- population quantities (simulation only)
    def margins(self, Q, d):
        """class-(ii) membership for a law Q (ncell,) and true key d: min_j E_Q[f_d - f_j] and the argmin."""
        Q = np.asarray(Q, float).ravel()
        Ef = self.f @ Q
        m = [(Ef[d - 1] - Ef[j], j + 1) for j in range(10) if j != d - 1]
        return min(m)

    def growth(self, Q, d):
        """expected per-shot log-growth of the true-key pair tests (best theta of the grid, no weight penalty)."""
        Q = np.asarray(Q, float).ravel()
        LF = self.LF.reshape(len(self.pairs), self.K, self.ncell)
        G = LF @ Q                                                  # (90, K)
        rows = [p for p, (a, b) in enumerate(self.pairs) if a == d - 1]
        return float(G[rows].max(1).min())


# ============================================================================ sampling helpers (simulation only)
def sample_split(Q, N, T, rng, num, den):
    """i.i.d. shots from Q (ncell,), index split t mod den < num -> D0.  Equivalent: D0 ~ Mult(n0, Q) and
    D1 ~ Mult(n1, Q) independent.  Returns (full, d0, d1) int arrays (T, ncell)."""
    Q = np.asarray(Q, float).ravel()
    Q = np.clip(Q, 0, None)
    Q = Q / Q.sum()
    q, r = divmod(int(N), den)
    n0 = q * num + min(r, num)
    n1 = int(N) - n0
    d0 = rng.multinomial(n0, Q, size=T) if n0 > 0 else np.zeros((T, Q.size), np.int64)
    d1 = rng.multinomial(n1, Q, size=T)
    return d0 + d1, d0, d1


def file_sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        h.update(fh.read())
    return h.hexdigest()


def canonical_sha256(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def wilson(k, n, z=1.959963984540054):
    """two-sided 95 % Wilson interval (lo, hi)."""
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, c - h), min(1.0, c + h))
