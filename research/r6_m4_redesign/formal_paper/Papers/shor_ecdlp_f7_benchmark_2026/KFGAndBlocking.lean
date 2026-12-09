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

public import Mathlib.Analysis.SpecialFunctions.Log.Basic
public import Mathlib.Data.Fintype.BigOperators
public import Mathlib.GroupTheory.Perm.Basic

import Mathlib.Algebra.BigOperators.Field
import Mathlib.Algebra.BigOperators.Ring.Finset
import Mathlib.Algebra.Order.BigOperators.Group.Finset
import Mathlib.Algebra.Order.BigOperators.Ring.Finset
import Mathlib.Data.Fin.Tuple.Basic
import Mathlib.Data.Fintype.Pi
import Mathlib.Data.Fintype.Prod
import Mathlib.Tactic.FieldSimp
import Mathlib.Tactic.Linarith
import Mathlib.Tactic.NormNum
import Mathlib.Tactic.Ring

/-!
# Split-Free Exchangeable `KF-G` Validity and Blocking Monotonicity

This module formalizes:
1. The 6 registered coarse partitions `{id, h1, h2, h3, l1, l2}` of `Fin 16` and their 36 product
   pairs (`kfgPartitions`, `kfgPartitionPairs`).
2. The exact exchangeable Dirichlet--Multinomial (Pólya-urn) sequence law (`polyaDM`), its
   nonnegativity, permutation invariance (`polyaDM_perm_invariant`), and unconditional
   normalization (`polyaDM_sum_eq_one`).
3. Paper Theorem `thm:kfg` (Section C.1--C.2, `Theorem 2` & `Corollary 2.1`): empirical product
   MLE dominance (`kfg_empiricalProductMLE_ge`), row-order invariance (`kfg_perm_invariant`),
   valid e-value expectation (`kfg_expectation_le_one`), and fixed-`N` Markov tail bounds
   (`kfg_alarm_prob_le`, `kfg_log_alarm_prob_le`).
4. Paper Lemma `lem:blocking` (Section D.1, `Lemma 6` / Blocking Lemma A3.1) and Amendment 2:
   post-shot and pre-target `F_0`-measurable blocking monotonicity (`blocking_postShot_cond_le`,
   `blocking_preTarget_F0_cond_le`), campaign bound preservation
   (`blocking_preserves_campaign_bounds`), Amendment 2 key-free `cb[0]` envelope preservation
   (`amendment2_kfEnvelope_preserves_bounds`), and an unconditional non-vacuity witness
   (`kfg_blocking_nonvacuity_witness`).
-/

namespace Papers.shor_ecdlp_f7_benchmark_2026

public section

/-! ## Section 1: Registered 6 Coarse Partitions & 36 Partition Pairs on `Fin 16` -/

/-- Number of coarse cells for each of the 6 registered partitions
`{id, h1 (>>1), h2 (>>2), h3 (>>3), l1 (&1), l2 (&3)}` of `Fin 16`. -/
@[expose] def kfgPartitionSize : Fin 6 → ℕ
  | 0 => 16
  | 1 => 8
  | 2 => 4
  | 3 => 2
  | 4 => 2
  | 5 => 4

/-- Each registered coarse partition has a strictly positive number of cells. -/
theorem kfgPartitionSize_pos (p : Fin 6) : 0 < kfgPartitionSize p := by
  fin_cases p <;> decide

/-- Each coarse cell type `Fin (kfgPartitionSize p)` is nonempty. -/
theorem kfgPartitionSize_nonempty (p : Fin 6) : Nonempty (Fin (kfgPartitionSize p)) :=
  ⟨⟨0, kfgPartitionSize_pos p⟩⟩

/-- The 6 registered coarse partitions `{id, h1, h2, h3, l1, l2}` on `Fin 16`. -/
@[expose] def kfgPartitions : (p : Fin 6) → Fin 16 → Fin (kfgPartitionSize p)
  | 0, u => u
  | 1, u => ⟨u.val / 2, by dsimp [kfgPartitionSize]; omega⟩
  | 2, u => ⟨u.val / 4, by dsimp [kfgPartitionSize]; omega⟩
  | 3, u => ⟨u.val / 8, by dsimp [kfgPartitionSize]; omega⟩
  | 4, u => ⟨u.val % 2, by dsimp [kfgPartitionSize]; omega⟩
  | 5, u => ⟨u.val % 4, by dsimp [kfgPartitionSize]; omega⟩

/-- Every registered coarse partition of `Fin 16` is surjective onto its cell type. -/
theorem kfgPartitions_surjective (p : Fin 6) : Function.Surjective (kfgPartitions p) := by
  fin_cases p
  · intro a; exact ⟨a, rfl⟩
  · intro a
    have ha : a.val < 8 := a.isLt
    refine ⟨⟨2 * a.val, by omega⟩, Fin.ext ?_⟩
    change (2 * a.val) / 2 = a.val
    omega
  · intro a
    have ha : a.val < 4 := a.isLt
    refine ⟨⟨4 * a.val, by omega⟩, Fin.ext ?_⟩
    change (4 * a.val) / 4 = a.val
    omega
  · intro a
    have ha : a.val < 2 := a.isLt
    refine ⟨⟨8 * a.val, by omega⟩, Fin.ext ?_⟩
    change (8 * a.val) / 8 = a.val
    omega
  · intro a
    have ha : a.val < 2 := a.isLt
    refine ⟨⟨a.val, by omega⟩, Fin.ext ?_⟩
    change a.val % 2 = a.val
    omega
  · intro a
    have ha : a.val < 4 := a.isLt
    refine ⟨⟨a.val, by omega⟩, Fin.ext ?_⟩
    change a.val % 4 = a.val
    omega

/-- The 36 registered coarse partition pairs `(P_u, P_v)` on `Fin 16 × Fin 16`. -/
@[expose] def kfgPartitionPairs (idx : Fin 6 × Fin 6) (x : Fin 16 × Fin 16) :
    Fin (kfgPartitionSize idx.1) × Fin (kfgPartitionSize idx.2) :=
  (kfgPartitions idx.1 x.1, kfgPartitions idx.2 x.2)

/-- The registered product family `P × P` has cardinality `36`. -/
theorem kfgPartitionPairs_card : Fintype.card (Fin 6 × Fin 6) = 36 := by
  decide

/-- Every registered coarse partition pair is surjective onto its coarse cell grid. -/
theorem kfgPartitionPairs_surjective (idx : Fin 6 × Fin 6) :
    Function.Surjective (kfgPartitionPairs idx) := by
  intro ⟨a, b⟩
  rcases kfgPartitions_surjective idx.1 a with ⟨u, hu⟩
  rcases kfgPartitions_surjective idx.2 b with ⟨v, hv⟩
  exact ⟨(u, v), Prod.ext hu hv⟩

/-! ## Section 2: Counts and Exact Exchangeable Dirichlet--Multinomial Law (`polyaDM`) -/

/-- Exact occurrence count of cell `g` in a finite sequence `xs : Fin N → G`. -/
@[expose] def kfgCount {N : ℕ} {G : Type*} [DecidableEq G]
    (g : G) (xs : Fin N → G) : ℕ :=
  (Finset.univ.filter (fun t : Fin N => xs t = g)).card

/-- Cell counts are invariant under every permutation of the `N` rows. -/
theorem kfgCount_perm {N : ℕ} {G : Type*} [DecidableEq G]
    (g : G) (xs : Fin N → G) (σ : Equiv.Perm (Fin N)) :
    kfgCount g (xs ∘ σ) = kfgCount g xs := by
  unfold kfgCount
  refine Finset.card_bij (fun t _ => σ t) ?_ ?_ ?_
  · intro t ht
    simp only [Finset.mem_filter, Finset.mem_univ, true_and, Function.comp_apply] at ht ⊢
    exact ht
  · intro t₁ _ t₂ _ h
    exact σ.injective h
  · intro t ht
    refine ⟨σ.symm t, ?_, σ.apply_symm_apply t⟩
    simp only [Finset.mem_filter, Finset.mem_univ, true_and, Function.comp_apply] at ht ⊢
    simpa only [Equiv.apply_symm_apply] using ht

/-- Cell counts over all cells sum to the sequence length `N`. -/
theorem kfgCount_sum {N : ℕ} {G : Type*} [Fintype G] [DecidableEq G]
    (xs : Fin N → G) :
    ∑ g : G, kfgCount g xs = N := by
  unfold kfgCount
  have h := Finset.card_eq_sum_card_fiberwise
    (s := (Finset.univ : Finset (Fin N))) (t := (Finset.univ : Finset G))
    (f := xs) (fun t _ => Finset.mem_univ (xs t))
  rw [Finset.card_univ, Fintype.card_fin] at h
  exact h.symm

/-- Every element occurring in `xs` has positive count. -/
theorem kfgCount_pos_of_mem {N : ℕ} {G : Type*} [DecidableEq G]
    (xs : Fin N → G) (t : Fin N) :
    0 < kfgCount (xs t) xs := by
  unfold kfgCount
  refine Finset.card_pos.mpr ⟨t, ?_⟩
  simp only [Finset.mem_filter, Finset.mem_univ, true_and]

private theorem kfgCount_cons {N : ℕ} {G : Type*} [DecidableEq G]
    (g g₀ : G) (xs : Fin N → G) :
    kfgCount g (Fin.cons (α := fun _ => G) g₀ xs) = kfgCount g xs + if g = g₀ then 1 else 0 := by
  unfold kfgCount
  let sSucc : Finset (Fin (N + 1)) :=
    (Finset.univ.filter (fun i : Fin N => xs i = g)).map ⟨Fin.succ, Fin.succ_injective N⟩
  have hdisj : Disjoint sSucc (Finset.univ.filter (fun t : Fin (N + 1) => t = 0 ∧ g₀ = g)) := by
    rw [Finset.disjoint_left]
    intro x hx hy
    simp only [sSucc, Finset.mem_map, Finset.mem_filter, Finset.mem_univ, true_and,
      Function.Embedding.coeFn_mk] at hx hy
    rcases hx with ⟨i, _, hi⟩
    exact Fin.succ_ne_zero i (hi.trans hy.1)
  have heq :
      Finset.univ.filter (fun t : Fin (N + 1) => Fin.cons (α := fun _ => G) g₀ xs t = g) =
      sSucc ∪ Finset.univ.filter (fun t : Fin (N + 1) => t = 0 ∧ g₀ = g) := by
    ext t
    refine Fin.cases ?_ ?_ t
    · simp only [sSucc, Finset.mem_filter, Finset.mem_univ, true_and, Fin.cons_zero,
        Finset.mem_union, Finset.mem_map, Function.Embedding.coeFn_mk]
      constructor
      · intro h; right; exact h
      · rintro (⟨i, _, hi⟩ | h)
        · exact absurd hi (Fin.succ_ne_zero i)
        · exact h
    · intro i
      simp only [sSucc, Finset.mem_filter, Finset.mem_univ, true_and, Fin.cons_succ,
        Finset.mem_union, Finset.mem_map, Function.Embedding.coeFn_mk]
      constructor
      · intro h; left; exact ⟨i, h, rfl⟩
      · rintro (⟨j, hj, hij⟩ | ⟨h0, _⟩)
        · rw [← Fin.succ_injective N hij]; exact hj
        · exact absurd h0 (Fin.succ_ne_zero i)
  rw [heq, Finset.card_union_of_disjoint hdisj, Finset.card_map]
  congr 1
  by_cases hgg : g = g₀
  · subst hgg
    have hfilt : Finset.univ.filter (fun t : Fin (N + 1) => t = 0 ∧ g = g) = {0} := by
      ext t
      simp only [Finset.mem_filter, Finset.mem_univ, true_and, and_true, Finset.mem_singleton]
    rw [hfilt, Finset.card_singleton, ite_eq_left rfl]
  · have hfilt : Finset.univ.filter (fun t : Fin (N + 1) => t = 0 ∧ g₀ = g) = ∅ := by
      ext t
      simp only [Finset.mem_filter, Finset.mem_univ, true_and, Finset.notMem_empty, iff_false]
      rintro ⟨_, h⟩
      exact hgg h.symm
    rw [hfilt, Finset.card_empty, ite_eq_right hgg]

/-- Exact closed-form exchangeable Dirichlet--Multinomial (Pólya-urn) sequence probability:
`polyaDM α xs = (∏_g ∏_{i < c(g)} (α_g + i)) / (∏_{k < N} (s + k))` with `s = ∑_g α_g`,
which equals `(Γ(s) / Γ(N + s)) ∏_g (Γ(c(g) + α_g) / Γ(α_g))`. -/
noncomputable def polyaDM {N : ℕ} {G : Type*} [Fintype G] [DecidableEq G]
    (α : G → ℝ) (xs : Fin N → G) : ℝ :=
  (∏ g : G, ∏ i ∈ Finset.range (kfgCount g xs), (α g + (i : ℝ))) /
    (∏ k ∈ Finset.range N, ((∑ g : G, α g) + (k : ℝ)))

/-- The Dirichlet--Multinomial sequence probability is nonnegative when `α ≥ 0`. -/
theorem polyaDM_nonneg {N : ℕ} {G : Type*} [Fintype G] [DecidableEq G]
    (α : G → ℝ) (hα : ∀ g, 0 ≤ α g) (xs : Fin N → G) :
    0 ≤ polyaDM α xs := by
  unfold polyaDM
  refine div_nonneg ?_ ?_
  · refine Finset.prod_nonneg (fun g _ => Finset.prod_nonneg (fun i _ => ?_))
    have hi : (0 : ℝ) ≤ (i : ℝ) := Nat.cast_nonneg i
    linarith [hα g]
  · refine Finset.prod_nonneg (fun k _ => ?_)
    have hs : 0 ≤ ∑ g : G, α g := Finset.sum_nonneg (fun g _ => hα g)
    have hk : (0 : ℝ) ≤ (k : ℝ) := Nat.cast_nonneg k
    linarith

/-- The Dirichlet--Multinomial sequence probability is strictly positive when `G` is nonempty
and `α > 0`. -/
theorem polyaDM_pos {N : ℕ} {G : Type*} [Fintype G] [DecidableEq G] [Nonempty G]
    (α : G → ℝ) (hα : ∀ g, 0 < α g) (xs : Fin N → G) :
    0 < polyaDM α xs := by
  unfold polyaDM
  refine div_pos ?_ ?_
  · refine Finset.prod_pos (fun g _ => Finset.prod_pos (fun i _ => ?_))
    have hi : (0 : ℝ) ≤ (i : ℝ) := Nat.cast_nonneg i
    linarith [hα g]
  · refine Finset.prod_pos (fun k _ => ?_)
    have hs : 0 < ∑ g : G, α g :=
      Finset.sum_pos (fun g _ => hα g) Finset.univ_nonempty
    have hk : (0 : ℝ) ≤ (k : ℝ) := Nat.cast_nonneg k
    linarith

/-- Exchangeability: `polyaDM` depends only on cell counts and is invariant under every
row permutation `σ : Equiv.Perm (Fin N)`. -/
theorem polyaDM_perm_invariant {N : ℕ} {G : Type*} [Fintype G] [DecidableEq G]
    (α : G → ℝ) (xs : Fin N → G) (σ : Equiv.Perm (Fin N)) :
    polyaDM α (xs ∘ σ) = polyaDM α xs := by
  unfold polyaDM
  simp only [kfgCount_perm]

private theorem polyaDM_cons {N : ℕ} {G : Type*} [Fintype G] [DecidableEq G]
    (α : G → ℝ) (g₀ : G) (xs : Fin N → G) :
    polyaDM α (Fin.cons (α := fun _ => G) g₀ xs) =
      polyaDM α xs * ((α g₀ + (kfgCount g₀ xs : ℝ)) / ((∑ g : G, α g) + (N : ℝ))) := by
  unfold polyaDM
  have hnum :
      (∏ g : G, ∏ i ∈ Finset.range (kfgCount g (Fin.cons (α := fun _ => G) g₀ xs)),
        (α g + (i : ℝ))) =
      (∏ g : G, ∏ i ∈ Finset.range (kfgCount g xs), (α g + (i : ℝ))) *
        (α g₀ + (kfgCount g₀ xs : ℝ)) := by
    rw [← Finset.mul_prod_erase Finset.univ _ (Finset.mem_univ g₀),
      ← Finset.mul_prod_erase Finset.univ
        (fun g => ∏ i ∈ Finset.range (kfgCount g xs), (α g + (i : ℝ)))
        (Finset.mem_univ g₀)]
    have herase :
        (∏ g ∈ Finset.univ.erase g₀,
          ∏ i ∈ Finset.range (kfgCount g (Fin.cons (α := fun _ => G) g₀ xs)), (α g + (i : ℝ))) =
        (∏ g ∈ Finset.univ.erase g₀,
          ∏ i ∈ Finset.range (kfgCount g xs), (α g + (i : ℝ))) := by
      refine Finset.prod_congr rfl (fun g hg => ?_)
      have hne : g ≠ g₀ := (Finset.mem_erase.mp hg).1
      rw [kfgCount_cons, ite_eq_right hne, add_zero]
    rw [herase, kfgCount_cons, ite_eq_left rfl, Finset.prod_range_succ]
    ring
  rw [hnum, Finset.prod_range_succ, mul_div_mul_comm]

/-- Normalization: `polyaDM α` sums to `1` over all length-`N` sequences `Fin N → G`. -/
theorem polyaDM_sum_eq_one {N : ℕ} {G : Type*} [Fintype G] [DecidableEq G] [Nonempty G]
    (α : G → ℝ) (hα : ∀ g, 0 < α g) :
    ∑ xs : Fin N → G, polyaDM α xs = 1 := by
  induction N with
  | zero =>
    have huniq : (Finset.univ : Finset (Fin 0 → G)) = {Fin.elim0} := by
      ext xs
      simp only [Finset.mem_univ, Finset.mem_singleton, true_iff]
      funext i
      exact i.elim0
    rw [huniq, Finset.sum_singleton]
    unfold polyaDM
    have hzero : ∀ g : G, kfgCount g (Fin.elim0 : Fin 0 → G) = 0 := by
      intro g
      unfold kfgCount
      have hempty : Finset.univ.filter (fun t : Fin 0 => Fin.elim0 t = g) = ∅ := by
        ext t; exact t.elim0
      rw [hempty, Finset.card_empty]
    simp only [hzero, Finset.range_zero, Finset.prod_empty, Finset.prod_const_one, div_one]
  | succ N ih =>
    let e : (G × (Fin N → G)) ≃ (Fin (N + 1) → G) :=
      { toFun := fun p => Fin.cons (α := fun _ => G) p.1 p.2
        invFun := fun f => (f 0, fun i => f i.succ)
        left_inv := fun ⟨g₀, xs⟩ => by
          refine Prod.ext ?_ ?_
          · simp only [Fin.cons_zero]
          · funext i; simp only [Fin.cons_succ]
        right_inv := fun f => by
          funext t
          refine Fin.cases ?_ ?_ t
          · simp only [Fin.cons_zero]
          · intro i; simp only [Fin.cons_succ] }
    rw [← Equiv.sum_comp e]
    change ∑ p : G × (Fin N → G), polyaDM α (Fin.cons (α := fun _ => G) p.1 p.2) = 1
    rw [Fintype.sum_prod_type_right]
    have hstep : ∀ xs : Fin N → G,
        ∑ g₀ : G, polyaDM α (Fin.cons (α := fun _ => G) g₀ xs) = polyaDM α xs := by
      intro xs
      have hpos : 0 < (∑ g : G, α g) + (N : ℝ) := by
        have hs : 0 < ∑ g : G, α g :=
          Finset.sum_pos (fun g _ => hα g) Finset.univ_nonempty
        have hN : (0 : ℝ) ≤ (N : ℝ) := Nat.cast_nonneg N
        linarith
      calc
        ∑ g₀ : G, polyaDM α (Fin.cons (α := fun _ => G) g₀ xs)
            = ∑ g₀ : G,
                polyaDM α xs *
                  ((α g₀ + (kfgCount g₀ xs : ℝ)) / ((∑ g : G, α g) + (N : ℝ))) := by
              refine Finset.sum_congr rfl (fun g₀ _ => polyaDM_cons α g₀ xs)
        _ = polyaDM α xs *
              ((∑ g₀ : G, (α g₀ + (kfgCount g₀ xs : ℝ))) / ((∑ g : G, α g) + (N : ℝ))) := by
              rw [← Finset.mul_sum, Finset.sum_div]
        _ = polyaDM α xs * (((∑ g : G, α g) + (N : ℝ)) / ((∑ g : G, α g) + (N : ℝ))) := by
              congr 2
              rw [Finset.sum_add_distrib]
              congr 1
              rw [← Nat.cast_sum, kfgCount_sum]
        _ = polyaDM α xs := by
              rw [div_self (ne_of_gt hpos), mul_one]
    simp only [hstep]
    exact ih

/-! ## Section 3: Theorem 2 (`thm:kfg`) — Empirical Product MLE, `KF-G`, and Validity -/

/-- Empirical product maximum-likelihood value on a coarse sequence `xs : Fin N → Ga × Gb`:
`M(c~) = ∏_{t < N} (ca~(a_t)/N) (cb~(b_t)/N)`. -/
noncomputable def kfgProductMLE {N : ℕ} {Ga Gb : Type*} [DecidableEq Ga] [DecidableEq Gb]
    (xs : Fin N → Ga × Gb) : ℝ :=
  ∏ t : Fin N,
    (((kfgCount (xs t).1 (Prod.fst ∘ xs) : ℝ) / (N : ℝ)) *
     ((kfgCount (xs t).2 (Prod.snd ∘ xs) : ℝ) / (N : ℝ)))

/-- The empirical product ML value is strictly positive for every sequence `xs`
(both at `N = 0` where the empty product is `1`, and at `N ≥ 1` since each observed cell has
count at least `1`). -/
theorem kfg_productMLE_pos {N : ℕ} {Ga Gb : Type*} [DecidableEq Ga] [DecidableEq Gb]
    (xs : Fin N → Ga × Gb) :
    0 < kfgProductMLE xs := by
  unfold kfgProductMLE
  refine Finset.prod_pos (fun t _ => ?_)
  have hN : (0 : ℝ) < (N : ℝ) := by
    exact_mod_cast (Nat.pos_of_ne_zero (Fin.pos t).ne')
  have hca : (0 : ℝ) < (kfgCount (xs t).1 (Prod.fst ∘ xs) : ℝ) := by
    exact_mod_cast kfgCount_pos_of_mem (Prod.fst ∘ xs) t
  have hcb : (0 : ℝ) < (kfgCount (xs t).2 (Prod.snd ∘ xs) : ℝ) := by
    exact_mod_cast kfgCount_pos_of_mem (Prod.snd ∘ xs) t
  exact mul_pos (div_pos hca hN) (div_pos hcb hN)

/-- Row-order invariance of the empirical product ML value `M(c~)`. -/
theorem kfg_productMLE_perm_invariant {N : ℕ} {Ga Gb : Type*} [DecidableEq Ga] [DecidableEq Gb]
    (xs : Fin N → Ga × Gb) (σ : Equiv.Perm (Fin N)) :
    kfgProductMLE (xs ∘ σ) = kfgProductMLE xs := by
  unfold kfgProductMLE
  have hfst : Prod.fst ∘ (xs ∘ σ) = (Prod.fst ∘ xs) ∘ σ := rfl
  have hsnd : Prod.snd ∘ (xs ∘ σ) = (Prod.snd ∘ xs) ∘ σ := rfl
  simp only [hfst, hsnd, Function.comp_apply, kfgCount_perm]
  exact Equiv.prod_comp σ (fun t : Fin N =>
    ((kfgCount (xs t).1 (Prod.fst ∘ xs) : ℝ) / (N : ℝ)) *
    ((kfgCount (xs t).2 (Prod.snd ∘ xs) : ℝ) / (N : ℝ)))

private theorem kfg_productMLE_coord {N : ℕ} {A : Type*} [Fintype A] [DecidableEq A]
    (as : Fin N → A) :
    (∏ t : Fin N, ((kfgCount (as t) as : ℝ) / (N : ℝ))) =
    ∏ a : A, ((kfgCount a as : ℝ) / (N : ℝ)) ^ kfgCount a as := by
  rw [← Finset.prod_fiberwise_of_maps_to
    (s := (Finset.univ : Finset (Fin N))) (t := (Finset.univ : Finset A))
    (g := as) (fun t _ => Finset.mem_univ (as t))]
  refine Finset.prod_congr rfl (fun a _ => ?_)
  have hcongr :
      (∏ t ∈ Finset.univ.filter (fun t : Fin N => as t = a),
        ((kfgCount (as t) as : ℝ) / (N : ℝ))) =
      ∏ _t ∈ Finset.univ.filter (fun t : Fin N => as t = a),
        ((kfgCount a as : ℝ) / (N : ℝ)) := by
    refine Finset.prod_congr rfl (fun t ht => ?_)
    rw [(Finset.mem_filter.mp ht).2]
  rw [hcongr, Finset.prod_const]
  rfl

/-- Count-power form of the empirical product ML value matching `THEOREM_v4_4_2.md` Section C.1:
`M(c~) = (∏_a (ca~(a)/N)^{ca~(a)}) (∏_b (cb~(b)/N)^{cb~(b)})`. -/
theorem kfg_productMLE_eq_count_prod {N : ℕ} {Ga Gb : Type*}
    [Fintype Ga] [DecidableEq Ga] [Fintype Gb] [DecidableEq Gb]
    (xs : Fin N → Ga × Gb) :
    kfgProductMLE xs =
      (∏ a : Ga, ((kfgCount a (Prod.fst ∘ xs) : ℝ) / (N : ℝ)) ^ kfgCount a (Prod.fst ∘ xs)) *
      (∏ b : Gb, ((kfgCount b (Prod.snd ∘ xs) : ℝ) / (N : ℝ)) ^ kfgCount b (Prod.snd ∘ xs)) := by
  unfold kfgProductMLE
  rw [Finset.prod_mul_distrib]
  exact congrArg₂ (· * ·)
    (kfg_productMLE_coord (Prod.fst ∘ xs))
    (kfg_productMLE_coord (Prod.snd ∘ xs))

/-- Single-coordinate Gibbs / empirical MLE inequality via `Real.log_le_sub_one_of_pos`:
for any probability distribution `p` on `A` and any sequence `as : Fin N → A`,
`∏_t p(a_t) ≤ ∏_t (c(a_t) / N)`. -/
private theorem kfg_empiricalMLE_single_ge {N : ℕ} {A : Type*} [Fintype A] [DecidableEq A]
    (p : A → ℝ) (hp_nonneg : ∀ a, 0 ≤ p a) (hp_sum : ∑ a : A, p a = 1)
    (as : Fin N → A) :
    (∏ t : Fin N, p (as t)) ≤ ∏ t : Fin N, ((kfgCount (as t) as : ℝ) / (N : ℝ)) := by
  by_cases hN0 : N = 0
  · subst hN0
    simp only [Finset.univ_eq_empty, Finset.prod_empty, le_refl]
  · have hNpos : (0 : ℝ) < (N : ℝ) := by exact_mod_cast Nat.pos_of_ne_zero hN0
    have hemp_pos : ∀ t : Fin N, 0 < (kfgCount (as t) as : ℝ) / (N : ℝ) := fun t =>
      div_pos (by exact_mod_cast kfgCount_pos_of_mem as t) hNpos
    by_cases hall : ∀ t : Fin N, 0 < p (as t)
    · have hratio_pos : ∀ t : Fin N,
          0 < p (as t) / ((kfgCount (as t) as : ℝ) / (N : ℝ)) :=
        fun t => div_pos (hall t) (hemp_pos t)
      have hlog_sum :
          ∑ t : Fin N, Real.log (p (as t) / ((kfgCount (as t) as : ℝ) / (N : ℝ))) ≤ 0 := by
        have hstep1 :
            ∑ t : Fin N, Real.log (p (as t) / ((kfgCount (as t) as : ℝ) / (N : ℝ))) ≤
            ∑ t : Fin N, (p (as t) / ((kfgCount (as t) as : ℝ) / (N : ℝ)) - 1) :=
          Finset.sum_le_sum (fun t _ => Real.log_le_sub_one_of_pos (hratio_pos t))
        have hstep2 :
            ∑ t : Fin N, (p (as t) / ((kfgCount (as t) as : ℝ) / (N : ℝ))) ≤ (N : ℝ) := by
          rw [← Finset.sum_fiberwise_of_maps_to
            (s := (Finset.univ : Finset (Fin N))) (t := (Finset.univ : Finset A))
            (g := as) (fun t _ => Finset.mem_univ (as t))]
          calc
            ∑ a : A, ∑ t ∈ Finset.univ.filter (fun t : Fin N => as t = a),
                p (as t) / ((kfgCount (as t) as : ℝ) / (N : ℝ))
                ≤ ∑ a : A, (N : ℝ) * p a := by
                  refine Finset.sum_le_sum (fun a _ => ?_)
                  have hcongr :
                      ∑ t ∈ Finset.univ.filter (fun t : Fin N => as t = a),
                        p (as t) / ((kfgCount (as t) as : ℝ) / (N : ℝ)) =
                      ∑ _t ∈ Finset.univ.filter (fun t : Fin N => as t = a),
                        p a / ((kfgCount a as : ℝ) / (N : ℝ)) := by
                    refine Finset.sum_congr rfl (fun t ht => ?_)
                    rw [(Finset.mem_filter.mp ht).2]
                  rw [hcongr, Finset.sum_const, nsmul_eq_mul]
                  change (kfgCount a as : ℝ) * (p a / ((kfgCount a as : ℝ) / (N : ℝ))) ≤
                    (N : ℝ) * p a
                  by_cases hc : kfgCount a as = 0
                  · rw [hc, Nat.cast_zero, zero_mul]
                    exact mul_nonneg (le_of_lt hNpos) (hp_nonneg a)
                  · have hcpos : (kfgCount a as : ℝ) ≠ 0 := by exact_mod_cast hc
                    have hNne : (N : ℝ) ≠ 0 := ne_of_gt hNpos
                    have heq : (kfgCount a as : ℝ) * (p a / ((kfgCount a as : ℝ) / (N : ℝ))) =
                        (N : ℝ) * p a := by
                      field_simp [hcpos, hNne]
                    rw [heq]
            _ = (N : ℝ) * ∑ a : A, p a := by rw [← Finset.mul_sum]
            _ = (N : ℝ) := by rw [hp_sum, mul_one]
        have hstep3 :
            ∑ t : Fin N, (p (as t) / ((kfgCount (as t) as : ℝ) / (N : ℝ)) - 1) ≤ 0 := by
          rw [Finset.sum_sub_distrib, Finset.sum_const, Finset.card_univ, Fintype.card_fin,
            nsmul_eq_mul, mul_one]
          linarith
        exact le_trans hstep1 hstep3
      have hprod_pos :
          0 < ∏ t : Fin N, (p (as t) / ((kfgCount (as t) as : ℝ) / (N : ℝ))) :=
        Finset.prod_pos (fun t _ => hratio_pos t)
      have hlog_prod :
          Real.log (∏ t : Fin N, (p (as t) / ((kfgCount (as t) as : ℝ) / (N : ℝ)))) ≤
            Real.log 1 := by
        rw [Real.log_prod (fun t _ => ne_of_gt (hratio_pos t)), Real.log_one]
        exact hlog_sum
      have hprod_le_one :
          (∏ t : Fin N, (p (as t) / ((kfgCount (as t) as : ℝ) / (N : ℝ)))) ≤ 1 :=
        (Real.log_le_log_iff hprod_pos zero_lt_one).mp hlog_prod
      rw [Finset.prod_div_distrib] at hprod_le_one
      have hden_pos : 0 < ∏ t : Fin N, ((kfgCount (as t) as : ℝ) / (N : ℝ)) :=
        Finset.prod_pos (fun t _ => hemp_pos t)
      exact (div_le_one hden_pos).mp hprod_le_one
    · push Not at hall
      rcases hall with ⟨t₀, ht₀⟩
      have hzero : p (as t₀) = 0 := le_antisymm ht₀ (hp_nonneg (as t₀))
      have hlhs : ∏ t : Fin N, p (as t) = 0 :=
        Finset.prod_eq_zero (Finset.mem_univ t₀) hzero
      rw [hlhs]
      exact Finset.prod_nonneg (fun t _ => le_of_lt (hemp_pos t))

/-- Gibbs' inequality / empirical product MLE dominance: for every product distribution `pa ⊗ pb`
on `Ga × Gb` and every coarse sequence `xs : Fin N → Ga × Gb`,
`∏_t pa(a_t) pb(b_t) ≤ kfgProductMLE xs`. -/
theorem kfg_empiricalProductMLE_ge {N : ℕ} {Ga Gb : Type*}
    [Fintype Ga] [DecidableEq Ga] [Fintype Gb] [DecidableEq Gb]
    (pa : Ga → ℝ) (pb : Gb → ℝ)
    (hpa_nonneg : ∀ a, 0 ≤ pa a) (hpa_sum : ∑ a : Ga, pa a = 1)
    (hpb_nonneg : ∀ b, 0 ≤ pb b) (hpb_sum : ∑ b : Gb, pb b = 1)
    (xs : Fin N → Ga × Gb) :
    (∏ t : Fin N, (pa (xs t).1 * pb (xs t).2)) ≤ kfgProductMLE xs := by
  unfold kfgProductMLE
  rw [Finset.prod_mul_distrib, Finset.prod_mul_distrib]
  have ha := kfg_empiricalMLE_single_ge pa hpa_nonneg hpa_sum (Prod.fst ∘ xs)
  have hb := kfg_empiricalMLE_single_ge pb hpb_nonneg hpb_sum (Prod.snd ∘ xs)
  exact mul_le_mul ha hb
    (Finset.prod_nonneg (fun t _ => hpb_nonneg (xs t).2))
    (Finset.prod_nonneg (fun t _ => by
      have h1 : (0 : ℝ) ≤ (kfgCount (xs t).1 (Prod.fst ∘ xs) : ℝ) := Nat.cast_nonneg _
      have h2 : (0 : ℝ) ≤ (N : ℝ) := Nat.cast_nonneg _
      exact div_nonneg h1 h2))

/-- Sequence probability under i.i.d. draws from a product law `pa ⊗ pb`. -/
@[expose] def kfgProductSeqProb {N : ℕ} {X Y : Type*}
    (pa : X → ℝ) (pb : Y → ℝ) (xs : Fin N → X × Y) : ℝ :=
  ∏ t : Fin N, (pa (xs t).1 * pb (xs t).2)

/-- Nonnegativity of the i.i.d. product-law sequence weight. -/
theorem kfgProductSeqProb_nonneg {N : ℕ} {X Y : Type*}
    (pa : X → ℝ) (pb : Y → ℝ)
    (hpa : ∀ x, 0 ≤ pa x) (hpb : ∀ y, 0 ≤ pb y)
    (xs : Fin N → X × Y) :
    0 ≤ kfgProductSeqProb pa pb xs :=
  Finset.prod_nonneg (fun t _ => mul_nonneg (hpa (xs t).1) (hpb (xs t).2))

/-- Push-forward of a discrete law `p` on `X` through a coarse partition `P : X → G`. -/
@[expose] def kfgPushforward {X G : Type*} [Fintype X] [DecidableEq G]
    (P : X → G) (p : X → ℝ) (g : G) : ℝ :=
  ∑ x : X, if P x = g then p x else 0

/-- Push-forward preserves nonnegativity. -/
theorem kfgPushforward_nonneg {X G : Type*} [Fintype X] [DecidableEq G]
    (P : X → G) (p : X → ℝ) (hp : ∀ x, 0 ≤ p x) (g : G) :
    0 ≤ kfgPushforward P p g :=
  Finset.sum_nonneg (fun x _ => by split_ifs <;> [exact hp x; exact le_rfl])

/-- Push-forward preserves total mass `1`. -/
theorem kfgPushforward_sum_eq_one {X G : Type*} [Fintype X] [Fintype G] [DecidableEq G]
    (P : X → G) (p : X → ℝ) (hp : ∑ x : X, p x = 1) :
    ∑ g : G, kfgPushforward P p g = 1 := by
  unfold kfgPushforward
  rw [Finset.sum_comm]
  have hinner : ∀ x : X, (∑ g : G, if P x = g then p x else 0) = p x := by
    intro x
    simp only [Finset.sum_ite_eq, Finset.mem_univ, ↓reduceIte]
  simp only [hinner]
  exact hp

/-- Push-forward of a strictly positive law through a surjective partition is strictly positive. -/
theorem kfgPushforward_pos_of_surjective {X G : Type*} [Fintype X] [DecidableEq G]
    (P : X → G) (hsurj : Function.Surjective P) (p : X → ℝ) (hp : ∀ x, 0 < p x) (g : G) :
    0 < kfgPushforward P p g := by
  rcases hsurj g with ⟨x₀, hx₀⟩
  unfold kfgPushforward
  refine Finset.sum_pos' (fun x _ => by split_ifs <;> [exact le_of_lt (hp x); exact le_rfl]) ?_
  refine ⟨x₀, Finset.mem_univ x₀, ?_⟩
  rw [ite_eq_left hx₀]
  exact hp x₀

/-- Fixed concentration push-forward prior `α~(a, b) = s * ∑_{(u, v) ↦ (a, b)} P_ref(u, v)` for
each of the 36 registered partition pairs. -/
noncomputable def kfgRefPrior (s : ℝ) (Pref : Fin 16 × Fin 16 → ℝ) (idx : Fin 6 × Fin 6) :
    Fin (kfgPartitionSize idx.1) × Fin (kfgPartitionSize idx.2) → ℝ :=
  fun g => s * kfgPushforward (kfgPartitionPairs idx) Pref g

/-- For positive concentration `s > 0` and strictly positive reference law `Pref`, the
push-forward prior `kfgRefPrior s Pref idx` is strictly positive on every coarse cell. -/
theorem kfgRefPrior_pos (s : ℝ) (hs : 0 < s) (Pref : Fin 16 × Fin 16 → ℝ)
    (hPref : ∀ x, 0 < Pref x) (idx : Fin 6 × Fin 6)
    (g : Fin (kfgPartitionSize idx.1) × Fin (kfgPartitionSize idx.2)) :
    0 < kfgRefPrior s Pref idx g :=
  mul_pos hs (kfgPushforward_pos_of_surjective (kfgPartitionPairs idx)
    (kfgPartitionPairs_surjective idx) Pref hPref g)

/-- Component `KF-G` e-value `Q_{P_u P_v}(x~) / M_{P_u P_v}(c~)` for one partition pair. -/
noncomputable def kfgComponentEValue {N : ℕ} {X Y Ga Gb : Type*}
    [Fintype Ga] [DecidableEq Ga] [Fintype Gb] [DecidableEq Gb]
    (Pu : X → Ga) (Pv : Y → Gb) (α : Ga × Gb → ℝ) (xs : Fin N → X × Y) : ℝ :=
  polyaDM α (fun t => (Pu (xs t).1, Pv (xs t).2)) /
    kfgProductMLE (fun t => (Pu (xs t).1, Pv (xs t).2))

/-- Component `KF-G` e-value is strictly positive when coarse types are nonempty and `α > 0`. -/
theorem kfgComponentEValue_pos {N : ℕ} {X Y Ga Gb : Type*}
    [Fintype Ga] [DecidableEq Ga] [Nonempty Ga]
    [Fintype Gb] [DecidableEq Gb] [Nonempty Gb]
    (Pu : X → Ga) (Pv : Y → Gb) (α : Ga × Gb → ℝ) (hα : ∀ g, 0 < α g)
    (xs : Fin N → X × Y) :
    0 < kfgComponentEValue Pu Pv α xs :=
  div_pos (polyaDM_pos α hα _) (kfg_productMLE_pos _)

/-- Row-order invariance of each component `KF-G` e-value. -/
theorem kfgComponentEValue_perm_invariant {N : ℕ} {X Y Ga Gb : Type*}
    [Fintype Ga] [DecidableEq Ga] [Fintype Gb] [DecidableEq Gb]
    (Pu : X → Ga) (Pv : Y → Gb) (α : Ga × Gb → ℝ)
    (xs : Fin N → X × Y) (σ : Equiv.Perm (Fin N)) :
    kfgComponentEValue Pu Pv α (xs ∘ σ) = kfgComponentEValue Pu Pv α xs := by
  unfold kfgComponentEValue
  have hcomp :
      (fun t => (Pu ((xs ∘ σ) t).1, Pv ((xs ∘ σ) t).2)) =
      (fun t => (Pu (xs t).1, Pv (xs t).2)) ∘ σ := rfl
  rw [hcomp, polyaDM_perm_invariant, kfg_productMLE_perm_invariant]

/-- General family-averaged `KF-G` e-value over any finite nonempty index set `ι` of
coarse partition pairs `(Pu k, Pv k)` with fixed prior parameters `α k`. -/
noncomputable def kfgFamilyEValue {N : ℕ} {X Y ι : Type*} [Fintype ι]
    {Ga Gb : ι → Type*}
    [∀ k, Fintype (Ga k)] [∀ k, DecidableEq (Ga k)]
    [∀ k, Fintype (Gb k)] [∀ k, DecidableEq (Gb k)]
    (Pu : ∀ k, X → Ga k) (Pv : ∀ k, Y → Gb k)
    (α : ∀ k, Ga k × Gb k → ℝ) (xs : Fin N → X × Y) : ℝ :=
  (1 / (Fintype.card ι : ℝ)) * ∑ k : ι, kfgComponentEValue (Pu k) (Pv k) (α k) xs

/-- Row-order invariance of the general family-averaged `KF-G` e-value. -/
theorem kfgFamily_perm_invariant {N : ℕ} {X Y ι : Type*} [Fintype ι]
    {Ga Gb : ι → Type*}
    [∀ k, Fintype (Ga k)] [∀ k, DecidableEq (Ga k)]
    [∀ k, Fintype (Gb k)] [∀ k, DecidableEq (Gb k)]
    (Pu : ∀ k, X → Ga k) (Pv : ∀ k, Y → Gb k)
    (α : ∀ k, Ga k × Gb k → ℝ)
    (xs : Fin N → X × Y) (σ : Equiv.Perm (Fin N)) :
    kfgFamilyEValue Pu Pv α (xs ∘ σ) = kfgFamilyEValue Pu Pv α xs := by
  unfold kfgFamilyEValue
  congr 1
  refine Finset.sum_congr rfl (fun k _ =>
    kfgComponentEValue_perm_invariant (Pu k) (Pv k) (α k) xs σ)

/-- Full split-free exchangeable `KF-G` e-value averaged over all 36 registered partition pairs:
`G_N = (1 / 36) ∑_{(P_u, P_v)} Q_{P_u P_v} / M_{P_u P_v}`. -/
noncomputable def kfgEValue {N : ℕ}
    (α : ∀ idx : Fin 6 × Fin 6,
      Fin (kfgPartitionSize idx.1) × Fin (kfgPartitionSize idx.2) → ℝ)
    (xs : Fin N → Fin 16 × Fin 16) : ℝ :=
  (1 / 36 : ℝ) * ∑ idx : Fin 6 × Fin 6,
    kfgComponentEValue (kfgPartitions idx.1) (kfgPartitions idx.2) (α idx) xs

/-- `kfgEValue` is the exact instantiation of `kfgFamilyEValue` at the 36 registered pairs. -/
theorem kfgEValue_eq_family {N : ℕ}
    (α : ∀ idx : Fin 6 × Fin 6,
      Fin (kfgPartitionSize idx.1) × Fin (kfgPartitionSize idx.2) → ℝ)
    (xs : Fin N → Fin 16 × Fin 16) :
    kfgEValue α xs =
      kfgFamilyEValue (fun idx : Fin 6 × Fin 6 => kfgPartitions idx.1)
        (fun idx : Fin 6 × Fin 6 => kfgPartitions idx.2) α xs := by
  unfold kfgEValue kfgFamilyEValue
  rw [kfgPartitionPairs_card]
  norm_num

/-- `G_N > 0` whenever every coarse prior parameter is strictly positive. -/
theorem kfgEValue_pos {N : ℕ}
    (α : ∀ idx : Fin 6 × Fin 6,
      Fin (kfgPartitionSize idx.1) × Fin (kfgPartitionSize idx.2) → ℝ)
    (hα : ∀ idx g, 0 < α idx g)
    (xs : Fin N → Fin 16 × Fin 16) :
    0 < kfgEValue α xs := by
  unfold kfgEValue
  refine mul_pos (by norm_num) ?_
  refine Finset.sum_pos (fun idx _ => ?_) Finset.univ_nonempty
  have : Nonempty (Fin (kfgPartitionSize idx.1)) := kfgPartitionSize_nonempty idx.1
  have : Nonempty (Fin (kfgPartitionSize idx.2)) := kfgPartitionSize_nonempty idx.2
  exact kfgComponentEValue_pos (kfgPartitions idx.1) (kfgPartitions idx.2) (α idx) (hα idx) xs

/-- **Corollary 2.1 (Row-order invariance of `KF-G`)**: `G_N` is invariant under every
permutation `σ : Equiv.Perm (Fin N)` of the `N` rows. -/
theorem kfg_perm_invariant {N : ℕ}
    (α : ∀ idx : Fin 6 × Fin 6,
      Fin (kfgPartitionSize idx.1) × Fin (kfgPartitionSize idx.2) → ℝ)
    (xs : Fin N → Fin 16 × Fin 16) (σ : Equiv.Perm (Fin N)) :
    kfgEValue α (xs ∘ σ) = kfgEValue α xs := by
  unfold kfgEValue
  congr 1
  refine Finset.sum_congr rfl (fun idx _ =>
    kfgComponentEValue_perm_invariant (kfgPartitions idx.1) (kfgPartitions idx.2) (α idx) xs σ)

private theorem kfg_prod_ite_zero {ι : Type*} [Fintype ι]
    (P : ι → Prop) [DecidablePred P] (f : ι → ℝ) :
    (∏ i : ι, if P i then f i else 0) = if ∀ i : ι, P i then ∏ i : ι, f i else 0 := by
  by_cases hall : ∀ i : ι, P i
  · rw [ite_eq_left hall]
    refine Finset.prod_congr rfl (fun i _ => ite_eq_left (hall i))
  · rw [ite_eq_right hall]
    push Not at hall
    rcases hall with ⟨i₀, hi₀⟩
    refine Finset.prod_eq_zero (Finset.mem_univ i₀) ?_
    rw [ite_eq_right hi₀]

/-- Push-forward identity for i.i.d. product laws: coarsening `(u_t, v_t)` by `(P_u, P_v)`
pushes forward the product law `p_a ⊗ p_b` to `(P_u)_* p_a ⊗ (P_v)_* p_b`. -/
private theorem kfg_productSeq_pushforward {N : ℕ} {X Y Ga Gb : Type*}
    [Fintype X] [Fintype Y] [Fintype Ga] [DecidableEq Ga] [Fintype Gb] [DecidableEq Gb]
    (Pu : X → Ga) (Pv : Y → Gb) (pa : X → ℝ) (pb : Y → ℝ)
    (F : (Fin N → Ga × Gb) → ℝ) :
    (∑ xs : Fin N → X × Y,
      kfgProductSeqProb pa pb xs * F (fun t => (Pu (xs t).1, Pv (xs t).2))) =
    ∑ ys : Fin N → Ga × Gb,
      kfgProductSeqProb (kfgPushforward Pu pa) (kfgPushforward Pv pb) ys * F ys := by
  let Φ : (Fin N → X × Y) → (Fin N → Ga × Gb) :=
    fun xs t => (Pu (xs t).1, Pv (xs t).2)
  rw [← Finset.sum_fiberwise_of_maps_to
    (s := (Finset.univ : Finset (Fin N → X × Y)))
    (t := (Finset.univ : Finset (Fin N → Ga × Gb)))
    (g := Φ) (fun xs _ => Finset.mem_univ (Φ xs))]
  refine Finset.sum_congr rfl (fun ys _ => ?_)
  have hcongr :
      (∑ xs ∈ Finset.univ.filter (fun xs => Φ xs = ys),
        kfgProductSeqProb pa pb xs * F (Φ xs)) =
      (∑ xs ∈ Finset.univ.filter (fun xs => Φ xs = ys),
        kfgProductSeqProb pa pb xs) * F ys := by
    rw [Finset.sum_mul]
    refine Finset.sum_congr rfl (fun xs hxs => ?_)
    rw [(Finset.mem_filter.mp hxs).2]
  rw [hcongr]
  congr 1
  rw [Finset.sum_filter]
  have hterm : ∀ xs : Fin N → X × Y,
      (if Φ xs = ys then kfgProductSeqProb pa pb xs else 0) =
      ∏ t : Fin N,
        (if Pu (xs t).1 = (ys t).1 ∧ Pv (xs t).2 = (ys t).2 then
          pa (xs t).1 * pb (xs t).2 else 0) := by
    intro xs
    rw [kfg_prod_ite_zero]
    have hiff : Φ xs = ys ↔ ∀ t : Fin N, Pu (xs t).1 = (ys t).1 ∧ Pv (xs t).2 = (ys t).2 := by
      constructor
      · intro h t
        have ht := congr_fun h t
        exact ⟨congr_arg Prod.fst ht, congr_arg Prod.snd ht⟩
      · intro h
        funext t
        exact Prod.ext (h t).1 (h t).2
    by_cases h : Φ xs = ys
    · rw [ite_eq_left h, ite_eq_left (hiff.mp h)]
      rfl
    · rw [ite_eq_right h, ite_eq_right (fun hall => h (hiff.mpr hall))]
  simp only [hterm]
  rw [← Fintype.prod_sum
    (fun t (xy : X × Y) =>
      if Pu xy.1 = (ys t).1 ∧ Pv xy.2 = (ys t).2 then pa xy.1 * pb xy.2 else 0)]
  unfold kfgProductSeqProb kfgPushforward
  refine Finset.prod_congr rfl (fun t _ => ?_)
  rw [Fintype.sum_prod_type]
  have hmul : ∀ x : X, ∀ y : Y,
      (if Pu x = (ys t).1 ∧ Pv y = (ys t).2 then pa x * pb y else 0) =
      (if Pu x = (ys t).1 then pa x else 0) * (if Pv y = (ys t).2 then pb y else 0) := by
    intro x y
    by_cases hx : Pu x = (ys t).1 <;> by_cases hy : Pv y = (ys t).2 <;> simp [hx, hy]
  simp only [hmul]
  rw [Finset.sum_mul_sum]

/-- Component e-value validity: under any i.i.d. product law `p_a ⊗ p_b`, the expectation of
each Dirichlet--Multinomial component `Q_{P_u P_v} / M_{P_u P_v}` is at most `1`. -/
theorem kfg_component_expectation_le_one {N : ℕ} {X Y Ga Gb : Type*}
    [Fintype X] [Fintype Y]
    [Fintype Ga] [DecidableEq Ga] [Nonempty Ga]
    [Fintype Gb] [DecidableEq Gb] [Nonempty Gb]
    (Pu : X → Ga) (Pv : Y → Gb)
    (α : Ga × Gb → ℝ) (hα : ∀ g, 0 < α g)
    (pa : X → ℝ) (pb : Y → ℝ)
    (hpa_nonneg : ∀ x, 0 ≤ pa x) (hpa_sum : ∑ x : X, pa x = 1)
    (hpb_nonneg : ∀ y, 0 ≤ pb y) (hpb_sum : ∑ y : Y, pb y = 1) :
    (∑ xs : Fin N → X × Y,
      kfgProductSeqProb pa pb xs * kfgComponentEValue Pu Pv α xs) ≤ 1 := by
  unfold kfgComponentEValue
  rw [kfg_productSeq_pushforward Pu Pv pa pb (fun ys => polyaDM α ys / kfgProductMLE ys)]
  have hpta_nonneg : ∀ a, 0 ≤ kfgPushforward Pu pa a :=
    kfgPushforward_nonneg Pu pa hpa_nonneg
  have hpta_sum : ∑ a : Ga, kfgPushforward Pu pa a = 1 :=
    kfgPushforward_sum_eq_one Pu pa hpa_sum
  have hptb_nonneg : ∀ b, 0 ≤ kfgPushforward Pv pb b :=
    kfgPushforward_nonneg Pv pb hpb_nonneg
  have hptb_sum : ∑ b : Gb, kfgPushforward Pv pb b = 1 :=
    kfgPushforward_sum_eq_one Pv pb hpb_sum
  calc
    ∑ ys : Fin N → Ga × Gb,
        kfgProductSeqProb (kfgPushforward Pu pa) (kfgPushforward Pv pb) ys *
          (polyaDM α ys / kfgProductMLE ys)
        ≤ ∑ ys : Fin N → Ga × Gb, polyaDM α ys := by
          refine Finset.sum_le_sum (fun ys _ => ?_)
          have hmle_pos : 0 < kfgProductMLE ys := kfg_productMLE_pos ys
          have hseq_le :
              kfgProductSeqProb (kfgPushforward Pu pa) (kfgPushforward Pv pb) ys ≤
                kfgProductMLE ys :=
            kfg_empiricalProductMLE_ge
              (kfgPushforward Pu pa) (kfgPushforward Pv pb)
              hpta_nonneg hpta_sum hptb_nonneg hptb_sum ys
          have hdm_nonneg : 0 ≤ polyaDM α ys :=
            polyaDM_nonneg α (fun g => le_of_lt (hα g)) ys
          have hdiv_le :
              kfgProductSeqProb (kfgPushforward Pu pa) (kfgPushforward Pv pb) ys /
                kfgProductMLE ys ≤ 1 :=
            (div_le_one hmle_pos).mpr hseq_le
          calc
            kfgProductSeqProb (kfgPushforward Pu pa) (kfgPushforward Pv pb) ys *
                (polyaDM α ys / kfgProductMLE ys)
                = (kfgProductSeqProb (kfgPushforward Pu pa) (kfgPushforward Pv pb) ys /
                    kfgProductMLE ys) * polyaDM α ys := by ring
            _ ≤ 1 * polyaDM α ys := mul_le_mul_of_nonneg_right hdiv_le hdm_nonneg
            _ = polyaDM α ys := one_mul _
    _ = 1 := polyaDM_sum_eq_one α hα

/-- General family-averaged `KF-G` expectation bound: for any finite nonempty family of
partition pairs `(Pu k, Pv k)` with fixed positive priors `α k`, under any i.i.d. product
law `p_a ⊗ p_b`, `𝔼[kfgFamilyEValue Pu Pv α] ≤ 1`. -/
theorem kfgFamily_expectation_le_one {N : ℕ} {X Y ι : Type*}
    [Fintype X] [Fintype Y] [Fintype ι] [Nonempty ι]
    {Ga Gb : ι → Type*}
    [∀ k, Fintype (Ga k)] [∀ k, DecidableEq (Ga k)] [∀ k, Nonempty (Ga k)]
    [∀ k, Fintype (Gb k)] [∀ k, DecidableEq (Gb k)] [∀ k, Nonempty (Gb k)]
    (Pu : ∀ k, X → Ga k) (Pv : ∀ k, Y → Gb k)
    (α : ∀ k, Ga k × Gb k → ℝ) (hα : ∀ k g, 0 < α k g)
    (pa : X → ℝ) (pb : Y → ℝ)
    (hpa_nonneg : ∀ x, 0 ≤ pa x) (hpa_sum : ∑ x : X, pa x = 1)
    (hpb_nonneg : ∀ y, 0 ≤ pb y) (hpb_sum : ∑ y : Y, pb y = 1) :
    (∑ xs : Fin N → X × Y,
      kfgProductSeqProb pa pb xs * kfgFamilyEValue Pu Pv α xs) ≤ 1 := by
  unfold kfgFamilyEValue
  have hrewrite :
      (∑ xs : Fin N → X × Y,
        kfgProductSeqProb pa pb xs *
          ((1 / (Fintype.card ι : ℝ)) *
            ∑ k : ι, kfgComponentEValue (Pu k) (Pv k) (α k) xs)) =
      (1 / (Fintype.card ι : ℝ)) * ∑ k : ι,
        ∑ xs : Fin N → X × Y,
          kfgProductSeqProb pa pb xs * kfgComponentEValue (Pu k) (Pv k) (α k) xs := by
    have h1 : ∀ xs : Fin N → X × Y,
        kfgProductSeqProb pa pb xs *
          ((1 / (Fintype.card ι : ℝ)) *
            ∑ k : ι, kfgComponentEValue (Pu k) (Pv k) (α k) xs) =
        (1 / (Fintype.card ι : ℝ)) * ∑ k : ι,
          kfgProductSeqProb pa pb xs * kfgComponentEValue (Pu k) (Pv k) (α k) xs := by
      intro xs
      rw [← mul_assoc, mul_comm (kfgProductSeqProb pa pb xs) (1 / (Fintype.card ι : ℝ)),
        mul_assoc, Finset.mul_sum]
    simp only [h1]
    rw [← Finset.mul_sum, Finset.sum_comm]
  rw [hrewrite]
  have hcard_pos : (0 : ℝ) < (Fintype.card ι : ℝ) := by
    exact_mod_cast Fintype.card_pos (α := ι)
  have hsum :
      (∑ k : ι, ∑ xs : Fin N → X × Y,
          kfgProductSeqProb pa pb xs * kfgComponentEValue (Pu k) (Pv k) (α k) xs) ≤
      (Fintype.card ι : ℝ) := by
    calc
      (∑ k : ι, ∑ xs : Fin N → X × Y,
          kfgProductSeqProb pa pb xs * kfgComponentEValue (Pu k) (Pv k) (α k) xs)
          ≤ ∑ _k : ι, (1 : ℝ) :=
            Finset.sum_le_sum (fun k _ =>
              kfg_component_expectation_le_one (Pu k) (Pv k) (α k) (hα k)
                pa pb hpa_nonneg hpa_sum hpb_nonneg hpb_sum)
      _ = (Fintype.card ι : ℝ) := by
            rw [Finset.sum_const, Finset.card_univ, nsmul_eq_mul, mul_one]
  calc
    (1 / (Fintype.card ι : ℝ)) *
        ∑ k : ι, ∑ xs : Fin N → X × Y,
          kfgProductSeqProb pa pb xs * kfgComponentEValue (Pu k) (Pv k) (α k) xs
        ≤ (1 / (Fintype.card ι : ℝ)) * (Fintype.card ι : ℝ) :=
          mul_le_mul_of_nonneg_left hsum (div_nonneg zero_le_one (le_of_lt hcard_pos))
    _ = 1 := one_div_mul_cancel (ne_of_gt hcard_pos)

/-- **Theorem 2 (`thm:kfg`, part (ii))**: under any i.i.d. product law `p_a ⊗ p_b` on
`Fin 16 × Fin 16`, the split-free exchangeable `KF-G` e-value satisfies `𝔼[G_N] ≤ 1`. -/
theorem kfg_expectation_le_one {N : ℕ}
    (α : ∀ idx : Fin 6 × Fin 6,
      Fin (kfgPartitionSize idx.1) × Fin (kfgPartitionSize idx.2) → ℝ)
    (hα : ∀ idx g, 0 < α idx g)
    (pa pb : Fin 16 → ℝ)
    (hpa_nonneg : ∀ u, 0 ≤ pa u) (hpa_sum : ∑ u : Fin 16, pa u = 1)
    (hpb_nonneg : ∀ v, 0 ≤ pb v) (hpb_sum : ∑ v : Fin 16, pb v = 1) :
    (∑ xs : Fin N → Fin 16 × Fin 16, kfgProductSeqProb pa pb xs * kfgEValue α xs) ≤ 1 := by
  have : ∀ idx : Fin 6 × Fin 6, Nonempty (Fin (kfgPartitionSize idx.1)) :=
    fun idx => kfgPartitionSize_nonempty idx.1
  have : ∀ idx : Fin 6 × Fin 6, Nonempty (Fin (kfgPartitionSize idx.2)) :=
    fun idx => kfgPartitionSize_nonempty idx.2
  simp only [kfgEValue_eq_family]
  exact kfgFamily_expectation_le_one
    (fun idx : Fin 6 × Fin 6 => kfgPartitions idx.1)
    (fun idx : Fin 6 × Fin 6 => kfgPartitions idx.2)
    α hα pa pb hpa_nonneg hpa_sum hpb_nonneg hpb_sum

/-- **Theorem 2 (`thm:kfg`, Markov tail bound)**: for any `α_KF > 0`, under any i.i.d. product
law `p_a ⊗ p_b`, `ℙ(G_N ≥ 1 / α_KF) ≤ α_KF`. -/
theorem kfg_alarm_prob_le {N : ℕ}
    (α : ∀ idx : Fin 6 × Fin 6,
      Fin (kfgPartitionSize idx.1) × Fin (kfgPartitionSize idx.2) → ℝ)
    (hα : ∀ idx g, 0 < α idx g)
    (pa pb : Fin 16 → ℝ)
    (hpa_nonneg : ∀ u, 0 ≤ pa u) (hpa_sum : ∑ u : Fin 16, pa u = 1)
    (hpb_nonneg : ∀ v, 0 ≤ pb v) (hpb_sum : ∑ v : Fin 16, pb v = 1)
    (α_KF : ℝ) (hαKF : 0 < α_KF) :
    (∑ xs : Fin N → Fin 16 × Fin 16,
      if 1 / α_KF ≤ kfgEValue α xs then kfgProductSeqProb pa pb xs else 0) ≤ α_KF := by
  have hmarkov :
      (1 / α_KF) *
        (∑ xs : Fin N → Fin 16 × Fin 16,
          if 1 / α_KF ≤ kfgEValue α xs then kfgProductSeqProb pa pb xs else 0) ≤
      ∑ xs : Fin N → Fin 16 × Fin 16,
        kfgProductSeqProb pa pb xs * kfgEValue α xs := by
    rw [Finset.mul_sum]
    refine Finset.sum_le_sum (fun xs _ => ?_)
    have hw : 0 ≤ kfgProductSeqProb pa pb xs :=
      kfgProductSeqProb_nonneg pa pb hpa_nonneg hpb_nonneg xs
    have hG : 0 ≤ kfgEValue α xs := le_of_lt (kfgEValue_pos α hα xs)
    by_cases h : 1 / α_KF ≤ kfgEValue α xs
    · rw [ite_eq_left h]
      calc
        1 / α_KF * kfgProductSeqProb pa pb xs
            = kfgProductSeqProb pa pb xs * (1 / α_KF) := mul_comm _ _
        _ ≤ kfgProductSeqProb pa pb xs * kfgEValue α xs :=
            mul_le_mul_of_nonneg_left h hw
    · rw [ite_eq_right h, mul_zero]
      exact mul_nonneg hw hG
  have hexp := kfg_expectation_le_one (N := N) α hα pa pb hpa_nonneg hpa_sum hpb_nonneg hpb_sum
  have hprod :
      (1 / α_KF) *
        (∑ xs : Fin N → Fin 16 × Fin 16,
          if 1 / α_KF ≤ kfgEValue α xs then kfgProductSeqProb pa pb xs else 0) ≤ 1 :=
    le_trans hmarkov hexp
  have hmul := mul_le_mul_of_nonneg_left hprod (le_of_lt hαKF)
  have hne : α_KF ≠ 0 := ne_of_gt hαKF
  have hcancel :
      α_KF * ((1 / α_KF) *
        (∑ xs : Fin N → Fin 16 × Fin 16,
          if 1 / α_KF ≤ kfgEValue α xs then kfgProductSeqProb pa pb xs else 0)) =
      ∑ xs : Fin N → Fin 16 × Fin 16,
        if 1 / α_KF ≤ kfgEValue α xs then kfgProductSeqProb pa pb xs else 0 := by
    field_simp [hne]
  rw [hcancel, mul_one] at hmul
  exact hmul

/-- **Theorem 2 (`thm:kfg`, part (iii) log-scale alarm bound)**: for any `α_KF > 0`, under any
i.i.d. product law `p_a ⊗ p_b`, `ℙ(log G_N ≥ log(1 / α_KF)) ≤ α_KF`. -/
theorem kfg_log_alarm_prob_le {N : ℕ}
    (α : ∀ idx : Fin 6 × Fin 6,
      Fin (kfgPartitionSize idx.1) × Fin (kfgPartitionSize idx.2) → ℝ)
    (hα : ∀ idx g, 0 < α idx g)
    (pa pb : Fin 16 → ℝ)
    (hpa_nonneg : ∀ u, 0 ≤ pa u) (hpa_sum : ∑ u : Fin 16, pa u = 1)
    (hpb_nonneg : ∀ v, 0 ≤ pb v) (hpb_sum : ∑ v : Fin 16, pb v = 1)
    (α_KF : ℝ) (hαKF : 0 < α_KF) :
    (∑ xs : Fin N → Fin 16 × Fin 16,
      if Real.log (1 / α_KF) ≤ Real.log (kfgEValue α xs)
      then kfgProductSeqProb pa pb xs else 0) ≤ α_KF := by
  have hinv_pos : 0 < 1 / α_KF := div_pos zero_lt_one hαKF
  have heq :
      (∑ xs : Fin N → Fin 16 × Fin 16,
        if Real.log (1 / α_KF) ≤ Real.log (kfgEValue α xs)
        then kfgProductSeqProb pa pb xs else 0) =
      ∑ xs : Fin N → Fin 16 × Fin 16,
        if 1 / α_KF ≤ kfgEValue α xs then kfgProductSeqProb pa pb xs else 0 := by
    refine Finset.sum_congr rfl (fun xs _ => ?_)
    have hG_pos : 0 < kfgEValue α xs := kfgEValue_pos α hα xs
    simp only [Real.log_le_log_iff hinv_pos hG_pos]
  rw [heq]
  exact kfg_alarm_prob_le α hα pa pb hpa_nonneg hpa_sum hpb_nonneg hpb_sum α_KF hαKF

/-! ## Section 4: Lemma 2 (`lem:blocking`) — Blocking Monotonicity & Amendment 2 -/

/-- Event probability on a finite weighted probability space `(Ω, w)`. -/
noncomputable def blockingProb {Ω : Type*} [Fintype Ω] (w : Ω → ℝ) (E : Ω → Prop) : ℝ :=
  ∑ ω : Ω, by classical exact if E ω then w ω else 0

/-- Total weight of conditioning cell `{ω : G ω = g}`. -/
noncomputable def blockingCellMass {Ω ι : Type*} [Fintype Ω]
    (w : Ω → ℝ) (G : Ω → ι) (g : ι) : ℝ :=
  blockingProb w (fun ω => G ω = g)

/-- Conditional probability `ℙ(E | G = g) = ℙ(E ∧ G = g) / ℙ(G = g)`. -/
noncomputable def blockingCondProb {Ω ι : Type*} [Fintype Ω]
    (w : Ω → ℝ) (G : Ω → ι) (E : Ω → Prop) (g : ι) : ℝ :=
  blockingProb w (fun ω => E ω ∧ G ω = g) / blockingCellMass w G g

/-- Monotonicity of event probability under event implication `E₁ ⊆ E₂`. -/
theorem blockingProb_mono {Ω : Type*} [Fintype Ω] (w : Ω → ℝ) (hw : ∀ ω, 0 ≤ w ω)
    (E₁ E₂ : Ω → Prop) (himp : ∀ ω, E₁ ω → E₂ ω) :
    blockingProb w E₁ ≤ blockingProb w E₂ := by
  classical
  unfold blockingProb
  refine Finset.sum_le_sum (fun ω _ => ?_)
  by_cases h1 : E₁ ω
  · rw [ite_eq_left h1, ite_eq_left (himp ω h1)]
  · rw [ite_eq_right h1]
    split_ifs
    · exact hw ω
    · exact le_rfl

private theorem blockingProb_eq_sum_image {Ω ι : Type*} [Fintype Ω] [DecidableEq ι]
    (w : Ω → ℝ) (G : Ω → ι) (E : Ω → Prop) :
    blockingProb w E = ∑ g ∈ Finset.univ.image G, blockingProb w (fun ω => E ω ∧ G ω = g) := by
  classical
  unfold blockingProb
  rw [Finset.sum_comm]
  refine Finset.sum_congr rfl (fun ω _ => ?_)
  by_cases hE : E ω
  · have hmem : G ω ∈ Finset.univ.image G := Finset.mem_image_of_mem G (Finset.mem_univ ω)
    simp only [hE, true_and, Finset.sum_ite_eq, hmem, ↓reduceIte]
  · simp only [hE, false_and, ite_false, Finset.sum_const_zero]

/-- Law of total probability across a finite conditioning partition `G : Ω → ι`. -/
theorem blockingProb_eq_sum_cells {Ω ι : Type*} [Fintype Ω] [Fintype ι]
    (w : Ω → ℝ) (G : Ω → ι) (E : Ω → Prop) :
    blockingProb w E = ∑ g : ι, blockingProb w (fun ω => E ω ∧ G ω = g) := by
  classical
  unfold blockingProb
  rw [Finset.sum_comm]
  refine Finset.sum_congr rfl (fun ω _ => ?_)
  by_cases hE : E ω
  · simp only [hE, true_and, Finset.sum_ite_eq, Finset.mem_univ, ↓reduceIte]
  · simp only [hE, false_and, ite_false, Finset.sum_const_zero]

/-- **Lemma 2 (`lem:blocking`, part (a))**: Post-shot blocking monotonicity:
for any blocking event `Blk`, `ℙ(Cert \ Blk | G = g) ≤ ℙ(Cert | G = g)`. -/
theorem blocking_postShot_cond_le {Ω ι : Type*} [Fintype Ω]
    (w : Ω → ℝ) (hw : ∀ ω, 0 ≤ w ω) (G : Ω → ι)
    (Cert Blk : Ω → Prop) (g : ι) :
    blockingCondProb w G (fun ω => Cert ω ∧ ¬ Blk ω) g ≤
      blockingCondProb w G Cert g := by
  classical
  unfold blockingCondProb
  have hmass : 0 ≤ blockingCellMass w G g := by
    unfold blockingCellMass blockingProb
    exact Finset.sum_nonneg (fun ω _ => by split_ifs <;> [exact hw ω; exact le_rfl])
  refine div_le_div_of_nonneg_right ?_ hmass
  exact blockingProb_mono w hw _ _ (fun ω ⟨⟨hc, _⟩, hg⟩ => ⟨hc, hg⟩)

/-- **Lemma 2 (`lem:blocking`, part (b))**: Pre-target `F_0`-measurable gate + post-shot
blocking monotonicity: if `Sub' ⊆ Sub` are `G`-measurable submission gates, then
`ℙ((Cert \ Blk) ∩ Sub' | G = g) ≤ ℙ(Cert ∩ Sub | G = g)`. -/
theorem blocking_preTarget_F0_cond_le {Ω ι : Type*} [Fintype Ω]
    (w : Ω → ℝ) (hw : ∀ ω, 0 ≤ w ω) (G : Ω → ι)
    (Cert Blk : Ω → Prop) (Sub Sub' : ι → Prop)
    (hSub : ∀ g, Sub' g → Sub g) (g : ι) :
    blockingCondProb w G (fun ω => (Cert ω ∧ ¬ Blk ω) ∧ Sub' (G ω)) g ≤
      blockingCondProb w G (fun ω => Cert ω ∧ Sub (G ω)) g := by
  classical
  unfold blockingCondProb
  have hmass : 0 ≤ blockingCellMass w G g := by
    unfold blockingCellMass blockingProb
    exact Finset.sum_nonneg (fun ω _ => by split_ifs <;> [exact hw ω; exact le_rfl])
  refine div_le_div_of_nonneg_right ?_ hmass
  exact blockingProb_mono w hw _ _ (fun ω ⟨⟨⟨hc, _⟩, hs'⟩, hg⟩ => ⟨⟨hc, hSub (G ω) hs'⟩, hg⟩)

/-- Per-target false-certification bound preservation under arbitrary post-shot blocks `Blk`
and `F_0`-measurable gates `Sub' ⊆ Sub`. -/
theorem blocking_preserves_perKey_bound {Ω ι : Type*} [Fintype Ω]
    (w : Ω → ℝ) (hw : ∀ ω, 0 ≤ w ω) (hsum : ∑ ω : Ω, w ω = 1) (G : Ω → ι)
    (Cert Blk : Ω → Prop) (Sub Sub' : ι → Prop)
    (hSub : ∀ g, Sub' g → Sub g)
    (β : ℝ)
    (hbound : ∀ g : ι, 0 < blockingCellMass w G g →
      blockingCondProb w G (fun ω => Cert ω ∧ Sub (G ω)) g ≤ β) :
    blockingProb w (fun ω => (Cert ω ∧ ¬ Blk ω) ∧ Sub' (G ω)) ≤ β := by
  classical
  rw [blockingProb_eq_sum_image w G]
  calc
    ∑ g ∈ Finset.univ.image G,
        blockingProb w (fun ω => ((Cert ω ∧ ¬ Blk ω) ∧ Sub' (G ω)) ∧ G ω = g)
        ≤ ∑ g ∈ Finset.univ.image G, β * blockingCellMass w G g := by
          refine Finset.sum_le_sum (fun g _ => ?_)
          have hmass_nonneg : 0 ≤ blockingCellMass w G g := by
            unfold blockingCellMass blockingProb
            exact Finset.sum_nonneg (fun ω _ => by split_ifs <;> [exact hw ω; exact le_rfl])
          by_cases hpos : 0 < blockingCellMass w G g
          · have hcond :
                blockingCondProb w G (fun ω => (Cert ω ∧ ¬ Blk ω) ∧ Sub' (G ω)) g ≤ β :=
              le_trans (blocking_preTarget_F0_cond_le w hw G Cert Blk Sub Sub' hSub g)
                (hbound g hpos)
            exact (div_le_iff₀ hpos).mp hcond
          · have hzero : blockingCellMass w G g = 0 :=
              le_antisymm (le_of_not_gt hpos) hmass_nonneg
            have hle_cell :
                blockingProb w (fun ω => ((Cert ω ∧ ¬ Blk ω) ∧ Sub' (G ω)) ∧ G ω = g) ≤
                  blockingCellMass w G g :=
              blockingProb_mono w hw _ _ (fun _ h => h.2)
            rw [hzero] at hle_cell
            rw [hzero, mul_zero]
            exact hle_cell
    _ = β * ∑ g ∈ Finset.univ.image G, blockingCellMass w G g := by rw [← Finset.mul_sum]
    _ = β * blockingProb w (fun _ => True) := by
          congr 1
          have htot := blockingProb_eq_sum_image w G (fun _ => True)
          rw [htot]
          refine Finset.sum_congr rfl (fun g _ => ?_)
          unfold blockingCellMass blockingProb
          refine Finset.sum_congr rfl (fun ω _ => by simp only [true_and])
    _ = β := by
          unfold blockingProb
          simp only [ite_true, hsum, mul_one]

/-- Finite union bound on `(Ω, w)`. -/
theorem blockingProb_exists_le_sum {Ω T : Type*} [Fintype Ω] [Fintype T]
    (w : Ω → ℝ) (hw : ∀ ω, 0 ≤ w ω) (E : T → Ω → Prop) :
    blockingProb w (fun ω => ∃ τ : T, E τ ω) ≤ ∑ τ : T, blockingProb w (E τ) := by
  classical
  unfold blockingProb
  rw [Finset.sum_comm]
  refine Finset.sum_le_sum (fun ω _ => ?_)
  by_cases hex : ∃ τ : T, E τ ω
  · rw [ite_eq_left hex]
    rcases hex with ⟨τ₀, hτ₀⟩
    calc
      w ω = if E τ₀ ω then w ω else 0 := (ite_eq_left hτ₀).symm
      _ ≤ ∑ τ : T, if E τ ω then w ω else 0 :=
        Finset.single_le_sum
          (f := fun τ => if E τ ω then w ω else 0)
          (fun τ _ => by split_ifs <;> [exact hw ω; exact le_rfl])
          (Finset.mem_univ τ₀)
  · rw [ite_eq_right hex]
    exact Finset.sum_nonneg (fun τ _ => by split_ifs <;> [exact hw ω; exact le_rfl])

/-- **Lemma 2 (`lem:blocking`, campaign bound)**: If every target `τ : T` satisfies the
unguarded conditional bound `ℙ(Cert τ ∩ Sub | G = g) ≤ β`, then the guarded procedure
satisfies `ℙ(∃ τ, (Cert τ \ Blk τ) ∩ Sub') ≤ |T| * β`. -/
theorem blocking_preserves_campaign_bounds {Ω ι T : Type*}
    [Fintype Ω] [Fintype T]
    (w : Ω → ℝ) (hw : ∀ ω, 0 ≤ w ω) (hsum : ∑ ω : Ω, w ω = 1) (G : Ω → ι)
    (Cert Blk : T → Ω → Prop) (Sub Sub' : ι → Prop)
    (hSub : ∀ g, Sub' g → Sub g)
    (β : ℝ)
    (hbound : ∀ τ : T, ∀ g : ι, 0 < blockingCellMass w G g →
      blockingCondProb w G (fun ω => Cert τ ω ∧ Sub (G ω)) g ≤ β) :
    blockingProb w (fun ω => ∃ τ : T, (Cert τ ω ∧ ¬ Blk τ ω) ∧ Sub' (G ω)) ≤
      (Fintype.card T : ℝ) * β := by
  calc
    blockingProb w (fun ω => ∃ τ : T, (Cert τ ω ∧ ¬ Blk τ ω) ∧ Sub' (G ω))
        ≤ ∑ τ : T, blockingProb w (fun ω => (Cert τ ω ∧ ¬ Blk τ ω) ∧ Sub' (G ω)) :=
          blockingProb_exists_le_sum w hw _
    _ ≤ ∑ _τ : T, β := by
          refine Finset.sum_le_sum (fun τ _ =>
            blocking_preserves_perKey_bound w hw hsum G (Cert τ) (Blk τ)
              Sub Sub' hSub β (hbound τ))
    _ = (Fintype.card T : ℝ) * β := by
          rw [Finset.sum_const, Finset.card_univ, nsmul_eq_mul]

/-- Registered v4.4 campaign instantiation (`m = 10` targets, `β = 9e-7 ⟹ 9e-6`). -/
theorem blocking_preserves_v44_campaign_bound {Ω ι : Type*}
    [Fintype Ω]
    (w : Ω → ℝ) (hw : ∀ ω, 0 ≤ w ω) (hsum : ∑ ω : Ω, w ω = 1) (G : Ω → ι)
    (Cert Blk : Fin 10 → Ω → Prop) (Sub Sub' : ι → Prop)
    (hSub : ∀ g, Sub' g → Sub g)
    (hbound : ∀ τ : Fin 10, ∀ g : ι, 0 < blockingCellMass w G g →
      blockingCondProb w G (fun ω => Cert τ ω ∧ Sub (G ω)) g ≤ 9 / 10 ^ 7) :
    blockingProb w (fun ω => ∃ τ : Fin 10, (Cert τ ω ∧ ¬ Blk τ ω) ∧ Sub' (G ω)) ≤
      9 / 10 ^ 6 := by
  have h := blocking_preserves_campaign_bounds w hw hsum G Cert Blk Sub Sub' hSub
    (9 / 10 ^ 7) hbound
  have hnum : (Fintype.card (Fin 10) : ℝ) * (9 / 10 ^ 7) = 9 / 10 ^ 6 := by
    rw [Fintype.card_fin]
    norm_num
  rw [hnum] at h
  exact h

/-- `F_0`-measurable `role = "kf"` `cb[0]` envelope gate: submit to Job B only when the
unconditional gate `Sub` holds and the Job A KF `cb[0]` bit-one rate satisfies `r(G ω) ≤ thresh`. -/
@[expose] def amendment2Gate {ι : Type*} (Sub : ι → Prop) (kfCb0Rate : ι → ℝ)
    (thresh : ℝ) (g : ι) : Prop :=
  Sub g ∧ kfCb0Rate g ≤ thresh

/-- Original v4.4.1 KF `cb[0]` upper envelope (`0.5502`). -/
@[expose] noncomputable def amendment2OldThresh : ℝ := 5502 / 10000

/-- Amendment 2 (v4.4.2) KF `cb[0]` upper envelope (`0.66`). -/
@[expose] noncomputable def amendment2NewThresh : ℝ := 66 / 100

/-- **Amendment 2 preservation**: replacing the `F_0`-measurable `role = "kf"` `cb[0]` threshold
`0.5502` with `0.66` (or any threshold `t : ℝ`) keeps the gated submission event inside `Sub_B`,
preserving both the `9e-7` per-key bound and the `9e-6` 10-target campaign bound. -/
theorem amendment2_kfEnvelope_preserves_bounds {Ω ι : Type*}
    [Fintype Ω]
    (w : Ω → ℝ) (hw : ∀ ω, 0 ≤ w ω) (hsum : ∑ ω : Ω, w ω = 1) (G : Ω → ι)
    (Cert Blk : Fin 10 → Ω → Prop) (Sub : ι → Prop) (kfCb0Rate : ι → ℝ)
    (hbound : ∀ τ : Fin 10, ∀ g : ι, 0 < blockingCellMass w G g →
      blockingCondProb w G (fun ω => Cert τ ω ∧ Sub (G ω)) g ≤ 9 / 10 ^ 7)
    (t : ℝ) :
    (∀ τ : Fin 10,
      blockingProb w (fun ω => (Cert τ ω ∧ ¬ Blk τ ω) ∧
        amendment2Gate Sub kfCb0Rate t (G ω)) ≤ 9 / 10 ^ 7) ∧
    blockingProb w (fun ω => ∃ τ : Fin 10, (Cert τ ω ∧ ¬ Blk τ ω) ∧
      amendment2Gate Sub kfCb0Rate t (G ω)) ≤ 9 / 10 ^ 6 := by
  have hsub : ∀ g : ι, amendment2Gate Sub kfCb0Rate t g → Sub g := fun _ h => h.1
  refine ⟨fun τ => ?_, ?_⟩
  · exact blocking_preserves_perKey_bound w hw hsum G (Cert τ) (Blk τ)
      Sub (amendment2Gate Sub kfCb0Rate t) hsub (9 / 10 ^ 7) (hbound τ)
  · exact blocking_preserves_v44_campaign_bound w hw hsum G Cert Blk
      Sub (amendment2Gate Sub kfCb0Rate t) hsub hbound

/-- Explicit instantiation of Amendment 2 comparing the old (`0.5502`) and new (`0.66`)
`role = "kf"` `cb[0]` thresholds. -/
theorem amendment2_old_and_new_preserve_bounds {Ω ι : Type*}
    [Fintype Ω]
    (w : Ω → ℝ) (hw : ∀ ω, 0 ≤ w ω) (hsum : ∑ ω : Ω, w ω = 1) (G : Ω → ι)
    (Cert Blk : Fin 10 → Ω → Prop) (Sub : ι → Prop) (kfCb0Rate : ι → ℝ)
    (hbound : ∀ τ : Fin 10, ∀ g : ι, 0 < blockingCellMass w G g →
      blockingCondProb w G (fun ω => Cert τ ω ∧ Sub (G ω)) g ≤ 9 / 10 ^ 7) :
    (blockingProb w (fun ω => ∃ τ : Fin 10, (Cert τ ω ∧ ¬ Blk τ ω) ∧
      amendment2Gate Sub kfCb0Rate amendment2OldThresh (G ω)) ≤ 9 / 10 ^ 6) ∧
    (blockingProb w (fun ω => ∃ τ : Fin 10, (Cert τ ω ∧ ¬ Blk τ ω) ∧
      amendment2Gate Sub kfCb0Rate amendment2NewThresh (G ω)) ≤ 9 / 10 ^ 6) :=
  ⟨(amendment2_kfEnvelope_preserves_bounds w hw hsum G Cert Blk Sub kfCb0Rate
      hbound amendment2OldThresh).2,
   (amendment2_kfEnvelope_preserves_bounds w hw hsum G Cert Blk Sub kfCb0Rate
      hbound amendment2NewThresh).2⟩

/-! ## Section 5: Unconditional Non-Vacuity Witness -/

/-- Unconditional non-vacuity witness showing:
1. `polyaDM` at `N = 2` on `Fin 2` with unit parameters `α ≡ 1` assigns positive probability
   `1 / 6` to `![0, 1]` and normalizes to `1`;
2. On a concrete 4-state weighted probability space `(Fin 4, w)` with 2 conditioning cells
   `G : Fin 4 → Fin 2` and KF `cb[0]` rates `0.50` and `0.60`, the unguarded per-key
   false-certification probability is `8 / 10 ^ 7 ≤ 9 / 10 ^ 7`, Amendment 2 (`0.66`) with
   post-shot blocking strictly reduces it to `4 / 10 ^ 7`, and v4.4.1 (`0.5502`) strictly reduces
   it further to `0`, all preserving the `9 / 10 ^ 7` per-key bound. -/
theorem kfg_blocking_nonvacuity_witness :
    (∃ (α : Fin 2 → ℝ), (∀ g, 0 < α g) ∧
      polyaDM α (![0, 1] : Fin 2 → Fin 2) = 1 / 6 ∧
      (∑ xs : Fin 2 → Fin 2, polyaDM α xs) = 1) ∧
    (∃ (w : Fin 4 → ℝ) (G : Fin 4 → Fin 2) (Cert Blk : Fin 4 → Prop)
       (Sub : Fin 2 → Prop) (kfCb0Rate : Fin 2 → ℝ),
      (∀ ω, 0 ≤ w ω) ∧ (∑ ω : Fin 4, w ω = 1) ∧
      (∀ g : Fin 2, 0 < blockingCellMass w G g →
        blockingCondProb w G (fun ω => Cert ω ∧ Sub (G ω)) g ≤ 9 / 10 ^ 7) ∧
      blockingProb w (fun ω => (Cert ω ∧ ¬ Blk ω) ∧
        amendment2Gate Sub kfCb0Rate amendment2OldThresh (G ω)) <
      blockingProb w (fun ω => (Cert ω ∧ ¬ Blk ω) ∧
        amendment2Gate Sub kfCb0Rate amendment2NewThresh (G ω)) ∧
      blockingProb w (fun ω => (Cert ω ∧ ¬ Blk ω) ∧
        amendment2Gate Sub kfCb0Rate amendment2NewThresh (G ω)) <
      blockingProb w (fun ω => Cert ω ∧ Sub (G ω)) ∧
      blockingProb w (fun ω => Cert ω ∧ Sub (G ω)) ≤ 9 / 10 ^ 7) := by
  classical
  constructor
  · refine ⟨fun _ => 1, fun _ => zero_lt_one, ?_,
      polyaDM_sum_eq_one (fun _ => 1) (fun _ => zero_lt_one)⟩
    have hc0 : kfgCount (0 : Fin 2) (![0, 1] : Fin 2 → Fin 2) = 1 := by decide
    have hc1 : kfgCount (1 : Fin 2) (![0, 1] : Fin 2 → Fin 2) = 1 := by decide
    unfold polyaDM
    rw [Fin.prod_univ_two, hc0, hc1, Fin.sum_univ_two, Finset.prod_range_succ,
      Finset.prod_range_succ, Finset.prod_range_zero, Finset.prod_range_one]
    norm_num
  · let w : Fin 4 → ℝ := ![4 / 10 ^ 7, 1 / 2 - 4 / 10 ^ 7, 4 / 10 ^ 7, 1 / 2 - 4 / 10 ^ 7]
    let G : Fin 4 → Fin 2 := ![0, 0, 1, 1]
    let Cert : Fin 4 → Prop := fun ω => ω = 0 ∨ ω = 2
    let Blk : Fin 4 → Prop := fun ω => ω = 0
    let Sub : Fin 2 → Prop := fun _ => True
    let kfCb0Rate : Fin 2 → ℝ := ![50 / 100, 60 / 100]
    refine ⟨w, G, Cert, Blk, Sub, kfCb0Rate, ?_, ?_, ?_, ?_, ?_, ?_⟩
    · intro ω
      fin_cases ω <;> dsimp [w] <;> norm_num
    · rw [Fin.sum_univ_four]
      dsimp [w]
      norm_num
    · intro g _
      fin_cases g
      · unfold blockingCondProb blockingCellMass blockingProb
        rw [Fin.sum_univ_four, Fin.sum_univ_four]
        dsimp [w, G, Cert, Sub]
        norm_num
      · unfold blockingCondProb blockingCellMass blockingProb
        rw [Fin.sum_univ_four, Fin.sum_univ_four]
        dsimp [w, G, Cert, Sub]
        norm_num
    · unfold blockingProb amendment2Gate amendment2OldThresh amendment2NewThresh
      rw [Fin.sum_univ_four, Fin.sum_univ_four]
      dsimp [w, G, Cert, Blk, Sub, kfCb0Rate]
      norm_num
    · unfold blockingProb amendment2Gate amendment2NewThresh
      rw [Fin.sum_univ_four, Fin.sum_univ_four]
      dsimp [w, G, Cert, Blk, Sub, kfCb0Rate]
      norm_num
    · unfold blockingProb
      rw [Fin.sum_univ_four]
      dsimp [w, G, Cert, Sub]
      norm_num

end

end Papers.shor_ecdlp_f7_benchmark_2026
