#!/usr/bin/env python3
"""s0_validate_model.py - executable validation of the 'correct' Shor-ECDLP measurement model.

(1) Curve facts for the M2/M4 and M5 curves used by the track (order, generator order, [d*]G).
(2) Full-register (coherent inverse QFT) state-vector simulation on the ACTUAL curve points of
    E(F_7) (r=11, Ma=Mb=16) and E(F_61) (r=59, Ma=Mb=16): compare with the closed form
    P(u,v|d) = (1/r) sum_k F(k/r-u/Ma) F(kd/r-v/Mb).
(3) Semiclassical (Griffiths-Niu, one recycled control qubit, feed-forward) branch-exact
    simulation on the actual curve points: E(F_7) m=4 (256 branches) and E(F_61) m=6 (4096 branches).
    Also: start point G instead of O gives the same distribution.
(4) The physics sampler (k ~ U, u|k, v|kd) vs the exact table (chi-square / TVD).
(5) FFT per-sample likelihood vs direct matrix computation.
Writes results_s0.json.
"""
from __future__ import annotations

import json
import math
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import r2_model as R  # noqa: E402

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results_s0.json")


def curve_group(a, b, p, G):
    pts = R.ec_points(a, b, p)
    order = len(pts)
    # order of G
    k, P = 1, G
    while P is not None:
        P = R.ec_add(P, G, a, p)
        k += 1
    return pts, order, k


def point_perm(pts, T, a, p):
    """perm[i] = index of pts[i] + T."""
    idx = {P: i for i, P in enumerate(pts)}
    return np.array([idx[R.ec_add(P, T, a, p)] for P in pts], dtype=np.int64)


def coherent_full_qft(pts, a, p, G, Q, m, start=None):
    M = 1 << m
    n = len(pts)
    idx = {P: i for i, P in enumerate(pts)}
    st = np.zeros((M, M, n), dtype=np.complex128)
    st[:, :, idx[start]] = 1.0 / M
    for reg, base in ((0, G), (1, Q)):
        for j in range(m):
            perm = point_perm(pts, R.ec_mul(1 << j, base, a, p), a, p)
            sel = ((np.arange(M) >> j) & 1).astype(bool)
            if reg == 0:
                sub = st[sel]
                new = np.empty_like(sub)
                new[:, :, perm] = sub
                st[sel] = new
            else:
                sub = st[:, sel]
                new = np.empty_like(sub)
                new[:, :, perm] = sub
                st[:, sel] = new
    # inverse QFT on both registers: out[y] = (1/sqrt M) sum_x e^{-2 pi i x y / M} in[x]
    st = np.fft.fft(st, axis=0) / math.sqrt(M)
    st = np.fft.fft(st, axis=1) / math.sqrt(M)
    return np.sum(np.abs(st) ** 2, axis=2)  # P[u, v]


def semiclassical(pts, a, p, G, Q, m, start=None):
    """Griffiths-Niu semiclassical inverse QFT with ONE control qubit, measured/reset 2m times.
    Step s of a register applies controlled-add [2^{m-1-s}]base, phase -sum_{t<s} c_t pi/2^{s-t},
    H, measure -> bit s (LSB first). Branch-exact: returns P[u, v]."""
    M = 1 << m
    n = len(pts)
    idx = {P: i for i, P in enumerate(pts)}
    psi0 = np.zeros(n, dtype=np.complex128)
    psi0[idx[start]] = 1.0
    branches = [(0, 0, psi0)]  # (u_bits, v_bits, unnormalised point-register amplitude)
    for reg, base in ((0, G), (1, Q)):
        perms = [point_perm(pts, R.ec_mul(1 << (m - 1 - s), base, a, p), a, p) for s in range(m)]
        for s in range(m):
            nb = []
            for (ub, vb, psi) in branches:
                hist = ub if reg == 0 else vb
                th = 0.0
                for t in range(s):
                    if (hist >> t) & 1:
                        th -= math.pi / (1 << (s - t))
                Upsi = np.empty_like(psi)
                Upsi[perms[s]] = psi
                ph = np.exp(1j * th)
                b0 = 0.5 * (psi + ph * Upsi)
                b1 = 0.5 * (psi - ph * Upsi)
                if reg == 0:
                    nb.append((ub, vb, b0))
                    nb.append((ub | (1 << s), vb, b1))
                else:
                    nb.append((ub, vb, b0))
                    nb.append((ub, vb | (1 << s), b1))
            branches = nb
    P = np.zeros((M, M))
    for ub, vb, psi in branches:
        P[ub, vb] += float(np.vdot(psi, psi).real)
    return P


def tvd(P, Qd):
    return 0.5 * float(np.abs(P - Qd).sum())


def main():
    t0 = time.time()
    res = {"script": "s0_validate_model.py"}

    # ---------------- (1) curve facts ----------------
    curves = {
        "E(F_7) M2/M4": dict(a=2, b=6, p=7, G=(1, 3), d=7, Q_roadmap=(5, 6), Q_qasm=(3, 2)),
        "E(F_17) M5": dict(a=2, b=2, p=17, G=(5, 1), d=13),
        "E(F_31) M5": dict(a=1, b=3, p=31, G=(1, 6), d=24),
        "E(F_61) M5": dict(a=2, b=5, p=61, G=(0, 26), d=37, Q_roadmap=(25, 53)),
    }
    cf = {}
    for name, c in curves.items():
        pts, order, ordG = curve_group(c["a"], c["b"], c["p"], c["G"])
        Qd = R.ec_mul(c["d"], c["G"], c["a"], c["p"])
        ent = {"#E": order, "ord(G)": ordG, "[d*]G": list(Qd) if Qd else None, "d*": c["d"]}
        if "Q_roadmap" in c:
            ent["Q_roadmap"] = list(c["Q_roadmap"])
            ent["Q_roadmap == [d*]G"] = (tuple(c["Q_roadmap"]) == Qd)
            # discrete log of the roadmap Q
            for k in range(1, ordG):
                if R.ec_mul(k, c["G"], c["a"], c["p"]) == tuple(c["Q_roadmap"]):
                    ent["log_G(Q_roadmap)"] = k
        cf[name] = ent
    res["curves"] = cf

    # ---------------- (2)+(3) circuit-level simulations on actual curve points ----------------
    sims = {}
    for name, a, b, p, G, d, m in [("E(F_7)", 2, 6, 7, (1, 3), 7, 4), ("E(F_61)", 2, 5, 61, (0, 26), 37, 4),
                                   ("E(F_61)_m6", 2, 5, 61, (0, 26), 37, 6)]:
        pts = R.ec_points(a, b, p)
        r = len(pts)
        Q = R.ec_mul(d, G, a, p)
        M = 1 << m
        Pf = R.joint_P(r, d, M, M)
        ent = {"r": r, "d": d, "m": m}
        if m <= 4:
            Pc = coherent_full_qft(pts, a, p, G, Q, m, start=None)
            ent["coherent_fullQFT_vs_formula_TVD"] = tvd(Pc, Pf)
        Ps = semiclassical(pts, a, p, G, Q, m, start=None)
        ent["semiclassical_vs_formula_TVD"] = tvd(Ps, Pf)
        Pg = semiclassical(pts, a, p, G, Q, m, start=G)
        ent["semiclassical_start_G_vs_formula_TVD"] = tvd(Pg, Pf)
        ent["sum_P"] = float(Ps.sum())
        # contrast: the joint distribution does depend on d
        dd = (d % (r - 1)) + 1
        ent[f"TVD(P_d, P_d') for d'={dd}"] = tvd(Pf, R.joint_P(r, dd, M, M))
        # and the b-marginal does not
        ent["max |P_b(v|d) - P_b(v|d')|"] = float(np.abs(Pf.sum(0) - R.joint_P(r, dd, M, M).sum(0)).max())
        sims[name] = ent
    # E(F_7): the roadmap's Q=(5,6) is [8]G, so its outcome distribution is that of d=8, not d=7
    pts7 = R.ec_points(2, 6, 7)
    P_q56 = semiclassical(pts7, 2, 7, (1, 3), (5, 6), 4)
    sims["E(F_7)_Q=(5,6)"] = {
        "TVD_vs_formula_d=8": tvd(P_q56, R.joint_P(11, 8, 16, 16)),
        "TVD_vs_formula_d=7": tvd(P_q56, R.joint_P(11, 7, 16, 16)),
    }
    res["circuit_level"] = sims

    # ---------------- (4) sampler vs table ----------------
    rng = np.random.default_rng(20261206)
    r, d, m = 59, 37, 6
    M = 1 << m
    S = R.KSampler(r, M, M)
    n = 2_000_000
    u, v = S.sample(d, n, rng)
    emp = np.bincount(u * M + v, minlength=M * M) / n
    Pt = R.joint_P(r, d, M, M).ravel()
    exp_tvd = 0.5 * np.sum(np.sqrt(2 * Pt * (1 - Pt) / (math.pi * n)))  # E|N(0,var)| summed
    chi2 = float(np.sum((emp * n - Pt * n) ** 2 / (Pt * n)))
    from scipy.stats import chi2 as chi2dist
    res["sampler_check"] = {
        "r": r, "d": d, "m": m, "n": n, "TVD_emp_vs_exact": tvd(emp, Pt),
        "expected_TVD_from_shot_noise_only": float(exp_tvd),
        "chi2": chi2, "dof": M * M - 1, "chi2_pvalue": float(chi2dist.sf(chi2, M * M - 1)),
    }

    # ---------------- (5) FFT likelihood vs direct ----------------
    fchk = {}
    for r, m in [(113, 7), (983, 10)]:
        M = 1 << m
        L = R.FFTLikelihood(r, M, M)
        S = R.KSampler(r, M, M)
        u, v = S.sample(R.PACKAGE_KEYS[r], 300, rng)
        Pfft = L.prob(u, v)
        A = R.kernel_matrix(r, M)
        B = R.kernel_matrix(r, M)
        k = np.arange(r)
        dlist = [1, 2, R.PACKAGE_KEYS[r], r - 1] + list(rng.integers(1, r, 6))
        mx = 0.0
        for dd in dlist:
            direct = (A[:, u] * B[(k * dd) % r][:, v]).sum(axis=0) / r
            mx = max(mx, float(np.max(np.abs(Pfft[:, dd - 1] - direct) / direct)))
        fchk[f"r={r},m={m}"] = {"max_rel_err_fft_vs_direct": mx, "n_samples": 300, "n_d_checked": len(dlist)}
    res["fft_check"] = fchk
    res["elapsed_s"] = time.time() - t0
    with open(OUT, "w") as f:
        json.dump(res, f, indent=2, default=str)
    print(json.dumps(res, indent=2, default=str))


if __name__ == "__main__":
    main()
