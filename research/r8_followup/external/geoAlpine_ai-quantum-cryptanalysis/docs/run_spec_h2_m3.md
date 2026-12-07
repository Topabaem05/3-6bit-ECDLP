# Ready-to-fire run spec — physical H2-1 m=3 confirmation

**Purpose.** The moment Quantinuum access opens, this is the *exact* run to
submit and the *exact* analysis to apply — no new decisions, no parameter
tuning, no statistic selection. It binds together the pre-registration
(`preregistration_hardware_m3.md`) and the de-risk tooling into one executable
checklist, so the paid run is confirmatory and cannot be p-hacked.

## The circuit (frozen)

| field | value |
|---|---|
| challenge | `get_challenge(4)` — 4-bit, n=7, d_true=6 |
| oracle | **dense** (`DenseUnitaryOracle`); m=3 dense is optimal here (ripple heavier) |
| t | **6** (sweet spot t = m+3; t=5 loses the likelihood booster) |
| qubits | 15 (2·6 + 3) — fits H2 (56q) trivially |
| 2q gates | ~643 (native compile trims ~15–30%) |
| builder | `quimb_simulate.build_shor_circuit(curve, G, Q, n=7, t=6)` — same object as every emulator run |

This is the **identical circuit** that produced the genuine-signal datapoint on
the H2-1E emulator. Do not modify it.

## Target & sample size (frozen)

- **Target: `h2-1` (physical QPU)** — NOT `h2-1e` (emulator). This is the whole
  point: remove the "emulator" qualifier.
- **N = 256 valid-vote shots minimum (~300 raw shots)**; **target 512** if budget
  allows. Covers a physical vote down to ≈0.45 / ≈0.40 at power ≥0.9
  (`hnp_shot_budget.py`). The emulator used 230.
- **≥ 2 replicate runs** (separate jobs) for the per-run tally.
- **No optional stopping.** N is fixed before submission; do not add shots after
  seeing a p-value.

## Pre-flight (free, do first)

0. **Pipeline dress rehearsal — DONE & PASSING (`scripts/dress_rehearsal.py`).**
   The full frozen flow (generate fresh H2-class sim → real-schema JSON →
   load_run → convention lock → S1 → S2 → decision) was rehearsed end-to-end on
   data the pipeline was NOT calibrated on: the d-blind lock picked rev=False
   (collision 0.447 vs 0.185, determined), S1 p_LR=0.0003, S2 vote 0.724
   (p=0.0003) → SIGNAL CONFIRMED. The execution path is validated; re-run any
   time to re-confirm before submitting.
1. **Free syntax check on `h2-1sc`** (syntax checker) — confirm the job compiles
   before spending HQC. (`azure_quantum_submit.py --target h2-1sc`, or the Nexus
   equivalent on the direct-PAYG route.) **DONE & PASSING (2026-06-02):** the
   exact m=3/t=6 dense circuit submitted to `quantinuum.sim.h2-1sc` compiled and
   returned DONE — our submission is valid on the Quantinuum stack. Separately,
   the full cloud submit→queue→fetch→analysis round-trip was validated for free
   on `ionq.simulator` (0 AQT): the noiseless positive control fired
   (p_LR=0.0003, reverse=False — a third independent confirmation of the
   convention), and the aria-1 noise model returned null (p_LR=0.18, consistent
   with IonQ being below threshold). The cloud execution path works end-to-end.
2. Confirm the HQC quote in writing and compute the run cost (~210–400 HQC/run;
   `quantinuum_cost_estimator.py`). Get sign-off before submitting to `h2-1`.
3. Record the device's documented register/bit order (for cross-checking the
   convention lock — but the lock decides, not this).

## Analysis pipeline (frozen — run verbatim on the returned counts)

Drop the physical counts into the **same scripts, no edits**:

1. **Convention lock (d-blind), `hnp_convention_lock.py`:** pick
   `rev* = argmax_rev collision(index-ratio votes)`. Expect `rev=False` with the
   vote collision clearly above 1/n. If neither rev clears the floor → **no
   signal → report the null** (verification-filter regime); stop.
2. **S1 (headline), `hnp_score_matrix.py`:** residual best-dc z permutation test
   (`_nll_scores_np`, 3000 perms, seed 20260529) under `rev*`, pooled.
   **Confirm H1 iff pooled `p_LR < 0.05`.**
3. **S2 (cross-check), `hnp_m5_discriminate.py`:** index-ratio d-class vote
   permutation test (3000 perms, seed 20260601) under `rev*`, pooled. Report
   vote + bootstrap CI (`hnp_fidelity_ordering.py` style).
4. **Per-run tally:** each replicate's `p_LR` with Holm–Bonferroni; descriptive.
5. **One-screen summary:** `reproduce.py` regenerates the headline table; add the
   physical row beside the emulator/IBM rows.

## Decision (frozen)

- Pooled S1 `p_LR < 0.05` → **physical genuine signal CONFIRMED**; the "emulator"
  qualifier is removed from the project headline.
- Pooled S1 `p_LR ≥ 0.05` at the committed N → **H1 not confirmed**; physical
  H2-1 is in the verification-filter regime at this shot count. Report with equal
  prominence; re-estimate shots with this run pooled in (`hnp_power_analysis.py`).
- Either way: record the result, do not re-tune the analysis to change it.

## Why this run is de-risked

| failure mode | mitigation | evidence |
|---|---|---|
| wrong device bit-order → real signal looks null | d-blind convention lock | `hnp_convention_lock.py` recovers rev=False on H2-230 (0.385 vs 0.172) |
| QPU worse than emulator → underpowered | N sized against degradation | `hnp_shot_budget.py`: N=256 covers vote↓0.45 |
| readout/SPAM error | shown tolerant | `hnp_readout_robustness.py`: signal survives p_ro=0.05 |
| post-hoc statistic/convention selection | pre-registered + frozen seeds | `preregistration_hardware_m3.md` |
| feasibility unknown | anchored to fidelity | `hnp_noise_anchor.py`: real point on the curve, m=5 also feasible |

## Access routes (cheapest viable first)

1. **Quantinuum direct PAYG / Nexus** (pytket) — the intended route; HQC unit
   price pending sales (Quantinuum Japan inquiry outstanding). ~$2.6–5K/run.
2. QCUP / OLCF free credits — JP eligibility unconfirmed (likely no).
3. Azure `h2-1` — subscription-only ($125k/mo); **do not use**.

Gate: the run is fully specified and de-risked; the only remaining blocker is the
HQC quote / access (external). When it opens, execute this spec top to bottom.
