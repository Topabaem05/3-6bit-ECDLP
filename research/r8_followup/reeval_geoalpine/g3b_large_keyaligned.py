"""G3b - key-aligned likelihood test for the large verification-filter runs (19-bit t=12,
19-bit t=14, 22-bit t=12, IBM ibm_fez, ripple oracle).

Usage:
  python -I g3b_large_keyaligned.py <external_repo_dir> <out_json> [n_perm] [n_other_keys] [labels,comma,separated]
  (the 22-bit run was computed in parallel chunks by g3c_large22_parallel.py with the same statistic)

Statistic (fixed before computing): S_d = mean over shots of M^2 * Pw_d(u, v), where
Pw_d(u, v) = (1/n) sum_{c in W(u)} F_M(c/n - u/M) F_M(c d/n - v/M) is the noiseless
two-register law of key d restricted to the window W(u) = {c : |c - u n/M| <= 2 n/M}
(Fejer kernel F_M(x) = sin^2(pi M x) / (M^2 sin^2(pi x))). Under independence with uniform
marginals E[M^2 P] ~ 1. The window only changes power; the permutation p-value (shuffle v
against u) is exact for any fixed statistic. Descriptive: rank of the true key among
randomly drawn other keys.
"""
from __future__ import annotations

import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import geo_lib as L  # noqa: E402

RUNS = [("P0-IBM-19bit-t12", "results/_ibm_19bit_t12_counts.json", 262567, 36124, 12, 20),
        ("P0-IBM-19bit-t14", "results/_ibm_19bit_t14_counts.json", 262567, 36124, 14, 20),
        ("P0-IBM-22bit-t12", "results/_ibm_22bit_t12_counts.json", 2098699, 1999171, 12, 23)]


def fejer(M, x):
    s = np.sin(np.pi * x)
    num = np.sin(np.pi * M * x)
    with np.errstate(divide="ignore", invalid="ignore"):
        f = (num * num) / (M * M * s * s)
    return np.where(np.abs(s) < 1e-12, 1.0, f)


class Scorer:
    def __init__(self, u, n, t, w=2.0):
        self.M = 1 << t
        self.n = n
        self.u = u
        half = int(np.ceil(w * n / self.M))
        self.offs = np.arange(-half, half + 1)
        self.c0 = np.rint(u * n / self.M).astype(np.int64)
        # j-side factor depends only on u: cache as float32 (C is recomputed per chunk)
        self.A = np.empty((len(u), len(self.offs)), dtype=np.float32)
        for s in range(0, len(u), 2000):
            C = self._C(s, s + 2000)
            self.A[s:s + 2000] = fejer(self.M, C / n - u[s:s + 2000, None] / self.M)

    def _C(self, a, b):
        return (self.c0[a:b, None] + self.offs[None, :]) % self.n

    def score(self, v, d, chunk=2000):
        M, n = self.M, self.n
        tot = 0.0
        for s in range(0, len(v), chunk):
            C = self._C(s, s + chunk)
            ph = ((C * d) % n) / n
            B = fejer(M, ph - v[s:s + chunk, None] / M)
            tot += float((self.A[s:s + chunk].astype(np.float64) * B).sum())
        return tot * M * M / n / len(v)


def main(repo, out, n_perm=100, n_other=100, labels=None):
    res = {"n_perm": n_perm, "n_other_keys": n_other, "runs": {}}
    for i, (lab, rel, n, d, t, ptw) in enumerate(RUNS):
        if labels and lab not in labels:
            continue
        _, counts = L.load_counts(os.path.join(repo, rel))
        u, v, _ = L.expand_shots(counts, t, ptw)
        sc = Scorer(u, n, t)
        obs = sc.score(v, d)
        rng = np.random.default_rng(2026_1207 + i)
        null = np.array([sc.score(v[rng.permutation(len(v))], d) for _ in range(n_perm)])
        p = (1 + int((null >= obs).sum())) / (1 + n_perm)
        others = rng.choice(np.arange(1, n), size=n_other, replace=False)
        others = others[others != d]
        so = np.array([sc.score(v, int(k)) for k in others])
        rank = 1 + int((so > obs).sum())
        # window mass check for the noiseless law: average sum over window of F_M for the j side
        res["runs"][lab] = dict(N=int(len(u)), n=n, d=d, t=t, window_c=int(len(sc.offs)),
                                S_true=obs, null_mean=float(null.mean()), null_sd=float(null.std()),
                                p_perm=p, other_keys_mean=float(so.mean()), other_keys_sd=float(so.std()),
                                rank_true_among=f"{rank}/{len(so) + 1}",
                                mean_j_window_mass=float(sc.A.sum(1).mean()))
        print(lab, res["runs"][lab], flush=True)
    json.dump(res, open(out, "w"), indent=1)


if __name__ == "__main__":
    a = sys.argv
    main(a[1], a[2], int(a[3]) if len(a) > 3 else 100, int(a[4]) if len(a) > 4 else 100,
         a[5].split(",") if len(a) > 5 else None)
