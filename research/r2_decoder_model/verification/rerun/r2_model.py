"""r2_model.py - shared, self-contained core for track R2 (no dependency on the original package).

Correct measurement model of Shor's ECDLP algorithm with two phase-estimation registers
(a: multiples of G, size Ma = 2^ma;  b: multiples of Q = [d]G, size Mb = 2^mb) and a point
register that starts in a fixed group element (e.g. O):

    P(u, v | d) = (1/r) * sum_{k=0}^{r-1} F_Ma(k/r - u/Ma) * F_Mb(k*d/r - v/Mb)

with the QPE (Fejer) kernel F_M(x) = sin^2(pi M x) / (M^2 sin^2(pi x)),  F_M(0) = 1.

Everything here is plain numpy.  Scripts import this module by inserting its own directory
into sys.path explicitly (they are run with `python -I`).
"""
from __future__ import annotations

import math
import os
from concurrent.futures import ThreadPoolExecutor

import numpy as np

PACKAGE_KEYS = {11: 7, 59: 37, 113: 73, 241: 173, 499: 317, 983: 619}
TAU_CONST = 13.815510557964274  # = ln(1e6)

_NTHREADS = max(1, min(12, (os.cpu_count() or 4) - 2))
_POOL = ThreadPoolExecutor(max_workers=_NTHREADS)


def tau_cert(r: int) -> float:
    """Package decision threshold tau_cert(r) = ln(1e6) + ln(r-1) (nats)."""
    return TAU_CONST + math.log(max(1, r - 1))


def plog(x: np.ndarray, out: np.ndarray | None = None) -> np.ndarray:
    """Multi-threaded natural log (numpy releases the GIL inside ufunc loops)."""
    x = np.ascontiguousarray(x)
    if out is None:
        out = np.empty_like(x)
    fx, fo = x.reshape(-1), out.reshape(-1)
    n = fx.size
    if n < (1 << 20):
        np.log(fx, out=fo)
        return out
    b = np.linspace(0, n, _NTHREADS + 1).astype(np.int64)
    list(_POOL.map(lambda i: np.log(fx[b[i]:b[i + 1]], out=fo[b[i]:b[i + 1]]), range(_NTHREADS)))
    return out


def fejer(M: int, x: np.ndarray) -> np.ndarray:
    """QPE kernel F_M(x), 1-periodic, even, F_M(integer) = 1."""
    x = np.asarray(x, dtype=np.float64)
    f = x - np.round(x)
    out = np.ones_like(f)
    nz = np.abs(f) > 1e-13
    s = np.sin(np.pi * f[nz])
    out[nz] = (np.sin(np.pi * M * f[nz]) / (M * s)) ** 2
    return out


def kernel_matrix(r: int, M: int) -> np.ndarray:
    """K[j, u] = F_M(j/r - u/M) = P(outcome u | eigenphase j/r);  rows sum to 1."""
    j = np.arange(r, dtype=np.float64)[:, None]
    u = np.arange(M, dtype=np.float64)[None, :]
    K = fejer(M, j / r - u / M)
    return K


def joint_P(r: int, d: int, Ma: int, Mb: int, A: np.ndarray | None = None, B: np.ndarray | None = None) -> np.ndarray:
    """Exact joint outcome distribution P[u, v] (shape Ma x Mb) for secret d."""
    if A is None:
        A = kernel_matrix(r, Ma)
    if B is None:
        B = kernel_matrix(r, Mb)
    k = np.arange(r)
    return (A.T @ B[(k * d) % r]) / r


def all_joint_P(r: int, Ma: int, Mb: int, dtype=np.float64) -> np.ndarray:
    """Table Pmat[d-1, u*Mb + v] for all d in [1, r-1]."""
    A = kernel_matrix(r, Ma)
    B = kernel_matrix(r, Mb)
    k = np.arange(r)
    out = np.empty((r - 1, Ma * Mb), dtype=dtype)
    for d in range(1, r):
        out[d - 1] = ((A.T @ B[(k * d) % r]) / r).ravel()
    return out


def b_marginal(r: int, d: int, M: int, s: int = 1) -> np.ndarray:
    """Exact marginal of the b-register for public point [s]Q, Q=[d]G, computed directly
    (no use of the bijection argument):  P(v) = (1/r) sum_k F_M(k*s*d/r - v/M)."""
    k = np.arange(r)
    B = kernel_matrix(r, M)
    return B[(k * s * d) % r].sum(axis=0) / r


# ----------------------------------------------------------------------------------------
# primitive roots and FFT likelihoods (per-sample likelihood for all d in O(r log r))
# ----------------------------------------------------------------------------------------
def prime_factors(n: int) -> list[int]:
    f, p = [], 2
    while p * p <= n:
        if n % p == 0:
            f.append(p)
            while n % p == 0:
                n //= p
        p += 1
    if n > 1:
        f.append(n)
    return f


def primitive_root(r: int) -> int:
    fs = prime_factors(r - 1)
    for g in range(2, r):
        if all(pow(g, (r - 1) // q, r) != 1 for q in fs):
            return g
    raise ValueError("no primitive root")


class FFTLikelihood:
    """Per-sample log P_{d,F}(u_i, v_i) for all d in [1, r-1] (columns ordered by d).

    Uses the multiplicative-group reindexing k = g^i, d = g^t so that
    sum_{k != 0} A[k,u] B[k d, v] is a cyclic cross-correlation of length r-1."""

    def __init__(self, r: int, Ma: int, Mb: int):
        self.r, self.Ma, self.Mb = r, Ma, Mb
        self.A = kernel_matrix(r, Ma)
        self.B = kernel_matrix(r, Mb)
        g = primitive_root(r)
        self.g = g
        gi = np.empty(r - 1, dtype=np.int64)
        x = 1
        for i in range(r - 1):
            gi[i] = x
            x = (x * g) % r
        self.gpow = gi                      # gpow[t] = g^t mod r
        self.Ap = self.A[gi]                # (r-1, Ma)
        self.Bp = self.B[gi]                # (r-1, Mb)
        # column order: t -> d = g^t ; we want columns ordered by d = 1..r-1
        self.t_of_d = np.empty(r, dtype=np.int64)
        self.t_of_d[gi] = np.arange(r - 1)
        self.FA = np.fft.rfft(self.Ap, axis=0)  # (nf, Ma)
        self.FB = np.fft.rfft(self.Bp, axis=0)  # (nf, Mb)

    def prob(self, u: np.ndarray, v: np.ndarray, batch: int = 4096) -> np.ndarray:
        """P_d(u_i, v_i) for i in samples, d = 1..r-1 -> array (n, r-1)."""
        r = self.r
        n = len(u)
        out = np.empty((n, r - 1), dtype=np.float64)
        for s in range(0, n, batch):
            uu, vv = u[s:s + batch], v[s:s + batch]
            X = np.conj(self.FA[:, uu]) * self.FB[:, vv]          # (nf, nb)
            c = np.fft.irfft(X, n=r - 1, axis=0)                   # (r-1, nb): c[t] = sum_i a[i] b[i+t]
            c = c[self.t_of_d[1:], :]                              # reorder to d = 1..r-1
            c += (self.A[0, uu] * self.B[0, vv])[None, :]
            out[s:s + batch] = (c / r).T
        np.maximum(out, 1e-300, out=out)
        return out

    def loglik(self, u, v, F: float = 1.0) -> np.ndarray:
        P = self.prob(u, v)
        if F < 1.0:
            P = F * P + (1.0 - F) / (self.Ma * self.Mb)
        return np.log(P)


# ----------------------------------------------------------------------------------------
# samplers
# ----------------------------------------------------------------------------------------
class KSampler:
    """Generative sampler that follows the physics: k ~ U{0..r-1} (eigenmode of the start point),
    u | k ~ F_Ma(k/r - . / Ma),  v | k ~ F_Mb(k d / r - . / Mb) independently."""

    def __init__(self, r: int, Ma: int, Mb: int):
        self.r, self.Ma, self.Mb = r, Ma, Mb
        self.cA = self._flat_cdf(kernel_matrix(r, Ma))
        self.cB = self._flat_cdf(kernel_matrix(r, Mb))

    @staticmethod
    def _flat_cdf(K: np.ndarray) -> np.ndarray:
        K = K / K.sum(axis=1, keepdims=True)
        c = np.cumsum(K, axis=1)
        c[:, -1] = 1.0
        return (c + np.arange(K.shape[0])[:, None]).ravel()

    @staticmethod
    def _draw(cflat: np.ndarray, rows: np.ndarray, M: int, rng) -> np.ndarray:
        x = rng.random(len(rows))
        idx = np.searchsorted(cflat, rows + x, side="right")
        return np.minimum(idx - rows * M, M - 1)

    def sample(self, d: int, n: int, rng, F: float = 1.0):
        r = self.r
        k = rng.integers(0, r, size=n)
        u = self._draw(self.cA, k, self.Ma, rng)
        v = self._draw(self.cB, (k * d) % r, self.Mb, rng)
        if F < 1.0:
            noise = rng.random(n) >= F
            nn = int(noise.sum())
            u[noise] = rng.integers(0, self.Ma, size=nn)
            v[noise] = rng.integers(0, self.Mb, size=nn)
        return u, v

    def sample_marginal_b(self, d: int, n: int, rng, s: int = 1) -> np.ndarray:
        """Draw only the b-register outcomes of n shots of the joint experiment with public [s]Q."""
        r = self.r
        k = rng.integers(0, r, size=n)
        return self._draw(self.cB, (k * s * d) % r, self.Mb, rng)


# ----------------------------------------------------------------------------------------
# blind decoders (inputs: samples/counts and the public r only)
# ----------------------------------------------------------------------------------------
def rounding_votes_table(r: int, Ma: int, Mb: int) -> np.ndarray:
    """vote[u*Mb + v] = d_hat = round(v r/Mb) * round(u r/Ma)^{-1} mod r, or -1 if invalid."""
    u = np.arange(Ma)[:, None]
    v = np.arange(Mb)[None, :]
    kh = np.rint(u * r / Ma).astype(np.int64) % r
    wh = np.rint(v * r / Mb).astype(np.int64) % r
    inv = np.zeros(r, dtype=np.int64)
    for x in range(1, r):
        inv[x] = pow(x, r - 2, r)
    dh = (wh * inv[kh]) % r
    dh = np.where((kh == 0) | (dh == 0), -1, dh)
    return np.broadcast_to(dh, (Ma, Mb)).ravel().copy()


def unique_argmax_is(vec: np.ndarray, target_index: int) -> bool:
    top = int(np.argmax(vec))
    if top != target_index:
        return False
    mx = vec[top]
    return int(np.sum(vec == mx)) == 1


def top2_margin(LL: np.ndarray) -> tuple[int, float]:
    """LL indexed by d-1. Returns (argmax d, best - second)."""
    i2 = np.argpartition(-LL, 1)[:2]
    a, b = LL[i2[0]], LL[i2[1]]
    if a >= b:
        return int(i2[0]) + 1, float(a - b)
    return int(i2[1]) + 1, float(b - a)


# ----------------------------------------------------------------------------------------
# small elliptic curves (affine, None = point at infinity)
# ----------------------------------------------------------------------------------------
def ec_add(P, Q, a, p):
    if P is None:
        return Q
    if Q is None:
        return P
    x1, y1 = P
    x2, y2 = Q
    if x1 == x2 and (y1 + y2) % p == 0:
        return None
    if P == Q:
        lam = (3 * x1 * x1 + a) * pow(2 * y1, p - 2, p) % p
    else:
        lam = (y2 - y1) * pow(x2 - x1, p - 2, p) % p
    x3 = (lam * lam - x1 - x2) % p
    return (x3, (lam * (x1 - x3) - y1) % p)


def ec_mul(k, P, a, p):
    R, A_ = None, P
    while k:
        if k & 1:
            R = ec_add(R, A_, a, p)
        A_ = ec_add(A_, A_, a, p)
        k >>= 1
    return R


def ec_points(a, b, p):
    pts = [None]
    for x in range(p):
        rhs = (x * x * x + a * x + b) % p
        for y in range(p):
            if (y * y) % p == rhs:
                pts.append((x, y))
    return pts


# ----------------------------------------------------------------------------------------
# streaming KL rows:  KL(P_{t,F} || P_{d,F}) and E_{P_t,F}[(log P_t,F - log P_d,F)^2] for all d
# ----------------------------------------------------------------------------------------
def stream_kl_rows(r: int, Ma: int, Mb: int, targets_by_F: dict, verbose: bool = False) -> dict:
    """targets_by_F: {F: [t1, t2, ...]}.  Global depolarising output P_F = F P + (1-F)/C.
    Returns {F: {"targets": [...], "KL": (T, r-1), "M2": (T, r-1)}} with column index d-1."""
    import time as _time
    A = kernel_matrix(r, Ma)
    B = kernel_matrix(r, Mb)
    k = np.arange(r)
    C = Ma * Mb
    st = {}
    for F, tl in targets_by_F.items():
        PT = np.stack([((A.T @ B[(k * t) % r]) / r).ravel() for t in tl])
        PTF = F * PT + (1.0 - F) / C if F < 1.0 else PT
        LPTF = plog(PTF)
        W2 = PTF * LPTF
        H = W2.sum(axis=1)
        S2 = (W2 * LPTF).sum(axis=1)
        del LPTF, PT
        st[F] = dict(targets=list(tl), PTF=PTF, W2=W2, H=H, S2=S2,
                     KL=np.zeros((len(tl), r - 1)), M2=np.zeros((len(tl), r - 1)))
    t0 = _time.time()
    L = np.empty(C)
    L2 = np.empty(C)
    for d in range(1, r):
        Pd = ((A.T @ B[(k * d) % r]) / r).ravel()
        for F, s in st.items():
            if F < 1.0:
                plog(F * Pd + (1.0 - F) / C, out=L)
            else:
                plog(Pd, out=L)
            np.multiply(L, L, out=L2)
            X1 = s["PTF"] @ L
            Y = s["W2"] @ L
            X2 = s["PTF"] @ L2
            s["KL"][:, d - 1] = s["H"] - X1
            s["M2"][:, d - 1] = s["S2"] - 2.0 * Y + X2
        if verbose and d % 100 == 0:
            print(f"    stream r={r} Ma={Ma} d={d}/{r-1}  {(_time.time()-t0):.1f}s", flush=True)
    out = {}
    for F, s in st.items():
        out[F] = {"targets": s["targets"], "KL": s["KL"], "M2": s["M2"]}
    return out


def n90_gauss(mu: np.ndarray, var: np.ndarray, tau: float, level: float = 0.9):
    """CLT estimate of the shots needed so that LL(d*) - LL(d) >= tau for every competitor d with
    probability >= level.  mu, var: per-shot mean / variance of log P_d* - log P_d (d != d*).
    Returns (N_single_lower, N_union_upper)."""
    from scipy.stats import norm
    if float(mu.min()) <= 1e-12:
        return float("inf"), float("inf")
    z = norm.ppf(level)
    sig = np.sqrt(np.maximum(var, 1e-300))
    sq = (z * sig + np.sqrt(z * z * sig * sig + 4 * mu * tau)) / (2 * mu)
    n_single = float(np.max(sq ** 2))

    def p_union(N):
        return 1.0 - float(np.sum(norm.sf((N * mu - tau) / (np.sqrt(N) * sig))))
    lo, hi = 0.5 * n_single, n_single   # no clamp at 1: also used in rescaled units (s4b)
    while p_union(hi) < level:
        hi *= 2.0
        if hi > 1e30:
            return n_single, float("inf")
    for _ in range(80):
        mid = math.sqrt(lo * hi)
        if p_union(mid) >= level:
            hi = mid
        else:
            lo = mid
    return n_single, hi
