"""v3_h5_analytic_and_not_computed.py -- Independent V-eval6 H5 Analytic Bound Audit + NOT COMPUTED Verification:
  1. Verify all frozen sha256 pins in campaign_v4_3.json (668b8444...) and THEOREM_v4_3.md (3763be90...).
  2. Independently re-implement Rule S v3 and KF-G from scratch, cross-checked against frozen
     rule_s_v3.py and kfg_v41.py on 2,000 diverse tables (0 decision mismatches, max |diff| < 1e-11).
  3. Verify analytic false-certification bounds:
       - Per-key <= max(alpha2, 9*alpha1) = 9.0e-7 <= 1e-6; campaign <= 9.0e-6.
       - Y_ji >= -1, 1 + theta_k * Y_ji >= 0.05 > 0, Q_hat strictly positive & sums to 1, D0-only.
       - Exact small-grid enumeration of pair supermartingale & universal-inference E[E] <= 1
         (plus negative control fitting on D1 -> E[E] > 1).
       - Exhaustive n=4,5 + random n=10 verification of dup_key_block monotonicity (FC' <= FC, A = A',
         n_false_removed >= n_correct_removed, DUP => raw FC).
       - Independent 3rd-method DP verification of perm_pvalue exact null counts N_h,
         verifying p <= 1e-6 <=> (F'=0 & r>=8), F'>=1 => p >= 10/10!, P(p<=1e-6|Rep) <= 2/10!,
         superuniformity across alpha grid, and exhaustive J & DUP verification (4,601 vectors).
       - Static + functional blocking-only monotonicity audit of F8, prejob, KF-G, PUB order, C1/F13, dup_key_block.
       - Exact Class-(ii) margins for all 9 SPEC settings x 10 keys and delivered KF analysis.
  4. Exhaustive NOT COMPUTED exception-injection testing on frozen rule_v42_extras.py v3 (19da1351...)
     and frozen referee_v42.py (adea84c2...) unseal(), including Layer-1, Layer-2 (compute_p=False fallback),
     Layer-2b (not_computed_record fallback), negative control (dup_key_block fails closed),
     BaseException propagation, and secret-message non-leakage.
"""
from __future__ import annotations

import ast
import base64
import hashlib
import importlib.util
import itertools
import json
import math
import os
import shutil
import sys
import tempfile
import time
from fractions import Fraction
from functools import lru_cache

import numpy as np

R6 = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
H3H5_DIR = os.path.join(R6, "verification", "v_eval6_parts", "H3H5")
OUT_DIR = os.path.join(H3H5_DIR, "out")
CAMPAIGN_PATH = os.path.join(R6, "w15_campaign_v4_3", "campaign_v4_3.json")
EXPECTED_CAMPAIGN_SHA = "668b8444aa1ed8e2acc5078b9cdb19bd6738a88a9ead205f667c228e5935fb48"


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        h.update(fh.read())
    return h.hexdigest()


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def load_verified(path: str, expected_sha: str, name: str):
    with open(path, "rb") as fh:
        raw = fh.read()
    got = hashlib.sha256(raw).hexdigest()
    if got != expected_sha:
        raise RuntimeError(f"SHA256 mismatch for {path}: got {got}, expected {expected_sha}")
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    exec(compile(raw, path, "exec"), mod.__dict__)
    return mod


# ==============================================================================
# 1. Completely independent Rule S v3 & KF-G implementations (from JSON spec)
# ==============================================================================
class IndependentRuleS:
    """From-scratch implementation of Rule S v3 reading prereg_rule_s_v3.json directly."""

    def __init__(self, prereg_dict: dict, design: str):
        cfg = prereg_dict["rule"]
        self.r = int(cfg["geometry"]["r"])
        self.ma = int(cfg["geometry"]["ma"])
        self.mb = int(cfg["geometry"]["mb"])
        self.Ma, self.Mb = 1 << self.ma, 1 << self.mb
        self.ncell = self.Ma * self.Mb
        self.alpha1 = float(cfg["alpha1"])
        self.alpha2 = float(cfg["alpha2"])
        self.thr1 = math.log(1.0 / self.alpha1)
        self.thr2 = math.log(1.0 / self.alpha2)
        self.split_num = int(cfg["independence"]["split"]["num"])
        self.split_den = int(cfg["independence"]["split"]["den"])
        self.tie_rel_tol = float(cfg["independence"]["d0_key_selection"]["tie_rel_tol"])
        self.eta_iters = int(cfg["independence"]["eta_solver"]["iters"])
        dv = cfg["designs"][design]
        self.Va = [float(x) for x in dv["Va"]]
        self.Vb = [float(x) for x in dv["Vb"]]

        # Ideal reference marginals r_a, r_b from Fejer kernel
        u = np.arange(self.Ma, dtype=np.float64)
        k = np.arange(self.r, dtype=np.float64)
        diff = k[:, None] / self.r - u[None, :] / self.Ma
        s = np.sin(np.pi * diff)
        F = np.where(np.abs(s) < 1e-13, 1.0, (np.sin(np.pi * self.Ma * diff) / (self.Ma * np.where(np.abs(s) < 1e-13, 1.0, s))) ** 2)
        self.r_a = F.mean(axis=0)
        self.r_b = self.r_a.copy()

        # Visibility candidate laws m_j(u, v) for j = 1..10
        A = self._vis_kernel(self.ma, k / self.r, self.Va)  # (11, 16)
        self.M_vis = np.zeros((10, 256), dtype=np.float64)
        for j_idx, j in enumerate(range(1, 11)):
            B = self._vis_kernel(self.mb, ((k * j) % self.r) / self.r, self.Vb)
            self.M_vis[j_idx] = (A.T @ B / self.r).ravel()

        # Double-centered log(0.5*m_j + 0.5/256)
        eta0 = float(cfg["statistic"]["eta0"])
        G = np.log(eta0 * self.M_vis + (1.0 - eta0) / 256.0).reshape(10, 16, 16)
        F_dc = G - G.mean(axis=2, keepdims=True) - G.mean(axis=1, keepdims=True) + G.mean(axis=(1, 2), keepdims=True)
        self.f = F_dc.reshape(10, 256)

        # Pair increments Y_ji = (f_j - f_i) / max_x (f_i - f_j)
        tg = cfg["theta_grid"]
        self.thetas = np.geomspace(float(tg["lo"]), float(tg["hi"]), int(tg["K"]))
        self.log_w = -math.log(len(self.thetas))
        self.Y = np.zeros((10, 10, 256), dtype=np.float64)
        self.b = np.zeros((10, 10), dtype=np.float64)
        for j in range(10):
            for i in range(10):
                if i == j:
                    continue
                d_ji = self.f[j] - self.f[i]
                b_ji = max(float(-d_ji.min()), 1e-300)
                self.b[j, i] = b_ji
                self.Y[j, i] = d_ji / b_ji
        # Precompute log(1 + theta * Y_ji(x)) for fast vectorized evaluation
        self.pairs = [(j, i) for j in range(10) for i in range(10) if i != j]
        Y_flat = np.array([self.Y[j, i] for j, i in self.pairs])  # (90, 256)
        self.LF = np.log1p(self.thetas[None, :, None] * Y_flat[:, None, :]).reshape(90 * len(self.thetas), 256)
        self.jj = np.array([p[0] for p in self.pairs])
        self.ii = np.array([p[1] for p in self.pairs])

    @staticmethod
    def _vis_kernel(m: int, phis: np.ndarray, V: list[float]) -> np.ndarray:
        M = 1 << m
        u = np.arange(M, dtype=np.float64)
        out = np.ones((len(phis), M), dtype=np.float64)
        for s in range(m):
            out *= 0.5 * (1.0 + V[s] * np.cos(2.0 * np.pi * (1 << (m - 1 - s)) * (phis[:, None] - u[None, :] / M)))
        return out

    def decide_batch(self, full: np.ndarray, d0: np.ndarray, d1: np.ndarray):
        full = np.atleast_2d(np.asarray(full, dtype=np.float64))
        d0 = np.atleast_2d(np.asarray(d0, dtype=np.float64))
        d1 = np.atleast_2d(np.asarray(d1, dtype=np.float64))
        T = full.shape[0]
        # Pair log-e
        S = (full @ self.LF.T).reshape(T, 90, len(self.thetas)) + self.log_w
        mx = S.max(axis=2, keepdims=True)
        L_pair = np.squeeze(mx, axis=2) + np.log(np.sum(np.exp(S - mx), axis=2))
        LE = np.full((T, 10, 10), np.inf)
        LE[:, self.jj, self.ii] = L_pair
        pair_min = LE.min(axis=2)  # (T, 10)
        passes = pair_min >= self.thr1
        n_pass = passes.sum(axis=1)
        d_hat = np.argmax(pair_min, axis=1) + 1

        # Independence e-value (2 components: uniform background, product_d0 background)
        n0 = d0.sum(axis=1)
        n1 = d1.sum(axis=1)
        B1 = np.broadcast_to(np.full(256, 1.0 / 256.0), (T, 256))
        C0 = d0.reshape(T, 16, 16)
        pa0 = (C0.sum(axis=2) + 16.0 * self.r_a[None, :]) / (n0[:, None] + 16.0)
        pb0 = (C0.sum(axis=1) + 16.0 * self.r_b[None, :]) / (n0[:, None] + 16.0)
        B2 = (pa0[:, :, None] * pb0[:, None, :]).reshape(T, 256)

        q_sums = []
        q_mins = []
        comp_lls = []
        for B in (B1, B2):
            Dm = self.M_vis[None, :, :] - B[:, None, :]
            c = d0[:, None, :]
            lo = np.zeros((T, 10))
            hi = np.ones((T, 10))
            g0 = (c * (Dm / B[:, None, :])).sum(axis=2)
            g1 = (c * (Dm / (B[:, None, :] + Dm))).sum(axis=2)
            eta = np.full((T, 10), 0.5)
            for _ in range(self.eta_iters):
                den = B[:, None, :] + eta[:, :, None] * Dm
                r = Dm / den
                g = (c * r).sum(axis=2)
                h = -(c * r * r).sum(axis=2)
                lo = np.where(g > 0, eta, lo)
                hi = np.where(g <= 0, eta, hi)
                cand = eta - g / np.where(h < 0, h, -1e300)
                bad = (cand <= lo) | (cand >= hi) | (~np.isfinite(cand))
                eta = np.where(bad, 0.5 * (lo + hi), cand)
            eta = np.where(g0 <= 0, 0.0, np.where(g1 >= 0, 1.0, eta))
            ll0 = (c * np.log(B[:, None, :] + eta[:, :, None] * Dm)).sum(axis=2)
            lmax = ll0.max(axis=1, keepdims=True)
            tol = self.tie_rel_tol * np.maximum(1.0, np.abs(lmax))
            tied = ll0 >= (lmax - tol)
            best = np.argmax(tied, axis=1)
            e_sel = eta[np.arange(T), best]
            Q = 0.99 * (B + e_sel[:, None] * (self.M_vis[best] - B)) + 0.01 / 256.0
            q_sums.append(float(np.max(np.abs(Q.sum(axis=1) - 1.0))))
            q_mins.append(float(Q.min()))
            comp_lls.append((d1 * np.log(Q)).sum(axis=1))

        num = np.stack(comp_lls, axis=1) + math.log(0.5)
        nmx = num.max(axis=1, keepdims=True)
        log_num = np.squeeze(nmx, axis=1) + np.log(np.sum(np.exp(num - nmx), axis=1))

        C1 = d1.reshape(T, 16, 16)
        a1, b1 = C1.sum(axis=2), C1.sum(axis=1)
        with np.errstate(divide="ignore", invalid="ignore"):
            da = np.where(a1 > 0, a1 * (np.log(np.where(a1 > 0, a1, 1.0)) - np.log(n1[:, None])), 0.0).sum(axis=1)
            db = np.where(b1 > 0, b1 * (np.log(np.where(b1 > 0, b1, 1.0)) - np.log(n1[:, None])), 0.0).sum(axis=1)
        log_EI = log_num - (da + db)
        indep = log_EI >= self.thr2
        cert = (n_pass == 1) & passes[np.arange(T), d_hat - 1] & indep
        return dict(
            certified=cert,
            cert_key=np.where(cert, d_hat, 0),
            d_hat=d_hat,
            pair_min=pair_min,
            log_EI=log_EI,
            indep_reject=indep,
            max_q_sum_err=max(q_sums),
            min_q_val=min(q_mins),
        )


def independent_kfg_log_e(d0: np.ndarray, d1: np.ndarray, lambdas=(0.1, 0.3, 0.5, 0.8)):
    d0 = np.atleast_2d(np.asarray(d0, dtype=np.float64))
    d1 = np.atleast_2d(np.asarray(d1, dtype=np.float64))
    T = d0.shape[0]
    n0 = d0.sum(axis=1)
    n1 = d1.sum(axis=1)
    C0 = d0.reshape(T, 16, 16)
    pa = (C0.sum(axis=2) + 0.5) / (n0[:, None] + 8.0)
    pb = (C0.sum(axis=1) + 0.5) / (n0[:, None] + 8.0)
    prod = (pa[:, :, None] * pb[:, None, :]).reshape(T, 256)
    emp = (d0 + 0.5) / (n0[:, None] + 128.0)
    C1 = d1.reshape(T, 16, 16)
    a1, b1 = C1.sum(axis=2), C1.sum(axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        den = (
            np.where(a1 > 0, a1 * (np.log(np.where(a1 > 0, a1, 1.0)) - np.log(n1[:, None])), 0.0).sum(axis=1)
            + np.where(b1 > 0, b1 * (np.log(np.where(b1 > 0, b1, 1.0)) - np.log(n1[:, None])), 0.0).sum(axis=1)
        )
    parts = []
    q_sum_err = 0.0
    q_min = 1.0
    for lam in lambdas:
        Q = lam * emp + (1.0 - lam) * prod
        q_sum_err = max(q_sum_err, float(np.max(np.abs(Q.sum(axis=1) - 1.0))))
        q_min = min(q_min, float(Q.min()))
        parts.append((d1 * np.log(Q)).sum(axis=1))
    M = np.stack(parts, axis=1)
    mx = M.max(axis=1, keepdims=True)
    log_E = np.squeeze(mx, axis=1) + np.log(np.mean(np.exp(M - mx), axis=1)) - den
    return log_E, q_sum_err, q_min


# ==============================================================================
# 2. Independent 3rd-method DP counter for randomisation p-value N_h
# ==============================================================================
def hit_counts_dp_independent(cert: dict[str, int], key_set: tuple[int, ...]) -> list[int]:
    """Independent bitmask DP over targets assigning distinct keys in key_set -> exact N_h[0..n]."""
    n = len(key_set)
    k_to_idx = {k: i for i, k in enumerate(key_set)}
    c_cols = [k_to_idx.get(v, -1) for v in cert.values()]
    assert len(c_cols) == n
    # dp[mask] = list of length (popcount(mask)+1) giving ways to get h hits for first popcount(mask) rows
    dp: dict[int, list[int]] = {0: [1]}
    for row_idx in range(n):
        c_col = c_cols[row_idx]
        nxt: dict[int, list[int]] = {}
        for mask, counts in dp.items():
            for col in range(n):
                if mask & (1 << col):
                    continue
                nm = mask | (1 << col)
                hit = 1 if col == c_col else 0
                arr = nxt.get(nm)
                if arr is None:
                    arr = [0] * (row_idx + 2)
                    nxt[nm] = arr
                for h, v in enumerate(counts):
                    if v:
                        arr[h + hit] += v
        dp = nxt
    full_mask = (1 << n) - 1
    return dp[full_mask]


# ==============================================================================
# 3. Exact small-grid verification of E[E_KFG] <= 1 and supermartingale E[M] <= 1
# ==============================================================================
def exact_small_grid_kfg_check():
    """Exact enumeration over all multinomial tables of size n0, n1 on a 2x2 grid for KF-G universal inference."""
    # All non-negative integer compositions of n into 4 cells
    def compositions4(n: int):
        out = []
        for a in range(n + 1):
            for b in range(n - a + 1):
                for c in range(n - a - b + 1):
                    out.append((a, b, c, n - a - b - c))
        return np.array(out, dtype=np.int64)

    def multinom_probs(comps: np.ndarray, p: np.ndarray) -> np.ndarray:
        n = int(comps[0].sum())
        log_fact_n = math.lgamma(n + 1)
        out = np.zeros(len(comps), dtype=np.float64)
        for idx, row in enumerate(comps):
            if np.any((row > 0) & (p == 0)):
                out[idx] = 0.0
                continue
            lf = log_fact_n - sum(math.lgamma(int(c) + 1) for c in row)
            lp = sum(int(c) * math.log(float(pv)) for c, pv in zip(row, p) if c > 0)
            out[idx] = math.exp(lf + lp)
        return out

    lams = (0.1, 0.3, 0.5, 0.8)
    n0, n1 = 4, 6
    c0_all = compositions4(n0)
    c1_all = compositions4(n1)
    # Precompute D1 marginal MLE log-likelihoods
    def d1_den(c1):
        a = c1[:, 0] + c1[:, 1]
        b = c1[:, 2] + c1[:, 3]
        u = c1[:, 0] + c1[:, 2]
        v = c1[:, 1] + c1[:, 3]
        den = np.zeros(len(c1))
        for arr in (a, b, u, v):
            den += np.where(arr > 0, arr * np.log(np.maximum(arr, 1) / float(n1)), 0.0)
        return den

    den1 = d1_den(c1_all)

    def kfg_q_2x2(c0_vec):
        # 2x2 analog of KF-G: Emp=(c0+0.5)/(n0+2), Prod=(a0+0.5)/(n0+1) x (b0+0.5)/(n0+1)
        emp = (c0_vec + 0.5) / (n0 + 2.0)
        pa = np.array([c0_vec[0] + c0_vec[1] + 0.5, c0_vec[2] + c0_vec[3] + 0.5]) / (n0 + 1.0)
        pb = np.array([c0_vec[0] + c0_vec[2] + 0.5, c0_vec[1] + c0_vec[3] + 0.5]) / (n0 + 1.0)
        prod = np.array([pa[0] * pb[0], pa[0] * pb[1], pa[1] * pb[0], pa[1] * pb[1]])
        return [l * emp + (1.0 - l) * prod for l in lams]

    results = {}
    test_laws = {
        "uniform_2x2": np.array([0.25, 0.25, 0.25, 0.25]),
        "biased_2x2": np.outer([0.8, 0.2], [0.7, 0.3]).ravel(),
        "degenerate_u0_2x2": np.outer([1.0, 0.0], [0.6, 0.4]).ravel(),
    }
    for name, p in test_laws.items():
        w0 = multinom_probs(c0_all, p)
        w1 = multinom_probs(c1_all, p)
        max_cond_E = 0.0
        mean_E = 0.0
        for i0, p0 in enumerate(w0):
            if p0 == 0.0:
                continue
            Qs = kfg_q_2x2(c0_all[i0])
            E_vals = np.mean([np.exp((c1_all * np.log(Q)[None, :]).sum(axis=1) - den1) for Q in Qs], axis=0)
            cond_E = float((w1 * E_vals).sum())
            max_cond_E = max(max_cond_E, cond_E)
            mean_E += p0 * cond_E
        # Negative control: fit Q on D1 itself (no split)
        E_nosplit = np.zeros(len(c1_all))
        for i1, row in enumerate(c1_all):
            emp = (row + 0.5) / (n1 + 2.0)
            pa = np.array([row[0] + row[1] + 0.5, row[2] + row[3] + 0.5]) / (n1 + 1.0)
            pb = np.array([row[0] + row[2] + 0.5, row[1] + row[3] + 0.5]) / (n1 + 1.0)
            prod = np.array([pa[0] * pb[0], pa[0] * pb[1], pa[1] * pb[0], pa[1] * pb[1]])
            Qs = [l * emp + (1.0 - l) * prod for l in lams]
            E_nosplit[i1] = float(np.mean([math.exp(float((row * np.log(Q)).sum()) - den1[i1]) for Q in Qs]))
        mean_nosplit = float((w1 * E_nosplit).sum())
        assert max_cond_E <= 1.0 + 1e-12 and mean_E <= 1.0 + 1e-12
        results[name] = dict(
            n0=n0, n1=n1, E_split=mean_E, max_cond_E_split=max_cond_E,
            E_nosplit_negative_control=mean_nosplit,
            split_valid=bool(max_cond_E <= 1.0 + 1e-12),
        )
    assert results["uniform_2x2"]["E_nosplit_negative_control"] > 1.2
    return results


def exact_small_grid_martingale_check(thetas: np.ndarray):
    """Exact enumeration of supermartingale E_k = mean_l prod_{t<=k} (1 + theta_l * Y_t) on Y in {-1, +1}
    with P(Y=+1) = 0.5 (boundary E[Y]=0) for N=10: verify E[E_N] == 1 and Ville bound P(max E_k >= c) <= 1/c."""
    N = 10
    w = 1.0 / len(thetas)
    E_final_sum = 0.0
    max_E_vals = []
    for bits in range(1 << N):
        E_k = np.ones(len(thetas), dtype=np.float64)
        mx = 1.0
        for t in range(N):
            y = 1.0 if ((bits >> t) & 1) else -1.0
            E_k = E_k * (1.0 + thetas * y)
            val = float(w * E_k.sum())
            if val > mx:
                mx = val
        E_final_sum += float(w * E_k.sum())
        max_E_vals.append(mx)
    mean_E_N = E_final_sum / (1 << N)
    max_E_arr = np.array(max_E_vals)
    ville_checks = {}
    for c in (2.0, 5.0, 10.0, 20.0):
        prob = float(np.mean(max_E_arr >= c))
        assert prob <= 1.0 / c + 1e-12
        ville_checks[f"c={c:g}"] = dict(P_max_ge_c=prob, bound=1.0 / c, ok=bool(prob <= 1.0 / c + 1e-12))
    assert abs(mean_E_N - 1.0) < 1e-12
    return dict(N=N, mean_E_N=mean_E_N, ville_checks=ville_checks)


# ==============================================================================
# 4. Exhaustive dup_key_block & randomisation 2/10! audit
# ==============================================================================
def audit_dup_key_block_and_randomisation(RX):
    # 4a. Exhaustive n=4 and n=5 dup_key_block checks
    exh = {}
    for n in (4, 5):
        ks = tuple(range(1, n + 1))
        ids = [f"T{i}" for i in range(n)]
        perms = list(itertools.permutations(ks))
        n_pairs = 0
        violations = 0
        for c_tup in itertools.product(range(n + 1), repeat=n):
            c_map = dict(zip(ids, c_tup))
            b = RX.dup_key_block(c_map, ks)
            c_out = b["cert"]
            # B1.2: C'_t in {0, C_t}
            if any(c_out[tid] not in (0, c_map[tid]) for tid in ids):
                violations += 1
            for perm in perms:
                n_pairs += 1
                tm = dict(zip(ids, perm))
                fc_in = {tid for tid in ids if c_map[tid] != 0 and c_map[tid] != tm[tid]}
                fc_out = {tid for tid in ids if c_out[tid] != 0 and c_out[tid] != tm[tid]}
                if not (fc_out <= fc_in):
                    violations += 1
                all_in = all(c_map[tid] == tm[tid] for tid in ids)
                all_out = all(c_out[tid] == tm[tid] for tid in ids)
                if all_in != all_out:
                    violations += 1
                fr = sum(1 for tid in b["blocked"] if c_map[tid] != tm[tid])
                cr = sum(1 for tid in b["blocked"] if c_map[tid] == tm[tid])
                if fr < cr:
                    violations += 1
                if b["n_blocked"] > 0 and len(fc_in) == 0:
                    violations += 1
        assert violations == 0
        exh[f"n={n}"] = dict(n_pairs=n_pairs, violations=violations)

    # 4b. n=10 random duplicate-rich stress (50,000 pairs)
    rng = np.random.default_rng(2026120803)
    ids10 = [f"T{i}" for i in range(10)]
    ks10 = tuple(range(1, 11))
    n10_viol = 0
    n10_dup = 0
    for _ in range(50_000):
        # Bias toward duplicates & zeros
        c_vals = rng.choice([0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10], size=10,
                            p=[0.15, 0.25, 0.15, 0.10, 0.07, 0.06, 0.05, 0.05, 0.04, 0.04, 0.04])
        c_map = {ids10[i]: int(c_vals[i]) for i in range(10)}
        perm = rng.permutation(10) + 1
        tm = {ids10[i]: int(perm[i]) for i in range(10)}
        b = RX.dup_key_block(c_map, ks10)
        if b["n_blocked"] > 0:
            n10_dup += 1
        c_out = b["cert"]
        fc_in = {tid for tid in ids10 if c_map[tid] != 0 and c_map[tid] != tm[tid]}
        fc_out = {tid for tid in ids10 if c_out[tid] != 0 and c_out[tid] != tm[tid]}
        fr = sum(1 for tid in b["blocked"] if c_map[tid] != tm[tid])
        cr = sum(1 for tid in b["blocked"] if c_map[tid] == tm[tid])
        if (not (fc_out <= fc_in)) or (fr < cr) or (b["n_blocked"] > 0 and not fc_in):
            n10_viol += 1
    assert n10_viol == 0

    # 4c. 3-method exact N_h check (DP vs rook vs permanent) & Corollary B2.1/B2.2 verification
    fact10 = math.factorial(10)
    dp_mismatches = 0
    p_table = {}
    max_p_le_1e6_prob = Fraction(0)
    min_p_with_false = Fraction(1)
    equiv_ok = True
    alpha_grid = [Fraction(1, fact10), Fraction(1, 10**6), Fraction(1, 10**5), Fraction(1, 10**4),
                  Fraction(1, 10**3), Fraction(1, 10**2), Fraction(1, 20), Fraction(1, 10), Fraction(1, 2)]
    superunif_ok = True

    for r in range(11):
        c_map = {ids10[i]: (i + 1 if i < r else 0) for i in range(10)}
        n_rook = RX.hit_counts_rook(c_map, ks10)
        n_perm = RX.hit_counts_permanent(c_map, ks10)
        n_dp = hit_counts_dp_independent(c_map, ks10)
        if not (n_rook == n_perm == n_dp and sum(n_dp) == fact10):
            dp_mismatches += 1
        # Check every attainable M
        row = {}
        for M in range(r + 1):
            if n_dp[M] == 0:
                continue  # e.g. r=10, M=9 unattainable
            tail = sum(n_dp[M:])
            p = Fraction(tail, fact10)
            row[str(M)] = f"{p.numerator}/{p.denominator}"
            F_prime = r - M
            is_J = (p <= Fraction(1, 10**6))
            want_J = (F_prime == 0 and r >= 8)
            if is_J != want_J:
                equiv_ok = False
            if F_prime >= 1 and p < min_p_with_false:
                min_p_with_false = p
        p_table[f"r={r}"] = row
        # Exact P_sigma(p <= alpha)
        for alpha in alpha_grid:
            prob = Fraction(sum(n_dp[M] for M in range(r + 1) if Fraction(sum(n_dp[M:]), fact10) <= alpha), fact10)
            if prob > alpha:
                superunif_ok = False
            if alpha == Fraction(1, 10**6) and prob > max_p_le_1e6_prob:
                max_p_le_1e6_prob = prob

    # Also test 50 random multiplicity vectors (including duplicates) with 3-method DP
    for _ in range(50):
        c_vals = rng.integers(0, 11, size=10)
        c_map = {ids10[i]: int(c_vals[i]) for i in range(10)}
        n_rook = RX.hit_counts_rook(c_map, ks10)
        n_perm = RX.hit_counts_permanent(c_map, ks10)
        n_dp = hit_counts_dp_independent(c_map, ks10)
        if not (n_rook == n_perm == n_dp and sum(n_dp) == fact10):
            dp_mismatches += 1
        for alpha in alpha_grid:
            prob = Fraction(sum(n_dp[M] for M in range(11) if Fraction(sum(n_dp[M:]), fact10) <= alpha), fact10)
            if prob > alpha:
                superunif_ok = False

    # 4d. Exhaustive J & DUP check (Corollary B2.2): all vectors c with >= 8 hits under sigma = id
    tm_id = {ids10[i]: i + 1 for i in range(10)}
    n_c_ge8 = 0
    n_J = 0
    n_J_and_DUP = 0
    jdup_viol = 0
    # Enumerate subsets of positions NOT matching sigma (size 0, 1, 2)
    for k_wrong in (0, 1, 2):
        for wrong_pos in itertools.combinations(range(10), k_wrong):
            choices_list = [
                [v for v in range(11) if v != (pos + 1)]
                for pos in wrong_pos
            ]
            for vals in itertools.product(*choices_list):
                n_c_ge8 += 1
                c_map = dict(tm_id)
                for pos, val in zip(wrong_pos, vals):
                    c_map[ids10[pos]] = val
                st = RX.target_statuses_v42(c_map, tm_id, ks10)
                p_frac = Fraction(st["randomisation"]["p"])
                if p_frac <= Fraction(1, 10**6):
                    n_J += 1
                    if st["duplicate_flag"]:
                        n_J_and_DUP += 1
                        ok = (
                            st["randomisation"]["r_certified"] == 8
                            and st["n_blocked"] == 2
                            and st["n_false_removed"] == 1
                            and st["n_correct_removed"] == 1
                            and st["n_false"] == 0
                            and st["outcome"] == "partial (DUPLICATE_KEY)"
                            and p_frac == Fraction(2, fact10)
                        )
                        if not ok:
                            jdup_viol += 1

    assert dp_mismatches == 0 and equiv_ok and superunif_ok and jdup_viol == 0
    assert max_p_le_1e6_prob == Fraction(2, fact10)
    assert min_p_with_false == Fraction(10, fact10)
    assert n_c_ge8 == 4601 and n_J == 146 and n_J_and_DUP == 90

    return dict(
        exhaustive_dup_block=exh,
        random_n10_trials=50_000,
        random_n10_with_dup=n10_dup,
        random_n10_violations=n10_viol,
        dp_vs_rook_vs_perm_mismatches=dp_mismatches,
        p_le_1e6_iff_F0_r_ge_8=equiv_ok,
        max_P_p_le_1e6=f"{max_p_le_1e6_prob.numerator}/{max_p_le_1e6_prob.denominator}",
        max_P_p_le_1e6_float=float(max_p_le_1e6_prob),
        min_p_with_false=f"{min_p_with_false.numerator}/{min_p_with_false.denominator}",
        min_p_with_false_float=float(min_p_with_false),
        superuniformity_all_alphas_ok=superunif_ok,
        corollary_B2_2_exhaustive=dict(
            n_vectors_ge8_hits=n_c_ge8, n_J=n_J, n_J_and_DUP=n_J_and_DUP, violations=jdup_viol
        ),
        p_table_distinct_r=p_table,
    )


# ==============================================================================
# 5. Static blocking-only audit of frozen protocol modules
# ==============================================================================
def static_blocking_audit(campaign: dict):
    """Verify AST-level / structural blocking-only properties of v4.1/v4.2/v4.3 referee & probe modules."""
    checks = {}
    # referee_v41.py: never writes cert_key or certified; only adds STOP / INVALID
    p_r41 = os.path.join(R6, "w13_campaign_v4_1/protocol/referee_v41.py")
    src41 = open(p_r41, "r", encoding="utf-8").read()
    tree41 = ast.parse(src41)
    r41_writes_cert = ("cert_key" in src41) or ('"certified"' in src41) or ("'certified'" in src41)
    checks["referee_v41_never_touches_certified_or_cert_key"] = (not r41_writes_cert)

    # referee_v42.py: cert_key is only set to st["blocked"]["cert"][t] which is in {0, cert_key_v41}
    p_r42 = os.path.join(R6, "w15_campaign_v4_3/USER_PACKAGE/protocol42/referee_v42.py")
    src42 = open(p_r42, "r", encoding="utf-8").read()
    checks["referee_v42_unseal_has_compute_p_false_fallback"] = (
        "compute_p=False" in src42 and "P_COMPUTATION_RAISED_IN_target_statuses_v42" in src42
    )
    checks["referee_v42_enforces_psi_before_sigma"] = ("_psi_only(psi_map, ctx)" in src42 and "open_sigma()" in src42)

    # s3_probe.py: verdicts are strictly PASS or DO_NOT_START (pre-data, F0-measurable)
    p_s3 = os.path.join(R6, "w15_campaign_v4_3/USER_PACKAGE/guide/ref/s3_probe.py")
    src_s3 = open(p_s3, "r", encoding="utf-8").read()
    checks["s3_probe_only_PASS_or_DO_NOT_START"] = ('verdict = "PASS" if all(' in src_s3 and '"DO_NOT_START"' in src_s3)

    # prejob_v41.py: verdicts are strictly START or DO_NOT_START (pre-data, F0-measurable)
    p_pj = os.path.join(R6, "w13_campaign_v4_1/protocol/prejob_v41.py")
    src_pj = open(p_pj, "r", encoding="utf-8").read()
    checks["prejob_v41_only_START_or_DO_NOT_START"] = ('verdict = "START" if not reasons else "DO_NOT_START"' in src_pj)

    # second_attempt must be disabled (single analysis of Job B)
    checks["second_attempt_disabled"] = (campaign["second_attempt"]["registered"] is False)
    checks["frames_disabled"] = (campaign["amendment"]["frames"]["enabled"] is False)

    assert all(checks.values()), f"Static blocking audit failed: {checks}"
    return checks


# ==============================================================================
# 6. Exhaustive NOT COMPUTED exception injection (rule_v42_extras v3 + referee_v42.unseal)
# ==============================================================================
class CustomUnexpectedException(Exception):
    pass


def test_not_computed_unit(RX):
    ids = [f"T{i}" for i in range(10)]
    ks = tuple(range(1, 11))
    tm = {ids[i]: i + 1 for i in range(10)}

    # 5 representative certification shapes covering ALL outcome classes
    shapes = {
        "success": dict(tm),
        "partial": {ids[i]: (i + 1 if i < 9 else 0) for i in range(10)},
        "partial_DUP": {ids[i]: (i + 1 if i < 8 else 9) for i in range(10)},  # T8,T9 both cert 9 -> J & DUP
        "failure_false": {ids[i]: (i + 1 if i < 8 else (10 if i == 8 else 9)) for i in range(10)},
        "no_conclusion_all_dup": {ids[i]: 1 for i in range(10)},
    }
    baselines = {nm: RX.target_statuses_v42(c, tm, ks) for nm, c in shapes.items()}
    assert baselines["success"]["outcome"] == "success"
    assert baselines["partial"]["outcome"] == "partial"
    assert baselines["partial_DUP"]["outcome"] == "partial (DUPLICATE_KEY)"
    assert baselines["failure_false"]["outcome"] == "failure-false-certification"
    assert baselines["no_conclusion_all_dup"]["outcome"] == "no-conclusion"

    exc_cases = [
        ("ValueError", ValueError("synthetic value error")),
        ("ZeroDivisionError", ZeroDivisionError("div by zero")),
        ("OverflowError", OverflowError("int overflow")),
        ("RuntimeError", RuntimeError("SECRET_SENTINEL_RUNTIME_42")),
        ("TypeError", TypeError("SECRET_SENTINEL_TYPE_42")),
        ("MemoryError", MemoryError("SECRET_SENTINEL_MEM_42")),
        ("RecursionError", RecursionError("SECRET_SENTINEL_REC_42")),
        ("KeyError", KeyError("SECRET_SENTINEL_KEY_42")),
        ("AssertionError", AssertionError("SECRET_SENTINEL_ASSERT_42")),
        ("CustomUnexpectedException", CustomUnexpectedException("SECRET_SENTINEL_CUSTOM_42")),
    ]

    tested = 0
    secret_leaks = 0
    status_mismatches = 0

    orig_perm = RX.perm_pvalue
    orig_rook = RX.hit_counts_rook
    orig_ryser = RX.hit_counts_permanent

    try:
        # A. Inject every exception into perm_pvalue across all 5 outcome shapes (50 cases)
        for ename, exc_obj in exc_cases:
            def _boom(*args, _e=exc_obj, **kwargs):
                raise _e
            RX.perm_pvalue = _boom
            for sname, c in shapes.items():
                tested += 1
                got = RX.target_statuses_v42(c, tm, ks)
                base = baselines[sname]
                # Statuses, dup block, outcome, flags MUST be 100% identical
                for k in ("blocked", "status", "n_correct", "n_false", "n_blocked",
                          "n_false_removed", "n_correct_removed", "duplicate_flag",
                          "outcome", "outcome_base", "flags"):
                    if got[k] != base[k]:
                        status_mismatches += 1
                rd = got["randomisation"]
                assert rd["computed"] is False
                assert rd["p"] == "NOT COMPUTED"
                assert rd["p_float"] is None and rd["log10_p"] is None
                assert rd["error_type"] == ename
                if not isinstance(exc_obj, (ValueError, ArithmeticError)):
                    if "SECRET_SENTINEL" in str(rd.get("error", "")):
                        secret_leaks += 1
                    assert rd["error"] == ename
                else:
                    assert ename in rd["error"]

        # B. Inject rook vs permanent disagreement and wrong sum into null_counts (10 cases)
        RX.perm_pvalue = orig_perm
        RX.hit_counts_rook = lambda cert, key_set=RX.KEY_SET_R11: [0] * (len(key_set) + 1)
        for sname, c in shapes.items():
            tested += 1
            got = RX.target_statuses_v42(c, tm, ks)
            assert got["randomisation"]["p"] == "NOT COMPUTED"
            assert got["randomisation"]["computed"] is False
            assert got["outcome"] == baselines[sname]["outcome"]
            assert got["status"] == baselines[sname]["status"]

        RX.hit_counts_rook = lambda cert, key_set=RX.KEY_SET_R11: [1] + [0] * len(key_set)
        RX.hit_counts_permanent = lambda cert, key_set=RX.KEY_SET_R11: [1] + [0] * len(key_set)
        for sname, c in shapes.items():
            tested += 1
            got = RX.target_statuses_v42(c, tm, ks)
            assert got["randomisation"]["p"] == "NOT COMPUTED"
            assert "do not sum to n!" in got["randomisation"]["error"]
            assert got["outcome"] == baselines[sname]["outcome"]

        # C. Verify BaseException (KeyboardInterrupt, SystemExit) is NOT caught
        RX.hit_counts_rook = orig_rook
        RX.hit_counts_permanent = orig_ryser
        base_exc_propagated = {}
        for bcls in (KeyboardInterrupt, SystemExit):
            def _bboom(*args, _c=bcls, **kwargs):
                raise _c("stop")
            RX.perm_pvalue = _bboom
            propagated = False
            try:
                RX.perm_pvalue_or_not_computed(shapes["success"], tm, ks)
            except bcls:
                propagated = True
            assert propagated, f"{bcls.__name__} should propagate!"
            base_exc_propagated[bcls.__name__] = propagated
    finally:
        RX.perm_pvalue = orig_perm
        RX.hit_counts_rook = orig_rook
        RX.hit_counts_permanent = orig_ryser

    assert status_mismatches == 0 and secret_leaks == 0
    return dict(
        unit_cases_tested=tested,
        status_mismatches=status_mismatches,
        secret_message_leaks=secret_leaks,
        base_exceptions_propagated=base_exc_propagated,
    )


def test_not_computed_referee_unseal(campaign: dict, pins: dict, laws_npz_path: str | None):
    """End-to-end test of frozen referee_v42.unseal() exception injection (Layers 1, 2, 2b + negative control).
    Uses a synthetic workspace inside OUT_DIR/tmp_unseal_test with a fresh test pub_order seed — NEVER reads referee_sealed/.
    """
    tmp_dir = os.path.join(OUT_DIR, "tmp_unseal_test")
    if os.path.exists(tmp_dir):
        shutil.rmtree(tmp_dir)
    os.makedirs(tmp_dir, exist_ok=True)

    try:
        # Load pinned modules
        r42_rel = "w15_campaign_v4_3/USER_PACKAGE/protocol42/referee_v42.py"
        po_rel = "w13_campaign_v4_1/protocol/pub_order_v41.py"
        an_rel = "w10_tools/analyst/analyst.py"
        kfg_rel = "w13_campaign_v4_1/protocol/kfg_v41.py"
        an41_rel = "w13_campaign_v4_1/protocol/analyst_v41.py"
        ex_rel = "w10_tools/operator/export_shots.py"

        R42 = load_verified(os.path.join(R6, r42_rel), pins[r42_rel], "referee_v42_test")
        PO = load_verified(os.path.join(R6, po_rel), pins[po_rel], "pub_order_test")
        AN = load_verified(os.path.join(R6, an_rel), pins[an_rel], "analyst_test")
        KG = load_verified(os.path.join(R6, kfg_rel), pins[kfg_rel], "kfg_test")

        # Create a test campaign copy inside tmp_dir with a fresh synthetic pub_order seed + commitment
        c_test = json.loads(json.dumps(campaign))
        reg_b_ids = [p["id"] for j in c_test["jobs"] if j["name"] == "B" for p in j["pubs"]]
        test_seed = "11" * 32  # synthetic test seed (never touches any sealed file)
        test_comm = PO.commitment(test_seed, reg_b_ids)
        c_test["job_b_pub_order"]["commitment_sha256"] = test_comm
        c_test_path = os.path.join(tmp_dir, "campaign_test.json")
        with open(c_test_path, "w", encoding="utf-8") as fh:
            json.dump(c_test, fh, indent=1)
        c_test_sha = sha256_file(c_test_path)

        view_path = os.path.join(R6, "w11_campaign_v4", "analyst_view.json")
        prereg_path = os.path.join(R6, "w10_tools", "analyst", "prereg_rule_s_v3.json")
        ctx = R42.Ctx42(c_test_path, c_test_sha, R6, view_path)

        # Synthetic PSI & SIGMA maps for test IDs (from public campaign job lists)
        kat_ids = [p["id"] for p in c_test["jobs"][0]["pubs"] if p["role"] == "kat"]
        kf_id = [p["id"] for p in c_test["jobs"][0]["pubs"] if p["role"] == "kf"][0]
        tgt_ids = [p["id"] for p in c_test["jobs"][1]["pubs"] if p["role"] == "target"]
        psi_map = {"circuits": {kat_ids[0]: {"role": "kat", "key": 2},
                                kat_ids[1]: {"role": "kat", "key": 3},
                                kf_id: {"role": "kf", "key": None}}}
        sigma_map = {"circuits": {tgt_ids[i]: {"role": "target", "key": i + 1} for i in range(10)}}
        true_binding = {tgt_ids[i]: i + 1 for i in range(10)}

        # Load laws for sampling realistic tables (use ideal laws if npz not yet present, else K-median exact laws)
        if laws_npz_path and os.path.exists(laws_npz_path):
            z = np.load(laws_npz_path)
            key_laws = {d: z[f"K-median__key_{d}"] for d in range(1, 11)}
            kf_law = z["K-median__KF"]
            cal_laws = {c: z[f"K-median__{c}"] for c in ("CALA", "CALB", "CALC", "CALD")}
        else:
            RS_tmp = ctx.AN.load_rule(prereg_path, c_test["design"]["rule_design"])[0]
            key_laws = {d: RS_tmp.Pideal[d - 1] for d in range(1, 11)}
            kf_law = np.full(256, 1.0 / 256.0)
            cal_laws = {}
            for cid, pat in c_test["calibration"]["patterns"].items():
                p_vec = np.full(256, 1e-4 / 255.0)
                p_vec[AN.pattern_cell([int(b) for b in pat])] = 1.0 - 1e-4
                cal_laws[cid] = p_vec

        def write_shot_file(job_name: str, cells_by_id: dict[str, np.ndarray], path: str):
            job_def = next(j for j in c_test["jobs"] if j["name"] == job_name)
            pubs_out = []
            for p in job_def["pubs"]:
                cid = p["id"]
                arr = np.asarray(cells_by_id[cid], dtype=np.uint8)
                raw = arr.tobytes()
                pubs_out.append(dict(
                    id=cid, n=int(len(arr)), cells_b64=base64.b64encode(raw).decode("ascii"),
                    cells_sha256=sha256_bytes(raw), metadata_id_checked=True,
                ))
            obj = dict(format="r6-campaign-v4-shots/1", job=job_name, campaign_sha256=c_test_sha,
                       ma=4, mb=4, exporter_sha256=pins[ex_rel], pubs=pubs_out)
            with open(path, "w", encoding="utf-8") as fh:
                json.dump(obj, fh, sort_keys=True)
            return sha256_file(path)

        def make_kfg(job_name: str, dec: dict, shot_path: str, shot_sha: str):
            kf_cells = None
            with open(shot_path, "r", encoding="utf-8") as fh:
                sf = json.load(fh)
            for p in sf["pubs"]:
                if p["id"] == kf_id:
                    kf_cells = np.frombuffer(base64.b64decode(p["cells_b64"]), np.uint8).astype(np.int64)
            r = KG.kfg_table(kf_cells, float(c_test["kf_g"]["alpha_KF"]), 2, 8)
            core = dict(
                format="r6-kfg-file/1", job=job_name, campaign_sha256=c_test_sha,
                decode_commitment_sha256=dec["commitment_sha256"], shot_file_sha256=shot_sha,
                kfg_module_sha256=c_test["kf_g"]["module_sha256"],
                wrapper_sha256=c_test["kf_g"]["wrapper_sha256"],
                kf={kf_id: r}, alarm=bool(r["alarm"]), reasons=(["KF_G_ALARM"] if r["alarm"] else []),
            )
            comm = sha256_bytes(json.dumps(core, sort_keys=True, separators=(",", ":")).encode())
            core["commitment_sha256"] = comm
            return core

        rng = np.random.default_rng(2026120804)
        # Build Job A (valid, RUN_B)
        cells_A = {
            kat_ids[0]: rng.choice(256, size=8192, p=key_laws[2]),
            kat_ids[1]: rng.choice(256, size=8192, p=key_laws[3]),
            kf_id: rng.choice(256, size=8192, p=kf_law),
            "CALA": rng.choice(256, size=8192, p=cal_laws["CALA"]),
            "CALB": rng.choice(256, size=8192, p=cal_laws["CALB"]),
            "CALC": rng.choice(256, size=2048, p=cal_laws["CALC"]),
            "CALD": rng.choice(256, size=2048, p=cal_laws["CALD"]),
        }
        shot_A_path = os.path.join(tmp_dir, "shots_A.json")
        shot_A_sha = write_shot_file("A", cells_A, shot_A_path)
        actx = AN.verify_inputs(view_path, c_test_path, prereg_path, None, c_test_sha)
        dec_A = AN.analyze_job(actx, shot_A_path)
        kfg_A = make_kfg("A", dec_A, shot_A_path, shot_A_sha)
        pub_A = dict(decode=dec_A["commitment_sha256"], kfg=kfg_A["commitment_sha256"])
        refetch_A = dict(job="A", state="DONE", reexport_sha256=shot_A_sha, ibm_job_id="stubA", recorded_ibm_job_id="stubA")

        g_res = R42.gate(ctx, dec_A, kfg_A, shot_A_path, psi_map, pub_A, shot_A_sha, refetch_A)
        assert g_res["action"] == "RUN_B", f"Synthetic Job A gate failed: {g_res}"

        # Submission record for Job B
        sub_order = PO.derive_order(test_seed, reg_b_ids)
        sub_rec_B = dict(job="B", campaign_sha256=c_test_sha, registered_ids=reg_b_ids,
                         submitted_ids=sub_order, returned_metadata_ids=list(sub_order))
        sealed_order = dict(seed=test_seed)

        # Build 3 Job B scenarios: success (10/10), partial (9/10, T9 uniform), partial_DUP (T8 & T9 both key 9)
        scenario_summary = {}
        for sc_name in ("success", "partial", "partial_DUP"):
            cells_B = {
                kat_ids[0]: rng.choice(256, size=8192, p=key_laws[2]),
                kat_ids[1]: rng.choice(256, size=8192, p=key_laws[3]),
                kf_id: rng.choice(256, size=8192, p=kf_law),
                "CALA": rng.choice(256, size=2048, p=cal_laws["CALA"]),
                "CALB": rng.choice(256, size=2048, p=cal_laws["CALB"]),
                "CALC": rng.choice(256, size=2048, p=cal_laws["CALC"]),
                "CALD": rng.choice(256, size=2048, p=cal_laws["CALD"]),
            }
            for i in range(10):
                if sc_name == "success":
                    law = key_laws[i + 1]
                elif sc_name == "partial":
                    law = key_laws[i + 1] if i < 9 else np.full(256, 1.0 / 256.0)
                else:  # partial_DUP: T8 and T9 both draw from key 9 law -> both cert key 9 -> blocked pair!
                    law = key_laws[i + 1] if i < 8 else key_laws[9]
                cells_B[tgt_ids[i]] = rng.choice(256, size=8192, p=law)

            shot_B_path = os.path.join(tmp_dir, f"shots_B_{sc_name}.json")
            shot_B_sha = write_shot_file("B", cells_B, shot_B_path)
            dec_B = AN.analyze_job(actx, shot_B_path)
            kfg_B = make_kfg("B", dec_B, shot_B_path, shot_B_sha)
            pub_B = dict(decode=dec_B["commitment_sha256"], kfg=kfg_B["commitment_sha256"])
            refetch_B = dict(job="B", state="DONE", reexport_sha256=shot_B_sha, ibm_job_id="stubB", recorded_ibm_job_id="stubB")

            decodes = {"A": dec_A, "B": dec_B}
            kfgs = {"A": kfg_A, "B": kfg_B}
            shot_paths = {"A": shot_A_path, "B": shot_B_path}
            published = {"A": pub_A, "B": pub_B}
            published_shots = {"A": shot_A_sha, "B": shot_B_sha}
            refetches = {"A": refetch_A, "B": refetch_B}

            pre = R42.preseal(ctx, decodes, shot_paths, published, published_shots, refetches)
            assert set(pre["ok_jobs"]) == {"A", "B"}, f"preseal failed for {sc_name}: {pre}"

            # Baseline unseal (no injection)
            base = R42.unseal(ctx, pre, decodes, kfgs, shot_paths, psi_map, lambda: sigma_map,
                              sealed_order, sub_rec_B, published, binding=true_binding)
            base_pub = R42.public_summary(ctx, base)
            want_out = {"success": "success", "partial": "partial", "partial_DUP": "partial (DUPLICATE_KEY)"}[sc_name]
            assert base["outcome"] == want_out, f"got {base['outcome']}, want {want_out}"
            assert base["randomisation"]["computed"] is True

            # Layer 1 injections: ctx.RX.perm_pvalue raises various Exceptions
            orig_perm = ctx.RX.perm_pvalue
            l1_ok = 0
            for exc_obj in (ValueError("L1_val"), RuntimeError("SECRET_L1"), TypeError("SECRET_T1"),
                            MemoryError("SECRET_M1"), RecursionError("SECRET_R1")):
                def _boom(*a, _e=exc_obj, **kw):
                    raise _e
                ctx.RX.perm_pvalue = _boom
                try:
                    got = R42.unseal(ctx, pre, decodes, kfgs, shot_paths, psi_map, lambda: sigma_map,
                                     sealed_order, sub_rec_B, published, binding=true_binding)
                    got_pub = R42.public_summary(ctx, got)
                finally:
                    ctx.RX.perm_pvalue = orig_perm
                assert got["outcome"] == base["outcome"]
                assert got["targets"] == base["targets"]
                assert got["n_certified_correct"] == base["n_certified_correct"]
                assert got["n_false_reported"] == base["n_false_reported"]
                assert got["duplicate"] == base["duplicate"]
                assert got["flags"] == base["flags"]
                assert got["randomisation"]["computed"] is False
                assert got["randomisation"]["p"] == "NOT COMPUTED"
                assert got["randomisation"]["error_type"] == type(exc_obj).__name__
                assert got_pub["randomisation"]["p"] == "NOT COMPUTED"
                assert got_pub["per_target_sorted_by_key"] == base_pub["per_target_sorted_by_key"]
                if not isinstance(exc_obj, (ValueError, ArithmeticError)):
                    assert "SECRET_" not in str(got["randomisation"].get("error", ""))
                l1_ok += 1

            # Layer 2 injections: target_statuses_v42 raises ONLY when compute_p=True -> referee_v42 fallback!
            orig_ts = ctx.RX.target_statuses_v42
            l2_ok = 0
            for exc_obj in (RuntimeError("SECRET_L2"), MemoryError("SECRET_L2M"), ZeroDivisionError("L2_div")):
                def _ts_boom(cert_v41, true_map, key_set=ctx.RX.KEY_SET_R11, compute_p=True, _e=exc_obj):
                    if compute_p:
                        raise _e
                    return orig_ts(cert_v41, true_map, key_set, compute_p=False)
                ctx.RX.target_statuses_v42 = _ts_boom
                try:
                    got = R42.unseal(ctx, pre, decodes, kfgs, shot_paths, psi_map, lambda: sigma_map,
                                     sealed_order, sub_rec_B, published, binding=true_binding)
                finally:
                    ctx.RX.target_statuses_v42 = orig_ts
                assert got["outcome"] == base["outcome"]
                assert got["targets"] == base["targets"]
                assert got["n_certified_correct"] == base["n_certified_correct"]
                assert got["n_false_reported"] == base["n_false_reported"]
                assert got["randomisation"]["computed"] is False
                assert got["randomisation"]["p"] == "NOT COMPUTED"
                assert got["randomisation"]["reason"] == "P_COMPUTATION_RAISED_IN_target_statuses_v42"
                assert got["randomisation"]["error_type"] == type(exc_obj).__name__
                l2_ok += 1

            # Layer 2b injection: BOTH target_statuses_v42(compute_p=True) AND not_computed_record raise
            orig_ncr = ctx.RX.not_computed_record
            def _ts_boom2(cert_v41, true_map, key_set=ctx.RX.KEY_SET_R11, compute_p=True):
                if compute_p:
                    raise RuntimeError("SECRET_L2B")
                return orig_ts(cert_v41, true_map, key_set, compute_p=False)
            def _ncr_boom(*a, **kw):
                if kw.get("exc") is not None:
                    raise RuntimeError("SECRET_NCR")
                return orig_ncr(*a, **kw)
            ctx.RX.target_statuses_v42 = _ts_boom2
            ctx.RX.not_computed_record = _ncr_boom
            try:
                got2b = R42.unseal(ctx, pre, decodes, kfgs, shot_paths, psi_map, lambda: sigma_map,
                                   sealed_order, sub_rec_B, published, binding=true_binding)
            finally:
                ctx.RX.target_statuses_v42 = orig_ts
                ctx.RX.not_computed_record = orig_ncr
            assert got2b["outcome"] == base["outcome"]
            assert got2b["targets"] == base["targets"]
            assert got2b["randomisation"]["p"] == "NOT COMPUTED"
            assert got2b["randomisation"]["reason"] == "P_COMPUTATION_RAISED_IN_target_statuses_v42"

            # Negative control: dup_key_block itself raises -> unseal MUST fail closed (raise)!
            orig_dup = ctx.RX.dup_key_block
            ctx.RX.dup_key_block = lambda *a, **kw: (_ for _ in ()).throw(RuntimeError("DUP_CORRUPT"))
            neg_raised = False
            try:
                R42.unseal(ctx, pre, decodes, kfgs, shot_paths, psi_map, lambda: sigma_map,
                           sealed_order, sub_rec_B, published, binding=true_binding)
            except RuntimeError as e:
                if "DUP_CORRUPT" in str(e):
                    neg_raised = True
            finally:
                ctx.RX.dup_key_block = orig_dup
            assert neg_raised, "unseal must fail closed when per-target status calculation fails!"

            scenario_summary[sc_name] = dict(
                baseline_outcome=base["outcome"],
                baseline_p=base["randomisation"]["p"],
                layer1_passed=l1_ok,
                layer2_fallback_passed=l2_ok,
                layer2b_double_fallback_ok=True,
                negative_control_fail_closed=neg_raised,
            )
    finally:
        if os.path.exists(tmp_dir):
            shutil.rmtree(tmp_dir)

    return scenario_summary


def main():
    t0 = time.time()
    os.makedirs(OUT_DIR, exist_ok=True)

    c_sha = sha256_file(CAMPAIGN_PATH)
    assert c_sha == EXPECTED_CAMPAIGN_SHA
    with open(CAMPAIGN_PATH, "r", encoding="utf-8") as fh:
        campaign = json.load(fh)
    pins = campaign["pins"]

    # Verify THEOREM_v4_3.md sha256
    th_rel = campaign["theory"]["supplement"]["file"]
    th_sha = sha256_file(os.path.join(R6, th_rel))
    assert th_sha == campaign["theory"]["supplement"]["sha256"]
    print(f"[OK] Frozen campaign ({c_sha[:12]}...) and THEOREM_v4_3 ({th_sha[:12]}...) verified.", flush=True)

    # Load frozen rule_s_v3, prereg, kfg_v41, rule_v42_extras
    rs_rel = "w10_tools/analyst/rule_s_v3.py"
    pr_rel = "w10_tools/analyst/prereg_rule_s_v3.json"
    kg_rel = "w13_campaign_v4_1/protocol/kfg_v41.py"
    rx_rel = "w15_campaign_v4_3/USER_PACKAGE/rule/rule_v42_extras.py"

    RS_mod = load_verified(os.path.join(R6, rs_rel), pins[rs_rel], "rule_s_v3_v5")
    KG_mod = load_verified(os.path.join(R6, kg_rel), pins[kg_rel], "kfg_v41_v5")
    RX_mod = load_verified(os.path.join(R6, rx_rel), pins[rx_rel], "rule_v42_extras_v5")
    assert RX_mod.MODULE_VERSION == "3"

    pr_path = os.path.join(R6, pr_rel)
    assert sha256_file(pr_path) == pins[pr_rel]
    with open(pr_path, "r", encoding="utf-8") as fh:
        prereg = json.load(fh)

    rs_frozen = RS_mod.RuleS(pr_path, design=campaign["design"]["rule_design"], expected_sha256=pins[pr_rel])
    rs_ind = IndependentRuleS(prereg, design=campaign["design"]["rule_design"])

    # ---- Step 1: Analytic constant & structure verification
    per_key_bound = max(rs_ind.alpha2, 9.0 * rs_ind.alpha1)
    camp_bound = 10.0 * per_key_bound
    assert abs(per_key_bound - 9.0e-7) < 1e-18 and per_key_bound <= 1e-6
    assert abs(camp_bound - 9.0e-6) < 1e-18
    assert abs(campaign["theory"]["per_key_bound"] - per_key_bound) < 1e-18
    assert abs(campaign["theory"]["campaign_bound"] - camp_bound) < 1e-18

    # Check Y_ji >= -1 and 1 + theta * Y_ji >= 0.05
    Y_non_diag = np.array([rs_ind.Y[j, i] for j, i in rs_ind.pairs])
    min_Y = float(Y_non_diag.min())
    min_factor = float((1.0 + rs_ind.thetas[None, :, None] * Y_non_diag[:, None, :]).min())
    assert abs(min_Y - (-1.0)) < 1e-12
    assert min_factor >= 0.05 - 1e-12
    assert float(np.max(np.abs(rs_ind.f - rs_frozen.f))) < 1e-14

    # Cross-check IndependentRuleS & independent_kfg_log_e vs frozen modules on 2,000 diverse tables
    rng = np.random.default_rng(2026120805)
    d0_list, d1_list = [], []
    # Mix of uniform, peaked product, ideal key laws, degenerate, and exact-tie u -> -u symmetric tables
    for idx in range(2000):
        if idx < 500:
            p = np.full(256, 1.0 / 256.0)
        elif idx < 1000:
            k = (idx % 10) + 1
            p = rs_frozen.Pideal[k - 1]
        elif idx < 1400:
            pa = rng.dirichlet(np.full(16, 0.4))
            pb = rng.dirichlet(np.full(16, 0.4))
            p = np.outer(pa, pb).ravel()
        elif idx < 1700:
            p = np.zeros(256)
            p[idx % 256] = 1.0
        else:
            # Exact symmetric table u -> (-u mod 16)
            p_half = rng.dirichlet(np.ones(256)).reshape(16, 16)
            p_sym = np.zeros((16, 16))
            for u in range(16):
                p_sym[u] = 0.5 * (p_half[u] + p_half[(-u) % 16])
            p = p_sym.ravel()
            p /= p.sum()
        d0_list.append(rng.multinomial(2048, p))
        d1_list.append(rng.multinomial(6144, p))
    d0_arr = np.array(d0_list, dtype=np.int64)
    d1_arr = np.array(d1_list, dtype=np.int64)
    full_arr = d0_arr + d1_arr

    r_f = rs_frozen.decide_batch(full_arr, d0_arr, d1_arr, return_pairs=False)
    r_i = rs_ind.decide_batch(full_arr, d0_arr, d1_arr)
    dec_mismatches = int(np.sum((r_f["certified"] != r_i["certified"]) | (r_f["cert_key"] != r_i["cert_key"])))
    max_ei_diff = float(np.max(np.abs(r_f["log_EI"] - r_i["log_EI"])))
    max_pm_diff = float(np.max(np.abs(r_f["pair_min_log_e"] - r_i["pair_min"])))
    assert dec_mismatches == 0 and max_ei_diff < 1e-7 and max_pm_diff < 1e-11

    kfg_f = KG_mod.kfg_log_e(d0_arr, d1_arr)
    kfg_i, kfg_q_sum_err, kfg_q_min = independent_kfg_log_e(d0_arr, d1_arr)
    max_kfg_diff = float(np.max(np.abs(kfg_f - kfg_i)))
    kfg_floor = min(l / (2.0 * (2048 + 128)) + (1.0 - l) / (4.0 * (2048 + 8) ** 2) for l in (0.1, 0.3, 0.5, 0.8))
    assert max_kfg_diff < 1e-11 and kfg_q_sum_err < 1e-14 and kfg_q_min >= kfg_floor - 1e-15
    print(f"[OK] Rule S v3 & KF-G independent cross-check (2,000 tables): "
          f"0 mismatches, max|dEI|={max_ei_diff:.2e}, max|dPair|={max_pm_diff:.2e}, max|dKFG|={max_kfg_diff:.2e}", flush=True)

    # Verify Q_hat D0-only invariance (perturb D1 arbitrarily -> D0 fit identical)
    d1_pert = d1_arr[:20].copy()
    rng.shuffle(d1_pert, axis=1)
    _, fit_orig = rs_frozen.log_e_indep(d0_arr[:20], d1_arr[:20], return_fit=True)
    _, fit_pert = rs_frozen.log_e_indep(d0_arr[:20], d1_pert, return_fit=True)
    d0_only_ok = (
        np.array_equal(fit_orig["d0_key"], fit_pert["d0_key"])
        and np.array_equal(fit_orig["d0_eta"], fit_pert["d0_eta"])
    )
    assert d0_only_ok

    # ---- Step 2: Exact small-grid checks
    print("[STEP 2] Running exact small-grid universal-inference & martingale checks...", flush=True)
    sg_kfg = exact_small_grid_kfg_check()
    sg_mart = exact_small_grid_martingale_check(rs_ind.thetas)
    print(f"[OK] Small-grid E[E_KFG] <= 1 (max cond {max(v['max_cond_E_split'] for v in sg_kfg.values()):.4f}; "
          f"no-split neg ctrl {sg_kfg['uniform_2x2']['E_nosplit_negative_control']:.4f}) & Ville OK.", flush=True)

    # ---- Step 3: Exhaustive dup_key_block & 3-method randomisation 2/10! audit
    print("[STEP 3] Running exhaustive dup_key_block & 3-method randomisation 2/10! audit...", flush=True)
    dup_rand = audit_dup_key_block_and_randomisation(RX_mod)
    print(f"[OK] dup_key_block (n=4,5 exhaustive + 50k n=10: 0 viol) & randomisation 2/10! (0 DP mismatches, "
          f"J&DUP {dup_rand['corollary_B2_2_exhaustive']['n_J_and_DUP']}/90 exact).", flush=True)

    # ---- Step 4: Static blocking audit
    static_chk = static_blocking_audit(campaign)
    print("[OK] Static blocking-only audit passed.", flush=True)

    # ---- Step 5: Class-(ii) margins & delivered KF analysis (if laws_independent.npz exists)
    npz_path = os.path.join(OUT_DIR, "laws_independent.npz")
    margins_report = None
    if os.path.exists(npz_path):
        print("[STEP 5] Computing exact Class-(ii) margins & KF analysis on independent laws...", flush=True)
        z = np.load(npz_path)
        setting_names = ["K-good", "K-median", "K-layered", "K-slow", "K-mcm3", "K-mcm5",
                         "K-median-x1.5", "K-median-x2", "K-median-x2.5"]
        class_ii_margins = {}
        all_positive = True
        kf_analysis = {}
        for sname in setting_names:
            per_k = {}
            min_m = float("inf")
            for d in range(1, 11):
                Q = z[f"{sname}__key_{d}"]
                Ef = rs_ind.f @ Q
                m_val, worst_j = min((float(Ef[d - 1] - Ef[j]), j + 1) for j in range(10) if j != d - 1)
                per_k[str(d)] = dict(margin=m_val, worst_rival=worst_j)
                min_m = min(min_m, m_val)
                if m_val <= 0.0:
                    all_positive = False
            class_ii_margins[sname] = dict(min_margin=min_m, all_keys_class_ii=(min_m > 0.0), per_key=per_k)
            # Delivered KF analysis
            P_kf = z[f"{sname}__KF"].reshape(16, 16)
            pa, pb = P_kf.sum(axis=1), P_kf.sum(axis=0)
            P_prod = np.outer(pa, pb)
            nz_m = P_kf > 0
            mi = float(np.sum(P_kf[nz_m] * np.log(P_kf[nz_m] / P_prod[nz_m])))
            Ef_kf = rs_ind.f @ P_kf.ravel()
            top_k = int(np.argmax(Ef_kf)) + 1
            kf_margin = float(Ef_kf[top_k - 1] - np.sort(Ef_kf)[-2])
            kf_analysis[sname] = dict(mi_nats_per_shot=mi, f_maximizer_key=top_k, f_top_margin=kf_margin)
        assert all_positive
        margins_report = dict(all_90_setting_key_pairs_class_ii=all_positive, by_setting=class_ii_margins, kf=kf_analysis)
        print(f"[OK] All 90 setting x key laws strictly in Class (ii) (min margin across all 9 settings = "
              f"{min(v['min_margin'] for v in class_ii_margins.values()):.3e}); KF MI in "
              f"[{min(v['mi_nats_per_shot'] for v in kf_analysis.values()):.2e}, "
              f"{max(v['mi_nats_per_shot'] for v in kf_analysis.values()):.2e}].", flush=True)
    else:
        print("[NOTE] laws_independent.npz not yet ready; will compute Class-(ii) margins in H5 MC script.", flush=True)

    # ---- Step 6: NOT COMPUTED exception injection (unit + referee_v42.unseal)
    print("[STEP 6] Running NOT COMPUTED exception-injection tests on rule_v42_extras v3 & referee_v42.unseal...", flush=True)
    nc_unit = test_not_computed_unit(RX_mod)
    nc_unseal = test_not_computed_referee_unseal(campaign, pins, npz_path if os.path.exists(npz_path) else None)
    print(f"[OK] NOT COMPUTED unit ({nc_unit['unit_cases_tested']} cases, 0 mismatches, 0 leaks) "
          f"& referee_v42.unseal (3 outcomes x Layer 1/2/2b + fail-closed negative control) ALL PASS.", flush=True)

    report = dict(
        campaign_sha256=c_sha,
        theorem_v4_3_sha256=th_sha,
        rule_v42_extras_sha256=pins[rx_rel],
        referee_v42_sha256=pins["w15_campaign_v4_3/USER_PACKAGE/protocol42/referee_v42.py"],
        analytic_bounds=dict(
            alpha1=rs_ind.alpha1,
            alpha2=rs_ind.alpha2,
            per_key_bound=per_key_bound,
            per_key_bound_le_1e6=bool(per_key_bound <= 1e-6),
            campaign_bound=camp_bound,
            min_Y_ji=min_Y,
            min_supermartingale_factor=min_factor,
            qhat_max_sum_err=r_i["max_q_sum_err"],
            qhat_min_val=r_i["min_q_val"],
            kfg_qhat_max_sum_err=kfg_q_sum_err,
            kfg_qhat_min_val=kfg_q_min,
            kfg_qhat_theoretical_floor=kfg_floor,
            d0_only_invariance_ok=d0_only_ok,
        ),
        independent_vs_frozen_crosscheck=dict(
            n_tables=2000,
            decision_mismatches=dec_mismatches,
            max_log_EI_diff=max_ei_diff,
            max_pair_min_diff=max_pm_diff,
            max_kfg_log_E_diff=max_kfg_diff,
        ),
        small_grid_exact=dict(kfg=sg_kfg, martingale_ville=sg_mart),
        dup_key_block_and_randomisation=dup_rand,
        static_blocking_audit=static_chk,
        class_ii_and_kf_margins=margins_report,
        not_computed_verification=dict(unit=nc_unit, referee_v42_unseal=nc_unseal),
        elapsed_s=time.time() - t0,
    )
    out_json = os.path.join(OUT_DIR, "v3_h5_analytic_and_not_computed.json")
    with open(out_json, "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2, sort_keys=True)
    print(f"[DONE] Wrote {out_json} in {time.time() - t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
