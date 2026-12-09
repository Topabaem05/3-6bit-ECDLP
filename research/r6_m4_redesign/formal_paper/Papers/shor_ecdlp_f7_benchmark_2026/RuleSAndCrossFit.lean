module

/-
Released under Apache 2.0 license as described in the file LICENSE.

Source paper attribution (adapted work):
Adapted (AI-generated Lean 4 formalization) from: Choi Min Wook (20242140@gs.cwnu.ac.kr),
"A pre-registered, finitely certified benchmarking method for small semiclassical
Shor-ECDLP dynamic circuits (blind by design): theory, simulation study on E(F_7),
live certification on ibm_kingston, and a machine-checked Lean 4 formalization"
(Version 1.0, 2026). Licensed under CC BY 4.0.
-/

public import Mathlib.Algebra.BigOperators.Group.Finset.Basic
public import Mathlib.Data.Fin.Tuple.Basic
public import Mathlib.Data.Fintype.BigOperators
public import Mathlib.Data.Fintype.Prod
public import Mathlib.Data.Nat.Prime.Defs
public import Mathlib.Basic.Real.Basic

import Mathlib.Algebra.BigOperators.Field
import Mathlib.Algebra.Order.BigOperators.Group.Finset
import Mathlib.Algebra.Order.BigOperators.Ring.Finset
import Mathlib.Analysis.SpecialFunctions.Log.Basic
import Mathlib.Data.Fintype.Card
import Mathlib.Data.Fintype.Pi
import Mathlib.Tactic.FieldSimp
import Mathlib.Tactic.Linarith
import Mathlib.Tactic.NormNum
import Mathlib.Tactic.Positivity
import Mathlib.Tactic.Ring

/-!
# Certification Rule S, Double Centring, 4-Fold Cross-Fit, and Ville Bounds

This module formalizes Section 4 of the paper (`lem:centre`, `def:rules`, `thm:rules` (i)–(iii),
and the error-bound part of `thm:generalr`) and Sections B–C of `THEOREM_v4_4_2.md` (Theorems 1,
3, 4, and 5) over finite sample spaces with explicit finite probability sums.

## Main declarations

* `doubleCentring`, `doubleCentring_row_sum_zero`, `doubleCentring_col_sum_zero`,
  `doubleCentring_product_expectation`: Lemma 1 (uniform double centring).
* `RuleSConfig`, `pairIncrement`, `pairEProcess`, `CrossFitPartition`,
  `crossFitContiguousPartition`, `CrossFitMixture`, `crossFitFoldEValue`, `crossFitIndepEValue`,
  `ruleSPasses`, `ruleSCertifies`, `ruleSDhat`, `ruleSCertifies_implies_dhat_eq`:
  Definition 2 (Rule S and Rule S v4 with deterministic smallest-key tie-breaking).
* `ruleS_empiricalProductMLE_ge`, `crossFit_fold_expectation_le_one`,
  `crossFit_avg_expectation_le_one`, `ruleS_classI_falseCert_le_alpha2`:
  Theorem 1(i) and Theorem 3 (discrete Gibbs / product-MLE domination and 4-fold cross-fit bound).
* `SeqKernel`, `seqProb`, `pairEProcess_stopped_expectation_le_one`,
  `pairEProcess_ville_maximal_le`, `ruleS_classII_falseCert_le`:
  Theorem 1(ii) and Theorem 1 (acquisition-order supermartingale and Ville's maximal inequality).
* `ruleS_perKey_falseCert_le_max`, `ruleS_campaign_fwer_le`, `ruleS_v44_numeric_bounds`,
  `ruleS_generalPrimeOrder_perKey_le`, `ruleS_generalPrimeOrder_campaign_le`,
  `ruleS_nonvacuity_witness`:
  Theorem 1(iii), Theorem 4/5, v4.4 numeric instantiation, general prime order, and non-vacuity.
-/

namespace Papers.shor_ecdlp_f7_benchmark_2026

public section

/-! ### Finite Probability Helpers -/

/-- Exact finite-space probability of an event `A` under probability mass function `prob`. -/
noncomputable def ruleSFiniteProb {Ω : Type*} [Fintype Ω]
    (prob : Ω → ℝ) (A : Ω → Prop) : ℝ :=
  open Classical in ∑ ω : Ω, if A ω then prob ω else 0

theorem ruleSFiniteProb_nonneg {Ω : Type*} [Fintype Ω]
    {prob : Ω → ℝ} (hprob : ∀ ω, 0 ≤ prob ω) (A : Ω → Prop) :
    0 ≤ ruleSFiniteProb prob A := by
  classical
  exact Finset.sum_nonneg fun ω _ => by split_ifs <;> [exact hprob ω; exact le_rfl]

theorem ruleSFiniteProb_mono {Ω : Type*} [Fintype Ω]
    {prob : Ω → ℝ} (hprob : ∀ ω, 0 ≤ prob ω) {A B : Ω → Prop}
    (hAB : ∀ ω, A ω → B ω) :
    ruleSFiniteProb prob A ≤ ruleSFiniteProb prob B := by
  classical
  refine Finset.sum_le_sum fun ω _ => ?_
  by_cases hA : A ω
  · simp only [hA, hAB ω hA, ↓reduceIte, le_rfl]
  · simp only [hA, ↓reduceIte]; split_ifs <;> [exact hprob ω; exact le_rfl]

theorem ruleSFiniteProb_false {Ω : Type*} [Fintype Ω] (prob : Ω → ℝ) :
    ruleSFiniteProb prob (fun _ => False) = 0 := by
  classical
  simp only [ruleSFiniteProb, ↓reduceIte, Finset.sum_const_zero]

theorem ruleSFiniteProb_union_finset {Ω ι : Type*} [Fintype Ω]
    {prob : Ω → ℝ} (hprob : ∀ ω, 0 ≤ prob ω) (S : Finset ι) (A : ι → Ω → Prop) :
    ruleSFiniteProb prob (fun ω => ∃ i ∈ S, A i ω) ≤
      ∑ i ∈ S, ruleSFiniteProb prob (A i) := by
  classical
  unfold ruleSFiniteProb
  rw [Finset.sum_comm]
  refine Finset.sum_le_sum fun ω _ => ?_
  by_cases h : ∃ i ∈ S, A i ω
  · rcases h with ⟨i₀, hi₀, hAi₀⟩
    simp only [show ∃ i ∈ S, A i ω from ⟨i₀, hi₀, hAi₀⟩, ↓reduceIte]
    have hle := Finset.single_le_sum (f := fun i => if A i ω then prob ω else 0)
      (fun i _ => by split_ifs <;> [exact hprob ω; exact le_rfl]) hi₀
    simpa only [hAi₀, ↓reduceIte] using hle
  · simp only [h, ↓reduceIte]
    refine Finset.sum_nonneg fun i _ => ?_
    split_ifs
    · exact hprob ω
    · exact le_rfl

theorem ruleSFiniteProb_exists_le {Ω : Type*} [Fintype Ω] {m : ℕ}
    {prob : Ω → ℝ} (hprob : ∀ ω, 0 ≤ prob ω) (A : Fin m → Ω → Prop) :
    ruleSFiniteProb prob (fun ω => ∃ i : Fin m, A i ω) ≤
      ∑ i : Fin m, ruleSFiniteProb prob (A i) := by
  have h1 : ruleSFiniteProb prob (fun ω => ∃ i : Fin m, A i ω) ≤
      ruleSFiniteProb prob (fun ω => ∃ i ∈ (Finset.univ : Finset (Fin m)), A i ω) :=
    ruleSFiniteProb_mono hprob fun ω ⟨i, hi⟩ => ⟨i, Finset.mem_univ i, hi⟩
  exact le_trans h1 (ruleSFiniteProb_union_finset hprob Finset.univ A)

/-- Finite Markov's inequality for nonnegative e-values with expectation at most `1`. -/
theorem ruleS_finite_markov_le {Ω : Type*} [Fintype Ω]
    {prob E : Ω → ℝ} (hprob : ∀ ω, 0 ≤ prob ω) (hE_nonneg : ∀ ω, 0 ≤ E ω)
    (hE_le : ∑ ω : Ω, prob ω * E ω ≤ 1) {α : ℝ} (hα : 0 < α) :
    ruleSFiniteProb prob (fun ω => 1 / α ≤ E ω) ≤ α := by
  classical
  have hstep : (1 / α) * ruleSFiniteProb prob (fun ω => 1 / α ≤ E ω) ≤
      ∑ ω : Ω, prob ω * E ω := by
    unfold ruleSFiniteProb
    rw [Finset.mul_sum]
    refine Finset.sum_le_sum fun ω _ => ?_
    by_cases h : 1 / α ≤ E ω
    · simp only [h, ↓reduceIte]
      calc (1 / α) * prob ω = prob ω * (1 / α) := mul_comm _ _
        _ ≤ prob ω * E ω := mul_le_mul_of_nonneg_left h (hprob ω)
    · simp only [h, ↓reduceIte, mul_zero]
      exact mul_nonneg (hprob ω) (hE_nonneg ω)
  have hle1 : (1 / α) * ruleSFiniteProb prob (fun ω => 1 / α ≤ E ω) ≤ 1 :=
    le_trans hstep hE_le
  have hmul := mul_le_mul_of_nonneg_left hle1 (le_of_lt hα)
  have hcancel : α * ((1 / α) * ruleSFiniteProb prob (fun ω => 1 / α ≤ E ω)) =
      ruleSFiniteProb prob (fun ω => 1 / α ≤ E ω) := by
    field_simp [ne_of_gt hα]
  linarith

/-! ### Lemma 1 (`lem:centre`): Uniform Double Centring -/

/-- Uniform double centring of a table `f : Fin Ma → Fin Mb → ℝ`. -/
noncomputable def doubleCentring {Ma Mb : ℕ} (f : Fin Ma → Fin Mb → ℝ) (u : Fin Ma) (v : Fin Mb) :
    ℝ :=
  f u v - (∑ v' : Fin Mb, f u v') / (Mb : ℝ) - (∑ u' : Fin Ma, f u' v) / (Ma : ℝ) +
    (∑ u' : Fin Ma, ∑ v' : Fin Mb, f u' v') / ((Ma : ℝ) * (Mb : ℝ))

theorem doubleCentring_row_sum_zero {Ma Mb : ℕ} (hMa : 0 < Ma) (hMb : 0 < Mb)
    (f : Fin Ma → Fin Mb → ℝ) (u : Fin Ma) :
    ∑ v : Fin Mb, doubleCentring f u v = 0 := by
  have hMa' : (Ma : ℝ) ≠ 0 := Nat.cast_ne_zero.mpr (Nat.ne_of_gt hMa)
  have hMb' : (Mb : ℝ) ≠ 0 := Nat.cast_ne_zero.mpr (Nat.ne_of_gt hMb)
  unfold doubleCentring
  simp only [Finset.sum_add_distrib, Finset.sum_sub_distrib, Finset.sum_const,
    Finset.card_univ, Fintype.card_fin, nsmul_eq_mul, ← Finset.sum_div]
  rw [Finset.sum_comm]
  field_simp [hMa', hMb']
  ring

theorem doubleCentring_col_sum_zero {Ma Mb : ℕ} (hMa : 0 < Ma) (hMb : 0 < Mb)
    (f : Fin Ma → Fin Mb → ℝ) (v : Fin Mb) :
    ∑ u : Fin Ma, doubleCentring f u v = 0 := by
  have hMa' : (Ma : ℝ) ≠ 0 := Nat.cast_ne_zero.mpr (Nat.ne_of_gt hMa)
  have hMb' : (Mb : ℝ) ≠ 0 := Nat.cast_ne_zero.mpr (Nat.ne_of_gt hMb)
  unfold doubleCentring
  simp only [Finset.sum_add_distrib, Finset.sum_sub_distrib, Finset.sum_const,
    Finset.card_univ, Fintype.card_fin, nsmul_eq_mul, ← Finset.sum_div]
  field_simp [hMa', hMb']
  ring

/-- Lemma 1 (`lem:centre`): expectation of a double-centred function under any product law
depends only on the centered marginal deviations `(pa u - 1 / Ma)` and `(pb v - 1 / Mb)`. -/
theorem doubleCentring_product_expectation {Ma Mb : ℕ} (hMa : 0 < Ma) (hMb : 0 < Mb)
    (f : Fin Ma → Fin Mb → ℝ) (pa : Fin Ma → ℝ) (pb : Fin Mb → ℝ)
    (_hpa : ∑ u : Fin Ma, pa u = 1) (_hpb : ∑ v : Fin Mb, pb v = 1) :
    ∑ u : Fin Ma, ∑ v : Fin Mb, pa u * pb v * doubleCentring f u v =
      ∑ u : Fin Ma, ∑ v : Fin Mb,
        (pa u - 1 / (Ma : ℝ)) * (pb v - 1 / (Mb : ℝ)) * doubleCentring f u v := by
  have hrow : ∀ u : Fin Ma, ∑ v : Fin Mb, doubleCentring f u v = 0 :=
    doubleCentring_row_sum_zero hMa hMb f
  have hcol : ∀ v : Fin Mb, ∑ u : Fin Ma, doubleCentring f u v = 0 :=
    doubleCentring_col_sum_zero hMa hMb f
  have hexp : ∀ u : Fin Ma, ∀ v : Fin Mb,
      (pa u - 1 / (Ma : ℝ)) * (pb v - 1 / (Mb : ℝ)) * doubleCentring f u v =
        pa u * pb v * doubleCentring f u v
        - (pa u / (Mb : ℝ)) * doubleCentring f u v
        - (pb v / (Ma : ℝ)) * doubleCentring f u v
        + (1 / ((Ma : ℝ) * (Mb : ℝ))) * doubleCentring f u v := by
    intro u v
    ring
  simp_rw [hexp, Finset.sum_add_distrib, Finset.sum_sub_distrib]
  have h1 : ∑ u : Fin Ma, ∑ v : Fin Mb, (pa u / (Mb : ℝ)) * doubleCentring f u v = 0 := by
    refine Finset.sum_eq_zero fun u _ => ?_
    rw [← Finset.mul_sum, hrow u, mul_zero]
  have h2 : ∑ u : Fin Ma, ∑ v : Fin Mb, (pb v / (Ma : ℝ)) * doubleCentring f u v = 0 := by
    rw [Finset.sum_comm]
    refine Finset.sum_eq_zero fun v _ => ?_
    rw [← Finset.mul_sum, hcol v, mul_zero]
  have h3 : ∑ u : Fin Ma, ∑ v : Fin Mb,
      (1 / ((Ma : ℝ) * (Mb : ℝ))) * doubleCentring f u v = 0 := by
    refine Finset.sum_eq_zero fun u _ => ?_
    rw [← Finset.mul_sum, hrow u, mul_zero]
  linarith

/-! ### Definition 2 (`def:rules`): Rule S & Rule S v4 -/

/-- Frozen configuration of Rule S: `K` candidate keys (`r - 1`), `G`-point betting grid
`θ_l ∈ [0, 1)`, convex grid weights `w_l`, statistics `f_j : X → ℝ`, and positive
normalisation constants `κ_{ji} > 0` ensuring `Y_{ji} = (f_j - f_i) / κ_{ji} ≥ -1`. -/
structure RuleSConfig (X : Type*) (K G : ℕ) where
  /-- Betting fractions `θ_l ∈ [0, 1)`. -/
  theta : Fin G → ℝ
  /-- Nonnegativity of betting fractions. -/
  theta_nonneg : ∀ l : Fin G, 0 ≤ theta l
  /-- Strict upper bound `θ_l < 1` guaranteeing strictly positive betting factors. -/
  theta_lt_one : ∀ l : Fin G, theta l < 1
  /-- Convex weights on the betting grid. -/
  weight : Fin G → ℝ
  /-- Nonnegativity of grid weights. -/
  weight_nonneg : ∀ l : Fin G, 0 ≤ weight l
  /-- Grid weights sum to `1`. -/
  weight_sum : ∑ l : Fin G, weight l = 1
  /-- Pre-registered per-key score functions `f_j : X → ℝ`. -/
  score : Fin K → X → ℝ
  /-- Positive pairwise normalisation constants `κ_{ji} > 0`. -/
  scale : Fin K → Fin K → ℝ
  /-- Positivity of normalisation constants. -/
  scale_pos : ∀ j i : Fin K, 0 < scale j i
  /-- Lower bound `Y_{ji}(x) ≥ -1` for every pair `(j, i)` and cell `x`. -/
  increment_ge_neg_one : ∀ (j i : Fin K) (x : X), -1 ≤ (score j x - score i x) / scale j i

/-- Normalised pair increment `Y_{ji}(x) = (f_j(x) - f_i(x)) / κ_{ji}`. -/
noncomputable def pairIncrement {X : Type*} {K G : ℕ} (cfg : RuleSConfig X K G)
    (j i : Fin K) (x : X) : ℝ :=
  (cfg.score j x - cfg.score i x) / cfg.scale j i

theorem pairIncrement_ge_neg_one {X : Type*} {K G : ℕ} (cfg : RuleSConfig X K G)
    (j i : Fin K) (x : X) : -1 ≤ pairIncrement cfg j i x :=
  cfg.increment_ge_neg_one j i x

/-- Prefix of length `n ≤ N` of a shot sequence `xs : Fin N → X`. -/
def ruleSPrefix {X : Type*} {N : ℕ} (xs : Fin N → X) (n : ℕ) (hn : n ≤ N) : Fin n → X :=
  fun t => xs ⟨t.1, Nat.lt_of_lt_of_le t.2 hn⟩

/-- Mixture pair e-process `Λ_n^{ji} = ∑_l w_l ∏_{t < n} (1 + θ_l Y_{ji}(x_t))`. -/
noncomputable def pairEProcess {X : Type*} {K G : ℕ} (cfg : RuleSConfig X K G)
    (n : ℕ) (j i : Fin K) (xs : Fin n → X) : ℝ :=
  ∑ l : Fin G, cfg.weight l * ∏ t : Fin n, (1 + cfg.theta l * pairIncrement cfg j i (xs t))

theorem pairEProcess_zero {X : Type*} {K G : ℕ} (cfg : RuleSConfig X K G)
    (j i : Fin K) (xs : Fin 0 → X) :
    pairEProcess cfg 0 j i xs = 1 := by
  unfold pairEProcess
  simp only [Finset.univ_eq_empty, Finset.prod_empty, mul_one, cfg.weight_sum]

theorem pairEProcess_factor_pos {X : Type*} {K G : ℕ} (cfg : RuleSConfig X K G)
    (j i : Fin K) (l : Fin G) (x : X) :
    0 < 1 + cfg.theta l * pairIncrement cfg j i x := by
  have h1 : -cfg.theta l ≤ cfg.theta l * pairIncrement cfg j i x := by
    have hmul := mul_le_mul_of_nonneg_left (pairIncrement_ge_neg_one cfg j i x) (cfg.theta_nonneg l)
    linarith
  have h2 : cfg.theta l < 1 := cfg.theta_lt_one l
  linarith

theorem pairEProcess_nonneg {X : Type*} {K G : ℕ} (cfg : RuleSConfig X K G)
    (n : ℕ) (j i : Fin K) (xs : Fin n → X) :
    0 ≤ pairEProcess cfg n j i xs := by
  unfold pairEProcess
  refine Finset.sum_nonneg fun l _ => mul_nonneg (cfg.weight_nonneg l) ?_
  refine Finset.prod_nonneg fun t _ => le_of_lt (pairEProcess_factor_pos cfg j i l (xs t))

theorem pairEProcess_pos {X : Type*} {K G : ℕ} (cfg : RuleSConfig X K G)
    (n : ℕ) (j i : Fin K) (xs : Fin n → X) :
    0 < pairEProcess cfg n j i xs := by
  have hex : ∃ l : Fin G, 0 < cfg.weight l := by
    by_contra h
    push Not at h
    have hsum : ∑ l : Fin G, cfg.weight l ≤ 0 :=
      Finset.sum_nonpos fun l _ => h l
    linarith [cfg.weight_sum]
  rcases hex with ⟨l₀, hl₀⟩
  unfold pairEProcess
  refine lt_of_lt_of_le ?_ (Finset.single_le_sum
    (f := fun l => cfg.weight l * ∏ t : Fin n, (1 + cfg.theta l * pairIncrement cfg j i (xs t)))
    (fun l _ => mul_nonneg (cfg.weight_nonneg l)
      (Finset.prod_nonneg fun t _ => le_of_lt (pairEProcess_factor_pos cfg j i l (xs t))))
    (Finset.mem_univ l₀))
  refine mul_pos hl₀ ?_
  exact Finset.prod_pos fun t _ => pairEProcess_factor_pos cfg j i l₀ (xs t)

/-- Empirical marginal probability of register `u` on a subset of shot indices `S`. -/
noncomputable def empMargU {Ma Mb N : ℕ} (S : Finset (Fin N))
    (xs : Fin N → Fin Ma × Fin Mb) (u : Fin Ma) : ℝ :=
  ((S.filter (fun t => (xs t).1 = u)).card : ℝ) / (S.card : ℝ)

/-- Empirical marginal probability of register `v` on a subset of shot indices `S`. -/
noncomputable def empMargV {Ma Mb N : ℕ} (S : Finset (Fin N))
    (xs : Fin N → Fin Ma × Fin Mb) (v : Fin Mb) : ℝ :=
  ((S.filter (fun t => (xs t).2 = v)).card : ℝ) / (S.card : ℝ)

/-- Empirical product maximum likelihood `M_S = ∏_{t ∈ S} p̂_a(u_t) p̂_b(v_t)`. -/
noncomputable def empiricalProductML {Ma Mb N : ℕ} (S : Finset (Fin N))
    (xs : Fin N → Fin Ma × Fin Mb) : ℝ :=
  ∏ t ∈ S, (empMargU S xs (xs t).1 * empMargV S xs (xs t).2)

theorem empMargU_pos_of_mem {Ma Mb N : ℕ} {S : Finset (Fin N)}
    (xs : Fin N → Fin Ma × Fin Mb) {t : Fin N} (ht : t ∈ S) :
    0 < empMargU S xs (xs t).1 := by
  unfold empMargU
  have hS : 0 < S.card := Finset.card_pos.mpr ⟨t, ht⟩
  have hF : 0 < (S.filter (fun s => (xs s).1 = (xs t).1)).card :=
    Finset.card_pos.mpr ⟨t, Finset.mem_filter.mpr ⟨ht, rfl⟩⟩
  positivity

theorem empMargV_pos_of_mem {Ma Mb N : ℕ} {S : Finset (Fin N)}
    (xs : Fin N → Fin Ma × Fin Mb) {t : Fin N} (ht : t ∈ S) :
    0 < empMargV S xs (xs t).2 := by
  unfold empMargV
  have hS : 0 < S.card := Finset.card_pos.mpr ⟨t, ht⟩
  have hF : 0 < (S.filter (fun s => (xs s).2 = (xs t).2)).card :=
    Finset.card_pos.mpr ⟨t, Finset.mem_filter.mpr ⟨ht, rfl⟩⟩
  positivity

theorem empiricalProductML_pos {Ma Mb N : ℕ} (S : Finset (Fin N))
    (xs : Fin N → Fin Ma × Fin Mb) :
    0 < empiricalProductML S xs := by
  unfold empiricalProductML
  exact Finset.prod_pos fun t ht =>
    mul_pos (empMargU_pos_of_mem xs ht) (empMargV_pos_of_mem xs ht)

/-- Partition of `Fin N` into `F` nonempty pairwise-disjoint folds fixed before target data. -/
structure CrossFitPartition (N F : ℕ) where
  /-- Index set `Fold_m` of fold `m`. -/
  fold : Fin F → Finset (Fin N)
  /-- Every fold is nonempty. -/
  nonempty : ∀ m : Fin F, (fold m).Nonempty
  /-- Distinct folds are disjoint. -/
  disjoint : ∀ m₁ m₂ : Fin F, m₁ ≠ m₂ → Disjoint (fold m₁) (fold m₂)
  /-- Folds cover all `N` shot indices. -/
  cover : ∀ t : Fin N, ∃ m : Fin F, t ∈ fold m

/-- Left boundary of fold `m ∈ {0, 1, 2, 3}` in the 4-fold contiguous partition of `Fin N`. -/
def crossFitContiguousStart (N k : ℕ) : ℕ :=
  k * (N / 4) + min k (N % 4)

/-- Fold `m : Fin 4` of the 4-fold contiguous partition (`THEOREM_v4_4_2.md`, Section B.2):
the first `N mod 4` folds have `⌊N / 4⌋ + 1` rows and the rest have `⌊N / 4⌋` rows. -/
def crossFitContiguousFold (N : ℕ) (m : Fin 4) : Finset (Fin N) :=
  Finset.univ.filter fun t : Fin N =>
    crossFitContiguousStart N m.1 ≤ t.1 ∧ t.1 < crossFitContiguousStart N (m.1 + 1)

private theorem crossFitContiguousStart_zero (N : ℕ) :
    crossFitContiguousStart N 0 = 0 := by
  simp [crossFitContiguousStart]

private theorem crossFitContiguousStart_four (N : ℕ) :
    crossFitContiguousStart N 4 = N := by
  unfold crossFitContiguousStart
  have hmod : N % 4 < 4 := Nat.mod_lt N (by decide)
  rw [Nat.min_eq_right (Nat.le_of_lt hmod)]
  omega

private theorem crossFitContiguousStart_strictMono {N : ℕ} (hN : 4 ≤ N) {a b : ℕ} (hab : a < b) :
    crossFitContiguousStart N a < crossFitContiguousStart N b := by
  unfold crossFitContiguousStart
  have hq : 1 ≤ N / 4 := Nat.div_pos hN (by decide)
  have hmin : min a (N % 4) ≤ min b (N % 4) := min_le_min (Nat.le_of_lt hab) le_rfl
  have hmul : a * (N / 4) + 1 ≤ b * (N / 4) := by
    have h1 : (a + 1) * (N / 4) ≤ b * (N / 4) := Nat.mul_le_mul_right (N / 4) hab
    have h2 : a * (N / 4) + 1 ≤ (a + 1) * (N / 4) := by
      rw [Nat.add_mul, one_mul]
      exact Nat.add_le_add_left hq _
    exact le_trans h2 h1
  omega

private theorem crossFitContiguousStart_mono {N : ℕ} (hN : 4 ≤ N) {a b : ℕ} (hab : a ≤ b) :
    crossFitContiguousStart N a ≤ crossFitContiguousStart N b := by
  rcases lt_or_eq_of_le hab with h | rfl
  · exact le_of_lt (crossFitContiguousStart_strictMono hN h)
  · exact le_rfl

/-- The 4-fold contiguous split of `Fin N` (`N ≥ 4`) is a valid `CrossFitPartition N 4`. -/
def crossFitContiguousPartition (N : ℕ) (hN : 4 ≤ N) : CrossFitPartition N 4 where
  fold := crossFitContiguousFold N
  nonempty := fun m => by
    have hlt := crossFitContiguousStart_strictMono hN (Nat.lt_succ_self m.1)
    have hle : crossFitContiguousStart N (m.1 + 1) ≤ N :=
      le_trans (crossFitContiguousStart_mono hN m.2) (le_of_eq (crossFitContiguousStart_four N))
    refine ⟨⟨crossFitContiguousStart N m.1, lt_of_lt_of_le hlt hle⟩, ?_⟩
    simp only [crossFitContiguousFold, Finset.mem_filter, Finset.mem_univ, true_and]
    exact ⟨le_rfl, hlt⟩
  disjoint := fun m₁ m₂ hne => by
    rw [Finset.disjoint_left]
    intro t ht₁ ht₂
    simp only [crossFitContiguousFold, Finset.mem_filter, Finset.mem_univ, true_and] at ht₁ ht₂
    rcases lt_or_gt_of_ne (Fin.val_ne_of_ne hne) with hlt | hgt
    · have := crossFitContiguousStart_mono hN (show m₁.1 + 1 ≤ m₂.1 by omega); omega
    · have := crossFitContiguousStart_mono hN (show m₂.1 + 1 ≤ m₁.1 by omega); omega
  cover := fun t => by
    have h0 : crossFitContiguousStart N 0 ≤ t.1 := by
      rw [crossFitContiguousStart_zero]; exact Nat.zero_le _
    have h4 : t.1 < crossFitContiguousStart N 4 := by
      rw [crossFitContiguousStart_four]; exact t.2
    by_cases h1 : t.1 < crossFitContiguousStart N 1
    · exact ⟨⟨0, by decide⟩, by
        simpa only [crossFitContiguousFold, Finset.mem_filter, Finset.mem_univ, true_and]
          using ⟨h0, h1⟩⟩
    · by_cases h2 : t.1 < crossFitContiguousStart N 2
      · exact ⟨⟨1, by decide⟩, by
          simpa only [crossFitContiguousFold, Finset.mem_filter, Finset.mem_univ, true_and]
            using ⟨Nat.le_of_not_lt h1, h2⟩⟩
      · by_cases h3 : t.1 < crossFitContiguousStart N 3
        · exact ⟨⟨2, by decide⟩, by
            simpa only [crossFitContiguousFold, Finset.mem_filter, Finset.mem_univ, true_and]
              using ⟨Nat.le_of_not_lt h2, h3⟩⟩
        · exact ⟨⟨3, by decide⟩, by
            simpa only [crossFitContiguousFold, Finset.mem_filter, Finset.mem_univ, true_and]
              using ⟨Nat.le_of_not_lt h3, h4⟩⟩

/-- Out-of-fold fitted mixture densities for a cross-fit partition: for each fold `m` and
component `k`, `qHat m k` depends only on the complement `D^{(m)} = (Fold_m)ᶜ` and outputs
a valid probability distribution on `Fin Ma × Fin Mb`. -/
structure CrossFitMixture (Ma Mb N F C : ℕ) (part : CrossFitPartition N F) where
  /-- Fixed mixture weights across components `k : Fin C`. -/
  compWeight : Fin C → ℝ
  /-- Component weights are nonnegative. -/
  compWeight_nonneg : ∀ k : Fin C, 0 ≤ compWeight k
  /-- Component weights sum to `1`. -/
  compWeight_sum : ∑ k : Fin C, compWeight k = 1
  /-- Out-of-fold fitted single-shot distribution `Q̂_k^{(m)}` depending only on `D^{(m)}`. -/
  qHat : ∀ (m : Fin F) (_k : Fin C),
    ({t : Fin N // t ∉ part.fold m} → Fin Ma × Fin Mb) → Fin Ma × Fin Mb → ℝ
  /-- Fitted distributions are nonnegative. -/
  qHat_nonneg : ∀ m k xOut x, 0 ≤ qHat m k xOut x
  /-- Fitted distributions sum to `1` over all cells. -/
  qHat_sum_one : ∀ m k xOut, ∑ x : Fin Ma × Fin Mb, qHat m k xOut x = 1

/-- Fold-level independence e-value `I_m` (`THEOREM_v4_4_2.md`, Section B.2). -/
noncomputable def crossFitFoldEValue {Ma Mb N F C : ℕ} {part : CrossFitPartition N F}
    (mix : CrossFitMixture Ma Mb N F C part) (m : Fin F)
    (xs : Fin N → Fin Ma × Fin Mb) : ℝ :=
  (∑ k : Fin C, mix.compWeight k *
    ∏ t ∈ part.fold m, mix.qHat m k (fun s => xs s.1) (xs t)) /
      empiricalProductML (part.fold m) xs

/-- 4-fold cross-fit independence e-value `Ī_N = (1/4) ∑_{m=0}^3 I_m`. -/
noncomputable def crossFitIndepEValue {Ma Mb N C : ℕ} {part : CrossFitPartition N 4}
    (mix : CrossFitMixture Ma Mb N 4 C part) (xs : Fin N → Fin Ma × Fin Mb) : ℝ :=
  (1 / 4 : ℝ) * ∑ m : Fin 4, crossFitFoldEValue mix m xs

theorem crossFitFoldEValue_nonneg {Ma Mb N F C : ℕ} {part : CrossFitPartition N F}
    (mix : CrossFitMixture Ma Mb N F C part) (m : Fin F)
    (xs : Fin N → Fin Ma × Fin Mb) :
    0 ≤ crossFitFoldEValue mix m xs := by
  unfold crossFitFoldEValue
  refine div_nonneg ?_ (le_of_lt (empiricalProductML_pos (part.fold m) xs))
  refine Finset.sum_nonneg fun k _ => mul_nonneg (mix.compWeight_nonneg k) ?_
  exact Finset.prod_nonneg fun t _ => mix.qHat_nonneg m k (fun s => xs s.1) (xs t)

theorem crossFitIndepEValue_nonneg {Ma Mb N C : ℕ} {part : CrossFitPartition N 4}
    (mix : CrossFitMixture Ma Mb N 4 C part) (xs : Fin N → Fin Ma × Fin Mb) :
    0 ≤ crossFitIndepEValue mix xs := by
  unfold crossFitIndepEValue
  refine mul_nonneg (by positivity) ?_
  exact Finset.sum_nonneg fun m _ => crossFitFoldEValue_nonneg mix m xs

/-- Key `j` passes all `K - 1` pairwise tests against `i ≠ j` at threshold `1 / α₁`. -/
def ruleSPasses {X : Type*} {K G : ℕ} (cfg : RuleSConfig X K G) (N : ℕ)
    (alpha1 : ℝ) (j : Fin K) (xs : Fin N → X) : Prop :=
  ∀ i : Fin K, i ≠ j → 1 / alpha1 ≤ pairEProcess cfg N j i xs

/-- Rule S certification decision (`def:rules` (4)): key `j` passes, no other key passes,
and the independence e-value reaches `1 / α₂`. -/
def ruleSCertifies {X : Type*} {K G : ℕ} (cfg : RuleSConfig X K G) (N : ℕ)
    (alpha1 alpha2 : ℝ) (indepEVal : (Fin N → X) → ℝ)
    (j : Fin K) (xs : Fin N → X) : Prop :=
  ruleSPasses cfg N alpha1 j xs ∧
    (∀ k : Fin K, ruleSPasses cfg N alpha1 k xs → k = j) ∧
    1 / alpha2 ≤ indepEVal xs

/-- Worst-case pairwise e-process value `min_{i ≠ j} Λ_N^{ji}` for key `j` (`K ≥ 2`). -/
noncomputable def ruleSKeyMinEProcess {X : Type*} {K G : ℕ} (cfg : RuleSConfig X K G) (N : ℕ)
    (xs : Fin N → X) (hK : 2 ≤ K) (j : Fin K) : ℝ :=
  (Finset.univ.erase j).inf' (by
    have hcard : 1 ≤ (Finset.univ.erase j).card := by
      rw [Finset.card_erase_of_mem (Finset.mem_univ j), Finset.card_univ, Fintype.card_fin]
      omega
    exact Finset.card_pos.mp (Nat.lt_of_lt_of_le Nat.zero_lt_one hcard))
    (fun i => pairEProcess cfg N j i xs)

/-- Deterministic smallest-key argmax over `Fin K` (`0 < K`). -/
noncomputable def ruleSArgmaxSmallest {K : ℕ} (hK : 0 < K) (s : Fin K → ℝ) : Fin K := by
  classical
  have huniv : (Finset.univ : Finset (Fin K)).Nonempty :=
    Finset.univ_nonempty_iff.mpr (Fin.pos_iff_nonempty.mp hK)
  let M : ℝ := Finset.univ.sup' huniv s
  have hmax : (Finset.univ.filter (fun j : Fin K => s j = M)).Nonempty := by
    obtain ⟨j₀, hj₀, hEq⟩ := Finset.exists_mem_eq_sup' huniv s
    exact ⟨j₀, Finset.mem_filter.mpr ⟨hj₀, hEq.symm⟩⟩
  exact (Finset.univ.filter (fun j : Fin K => s j = M)).min' hmax

theorem ruleSArgmaxSmallest_le {K : ℕ} (hK : 0 < K) (s : Fin K → ℝ) (j : Fin K) :
    s j ≤ s (ruleSArgmaxSmallest hK s) := by
  classical
  have huniv : (Finset.univ : Finset (Fin K)).Nonempty :=
    Finset.univ_nonempty_iff.mpr (Fin.pos_iff_nonempty.mp hK)
  have hmem : ruleSArgmaxSmallest hK s ∈
      Finset.univ.filter (fun k : Fin K => s k = Finset.univ.sup' huniv s) :=
    Finset.min'_mem _ _
  have hEq : s (ruleSArgmaxSmallest hK s) = Finset.univ.sup' huniv s :=
    (Finset.mem_filter.mp hmem).2
  rw [hEq]
  exact Finset.le_sup' s (Finset.mem_univ j)

theorem ruleSArgmaxSmallest_tie_le {K : ℕ} (hK : 0 < K) (s : Fin K → ℝ) (j : Fin K)
    (hEq : s j = s (ruleSArgmaxSmallest hK s)) :
    ruleSArgmaxSmallest hK s ≤ j := by
  classical
  have huniv : (Finset.univ : Finset (Fin K)).Nonempty :=
    Finset.univ_nonempty_iff.mpr (Fin.pos_iff_nonempty.mp hK)
  have hmem : ruleSArgmaxSmallest hK s ∈
      Finset.univ.filter (fun k : Fin K => s k = Finset.univ.sup' huniv s) :=
    Finset.min'_mem _ _
  have hM : s (ruleSArgmaxSmallest hK s) = Finset.univ.sup' huniv s :=
    (Finset.mem_filter.mp hmem).2
  have hjmem : j ∈ Finset.univ.filter (fun k : Fin K => s k = Finset.univ.sup' huniv s) :=
    Finset.mem_filter.mpr ⟨Finset.mem_univ j, hEq.trans hM⟩
  exact Finset.min'_le _ j hjmem

/-- Point estimate `d̂`: smallest key maximizing `min_{i ≠ j} Λ_N^{ji}` (equivalently
`min_{i ≠ j} log Λ_N^{ji}` since `Λ_N^{ji} > 0`). -/
noncomputable def ruleSDhat {X : Type*} {K G : ℕ} (cfg : RuleSConfig X K G) (N : ℕ)
    (xs : Fin N → X) (hK : 2 ≤ K) : Fin K :=
  ruleSArgmaxSmallest (Nat.lt_of_lt_of_le (by decide) hK) (ruleSKeyMinEProcess cfg N xs hK)

/-- Whenever Rule S certifies key `j`, the deterministic point estimate `d̂` equals `j`
(`THEOREM_v4_4_2.md`, Section B.3). -/
theorem ruleSCertifies_implies_dhat_eq {X : Type*} {K G : ℕ} (cfg : RuleSConfig X K G) (N : ℕ)
    {alpha1 alpha2 : ℝ} {indepEVal : (Fin N → X) → ℝ} {j : Fin K} {xs : Fin N → X}
    (hK : 2 ≤ K) (hcert : ruleSCertifies cfg N alpha1 alpha2 indepEVal j xs) :
    ruleSDhat cfg N xs hK = j := by
  rcases hcert with ⟨hpass, huniq, _⟩
  by_contra hne
  let dhat := ruleSDhat cfg N xs hK
  have hnotpass : ¬ ruleSPasses cfg N alpha1 dhat xs := fun hp => hne (huniq dhat hp)
  unfold ruleSPasses at hnotpass
  push Not at hnotpass
  rcases hnotpass with ⟨i₀, hi₀ne, hi₀lt⟩
  have hdhat_lt : ruleSKeyMinEProcess cfg N xs hK dhat < 1 / alpha1 := by
    have hle : ruleSKeyMinEProcess cfg N xs hK dhat ≤ pairEProcess cfg N dhat i₀ xs := by
      unfold ruleSKeyMinEProcess
      exact Finset.inf'_le (fun i => pairEProcess cfg N dhat i xs)
        (Finset.mem_erase.mpr ⟨hi₀ne, Finset.mem_univ i₀⟩)
    exact lt_of_le_of_lt hle hi₀lt
  have hj_ge : 1 / alpha1 ≤ ruleSKeyMinEProcess cfg N xs hK j := by
    unfold ruleSKeyMinEProcess
    refine Finset.le_inf' _ _ fun i hi => ?_
    exact hpass i (Finset.mem_erase.mp hi).1
  have hmax : ruleSKeyMinEProcess cfg N xs hK j ≤ ruleSKeyMinEProcess cfg N xs hK dhat :=
    ruleSArgmaxSmallest_le (Nat.lt_of_lt_of_le (by decide) hK)
      (ruleSKeyMinEProcess cfg N xs hK) j
  linarith

/-! ### Theorem 1(i) & Theorem 3: Empirical Product-MLE Domination & 4-Fold Cross-Fit -/

/-- Exact i.i.d. product-law probability of a shot sequence `xs : Fin N → Fin Ma × Fin Mb`. -/
def iidProductProb {Ma Mb : ℕ} (N : ℕ) (pa : Fin Ma → ℝ) (pb : Fin Mb → ℝ)
    (xs : Fin N → Fin Ma × Fin Mb) : ℝ :=
  ∏ t : Fin N, (pa (xs t).1 * pb (xs t).2)

theorem iidProductProb_nonneg {Ma Mb : ℕ} (N : ℕ) {pa : Fin Ma → ℝ} {pb : Fin Mb → ℝ}
    (hpa : ∀ u, 0 ≤ pa u) (hpb : ∀ v, 0 ≤ pb v) (xs : Fin N → Fin Ma × Fin Mb) :
    0 ≤ iidProductProb N pa pb xs := by
  unfold iidProductProb
  exact Finset.prod_nonneg fun t _ => mul_nonneg (hpa (xs t).1) (hpb (xs t).2)

theorem iidProductProb_sum_one {Ma Mb : ℕ} (N : ℕ) {pa : Fin Ma → ℝ} {pb : Fin Mb → ℝ}
    (hpa : ∑ u : Fin Ma, pa u = 1) (hpb : ∑ v : Fin Mb, pb v = 1) :
    ∑ xs : Fin N → Fin Ma × Fin Mb, iidProductProb N pa pb xs = 1 := by
  unfold iidProductProb
  rw [← Fintype.prod_sum (fun (_ : Fin N) (x : Fin Ma × Fin Mb) => pa x.1 * pb x.2)]
  refine Finset.prod_eq_one fun _ _ => ?_
  rw [Fintype.sum_prod_type]
  simp_rw [← Finset.mul_sum, hpb, mul_one]
  exact hpa

/-- Discrete 1D Gibbs / empirical MLE domination lemma on any finite sample `S`. -/
theorem ruleS_empiricalMLE_ge {ι α : Type*} [Fintype α] [DecidableEq α]
    (S : Finset ι) (y : ι → α) {p : α → ℝ} (hp_nonneg : ∀ a, 0 ≤ p a)
    (hp_sum : ∑ a : α, p a = 1) :
    ∏ t ∈ S, p (y t) ≤
      ∏ t ∈ S, (((S.filter (fun s => y s = y t)).card : ℝ) / (S.card : ℝ)) := by
  by_cases hzero : ∃ t ∈ S, p (y t) = 0
  · rcases hzero with ⟨t₀, ht₀, hpt₀⟩
    rw [Finset.prod_eq_zero ht₀ hpt₀]
    exact Finset.prod_nonneg fun t _ => by positivity
  · push Not at hzero
    have hpos : ∀ t ∈ S, 0 < p (y t) := fun t ht =>
      lt_of_le_of_ne (hp_nonneg (y t)) (Ne.symm (hzero t ht))
    let q : α → ℝ := fun a => ((S.filter (fun s => y s = a)).card : ℝ) / (S.card : ℝ)
    have hq_pos : ∀ t ∈ S, 0 < q (y t) := fun t ht => by
      have hS : 0 < S.card := Finset.card_pos.mpr ⟨t, ht⟩
      have hF : 0 < (S.filter (fun s => y s = y t)).card :=
        Finset.card_pos.mpr ⟨t, Finset.mem_filter.mpr ⟨ht, rfl⟩⟩
      positivity
    have hratio_pos : ∀ t ∈ S, 0 < p (y t) / q (y t) := fun t ht =>
      div_pos (hpos t ht) (hq_pos t ht)
    have hsum_ratio : ∑ t ∈ S, (p (y t) / q (y t)) ≤ (S.card : ℝ) := by
      rw [← Finset.sum_fiberwise_of_maps_to (g := y) (t := Finset.univ)
        (fun t _ => Finset.mem_univ (y t))]
      calc ∑ a : α, ∑ t ∈ S.filter (fun s => y s = a), (p (y t) / q (y t))
          = ∑ a : α, ((S.filter (fun s => y s = a)).card : ℝ) * (p a / q a) :=
            Finset.sum_congr rfl fun a _ => by
              rw [Finset.sum_congr rfl fun t ht => by rw [(Finset.mem_filter.mp ht).2],
                Finset.sum_const, nsmul_eq_mul]
        _ ≤ ∑ a : α, (S.card : ℝ) * p a := Finset.sum_le_sum fun a _ => by
            by_cases hc : (S.filter (fun s => y s = a)).card = 0
            · simp only [hc, Nat.cast_zero, zero_mul]
              exact mul_nonneg (Nat.cast_nonneg _) (hp_nonneg a)
            · have hc' : ((S.filter (fun s => y s = a)).card : ℝ) ≠ 0 := Nat.cast_ne_zero.mpr hc
              have hS' : (S.card : ℝ) ≠ 0 := Nat.cast_ne_zero.mpr (Nat.ne_of_gt
                (Nat.lt_of_lt_of_le (Nat.pos_of_ne_zero hc) (Finset.card_filter_le _ _)))
              exact le_of_eq (by dsimp only [q]; field_simp [hc', hS'])
        _ = (S.card : ℝ) := by rw [← Finset.mul_sum, hp_sum, mul_one]
    have hlog_le : Real.log (∏ t ∈ S, (p (y t) / q (y t))) ≤ 0 := by
      rw [Real.log_prod (fun t ht => ne_of_gt (hratio_pos t ht))]
      calc ∑ t ∈ S, Real.log (p (y t) / q (y t))
          ≤ ∑ t ∈ S, (p (y t) / q (y t) - 1) :=
            Finset.sum_le_sum fun t ht => Real.log_le_sub_one_of_pos (hratio_pos t ht)
        _ = (∑ t ∈ S, (p (y t) / q (y t))) - (S.card : ℝ) := by
            rw [Finset.sum_sub_distrib, Finset.sum_const, nsmul_eq_mul, mul_one]
        _ ≤ 0 := by linarith
    have hprod_ratio_le : ∏ t ∈ S, (p (y t) / q (y t)) ≤ 1 := by
      have hexp := Real.exp_le_exp.mpr hlog_le
      rwa [Real.exp_log (Finset.prod_pos hratio_pos), Real.exp_zero] at hexp
    rw [Finset.prod_div_distrib] at hprod_ratio_le
    exact (div_le_one (Finset.prod_pos hq_pos)).mp hprod_ratio_le

/-- Discrete 2D Gibbs / empirical product-MLE domination lemma on any index set `S`:
the empirical marginal product likelihood dominates every fixed product law `pa ⊗ pb`. -/
theorem ruleS_empiricalProductMLE_ge {Ma Mb N : ℕ} (S : Finset (Fin N))
    (xs : Fin N → Fin Ma × Fin Mb) {pa : Fin Ma → ℝ} {pb : Fin Mb → ℝ}
    (hpa_nonneg : ∀ u, 0 ≤ pa u) (hpa_sum : ∑ u : Fin Ma, pa u = 1)
    (hpb_nonneg : ∀ v, 0 ≤ pb v) (hpb_sum : ∑ v : Fin Mb, pb v = 1) :
    ∏ t ∈ S, (pa (xs t).1 * pb (xs t).2) ≤ empiricalProductML S xs := by
  unfold empiricalProductML empMargU empMargV
  rw [Finset.prod_mul_distrib, Finset.prod_mul_distrib]
  refine mul_le_mul
    (ruleS_empiricalMLE_ge S (fun t => (xs t).1) hpa_nonneg hpa_sum)
    (ruleS_empiricalMLE_ge S (fun t => (xs t).2) hpb_nonneg hpb_sum)
    (Finset.prod_nonneg fun t _ => hpb_nonneg (xs t).2)
    (Finset.prod_nonneg fun t _ => by positivity)

/-- Empirical product-MLE domination over the full sequence `Fin n → Fin Ma × Fin Mb`. -/
theorem ruleS_empiricalProductMLE_ge_univ {Ma Mb n : ℕ}
    (xs : Fin n → Fin Ma × Fin Mb) {pa : Fin Ma → ℝ} {pb : Fin Mb → ℝ}
    (hpa_nonneg : ∀ u, 0 ≤ pa u) (hpa_sum : ∑ u : Fin Ma, pa u = 1)
    (hpb_nonneg : ∀ v, 0 ≤ pb v) (hpb_sum : ∑ v : Fin Mb, pb v = 1) :
    iidProductProb n pa pb xs ≤ empiricalProductML Finset.univ xs :=
  ruleS_empiricalProductMLE_ge Finset.univ xs hpa_nonneg hpa_sum hpb_nonneg hpb_sum

private def crossFitSplitEquiv {X : Type*} {N : ℕ} (S : Finset (Fin N)) :
    (Fin N → X) ≃ (({t : Fin N // t ∈ S} → X) × ({t : Fin N // t ∉ S} → X)) where
  toFun xs := (fun t => xs t.1, fun t => xs t.1)
  invFun p t := if ht : t ∈ S then p.1 ⟨t, ht⟩ else p.2 ⟨t, ht⟩
  left_inv xs := by
    funext t
    by_cases ht : t ∈ S <;> simp [ht]
  right_inv p := by
    rcases p with ⟨a, b⟩
    ext ⟨t, ht⟩ <;> simp [ht]

/-- Theorem 3 (fold-level): for every fold `m`, the out-of-fold cross-fit independence
e-value `I_m` satisfies `𝔼[I_m] ≤ 1` under any i.i.d. product law `pa ⊗ pb`. -/
theorem crossFit_fold_expectation_le_one {Ma Mb N F C : ℕ} {part : CrossFitPartition N F}
    (mix : CrossFitMixture Ma Mb N F C part) (m : Fin F)
    {pa : Fin Ma → ℝ} {pb : Fin Mb → ℝ}
    (hpa_nonneg : ∀ u, 0 ≤ pa u) (hpa_sum : ∑ u : Fin Ma, pa u = 1)
    (hpb_nonneg : ∀ v, 0 ≤ pb v) (hpb_sum : ∑ v : Fin Mb, pb v = 1) :
    ∑ xs : Fin N → Fin Ma × Fin Mb,
      iidProductProb N pa pb xs * crossFitFoldEValue mix m xs ≤ 1 := by
  let S : Finset (Fin N) := part.fold m
  let p : Fin Ma × Fin Mb → ℝ := fun x => pa x.1 * pb x.2
  have hp_nonneg : ∀ x, 0 ≤ p x := fun x => mul_nonneg (hpa_nonneg x.1) (hpb_nonneg x.2)
  have hp_sum : ∑ x : Fin Ma × Fin Mb, p x = 1 := by
    rw [Fintype.sum_prod_type]; simp_rw [p, ← Finset.mul_sum, hpb_sum, mul_one]; exact hpa_sum
  let num : (Fin N → Fin Ma × Fin Mb) → ℝ := fun xs =>
    ∑ k : Fin C, mix.compWeight k * ∏ t ∈ S, mix.qHat m k (fun s => xs s.1) (xs t)
  have hpointwise : ∀ xs : Fin N → Fin Ma × Fin Mb,
      iidProductProb N pa pb xs * crossFitFoldEValue mix m xs ≤
        (∏ t ∈ Sᶜ, p (xs t)) * num xs := by
    intro xs
    have hsplit : iidProductProb N pa pb xs = (∏ t ∈ S, p (xs t)) * (∏ t ∈ Sᶜ, p (xs t)) :=
      (Finset.prod_mul_prod_compl S (fun t => p (xs t))).symm
    have hnum0 : 0 ≤ num xs := Finset.sum_nonneg fun k _ => mul_nonneg (mix.compWeight_nonneg k)
      (Finset.prod_nonneg fun t _ => mix.qHat_nonneg m k (fun s => xs s.1) (xs t))
    have hdiv_le : (∏ t ∈ S, p (xs t)) / empiricalProductML S xs ≤ 1 :=
      (div_le_one (empiricalProductML_pos S xs)).mpr
        (ruleS_empiricalProductMLE_ge S xs hpa_nonneg hpa_sum hpb_nonneg hpb_sum)
    unfold crossFitFoldEValue
    rw [hsplit]
    calc ((∏ t ∈ S, p (xs t)) * (∏ t ∈ Sᶜ, p (xs t))) * (num xs / empiricalProductML S xs)
        = ((∏ t ∈ S, p (xs t)) / empiricalProductML S xs) * ((∏ t ∈ Sᶜ, p (xs t)) * num xs) := by
            ring
      _ ≤ 1 * ((∏ t ∈ Sᶜ, p (xs t)) * num xs) := mul_le_mul_of_nonneg_right hdiv_le
            (mul_nonneg (Finset.prod_nonneg fun t _ => hp_nonneg (xs t)) hnum0)
      _ = (∏ t ∈ Sᶜ, p (xs t)) * num xs := one_mul _
  refine le_trans (Finset.sum_le_sum fun xs _ => hpointwise xs) ?_
  have heq : ∑ xs : Fin N → Fin Ma × Fin Mb, (∏ t ∈ Sᶜ, p (xs t)) * num xs =
      ∑ xOut : ({t : Fin N // t ∉ S} → Fin Ma × Fin Mb),
        (∏ t : {t : Fin N // t ∉ S}, p (xOut t)) *
          ∑ xIn : ({t : Fin N // t ∈ S} → Fin Ma × Fin Mb),
            ∑ k : Fin C, mix.compWeight k *
              ∏ t : {t : Fin N // t ∈ S}, mix.qHat m k xOut (xIn t) := by
    rw [Fintype.sum_equiv (crossFitSplitEquiv S) _
      (fun ab => (∏ t : {t : Fin N // t ∉ S}, p (ab.2 t)) *
        (∑ k : Fin C, mix.compWeight k *
          ∏ t : {t : Fin N // t ∈ S}, mix.qHat m k ab.2 (ab.1 t)))]
    · rw [Fintype.sum_prod_type_right]
      exact Finset.sum_congr rfl fun xOut _ => by dsimp only; rw [← Finset.mul_sum]
    · intro xs
      congr 1
      · rw [← Finset.prod_coe_sort Sᶜ (fun t => p (xs t))]
        exact Fintype.prod_equiv (Equiv.subtypeEquivRight fun t => Finset.mem_compl) _ _
          fun _ => rfl
      · refine Finset.sum_congr rfl fun k _ => ?_
        congr 1
        rw [← Finset.prod_coe_sort S (fun t => mix.qHat m k (fun s => xs s.1) (xs t))]; rfl
  rw [heq]
  have hinner : ∀ xOut : ({t : Fin N // t ∉ S} → Fin Ma × Fin Mb),
      ∑ xIn : ({t : Fin N // t ∈ S} → Fin Ma × Fin Mb),
        ∑ k : Fin C, mix.compWeight k *
          ∏ t : {t : Fin N // t ∈ S}, mix.qHat m k xOut (xIn t) = 1 := by
    intro xOut
    rw [Finset.sum_comm]
    have hcomp : ∀ k : Fin C,
        ∑ xIn : ({t : Fin N // t ∈ S} → Fin Ma × Fin Mb),
          mix.compWeight k * ∏ t : {t : Fin N // t ∈ S}, mix.qHat m k xOut (xIn t) =
        mix.compWeight k := fun k => by
      rw [← Finset.mul_sum, ← Fintype.prod_sum
        (fun (_ : {t : Fin N // t ∈ S}) (x : Fin Ma × Fin Mb) => mix.qHat m k xOut x)]
      rw [Finset.prod_eq_one fun _ _ => mix.qHat_sum_one m k xOut, mul_one]
    simp_rw [hcomp]; exact mix.compWeight_sum
  simp_rw [hinner, mul_one]
  rw [← Fintype.prod_sum (fun (_ : {t : Fin N // t ∉ S}) (x : Fin Ma × Fin Mb) => p x)]
  exact le_of_eq (Finset.prod_eq_one fun _ _ => hp_sum)

/-- Theorem 3 (4-fold average): `𝔼[Ī_N] ≤ 1` under any i.i.d. product law `pa ⊗ pb`. -/
theorem crossFit_avg_expectation_le_one {Ma Mb N C : ℕ} {part : CrossFitPartition N 4}
    (mix : CrossFitMixture Ma Mb N 4 C part)
    {pa : Fin Ma → ℝ} {pb : Fin Mb → ℝ}
    (hpa_nonneg : ∀ u, 0 ≤ pa u) (hpa_sum : ∑ u : Fin Ma, pa u = 1)
    (hpb_nonneg : ∀ v, 0 ≤ pb v) (hpb_sum : ∑ v : Fin Mb, pb v = 1) :
    ∑ xs : Fin N → Fin Ma × Fin Mb,
      iidProductProb N pa pb xs * crossFitIndepEValue mix xs ≤ 1 := by
  have hrewrite :
      ∑ xs : Fin N → Fin Ma × Fin Mb, iidProductProb N pa pb xs * crossFitIndepEValue mix xs =
        (1 / 4 : ℝ) * ∑ m : Fin 4,
          ∑ xs : Fin N → Fin Ma × Fin Mb,
            iidProductProb N pa pb xs * crossFitFoldEValue mix m xs := by
    unfold crossFitIndepEValue
    simp_rw [← mul_assoc, mul_comm (iidProductProb N pa pb _) (1 / 4 : ℝ), mul_assoc,
      ← Finset.mul_sum]
    congr 1
    simp_rw [Finset.mul_sum]
    exact Finset.sum_comm
  rw [hrewrite]
  have hsum4 : ∑ m : Fin 4, ∑ xs : Fin N → Fin Ma × Fin Mb,
      iidProductProb N pa pb xs * crossFitFoldEValue mix m xs ≤ 4 := by
    calc ∑ m : Fin 4, ∑ xs : Fin N → Fin Ma × Fin Mb,
            iidProductProb N pa pb xs * crossFitFoldEValue mix m xs
        ≤ ∑ _m : Fin 4, (1 : ℝ) :=
          Finset.sum_le_sum fun m _ =>
            crossFit_fold_expectation_le_one mix m hpa_nonneg hpa_sum hpb_nonneg hpb_sum
      _ = 4 := by norm_num
  linarith

/-- Theorem 3 (tail bound): `ℙ(Ī_N ≥ 1 / α₂) ≤ α₂` for `α₂ > 0`. -/
theorem ruleS_classI_indepTail_le_alpha2 {Ma Mb N C : ℕ} {part : CrossFitPartition N 4}
    (mix : CrossFitMixture Ma Mb N 4 C part)
    {pa : Fin Ma → ℝ} {pb : Fin Mb → ℝ}
    (hpa_nonneg : ∀ u, 0 ≤ pa u) (hpa_sum : ∑ u : Fin Ma, pa u = 1)
    (hpb_nonneg : ∀ v, 0 ≤ pb v) (hpb_sum : ∑ v : Fin Mb, pb v = 1)
    {alpha2 : ℝ} (halpha2 : 0 < alpha2) :
    ruleSFiniteProb (iidProductProb N pa pb)
      (fun xs => 1 / alpha2 ≤ crossFitIndepEValue mix xs) ≤ alpha2 :=
  ruleS_finite_markov_le
    (iidProductProb_nonneg N hpa_nonneg hpb_nonneg)
    (crossFitIndepEValue_nonneg mix)
    (crossFit_avg_expectation_le_one mix hpa_nonneg hpa_sum hpb_nonneg hpb_sum)
    halpha2

/-- Theorem 1(i): under any fixed-`N` i.i.d. product law `pa ⊗ pb`, Rule S with the 4-fold
cross-fit independence e-value certifies any key with probability at most `α₂`. -/
theorem ruleS_classI_falseCert_le_alpha2 {Ma Mb K G N C : ℕ}
    (cfg : RuleSConfig (Fin Ma × Fin Mb) K G)
    {part : CrossFitPartition N 4} (mix : CrossFitMixture Ma Mb N 4 C part)
    {pa : Fin Ma → ℝ} {pb : Fin Mb → ℝ}
    (hpa_nonneg : ∀ u, 0 ≤ pa u) (hpa_sum : ∑ u : Fin Ma, pa u = 1)
    (hpb_nonneg : ∀ v, 0 ≤ pb v) (hpb_sum : ∑ v : Fin Mb, pb v = 1)
    {alpha1 alpha2 : ℝ} (halpha2 : 0 < alpha2) :
    ruleSFiniteProb (iidProductProb N pa pb)
      (fun xs => ∃ j : Fin K,
        ruleSCertifies cfg N alpha1 alpha2 (crossFitIndepEValue mix) j xs) ≤ alpha2 := by
  refine le_trans (ruleSFiniteProb_mono (iidProductProb_nonneg N hpa_nonneg hpb_nonneg) ?_)
    (ruleS_classI_indepTail_le_alpha2 mix hpa_nonneg hpa_sum hpb_nonneg hpb_sum halpha2)
  intro xs ⟨_, _, _, hindep⟩
  exact hindep

/-! ### Theorem 1(ii) & Theorem 1: Sequential Supermartingale & Ville's Maximal Inequality -/

/-- Adaptive acquisition-order transition kernel on a finite cell space `X`:
given history `h : Fin t → X`, `step t h` is a probability distribution for shot `x_t`. -/
structure SeqKernel (X : Type*) [Fintype X] where
  /-- One-step conditional distribution `ℙ(x_t = x | x_0, ..., x_{t-1})`. -/
  step : ∀ t : ℕ, (Fin t → X) → X → ℝ
  /-- Transition probabilities are nonnegative. -/
  step_nonneg : ∀ t h x, 0 ≤ step t h x
  /-- Transition probabilities sum to `1`. -/
  step_sum_one : ∀ t h, ∑ x : X, step t h x = 1

/-- Exact probability of a length-`T` sequence under an adaptive sequential kernel. -/
def seqProb {X : Type*} [Fintype X] (T : ℕ) (K : SeqKernel X) (xs : Fin T → X) : ℝ :=
  ∏ t : Fin T, K.step t.1 (ruleSPrefix xs t.1 (Nat.le_of_lt t.2)) (xs t)

theorem seqProb_nonneg {X : Type*} [Fintype X] (T : ℕ) (K : SeqKernel X) (xs : Fin T → X) :
    0 ≤ seqProb T K xs := by
  unfold seqProb
  exact Finset.prod_nonneg fun t _ => K.step_nonneg t.1 _ (xs t)

private def seqSnocEquiv (T : ℕ) (X : Type*) : (Fin (T + 1) → X) ≃ (Fin T → X) × X where
  toFun xs := (ruleSPrefix xs T (Nat.le_succ T), xs (Fin.last T))
  invFun p := Fin.snoc p.1 p.2
  left_inv xs := by
    funext t
    refine Fin.lastCases ?_ ?_ t
    · simp [Fin.snoc_last]
    · intro i
      simp only [Fin.snoc_castSucc, ruleSPrefix]
      rfl
  right_inv p := by
    rcases p with ⟨h, x⟩
    ext i
    · change (Fin.snoc h x : Fin (T + 1) → X) (Fin.castSucc i) = h i
      rw [Fin.snoc_castSucc]
    · simp [Fin.snoc_last]

private theorem ruleSPrefix_snoc_le {X : Type*} {T n : ℕ} (hn : n ≤ T)
    (h : Fin T → X) (x : X) :
    ruleSPrefix (Fin.snoc h x) n (le_trans hn (Nat.le_succ T)) = ruleSPrefix h n hn := by
  funext t
  have hlt : t.1 < T := Nat.lt_of_lt_of_le t.2 hn
  have hcast : (⟨t.1, Nat.lt_of_lt_of_le t.2 (le_trans hn (Nat.le_succ T))⟩ : Fin (T + 1)) =
      Fin.castSucc ⟨t.1, hlt⟩ := rfl
  unfold ruleSPrefix
  rw [hcast, Fin.snoc_castSucc]

private theorem ruleSPrefix_snoc_self {X : Type*} {T : ℕ} (h : Fin T → X) (x : X) :
    ruleSPrefix (Fin.snoc h x) T (Nat.le_succ T) = h := by
  funext t
  have hcast : (⟨t.1, Nat.lt_of_lt_of_le t.2 (Nat.le_succ T)⟩ : Fin (T + 1)) =
      Fin.castSucc t := rfl
  unfold ruleSPrefix
  rw [hcast, Fin.snoc_castSucc]

private theorem seqProb_succ_snoc {X : Type*} [Fintype X] (T : ℕ) (K : SeqKernel X)
    (h : Fin T → X) (x : X) :
    seqProb (T + 1) K (Fin.snoc h x) = seqProb T K h * K.step T h x := by
  unfold seqProb
  rw [Fin.prod_univ_castSucc]
  congr 1
  · refine Finset.prod_congr rfl fun t _ => ?_
    have hpre : ruleSPrefix (Fin.snoc h x) t.1 (Nat.le_of_lt (Fin.castSucc t).2) =
        ruleSPrefix h t.1 (Nat.le_of_lt t.2) :=
      ruleSPrefix_snoc_le (Nat.le_of_lt t.2) h x
    simp only [Fin.val_castSucc, Fin.snoc_castSucc, hpre]
  · simp only [Fin.val_last, Fin.snoc_last, ruleSPrefix_snoc_self]

theorem seqProb_sum_one {X : Type*} [Fintype X] (T : ℕ) (K : SeqKernel X) :
    ∑ xs : Fin T → X, seqProb T K xs = 1 := by
  induction T with
  | zero =>
    unfold seqProb
    simp only [Finset.univ_eq_empty, Finset.prod_empty, Finset.sum_const,
      Finset.card_univ, Fintype.card_unique, one_smul]
  | succ T ih =>
    rw [Fintype.sum_equiv (seqSnocEquiv T X) _ (fun p => seqProb T K p.1 * K.step T p.1 p.2)]
    · rw [Fintype.sum_prod_type]
      simp_rw [← Finset.mul_sum, K.step_sum_one, mul_one]
      exact ih
    · intro xs
      have hxs : Fin.snoc (ruleSPrefix xs T (Nat.le_succ T)) (xs (Fin.last T)) = xs :=
        (seqSnocEquiv T X).left_inv xs
      conv_lhs => rw [← hxs]
      exact seqProb_succ_snoc T K _ _

/-- Conditional weak `f`-maximiser hypothesis implies nonpositive conditional expected
pair increment `𝔼[Y_{jd}(x_t) | F_{t-1}] ≤ 0`. -/
theorem ruleS_weakMaximiser_implies_increment_nonpos {X : Type*} [Fintype X] {K G : ℕ}
    (cfg : RuleSConfig X K G) (ker : SeqKernel X) (j d : Fin K)
    (hmax : ∀ (t : ℕ) (h : Fin t → X),
      0 ≤ ∑ x : X, ker.step t h x * (cfg.score d x - cfg.score j x)) :
    ∀ (t : ℕ) (h : Fin t → X), ∑ x : X, ker.step t h x * pairIncrement cfg j d x ≤ 0 := by
  intro t h
  have hrewrite : ∑ x : X, ker.step t h x * pairIncrement cfg j d x =
      -(∑ x : X, ker.step t h x * (cfg.score d x - cfg.score j x)) / cfg.scale j d := by
    unfold pairIncrement
    rw [← Finset.sum_neg_distrib, Finset.sum_div]
    refine Finset.sum_congr rfl fun x _ => ?_
    ring
  rw [hrewrite]
  exact div_nonpos_of_nonpos_of_nonneg (neg_nonpos.mpr (hmax t h)) (le_of_lt (cfg.scale_pos j d))

/-- One-step supermartingale inequality for the mixture pair e-process `Λ_n^{jd}`. -/
theorem pairEProcess_oneStep_supermartingale {X : Type*} [Fintype X] {K G : ℕ}
    (cfg : RuleSConfig X K G) (ker : SeqKernel X) (j d : Fin K)
    (hnull : ∀ (t : ℕ) (h : Fin t → X), ∑ x : X, ker.step t h x * pairIncrement cfg j d x ≤ 0)
    (T : ℕ) (h : Fin T → X) :
    ∑ x : X, ker.step T h x * pairEProcess cfg (T + 1) j d (Fin.snoc h x) ≤
      pairEProcess cfg T j d h := by
  have hexpand : ∀ x : X,
      ker.step T h x * pairEProcess cfg (T + 1) j d (Fin.snoc h x) =
        ∑ l : Fin G,
          (cfg.weight l * ∏ t : Fin T, (1 + cfg.theta l * pairIncrement cfg j d (h t))) *
            (ker.step T h x * (1 + cfg.theta l * pairIncrement cfg j d x)) := by
    intro x
    unfold pairEProcess
    rw [Finset.mul_sum]
    refine Finset.sum_congr rfl fun l _ => ?_
    rw [Fin.prod_univ_castSucc]
    simp only [Fin.snoc_castSucc, Fin.snoc_last]
    ring
  simp_rw [hexpand]
  rw [Finset.sum_comm]
  unfold pairEProcess
  refine Finset.sum_le_sum fun l _ => ?_
  rw [← Finset.mul_sum]
  have hprefix_nonneg :
      0 ≤ cfg.weight l * ∏ t : Fin T, (1 + cfg.theta l * pairIncrement cfg j d (h t)) :=
    mul_nonneg (cfg.weight_nonneg l)
      (Finset.prod_nonneg fun t _ => le_of_lt (pairEProcess_factor_pos cfg j d l (h t)))
  have hstep_le :
      ∑ x : X, ker.step T h x * (1 + cfg.theta l * pairIncrement cfg j d x) ≤ 1 := by
    have hsplit :
        ∑ x : X, ker.step T h x * (1 + cfg.theta l * pairIncrement cfg j d x) =
          (∑ x : X, ker.step T h x) +
            cfg.theta l * (∑ x : X, ker.step T h x * pairIncrement cfg j d x) := by
      rw [Finset.mul_sum, ← Finset.sum_add_distrib]
      refine Finset.sum_congr rfl fun x _ => ?_
      ring
    rw [hsplit, ker.step_sum_one T h]
    have hterm : cfg.theta l * (∑ x : X, ker.step T h x * pairIncrement cfg j d x) ≤ 0 :=
      mul_nonpos_of_nonneg_of_nonpos (cfg.theta_nonneg l) (hnull T h)
    linarith
  calc (cfg.weight l * ∏ t : Fin T, (1 + cfg.theta l * pairIncrement cfg j d (h t))) *
          (∑ x : X, ker.step T h x * (1 + cfg.theta l * pairIncrement cfg j d x))
      ≤ (cfg.weight l * ∏ t : Fin T, (1 + cfg.theta l * pairIncrement cfg j d (h t))) * 1 :=
        mul_le_mul_of_nonneg_left hstep_le hprefix_nonneg
    _ = cfg.weight l * ∏ t : Fin T, (1 + cfg.theta l * pairIncrement cfg j d (h t)) := mul_one _

/-- Indicator of whether an adapted stopping rule `hit` has triggered at or before time `T`. -/
def ruleSHasStopped {X : Type*} (hit : ∀ t : ℕ, (Fin t → X) → Bool) :
    ∀ T : ℕ, (Fin T → X) → Bool
  | 0, xs => hit 0 xs
  | T + 1, xs => ruleSHasStopped hit T (ruleSPrefix xs T (Nat.le_succ T)) || hit (T + 1) xs

/-- Process `M` stopped at the first hitting time of `hit`, capped at horizon `T`. -/
def ruleSStoppedValue {X : Type*} (M : ∀ n : ℕ, (Fin n → X) → ℝ)
    (hit : ∀ t : ℕ, (Fin t → X) → Bool) : ∀ T : ℕ, (Fin T → X) → ℝ
  | 0, xs => M 0 xs
  | T + 1, xs =>
    if ruleSHasStopped hit T (ruleSPrefix xs T (Nat.le_succ T)) then
      ruleSStoppedValue M hit T (ruleSPrefix xs T (Nat.le_succ T))
    else
      M (T + 1) xs

/-- First-passage time `τ ∧ T ∈ {0, ..., T}` of an adapted stopping rule `hit`. -/
def ruleSFirstPassageTime {X : Type*} (hit : ∀ t : ℕ, (Fin t → X) → Bool) :
    ∀ T : ℕ, (Fin T → X) → Fin (T + 1)
  | 0, _ => ⟨0, Nat.zero_lt_one⟩
  | T + 1, xs =>
    if ruleSHasStopped hit T (ruleSPrefix xs T (Nat.le_succ T)) then
      Fin.castSucc (ruleSFirstPassageTime hit T (ruleSPrefix xs T (Nat.le_succ T)))
    else
      Fin.last (T + 1)

private theorem ruleSPrefix_prefix {X : Type*} {N m n : ℕ}
    (hmn : m ≤ n) (hnN : n ≤ N) (xs : Fin N → X) :
    ruleSPrefix (ruleSPrefix xs n hnN) m hmn = ruleSPrefix xs m (le_trans hmn hnN) := by
  funext t
  rfl

/-- `ruleSStoppedValue` evaluates `M` at the exact bounded first-passage time `τ ∧ T`. -/
theorem ruleSStoppedValue_eq_at_firstPassageTime {X : Type*}
    (M : ∀ n : ℕ, (Fin n → X) → ℝ) (hit : ∀ t : ℕ, (Fin t → X) → Bool) :
    ∀ (T : ℕ) (xs : Fin T → X),
      ruleSStoppedValue M hit T xs =
        M (ruleSFirstPassageTime hit T xs).1
          (ruleSPrefix xs (ruleSFirstPassageTime hit T xs).1
            (Nat.le_of_lt_succ (ruleSFirstPassageTime hit T xs).2))
  | 0, xs => by
    simp only [ruleSStoppedValue, ruleSFirstPassageTime]
    have hpre : ruleSPrefix xs 0 (Nat.le_refl 0) = xs := by funext t; exact Fin.elim0 t
    rw [hpre]
  | T + 1, xs => by
    by_cases hs : ruleSHasStopped hit T (ruleSPrefix xs T (Nat.le_succ T)) = true
    · have hval : ruleSStoppedValue M hit (T + 1) xs =
          ruleSStoppedValue M hit T (ruleSPrefix xs T (Nat.le_succ T)) := by
        rw [ruleSStoppedValue]; simp only [hs, ↓reduceIte]
      have htau : ruleSFirstPassageTime hit (T + 1) xs =
          Fin.castSucc (ruleSFirstPassageTime hit T (ruleSPrefix xs T (Nat.le_succ T))) := by
        rw [ruleSFirstPassageTime]; simp only [hs, ↓reduceIte]
      rw [hval, htau,
        ruleSStoppedValue_eq_at_firstPassageTime M hit T (ruleSPrefix xs T (Nat.le_succ T))]
      simp only [Fin.val_castSucc]
      rw [ruleSPrefix_prefix]
    · have hs_f : ruleSHasStopped hit T (ruleSPrefix xs T (Nat.le_succ T)) = false :=
        Bool.eq_false_iff.mpr hs
      have hval : ruleSStoppedValue M hit (T + 1) xs = M (T + 1) xs := by
        rw [ruleSStoppedValue]; simp only [hs_f, Bool.false_eq_true, ↓reduceIte]
      have htau : ruleSFirstPassageTime hit (T + 1) xs = Fin.last (T + 1) := by
        rw [ruleSFirstPassageTime]; simp only [hs_f, Bool.false_eq_true, ↓reduceIte]
      rw [hval, htau]
      simp only [Fin.val_last]
      have hpre : ruleSPrefix xs (T + 1) (Nat.le_refl (T + 1)) = xs := by funext t; rfl
      rw [hpre]

private theorem ruleSStoppedValue_of_not_stopped {X : Type*}
    (M : ∀ n : ℕ, (Fin n → X) → ℝ) (hit : ∀ t : ℕ, (Fin t → X) → Bool) :
    ∀ (T : ℕ) (xs : Fin T → X),
      ruleSHasStopped hit T xs = false → ruleSStoppedValue M hit T xs = M T xs
  | 0, _, _ => rfl
  | T + 1, xs, hfalse => by
    have hprev : ruleSHasStopped hit T (ruleSPrefix xs T (Nat.le_succ T)) = false := by
      unfold ruleSHasStopped at hfalse
      exact (Bool.or_eq_false_iff.mp hfalse).1
    unfold ruleSStoppedValue
    simp only [hprev, Bool.false_eq_true, ↓reduceIte]

private theorem ruleSStoppedValue_nonneg {X : Type*}
    {M : ∀ n : ℕ, (Fin n → X) → ℝ} (hM : ∀ n xs, 0 ≤ M n xs)
    (hit : ∀ t : ℕ, (Fin t → X) → Bool) :
    ∀ (T : ℕ) (xs : Fin T → X), 0 ≤ ruleSStoppedValue M hit T xs
  | 0, xs => hM 0 xs
  | T + 1, xs => by
    unfold ruleSStoppedValue
    split_ifs
    · exact ruleSStoppedValue_nonneg hM hit T _
    · exact hM (T + 1) xs

private theorem ruleSHasStopped_of_exists_hit {X : Type*}
    (hit : ∀ t : ℕ, (Fin t → X) → Bool) :
    ∀ (T : ℕ) (xs : Fin T → X) (n : ℕ) (hn : n ≤ T),
      hit n (ruleSPrefix xs n hn) = true → ruleSHasStopped hit T xs = true
  | 0, xs, n, hn, hhit => by
    have hn0 : n = 0 := Nat.le_zero.mp hn
    subst hn0
    have hpre : ruleSPrefix xs 0 (Nat.le_refl 0) = xs := by funext t; exact Fin.elim0 t
    rw [hpre] at hhit
    exact hhit
  | T + 1, xs, n, hn, hhit => by
    unfold ruleSHasStopped
    rcases Nat.lt_or_eq_of_le hn with hlt | heq
    · have hnT : n ≤ T := Nat.le_of_lt_succ hlt
      have hhit' : hit n (ruleSPrefix (ruleSPrefix xs T (Nat.le_succ T)) n hnT) = true := by
        rwa [ruleSPrefix_prefix]
      rw [ruleSHasStopped_of_exists_hit hit T (ruleSPrefix xs T (Nat.le_succ T)) n hnT hhit']
      simp
    · subst heq
      have hpre : ruleSPrefix xs (T + 1) (Nat.le_refl (T + 1)) = xs := by funext t; rfl
      rw [hpre] at hhit
      rw [hhit]
      simp

private theorem ruleSStoppedValue_ge_of_stopped {X : Type*}
    (M : ∀ n : ℕ, (Fin n → X) → ℝ) (hit : ∀ t : ℕ, (Fin t → X) → Bool) (c : ℝ)
    (hhit_ge : ∀ t h, hit t h = true → c ≤ M t h) :
    ∀ (T : ℕ) (xs : Fin T → X),
      ruleSHasStopped hit T xs = true → c ≤ ruleSStoppedValue M hit T xs
  | 0, xs, hs => hhit_ge 0 xs hs
  | T + 1, xs, hs => by
    unfold ruleSStoppedValue
    by_cases hprev : ruleSHasStopped hit T (ruleSPrefix xs T (Nat.le_succ T)) = true
    · simp only [hprev, ↓reduceIte]
      exact ruleSStoppedValue_ge_of_stopped M hit c hhit_ge T _ hprev
    · have hprev_f : ruleSHasStopped hit T (ruleSPrefix xs T (Nat.le_succ T)) = false :=
        Bool.eq_false_iff.mpr hprev
      have hhit_last : hit (T + 1) xs = true := by
        unfold ruleSHasStopped at hs
        simp only [hprev_f, Bool.false_or] at hs
        exact hs
      simp only [hprev_f, Bool.false_eq_true, ↓reduceIte]
      exact hhit_ge (T + 1) xs hhit_last

/-- Optional stopping theorem for the pair e-process `Λ_n^{jd}`: for any adapted stopping
rule `hit` capped at `T`, `𝔼[Λ_{τ ∧ T}^{jd}] ≤ 1`. -/
theorem pairEProcess_stopped_expectation_le_one {X : Type*} [Fintype X] {K G : ℕ}
    (cfg : RuleSConfig X K G) (ker : SeqKernel X) (j d : Fin K)
    (hnull : ∀ (t : ℕ) (h : Fin t → X), ∑ x : X, ker.step t h x * pairIncrement cfg j d x ≤ 0)
    (hit : ∀ t : ℕ, (Fin t → X) → Bool) (T : ℕ) :
    ∑ xs : Fin T → X,
      seqProb T ker xs * ruleSStoppedValue (fun n => pairEProcess cfg n j d) hit T xs ≤ 1 := by
  induction T with
  | zero =>
    have hterm : ∀ xs : Fin 0 → X,
        seqProb 0 ker xs * ruleSStoppedValue (fun n => pairEProcess cfg n j d) hit 0 xs = 1 :=
      fun xs => by
        unfold seqProb ruleSStoppedValue
        rw [pairEProcess_zero]; simp only [Finset.univ_eq_empty, Finset.prod_empty, mul_one]
    simp_rw [hterm]
    simp only [Finset.sum_const, Finset.card_univ, Fintype.card_unique, one_smul, le_rfl]
  | succ T ih =>
    rw [Fintype.sum_equiv (seqSnocEquiv T X) _
      (fun p => seqProb T ker p.1 * (ker.step T p.1 p.2 *
        ruleSStoppedValue (fun n => pairEProcess cfg n j d) hit (T + 1) (Fin.snoc p.1 p.2)))]
    · rw [Fintype.sum_prod_type]; simp_rw [← Finset.mul_sum]
      refine le_trans (Finset.sum_le_sum fun h _ =>
        mul_le_mul_of_nonneg_left ?_ (seqProb_nonneg T ker h)) ih
      by_cases hstop : ruleSHasStopped hit T h = true
      · have hconst : ∀ x : X,
            ruleSStoppedValue (fun n => pairEProcess cfg n j d) hit (T + 1) (Fin.snoc h x) =
              ruleSStoppedValue (fun n => pairEProcess cfg n j d) hit T h := fun x => by
          rw [ruleSStoppedValue]; simp only [ruleSPrefix_snoc_self, hstop, ↓reduceIte]
        simp_rw [hconst, ← Finset.sum_mul, ker.step_sum_one T h, one_mul, le_rfl]
      · have hstop_f : ruleSHasStopped hit T h = false := Bool.eq_false_iff.mpr hstop
        have hstep_val : ∀ x : X,
            ruleSStoppedValue (fun n => pairEProcess cfg n j d) hit (T + 1) (Fin.snoc h x) =
              pairEProcess cfg (T + 1) j d (Fin.snoc h x) := fun x => by
          rw [ruleSStoppedValue]
          simp only [ruleSPrefix_snoc_self, hstop_f, Bool.false_eq_true, ↓reduceIte]
        simp_rw [hstep_val]
        rw [ruleSStoppedValue_of_not_stopped (fun n => pairEProcess cfg n j d) hit T h hstop_f]
        exact pairEProcess_oneStep_supermartingale cfg ker j d hnull T h
    · intro xs
      have hxs : Fin.snoc (ruleSPrefix xs T (Nat.le_succ T)) (xs (Fin.last T)) = xs :=
        (seqSnocEquiv T X).left_inv xs
      conv_lhs => rw [← hxs]
      rw [seqProb_succ_snoc, mul_assoc]; rfl

/-- Theorem 1 (Ville's maximal inequality): under the conditional null
`𝔼[Y_{jd}(x_t) | F_{t-1}] ≤ 0`, `ℙ(∃ n ≤ T, Λ_n^{jd} ≥ 1 / α₁) ≤ α₁` for every `α₁ > 0`. -/
theorem pairEProcess_ville_maximal_le {X : Type*} [Fintype X] {K G : ℕ}
    (cfg : RuleSConfig X K G) (ker : SeqKernel X) (j d : Fin K)
    (hnull : ∀ (t : ℕ) (h : Fin t → X), ∑ x : X, ker.step t h x * pairIncrement cfg j d x ≤ 0)
    (T : ℕ) {alpha1 : ℝ} (halpha1 : 0 < alpha1) :
    ruleSFiniteProb (seqProb T ker)
      (fun xs => ∃ (n : ℕ) (hn : n ≤ T),
        1 / alpha1 ≤ pairEProcess cfg n j d (ruleSPrefix xs n hn)) ≤ alpha1 := by
  classical
  let hit : ∀ t : ℕ, (Fin t → X) → Bool :=
    fun t h => decide (1 / alpha1 ≤ pairEProcess cfg t j d h)
  refine le_trans (ruleSFiniteProb_mono (seqProb_nonneg T ker) fun xs ⟨n, hn, hge⟩ =>
      ruleSStoppedValue_ge_of_stopped (fun n => pairEProcess cfg n j d) hit (1 / alpha1)
        (fun _ _ ht => of_decide_eq_true ht) T xs
        (ruleSHasStopped_of_exists_hit hit T xs n hn (decide_eq_true hge)))
    (ruleS_finite_markov_le (seqProb_nonneg T ker)
      (ruleSStoppedValue_nonneg (fun n xs => pairEProcess_nonneg cfg n j d xs) hit T)
      (pairEProcess_stopped_expectation_le_one cfg ker j d hnull hit T) halpha1)

/-- Fixed-horizon specialization of Ville's inequality at `n = N`. -/
theorem pairEProcess_fixedN_le {X : Type*} [Fintype X] {K G : ℕ}
    (cfg : RuleSConfig X K G) (ker : SeqKernel X) (j d : Fin K)
    (hnull : ∀ (t : ℕ) (h : Fin t → X), ∑ x : X, ker.step t h x * pairIncrement cfg j d x ≤ 0)
    (N : ℕ) {alpha1 : ℝ} (halpha1 : 0 < alpha1) :
    ruleSFiniteProb (seqProb N ker)
      (fun xs => 1 / alpha1 ≤ pairEProcess cfg N j d xs) ≤ alpha1 := by
  refine le_trans (ruleSFiniteProb_mono (seqProb_nonneg N ker) ?_)
    (pairEProcess_ville_maximal_le cfg ker j d hnull N halpha1)
  intro xs hge
  refine ⟨N, le_rfl, ?_⟩
  have hpre : ruleSPrefix xs N le_rfl = xs := by funext t; rfl
  rwa [hpre]

/-- Anytime union bound over all `K - 1` wrong keys `j ≠ d`. -/
theorem ruleS_classII_anytime_falseCert_le {X : Type*} [Fintype X] {K G : ℕ}
    (cfg : RuleSConfig X K G) (ker : SeqKernel X) (d : Fin K)
    (hmax : ∀ j : Fin K, j ≠ d → ∀ (t : ℕ) (h : Fin t → X),
      0 ≤ ∑ x : X, ker.step t h x * (cfg.score d x - cfg.score j x))
    (T : ℕ) {alpha1 : ℝ} (halpha1 : 0 < alpha1) :
    ruleSFiniteProb (seqProb T ker)
      (fun xs => ∃ j : Fin K, j ≠ d ∧
        ∃ (n : ℕ) (hn : n ≤ T),
          1 / alpha1 ≤ pairEProcess cfg n j d (ruleSPrefix xs n hn)) ≤
      ((K - 1 : ℕ) : ℝ) * alpha1 := by
  refine le_trans (ruleSFiniteProb_mono (seqProb_nonneg T ker)
    (B := fun xs => ∃ j ∈ Finset.univ.erase d, ∃ (n : ℕ) (hn : n ≤ T),
      1 / alpha1 ≤ pairEProcess cfg n j d (ruleSPrefix xs n hn))
    fun xs ⟨j, hne, h⟩ => ⟨j, Finset.mem_erase.mpr ⟨hne, Finset.mem_univ j⟩, h⟩) ?_
  refine le_trans (ruleSFiniteProb_union_finset (seqProb_nonneg T ker) (Finset.univ.erase d) _) ?_
  calc ∑ j ∈ Finset.univ.erase d,
          ruleSFiniteProb (seqProb T ker) (fun xs => ∃ (n : ℕ) (hn : n ≤ T),
            1 / alpha1 ≤ pairEProcess cfg n j d (ruleSPrefix xs n hn))
      ≤ ∑ _j ∈ Finset.univ.erase d, alpha1 := Finset.sum_le_sum fun j hj =>
        pairEProcess_ville_maximal_le cfg ker j d
          (ruleS_weakMaximiser_implies_increment_nonpos cfg ker j d
            (hmax j (Finset.mem_erase.mp hj).1)) T halpha1
    _ = ((K - 1 : ℕ) : ℝ) * alpha1 := by
        rw [Finset.sum_const, Finset.card_erase_of_mem (Finset.mem_univ d),
          Finset.card_univ, Fintype.card_fin, nsmul_eq_mul]

/-- Theorem 1(ii): under conditional weak `f`-maximiser for true key `d`, the probability
that Rule S certifies any wrong key `j ≠ d` is at most `(K - 1) * α₁` (`= (r - 2) * α₁`). -/
theorem ruleS_classII_falseCert_le {X : Type*} [Fintype X] {K G : ℕ}
    (cfg : RuleSConfig X K G) (ker : SeqKernel X) (d : Fin K)
    (hmax : ∀ j : Fin K, j ≠ d → ∀ (t : ℕ) (h : Fin t → X),
      0 ≤ ∑ x : X, ker.step t h x * (cfg.score d x - cfg.score j x))
    (N : ℕ) {alpha1 alpha2 : ℝ} (halpha1 : 0 < alpha1)
    (indepEVal : (Fin N → X) → ℝ) :
    ruleSFiniteProb (seqProb N ker)
      (fun xs => ∃ j : Fin K, j ≠ d ∧ ruleSCertifies cfg N alpha1 alpha2 indepEVal j xs) ≤
      ((K - 1 : ℕ) : ℝ) * alpha1 := by
  refine le_trans (ruleSFiniteProb_mono (seqProb_nonneg N ker) ?_)
    (ruleS_classII_anytime_falseCert_le cfg ker d hmax N halpha1)
  intro xs ⟨j, hne, hpass, _, _⟩
  refine ⟨j, hne, N, le_rfl, ?_⟩
  have hpre : ruleSPrefix xs N le_rfl = xs := by funext t; rfl
  rw [hpre]
  exact hpass d hne.symm

/-! ### Theorem 1(iii), Theorem 4/5, v4.4 Numeric Bounds, General Prime Order, & Non-Vacuity -/

/-- Class (i) conditional law predicate: `law` is an i.i.d. product law `pa ⊗ pb` on `Fin N`. -/
def RuleSClassILaw {Ma Mb : ℕ} (N : ℕ) (law : (Fin N → Fin Ma × Fin Mb) → ℝ) : Prop :=
  ∃ (pa : Fin Ma → ℝ) (pb : Fin Mb → ℝ),
    (∀ u, 0 ≤ pa u) ∧ (∑ u : Fin Ma, pa u = 1) ∧
    (∀ v, 0 ≤ pb v) ∧ (∑ v : Fin Mb, pb v = 1) ∧
    law = iidProductProb N pa pb

/-- Class (ii) conditional law predicate: `law` is generated by a sequential kernel for which
the true key `d` is a conditional weak `f`-maximiser at every step. -/
def RuleSClassIILaw {Ma Mb K G_grid : ℕ}
    (cfg : RuleSConfig (Fin Ma × Fin Mb) K G_grid) (N : ℕ) (d : Fin K)
    (law : (Fin N → Fin Ma × Fin Mb) → ℝ) : Prop :=
  ∃ ker : SeqKernel (Fin Ma × Fin Mb),
    (∀ j : Fin K, j ≠ d → ∀ (t : ℕ) (h : Fin t → Fin Ma × Fin Mb),
      0 ≤ ∑ x : Fin Ma × Fin Mb, ker.step t h x * (cfg.score d x - cfg.score j x)) ∧
    law = seqProb N ker

/-- Pointwise conditional per-key bound under `(C_τ)` and `(INT)`: for every pre-target
conditioning cell `g`, the conditional false-certification probability is at most
`max α₂ ((r - 2) * α₁)`. -/
theorem ruleS_perKey_cond_falseCert_le_max {Ma Mb G_grid N C r : ℕ} {Γ : Type*}
    (hr : 2 ≤ r) (cfg : RuleSConfig (Fin Ma × Fin Mb) (r - 1) G_grid)
    {part : CrossFitPartition N 4} (mix : CrossFitMixture Ma Mb N 4 C part)
    (d : Fin (r - 1)) {alpha1 alpha2 : ℝ} (halpha1 : 0 < alpha1) (halpha2 : 0 < alpha2)
    (SubB Ei Eii : Γ → Prop)
    (condLaw : Γ → (Fin N → Fin Ma × Fin Mb) → ℝ)
    (hcond_nonneg : ∀ g xs, 0 ≤ condLaw g xs)
    (reportedFalseCert : Γ → (Fin N → Fin Ma × Fin Mb) → Prop)
    (hC_cover : ∀ g, SubB g → Ei g ∨ Eii g)
    (hC_i : ∀ g, Ei g → RuleSClassILaw N (condLaw g))
    (hC_ii : ∀ g, Eii g → RuleSClassIILaw cfg N d (condLaw g))
    (hINT : ∀ g xs, reportedFalseCert g xs →
      SubB g ∧ ∃ j : Fin (r - 1), j ≠ d ∧
        ruleSCertifies cfg N alpha1 alpha2 (crossFitIndepEValue mix) j xs)
    (g : Γ) :
    ruleSFiniteProb (condLaw g) (reportedFalseCert g) ≤
      max alpha2 (((r - 2 : ℕ) : ℝ) * alpha1) := by
  by_cases hSub : SubB g
  · rcases hC_cover g hSub with hEi | hEii
    · rcases hC_i g hEi with ⟨pa, pb, hpa0, hpa1, hpb0, hpb1, hlaw⟩
      rw [hlaw]
      refine le_trans (ruleSFiniteProb_mono (iidProductProb_nonneg N hpa0 hpb0) ?_)
        (le_trans (ruleS_classI_falseCert_le_alpha2 (alpha1 := alpha1)
          cfg mix hpa0 hpa1 hpb0 hpb1 halpha2) (le_max_left _ _))
      intro xs hrep
      rcases (hINT g xs hrep).2 with ⟨j, _, hcert⟩
      exact ⟨j, hcert⟩
    · rcases hC_ii g hEii with ⟨ker, hmax, hlaw⟩
      rw [hlaw]
      have hr2 : r - 1 - 1 = r - 2 := by omega
      have hbound := ruleS_classII_falseCert_le (alpha2 := alpha2) cfg ker d hmax N halpha1
        (crossFitIndepEValue mix)
      rw [hr2] at hbound
      refine le_trans (ruleSFiniteProb_mono (seqProb_nonneg N ker) fun xs hrep =>
        (hINT g xs hrep).2) (le_trans hbound (le_max_right _ _))
  · have hzero : ruleSFiniteProb (condLaw g) (reportedFalseCert g) = 0 := by
      refine le_antisymm ?_ (ruleSFiniteProb_nonneg (hcond_nonneg g) _)
      rw [← ruleSFiniteProb_false (condLaw g)]
      exact ruleSFiniteProb_mono (hcond_nonneg g) fun xs hrep => hSub (hINT g xs hrep).1
    rw [hzero]
    exact le_trans (le_of_lt halpha2) (le_max_left _ _)

/-- Theorem 1(iii) & Theorem 4: unconditionally (averaged over pre-target conditioning cells
`g : Γ`), under `(C_τ)` and `(INT)` the per-key false-certification probability is at most
`max α₂ ((r - 2) * α₁)`. -/
theorem ruleS_perKey_falseCert_le_max {Ma Mb G_grid N C r : ℕ} {Γ : Type*} [Fintype Γ]
    (hr : 2 ≤ r) (cfg : RuleSConfig (Fin Ma × Fin Mb) (r - 1) G_grid)
    {part : CrossFitPartition N 4} (mix : CrossFitMixture Ma Mb N 4 C part)
    (d : Fin (r - 1)) {alpha1 alpha2 : ℝ} (halpha1 : 0 < alpha1) (halpha2 : 0 < alpha2)
    (pG : Γ → ℝ) (hpG_nonneg : ∀ g, 0 ≤ pG g) (hpG_sum : ∑ g : Γ, pG g = 1)
    (SubB Ei Eii : Γ → Prop)
    (condLaw : Γ → (Fin N → Fin Ma × Fin Mb) → ℝ)
    (hcond_nonneg : ∀ g xs, 0 ≤ condLaw g xs)
    (reportedFalseCert : Γ → (Fin N → Fin Ma × Fin Mb) → Prop)
    (hC_cover : ∀ g, SubB g → Ei g ∨ Eii g)
    (hC_i : ∀ g, Ei g → RuleSClassILaw N (condLaw g))
    (hC_ii : ∀ g, Eii g → RuleSClassIILaw cfg N d (condLaw g))
    (hINT : ∀ g xs, reportedFalseCert g xs →
      SubB g ∧ ∃ j : Fin (r - 1), j ≠ d ∧
        ruleSCertifies cfg N alpha1 alpha2 (crossFitIndepEValue mix) j xs) :
    ∑ g : Γ, pG g * ruleSFiniteProb (condLaw g) (reportedFalseCert g) ≤
      max alpha2 (((r - 2 : ℕ) : ℝ) * alpha1) := by
  calc ∑ g : Γ, pG g * ruleSFiniteProb (condLaw g) (reportedFalseCert g)
      ≤ ∑ g : Γ, pG g * max alpha2 (((r - 2 : ℕ) : ℝ) * alpha1) :=
        Finset.sum_le_sum fun g _ => mul_le_mul_of_nonneg_left
          (ruleS_perKey_cond_falseCert_le_max hr cfg mix d halpha1 halpha2
            SubB Ei Eii condLaw hcond_nonneg reportedFalseCert hC_cover hC_i hC_ii hINT g)
          (hpG_nonneg g)
    _ = (∑ g : Γ, pG g) * max alpha2 (((r - 2 : ℕ) : ℝ) * alpha1) := by rw [← Finset.sum_mul]
    _ = max alpha2 (((r - 2 : ℕ) : ℝ) * alpha1) := by rw [hpG_sum, one_mul]

/-- Theorem 5 (Campaign FWER): union bound over `m` targets whose individual
false-certification probabilities are each bounded by `max α₂ ((r - 2) * α₁)`. -/
theorem ruleS_campaign_fwer_le {Ω : Type*} [Fintype Ω] {m r : ℕ}
    {pΩ : Ω → ℝ} (hpΩ : ∀ ω, 0 ≤ pΩ ω)
    (falseCert : Fin m → Ω → Prop) (alpha1 alpha2 : ℝ)
    (hper : ∀ τ : Fin m,
      ruleSFiniteProb pΩ (falseCert τ) ≤ max alpha2 (((r - 2 : ℕ) : ℝ) * alpha1)) :
    ruleSFiniteProb pΩ (fun ω => ∃ τ : Fin m, falseCert τ ω) ≤
      (m : ℝ) * max alpha2 (((r - 2 : ℕ) : ℝ) * alpha1) := by
  refine le_trans (ruleSFiniteProb_exists_le hpΩ falseCert) ?_
  calc ∑ τ : Fin m, ruleSFiniteProb pΩ (falseCert τ)
      ≤ ∑ _τ : Fin m, max alpha2 (((r - 2 : ℕ) : ℝ) * alpha1) :=
        Finset.sum_le_sum fun τ _ => hper τ
    _ = (m : ℝ) * max alpha2 (((r - 2 : ℕ) : ℝ) * alpha1) := by
        rw [Finset.sum_const, Finset.card_univ, Fintype.card_fin, nsmul_eq_mul]

/-- Campaign v4.4 numeric instantiation (`r = 11`, `α₁ = 10⁻⁷`, `α₂ = 9 × 10⁻⁷`):
per-key bound `β = 9 × 10⁻⁷ ≤ 10⁻⁶` and 10-target campaign bound `9 × 10⁻⁶`. -/
theorem ruleS_v44_numeric_bounds :
    max ((9 : ℝ) / 10 ^ 7) (((11 - 2 : ℕ) : ℝ) * ((1 : ℝ) / 10 ^ 7)) = (9 : ℝ) / 10 ^ 7 ∧
    (9 : ℝ) / 10 ^ 7 ≤ (1 : ℝ) / 10 ^ 6 ∧
    (10 : ℝ) * max ((9 : ℝ) / 10 ^ 7) (((11 - 2 : ℕ) : ℝ) * ((1 : ℝ) / 10 ^ 7)) =
      (9 : ℝ) / 10 ^ 6 := by
  norm_num

/-- General prime order level identity (`thm:generalr`): for any prime `r ≥ 3` and `β > 0`,
setting `α₁(r) = β / (r - 2)` and `α₂ = β` yields `max α₂ ((r - 2) * α₁(r)) = β`. -/
theorem ruleS_generalPrimeOrder_level_eq {r : ℕ} (_hr : Nat.Prime r) (hr3 : 3 ≤ r)
    {beta : ℝ} (_hbeta : 0 < beta) :
    max beta (((r - 2 : ℕ) : ℝ) * (beta / ((r - 2 : ℕ) : ℝ))) = beta := by
  have hr2 : ((r - 2 : ℕ) : ℝ) ≠ 0 := Nat.cast_ne_zero.mpr (by omega)
  rw [mul_div_cancel₀ beta hr2, max_self]

/-- Theorem `thm:generalr` (per-key bound for any prime order `r ≥ 3`):
with `α₁(r) = β / (r - 2)` and `α₂ = β`, the per-key false-certification probability is `≤ β`. -/
theorem ruleS_generalPrimeOrder_perKey_le {Ma Mb G_grid N C r : ℕ} {Γ : Type*} [Fintype Γ]
    (hr : Nat.Prime r) (hr3 : 3 ≤ r)
    (cfg : RuleSConfig (Fin Ma × Fin Mb) (r - 1) G_grid)
    {part : CrossFitPartition N 4} (mix : CrossFitMixture Ma Mb N 4 C part)
    (d : Fin (r - 1)) {beta : ℝ} (hbeta : 0 < beta)
    (pG : Γ → ℝ) (hpG_nonneg : ∀ g, 0 ≤ pG g) (hpG_sum : ∑ g : Γ, pG g = 1)
    (SubB Ei Eii : Γ → Prop)
    (condLaw : Γ → (Fin N → Fin Ma × Fin Mb) → ℝ)
    (hcond_nonneg : ∀ g xs, 0 ≤ condLaw g xs)
    (reportedFalseCert : Γ → (Fin N → Fin Ma × Fin Mb) → Prop)
    (hC_cover : ∀ g, SubB g → Ei g ∨ Eii g)
    (hC_i : ∀ g, Ei g → RuleSClassILaw N (condLaw g))
    (hC_ii : ∀ g, Eii g → RuleSClassIILaw cfg N d (condLaw g))
    (hINT : ∀ g xs, reportedFalseCert g xs →
      SubB g ∧ ∃ j : Fin (r - 1), j ≠ d ∧
        ruleSCertifies cfg N (beta / ((r - 2 : ℕ) : ℝ)) beta
          (crossFitIndepEValue mix) j xs) :
    ∑ g : Γ, pG g * ruleSFiniteProb (condLaw g) (reportedFalseCert g) ≤ beta := by
  have hr2_pos : (0 : ℝ) < ((r - 2 : ℕ) : ℝ) := Nat.cast_pos.mpr (by omega)
  have hbound := ruleS_perKey_falseCert_le_max (by omega : 2 ≤ r) cfg mix d
    (div_pos hbeta hr2_pos) hbeta pG hpG_nonneg hpG_sum SubB Ei Eii condLaw hcond_nonneg
    reportedFalseCert hC_cover hC_i hC_ii hINT
  rwa [ruleS_generalPrimeOrder_level_eq hr hr3 hbeta] at hbound

/-- Theorem `thm:generalr` (campaign bound for any prime order `r ≥ 3`):
a campaign of `r - 1` targets has FWER at most `(r - 1) * β`. -/
theorem ruleS_generalPrimeOrder_campaign_le {Ω : Type*} [Fintype Ω] {r : ℕ}
    (hr : Nat.Prime r) (hr3 : 3 ≤ r)
    {pΩ : Ω → ℝ} (hpΩ : ∀ ω, 0 ≤ pΩ ω)
    (falseCert : Fin (r - 1) → Ω → Prop) {beta : ℝ} (hbeta : 0 < beta)
    (hper : ∀ τ : Fin (r - 1), ruleSFiniteProb pΩ (falseCert τ) ≤ beta) :
    ruleSFiniteProb pΩ (fun ω => ∃ τ : Fin (r - 1), falseCert τ ω) ≤
      ((r - 1 : ℕ) : ℝ) * beta := by
  have hlevel := ruleS_generalPrimeOrder_level_eq hr hr3 hbeta
  have hbound := ruleS_campaign_fwer_le (r := r) hpΩ falseCert
    (beta / ((r - 2 : ℕ) : ℝ)) beta (fun τ => by rw [hlevel]; exact hper τ)
  rwa [hlevel] at hbound

/-- Unconditional non-vacuity witness: exhibits concrete finite parameters (`Ma = Mb = 2`,
`r = 3`, `K = 2`, `N = 4`, `G = 1`, `C = 1`, double-centred scores, 4-fold contiguous cross-fit,
conditioning space `Fin 2` split into Class (i) and Class (ii) cells, and `α₁ = α₂ = 1/4`)
jointly satisfying every hypothesis of `ruleS_perKey_falseCert_le_max`. -/
theorem ruleS_nonvacuity_witness :
    ∃ (cfg : RuleSConfig (Fin 2 × Fin 2) (3 - 1) 1)
      (part : CrossFitPartition 4 4) (mix : CrossFitMixture 2 2 4 4 1 part)
      (d : Fin (3 - 1)) (pG : Fin 2 → ℝ) (SubB Ei Eii : Fin 2 → Prop)
      (condLaw : Fin 2 → (Fin 4 → Fin 2 × Fin 2) → ℝ)
      (reportedFalseCert : Fin 2 → (Fin 4 → Fin 2 × Fin 2) → Prop),
      (∀ g, 0 ≤ pG g) ∧ (∑ g : Fin 2, pG g = 1) ∧ (∀ g xs, 0 ≤ condLaw g xs) ∧
      (∀ g, SubB g → Ei g ∨ Eii g) ∧
      (∀ g, Ei g → RuleSClassILaw 4 (condLaw g)) ∧
      (∀ g, Eii g → RuleSClassIILaw cfg 4 d (condLaw g)) ∧
      (∀ g xs, reportedFalseCert g xs →
        SubB g ∧ ∃ j : Fin (3 - 1), j ≠ d ∧
          ruleSCertifies cfg 4 (1 / 4) (1 / 4) (crossFitIndepEValue mix) j xs) ∧
      ∑ g : Fin 2, pG g * ruleSFiniteProb (condLaw g) (reportedFalseCert g) ≤ (1 / 4 : ℝ) := by
  let rawScore : Fin 2 → Fin 2 → Fin 2 → ℝ :=
    fun j u v => if (j.1 = 0 ∧ u = v) ∨ (j.1 = 1 ∧ u ≠ v) then 1 else 0
  let dcScore : Fin (3 - 1) → Fin 2 × Fin 2 → ℝ :=
    fun j x => doubleCentring (rawScore j) x.1 x.2
  have hdc_bound : ∀ (j i : Fin 2) (x : Fin 2 × Fin 2), -1 ≤ (dcScore j x - dcScore i x) / 2 := by
    intro j i ⟨u, v⟩
    fin_cases j <;> fin_cases i <;> fin_cases u <;> fin_cases v <;>
      simp only [dcScore, doubleCentring, rawScore, Fin.sum_univ_two, Fin.isValue] <;> norm_num
  let cfg : RuleSConfig (Fin 2 × Fin 2) (3 - 1) 1 :=
    { theta := fun _ => 1 / 2, theta_nonneg := fun _ => by norm_num
      theta_lt_one := fun _ => by norm_num, weight := fun _ => 1
      weight_nonneg := fun _ => by norm_num, weight_sum := by simp
      score := dcScore, scale := fun _ _ => 2, scale_pos := fun _ _ => by norm_num
      increment_ge_neg_one := hdc_bound }
  let part : CrossFitPartition 4 4 := crossFitContiguousPartition 4 le_rfl
  let mix : CrossFitMixture 2 2 4 4 1 part :=
    { compWeight := fun _ => 1, compWeight_nonneg := fun _ => by norm_num
      compWeight_sum := by simp, qHat := fun _ _ _ _ => 1 / 4
      qHat_nonneg := fun _ _ _ _ => by norm_num
      qHat_sum_one := fun _ _ _ => by
        rw [Fintype.sum_prod_type]; simp only [Fin.sum_univ_two]; norm_num }
  let d : Fin (3 - 1) := ⟨0, by decide⟩
  let pG : Fin 2 → ℝ := fun _ => 1 / 2
  let SubB : Fin 2 → Prop := fun _ => True
  let Ei : Fin 2 → Prop := fun g => g = ⟨0, by decide⟩
  let Eii : Fin 2 → Prop := fun g => g = ⟨1, by decide⟩
  let unifMarg : Fin 2 → ℝ := fun _ => 1 / 2
  let unifKer : SeqKernel (Fin 2 × Fin 2) :=
    { step := fun _ _ _ => 1 / 4, step_nonneg := fun _ _ _ => by norm_num
      step_sum_one := fun _ _ => by
        rw [Fintype.sum_prod_type]; simp only [Fin.sum_univ_two]; norm_num }
  let condLaw : Fin 2 → (Fin 4 → Fin 2 × Fin 2) → ℝ :=
    fun g => if g = ⟨0, by decide⟩ then iidProductProb 4 unifMarg unifMarg else seqProb 4 unifKer
  let reportedFalseCert : Fin 2 → (Fin 4 → Fin 2 × Fin 2) → Prop :=
    fun _ xs => ∃ j : Fin (3 - 1), j ≠ d ∧
      ruleSCertifies cfg 4 (1 / 4) (1 / 4) (crossFitIndepEValue mix) j xs
  have hpG0 : ∀ g, 0 ≤ pG g := fun _ => by norm_num [pG]
  have hpG1 : ∑ g : Fin 2, pG g = 1 := by simp only [pG, Fin.sum_univ_two]; norm_num
  have hcond0 : ∀ g xs, 0 ≤ condLaw g xs := fun g xs => by
    dsimp only [condLaw]; split_ifs
    · exact iidProductProb_nonneg 4 (fun _ => by norm_num [unifMarg])
        (fun _ => by norm_num [unifMarg]) xs
    · exact seqProb_nonneg 4 unifKer xs
  have hcover : ∀ g, SubB g → Ei g ∨ Eii g := fun g _ => by
    fin_cases g <;> [exact Or.inl rfl; exact Or.inr rfl]
  have hCi : ∀ g, Ei g → RuleSClassILaw 4 (condLaw g) := fun g hg => by
    refine ⟨unifMarg, unifMarg, fun _ => by norm_num [unifMarg],
      by simp only [unifMarg, Fin.sum_univ_two]; norm_num,
      fun _ => by norm_num [unifMarg],
      by simp only [unifMarg, Fin.sum_univ_two]; norm_num, ?_⟩
    dsimp only [Ei] at hg; simp only [condLaw, hg, ↓reduceIte]
  have hCii : ∀ g, Eii g → RuleSClassIILaw cfg 4 d (condLaw g) := fun g hg => by
    refine ⟨unifKer, fun j _ _ _ => ?_, ?_⟩
    · rw [Fintype.sum_prod_type]
      have hsum_dc : ∀ k : Fin 2, ∑ u : Fin 2, ∑ v : Fin 2, doubleCentring (rawScore k) u v = 0 :=
        fun k => Finset.sum_eq_zero fun u _ =>
          doubleCentring_row_sum_zero (by decide) (by decide) (rawScore k) u
      have hzero : ∑ u : Fin 2, ∑ v : Fin 2,
          (1 / 4 : ℝ) * (dcScore d (u, v) - dcScore j (u, v)) = 0 := by
        simp_rw [mul_sub, Finset.sum_sub_distrib, ← Finset.mul_sum, dcScore]
        rw [hsum_dc d, hsum_dc j]; ring
      exact le_of_eq hzero.symm
    · have hne : g ≠ ⟨0, by decide⟩ := by rw [hg]; decide
      simp only [condLaw, hne, ↓reduceIte]
  have hINT : ∀ g xs, reportedFalseCert g xs → SubB g ∧ ∃ j : Fin (3 - 1), j ≠ d ∧
      ruleSCertifies cfg 4 (1 / 4) (1 / 4) (crossFitIndepEValue mix) j xs :=
    fun _ _ h => ⟨trivial, h⟩
  have hbound := ruleS_perKey_falseCert_le_max (by decide : 2 ≤ 3) cfg mix d
    (by norm_num : (0 : ℝ) < 1 / 4) (by norm_num : (0 : ℝ) < 1 / 4)
    pG hpG0 hpG1 SubB Ei Eii condLaw hcond0 reportedFalseCert hcover hCi hCii hINT
  have hmax_eq : max ((1 : ℝ) / 4) (((3 - 2 : ℕ) : ℝ) * ((1 : ℝ) / 4)) = 1 / 4 := by norm_num
  rw [hmax_eq] at hbound
  exact ⟨cfg, part, mix, d, pG, SubB, Ei, Eii, condLaw, reportedFalseCert,
    hpG0, hpG1, hcond0, hcover, hCi, hCii, hINT, hbound⟩

end

end Papers.shor_ecdlp_f7_benchmark_2026
