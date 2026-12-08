"""rule_s_v4.py -- rule S, pre-registration v4 (campaign v4.4, defects C7 + C8).  E(F_7) Shor-ECDLP, r = 11,
(m_a, m_b) = (4, 4).  Derived from rule_s_v3.py (w9_rules3 / w10_tools/analyst, preserved untouched) with FOUR changes:

  C8  theta grid: K = 16, geometric on [0.005, 0.95] (v3: K = 12 on [0.05, 0.95]); mixing penalty ln(16/12) = 0.288 nats,
      positive recovery on r = 17 K-median x1.5 (min growth -1.01e-4 -> +8.38e-6); L-direct K-median x2.5 mean growth
      turns positive (-3.80e-5 -> +3.73e-5) and weakest-key growth improves 15x (-2.70e-4 -> -1.74e-5, remaining
      negative because the weakest key has negative class (ii) margin -4.5e-3).
  C8  alpha_2 = 9.0e-7 = beta (v3: 1.0e-7).  The per-key false-certification bound is max(alpha_2, (r - 2) alpha_1)
      (class (i): E[E_I] <= 1 gives <= alpha_2; class (ii): the true key's pair test gives <= 9 alpha_1 = 9.0e-7 for r = 11),
      so raising alpha_2 from 1.0e-7 to beta = 9 alpha_1 = 9.0e-7 leaves the bound at 9.0e-7 (THEOREM_v4_4 section C.3);
      thr2 = ln(1 / 9e-7) = 13.9208 (v3: 16.1181): +2.197 nats of free power on E_I.
  C7  E_I is a 4-FOLD CONTIGUOUS CROSS-FIT average e-value (v3: periodic index split t mod 8 < 2):
        folds m = 1..4 = contiguous blocks of the rows in acquisition order, sizes floor(N/4) or ceil(N/4);
        E_I^(m) = Qhat(fit on the other three folds)(fold m) / product-MLE(fold m);
        log E_I = logsumexp_m(log E_I^(m)) - ln 4.
      Under any i.i.d. product law E[E_I^(m)] <= 1 for every m (Qhat depends on the other folds only), hence E[E_I] <= 1.
      Every shot is used for fitting AND for evaluation.  N >= 8 is required.
  C7  d_hat tie rule (point estimate; never decides certification, see below): d_hat = the SMALLEST key whose minimum
      pair log e-value is maximal (first maximum of numpy argmax over the keys 1..10, exact float comparison).  A table
      is certified only if exactly ONE key passes all nine pair tests, so d_hat is then that key and ties are irrelevant
      to every certification.  The pair tests use the full count vector only (invariant to the row order).

The D0 key-tie rule of v3 (tie_rel_tol 1e-9, smallest tied key) is unchanged and is applied inside every fold fit.
Self-contained by design (campaign analyst isolation, H6): imports only the standard library and numpy; no absolute
paths; every constant comes from prereg_rule_s_v4.json whose sha256 is checked at load.
Blindness contract (as v3): decision functions see only counts or per-shot cells, r, (m_a, m_b) and the registered
constants; margins() / growth() / sample_folds() take a simulated law and exist for SIMULATION ONLY.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
from functools import lru_cache

import numpy as np

RULE_VERSION = 4
PREREG_FILENAME = "prereg_rule_s_v4.json"
PREREG_V4_SHA256 = "a988741c891ae0f991640dc2259d72bb5b035e90e6a84e0ee756dbbb3170a8c7"
MIN_N = 8
R = 11
KEYS = list(range(1, R))


# ============================================================================ vendored W2 ideal law (pure functions)
def fejer(M: int, x) -> np.ndarray:
    """F_M(x) = (sin(pi M x) / (M sin(pi x)))^2, period 1, F_M(0) = 1.  (verbatim from W2 decoder.py)"""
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
    fu = fejer(Ma, k[:, None] / r - np.arange(Ma)[None, :] / Ma)                  # (r, Ma)
    fv = fejer(Mb, ((k * d) % r)[:, None] / r - np.arange(Mb)[None, :] / Mb)      # (r, Mb)
    P = fu.T @ fv / r
    P.setflags(write=False)
    return P


def ideal_joint(d: int, ma: int, mb: int, r: int = R) -> np.ndarray:
    """Ideal Shor-ECDLP outcome distribution P[u, v | d], shape (2^ma, 2^mb).  (verbatim from W2 decoder.py)"""
    return _ideal_joint_cached(int(d) % r, int(ma), int(mb), int(r))


# ============================================================================ candidate laws and statistic (v2 code)
def ideal_models(ma=4, mb=4):
    """(10, Ma*Mb) ideal laws P(x | j), x = u * Mb + v."""
    return np.array([ideal_joint(j, ma, mb).ravel() for j in KEYS], dtype=float)


def stage_kernel(m, phi, V):
    """A_V(u | phi) for one register: (len(phi), 2^m).  V[s] = visibility of stage s (s = 0 is measured first and
    uses the constant [2^(m-1)]C; its bit is u_s, LSB first).  V = 1 reproduces the Fejer kernel exactly."""
    M = 1 << m
    u = np.arange(M)
    out = np.ones((len(phi), M))
    for s in range(m):
        j = m - 1 - s
        out *= 0.5 * (1.0 + float(V[s]) * np.cos(2 * np.pi * (2 ** j) * (np.asarray(phi)[:, None] - u[None, :] / M)))
    return out


def vis_models(Va, Vb, ma=4, mb=4, r=R):
    """(10, Ma*Mb) visibility-model laws m^vis_j (d-symmetric: the same Va, Vb for every candidate j)."""
    k = np.arange(r)
    A = stage_kernel(ma, k / r, Va)                       # (r, Ma)
    out = []
    for j in KEYS:
        Bm = stage_kernel(mb, ((k * j) % r) / r, Vb)      # (r, Mb)
        out.append((A.T @ Bm / r).ravel())
    return np.array(out)


def candidate_laws(spec: dict, ma=4, mb=4):
    """spec: {"model": "ideal"} or {"model": "vis", "Va": [...], "Vb": [...]}."""
    if spec.get("model", "ideal") == "ideal":
        return ideal_models(ma, mb)
    if spec["model"] == "vis":
        return vis_models(spec["Va"], spec["Vb"], ma, mb)
    raise ValueError(spec["model"])


def double_center(F, Ma, Mb):
    """h(u, v) = f(u, v) - mean_v f(u, .) - mean_u f(., v) + mean f  (uniform weights), for every row of F."""
    A = np.asarray(F, float).reshape(-1, Ma, Mb)
    H = A - A.mean(2, keepdims=True) - A.mean(1, keepdims=True) + A.mean((1, 2), keepdims=True)
    return H.reshape(len(A), Ma * Mb)


def family_matrix(stat: dict, ma=4, mb=4):
    """f (10, ncell) for a statistic specification ("center": "uniform" applies double_center)."""
    P = candidate_laws(stat, ma, mb)
    n = P.shape[1]
    fam = stat["family"]
    if fam == "posterior":
        F = P / P.sum(0)
    elif fam == "tempered":
        A = P ** float(stat["beta"])
        F = A / A.sum(0)
    elif fam == "etamix_post":
        e = float(stat["eta0"])
        A = e * P + (1.0 - e) / n
        F = A / A.sum(0)
    elif fam == "llr_etamix":
        e = float(stat["eta0"])
        F = np.log(e * P + (1.0 - e) / n)
    else:
        raise ValueError(fam)
    c = stat.get("center", "none")
    if c == "uniform":
        F = double_center(F, 1 << ma, 1 << mb)
    elif c != "none":
        raise ValueError(c)
    return F


def theta_grid(spec: dict):
    """(theta (K,), log weights (K,)); weights sum to 1; theta in [0, 1)."""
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
    if np.any(w < 0) or w.sum() <= 0:
        raise ValueError("weights must be >= 0")
    w = w / w.sum()
    with np.errstate(divide="ignore"):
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
        t = np.where(c > 0, c * (np.log(np.where(c > 0, c, 1.0)) - np.log(np.maximum(n, 1e-300))), 0.0)
    return t.sum(1)


# ============================================================================ the v3 tie rule (the only change)
def tie_select(ll, rel_tol):
    """D0 key choice of rule S v4 (carried over from v3).  ll (T, 10) profile log-likelihoods -> (chosen 0-based index (T,), tie-set size (T,)).
    L_max = max_j ll_j, tol = rel_tol * max(1, |L_max|), tied = {j : ll_j >= L_max - tol}, choice = smallest tied key."""
    ll = np.asarray(ll, dtype=float)
    if not np.all(np.isfinite(ll)):
        raise ValueError("non-finite D0 log-likelihood (Qhat must stay > 0)")
    m = ll.max(axis=1, keepdims=True)
    tol = float(rel_tol) * np.maximum(1.0, np.abs(m))
    tied = ll >= m - tol
    return np.argmax(tied, axis=1), tied.sum(1)


# ============================================================================ pinned pre-registration
def file_sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        h.update(fh.read())
    return h.hexdigest()


def canonical_sha256(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def default_prereg_path():
    """prereg_rule_s_v4.json next to this module (relative location; no absolute path is stored anywhere)."""
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), PREREG_FILENAME)


def load_prereg(path=None, expected_sha256=None):
    """Read the pre-registration file and verify its sha256.  Returns (dict, sha256)."""
    path = default_prereg_path() if path is None else path
    with open(path, "rb") as fh:
        raw = fh.read()
    sha = hashlib.sha256(raw).hexdigest()
    if expected_sha256 is not None and expected_sha256 != PREREG_V4_SHA256:
        raise ValueError("expected_sha256 passed by the caller differs from the sha256 embedded in rule_s_v4.py")
    want = PREREG_V4_SHA256 if expected_sha256 is None else expected_sha256
    if sha != want:
        raise ValueError(f"pre-registration sha256 mismatch: file {sha}, required {want}")
    pre = json.loads(raw.decode("utf-8"))
    if int(pre.get("version", 0)) != RULE_VERSION:
        raise ValueError("not a v4 pre-registration")
    return pre, sha


# ============================================================================ the rule
class RuleS:
    def __init__(self, prereg=None, design=None, expected_sha256=None, allow_unpinned=False):
        """prereg: None (prereg_rule_s_v4.json next to this module) or a path.  The file's sha256 must equal the
        embedded PREREG_V4_SHA256 (and `expected_sha256`, if given).  design: key of rule["designs"]
        ("H-direct/T5/(4,4)" or "L-direct/T5/(4,4)").  A dict may be passed only with allow_unpinned=True (research
        use; such an object reports pinned=False and is NOT the frozen rule)."""
        if isinstance(prereg, dict):
            if not allow_unpinned:
                raise ValueError("a dict pre-registration is not pinned; pass the frozen file path")
            pre, sha, pinned = json.loads(json.dumps(prereg)), None, False
        else:
            pre, sha = load_prereg(prereg, expected_sha256)
            pinned = True
        cfg = pre["rule"]
        self.prereg_sha256, self.pinned, self.cfg, self.design = sha, pinned, cfg, design
        geo = cfg["geometry"]
        if int(geo["r"]) != R:
            raise ValueError("r must be 11")
        self.ma, self.mb = int(geo["ma"]), int(geo["mb"])
        self.Ma, self.Mb = 1 << self.ma, 1 << self.mb
        self.ncell = self.Ma * self.Mb
        self.alpha1 = float(cfg["alpha1"])
        self.alpha2 = float(cfg["alpha2"])
        self.thr1 = math.log(1.0 / self.alpha1)
        self.thr2 = math.log(1.0 / self.alpha2)
        self.Pideal = ideal_models(self.ma, self.mb)
        pa = self.Pideal[0].reshape(self.Ma, self.Mb).sum(1)
        pb = self.Pideal[0].reshape(self.Ma, self.Mb).sum(0)
        self.pa_ref, self.pb_ref = pa, pb
        # ---- pair statistic (v2 code)
        stat = self._resolve(cfg["statistic"])
        self.f = family_matrix(stat, self.ma, self.mb)
        self.normalize = bool(stat.get("normalize", True))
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
        if self.Y.min() < -1.0 - 1e-12:
            raise ValueError("pair increments must satisfy Y >= -1")
        self.theta, self.logw = theta_grid(cfg["theta_grid"])
        self.K = len(self.theta)
        with np.errstate(divide="ignore"):
            LF = np.log1p(self.theta[None, :, None] * np.maximum(self.Y[:, None, :], -1.0))
        self.LF = LF.reshape(len(self.pairs) * self.K, self.ncell)
        self.jj = np.array([p[0] for p in self.pairs])
        self.ii = np.array([p[1] for p in self.pairs])
        # ---- independence test
        ind = cfg["independence"]
        sp = ind["split"]
        if sp.get("kind") != "contiguous_crossfit":
            raise ValueError("rule S v4 needs independence.split.kind = contiguous_crossfit")
        self.folds = int(sp["folds"])
        self.min_n = int(sp.get("min_N", MIN_N))
        if self.folds < 2 or self.min_n < 2 * self.folds:
            raise ValueError("cross-fit needs >= 2 folds and N >= 2 * folds")
        sel = ind["d0_key_selection"]
        self.tie_rel_tol = float(sel["tie_rel_tol"])
        self.eta_iters = int(ind["eta_solver"]["iters"])
        self.components = [self._resolve(c) for c in ind["components"]]
        self.comp_weights = np.array([float(c.get("weight", 1.0)) for c in self.components])
        self.comp_weights = self.comp_weights / self.comp_weights.sum()
        for c in self.components:
            if c["kind"] != "fitted_single":
                raise ValueError("rule S v4 supports only 'fitted_single' independence components")
            c["_laws"] = candidate_laws(c, self.ma, self.mb)

    def _resolve(self, spec):
        spec = dict(spec)
        if spec.get("model") == "vis" and spec.get("Va") == "design":
            if self.design is None:
                raise ValueError("this rule needs design=... (design-specific visibilities)")
            dv = self.cfg["designs"][self.design]
            spec["Va"], spec["Vb"] = dv["Va"], dv["Vb"]
        return spec

    # ---------------------------------------------------------------- contiguous folds (C7)
    def fold_sizes(self, N):
        """sizes of the F contiguous folds of N rows: the first N mod F folds get ceil(N/F), the others floor(N/F)."""
        N = int(N)
        if N < self.min_n:
            raise ValueError(f"N = {N} < {self.min_n}: cross-fit E_I needs N >= {self.min_n}")
        q, r = divmod(N, self.folds)
        return [q + 1 if m < r else q for m in range(self.folds)]

    def fold_index(self, N):
        """(N,) int array: fold number 0..F-1 of every row (contiguous blocks in acquisition order)."""
        return np.repeat(np.arange(self.folds), self.fold_sizes(N))

    def counts_from_cells(self, cells):
        """per-shot cells (x = u*Mb + v, in row order) -> (full (ncell,), folds (F, ncell)) count vectors."""
        cells = np.asarray(cells, dtype=np.int64)
        if cells.ndim != 1 or (cells.size and (cells.min() < 0 or cells.max() >= self.ncell)):
            raise ValueError("cells must be a 1-d array of integers in [0, ncell)")
        fi = self.fold_index(len(cells))
        folds = np.zeros((self.folds, self.ncell), dtype=np.int64)
        for m in range(self.folds):
            folds[m] = np.bincount(cells[fi == m], minlength=self.ncell)
        return folds.sum(0), folds

    # ---------------------------------------------------------------- pair tests (v2 code)
    def pair_log_e(self, full):
        """full (T, ncell) counts -> (T, 10, 10) log E_ji (diagonal = nan)."""
        full = np.atleast_2d(np.asarray(full, dtype=float)).reshape(-1, self.ncell)
        T = full.shape[0]
        S = full @ self.LF.T
        S = S.reshape(T, len(self.pairs), self.K) + self.logw[None, None, :]
        L = _logsumexp(S, axis=2)
        out = np.full((T, 10, 10), np.nan)
        out[:, self.jj, self.ii] = L
        return out

    def pair_log_e_sequential(self, cells, j):
        """anytime path: cells (n,) in row order, candidate key j (1..10) -> (n, 9) running log E_{j,i}."""
        cells = np.asarray(cells, dtype=np.int64)
        idx = [p for p, (a, b) in enumerate(self.pairs) if a == j - 1]
        LF = self.LF.reshape(len(self.pairs), self.K, self.ncell)[idx]
        cum = np.cumsum(LF[:, :, cells], axis=2) + self.logw[None, :, None]
        return _logsumexp(cum, axis=1).T

    def first_crossing(self, cells, j):
        """first shot count at which ALL 9 pair tests of key j have crossed log(1/alpha1) at least once (inf if never)."""
        path = self.pair_log_e_sequential(cells, j)
        hit = path >= self.thr1
        first = np.where(hit.any(0), hit.argmax(0) + 1, np.iinfo(np.int64).max)
        return int(first.max()) if np.all(first < np.iinfo(np.int64).max) else math.inf

    # ---------------------------------------------------------------- independence test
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
        if s <= 0:
            raise ValueError("smooth_pseudocounts must be > 0 (Qhat must stay > 0)")
        pa = (a0 + s * ra[None, :]) / (n0 + s)[:, None]
        pb = (b0 + s * rb[None, :]) / (n0 + s)[:, None]
        return (pa[:, :, None] * pb[:, None, :]).reshape(T, self.ncell)

    @staticmethod
    def profile_eta(c0, B, Pm, iters=40):
        """profile ML of eta in [0, 1] for every candidate: c0 (T, n) counts, B (T, n) > 0 or (n,), Pm (10, n) > 0
        -> eta (T, 10), loglik (T, 10).  Concave in eta; safeguarded Newton with bisection fallback.  (v2 code)"""
        T = c0.shape[0]
        B = np.broadcast_to(B, c0.shape)
        Dm = Pm[None, :, :] - B[:, None, :]
        c = c0[:, None, :]

        def score(eta):
            den = B[:, None, :] + eta[:, :, None] * Dm
            r = Dm / den
            return (c * r).sum(2), -(c * r * r).sum(2)

        lo, hi = np.zeros((T, 10)), np.ones((T, 10))
        g0, _ = score(lo)
        g1, _ = score(hi)
        eta = np.full((T, 10), 0.5)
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
        """D0 fit of one fitted_single component -> dict(B, eta, ll, key0 (0-based), tie_size)."""
        T = c0.shape[0]
        if comp.get("background", "product_d0") == "uniform":
            B = np.broadcast_to(np.full(self.ncell, 1.0 / self.ncell), c0.shape)
        else:
            B = self._background_d0(c0, comp)
        eta, ll = self.profile_eta(c0, B, comp["_laws"], iters=self.eta_iters)
        best, tsize = tie_select(ll, self.tie_rel_tol)                # <-- v3 tie rule (v2: np.argmax(ll, axis=1))
        return dict(B=B, eta=eta, ll=ll, key0=best, tie_size=tsize, eta_sel=eta[np.arange(T), best])

    def component_loglik(self, comp, c0, c1, return_fit=False):
        """sum_{x in D1} log Qhat_c(x) for one component: (T,)."""
        fit = self.d0_fit(comp, c0)
        B, best, e = fit["B"], fit["key0"], fit["eta_sel"]
        Pm = comp["_laws"]
        eps = float(comp.get("eps", 0.01))
        Q = (1.0 - eps) * (B + e[:, None] * (Pm[best] - B)) + eps / self.ncell
        out = (c1 * np.log(Q)).sum(1)
        return (out, fit) if return_fit else out

    def log_e_indep_fold(self, d0, d1, return_fit=False):
        """log E_I^(m) (T,) of ONE fold: d0 = the other folds (fit), d1 = this fold (evaluation) counts."""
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

    def log_e_indep(self, folds, return_fit=False):
        """log E_I (T,) = logsumexp_m(log E_I^(m)) - ln F from fold counts (T, F, ncell).  return_fit=True also returns
        the per-fold log E_I^(m) (T, F) and the per-fold D0 fit diagnostics (arrays (T, F, n_components))."""
        fo = np.asarray(folds, dtype=float).reshape(-1, self.folds, self.ncell)
        full = fo.sum(1)
        per, keys, etas, ties = [], [], [], []
        for m in range(self.folds):
            li, fit = self.log_e_indep_fold(full - fo[:, m], fo[:, m], return_fit=True)
            per.append(li)
            keys.append(fit["d0_key"]); etas.append(fit["d0_eta"]); ties.append(fit["d0_tie_size"])
        per = np.stack(per, axis=1)                                         # (T, F)
        LI = _logsumexp(per, axis=1) - math.log(self.folds)
        if not return_fit:
            return LI
        return LI, dict(fold_log_EI=per, d0_key=np.stack(keys, 1), d0_eta=np.stack(etas, 1),
                        d0_tie_size=np.stack(ties, 1))

    # ---------------------------------------------------------------- decision (v2 code)
    def decide_from_parts(self, LE, LI):
        """LE (T,10,10) pair log-e-values, LI (T,) log E_I -> decision arrays."""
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

    def decide_batch(self, folds, return_pairs=True):
        """Vectorised rule S v4 on T tables given as fold counts (T, F, ncell)."""
        fo = np.asarray(folds, dtype=float).reshape(-1, self.folds, self.ncell)
        if np.any(fo < 0):
            raise ValueError("counts must be >= 0")
        full = fo.sum(1)
        sizes = full.sum(1)
        if np.any(sizes < self.min_n):
            raise ValueError(f"N < {self.min_n}")
        for t in range(fo.shape[0]):
            if [int(x) for x in fo[t].sum(1)] != self.fold_sizes(int(sizes[t])):
                raise ValueError("fold sizes do not match the pre-registered contiguous fold rule")
        LE = self.pair_log_e(full)
        LI, fit = self.log_e_indep(fo, return_fit=True)
        out = self.decide_from_parts(LE, LI)
        out.update(N=sizes, fold_n=fo.sum(2), **fit)
        if return_pairs:
            out["pair_log_e"] = LE
        return out

    def decide(self, folds):
        """Single table (fold counts (F, ncell)) -> plain dict (JSON-friendly)."""
        r = self.decide_batch(np.asarray(folds)[None], return_pairs=True)
        LE = r["pair_log_e"][0]
        return dict(d_hat=int(r["d_hat"][0]), certified=bool(r["certified"][0]), cert_key=int(r["cert_key"][0]),
                    n_pass=int(r["n_pass"][0]), passes=[KEYS[k] for k in np.where(r["passes"][0])[0]],
                    log_EI=float(r["log_EI"][0]), fold_log_EI=[float(x) for x in r["fold_log_EI"][0]],
                    indep_reject=bool(r["indep_reject"][0]),
                    pair_margin=float(r["pair_margin"][0]), indep_margin=float(r["indep_margin"][0]),
                    pair_log_e={f"{j+1},{i+1}": float(LE[j, i]) for j in range(10) for i in range(10) if i != j},
                    thresholds=dict(pair=self.thr1, indep=self.thr2), N=int(r["N"][0]),
                    fold_n=[int(x) for x in r["fold_n"][0]],
                    d0_key=[[int(x) for x in row] for row in r["d0_key"][0]],
                    d0_tie_size=[[int(x) for x in row] for row in r["d0_tie_size"][0]], rule_version=RULE_VERSION,
                    prereg_sha256=self.prereg_sha256, pinned=self.pinned)

    def decide_cells(self, cells):
        """per-shot cells in row order -> decision (folds = contiguous blocks in row order)."""
        _, folds = self.counts_from_cells(cells)
        return self.decide(folds)

    # ---------------------------------------------------------------- population quantities (SIMULATION ONLY)
    def margins(self, Q, d):
        """class-(ii) membership of a law Q (ncell,) with true key d: (min_j E_Q[f_d - f_j], argmin j)."""
        Ef = self.f @ np.asarray(Q, float).ravel()
        return min((float(Ef[d - 1] - Ef[j]), j + 1) for j in range(10) if j != d - 1)

    def growth(self, Q, d):
        """expected per-shot log-growth of the weakest true-key pair test (best theta of the grid, no weight)."""
        G = self.LF.reshape(len(self.pairs), self.K, self.ncell) @ np.asarray(Q, float).ravel()
        rows = [p for p, (a, b) in enumerate(self.pairs) if a == d - 1]
        return float(G[rows].max(1).min())


# ============================================================================ helpers (SIMULATION ONLY except wilson)
def sample_folds(Q, N, T, rng, folds=4):
    """i.i.d. shots from Q cut into contiguous folds: fold m ~ Mult(n_m, Q), independent.  Returns int array
    (T, folds, ncell).  (Equivalent in law to cutting T i.i.d. tables of N shots into contiguous blocks.)"""
    Q = np.clip(np.asarray(Q, float).ravel(), 0, None)
    Q = Q / Q.sum()
    q, r = divmod(int(N), folds)
    sizes = [q + 1 if m < r else q for m in range(folds)]
    return np.stack([rng.multinomial(n, Q, size=T) for n in sizes], axis=1)


def wilson(k, n, z=1.959963984540054):
    """two-sided 95 % Wilson interval (lo, hi)."""
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, c - h), min(1.0, c + h))
