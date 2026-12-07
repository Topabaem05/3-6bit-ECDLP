# analyze.py — re-evaluation of the Tippeconnic 5-bit / 6-bit ECDLP hardware data (own code).
# Implements prereg_reeval.json (sha256 in prereg_reeval.sha256). Reads JSON data only.
# Usage:
#   python -I analyze.py --which 5bit --counts <Shors_ECC_5_Bit_Key_0.json> --out out/results_5bit.json
#   python -I analyze.py --which 6bit --counts <Shors_ECC_6_Bit_Key_0.json> --bitarray <job-...-result.json> --out out/results_6bit.json
import sys, os, json, argparse, time, math
import numpy as np
from scipy.special import logsumexp
from scipy.optimize import minimize_scalar
from scipy.stats import binomtest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from load_data import load_counts_grid, load_bitarray_keys, keys_to_cells, grid_to_cells

THETAS = np.geomspace(0.05, 0.95, 12)
W = np.full(12, 1 / 12)


# ---------------------------------------------------------------- families
def family_A(M):
    L = np.zeros((M, M, M))
    u = np.arange(M)
    for s in range(M):
        L[s, u, (s * u) % M] = 1.0 / M
    return L


def family_B(M):
    L = np.zeros((M, M, M))
    for k in range(M):
        for v in range(M):
            L[k, (-k * v) % M, v] = 1.0
        L[k] /= L[k].sum()
    return L


def double_center(f):
    return f - f.mean(axis=1, keepdims=True) - f.mean(axis=0, keepdims=True) + f.mean()


def statistics(L):
    M = L.shape[1]
    return np.stack([double_center(np.log(0.5 * L[j] + 0.5 / M ** 2)) for j in range(L.shape[0])])


# ---------------------------------------------------------------- pair e-values (fixed N, from counts)
def pair_log_evalues(F, G):
    K = F.shape[0]
    n = G.ravel().astype(float)
    Fr = F.reshape(K, -1)
    logE = np.full((K, K), np.nan)
    mean_diff = np.full((K, K), np.nan)
    N = n.sum()
    for j in range(K):
        D = Fr[j][None, :] - Fr  # (K, cells): f_j - f_i
        b = (-D).max(axis=1)  # b_ji = max_x (f_i - f_j)
        for i in range(K):
            if i == j:
                continue
            Y = D[i] / b[i]
            lg = np.array([np.dot(n, np.log1p(th * Y)) for th in THETAS])
            logE[j, i] = logsumexp(lg + np.log(W))
            mean_diff[j, i] = np.dot(n, D[i]) / N
    return logE, mean_diff


def rule_s_decision(logE, logEI, alpha1, alpha2):
    K = logE.shape[0]
    thr1 = math.log(1 / alpha1)
    minlog = np.array([np.nanmin(np.delete(logE[j], j)) for j in range(K)])
    passing = [j for j in range(K) if minlog[j] >= thr1]
    cert = passing[0] if (len(passing) == 1 and logEI >= math.log(1 / alpha2)) else None
    dhat = int(np.argmax(minlog))
    return {"threshold_log_1_over_alpha1": thr1, "threshold_log_1_over_alpha2": math.log(1 / alpha2),
            "min_pair_logE_per_key": minlog.tolist(), "keys_passing_all_pairs": passing,
            "certified": cert, "dhat_argmax_min_pair_logE": dhat}


# ---------------------------------------------------------------- independence (universal inference)
def prof_eta(n0, m, bg):
    """argmax_eta sum n0 log(eta m + (1-eta) bg) on [0,1]; concave."""
    mask = n0 > 0
    nn, mm, bb = n0[mask], m[mask], bg[mask]
    def neg(e):
        q = e * mm + (1 - e) * bb
        if np.any(q <= 0):
            return np.inf
        return -np.dot(nn, np.log(q))
    r = minimize_scalar(neg, bounds=(0.0, 1.0), method="bounded", options={"xatol": 1e-10})
    cands = [(neg(0.0), 0.0), (neg(1.0), 1.0), (r.fun, float(r.x))]
    best = min(cands)
    return best[1], -best[0]


def fit_component(n0, LA, bg):
    best = None
    for s in range(LA.shape[0]):
        e, ll = prof_eta(n0, LA[s].ravel(), bg)
        if best is None or ll > best[2] + 1e-12:  # argmax, ties -> smaller s
            best = (s, e, ll)
    return best


def log_product_mle(cells, M):
    a = np.bincount(cells[:, 0], minlength=M).astype(float)
    b = np.bincount(cells[:, 1], minlength=M).astype(float)
    n1 = len(cells)
    la = np.where(a > 0, a * np.log(np.where(a > 0, a, 1) / n1), 0).sum()
    lb = np.where(b > 0, b * np.log(np.where(b > 0, b, 1) / n1), 0).sum()
    return la + lb


def independence_evalues(D0, D1, M, LA):
    n0 = np.bincount(D0[:, 0] * M + D0[:, 1], minlength=M * M).astype(float)
    n1 = np.bincount(D1[:, 0] * M + D1[:, 1], minlength=M * M).astype(float)
    N0 = n0.sum()
    denom = log_product_mle(D1, M)
    # c1 uniform background
    bg1 = np.full(M * M, 1 / M ** 2)
    s1, e1, _ = fit_component(n0, LA, bg1)
    Q1 = 0.99 * (e1 * LA[s1].ravel() + (1 - e1) * bg1) + 0.01 / M ** 2
    # c2 smoothed D0 marginal product background
    a0 = n0.reshape(M, M).sum(1); b0 = n0.reshape(M, M).sum(0)
    pa = (a0 + 16 / M) / (N0 + 16); pb = (b0 + 16 / M) / (N0 + 16)
    bg2 = np.outer(pa, pb).ravel()
    s2, e2, _ = fit_component(n0, LA, bg2)
    Q2 = 0.99 * (e2 * LA[s2].ravel() + (1 - e2) * bg2) + 0.01 / M ** 2
    num1 = np.dot(n1, np.log(Q1)); num2 = np.dot(n1, np.log(Q2))
    logE_key = logsumexp([num1, num2], b=[0.5, 0.5]) - denom
    # generic
    Qg = (n0 + 0.5) / (N0 + 0.5 * M * M)
    logE_gen = np.dot(n1, np.log(Qg)) - denom
    return {"n0": int(N0), "n1": int(n1.sum()),
            "c1_fit": {"s": int(s1), "eta": e1}, "c2_fit": {"s": int(s2), "eta": e2},
            "log_E_I_keyshaped": float(logE_key), "log_E_I_generic": float(logE_gen),
            "log_E_I_c1_only": float(num1 - denom), "log_E_I_c2_only": float(num2 - denom)}


# ---------------------------------------------------------------- permutation tests
def gstat(T):
    N = T.sum()
    E = np.outer(T.sum(1), T.sum(0)) / N
    m = T > 0
    return 2 * np.sum(T[m] * np.log(T[m] / E[m]))


def mutual_info(T):
    return gstat(T) / (2 * T.sum())


def permutation_tests(cells, M, lines, B, seed):
    rng = np.random.default_rng(seed)
    u, v = cells[:, 0], cells[:, 1]
    T = np.bincount(u * M + v, minlength=M * M).reshape(M, M)
    g0 = gstat(T)
    line_obs = {name: int(T[mask].sum()) for name, mask in lines.items()}
    ge = 0
    line_ge = {name: 0 for name in lines}
    line_perm_sum = {name: 0.0 for name in lines}
    gs = np.empty(B)
    for t in range(B):
        vp = rng.permutation(v)
        Tp = np.bincount(u * M + vp, minlength=M * M).reshape(M, M)
        g = gstat(Tp); gs[t] = g
        ge += g >= g0 - 1e-9
        for name, mask in lines.items():
            c = Tp[mask].sum()
            line_ge[name] += c >= line_obs[name]
            line_perm_sum[name] += c
    return {"G_obs": float(g0), "MI_plugin_nats": float(g0 / (2 * len(u))),
            "G_perm_mean": float(gs.mean()), "G_perm_q99": float(np.quantile(gs, 0.99)), "G_perm_max": float(gs.max()),
            "p_value_G": (1 + ge) / (1 + B), "B": B,
            "lines": {name: {"observed": line_obs[name], "perm_mean": line_perm_sum[name] / B,
                             "p_value_greater": (1 + line_ge[name]) / (1 + B)} for name in lines}}


# ---------------------------------------------------------------- authors' top-100 criterion
def k_of_cells(M):
    """for every cell (a,b) with odd b: k = -a*b^-1 mod M; -1 otherwise"""
    K = -np.ones((M, M), dtype=int)
    for b in range(1, M, 2):
        ib = pow(b, -1, M)
        for a in range(M):
            K[a, b] = (-a * ib) % M
    return K


def top100_keys(T, Kc, order=None, rng=None):
    """returns the list of decoded k over the top 100 odd-b cells.
    order: None -> stable sort by descending count over (a,b) ascending; 'random' -> random tie break;
    or an explicit array of cell indices giving the tie order."""
    M = T.shape[0]
    cnt = T.ravel()
    kc = Kc.ravel()
    idx = np.nonzero(kc >= 0)[0]
    if order is None:
        tie = idx
    elif isinstance(order, str) and order == "random":
        tie = rng.permutation(idx)
    else:
        pos = {c: i for i, c in enumerate(order)}
        tie = np.array(sorted(idx, key=lambda c: pos.get(c, 10 ** 9)))
    srt = tie[np.argsort(-cnt[tie], kind="stable")]
    top = srt[:100]
    return kc[top]


def top100_null(M, N, Kc, kind, trials, seed, cells=None):
    rng = np.random.default_rng(seed)
    hits = np.zeros((trials, M), dtype=bool)
    nks = np.zeros(trials, dtype=int)
    p = np.full(M * M, 1 / M ** 2)
    for t in range(trials):
        if kind == "uniform":
            T = rng.multinomial(N, p).reshape(M, M)
        else:
            u, v = cells[:, 0], cells[:, 1]
            T = np.bincount(u * M + rng.permutation(v), minlength=M * M).reshape(M, M)
        ks = top100_keys(T, Kc)
        hits[t, np.unique(ks)] = True
        nks[t] = len(np.unique(ks))
    return {"trials": trials, "pass_rate_per_k": hits.mean(0).tolist(),
            "mean_distinct_k_in_top100": float(nks.mean()), "min_distinct_k": int(nks.min())}


# ---------------------------------------------------------------- profile likelihood (descriptive)
def profile_lik(T, L):
    M = T.shape[0]
    n = T.ravel().astype(float)
    N = n.sum()
    B = np.outer(T.sum(1) / N, T.sum(0) / N).ravel()
    out = []
    for s in range(L.shape[0]):
        e, ll = prof_eta(n, L[s].ravel(), B)
        ll0 = np.dot(n[n > 0], np.log(B[n > 0]))
        out.append({"s": s, "eta_hat": e, "loglik_gain_over_product_nats": ll - ll0})
    return out


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--which", required=True, choices=["5bit", "6bit"])
    ap.add_argument("--counts", required=True)
    ap.add_argument("--bitarray")
    ap.add_argument("--out", required=True)
    ap.add_argument("--B", type=int, default=100000)
    ap.add_argument("--trials", type=int, default=20000)
    a = ap.parse_args()
    t0 = time.time()
    n = 5 if a.which == "5bit" else 6
    M = 2 ** n
    claimed = 7 if n == 5 else 42
    compiled_s = 23 if n == 5 else 42  # discrete log of Q_IDX w.r.t. P_IDX (sim_ideal.py)
    G, meta = load_counts_grid(a.counts, n)
    N = int(G.sum())
    res = {"which": a.which, "M": M, "N": N, "meta": meta, "claimed_key": claimed, "compiled_s": compiled_s}

    # shots and split
    if a.bitarray:
        keys, shape, nb = load_bitarray_keys(a.bitarray)
        cells = keys_to_cells(keys, n)
        assert np.array_equal(np.bincount(cells[:, 0] * M + cells[:, 1], minlength=M * M).reshape(M, M), G)
        t = np.arange(len(cells))
        D0, D1 = cells[t % 8 < 2], cells[t % 8 >= 2]
        res["split"] = "BitArray row index t mod 8 < 2"
    else:
        cells = grid_to_cells(G, np.random.default_rng(20261207))
        D0, D1 = cells[: N // 4], cells[N // 4:]
        res["split"] = "default_rng(20261207) permutation of expanded shots; first N/4 -> D0"

    LA, LB = family_A(M), family_B(M)
    FA, FB = statistics(LA), statistics(LB)
    K = M
    alpha1, alpha2 = 1e-6 / (K - 1), 1e-6

    # (a) independence
    indep = independence_evalues(D0, D1, M, LA)
    res["independence_UI"] = indep
    print("indep", indep, f"{time.time()-t0:.1f}s", flush=True)

    # lines for support fraction
    s_claim_B = (-pow(claimed, -1, M)) % M if claimed % 2 == 1 else None  # family-B line k=claimed as family-A s
    lines = {f"A_s{compiled_s}_compiled_ideal_support": LA[compiled_s] > 0,
             f"A_s{claimed}_claimed_key_as_discrete_log": LA[claimed] > 0,
             f"B_k{claimed}_authors_ridge_u_plus_{claimed}v": LB[claimed] > 0}
    Kc = k_of_cells(M)
    lines[f"B_k{claimed}_restricted_to_odd_b"] = (LB[claimed] > 0) & (Kc >= 0)
    perm = permutation_tests(cells, M, lines, a.B, seed=1)
    res["permutation"] = perm
    print("perm", {k: perm[k] for k in perm if k != "lines"}, f"{time.time()-t0:.1f}s", flush=True)

    # (c) support fraction with binomial tests
    sup = {}
    for name, mask in lines.items():
        c = int(G[mask].sum()); size = int(mask.sum())
        p0 = size / M ** 2
        bt = binomtest(c, N, p0, alternative="greater")
        Bm = np.outer(G.sum(1) / N, G.sum(0) / N)
        sup[name] = {"cells": size, "count": c, "fraction": c / N, "uniform_expectation_fraction": p0,
                     "product_of_marginals_expectation_fraction": float(Bm[mask].sum()),
                     "ideal_law_fraction": float(LA[compiled_s][mask].sum()),
                     "binomial_p_greater_vs_uniform": bt.pvalue,
                     "binomial_p_less_vs_uniform": binomtest(c, N, p0, alternative="less").pvalue}
    res["support_fraction"] = sup
    res["odd_b_fraction"] = {"count": int(G[:, 1::2].sum()), "fraction": float(G[:, 1::2].sum() / N),
                             "ideal_law": float(LA[compiled_s][:, 1::2].sum()),
                             "binomial_two_sided_vs_half": binomtest(int(G[:, 1::2].sum()), N, 0.5).pvalue}

    # all-line excess over product expectation (descriptive)
    Bm = np.outer(G.sum(1) / N, G.sum(0) / N) * N
    res["line_sums"] = {
        "A": [{"s": s, "count": int(G[LA[s] > 0].sum()), "product_expect": float(Bm[LA[s] > 0].sum())} for s in range(M)],
        "B": [{"k": k, "count": int(G[LB[k] > 0].sum()), "product_expect": float(Bm[LB[k] > 0].sum())} for k in range(M)]}

    # (b) rule-S-style pairwise e-values, both families
    for fam, F, L in [("A", FA, LA), ("B", FB, LB)]:
        logE, md = pair_log_evalues(F, G)
        dec = rule_s_decision(logE, indep["log_E_I_keyshaped"], alpha1, alpha2)
        tgt = {"claimed": claimed, "compiled": compiled_s if fam == "A" else ((-pow(compiled_s, -1, M)) % M if compiled_s % 2 else None)}
        detail = {}
        for nm, j in tgt.items():
            if j is None:
                continue
            row = logE[j]
            detail[nm] = {"key": j, "min_pair_logE": float(np.nanmin(np.delete(row, j))),
                          "argmin_opponent": int(np.nanargmin(np.where(np.arange(K) == j, np.inf, row))),
                          "n_pairs_passed": int(np.sum(np.delete(row, j) >= dec["threshold_log_1_over_alpha1"])),
                          "max_logE_against_it": float(np.nanmax(logE[:, j])),
                          "empirical_mean_f_j_minus_f_i_min": float(np.nanmin(np.delete(md[j], j)))}
        res[f"ruleS_family_{fam}"] = {"alpha1": alpha1, "alpha2": alpha2, "K": K, **dec, "targets": detail,
                                      "max_pair_logE_overall": float(np.nanmax(logE))}
        print("ruleS", fam, {k: dec[k] for k in ["keys_passing_all_pairs", "certified", "dhat_argmax_min_pair_logE"]},
              detail, f"{time.time()-t0:.1f}s", flush=True)

    # profile likelihood (descriptive)
    pl = profile_lik(G, LA)
    res["profile_likelihood_A"] = pl
    order = sorted(pl, key=lambda r: -r["loglik_gain_over_product_nats"])
    res["profile_likelihood_A_top5"] = order[:5]
    res["profile_likelihood_A_compiled"] = pl[compiled_s]
    res["profile_likelihood_A_claimed"] = pl[claimed]

    # (d) authors' top-100 criterion
    d = json.load(open(a.counts))["counts"]
    json_order = []
    for k_ in d:
        if d[k_]:
            aa, bb = int(k_[n:][::-1], 2), int(k_[:n][::-1], 2)
            json_order.append(aa * M + bb)
    ks_json = top100_keys(G, Kc, order=np.array(json_order))
    ks_ab = top100_keys(G, Kc)
    rr = np.random.default_rng(4)
    rand_pass = np.mean([claimed in top100_keys(G, Kc, order="random", rng=rr) for _ in range(2000)])
    res["top100_observed"] = {
        "tie_order_json_insertion": {"claimed_found": bool(claimed in ks_json), "distinct_k": sorted(set(int(x) for x in ks_json)),
                                     "n_distinct_k": len(set(ks_json.tolist())), "times_claimed": int(np.sum(ks_json == claimed)),
                                     "compiled_line_k_found": (bool(((-pow(compiled_s, -1, M)) % M) in ks_json) if compiled_s % 2 else None)},
        "tie_order_ab_ascending": {"claimed_found": bool(claimed in ks_ab), "n_distinct_k": len(set(ks_ab.tolist()))},
        "random_tie_break_pass_fraction_2000": float(rand_pass),
        "keys_never_in_top100_json_order": sorted(set(range(M)) - set(int(x) for x in ks_json))}
    print("top100 obs", res["top100_observed"], flush=True)
    res["top100_null_uniform"] = top100_null(M, N, Kc, "uniform", a.trials, seed=2)
    res["top100_null_uniform"]["pass_rate_claimed"] = res["top100_null_uniform"]["pass_rate_per_k"][claimed]
    print("top100 uniform", res["top100_null_uniform"]["pass_rate_claimed"], res["top100_null_uniform"]["mean_distinct_k_in_top100"], f"{time.time()-t0:.1f}s", flush=True)
    res["top100_null_permutation"] = top100_null(M, N, Kc, "perm", a.trials, seed=3, cells=cells)
    res["top100_null_permutation"]["pass_rate_claimed"] = res["top100_null_permutation"]["pass_rate_per_k"][claimed]
    print("top100 perm", res["top100_null_permutation"]["pass_rate_claimed"], res["top100_null_permutation"]["mean_distinct_k_in_top100"], f"{time.time()-t0:.1f}s", flush=True)

    res["runtime_s"] = time.time() - t0
    json.dump(res, open(a.out, "w"), indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o))
    print("done", res["runtime_s"])


if __name__ == "__main__":
    main()
