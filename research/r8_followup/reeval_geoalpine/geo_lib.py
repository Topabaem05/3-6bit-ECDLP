"""Library for the re-evaluation of geoAlpine/ai-quantum-cryptanalysis (Aoki 2026).

Everything here is our own code. The upstream code was READ AS TEXT ONLY; the
functions marked "re-implementation" reproduce upstream statistics from that
reading (file and function named in each docstring). No upstream code is imported
or executed.

Conventions (from upstream src/shor_ecdlp.py, ShorECDLPSolver.build_circuit /
extract, read as text):
  classical register cr = [pt (pt_w bits), j (t bits), k (t bits)], Qiskit
  bitstring is MSB-first, so  b[:t] = k register,  b[t:2t] = j register,
  b[2t:] = point register.  u := int(b[t:2t], 2) (j register),
  v := int(b[:t], 2) (k register), r := int(b[2t:], 2).
  The dense oracle adds index(2^i G) = 2^i mod n under control of j_i and
  index(2^i Q) = 2^i d mod n under control of k_i, so the point register holds
  (j + d k) mod n.
"""
from __future__ import annotations

import functools
import hashlib
import json
import math
from typing import Sequence

import numpy as np


# ----------------------------------------------------------------------------- I/O
def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_counts(path: str):
    """(blob, counts dict in file order)."""
    with open(path) as f:
        blob = json.load(f)
    return blob, blob.get("counts") or {}


def expand_shots(counts: dict, t: int, pt_w: int):
    """Expand counts (file order, each outcome repeated cnt times) into arrays
    u (j register), v (k register), r (point register), full width.
    Only bitstrings of length 2t + pt_w are kept (upstream parse_shots rule)."""
    u, v, r = [], [], []
    for bs, cnt in counts.items():
        b = bs.replace(" ", "")
        if len(b) != 2 * t + pt_w:
            continue
        kk = int(b[:t], 2)
        jj = int(b[t:2 * t], 2)
        rr = int(b[2 * t:], 2) if pt_w > 0 else 0
        u += [jj] * cnt
        v += [kk] * cnt
        r += [rr] * cnt
    return np.array(u, dtype=np.int64), np.array(v, dtype=np.int64), np.array(r, dtype=np.int64)


# ----------------------------------------------------------------------------- EC arithmetic (own code)
def ec_add(P, Q, a, p):
    if P is None:
        return Q
    if Q is None:
        return P
    if P[0] == Q[0]:
        if (P[1] + Q[1]) % p == 0:
            return None
        lam = (3 * P[0] * P[0] + a) * pow(2 * P[1], -1, p) % p
    else:
        lam = (Q[1] - P[1]) * pow(Q[0] - P[0], -1, p) % p
    x3 = (lam * lam - P[0] - Q[0]) % p
    y3 = (lam * (P[0] - x3) - P[1]) % p
    return (x3, y3)


def ec_mul(k, P, a, p):
    R = None
    A = P
    while k:
        if k & 1:
            R = ec_add(R, A, a, p)
        A = ec_add(A, A, a, p)
        k >>= 1
    return R


def point_order(P, a, p, bound):
    R = P
    for i in range(1, bound + 1):
        if R is None:
            return i
        R = ec_add(R, P, a, p)
    return None


# ----------------------------------------------------------------------------- exact noiseless law
def exact_law_uvr(n: int, t: int, d: int, j_mult: int = 1) -> np.ndarray:
    """Exact output law P(u, v, r) of the upstream dense-oracle circuit with key d.

    Point register after the controlled adds: (j_mult*j + d*k) mod n, j, k in [0, M).
    After measuring r and the inverse QFT on both registers,
    P(u, v, r) = |sum_{(j,k) in S_r} exp(-2 pi i (j u + k v)/M)|^2 / M^4,
    S_r = {(j, k) : (j_mult*j + d*k) mod n = r}.  (|.|^2 is invariant under the
    sign of the exponent because the indicator is real.)  Returns shape (M, M, n)
    indexed [u, v, r]."""
    M = 1 << t
    jj = np.arange(M)[:, None]
    kk = np.arange(M)[None, :]
    idx = (j_mult * jj + d * kk) % n
    out = np.empty((M, M, n))
    for r in range(n):
        F = np.fft.fft2((idx == r).astype(float))
        out[:, :, r] = (F.real ** 2 + F.imag ** 2) / float(M) ** 4
    return out


def exact_law_uv(n, t, d):
    return exact_law_uvr(n, t, d).sum(axis=2)


# ----------------------------------------------------------------------------- upstream statistics (re-implementation)
def hnp_peaks(n, t):
    M = 1 << t
    return np.array(sorted({(s * M + n // 2) // n % M for s in range(n)}))


@functools.lru_cache(maxsize=None)
def s1_residual_tables(n, t):
    """Per-cell residual tables for upstream S1 (scripts/hnp_score_matrix.py:
    _scores_np and _nll_scores_np, read as text). Inputs are j, k REDUCED mod n.
    Returns (Rsq, Rnll) each shape (n_d=n, n, n) indexed [d, j_red, k_red]."""
    M = 1 << t
    peaks = hnp_peaks(n, t)
    half = M // 2
    sigma = max(1.0, M / (2 * n))
    inv = 1.0 / (2 * sigma * sigma)
    a = np.arange(n)[:, None]
    b = np.arange(n)[None, :]
    Rsq = np.empty((n, n, n))
    Rnll = np.empty((n, n, n))
    for d in range(n):
        v = (a + d * b) % M
        diff = (v[:, :, None] - peaks[None, None, :]) % M
        diff = np.where(diff <= half, diff, diff - M).astype(float)
        Rsq[d] = np.abs(diff).min(axis=2) ** 2
        d2 = diff * diff
        m = d2.min(axis=2)
        s = np.exp(-(d2 - m[:, :, None]) * inv).sum(axis=2)
        Rnll[d] = m * inv - np.log(s)
    return Rsq, Rnll


def s1_stat_from_tables(T: np.ndarray, R: np.ndarray, dclass: Sequence[int]):
    """best-dc z (upstream _best_dc_z_from_scores) from contingency tables.
    T: (..., n, n) counts of (j_red, k_red); R: (n_d, n, n).  Returns (...)."""
    N = T.sum(axis=(-1, -2))
    scores = np.einsum("...ab,dab->...d", T, R) / N[..., None]
    mu = scores.mean(axis=-1)
    sd = scores.std(axis=-1)
    sd = np.where(sd == 0, 1.0, sd)
    z = (scores - mu[..., None]) / sd[..., None]
    return np.min(z[..., list(dclass)], axis=-1)


def s1_stat_shotwise(jr, kr, n, t, dclass, which="nll"):
    """Shot-wise version that mirrors the upstream summation order exactly
    (mean over shots of per-shot residuals), used for the observed statistic and
    the permutation replicas when reproducing upstream p-values."""
    Rsq, Rnll = s1_residual_tables(n, t)
    R = Rnll if which == "nll" else Rsq
    scores = np.array([R[d][jr, kr].mean() for d in range(n)])
    mu = scores.mean()
    sd = scores.std() or 1.0
    return min((scores[d] - mu) / sd for d in dclass)


def s2_index(x, n, t, rev=False):
    """Upstream S2 index s = round(x n / M) mod n (np.round = half-to-even),
    scripts/hnp_m5_discriminate.py votes_from (read as text)."""
    M = 1 << t
    x = np.asarray(x)
    if rev:
        nb = t
        x = np.array([int(format(int(e), f"0{nb}b")[::-1], 2) for e in x])
    return np.round(x * n / M).astype(np.int64) % n


def s2_frac(sj, sk, n, dclass):
    """d-class vote fraction among shots with invertible s_j (n prime -> s_j != 0)."""
    valid = sj != 0
    if not np.any(valid):
        return 0.0
    inv = np.array([0] + [pow(int(a), -1, n) for a in range(1, n)])
    votes = (sk[valid] * inv[sj[valid]]) % n
    return float(np.isin(votes, list(dclass)).mean())


def s2_table_frac(T, n, dclass):
    """S2 d-class fraction from (s_j, s_k) tables T (..., n, n)."""
    a = np.arange(n)[:, None]
    b = np.arange(n)[None, :]
    inv = np.array([0] + [pow(int(x), -1, n) for x in range(1, n)])
    vote = (b * inv[a]) % n
    mask = np.isin(vote, list(dclass)) & (a != 0)
    valid = (a != 0) & np.ones_like(b, dtype=bool)
    num = (T * mask).sum(axis=(-1, -2))
    den = (T * valid).sum(axis=(-1, -2))
    return np.where(den > 0, num / np.maximum(den, 1), 0.0)


def hnp_recover_top_k(jr, kr, n, t, d_true, top_k=10):
    """Upstream lattice_postprocess.hnp_recover_with_verification (read as text):
    rank all d in [0, n) by the squared HNP score (j, k reduced mod n), then
    verify d_cand and (n - d_cand) % n in rank order for the first top_k ranks.
    'verify' is d*G == Q, i.e. candidate == d_true.  Returns (success, rank)."""
    Rsq, _ = s1_residual_tables(n, t)
    T = np.zeros((n, n))
    np.add.at(T, (jr, kr), 1)
    scores = np.einsum("ab,dab->d", T, Rsq) / max(1, T.sum())
    order = sorted(range(n), key=lambda d: scores[d])  # stable, like sorted() upstream
    seen = set()
    for rank, dc in enumerate(order[:top_k], 1):
        for cand in (dc, (n - dc) % n):
            if cand in seen:
                continue
            seen.add(cand)
            if cand == d_true:
                return True, rank
    return False, None


# ----------------------------------------------------------------------------- permutation machinery
def perm_tables(a_idx, b_idx, na, nb, n_perm, rng, chunk=500):
    """Yield permutation-null contingency tables (shuffle b against a)."""
    N = len(a_idx)
    done = 0
    while done < n_perm:
        B = min(chunk, n_perm - done)
        P = rng.permuted(np.tile(b_idx, (B, 1)), axis=1)
        codes = a_idx[None, :] * nb + P + (np.arange(B)[:, None] * (na * nb))
        T = np.bincount(codes.ravel(), minlength=B * na * nb).reshape(B, na, nb)
        done += B
        yield T


def table(a_idx, b_idx, na, nb):
    return np.bincount(a_idx * nb + b_idx, minlength=na * nb).reshape(na, nb).astype(float)


def mi_from_tables(T):
    """Plug-in mutual information (nats) of tables (..., na, nb)."""
    T = np.asarray(T, dtype=float)
    N = T.sum(axis=(-1, -2), keepdims=True)
    pa = T.sum(axis=-1, keepdims=True)
    pb = T.sum(axis=-2, keepdims=True)
    with np.errstate(divide="ignore", invalid="ignore"):
        term = np.where(T > 0, T * (np.log(T) + np.log(N) - np.log(pa) - np.log(pb)), 0.0)
    return term.sum(axis=(-1, -2)) / N[..., 0, 0]


def perm_pvalue_mi(a_idx, b_idx, na, nb, n_perm, seed, strata=None):
    """Monte Carlo permutation p-value of MI (shuffle b within strata).
    p = (1 + #{MI_perm >= MI_obs}) / (1 + n_perm)."""
    rng = np.random.default_rng(seed)
    obs = float(mi_from_tables(table(a_idx, b_idx, na, nb)))
    if strata is None:
        ge = 0
        for T in perm_tables(a_idx, b_idx, na, nb, n_perm, rng):
            ge += int(np.count_nonzero(mi_from_tables(T) >= obs - 1e-12))
        return obs, (1 + ge) / (1 + n_perm)
    # stratified: shuffle within each stratum, statistic on the pooled table
    strata = np.asarray(strata)
    labels = np.unique(strata)
    ge = 0
    chunk = 200
    done = 0
    while done < n_perm:
        B = min(chunk, n_perm - done)
        Tsum = np.zeros((B, na, nb))
        for lab in labels:
            sel = strata == lab
            P = rng.permuted(np.tile(b_idx[sel], (B, 1)), axis=1)
            codes = a_idx[sel][None, :] * nb + P + (np.arange(B)[:, None] * (na * nb))
            Tsum += np.bincount(codes.ravel(), minlength=B * na * nb).reshape(B, na, nb)
        ge += int(np.count_nonzero(mi_from_tables(Tsum) >= obs - 1e-12))
        done += B
    return obs, (1 + ge) / (1 + n_perm)


def wilson(k, n, z=1.959963984540054):
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, c - h), min(1.0, c + h))


def clopper_upper(k, n, conf=0.95):
    from scipy.stats import beta
    if k >= n:
        return 1.0
    return float(beta.ppf(conf, k + 1, n - k))


# ----------------------------------------------------------------------------- rule-S-style certification (our standard, generic geometry)
def double_center(F, Ma, Mb):
    A = np.asarray(F, float).reshape(-1, Ma, Mb)
    H = A - A.mean(2, keepdims=True) - A.mean(1, keepdims=True) + A.mean((1, 2), keepdims=True)
    return H.reshape(len(A), Ma * Mb)


def _logsumexp(a, axis):
    m = np.max(a, axis=axis, keepdims=True)
    m = np.where(np.isfinite(m), m, 0.0)
    return np.squeeze(m, axis=axis) + np.log(np.sum(np.exp(a - m), axis=axis))


class RuleSGeo:
    """Rule-S-style decision for an (u, v) geometry of size Ma x Mb.

    Mirrors research/r6_m4_redesign/w9_rules3/rule_s_v3.py (prereg v3) except:
      * candidate laws = exact noiseless laws of THIS circuit (no visibility model),
      * keys = 1..n-1, alpha1 chosen so that (K-1) alpha1 <= 9e-7,
      * the D0/D1 split is a seeded random split of the shots (shot order is not
        published; under the i.i.d. assumption a split independent of the data is valid).
    Statistic: f_j = double_center(log(0.5 P_j + 0.5/ncell)); pair scale
    b_ji = max_x (f_i - f_j); Y_ji = (f_j - f_i)/b_ji >= -1; e-process
    E^{ji} = mean_k prod (1 + theta_k Y_ji), theta = geomspace(0.05, 0.95, 12).
    Independence: E_I = 1/2 sum_c prod_{D1} Qhat_c / prod_{D1} phat_a phat_b with two
    components (uniform background; D0 marginal-product background smoothed with 16
    pseudo-counts toward the key-averaged ideal marginals), Qhat_c = 0.99 [eta P_d0 +
    (1-eta) B] + 0.01/ncell, d0 = smallest key within 1e-9 relative of the D0 max.
    Certify j iff all K-1 pair tests of j reach log(1/alpha1), no other key does,
    and log E_I >= log(1/alpha2).  Per-claim false-certification bound (classes (i)/(ii)
    of THEOREM.md): max(alpha2, (K-1) alpha1)."""

    def __init__(self, laws: np.ndarray, keys: Sequence[int], Ma: int, Mb: int,
                 alpha1: float, alpha2: float, eta0: float = 0.5):
        self.P = np.asarray(laws, float)  # (K, ncell)
        self.keys = list(keys)
        self.K = len(self.keys)
        self.Ma, self.Mb = Ma, Mb
        self.ncell = Ma * Mb
        self.alpha1, self.alpha2 = alpha1, alpha2
        self.thr1, self.thr2 = math.log(1 / alpha1), math.log(1 / alpha2)
        self.F = double_center(np.log(eta0 * self.P + (1 - eta0) / self.ncell), Ma, Mb)
        self.theta = np.geomspace(0.05, 0.95, 12)
        self.logw = np.log(np.full(12, 1 / 12))
        K = self.K
        self.b = np.full((K, K), np.nan)
        for j in range(K):
            for i in range(K):
                if i != j:
                    self.b[j, i] = np.max(self.F[i] - self.F[j])
        assert np.all(self.b[~np.isnan(self.b)] > 0)
        Pa = self.P.reshape(K, Ma, Mb).sum(2).mean(0)
        Pb = self.P.reshape(K, Ma, Mb).sum(1).mean(0)
        self.pa_ref, self.pb_ref = Pa / Pa.sum(), Pb / Pb.sum()

    @property
    def bound(self):
        return max(self.alpha2, (self.K - 1) * self.alpha1)

    # pair tests ------------------------------------------------------------
    def pair_log_e(self, counts):
        c = np.asarray(counts, float).ravel()
        nz = np.nonzero(c)[0]
        cz = c[nz]
        K = self.K
        LE = np.full((K, K), np.nan)
        for j in range(K):
            for i in range(K):
                if i == j:
                    continue
                Y = (self.F[j, nz] - self.F[i, nz]) / self.b[j, i]
                L = (cz[None, :] * np.log1p(self.theta[:, None] * np.maximum(Y[None, :], -1.0))).sum(1)
                LE[j, i] = float(_logsumexp(L + self.logw, axis=0))
        return LE

    # independence ------------------------------------------------------------
    @staticmethod
    def profile_eta(c0, B, Pm, iters=40):
        Dm = Pm - B[None, :]
        Kk = Pm.shape[0]

        def score(eta):
            den = B[None, :] + eta[:, None] * Dm
            r = Dm / den
            return (c0[None, :] * r).sum(1), -(c0[None, :] * r * r).sum(1)

        lo, hi = np.zeros(Kk), np.ones(Kk)
        g0, _ = score(lo)
        g1, _ = score(hi)
        eta = np.full(Kk, 0.5)
        for _ in range(iters):
            g, h = score(eta)
            lo = np.where(g > 0, eta, lo)
            hi = np.where(g <= 0, eta, hi)
            new = eta - g / np.where(h < 0, h, -1e300)
            bad = (new <= lo) | (new >= hi) | ~np.isfinite(new)
            eta = np.where(bad, 0.5 * (lo + hi), new)
        eta = np.where(g0 <= 0, 0.0, np.where(g1 >= 0, 1.0, eta))
        ll = (c0[None, :] * np.log(B[None, :] + eta[:, None] * Dm)).sum(1)
        return eta, ll

    def log_e_indep(self, c0, c1):
        c0 = np.asarray(c0, float).ravel()
        c1 = np.asarray(c1, float).ravel()
        n0, n1 = c0.sum(), c1.sum()
        comps = []
        fits = []
        for bg in ("uniform", "product_d0"):
            if bg == "uniform":
                B = np.full(self.ncell, 1.0 / self.ncell)
            else:
                C0 = c0.reshape(self.Ma, self.Mb)
                s = 16.0
                pa = (C0.sum(1) + s * self.pa_ref) / (n0 + s)
                pb = (C0.sum(0) + s * self.pb_ref) / (n0 + s)
                B = (pa[:, None] * pb[None, :]).ravel()
            eta, ll = self.profile_eta(c0, B, self.P)
            m = ll.max()
            tol = 1e-9 * max(1.0, abs(m))
            best = int(np.argmax(ll >= m - tol))
            Q = 0.99 * (B + eta[best] * (self.P[best] - B)) + 0.01 / self.ncell
            comps.append(float((c1 * np.log(Q)).sum()))
            fits.append({"background": bg, "d0_key": self.keys[best], "eta": float(eta[best])})
        num = float(_logsumexp(np.array(comps) + np.log(0.5), axis=0))
        C1 = c1.reshape(self.Ma, self.Mb)
        a1, b1 = C1.sum(1), C1.sum(0)
        with np.errstate(divide="ignore", invalid="ignore"):
            den = float(np.where(a1 > 0, a1 * np.log(a1 / n1), 0).sum() + np.where(b1 > 0, b1 * np.log(b1 / n1), 0).sum())
        return num - den, fits

    # decision --------------------------------------------------------------
    def decide_from(self, LE, LI):
        Lm = np.where(np.isnan(LE), np.inf, LE).min(1)
        passes = Lm >= self.thr1
        d_hat_i = int(np.argmax(Lm))
        cert = bool(passes.sum() == 1 and passes[d_hat_i] and LI >= self.thr2)
        return {
            "d_hat": self.keys[d_hat_i],
            "certified": cert,
            "certified_key": self.keys[d_hat_i] if cert else None,
            "n_keys_passing_pairs": int(passes.sum()),
            "min_pair_log_e_by_key": {str(k): float(x) for k, x in zip(self.keys, Lm)},
            "log_EI": float(LI),
            "thr_pair": self.thr1,
            "thr_indep": self.thr2,
        }

    def decide(self, cells, split_seed):
        """cells: int array of cell indices (u*Mb + v) for one run."""
        cells = np.asarray(cells)
        N = len(cells)
        rng = np.random.default_rng(split_seed)
        perm = rng.permutation(N)
        n0 = (N * 2) // 8
        in0 = np.zeros(N, bool)
        in0[perm[:n0]] = True
        c_full = np.bincount(cells, minlength=self.ncell).astype(float)
        c0 = np.bincount(cells[in0], minlength=self.ncell).astype(float)
        c1 = c_full - c0
        LE = self.pair_log_e(c_full)
        LI, fits = self.log_e_indep(c0, c1)
        out = self.decide_from(LE, LI)
        out.update(N=int(N), n0=int(n0), n1=int(N - n0), d0_fits=fits)
        return out, LE, LI
