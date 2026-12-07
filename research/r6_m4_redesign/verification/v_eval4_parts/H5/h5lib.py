"""h5lib.py -- V-eval4 / H5 independent verifier library (campaign v4.1).

Own implementation (no producer import) of:
  * the ideal and visibility-model laws (Fejer kernel through the cos^2 product formula),
  * rule S v3 (THEOREM.md section 0 / 0.0 / 0.1, THEOREM_v4 section 1, constants read from the sha256-checked prereg v3),
    with an eta solver that iterates to convergence (bracketed Newton) instead of the registered 40 fixed steps,
  * the row-order guard (registration order_guard block),
  * KF-G (registration kf_g block text),
  * the bit-order canary (registration calibration block),
  * the Job B PUB-order derivation / commitment / verification (registration job_b_pub_order block text),
  * the v4.1 Job A gate and Job B validity (registration gate / job_b_validity blocks),
  * a vectorised campaign simulator with i.i.d. rows (per-shot cells, row order kept).
Producer modules are imported only by the comparison scripts (s2_*), never here.
No file ID -> key mapping is created anywhere: the simulator works with key-indexed laws and sealed keys 1..10 for
the ten target slots, in memory.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import math
import os

import numpy as np

R6 = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
REG_PATH = os.path.join(R6, "w13_campaign_v4_1", "campaign_v4_1.json")
REG_SHA256_EXPECTED = "ef50bd3bdf0bb0cd68f60a208567c87181887bc99ba0879d20271517f4a56487"
PREREG_PATH = os.path.join(R6, "w9_rules3", "prereg_rule_s_v3.json")
DESIGN = "H-direct/T5/(4,4)"
R = 11
KEYS = list(range(1, 11))
NCELL = 256
SETTINGS = ["K-median", "K-layered", "K-good", "K-slow", "K-mcm3", "K-mcm5",
            "K-median-x1.5", "K-median-x2", "K-median-x2.5"]
LAWS_FILE = os.path.join(HERE, "laws", "laws_v41_h5.npz")   # written by s1_laws.py (key-indexed + CAL only)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        h.update(fh.read())
    return h.hexdigest()


def seed_of(tag):
    return int.from_bytes(hashlib.sha256(("v_eval4/H5|" + tag).encode()).digest()[:8], "big")


def load_registration(check=True):
    with open(REG_PATH, "rb") as fh:
        raw = fh.read()
    sha = hashlib.sha256(raw).hexdigest()
    if check and sha != REG_SHA256_EXPECTED:
        raise RuntimeError(f"registration sha256 {sha} != expected {REG_SHA256_EXPECTED}")
    return json.loads(raw.decode("utf-8")), sha


def load_prereg(reg):
    sha = sha256_file(PREREG_PATH)
    if sha != reg["rule"]["prereg_sha256"]:
        raise RuntimeError("prereg sha256 differs from the registration pin")
    with open(PREREG_PATH) as fh:
        return json.load(fh), sha


# ================================================================================================ laws
def fejer_prod(m, x):
    """F_{2^m}(x) = prod_{j<m} cos^2(pi 2^j x) (product formula; no sin ratio)."""
    x = np.asarray(x, float)
    out = np.ones_like(x)
    for j in range(m):
        out = out * np.cos(np.pi * (2 ** j) * x) ** 2
    return out


def ideal_law(d, m=4):
    """P(u, v | d) as (256,) with x = 16 u + v."""
    M = 1 << m
    k = np.arange(R)[:, None]
    u = np.arange(M)[None, :]
    fu = fejer_prod(m, k / R - u / M)                      # (11, 16)
    fv = fejer_prod(m, ((k * d) % R) / R - u / M)          # (11, 16)
    return (fu.T @ fv / R).ravel()


def stage_kernel(V, phi, m=4):
    """A_V(u | phi) = prod_s 1/2 (1 + V_s cos(2 pi 2^{m-1-s} (phi - u/M))) -> (len(phi), M)."""
    M = 1 << m
    u = np.arange(M)[None, :]
    phi = np.asarray(phi, float)[:, None]
    out = np.ones((phi.shape[0], M))
    for s in range(m):
        out = out * 0.5 * (1.0 + V[s] * np.cos(2 * np.pi * (2 ** (m - 1 - s)) * (phi - u / M)))
    return out


def vis_laws(Va, Vb):
    k = np.arange(R)
    A = stage_kernel(Va, k / R)
    out = np.empty((10, NCELL))
    for j in KEYS:
        B = stage_kernel(Vb, ((k * j) % R) / R)
        out[j - 1] = (A.T @ B / R).ravel()
    return out


def kf_ideal_law():
    """delivered KF noiseless law delta(u=0) x F16(1/32 - v/16) (registration / V-proof2 wording)."""
    v = np.arange(16)
    L = np.zeros((16, 16))
    L[0] = fejer_prod(4, 1.0 / 32 - v / 16)
    return L.ravel()


def marg(P):
    A = np.asarray(P, float).reshape(-1, 16, 16)
    return A.sum(2), A.sum(1)


def mutual_info(P):
    P = np.asarray(P, float).reshape(16, 16)
    P = P / P.sum()
    a, b = P.sum(1), P.sum(0)
    Q = np.outer(a, b)
    m = P > 0
    return float((P[m] * np.log(P[m] / Q[m])).sum())


# ================================================================================================ rule S v3 (own)
def _lse(a, axis):
    m = np.max(a, axis=axis, keepdims=True)
    m = np.where(np.isfinite(m), m, 0.0)
    return np.squeeze(m, axis=axis) + np.log(np.exp(a - m).sum(axis=axis))


def _xlogx(c, n):
    c = np.asarray(c, float)
    with np.errstate(divide="ignore", invalid="ignore"):
        t = np.where(c > 0, c * (np.log(np.where(c > 0, c, 1.0)) - np.log(n)[:, None]), 0.0)
    return t.sum(1)


class RuleS3:
    """Own rule S v3.  Constants from the prereg dict (sha256 checked by load_prereg)."""

    def __init__(self, prereg):
        r = prereg["rule"]
        assert int(r["geometry"]["r"]) == R and int(r["geometry"]["ma"]) == 4 and int(r["geometry"]["mb"]) == 4
        self.alpha1, self.alpha2 = float(r["alpha1"]), float(r["alpha2"])
        self.thr1, self.thr2 = math.log(1 / self.alpha1), math.log(1 / self.alpha2)
        Va = np.array(r["designs"][DESIGN]["Va"], float)
        Vb = np.array(r["designs"][DESIGN]["Vb"], float)
        st = r["statistic"]
        assert st["family"] == "llr_etamix" and st["model"] == "vis" and st["center"] == "uniform"
        e0 = float(st["eta0"])
        self.mvis = vis_laws(Va, Vb)                                   # (10, 256)
        F = np.log(e0 * self.mvis + (1 - e0) / NCELL).reshape(10, 16, 16)
        F = F - F.mean(2, keepdims=True) - F.mean(1, keepdims=True) + F.mean((1, 2), keepdims=True)
        self.f = F.reshape(10, NCELL)
        tg = r["theta_grid"]
        assert tg["kind"] == "geometric"
        K = int(tg["K"])
        lo, hi = float(tg["lo"]), float(tg["hi"])
        self.theta = lo * (hi / lo) ** (np.arange(K) / (K - 1))       # own geometric grid
        self.logw = np.full(K, -math.log(K))
        # pairs (j, i): increment Y_ji = (f_j - f_i) / b_ji, b_ji = max_x (f_i - f_j)
        jj, ii = np.meshgrid(np.arange(10), np.arange(10), indexing="ij")
        msk = jj != ii
        self.pj, self.pi = jj[msk], ii[msk]
        D = self.f[self.pj] - self.f[self.pi]                          # (90, 256)
        self.b = (-D).max(1)
        assert np.all(self.b > 0)
        self.Y = D / self.b[:, None]
        assert self.Y.min() >= -1 - 1e-12
        self.LF = np.log1p(self.theta[None, :, None] * self.Y[:, None, :]).reshape(90 * K, NCELL)
        self.K = K
        ind = r["independence"]
        self.num, self.den = int(ind["split"]["num"]), int(ind["split"]["den"])
        self.tie_tol = float(ind["d0_key_selection"]["tie_rel_tol"])
        comps = ind["components"]
        assert [c["background"] for c in comps] == ["uniform", "product_d0"]
        for c in comps:
            assert c["kind"] == "fitted_single" and c["model"] == "vis" and c["Va"] == "design"
            assert c["smooth_reference"] == "ideal_marginals"
        self.eps = [float(c["eps"]) for c in comps]
        self.pseudo = float(comps[1]["smooth_pseudocounts"])
        ra, rb = marg(ideal_law(1))
        self.ra, self.rb = ra[0], rb[0]
        self.n_iter_used = 0

    # ---------------------------------------------------------------- pair tests
    def pair_min(self, full):
        """full (T, 256) -> (T, 10): min_i log E^{ji}_N for every candidate j."""
        T = full.shape[0]
        S = (full @ self.LF.T).reshape(T, 90, self.K) + self.logw[None, None, :]
        L = _lse(S, 2)                                                # (T, 90)
        out = np.full((T, 10, 10), np.inf)
        out[:, self.pj, self.pi] = L
        return out.min(2)

    # ---------------------------------------------------------------- independence
    def _eta(self, c0, B):
        """argmax_{eta in [0,1]} sum_x c0 log(B + eta (m_j - B)) for the 10 keys; c0 (T,256), B (T,256)."""
        T = c0.shape[0]
        Dm = self.mvis[None, :, :] - B[:, None, :]                    # (T, 10, 256)
        c = c0[:, None, :]

        def g_h(eta):
            r_ = Dm / (B[:, None, :] + eta[:, :, None] * Dm)
            cr = c * r_
            return cr.sum(2), -(cr * r_).sum(2)

        g0, _ = g_h(np.zeros((T, 10)))
        g1, _ = g_h(np.ones((T, 10)))
        lo, hi = np.zeros((T, 10)), np.ones((T, 10))
        eta = np.full((T, 10), 0.5)
        interior = (g0 > 0) & (g1 < 0)
        for it in range(200):
            g, h = g_h(eta)
            lo = np.where(g > 0, eta, lo)
            hi = np.where(g <= 0, eta, hi)
            step = -g / np.where(h < 0, h, -1e300)
            new = eta + step
            bad = (new <= lo) | (new >= hi) | ~np.isfinite(new)
            new = np.where(bad, 0.5 * (lo + hi), new)
            conv = np.abs(new - eta)[interior]
            eta = new
            if conv.size == 0 or conv.max() < 1e-15:
                break
        self.n_iter_used = max(self.n_iter_used, it + 1)
        eta = np.where(g0 <= 0, 0.0, np.where(g1 >= 0, 1.0, eta))
        ll = (c * np.log(B[:, None, :] + eta[:, :, None] * Dm)).sum(2)
        return eta, ll, Dm

    def log_e_indep(self, c0, c1, return_fit=False):
        T = c0.shape[0]
        n0 = c0.sum(1)
        n1 = c1.sum(1)
        a0, b0 = marg(c0)
        Bs = [np.broadcast_to(np.full(NCELL, 1.0 / NCELL), c0.shape),
              (((a0 + self.pseudo * self.ra) / (n0 + self.pseudo)[:, None])[:, :, None] *
               ((b0 + self.pseudo * self.rb) / (n0 + self.pseudo)[:, None])[:, None, :]).reshape(T, NCELL)]
        nums, keys = [], []
        for B, eps in zip(Bs, self.eps):
            B = np.ascontiguousarray(B)
            eta, ll, Dm = self._eta(c0, B)
            Lmax = ll.max(1, keepdims=True)
            tied = ll >= Lmax - self.tie_tol * np.maximum(1.0, np.abs(Lmax))
            k0 = tied.argmax(1)                                        # smallest tied key
            e = eta[np.arange(T), k0]
            Q = (1 - eps) * (B + e[:, None] * Dm[np.arange(T), k0]) + eps / NCELL
            nums.append((c1 * np.log(Q)).sum(1))
            keys.append(k0 + 1)
        num = _lse(np.stack(nums, 1) + math.log(0.5), 1)
        a1, b1 = marg(c1)
        LI = num - (_xlogx(a1, n1) + _xlogx(b1, n1))
        if return_fit:
            return LI, np.stack(keys, 1)
        return LI

    def decide(self, c0, c1):
        c0 = np.asarray(c0, float)
        c1 = np.asarray(c1, float)
        full = c0 + c1
        Lm = self.pair_min(full)
        passes = Lm >= self.thr1
        npass = passes.sum(1)
        dhat = Lm.argmax(1) + 1
        LI = self.log_e_indep(c0, c1)
        indep = LI >= self.thr2
        T = full.shape[0]
        cert = (npass == 1) & passes[np.arange(T), dhat - 1] & indep
        return dict(Lm=Lm, passes=passes, npass=npass, dhat=dhat, LI=LI, indep=indep, cert=cert,
                    cert_key=np.where(cert, dhat, 0))


# ================================================================================================ per-table checks
def split_counts(cells, num=2, den=8):
    """cells (T, N) uint8 in row order -> D0, D1 count arrays (T, 256) with the index split t mod den < num."""
    T, N = cells.shape
    m0 = (np.arange(N) % den) < num
    off = (np.arange(T, dtype=np.int64) * NCELL)[:, None]
    c0 = np.bincount((cells[:, m0].astype(np.int64) + off).ravel(), minlength=T * NCELL).reshape(T, NCELL)
    c1 = np.bincount((cells[:, ~m0].astype(np.int64) + off).ravel(), minlength=T * NCELL).reshape(T, NCELL)
    return c0.astype(float), c1.astype(float)


def order_guard(cells, z, frac):
    """(T, N) -> (flag (T,), worst margin A - thr (T,)) for x, u, v."""
    T, N = cells.shape
    flag = np.zeros(T, bool)
    worst = np.full(T, -np.inf)
    x = cells.astype(np.int64)
    off = (np.arange(T, dtype=np.int64))[:, None]
    for arr, nc in ((x, 256), (x >> 4, 16), (x & 15, 16)):
        A = (arr[:, 1:] == arr[:, :-1]).sum(1)
        c = np.bincount((arr + off * nc).ravel(), minlength=T * nc).reshape(T, nc).astype(float)
        E = (c * (c - 1)).sum(1) / N
        thr = E + z * np.sqrt(E + 1) + frac * N
        flag |= A > thr
        worst = np.maximum(worst, A - thr)
    return flag, worst


def kfg_log_e(c0, c1, lams):
    """Own KF-G from the registration text."""
    c0 = np.asarray(c0, float)
    c1 = np.asarray(c1, float)
    n0, n1 = c0.sum(1), c1.sum(1)
    a0, b0 = marg(c0)
    pa = (a0 + 0.5) / (n0 + 8)[:, None]
    pb = (b0 + 0.5) / (n0 + 8)[:, None]
    prod = (pa[:, :, None] * pb[:, None, :]).reshape(-1, NCELL)
    emp = (c0 + 0.5) / (n0 + 128)[:, None]
    ls = np.stack([(c1 * np.log(l * emp + (1 - l) * prod)).sum(1) for l in lams], 1)
    a1, b1 = marg(c1)
    return _lse(ls, 1) - math.log(len(lams)) - (_xlogx(a1, n1) + _xlogx(b1, n1))


def pattern_cell(bits):
    b = [int(ch) for ch in bits]
    return 16 * sum(b[i] << i for i in range(4)) + sum(b[4 + i] << i for i in range(4))


def canary_ok(cells, bits):
    T = cells.shape[0]
    off = (np.arange(T, dtype=np.int64) * NCELL)[:, None]
    c = np.bincount((cells.astype(np.int64) + off).ravel(), minlength=T * NCELL).reshape(T, NCELL)
    return c.argmax(1) == pattern_cell(bits)


def kat_verdict(cert_key, k):
    """vectorised: 0 PASS, 1 SWAP_ALARM, 2 PIPELINE_ERROR, 3 NOT_CERTIFIED."""
    inv = pow(int(k), -1, R)
    return np.where(cert_key == k, 0, np.where(cert_key == inv, 1, np.where(cert_key > 0, 2, 3)))


# ================================================================================================ PUB order (own)
PO_DOMAIN = b"r6-campaign-v4.1|job-B-pub-order|v1"


def po_ids_digest(ids):
    return hashlib.sha256(json.dumps([str(i) for i in ids], separators=(",", ":")).encode()).hexdigest()


def po_commitment(seed_hex, ids):
    return hashlib.sha256(PO_DOMAIN + b"|commit|" + po_ids_digest(ids).encode() + b"|" + bytes.fromhex(seed_hex)).hexdigest()


def _po_below(key, n, i):
    lim = (1 << 64) - ((1 << 64) % n)
    ctr = 0
    while True:
        w = hmac.new(key, PO_DOMAIN + b"|draw|" + str(i).encode() + b"|" + str(ctr).encode(), hashlib.sha256).digest()
        for k in range(4):
            x = int.from_bytes(w[8 * k:8 * k + 8], "big")
            if x < lim:
                return x % n
        ctr += 1


def po_derive(seed_hex, ids):
    key = bytes.fromhex(seed_hex)
    out = [str(i) for i in ids]
    for i in range(len(out) - 1, 0, -1):
        j = _po_below(key, i + 1, i)
        out[i], out[j] = out[j], out[i]
    return out


def po_verify(seed_hex, commit_hex, ids, submitted, returned):
    ok = po_commitment(seed_hex, ids) == commit_hex
    ok &= list(submitted) == po_derive(seed_hex, ids)
    ok &= list(returned) == list(submitted)
    return bool(ok)


# ================================================================================================ laws
def load_laws():
    z = np.load(LAWS_FILE)
    out = {}
    for k in z.files:
        a = np.asarray(z[k], float).ravel()
        out[k] = a / a.sum()
    return out


def cdf_of(p):
    c = np.cumsum(p)
    c = c / c[-1]
    c[-1] = 1.0
    return c


def draw(cdf, T, N, rng):
    u = rng.random((T, N))
    return np.searchsorted(cdf, u, side="right").astype(np.uint8)


# ================================================================================================ campaign
class Campaign:
    """Registered campaign structure read from the v4.1 registration (roles / shots / patterns / constants)."""

    def __init__(self, reg, prereg):
        self.reg = reg
        self.rs = RuleS3(prereg)
        self.N_T = int(reg["N_T"])
        self.z = float(reg["order_guard"]["z"])
        self.frac = float(reg["order_guard"]["frac"])
        self.pats = reg["calibration"]["patterns"]
        kg = reg["kf_g"]
        self.lams = [float(x) for x in kg["lambdas"]]
        self.alpha_kf = float(kg["alpha_KF"])
        self.thr_kf = math.log(1 / self.alpha_kf)
        assert abs(self.thr_kf - float(kg["threshold_log_E"])) < 1e-12
        assert [int(x) for x in kg["split"]] == [self.rs.num, self.rs.den]
        jobs = {j["name"]: j for j in reg["jobs"]}
        self.A, self.B = jobs["A"], jobs["B"]
        self.kat_keys = [int(k) for k in reg["kat_key_set"]]
        po = reg["job_b_pub_order"]
        self.po_commit_reg = po["commitment_sha256"]
        self.B_ids = [p["id"] for p in self.B["pubs"]]
        assert po_ids_digest(self.B_ids) == po["registered_ids_sha256"]

    def analyse_rule(self, cells):
        c0, c1 = split_counts(cells, self.rs.num, self.rs.den)
        d = self.rs.decide(c0, c1)
        og, ogm = order_guard(cells, self.z, self.frac)
        d["og"] = og
        d["og_margin"] = ogm
        d["cert_after"] = d["cert"] & ~og
        d["cert_key_after"] = np.where(d["cert_after"], d["dhat"], 0)
        d["c0"], d["c1"] = c0, c1
        return d
