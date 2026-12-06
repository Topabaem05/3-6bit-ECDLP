#!/usr/bin/env python3
"""v4_fourier_form.py - adversarial verifier: third independent construction of P(u,v|d) (sparse Fourier
form, the formula behind the dark-key theorem) used for the large registers the researcher only estimated
or computed with FFT likelihoods.

  P(u,v|d) = sum_{(l,l') : |l|<Ma, |l'|<Mb, l + l' d = 0 mod r} w_l w'_l' exp(-2 pi i (l u/Ma + l' v/Mb)),
  w_l = (Ma - |l|)/Ma^2.   Implemented as ONE inverse-FFT2 of a sparse (Ma, Mb) array per key.

Checks: (i) agreement with the v1 group-element table (m=4, r=499, 983; (8,4) r=499);
        (ii) I(d;(u,v)) for (r,m) = (499,9), (983,10) [researcher: 4.59, 5.29 nats/shot] and m=4;
        (iii) KL_min(d*) for (499,9), (983,10) [researcher: 8.20, 9.51] and (499,(8,4)), (983,(9,4))
              [researcher s5: 1.454, 1.465];
        (iv) asymptotic consistency of the per-shot rounding/voting decoder at m=4
              [researcher: 30/58 keys at r=59, 14 keys for r >= 113].
Writes v4_results.json.
"""
from __future__ import annotations

import json
import math
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from v1_group_tables import group_table  # noqa: E402

OUT = os.path.join(HERE, "v4_results.json")
PKG = {11: 7, 59: 37, 113: 73, 241: 173, 499: 317, 983: 619}


def fourier_table(r, d, ma, mb):
    Ma, Mb = 1 << ma, 1 << mb
    A = np.zeros((Ma, Mb))
    for lp in range(-(Mb - 1), Mb):
        l0 = (-lp * d) % r
        for l in range(l0 - ((l0 + Ma - 1) // r + 1) * r, Ma, r):
            if -Ma < l < Ma:
                A[l % Ma, lp % Mb] += (Ma - abs(l)) * (Mb - abs(lp)) / (Ma * Ma * Mb * Mb)
    # sum_{l,l'} A[l,l'] e^{-2 pi i (l u/Ma + l' v/Mb)} = Ma*Mb * ifft2(conj) ... use fft2 directly
    P = np.fft.fft2(A).real
    return P


def main():
    t0 = time.time()
    res = {"script": "v4_fourier_form.py"}
    # (i) agreement
    agr = {}
    for r, ma, mb, ds in ((499, 4, 4, (317, 1, 2, 77)), (983, 4, 4, (619, 5)), (499, 8, 4, (317, 9)), (59, 6, 6, (37,))):
        agr[f"r={r},({ma},{mb})"] = max(float(np.max(np.abs(fourier_table(r, d, ma, mb) - group_table(r, d, ma, mb)))) for d in ds)
    res["i_maxabs_fourier_vs_group"] = agr
    print("(i)", agr, flush=True)
    # (ii)+(iii)
    out = {}
    for r, ma, mb in ((499, 4, 4), (983, 4, 4), (499, 8, 4), (983, 9, 4), (499, 9, 9), (983, 10, 10)):
        tt = time.time()
        C = (1 << ma) * (1 << mb)
        ds = PKG[r]
        Pst = fourier_table(r, ds, ma, mb)
        Pst = np.maximum(Pst, 1e-300)
        LPst = np.log(Pst)
        Hst = float((Pst * LPst).sum())
        Pm = np.zeros_like(Pst)
        Hsum = 0.0
        kl = np.full(r - 1, np.inf)
        neg = 0.0
        for d in range(1, r):
            P = fourier_table(r, d, ma, mb)
            neg = min(neg, float(P.min()))
            P = np.maximum(P, 1e-300)
            L = np.log(P)
            Pm += P
            Hsum += float(-(P * L).sum())
            if d != ds:
                kl[d - 1] = Hst - float((Pst * L).sum())
        Pm /= (r - 1)
        I = float(-(Pm * np.log(Pm)).sum()) - Hsum / (r - 1)
        out[f"r={r},({ma},{mb})"] = {"I_d_uv_nats": I, "KLmin_dstar": float(kl.min()), "argmin_d": int(np.argmin(kl)) + 1,
                                     "N_cert=tau/KLmin": (math.log(1e6) + math.log(r - 1)) / float(kl.min()) if kl.min() > 1e-12 else None,
                                     "most_negative_P_entry": neg, "elapsed_s": time.time() - tt}
        print("(ii/iii)", r, ma, mb, out[f"r={r},({ma},{mb})"], flush=True)
    res["ii_iii"] = out
    # (iv) voting consistency at m=4
    vote = {}
    for r in (59, 113, 241, 499, 983):
        M = 16
        u = np.arange(M)[:, None]
        v = np.arange(M)[None, :]
        kh = np.rint(u * r / M).astype(int) % r
        wh = np.rint(v * r / M).astype(int) % r
        inv = np.array([0] + [pow(x, r - 2, r) for x in range(1, r)])
        dh = np.where(kh == 0, -1, (wh * inv[kh]) % r)
        dh = np.where(dh == 0, -1, dh).ravel()
        cons = 0
        for d in range(1, r):
            P = group_table(r, d, 4, 4).ravel()
            mass = np.bincount(np.where(dh > 0, dh, 0), weights=P, minlength=r)
            mass[0] = 0
            top = np.argmax(mass)
            cons += int(top == d and np.sum(mass == mass[top]) == 1 and mass[top] > 0)
        vote[str(r)] = cons
    res["iv_vote_consistent_keys_m4"] = vote
    print("(iv)", vote, flush=True)
    res["elapsed_s"] = time.time() - t0
    with open(OUT, "w") as f:
        json.dump(res, f, indent=1)


if __name__ == "__main__":
    main()
