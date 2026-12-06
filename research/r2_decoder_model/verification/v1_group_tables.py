#!/usr/bin/env python3
"""v1_group_tables.py - INDEPENDENT re-derivation (adversarial verifier) of R2-F2, R2-F5(part), R2-F6.

Different code path from the researcher's r2_model.py:
  * No Fejer kernel, no eigen-decomposition, no sum over k.
  * The Shor-ECDLP output is computed in the "group-element" picture: after the controlled additions
    the state is (Ma Mb)^-1/2 sum_{x,y} |x>|y>|[x + y d] G>; the inverse QFT (numpy FFT sign e^{-2 pi i})
    is applied to both registers, and the point register (index j = x + y d mod r, start point O) is
    traced out:  P(u,v|d) = sum_j | (Ma Mb)^-1 sum_{x+yd=j} e^{-2 pi i (x u/Ma + y v/Mb)} |^2.
  * Implemented as FFT2 of the 0/1 indicator of each residue class j (shape (r, Ma, Mb)).
Checks:
  (a) agreement with the researcher's closed form (imported from ../r2_model.py ONLY for comparison);
  (b) Theorem 1: b-register marginal independent of d (r = 499, 983, m = 4, plus s-multiples);
  (c) dark keys (exactly uniform rows), d* = 619 status, classes of identical rows (exact hashing,
      not the researcher's Gram-matrix tolerance), 1/2/3-run ceilings, alias pairs;
  (d) pigeonhole criterion Ma*Mb > r  ->  no dark key (sharper than Minkowski (Ma-1)(Mb-1) >= r);
      dark counts for every split ma + mb = 12 (r=499) and 13 (r=983) = MCM column of the roadmap;
  (e) mutual information I(d; v) and I(d; (u,v)) for m = 4.
Writes v1_results.json next to this script.
"""
from __future__ import annotations

import json
import math
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "v1_results.json")
PKG = {11: 7, 59: 37, 113: 73, 241: 173, 499: 317, 983: 619}


def group_table(r: int, d: int, ma: int, mb: int) -> np.ndarray:
    Ma, Mb = 1 << ma, 1 << mb
    x = np.arange(Ma)[:, None]
    y = np.arange(Mb)[None, :]
    j = (x + y * d) % r                                   # (Ma, Mb) residue class of each (x, y)
    Z = np.zeros((r, Ma, Mb), dtype=np.complex128)
    Z[j, np.broadcast_to(x, j.shape), np.broadcast_to(y, j.shape)] = 1.0
    A = np.fft.fft2(Z, axes=(1, 2)) / (Ma * Mb)
    return (np.abs(A) ** 2).sum(axis=0)                   # P[u, v]


def all_tables(r, ma, mb):
    return np.stack([group_table(r, d, ma, mb).ravel() for d in range(1, r)])


def classes_exact(T, tol=1e-10):
    """Group identical rows: L-infinity distance < tol (rows are O(1/C), float error ~1e-15),
    union-find over all pairs (chunked broadcasting; independent of the researcher's L2/Gram method)."""
    n = T.shape[0]
    parent = list(range(n))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a
    for i0 in range(0, n, 64):
        blk = T[i0:i0 + 64]
        D = np.max(np.abs(blk[:, None, :] - T[None, :, :]), axis=2)
        ii, jj = np.nonzero(D < tol)
        for a, b in zip(ii + i0, jj):
            ra, rb = find(int(a)), find(int(b))
            if ra != rb:
                parent[ra] = rb
    roots = [find(i) for i in range(n)]
    lab = {}
    cls = np.array([lab.setdefault(x, len(lab)) for x in roots], dtype=np.int64)
    return cls, len(lab)


def entropy_rows(T):
    with np.errstate(divide="ignore", invalid="ignore"):
        L = np.where(T > 0, np.log(T), 0.0)
    return -(T * L).sum(axis=1)


def main():
    t0 = time.time()
    res = {"script": "v1_group_tables.py"}
    # ---------- (a) agreement with researcher's closed form ----------
    sys.path.insert(0, os.path.dirname(HERE))
    import r2_model as Rm  # comparison only
    agree = {}
    for r, ma, mb, ds in ((11, 4, 4, range(1, 11)), (59, 4, 4, (37, 1, 58)), (499, 4, 4, (317, 1, 2, 250)),
                          (983, 4, 4, (619, 1, 37)), (499, 8, 4, (317, 5)), (983, 9, 4, (619, 3))):
        mx = 0.0
        for d in ds:
            G = group_table(r, d, ma, mb)
            C = Rm.joint_P(r, d, 1 << ma, 1 << mb)
            mx = max(mx, float(np.max(np.abs(G - C))))
        agree[f"r={r},ma={ma},mb={mb}"] = mx
    res["a_maxabs_group_vs_researcher_closed_form"] = agree
    print("(a)", agree, flush=True)

    # ---------- (b)(c)(e) symmetric m=4 ----------
    res["m4"] = {}
    for r in (11, 59, 113, 241, 499, 983):
        T = all_tables(r, 4, 4)                       # (r-1, 256), row d-1, col u*16+v
        C = 256
        ent = {}
        Pv = T.reshape(r - 1, 16, 16).sum(axis=1)     # b-register marginal (sum over u)
        ent["b_marginal_max_dev_across_d"] = float(np.max(np.abs(Pv - Pv[0])))
        ent["b_marginal_max_dev_from_1/16"] = float(np.max(np.abs(Pv - 1 / 16)))
        uni = np.max(np.abs(T * C - 1.0), axis=1) < 1e-9
        dark = [d for d in range(1, r) if uni[d - 1]]
        ent["n_dark"] = len(dark)
        ent["frac_dark"] = len(dark) / (r - 1)
        ent["min_nonuniform_row_maxdev_x_C"] = float(np.min(np.max(np.abs(T * C - 1.0), axis=1)[~uni])) if (~uni).any() else None
        cls, ncls = classes_exact(T)
        ent["n_classes"] = ncls
        sizes = np.bincount(cls)
        ent["n_keys_in_nonsingleton_signal_classes"] = int(sum(s for c_, s in enumerate(sizes) if s > 1 and not uni[np.nonzero(cls == c_)[0][0]]))
        for name, mults in (("1run", (1,)), ("2run_1_16", (1, 16)), ("3run_1_8_64", (1, 8, 64))):
            sig = [tuple(int(cls[(s * d) % r - 1]) for s in mults) for d in range(1, r)]
            ent[f"ceiling_{name}"] = len(set(sig)) / (r - 1)
            ds = PKG[r]
            ent[f"dstar_unique_{name}"] = sum(1 for z in sig if z == sig[ds - 1]) == 1
        ds = PKG[r]
        ent["dstar"] = ds
        ent["dstar_multiples_dark"] = {str(s): bool(uni[(s * ds) % r - 1]) for s in (1, 8, 16, 64)}
        # (e) mutual information, uniform prior on d
        Hc = entropy_rows(T)
        Pm = T.mean(axis=0)
        Hm = float(-(Pm[Pm > 0] * np.log(Pm[Pm > 0])).sum())
        ent["I_d_uv_nats"] = Hm - float(Hc.mean())
        Pvm = Pv.mean(axis=0)
        ent["I_d_v_nats"] = float(-(Pvm * np.log(Pvm)).sum()) - float(entropy_rows(Pv).mean())
        res["m4"][str(r)] = ent
        print("m4", r, json.dumps(ent), flush=True)

    # analytic count check for r > 450: 2 * #coprime pairs in [1,15]^2 = 286 signal keys
    cop = sum(1 for a in range(1, 16) for b in range(1, 16) if math.gcd(a, b) == 1)
    res["analytic_signal_keys_r_gt_450"] = 2 * cop

    # ---------- (b') Theorem 1 with the public multiples s for the b-register (marginal of [s]Q run) ----------
    # run s uses key s*d; marginal of key s*d is the marginal of some other key -> covered by (b) over all d.

    # ---------- (d) splits ma+mb = MCM per run of the roadmap ----------
    res["mcm_splits"] = {}
    for r, tot in ((499, 12), (983, 13), (241, 11), (113, 10), (59, 9)):
        rows = {}
        for ma in range(1, tot):
            mb = tot - ma
            Ma, Mb = 1 << ma, 1 << mb
            sig = set()
            for lp in range(1, Mb):
                inv = pow(lp, r - 2, r)
                for l in range(-(Ma - 1), Ma):
                    if l:
                        sig.add((-l * inv) % r)
            rows[f"{ma}+{mb}"] = {"n_dark_analytic": r - 1 - len(sig - {0}), "MaMb>r": Ma * Mb > r}
        res["mcm_splits"][f"r={r},ma+mb={tot}"] = rows
        print("splits", r, tot, {k: v["n_dark_analytic"] for k, v in rows.items()}, flush=True)
    # numeric spot check of the (8,4) and (9,4) tables: no uniform row
    for r, ma, mb in ((499, 8, 4), (983, 9, 4)):
        tt = time.time()
        mx_min = np.inf
        for d in range(1, r):
            G = group_table(r, d, ma, mb)
            mx_min = min(mx_min, float(np.max(np.abs(G * (1 << (ma + mb)) - 1.0))))
        res[f"numeric_min_row_maxdev_x_C_r={r},ma={ma},mb={mb}"] = mx_min
        print(f"numeric r={r} ({ma},{mb}): min over d of max|C P - 1| = {mx_min:.4g}  ({time.time()-tt:.1f}s)", flush=True)
    res["elapsed_s"] = time.time() - t0
    with open(OUT, "w") as f:
        json.dump(res, f, indent=1)


if __name__ == "__main__":
    main()
