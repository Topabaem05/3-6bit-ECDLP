# Pre-Registered Finitely Certified Benchmarking for Small Semiclassical Shor-ECDLP Dynamic Circuits (`shor-ecdlp-f7-benchmark-2026`)

> This package formalizes Version 1.1 of the companion manuscript (`../paper/main.tex`, compiled to `../paper/main.pdf`) and its frozen theory specification (`../w21_campaign_v4_4_2/theory/THEOREM_v4_4_2.md`) in the standalone package layout of [`google-deepmind/formal-papers`](https://github.com/google-deepmind/formal-papers). See [`formalization.yaml`](formalization.yaml) for package metadata.

Machine-checked formalization in **Lean 4** (`leanprover/lean4:v4.36.0`, built on `Mathlib` and `PaperLib` `v4.36.0`) under standard Lean axioms (`propext`, `Classical.choice`, `Quot.sound`), with `0` `sorry`s and `0` custom axioms or `megatheorem`s.

## Source & Attribution

- **Title**: *A Pre-Registered, Blind-by-Design Certification Protocol for Small Semiclassical Shor-ECDLP Dynamic Circuits: Theory, Live Certification and Prospective Replication on IBM Heron r2, and Machine-Checked Lean 4 Formalization*
- **Author(s)**: Choi Min Wook (`choijjs83@gmail.com`)
- **Version**: Version 1.1 (2026-12-09), paired with frozen Amendment 2 campaign registration `v4.4.2` (`w21_campaign_v4_4_2/campaign_v4_4_2.json`, sha256 `b8f00e215b333d7e95e80e4992ade7cad3d1fd4f6d70a991a59531326310bb3f`), unmodified prospective confirmatory replication `v4.4.2-conf` (`w23_campaign_v4_4_2_conf/campaign_v4_4_2_conf.json`, sha256 `8fd1127f1f1981bef7ce648efbec23a0b82553c484068c43fa4fb4a84bda1d3e`), and live IBM Heron r2 (`ibm_kingston`) public timestamped records <https://gist.github.com/Topabaem05/39ff7f5efbad4142b7eb0d4fdc92bc90> and <https://gist.github.com/Topabaem05/e3986988522244b9f4068520be3b489b>
- **Source Paper License**: Creative Commons Attribution 4.0 International (CC BY 4.0) (<https://creativecommons.org/licenses/by/4.0/>, legal code: <https://creativecommons.org/licenses/by/4.0/legalcode>)
- **Formalization Code License**: Apache License, Version 2.0 ([LICENSE](LICENSE))
- **Disclaimer of Warranties**: Provided as-is without warranties of any kind (Section 5 of CC BY 4.0; see <https://creativecommons.org/licenses/by/4.0/legalcode>).
- **Modifications / Adaptation Notice**: These Lean 4 modules and companion `README.md` are an AI-generated mathematical formalization adapted from Version 1.1 of the source manuscript and `THEOREM_v4_4_2.md`, reviewed by the first author (Choi Min Wook); no independent external peer review has yet been performed.

## Scope & Mathematical Framework

Every mathematical definition, theorem, lemma, and corollary in Sections 2–4 of the manuscript (`Definition 1` through `Theorem 4`, `Lemma 1`–`Lemma 2`, `Corollary 1`, and `Eq. (1)`) is formalized unconditionally under standard Lean axioms across four independent Lean 4 modules under `Papers/shor_ecdlp_f7_benchmark_2026/`:

1. **Finite-group algebraic specification and ideal semiclassical law (`CircuitAndLaw.lean`):** Concrete elliptic curve $E(\mathbb{F}_7) : y^2 = x^3 + 2x + 6$ with base point $G = (1, 3)$, prime order $r = 11$, lexicographic 4-qubit label encoding into `Fin 16` (11 used labels, 5 unused completion labels), exact stage blocks with a single global phase (`Definition 1`), guarded Fejér kernel with unconditional grid normalization $\sum_{u \in \mathrm{Fin}\,M} F_M(\phi - u/M) = 1$ for every $M \ge 1$, ideal record law `Eq. (1)`, single-register marginal key-invariance, swap symmetry $P(v, u \mid d) = P(u, v \mid d^{-1} \bmod r)$ (`Theorem 4`), and the KAT non-self-inverse criterion ($2, 3 \in \mathbb{Z}/11\mathbb{Z}$).
2. **Rule S / Rule S v4 finite-sample certification theory (`RuleSAndCrossFit.lean`):** Uniform double centring (`Lemma 1`), Rule S / Rule S v4 pair e-processes, deterministic smallest-key $\hat{d}$ tie-breaking, and 4-fold contiguous cross-fit independence e-value $\bar{I}_N$ (`Definition 2`), discrete Gibbs / empirical product-MLE domination and fixed-$N$ Class (i) Markov bound (`Theorem 1(i)`), adaptive sequential-kernel pair supermartingale optional-stopping and Ville maximal inequality for Class (ii) (`Theorem 1(ii)`), combined $(C_\tau)$ and `(INT)` per-key ($\beta = 9 \times 10^{-7}$) and 10-target campaign ($9 \times 10^{-6}$) bounds (`Theorem 1(iii)`), and general prime-order $r \ge 3$ scaling (`Theorem 4`).
3. **Split-free exchangeable Dirichlet–Multinomial `KF-G` and Blocking Monotonicity (`KFGAndBlocking.lean`):** Concrete 6-partition / 36-pair coarse family on `Fin 16`, exact exchangeable Dirichlet–Multinomial (Pólya-urn) sequence law with unconditional normalization and row-permutation invariance, fixed-$N$ `KF-G` validity $\mathbb{E}[G_N] \le 1$ and alarm tail bound $\le \alpha_{\mathrm{KF}}$ (`Theorem 2`), and Blocking Monotonicity Lemma A3.1 (`Lemma 2`) covering both post-shot target guards and $\mathcal{F}_0$-measurable pre-target gates, including the Amendment 2 (`v4.4.2`) `role="kf"` `cb[0]` envelope shift (`0.5502` $\to$ `0.66`).
4. **Duplicate-key blocking and exact design-based randomisation $p$-value (`RandomisationTest.lean`):** Duplicate-key removal operator `dupKeyBlock` (blocking-only, injective output, idempotent), exact discrete survival super-uniformity, conditional validity $\mathbb{P}(p \le q \mid \mathrm{Rep}) \le q$ under $(H_\sigma)$ and `(FIX)`, exact inclusion–exclusion match-count formula $N_h(c)$ (`Theorem 3`), exact algebraic characterization $p \le 10^{-6} \iff M(c, \sigma) = n \wedge 8 \le n$ for $K = 10$ without enumerating $10!$ permutations (`Corollary 1`), and exact verification of the live `ibm_kingston` `v4.4.2` outcome ($10/10$ certified correct $\implies p = 1/3,628,800 < 10^{-6}$).

> **Scientific boundary:** Formal verification in Lean 4 machine-checks the logical deduction from the explicitly stated mathematical hypotheses ($(C_\tau)$, `(INT)`, $(H_\sigma)$, `(FIX)`, exact product-law null) to the stated error bounds. It does **not** prove that any physical quantum processor satisfies $(C_\tau)$ or `(INT)`, nor does it verify classical simulation noise models.

## Module & Section Mapping

| Paper Statement / Section | Lean Module | Key Formalized Declarations (`Papers.shor_ecdlp_f7_benchmark_2026.*`) |
|:--- |:--- |:--- |
| Section 2 (`E(F_7)` group, order `r = 11`, keys `1..10`, `Fin 16` labels) | `CircuitAndLaw.lean` | `EcF7`, `ecF7_card`, `ecF7_order_prime`, `ecF7Add_assoc`, `ecF7Add_comm`, `ecF7Smul_eleven_G`, `ecF7_keys_biject_nonIdentity`, `ecF7LexLabel`, `ecF7LexLabel_injective`, `ecF7LexLabel_range`, `ecF7UnusedLabels_card` |
| Section 2, Eq. (1) (`eq:ideal` ideal law, marginals, KAT keys) | `CircuitAndLaw.lean` | `fejerKernel`, `fejerKernel_nonneg`, `fejerKernel_grid_sum_eq_one`, `idealRecordLaw`, `idealRecordLaw_marginal_u_indep_d`, `idealRecordLaw_marginal_v_indep_d`, `idealRecordLaw_sum_eq_one`, `kat_keys_two_three_not_self_inverse` |
| Section 3, Definition 1 (`def:block` Exact stage block) | `CircuitAndLaw.lean` | `ExactStageBlock`, `exactStageBlock_id`, `exactStageBlock_comp`, `exactStageBlock_of_ecF7Point`, `exactStageBlock_act_snd_bijective` |
| Section 4.1, Definition 2 (`def:rules` Rule S / v4 & `d-hat` tie rule) | `RuleSAndCrossFit.lean` | `RuleSConfig`, `pairIncrement`, `pairIncrement_ge_neg_one`, `pairEProcess`, `crossFitContiguousPartition`, `crossFitIndepEValue`, `ruleSCertifies`, `ruleSDhat`, `ruleSCertifies_implies_dhat_eq` |
| Section 4.2, Lemma 1 (`lem:centre` Uniform double centring) | `RuleSAndCrossFit.lean` | `doubleCentring`, `doubleCentring_row_sum_zero`, `doubleCentring_col_sum_zero`, `doubleCentring_product_expectation` |
| Section 4.2, Theorem 1 (`thm:rules` Finite-sample false-certification bound) | `RuleSAndCrossFit.lean` | `ruleS_empiricalProductMLE_ge`, `crossFit_fold_expectation_le_one`, `crossFit_avg_expectation_le_one`, `ruleS_classI_falseCert_le_alpha2`, `pairEProcess_stopped_expectation_le_one`, `pairEProcess_ville_maximal_le`, `ruleS_classII_falseCert_le`, `ruleS_perKey_falseCert_le_max`, `ruleS_campaign_fwer_le`, `ruleS_v44_numeric_bounds`, `ruleS_nonvacuity_witness` |
| Section 4.4, Theorem 2 (`thm:kfg` Exchangeable Dirichlet–Multinomial `KF-G`) | `KFGAndBlocking.lean` | `kfgPartitions`, `kfgPartitionPairs_card`, `polyaDM`, `polyaDM_perm_invariant`, `polyaDM_sum_eq_one`, `kfg_empiricalProductMLE_ge`, `kfg_perm_invariant`, `kfg_component_expectation_le_one`, `kfg_expectation_le_one`, `kfg_alarm_prob_le`, `kfg_log_alarm_prob_le` |
| Section 4.4, Lemma 2 (`lem:blocking` Blocking monotonicity Lemma A3.1 & Amendment 2) | `KFGAndBlocking.lean` | `blocking_postShot_cond_le`, `blocking_preTarget_F0_cond_le`, `blocking_preserves_perKey_bound`, `blocking_preserves_campaign_bounds`, `blocking_preserves_v44_campaign_bound`, `amendment2_kfEnvelope_preserves_bounds`, `amendment2_old_and_new_preserve_bounds`, `kfg_blocking_nonvacuity_witness` |
| Section 4.4, Lemma 6 (`dup_key_block`) & Theorem 3 (`thm:randomisation`) | `RandomisationTest.lean` | `dupKeyBlock`, `dupKeyBlock_blocking`, `dupKeyBlock_injective`, `dupKeyBlock_idempotent`, `randTest_discrete_superuniform`, `randTest_conditional_validity_joint`, `randTest_conditional_validity`, `randTest_card_fixing_subset`, `randTest_sum_choose_match`, `randTest_exact_match_count` |
| Section 4.4 & 6, Corollary 1 (`cor:randreading`) & Live `v4.4.2` Verdict | `RandomisationTest.lean` | `randTest_ten_p_le_one_in_million_iff`, `live_v442_ten_of_ten_exact_pvalue`, `randTest_ten_wrong_cert_pvalue_ge`, `randTest_nonvacuity_witness` |
| Section 4.4–4.5, Theorem 4 (`thm:generalr` General prime order & swap symmetry) | `RuleSAndCrossFit.lean`, `CircuitAndLaw.lean` | `ruleS_generalPrimeOrder_perKey_le`, `ruleS_generalPrimeOrder_campaign_le`, `idealRecordLaw_swap_symmetry`, `idealRecordLaw_swap_symmetry_prime` |

## Formalization Notes

1. **Finite-sample-space formulation:** Because every measurement record lies in a finite grid (`Fin Ma × Fin Mb`) and every registered campaign runs for a finite shot horizon (`N = 8192`), expectations and probabilities in `RuleSAndCrossFit.lean`, `KFGAndBlocking.lean`, and `RandomisationTest.lean` are formulated directly over finite weighted sample spaces (`Finset.sum`) and sequential transition kernels (`SeqKernel`). This avoids extraneous measure-theoretic boilerplate while proving exact finite-sample supermartingale optional stopping, Ville's maximal inequality, discrete Gibbs product-MLE domination, and conditional randomization validity with full mathematical generality over finite outcome spaces.
2. **Rising-factorial / Pólya-urn form of Dirichlet–Multinomial (`KFGAndBlocking.lean`):** For positive Dirichlet parameters $\tilde{\alpha}_g > 0$ with $s = \sum_g \tilde{\alpha}_g$, the ratio $\frac{\Gamma(s)}{\Gamma(N+s)} \prod_g \frac{\Gamma(\tilde{c}(g) + \tilde{\alpha}_g)}{\Gamma(\tilde{\alpha}_g)}$ equals the exact rising-factorial product $\frac{\prod_g \prod_{i < \tilde{c}(g)} (\tilde{\alpha}_g + i)}{\prod_{k < N} (s + k)}$ by $\Gamma(z+1) = z\,\Gamma(z)$. `polyaDM` uses this algebraically identical closed form, enabling a direct, unconditional inductive proof of $\sum_{\tilde{x}} Q(\tilde{x}) = 1$ (`polyaDM_sum_eq_one`) and exact row-permutation invariance (`polyaDM_perm_invariant`).
3. **Unconditional Fejér grid normalization (`CircuitAndLaw.lean`):** Rather than assuming grid normalization of the Fejér kernel as a hypothesis, `fejerKernel_grid_sum_eq_one` proves $\sum_{u \in \mathrm{Fin}\,M} F_M(\phi - u/M) = 1$ unconditionally for every integer $M \ge 1$ and every real $\phi$ via complex exponential sums, yielding unconditional marginal key-invariance (`idealRecordLaw_marginal_u_indep_d`, `idealRecordLaw_marginal_v_indep_d`).
4. **Algebraic $K = 10$ verification without `native_decide` (`RandomisationTest.lean`):** To keep the axiom footprint strictly within standard Lean axioms (excluding `Lean.ofReduceBool` / `Lean.trustCompiler`), `randTest_ten_p_le_one_in_million_iff` and `live_v442_ten_of_ten_exact_pvalue` are proved algebraically from `randTest_exact_match_count` and closed forms for $N_n$, $N_{n-1}$, and $N_{n-2}$ rather than by enumerating $10! = 3{,}628{,}800$ permutations.
5. **Non-vacuity witnesses:** Every headline structure and theorem family carries an unconditional non-vacuity witness (`exactStageBlock_of_ecF7Point`, `ruleS_nonvacuity_witness`, `kfg_blocking_nonvacuity_witness`, `randTest_nonvacuity_witness`) confirming that all standing hypotheses are jointly satisfiable on non-degenerate inputs.

## Verification

Inside this directory (`formal_paper/`):

```bash
FP_DIR=".lake/packages/PaperLib"
python3 "$FP_DIR/scripts/fix_lean_lint.py" --check Papers/shor_ecdlp_f7_benchmark_2026
lake build --no-ansi -q
lake exe runLinter --no-build Papers.shor_ecdlp_f7_benchmark_2026
lake exe module-system Papers.shor_ecdlp_f7_benchmark_2026
lake exe axioms --root Papers
python3 "$FP_DIR/scripts/check_source_options.py" Papers/shor_ecdlp_f7_benchmark_2026
python3 "$FP_DIR/scripts/formalization_yaml.py" validate formalization.yaml
```
