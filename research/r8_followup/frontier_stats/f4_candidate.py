"""f4_candidate.py -- candidate-verification certification for large n (FR-S task 4), exact / combinatorial parts.

 (A) null distribution of key-blind candidates: pi_B(k) = P_B(c(x) = k) for the rounding map, the MAP map without
     tie-breaking and the MAP map with "smallest key" tie-breaking, under the uniform cell law and under the
     key-independent model background pa x pb (L-direct, H-direct profile, r <= 31).  The supremum over product
     laws of P(c(x) = k) is 1 for every k that some cell maps to (point-mass product law).
 (B) class-(ii) margins under degradation: rule C (rounding indicator) margin min_j [P_Q(c = d) - P_Q(c = j)] and
     rule S margin (double-centred vis statistic) on Q = eta m^vis_d + (1 - eta) pa x pb for eta from the fitted
     value down to 0.005; number of keys with a negative margin.
 (C) randomisation (key-blind) certification: floor 1/|K| of any single-key decision under H0R; independent
     experiments needed for alpha = 1e-6; expected rank p-value of h hits under Poisson-uniform noise for the
     public 16-/17-bit parameters; shots needed when T_exp experiments must all have the true key as strict top
     candidate (key-averaged P from f3 stage 1, passed as argument).
 (D) noise pass rates of 'EC-verified hit' style criteria (own Monte Carlo / exact formulas; no external data read):
     top-100 invertible-pair criterion on a 32 x 32 grid with 16,384 uniform shots; 'true key among S one-per-shot
     uniform candidates' for (n, S) = (32497, 20000), (65173, 20000); 'true key among 8 candidates' for n = 31; and the
     randomisation e-value bound of each criterion.
 (E) large-n cost: time to evaluate the ideal law at observed cells for n = 65,173 (m = 17), the only per-cell work
     of the independence numerator when the fitted key d0 is the rule-C top candidate of D0.
Output: out/f4_candidate.json
Run: /Users/topamini/code/양자연구/.venv/bin/python -I f4_candidate.py <f2_family.json> <f3_stage1.json>
"""
import json
import math
import os
import sys
import time

import numpy as np
from scipy.stats import binom, poisson

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rule_sr as R  # noqa: E402

F2 = json.load(open(sys.argv[1]))
F3 = json.load(open(sys.argv[2]))
ETAS = [None, 0.3, 0.2, 0.1, 0.05, 0.02, 0.01, 0.005]


def pi_of(cmap, w, r):
    p = np.bincount(cmap, weights=w, minlength=r)
    return p                      # p[0] = no candidate, p[k] = P(c = k)


def part_A():
    out = {}
    for r in R.PRIMES:
        m = R.mstages(r)
        n = 1 << (2 * m)
        U = np.full(n, 1.0 / n)
        rowr = {}
        for dz in ["L", "H"]:
            e = F2["design_laws"][f"{dz}|profile|{r}"]
            Va, Vb = np.array(e["Va"]), np.array(e["Vb"])
            P = R.vis_laws(r, Va, Vb)
            A = P[0].reshape(1 << m, 1 << m)
            B = np.outer(A.sum(1), A.sum(0)).ravel()
            maps = {"round": R.cand_round(r, m, m), "map_none": R.cand_map(P, "none"),
                    "map_smallest": R.cand_map(P, "smallest")}
            for name, c in maps.items():
                for lname, w in [("uniform", U), (f"bg_{dz}", B)]:
                    p = pi_of(c, w, r)
                    keyp = p[1:]
                    rowr[f"{name}|{lname}"] = dict(P_none=float(p[0]), pi_min=float(keyp.min()), pi_max=float(keyp.max()),
                                                   argmax_key=int(np.argmax(keyp) + 1),
                                                   max_over_mean=float(keyp.max() / keyp.mean()),
                                                   max_over_1_over_K=float(keyp.max() * (r - 1)))
        out[r] = rowr
        print("A", r, {k: round(v["max_over_mean"], 3) for k, v in rowr.items()})
    return out


def part_B():
    out = {}
    for dz in ["L", "H"]:
        for r in R.PRIMES:
            e = F2["design_laws"][f"{dz}|profile|{r}"]
            m = e["m"]
            Va, Vb = np.array(e["Va"]), np.array(e["Vb"])
            P = R.vis_laws(r, Va, Vb)
            fS = R.stat_vis(r, Va, Vb)
            c = R.cand_round(r, m, m)
            fC = R.stat_candidate(c, r)
            fM = R.stat_candidate(R.cand_map(P, "none"), r)
            rows = []
            for eta in ETAS:
                et = e["eta"] if eta is None else eta
                Q = R.model_laws(r, Va, Vb, et)
                mS, mC, mM = [], [], []
                for d in range(1, r):
                    ES = fS @ Q[d - 1]
                    EC = fC @ Q[d - 1]
                    EM = fM @ Q[d - 1]
                    mS.append(float((ES[d - 1] - np.delete(ES, d - 1)).min()))
                    mC.append(float((EC[d - 1] - np.delete(EC, d - 1)).min()))
                    mM.append(float((EM[d - 1] - np.delete(EM, d - 1)).min()))
                rows.append(dict(eta=et, S_min_margin=min(mS), S_neg_keys=int(sum(x < 0 for x in mS)),
                                 C_min_margin=min(mC), C_neg_keys=int(sum(x < 0 for x in mC)),
                                 Cmap_min_margin=min(mM), Cmap_neg_keys=int(sum(x <= 0 for x in mM))))
            out[f"{dz}|{r}"] = rows
            print("B", dz, r, [(round(x["eta"], 3), x["S_neg_keys"], x["C_neg_keys"], x["Cmap_neg_keys"]) for x in rows])
    return out


def exp_needed(K, alpha=1e-6):
    return int(math.ceil(math.log(1 / alpha) / math.log(K) - 1e-9))     # smallest T with K^T >= 1/alpha


def part_C():
    out = {"floors": {}, "rank_p_poisson": {}, "shots_randomisation": {}}
    for label, K in [(f"r={r}", r - 1) for r in R.PRIMES] + [("n=31 (6-bit row)", 30), ("order 32, keys 1..31", 31),
                                                            ("n=32497 (16-bit row)", 32496), ("n=65173 (17-bit row)", 65172)]:
        out["floors"][label] = dict(K=K, min_p=1.0 / K, max_e=K, experiments_for_1em6=exp_needed(K),
                                    experiments_for_1em3=exp_needed(K, 1e-3))
    for label, n, S in [("16-bit row", 32497, 20000), ("17-bit row", 65173, 20000)]:
        K = n - 1
        lam = S / K
        rows = {}
        for h in range(1, 9):
            # under uniform one-per-shot noise the candidate counts are ~ Poisson(lam) per key; the rank p-value of a
            # key with h hits is #{k : c_k >= h} / K  ->  expectation P(Poisson(lam) >= h) (+ the key itself, 1/K)
            rows[h] = dict(expected_rank_p=float(poisson.sf(h - 1, lam)), evalue_if_h=float(K * h / S))
        out["rank_p_poisson"][label] = dict(n=n, S=S, lam=lam, P_at_least_one_hit_uniform=1 - (1 - 1 / K) ** S, rows=rows)
    # shots needed for T_exp independent random-key experiments, each with the true key as strict top candidate
    st = F3["stage1"]
    for res in st:
        key = f"{res['design']}|{res['variant']}|{res['r']}"
        r = res["r"]
        grid = np.array(res["grid"], float)
        K = r - 1
        T = exp_needed(K)
        for crit in ["U_round", "U_map"]:
            Pavg = np.mean([res["per_key"][str(d)]["P"][crit] if str(d) in res["per_key"] else res["per_key"][d]["P"][crit]
                            for d in range(1, r)], axis=0)
            Pmin = np.min([res["per_key"][str(d)]["P"][crit] for d in range(1, r)], axis=0)
            tgt = 0.9 ** (1.0 / T)

            def first(P):
                idx = np.where(P >= tgt)[0]
                if len(idx) == 0:
                    return math.inf
                i = int(idx[0])
                if i == 0:
                    return float(grid[0])
                x0, x1 = math.log(grid[i - 1]), math.log(grid[i])
                t = (tgt - P[i - 1]) / (P[i] - P[i - 1]) if P[i] > P[i - 1] else 1.0
                return float(math.exp(x0 + t * (x1 - x0)))
            Na, Nw = first(Pavg), first(Pmin)
            out["shots_randomisation"][f"{key}|{crit}"] = dict(T_exp=T, per_exp_target=tgt, N_per_exp_keyavg=Na,
                                                              total_keyavg=T * Na, N_per_exp_worstkey=Nw,
                                                              total_worstkey=T * Nw)
    return out


def part_D(rng):
    out = {}
    # top-100 invertible-pair criterion (32 x 32 grid, 16,384 shots), uniform noise
    Tm = 20000
    inv = np.array([b for b in range(32) if b % 2 == 1])
    a = np.arange(32)[:, None]
    kmap = (-a * np.array([pow(int(b), -1, 32) for b in inv])[None, :]) % 32        # (32, 16) key of (a, b)
    hits7 = 0
    distinct = []
    covered_all = np.zeros(32)
    for _ in range(Tm):
        c = rng.multinomial(16384, np.full(1024, 1 / 1024)).reshape(32, 32)[:, inv]
        flat = c.ravel()
        # top-100 by count; ties at the boundary broken uniformly at random (key-blind)
        order = np.lexsort((rng.random(flat.size), -flat))[:100]
        ks = set(kmap.ravel()[order].tolist())
        hits7 += 7 in ks
        distinct.append(len(ks))
        for k in ks:
            covered_all[k] += 1
    out["top100_invertible_32x32_16384"] = dict(
        trials=Tm, P_pass_k7_uniform=hits7 / Tm, wilson=R.wilson(hits7, Tm),
        mean_distinct_keys_in_list=float(np.mean(distinct)), min_distinct=int(np.min(distinct)),
        P_pass_by_key_min=float(covered_all.min() / Tm), P_pass_by_key_max=float(covered_all.max() / Tm),
        note="randomisation e-value of 'd in list' = |K| 1{d in list} / L_distinct <= 32 / L_distinct")
    # one candidate per shot, uniform on Z_n (n prime), S shots
    for label, n, S in [("n32497_S20000", 32497, 20000), ("n65173_S20000", 65173, 20000)]:
        out[label] = dict(P_true_d_appears=1 - (1 - 1 / n) ** S, expected_noise_hits=S / n,
                          max_randomisation_evalue=n - 1, min_rank_p=1 / (n - 1))
    # 8 candidates per run, n = 31 (keys 1..30), 10 runs
    p8 = 1 - (1 - 1 / 31) ** 8
    out["n31_8cand_10runs"] = dict(P_pass_per_run_uniform=p8, P_ge4_of_10_uniform=float(binom.sf(3, 10, p8)),
                                   P_pass_per_run_randomisation_bound=8 / 30,
                                   P_ge4_of_10_randomisation_bound=float(binom.sf(3, 10, 8 / 30)))
    print("D", json.dumps(out, default=float)[:600])
    return out


def part_E(rng):
    n = 65173
    m = R.mstages(n)
    M = 1 << m
    d0 = 12345
    u = rng.integers(0, M, 2000)
    v = rng.integers(0, M, 2000)
    k = np.arange(n)
    t = time.perf_counter()
    acc = np.zeros(len(u))
    for s in range(0, len(u), 100):
        fu = R.fejer(M, k[None, :] / n - u[s:s + 100, None] / M)
        fv = R.fejer(M, ((k * d0) % n)[None, :] / n - v[s:s + 100, None] / M)
        acc[s:s + 100] = (fu * fv).sum(1) / n
    dt = time.perf_counter() - t
    return dict(n=n, m=m, cells_evaluated=len(u), seconds=dt, seconds_per_cell=dt / len(u),
                projected_seconds_for_15000_cells=15000 * dt / len(u), sample_mean_prob=float(acc.mean()),
                uniform_prob=1.0 / M ** 2)


def main():
    t0 = time.time()
    rng = np.random.default_rng(20261207 + 4)
    out = dict(A=part_A(), B=part_B(), C=part_C(), D=part_D(rng), E=part_E(rng))
    out["seconds"] = time.time() - t0
    json.dump(out, open(os.path.join(HERE, "out", "f4_candidate.json"), "w"), indent=1, default=float)
    print(f"done {out['seconds']:.0f}s")


if __name__ == "__main__":
    main()
