#!/usr/bin/env python3
"""s5_identifiability.py - which keys are visible at all with short registers (new result of track R2).

Fourier form of the exact model (F_M is a trig. polynomial, w_l = (1-|l|/M)/M):
    P(u,v|d) = sum_{(l,l') in S_d} w_l w'_l' exp(-2 pi i (l u / Ma + l' v / Mb)),
    S_d = {(l,l') : |l| <= Ma-1, |l'| <= Mb-1, l + l' d = 0 mod r}.
Hence P(.|d) is EXACTLY uniform iff S_d = {(0,0)}, i.e. iff d is not of the form -l/l' mod r with
0 < |l| <= Ma-1, 0 < |l'| <= Mb-1 ('dark' key).  Minkowski: (Ma-1)(Mb-1) >= r  =>  no dark key.
This script
  1. computes the dark set analytically and checks it against the exact tables (uniform rows);
  2. counts classes of identical distributions and the asymptotic (N -> infinity) Bayes ceiling
     #distinct signatures / (r-1) for 1-run, 2-run s=(1,16) and 3-run s=(1,8,64) joint (u,v) data;
  3. reports whether the package keys d* (and 8d*, 64d*, 16d*) are dark;
  4. asymmetric registers (Ma != Mb) for r = 499, 983: dark count, KL_min(d*), N_cert, and noisy N_cert
     at the F implied by the package's own CZ counts (ASSUMPTION F = (1-e2)^N_CZ).
Writes results_s5.json.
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

OUT = os.path.join(HERE, "results_s5.json")
RUNS = {"1run_s=(1)": (1,), "2run_s=(1,16)": (1, 16), "3run_s=(1,8,64)": (1, 8, 64)}


def sig_set(r, Ma, Mb):
    s = set()
    for lp in range(1, Mb):
        inv = pow(lp, r - 2, r)
        for l in range(1, Ma):
            for sg in (1, -1):
                s.add((-sg * l * inv) % r)
    s.discard(0)
    return s


def classes_from_table(Pmat, rel_tol=1e-10):
    """Group keys whose exact distributions coincide: squared L2 distance via the Gram matrix,
    equality if ||P_i - P_j||^2 < rel_tol * mean ||P||^2; classes = connected components."""
    n2 = np.einsum("ij,ij->i", Pmat, Pmat)
    D2 = n2[:, None] + n2[None, :] - 2.0 * (Pmat @ Pmat.T)
    eq = D2 < rel_tol * n2.mean()
    n = Pmat.shape[0]
    cls = -np.ones(n, dtype=np.int64)
    cid = 0
    for i in range(n):
        if cls[i] >= 0:
            continue
        stack = [i]
        cls[i] = cid
        while stack:
            j = stack.pop()
            for k in np.nonzero(eq[j] & (cls < 0))[0]:
                cls[k] = cid
                stack.append(k)
        cid += 1
    return cls, cid


def main():
    t0 = time.time()
    res = {"script": "s5_identifiability.py", "symmetric_m4_and_mc": {}, "asymmetric": {}}
    for r in (11, 59, 113, 241, 499, 983):
        mc = math.ceil(math.log2(r))
        for m in sorted({4, mc}):
            M = 1 << m
            C = M * M
            dstar = R.PACKAGE_KEYS[r]
            S = sig_set(r, M, M)
            dark = sorted(set(range(1, r)) - S)
            ent = {"r": r, "m": m, "minkowski_(M-1)^2>=r": (M - 1) ** 2 >= r, "n_dark_analytic": len(dark),
                   "frac_dark": len(dark) / (r - 1)}
            if (r - 1) * C <= 3e7:
                Pmat = R.all_joint_P(r, M, M)
                uni = [i + 1 for i in range(r - 1) if np.max(np.abs(Pmat[i] * C - 1.0)) < 1e-9]
                ent["n_uniform_rows_numeric"] = len(uni)
                ent["dark_set_matches_numeric"] = (uni == dark)
                cls, ncls = classes_from_table(Pmat)
                ent["n_distribution_classes"] = int(ncls)
                for name, mults in RUNS.items():
                    sigs = {tuple(int(cls[(s * d) % r - 1]) for s in mults) for d in range(1, r)}
                    ent[f"ceiling_{name}=#signatures/(r-1)"] = len(sigs) / (r - 1)
                    ent[f"dstar_identifiable_{name}"] = sum(
                        1 for d in range(1, r)
                        if tuple(int(cls[(s * d) % r - 1]) for s in mults) == tuple(int(cls[(s * dstar) % r - 1]) for s in mults)) == 1
                # 3-run joint-data KL for d* (equal shot split)
                if m == 4:
                    logP = np.log(Pmat)
                    def kl_row(t):
                        return (Pmat[t - 1] * logP[t - 1]).sum() - Pmat[t - 1] @ logP.T
                    for name, mults in RUNS.items():
                        tot = np.zeros(r - 1)
                        for s in mults:
                            row = kl_row((s * dstar) % r)  # KL(P_{s d*} || P_{x}) for all x
                            # candidate d -> its run-s key s*d
                            idx = (np.arange(1, r) * s) % r - 1
                            tot += row[idx]
                        tot /= len(mults)
                        tot[dstar - 1] = np.inf
                        km = float(tot.min())
                        ent[f"KLmin_per_shot_dstar_{name}"] = km
                        ent[f"N_cert_total_shots_dstar_{name}"] = (R.tau_cert(r) / km) if km > 1e-12 else "infinite (not identifiable)"
            ent["dstar_dark"] = dstar in dark
            ent["multiples_dark"] = {str(s): ((s * dstar) % r) in dark for s in (1, 8, 16, 64)}
            if m == 4 and len(dark) <= 1000:
                ent["dark_keys_sample"] = dark[:20]
            res["symmetric_m4_and_mc"][f"r={r},m={m}"] = ent
            print(f"r={r} m={m}: dark={len(dark)} ({len(dark)/(r-1):.3f}) d* dark={ent['dstar_dark']}", flush=True)

    # asymmetric registers
    F_claim = {499: {"M8 e2=2e-3": (1 - 2e-3) ** 1596, "M8 e2=3e-3": (1 - 3e-3) ** 1596},
               983: {"M9 e2=2e-3": (1 - 2e-3) ** 1811, "M9 e2=3e-3": (1 - 3e-3) ** 1811}}
    for r in (499, 983):
        mc = math.ceil(math.log2(r))
        dstar = R.PACKAGE_KEYS[r]
        tau = R.tau_cert(r)
        for ma, mb in [(4, 4), (mc - 1, 4), (mc, 4), (mc + 2, 4), (4, mc), (mc, mc)]:
            Ma, Mb = 1 << ma, 1 << mb
            S = sig_set(r, Ma, Mb)
            ent = {"ma": ma, "mb": mb, "controlled_additions_per_shot": ma + mb,
                   "minkowski_(Ma-1)(Mb-1)>=r": (Ma - 1) * (Mb - 1) >= r,
                   "n_dark": r - 1 - len(S), "dstar_dark": dstar not in S}
            Fs = [1.0] + list(F_claim[r].values())
            st = R.stream_kl_rows(r, Ma, Mb, {F: [dstar] for F in Fs})
            for F, lab in zip(Fs, ["F=1"] + list(F_claim[r].keys())):
                kl = st[F]["KL"][0].copy()
                kl[dstar - 1] = np.inf
                km = float(kl.min())
                ent[f"KLmin_{lab}"] = km
                ent[f"N_cert_{lab}"] = tau / km if km > 1e-12 else "infinite"
                if F < 1.0:
                    ent[f"F_{lab}"] = F
            res["asymmetric"][f"r={r},ma={ma},mb={mb}"] = ent
            print(f"asym r={r} ma={ma} mb={mb}: {ent}", flush=True)
    # multi-run (public multiples s_j Q) joint-data study with m = 4, equal shot split, with noise
    res["multirun_m4_noise"] = {}
    for r, mults in ((241, (1, 16)), (499, (1, 8, 64)), (983, (1, 8, 64)), (499, (1, 16)), (983, (1, 16))):
        M, C = 16, 256
        dstar = R.PACKAGE_KEYS[r]
        tau = R.tau_cert(r)
        ncz = {241: 1320, 499: 1596, 983: 1811}[r]
        Fs = {"F=1": 1.0, "F=0.5": 0.5, "F=0.1": 0.1, "F_claim(e2=2e-3)": (1 - 2e-3) ** ncz,
              "F_claim(e2=3e-3)": (1 - 3e-3) ** ncz}
        Pmat = R.all_joint_P(r, M, M)
        ent = {"runs_s": list(mults), "N_CZ_claim_per_run": ncz}
        for lab, F in Fs.items():
            PF = F * Pmat + (1 - F) / C
            LPF = np.log(PF)
            mu = np.zeros(r - 1)
            m2 = np.zeros(r - 1)
            for s in mults:
                t = (s * dstar) % r
                cand = (np.arange(1, r) * s) % r - 1          # candidate d -> run key s*d
                diff = LPF[t - 1][None, :] - LPF[cand]          # (r-1, C): log P_t - log P_{s d}
                mu += diff @ PF[t - 1]
                m2 += (diff * diff) @ PF[t - 1]
            mu /= len(mults)
            m2 /= len(mults)
            var = m2 - mu * mu
            mask = np.arange(1, r) != dstar
            km = float(mu[mask].min())
            ns, nu = R.n90_gauss(mu[mask], var[mask], tau)
            ent[lab] = {"F": F, "KLmin_per_shot": km,
                        "N_cert_total": (tau / km) if km > 1e-12 else "infinite",
                        "N90_gauss_single_lower": ns, "N90_gauss_union_upper": nu}
        res["multirun_m4_noise"][f"r={r},s={mults}"] = ent
        print(f"multirun r={r} s={mults}: " + json.dumps(ent), flush=True)
    res["elapsed_s"] = time.time() - t0
    with open(OUT, "w") as f:
        json.dump(res, f, indent=1)


if __name__ == "__main__":
    main()
