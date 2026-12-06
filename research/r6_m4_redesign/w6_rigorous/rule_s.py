"""rule_s.py -- R6/W6a: finite-sample rigorous certification "rule S" (SPEC section 9) for E(F_7) Shor-ECDLP, r = 11.

Blindness contract (same as W2): the decision functions receive ONLY record counts (or per-shot cells), r = 11,
(m_a, m_b) and the pre-registered parameters (prereg_rule_s.json).  They never receive Q, the true key or a noise
model.  Everything that depends on simulation (statistic family, visibilities, grids) is frozen BEFORE any data.

Rule S (statement and proofs: THEOREM.md)
  statistic   f_j(x), j = 1..10, x = u*Mb + v: a d-symmetric public function of candidate laws m_j (same formula for
              every j).  Candidate laws: "ideal" P(x | j) (W2 ideal_joint) or "vis" = per-stage visibility model
                 A_V(u | phi) = prod_s 1/2 (1 + V_s cos(2 pi 2^(m-1-s) (phi - u/M))),
                 m^vis_j(u, v) = (1/r) sum_k A_Va(u | k/r) A_Vb(v | k j / r)        (V = 1 gives the ideal law)
              Families: "posterior" f_j = m_j / sum_k m_k; "tempered" m_j^beta / sum_k m_k^beta;
                        "etamix_post" f_j = w_j / sum_k w_k with w_j = eta0 m_j + (1 - eta0)/ncell;
                        "llr_etamix"  f_j = log w_j.
              Optional "center": "uniform" -> f_j replaced by its double-centred version (row and column means
              removed, uniform weights): the bias of the pair margins under product backgrounds becomes second order.
  pair tests  every ordered pair (j, i), j != i:  Y_ji = (f_j - f_i) / b_ji, b_ji = max_x (f_i - f_j) (public;
              "normalize": false -> b_ji = 1, the literal SPEC section 9 form for f in [0, 1]).  Y_ji >= -1 on every cell.
              log E_ji = log sum_k w_k prod_t (1 + theta_k Y_ji(x_t)),  theta_k in [0, 1), sum_k w_k = 1.
              H0_ji: E_Q[f_j - f_i] <= 0.  Reject iff log E_ji >= log(1/alpha1).  Uses ALL N shots.
  independence test (universal inference).  Index split t mod den < num -> D0 (num = 0: D0 empty).
              E_I = sum_c w_c prod_{x in D1} Qhat_c(x) / prod_{x in D1} pa1(u) pb1(v),
              pa1, pb1 = D1 empirical marginals (exact product MLE on D1); every Qhat_c > 0 depends on D0 only
              (or is fixed in advance), sum_c w_c = 1.  One component = the literal SPEC section 9 form.
              Component kinds: "fitted_single" (profile-ML key d0 and eta_hat on D0, background "uniform" or
              "product_d0", mixed with eps * uniform) and "mixture" (all keys x eta grid x backgrounds, equal weights).
              Reject iff log E_I >= log(1/alpha2).
  decision    key j passes iff its 9 tests (j, i) reject.  Certify j iff j passes, no other key passes, and the
              independence test rejects.  d_hat = argmax_j min_i log E_ji (ties -> smallest key), always reported.

Log-domain arithmetic throughout (log1p, logsumexp, x log x with 0 log 0 = 0): no overflow for any N.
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
import decoder as D  # noqa: E402  (W2: ideal_joint; read-only import)

R = 11
KEYS = list(range(1, R))
PREREG_PATH = os.path.join(HERE, "prereg_rule_s.json")


# ============================================================================ candidate laws
def ideal_models(ma=4, mb=4):
    """(10, Ma*Mb) ideal laws P(x | j), x = u * Mb + v."""
    return np.array([D.ideal_joint(j, ma, mb).ravel() for j in KEYS], dtype=float)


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
    """h(u, v) = f(u, v) - mean_v f(u, .) - mean_u f(., v) + mean f  (uniform weights), for every row of F.
    For any product law pa x pb:  E[h] = sum_{u,v} (pa(u) - 1/Ma)(pb(v) - 1/Mb) h(u, v)  (second order in the
    deviation of the marginals from uniform), so the background bias of the pair margins is second order."""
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


def eta_grid(spec):
    if isinstance(spec, dict):
        return np.geomspace(spec["lo"], spec["hi"], int(spec["K"]))
    return np.asarray(spec, dtype=float)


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


# ============================================================================ the rule
class RuleS:
    def __init__(self, prereg=None, ma=4, mb=4, design=None):
        """prereg: path, dict with key "rule", or the rule dict itself.  design: key of prereg["rule"]["designs"]
        (design-specific visibility vectors), required when the statistic or numerator uses "vis" with "Va": "design"."""
        if prereg is None:
            prereg = PREREG_PATH
        if isinstance(prereg, str):
            with open(prereg) as fh:
                prereg = json.load(fh)
        cfg = json.loads(json.dumps(prereg.get("rule", prereg)))
        self.cfg = cfg
        self.design = design
        self.ma, self.mb = int(ma), int(mb)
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
        # ---- pair statistic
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
        assert self.Y.min() >= -1.0 - 1e-12
        self.theta, self.logw = theta_grid(cfg["theta_grid"])
        self.K = len(self.theta)
        with np.errstate(divide="ignore"):
            LF = np.log1p(self.theta[None, :, None] * np.maximum(self.Y[:, None, :], -1.0))
        self.LF = LF.reshape(len(self.pairs) * self.K, self.ncell)
        self.jj = np.array([p[0] for p in self.pairs])
        self.ii = np.array([p[1] for p in self.pairs])
        # ---- independence test
        ind = cfg["independence"]
        self.split_num, self.split_den = int(ind["split"]["num"]), int(ind["split"]["den"])
        self.components = [self._resolve(c) for c in ind["components"]]
        self.comp_weights = np.array([float(c.get("weight", 1.0)) for c in self.components])
        self.comp_weights = self.comp_weights / self.comp_weights.sum()
        for c in self.components:
            c["_laws"] = candidate_laws(c, self.ma, self.mb)
            if c["kind"] == "mixture":
                c["_eta"] = eta_grid(c["eta_grid"])
            if self.split_num == 0 and ("product_d0" in c.get("backgrounds", [c.get("background")])
                                        or c["kind"] == "fitted_single"):
                raise ValueError("D0 is empty: components must be fixed in advance")

    def _resolve(self, spec):
        spec = dict(spec)
        if spec.get("model") == "vis" and spec.get("Va") == "design":
            if self.design is None:
                raise ValueError("this rule needs design=... (design-specific visibilities)")
            dv = self.cfg["designs"][self.design]
            spec["Va"], spec["Vb"] = dv["Va"], dv["Vb"]
        return spec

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
        """per-shot cells (x = u*Mb + v, in shot order) -> (full, D0, D1) count vectors."""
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
        S = full @ self.LF.T
        S = S.reshape(T, len(self.pairs), self.K) + self.logw[None, None, :]
        L = _logsumexp(S, axis=2)
        out = np.full((T, 10, 10), np.nan)
        out[:, self.jj, self.ii] = L
        return out

    def pair_log_e_sequential(self, cells, j):
        """anytime path: cells (n,) in shot order, candidate key j (1..10) -> (n, 9) running log E_{j,i}
        (i != j ascending) after each shot."""
        cells = np.asarray(cells, dtype=np.int64)
        idx = [p for p, (a, b) in enumerate(self.pairs) if a == j - 1]
        LF = self.LF.reshape(len(self.pairs), self.K, self.ncell)[idx]
        cum = np.cumsum(LF[:, :, cells], axis=2) + self.logw[None, :, None]
        return _logsumexp(cum, axis=1).T

    def first_crossing(self, cells, j):
        """first shot index n (1-based) at which ALL 9 pair tests of key j have crossed log(1/alpha1) at least once
        (anytime reporting; inf if never)."""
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
        -> eta (T, 10), loglik (T, 10).  Concave in eta; safeguarded Newton with bisection fallback."""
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

    def component_loglik(self, comp, c0, c1):
        """sum_{x in D1} log Qhat_c(x) for one component: (T,) (a mixture component returns its own logsumexp)."""
        T = c1.shape[0]
        Pm = comp["_laws"]
        U = np.full(self.ncell, 1.0 / self.ncell)
        if comp["kind"] == "fitted_single":
            if comp.get("background", "product_d0") == "uniform":
                B = np.broadcast_to(U, c0.shape)
            else:
                B = self._background_d0(c0, comp)
            eta, ll = self.profile_eta(c0, B, Pm)
            best = np.argmax(ll, axis=1)
            e = eta[np.arange(T), best]
            eps = float(comp.get("eps", 0.01))
            Q = (1.0 - eps) * (B + e[:, None] * (Pm[best] - B)) + eps / self.ncell
            self._last_d0 = (best + 1, e)
            return (c1 * np.log(Q)).sum(1)
        if comp["kind"] == "mixture":
            parts = []
            etas = comp["_eta"]
            eps = float(comp.get("eps", 0.0))
            for bg in comp["backgrounds"]:
                if bg == "uniform":
                    L = np.log((1 - eps) * (etas[:, None, None] * Pm[None] + (1 - etas[:, None, None]) * U) + eps * U)
                    parts.append(c1 @ L.reshape(-1, self.ncell).T)                     # (T, nE*10)
                elif bg == "product_d0":
                    B = self._background_d0(c0, comp)
                    for e in etas:
                        for j in range(10):
                            Q = (1 - eps) * (e * Pm[j][None, :] + (1 - e) * B) + eps * U
                            parts.append((c1 * np.log(Q)).sum(1)[:, None])
                else:
                    raise ValueError(bg)
            A = np.concatenate(parts, axis=1)
            return _logsumexp(A, axis=1) - math.log(A.shape[1])
        raise ValueError(comp["kind"])

    def log_e_indep(self, d0, d1):
        """log E_I (T,) from D0 (fit) and D1 (evaluation) counts."""
        c0 = np.atleast_2d(np.asarray(d0, dtype=float)).reshape(-1, self.ncell)
        c1 = np.atleast_2d(np.asarray(d1, dtype=float)).reshape(-1, self.ncell)
        T = c1.shape[0]
        n1 = c1.sum(1)
        C = c1.reshape(T, self.Ma, self.Mb)
        num = np.stack([self.component_loglik(c, c0, c1) for c in self.components], axis=1)
        num = _logsumexp(num + np.log(self.comp_weights)[None, :], axis=1)
        den = _xlogx_over_n(C.sum(2), n1) + _xlogx_over_n(C.sum(1), n1)
        return num - den

    # ---------------------------------------------------------------- decision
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

    def decide_batch(self, full, d0, d1, return_pairs=True):
        """Vectorised rule S on T tables: full = D0 + D1 counts, each (T, ncell) or (T, Ma, Mb)."""
        full = np.asarray(full, dtype=float).reshape(-1, self.ncell)
        d0 = np.asarray(d0, dtype=float).reshape(-1, self.ncell)
        d1 = np.asarray(d1, dtype=float).reshape(-1, self.ncell)
        if not np.array_equal(full, d0 + d1):
            raise ValueError("full counts must equal D0 + D1")
        n0e, n1e = self.split_sizes(int(full[0].sum()))
        if not (np.all(d0.sum(1) == n0e) and np.all(d1.sum(1) == n1e)):
            raise ValueError("D0/D1 sizes do not match the pre-registered index split")
        LE = self.pair_log_e(full)
        LI = self.log_e_indep(d0, d1)
        out = self.decide_from_parts(LE, LI)
        out.update(N=full.sum(1), n0=d0.sum(1), n1=d1.sum(1))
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
                    pair_log_e={f"{j+1},{i+1}": float(LE[j, i]) for j in range(10) for i in range(10) if i != j},
                    thresholds=dict(pair=self.thr1, indep=self.thr2), N=int(r["N"][0]), n0=int(r["n0"][0]),
                    n1=int(r["n1"][0]))

    def decide_cells(self, cells):
        """per-shot cells in shot order -> decision (split by the pre-registered index rule)."""
        full, d0, d1 = self.counts_from_cells(cells)
        return self.decide(full, d0, d1)

    # ---------------------------------------------------------------- population quantities (simulation only)
    def margins(self, Q, d):
        """class-(ii) membership of a law Q (ncell,) with true key d: (min_j E_Q[f_d - f_j], argmin j)."""
        Ef = self.f @ np.asarray(Q, float).ravel()
        return min((float(Ef[d - 1] - Ef[j]), j + 1) for j in range(10) if j != d - 1)

    def growth(self, Q, d):
        """expected per-shot log-growth of the weakest true-key pair test (best theta of the grid, no weight)."""
        G = self.LF.reshape(len(self.pairs), self.K, self.ncell) @ np.asarray(Q, float).ravel()
        rows = [p for p, (a, b) in enumerate(self.pairs) if a == d - 1]
        return float(G[rows].max(1).min())


# ============================================================================ sampling helpers (simulation only)
def sample_split(Q, N, T, rng, num, den):
    """i.i.d. shots from Q, index split t mod den < num -> D0; equivalently D0 ~ Mult(n0, Q), D1 ~ Mult(n1, Q)
    independent.  Returns (full, d0, d1) int arrays (T, ncell)."""
    Q = np.clip(np.asarray(Q, float).ravel(), 0, None)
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
