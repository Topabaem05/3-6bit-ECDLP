# Why the index-ratio recovers d — a derivation

**$0 plan item ③ (consolidate-as-record).** The index-ratio
`d = s_k · s_j⁻¹ mod n` was found empirically (the dominant peaks satisfy
`s_k ≡ d·s_j`, `scripts/hnp_m5_peaks.py`). This note derives it from the
Shor-ECDLP peak structure, so it is a *derived* extractor, not a coincidence —
and the derivation explains its two observed virtues: **immunity to
multiplicative aliasing** and the **absence of ±d degeneracy** (noiseless
`n−d` mass = 0%, `scripts/hnp_index_orientation.py`).

## Setup

ECDLP: a known generator `G` of a cyclic group of order `n`, and `Q = d·G` for
the unknown discrete log `d ∈ ℤ_n`. The two-register Shor circuit prepares

  |a⟩|b⟩  over a, b ∈ {0,…,M−1}  (M = 2^t per counting register),

and the oracle maps the point register to `a·G + b·Q = (a + b·d)·G`. Writing
each group element by its subgroup index `ℓ = a + b·d mod n`
(`build_subgroup_index`), the point register holds `|ℓ⟩`.

## The phase the QFT sees

Measuring (or analysing) the point register in its Fourier basis labels it by a
random eigenvalue index `c ∈ ℤ_n`: the component with label `c` carries the
phase `exp(2πi·c·ℓ/n) = exp(2πi·c·(a + b·d)/n)`. As a function of the two
counting registers this **factorises**:

  exp(2πi · (c) · a / n) · exp(2πi · (c·d) · b / n).

So register A sees a pure frequency `c/n` and register B a pure frequency
`c·d/n`, *with the same random c*. The inverse QFT on each register
(`inverse_qft`) therefore peaks at the integer frequencies nearest those:

  j ≈ round(M · c / n),     k ≈ round(M · (c·d mod n) / n).

## Reading d as a ratio of indices

Map each measured frequency back to its Shor index by rounding
(`sidx(v) = round(v·n/M) mod n`):

  s_j = round(j·n/M) mod n = c,
  s_k = round(k·n/M) mod n = c·d mod n.

Hence, whenever `gcd(c, n) = 1` (so `c` is invertible),

  **s_k · s_j⁻¹ ≡ (c·d) · c⁻¹ ≡ d   (mod n).**

The unknown eigenvalue label `c` **cancels in the ratio**. ∎

## Why this is better than a difference/score in M-space

- **Aliasing immunity.** Each measurement lands on a *different* random `c`
  (a different peak). A statistic in M-space that looks for `k ≡ d·j` must
  contend with `c` scaling both coordinates by an unknown factor — the
  "multiplicative alias" that defeated the earlier attempts (commits around the
  m=5 ladder). The *ratio* divides `c` out, so every peak, whatever its `c`,
  reports the same `d`. This is exactly why rounding to indices **first** and
  then taking the ratio works where M-space scoring did not.

- **No ±d degeneracy.** The sign/label ambiguity `c ↔ n−c` (the two ways the
  Fourier label can appear) scales *both* `s_j` and `s_k` by `−1`, so the ratio
  is unchanged: `(−c·d)/(−c) = d`. The recovered quantity is therefore `d`
  *itself*, not the unordered pair `{d, n−d}`. The residual score, which keys on
  `|s_k − d·s_j|`-type quantities, is symmetric under `d ↔ n−d` and so is
  fundamentally ±d-degenerate; the ratio is not. This predicts the observed
  noiseless `n−d` mass of **0%**, confirmed at n=31 and n=79.

- **Orientation is intrinsic.** `s_k/s_j` gives `d`; the opposite direction
  `s_j/s_k` gives `d⁻¹`. These differ whenever `d` is not self-inverse, so the
  ratio *direction* is a real, n-independent choice — not a convention fit to
  one dataset. At n=7 the two collapse only because `d=6` is self-inverse
  (`6·6≡1 mod 7`); at n=31/79 they separate and `s_k/s_j` is the one that
  yields the true `d` (verified in `hnp_index_orientation.py`).

## Under noise

Noise spreads the peaks and mixes in non-dominant `(j,k)` cells, so a fraction
of shots vote a wrong `d`. The d-class vote fraction therefore **decreases
monotonically with fidelity**, from ~1 at zero noise toward the uniform floor
`2/n` when the device is too noisy to keep the peak structure — the
discriminator behaviour confirmed in simulation
(`hnp_m5_noisy_quimb.py`, `hnp_noise_anchor.py`) and on real hardware (H2-1E
vote 0.65 vs IBM ≈ floor). The derivation above is the *noiseless skeleton*;
the genuine-signal test asks whether enough of that skeleton survives the
device's noise to beat the shuffle null.

## Scope

This derivation assumes the idealised peak locations; it explains why the
extractor is correct and ±d-free, not how many shots are needed under a given
noise level (that is the power/anchor analysis). It does not remove the
emulator→physical-QPU gap.
