"""rule_v44_guards.py -- blocking guards of campaign v4.4 (defect C6).  ANALYST-SIDE DECISION CODE (pinned by sha256 in the
registration; allow-list member).  Standard library + numpy ONLY; no absolute path; every threshold is a number READ FROM
THE REGISTRATION (`guards_v44` block) and passed in `cfg`; this file contains no calibrated constant.

Every guard is BLOCKING ONLY: a flag can turn `certified = True` into `False` (or a job into INVALID / STOP); no flag can
create a certification, so the per-key bound 9.0e-7 and the campaign bound 9.0e-6 are unchanged (THEOREM_v4_4 Lemma A3.1).

  order_guard   (v3 rule WITHOUT the +0.01 N deadzone: frac = 0.0)   flag iff A > E + z sqrt(E + 1) for x, u or v, where
                A = #adjacent equal rows and E = sum_c c (c - 1) / N = E[A | multiset] under an outcome-independent order.
  R3-SW         WITHIN-TABLE multi-block homogeneity: the N rows (acquisition order) are cut into B contiguous blocks
                (B = 2 halves and B = 4 quarters, sizes floor/ceil(N/B)); homogeneity across the blocks is tested with
                Pearson chi-square statistics of (i) the u marginal (16 classes), (ii) the v marginal (16 classes), (iii) the
                total number of 1-bits among the 8 record bits (collapsed to 9 classes of "number of ones"), (iv) the
                extreme states {u = 15, v = 15, u = 0, v = 0} (4 binary tables).  Flag iff any statistic exceeds its
                registered threshold (chi-square quantile at alpha_SW / #tests, offline; the thresholds are numbers).
  R3-MG         CONTROL-QUBIT EXTREME-MARGINAL COLLAPSE (0 -> 1 discriminator collapse of the recycled control): the 8 per-bit
                1-rates p_i = P(record bit i = 1), their mean, and P(u = 15), P(v = 15) of the FULL table are compared with
                registered honest envelopes (max over the SPEC+ / H8 / H9s honest laws plus a sampling margin).  Flag iff any
                rate exceeds its registered maximum.
Inputs: per-shot cells x = 16 u + v (np.int64), BitArray row order.
"""
from __future__ import annotations

import math

import numpy as np

GUARDS_FORMAT = "r6-guards-v44/1"


# ============================================================================================ order guard (no deadzone)
def order_guard(cells, z_thr, frac):
    """Pre-registered row-order guard.  v4.4 registers frac = 0.0 (the v3 deadzone +0.01 N = +81.9 at N = 8,192 hid
    1-PUB block jumps of excess <= 0.022).  Flag iff A > E + z sqrt(E + 1) + frac N for x, u or v."""
    x = np.asarray(cells, dtype=np.int64)
    N = len(x)
    out = dict(N=int(N), z=float(z_thr), frac=float(frac))
    flag = False
    for name, arr in (("x", x), ("u", x >> 4), ("v", x & 15)):
        A = int(np.count_nonzero(arr[1:] == arr[:-1])) if N > 1 else 0
        c = np.bincount(arr).astype(float) if N else np.zeros(1)
        E = float((c * (c - 1)).sum() / N) if N else 0.0
        thr = E + z_thr * math.sqrt(E + 1.0) + frac * N
        out[name] = dict(A=A, E=E, threshold=thr, flag=bool(A > thr))
        flag = flag or A > thr
    out["flag"] = bool(flag)
    return out


# ============================================================================================ R3-SW
def block_edges(N, B):
    """boundaries of B contiguous blocks of N rows: the first N mod B blocks get ceil(N/B) rows."""
    q, r = divmod(int(N), int(B))
    sizes = [q + 1 if m < r else q for m in range(B)]
    return np.concatenate([[0], np.cumsum(sizes)]).astype(int)


def _onebits(u, v):
    """number of 1-bits among the 8 record bits, 0..8."""
    k = np.zeros(len(u), dtype=np.int64)
    for i in range(4):
        k += (u >> i) & 1
        k += (v >> i) & 1
    return k


def _pearson(table):
    """Pearson chi-square of homogeneity of a (B, C) table of counts; zero-total columns are dropped.  Returns (stat, df)."""
    t = np.asarray(table, dtype=float)
    t = t[:, t.sum(0) > 0]
    B, C = t.shape
    n = t.sum()
    if C < 2 or B < 2 or n <= 0:
        return 0.0, 0
    r = t.sum(1, keepdims=True)
    c = t.sum(0, keepdims=True)
    e = r * c / n
    stat = float(((t - e) ** 2 / e).sum())
    return stat, (B - 1) * (C - 1)


def sw_stats(cells, B):
    """R3-SW statistics for B contiguous blocks: {name: (chi2, df)}."""
    x = np.asarray(cells, dtype=np.int64)
    u, v = x >> 4, x & 15
    ed = block_edges(len(x), B)
    seg = [slice(ed[m], ed[m + 1]) for m in range(B)]
    tu = np.stack([np.bincount(u[s], minlength=16) for s in seg])
    tv = np.stack([np.bincount(v[s], minlength=16) for s in seg])
    k = _onebits(u, v)
    tk = np.stack([np.bincount(k[s], minlength=9) for s in seg])
    out = {"u": _pearson(tu), "v": _pearson(tv), "ones": _pearson(tk)}
    for name, ind in (("u15", u == 15), ("v15", v == 15), ("u0", u == 0), ("v0", v == 0)):
        t2 = np.stack([[int(ind[s].sum()), int((~ind[s]).sum())] for s in seg])
        out[name] = _pearson(t2)
    return out


def block_homogeneity_guard(cells, cfg):
    """R3-SW.  cfg = registration guards_v44["R3_SW"] = {"blocks": [2, 4], "thresholds": {"2": {stat: thr}, "4": {...}}}.
    Returns dict(flag, per_blocks={B: {stat: dict(chi2, df, threshold, flag)}})."""
    res, flag = {}, False
    for B in cfg["blocks"]:
        thr = cfg["thresholds"][str(B)]
        st = sw_stats(cells, int(B))
        row = {}
        for name, (chi2, df) in st.items():
            t = float(thr[name])
            f = bool(chi2 > t)
            row[name] = dict(chi2=chi2, df=int(df), threshold=t, flag=f)
            flag = flag or f
        res[str(B)] = row
    return dict(flag=bool(flag), per_blocks=res)


# ============================================================================================ R3-MG
def mg_stats(cells):
    """R3-MG statistics of the full table: per-bit 1-rates (record bits 0..7 = ca[0..3], cb[0..3]), their mean, P(u = 15),
    P(v = 15)."""
    x = np.asarray(cells, dtype=np.int64)
    n = max(1, len(x))
    u, v = x >> 4, x & 15
    bits = [float(((u >> i) & 1).sum()) / n for i in range(4)] + [float(((v >> i) & 1).sum()) / n for i in range(4)]
    return dict(bit_rates=bits, mean_rate=float(np.mean(bits)), p_u15=float((u == 15).sum()) / n,
                p_v15=float((v == 15).sum()) / n)


def marginal_collapse_guard(cells, cfg, role=None):
    """R3-MG.  cfg = registration guards_v44["R3_MG"] = {"bit_rate_max": [8 numbers], "mean_rate_max": x, "p_u15_max": y,
    "p_v15_max": z[, "kf_p_v15_max": w, "kf_bit_rate_max": [8 numbers]]}.  Flag iff any rate exceeds its registered maximum.  When role == "kf" and
    "kf_p_v15_max" is present (4-axis KF unkeyed cb calibration), p_v15 is checked against kf_p_v15_max; targets and KATs
    always enforce the strict p_v15_max."""
    st = mg_stats(cells)
    reasons = []
    # v4.4.2 (Amendment 2): the KF role only may use its own per-bit envelope `kf_bit_rate_max` (3-level qutrit |2> leakage of the
    # recycled control + 4-axis coherent shifts raise KF cb[0]); targets / KATs / role None always use `bit_rate_max` (unchanged).
    bmax = cfg["kf_bit_rate_max"] if (role == "kf" and "kf_bit_rate_max" in cfg) else cfg["bit_rate_max"]
    for i, (p, m) in enumerate(zip(st["bit_rates"], bmax)):
        if p > float(m):
            reasons.append(f"bit{i}")
    if st["mean_rate"] > float(cfg["mean_rate_max"]):
        reasons.append("mean")
    if st["p_u15"] > float(cfg["p_u15_max"]):
        reasons.append("u15")
    v15_max = float(cfg["kf_p_v15_max"]) if (role == "kf" and "kf_p_v15_max" in cfg) else float(cfg["p_v15_max"])
    if st["p_v15"] > v15_max:
        reasons.append("v15")
    return dict(flag=bool(reasons), reasons=reasons, p_v15_threshold=v15_max, **st)


def all_guards(cells, order_cfg, guards_cfg, role=None):
    """order guard + R3-SW + R3-MG of one table; any_flag blocks certification."""
    og = order_guard(cells, float(order_cfg["z"]), float(order_cfg["frac"]))
    sw = block_homogeneity_guard(cells, guards_cfg["R3_SW"])
    mg = marginal_collapse_guard(cells, guards_cfg["R3_MG"], role=role)
    return dict(order_guard=og, block_homogeneity_guard=sw, marginal_collapse_guard=mg,
                any_flag=bool(og["flag"] or sw["flag"] or mg["flag"]))
