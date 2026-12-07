# RE-L shared library (own code; does not import or execute anything from the external repository).
# Elliptic-curve arithmetic, register layouts of the published solver (as read from its source text),
# and exact emulation of its classical post-processing in the (r, s, k) form:
#   direct candidate  d_c = (r - j) * k^-1 mod n  equals d   <=>  r == s and k != 0,   s := (j + d k) mod n
#   pair candidate    d_c = (j2 - j1) * (k1 - k2)^-1 mod n  equals d  <=>  r1 == r2, s1 == s2, k1 != k2
# (j, k, r are the code's values after "% n"; n is prime for every challenge used here.)
import json, math
import numpy as np


# ---------------------------------------------------------------- elliptic curve y^2 = x^3 + a x + b over F_p
def ec_add(P, Q, p, a=0):
    if P is None:
        return Q
    if Q is None:
        return P
    x1, y1 = P
    x2, y2 = Q
    if x1 == x2:
        if (y1 + y2) % p == 0:
            return None
        lam = (3 * x1 * x1 + a) * pow(2 * y1, -1, p) % p
    else:
        lam = (y2 - y1) * pow(x2 - x1, -1, p) % p
    x3 = (lam * lam - x1 - x2) % p
    return (x3, (lam * (x1 - x3) - y1) % p)


def ec_mul(k, P, p, a=0):
    R, A = None, P
    while k > 0:
        if k & 1:
            R = ec_add(R, A, p, a)
        A = ec_add(A, A, p, a)
        k >>= 1
    return R


def is_prime(n):
    if n < 2:
        return False
    i = 2
    while i * i <= n:
        if n % i == 0:
            return False
        i += 1
    return True


def load_curves(path):
    with open(path) as f:
        return {c["bit_length"]: c for c in json.load(f)}


# ---------------------------------------------------------------- register layouts (from the solver source text)
def nbits_of(n):
    return max(1, (n - 1).bit_length())


def layout(strategy, n, p):
    """Return dict(t = counting bits per register, M = 2^t, ptbits, ptkind)."""
    nb = nbits_of(n)
    if strategy in ("dense", "permutation", "semiclassical"):
        t = nb + 1
        return dict(t=t, M=1 << t, ptbits=nb, ptkind="index")
    if strategy in ("coordinate", "arithmetic"):
        t = nb + 1
        fb = p.bit_length()
        return dict(t=t, M=1 << t, ptbits=2 * fb + 1, ptkind="coord", fbits=fb)
    if strategy == "ripple":
        return dict(t=nb, M=1 << nb, ptbits=nb + 1, ptkind="index")
    raise ValueError(strategy)


def extraction_kind(strategy):
    # RippleCarryShorECDLP.extract_discrete_log: direct candidates only.
    # ShorECDLP (dense) and the classes that delegate to it (permutation, semiclassical, coordinate/arithmetic
    # after translating the coordinate register to a group index): direct + pair-based candidates.
    return "direct" if strategy == "ripple" else "direct+pairs"


# ---------------------------------------------------------------- residue distributions under independent bit noise
def raw_bits_dist(nbits, q=0.5):
    """P(raw integer = x) for nbits independent bits with P(bit = 1) = q."""
    x = np.arange(1 << nbits)
    ones = np.array([bin(v).count("1") for v in x])
    return (q ** ones) * ((1 - q) ** (nbits - ones))


def reduce_mod(praw, n):
    out = np.zeros(n)
    np.add.at(out, np.arange(len(praw)) % n, praw)
    return out


def coord_r_dist(p, n, G, fbits, q=0.5):
    """Distribution of the code's r (group index, or 'skipped') when the coordinate register is noise.
    Returns (pr over Z_n restricted to accepted shots, P(accepted))."""
    ptbits = 2 * fbits + 1
    pr = np.zeros(n)
    # index table of <G>
    idx = {None: 0}
    P = G
    for i in range(1, n):
        idx[P] = i
        P = ec_add(P, G, p)
    praw = raw_bits_dist(ptbits, q)
    mask = (1 << fbits) - 1
    for val in range(1 << ptbits):
        if (val >> (2 * fbits)) & 1:          # id flag -> decode() returns None -> index 0 (any x, y bits)
            pr[0] += praw[val]
            continue
        x, y = val & mask, (val >> fbits) & mask
        i = idx.get((x, y))
        if i is not None:
            pr[i] += praw[val]
    return pr, pr.sum()


# ---------------------------------------------------------------- exact per-shot quantities under product (noise) laws
def cyc_corr(pj, pr):
    """C[t] = sum_j pj[j] pr[(j + t) mod n]  (= P(r - j == t) for independent j, r)."""
    n = len(pj)
    return np.real(np.fft.ifft(np.conj(np.fft.fft(pj)) * np.fft.fft(pr)))[:n].clip(min=0)


def direct_hit_prob(pj, pk, pr, d):
    """P(r == j + d k (mod n), k != 0) for independent residues (pr may be sub-normalised)."""
    n = len(pj)
    C = cyc_corr(pj, pr)
    ks = np.arange(1, n)
    return float(np.sum(pk[1:] * C[(d * ks) % n]))


def candidate_dist(pj, pk, pr):
    """pi[c] = P(direct candidate == c), c in Z_n, over shots with k != 0 (unverified)."""
    n = len(pj)
    C = cyc_corr(pj, pr)
    pi = np.zeros(n)
    ks = np.arange(1, n)
    for c in range(n):
        pi[c] = np.sum(pk[1:] * C[(c * ks) % n])
    return pi


# ---------------------------------------------------------------- Monte Carlo of the code's success event
def success_from_shots(j, k, r, n, d, kind, valid=None):
    """Vectorised over trials: arrays shape (T, S) of residues. Returns bool (T,) success of the
    EC-verified procedure (= at least one verified candidate) and number of direct hits (T,)."""
    s = (j + d * k) % n
    ok = np.ones_like(j, dtype=bool) if valid is None else valid
    direct = ok & (k != 0) & (r == s)
    nd = direct.sum(axis=1)
    succ = nd > 0
    if kind == "direct+pairs":
        T, S = j.shape
        key = np.where(ok, r.astype(np.int64) * n + s, -1 - np.arange(S)[None, :])  # invalid shots never collide
        # sort by (key, k) per row
        comp = key * n + k
        idx = np.argsort(comp, axis=1, kind="stable")
        ks = np.take_along_axis(k, idx, axis=1)
        keys = np.take_along_axis(key, idx, axis=1)
        same_key = keys[:, 1:] == keys[:, :-1]
        diff_k = ks[:, 1:] != ks[:, :-1]
        pair = np.any(same_key & diff_k & (keys[:, 1:] >= 0), axis=1)
        succ = succ | pair
    return succ, nd


def sample_residues(rng, dist, size):
    return rng.choice(len(dist), size=size, p=dist / dist.sum())
