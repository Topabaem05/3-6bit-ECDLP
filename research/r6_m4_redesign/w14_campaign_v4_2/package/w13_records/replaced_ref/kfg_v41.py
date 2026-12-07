"""kfg_v41.py -- KF-G: general-alternative KF independence e-value (decision H-D6 item 1; alpha_KF = 1e-3, BLOCKING ONLY).

Source (copied, not imported): research/r6_m4_redesign/kf_gap/mitigation/m2_mc.py, function kfg (RESULTS.md section
4.3), vectorised over tables; reviewed by kf_gap/check (clib.kfg_log_e, written from the RESULTS text; equal up to
floating point, checked by the w13 package tests).  sha256 of the source file at copy time:
  kf_gap/mitigation/m2_mc.py  SOURCE_SHA256 below.

Definition (same index split as rule S v3: row t with t mod 8 < 2 -> D0, the rest -> D1; cells x = 16 u + v):
  Emp = (c0 + 1/2) / (n0 + 128)                      (add-1/2 joint law of D0)
  Prod = pa0 (x) pb0, pa0 = (a-marginal of D0 + 1/2) / (n0 + 8), pb0 likewise
  Qhat_l = l Emp + (1 - l) Prod, l in {0.1, 0.3, 0.5, 0.8}        (every Qhat_l is a function of D0 only, > 0)
  E = mean_l prod_{x in D1} Qhat_l(x) / prod_{x in D1} pa1_hat(u) pb1_hat(v)   (D1 empirical marginals = MLE)
  Under an i.i.d. product law E[E] <= 1 (universal inference; THEOREM.md Theorem 3), so P(E >= 1/alpha_KF) <= alpha_KF.
Use: KF of the gate job (Job A): log E >= ln(1/alpha_KF) -> STOP.  KF replica of Job B: -> Job B INVALID.
Only blocks; never certifies anything.  Per-key false-certification bound unchanged (THEOREM_v4 Proposition 2).
The noisy KF law is not an exact product law, so the false-STOP rate <= alpha_KF is supported by Monte Carlo only
(kf_gap/check c6: 0/90,000 honest tables, max log E -15.1 vs threshold 6.9).
"""
from __future__ import annotations

import math

import numpy as np

SOURCE = "kf_gap/mitigation/m2_mc.py:kfg"
SOURCE_SHA256 = "73fce52d53c408d3fe3809fa0c63b3ebf0636ff692c7ffe2f0e67679437c82b4"
ALPHA_KF = 1e-3
LAMBDAS = (0.1, 0.3, 0.5, 0.8)


def _xlx(c, n):
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(c > 0, c * (np.log(np.where(c > 0, c, 1)) - np.log(n[:, None])), 0).sum(1)


def kfg(d0, d1, lams=LAMBDAS):
    """log E for tables d0, d1 of shape (T, 256) (verbatim logic of m2_mc.kfg)."""
    d0 = np.asarray(d0, float)
    d1 = np.asarray(d1, float)
    T = d0.shape[0]
    n0, n1 = d0.sum(1), d1.sum(1)
    C0 = d0.reshape(T, 16, 16)
    a0 = (C0.sum(2) + 0.5) / (n0[:, None] + 8)
    b0 = (C0.sum(1) + 0.5) / (n0[:, None] + 8)
    prod = (a0[:, :, None] * b0[:, None, :]).reshape(T, 256)
    emp = (d0 + 0.5) / (n0[:, None] + 128)
    C1 = d1.reshape(T, 16, 16)
    den = _xlx(C1.sum(2), n1) + _xlx(C1.sum(1), n1)
    nums = np.stack([(d1 * np.log(l * emp + (1 - l) * prod)).sum(1) for l in lams], 1)
    m = nums.max(1)
    return m + np.log(np.exp(nums - m[:, None]).mean(1)) - den


def split_counts(cells, num=2, den=8):
    """Row-order cells -> (D0 histogram, D1 histogram) with the rule-S index split t mod den < num -> D0."""
    cells = np.asarray(cells, dtype=np.int64)
    t = np.arange(len(cells))
    m0 = (t % int(den)) < int(num)
    return np.bincount(cells[m0], minlength=256), np.bincount(cells[~m0], minlength=256)


def kfg_from_cells(cells, num=2, den=8, alpha=ALPHA_KF):
    """KF-G decision of ONE KF PUB from its row-order cells."""
    d0, d1 = split_counts(cells, num, den)
    le = float(kfg(d0[None, :], d1[None, :])[0])
    thr = math.log(1.0 / alpha)
    return dict(log_e=le, threshold_log=thr, alpha_kf=alpha, alarm=bool(le >= thr), n0=int(d0.sum()),
                n1=int(d1.sum()), n=int(len(cells)))
