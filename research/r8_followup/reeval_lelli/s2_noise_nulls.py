# RE-L step 2: noise-only behaviour of the published success procedures, run by run.
# Nulls: (U) every measured bit independent uniform; (B) every measured bit independent with P(1)=q,
#   q fitted to the run's published "Unique outcomes" count (crude proxy for the unpublished marginals).
# Procedures: EC-verified (code: keep candidates with c*G == Q, return the most-voted) and
#   brief.md "mode of candidate d values" (unverified direct candidates, ties broken at random).
# Usage: python -I s2_noise_nulls.py <s1_reconstruct.json> <out.json> [seed]
import sys, os, json, math
import numpy as np
from scipy.special import gammaln
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib_lelli import (raw_bits_dist, reduce_mod, coord_r_dist, direct_hit_prob, candidate_dist,
                       success_from_shots, sample_residues)

s1 = json.load(open(sys.argv[1]))
out_path = sys.argv[2]
seed = int(sys.argv[3]) if len(sys.argv) > 3 else 20261207
rng = np.random.default_rng(seed)


def log_comb(b, w):
    return gammaln(b + 1) - gammaln(w + 1) - gammaln(b - w + 1)


def expected_unique(b, S, q):
    w = np.arange(b + 1)
    lp = w * math.log(q) + (b - w) * math.log1p(-q)
    # 1 - (1 - p)^S, numerically stable
    term = -np.expm1(S * np.log1p(-np.exp(lp)))
    return float(np.sum(np.exp(log_comb(b, w)) * term))


def fit_q(b, S, U):
    """q in (0, 0.5] with E[unique | iid bits P(1)=q] = U; None if U is not below the uniform value."""
    if U >= expected_unique(b, S, 0.5) - 1e-9:
        return None
    lo, hi = 1e-4, 0.5
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        if expected_unique(b, S, mid) < U:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def q_lower_bound_all_unique(b, S, level=0.05):
    """Smallest q with P(no repeated bitstring) >= level (Poisson approx, mean C(S,2)*sum p_x^2)."""
    lo, hi = 1e-4, 0.5
    f = lambda q: math.exp(-S * (S - 1) / 2 * (q * q + (1 - q) ** 2) ** b)
    if f(lo) >= level:
        return lo
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        if f(mid) >= level:
            hi = mid
        else:
            lo = mid
    return hi


def residue_dists(run, ch, q):
    n, p, L = ch["n"], ch["p"], run["layout"]
    pj = reduce_mod(raw_bits_dist(L["t"], q), n)
    pk = pj.copy()
    if L["ptkind"] == "coord":
        pr, acc = coord_r_dist(p, n, tuple(ch["G"]), L["fbits"], q)
    else:
        pr, acc = reduce_mod(raw_bits_dist(L["ptbits"], q), n), 1.0
    return pj, pk, pr, acc


def mc_success(run, ch, q, T):
    n, d, S = ch["n"], ch["index_of_Q_in_enum_G"], run["shots"]
    pj, pk, pr, acc = residue_dists(run, ch, q)
    hits = np.zeros(T, bool)
    nd_all = []
    B = max(1, min(T, 2_000_000 // S))
    done = 0
    while done < T:
        b = min(B, T - done)
        j = sample_residues(rng, pj, (b, S)); k = sample_residues(rng, pk, (b, S))
        if acc < 1.0:
            valid = rng.random((b, S)) < acc
            r = sample_residues(rng, pr, (b, S))
        else:
            valid = None
            r = sample_residues(rng, pr, (b, S))
        sc, nd = success_from_shots(j, k, r, n, d, run["extraction"], valid)
        hits[done:done + b] = sc
        nd_all.append(nd)
        done += b
    return float(hits.mean()), float(np.concatenate(nd_all).mean())


def mode_procedure(pi_valid, S_eff_mean, d, T):
    """P(d is selected as the mode of unverified direct candidates); pi_valid sums to the per-shot probability
    that a shot yields a candidate. Shots without candidate are dropped. Ties broken uniformly at random."""
    p_cand = pi_valid.sum()
    win = 0.0
    n = len(pi_valid)
    for _ in range(T):
        m = rng.binomial(S_eff_mean, p_cand)
        c = rng.multinomial(m, pi_valid / p_cand)
        mx = c.max()
        if c[d] == mx:
            win += 1.0 / np.count_nonzero(c == mx)
    return win / T


results = []
done_keys = {}
for run in s1["runs"]:
    ch = s1["challenges"][str(run["challenge"])]
    n, d, S = ch["n"], ch["index_of_Q_in_enum_G"], run["shots"]
    b = run["measured_bits"]
    key = (run["challenge"], run["strategy"], S)
    U = run["unique"]
    q_fit = fit_q(b, S, U)
    q_lb = q_lower_bound_all_unique(b, S) if U == S else None
    qs = {"uniform_q0.5": 0.5}
    if q_fit is not None:
        qs["fit_unique_q%.3f" % q_fit] = q_fit
    if q_lb is not None and q_lb > 0.01:
        qs["lowerbound_allunique_q%.3f" % q_lb] = q_lb
    if run["file"] == "challenge_6-multirun.txt":
        for qq in (0.10, 0.15, 0.20, 0.25, 0.30, 0.35, 0.40, 0.45):
            qs["grid_q%.2f" % qq] = qq
        # q fitted to the 8192-shot dense 6-bit run (ibm_torino) as a hardware-like reference
        ref = [r for r in s1["runs"] if r["file"] == "challenge_6.txt"][0]
        qref = fit_q(ref["measured_bits"], ref["shots"], ref["unique"])
        qs["ref_ch6_8192shot_fit_q%.3f" % qref] = qref
    if key in done_keys:
        rec = dict(done_keys[key]); rec.update(file=run["file"], job_id=run["job_id"], reported_d=run["reported_d"],
                                               failed=run["failed"], unique=U)
        results.append(rec)
        continue
    rec = dict(file=run["file"], job_id=run["job_id"], challenge=run["challenge"], strategy=run["strategy"], shots=S,
               n=n, d=d, measured_bits=b, extraction=run["extraction"], unique=U,
               unique_expected_uniform=run["unique_expected_uniform"], q_fit_from_unique=q_fit,
               q_lower_bound_if_all_unique=q_lb, reported_d=run["reported_d"], failed=run["failed"], nulls={})
    for lab, q in qs.items():
        pj, pk, pr, acc = residue_dists(run, ch, q)
        p_dir = direct_hit_prob(pj, pk, pr, d)          # per shot, verified direct candidate == d
        e = dict(q=q, p_direct_hit_per_shot=p_dir, n_times_p=p_dir * n, expected_direct_hits=S * p_dir,
                 P_success_direct_only=-math.expm1(S * math.log1p(-p_dir)))
        # model-based key-shuffle: per-shot verified-hit probability for every other key d' under the same noise law
        from lib_lelli import cyc_corr
        C = cyc_corr(pj, pr)
        keys = np.arange(1, n) if n <= 5000 else np.unique(np.concatenate([[d], rng.choice(np.arange(1, n), 2000, replace=False)]))
        ks = np.arange(1, n)
        pd_all = np.array([np.sum(pk[1:] * C[(int(dd) * ks) % n]) for dd in keys])
        pd_true = pd_all[np.searchsorted(keys, d)]
        e["key_shuffle"] = dict(keys_evaluated=int(len(keys)), rank_of_true_d=int(np.sum(pd_all > pd_true) + 1),
                                frac_keys_with_p_ge_true=float(np.mean(pd_all >= pd_true)),
                                n_times_p_min=float(pd_all.min() * n), n_times_p_median=float(np.median(pd_all) * n),
                                n_times_p_max=float(pd_all.max() * n))
        if run["extraction"] == "direct+pairs" and e["P_success_direct_only"] < 1 - 1e-9:
            T = 400_000 if S <= 16 else (20_000 if S <= 2048 else 2_000)
            ps, _ = mc_success(run, ch, q, T)
            e["P_success_code_MC"] = ps
            e["MC_trials"] = T
            e["MC_se"] = math.sqrt(max(ps * (1 - ps), 1e-12) / T)
        else:
            e["P_success_code_MC"] = e["P_success_direct_only"] if run["extraction"] == "direct" else None
            e["note"] = ("direct-only extraction: exact" if run["extraction"] == "direct"
                         else "direct hits alone give P>=1-1e-9; pairs only add")
        # brief.md 'mode of candidates' procedure (unverified)
        if n <= 70000 and (n <= 600 or q == 0.5):
            if n <= 600:
                pi = candidate_dist(pj, pk, pr * 1.0)
            else:   # near-uniform pk for q=0.5 -> fast exact form
                from lib_lelli import cyc_corr
                C = cyc_corr(pj, pr)
                pi = np.empty(n)
                base = pk[1:].min()
                extra_k = np.nonzero(pk[1:] > base * (1 + 1e-12))[0] + 1
                tot = C.sum() - C[0]
                for c in range(n):
                    pi[c] = base * (tot if c != 0 else (n - 1) * C[0]) + np.sum((pk[extra_k] - base) * C[(c * extra_k) % n])
            e["candidate_pi_d_times_n"] = float(pi[d] / pi.sum() * n)
            e["candidate_pi_max_times_n"] = float(pi.max() / pi.sum() * n)
            e["candidate_rank_of_d"] = int(np.sum(pi > pi[d]) + 1)
            Tm = 4000 if n > 600 else 20000
            e["P_mode_procedure_returns_d"] = mode_procedure(pi, S, d, Tm)
            e["mode_MC_trials"] = Tm
        rec["nulls"][lab] = e
    done_keys[key] = rec
    results.append(rec)
    u = rec["nulls"]["uniform_q0.5"]
    print(f'{run["file"]:26s} ch{run["challenge"]:>2} {run["strategy"]:13s} S={S:>5} n={n:>6} q_fit={q_fit} '
          f'p_dir*n={u["n_times_p"]:.4f} Psucc_U={u["P_success_code_MC"]} Pmode_U={u.get("P_mode_procedure_returns_d")}', flush=True)
    for lab, e in rec["nulls"].items():
        if lab != "uniform_q0.5":
            print(f'      {lab:28s} p_dir*n={e["n_times_p"]:.4f} Psucc={e["P_success_code_MC"]} Pmode={e.get("P_mode_procedure_returns_d")}', flush=True)

json.dump(dict(seed=seed, results=results), open(out_path, "w"), indent=1)
