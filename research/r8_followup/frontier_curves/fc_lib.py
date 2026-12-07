"""fc_lib.py -- F1 / FR-C shared library (curve catalog, ideal laws, identifiability, heavy-hex subgraphs,
reversible synthesis helpers).  Own code; no downloaded code is imported.

Conventions follow research/r6_m4_redesign/SPEC.md:
  * curve y^2 = x^3 + a x + b over F_p, p >= 5 prime, 4a^3 + 27b^2 != 0 (mod p)
  * lexicographic labels: O -> 0, affine points sorted by (x, y) -> 1 .. #E-1 (here #E = r, cofactor 1)
  * pi_C(l) = label(P_l + C)  (controlled translation of SPEC section 2)
  * ideal joint law (W2 decoder.ideal_joint): P(u, v | d) = (1/r) sum_k F_Ma(k/r - u/Ma) F_Mb(k d / r - v/Mb)
"""
from __future__ import annotations

import itertools
import math
from functools import lru_cache

import numpy as np


# ============================================================================ number theory / EC
def is_prime(n: int) -> bool:
    if n < 2:
        return False
    if n % 2 == 0:
        return n == 2
    f = 3
    while f * f <= n:
        if n % f == 0:
            return False
        f += 2
    return True


def legendre(z: int, p: int) -> int:
    z %= p
    if z == 0:
        return 0
    return 1 if pow(z, (p - 1) // 2, p) == 1 else -1


def curve_points(a: int, b: int, p: int):
    """affine points sorted by (x, y)."""
    sq = {}
    for y in range(p):
        sq.setdefault(y * y % p, []).append(y)
    pts = []
    for x in range(p):
        rhs = (x * x * x + a * x + b) % p
        for y in sorted(sq.get(rhs, [])):
            pts.append((x, y))
    return sorted(pts)


def count_points(a: int, b: int, p: int) -> int:
    return 1 + sum(1 + legendre(x * x * x + a * x + b, p) for x in range(p))


def ec_add(P, Q, a, p):
    """None is the point at infinity O."""
    if P is None:
        return Q
    if Q is None:
        return P
    x1, y1 = P
    x2, y2 = Q
    if x1 == x2 and (y1 + y2) % p == 0:
        return None
    if P == Q:
        lam = (3 * x1 * x1 + a) * pow(2 * y1, -1, p) % p
    else:
        lam = (y2 - y1) * pow(x2 - x1, -1, p) % p
    x3 = (lam * lam - x1 - x2) % p
    y3 = (lam * (x1 - x3) - y1) % p
    return (x3, y3)


def ec_mul(k, P, a, p):
    R = None
    Q = P
    k = int(k)
    while k > 0:
        if k & 1:
            R = ec_add(R, Q, a, p)
        Q = ec_add(Q, Q, a, p)
        k >>= 1
    return R


def point_order(P, a, p, bound):
    Q = P
    for n in range(1, bound + 1):
        if Q is None:
            return n
        Q = ec_add(Q, P, a, p)
    return None


class Curve:
    """small prime-order curve with lexicographic labels."""

    def __init__(self, p, a, b, G=None):
        self.p, self.a, self.b = int(p), int(a), int(b)
        self.points = curve_points(self.a, self.b, self.p)     # affine, sorted
        self.n = len(self.points) + 1                          # #E
        self.label = {None: 0}
        for i, P in enumerate(self.points):
            self.label[P] = i + 1
        self.point_of = [None] + list(self.points)
        self.G = tuple(G) if G is not None else self.points[0]

    def add(self, P, Q):
        return ec_add(P, Q, self.a, self.p)

    def mul(self, k, P=None):
        return ec_mul(k, self.G if P is None else P, self.a, self.p)

    def multiples(self):
        return [self.mul(k) for k in range(self.n)]

    def perm(self, C):
        """pi_C on labels 0..n-1 (requires n = r, all points in <G>)."""
        return np.array([self.label[self.add(self.point_of[l], C)] for l in range(self.n)], dtype=np.int64)

    def dlog_table(self):
        return {self.mul(k): k for k in range(self.n)}


def enumerate_curves(primes, rset):
    """all (p, a, b) non-singular with #E in rset (cofactor 1) and, separately, curves with a subgroup of order r
    (r | #E, cofactor h > 1)."""
    exact, cof = [], []
    for p in primes:
        for a in range(p):
            for b in range(p):
                if (4 * a ** 3 + 27 * b * b) % p == 0:
                    continue
                n = count_points(a, b, p)
                if n in rset:
                    exact.append((p, a, b, n))
                for r in rset:
                    if n != r and n % r == 0:
                        cof.append((p, a, b, n, r))
    return exact, cof


# ============================================================================ ideal laws
def fejer(M, x):
    x = np.asarray(x, dtype=float)
    f = x - np.round(x)
    out = np.ones_like(f)
    nz = np.abs(f) > 1e-13
    out[nz] = (np.sin(np.pi * M * f[nz]) / (M * np.sin(np.pi * f[nz]))) ** 2
    return out


@lru_cache(maxsize=None)
def _ideal(d, ma, mb, r):
    Ma, Mb = 1 << ma, 1 << mb
    k = np.arange(r)
    fu = fejer(Ma, k[:, None] / r - np.arange(Ma)[None, :] / Ma)
    fv = fejer(Mb, ((k * d) % r)[:, None] / r - np.arange(Mb)[None, :] / Mb)
    P = fu.T @ fv / r
    P.setflags(write=False)
    return P


def ideal_joint(d, ma, mb, r):
    return _ideal(int(d) % r, int(ma), int(mb), int(r))


def ideal_models(r, ma, mb):
    return np.array([ideal_joint(d, ma, mb, r).ravel() for d in range(1, r)])


def stage_kernel(m, phi, V):
    M = 1 << m
    u = np.arange(M)
    out = np.ones((len(phi), M))
    for s in range(m):
        j = m - 1 - s
        out *= 0.5 * (1.0 + float(V[s]) * np.cos(2 * np.pi * (2 ** j) * (np.asarray(phi)[:, None] - u[None, :] / M)))
    return out


def vis_models(Va, Vb, r, ma, mb):
    k = np.arange(r)
    A = stage_kernel(ma, k / r, Va)
    out = []
    for j in range(1, r):
        Bm = stage_kernel(mb, ((k * j) % r) / r, Vb)
        out.append((A.T @ Bm / r).ravel())
    return np.array(out)


def double_center(F, Ma, Mb):
    A = np.asarray(F, float).reshape(-1, Ma, Mb)
    H = A - A.mean(2, keepdims=True) - A.mean(1, keepdims=True) + A.mean((1, 2), keepdims=True)
    return H.reshape(len(A), Ma * Mb)


def pair_metrics(P):
    """P (K, n) candidate laws.  min pairwise TVD, min Hellinger^2, min chi2-to-uniform distance
    D2 = n * sum (P_d - P_j)^2 (per-shot information scale at small signal), and the arg pairs."""
    K, n = P.shape
    best = dict(tvd=(9.0, None), hel2=(9.0, None), d2=(1e9, None))
    S = np.sqrt(P)
    for d in range(K):
        diff = P[d + 1:] - P[d]
        tv = 0.5 * np.abs(diff).sum(1)
        h2 = 1.0 - (S[d + 1:] * S[d]).sum(1)
        d2 = n * (diff ** 2).sum(1)
        for name, arr in (("tvd", tv), ("hel2", h2), ("d2", d2)):
            if len(arr) and arr.min() < best[name][0]:
                j = int(arr.argmin()) + d + 1
                best[name] = (float(arr.min()), (d + 1, j + 1))
    return best


# ============================================================================ heavy-hex subgraphs
def heavy_hex_edges(d=7):
    from qiskit.transpiler import CouplingMap
    cm = CouplingMap.from_heavy_hex(d)
    E = set()
    for a, b in cm.get_edges():
        E.add((min(a, b), max(a, b)))
    return cm.size(), sorted(E)


def connected_subsets(nv, edges, k):
    adj = [set() for _ in range(nv)]
    for a, b in edges:
        adj[a].add(b)
        adj[b].add(a)
    seen = set()
    frontier = {frozenset([v]) for v in range(nv)}
    for _ in range(k - 1):
        nxt = set()
        for S in frontier:
            nb = set().union(*(adj[v] for v in S)) - S
            for w in nb:
                T = S | {w}
                if T not in nxt:
                    nxt.add(T)
        frontier = nxt
    seen = frontier
    return seen, adj


def tree_canon(nodes, adj):
    """canonical string of an (unrooted) tree: min over roots of the AHU encoding; also returns cycle flag."""
    nodes = list(nodes)
    sub = {v: [w for w in adj[v] if w in nodes] for v in nodes}
    ne = sum(len(x) for x in sub.values()) // 2
    if ne != len(nodes) - 1:
        return "CYCLIC:" + str(sorted(len(x) for x in sub.values())), False

    def enc(v, parent):
        ch = sorted(enc(w, v) for w in sub[v] if w != parent)
        return "(" + "".join(ch) + ")"

    return min(enc(v, None) for v in nodes), True


def induced(nodes, adj):
    nodes = sorted(nodes)
    idx = {v: i for i, v in enumerate(nodes)}
    E = sorted({(min(idx[v], idx[w]), max(idx[v], idx[w])) for v in nodes for w in adj[v] if w in idx})
    return E


# ============================================================================ reversible synthesis (L-bit MCT)
def mct_table(ctrl_mask, target, nbits):
    idx = np.arange(1 << nbits)
    fire = (idx & ctrl_mask) == ctrl_mask
    return np.where(fire, idx ^ (1 << target), idx)


def circuit_perm(gates, nbits):
    v = np.arange(1 << nbits)
    for (cm, t) in gates:
        v = mct_table(cm, t, nbits)[v]
    return v


def mmd(f, nbits, n_constrained, bidirectional=True):
    """Transformation-based synthesis (Miller-Maslov-Dueck 2003) of permutation f (array over 2^nbits) where only
    rows 0..n_constrained-1 must be exact and f maps {0..n_constrained-1} onto itself (don't-cares among the rest).
    Returns MCT gates [(control_mask, target)] in TIME order such that circuit_perm(gates) agrees with f on rows
    < n_constrained (rows >= n_constrained are permuted among themselves)."""
    N = 1 << nbits
    f = np.array(f, dtype=np.int64).copy()
    finv = np.empty_like(f)
    finv[f] = np.arange(N)
    out_g, in_g = [], []

    def out_side(y, i):
        gs = []
        # set bits of i that are 0 in y: controls = ones(y)
        for k in range(nbits):
            if (i >> k) & 1 and not (y >> k) & 1:
                gs.append((y, k))
                y |= 1 << k
        for k in range(nbits):
            if not (i >> k) & 1 and (y >> k) & 1:
                gs.append((i, k))
                y &= ~(1 << k)
        return gs

    for i in range(n_constrained):
        y = int(f[i])
        if y == i:
            continue
        x = int(finv[i])
        cost_out = bin(i ^ y).count("1")
        cost_in = bin(i ^ x).count("1")
        if (not bidirectional) or cost_out <= cost_in:
            for (cm, t) in out_side(y, i):
                tab = mct_table(cm, t, nbits)
                f = tab[f]
                out_g.append((cm, t))
        else:
            for (cm, t) in out_side(x, i):
                tab = mct_table(cm, t, nbits)
                # input side: f <- f o g  (g self-inverse) ; on finv this is output side
                finv = tab[finv]
                in_g.append((cm, t))
            f = np.empty_like(finv)
            f[finv] = np.arange(N)
        finv = np.empty_like(f)
        finv[f] = np.arange(N)
    # f_final = id = g_n..g_1 f0 h_1..h_m  ->  f0 = g_1..g_n h_m..h_1 ; time order: h_1..h_m, g_n..g_1
    # (in_g recorded as output-side gates on finv: finv_final = h_m..h_1 finv0 -> f0 = f_final' ... verified below)
    gates = list(in_g) + list(reversed(out_g))
    return gates


def popcount(x):
    return bin(int(x)).count("1")
