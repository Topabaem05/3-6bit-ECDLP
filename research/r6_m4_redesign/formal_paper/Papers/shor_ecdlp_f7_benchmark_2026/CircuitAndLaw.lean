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

public import Mathlib.Analysis.SpecialFunctions.Trigonometric.Basic
public import Mathlib.Data.ZMod.Basic
public import Mathlib.GroupTheory.Perm.Basic
import Mathlib.Algebra.BigOperators.Ring.Finset
import Mathlib.Algebra.Ring.GeomSum
import Mathlib.Data.Fintype.Card
import Mathlib.Data.Nat.Prime.Basic
import Mathlib.FieldTheory.Finite.Basic
import Mathlib.Tactic.FieldSimp
import Mathlib.Tactic.Linarith
import Mathlib.Tactic.Positivity
import Mathlib.Tactic.Ring

namespace Papers.shor_ecdlp_f7_benchmark_2026

public section

/-!
# Curve `E(F_7)`, Lexicographic Encoding, Exact Stage Blocks, and Ideal Semiclassical Law

This module formalizes the group and circuit-level foundations of the paper:
1. The concrete elliptic curve `E(F_7) : y^2 = x^3 + 2x + 6` of prime order `r = 11` with base
   point `G = (1, 3)` and keys `d ∈ {1, …, 10}` (Section 2).
2. The lexicographic encoding into the 4-qubit register `Fin 16` (`11` used labels and `5` unused
   completion labels) together with controlled curve translation permutations.
3. Definition 1 (`def:block` — exact stage blocks), closed under identity and composition, with an
   explicit witness for every curve constant `C ∈ E(F_7)`.
4. The guarded Fejér kernel, the ideal semiclassical record law (`eq:ideal`), unconditional Fejér
   grid normalization, single-register marginal key-invariance, swap symmetry (`thm:generalr`), and
   the KAT non-self-inverse condition for keys `{2, 3}` in `ZMod 11`.
-/

/-! ## Section 1: Concrete Elliptic Curve `E(F_7)` of Prime Order `11` -/

/-- Ambient carrier for points of `E(F_7)`: `none` is the point at infinity `O`, and `some (x, y)`
is an affine point `(x, y) ∈ F_7 × F_7`. -/
abbrev EcF7Pt := Option (ZMod 7 × ZMod 7)

/-- Curve membership predicate for `E(F_7) : y^2 = x^3 + 2x + 6`. -/
@[expose] def EcF7OnCurve : EcF7Pt → Prop
  | none => True
  | some (x, y) => y ^ 2 = x ^ 3 + 2 * x + 6

instance instDecidablePredEcF7OnCurve : DecidablePred EcF7OnCurve := fun p => by
  cases p with
  | none => exact isTrue trivial
  | some q => exact inferInstanceAs (Decidable (q.2 ^ 2 = q.1 ^ 3 + 2 * q.1 + 6))

/-- Multiplicative inverse on `ZMod 7` via Fermat's little theorem (`x^5`). -/
@[expose] def ecF7Inv (x : ZMod 7) : ZMod 7 := x ^ 5

/-- Explicit chord-tangent addition on `EcF7Pt` for `y^2 = x^3 + 2x + 6` over `F_7`. -/
@[expose] def ecF7RawAdd : EcF7Pt → EcF7Pt → EcF7Pt
  | none, q => q
  | p, none => p
  | some (x₁, y₁), some (x₂, y₂) =>
    if x₁ = x₂ then
      if y₁ + y₂ = 0 then none
      else
        let l := (3 * x₁ ^ 2 + 2) * ecF7Inv (2 * y₁)
        let x₃ := l ^ 2 - x₁ - x₂
        some (x₃, l * (x₁ - x₃) - y₁)
    else
      let l := (y₂ - y₁) * ecF7Inv (x₂ - x₁)
      let x₃ := l ^ 2 - x₁ - x₂
      some (x₃, l * (x₁ - x₃) - y₁)

/-- Negation on `EcF7Pt`: `-(x, y) = (x, -y)` and `-O = O`. -/
@[expose] def ecF7RawNeg : EcF7Pt → EcF7Pt
  | none => none
  | some (x, y) => some (x, -y)

/-- Chord-tangent addition preserves `EcF7OnCurve`. -/
theorem ecF7RawAdd_onCurve :
    ∀ p q : EcF7Pt, EcF7OnCurve p → EcF7OnCurve q → EcF7OnCurve (ecF7RawAdd p q) := by
  decide

/-- Negation preserves `EcF7OnCurve`. -/
theorem ecF7RawNeg_onCurve :
    ∀ p : EcF7Pt, EcF7OnCurve p → EcF7OnCurve (ecF7RawNeg p) := by
  decide

/-- The finite elliptic curve group `E(F_7) : y^2 = x^3 + 2x + 6`. -/
abbrev EcF7 := { p : EcF7Pt // EcF7OnCurve p }

/-- The curve `E(F_7)` has exactly `r = 11` points (including `O`). -/
theorem ecF7_card : Fintype.card EcF7 = 11 := by
  decide

/-- The group order `r = 11` is prime. -/
theorem ecF7_order_prime : Nat.Prime 11 := by
  decide

/-- Identity element `O ∈ E(F_7)`. -/
@[expose] def ecF7O : EcF7 := ⟨none, trivial⟩

/-- Fixed generator `G = (1, 3) ∈ E(F_7)`. -/
@[expose] def ecF7G : EcF7 := ⟨some (1, 3), by decide⟩

/-- Group addition on `E(F_7)`. -/
@[expose] def ecF7Add (P Q : EcF7) : EcF7 :=
  ⟨ecF7RawAdd P.1 Q.1, ecF7RawAdd_onCurve P.1 Q.1 P.2 Q.2⟩

/-- Group negation on `E(F_7)`. -/
@[expose] def ecF7Neg (P : EcF7) : EcF7 :=
  ⟨ecF7RawNeg P.1, ecF7RawNeg_onCurve P.1 P.2⟩

/-- Nonnegative scalar multiplication `[d]P` on `E(F_7)`. -/
@[expose] def ecF7Smul : ℕ → EcF7 → EcF7
  | 0, _ => ecF7O
  | n + 1, P => ecF7Add P (ecF7Smul n P)

/-- Map `k ↦ [k]G` from `ZMod 11` to `E(F_7)`. -/
@[expose] def ecF7Pow (k : ZMod 11) : EcF7 := ecF7Smul k.val ecF7G

/-- Discrete logarithm base `G = (1, 3)` on `E(F_7)`. -/
@[expose] def ecF7Dlog (P : EcF7) : ZMod 11 :=
  match P.1 with
  | none => 0
  | some (x, y) =>
    match x.val, y.val with
    | 1, 3 => 1
    | 2, 2 => 2
    | 5, 1 => 3
    | 3, 5 => 4
    | 4, 1 => 5
    | 4, 6 => 6
    | 3, 2 => 7
    | 5, 6 => 8
    | 2, 5 => 9
    | 1, 4 => 10
    | _, _ => 0

theorem ecF7Pow_dlog : ∀ P : EcF7, ecF7Pow (ecF7Dlog P) = P := by
  decide

theorem ecF7Dlog_pow : ∀ k : ZMod 11, ecF7Dlog (ecF7Pow k) = k := by
  decide

theorem ecF7Add_pow :
    ∀ a b : ZMod 11, ecF7Add (ecF7Pow a) (ecF7Pow b) = ecF7Pow (a + b) := by
  decide

theorem ecF7Neg_pow :
    ∀ a : ZMod 11, ecF7Neg (ecF7Pow a) = ecF7Pow (-a) := by
  decide

/-- Group addition on `E(F_7)` is associative. -/
theorem ecF7Add_assoc (P Q R : EcF7) :
    ecF7Add (ecF7Add P Q) R = ecF7Add P (ecF7Add Q R) := by
  rw [← ecF7Pow_dlog P, ← ecF7Pow_dlog Q, ← ecF7Pow_dlog R]
  simp only [ecF7Add_pow, add_assoc]

/-- Group addition on `E(F_7)` is commutative. -/
theorem ecF7Add_comm (P Q : EcF7) : ecF7Add P Q = ecF7Add Q P := by
  rw [← ecF7Pow_dlog P, ← ecF7Pow_dlog Q]
  simp only [ecF7Add_pow, add_comm]

/-- Left identity law for `O ∈ E(F_7)`. -/
theorem ecF7O_add (P : EcF7) : ecF7Add ecF7O P = P := by
  cases P with
  | mk p hp => cases p <;> rfl

/-- Right identity law for `O ∈ E(F_7)`. -/
theorem ecF7Add_o (P : EcF7) : ecF7Add P ecF7O = P := by
  rw [ecF7Add_comm, ecF7O_add]

/-- Right inverse law on `E(F_7)`. -/
theorem ecF7Add_neg_cancel (P : EcF7) : ecF7Add P (ecF7Neg P) = ecF7O := by
  rw [← ecF7Pow_dlog P, ecF7Neg_pow, ecF7Add_pow, add_neg_cancel]
  rfl

/-- Left inverse law on `E(F_7)`. -/
theorem ecF7Neg_add_cancel (P : EcF7) : ecF7Add (ecF7Neg P) P = ecF7O := by
  rw [ecF7Add_comm, ecF7Add_neg_cancel]

/-- The base point `G = (1, 3)` satisfies `[11]G = O`. -/
theorem ecF7Smul_eleven_G : ecF7Smul 11 ecF7G = ecF7O := by
  decide

/-- Every key `d ∈ {1, …, 10}` produces a non-identity public point `[d]G ≠ O`. -/
theorem ecF7Smul_key_ne_o : ∀ d : Fin 10, ecF7Smul (d.val + 1) ecF7G ≠ ecF7O := by
  decide

/-- The `10` keys `d ∈ {1, …, 10}` map bijectively onto the `10` non-identity points of `E(F_7)`. -/
theorem ecF7_keys_biject_nonIdentity :
    Function.Bijective
      (fun d : Fin 10 =>
        (⟨ecF7Smul (d.val + 1) ecF7G, ecF7Smul_key_ne_o d⟩ : { P : EcF7 // P ≠ ecF7O })) := by
  refine ⟨?_, ?_⟩
  · intro d₁ d₂ h
    have hval : ecF7Smul (d₁.val + 1) ecF7G = ecF7Smul (d₂.val + 1) ecF7G :=
      congrArg Subtype.val h
    revert d₁ d₂ hval
    decide
  · rintro ⟨P, hP⟩
    have hex : ∃ d : Fin 10, ecF7Smul (d.val + 1) ecF7G = P := by
      revert P hP
      decide
    rcases hex with ⟨d, hd⟩
    exact ⟨d, Subtype.ext hd⟩

/-! ## Section 2: Lexicographic Encoding into the 4-Qubit Register `Fin 16` -/

/-- Lexicographic encoding of `E(F_7)` into `Fin 16`: `O ↦ 0`, and the `10` affine points sorted
lexicographically by `(x.val, y.val)` map to `1, …, 10`. -/
@[expose] def ecF7LexLabel (P : EcF7) : Fin 16 :=
  match P.1 with
  | none => 0
  | some (x, y) =>
    match x.val, y.val with
    | 1, 3 => 1
    | 1, 4 => 2
    | 2, 2 => 3
    | 2, 5 => 4
    | 3, 2 => 5
    | 3, 5 => 6
    | 4, 1 => 7
    | 4, 6 => 8
    | 5, 1 => 9
    | 5, 6 => 10
    | _, _ => 0

/-- Inverse decoding from the `11` used register labels `{0, …, 10}` back to `E(F_7)`. -/
@[expose] def ecF7OfUsedLabel (l : { l : Fin 16 // l.val < 11 }) : EcF7 :=
  match l.1.val with
  | 0 => ecF7O
  | 1 => ⟨some (1, 3), by decide⟩
  | 2 => ⟨some (1, 4), by decide⟩
  | 3 => ⟨some (2, 2), by decide⟩
  | 4 => ⟨some (2, 5), by decide⟩
  | 5 => ⟨some (3, 2), by decide⟩
  | 6 => ⟨some (3, 5), by decide⟩
  | 7 => ⟨some (4, 1), by decide⟩
  | 8 => ⟨some (4, 6), by decide⟩
  | 9 => ⟨some (5, 1), by decide⟩
  | 10 => ⟨some (5, 6), by decide⟩
  | _ => ecF7O

theorem ecF7LexLabel_o : ecF7LexLabel ecF7O = 0 := rfl

/-- Every curve point maps into the `11` used labels `{0, …, 10}` of `Fin 16`. -/
theorem ecF7LexLabel_lt_eleven : ∀ P : EcF7, (ecF7LexLabel P).val < 11 := by
  decide

/-- The lexicographic encoding `ecF7LexLabel : EcF7 → Fin 16` is injective. -/
theorem ecF7LexLabel_injective : Function.Injective ecF7LexLabel := by
  decide

theorem ecF7LexLabel_ofUsedLabel :
    ∀ l : { l : Fin 16 // l.val < 11 }, ecF7LexLabel (ecF7OfUsedLabel l) = l.1 := by
  decide

theorem ecF7OfUsedLabel_lexLabel :
    ∀ P : EcF7, ecF7OfUsedLabel ⟨ecF7LexLabel P, ecF7LexLabel_lt_eleven P⟩ = P := by
  decide

/-- Exact image of `ecF7LexLabel`: the `11` used labels `{l : Fin 16 | l.val < 11}`, leaving
`{11, …, 15}` as the `5` unused completion labels. -/
theorem ecF7LexLabel_range : Set.range ecF7LexLabel = { l : Fin 16 | l.val < 11 } := by
  ext l
  constructor
  · rintro ⟨P, rfl⟩
    exact ecF7LexLabel_lt_eleven P
  · intro hl
    exact ⟨ecF7OfUsedLabel ⟨l, hl⟩, ecF7LexLabel_ofUsedLabel ⟨l, hl⟩⟩

/-- On affine points, `ecF7LexLabel` strictly preserves the lexicographic order on `(x, y)`. -/
theorem ecF7LexLabel_strictMono_affine
    (P Q : EcF7) (x₁ y₁ x₂ y₂ : ZMod 7)
    (hP : P.1 = some (x₁, y₁)) (hQ : Q.1 = some (x₂, y₂)) :
    (ecF7LexLabel P).val < (ecF7LexLabel Q).val ↔
      x₁.val < x₂.val ∨ (x₁.val = x₂.val ∧ y₁.val < y₂.val) := by
  have hcheck :
      ∀ (a b : ZMod 11),
        (match (ecF7Pow a).1, (ecF7Pow b).1 with
        | some (a₁, b₁), some (a₂, b₂) =>
          decide ((ecF7LexLabel (ecF7Pow a)).val < (ecF7LexLabel (ecF7Pow b)).val) ==
            decide (a₁.val < a₂.val ∨ (a₁.val = a₂.val ∧ b₁.val < b₂.val))
        | _, _ => true) = true := by
    decide
  have h := hcheck (ecF7Dlog P) (ecF7Dlog Q)
  rw [ecF7Pow_dlog P, ecF7Pow_dlog Q, hP, hQ, beq_iff_eq, decide_eq_decide] at h
  exact h

/-- There are exactly `5` unused completion labels in `Fin 16`. -/
theorem ecF7UnusedLabels_card : Fintype.card { l : Fin 16 // 11 ≤ l.val } = 5 := by
  decide

/-- Raw lexicographic translation by `C ∈ E(F_7)` on `Fin 16` (identity on unused labels). -/
@[expose] def ecF7TranslateFun (C : EcF7) (l : Fin 16) : Fin 16 :=
  if hl : l.val < 11 then
    ecF7LexLabel (ecF7Add (ecF7OfUsedLabel ⟨l, hl⟩) C)
  else
    l

/-- Controlled translation permutation `π_C ∈ Perm (Fin 16)` acting as `l ↦ label(P_l + C)` on
used labels and fixing unused completion labels. -/
def ecF7TranslationPerm (C : EcF7) : Equiv.Perm (Fin 16) where
  toFun := ecF7TranslateFun C
  invFun := ecF7TranslateFun (ecF7Neg C)
  left_inv l := by
    by_cases hl : l.val < 11
    · have hl' : (ecF7LexLabel (ecF7Add (ecF7OfUsedLabel ⟨l, hl⟩) C)).val < 11 :=
        ecF7LexLabel_lt_eleven _
      simp only [ecF7TranslateFun, hl, ↓reduceDIte, hl', ecF7OfUsedLabel_lexLabel,
        ecF7Add_assoc, ecF7Add_neg_cancel, ecF7Add_o, ecF7LexLabel_ofUsedLabel]
    · simp only [ecF7TranslateFun, hl, ↓reduceDIte]
  right_inv l := by
    by_cases hl : l.val < 11
    · have hl' : (ecF7LexLabel (ecF7Add (ecF7OfUsedLabel ⟨l, hl⟩) (ecF7Neg C))).val < 11 :=
        ecF7LexLabel_lt_eleven _
      simp only [ecF7TranslateFun, hl, ↓reduceDIte, hl', ecF7OfUsedLabel_lexLabel,
        ecF7Add_assoc, ecF7Neg_add_cancel, ecF7Add_o, ecF7LexLabel_ofUsedLabel]
    · simp only [ecF7TranslateFun, hl, ↓reduceDIte]

theorem ecF7TranslationPerm_apply_lex (C P : EcF7) :
    ecF7TranslationPerm C (ecF7LexLabel P) = ecF7LexLabel (ecF7Add P C) := by
  have hl : (ecF7LexLabel P).val < 11 := ecF7LexLabel_lt_eleven P
  change ecF7TranslateFun C (ecF7LexLabel P) = _
  simp only [ecF7TranslateFun, hl, ↓reduceDIte, ecF7OfUsedLabel_lexLabel]

theorem ecF7TranslationPerm_used (C : EcF7) (l : Fin 16) (hl : l.val < 11) :
    (ecF7TranslationPerm C l).val < 11 := by
  change (ecF7TranslateFun C l).val < 11
  simp only [ecF7TranslateFun, hl, ↓reduceDIte]
  exact ecF7LexLabel_lt_eleven _

theorem ecF7TranslationPerm_unused (C : EcF7) (l : Fin 16) (hl : 11 ≤ l.val) :
    ecF7TranslationPerm C l = l := by
  have hlt : ¬ l.val < 11 := by omega
  change ecF7TranslateFun C l = l
  simp only [ecF7TranslateFun, hlt, ↓reduceDIte]

/-! ## Section 3: Exact Stage Blocks (Definition 1, `def:block`) -/

/-- Definition 1 (`def:block`): an exact stage block implementing the controlled permutation
`piC : Equiv.Perm (Fin 16)` on the 11 used register labels with a single global phase `phase : ℝ`,
while permuting the 5 unused completion labels among themselves with the same global phase. -/
structure ExactStageBlock (piC : Equiv.Perm (Fin 16)) where
  /-- Action on computational basis states `|c⟩|l⟩ ↦ (z, l')`. -/
  act : Fin 2 → Fin 16 → ℂ × Fin 16
  /-- Single global phase shared across all 32 basis states. -/
  phase : ℝ
  /-- Target permutation maps the 11 used labels into themselves. -/
  piC_used : ∀ l : Fin 16, l.val < 11 → (piC l).val < 11
  /-- Exact controlled action on the 11 used labels with global phase `phase`. -/
  act_used : ∀ (c : Fin 2) (l : Fin 16), l.val < 11 →
    act c l = (Complex.exp (Complex.I * phase), if c = 0 then l else piC l)
  /-- Identical global phase on the 5 unused completion labels. -/
  act_unused_phase : ∀ (c : Fin 2) (l : Fin 16), 11 ≤ l.val →
    (act c l).1 = Complex.exp (Complex.I * phase)
  /-- Unused labels remain within the 5 unused completion labels. -/
  act_unused_closed : ∀ (c : Fin 2) (l : Fin 16), 11 ≤ l.val →
    11 ≤ (act c l).2.val
  /-- Each control branch induces a bijection on the 5 unused completion labels. -/
  act_unused_bijective : ∀ c : Fin 2,
    Function.Bijective
      (fun l : { l : Fin 16 // 11 ≤ l.val } =>
        (⟨(act c l.1).2, act_unused_closed c l.1 l.2⟩ : { l : Fin 16 // 11 ≤ l.val }))

/-- The trivial identity block is an exact stage block with zero global phase. -/
noncomputable def exactStageBlockId : ExactStageBlock (Equiv.refl (Fin 16)) where
  act _ l := (1, l)
  phase := 0
  piC_used _ hl := hl
  act_used c l _ := by
    simp only [Complex.ofReal_zero, mul_zero, Complex.exp_zero, Equiv.refl_apply, ite_self]
  act_unused_phase _ _ _ := by
    simp only [Complex.ofReal_zero, mul_zero, Complex.exp_zero]
  act_unused_closed _ _ hl := hl
  act_unused_bijective _ := Function.bijective_id

/-- Sequential composition of two exact stage blocks is an exact stage block for `pi₁.trans pi₂`
whose global phase is the sum `B₁.phase + B₂.phase`. -/
noncomputable def exactStageBlockComp {pi₁ pi₂ : Equiv.Perm (Fin 16)}
    (B₁ : ExactStageBlock pi₁) (B₂ : ExactStageBlock pi₂) :
    ExactStageBlock (pi₁.trans pi₂) where
  act c l :=
    let r₁ := B₁.act c l
    let r₂ := B₂.act c r₁.2
    (r₁.1 * r₂.1, r₂.2)
  phase := B₁.phase + B₂.phase
  piC_used l hl := B₂.piC_used (pi₁ l) (B₁.piC_used l hl)
  act_used c l hl := by
    have h₁ := B₁.act_used c l hl
    by_cases hc : c = 0
    · subst hc
      have h₂ := B₂.act_used 0 l hl
      simp only [h₁, ↓reduceIte, h₂, Complex.ofReal_add, mul_add, Complex.exp_add]
    · have hpi₁ : (pi₁ l).val < 11 := B₁.piC_used l hl
      have h₂ := B₂.act_used c (pi₁ l) hpi₁
      simp only [h₁, hc, ↓reduceIte, h₂, Equiv.trans_apply, Complex.ofReal_add, mul_add,
        Complex.exp_add]
  act_unused_phase c l hl := by
    have hp₁ := B₁.act_unused_phase c l hl
    have hc₁ := B₁.act_unused_closed c l hl
    have hp₂ := B₂.act_unused_phase c (B₁.act c l).2 hc₁
    simp only [hp₁, hp₂, Complex.ofReal_add, mul_add, Complex.exp_add]
  act_unused_closed c l hl :=
    B₂.act_unused_closed c (B₁.act c l).2 (B₁.act_unused_closed c l hl)
  act_unused_bijective c :=
    (B₂.act_unused_bijective c).comp (B₁.act_unused_bijective c)

/-- Explicit non-vacuity witness: every stage constant `C ∈ E(F_7)` admits an exact stage block
for its lexicographic translation permutation `ecF7TranslationPerm C`. -/
noncomputable def exactStageBlockOfEcF7Point (C : EcF7) (φ : ℝ) :
    ExactStageBlock (ecF7TranslationPerm C) where
  act c l := (Complex.exp (Complex.I * φ), if c = 0 then l else ecF7TranslationPerm C l)
  phase := φ
  piC_used := ecF7TranslationPerm_used C
  act_used _ _ _ := rfl
  act_unused_phase _ _ _ := rfl
  act_unused_closed c l hl := by
    by_cases hc : c = 0
    · simp only [hc, ↓reduceIte, hl]
    · simp only [hc, ↓reduceIte, ecF7TranslationPerm_unused C l hl, hl]
  act_unused_bijective c := by
    have hfun :
        (fun l : { l : Fin 16 // 11 ≤ l.val } =>
          (⟨if c = 0 then l.1 else ecF7TranslationPerm C l.1,
            by
              by_cases hc : c = 0
              · simp only [hc, ↓reduceIte, l.2]
              · simp only [hc, ↓reduceIte, ecF7TranslationPerm_unused C l.1 l.2, l.2]⟩ :
            { l : Fin 16 // 11 ≤ l.val })) = id := by
      funext ⟨l, hl⟩
      apply Subtype.ext
      by_cases hc : c = 0
      · simp only [hc, ↓reduceIte, id_eq]
      · simp only [hc, ↓reduceIte, ecF7TranslationPerm_unused C l hl, id_eq]
    rw [hfun]
    exact Function.bijective_id

theorem exactStageBlockId_apply (c : Fin 2) (l : Fin 16) :
    exactStageBlockId.act c l = (1, l) := by
  rfl

theorem exactStageBlockId_phase : exactStageBlockId.phase = 0 := by
  rfl

theorem exactStageBlockComp_apply {pi₁ pi₂ : Equiv.Perm (Fin 16)}
    (B₁ : ExactStageBlock pi₁) (B₂ : ExactStageBlock pi₂) (c : Fin 2) (l : Fin 16) :
    (exactStageBlockComp B₁ B₂).act c l =
      ((B₁.act c l).1 * (B₂.act c (B₁.act c l).2).1, (B₂.act c (B₁.act c l).2).2) := by
  rfl

theorem exactStageBlockComp_phase {pi₁ pi₂ : Equiv.Perm (Fin 16)}
    (B₁ : ExactStageBlock pi₁) (B₂ : ExactStageBlock pi₂) :
    (exactStageBlockComp B₁ B₂).phase = B₁.phase + B₂.phase := by
  rfl

theorem exactStageBlockOfEcF7Point_apply (C : EcF7) (φ : ℝ) (c : Fin 2) (l : Fin 16) :
    (exactStageBlockOfEcF7Point C φ).act c l =
      (Complex.exp (Complex.I * φ), if c = 0 then l else ecF7TranslationPerm C l) := by
  rfl

theorem exactStageBlockOfEcF7Point_phase (C : EcF7) (φ : ℝ) :
    (exactStageBlockOfEcF7Point C φ).phase = φ := by
  rfl

/-- Existence of the identity exact stage block with zero global phase. -/
theorem exactStageBlock_id :
    ∃ B : ExactStageBlock (Equiv.refl (Fin 16)), B.phase = 0 :=
  ⟨exactStageBlockId, exactStageBlockId_phase⟩

/-- Composition of exact stage blocks yields an exact stage block with additive global phase
`B₁.phase + B₂.phase`. -/
theorem exactStageBlock_comp {pi₁ pi₂ : Equiv.Perm (Fin 16)}
    (B₁ : ExactStageBlock pi₁) (B₂ : ExactStageBlock pi₂) :
    ∃ B : ExactStageBlock (pi₁.trans pi₂), B.phase = B₁.phase + B₂.phase :=
  ⟨exactStageBlockComp B₁ B₂, exactStageBlockComp_phase B₁ B₂⟩

/-- Every curve constant `C ∈ E(F_7)` and global phase `φ : ℝ` admits an exact stage block for its
controlled lexicographic translation permutation. -/
theorem exactStageBlock_of_ecF7Point (C : EcF7) (φ : ℝ) :
    ∃ B : ExactStageBlock (ecF7TranslationPerm C), B.phase = φ :=
  ⟨exactStageBlockOfEcF7Point C φ, exactStageBlockOfEcF7Point_phase C φ⟩

/-- Every exact stage block induces a full bijection on all `16` register basis states for each
control value `c ∈ {0, 1}`. -/
theorem exactStageBlock_act_snd_bijective {piC : Equiv.Perm (Fin 16)}
    (B : ExactStageBlock piC) (c : Fin 2) :
    Function.Bijective (fun l : Fin 16 => (B.act c l).2) := by
  rw [← Finite.injective_iff_bijective]
  intro l₁ l₂ h
  dsimp only at h
  by_cases h₁ : l₁.val < 11 <;> by_cases h₂ : l₂.val < 11
  · have ha₁ := congrArg Prod.snd (B.act_used c l₁ h₁)
    have ha₂ := congrArg Prod.snd (B.act_used c l₂ h₂)
    rw [ha₁, ha₂] at h
    by_cases hc : c = 0
    · simpa [hc] using h
    · simp only [hc, ↓reduceIte] at h
      exact piC.injective h
  · have hlt : (B.act c l₁).2.val < 11 := by
      have ha₁ := congrArg Prod.snd (B.act_used c l₁ h₁)
      rw [ha₁]
      by_cases hc : c = 0
      · simpa [hc] using h₁
      · simp only [hc, ↓reduceIte]
        exact B.piC_used l₁ h₁
    have hge : 11 ≤ (B.act c l₂).2.val := B.act_unused_closed c l₂ (by omega)
    have hval : (B.act c l₁).2.val = (B.act c l₂).2.val := congrArg Fin.val h
    omega
  · have hlt : (B.act c l₂).2.val < 11 := by
      have ha₂ := congrArg Prod.snd (B.act_used c l₂ h₂)
      rw [ha₂]
      by_cases hc : c = 0
      · simpa [hc] using h₂
      · simp only [hc, ↓reduceIte]
        exact B.piC_used l₂ h₂
    have hge : 11 ≤ (B.act c l₁).2.val := B.act_unused_closed c l₁ (by omega)
    have hval : (B.act c l₁).2.val = (B.act c l₂).2.val := congrArg Fin.val h
    omega
  · have hge₁ : 11 ≤ l₁.val := by omega
    have hge₂ : 11 ≤ l₂.val := by omega
    have hinj := (B.act_unused_bijective c).injective
    have heq :
        (⟨l₁, hge₁⟩ : { l : Fin 16 // 11 ≤ l.val }) = ⟨l₂, hge₂⟩ :=
      hinj (Subtype.ext h)
    exact congrArg Subtype.val heq

/-! ## Section 4: Guarded Fejér Kernel and Ideal Semiclassical Record Law (`eq:ideal`) -/

/-- Totalization-guarded Fejér kernel
`F_M(φ) = (sin(π M φ) / (M sin(π φ)))^2`, with removable singularities at `sin(π φ) = 0` set to
`1` (for `M ≥ 1`) and degenerate `M = 0` guarded to `0`. -/
noncomputable def fejerKernel (M : ℕ) (φ : ℝ) : ℝ :=
  if M = 0 then 0
  else if Real.sin (Real.pi * φ) = 0 then 1
  else (Real.sin (Real.pi * M * φ) / (M * Real.sin (Real.pi * φ))) ^ 2

theorem fejerKernel_def (M : ℕ) (φ : ℝ) :
    fejerKernel M φ =
      if M = 0 then 0
      else if Real.sin (Real.pi * φ) = 0 then 1
      else (Real.sin (Real.pi * M * φ) / (M * Real.sin (Real.pi * φ))) ^ 2 := by
  rfl

/-- The Fejér kernel is everywhere nonnegative. -/
theorem fejerKernel_nonneg (M : ℕ) (φ : ℝ) : 0 ≤ fejerKernel M φ := by
  unfold fejerKernel
  split_ifs
  · exact le_rfl
  · exact zero_le_one
  · exact sq_nonneg _

private theorem sin_add_nat_mul_pi (x : ℝ) (n : ℕ) :
    Real.sin (x + n * Real.pi) = (-1 : ℝ) ^ n * Real.sin x := by
  induction n with
  | zero => simp
  | succ n ih =>
    have harg : x + ((n + 1 : ℕ) : ℝ) * Real.pi = (x + n * Real.pi) + Real.pi := by
      push_cast
      ring
    rw [harg, Real.sin_add_pi, ih, pow_succ]
    ring

/-- The Fejér kernel is `1`-periodic: `F_M(φ + 1) = F_M(φ)`. -/
theorem fejerKernel_periodic_one (M : ℕ) (φ : ℝ) :
    fejerKernel M (φ + 1) = fejerKernel M φ := by
  unfold fejerKernel
  by_cases hM : M = 0
  · simp [hM]
  · simp only [hM, ↓reduceIte]
    have hsin1 : Real.sin (Real.pi * (φ + 1)) = -Real.sin (Real.pi * φ) := by
      have : Real.pi * (φ + 1) = Real.pi * φ + Real.pi := by ring
      rw [this, Real.sin_add_pi]
    have hsinM : Real.sin (Real.pi * M * (φ + 1)) =
        (-1 : ℝ) ^ M * Real.sin (Real.pi * M * φ) := by
      have : Real.pi * M * (φ + 1) = Real.pi * M * φ + M * Real.pi := by ring
      rw [this, sin_add_nat_mul_pi]
    rw [hsin1, hsinM]
    by_cases hs : Real.sin (Real.pi * φ) = 0
    · simp [hs]
    · have hns : -Real.sin (Real.pi * φ) ≠ 0 := neg_ne_zero.mpr hs
      simp only [hns, hs, ↓reduceIte]
      have hsq : ((-1 : ℝ) ^ M) ^ 2 = 1 := by
        rw [← pow_mul, mul_comm, pow_mul]
        norm_num
      rw [div_pow, mul_pow, hsq, one_mul, mul_neg, neg_sq, div_pow]

/-- The Fejér kernel is periodic with respect to any integer shift. -/
theorem fejerKernel_periodic_int (M : ℕ) (φ : ℝ) (z : ℤ) :
    fejerKernel M (φ + z) = fejerKernel M φ := by
  induction z using Int.induction_on with
  | zero => simp
  | succ n ih =>
    have h : φ + (((n : ℤ) + 1 : ℤ) : ℝ) = (φ + ((n : ℤ) : ℝ)) + 1 := by push_cast; ring
    rw [h, fejerKernel_periodic_one]
    exact ih
  | pred n ih =>
    have h : φ + ((-(n : ℤ) - 1 : ℤ) : ℝ) + 1 = φ + ((-(n : ℤ) : ℤ) : ℝ) := by push_cast; ring
    rw [← fejerKernel_periodic_one M (φ + ((-(n : ℤ) - 1 : ℤ) : ℝ)), h]
    exact ih

/-- The Fejér kernel is even: `F_M(-φ) = F_M(φ)`. -/
theorem fejerKernel_even (M : ℕ) (φ : ℝ) : fejerKernel M (-φ) = fejerKernel M φ := by
  unfold fejerKernel
  by_cases hM : M = 0
  · simp [hM]
  · simp only [hM, ↓reduceIte]
    have hsin1 : Real.sin (Real.pi * (-φ)) = -Real.sin (Real.pi * φ) := by
      rw [mul_neg, Real.sin_neg]
    have hsinM : Real.sin (Real.pi * M * (-φ)) = -Real.sin (Real.pi * M * φ) := by
      rw [mul_neg, Real.sin_neg]
    rw [hsin1, hsinM]
    by_cases hs : Real.sin (Real.pi * φ) = 0
    · simp [hs]
    · have hns : -Real.sin (Real.pi * φ) ≠ 0 := neg_ne_zero.mpr hs
      simp only [hns, hs, ↓reduceIte, mul_neg, neg_div_neg_eq]

/-! ### Unconditional Fejér Grid Normalization via Complex Exponential Sums -/

private theorem normSq_exp_two_pi_I_sub_one (x : ℝ) :
    Complex.normSq (Complex.exp (2 * Real.pi * Complex.I * (x : ℂ)) - 1) =
      4 * Real.sin (Real.pi * x) ^ 2 := by
  have harg : (2 : ℂ) * Real.pi * Complex.I * (x : ℂ) =
      ((2 * Real.pi * x : ℝ) : ℂ) * Complex.I := by
    push_cast
    ring
  rw [harg, Complex.exp_mul_I, Complex.normSq_apply]
  have hre : (Complex.cos ↑(2 * Real.pi * x) + Complex.sin ↑(2 * Real.pi * x) * Complex.I - 1).re =
      Real.cos (2 * Real.pi * x) - 1 := by
    simp only [← Complex.ofReal_cos, ← Complex.ofReal_sin, Complex.sub_re, Complex.add_re,
      Complex.ofReal_re, Complex.mul_re, Complex.I_re, Complex.I_im, Complex.ofReal_im,
      Complex.one_re, mul_zero, mul_one, sub_zero, add_zero]
  have him : (Complex.cos ↑(2 * Real.pi * x) + Complex.sin ↑(2 * Real.pi * x) * Complex.I - 1).im =
      Real.sin (2 * Real.pi * x) := by
    simp only [← Complex.ofReal_cos, ← Complex.ofReal_sin, Complex.sub_im, Complex.add_im,
      Complex.ofReal_im, Complex.mul_im, Complex.I_re, Complex.I_im, Complex.ofReal_re,
      Complex.one_im, mul_zero, mul_one, zero_add, add_zero, sub_zero]
  rw [hre, him]
  have hcos : Real.cos (2 * Real.pi * x) = 1 - 2 * Real.sin (Real.pi * x) ^ 2 := by
    have h1 : 2 * Real.pi * x = 2 * (Real.pi * x) := by ring
    have h2 := Real.cos_two_mul' (Real.pi * x)
    have h3 := Real.sin_sq_add_cos_sq (Real.pi * x)
    rw [h1]
    linarith
  have hpyth : Real.sin (2 * Real.pi * x) ^ 2 + Real.cos (2 * Real.pi * x) ^ 2 = 1 :=
    Real.sin_sq_add_cos_sq (2 * Real.pi * x)
  nlinarith

private theorem exp_two_pi_I_eq_one_iff (x : ℝ) :
    Complex.exp (2 * Real.pi * Complex.I * (x : ℂ)) = 1 ↔ Real.sin (Real.pi * x) = 0 := by
  constructor
  · intro h
    have h0 : Complex.normSq (Complex.exp (2 * Real.pi * Complex.I * (x : ℂ)) - 1) = 0 := by
      simp [h]
    rw [normSq_exp_two_pi_I_sub_one] at h0
    nlinarith
  · intro h
    have h0 : Complex.normSq (Complex.exp (2 * Real.pi * Complex.I * (x : ℂ)) - 1) = 0 := by
      rw [normSq_exp_two_pi_I_sub_one, h]
      ring
    exact sub_eq_zero.mp (Complex.normSq_eq_zero.mp h0)

private noncomputable def fejerAmp (M : ℕ) (θ : ℝ) : ℂ :=
  ((M : ℂ)⁻¹) * ∑ j ∈ Finset.range M, (Complex.exp (2 * Real.pi * Complex.I * (θ : ℂ))) ^ j

private theorem normSq_fejerAmp (M : ℕ) (hM : M ≠ 0) (θ : ℝ) :
    Complex.normSq (fejerAmp M θ) = fejerKernel M θ := by
  unfold fejerAmp fejerKernel
  simp only [hM, ↓reduceIte]
  set w : ℂ := Complex.exp (2 * Real.pi * Complex.I * (θ : ℂ))
  by_cases hs : Real.sin (Real.pi * θ) = 0
  · simp only [hs, ↓reduceIte]
    have hw : w = 1 := (exp_two_pi_I_eq_one_iff θ).mpr hs
    have hM' : (M : ℂ) ≠ 0 := Nat.cast_ne_zero.mpr hM
    simp [hw, hM']
  · simp only [hs, ↓reduceIte]
    have hw : w ≠ 1 := fun h => hs ((exp_two_pi_I_eq_one_iff θ).mp h)
    have hsub : w - 1 ≠ 0 := sub_ne_zero.mpr hw
    have hgeom : ∑ j ∈ Finset.range M, w ^ j = (w ^ M - 1) / (w - 1) := by
      apply eq_div_of_mul_eq hsub
      exact geom_sum_mul w M
    have hwM : w ^ M = Complex.exp (2 * Real.pi * Complex.I * ((M * θ : ℝ) : ℂ)) := by
      dsimp [w]
      rw [← Complex.exp_nat_mul]
      congr 1
      push_cast
      ring
    rw [hgeom, hwM, map_mul, map_inv₀, map_div₀, Complex.normSq_natCast,
      normSq_exp_two_pi_I_sub_one (M * θ), normSq_exp_two_pi_I_sub_one θ]
    have hMr : (M : ℝ) ≠ 0 := Nat.cast_ne_zero.mpr hM
    have harg : Real.pi * (M * θ) = Real.pi * M * θ := by ring
    rw [harg]
    field_simp [hMr, hs]

private theorem geom_sum_root_of_unity (M : ℕ) (hM : M ≠ 0) (j l : ℕ)
    (hj : j < M) (hl : l < M) :
    ∑ u ∈ Finset.range M,
      (Complex.exp (-(2 * Real.pi * Complex.I * (((j : ℝ) - (l : ℝ)) / M : ℝ)))) ^ u =
      if j = l then (M : ℂ) else 0 := by
  by_cases hjl : j = l
  · subst hjl
    simp
  · simp only [hjl, ↓reduceIte]
    set x : ℝ := -(((j : ℝ) - (l : ℝ)) / M)
    set ζ : ℂ := Complex.exp (2 * Real.pi * Complex.I * (x : ℂ))
    have harg : -(2 * Real.pi * Complex.I * ((((j : ℝ) - (l : ℝ)) / M : ℝ) : ℂ)) =
        2 * Real.pi * Complex.I * (x : ℂ) := by
      dsimp [x]
      push_cast
      ring
    simp_rw [harg]
    have hζM : ζ ^ M = 1 := by
      dsimp [ζ]
      rw [← Complex.exp_nat_mul]
      have hMr : (M : ℝ) ≠ 0 := Nat.cast_ne_zero.mpr hM
      have hexp : (M : ℂ) * (2 * Real.pi * Complex.I * (x : ℂ)) =
          2 * Real.pi * Complex.I * (((((l : ℤ) - (j : ℤ)) : ℤ) : ℝ) : ℂ) := by
        dsimp [x]
        push_cast
        field_simp [hMr]
        ring
      rw [hexp, exp_two_pi_I_eq_one_iff]
      rw [mul_comm Real.pi]
      exact Real.sin_int_mul_pi ((l : ℤ) - (j : ℤ))
    have hζne : ζ ≠ 1 := by
      intro h1
      have hsin0 : Real.sin (Real.pi * x) = 0 := (exp_two_pi_I_eq_one_iff x).mp h1
      have hMr : (0 : ℝ) < (M : ℝ) := Nat.cast_pos.mpr (Nat.pos_of_ne_zero hM)
      have hpos_abs : 0 < |((j : ℝ) - (l : ℝ)) / M| := by
        rw [abs_div, abs_of_pos hMr]
        apply div_pos
        · exact abs_pos.mpr (sub_ne_zero.mpr (by exact_mod_cast hjl))
        · exact hMr
      have hlt_one : |((j : ℝ) - (l : ℝ)) / M| < 1 := by
        rw [abs_div, abs_of_pos hMr, div_lt_one hMr]
        have hj' : (j : ℝ) < (M : ℝ) := Nat.cast_lt.mpr hj
        have hl' : (l : ℝ) < (M : ℝ) := Nat.cast_lt.mpr hl
        have hj0 : (0 : ℝ) ≤ j := Nat.cast_nonneg j
        have hl0 : (0 : ℝ) ≤ l := Nat.cast_nonneg l
        rw [abs_lt]
        constructor <;> linarith
      have hsin_pos : 0 < Real.sin (Real.pi * |((j : ℝ) - (l : ℝ)) / M|) := by
        apply Real.sin_pos_of_pos_of_lt_pi
        · exact mul_pos Real.pi_pos hpos_abs
        · calc
            Real.pi * |((j : ℝ) - (l : ℝ)) / M| < Real.pi * 1 :=
              mul_lt_mul_of_pos_left hlt_one Real.pi_pos
            _ = Real.pi := mul_one Real.pi
      have hsin_abs : |Real.sin (Real.pi * x)| =
          Real.sin (Real.pi * |((j : ℝ) - (l : ℝ)) / M|) := by
        rcases le_total ((j : ℝ) - (l : ℝ)) 0 with hle | hge
        · have hdiv : ((j : ℝ) - (l : ℝ)) / M ≤ 0 := div_nonpos_of_nonpos_of_nonneg hle hMr.le
          have hx : x = |((j : ℝ) - (l : ℝ)) / M| := by
            dsimp [x]
            rw [abs_of_nonpos hdiv]
          rw [hx, abs_of_pos hsin_pos]
        · have hdiv : 0 ≤ ((j : ℝ) - (l : ℝ)) / M := div_nonneg hge hMr.le
          have hx : x = -|((j : ℝ) - (l : ℝ)) / M| := by
            dsimp [x]
            rw [abs_of_nonneg hdiv]
          rw [hx, mul_neg, Real.sin_neg, abs_neg, abs_of_pos hsin_pos]
      rw [hsin0, abs_zero] at hsin_abs
      linarith
    have hmul : (∑ u ∈ Finset.range M, ζ ^ u) * (ζ - 1) = 0 := by
      rw [geom_sum_mul, hζM, sub_self]
    exact (mul_eq_zero.mp hmul).resolve_right (sub_ne_zero.mpr hζne)

/-- Fejér grid normalization predicate: summing `F_M(φ - u/M)` over `u ∈ Fin M` equals `1`. -/
@[expose] def FejerGridNormalized (M : ℕ) : Prop :=
  ∀ φ : ℝ, ∑ u : Fin M, fejerKernel M (φ - (u.val : ℝ) / M) = 1

/-- Unconditional Fejér grid normalization: for every `M ≥ 1` and every `φ : ℝ`,
`∑_{u=0}^{M-1} F_M(φ - u/M) = 1`. -/
theorem fejerKernel_grid_sum_eq_one {M : ℕ} (hM : M ≠ 0) (φ : ℝ) :
    ∑ u : Fin M, fejerKernel M (φ - (u.val : ℝ) / M) = 1 := by
  apply Complex.ofReal_injective
  push_cast
  have hterm : ∀ u : Fin M,
      ((fejerKernel M (φ - (u.val : ℝ) / M) : ℝ) : ℂ) =
        fejerAmp M (φ - (u.val : ℝ) / M) *
          starRingEnd ℂ (fejerAmp M (φ - (u.val : ℝ) / M)) := by
    intro u
    rw [← normSq_fejerAmp M hM, Complex.mul_conj]
  simp_rw [hterm]
  rw [Fin.sum_univ_eq_sum_range (fun u =>
    fejerAmp M (φ - (u : ℝ) / M) * starRingEnd ℂ (fejerAmp M (φ - (u : ℝ) / M)))]
  have hexpand : ∀ u : ℕ,
      fejerAmp M (φ - (u : ℝ) / M) * starRingEnd ℂ (fejerAmp M (φ - (u : ℝ) / M)) =
        ((M : ℂ)⁻¹ * (M : ℂ)⁻¹) *
          ∑ j ∈ Finset.range M, ∑ l ∈ Finset.range M,
            Complex.exp (2 * Real.pi * Complex.I * (((j : ℝ) - (l : ℝ)) * φ : ℝ)) *
              (Complex.exp (-(2 * Real.pi * Complex.I * (((j : ℝ) - (l : ℝ)) / M : ℝ)))) ^ u := by
    intro u
    unfold fejerAmp
    rw [map_mul, map_inv₀, map_natCast, map_sum]
    have hmul :
        ((M : ℂ)⁻¹ * ∑ j ∈ Finset.range M,
            Complex.exp (2 * Real.pi * Complex.I * ↑(φ - (u : ℝ) / M)) ^ j) *
          ((M : ℂ)⁻¹ * ∑ l ∈ Finset.range M,
            starRingEnd ℂ
              (Complex.exp (2 * Real.pi * Complex.I * ↑(φ - (u : ℝ) / M)) ^ l)) =
        ((M : ℂ)⁻¹ * (M : ℂ)⁻¹) *
          ((∑ j ∈ Finset.range M,
              Complex.exp (2 * Real.pi * Complex.I * ↑(φ - (u : ℝ) / M)) ^ j) *
            (∑ l ∈ Finset.range M,
              starRingEnd ℂ
                (Complex.exp (2 * Real.pi * Complex.I * ↑(φ - (u : ℝ) / M)) ^ l))) := by
      ring
    rw [hmul, Finset.sum_mul]
    congr 1
    apply Finset.sum_congr rfl
    intro j _
    rw [Finset.mul_sum]
    apply Finset.sum_congr rfl
    intro l _
    rw [← Complex.exp_nat_mul, map_pow, ← Complex.exp_conj, ← Complex.exp_nat_mul,
      ← Complex.exp_add, ← Complex.exp_nat_mul, ← Complex.exp_add]
    congr 1
    simp only [map_mul, Complex.conj_ofReal, Complex.conj_I, map_ofNat]
    push_cast
    ring
  simp_rw [hexpand, ← Finset.mul_sum]
  rw [Finset.sum_comm]
  have hinner :
      ∑ j ∈ Finset.range M,
        ∑ u ∈ Finset.range M,
          ∑ l ∈ Finset.range M,
            Complex.exp (2 * Real.pi * Complex.I * (((j : ℝ) - (l : ℝ)) * φ : ℝ)) *
              (Complex.exp (-(2 * Real.pi * Complex.I * (((j : ℝ) - (l : ℝ)) / M : ℝ)))) ^ u =
      ∑ j ∈ Finset.range M, (M : ℂ) := by
    apply Finset.sum_congr rfl
    intro j hj
    rw [Finset.sum_comm]
    have hinner2 :
        ∑ l ∈ Finset.range M,
          ∑ u ∈ Finset.range M,
            Complex.exp (2 * Real.pi * Complex.I * (((j : ℝ) - (l : ℝ)) * φ : ℝ)) *
              (Complex.exp (-(2 * Real.pi * Complex.I * (((j : ℝ) - (l : ℝ)) / M : ℝ)))) ^ u =
        ∑ l ∈ Finset.range M, if j = l then (M : ℂ) else 0 := by
      apply Finset.sum_congr rfl
      intro l hl
      rw [← Finset.mul_sum,
        geom_sum_root_of_unity M hM j l (Finset.mem_range.mp hj) (Finset.mem_range.mp hl)]
      by_cases hjl : j = l
      · subst hjl
        simp
      · simp [hjl]
    rw [hinner2]
    simp [hj]
  rw [hinner, Finset.sum_const, Finset.card_range, nsmul_eq_mul]
  have hM' : (M : ℂ) ≠ 0 := Nat.cast_ne_zero.mpr hM
  field_simp [hM']

/-- Every `M ≥ 1` satisfies `FejerGridNormalized M`. -/
theorem fejerGridNormalized_of_ne_zero {M : ℕ} (hM : M ≠ 0) : FejerGridNormalized M :=
  fejerKernel_grid_sum_eq_one hM

/-- Ideal semiclassical Shor-ECDLP record law (`eq:ideal`):
`P(u, v | d) = (1/r) ∑_{k ∈ ZMod r} F_{Ma}(k/r - u/Ma) F_{Mb}((kd)/r - v/Mb)`. -/
noncomputable def idealRecordLaw (r Ma Mb : ℕ) [NeZero r]
    (d : ZMod r) (u : Fin Ma) (v : Fin Mb) : ℝ :=
  (1 / (r : ℝ)) *
    ∑ k : ZMod r,
      fejerKernel Ma ((k.val : ℝ) / r - (u.val : ℝ) / Ma) *
      fejerKernel Mb (((k * d).val : ℝ) / r - (v.val : ℝ) / Mb)

theorem idealRecordLaw_def (r Ma Mb : ℕ) [NeZero r]
    (d : ZMod r) (u : Fin Ma) (v : Fin Mb) :
    idealRecordLaw r Ma Mb d u v =
      (1 / (r : ℝ)) *
        ∑ k : ZMod r,
          fejerKernel Ma ((k.val : ℝ) / r - (u.val : ℝ) / Ma) *
          fejerKernel Mb (((k * d).val : ℝ) / r - (v.val : ℝ) / Mb) := by
  rfl

/-- Equivalent unreduced-product form of `eq:ideal`, replacing `(k * d).val / r` by
`(k.val * d.val) / r` using `1`-periodicity of the Fejér kernel. -/
theorem idealRecordLaw_eq_unreduced (r Ma Mb : ℕ) [NeZero r]
    (d : ZMod r) (u : Fin Ma) (v : Fin Mb) :
    idealRecordLaw r Ma Mb d u v =
      (1 / (r : ℝ)) *
        ∑ k : ZMod r,
          fejerKernel Ma ((k.val : ℝ) / r - (u.val : ℝ) / Ma) *
          fejerKernel Mb (((k.val : ℝ) * (d.val : ℝ)) / r - (v.val : ℝ) / Mb) := by
  unfold idealRecordLaw
  congr 1
  apply Finset.sum_congr rfl
  intro k _
  congr 1
  have hr : (r : ℝ) ≠ 0 := Nat.cast_ne_zero.mpr (NeZero.ne r)
  have hdiv : (k.val : ℝ) * (d.val : ℝ) =
      (((k * d).val : ℕ) : ℝ) + ((k.val * d.val / r : ℕ) : ℝ) * (r : ℝ) := by
    have hnat : k.val * d.val = (k * d).val + r * (k.val * d.val / r) := by
      rw [ZMod.val_mul, add_comm, Nat.div_add_mod]
    have hcast : ((k.val * d.val : ℕ) : ℝ) = (((k * d).val + r * (k.val * d.val / r) : ℕ) : ℝ) :=
      congrArg (Nat.cast : ℕ → ℝ) hnat
    push_cast at hcast
    linarith
  have hshift :
      ((k.val : ℝ) * (d.val : ℝ)) / r - (v.val : ℝ) / Mb =
        (((k * d).val : ℝ) / r - (v.val : ℝ) / Mb) + ((k.val * d.val / r : ℕ) : ℤ) := by
    rw [hdiv, Int.cast_natCast]
    field_simp [hr]
    ring
  rw [hshift, fejerKernel_periodic_int]

/-- Every probability entry of the ideal record law is nonnegative. -/
theorem idealRecordLaw_nonneg (r Ma Mb : ℕ) [NeZero r]
    (d : ZMod r) (u : Fin Ma) (v : Fin Mb) :
    0 ≤ idealRecordLaw r Ma Mb d u v := by
  unfold idealRecordLaw
  apply mul_nonneg
  · positivity
  · apply Finset.sum_nonneg
    intro k _
    exact mul_nonneg (fejerKernel_nonneg _ _) (fejerKernel_nonneg _ _)

private def zmodMulRightEquiv {r : ℕ} (d : (ZMod r)ˣ) : Equiv (ZMod r) (ZMod r) where
  toFun k := k * (d : ZMod r)
  invFun k := k * ((d⁻¹ : (ZMod r)ˣ) : ZMod r)
  left_inv k := by dsimp only; rw [mul_assoc, Units.mul_inv, mul_one]
  right_inv k := by dsimp only; rw [mul_assoc, Units.inv_mul, mul_one]

/-- Swap symmetry (`thm:generalr`): for `Ma = Mb = M` and any unit key `d ∈ (ZMod r)ˣ`,
swapping registers maps key `d` to key `d⁻¹`, i.e., `P(v, u | d) = P(u, v | d⁻¹)`. -/
theorem idealRecordLaw_swap_symmetry (r M : ℕ) [NeZero r]
    (d : (ZMod r)ˣ) (u v : Fin M) :
    idealRecordLaw r M M (d : ZMod r) v u =
      idealRecordLaw r M M ((d⁻¹ : (ZMod r)ˣ) : ZMod r) u v := by
  unfold idealRecordLaw
  congr 1
  refine Finset.sum_equiv (zmodMulRightEquiv d) (fun _ => by simp) ?_
  intro k _
  change
    fejerKernel M ((k.val : ℝ) / r - (v.val : ℝ) / M) *
      fejerKernel M (((k * (d : ZMod r)).val : ℝ) / r - (u.val : ℝ) / M) =
    fejerKernel M (((k * (d : ZMod r)).val : ℝ) / r - (u.val : ℝ) / M) *
      fejerKernel M (((k * (d : ZMod r) * ((d⁻¹ : (ZMod r)ˣ) : ZMod r)).val : ℝ) / r -
        (v.val : ℝ) / M)
  have hcancel : k * (d : ZMod r) * ((d⁻¹ : (ZMod r)ˣ) : ZMod r) = k := by
    rw [mul_assoc, Units.mul_inv, mul_one]
  rw [hcancel, mul_comm]

/-- Swap symmetry for any prime order `r` and nonzero key `d : ZMod r` (`thm:generalr`). -/
theorem idealRecordLaw_swap_symmetry_prime (r M : ℕ) [Fact (Nat.Prime r)]
    (d : ZMod r) (hd : d ≠ 0) (u v : Fin M) :
    idealRecordLaw r M M d v u = idealRecordLaw r M M d⁻¹ u v := by
  let du : (ZMod r)ˣ := Units.mk0 d hd
  have h := idealRecordLaw_swap_symmetry r M du u v
  simpa [du] using h

/-- Explicit closed form for the register-`a` marginal, independent of the key `d`. -/
theorem idealRecordLaw_marginal_u (r Ma Mb : ℕ) [NeZero r] (hMb : Mb ≠ 0)
    (d : ZMod r) (u : Fin Ma) :
    ∑ v : Fin Mb, idealRecordLaw r Ma Mb d u v =
      (1 / (r : ℝ)) * ∑ k : ZMod r, fejerKernel Ma ((k.val : ℝ) / r - (u.val : ℝ) / Ma) := by
  unfold idealRecordLaw
  rw [← Finset.mul_sum, Finset.sum_comm]
  congr 1
  apply Finset.sum_congr rfl
  intro k _
  rw [← Finset.mul_sum, fejerKernel_grid_sum_eq_one hMb, mul_one]

/-- Single-register marginal key-invariance for register `a`: the `u`-marginal is identical for all
keys `d₁, d₂ ∈ ZMod r`. -/
theorem idealRecordLaw_marginal_u_indep_d (r Ma Mb : ℕ) [NeZero r] (hMb : Mb ≠ 0)
    (d₁ d₂ : ZMod r) (u : Fin Ma) :
    ∑ v : Fin Mb, idealRecordLaw r Ma Mb d₁ u v =
      ∑ v : Fin Mb, idealRecordLaw r Ma Mb d₂ u v := by
  rw [idealRecordLaw_marginal_u r Ma Mb hMb d₁ u, idealRecordLaw_marginal_u r Ma Mb hMb d₂ u]

/-- Explicit closed form for the register-`b` marginal, independent of any unit key `d`. -/
theorem idealRecordLaw_marginal_v (r Ma Mb : ℕ) [NeZero r] (hMa : Ma ≠ 0)
    (d : (ZMod r)ˣ) (v : Fin Mb) :
    ∑ u : Fin Ma, idealRecordLaw r Ma Mb (d : ZMod r) u v =
      (1 / (r : ℝ)) * ∑ k : ZMod r, fejerKernel Mb ((k.val : ℝ) / r - (v.val : ℝ) / Mb) := by
  unfold idealRecordLaw
  rw [← Finset.mul_sum, Finset.sum_comm]
  congr 1
  have h1 :
      ∑ k : ZMod r, ∑ u : Fin Ma,
        fejerKernel Ma ((k.val : ℝ) / r - (u.val : ℝ) / Ma) *
          fejerKernel Mb (((k * (d : ZMod r)).val : ℝ) / r - (v.val : ℝ) / Mb) =
      ∑ k : ZMod r, fejerKernel Mb (((k * (d : ZMod r)).val : ℝ) / r - (v.val : ℝ) / Mb) := by
    apply Finset.sum_congr rfl
    intro k _
    rw [← Finset.sum_mul, fejerKernel_grid_sum_eq_one hMa, one_mul]
  rw [h1]
  refine Finset.sum_equiv (zmodMulRightEquiv d) (fun _ => by simp) ?_
  intro k _
  rfl

/-- Single-register marginal key-invariance for register `b`: the `v`-marginal is identical for all
unit keys `d₁, d₂ ∈ (ZMod r)ˣ`. -/
theorem idealRecordLaw_marginal_v_indep_d (r Ma Mb : ℕ) [NeZero r] (hMa : Ma ≠ 0)
    (d₁ d₂ : (ZMod r)ˣ) (v : Fin Mb) :
    ∑ u : Fin Ma, idealRecordLaw r Ma Mb (d₁ : ZMod r) u v =
      ∑ u : Fin Ma, idealRecordLaw r Ma Mb (d₂ : ZMod r) u v := by
  rw [idealRecordLaw_marginal_v r Ma Mb hMa d₁ v, idealRecordLaw_marginal_v r Ma Mb hMa d₂ v]

/-- The ideal record law is a normalized probability distribution over `Fin Ma × Fin Mb`. -/
theorem idealRecordLaw_sum_eq_one (r Ma Mb : ℕ) [NeZero r]
    (hMa : Ma ≠ 0) (hMb : Mb ≠ 0) (d : ZMod r) :
    ∑ u : Fin Ma, ∑ v : Fin Mb, idealRecordLaw r Ma Mb d u v = 1 := by
  simp_rw [idealRecordLaw_marginal_u r Ma Mb hMb d]
  rw [← Finset.mul_sum, Finset.sum_comm]
  have hsum : ∑ k : ZMod r, ∑ u : Fin Ma,
      fejerKernel Ma ((k.val : ℝ) / r - (u.val : ℝ) / Ma) = (r : ℝ) := by
    simp_rw [fejerKernel_grid_sum_eq_one hMa]
    simp [ZMod.card]
  rw [hsum]
  have hr : (r : ℝ) ≠ 0 := Nat.cast_ne_zero.mpr (NeZero.ne r)
  field_simp [hr]

/-! ## Section 5: KAT Non-Self-Inverse Condition -/

/-- For any prime order `r`, the self-inverse keys in `ZMod r` are exactly `{1, -1}`. -/
theorem kat_self_inverse_iff_prime (r : ℕ) [Fact (Nat.Prime r)] (k : ZMod r) :
    k * k = 1 ↔ k = 1 ∨ k = -1 :=
  mul_self_eq_one_iff

/-- In `ZMod 11`, the registered KAT keys `2` and `3` are not self-inverse (`k * k ≠ 1`), whereas
`1` and `10` are the exact self-inverse keys (`1 * 1 = 1` and `10 * 10 = 1`). -/
theorem kat_keys_two_three_not_self_inverse :
    (∀ k ∈ ({2, 3} : Finset (ZMod 11)), k * k ≠ 1) ∧
    (1 : ZMod 11) * 1 = 1 ∧
    (10 : ZMod 11) * 10 = 1 := by
  decide

end

end Papers.shor_ecdlp_f7_benchmark_2026
