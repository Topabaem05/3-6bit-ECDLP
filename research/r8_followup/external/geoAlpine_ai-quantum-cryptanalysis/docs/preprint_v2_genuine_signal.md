> **⚠ Superseded draft (2026-06-01).** Since this v2 the work matured into a
> framework: a **limit theorem** (the detected correlation is provably *classical*;
> genuineness is protocol-borne, not certifiable from outcome statistics —
> `scripts/hnp_genuineness_limit.py`), a recovery-free **detector suite**
> (`hnp_ratio_uniformity.py`, `hnp_cross_platform_concordance.py`), an
> **adversarial-robustness** analysis (`hnp_spoofer_defense.py`), and a
> **genuineness guard** (which reclassifies the IonQ result below as a near-floor
> false positive). The current evidence lives in those scripts and `README.md`; a
> revised writeup integrating them is in progress. Read this v2 as the historical
> 2026-06-01 snapshot — some framing here (e.g. "genuine quantum signal" without
> the classical-correlation limit, and the IonQ characterisation) is updated by
> the framework above.

# Beyond the Verification Filter

**A Statistical Boundary Between Quantum-Signal and Verification-Filter Recovery in Shor-ECDLP, and Its First Crossing on High-Fidelity Hardware-Class Noise**

*Draft v2 — 2026-06-01* — supersedes `honest_framing_preprint_outline.md` (v1, 2026-05-21)
Author: Yosuke Aoki (GeoAlpine LLC)
Target: Zenodo DOI first (no endorsement gate) → arXiv (quant-ph + cs.CR) when endorsement secured
Length target: ~6 pages
Status: numbers below are verbatim from `scripts/hnp_score_matrix.py` (run 2026-06-01)

---

## What changed from v1

v1 was a *diagnosis without a cure*: "every published ECDLP-on-hardware result,
including ours, lives in a verification-filter regime." That is still here
(Section 4) — but it is no longer the headline. Since v1 we built the
significance test the diagnosis was missing, and **found a datapoint that
passes it**: genuine, statistically-significant collective quantum signal on
Quantinuum H2-1 emulator noise (m=3), with IBM hardware as a clean negative
control. The paper is now *"we defined the boundary AND crossed it (in
emulation)."*

---

## Abstract (target ~170 words)

Public claims of "ECDLP private-key recovery on quantum hardware" — including
Q-Day Prize Round-1's prize-winning 15-bit submission (Lelli, April 2026) and
our own 22-bit world-largest run on `ibm_fez` — all close with a classical
elliptic-curve verification `d·G == Q`. We ask what the quantum hardware
actually contributed, and answer it with a **permutation test on cross-shot
Hidden-Number-Problem (HNP) d-class separation**: it shuffles each run's
per-shot `k` against `j` (destroying the quantum j–k correlation while
preserving both marginals) and asks whether the observed d-class signal could
have arisen by chance. The test is invariant to the recovered key itself,
because HNP scoring is symmetric under `d ↔ n−d` and "recovery succeeded" is
therefore *not* evidence of signal. Applied across four platforms on an
identical m=3 (n=7) circuit, the test is negative on IBM Heron r2
(pooled p ≈ 0.65, 4096 shots) — the same regime as our 22-bit headline and
Lelli's Round-1 winner — and **positive on Quantinuum H2-1 emulator noise**
(230 shots, p_LR = 0.0003, conservative p_sq = 0.018; pooled p_sq = 0.0087).
The signal tracks end-to-end fidelity, not problem size. We name the regimes,
release the test as open source, and identify physical-QPU confirmation as the
one remaining step.

---

## 1. Introduction (~1 page)

The elliptic-curve discrete-log problem (ECDLP) is the hardness assumption under
Bitcoin, TLS, and digital signatures, and Shor's algorithm breaks it in
polynomial quantum time — *in principle*. Project Eleven's Q-Day Prize (2026)
turned that "in principle" into a public, prize-backed benchmark for ECDLP
recovery on real quantum hardware, awarding 1 BTC in Round 1 to Lelli for a
15-bit key recovery on IBM Quantum. A natural reading of such a result is that
the quantum computer is beginning, at small scale, to do the thing that would
eventually threaten 256-bit keys. This paper asks whether that reading is
warranted, and gives a tool to decide it case by case.

**The measurement problem.** Every published ECDLP-on-hardware result closes with
a classical elliptic-curve check, `d·G == Q`. When the extractor emits a set of
candidate keys per shot, that check is a brute-force filter: it confirms the true
key whenever the key merely *appears* among the candidates, whether or not the
quantum device supplied any information about which key it is. "Recovery on
quantum hardware" therefore conflates two very different events — a quantum
computation that localises the key, and a classical search that the quantum
device only nominally participated in. The field has no standard way to tell
them apart, because the verifier returns the same "success" in both cases.

**Contributions.** We separate the two events and map where the boundary lies.

1. *A key-blind statistical test* (the HNP d-class permutation test, Section 3)
   that distinguishes quantum-signal-driven from verification-filter-driven
   recovery. The statistic is a function of the cross-shot `j`–`k` correlation
   structure alone and never reads the recovered key, so "the test passed" and
   "verification recovered a key" are independent events by construction.
2. *A four-platform application* (Section 4) on one identical small circuit:
   the verification-filter regime is universal on IBM-class noise (our 22-bit
   `ibm_fez` headline and Lelli's Round-1 winner both sit in it), while the
   *same* circuit produces genuine, statistically significant collective signal
   on high-fidelity Quantinuum H2 emulator noise. The discriminating variable is
   end-to-end fidelity, not the key size `m` — and we trace the boundary as a
   curve (Figure 1).
3. *Full open-source reproducibility* — the test, every raw count, and every
   hardware job ID — so any reader can re-run the classification (Appendix A).

**What we do not claim.** No quantum advantage: at n = 7 the key is recoverable
classically in microseconds, and the contribution is methodological. No
physical-QPU signal datapoint *yet*: the positive result is on Quantinuum's
emulated H2 noise model, a point we state wherever the result appears. And no
implication that Bitcoin's 256-bit ECDLP is nearer to attack — if anything, the
opposite (Section 5.3): the gap that remains is the filter→signal boundary,
gated by fidelity, not the small-`m` algorithmic ladder.

## 2. Background (~1 page)

### 2.1 Two-register Shor for ECDLP

We use the standard two-register formulation. Two counting registers of width
`t` (so `M = 2ᵗ` each) are placed in uniform superposition and used to compute
`a·G + b·Q` into a point register; since `Q = d·G`, the point register holds
`(a + b·d)·G`. Measuring it collapses the counting registers to the affine set
`{(a,b) : a + b·d ≡ w (mod n)}` for the measured point index `w`, and the inverse
QFT concentrates the amplitude at frequencies `(j,k)` whose peaks encode the
relation — ideally near `(j,k) ≈ (round(s·M/n), …)` for an integer "Shor index"
`s` that varies per shot. Recovering `d` from the measured `(j,k)` (with the
point index `r`) is the post-processing problem; the per-shot relation
`r ≡ j + d·k (mod n)` is the one production extractors invert.

### 2.2 The verification filter

Existing extractors (Lelli's and ours) generate a set of candidate `d` per shot
and accept any that pass `d·G == Q`; a one-time baby-step/giant-step
precomputation reduces that check to an integer comparison. The failure mode
this paper targets is in the *framing*, not the code: at NISQ depth the per-shot
output is essentially uniform noise, yet verification still returns the true `d`
because the candidate enumeration is dense enough that the key falls inside it by
chance. The recovery is real; the quantum *signal about `d`* is absent. A
diagnostic must therefore measure something the verifier ignores — the
collective, cross-shot structure — rather than the recovery outcome.

### 2.3 NISQ reality (Heron r2)
- ~10⁻³ two-qubit error; our 22-bit run at t=12 used ~124K 2Q gates,
  end-to-end fidelity ≈ 10⁻¹⁵¹ → per-shot output ≈ uniform across outcomes.

### 2.4 Why "argmax = d_true" is the wrong test (the ±d trap, and its
generalisation)

- HNP/Shor signal is symmetric under `d ↔ anti_d = n−d`. On *noiseless* m=3
  ground truth, the reduced HNP argmax is `anti_d = 1`, **not** `d_true = 6` —
  even with perfect signal the score cannot break the ±d tie.
- Therefore "the recovered d won the HNP argmax k/N times" is within-d-class
  noise, not signal. The honest, reproducible observable is **the d-class
  occupying the lowest-residual positions**, tested for significance — not
  recovery success, not argmax.
- **The reduced-residual score has a multiplicative-alias limit at larger n
  (new, 2026-06-01).** The ±d symmetry is the `c = −1` case of a broader
  degeneracy: candidates `c·d mod n` can score nearly as deep as `d_true`. At
  n=7 (m=3) this collapses to `{d, −d}`, so the pairwise d-class suffices and the
  m=3 specificity control is clean (Section 4.5) — **the m=3 result is
  unaffected.** At **n=31 (m=5)** it does not collapse: a seeded noiseless
  diagnosis (`scripts/hnp_m5_diagnose.py`, 4096 shots) finds the true class real
  (p_sq→0.006, rank 1) but with several significant multiplicative-alias false
  positives. A full structure scan (`scripts/hnp_m5_alias_structure.py`) shows
  the alias set is **not a clean algebraic orbit** (not a subgroup, not the
  quadratic residues): the depth is a *graded band* of multipliers, deepest near
  small `c·d` — i.e. partly a **small-`d'` / large-`M` scoring bias** introduced
  by reducing `j,k` mod `n` while scoring against `M = 2^t ≫ n`.
- **`r` does not rescue it (tested 2026-06-01).** The per-shot relation
  `r ≡ j + d·k (mod n)` tempts one to use `r` to pin `d`, but the resulting
  collective d-vote is exactly the *verification-filter* metric the project
  already knows is ~uniform: on noiseless quimb data it is flat at **both** m=3
  (d-class 29% ≈ uniform 29%) and m=5 (d_true 3.4% ≈ uniform 3.2%)
  (`scripts/hnp_m5_r_test.py`). Genuine signal lives in the `r`-blind peak
  structure by the physics (the `hnp_score` docstring); the vote/`r` is uniform
  at every `m`, so it cannot disambiguate the aliases.
- **Honest status (bounds the claims).** The residual statistic is **specific at
  m=3** (clean negative control, Section 4.5) but appears to **lose specificity at
  m=5** (alias band): neither more shots, the `r`-vote, nor the lattice joint-solve
  (`scripts/hnp_m5_lattice_test.py`, full-width `j,k`) isolates `d_true`, and the
  *exact* infinite-shot distribution (`scripts/hnp_m5_exact.py`) shows the d-class
  deep but tied with a multiplicative alias — suggesting the degeneracy is in the
  `(j,k)` marginal, not finite-shot noise.
- **Convention reconciled, and the m=5 signal IS present (verdict: P,
  post-processing — not a fundamental degeneracy).** The exact m=3 control first
  exposed that the quimb `(j,k)` convention did not match production (quimb had
  `d_true` deep but `anti_d` shallow; production has the ±d pair both deep). A
  transform scan (`scripts/hnp_m5_reconcile.py`) found the fix: **bit-reverse both
  counting registers** (the qiskit-vs-quimb measurement-endianness difference) —
  it is the *only* transform that restores ±d symmetry, and it reproduces
  production's m=3 signature exactly (anti_d argmax, d-class rank 1, gap +1.21σ).
  **Re-running the exact m=5 analysis in that corrected convention flips the
  verdict:** the d-class is now **uniquely deepest** (anti_d=13 rank 1, gap
  **+0.435σ** to the best non-class alias), where the unreconciled convention had
  put it at rank 2/14 tied with aliases. So the genuine signal *is* in the m=5
  circuit — the earlier "intrinsic degeneracy" read was an artifact of the
  convention bug plus finite-shot noise on a thin margin.
- **Honest caveat on the margin, and three failed alias-quotient attempts.** The
  m=5 d-class gap (+0.435σ at t=8) is real but *thin* versus m=3's +1.21σ, riding
  on a multiplicative-alias band. We tried three principled ways to quotient the
  band out, all of which **fail** (each validated against an m=3 control):
  1. *r-aware statistic* (`hnp_m5_rstat.py`): the per-shot relation `r≡(j+d·k)`
     ranks `d_true` #1 at m=3 but is **uniform at m=5** (r carries no usable
     d-signal at n=31 — it is the verification-filter metric).
  2. *lattice joint-solve* (`hnp_m5_lattice_test.py`, correct convention): recovers
     the d-class only ~6–12% even at m=3, so it does not capture the genuine
     residual-score signal at all — wrong tool.
  3. *multi-t consensus* (`hnp_m5_multit.py`): assumes `d_true` is deep at every t
     while aliases reshuffle — but at m=5 the d-class is deep **only at t=8**
     (ranks 15–21 at t=6,7,9), so the signal is *t-fragile*; averaging washes it
     out and a t-robust alias wins.
  The honest status: **the m=5 genuine signal exists but is t-fragile, thin, and
  embedded in a multiplicative-alias band that resists r-based, lattice-based, and
  multi-t quotienting.**
- **The t-fragility is an isolated resonance (mapped).** A t-scan
  (`scripts/hnp_m5_tscan.py`, exact, t=6–10) shows the m=5 d-class is clean at
  **only t=8** (M/n≈8.26, gap +0.43σ); at t=6,7,9,10 the d-class sits at the
  noise floor (z≈0) while the aliases deepen. This *explains why multi-t consensus
  failed* — it averaged the single resonant t=8 against non-resonant t and washed
  the signal out. The resonance tracks **M mod n = 2^t mod n** (= 2,4,8,16,1 for
  t=6..10; period 5), so it likely **recurs at t=13** and may have a
  number-theoretic "good-t" condition. **Reframed open question:** does the
  resonance generalise to a per-m "good-t recipe" (a genuine ladder path, since
  m=3 also peaked near M/n≈9), or is it an isolated n=31 accident?
- **Generalisation test (m=7, n=79) — the simple recipe does NOT hold.** A t-scan
  at n=79 (`hnp_m5_tscan.py`, t=7–9) finds **no clean t**, and crucially t=9 gives
  M/n=6.5 — squarely inside the m=3 "good" range (M/n≈4.5–9) — yet the d-class is
  rank 33/79 there. So the resonance is **not** a simple M/n rule; it is
  n-specific. n=31 was the lucky case where an integer t (t=8) landed on its
  resonance; for n=79 no small integer t does. **Honest conclusion: a clean
  per-m "good-t" ladder recipe is *not* established by the current evidence** —
  the resonance is sporadic and number-theoretic. The defensible paper scope is
  therefore: **m=3 is the genuine-signal anchor; m=5 is reachable at its specific
  resonant width; a general ladder is open and gated by an unsolved number-theory
  question** (why round(s·M/n) + 2^t mod n resonate for particular (n,t)). This is
  where code experiments stop being decisive and analysis takes over. The m=3
  result is unaffected and remains the paper's anchor datapoint.
- **RESOLUTION — the resonance/alias band was a wrong-statistic artifact
  (`scripts/hnp_m5_peaks.py`).** A data-driven readout in *index space* settles
  it: round each peak's frequency to its integer Shor index `s = round(v·n/M)`
  first, then read `d = s_k · s_j⁻¹ (mod n)`. On the exact noiseless
  distribution this recovers `d_true` at **100%** of the readable mass
  (coverage ≈47%, the `s_j`-invertible half), at **both** the resonant t=8 and
  the non-resonant t=9 for n=31, **and at n=79 (m=7)** where the residual score
  failed entirely — with no multiplicative aliasing and even breaking the ±d
  degeneracy (it pins `d`, not the class). So the "resonance", "alias band", and
  "t-fragility" were all artifacts of the residual score's `(j+d·k)` M-space
  peak-distance being the *wrong* extractor; the index-space ratio is the correct
  one and is clean, universal, and resonance-free. **What this does and does not
  settle:** it settles *recovery* (d is cleanly in the noiseless peaks at all
  m) — overturning the "ladder gated by number theory" conclusion above. It does
  **not** yet settle *discrimination* under noise: the genuine-signal test needs
  the index-ratio vote to stay peaked on H2-class noise and go uniform on
  IBM-class noise at m=5 (the next decisive test). The m=3 anchor is unaffected;
  the ladder is reopened.
- **Skeptical audit of the index-ratio (`hnp_m5_discriminate.py`,
  `hnp_m5_noisy.py`) — what survives doubt and what was overclaimed.** *Confirmed
  genuine, not an artifact:* on the REAL m=3 data the index-ratio vote
  discriminates (H2 pooled d-class 0.65 vs null 0.29, p=0.0003; IBM 0.29≈null,
  p=0.42); the permutation null is exactly the uniform `2/n` (so the rounding
  introduces no bias and `obs>null` is real `j`–`k` correlation); under a
  depolarizing sweep the d-class fraction decays monotonically with fidelity
  (0.97→0.40), and crucially it goes null on *real* IBM noise — it is not a
  statistic that always fires. *Overclaims retracted:* (i) it is **not** more
  significant than the residual score — on the same real m=3 data both give
  p≈0.0003, so the larger "effect size" was a vote-fraction-vs-z-score unit
  confusion; (ii) the convention was calibrated at n=7, where `d=6` is
  self-inverse and the d-class is inversion-closed, so the orientation choice was
  untested there — **now closed in simulation (below)**; (iii) the
  m=5 *noisy* discrimination was the one untested claim — and it has now been
  tested (below).
- **Orientation robustness — caveat (ii) CLOSED in simulation
  (`hnp_index_orientation.py`).** At n=7 the four candidates `{d, d⁻¹, n−d,
  n−d⁻¹}` collapse to `{6, 1}`, so the ratio *direction* is unidentifiable —
  `s_k/s_j` and `s_j/s_k` both read 6. We lift the degeneracy by running the
  **same fixed index convention** at n=31 and n=79, where all four candidates
  are distinct: `s_k/s_j` votes the **true d** (18 and 56) at **100%** of the
  top-50%-mass peaks — never `d⁻¹` (19, 24), never `n−d`. The orientation is
  therefore intrinsic and n-independent, not an artifact of the n=7
  self-inversion. A bonus falls out: noiseless, the d-class mass sits on the
  true d *alone* (`n−d` gets 0%), so the index-ratio carries **no ±d
  degeneracy** — strictly cleaner than the residual score. The one residual
  gap is a hardware bit-order at larger n, since every *real* dataset is n=7 —
  i.e. the same physical-larger-n-run gap, not a method gap.
- **m=5 noisy discrimination — TESTED and positive (`hnp_m5_noisy_quimb.py`).**
  The ladder claim is *discrimination under noise*, not noiseless recovery. Using
  a quimb quantum-trajectory depolarizing model on the 31-qubit m=5 circuit
  (where Aer OOMs), the index-ratio d-class vote fraction traces a textbook
  discriminator curve vs the per-layer error `p` (96 shots/point): 0.97 (p=0) →
  0.60 → 0.30 → 0.10 → 0.067, reaching the uniform floor `2/n≈0.065` at high
  noise; significant (perm p=0.0007) at low `p`, null (p=0.10, 0.48) at high `p`,
  with a clean cliff between p=0.01 and 0.03. It is significant only when the
  device is good and decays to the floor when it is not — so it is a genuine
  noisy discriminator, not an artifact (an artifact would not return to the
  floor). Two convention bugs were fixed first (missing bit-reversal; a `j/k`
  swap that computed `d⁻¹`, hidden at n=7 where `d=6` is self-inverse), after
  which the noiseless point reproduces the independent peaks analysis exactly
  (0.97 ≈ 100%), confirming correctness. *Caveats:* a coarse per-layer
  single-qubit depolarizing model (not a hardware-faithful 2q-gate model) and
  simulation, not a physical QPU — so the cliff *location* is model-dependent,
  but the discriminator *behaviour* is robust. *Net:* the index-ratio extends the
  genuine-signal test to **m=5 under noise**, where the residual score broke down
  — a validated (in simulation) candidate to become the project's primary
  statistic and reopen the ladder. The remaining gap to a claim is hardware
  (physical-QPU m=5), not method.
- **Noise anchored to device fidelity + the real point sits ON the curve
  (`hnp_noise_anchor.py`).** The abstract per-layer knob `p` is mapped to an
  end-to-end fidelity proxy `F=(1−p)^(N·L)`. Sweeping the m=3 circuit, the
  simulated index-ratio vote reproduces the **real** Quantinuum H2-1E datapoint
  (pooled vote 0.649) at `p* ≈ 0.0056`, for which `F_m3 ≈ 0.31` — **consistent**
  with the independent ~0.25–0.45 end-to-end fidelity estimate for H2 on this
  702-2q circuit. So the single real high-fidelity datapoint **lies on the
  simulated discriminator curve**, not off it (a coherence check between the one
  real point and the noise ladder). Carrying the *same physical* per-layer `p`
  to m=5 (the device knob is m-independent; `F` is not, since `N·L` grows from
  210 to 378), the m=5 discrimination cliff is at `p ≈ 0.020`, so H2's operating
  `p* ≈ 0.0056` sits **below the cliff with ~3.6× margin → a physical m=5 run is
  predicted feasible at H2 noise**. *Caveats:* `F` is an order-of-magnitude
  survival proxy, not a 2q-calibrated fidelity; the cliff *location* is
  model-dependent; simulation, not a physical QPU. This converts the paid-run
  question from "is m=5 reachable?" to a concrete margin in device error rate.
- **Ladder extends to m=7 under noise (`hnp_m5_noisy_quimb.py 7 7`,
  `results/hnp_m7_noisy_ladder_n79_t7.txt`).** Repeating the noisy discriminator
  at n=79 (m=7, 21-qubit sampling), the index-ratio d-class vote traces the same
  textbook curve vs per-layer `p` (floor `2/79≈0.025`): 0.795 (p=0) → 0.538 →
  0.154 → 0.000 → 0.026, significant (perm p=0.0007) for `p≤0.01` and collapsing
  to the floor (n.s.) for `p≥0.03`, with the cliff between p=0.01 and 0.03.
  Significant only when the device is good, decaying to the floor when not — so
  the genuine-signal test is **not an m=5-specific artifact**; it discriminates
  at m=3, m=5, and m=7. (Same caveats: coarse per-layer model, simulation.)

## 3. The HNP d-class Permutation Test (~1.5 pages)

We need a statistic that measures whether the quantum device contributed
information about `d`, and that *cannot* be satisfied merely because a classical
verification step recovered the key. This section defines it.

### 3.1 The statistic

Each shot yields a measured triple `(jᵢ, kᵢ, rᵢ)`. Following the production
pipeline we reduce the counting-register readouts mod `n` (the full-width form
is degenerate — `d=0` wins trivially and the score is monotone in `d`, so it
carries no signal; this is documented in `hnp_score_matrix.py`). For a
candidate `d`, the HNP residual of a shot is the distance from `(jᵢ + d·kᵢ) mod
M` to the nearest of the `n` ideal phase peaks; the per-`d` score is the mean
squared residual over all shots. A small score means many shots are
simultaneously consistent with that `d` — the fingerprint of genuine collective
structure.

Because the score is symmetric under `d ↔ anti_d = n−d` (Section 2.4), the
meaningful object is not a single `d` but the **d-class** `{d_true, anti_d}`.
Our statistic is therefore the most negative z-scored residual over the two
class members, where the z-score is taken against the run's own distribution of
per-`d` scores. More negative means the d-class sits further below the noise
plateau. We report it alongside a `separation` %, the relative gap between the
median-`d` score (the plateau) and the best d-class score, as an
interpretable effect size.

### 3.2 Null model and decision rule

The signal that produces a deep d-class residual is the *per-shot correlation*
between `j` and `k` — only correlated `(j, k)` pairs concentrate `(j + d·k)` on
the ideal peaks. Our null hypothesis is the absence of that correlation. We
realise it by permutation: shuffle the run's `k` values against its `j` values,
which destroys the per-shot pairing while leaving **both marginal distributions
untouched**. This is the crucial property — readout bias, candidate density, and
the empirical spread of `j` and of `k` are all held fixed under the null, so a
significant result cannot be an artifact of any of them; only the `j`–`k`
coupling is tested.

We draw 3000 permutations (fixed seed 20260529 for determinism) and report
`p = P(null statistic ≤ observed)`, one-sided because signal makes the observed
statistic more negative. Two scorers are used: a squared-residual score
(`p_sq`, conservative) and a likelihood-ratio score (`p_LR`, more powerful and
validated at m=3) — the permutation p-value is valid for either since the same
statistic is recomputed on every shuffle. We call a run **genuine signal** when
p < 0.05.

The load-bearing property: **the statistic never reads `d_true`**. It is a
function of the `j`–`k` correlation structure of the measured data alone. A run
in which verification recovered the key but the quantum device contributed
nothing will shuffle to the same distribution as its own null and return a large
p. "Recovery succeeded" and "the test passed" are therefore independent events
by construction — which is exactly the separation the field's framing lacks.

### 3.3 Validation on ground truth

On noiseless Aer data (m=3, 4096 shots) the test fires hard: p_sq = p_LR =
0.0003, with 59.3% separation and the d-class in the top two ranks. This
confirms two things at once — the test detects signal when signal is present,
and the ±d degeneracy is real (the *argmax* is `anti_d`, not `d_true`, even with
perfect signal), which is precisely why recovery-success and argmax are not used
as the criterion. The noiseless row is the positive control against which every
hardware run in Section 4 is read.

## 4. Four-Platform Application — the Boundary (~1.5 pages)

The test is only meaningful if the thing being compared is held fixed. We
therefore ran **one identical configuration on every platform** — m=3, n=7,
d_true=6, t=6 dense oracle, 15 logical qubits — and changed nothing but the
noise. Any difference in the test outcome is then attributable to the hardware,
not to the problem.

### 4.1 The headline table (verbatim, `hnp_score_matrix.py`, 2026-06-01)

| Platform | runs | shots | mean separation | single-run signif. (p_LR<.05) | **pooled p_sq** | **pooled p_LR** | verdict |
|---|---|---|---|---|---|---|---|
| Noiseless Aer (ground truth) | 1 | 4,096 | 59.3% | 1/1 | 0.0003 | 0.0003 | signal (control) |
| **IBM `ibm_kingston`** (Heron r2) | 4 | 4,096 | **1.6%** | **0/4** | **0.61** | **0.65** | **no signal** |
| **Quantinuum H2-1E** (emulated) | 5 | 294 | **28.1%** | **3/5** | **0.0087** | **0.0003** | **genuine signal** |

Single most significant run: **H2-1E, 230 shots — p_LR = 0.0003, p_sq = 0.018.**

### 4.2 The boundary, in prose

Read top to bottom, the table is a ladder of fidelity, and the d-class signal
survives or dies in lockstep with it.

The **noiseless row** is the control: with no noise, the permutation test fires
hard (p = 0.0003) and 59.3% of the d-class dip stands clear of the noise
plateau. This is what real signal looks like, and it also exposes the ±d trap —
the argmax is `anti_d`, not `d_true` (Section 2.4) — which is exactly why we
never report recovery success or argmax as the signal.

The **IBM Heron r2 row is a clean negative control, and that is its value.** Four
independent jobs, 4,096 pooled shots, and the pooled permutation test returns
p ≈ 0.61 (conservative) to 0.65 (likelihood) — meaning the observed d-class
structure is *what you would get by chance roughly two times in three.* Only
1.6% of the noiseless separation survives. No single run is significant (0/4).
This is not a weak signal; it is the *absence* of one, measured four times. And
it is the same regime as the two highest-profile ECDLP-on-hardware results to
date: our own 22-bit `ibm_fez` headline, where the true key sits at the 48.8th
percentile of the vote distribution (z = −0.03σ, 1.00× the uniform-noise
expectation — indistinguishable from any other key), and — by identical
algorithmic family and extraction strategy — Lelli's Round-1 1-BTC winner. The
recoveries are real; the quantum *signal about d* is not there.

The **Quantinuum H2-1 emulator row crosses the boundary.** The same 15-qubit
m=3 circuit that produced nothing on IBM now produces a pooled p_sq = 0.0087 /
p_LR = 0.0003, with 28.1% of the noiseless d-class separation intact — roughly
eighteen times IBM's 1.6%. The single 230-shot run is significant under *both*
scorers on its own (p_LR = 0.0003, conservative p_sq = 0.018). Three of five
runs clear p_LR < 0.05 individually despite most being only 16 shots.

**The discriminating variable is end-to-end fidelity, not problem size.** This
is the whole paper in one sentence. m, n, t, the oracle, and the qubit count are
byte-for-byte identical between the IBM and H2 rows. The only thing that changed
between "no signal" and "genuine signal" is the hardware's two-qubit fidelity
(IBM Heron r2 ~5×10⁻³ 2Q error vs. H2-class ~10⁻³–10⁻⁴). The boundary between
verification-filter recovery and genuine quantum-signal recovery is therefore
**not** a place on the m-ladder you reach by attacking a bigger key — it is a
fidelity threshold you cross by running the *same small key* on a better
machine. Everyone racing to larger m on NISQ-class hardware is moving
*along* the wrong axis.

### 4.3 Honest caveats (load-bearing — these stay in every version)

- **Emulator, not physical QPU.** The positive result is on Quantinuum's
  *emulated* H2-1 noise model (`H2-1E`), which tracks device calibration but is
  not the physical machine. This is the single most important limitation and it
  is stated in the abstract, here, and in Section 6. The claim is "genuine
  signal on hardware-class noise," not "on a physical quantum computer" — yet.
- **n=7 is methodological, not advantageous.** There is no K≪n candidate
  narrowing at this size; classical BSGS solves it in microseconds. The
  contribution is the *classification of the regime*, not the solve.
- **Separation is interval-estimated, not just a point.** Bootstrapping the
  pooled shots (`scripts/hnp_bootstrap_ci.py`, B=2000) gives 95% CIs on the
  d-class separation %: noiseless 56.4% [53.8, 58.9], **H2-1E 19.1% [10.0, 29.0]
  — strictly above 0**, and **IBM 0.7% [−0.2, 3.2] — spanning 0**. The two
  hardware platforms are therefore separated on the effect-size metric as well
  as on the permutation p-value: IBM's separation is statistically
  indistinguishable from zero, H2-1E's is not. (The pooled separation 19.1%
  differs from the 28.1% mean-of-runs figure in §4.1 because pooling concatenates
  shots rather than averaging per-run separations; both are reported.)
- **Multiple testing does not rescue a null.** We ran five H2-1E tests, so the
  headline must survive correction for it. Per-run p_LR = [0.058, 0.076, 0.042,
  0.025, 0.0003]. The 230-shot run (p=0.0003) survives both Bonferroni
  (α/5 = 0.01) and Benjamini–Hochberg FDR (q=0.05). More importantly, the
  *primary* statistic is the **pooled** test over all 294 shots (p_sq=0.0087,
  p_LR=0.0003) — a single test, immune to the multiple-comparisons objection by
  construction. The per-run table is reported for transparency, not as the
  inferential basis.
- **The signal is carried by the 230-shot run and the pooled test.** The 16-shot
  H2 runs are individually marginal (p_LR 0.04–0.08, two of them n.s.). We
  report every per-run p-value in full rather than only the favourable pooled
  number, precisely so this cannot be read as cherry-picking. A power analysis
  (`scripts/hnp_power_analysis.py`) makes this quantitative: reaching p<0.05 at
  80% power needs **≈256 shots** — by both the noiseless-ceiling estimate and
  the H2-1E bootstrap, which agree. The 230-shot run that fired (p_LR=0.0003)
  therefore sat *just under* the power floor and still detected the effect; the
  16-shot runs are simply far below it (power ≈0.12–0.18), exactly as expected,
  not evidence against the signal.
- **Two real-data points anchor the boundary; the curve through them is a
  simulation (Section 4.4).** The IBM and H2-1E rows are the empirical anchors.
  The continuous signal-vs-fidelity *curve* connecting them is a free
  depolarizing-noise sweep, not more hardware — its role is to show the boundary
  is a smooth monotone function of fidelity, with the two real points on the
  correct sides of the cliff.

### 4.4 From two points to a curve — the signal cliff (free, no QPU)

> **Figure 1** (`results/figures/fig_signal_boundary.png`, generated by
> `scripts/plot_signal_boundary.py`). d-class permutation-test p-value vs
> end-to-end circuit fidelity. The simulated depolarizing sweep traces the
> boundary shape (the cliff ≈5% fidelity); the two real machines are overlaid at
> their measured pooled p-values — IBM Heron r2 (p=0.65) in the
> verification-filter regime, Quantinuum H2-1E (p=0.0003) in the signal regime.
> The identical m=3 circuit runs on both; only the noise differs. This is the
> paper's core figure.


The two hardware-class rows give a boundary but not its shape. We recover the
shape for $0 with a depolarizing-noise sweep on the *same* m=3 circuit
(`scripts/hnp_signal_ladder.py`, 230 shots, 3000-permutation test per rung,
3 seeds averaged): inject a 2-qubit depolarizing error at a grid of rates,
each tuned to a target end-to-end circuit fidelity, and run the identical
permutation test.

| end-to-end circuit fidelity | mean p | power (p<.05) | signal? |
|---|---|---|---|
| 1.00 (noiseless control) | 0.022 | 67% | ✓ |
| 0.85 | 0.015 | 100% | ✓ |
| 0.70 | 0.035 | 100% | ✓ |
| 0.55 | 0.006 | 100% | ✓ |
| 0.40 | 0.004 | 100% | ✓ |
| 0.25 | 0.005 | 100% | ✓ |
| 0.12 | 0.007 | 100% | ✓ |
| **0.05** | **0.20** | **0%** | **✗ (cliff)** |

The d-class signal is robust across a wide fidelity range and then **falls off a
cliff near 5% end-to-end fidelity** (nominal 2q error ≈ 0.0043). Crucially the
curve self-calibrates against the two real datapoints: Quantinuum H2-1E, with
high effective fidelity (all-to-all connectivity, ~10⁻³–10⁻⁴ 2q error), sits
*above* the cliff → signal (matches its measured p ≈ 0.019); IBM Heron r2, whose
*effective* end-to-end fidelity after SWAP overhead is ≈2×10⁻³, sits *below* the
cliff → no signal (matches its measured pooled p ≈ 0.61). The two hardware
points land on the correct sides of a curve drawn without touching either
machine again.

**Honest reading (carried from the script's own caveat).** Pure depolarizing
noise is *benign* relative to a real device, so the cliff in *nominal* 2q error
is kinder than hardware would be; the curve shows the boundary's *shape*, and
platforms must be placed by *effective end-to-end fidelity*, not nominal gate
error. The authoritative per-platform verdicts remain the real-data permutation
tests of Section 4.1 — this sweep supplies the connecting curve, not new claims.

### 4.5 Specificity — the test fires for the true key and nothing else

The sharpest objection to any significance claim is that the test manufactures
significance from arbitrary noise. We refute it directly
(`scripts/hnp_negative_control.py`): run the *identical* permutation test
against **every** ±d class on the same pooled data. At n=7 there are four:
{0}, **{1,6}=true**, {2,5}, {3,4}.

| Platform (pooled) | {0} | **{1,6} true** | {2,5} | {3,4} | verdict |
|---|---|---|---|---|---|
| Noiseless (control) | 1.00 | **0.0003** | 1.00 | 1.00 | only true fires |
| **IBM `ibm_kingston`** | 0.63 | **0.65** | 0.14 | 0.97 | **no class fires (clean null)** |
| **Quantinuum H2-1E** | 1.00 | **0.0003** | 0.52 | 0.99 | **only true fires** |

(p_LR shown; same pattern under conservative p_sq.) The test is **specific** —
on both noiseless and H2-1E data, of four candidate d-classes only the one
matching the actual private key reaches significance — and it is **not
trigger-happy** — on IBM, *no* class fires, including the true one (lowest wrong
-class p = 0.14, true-class p = 0.65). This rules out the "any-noise-manufactures
-signal" failure mode: the genuine-signal verdict on H2-1E is a statement about
the *true key's* d-class, not a property the test would assign to noise.

## 5. Interpretation (~1 page)

### 5.1 Two regimes, named

The results let us name two distinct things the literature has been calling by
one word, "recovery". In the **verification-filter regime**, a real `d` is
identified by the classical check `d·G == Q` sweeping a dense per-shot candidate
set over near-noise measurements: the quantum device runs, the key is found, but
the device contributed no information about *which* key — the permutation test
returns null. In the **signal regime**, the cross-shot collective structure of
the measurements itself localises the d-class above chance (our test, p < 0.05),
so the quantum computation is load-bearing in the identification. The two are
empirically separable, and the boundary between them is the subject of this
paper. The first datapoint on the signal side is Quantinuum H2-1E; every
published large-`m` result we are aware of, including our own, sits on the
filter side.

### 5.2 Reframing Q-Day Prize Round 1, carefully

This is not a critique of Lelli or of Project Eleven. The Round-1 award
recognised a genuine engineering achievement and, read precisely, validated the
*verification-filter regime* as a public benchmark. What our test adds is a name
for that regime and a falsifiable boundary around it: the field's current
results are real recoveries that happen to live on the filter side of a line
nobody had drawn yet. Saying so sharpens, rather than diminishes, what has been
done — and it relocates the frontier from "largest `m` recovered" to "largest
`m` recovered *in the signal regime*", which is a different and, we argue, more
meaningful race.

### 5.3 What this means for PQC-migration urgency

The practical corollary matters for how the result is read outside the lab. The
largest verified ECC key recovery on quantum hardware to date (m = 22) does
**not** imply that Bitcoin's 256-bit ECC is nearer to attack, because the
distance that remains is not the algorithmic ladder from 22 to 256. It is the
distance from the verification-filter regime to the signal regime — and Section
4 shows that distance is gated by hardware *fidelity*, not by problem size or
algorithmic cleverness at small `m`. A larger `m` recovered in the filter regime
moves nothing; a small `m` recovered in the signal regime is the qualitatively
new event. Our data locates that boundary empirically, which is the honest input
a migration-urgency assessment should use in place of a headline bit count.

## 6. The One Remaining Step — Physical-QPU Confirmation (~0.5 page)

- **Shot budget is small and now quantified.** The power analysis
  (`scripts/hnp_power_analysis.py`, Section 4.3) puts the requirement at
  **≈256 shots** for p<0.05 at 80% power — both the noiseless-ceiling and the
  H2-1E-bootstrap estimates agree. (The looser min-shot recovery metric,
  `scripts/min_shot_curve.py`, saturates even earlier at N=16; the 256 figure is
  the stricter *significance* requirement and is the one to budget against.)
  At H2 PAYG rates this is tens of HQC — a *small* run, not a budget event.
- Access path: Quantinuum direct Pay-As-You-Go (HQC metered; inquiry filed
  2026-06-01). A single physical-QPU run reproducing the H2-1E p<.05 result
  converts this paper's claim from "emulated" to "hardware" and would be, to
  our knowledge, the **first publicly documented signal-regime ECDLP datapoint
  on a physical quantum computer.**
- **The next rung (m=5) is computationally unblocked and the signal is confirmed
  present.** Extending the §4.4 curve to m=5 (n=31) was blocked by Aer's
  statevector wall; quimb tensor-network contraction simulates the m=5 circuit
  noiselessly in ~3 s at ~400 MB (`scripts/quimb_simulate.py --bits 6`). After
  reconciling the quimb measurement convention with production (bit-reverse both
  registers, Section 2.4), the **exact** m=5 distribution has the d-class uniquely
  deepest (gap +0.435σ) — the genuine signal is in the circuit. The remaining work
  is *robust finite-shot extraction* of a thin margin (more shots + a sharper
  statistic), plus a quantum-trajectory noise model to place the m=5 rung on the
  fidelity curve. This is real future engineering, no hardware needed — but it is
  not yet a claimed result, so the paper's anchor stays the m=3 datapoint + curve.

## 7. Conclusion (~0.5 page)
- We give the field the diagnostic it was missing: a key-blind significance
  test separating quantum-signal from verification-filter recovery.
- Applied identically across four platforms, it shows the verification-filter
  regime is universal on IBM-class noise and that high-fidelity (H2-class) noise
  crosses into the signal regime on the *same* small circuit — fidelity, not
  problem size, is the gate.
- Our 22-bit record is real and useful as a *regime characterisation*. The next
  milestone is the physical-QPU signal datapoint, expected at modest m, not at
  the largest m someone can fit on hardware.

## Appendix A — Reproducibility
- All job IDs, raw counts, scripts public at
  `github.com/geoAlpine/ai-quantum-cryptanalysis` (MIT).
- The classification is one command:
  `python scripts/hnp_score_matrix.py` (offline, no QPU).

## Appendix B — AI-agent provenance
- Solver, oracle, extractor, diagnostics, and this draft co-developed with an
  LLM agent (Anthropic Claude via Claude Code); see `AGENT.md`. Documented as a
  methodological point: cryptanalysis-scale research is increasingly tractable
  for solo operators via frontier-AI workflow.

## References (target ~15)
- Shor 1994; Beauregard 2003; Mosca–Ekert 1998; Cuccaro et al. 2004;
  Boneh–Venkatesan 1996 (HNP); Ekerå 2017 (eprint 2017/1027); Ekerå–Håstad 2017;
  Lelli 2026 (github.com/GiancarloLelli/quantum); Project Eleven Q-Day Prize 2026;
  ECDLP challenge ladder (arXiv:2508.14011); IBM Heron r2 calibration; Quantinuum
  H2 spec; Google Quantum AI 2026-03 resource estimate; … (fill remainder).

---

## Notes for next session
- All Section 4 numbers are verbatim from `scripts/hnp_score_matrix.py`
  (2026-06-01 run). Re-run and update if the extractor or counts change.
- v1 framing (`honest_framing_preprint_outline.md`) retained as history; do not
  delete — it documents the pre-genuine-signal state.
- Publication order: Zenodo DOI to stake priority (no endorsement gate) →
  arXiv when a quant-ph endorser is secured (lightweight ask, not co-authorship).
- Decide before submission: lead title with "Beyond the Verification Filter"
  (continuity with public posts) vs a fidelity-boundary framing.
- **m=5 ladder (track B) — OPEN PROBLEM, resume point.** Done 2026-06-01: quimb
  simulates m=5 (kahypar/optuna installed → 128 shots ~4 s). Findings: (a) the
  residual d-class score's m=5 alias set is NOT a clean subgroup/QR orbit
  (`hnp_m5_alias_structure.py`: |A|=28, graded band, deepest at small `c·d` —
  partly a small-`d'`/large-`M` bias). (b) `r`/the collective vote does NOT fix
  it — the vote is the filter-regime metric, ~uniform at m=3 AND m=5
  (`hnp_m5_r_test.py`), so it cannot disambiguate aliases. **Net: extending the
  signal statistic past m≈3–4 is an open methodological problem.** Next, in
  order: (1) test whether `hnp_recover_lattice` (cross-shot joint solve,
  `src/lattice_postprocess.py`) rejects the m=5 aliases — re-sample quimb keeping
  (j,k,r), run lattice recovery, check it returns d_true and not aliases.
  UNTESTED — do not assume it works. (2) If lattice fails too, the residual score
  has a genuine resolution ceiling and the ladder may stop at m≈4 (still a valid
  paper: "the genuine-signal regime is currently reachable only at small m").
  (3) Only if a clean m=5 statistic exists: add depolarizing-trajectory noise and
  draw the m=5 fidelity rung. **Do not claim m=5 signal until specificity holds.**
- §1 and §2.1–2.3 still need prosing before a clean external read.
