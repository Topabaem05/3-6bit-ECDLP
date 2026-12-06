"""vdec.py -- V-eval's own re-implementation of the W2 blind decoder (rule M / rule R), written from the specification
in w2_decoder/API.md (not from its code): product-of-empirical-marginals background, eta profiled per candidate
(here by bisection on the derivative of the concave profile log-likelihood), gap rule max(TAU, G_MIN*N), Vuong z.
Used only to cross-check decoder.decode_batch; the campaign numbers use W2's decoder (the delivered one).
"""
import math

import numpy as np

R = 11
TAU = math.log(1e6) + math.log(10)
G_MIN = 1e-3
Z_V = 5.2


def models(ma, mb, fejer):
    return np.array([fejer(d, ma, mb).ravel() for d in range(1, R)])


def decode(counts, P, iters=80):
    """counts (T, X) ints; P (10, X) candidate ideal distributions. Returns dict of arrays."""
    n = np.asarray(counts, float)
    T, X = n.shape
    Ma = int(round(math.sqrt(X)))  # only used for (4,4) square tables when Mb is not given
    return decode_rect(n.reshape(T, Ma, X // Ma), P, iters)


def decode_rect(n3, P, iters=80):
    n3 = np.asarray(n3, float)
    T = n3.shape[0]
    n = n3.reshape(T, -1)
    N = n.sum(1)
    B = (n3.sum(2)[:, :, None] * n3.sum(1)[:, None, :]).reshape(T, -1) / (N[:, None] ** 2)
    Dl = P[None, :, :] - B[:, None, :]                      # (T, 10, X)
    pos = n > 0
    w = n[:, None, :]

    def deriv(eta):
        m = B[:, None, :] + eta[:, :, None] * Dl
        with np.errstate(divide="ignore", invalid="ignore"):
            r = np.where(pos[:, None, :], Dl / m, 0.0)
        return (w * r).sum(-1)
    lo = np.zeros((T, 10))
    hi = np.ones((T, 10))
    g1 = deriv(np.ones((T, 10)))
    g0 = deriv(np.zeros((T, 10)))
    for _ in range(iters):
        mid = 0.5 * (lo + hi)
        g = deriv(mid)
        lo = np.where(g > 0, mid, lo)
        hi = np.where(g > 0, hi, mid)
    eta = 0.5 * (lo + hi)
    eta = np.where(g1 >= 0, 1.0, eta)
    eta = np.where(g0 <= 0, 0.0, eta)
    m = B[:, None, :] + eta[:, :, None] * Dl
    with np.errstate(divide="ignore"):
        logm = np.where(pos[:, None, :], np.log(np.maximum(m, 1e-300)), 0.0)
        logB = np.where(pos, np.log(np.maximum(B, 1e-300)), 0.0)
    L = (w * logm).sum(-1)
    L0 = (n * logB).sum(-1)
    lam = np.maximum(L - L0[:, None], 0.0)
    order = np.argsort(-lam, 1)
    best = order[:, 0]
    gap = lam[np.arange(T), best] - lam[np.arange(T), order[:, 1]]
    # Vuong z of the winner vs each competitor (per-shot log ratio, population sd over the N shots)
    lw = logm[np.arange(T), best]                            # (T, X)
    Xd = lw[:, None, :] - logm                               # (T, 10, X)
    mean = (w * Xd).sum(-1) / N[:, None]
    var = (w * Xd ** 2).sum(-1) / N[:, None] - mean ** 2
    z = np.sqrt(N)[:, None] * mean / np.sqrt(np.maximum(var, 1e-300))
    z[np.arange(T), best] = np.inf
    zmin = z.min(1)
    thr = np.maximum(TAU, G_MIN * N)
    cM = gap >= thr
    cR = cM & (zmin >= Z_V)
    return dict(d_hat=best + 1, gap=gap, z_min=zmin, eta=eta, lam=lam, cert_M=cM, cert_R=cR, N=N)
