"""d5_sensitivity.py -- exact (no sampling) sensitivity of the order guard (A0.1) and of KF-G to drift.

Order guard.  For independent rows with laws q_0..q_{N-1} on an alphabet (x: 256 cells, u, v: 16 values):
  E[A]  = sum_{t>=1} <q_t, q_{t-1}>,     E[E_y] = ( ||sum_t q_t||^2 - sum_t ||q_t||^2 ) / N
  expected excess  Delta = E[A] - E[E_y],   slack  S = 8 sqrt(E[E_y] + 1) + 0.01 N.
The guard flags iff A > E_y + S; with Delta / S well below 1 a flag needs a fluctuation of many standard deviations
(the guard is calibrated so that i.i.d. rows almost never flag).  Patterns: a single jump at half the table
(Delta ~ N/4 ||P1 - P2||^2, the maximum over jump positions), D0/D1-aligned alternation (rows t mod 8 < 2 at P1,
Delta ~ N/16 ||P1 - P2||^2) and a linear drift P1 -> P2.  Every role (targets, KF, CAL) and every bad law of the
list, against K-median.
KF-G.  Its e-value is an average of likelihood ratios against the best product law fitted on D1, so for i.i.d. D1
rows its expected log-growth is at most n1 * I(P) (mutual information of the D1 law; the D0 fit only lowers it).
A mixture of two noise levels inside D1 creates key-free dependence I(a P1 + (1 - a) P2) > 0.  We report n1 * I
against ln(1/alpha_KF) = 6.91 (necessary, not sufficient, for an alarm) and the D0/D1-aligned case (D1 is
homogeneous, so KF-G sees only the intrinsic MI of the D1 law).
Run: OMP_NUM_THREADS=2 python -I -B d5_sensitivity.py
"""
import math
import os
import sys
import time

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402

import driftlib as D  # noqa: E402
from d2_extreme import tls_control  # noqa: E402

US = 1e-6


def marg(P, which):
    P = np.asarray(P).reshape(16, 16)
    return P.ravel() if which == "x" else (P.sum(1) if which == "u" else P.sum(0))


def guard_excess(rows_laws, N):
    """rows_laws: (N, M) per-row laws.  Returns (Delta, slack, E)."""
    Q = rows_laws
    EA = float((Q[1:] * Q[:-1]).sum())
    tot = Q.sum(0)
    EE = float((tot @ tot - (Q * Q).sum()) / N)
    S = 8 * math.sqrt(EE + 1) + 0.01 * N
    return EA - EE, S, EE


def patterns(P1, P2, N):
    t = np.arange(N)
    out = {}
    jump = np.where(t[:, None] < N // 2, P1[None, :], P2[None, :])
    alt = np.where((t % 8 < 2)[:, None], P1[None, :], P2[None, :])
    lam = (t / (N - 1))[:, None]
    lin = (1 - lam) * P1[None, :] + lam * P2[None, :]
    for nm, Q in (("jump_half", jump), ("d0d1_alternation", alt), ("linear", lin)):
        dlt, S, E = guard_excess(Q, N)
        out[nm] = dict(Delta=dlt, slack=S, ratio=dlt / S)
    return out


def mi(P):
    P = np.asarray(P, float).reshape(16, 16)
    a, b = P.sum(1), P.sum(0)
    with np.errstate(divide="ignore", invalid="ignore"):
        t = np.where(P > 0, P * (np.log(P) - np.log(a[:, None] * b[None, :])), 0.0)
    return float(t.sum())


def main():
    t0 = time.time()
    bad = {"x2": D.scaled(2), "x3": D.scaled(3), "ro_6pct": dict(D.BASE, e_ro=0.06),
           "tlsc20": tls_control(20 * US), "tlsc5": tls_control(5 * US), "tlsc1": tls_control(1 * US),
           "e10_0.5": dict(D.BASE, e01=0.015, e10=0.5), "e01_0.4": dict(D.BASE, e01=0.4, e10=0.015), "e01_0.6": dict(D.BASE, e01=0.6, e10=0.015),
           "x12": D.scaled(12)}
    good = D.law_set(D.BASE)
    sets = dict(zip(bad, D.law_grid(list(bad.values()), None, procs=2)))
    guard = {}
    for bn, L in sets.items():
        row = {}
        for c in D.CIRC_ORDER:
            N = 2048 if c in ("CALC", "CALD") else 8192
            per = {}
            for which in ("x", "u", "v"):
                P1, P2 = marg(good[c], which), marg(L[c], which)
                per[which] = dict(l2sq=float(((P1 - P2) ** 2).sum()), **{k: v["ratio"] for k, v in
                                                                         patterns(P1, P2, N).items()})
            row[c] = dict(max_ratio={p: max(per[w][p] for w in per) for p in ("jump_half", "d0d1_alternation",
                                                                                "linear")},
                          l2sq_x=per["x"]["l2sq"], tvd=D.W8L.tvd(good[c], L[c]))
        tg = [row[f"d{d}"] for d in D.KEYS]
        guard[bn] = dict(per_circuit=row,
                         targets_max_ratio={p: max(r["max_ratio"][p] for r in tg) for p in tg[0]["max_ratio"]},
                         kf_max_ratio=row["KF"]["max_ratio"],
                         cal_max_ratio={p: max(row[c]["max_ratio"][p] for c in ("CALA", "CALB", "CALC", "CALD"))
                                        for p in tg[0]["max_ratio"]})
    kfg = {}
    n1 = 6144
    for bn, L in sets.items():
        r = dict(mi_good=mi(good["KF"]), mi_bad=mi(L["KF"]))
        for a in (0.1, 0.25, 0.5):
            r[f"mi_mix_{a}"] = mi(a * L["KF"] + (1 - a) * good["KF"])
        r["n1_times_max_mi"] = n1 * max(v for k, v in r.items() if k.startswith("mi"))
        r["necessary_for_alarm"] = math.log(1e3)
        # rule-S E_I on the KF uses the same split; targets are strongly dependent anyway
        kfg[bn] = r
    out = dict(order_guard=guard, kf_g=kfg, seconds=time.time() - t0,
               note="ratio = expected excess / slack of (A0.1); exact for independent rows; >~1 needed to flag")
    D.dumpj(out, os.path.join(D.OUT, "d5_sensitivity.json"))
    for bn in sets:
        g = guard[bn]
        print(f"{bn:9s} OG ratio targets {g['targets_max_ratio']['jump_half']:.3f}/{g['targets_max_ratio']['d0d1_alternation']:.3f}"
              f" KF {g['kf_max_ratio']['jump_half']:.3f} CAL {g['cal_max_ratio']['jump_half']:.3f}/{g['cal_max_ratio']['d0d1_alternation']:.3f}"
              f" | KF n1*MI {kfg[bn]['n1_times_max_mi']:.3f} (mix0.5 {n1 * kfg[bn]['mi_mix_0.5']:.3f}, bad {n1 * kfg[bn]['mi_bad']:.3f})")
    print("seconds", round(out["seconds"], 1))


if __name__ == "__main__":
    main()
