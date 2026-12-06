#!/usr/bin/env python3
"""Independent check of R4-16/17 (curves) and R4-18 (tau_cert), different code path from curves_parameters.py
and tau_cert_analysis.py.

Curves: own affine EC arithmetic; E(F_7) multiples; the roadmap pair (d*=7, Q=(5,6)) tested under BOTH
conventions Q=[d]G and G=[d]Q; M3 curves; M5 enumeration of all (a,b) through (25,53) with #E=59; M6-M9.
tau_cert: recompute 13.81551+ln(r-1); Markov/Bonferroni identity E_H0[exp Lambda(d)] = 1 for the eta-mixture;
Wilks thresholds; and the u<->v register-swap identity P_d(v,u) = P_{d^-1}(u,v), checked by a direct
statevector simulation of the 2-register Shor-ECDLP QPE (numpy FFT on |a,b,[a+bd]G>), not by a formula,
for equal register sizes (4+4) and unequal sizes (4+5).
Run: /Users/topamini/code/양자연구/.venv/bin/python -I v_curves_tau.py   (writes v_curves_tau.json)
"""
from __future__ import annotations
import json, math, pathlib
import numpy as np
from scipy.stats import chi2

HERE = pathlib.Path(__file__).resolve().parent
O = None  # point at infinity


def add(P1, P2, a, p):
    if P1 is O: return P2
    if P2 is O: return P1
    x1, y1 = P1; x2, y2 = P2
    if x1 == x2 and (y1 + y2) % p == 0:
        return O
    if P1 == P2:
        lam = (3 * x1 * x1 + a) * pow(2 * y1, -1, p) % p
    else:
        lam = (y2 - y1) * pow(x2 - x1, -1, p) % p
    x3 = (lam * lam - x1 - x2) % p
    return (x3, (lam * (x1 - x3) - y1) % p)


def mul(k, P, a, p):
    R = O
    for _ in range(k):  # naive repeated addition: deliberately different from double-and-add
        R = add(R, P, a, p)
    return R


def count(a, b, p):
    n = 1
    sq = {}
    for y in range(p):
        sq[y * y % p] = sq.get(y * y % p, 0) + 1
    for x in range(p):
        n += sq.get((x ** 3 + a * x + b) % p, 0)
    return n


def order(P, a, p):
    k, R = 1, P
    while R is not O:
        R = add(R, P, a, p); k += 1
    return k


def shor_dist(r, d, nA, nB):
    """Exact P(u,v) of 2-register Shor ECDLP QPE by statevector simulation (point register indexed by j in Z_r)."""
    A, B = 2 ** nA, 2 ** nB
    psi = np.zeros((A, B, r), dtype=complex)
    for a_ in range(A):
        for b_ in range(B):
            psi[a_, b_, (a_ + b_ * d) % r] = 1.0
    psi /= np.sqrt(A * B)
    # inverse QFT on both registers (numpy ifft with orthonormal norm = QFT^dagger up to convention)
    phi = np.fft.ifft(np.fft.ifft(psi, axis=0, norm="ortho"), axis=1, norm="ortho")
    return (np.abs(phi) ** 2).sum(axis=2)  # P[u, v]


def main():
    res = {}
    # ---- E(F_7)
    a, b, p = 2, 6, 7
    G = (1, 3)
    mults = {k: mul(k, G, a, p) for k in range(1, 12)}
    res["EF7_multiples"] = {str(k): v for k, v in mults.items()}
    res["EF7_#E"] = count(a, b, p)
    res["EF7_ordG"] = order(G, a, p)
    res["EF7_[7]G"] = mul(7, G, a, p)
    res["EF7_(5,6)_is_[k]G"] = [k for k, v in mults.items() if v == (5, 6)]
    res["EF7_[7](5,6)"] = mul(7, (5, 6), a, p)  # convention G = [d]Q ?
    res["EF7_7inv_mod11"] = pow(7, -1, 11)
    res["EF7_qasm_stage_points_for_Q=(3,2)"] = [mul(2 ** s * 7 % 11, G, a, p) for s in (3, 2, 1, 0)]
    # ---- M3
    res["M3_F11"] = {"#E": count(1, 6, 11), "ordG": order((2, 4), 1, 11), "[9]G": mul(9, (2, 4), 1, 11)}
    res["M3_F13"] = {"#E": count(2, 4, 13), "ordG": order((0, 2), 2, 13), "[11]G": mul(11, (0, 2), 2, 13)}
    res["M3_F11_ab_with_#E13"] = [(A_, B_) for A_ in range(11) for B_ in range(11)
                                  if (4 * A_ ** 3 + 27 * B_ ** 2) % 11 and count(A_, B_, 11) == 13]
    res["M3_F13_ab_with_#E17"] = [(A_, B_) for A_ in range(13) for B_ in range(13)
                                  if (4 * A_ ** 3 + 27 * B_ ** 2) % 13 and count(A_, B_, 13) == 17]
    # ---- M5 p=61
    p5, X, Y = 61, 25, 53
    m5 = []
    for A_ in range(p5):
        B_ = (Y * Y - X ** 3 - A_ * X) % p5
        if (4 * A_ ** 3 + 27 * B_ ** 2) % p5 == 0:
            continue
        if count(A_, B_, p5) == 59:
            Gc = mul(pow(37, -1, 59), (X, Y), A_, p5)
            m5.append({"a": A_, "b": B_, "G=[37^-1]Q": Gc, "check_[37]G": mul(37, Gc, A_, p5)})
    res["M5_curves_through_(25,53)_with_#E59"] = m5
    res["M5_workbench_(2,5)_G=(0,26)_[37]G"] = mul(37, (0, 26), 2, 61)
    # ---- M6..M9
    m69 = {}
    for name, (p_, a_, b_, r_, Gx, d_, Qx) in {
        "M6": (127, 5, 9, 113, (0, 3), 73, (34, 85)),
        "M7": (251, 1, 25, 241, (0, 5), 173, (94, 12)),
        "M8": (509, 506, 205, 499, (2, 35), 317, (412, 438)),
        "M9": (1021, 1018, 31, 983, (1, 143), 619, (614, 959)),
    }.items():
        m69[name] = {"#E": count(a_, b_, p_), "r": r_, "ordG": order(Gx, a_, p_),
                     "[d]G==Q": mul(d_, Gx, a_, p_) == Qx}
    res["M6_M9"] = m69
    # ---- tau_cert
    rs = [11, 13, 17, 59, 113, 241, 499, 983]
    res["tau_cert"] = {str(r): round(math.log(1e6) + math.log(r - 1), 4) for r in rs}
    res["ln(1e6)"] = math.log(1e6)
    res["wilks_1dof_alpha1e-6_Lambda"] = chi2.isf(1e-6, 1) / 2
    res["wilks_1dof_bonf_r11_Lambda"] = chi2.isf(1e-6 / 10, 1) / 2
    # Markov identity: sum_x U(x) * pmix_d(x)/U(x) = sum_x pmix_d(x) = 1
    r, nA = 11, 4
    P7 = shor_dist(r, 7, nA, nA)
    eta = 0.9
    U = 1.0 / P7.size
    pm = eta * P7 + (1 - eta) * U
    res["E_H0_exp_Lambda_one_shot_r11_d7"] = float((U * pm / U).sum())
    # swap identity, equal registers
    maxdiff = 0.0
    for d in range(1, r):
        Pd = shor_dist(r, d, nA, nA)
        Pinv = shor_dist(r, pow(d, -1, r), nA, nA)
        maxdiff = max(maxdiff, float(np.abs(Pd.T - Pinv).max()))
    res["swap_identity_4+4_maxdiff_all_d"] = maxdiff
    # with unequal register sizes the swapped histogram has the wrong shape; compare on the common 16x16 marginal
    # of the 4+5 model is not meaningful -> instead check whether ANY key's 4+5 model equals the swapped 5+4 model.
    P45 = shor_dist(r, 7, 4, 5)          # registers (a:4 bits, b:5 bits)
    swapped = P45.T                      # what the decoder would see if it mislabels registers: shape (32,16)
    best = min(float(np.abs(shor_dist(r, k, 5, 4) - swapped).max()) for k in range(1, r))
    res["swap_4+5_best_match_to_5+4_family_maxdiff"] = best
    res["note_4+5"] = ("identity generalises: P_d^(nA,nB)(v,u) = P_{d^-1}^(nB,nA)(u,v). With equal widths the swapped "
                       "data lie exactly in the decoder's own model family (undetectable); with unequal widths a swap "
                       "also exchanges the register widths, so a decoder with fixed widths sees a shape mismatch")
    # sanity: the statevector distribution matches the analytic Fejer form used by R4 (spot check)
    def fejer(n, delta):
        M = 2 ** n
        f = delta - round(delta)
        return 1.0 if abs(f) < 1e-12 else (math.sin(math.pi * M * f) / (M * math.sin(math.pi * f))) ** 2
    an = np.array([[sum(fejer(nA, u / 16 - k / r) * fejer(nA, v / 16 - k * 7 / r) for k in range(r)) / r
                    for v in range(16)] for u in range(16)])
    res["statevector_vs_fejer_formula_maxdiff"] = float(np.abs(an - P7).max())
    (HERE / "v_curves_tau.json").write_text(json.dumps(res, indent=1, default=str))
    print(json.dumps(res, indent=1, default=str))


if __name__ == "__main__":
    main()
