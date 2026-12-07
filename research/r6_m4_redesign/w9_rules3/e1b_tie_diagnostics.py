"""e1b_tie_diagnostics.py -- R6 / X2: where do v2 and v3 differ?  (follow-up of e1_equivalence.py, same seeds/tables)

(1) Natural tables with N >= 256 whose D0 key choice differs between v2 (argmax) and v3 (smallest tied key): law group,
    N, tie-set, relative gap, log E_I of both versions.
(2) Constructed exact-tie tables (D0 mirror-symmetric) with a v2/v3 DECISION mismatch: is the v2 decision itself
    reproducible?  For each such table the v2 key choice is recomputed after 64 independent relative perturbations of the
    D0 log-likelihoods of size 1e-13 (far below float64 summation error of the 256-cell sums ~ 1e-14..1e-13 relative is
    the scale of different summation orders); the v2 decision is re-evaluated with each perturbed choice.  Also the
    certification rate of both versions on constructed-tie tables by whether the true key is the smaller (1..5) or the
    larger (6..10) member of its mirror pair {j, 11-j}.
Output: out/e1b_tie_diagnostics.json.   Run: OMP_NUM_THREADS=2 /Users/topamini/code/양자연구/.venv/bin/python -I e1b_tie_diagnostics.py
"""
import json
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import x2lib as X  # noqa: E402
import e1_equivalence as E  # noqa: E402

S2, S3 = E.S2, E.S3


def log_ei_with_choice(rs, d0, d1, choices):
    """log E_I of the registered independence test with externally given D0 key choices (0-based, one per component)."""
    c0 = np.atleast_2d(np.asarray(d0, float))
    c1 = np.atleast_2d(np.asarray(d1, float))
    T = len(c1)
    nums = []
    for ci, comp in enumerate(rs.components):
        fit = rs.d0_fit(comp, c0)
        k = choices[ci]
        e = fit["eta"][np.arange(T), k]
        B = fit["B"]
        eps = float(comp.get("eps", 0.01))
        Q = (1.0 - eps) * (B + e[:, None] * (comp["_laws"][k] - B)) + eps / rs.ncell
        nums.append((c1 * np.log(Q)).sum(1))
    num = E.S3._logsumexp(np.stack(nums, 1) + np.log(rs.comp_weights)[None, :], axis=1)
    C = c1.reshape(T, 16, 16)
    n1 = c1.sum(1)
    den = E.S3._xlogx_over_n(C.sum(2), n1) + E.S3._xlogx_over_n(C.sum(1), n1)
    return num - den


def main():
    out = {}
    laws = E.law_catalogue()
    names = [n for n, _ in laws]
    Qs = np.array([X.norm(q) for _, q in laws])
    R = 8
    for which, design in (("H", X.HD), ("L", X.LD)):
        rs2 = S2.RuleS(design=design)
        rs3 = S3.RuleS(design=design)
        nat = []
        for N in E.NGRID:
            rng = np.random.default_rng(X.seed(f"e1 natural N={N}"))
            F, D0, D1 = [], [], []
            for Q in Qs:
                f, a, b = E.split_counts(rs3, N, R, Q, rng)
                F.append(f)
                D0.append(a)
                D1.append(b)
            if N < 256:
                continue
            F, D0, D1 = np.concatenate(F), np.concatenate(D0), np.concatenate(D1)
            a2 = rs2.decide_batch(F, D0, D1, return_pairs=False)
            a3 = rs3.decide_batch(F, D0, D1, return_pairs=False)
            for ci, comp in enumerate(rs3.components):
                fit = rs3.d0_fit(comp, D0.astype(float))
                ll = fit["ll"]
                k2 = np.argmax(ll, 1)
                for t in np.where(k2 != fit["key0"])[0]:
                    Lmax = ll[t].max()
                    rel = (Lmax - ll[t]) / max(1.0, abs(Lmax))
                    tied = [int(j + 1) for j in np.where(rel <= rs3.tie_rel_tol)[0]]
                    nat.append(dict(N=int(N), law_group=names[t // R], component=ci, tie_set=tied,
                                    rel_gap_v3choice=float(rel[fit["key0"][t]]), v2_choice=int(k2[t] + 1), v3_choice=int(fit["key0"][t] + 1), eta_tied=[float(fit["eta"][t, j - 1]) for j in tied],
                                    log_EI_v2=float(a2["log_EI"][t]), log_EI_v3=float(a3["log_EI"][t]),
                                    certified_v2=bool(a2["certified"][t]), certified_v3=bool(a3["certified"][t])))
        # ---- constructed exact ties (same generator and seeds as e1)
        if which == "H":
            tie_laws = ([("H K-median", d, X.h_law("K-median", d)) for d in range(1, 11)]
                        + [("H K-median-x2", d, X.h_law("K-median-x2", d)) for d in range(1, 11)]
                        + [("product H K-median", d, X.product_of_marginals(X.h_law("K-median", d))) for d in range(1, 11)]
                        + [("uniform", 0, np.full(256, 1 / 256))])
        else:
            tie_laws = ([("L K-median", d, X.l_law("K-median", d)) for d in range(1, 11)]
                        + [("L K-median-x2", d, X.l_law("K-median-x2", d)) for d in range(1, 11)]
                        + [("product L K-median", d, X.product_of_marginals(X.l_law("K-median", d))) for d in range(1, 11)]
                        + [("uniform", 0, np.full(256, 1 / 256))])
        rng = np.random.default_rng(X.seed(f"e1 constructed tie {which}"))
        prng = np.random.default_rng(X.seed(f"e1b perturb {which}"))
        mism = []
        rate = {"small_key_1_5": [0, 0, 0], "large_key_6_10": [0, 0, 0]}     # [n, cert v2, cert v3] (signal laws)
        for N in E.NGRID:
            n0, n1 = rs3.split_sizes(N)
            if n0 < 2 or n0 % 2:
                continue
            F, D0, D1, meta = [], [], [], []
            for g, d, Q in tie_laws:
                s = rng.multinomial(n0 // 2, X.norm(Q), size=3)
                a = s + X.mirror_v(s)
                b = rng.multinomial(n1, X.norm(Q), size=3) if n1 > 0 else np.zeros((3, 256), np.int64)
                F.append(a + b)
                D0.append(a)
                D1.append(b)
                meta += [(g, d)] * 3
            F, D0, D1 = np.concatenate(F), np.concatenate(D0), np.concatenate(D1)
            a2 = rs2.decide_batch(F, D0, D1, return_pairs=False)
            a3 = rs3.decide_batch(F, D0, D1, return_pairs=False)
            for t, (g, d) in enumerate(meta):
                if d and not g.startswith("product"):
                    key = "small_key_1_5" if d <= 5 else "large_key_6_10"
                    rate[key][0] += 1
                    rate[key][1] += int(a2["certified"][t])
                    rate[key][2] += int(a3["certified"][t])
            bad = np.where(a2["certified"] != a3["certified"])[0]
            if len(bad) == 0:
                continue
            fits = [rs3.d0_fit(c, D0[bad].astype(float)) for c in rs3.components]
            agree_v3 = np.zeros(len(bad))
            npert = 64
            for _ in range(npert):
                ch = []
                for fit in fits:
                    ll = fit["ll"]
                    llp = ll + 1e-13 * np.maximum(1.0, np.abs(ll)) * prng.uniform(-1, 1, ll.shape)
                    ch.append(np.argmax(llp, 1))
                LI = log_ei_with_choice(rs3, D0[bad], D1[bad], ch)
                LE = rs3.pair_log_e(F[bad])
                cert = E.recert(LE, LI, rs3.thr1)
                agree_v3 += cert == a3["certified"][bad]
            for i, t in enumerate(bad):
                g, d = meta[t]
                mism.append(dict(N=int(N), law_group=g, true_key=int(d), cert_v2=bool(a2["certified"][t]),
                                 cert_v3=bool(a3["certified"][t]), cert_key_v2=int(a2["cert_key"][t]),
                                 cert_key_v3=int(a3["cert_key"][t]), d0_key_v3=[int(x) for x in a3["d0_key"][t]],
                                 frac_v2_perturbed_decision_equal_v3=float(agree_v3[i] / npert)))
        out[which] = dict(design=design, natural_choice_differs_N_ge_256=nat,
                          natural_any_decision_change=any(r["certified_v2"] != r["certified_v3"] for r in nat),
                          natural_max_abs_dLI_N_ge_256=max([abs(r["log_EI_v2"] - r["log_EI_v3"]) for r in nat], default=0),
                          constructed_mismatch_tables=mism,
                          constructed_mismatch_count=len(mism),
                          constructed_mismatch_all_false_certifications=sum(
                              (r["cert_key_v2"] not in (0, r["true_key"])) or (r["cert_key_v3"] not in (0, r["true_key"]))
                              for r in mism),
                          constructed_mismatch_v2_noise_dependent=sum(0 < r["frac_v2_perturbed_decision_equal_v3"] for r in mism),
                          constructed_cert_rate_signal_laws=rate)
        print(which, "natural choice-differs N>=256:", len(nat), "max |dLI|", out[which]["natural_max_abs_dLI_N_ge_256"])
        for r in nat:
            print("   ", r["N"], r["law_group"], "comp", r["component"], "tie", r["tie_set"], "v2/v3", r["v2_choice"], r["v3_choice"], "relgap(v3 choice)", f"{r['rel_gap_v3choice']:.2e}",
                  "LI", f"{r['log_EI_v2']:.4f}", f"{r['log_EI_v3']:.4f}")
        print(which, "constructed mismatches", len(mism), "v2 noise-dependent", out[which]["constructed_mismatch_v2_noise_dependent"],
              "false certs among them", out[which]["constructed_mismatch_all_false_certifications"], "rates", rate)
    with open(os.path.join(X.HERE, "out", "e1b_tie_diagnostics.json"), "w") as fh:
        json.dump(out, fh, indent=1, sort_keys=True)


if __name__ == "__main__":
    main()
