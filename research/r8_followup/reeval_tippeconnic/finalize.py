# finalize.py — tie-break sensitivity of the uniform top-100 null, eta upper bounds, and results.json assembly (own code).
# Usage: python -I finalize.py --r5 out/results_5bit.json --r6 out/results_6bit.json --supp out/supp.json
#                             --ideal out/ideal_law.json --prereg prereg_reeval.json --out results.json
import sys, os, json, argparse, hashlib
import numpy as np
from scipy.stats import beta
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from analyze import k_of_cells, top100_keys


def uniform_null_ties(M, N, claimed, trials, seed, rule):
    rng = np.random.default_rng(seed)
    Kc = k_of_cells(M)
    hits = np.zeros(M)
    p = np.full(M * M, 1 / M ** 2)
    for _ in range(trials):
        T = rng.multinomial(N, p).reshape(M, M)
        if rule == "random":
            ks = top100_keys(T, Kc, order="random", rng=rng)
        else:  # r7 noise_baselines.py rule: sorted((count, a, b), reverse=True)
            cells = sorted(((T[a, b], a, b) for a in range(M) for b in range(1, M, 2)), reverse=True)[:100]
            ks = np.array([Kc[a, b] for _, a, b in cells])
        hits[np.unique(ks)] += 1
    return {"rule": rule, "trials": trials, "seed": seed, "pass_rate_claimed": hits[claimed] / trials,
            "pass_rate_min_over_k": float(hits.min() / trials), "pass_rate_max_over_k": float(hits.max() / trials)}


def eta_upper(count, N, bfrac, conf=0.95):
    """one-sided Clopper-Pearson upper bound on the line fraction, converted to eta under
    Q = eta*m_s + (1-eta)*B with B fixed at the observed product of marginals (approximation)."""
    fu = beta.ppf(conf, count + 1, N - count)
    return {"count": count, "N": N, "fraction_upper_95": float(fu), "product_fraction": bfrac,
            "eta_upper_95": float(max(0.0, (fu - bfrac) / (1 - bfrac)))}


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    for k in ["r5", "r6", "supp", "ideal", "prereg", "out"]:
        ap.add_argument("--" + k, required=True)
    a = ap.parse_args()
    r5, r6, sp, idl = (json.load(open(x)) for x in (a.r5, a.r6, a.supp, a.ideal))
    ties = {"5bit": [uniform_null_ties(32, 16384, 7, 20000, 5, "random"), uniform_null_ties(32, 16384, 7, 20000, 6, "r7")],
            "6bit": [uniform_null_ties(64, 16384, 42, 20000, 7, "random")]}
    print(json.dumps(ties, indent=1), flush=True)
    s5 = r5["support_fraction"]["A_s23_compiled_ideal_support"]; s6 = r6["support_fraction"]["A_s42_compiled_ideal_support"]
    etab = {"5bit_s23": eta_upper(s5["count"], 16384, s5["product_of_marginals_expectation_fraction"]),
            "6bit_s42": eta_upper(s6["count"], 16384, s6["product_of_marginals_expectation_fraction"])}
    print(etab)

    def core(r, fam_keys):
        return {
            "independence": {"G_obs": r["permutation"]["G_obs"], "G_perm_mean": r["permutation"]["G_perm_mean"],
                             "p_perm": r["permutation"]["p_value_G"], "B": r["permutation"]["B"],
                             "MI_plugin_nats": r["permutation"]["MI_plugin_nats"],
                             "log_E_I_keyshaped": r["independence_UI"]["log_E_I_keyshaped"],
                             "log_E_I_generic": r["independence_UI"]["log_E_I_generic"], "split": r["split"]},
            "ruleS": {fam: {"alpha1": r[f"ruleS_family_{fam}"]["alpha1"], "alpha2": r[f"ruleS_family_{fam}"]["alpha2"],
                            "threshold_nats": r[f"ruleS_family_{fam}"]["threshold_log_1_over_alpha1"],
                            "certified": r[f"ruleS_family_{fam}"]["certified"],
                            "keys_passing_all_pairs": r[f"ruleS_family_{fam}"]["keys_passing_all_pairs"],
                            "best_min_pair_logE": max(r[f"ruleS_family_{fam}"]["min_pair_logE_per_key"]),
                            "max_pair_logE_any": r[f"ruleS_family_{fam}"]["max_pair_logE_overall"],
                            "targets": r[f"ruleS_family_{fam}"]["targets"]} for fam in fam_keys},
            "support_fraction": r["support_fraction"], "permutation_lines": r["permutation"]["lines"],
            "odd_b": r["odd_b_fraction"],
            "profile_likelihood_top5": r["profile_likelihood_A_top5"],
            "profile_likelihood_compiled": r["profile_likelihood_A_compiled"],
            "top100_observed": r["top100_observed"],
            "top100_null_uniform_ab_ties": {"pass_rate_claimed": r["top100_null_uniform"]["pass_rate_claimed"],
                                            "mean_distinct_k": r["top100_null_uniform"]["mean_distinct_k_in_top100"],
                                            "trials": r["top100_null_uniform"]["trials"]},
            "top100_null_permutation": {"pass_rate_claimed": r["top100_null_permutation"]["pass_rate_claimed"],
                                        "mean_distinct_k": r["top100_null_permutation"]["mean_distinct_k_in_top100"],
                                        "pass_rate_min_over_k": min(r["top100_null_permutation"]["pass_rate_per_k"]),
                                        "trials": r["top100_null_permutation"]["trials"]}}

    verdict = {
        "5bit": {"key_information_detected": r5["permutation"]["p_value_G"] < 0.01,
                 "claimed_k7_certified_familyA": r5["ruleS_family_A"]["certified"] == 7,
                 "claimed_k7_certified_familyB": r5["ruleS_family_B"]["certified"] == 7,
                 "any_key_certified": [r5["ruleS_family_A"]["certified"], r5["ruleS_family_B"]["certified"]],
                 "ideal_prob_of_cells_decoding_to_7": 0.0,
                 "authors_criterion_passes_for_n_of_32_keys_on_observed_data": r5["top100_observed"]["tie_order_json_insertion"]["n_distinct_k"]},
        "6bit": {"key_information_detected": r6["permutation"]["p_value_G"] < 0.01,
                 "claimed_k42_certified_familyA": r6["ruleS_family_A"]["certified"] == 42,
                 "claimed_k42_certified_familyB": r6["ruleS_family_B"]["certified"] == 42,
                 "any_key_certified": [r6["ruleS_family_A"]["certified"], r6["ruleS_family_B"]["certified"]],
                 "ideal_prob_on_odd_b_cells_used_by_authors_decoder": 0.0,
                 "authors_criterion_passes_for_n_of_64_keys_on_observed_data": r6["top100_observed"]["tie_order_json_insertion"]["n_distinct_k"]}}
    out = {
        "track": "F-A / RE-T (Tippeconnic 5-bit arXiv:2507.10592 and 6-bit qubits.work experiment76)",
        "date": "2026-12-07",
        "verdict": verdict,
        "prereg": {"file": "prereg_reeval.json", "sha256": sha(a.prereg)},
        "problem_reconstruction": {
            "5bit": {"ORDER": 32, "P_IDX": 1, "Q_IDX": 23, "discrete_log_encoded_by_oracle": 23,
                     "claimed_k": 7, "note": "23 = 7^-1 mod 32; with P->1 the label of 7P is 7, not 23",
                     "ideal_support": "v = 23 u (mod 32), 32 cells x 1/32 (sim_ideal.py)",
                     "authors_decode_on_ideal_law": idl["5bit"]["published_decode_distribution_on_odd_b"],
                     "ideal_mass_on_cells_decoding_to_7": 0.0},
            "6bit": {"ORDER": 64, "P_IDX": 11, "Q_IDX": 14, "discrete_log_encoded_by_oracle": 42, "claimed_k": 42,
                     "note": "Q_IDX = 42*11 mod 64 = 14 computed from k",
                     "ideal_support": "v = 42 u (mod 64), 64 cells x 1/64; all v even",
                     "ideal_mass_on_odd_b": idl["6bit"]["total_prob_on_odd_b"]}},
        "5bit": core(r5, ["A", "B"]), "6bit": core(r6, ["A", "B"]),
        "top100_uniform_tie_sensitivity": ties,
        "eta_upper_bounds_approx": etab,
        "supplementary_not_preregistered": {
            "parse_variants_ideal_law": sp["S1_parse_variants_ideal_law"],
            "recovered_k_histogram": {k: {kk: v[kk] for kk in v if kk != "hist"} for k, v in sp["S2_recovered_k_histogram"].items()},
            "authors_control_runs": sp["S3_controls"],
            "power_ruleS_N16384": sp["S4_power"]},
    }
    json.dump(out, open(a.out, "w"), indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o))
    print("written", a.out)


if __name__ == "__main__":
    main()
