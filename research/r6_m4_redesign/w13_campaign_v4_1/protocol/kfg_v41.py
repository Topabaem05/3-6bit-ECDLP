"""kfg_v41.py -- KF-G: general-alternative independence e-value on the key-free control (campaign v4.1, H-D6 item 1).

ANALYST-SIDE DECISION CODE (pinned by sha256 in the v4.1 registration).  Standard library + numpy only.  No absolute
path, no key, no circuit, no law: the input is one table of per-shot cells x = 16 u + v in BitArray row order.

Definition (identical to kf_gap/mitigation/m2_mc.py:kfg, checked to 1e-9 in p0_selftest.py, and to the independent
re-implementation kf_gap/check/clib.py:kfg_log_e):
  split (registered, same as rule S v3): row index t with (t mod 8) < 2 -> D0, else D1;
  from D0 only:  Emp  = (c0 + 1/2) / (n0 + 128)                       (add-1/2 joint law on the 256 cells)
                 Prod = pa x pb,  pa = (c0_u + 1/2) / (n0 + 8), pb = (c0_v + 1/2) / (n0 + 8)
                 Qhat_l = l Emp + (1 - l) Prod,   l in {0.1, 0.3, 0.5, 0.8}
  E = mean_l prod_{t in D1} Qhat_l(x_t) / prod_{t in D1} phat_a(u_t) phat_b(v_t)   (phat = D1 marginal MLEs)
  log E is returned.  ALARM iff log E >= ln(1 / alpha_KF), alpha_KF = 1e-3.
Validity of the threshold: every Qhat_l is a strictly positive law that depends on D0 only, and the D1 product MLE
maximises the D1 likelihood over product laws, so under ANY i.i.d. product law E_{H0}[E] <= 1 (universal inference,
THEOREM.md Theorem 3) and P(alarm) <= alpha_KF.  The delivered KF's noisy law is not exactly a product law (MI
5.8e-7 .. 2.2e-6 nats/shot), so the false-STOP rate under honest noise is a Monte Carlo statement (p2_kfg_honest.py).
Use: BLOCKING ONLY.  Job A: alarm -> gate STOP.  Job B: alarm on the KF replica -> Job B INVALID.  A blocking rule
cannot raise the reported false-certification probability (THEOREM_v4 proposition 2, monotonicity).
"""
from __future__ import annotations

import math

import numpy as np

KFG_FORMAT = "r6-kfg/1"
LAMBDAS = (0.1, 0.3, 0.5, 0.8)
ALPHA_KF = 1e-3
SPLIT_NUM, SPLIT_DEN = 2, 8
NCELL = 256


def threshold(alpha=ALPHA_KF):
    return math.log(1.0 / float(alpha))


def split_counts(cells, num=SPLIT_NUM, den=SPLIT_DEN):
    """One table (row order) -> (d0, d1) count vectors (256,) with the registered index split."""
    x = np.asarray(cells, dtype=np.int64).ravel()
    if x.size and (x.min() < 0 or x.max() >= NCELL):
        raise ValueError("cell outside 0..255")
    m0 = (np.arange(x.size) % int(den)) < int(num)
    d0 = np.bincount(x[m0], minlength=NCELL).astype(float)
    d1 = np.bincount(x[~m0], minlength=NCELL).astype(float)
    return d0, d1


def _xlx(c, n):
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(c > 0, c * (np.log(np.where(c > 0, c, 1)) - np.log(n[:, None])), 0).sum(1)


def kfg_log_e(d0, d1, lams=LAMBDAS):
    """Vectorised: d0, d1 of shape (T, 256) (or (256,)) -> log E of shape (T,)."""
    d0 = np.atleast_2d(np.asarray(d0, float))
    d1 = np.atleast_2d(np.asarray(d1, float))
    T = d0.shape[0]
    n0, n1 = d0.sum(1), d1.sum(1)
    C0 = d0.reshape(T, 16, 16)
    a0 = (C0.sum(2) + 0.5) / (n0[:, None] + 8)
    b0 = (C0.sum(1) + 0.5) / (n0[:, None] + 8)
    prod = (a0[:, :, None] * b0[:, None, :]).reshape(T, NCELL)
    emp = (d0 + 0.5) / (n0[:, None] + 128)
    C1 = d1.reshape(T, 16, 16)
    den = _xlx(C1.sum(2), n1) + _xlx(C1.sum(1), n1)
    nums = np.stack([(d1 * np.log(l * emp + (1 - l) * prod)).sum(1) for l in lams], 1)
    m = nums.max(1)
    return m + np.log(np.exp(nums - m[:, None]).mean(1)) - den


def kfg_table(cells, alpha=ALPHA_KF, num=SPLIT_NUM, den=SPLIT_DEN):
    """KF-G verdict of one KF table."""
    d0, d1 = split_counts(cells, num, den)
    le = float(kfg_log_e(d0, d1)[0])
    thr = threshold(alpha)
    return dict(format=KFG_FORMAT, N=int(d0.sum() + d1.sum()), n0=int(d0.sum()), n1=int(d1.sum()), log_E=le,
                threshold=thr, alpha_KF=float(alpha), alarm=bool(le >= thr), lambdas=list(LAMBDAS),
                split=[int(num), int(den)])
