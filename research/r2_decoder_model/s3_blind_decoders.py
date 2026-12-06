#!/usr/bin/env python3
"""s3_blind_decoders.py - Goal 3: truly blind decoders on data from the correct joint model.

For r in {11, 59, 113, 241, 499, 983} (package keys 7, 37, 73, 173, 317, 619) and register sizes
m in {4, ceil(log2 r), ceil(log2 r)+2} (both registers: Ma = Mb = 2^m):
  * exact P(u,v|d) for all d; KL_min(d*) = min_{d != d*} KL(P_d* || P_d); N_cert = tau_cert / KL_min
    (table mode: full KL matrix -> KL_min for every key; FFT mode: rows for d* and 8 random keys)
  * Monte-Carlo success vs shots N for:
      ML      : argmax_d LL(d) over d in [1, r-1] (unique max)
      tau     : declare argmax only if LL(best) - LL(second) >= tau_cert (declared AND correct)
      guard   : tau rule AND LL(best) - LL(uniform) >= tau_cert  (null-hypothesis guard, our addition)
      vote    : per-shot rounding k^=round(u r/Ma), w^=round(v r/Mb), d^=w^ k^-1 mod r, plurality
    for the package key d* and for uniformly random keys (200 trials each)
  * exact asymptotic consistency of the voting decoder (vote mass of d* is the unique maximum?)
  * false-positive rate of the tau rule and of the guard rule on pure-noise (uniform) data.
Inputs to every decoder: outcome samples/counts and the public r only.
Usage: python -I s3_blind_decoders.py [r m] ...   (default: all configurations; --aggregate: only merge parts)
Writes s3_parts/r{r}_m{m}.json and results_s3.json.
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
import r2_model as R  # noqa: E402

PARTS = os.path.join(HERE, "s3_parts")
TABLE_LIMIT = 2.6e8
T_SUCC = 200
GRID_RATIO = 2 ** 0.25


def all_configs():
    out = []
    for r in (11, 59, 113, 241, 499, 983):
        mc = math.ceil(math.log2(r))
        for m in sorted({4, mc, mc + 2}):
            out.append((r, m))
    return out


def n_grid(nmax: int) -> list[int]:
    g, j = set(), 0
    while True:
        n = int(round(GRID_RATIO ** j))
        if n > nmax:
            break
        g.add(n)
        j += 1
    g.add(int(nmax))
    return sorted(g)


KL_ZERO = 1e-12


def ncert_of(kl: float, tau: float):
    return tau / kl if kl > KL_ZERO else "infinite (KLmin = 0 up to rounding: not identifiable)"


def relations(d: int, t: int, r: int) -> list[str]:
    inv = pow(t, r - 2, r)
    rel = []
    if d == (r - t) % r:
        rel.append("-d*")
    if d == inv:
        rel.append("d*^-1")
    if d == (r - inv) % r:
        rel.append("-d*^-1")
    if d == (t + 1) % r or d == (t - 1) % r:
        rel.append("d*+-1")
    return rel


def first_reaching(grid, rates, level):
    for N, x in zip(grid, rates):
        if x >= level:
            return int(N)
    return None


class Acc:
    def __init__(self, G):
        self.ml = np.zeros(G); self.tau_ok = np.zeros(G); self.tau_wrong = np.zeros(G)
        self.guard_ok = np.zeros(G); self.guard_wrong = np.zeros(G); self.vote = np.zeros(G)
        self.n = 0

    def record(self, gi, LL, vc, key, N, logC, tau):
        self.ml[gi] += R.unique_argmax_is(LL, key - 1) if key > 0 else 0
        dh, mg = R.top2_margin(LL)
        dec = mg >= tau
        grd = dec and (LL[dh - 1] + N * logC >= tau)
        if dec:
            if dh == key:
                self.tau_ok[gi] += 1
            else:
                self.tau_wrong[gi] += 1
        if grd:
            if dh == key:
                self.guard_ok[gi] += 1
            else:
                self.guard_wrong[gi] += 1
        v = vc.copy(); v[0] = 0
        if key > 0 and v.max() > 0:
            self.vote[gi] += R.unique_argmax_is(v, key)

    def summary(self, grid):
        n = max(1, self.n)
        d = {k: (getattr(self, k) / n).tolist() for k in ("ml", "tau_ok", "tau_wrong", "guard_ok", "guard_wrong", "vote")}
        d["trials"] = self.n
        d["N"] = list(map(int, grid))
        for k in ("ml", "tau_ok", "guard_ok", "vote"):
            d[f"N50_{k}"] = first_reaching(grid, d[k], 0.5)
            d[f"N90_{k}"] = first_reaching(grid, d[k], 0.9)
        return d


def vote_bins(votes, cells_or_counts, r, weights=None):
    if weights is None:
        vv = votes[cells_or_counts]
        return np.bincount(np.where(vv > 0, vv, 0), minlength=r).astype(float)
    return np.bincount(np.where(votes > 0, votes, 0), weights=weights, minlength=r)


def run_table(r, m, rng, out):
    M = 1 << m
    C = M * M
    tau = R.tau_cert(r)
    dstar = R.PACKAGE_KEYS[r]
    t = time.time()
    Pmat = R.all_joint_P(r, M, M)
    logP = R.plog(np.maximum(Pmat, 1e-300))
    H = (Pmat * logP).sum(axis=1)
    KL = H[:, None] - Pmat @ logP.T
    np.fill_diagonal(KL, np.inf)
    KLmin = KL.min(axis=1)
    argmin = KL.argmin(axis=1) + 1
    mix = Pmat.mean(axis=0)
    I_shot = float(-(mix * np.log(mix)).sum() + H.mean())
    out["kl_time_s"] = time.time() - t
    out["I(d;(u,v))_nats_per_shot"] = I_shot
    out["fano_shots_ln(r-1)/I"] = math.log(r - 1) / I_shot
    out["KLmin_dstar"] = float(KLmin[dstar - 1])
    out["closest_competitor_dstar"] = int(argmin[dstar - 1])
    out["closest_competitor_relation"] = relations(int(argmin[dstar - 1]), dstar, r)
    out["N_cert_dstar=tau/KLmin"] = ncert_of(float(KLmin[dstar - 1]), tau)
    ident = KLmin > KL_ZERO
    out["n_keys_not_identifiable(KLmin<1e-12)"] = int(np.sum(~ident))
    qi = np.quantile(KLmin[ident], [0.0, 0.02, 0.5, 1.0]) if ident.any() else [float("nan")] * 4
    out["KLmin_identifiable_keys"] = {"min": float(qi[0]), "q02": float(qi[1]), "median": float(qi[2]),
                                      "max": float(qi[3]), "N_cert_median": ncert_of(float(qi[2]), tau),
                                      "N_cert_worst_identifiable": ncert_of(float(qi[0]), tau)}
    q = qi
    rel_counts = {}
    for i in range(r - 1):
        for rel in relations(int(argmin[i]), i + 1, r) or ["other"]:
            rel_counts[rel] = rel_counts.get(rel, 0) + 1
    out["closest_competitor_relation_counts_all_keys"] = rel_counts
    out["KL_identifiable_all_keys"] = bool(np.all(KLmin > KL_ZERO))
    logPT = np.ascontiguousarray(logP.T) + math.log(C)   # log(C * P_d): LL relative to the uniform model
    del logP, KL
    votes = R.rounding_votes_table(r, M, M)
    # exact asymptotic voting consistency
    cons = 0
    for key in range(1, r):
        vm = np.bincount(np.where(votes > 0, votes, 0), weights=Pmat[key - 1], minlength=r)
        vm[0] = 0
        cons += R.unique_argmax_is(vm, key)
    out["vote_asymptotically_consistent_keys"] = int(cons)
    vm = np.bincount(np.where(votes > 0, votes, 0), weights=Pmat[dstar - 1], minlength=r); vm[0] = 0
    out["vote_asymptotic_dstar"] = {"consistent": bool(R.unique_argmax_is(vm, dstar)),
                                    "mass_dstar": float(vm[dstar]), "max_other": float(np.max(np.delete(vm, [0, dstar]))),
                                    "valid_vote_mass": float(vm.sum())}
    nmax = int(min(2e7, max(64, 8 * tau / max(float(q[1]), 1e-30))))
    grid = n_grid(nmax)
    logC = 0.0  # table mode accumulates LL relative to uniform already

    def simulate(keys, uniform=False, grid_=grid):
        acc = Acc(len(grid_))
        for key in keys:
            p = np.full(C, 1.0 / C) if uniform else Pmat[key - 1] / Pmat[key - 1].sum()
            cdf = np.cumsum(p); cdf[-1] = 1.0
            LL = np.zeros(r - 1); vc = np.zeros(r); prev = 0
            for gi, N in enumerate(grid_):
                dN = N - prev; prev = N
                if dN * 8 < C:
                    cells = np.minimum(np.searchsorted(cdf, rng.random(dN), side="right"), C - 1)
                    LL += logPT[cells].sum(axis=0)
                    vc += vote_bins(votes, cells, r)
                else:
                    cnt = rng.multinomial(dN, p).astype(float)
                    LL += cnt @ logPT
                    vc += vote_bins(votes, None, r, weights=cnt)
                acc.record(gi, LL, vc, 0 if uniform else key, N, logC, tau)
            acc.n += 1
        return acc.summary(grid_)

    t = time.time()
    out["success_dstar"] = simulate([dstar] * T_SUCC)
    out["success_random_keys"] = simulate(list(rng.integers(1, r, T_SUCC)))
    ncert = tau / max(float(KLmin[dstar - 1]), KL_ZERO)
    fp_grid = sorted({max(1, int(round(ncert * f))) for f in (0.25, 1, 4, 16, 64, 256)} |
                     ({10 ** 5, 10 ** 6, 10 ** 7} if C <= 4096 else set()))
    fp_grid = [n for n in fp_grid if n <= 10 ** 9]
    t_fp = 2000 if C <= 4096 else 300
    fp = simulate([0] * t_fp, uniform=True, grid_=fp_grid)
    out["uniform_noise_FP"] = {"N": fp["N"], "trials": t_fp, "FP_tau_rule": fp["tau_wrong"],
                               "FP_guard_rule": fp["guard_wrong"]}
    out["sim_time_s"] = time.time() - t
    out["grid_nmax"] = nmax


def run_fft(r, m, rng, out):
    M = 1 << m
    C = M * M
    tau = R.tau_cert(r)
    dstar = R.PACKAGE_KEYS[r]
    targets = [dstar] + [int(x) for x in rng.integers(1, r, 8)]
    t = time.time()
    st = R.stream_kl_rows(r, M, M, {1.0: targets}, verbose=True)[1.0]
    KL = st["KL"].copy()
    for i, tg in enumerate(targets):
        KL[i, tg - 1] = np.inf
    KLmin = KL.min(axis=1)
    argmin = KL.argmin(axis=1) + 1
    out["kl_time_s"] = time.time() - t
    out["KLmin_dstar"] = float(KLmin[0])
    out["closest_competitor_dstar"] = int(argmin[0])
    out["closest_competitor_relation"] = relations(int(argmin[0]), dstar, r)
    out["N_cert_dstar=tau/KLmin"] = ncert_of(float(KLmin[0]), tau)
    out["KLmin_targets"] = {str(tg): float(x) for tg, x in zip(targets, KLmin)}
    out["closest_competitor_targets"] = {str(tg): [int(a), relations(int(a), tg, r)] for tg, a in zip(targets, argmin)}
    votes = R.rounding_votes_table(r, M, M)
    cons = {}
    for tg in targets:
        P = R.joint_P(r, tg, M, M).ravel()
        vm = np.bincount(np.where(votes > 0, votes, 0), weights=P, minlength=r); vm[0] = 0
        cons[str(tg)] = bool(R.unique_argmax_is(vm, tg))
        if tg == dstar:
            out["vote_asymptotic_dstar"] = {"consistent": cons[str(tg)], "mass_dstar": float(vm[dstar]),
                                            "max_other": float(np.max(np.delete(vm, [0, dstar]))),
                                            "valid_vote_mass": float(vm.sum())}
    out["vote_asymptotically_consistent_targets"] = cons
    L = R.FFTLikelihood(r, M, M)
    S = R.KSampler(r, M, M)
    nmax = int(min(4096, max(64, 8 * tau / float(KLmin.min()))))
    grid = n_grid(nmax)
    logC = math.log(C)

    def simulate(keys, uniform=False, grid_=grid):
        acc = Acc(len(grid_))
        nm = grid_[-1]
        for key in keys:
            if uniform:
                u = rng.integers(0, M, nm); v = rng.integers(0, M, nm)
            else:
                u, v = S.sample(key, nm, rng)
            cum = np.cumsum(L.loglik(u, v), axis=0)
            vv = votes[u * M + v]
            vv = np.where(vv > 0, vv, 0)
            for gi, N in enumerate(grid_):
                vc = np.bincount(vv[:N], minlength=r).astype(float)
                acc.record(gi, cum[N - 1], vc, 0 if uniform else key, N, logC, tau)
            acc.n += 1
        return acc.summary(grid_)

    t = time.time()
    out["success_dstar"] = simulate([dstar] * T_SUCC)
    out["success_random_keys"] = simulate(list(rng.integers(1, r, T_SUCC)))
    ncert = tau / float(KLmin[0])
    fp_grid = sorted({max(1, int(round(ncert * f))) for f in (0.25, 1, 4, 16, 64, 256)})
    fp_grid = [n for n in fp_grid if n <= 20000]
    fp = simulate([0] * 300, uniform=True, grid_=fp_grid)
    out["uniform_noise_FP"] = {"N": fp["N"], "trials": 300, "FP_tau_rule": fp["tau_wrong"],
                               "FP_guard_rule": fp["guard_wrong"]}
    out["sim_time_s"] = time.time() - t
    out["grid_nmax"] = nmax


def main():
    os.makedirs(PARTS, exist_ok=True)
    args = sys.argv[1:]
    if args == ["--aggregate"]:
        cfgs = []
    else:
        cfgs = all_configs() if not args else [(int(args[i]), int(args[i + 1])) for i in range(0, len(args), 2)]
    for r, m in cfgs:
        M = 1 << m
        C = M * M
        mode = "table" if (r - 1) * C <= TABLE_LIMIT else "fft"
        rng = np.random.default_rng(1000 * r + m)
        out = {"r": r, "m": m, "Ma=Mb": M, "cells": C, "mode": mode, "d*": R.PACKAGE_KEYS[r], "tau_cert": R.tau_cert(r)}
        t0 = time.time()
        print(f"== r={r} m={m} mode={mode}", flush=True)
        (run_table if mode == "table" else run_fft)(r, m, rng, out)
        out["elapsed_s"] = time.time() - t0
        with open(os.path.join(PARTS, f"r{r}_m{m}.json"), "w") as f:
            json.dump(out, f, indent=1)
        sd, sr = out["success_dstar"], out["success_random_keys"]
        print(f"   KLmin(d*)={out['KLmin_dstar']:.4g} Ncert={out['N_cert_dstar=tau/KLmin']} "
              f"N90 ml/tau/guard/vote d*: {sd['N90_ml']}/{sd['N90_tau_ok']}/{sd['N90_guard_ok']}/{sd['N90_vote']} "
              f"rand: {sr['N90_ml']}/{sr['N90_tau_ok']}/{sr['N90_guard_ok']}/{sr['N90_vote']} "
              f"FP tau {out['uniform_noise_FP']['FP_tau_rule']} guard {out['uniform_noise_FP']['FP_guard_rule']} "
              f"({out['elapsed_s']:.1f}s)", flush=True)
    # aggregate
    agg = {}
    for fn in sorted(os.listdir(PARTS)):
        if fn.endswith(".json"):
            with open(os.path.join(PARTS, fn)) as f:
                agg[fn[:-5]] = json.load(f)
    with open(os.path.join(HERE, "results_s3.json"), "w") as f:
        json.dump(agg, f, indent=1)


if __name__ == "__main__":
    main()
