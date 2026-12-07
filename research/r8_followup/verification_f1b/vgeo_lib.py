"""V-F1b / RE-GEO shared helpers (own implementation; geoAlpine code is only read as text).

Conventions taken from the code text (src/shor_ecdlp.py build_circuit, scripts/hnp_score_matrix.py parse_shots):
classical register = [pt (pt_w bits), j (t bits), k (t bits)], Qiskit bitstring MSB first, so
k = b[:t], j = b[t:2t], pt = b[2t:].  u := j value (0..M-1), v := k value.
"""
from __future__ import annotations

import json
import math
import re

import numpy as np


# ---------------------------------------------------------------- EC arithmetic over F_p, y^2 = x^3 + 7
def ec_add(A, B, p):
    if A is None:
        return B
    if B is None:
        return A
    x1, y1 = A
    x2, y2 = B
    if x1 == x2 and (y1 + y2) % p == 0:
        return None
    if A == B:
        lam = 3 * x1 * x1 * pow(2 * y1, -1, p) % p
    else:
        lam = (y2 - y1) * pow(x2 - x1, -1, p) % p
    x3 = (lam * lam - x1 - x2) % p
    return (x3, (lam * (x1 - x3) - y1) % p)


def ec_mul(k, A, p):
    R, Cur = None, A
    while k > 0:
        if k & 1:
            R = ec_add(R, Cur, p)
        Cur = ec_add(Cur, Cur, p)
        k >>= 1
    return R


def is_prime(n):
    if n < 2:
        return False
    for q in range(2, int(math.isqrt(n)) + 1):
        if n % q == 0:
            return False
    return True


def read_challenges(path):
    """Parse the _DATA table of src/challenges.py (read as text with a regex; never imported)."""
    txt = open(path).read()
    rows = re.findall(r"\(\s*(\d+),\s*(\d+),\s*(\d+),\s*(\d+),\s*(\d+),\s*(\d+),\s*(\d+),\s*(\d+)\)", txt)
    out = {}
    for r in rows:
        b, p, n, gx, gy, qx, qy, d = map(int, r)
        out[b] = {"bits": b, "p": p, "n": n, "G": (gx, gy), "Q": (qx, qy), "d": d}
    return out


def index_constants(ch, t):
    """What build_circuit computes: index_of(2^i Q) for i < t, where index_of = position in [O, G, 2G, ...]
    (or BSGS dlog).  We recompute it with our own arithmetic as the discrete log of 2^i Q base G."""
    p, n, G, Q, d = ch["p"], ch["n"], ch["G"], ch["Q"], ch["d"]
    consts = []
    Qp = Q
    for i in range(t):
        # discrete log of Qp: check against 2^i d mod n (verified by scalar multiplication)
        cand = (pow(2, i, n) * d) % n
        assert ec_mul(cand, G, p) == Qp
        consts.append(cand)
        Qp = ec_add(Qp, Qp, p)
    return consts


# ---------------------------------------------------------------- data loading
def load_counts(path):
    blob = json.load(open(path))
    counts = blob.get("counts") or {}
    meta = blob.get("meta", {})
    return blob, counts, meta


def parse_full(counts, t, pt_w=None):
    """Expand counts in file order -> arrays u (j value), v (k value), r (point value)."""
    us, vs, rs = [], [], []
    for bs, c in counts.items():
        b = bs.replace(" ", "")
        if pt_w is not None and len(b) != 2 * t + pt_w:
            continue
        k = int(b[:t], 2)
        j = int(b[t:2 * t], 2)
        r = int(b[2 * t:], 2) if len(b) > 2 * t else 0
        us += [j] * c
        vs += [k] * c
        rs += [r] * c
    return np.array(us, dtype=np.int64), np.array(vs, dtype=np.int64), np.array(rs, dtype=np.int64)


# ---------------------------------------------------------------- exact ideal laws
def exact_law_uvr(n, d, t):
    """P(u, v, r) for the two-register circuit: (1/M) sum_{j,k<M} |j>|k>|(j + d k) mod n>, measure r,
    inverse QFT_M on j and k (sign convention irrelevant for |.|^2 up to a joint sign flip)."""
    M = 1 << t
    jj, kk = np.meshgrid(np.arange(M), np.arange(M), indexing="ij")
    lab = (jj + d * kk) % n
    out = np.zeros((M, M, n))
    for r in range(n):
        A = (lab == r).astype(float)
        F = np.fft.fft2(A)
        out[:, :, r] = np.abs(F) ** 2
    out /= out.sum()
    return out


def index_map(x, n, M):
    """S2 index s = round(x n / M) mod n with numpy half-to-even rounding (code text, votes_from)."""
    return np.round(np.asarray(x) * n / M).astype(np.int64) % n


def pushforward_index(law_uv, n, M):
    s = index_map(np.arange(M), n, M)
    out = np.zeros((n, n))
    np.add.at(out, (s[:, None].repeat(M, 1), s[None, :].repeat(M, 0)), law_uv)
    return out


# ---------------------------------------------------------------- their S1 / S2 statistics (re-implemented)
def s1_tables(n, t):
    """Per-(j mod n, k mod n) per-shot contributions for every d in [0, n):
    sq[d, a, b] = min-residual^2, nll[d, a, b] = m*inv - log sum exp(-(d2-m)*inv)  (hnp_score_matrix.py text)."""
    M = 1 << t
    peaks = np.array(sorted({(s * M + n // 2) // n % M for s in range(n)}))
    half = M // 2
    sigma = max(1.0, M / (2 * n))
    inv = 1.0 / (2 * sigma * sigma)
    sq = np.zeros((n, n, n))
    nll = np.zeros((n, n, n))
    for d in range(n):
        for a in range(n):
            for b in range(n):
                v = (a + d * b) % M
                diff = (v - peaks) % M
                diff = np.where(diff <= half, diff, diff - M).astype(float)
                d2 = diff * diff
                sq[d, a, b] = np.abs(diff).min() ** 2
                m = d2.min()
                nll[d, a, b] = m * inv - math.log(np.exp(-(d2 - m) * inv).sum())
    return sq.reshape(n, n * n), nll.reshape(n, n * n)


def best_dc_z(scores, dc):
    """scores (..., n). Most negative z over the d-class (population sd, 'or 1.0')."""
    mu = scores.mean(axis=-1, keepdims=True)
    sd = scores.std(axis=-1, keepdims=True)
    sd = np.where(sd == 0, 1.0, sd)
    z = (scores - mu) / sd
    return np.min(z[..., list(dc)], axis=-1)


def s2_vote_table(n):
    """vote[a, b] for index pair (s_j=a, s_k=b): b * a^{-1} mod n, -1 if a not invertible."""
    V = -np.ones((n, n), dtype=np.int64)
    for a in range(n):
        if a and math.gcd(a, n) == 1:
            ai = pow(a, -1, n)
            for b in range(n):
                V[a, b] = (b * ai) % n
    return V


def s2_dclass_frac_from_table(T, n, d_true):
    """T (..., n, n) counts over (s_j, s_k)."""
    V = s2_vote_table(n)
    anti = (n - d_true) % n
    valid = V >= 0
    hit = (V == d_true) | (V == anti)
    tot = (T * valid).sum(axis=(-1, -2))
    h = (T * hit).sum(axis=(-1, -2))
    return np.where(tot > 0, h / np.maximum(tot, 1), 0.0)


def mutual_info_counts(T):
    T = np.asarray(T, dtype=float)
    N = T.sum(axis=(-1, -2), keepdims=True)
    P = T / N
    pa = P.sum(axis=-1, keepdims=True)
    pb = P.sum(axis=-2, keepdims=True)
    with np.errstate(divide="ignore", invalid="ignore"):
        x = np.where(P > 0, P * np.log(P / (pa * pb)), 0.0)
    return x.sum(axis=(-1, -2))


def wilson(k, n, z=1.96):
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, c - h), min(1.0, c + h))
