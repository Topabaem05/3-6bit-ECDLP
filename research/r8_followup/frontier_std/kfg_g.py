"""kfg_g.py -- KF-G (campaign v4.1, H-D6 item 1) generalised to 2^ma x 2^mb cells.

Registered r = 11 definition (w13_campaign_v4_1/protocol/kfg_v41.py, 16 x 16):
  split t mod 8 < 2 -> D0; from D0 only: Emp = (c0 + 1/2)/(n0 + ncell/2), Prod = pa x pb with
  pa = (c0_u + 1/2)/(n0 + Ma/2), pb = (c0_v + 1/2)/(n0 + Mb/2); Qhat_l = l Emp + (1 - l) Prod, l in {0.1, 0.3, 0.5, 0.8};
  E = mean_l prod_{D1} Qhat_l / prod_{D1} phat_a phat_b (D1 marginal MLEs); ALARM iff log E >= ln(1/alpha_KF), 1e-3.
For (4, 4) the add-1/2 denominators are n0 + 128 and n0 + 8, i.e. the registered module exactly (t0_selftest checks
|d log E| on random and simulated tables).  Validity (universal inference) holds for any cell count: every Qhat_l is a
positive law fitted on D0 only and the denominator is the D1 product MLE, so P(alarm) <= alpha_KF under any i.i.d.
product law.  Blocking only.
"""
from __future__ import annotations

import math

import numpy as np

LAMBDAS = (0.1, 0.3, 0.5, 0.8)
ALPHA_KF = 1e-3


def threshold(alpha=ALPHA_KF):
    return math.log(1.0 / float(alpha))


def _xlx(c, n):
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(c > 0, c * (np.log(np.where(c > 0, c, 1)) - np.log(n[:, None])), 0).sum(1)


def kfg_log_e(d0, d1, ma=4, mb=4, lams=LAMBDAS):
    Ma, Mb = 1 << ma, 1 << mb
    n = Ma * Mb
    d0 = np.atleast_2d(np.asarray(d0, float))
    d1 = np.atleast_2d(np.asarray(d1, float))
    T = d0.shape[0]
    n0, n1 = d0.sum(1), d1.sum(1)
    C0 = d0.reshape(T, Ma, Mb)
    a0 = (C0.sum(2) + 0.5) / (n0[:, None] + Ma / 2)
    b0 = (C0.sum(1) + 0.5) / (n0[:, None] + Mb / 2)
    prod = (a0[:, :, None] * b0[:, None, :]).reshape(T, n)
    emp = (d0 + 0.5) / (n0[:, None] + n / 2)
    C1 = d1.reshape(T, Ma, Mb)
    den = _xlx(C1.sum(2), n1) + _xlx(C1.sum(1), n1)
    nums = np.stack([(d1 * np.log(l * emp + (1 - l) * prod)).sum(1) for l in lams], 1)
    m = nums.max(1)
    return m + np.log(np.exp(nums - m[:, None]).mean(1)) - den
