# RE-L step 4: statistical tests on what the published files actually contain (binary success per run and
# the "Unique outcomes" count), combining the outputs of s1-s3b into results.json.
# Usage: python -I s4_tests.py <s1.json> <s2.json> <s3.json> <s3b.json> <results.json> [s0_selftest.json]
import sys, json, math
import numpy as np
from scipy import stats, special, integrate

s1, s2, s3, s3b = (json.load(open(p)) for p in sys.argv[1:5])
out_path = sys.argv[5]
runs2 = s2["results"]

# ------------------------------------------------------------ (c) 6-bit control: 10 runs x 8 shots, 4 successes
mr = [r for r in runs2 if r["file"] == "challenge_6-multirun.txt"]
X = sum(1 for r in mr if r["reported_d"] is not None)
Nr = len(mr)
assert (X, Nr) == (4, 10)


def binom_tests(p0, x=X, N=Nr):
    pval = float(stats.binom.sf(x - 1, N, p0))
    lik0 = p0 ** x * (1 - p0) ** (N - x)
    e_unif = special.beta(x + 1, N - x + 1) / lik0                                  # mixture LR, p ~ U(0,1)
    num, _ = integrate.quad(lambda p: p ** x * (1 - p) ** (N - x), p0, 1)
    e_onesided = num / (1 - p0) / lik0                                               # mixture LR, p ~ U(p0,1)
    phat = x / N
    lr_max = phat ** x * (1 - phat) ** (N - x) / lik0                               # upper bound on any LR e-value
    return dict(p0=p0, p_value_P_X_ge_4=pval, e_mixture_uniform_prior=e_unif, e_mixture_onesided_prior=e_onesided,
                LR_at_MLE_upper_bound=lr_max)


mr_nulls = mr[0]["nulls"]
nulls_c = {
    "README_null_p0.20": 0.20,
    "uniform_residues_direct_only_(README_MC_as_described)": -math.expm1(8 * math.log1p(-(30 / 31) / 31)),
    "uniform_bits_code_exact_direct+pairs": mr_nulls["uniform_q0.5"]["P_success_code_MC"],
    "noiseless_circuit_code_exact": s3["ch6_dense"]["shots"]["8"]["P_success_code_MC"],
}
for lab, e in mr_nulls.items():
    if lab != "uniform_q0.5":
        nulls_c["biased_bits_" + lab] = e["P_success_code_MC"]
test_c = {lab: binom_tests(p0) for lab, p0 in nulls_c.items()}
ci = stats.binomtest(X, Nr).proportion_ci(confidence_level=0.95, method="exact")
per_shot = lambda P: 1 - (1 - P) ** (1 / 8)                                          # ignores the small pair term
effect_c = dict(successes=X, runs=Nr, shots_per_run=8, p_hat=X / Nr, clopper_pearson_95=[ci.low, ci.high],
                implied_per_shot_hit_rate_times_n=[31 * per_shot(ci.low), 31 * per_shot(X / Nr), 31 * per_shot(ci.high)],
                reference_n_times_p_uniform=mr_nulls["uniform_q0.5"]["n_times_p"],
                reference_n_times_p_noiseless=s3["ch6_dense"]["n_times_p_direct"])

# ------------------------------------------------------------ single runs: success event vs its null probability
single = []
for r in runs2:
    if r["file"] == "challenge_6-multirun.txt":
        continue
    u = r["nulls"]["uniform_q0.5"]
    p_u = u["P_success_code_MC"] if u["P_success_code_MC"] is not None else u["P_success_direct_only"]
    p_u_is_lower_bound = u["P_success_code_MC"] is None
    alt = {lab: (e["P_success_code_MC"] if e["P_success_code_MC"] is not None else e["P_success_direct_only"])
           for lab, e in r["nulls"].items() if lab != "uniform_q0.5"}
    ideal_key = {("4", "dense"): "ch4_dense", ("4", "coordinate"): "ch4_dense", ("4", "arithmetic"): "ch4_dense",
                 ("4", "semiclassical"): "ch4_semicl", ("6", "dense"): "ch6_dense", ("6", "coordinate"): "ch6_dense",
                 ("6", "semiclassical"): "ch6_semicl", ("7", "semiclassical"): "ch7_semicl", ("8", "permutation"): "ch8_perm",
                 ("9", "permutation"): "ch9_perm", ("10", "permutation"): "ch10_perm"}.get((str(r["challenge"]), r["strategy"]))
    S = r["shots"]
    if ideal_key:
        ide = s3[ideal_key]
        e_ = ide["shots"].get(str(S), {})
        p_ideal = e_.get("P_success_code_MC", e_.get("P_success_poisson_approx"))
        if p_ideal is None:
            p_ideal = -math.expm1(S * math.log1p(-ide["p_direct_hit_per_shot"]))
        p_ideal_src = ideal_key
    else:
        key = {16: "ch16_ripple", 17: "ch17_ripple"}[r["challenge"]]
        ph = s3b[key]["p_direct_hit_per_shot"]
        p_ideal = -math.expm1(S * math.log1p(-ph))
        p_ideal_src = key + " (importance sampling, n*p = %.4f +- %.4f)" % (s3b[key]["n_times_p"], s3b[key]["n_times_se"])
    success = r["reported_d"] is not None
    U, Eu = r["unique"], r["unique_expected_uniform"]
    coll_obs, coll_exp = S - U, S - Eu
    # P(unique <= observed | uniform): Poisson approximation for the number of repeats when S/K <= 0.01,
    # otherwise normal approximation with the occupancy variance (s1 'unique_sd_uniform_approx')
    K = 2 ** r["measured_bits"]
    sd = [x for x in s1["runs"] if x["job_id"] == r["job_id"]][0]["unique_sd_uniform_approx"]
    if S / K <= 0.01:
        p_coll = float(stats.poisson.sf(coll_obs - 1, coll_exp)) if coll_exp > 0 else None
        z = None
    else:
        z = (U - Eu) / sd
        p_coll = float(stats.norm.cdf(z))
    single.append(dict(file=r["file"], job_id=r["job_id"], challenge=r["challenge"], strategy=r["strategy"], shots=S,
                       n=r["n"], d=r["d"], success=success,
                       P_success_null_uniform=p_u, null_uniform_is_lower_bound=p_u_is_lower_bound,
                       P_success_null_biased=alt, P_success_noiseless_circuit=p_ideal, noiseless_source=p_ideal_src,
                       e_value_success_vs_uniform=(1 / p_u if success else 0.0), p_value_success_vs_uniform=(p_u if success else 1.0),
                       expected_verified_hits_uniform=u["expected_direct_hits"],
                       P_mode_procedure_uniform=u.get("P_mode_procedure_returns_d"),
                       unique_observed=U, unique_expected_uniform=Eu, repeats_observed=coll_obs, repeats_expected_uniform=coll_exp,
                       p_value_unique_le_obs_uniform=p_coll, z_unique_vs_uniform=z, q_fit_from_unique=r["q_fit_from_unique"]))

prod_e = float(np.prod([x["e_value_success_vs_uniform"] for x in single]))
p16 = [x for x in single if x["challenge"] == 16][0]["P_success_null_uniform"]
p17 = [x for x in single if x["challenge"] == 17][0]["P_success_null_uniform"]

res = dict(
    data_availability=dict(per_shot_data_published=False,
                           note="executions/*.txt are console logs: command, curve, strategy, qubits, 2Q gates, depth, job ID, "
                                "'Unique outcomes', RESULT d / FAILED. No bitstrings, counts or candidate lists in any of the 17 commits."),
    tests_not_computable=dict(a_candidate_distribution_vs_uniform="needs per-shot (j,k,r) or counts; not published",
                              b_verified_hits_count_vs_binomial_and_key_shuffle="needs counts; logs report only whether >=1 verified candidate existed"),
    challenges=s1["challenges"],
    control_6bit_multirun=dict(tests=test_c, effect=effect_c),
    single_runs=single,
    combined=dict(product_of_success_e_values_vs_uniform_all_single_runs=prod_e,
                  P_both_16_and_17_succeed_under_uniform=p16 * p17,
                  note="e-values assume every attempted run is reported and the success rule was fixed in advance; "
                       "unknown unreported attempts would invalidate them."),
    noiseless_structure=dict(exact=s3, importance_sampling=s3b),
    selftest=(json.load(open(sys.argv[6])) if len(sys.argv) > 6 else None),
    meta=dict(track="RE-L", date="2026-12-07", source_repo="github.com/GiancarloLelli/quantum",
              source_commit="7925f6ec5b57f185d865eae71ea356c31965e8ad", external_code_executed=False),
)
json.dump(res, open(out_path, "w"), indent=1)
print("multirun:", json.dumps(test_c, indent=1))
print("effect:", effect_c)
for x in single:
    print(f'{x["file"]:18s} S={x["shots"]:>5} n={x["n"]:>6} succ={x["success"]} P0_unif={x["P_success_null_uniform"]:.4f}'
          f'{"(lb)" if x["null_uniform_is_lower_bound"] else ""} P_noiseless={x["P_success_noiseless_circuit"]:.4f} '
          f'e={x["e_value_success_vs_uniform"]:.3f} uniq={x["unique_observed"]}/{x["unique_expected_uniform"]:.1f} p_uniq={x["p_value_unique_le_obs_uniform"]} z={x["z_unique_vs_uniform"]}')
print("product e:", prod_e, " P(16&17 | uniform) =", p16 * p17)
