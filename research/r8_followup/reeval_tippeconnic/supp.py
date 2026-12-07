# supp.py — supplementary checks (own code; NOT pre-registered, labelled as such in RESULTS.md).
#  S1 ideal law under alternative bitstring parsings (published + 3 others): where is the published decode mass?
#  S2 authors' recovered-k histogram (sum of counts over odd-b cells decoding to k): rank of claimed / compiled-line key
#  S3 authors' top-100 criterion and independence tests on the authors' own oracle-free control runs (ibm_fez)
#  S4 power: probability that the pre-registered rule certifies the compiled key when a signal fraction eta of the
#     ideal law is mixed into the observed product-of-marginals background (N = 16384)
# Usage: python -I supp.py --ideal out/ideal_law.json --c5 <5bit counts> --c6 <6bit counts> --controls <json ...> --out out/supp.json
import sys, os, json, argparse, math, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from load_data import load_counts_grid, grid_to_cells
from analyze import (family_A, statistics, pair_log_evalues, independence_evalues, permutation_tests,
                     k_of_cells, top100_keys, THETAS, W)
from scipy.special import logsumexp


def parse_variants(n):
    """map physical (u, v) -> parsed (a, b) under four conventions. Physical u,v are what the published
    parsing returns (verified in sim_ideal.py), i.e. key[n:] reversed = u bits MSB-first."""
    def rev(x):
        return int(format(x, f"0{n}b")[::-1], 2)
    return {
        "published (a=rev(key[n:]), b=rev(key[:n]))": lambda u, v: (u, v),
        "no reversal (a=key[n:], b=key[:n])": lambda u, v: (rev(u), rev(v)),
        "swap halves + reversal (a=rev(key[:n]), b=rev(key[n:]))": lambda u, v: (v, u),
        "swap halves, no reversal (a=key[:n], b=key[n:])": lambda u, v: (rev(v), rev(u)),
    }


def S1(ideal):
    out = {}
    for label, claimed in [("5bit", 7), ("6bit", 42)]:
        d = ideal[label]; M = d["M"]; n = d["n"]
        cells = [tuple(c) for c in d["support_cells"]]
        res = {}
        for name, f in parse_variants(n).items():
            dec = {}
            odd = 0.0
            for (u, v) in cells:
                a, b = f(u, v)
                if b % 2 == 1:
                    odd += 1 / M
                    k = (-a * pow(b, -1, M)) % M
                    dec[k] = dec.get(k, 0) + 1 / M
            res[name] = {"ideal_mass_on_odd_b": odd, "ideal_mass_decoding_to_claimed": dec.get(claimed, 0.0),
                         "decode_distribution": {str(k): round(v, 6) for k, v in sorted(dec.items())}}
        out[label] = res
    return out


def S2(G, M, claimed, compiled_line_k):
    Kc = k_of_cells(M)
    h = np.zeros(M)
    for a in range(M):
        for b in range(1, M, 2):
            h[Kc[a, b]] += G[a, b]
    order = list(np.argsort(-h, kind="stable"))
    r = {"hist": h.astype(int).tolist(), "top5": [(int(k), int(h[k])) for k in order[:5]],
         "rank_claimed_1based": order.index(claimed) + 1, "count_claimed": int(h[claimed]),
         "median_count": float(np.median(h))}
    if compiled_line_k is not None:
        r["rank_compiled_line_k_1based"] = order.index(compiled_line_k) + 1
        r["count_compiled_line_k"] = int(h[compiled_line_k])
    return r


def S3(paths):
    out = {}
    M, n = 32, 5
    Kc = k_of_cells(M)
    LA = family_A(M)
    for p in paths:
        G, meta = load_counts_grid(p, n)
        N = int(G.sum())
        if N == 0:
            continue
        ks = top100_keys(G, Kc)
        cells = grid_to_cells(G, np.random.default_rng(20261207))
        ind = independence_evalues(cells[: N // 4], cells[N // 4:], M, LA)
        perm = permutation_tests(cells, M, {"A_s23": LA[23] > 0}, 20000, seed=11)
        out[os.path.basename(p)] = {
            "experiment": meta.get("experiment"), "backend": meta.get("backend"), "shots": N,
            "k7_in_top100": bool(7 in ks), "n_distinct_k_in_top100": int(len(set(ks.tolist()))),
            "times_k7": int(np.sum(ks == 7)),
            "G_perm_p": perm["p_value_G"], "G_obs": perm["G_obs"], "G_perm_mean": perm["G_perm_mean"],
            "log_E_I_keyshaped": ind["log_E_I_keyshaped"], "log_E_I_generic": ind["log_E_I_generic"],
            "frac_on_s23_line": perm["lines"]["A_s23"]["observed"] / N}
        print(os.path.basename(p), out[os.path.basename(p)], flush=True)
    return out


def certify_compiled(T, F, s_star, alpha1, alpha2, LA, rng):
    """exact rule decision for 'certify s_star' (computes full rows only where needed)."""
    K, M = F.shape[0], T.shape[0]
    n = T.ravel().astype(float)
    Fr = F.reshape(K, -1)
    thr = math.log(1 / alpha1)

    def logE(j, i):
        D = Fr[j] - Fr[i]
        b = (-D).max()
        Y = D / b
        return logsumexp([np.dot(n, np.log1p(th * Y)) for th in THETAS] + np.log(W))

    row_ok = all(logE(s_star, i) >= thr for i in range(K) if i != s_star)
    if not row_ok:
        return False
    for j in range(K):
        if j != s_star and logE(j, s_star) >= thr:
            if all(logE(j, i) >= thr for i in range(K) if i != j):
                return False  # another key also passes -> no certification
    N = int(n.sum())
    cells = grid_to_cells(T, rng)
    ind = independence_evalues(cells[: N // 4], cells[N // 4:], M, LA)
    return ind["log_E_I_keyshaped"] >= math.log(1 / alpha2)


def S4(G, M, s_star, etas, reps, seed):
    rng = np.random.default_rng(seed)
    N = int(G.sum())
    LA = family_A(M); F = statistics(LA)
    B = np.outer(G.sum(1) / N, G.sum(0) / N)
    alpha1, alpha2 = 1e-6 / (M - 1), 1e-6
    out = {}
    for eta in etas:
        P = (eta * LA[s_star] + (1 - eta) * B).ravel()
        c = 0
        for _ in range(reps):
            T = rng.multinomial(N, P).reshape(M, M)
            c += certify_compiled(T, F, s_star, alpha1, alpha2, LA, rng)
        out[str(eta)] = {"reps": reps, "P_certify": c / reps}
        print("power", M, eta, c / reps, flush=True)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ideal", required=True)
    ap.add_argument("--c5", required=True)
    ap.add_argument("--c6", required=True)
    ap.add_argument("--controls", nargs="*", default=[])
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    t0 = time.time()
    ideal = json.load(open(a.ideal))
    res = {"S1_parse_variants_ideal_law": S1(ideal)}
    print(json.dumps(res["S1_parse_variants_ideal_law"], indent=0)[:3000], flush=True)
    G5, _ = load_counts_grid(a.c5, 5); G6, _ = load_counts_grid(a.c6, 6)
    res["S2_recovered_k_histogram"] = {"5bit": S2(G5, 32, 7, 25), "6bit": S2(G6, 64, 42, None)}
    print(res["S2_recovered_k_histogram"]["5bit"]["top5"], res["S2_recovered_k_histogram"]["5bit"]["rank_claimed_1based"],
          res["S2_recovered_k_histogram"]["5bit"]["rank_compiled_line_k_1based"],
          res["S2_recovered_k_histogram"]["6bit"]["top5"], res["S2_recovered_k_histogram"]["6bit"]["rank_claimed_1based"], flush=True)
    res["S3_controls"] = S3(a.controls)
    res["S4_power"] = {"5bit_s23_on_observed_product_background": S4(G5, 32, 23, [0.005, 0.01, 0.015, 0.02, 0.03], 40, 7),
                       "6bit_s42_on_observed_product_background": S4(G6, 64, 42, [0.005, 0.01, 0.015, 0.02, 0.03], 20, 8)}
    res["runtime_s"] = time.time() - t0
    json.dump(res, open(a.out, "w"), indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o))
    print("done", res["runtime_s"])


if __name__ == "__main__":
    main()
