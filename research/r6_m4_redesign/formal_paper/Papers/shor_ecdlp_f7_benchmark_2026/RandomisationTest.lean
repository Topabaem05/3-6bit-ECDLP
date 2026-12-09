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
public import Mathlib.Data.Finset.Card
public import Mathlib.Data.Fintype.Perm
public import Mathlib.Data.Nat.Choose.Basic
public import Mathlib.Data.Nat.Factorial.Basic
public import Mathlib.Data.Rat.Defs
public import Mathlib.Basic.Real.Basic
public import Mathlib.Order.Interval.Finset.Nat

import Mathlib.Algebra.BigOperators.Field
import Mathlib.Algebra.BigOperators.Ring.Finset
import Mathlib.Data.Finset.Powerset
import Mathlib.Data.Nat.Choose.Sum
import Mathlib.Tactic.Linarith
import Mathlib.Tactic.NormNum
import Mathlib.Tactic.Positivity
import Mathlib.Tactic.Ring

namespace Papers.shor_ecdlp_f7_benchmark_2026

public section

/-!
# Design-Based Randomisation Test and Duplicate-Key Blocking

Formalization of:
* Lemma 6 (`dup_key_block`) — duplicate-key blocking is blocking, yields pairwise distinct
  certified keys, is idempotent, and fixes already-injective certification vectors.
* Theorem 3 (`thm:randomisation` / Theorem 7) — discrete super-uniformity of the exact
  permutation survival function, conditional validity under `(H_sigma)` and `(FIX)`, and the
  exact inclusion–exclusion match-count formula `N_h(c)`.
* Corollary 1 (`cor:randreading` / Corollary 7.1) and the live `v4.4.2` `10/10` verdict —
  for `K = 10` targets, `p ≤ 10⁻⁶` holds iff all certified targets are correct and at least 8
  targets are certified; `10/10` yields `p = 1 / 3628800 < 10⁻⁶`.
-/

/-! ### 1. Duplicate-Key Blocking (`dup_key_block`) -/

/-- Duplicate-key blocking on a partial certification vector `c : Fin K → Option (Fin K)`.
Keeps `some k` at target `t` iff `c t = some k` and no other target `t' ≠ t` carries `some k`;
otherwise clears the certification to `none`. -/
def dupKeyBlock {K : ℕ} (c : Fin K → Option (Fin K)) (t : Fin K) : Option (Fin K) :=
  match c t with
  | none => none
  | some k => if ∀ t' : Fin K, c t' = some k → t' = t then some k else none

/-- Characterization of when `dupKeyBlock c t = some k`. -/
theorem dupKeyBlock_eq_some_iff {K : ℕ} (c : Fin K → Option (Fin K)) (t k : Fin K) :
    dupKeyBlock c t = some k ↔ c t = some k ∧ ∀ t' : Fin K, c t' = some k → t' = t := by
  unfold dupKeyBlock
  cases hct : c t with
  | none => simp
  | some k' =>
    dsimp only
    split_ifs with huniq
    · simp only [Option.some.injEq]
      constructor
      · intro h
        subst h
        exact ⟨rfl, huniq⟩
      · rintro ⟨h, _⟩
        exact h
    · simp only [false_iff, not_and, Option.some.injEq]
      intro h
      subst h
      exact huniq

/-- `dupKeyBlock` is a blocking rule: every post-block certification was already present
pre-block. -/
theorem dupKeyBlock_blocking {K : ℕ} (c : Fin K → Option (Fin K)) (t k : Fin K)
    (h : dupKeyBlock c t = some k) : c t = some k :=
  ((dupKeyBlock_eq_some_iff c t k).mp h).1

/-- Post-block certified keys are pairwise distinct across targets. -/
theorem dupKeyBlock_injective {K : ℕ} (c : Fin K → Option (Fin K)) (t₁ t₂ k : Fin K)
    (h₁ : dupKeyBlock c t₁ = some k) (h₂ : dupKeyBlock c t₂ = some k) : t₁ = t₂ := by
  have h₁' := (dupKeyBlock_eq_some_iff c t₁ k).mp h₁
  have h₂' := (dupKeyBlock_eq_some_iff c t₂ k).mp h₂
  exact h₂'.2 t₁ h₁'.1

/-- Applying `dupKeyBlock` twice has the same effect as applying it once. -/
theorem dupKeyBlock_idempotent {K : ℕ} (c : Fin K → Option (Fin K)) :
    dupKeyBlock (dupKeyBlock c) = dupKeyBlock c := by
  funext t
  cases h : dupKeyBlock c t with
  | none =>
    rw [dupKeyBlock, h]
  | some k =>
    rw [dupKeyBlock_eq_some_iff]
    exact ⟨h, fun t' ht' => dupKeyBlock_injective c t' t k ht' h⟩

/-- If `c` already assigns pairwise distinct certified keys, `dupKeyBlock` leaves `c` unchanged. -/
theorem dupKeyBlock_eq_self_of_injective {K : ℕ} (c : Fin K → Option (Fin K))
    (hc : ∀ t₁ t₂ k : Fin K, c t₁ = some k → c t₂ = some k → t₁ = t₂) :
    dupKeyBlock c = c := by
  funext t
  cases h : c t with
  | none =>
    unfold dupKeyBlock
    rw [h]
  | some k =>
    rw [dupKeyBlock_eq_some_iff]
    exact ⟨h, fun t' ht' => hc t' t k ht' h⟩

/-! ### 2. Match Count, Survival Function, and Exact Discrete Super-Uniformity -/

/-- Set of targets carrying a certification in `c`. -/
def randTestCertSet {K : ℕ} (c : Fin K → Option (Fin K)) : Finset (Fin K) :=
  Finset.univ.filter fun t => (c t).isSome

/-- Number of certified targets in `c`. -/
def randTestCertCount {K : ℕ} (c : Fin K → Option (Fin K)) : ℕ :=
  (Finset.univ.filter fun t => (c t).isSome).card

/-- Match count `M(c, s) = #{t : c t = some (s t)}` against a bijection `s : Perm (Fin K)`. -/
def randTestMatchCount {K : ℕ} (c : Fin K → Option (Fin K)) (s : Equiv.Perm (Fin K)) : ℕ :=
  (Finset.univ.filter fun t => c t = some (s t)).card

/-- Exact count `N_h(c) = #{s : Perm (Fin K) | M(c, s) = h}`. -/
def randTestExactCount {K : ℕ} (c : Fin K → Option (Fin K)) (h : ℕ) : ℕ :=
  (Finset.univ.filter fun s : Equiv.Perm (Fin K) => randTestMatchCount c s = h).card

/-- Upper-tail count `#{s : Perm (Fin K) | ℓ ≤ M(c, s)}`. -/
def randTestTailCount {K : ℕ} (c : Fin K → Option (Fin K)) (ℓ : ℕ) : ℕ :=
  (Finset.univ.filter fun s : Equiv.Perm (Fin K) => ℓ ≤ randTestMatchCount c s).card

/-- Exact permutation survival function `G_c(ℓ) = #{s | M(c, s) ≥ ℓ} / K!`. -/
def randTestSurvival {K : ℕ} (c : Fin K → Option (Fin K)) (ℓ : ℕ) : ℚ :=
  (randTestTailCount c ℓ : ℚ) / (Nat.factorial K : ℚ)

/-- Design-based randomisation p-value `p(c, s) = G_c(M(c, s))`. -/
def randTestPValue {K : ℕ} (c : Fin K → Option (Fin K)) (s : Equiv.Perm (Fin K)) : ℚ :=
  randTestSurvival c (randTestMatchCount c s)

/-- The match count never exceeds the number of certified targets. -/
theorem randTestMatchCount_le_certCount {K : ℕ} (c : Fin K → Option (Fin K))
    (s : Equiv.Perm (Fin K)) : randTestMatchCount c s ≤ randTestCertCount c := by
  unfold randTestMatchCount randTestCertCount
  apply Finset.card_le_card
  intro t ht
  simp only [Finset.mem_filter, Finset.mem_univ, true_and] at ht ⊢
  simp [ht]

/-- The number of certified targets is at most `K`. -/
theorem randTestCertCount_le {K : ℕ} (c : Fin K → Option (Fin K)) :
    randTestCertCount c ≤ K := by
  unfold randTestCertCount
  calc
    (Finset.univ.filter fun t : Fin K => (c t).isSome).card ≤ (Finset.univ : Finset (Fin K)).card :=
      Finset.card_filter_le _ _
    _ = K := by simp

/-- The tail count `randTestTailCount c ℓ` is antitone in `ℓ`. -/
theorem randTestTailCount_antitone {K : ℕ} (c : Fin K → Option (Fin K)) {ℓ₁ ℓ₂ : ℕ}
    (h : ℓ₁ ≤ ℓ₂) : randTestTailCount c ℓ₂ ≤ randTestTailCount c ℓ₁ := by
  unfold randTestTailCount
  apply Finset.card_le_card
  intro s hs
  simp only [Finset.mem_filter, Finset.mem_univ, true_and] at hs ⊢
  exact le_trans h hs

/-- The survival function `randTestSurvival c ℓ` is antitone in `ℓ`. -/
theorem randTestSurvival_antitone {K : ℕ} (c : Fin K → Option (Fin K)) {ℓ₁ ℓ₂ : ℕ}
    (h : ℓ₁ ≤ ℓ₂) : randTestSurvival c ℓ₂ ≤ randTestSurvival c ℓ₁ := by
  unfold randTestSurvival
  apply div_le_div_of_nonneg_right
  · exact Nat.cast_le.mpr (randTestTailCount_antitone c h)
  · positivity

/-- Exact discrete super-uniformity over `ℚ` (Theorem 3, Part 1): for any `c` and any `q ≥ 0`,
`#{s : Perm (Fin K) | p(c, s) ≤ q} ≤ q * K!`. -/
theorem randTest_discrete_superuniform {K : ℕ} (c : Fin K → Option (Fin K)) (q : ℚ)
    (hq : 0 ≤ q) :
    ((Finset.univ.filter fun s : Equiv.Perm (Fin K) => randTestPValue c s ≤ q).card : ℚ) ≤
      q * (Nat.factorial K : ℚ) := by
  set S : Finset (Equiv.Perm (Fin K)) :=
    Finset.univ.filter fun s => randTestPValue c s ≤ q
  by_cases hS : S.Nonempty
  · obtain ⟨s₀, hs₀, hmin⟩ := S.exists_min_image (randTestMatchCount c) hS
    have hsub : S ⊆ Finset.univ.filter fun s : Equiv.Perm (Fin K) =>
        randTestMatchCount c s₀ ≤ randTestMatchCount c s := by
      intro s hs
      simp only [Finset.mem_filter, Finset.mem_univ, true_and]
      exact hmin s hs
    have hcard : (S.card : ℚ) ≤ (randTestTailCount c (randTestMatchCount c s₀) : ℚ) :=
      Nat.cast_le.mpr (Finset.card_le_card hsub)
    have hp : randTestPValue c s₀ ≤ q := (Finset.mem_filter.mp hs₀).2
    have hfac_pos : (0 : ℚ) < (Nat.factorial K : ℚ) :=
      Nat.cast_pos.mpr (Nat.factorial_pos K)
    have htail : (randTestTailCount c (randTestMatchCount c s₀) : ℚ) ≤
        q * (Nat.factorial K : ℚ) := by
      unfold randTestPValue randTestSurvival at hp
      exact (div_le_iff₀ hfac_pos).mp hp
    exact le_trans hcard htail
  · rw [Finset.not_nonempty_iff_eq_empty.mp hS]
    simp only [Finset.card_empty, Nat.cast_zero]
    positivity

/-- Real-valued version of exact discrete super-uniformity for any real threshold `q ≥ 0`. -/
theorem randTest_discrete_superuniform_real {K : ℕ} (c : Fin K → Option (Fin K)) (q : ℝ)
    (hq : 0 ≤ q) :
    ((Finset.univ.filter fun s : Equiv.Perm (Fin K) =>
        (randTestPValue c s : ℝ) ≤ q).card : ℝ) ≤ q * (Nat.factorial K : ℝ) := by
  set S : Finset (Equiv.Perm (Fin K)) :=
    Finset.univ.filter fun s => (randTestPValue c s : ℝ) ≤ q
  by_cases hS : S.Nonempty
  · obtain ⟨s₀, hs₀, hmin⟩ := S.exists_min_image (randTestMatchCount c) hS
    have hsub : S ⊆ Finset.univ.filter fun s : Equiv.Perm (Fin K) =>
        randTestMatchCount c s₀ ≤ randTestMatchCount c s := by
      intro s hs
      simp only [Finset.mem_filter, Finset.mem_univ, true_and]
      exact hmin s hs
    have hcard : (S.card : ℝ) ≤ (randTestTailCount c (randTestMatchCount c s₀) : ℝ) :=
      Nat.cast_le.mpr (Finset.card_le_card hsub)
    have hp : (randTestPValue c s₀ : ℝ) ≤ q := (Finset.mem_filter.mp hs₀).2
    have hfac_pos : (0 : ℝ) < (Nat.factorial K : ℝ) :=
      Nat.cast_pos.mpr (Nat.factorial_pos K)
    have htail : (randTestTailCount c (randTestMatchCount c s₀) : ℝ) ≤
        q * (Nat.factorial K : ℝ) := by
      unfold randTestPValue randTestSurvival at hp
      rw [Rat.cast_div, Rat.cast_natCast, Rat.cast_natCast] at hp
      exact (div_le_iff₀ hfac_pos).mp hp
    exact le_trans hcard htail
  · rw [Finset.not_nonempty_iff_eq_empty.mp hS]
    simp only [Finset.card_empty, Nat.cast_zero]
    positivity

/-! ### 3. Conditional Validity Under `(H_sigma)` and `(FIX)` (Theorem 3, Part 2) -/

/-- Joint probability bound under `(H_sigma)` and `(FIX)`:
`ℙ(Rep ∧ p ≤ q) ≤ q * ℙ(Rep)`. -/
theorem randTest_conditional_validity_joint {K : ℕ} {Ω ι : Type*}
    [Fintype Ω] [DecidableEq ι]
    (w : Ω → ℝ) (hw_nonneg : ∀ ω, 0 ≤ w ω)
    (Z : Ω → ι) (σ : Ω → Equiv.Perm (Fin K))
    (C' : Ω → (Fin K → Option (Fin K))) (Rep : Ω → Prop) [DecidablePred Rep]
    (cOf : ι → (Fin K → Option (Fin K))) (repOf : ι → Prop)
    (hHsigma : ∀ (z : ι) (s : Equiv.Perm (Fin K)),
      ∑ ω ∈ Finset.univ.filter (fun ω => Z ω = z ∧ σ ω = s), w ω =
        (∑ ω ∈ Finset.univ.filter (fun ω => Z ω = z), w ω) / (Nat.factorial K : ℝ))
    (hC' : ∀ ω, C' ω = cOf (Z ω))
    (hRep : ∀ ω, Rep ω ↔ repOf (Z ω))
    (q : ℝ) (hq : 0 ≤ q) :
    ∑ ω ∈ Finset.univ.filter (fun ω => Rep ω ∧ (randTestPValue (C' ω) (σ ω) : ℝ) ≤ q), w ω ≤
      q * ∑ ω ∈ Finset.univ.filter Rep, w ω := by
  classical
  set imgZ : Finset ι := Finset.univ.image Z
  have hmem_imgZ : ∀ ω : Ω, Z ω ∈ imgZ := fun ω =>
    Finset.mem_image_of_mem Z (Finset.mem_univ ω)
  have hfac_ne : (Nat.factorial K : ℝ) ≠ 0 :=
    ne_of_gt (Nat.cast_pos.mpr (Nat.factorial_pos K))
  have hlhs :
      ∑ ω ∈ Finset.univ.filter (fun ω => Rep ω ∧ (randTestPValue (C' ω) (σ ω) : ℝ) ≤ q), w ω =
      ∑ z ∈ imgZ.filter repOf,
        ∑ s ∈ Finset.univ.filter (fun s : Equiv.Perm (Fin K) =>
            (randTestPValue (cOf z) s : ℝ) ≤ q),
          ∑ ω ∈ Finset.univ.filter (fun ω => Z ω = z ∧ σ ω = s), w ω := by
    rw [Finset.sum_filter]
    have hinner : ∀ z : ι,
        ∑ s ∈ Finset.univ.filter (fun s : Equiv.Perm (Fin K) =>
            (randTestPValue (cOf z) s : ℝ) ≤ q),
          ∑ ω ∈ Finset.univ.filter (fun ω => Z ω = z ∧ σ ω = s), w ω =
        ∑ ω ∈ Finset.univ.filter (fun ω => Z ω = z),
          if (randTestPValue (cOf z) (σ ω) : ℝ) ≤ q then w ω else 0 := by
      intro z
      calc
        ∑ s ∈ Finset.univ.filter (fun s : Equiv.Perm (Fin K) =>
            (randTestPValue (cOf z) s : ℝ) ≤ q),
          ∑ ω ∈ Finset.univ.filter (fun ω => Z ω = z ∧ σ ω = s), w ω
            = ∑ s ∈ Finset.univ.filter (fun s : Equiv.Perm (Fin K) =>
                (randTestPValue (cOf z) s : ℝ) ≤ q),
              ∑ ω : Ω, if Z ω = z ∧ σ ω = s then w ω else 0 := by
                refine Finset.sum_congr rfl fun s _ => ?_
                rw [Finset.sum_filter]
        _ = ∑ ω : Ω, ∑ s ∈ Finset.univ.filter (fun s : Equiv.Perm (Fin K) =>
              (randTestPValue (cOf z) s : ℝ) ≤ q),
              if Z ω = z ∧ σ ω = s then w ω else 0 := Finset.sum_comm
        _ = ∑ ω ∈ Finset.univ.filter (fun ω => Z ω = z),
              if (randTestPValue (cOf z) (σ ω) : ℝ) ≤ q then w ω else 0 := by
            rw [Finset.sum_filter]
            refine Finset.sum_congr rfl fun ω _ => ?_
            by_cases hZ : Z ω = z
            · simp only [hZ, true_and, ↓reduceIte]
              by_cases hp : (randTestPValue (cOf z) (σ ω) : ℝ) ≤ q
              · simp only [hp, ↓reduceIte]
                rw [Finset.sum_eq_single (σ ω)]
                · simp
                · intro s _ hs
                  simp [Ne.symm hs]
                · intro hnot
                  exfalso
                  exact hnot (Finset.mem_filter.mpr ⟨Finset.mem_univ _, hp⟩)
              · simp only [hp, ↓reduceIte]
                refine Finset.sum_eq_zero fun s hs => ?_
                have hsp : (randTestPValue (cOf z) s : ℝ) ≤ q := (Finset.mem_filter.mp hs).2
                have hne : σ ω ≠ s := fun heq => hp (heq ▸ hsp)
                simp [hne]
            · simp [hZ]
    calc
      ∑ ω : Ω, (if Rep ω ∧ (randTestPValue (C' ω) (σ ω) : ℝ) ≤ q then w ω else 0)
          = ∑ ω : Ω, ∑ z ∈ imgZ,
              if Z ω = z then
                (if repOf z then
                  (if (randTestPValue (cOf z) (σ ω) : ℝ) ≤ q then w ω else 0)
                else 0)
              else 0 := by
            refine Finset.sum_congr rfl fun ω _ => ?_
            rw [Finset.sum_eq_single (Z ω)]
            · simp only [↓reduceIte, hRep ω, hC' ω]
              by_cases hr : repOf (Z ω) <;> simp [hr]
            · intro z _ hz
              simp [Ne.symm hz]
            · intro hnot
              exact absurd (hmem_imgZ ω) hnot
      _ = ∑ z ∈ imgZ, ∑ ω : Ω,
            if Z ω = z then
              (if repOf z then
                (if (randTestPValue (cOf z) (σ ω) : ℝ) ≤ q then w ω else 0)
              else 0)
            else 0 := Finset.sum_comm
      _ = ∑ z ∈ imgZ.filter repOf,
            ∑ ω ∈ Finset.univ.filter (fun ω => Z ω = z),
              if (randTestPValue (cOf z) (σ ω) : ℝ) ≤ q then w ω else 0 := by
          rw [Finset.sum_filter]
          refine Finset.sum_congr rfl fun z _ => ?_
          by_cases hr : repOf z
          · simp only [hr, ↓reduceIte, Finset.sum_filter]
          · simp [hr]
      _ = ∑ z ∈ imgZ.filter repOf,
            ∑ s ∈ Finset.univ.filter (fun s : Equiv.Perm (Fin K) =>
                (randTestPValue (cOf z) s : ℝ) ≤ q),
              ∑ ω ∈ Finset.univ.filter (fun ω => Z ω = z ∧ σ ω = s), w ω := by
          refine Finset.sum_congr rfl fun z _ => (hinner z).symm
  have hrhs :
      ∑ ω ∈ Finset.univ.filter Rep, w ω =
      ∑ z ∈ imgZ.filter repOf,
        ∑ ω ∈ Finset.univ.filter (fun ω => Z ω = z), w ω := by
    rw [Finset.sum_filter]
    calc
      ∑ ω : Ω, (if Rep ω then w ω else 0)
          = ∑ ω : Ω, ∑ z ∈ imgZ,
              if Z ω = z then (if repOf z then w ω else 0) else 0 := by
            refine Finset.sum_congr rfl fun ω _ => ?_
            rw [Finset.sum_eq_single (Z ω)]
            · simp [hRep ω]
            · intro z _ hz
              simp [Ne.symm hz]
            · intro hnot
              exact absurd (hmem_imgZ ω) hnot
      _ = ∑ z ∈ imgZ, ∑ ω : Ω,
            if Z ω = z then (if repOf z then w ω else 0) else 0 := Finset.sum_comm
      _ = ∑ z ∈ imgZ.filter repOf,
            ∑ ω ∈ Finset.univ.filter (fun ω => Z ω = z), w ω := by
          rw [Finset.sum_filter]
          refine Finset.sum_congr rfl fun z _ => ?_
          by_cases hr : repOf z
          · simp only [hr, ↓reduceIte, Finset.sum_filter]
          · simp [hr]
  rw [hlhs, hrhs, Finset.mul_sum]
  refine Finset.sum_le_sum fun z _ => ?_
  have hwz_nonneg : 0 ≤ ∑ ω ∈ Finset.univ.filter (fun ω => Z ω = z), w ω :=
    Finset.sum_nonneg fun ω _ => hw_nonneg ω
  calc
    ∑ s ∈ Finset.univ.filter (fun s : Equiv.Perm (Fin K) =>
        (randTestPValue (cOf z) s : ℝ) ≤ q),
      ∑ ω ∈ Finset.univ.filter (fun ω => Z ω = z ∧ σ ω = s), w ω
        = ∑ _s ∈ Finset.univ.filter (fun s : Equiv.Perm (Fin K) =>
            (randTestPValue (cOf z) s : ℝ) ≤ q),
          ((∑ ω ∈ Finset.univ.filter (fun ω => Z ω = z), w ω) / (Nat.factorial K : ℝ)) := by
            refine Finset.sum_congr rfl fun s _ => hHsigma z s
    _ = ((Finset.univ.filter fun s : Equiv.Perm (Fin K) =>
          (randTestPValue (cOf z) s : ℝ) ≤ q).card : ℝ) *
          ((∑ ω ∈ Finset.univ.filter (fun ω => Z ω = z), w ω) / (Nat.factorial K : ℝ)) := by
            rw [Finset.sum_const, nsmul_eq_mul]
    _ ≤ (q * (Nat.factorial K : ℝ)) *
          ((∑ ω ∈ Finset.univ.filter (fun ω => Z ω = z), w ω) / (Nat.factorial K : ℝ)) := by
            apply mul_le_mul_of_nonneg_right
            · exact randTest_discrete_superuniform_real (cOf z) q hq
            · positivity
    _ = q * ∑ ω ∈ Finset.univ.filter (fun ω => Z ω = z), w ω := by
          rw [mul_assoc, mul_div_cancel₀ _ hfac_ne]

/-- Unconditional joint bound when `w` is a probability distribution (`∑ ω, w ω = 1`):
`ℙ(Rep ∧ p ≤ q) ≤ q`. -/
theorem randTest_joint_validity {K : ℕ} {Ω ι : Type*}
    [Fintype Ω] [DecidableEq ι]
    (w : Ω → ℝ) (hw_nonneg : ∀ ω, 0 ≤ w ω) (hw_sum : ∑ ω, w ω = 1)
    (Z : Ω → ι) (σ : Ω → Equiv.Perm (Fin K))
    (C' : Ω → (Fin K → Option (Fin K))) (Rep : Ω → Prop) [DecidablePred Rep]
    (cOf : ι → (Fin K → Option (Fin K))) (repOf : ι → Prop)
    (hHsigma : ∀ (z : ι) (s : Equiv.Perm (Fin K)),
      ∑ ω ∈ Finset.univ.filter (fun ω => Z ω = z ∧ σ ω = s), w ω =
        (∑ ω ∈ Finset.univ.filter (fun ω => Z ω = z), w ω) / (Nat.factorial K : ℝ))
    (hC' : ∀ ω, C' ω = cOf (Z ω))
    (hRep : ∀ ω, Rep ω ↔ repOf (Z ω))
    (q : ℝ) (hq : 0 ≤ q) :
    ∑ ω ∈ Finset.univ.filter (fun ω => Rep ω ∧ (randTestPValue (C' ω) (σ ω) : ℝ) ≤ q), w ω ≤ q := by
  have hjoint := randTest_conditional_validity_joint w hw_nonneg Z σ C' Rep cOf repOf
    hHsigma hC' hRep q hq
  have hrep_le : ∑ ω ∈ Finset.univ.filter Rep, w ω ≤ 1 := by
    calc
      ∑ ω ∈ Finset.univ.filter Rep, w ω ≤ ∑ ω : Ω, w ω :=
        Finset.sum_le_univ_sum_of_nonneg hw_nonneg
      _ = 1 := hw_sum
  calc
    ∑ ω ∈ Finset.univ.filter (fun ω => Rep ω ∧ (randTestPValue (C' ω) (σ ω) : ℝ) ≤ q), w ω
        ≤ q * ∑ ω ∈ Finset.univ.filter Rep, w ω := hjoint
    _ ≤ q * 1 := mul_le_mul_of_nonneg_left hrep_le hq
    _ = q := mul_one q

/-- Conditional validity of the design-based randomisation p-value (Theorem 3, Part 2):
under `(H_sigma)` and `(FIX)`, if `ℙ(Rep) > 0`, then `ℙ(p ≤ q | Rep) ≤ q` for all `q ∈ [0, 1]`. -/
theorem randTest_conditional_validity {K : ℕ} {Ω ι : Type*}
    [Fintype Ω] [DecidableEq ι]
    (w : Ω → ℝ) (hw_nonneg : ∀ ω, 0 ≤ w ω)
    (Z : Ω → ι) (σ : Ω → Equiv.Perm (Fin K))
    (C' : Ω → (Fin K → Option (Fin K))) (Rep : Ω → Prop) [DecidablePred Rep]
    (cOf : ι → (Fin K → Option (Fin K))) (repOf : ι → Prop)
    (hHsigma : ∀ (z : ι) (s : Equiv.Perm (Fin K)),
      ∑ ω ∈ Finset.univ.filter (fun ω => Z ω = z ∧ σ ω = s), w ω =
        (∑ ω ∈ Finset.univ.filter (fun ω => Z ω = z), w ω) / (Nat.factorial K : ℝ))
    (hC' : ∀ ω, C' ω = cOf (Z ω))
    (hRep : ∀ ω, Rep ω ↔ repOf (Z ω))
    (hRepPos : 0 < ∑ ω ∈ Finset.univ.filter Rep, w ω)
    (q : ℝ) (hq0 : 0 ≤ q) (_hq1 : q ≤ 1) :
    (∑ ω ∈ Finset.univ.filter (fun ω => Rep ω ∧ (randTestPValue (C' ω) (σ ω) : ℝ) ≤ q), w ω) /
      (∑ ω ∈ Finset.univ.filter Rep, w ω) ≤ q := by
  rw [div_le_iff₀ hRepPos]
  exact randTest_conditional_validity_joint w hw_nonneg Z σ C' Rep cOf repOf
    hHsigma hC' hRep q hq0

/-! ### 4. Exact Inclusion–Exclusion Match-Count Formula (Theorem 3, Part 3) -/

/-- For an injective partial certification `c` and any subset `J ⊆ randTestCertSet c`,
the number of permutations matching `c` on every target in `J` is `(K - |J|)!`. -/
theorem randTest_card_fixing_subset {K : ℕ} (c : Fin K → Option (Fin K))
    (hc : ∀ t₁ t₂ k : Fin K, c t₁ = some k → c t₂ = some k → t₁ = t₂)
    (J : Finset (Fin K)) (hJ : J ⊆ randTestCertSet c) :
    (Finset.univ.filter fun s : Equiv.Perm (Fin K) => ∀ t ∈ J, c t = some (s t)).card =
      Nat.factorial (K - J.card) := by
  have hsome : ∀ t ∈ J, (c t).isSome := fun t ht =>
    (Finset.mem_filter.mp (hJ ht)).2
  let f : {t : Fin K // t ∈ J} → Fin K := fun t => (c t.1).get (hsome t.1 t.2)
  have hf_eq : ∀ t : {t : Fin K // t ∈ J}, c t.1 = some (f t) := fun t => by
    simp [f]
  have hf_inj : Function.Injective f := by
    intro t₁ t₂ h
    apply Subtype.ext
    exact hc t₁.1 t₂.1 (f t₁) (hf_eq t₁) (h ▸ hf_eq t₂)
  let Img : Finset (Fin K) := Finset.univ.image f
  have hImg_card : Img.card = J.card := by
    rw [Finset.card_image_of_injective _ hf_inj, Finset.card_univ, Fintype.card_coe]
  let e₀ : {t : Fin K // t ∈ J} ≃ {k : Fin K // k ∈ Img} :=
    Equiv.ofBijective (fun t => ⟨f t, Finset.mem_image_of_mem f (Finset.mem_univ t)⟩)
      ⟨fun t₁ t₂ h => hf_inj (congrArg Subtype.val h), fun ⟨k, hk⟩ => by
        obtain ⟨t, _, rfl⟩ := Finset.mem_image.mp hk
        exact ⟨t, rfl⟩⟩
  have hcard_compl_J : Fintype.card {t : Fin K // t ∉ J} = K - J.card := by
    simp [Fintype.card_fin, Fintype.card_coe]
  have hcard_compl_Img : Fintype.card {k : Fin K // k ∉ Img} = K - J.card := by
    simp [Fintype.card_fin, Fintype.card_coe, hImg_card]
  let eRest : {t : Fin K // t ∉ J} ≃ {k : Fin K // k ∉ Img} :=
    Fintype.equivOfCardEq (hcard_compl_J.trans hcard_compl_Img.symm)
  let s₀ : Equiv.Perm (Fin K) :=
    (Equiv.sumCompl (· ∈ J)).symm.trans ((Equiv.sumCongr e₀ eRest).trans (Equiv.sumCompl (· ∈ Img)))
  have hs₀ : ∀ t ∈ J, c t = some (s₀ t) := by
    intro t ht
    have hval : s₀ t = f ⟨t, ht⟩ := by
      simp only [s₀, Equiv.trans_apply, Equiv.sumCompl_symm_apply_of_pos ht,
        Equiv.sumCongr_apply, Sum.map_inl, Equiv.sumCompl_apply_inl]
      rfl
    rw [hval]
    exact hf_eq ⟨t, ht⟩
  let eMatch : {π : Equiv.Perm (Fin K) // ∀ t ∈ J, π t = t} ≃
      {s : Equiv.Perm (Fin K) // ∀ t ∈ J, c t = some (s t)} :=
    { toFun := fun ⟨π, hπ⟩ =>
        ⟨s₀ * π, fun t ht => by
          rw [Equiv.Perm.mul_apply, hπ t ht]
          exact hs₀ t ht⟩
      invFun := fun ⟨s, hs⟩ =>
        ⟨s₀⁻¹ * s, fun t ht => by
          rw [Equiv.Perm.mul_apply]
          have hst : s t = s₀ t := Option.some.inj ((hs t ht).symm.trans (hs₀ t ht))
          rw [hst]
          simp⟩
      left_inv := fun ⟨π, _⟩ => by
        ext t
        simp
      right_inv := fun ⟨s, _⟩ => by
        ext t
        simp }
  let ePerm : Equiv.Perm {t : Fin K // t ∉ J} ≃
      {π : Equiv.Perm (Fin K) // ∀ t ∈ J, π t = t} :=
    { toFun := fun τ =>
        ⟨(Equiv.sumCompl (· ∈ J)).symm.trans
            ((Equiv.sumCongr (Equiv.refl _) τ).trans (Equiv.sumCompl (· ∈ J))),
          fun t ht => by simp [Equiv.sumCompl_symm_apply_of_pos ht]⟩
      invFun := fun ⟨π, hπ⟩ =>
        { toFun := fun ⟨t, ht⟩ =>
            ⟨π t, fun hmem => ht (by
              have hfix : π (π t) = π t := hπ (π t) hmem
              have heq : π t = t := π.injective hfix
              exact heq ▸ hmem)⟩
          invFun := fun ⟨t, ht⟩ =>
            ⟨π⁻¹ t, fun hmem => ht (by
              have hfix : π (π⁻¹ t) = π⁻¹ t := hπ (π⁻¹ t) hmem
              have hinv : π (π⁻¹ t) = t := by simp
              rw [hinv] at hfix
              exact hfix ▸ hmem)⟩
          left_inv := fun ⟨t, _⟩ => by ext; simp
          right_inv := fun ⟨t, _⟩ => by ext; simp }
      left_inv := fun τ => by
        ext ⟨t, ht⟩
        simp
      right_inv := fun ⟨π, hπ⟩ => by
        ext t
        by_cases ht : t ∈ J
        · simp [Equiv.sumCompl_symm_apply_of_pos ht, hπ t ht]
        · simp [Equiv.sumCompl_symm_apply_of_neg ht] }
  have hcard_eq :
      (Finset.univ.filter fun s : Equiv.Perm (Fin K) => ∀ t ∈ J, c t = some (s t)).card =
      Fintype.card (Equiv.Perm {t : Fin K // t ∉ J}) := by
    rw [← Fintype.card_subtype]
    exact Fintype.card_congr (ePerm.trans eMatch).symm
  rw [hcard_eq, Fintype.card_perm, hcard_compl_J]

/-- Double-counting identity for binomial moments of `M(c, s)`:
`∑ s, C(M(c, s), j) = C(n, j) * (K - j)!`. -/
theorem randTest_sum_choose_match {K : ℕ} (c : Fin K → Option (Fin K))
    (hc : ∀ t₁ t₂ k : Fin K, c t₁ = some k → c t₂ = some k → t₁ = t₂) (j : ℕ) :
    ∑ s : Equiv.Perm (Fin K), Nat.choose (randTestMatchCount c s) j =
      Nat.choose (randTestCertCount c) j * Nat.factorial (K - j) := by
  have hstep : ∀ s : Equiv.Perm (Fin K),
      Nat.choose (randTestMatchCount c s) j =
        ∑ J ∈ (randTestCertSet c).powersetCard j,
          if ∀ t ∈ J, c t = some (s t) then 1 else 0 := by
    intro s
    rw [← Finset.card_filter]
    unfold randTestMatchCount
    rw [← Finset.card_powersetCard]
    congr 1
    ext J
    simp only [Finset.mem_powersetCard, Finset.mem_filter, Finset.subset_iff,
      Finset.mem_univ, true_and, randTestCertSet]
    constructor
    · rintro ⟨hsub, hcard⟩
      refine ⟨⟨fun t ht => ?_, hcard⟩, hsub⟩
      simp [hsub ht]
    · rintro ⟨⟨_, hcard⟩, hmatch⟩
      exact ⟨hmatch, hcard⟩
  calc
    ∑ s : Equiv.Perm (Fin K), Nat.choose (randTestMatchCount c s) j
        = ∑ s : Equiv.Perm (Fin K),
            ∑ J ∈ (randTestCertSet c).powersetCard j,
              if ∀ t ∈ J, c t = some (s t) then 1 else 0 :=
          Finset.sum_congr rfl fun s _ => hstep s
    _ = ∑ J ∈ (randTestCertSet c).powersetCard j,
          ∑ s : Equiv.Perm (Fin K),
            if ∀ t ∈ J, c t = some (s t) then 1 else 0 := Finset.sum_comm
    _ = ∑ J ∈ (randTestCertSet c).powersetCard j, Nat.factorial (K - j) := by
          refine Finset.sum_congr rfl fun J hJ => ?_
          rw [← Finset.card_filter]
          have hJsub : J ⊆ randTestCertSet c := (Finset.mem_powersetCard.mp hJ).1
          have hJcard : J.card = j := (Finset.mem_powersetCard.mp hJ).2
          rw [randTest_card_fixing_subset c hc J hJsub, hJcard]
    _ = ((randTestCertSet c).powersetCard j).card * Nat.factorial (K - j) := by
          rw [Finset.sum_const, smul_eq_mul]
    _ = Nat.choose (randTestCertCount c) j * Nat.factorial (K - j) := by
          rw [Finset.card_powersetCard]
          rfl

/-- Binomial inversion identity used for inclusion–exclusion on match counts:
`∑_{j=h}^n (-1)^{j-h} C(j, h) C(m, j) = δ_{m, h}` for `h ≤ n` and `m ≤ n`. -/
private theorem randTest_binom_inversion (h m n : ℕ) (hh : h ≤ n) (hm : m ≤ n) :
    ∑ j ∈ Finset.Icc h n,
        (-1 : ℤ) ^ (j - h) * (Nat.choose j h : ℤ) * (Nat.choose m j : ℤ) =
      if m = h then 1 else 0 := by
  by_cases hmh : m < h
  · have hne : m ≠ h := ne_of_lt hmh
    simp only [hne, ↓reduceIte]
    refine Finset.sum_eq_zero fun j hj => ?_
    have hlt : m < j := lt_of_lt_of_le hmh (Finset.mem_Icc.mp hj).1
    simp [Nat.choose_eq_zero_of_lt hlt]
  · push Not at hmh
    have hreduce :
        ∑ j ∈ Finset.Icc h n,
          (-1 : ℤ) ^ (j - h) * (Nat.choose j h : ℤ) * (Nat.choose m j : ℤ) =
        ∑ j ∈ Finset.Icc h m,
          (-1 : ℤ) ^ (j - h) * (Nat.choose j h : ℤ) * (Nat.choose m j : ℤ) := by
      symm
      refine Finset.sum_subset (Finset.Icc_subset_Icc_right hm) fun j hj hnot => ?_
      have hgt : m < j := by
        simp only [Finset.mem_Icc] at hj hnot
        omega
      simp [Nat.choose_eq_zero_of_lt hgt]
    rw [hreduce]
    by_cases heq : m = h
    · subst heq
      simp
    · simp only [heq, ↓reduceIte]
      have hreindex :
          ∑ j ∈ Finset.Icc h m,
            (-1 : ℤ) ^ (j - h) * (Nat.choose j h : ℤ) * (Nat.choose m j : ℤ) =
          ∑ k ∈ Finset.range (m - h + 1),
            (-1 : ℤ) ^ k * (Nat.choose (h + k) h : ℤ) * (Nat.choose m (h + k) : ℤ) := by
        refine Finset.sum_nbij (fun j => j - h) ?_ ?_ ?_ ?_
        · intro j hj
          simp only [Finset.mem_Icc] at hj
          simp only [Finset.mem_range]
          omega
        · intro j₁ hj₁ j₂ hj₂ hsub
          simp only [Finset.mem_coe, Finset.mem_Icc] at hj₁ hj₂
          dsimp only at hsub
          omega
        · intro k hk
          simp only [Finset.mem_coe, Finset.mem_range] at hk
          refine ⟨h + k, ?_, by dsimp only; omega⟩
          simp only [Finset.mem_coe, Finset.mem_Icc]
          omega
        · intro j hj
          simp only [Finset.mem_Icc] at hj
          have hadd : h + (j - h) = j := by omega
          rw [hadd]
      rw [hreindex]
      have habsorb : ∀ k ∈ Finset.range (m - h + 1),
          (-1 : ℤ) ^ k * (Nat.choose (h + k) h : ℤ) * (Nat.choose m (h + k) : ℤ) =
          (Nat.choose m h : ℤ) * ((-1 : ℤ) ^ k * (Nat.choose (m - h) k : ℤ)) := by
        intro k hk
        simp only [Finset.mem_range] at hk
        have hnat : Nat.choose m (h + k) * Nat.choose (h + k) h =
            Nat.choose m h * Nat.choose (m - h) k := by
          have h1 := Nat.choose_mul (n := m) (k := h + k) (s := h) (by omega : h ≤ h + k)
          have hsub : h + k - h = k := by omega
          rw [hsub] at h1
          exact h1
        have hint : (Nat.choose m (h + k) : ℤ) * (Nat.choose (h + k) h : ℤ) =
            (Nat.choose m h : ℤ) * (Nat.choose (m - h) k : ℤ) := by
          exact_mod_cast hnat
        calc
          (-1 : ℤ) ^ k * (Nat.choose (h + k) h : ℤ) * (Nat.choose m (h + k) : ℤ)
              = (-1 : ℤ) ^ k * ((Nat.choose m (h + k) : ℤ) * (Nat.choose (h + k) h : ℤ)) := by
                  ring
          _ = (-1 : ℤ) ^ k * ((Nat.choose m h : ℤ) * (Nat.choose (m - h) k : ℤ)) := by
                  rw [hint]
          _ = (Nat.choose m h : ℤ) * ((-1 : ℤ) ^ k * (Nat.choose (m - h) k : ℤ)) := by ring
      rw [Finset.sum_congr rfl habsorb, ← Finset.mul_sum]
      have halt : ∑ k ∈ Finset.range (m - h + 1),
          (-1 : ℤ) ^ k * (Nat.choose (m - h) k : ℤ) = 0 := by
        have hpow := add_pow (-1 : ℤ) 1 (m - h)
        have hne : m - h ≠ 0 := by omega
        simp only [one_pow, mul_one, neg_add_cancel, zero_pow hne] at hpow
        exact hpow.symm
      rw [halt, mul_zero]

/-- Exact inclusion–exclusion match-count formula (Theorem 3, Part 3):
for an injective partial certification `c` with `n = randTestCertCount c` and any `h ≤ n`,
`N_h(c) = ∑_{j=h}^n (-1)^{j-h} C(j, h) C(n, j) (K - j)!`. -/
theorem randTest_exact_match_count {K : ℕ} (c : Fin K → Option (Fin K))
    (hc : ∀ t₁ t₂ k : Fin K, c t₁ = some k → c t₂ = some k → t₁ = t₂)
    (h : ℕ) (hh : h ≤ randTestCertCount c) :
    ((Finset.univ.filter fun s : Equiv.Perm (Fin K) => randTestMatchCount c s = h).card : ℤ) =
      ∑ j ∈ Finset.Icc h (randTestCertCount c),
        (-1 : ℤ) ^ (j - h) * (Nat.choose j h : ℤ) *
          (Nat.choose (randTestCertCount c) j : ℤ) * (Nat.factorial (K - j) : ℤ) := by
  symm
  calc
    ∑ j ∈ Finset.Icc h (randTestCertCount c),
        (-1 : ℤ) ^ (j - h) * (Nat.choose j h : ℤ) *
          (Nat.choose (randTestCertCount c) j : ℤ) * (Nat.factorial (K - j) : ℤ)
        = ∑ j ∈ Finset.Icc h (randTestCertCount c),
            ((-1 : ℤ) ^ (j - h) * (Nat.choose j h : ℤ)) *
              ∑ s : Equiv.Perm (Fin K), (Nat.choose (randTestMatchCount c s) j : ℤ) := by
          refine Finset.sum_congr rfl fun j _ => ?_
          have hsum : (∑ s : Equiv.Perm (Fin K), (Nat.choose (randTestMatchCount c s) j : ℤ)) =
              (Nat.choose (randTestCertCount c) j : ℤ) * (Nat.factorial (K - j) : ℤ) := by
            exact_mod_cast randTest_sum_choose_match c hc j
          rw [hsum]
          ring
    _ = ∑ j ∈ Finset.Icc h (randTestCertCount c),
          ∑ s : Equiv.Perm (Fin K),
            (-1 : ℤ) ^ (j - h) * (Nat.choose j h : ℤ) *
              (Nat.choose (randTestMatchCount c s) j : ℤ) := by
          refine Finset.sum_congr rfl fun j _ => ?_
          rw [Finset.mul_sum]
    _ = ∑ s : Equiv.Perm (Fin K),
          ∑ j ∈ Finset.Icc h (randTestCertCount c),
            (-1 : ℤ) ^ (j - h) * (Nat.choose j h : ℤ) *
              (Nat.choose (randTestMatchCount c s) j : ℤ) := Finset.sum_comm
    _ = ∑ s : Equiv.Perm (Fin K),
          if randTestMatchCount c s = h then (1 : ℤ) else 0 := by
          refine Finset.sum_congr rfl fun s _ =>
            randTest_binom_inversion h (randTestMatchCount c s) (randTestCertCount c)
              hh (randTestMatchCount_le_certCount c s)
    _ = ((Finset.univ.filter fun s : Equiv.Perm (Fin K) =>
          randTestMatchCount c s = h).card : ℤ) := by
          rw [← Finset.sum_filter, Finset.sum_const, nsmul_eq_mul, mul_one]

/-- Direct closed form for `N_n(c)`: exactly `(K - n)!` permutations match all `n` certified
targets. -/
theorem randTest_exact_count_n {K : ℕ} (c : Fin K → Option (Fin K))
    (hc : ∀ t₁ t₂ k : Fin K, c t₁ = some k → c t₂ = some k → t₁ = t₂) :
    randTestExactCount c (randTestCertCount c) = Nat.factorial (K - randTestCertCount c) := by
  have h := randTest_exact_match_count c hc (randTestCertCount c) le_rfl
  simp only [Finset.Icc_self, Finset.sum_singleton, Nat.sub_self, pow_zero, Nat.choose_self,
    Nat.cast_one, one_mul] at h
  exact Int.ofNat.inj h

/-- Direct closed form for `N_{n-1}(c)`: when `1 ≤ n = randTestCertCount c`,
`N_{n-1}(c) = n * (K - n) * (K - n)!`. -/
theorem randTest_exact_count_n_sub_one {K : ℕ} (c : Fin K → Option (Fin K))
    (hc : ∀ t₁ t₂ k : Fin K, c t₁ = some k → c t₂ = some k → t₁ = t₂)
    (hn : 1 ≤ randTestCertCount c) :
    randTestExactCount c (randTestCertCount c - 1) =
      randTestCertCount c * (K - randTestCertCount c) *
        Nat.factorial (K - randTestCertCount c) := by
  set n := randTestCertCount c
  have hnK : n ≤ K := randTestCertCount_le c
  have h := randTest_exact_match_count c hc (n - 1) (Nat.sub_le n 1)
  have hIcc : Finset.Icc (n - 1) n = {n - 1, n} := by
    ext j
    simp only [Finset.mem_Icc, Finset.mem_insert, Finset.mem_singleton]
    omega
  rw [hIcc, Finset.sum_pair (by omega : n - 1 ≠ n)] at h
  have hsub1 : n - (n - 1) = 1 := by omega
  have hKsub : K - (n - 1) = (K - n) + 1 := by omega
  have hchoose : Nat.choose n (n - 1) = n := by
    rw [Nat.choose_symm (by omega : 1 ≤ n), Nat.choose_one_right]
  have hfac : Nat.factorial (K - (n - 1)) = (K - n + 1) * Nat.factorial (K - n) := by
    rw [hKsub, Nat.factorial_succ]
  rw [Nat.sub_self, pow_zero, Nat.choose_self, hchoose, hfac, hsub1, pow_one,
    Nat.choose_self] at h
  have hrhs :
      (1 : ℤ) * (1 : ℤ) * (n : ℤ) * (((K - n + 1) * Nat.factorial (K - n) : ℕ) : ℤ) +
        (-1 : ℤ) * (n : ℤ) * (1 : ℤ) * (Nat.factorial (K - n) : ℤ) =
      ((n * (K - n) * Nat.factorial (K - n) : ℕ) : ℤ) := by
    push_cast
    ring
  simp only [Nat.cast_one] at h
  rw [hrhs] at h
  exact Int.ofNat.inj h

/-- Direct closed form for `N_{n-2}(c)`: when `2 ≤ n = randTestCertCount c`,
`N_{n-2}(c) = C(n, 2) * ((K - n)² + (K - n) + 1) * (K - n)!`. -/
theorem randTest_exact_count_n_sub_two {K : ℕ} (c : Fin K → Option (Fin K))
    (hc : ∀ t₁ t₂ k : Fin K, c t₁ = some k → c t₂ = some k → t₁ = t₂)
    (hn : 2 ≤ randTestCertCount c) :
    randTestExactCount c (randTestCertCount c - 2) =
      Nat.choose (randTestCertCount c) 2 *
        ((K - randTestCertCount c) ^ 2 + (K - randTestCertCount c) + 1) *
        Nat.factorial (K - randTestCertCount c) := by
  set n := randTestCertCount c
  have hnK : n ≤ K := randTestCertCount_le c
  have h := randTest_exact_match_count c hc (n - 2) (Nat.sub_le n 2)
  have hIcc : Finset.Icc (n - 2) n = {n - 2, n - 1, n} := by
    ext j
    simp only [Finset.mem_Icc, Finset.mem_insert, Finset.mem_singleton]
    omega
  rw [hIcc] at h
  have hne1 : n - 2 ∉ ({n - 1, n} : Finset ℕ) := by
    simp only [Finset.mem_insert, Finset.mem_singleton]
    omega
  have hne2 : n - 1 ≠ n := by omega
  rw [Finset.sum_insert hne1, Finset.sum_pair hne2] at h
  have hsub21 : n - 1 - (n - 2) = 1 := by omega
  have hsub22 : n - (n - 2) = 2 := by omega
  have hKsub1 : K - (n - 1) = (K - n) + 1 := by omega
  have hKsub2 : K - (n - 2) = (K - n) + 2 := by omega
  have hcn2 : Nat.choose n (n - 2) = Nat.choose n 2 :=
    Nat.choose_symm (by omega : 2 ≤ n)
  have hcn1 : Nat.choose n (n - 1) = n := by
    rw [Nat.choose_symm (by omega : 1 ≤ n), Nat.choose_one_right]
  have hcn12 : Nat.choose (n - 1) (n - 2) = n - 1 := by
    have heq : n - 1 - 1 = n - 2 := by omega
    rw [← heq, Nat.choose_symm (by omega : 1 ≤ n - 1), Nat.choose_one_right]
  have hfac1 : Nat.factorial (K - (n - 1)) = (K - n + 1) * Nat.factorial (K - n) := by
    rw [hKsub1, Nat.factorial_succ]
  have hfac2 : Nat.factorial (K - (n - 2)) =
      (K - n + 2) * (K - n + 1) * Nat.factorial (K - n) := by
    rw [hKsub2, Nat.factorial_succ, Nat.factorial_succ, mul_assoc]
  have h2choose : 2 * Nat.choose n 2 = n * (n - 1) := by
    rw [Nat.choose_two_right]
    exact Nat.mul_div_cancel' (Nat.even_mul_pred_self n).two_dvd
  have h2choose_int : ((n - 1 : ℕ) : ℤ) * (n : ℤ) = (2 : ℤ) * (Nat.choose n 2 : ℤ) := by
    have hmul : (2 : ℤ) * (Nat.choose n 2 : ℤ) = (n : ℤ) * ((n - 1 : ℕ) : ℤ) := by
      exact_mod_cast h2choose
    linarith
  rw [Nat.sub_self, pow_zero, Nat.choose_self, hcn2, hfac2, hsub21, pow_one, hcn12, hcn1, hfac1,
    hsub22, Nat.choose_self] at h
  have hrhs :
      (1 : ℤ) * (1 : ℤ) * (Nat.choose n 2 : ℤ) *
          (((K - n + 2) * (K - n + 1) * Nat.factorial (K - n) : ℕ) : ℤ) +
        ((-1 : ℤ) * ((n - 1 : ℕ) : ℤ) * (n : ℤ) *
            (((K - n + 1) * Nat.factorial (K - n) : ℕ) : ℤ) +
          (-1 : ℤ) ^ 2 * (Nat.choose n 2 : ℤ) * (1 : ℤ) * (Nat.factorial (K - n) : ℤ)) =
      ((Nat.choose n 2 * ((K - n) ^ 2 + (K - n) + 1) * Nat.factorial (K - n) : ℕ) : ℤ) := by
    push_cast
    calc
      1 * 1 * (Nat.choose n 2 : ℤ) *
          (((K - n : ℕ) + 2) * ((K - n : ℕ) + 1) * (Nat.factorial (K - n) : ℤ)) +
        (-1 * ((n - 1 : ℕ) : ℤ) * (n : ℤ) * (((K - n : ℕ) + 1) * (Nat.factorial (K - n) : ℤ)) +
          (-1 : ℤ) ^ 2 * (Nat.choose n 2 : ℤ) * 1 * (Nat.factorial (K - n) : ℤ))
          = (Nat.choose n 2 : ℤ) * (((K - n : ℕ) + 2) * ((K - n : ℕ) + 1) + 1) *
              (Nat.factorial (K - n) : ℤ) -
            (((n - 1 : ℕ) : ℤ) * (n : ℤ)) * (((K - n : ℕ) + 1) * (Nat.factorial (K - n) : ℤ)) := by
              ring
      _ = (Nat.choose n 2 : ℤ) * (((K - n : ℕ) + 2) * ((K - n : ℕ) + 1) + 1) *
            (Nat.factorial (K - n) : ℤ) -
          (2 * (Nat.choose n 2 : ℤ)) * (((K - n : ℕ) + 1) * (Nat.factorial (K - n) : ℤ)) := by
            rw [h2choose_int]
      _ = (Nat.choose n 2 : ℤ) * (((K - n : ℕ) : ℤ) ^ 2 + (K - n : ℕ) + 1) *
            (Nat.factorial (K - n) : ℤ) := by ring
  simp only [Nat.cast_one] at h
  rw [hrhs] at h
  exact Int.ofNat.inj h

/-- Exact tail count at `n`: since `M(c, s) ≤ n`, `randTestTailCount c n = N_n(c) = (K - n)!`. -/
theorem randTestTailCount_certCount {K : ℕ} (c : Fin K → Option (Fin K))
    (hc : ∀ t₁ t₂ k : Fin K, c t₁ = some k → c t₂ = some k → t₁ = t₂) :
    randTestTailCount c (randTestCertCount c) = Nat.factorial (K - randTestCertCount c) := by
  have heq : randTestTailCount c (randTestCertCount c) =
      randTestExactCount c (randTestCertCount c) := by
    unfold randTestTailCount randTestExactCount
    congr 1
    ext s
    simp only [Finset.mem_filter, Finset.mem_univ, true_and]
    exact ⟨fun h => le_antisymm (randTestMatchCount_le_certCount c s) h, fun h => le_of_eq h.symm⟩
  rw [heq, randTest_exact_count_n c hc]

/-- For `n = K = 10`, `N_{10} = 1`, `N_9 = 0`, `N_8 = 45`, and `randTestTailCount c 8 = 46`. -/
theorem randTest_ten_full_tail_eight (c : Fin 10 → Option (Fin 10))
    (hc : ∀ t₁ t₂ k : Fin 10, c t₁ = some k → c t₂ = some k → t₁ = t₂)
    (hn : randTestCertCount c = 10) :
    randTestExactCount c 10 = 1 ∧
      randTestExactCount c 9 = 0 ∧
      randTestExactCount c 8 = 45 ∧
      randTestTailCount c 8 = 46 := by
  have h10 : randTestExactCount c 10 = 1 := by
    have := randTest_exact_count_n c hc
    rw [hn] at this
    simpa using this
  have h9 : randTestExactCount c 9 = 0 := by
    have := randTest_exact_count_n_sub_one c hc (by omega)
    rw [hn] at this
    simpa using this
  have h8 : randTestExactCount c 8 = 45 := by
    have := randTest_exact_count_n_sub_two c hc (by omega)
    rw [hn] at this
    norm_num [Nat.choose, Nat.factorial] at this
    exact this
  have htail : randTestTailCount c 8 = 46 := by
    have hsplit :
        (Finset.univ.filter fun s : Equiv.Perm (Fin 10) => 8 ≤ randTestMatchCount c s) =
        (Finset.univ.filter fun s : Equiv.Perm (Fin 10) => randTestMatchCount c s = 8) ∪
          ((Finset.univ.filter fun s : Equiv.Perm (Fin 10) => randTestMatchCount c s = 9) ∪
            (Finset.univ.filter fun s : Equiv.Perm (Fin 10) => randTestMatchCount c s = 10)) := by
      ext s
      simp only [Finset.mem_filter, Finset.mem_union, Finset.mem_univ, true_and]
      have hle : randTestMatchCount c s ≤ 10 :=
        le_trans (randTestMatchCount_le_certCount c s) (le_of_eq hn)
      omega
    have hd1 : Disjoint
        (Finset.univ.filter fun s : Equiv.Perm (Fin 10) => randTestMatchCount c s = 9)
        (Finset.univ.filter fun s : Equiv.Perm (Fin 10) => randTestMatchCount c s = 10) := by
      rw [Finset.disjoint_filter]
      intro s _ h1 h2
      omega
    have hd2 : Disjoint
        (Finset.univ.filter fun s : Equiv.Perm (Fin 10) => randTestMatchCount c s = 8)
        ((Finset.univ.filter fun s : Equiv.Perm (Fin 10) => randTestMatchCount c s = 9) ∪
          (Finset.univ.filter fun s : Equiv.Perm (Fin 10) => randTestMatchCount c s = 10)) := by
      rw [Finset.disjoint_union_right]
      constructor <;> (rw [Finset.disjoint_filter]; intro s _ h1 h2; omega)
    unfold randTestTailCount
    rw [hsplit, Finset.card_union_of_disjoint hd2, Finset.card_union_of_disjoint hd1]
    change randTestExactCount c 8 + (randTestExactCount c 9 + randTestExactCount c 10) = 46
    omega
  exact ⟨h10, h9, h8, htail⟩

/-! ### 5. Corollary 1 (`cor:randreading`) and Live `v4.4.2` `10/10` Verdict (`K = 10`) -/

/-- Helper lower bound:
`randTestExactCount c (n - 1) + randTestExactCount c n ≤ randTestTailCount c (n - 1)`. -/
private theorem randTest_tail_ge_two_top {K : ℕ} (c : Fin K → Option (Fin K))
    (hn : 1 ≤ randTestCertCount c) :
    randTestExactCount c (randTestCertCount c - 1) + randTestExactCount c (randTestCertCount c) ≤
      randTestTailCount c (randTestCertCount c - 1) := by
  set n := randTestCertCount c
  have hdisj : Disjoint
      (Finset.univ.filter fun s : Equiv.Perm (Fin K) => randTestMatchCount c s = n - 1)
      (Finset.univ.filter fun s : Equiv.Perm (Fin K) => randTestMatchCount c s = n) := by
    rw [Finset.disjoint_filter]
    intro s _ h1 h2
    omega
  have hsub :
      (Finset.univ.filter fun s : Equiv.Perm (Fin K) => randTestMatchCount c s = n - 1) ∪
        (Finset.univ.filter fun s : Equiv.Perm (Fin K) => randTestMatchCount c s = n) ⊆
      Finset.univ.filter fun s : Equiv.Perm (Fin K) => n - 1 ≤ randTestMatchCount c s := by
    intro s hs
    simp only [Finset.mem_union, Finset.mem_filter, Finset.mem_univ, true_and] at hs ⊢
    omega
  calc
    randTestExactCount c (n - 1) + randTestExactCount c n
        = ((Finset.univ.filter fun s : Equiv.Perm (Fin K) => randTestMatchCount c s = n - 1) ∪
            (Finset.univ.filter fun s : Equiv.Perm (Fin K) =>
              randTestMatchCount c s = n)).card := (Finset.card_union_of_disjoint hdisj).symm
    _ ≤ randTestTailCount c (n - 1) := Finset.card_le_card hsub

/-- Corollary 1 (`cor:randreading` / Corollary 7.1): for `K = 10` targets and an injective
post-block certification `c`, `p ≤ 10⁻⁶` holds if and only if every certified target matches `s`
(`M(c, s) = n`) and at least 8 targets are certified (`8 ≤ n`). -/
theorem randTest_ten_p_le_one_in_million_iff (c : Fin 10 → Option (Fin 10))
    (hc : ∀ t₁ t₂ k : Fin 10, c t₁ = some k → c t₂ = some k → t₁ = t₂)
    (s : Equiv.Perm (Fin 10)) :
    randTestPValue c s ≤ (1 : ℚ) / 1000000 ↔
      (randTestMatchCount c s = randTestCertCount c ∧ 8 ≤ randTestCertCount c) := by
  set n := randTestCertCount c
  set m := randTestMatchCount c s
  have hm_le_n : m ≤ n := randTestMatchCount_le_certCount c s
  have hn_le_10 : n ≤ 10 := randTestCertCount_le c
  have hfac10 : (Nat.factorial 10 : ℚ) = 3628800 := by norm_num [Nat.factorial]
  have hp_iff : randTestPValue c s ≤ (1 : ℚ) / 1000000 ↔ randTestTailCount c m ≤ 3 := by
    unfold randTestPValue randTestSurvival
    rw [hfac10]
    constructor
    · intro h
      have hq : (randTestTailCount c m : ℚ) ≤ 3628800 / 1000000 := by linarith
      have hnat : randTestTailCount c m * 1000000 ≤ 3628800 := by
        exact_mod_cast (show (randTestTailCount c m : ℚ) * 1000000 ≤ 3628800 by linarith)
      omega
    · intro h
      have hq : (randTestTailCount c m : ℚ) ≤ 3 := Nat.cast_le.mpr h
      linarith
  rw [hp_iff]
  constructor
  · intro htail3
    have htail_ge_n : Nat.factorial (10 - n) ≤ randTestTailCount c m := by
      calc
        Nat.factorial (10 - n) = randTestTailCount c n := (randTestTailCount_certCount c hc).symm
        _ ≤ randTestTailCount c m := randTestTailCount_antitone c hm_le_n
    have h8 : 8 ≤ n := by
      by_contra hlt
      push Not at hlt
      have h3 : 3 ≤ 10 - n := by omega
      have h6 : 6 ≤ Nat.factorial (10 - n) := by
        calc
          6 = Nat.factorial 3 := by norm_num [Nat.factorial]
          _ ≤ Nat.factorial (10 - n) := Nat.factorial_le h3
      omega
    refine ⟨?_, h8⟩
    by_contra hne
    have hm_lt : m ≤ n - 1 := by omega
    have htail_ge : randTestTailCount c (n - 1) ≤ randTestTailCount c m :=
      randTestTailCount_antitone c hm_lt
    have hn_cases : n = 8 ∨ n = 9 ∨ n = 10 := by omega
    rcases hn_cases with hn8 | hn9 | hn10
    · have h2top := randTest_tail_ge_two_top c (by omega)
      have hNn := randTest_exact_count_n c hc
      have hNn1 := randTest_exact_count_n_sub_one c hc (by omega)
      change randTestExactCount c (n - 1) + randTestExactCount c n ≤
        randTestTailCount c (n - 1) at h2top
      change randTestExactCount c n = Nat.factorial (10 - n) at hNn
      change randTestExactCount c (n - 1) = n * (10 - n) * Nat.factorial (10 - n) at hNn1
      rw [hn8] at hNn hNn1 h2top htail_ge
      norm_num [Nat.factorial] at hNn hNn1 h2top htail_ge
      omega
    · have h2top := randTest_tail_ge_two_top c (by omega)
      have hNn := randTest_exact_count_n c hc
      have hNn1 := randTest_exact_count_n_sub_one c hc (by omega)
      change randTestExactCount c (n - 1) + randTestExactCount c n ≤
        randTestTailCount c (n - 1) at h2top
      change randTestExactCount c n = Nat.factorial (10 - n) at hNn
      change randTestExactCount c (n - 1) = n * (10 - n) * Nat.factorial (10 - n) at hNn1
      rw [hn9] at hNn hNn1 h2top htail_ge
      norm_num [Nat.factorial] at hNn hNn1 h2top htail_ge
      omega
    · have hfull := randTest_ten_full_tail_eight c hc hn10
      have hm_ne9 : m ≠ 9 := by
        intro hm9
        have hpos : 0 < randTestExactCount c 9 := by
          unfold randTestExactCount
          exact Finset.card_pos.mpr ⟨s, Finset.mem_filter.mpr ⟨Finset.mem_univ _, hm9⟩⟩
        omega
      have hm_le8 : m ≤ 8 := by omega
      have h46 : 46 ≤ randTestTailCount c m := by
        calc
          46 = randTestTailCount c 8 := hfull.2.2.2.symm
          _ ≤ randTestTailCount c m := randTestTailCount_antitone c hm_le8
      omega
  · rintro ⟨hm_eq, h8⟩
    rw [hm_eq, randTestTailCount_certCount c hc]
    have hle2 : 10 - n ≤ 2 := by omega
    calc
      Nat.factorial (10 - n) ≤ Nat.factorial 2 := Nat.factorial_le hle2
      _ = 2 := by norm_num [Nat.factorial]
      _ ≤ 3 := by omega

/-- Live `ibm_kingston` `v4.4.2` `10/10` verdict: when `K = 10`, `c` is injective with all `10`
targets certified and matching `s`, the exact randomisation p-value is `1 / 3628800 < 10⁻⁶`. -/
theorem live_v442_ten_of_ten_exact_pvalue (c : Fin 10 → Option (Fin 10))
    (hc : ∀ t₁ t₂ k : Fin 10, c t₁ = some k → c t₂ = some k → t₁ = t₂)
    (s : Equiv.Perm (Fin 10))
    (hn : randTestCertCount c = 10)
    (hm : randTestMatchCount c s = 10) :
    randTestPValue c s = (1 : ℚ) / 3628800 ∧ randTestPValue c s < (1 : ℚ) / 1000000 := by
  have htail : randTestTailCount c (randTestMatchCount c s) = 1 := by
    have htop := randTestTailCount_certCount c hc
    rw [hn] at htop
    rw [hm, htop]
    norm_num [Nat.factorial]
  have hp : randTestPValue c s = (1 : ℚ) / 3628800 := by
    unfold randTestPValue randTestSurvival
    rw [htail]
    norm_num [Nat.factorial]
  exact ⟨hp, by rw [hp]; norm_num⟩

/-- For `K = 10` targets after duplicate-key blocking, any remaining false certification
(`M(c, s) < n`) forces `p ≥ 10 / 3628800`. -/
theorem randTest_ten_wrong_cert_pvalue_ge (c : Fin 10 → Option (Fin 10))
    (hc : ∀ t₁ t₂ k : Fin 10, c t₁ = some k → c t₂ = some k → t₁ = t₂)
    (s : Equiv.Perm (Fin 10))
    (hwrong : randTestMatchCount c s < randTestCertCount c) :
    (10 : ℚ) / 3628800 ≤ randTestPValue c s := by
  set n := randTestCertCount c
  set m := randTestMatchCount c s
  have hn_le_10 : n ≤ 10 := randTestCertCount_le c
  have h1 : 1 ≤ n := by omega
  have htail10 : 10 ≤ randTestTailCount c m := by
    by_cases hn10 : n = 10
    · have hfull := randTest_ten_full_tail_eight c hc hn10
      have hm_ne9 : m ≠ 9 := by
        intro hm9
        have hpos : 0 < randTestExactCount c 9 := by
          unfold randTestExactCount
          exact Finset.card_pos.mpr ⟨s, Finset.mem_filter.mpr ⟨Finset.mem_univ _, hm9⟩⟩
        omega
      have hm_le8 : m ≤ 8 := by omega
      calc
        10 ≤ 46 := by omega
        _ = randTestTailCount c 8 := hfull.2.2.2.symm
        _ ≤ randTestTailCount c m := randTestTailCount_antitone c hm_le8
    · have htail_ge : randTestTailCount c (n - 1) ≤ randTestTailCount c m :=
        randTestTailCount_antitone c (by omega)
      have h2top := randTest_tail_ge_two_top c h1
      have hNn := randTest_exact_count_n c hc
      have hNn1 := randTest_exact_count_n_sub_one c hc h1
      change randTestExactCount c (n - 1) + randTestExactCount c n ≤
        randTestTailCount c (n - 1) at h2top
      change randTestExactCount c n = Nat.factorial (10 - n) at hNn
      change randTestExactCount c (n - 1) = n * (10 - n) * Nat.factorial (10 - n) at hNn1
      have hfac_ge : 1 ≤ Nat.factorial (10 - n) := Nat.factorial_pos (10 - n)
      by_cases hn9 : n = 9
      · rw [hn9] at hNn hNn1 h2top htail_ge
        norm_num [Nat.factorial] at hNn hNn1 h2top htail_ge
        omega
      · have hle8 : n ≤ 8 := by omega
        have h2 : 2 ≤ 10 - n := by omega
        have hfac2 : 2 ≤ Nat.factorial (10 - n) := by
          calc
            2 = Nat.factorial 2 := by norm_num [Nat.factorial]
            _ ≤ Nat.factorial (10 - n) := Nat.factorial_le h2
        have hprod : 9 ≤ n * (10 - n) := by
          have hsum : n + (10 - n) = 10 := by omega
          nlinarith
        have hmul : 10 ≤ n * (10 - n) * Nat.factorial (10 - n) + Nat.factorial (10 - n) := by
          nlinarith
        omega
  unfold randTestPValue randTestSurvival
  have hfac10 : (Nat.factorial 10 : ℚ) = 3628800 := by norm_num [Nat.factorial]
  rw [hfac10]
  have hq : (10 : ℚ) ≤ (randTestTailCount c m : ℚ) := Nat.cast_le.mpr htail10
  linarith

/-! ### 6. Unconditional Non-Vacuity Witnesses -/

/-- Explicit non-vacuity witness for `K = 3`, `K = 10`, duplicate-key blocking, and the
`(H_sigma)` + `(FIX)` conditional validity hypotheses. -/
theorem randTest_nonvacuity_witness :
    (∃ (c3 : Fin 3 → Option (Fin 3)) (s3 : Equiv.Perm (Fin 3)),
      dupKeyBlock c3 = c3 ∧
      randTestCertCount c3 = 3 ∧
      randTestMatchCount c3 s3 = 3 ∧
      randTestPValue c3 s3 = (1 : ℚ) / 6) ∧
    (∃ (c10 : Fin 10 → Option (Fin 10)) (s10 : Equiv.Perm (Fin 10)),
      dupKeyBlock c10 = c10 ∧
      randTestCertCount c10 = 10 ∧
      randTestMatchCount c10 s10 = 10 ∧
      randTestPValue c10 s10 = (1 : ℚ) / 3628800 ∧
      randTestPValue c10 s10 < (1 : ℚ) / 1000000) ∧
    (∃ (w : Equiv.Perm (Fin 3) → ℝ),
      (∀ ω, 0 ≤ w ω) ∧
      (∑ ω, w ω = 1) ∧
      (∀ (z : Unit) (s : Equiv.Perm (Fin 3)),
        ∑ ω ∈ Finset.univ.filter (fun ω : Equiv.Perm (Fin 3) => () = z ∧ ω = s), w ω =
          (∑ ω ∈ Finset.univ.filter (fun _ : Equiv.Perm (Fin 3) => () = z), w ω) /
            (Nat.factorial 3 : ℝ)) ∧
      (0 < ∑ ω ∈ Finset.univ.filter (fun _ : Equiv.Perm (Fin 3) => True), w ω)) := by
  refine ⟨⟨fun t => some t, 1, ?_, ?_, ?_, ?_⟩, ⟨fun t => some t, 1, ?_, ?_, ?_, ?_⟩,
    ⟨fun _ => (1 : ℝ) / 6, ?_, ?_, ?_, ?_⟩⟩
  · exact dupKeyBlock_eq_self_of_injective (fun t => some t) (fun _ _ _ h1 h2 =>
      Option.some.inj (h1.trans h2.symm))
  · unfold randTestCertCount
    simp
  · unfold randTestMatchCount
    simp
  · have hc3 : ∀ t₁ t₂ k : Fin 3, (some t₁ : Option (Fin 3)) = some k →
        (some t₂ : Option (Fin 3)) = some k → t₁ = t₂ :=
      fun _ _ _ h1 h2 => Option.some.inj (h1.trans h2.symm)
    have hn3 : randTestCertCount (fun t : Fin 3 => some t) = 3 := by
      unfold randTestCertCount; simp
    have hm3 : randTestMatchCount (fun t : Fin 3 => some t) 1 = 3 := by
      unfold randTestMatchCount; simp
    have htop3 := randTestTailCount_certCount (fun t : Fin 3 => some t) hc3
    rw [hn3] at htop3
    unfold randTestPValue randTestSurvival
    rw [hm3, htop3]
    norm_num [Nat.factorial]
  · exact dupKeyBlock_eq_self_of_injective (fun t => some t) (fun _ _ _ h1 h2 =>
      Option.some.inj (h1.trans h2.symm))
  · unfold randTestCertCount
    simp
  · unfold randTestMatchCount
    simp
  · have hc10 : ∀ t₁ t₂ k : Fin 10, (some t₁ : Option (Fin 10)) = some k →
        (some t₂ : Option (Fin 10)) = some k → t₁ = t₂ :=
      fun _ _ _ h1 h2 => Option.some.inj (h1.trans h2.symm)
    have hn10 : randTestCertCount (fun t : Fin 10 => some t) = 10 := by
      unfold randTestCertCount; simp
    have hm10 : randTestMatchCount (fun t : Fin 10 => some t) 1 = 10 := by
      unfold randTestMatchCount; simp
    exact live_v442_ten_of_ten_exact_pvalue (fun t => some t) hc10 1 hn10 hm10
  · intro _
    norm_num
  · simp [Fintype.card_perm, Fintype.card_fin, Nat.factorial]
  · intro z s
    cases z
    have hfilt : (Finset.univ.filter fun ω : Equiv.Perm (Fin 3) => () = () ∧ ω = s) = {s} := by
      ext ω
      simp
    rw [hfilt]
    simp [Fintype.card_perm, Fintype.card_fin, Nat.factorial]
  · simp [Fintype.card_perm, Fintype.card_fin, Nat.factorial]

end

end Papers.shor_ecdlp_f7_benchmark_2026
