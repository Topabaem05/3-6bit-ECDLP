# Pre-registration — physical-QPU confirmation of the m=3 genuine-signal datapoint

**Status:** PRE-REGISTERED (analysis frozen before any physical-QPU run).
**Date:** 2026-06-02. **Frozen analysis SHA:** `6ec85dc` (scripts named below).
**Scope:** confirm, on a *physical* trapped-ion QPU, the genuine collective
quantum signal already observed on the Quantinuum H2-1 **emulator** at m=3
(n=7). This document fixes the hypotheses, statistics, null model, convention,
sample size, and decision rule **before** the paid run, so that run is
*confirmatory*, not exploratory. Numbers below are the emulator priors that
motivate the test; the physical run will not be used to re-tune any of them.

---

## 1. Background and the single claim under test

On an identical m=3 (n=7) Shor-ECDLP circuit, a permutation test for cross-shot
Hidden-Number-Problem (HNP) d-class structure is **positive on Quantinuum H2-1
emulator** noise and **negative on IBM Heron r2** hardware (the
verification-filter regime). The headline is therefore an *emulator* datapoint.

**H1 (to be confirmed):** the same test is **positive on a physical H2-1 QPU**
at a pre-committed shot count — i.e. the emulator was not optimistic and the
genuine j–k correlation survives real device noise.

**H0 (null):** the physical-QPU data is indistinguishable from the
marginal-preserving shuffle null — no genuine collective signal (the
verification-filter regime, as IBM hardware already exhibits).

This is the only claim the paid run is allowed to settle. A positive result
removes the "emulator" qualifier from the project's headline; a negative result
is reported as "the emulator was optimistic; physical H2-1 sits in the
verification-filter regime at this shot count," with equal prominence.

---

## 2. Statistics (both are reported; neither is dropped post hoc)

Per the project decision (2026-06-02) the residual score and the index-ratio
are **kept side-by-side**; both are pre-registered as co-primary, with the
residual likelihood test as the headline and the index-ratio as the
±d-degeneracy-free cross-check.

- **S1 — residual best-dc z (headline).** `scripts/hnp_score_matrix.py`.
  Statistic: best d-class `z` of the squared-residual / likelihood scorer.
  `p_LR` (likelihood) is the headline, `p_sq` (squared residual) the
  conservative cross-check.
- **S2 — index-ratio d-class vote (cross-check).** `scripts/hnp_m5_discriminate.py`.
  Statistic: fraction of shots whose index-ratio `d = s_k·s_j⁻¹ mod n` lands in
  the d-class. Carries **no ±d degeneracy** (orientation verified
  n-independent, `scripts/hnp_index_orientation.py`); uniform baseline `2/n`.

Both use the **same null and the same frozen convention** (§3–§4).

## 3. Null model (frozen)

Per run, shuffle the per-shot `k` against `j` (random permutation of the `k`
column), recomputing the statistic each time. This destroys the quantum j–k
correlation while preserving **both marginals**, so a positive result is
correlation, not a marginal artifact. **3000 permutations.** Seeds frozen:
S1 `seed=20260529`, S2 `seed=20260601`. The permutation null for S2 is exactly
the uniform `2/n` (verified — no rounding bias).

## 4. Convention (frozen)

`rev=False`, calibrated once on the H2-230 emulator run and **frozen**.
Orientation is verified n-independent in simulation (`hnp_index_orientation.py`:
`s_k/s_j` votes the true d at n=7/31/79, never d⁻¹/n−d), so the convention is
not refit per device. **The physical-QPU bit-order is the one genuinely new
unknown** — if the device's native bit-order differs, the frozen `rev=False`
could be wrong and would make a real signal look null.

**d-blind bit-order lock (added 2026-06-02, `scripts/hnp_convention_lock.py`).**
We resolve this WITHOUT peeking at the signal. The index-ratio cancels the random
eigenvalue label `c` only under the correct index convention, so the per-shot
votes *concentrate* (on whatever d is true) iff the convention is right. Rule:
pick `rev* = argmax_rev collision(votes)` — the vote-distribution collision
probability Σpᵢ², which is **d-blind** (it never references d_true, only how
concentrated the votes are) — as a pre-processing step, THEN run the frozen
d-class permutation test under that fixed `rev*`. This is non-circular: the
permutation null (shuffle k vs j under fixed `rev*`) still guards against the lock
latching onto noise — if `rev*` merely concentrated noise at a random d, the votes
would not sit in the d_true class and the test stays null. Validated on committed
data: the lock recovers the calibrated `rev=False` on the signal-bearing H2 runs
(decisively on the 230-shot run, collision 0.385 vs 0.172), and is correctly
*undetermined* on IBM (no signal → no concentration → convention moot). Reliability
is shot-dependent (a 16-shot run can tie); at the pre-committed N≥256 it is robust.
If neither `rev` clears the uniform floor, that is itself the null result
(verification-filter regime), not a convention failure.

## 5. Pre-committed sample size

Power analysis (`scripts/hnp_power_analysis.py`, S1 residual — the binding
headline statistic):
- noiseless ceiling: power ≥ 0.8 at **N ≈ 256** shots;
- H2-1E bootstrap (realistic): power **0.90 at N = 256**, 1.00 at N = 1024.

**Degradation margin (`scripts/hnp_shot_budget.py`, S2 index-ratio; exact
binomial power).** Because a physical QPU may be noisier than its emulator, we
size N against a *worse* device, not the emulator effect. The index-ratio needs
only ~38 shots at the emulator vote (0.649), but as the realised vote decays
toward the 2/n floor the budget rises: vote 0.50 → ~75 shots, 0.45 → ~150,
0.40 → ~224, 0.35 → ~600 (power 0.9). So **N = 256 valid-vote shots (~299 shots)
covers a physical vote down to ≈0.40 (a device ~40% worse than its emulator);
N = 512 (~598 shots) covers down to ≈0.35.** S1 (residual) is the binding
constraint at N ≈ 256; that same N gives S2 (index-ratio) wide margin. Below
vote ≈0.35 (near floor) no realistic N helps — that is the verification-filter
regime, to be reported as the null result.

**Pre-commit: N = 256 shots minimum per run** (the emulator headline used 230),
**target N = 512** if budget allows (power ≥ 0.95 and the degradation margin
above against a physical QPU being modestly worse than its emulator). Replicates:
**≥ 2 runs** to support the per-run tally in §6. No optional stopping: N is fixed before
submission; we do **not** add shots after seeing the p-value.

## 6. Decision rule (frozen, declared before unblinding)

- **Primary endpoint:** S1 `p_LR` on the **pooled** physical-QPU shots.
  **Confirm H1 iff pooled `p_LR < 0.05`.**
- **Co-primary cross-check:** S2 pooled `p < 0.05` (expected, but S1 governs the
  headline; a S1✓/S2✗ split is reported, not hidden).
- **Per-run tally (secondary):** report each run's `p_LR` with **Holm–Bonferroni**
  correction across the R runs; this is descriptive, not the gate.
- **Effect-size reporting:** report S2 d-class vote fraction with a bootstrap CI
  alongside every p-value (a p-value without an effect size is not sufficient).

## 7. Pre-registered expected values (emulator priors, frozen SHA `6ec85dc`)

These are what a *successful* physical run should roughly reproduce. The run is
**not** tuned to hit them; large deviations are reported.

| quantity | emulator value (prior) |
|---|---|
| S1 H2-1E pooled (294 shots) `p_LR` / `p_sq` | **0.0003 / 0.0087** ✓ |
| S1 H2-230 single (230 shots) `p_LR` / `p_sq` | 0.0003 / 0.0183 ✓ |
| S1 H2 per-run significant (p_LR<0.05) | 3/5 — [0.058, 0.076, 0.042, 0.025, 0.000] |
| S2 H2-1E pooled (294) d-class vote vs null | **0.649 vs 0.287, p=0.0003** ✓ |
| S2 H2 per-run significant | 4/5 |
| **Negative control — IBM Heron** S1 pooled (4096) | `p_LR=0.6508`, `p_sq=0.6148` ✗ |
| Negative control — IBM S2 pooled | 0.290 vs 0.288, p=0.42 ✗ |

Expected physical-QPU S2 vote: **≈ 0.65** at H2 end-to-end fidelity (the
fidelity→vote map is item ② of the $0 plan; this prior is refined there).

## 8. What would falsify H1

- Pooled S1 `p_LR ≥ 0.05` at the pre-committed N → **H1 not confirmed**;
  physical H2-1 sits in the verification-filter regime at this shot count.
  Reported with equal prominence to a positive result.
- S2 d-class vote within CI of the `2/n` floor → no index-ratio signal.
- A positive result that *requires* post-hoc convention/seed/scorer changes to
  appear → treated as **negative** (the frozen analysis must produce it).

## 9. Frozen analysis artifacts

All pinned at SHA `6ec85dc`, deterministic (fixed seeds), reproducible at $0
on the committed emulator/IBM data:
`hnp_score_matrix.py` (S1), `hnp_m5_discriminate.py` (S2),
`hnp_power_analysis.py` (sample size), `hnp_index_orientation.py` (convention).
The physical-QPU counts, once obtained, are dropped into the **same** scripts
with no edits to statistic, null, seed, or convention.
