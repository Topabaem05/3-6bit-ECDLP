# Beyond the Verification Filter
### A Recovery-Free Genuineness Test for Shor-ECDLP, and Its Fundamental Limit

**Yosuke Aoki** — GeoAlpine LLC — ORCID [0009-0002-3791-2372](https://orcid.org/0009-0002-3791-2372)
2026-06 · framework release (v1)

> **Code, data, and figures (open source, MIT):**
> <https://github.com/geoAlpine/ai-quantum-cryptanalysis>.
> The classification reproduces offline with `python scripts/hnp_score_matrix.py`;
> the framework, limit theorem, and robustness results reproduce with the scripts
> named inline (`hnp_ratio_uniformity.py`, `hnp_genuineness_limit.py`,
> `hnp_spoofer_defense.py`, `hnp_ionq_analysis.py`, …). Figures in `results/figures/`.

---

## Abstract

Public claims of "ECDLP private-key recovery on quantum hardware" — including Q-Day Prize
Round-1's prize-winning 15-bit submission (Lelli, 2026) and our own 22-bit world-largest
`ibm_fez` run — all close with a classical elliptic-curve check `d·G == Q`, which confirms
the key whenever a dense per-shot candidate set merely *contains* it, regardless of any
quantum contribution. We give a **recovery-free framework** that asks what the quantum
device actually contributed. Its core statistic is a permutation test on the cross-shot
index-ratio `d = s_k·s_j⁻¹ mod n` over the two counting registers, with a marginal-
preserving shuffle null; it never reads the recovered key. Applied to one identical m=3
(n=7) circuit it is null on IBM Heron r2 (pooled p≈0.65) — the regime of every published
large-`m` result — and positive on Quantinuum H2-1 emulator noise (p_LR=0.0003), tracking
fidelity, not problem size. We prove the test's ceiling: the detected correlation is
*classical* (the two-register reduced state is separable), so no single-basis outcome
statistic defeats an answer-knowing adversary — only a circuit compiled blind to the key
does. We characterise an answer-blind adversary's success as `2/(n−1)`, shrinking with `n`
and across platforms, and release the framework open-source. Physical-QPU confirmation is
the one remaining step.

---

## 1. Introduction

The elliptic-curve discrete-log problem (ECDLP) underlies Bitcoin, TLS, and digital
signatures, and Shor's algorithm breaks it in polynomial quantum time — *in principle*.
Project Eleven's Q-Day Prize (2026) made that a public, prize-backed benchmark, awarding
1 BTC in Round 1 to Lelli for a 15-bit recovery on IBM Quantum. A natural reading is that
quantum hardware is beginning, at small scale, to do the thing that would eventually
threaten 256-bit keys. This paper asks whether that reading is warranted, gives a tool to
decide it case by case, and — crucially — proves precisely what that tool can and cannot
establish.

**The measurement problem.** Every published ECDLP-on-hardware result closes with `d·G == Q`.
When the extractor emits a candidate set per shot, that check is a brute-force filter: it
confirms the key whenever the key merely *appears* among the candidates, whether or not the
device supplied information about which key it is. "Recovery on quantum hardware" conflates
two different events — a quantum computation that localises the key, and a classical search
the device only nominally joined — and the verifier returns the same "success" for both.

**Contributions.** We separate the two events, map where the boundary lies, *and* bound
what the separation can prove.

1. *A recovery-free detection framework* (§3): a key-blind permutation test plus a small
   suite of complementary detectors (key-using, key-free, and cross-platform). Each is a
   function of the measured `(j,k)` correlation alone and never reads the recovered key, so
   "the test passed" and "verification recovered a key" are independent by construction.
2. *A limit theorem* (§4): the genuine two-register reduced state is *separable* — the
   detected d-class correlation is literally classical — so single-basis outcome statistics
   cannot certify genuine quantum computation against an answer-knowing adversary. This is
   the rigorous form of the Smolin–Smith–Vargo / Gidney critique, and it bounds our own
   claims honestly.
3. *Adversarial robustness* (§5): what the shuffle null excludes, a measured `2/(n−1)`
   answer-blind spoof-suppression law, cross-platform concordance, and the protocol-only
   ceiling for an answer-knower.
4. *A hardware boundary* (§6) on one identical small circuit, with a genuineness *signature*
   (uniform marginals + structured joint) and a guard against near-floor false positives.
5. *Full open-source reproducibility* (Appendix A).

**What we do not claim.** No quantum advantage (n=7 is classically trivial; the contribution
is methodological/theoretical). No claim that the outcome correlation is non-classical — we
prove the opposite (§4) and rest genuineness on provenance + protocol, not on the statistic
alone. No physical-QPU datapoint *yet* (the positive result is emulated H2 noise; §8). And no
implication that Bitcoin's 256-bit ECDLP is nearer to attack — the gap that remains is the
filter→signal *fidelity* boundary, not the small-`m` ladder (§7.3).

## 2. Background

### 2.1 Two-register Shor for ECDLP
Two counting registers of width `t` (`M = 2ᵗ`) in uniform superposition compute `a·G + b·Q`
into a point register; since `Q = d·G` it holds `(a + b·d)·G`. Measuring it collapses the
counting registers to `{(a,b): a + b·d ≡ w (mod n)}`, and the inverse QFT concentrates
amplitude at `(j,k)` encoding the relation. Per shot one reads an integer "Shor index"
`s = round(v·n/M)` from each register; the genuine relation is `s_k ≡ d·s_j (mod n)`.

### 2.2 The verification filter
Existing extractors (Lelli's and ours) enumerate candidate `d` per shot and accept any that
pass `d·G == Q` (BSGS-reduced to a comparison). At NISQ depth the per-shot output is ≈uniform
noise, yet verification still returns the true `d` because the candidate set is dense enough
that the key falls inside by chance. The recovery is real; the *signal about `d`* is absent.
A diagnostic must measure what the verifier ignores — the cross-shot structure.

### 2.3 NISQ reality (Heron r2)
~10⁻³ two-qubit error; our 22-bit run at t=12 used ~124K 2Q gates, end-to-end fidelity
≈10⁻¹⁵¹ → per-shot output ≈ uniform.

### 2.4 Why "argmax = d_true" is the wrong observable
HNP/Shor signal is symmetric under `d ↔ n−d`: on noiseless m=3 ground truth the reduced
argmax is `n−d`, not `d_true`, even with perfect signal — so "the recovered d won the argmax"
is within-class noise, not signal. The honest observable is the *d-class* concentration,
tested for significance. (The index-ratio statistic of §3.1 sharpens this: in index space
`d = s_k·s_j⁻¹` it pins `d` cleanly and is, in simulation, free of the residual score's
`d ↔ n−d` degeneracy and of the multiplicative-alias artifacts that complicated an earlier
residual-score analysis at m=5; the full m=5 exploration is summarised in Appendix C.)

## 3. The detection framework

### 3.1 The primary statistic — index-ratio d-class concentration
Each shot yields `(jᵢ, kᵢ)`; reduce to indices `s_j = round(jᵢ·n/M)`, `s_k = round(kᵢ·n/M)`
and, for invertible `s_j`, the per-shot vote `d = s_k·s_j⁻¹ (mod n)`. Genuine collective
structure concentrates these votes on the d-class `{d, n−d}`; noise scatters them toward the
uniform floor `2/n`. The statistic is the d-class vote fraction. (A residual-likelihood
scorer in `M`-space, `hnp_score_matrix.py`, is reported as a co-primary cross-check; the two
agree on the real m=3 data at p≈0.0003.)

### 3.2 Null model and decision rule
The signal is the per-shot `j`–`k` *correlation*; only correlated pairs concentrate the votes.
The null is its absence, realised by permutation: shuffle the run's `k` against `j`,
destroying the pairing while leaving **both marginals untouched**. Readout bias, candidate
density, and the empirical spreads of `j` and `k` are all held fixed, so a significant result
cannot be an artifact of any of them — only the coupling is tested. We draw 3000 permutations
(fixed seeds) and report one-sided `p`. **The statistic never reads `d_true`**: "recovery
succeeded" and "the test passed" are independent by construction.

### 3.3 The detector suite (complementary lenses)
- **Primary (key-using):** index-ratio d-class test above — most powerful; needs the class.
- **Key-free (`hnp_ratio_uniformity.py`):** χ² of the vote histogram vs uniform, referencing
  no key; its histogram *peak* recovers the class. On real data it matches the primary
  (H2 p=0.0003, IBM p=0.43) and, in synthetic shot-efficiency tests, tracks the key-using
  detector while the mutual-information alternative pays a 1.5–4× shot penalty that grows
  with `n` (the full n×n joint suffers a curse of dimensionality the 1-D ratio avoids).
- **Cross-platform (`hnp_cross_platform_concordance.py`):** require the held-out class to be
  significant on `K` independent platforms; see §5.
- **The genuineness signature.** In the index-rounding convention, genuine signal shows
  ~uniform *single-register* marginals with the structure entirely in the joint. Here
  "separation" is the **index-ratio vote-minus-shuffle-null gap** — a different metric and
  scale from the residual-score separation-% of §6 (the two are related but not
  interchangeable; see §6.3). On that metric: noiseless ideal +0.68 (marginals uniform),
  H2-1E +0.36 (uniform), and at m=5 +0.90 noiseless (uniform; `hnp_m5_signature.py`). A
  *non*-uniform marginal is a device/calibration fingerprint, not signal; this yields a
  guard (§6.5). **Scope of the m=5 check:** the m=5 sim verifies that the *separation* half
  of the signature generalises (it decays cleanly with noise) and that the *noiseless ideal*
  marginals are uniform; it does **not** stress-test the *marginal* half under realistic
  non-uniform device noise, because the symmetric depolarizing trajectory model keeps
  marginals uniform at every noise level. The marginal-uniformity guard is therefore
  empirically grounded at m=3 (where IBM/IonQ supply real non-uniform-marginal noise) and
  established for the m=5 *ideal*; its behaviour under real m=5 device bias is future work.
  The signature reflects the *classical-mixture-over-`c`* state structure of §4 — it is a
  fingerprint of that structure, **not** of entanglement (§4 proves the A:B reduced state is
  separable).

### 3.4 Validation on ground truth
On noiseless Aer m=3 (4096 shots) the test fires hard (p_LR=0.0003), with the d-class
clearly below the plateau and — confirming §2.4 — the *argmax* at `n−d`, not `d_true`. This
is the positive control for §6.

## 4. The limit — what outcome statistics can and cannot certify

![The detected two-register correlation is classical — the A:B reduced state is
separable (negativity 0); the quantum entanglement lives in the work register the
test discards.](../results/figures/fig_limit_theorem.png)

We asked, rigorously, whether the genuineness signature is an entanglement witness. It is
not, and the honest answer is stronger (verified, `hnp_genuineness_limit.py`).

**Setup.** The ideal post-QFT state is, to excellent approximation, the Schmidt form
`|ψ⟩ = Σ_c (1/√n) |peak_c⟩_A |peak_{d·c}⟩_B |c⟩_W`, with `c` the eigenvalue label on the
work register `W`. (Numerically, n=7: `ρ_W` has `n` equal eigenvalues; `ρ_AB` purity = 1/n
exactly; `(A,B):W` entanglement entropy = log₂n = 2.807 bits exactly.)

**Theorem (basic).** The outcome distribution `P(j,k)` is reproduced exactly by the
*separable* diagonal state `σ = Σ P(j,k)|j,k⟩⟨j,k|`. Every test that is a function of `P(j,k)`
— the d-class test, χ²-uniformity, mutual information — assigns `σ` and the genuine state
identical values. **No single-basis outcome statistic certifies genuineness.**

**Theorem (sharp, verified).** The two-counting-register reduced state is itself separable:
`ρ_AB = Σ_c (1/n)|peak_c⟩⟨peak_c|_A ⊗ |peak_{d·c}⟩⟨peak_{d·c}|_B` — a classical mixture over
the hidden label `c` (A:B negativity = 0; explicit rank-`n`, purity-`1/n` form). The genuine
d-class correlation `s_k ≡ d·s_j` is **literally a classical correlation**; the quantum
entanglement lives in the `(A,B):W` cut that the measurement discards by ignoring the work
register. The "uniform marginals + structured joint" signature is the fingerprint of this
classical-mixture-over-`c` structure, *not* of entanglement.

**Consequence — the honest ceiling.** Genuineness is a property of *provenance* (genuine QPE
interference + `(A,B):W` entanglement), of which our test detects a classical shadow.
Therefore an **answer-knowing** adversary that emits from `P(j,k)` (i.e. prepares `σ`) is
statistically indistinguishable from the genuine computation and is excluded **only** by the
protocol — a circuit compiled blind to `d` and pre-registered, so `σ` could not have been
built. This is the rigorous reason the verification-filter critique (Smolin–Smith–Vargo;
Gidney/Adam) is fundamental, and it bounds our claims: we flag the filter regime and quantify
where signal fires, but do not, by the statistic alone, prove a computation was quantum.
Certifying genuineness against such an adversary would need multi-basis / interactive
certification (tomography, Bell-type, proof-of-quantumness), which a fixed cryptanalytic
circuit does not provide.

## 5. Adversarial robustness

The basic theorem leaves two adversaries; the framework handles them differently
(`hnp_spoofer_defense.py`, `hnp_spoofer_nscaling.py`, `hnp_cross_platform_concordance.py`).

- **Answer-blind adversary** (does not know `d`). A cheap classical bias concentrates the
  votes on *some* class; it fools the frozen true-class test only when it happens to pick the
  true class — probability `2/(n−1)`, since `Z_n` has `(n−1)/2` nonzero ±d classes. Verified:
  the shuffle null is calibrated (pure-null spoofers fire at the nominal α); a blind bias
  fires 0% on the frozen true class but 100% on the data's *argmax* class — so the
  pre-registered class is essential (never let the data pick it). The blind-spoof rate tracks
  `2/(n−1)` empirically: 28.5% (n=7), 8.0% (n=31), 2.0% (n=79), each bracketing the
  prediction. **Cross-platform concordance** compounds it: requiring the held-out class to be
  significant on `K` independent platforms suppresses the blind spoof as `(2/(n−1))^K` (3
  small-`n` platforms ≈ one n=79 platform), genuine power 100%.
- **Answer-knowing adversary** (§4): reproduces `P(j,k)` → not excludable by any outcome
  statistic → protocol-only (blind compilation + pre-registration).

This is the complete characterisation: the small-`n` single-platform p-value is *not*
self-certifying (blind-spoof collision ≈1/3 at n=7), which is why genuineness requires the
held-out-`d` match + the all-class negative control (§6.4) + cross-platform consistency +
replication — and why larger `n` and more platforms make the same statistic progressively
self-sufficient.

## 6. Four-platform application — the boundary

![Where genuine signal fires on the identical m=3 circuit: separation (index-ratio
vote minus shuffle-null) across platforms, coloured by marginal uniformity. Only
H2-1E is a clean genuine point; the IonQ near-floor false positive is flagged by the
guard.](../results/figures/fig_genuineness_map.png)

One identical configuration on every platform — m=3, n=7, d_true=6, t=6 dense oracle, 15
logical qubits — changing nothing but the noise.

### 6.1 The headline table

| Platform | runs | shots | mean separation | single-run signif. (p_LR<.05) | **pooled p_sq** | **pooled p_LR** | verdict |
|---|---|---|---|---|---|---|---|
| Noiseless Aer (ground truth) | 1 | 4,096 | 59.3% | 1/1 | 0.0003 | 0.0003 | signal (control) |
| **IBM `ibm_kingston`** (Heron r2) | 4 | 4,096 | **1.6%** | **0/4** | **0.61** | **0.65** | **no signal** |
| **Quantinuum H2-1E** (emulated) | 5 | 294 | **28.1%** | **3/5** | **0.0087** | **0.0003** | **signal regime** † |

Single most significant run: **H2-1E, 230 shots — p_LR = 0.0003, p_sq = 0.018.**

† "Signal regime" = a cross-shot correlation significantly above the noise floor on a
circuit compiled blind to `d` — a classical correlation consistent with genuine quantum
provenance (§4), under the conjunction of §6.4. It is **not** a certificate of quantumness
against an answer-knowing adversary, which §4 proves no outcome statistic can provide.

### 6.2 The boundary, in prose
The **noiseless row** is the control (p=0.0003, 59.3% separation; argmax at `n−d`, per §2.4).
The **IBM row is a clean negative control** — four jobs, 4096 pooled shots, p≈0.61–0.65, only
1.6% separation, 0/4 significant: the *absence* of signal, measured four times. It is the
same regime as our 22-bit `ibm_fez` headline (true key at the 48.8th percentile, z=−0.03σ)
and, by identical algorithmic family, Lelli's Round-1 winner. The **H2-1E row crosses the
boundary**: the same circuit gives pooled p_LR=0.0003 (p_sq=0.0087), 28.1% residual-score
separation (~18× IBM's 1.6%; this "separation %" is the residual-score metric of the §6.1
table, distinct from the index-ratio vote-gap of §3.3 — §6.3 reconciles them), the 230-shot
run significant under both scorers. **The discriminating variable is end-to-end fidelity, not
problem size** — `m,n,t`, oracle, qubit count are byte-identical between the IBM and H2 rows;
only 2-qubit fidelity changed.

**This is consistent with the §4 limit, not a contradiction of it.** Both rows run the *same
honest circuit, compiled blind to `d`*; what separates them is hardware fidelity. The §4
theorem says no outcome statistic can exclude a *malicious answer-knower* who prepares the
separable state `σ` — that adversary is ruled out here by the protocol (blind compilation +
pre-registration), not by IBM being low-fidelity. We are distinguishing genuine-provenance
signal on a good device from its noise-erased absence on a worse one, both honest; we are
*not* claiming to distinguish genuine from an answer-injector by the statistic (§4 proves we
cannot). "Signal" throughout means a classical correlation above the noise floor on a
blind-compiled circuit, consistent with quantum provenance — never a certificate of
quantumness against an adversary.

### 6.3 Honest caveats (load-bearing)
- **Emulator, not physical QPU** (the single most important limitation; §8).
- **n=7 is methodological** — classical BSGS solves it in microseconds.
- **Separation is interval-estimated** (`hnp_bootstrap_ci.py`, B=2000): noiseless 56.4%
  [53.8,58.9]; **H2-1E 19.1% [10.0,29.0] > 0**; **IBM 0.7% [−0.2,3.2] spans 0** — the two
  machines separate on effect size as well as on `p`. **Three separation numbers, reconciled
  (they are not the same statistic):** the §6.1 table's 28.1% (H2) / 59.3% (noiseless) / 1.6%
  (IBM) are the **mean-of-runs residual-score** separation; the bootstrap figures here
  (19.1% / 56.4% / 0.7%) are the **pooled** residual-score separation (pooling concatenates
  shots rather than averaging per-run separations, which is why pooled 19.1% < mean-of-runs
  28.1% for H2); and the §3.3 / §6.5 numbers (H2 +0.36, noiseless +0.68, IonQ-aria +0.03) are
  the **index-ratio vote-minus-shuffle-null gap**, a different estimator on a different scale
  (0–1 vote fraction, not a residual-% ). All three rank the platforms identically
  (noiseless > H2 ≫ IonQ-aria ≳ IBM); none should be read as interchangeable magnitudes.
- **Multiple testing does not rescue a null:** per-run p_LR=[.058,.076,.042,.025,.0003]; the
  230-shot run survives Bonferroni and BH-FDR, and the *primary* statistic is the pooled test
  (one test, p_LR=0.0003), immune by construction.
- **Power:** ≈256 shots for p<0.05 at 80% power (`hnp_power_analysis.py`); the 230-shot run
  sat just under the floor and still fired; the 16-shot runs are far below it, as expected.

### 6.4 Specificity — the negative control (`hnp_negative_control.py`)
Run the identical test against **every** ±d class on the pooled data. n=7 classes: {0},
**{1,6}=true**, {2,5}, {3,4}.

| Platform (pooled) | {0} | **{1,6} true** | {2,5} | {3,4} | verdict |
|---|---|---|---|---|---|
| Noiseless | 1.00 | **0.0003** | 1.00 | 1.00 | only true fires |
| **IBM** | 0.63 | **0.65** | 0.14 | 0.97 | **no class fires** |
| **Quantinuum H2-1E** | 1.00 | **0.0003** | 0.52 | 0.99 | **only true fires** |

The test is **specific** (only the true class fires, on noiseless and H2) and **not
trigger-happy** (IBM: no class fires). This rules out the "any-noise-manufactures-signal"
failure mode. **But specificity here is necessary, not sufficient (carrying §5 forward).**
"Only the true class fires" is, by the §5 spoofer analysis, also what an answer-blind
device bias would produce when it happens to land on the true class — a ~`2/(n−1)` ≈ 1/3
coincidence at n=7. So the *single* H2 emulator datapoint at n=7 is **not self-certifying**
on the negative control alone; the genuineness claim rests on the *conjunction* — the fired
class matching the **held-out** key, the genuineness signature (§3.3), cross-platform
consistency (IBM/IonQ fire on no/other class), and replication — and it strengthens as `n`
grows and platforms are added (§5). We report the H2 verdict as the strongest current
datapoint under that conjunction, not as a closed proof.

### 6.5 A third platform, and the guard (`hnp_ionq_analysis.py`)
Analysing IonQ data (aria-1 / forte-1 noise models — never previously run through the test):
only H2-1E is *cleanly* genuine. IonQ aria-1 fires a stable ratio p≈0.03 that is a **near-
floor false positive** — its vote sits at the floor (0.294 vs shuffle-null 0.266; ~1/13 of
H2's separation) with heavily *non-uniform* marginals, and the higher-fidelity forte-1 is
*more* null (genuine signal would strengthen with fidelity). This motivates the **genuineness
guard**: a bare p<0.05 is necessary but not sufficient; require also (a) uniform marginals
(in the index-rounding convention — §3.3), (b) large separation, (c) fidelity-monotonicity.
Only H2 passes all four. The guard caught a false positive the bare ratio test would have
promoted.

## 7. Interpretation

### 7.1 Two regimes, named
**Verification-filter regime:** the classical check identifies a real `d` from near-noise
measurements; the device contributed no information about *which* key; the test returns null.
**Signal regime:** the cross-shot structure itself localises the d-class above chance
(p<0.05, under the §6.4 conjunction). The two are empirically separable; H2-1E is the first
datapoint we are aware of on the signal side,
every published large-`m` result (ours included) on the filter side.

### 7.2 Reframing Q-Day Prize Round 1, carefully
Not a critique of Lelli or Project Eleven: Round 1 recognised a genuine engineering
achievement and, read precisely, validated the *verification-filter regime* as a public
benchmark. Our framework names that regime, draws a falsifiable boundary, and relocates the
frontier from "largest `m` recovered" to "largest `m` recovered *in the signal regime*."

### 7.3 PQC-migration urgency
The largest verified ECC key recovery to date (m=22) does **not** imply 256-bit ECC is nearer
to attack: the remaining distance is the filter→signal boundary, gated by *fidelity*, not the
22→256 algorithmic ladder. A larger `m` in the filter regime moves nothing; a small `m` in
the signal regime is the qualitatively new event.

### 7.4 Novelty and positioning (vetted, two adversarial prior-art sweeps)
The recovery-free, answer-invariant use of outcome statistics for genuineness is in the
tradition of quantum-supremacy verification (Aaronson–Chen 2017 HOG/QUATH; linear XEB) — but
that literature targets *unstructured random circuits*, needs the ideal distribution, and is
itself spoofable (Barak–Chou–Gao 2020). Our contribution brings it to *structured
cryptanalytic* (ECDLP/HNP) circuits with a constructive permutation null. The cross-sample
*concentration* primitive is partially anticipated by Bleichenbacher's sampled bias (De
Mulder–Hutter CHES'13; LadderLeak CCS'20) — but that is single-stream and recovery-oriented;
our novelty is the **ratio of two registers**, used **recovery-free**, in a quantum-measurement
setting. The closest quantum analogue (Yang–Markidis 2026) uses single-register, recovery-
coupled features built *on* a verification filter; the closest experimental precedent
(Yamaguchi et al. 2021) traces success-vs-noise for a 2-bit DLP on IBM superconducting, not a
recovery-free signal ladder on trapped-ion ECDLP. The consistent differentiator across all
prior art is **recovery-free, beyond-verification-filter detection**. We do not claim to have
invented outcome-statistics verification, nor an unqualified "world first."

## 8. The remaining step — physical-QPU confirmation
Shot budget ≈256 (§6.3) — tens of HQC, a small run. Access path: **OLCF Quantum Program**
(QCUP, free allocation; project CSC727, in review) with Quantinuum direct PAYG as paid
fallback. The frozen analysis is pre-registered (`preregistration_hardware_m3.md`); the planned run is
a shot-ladder `{32,64,128,256,256}` valid-vote shots
on physical H2-1, two N=256 runs as confirmation replicates plus N=32/64/128 ladder rungs
that map *where on the shot axis* the signal becomes detectable on real hardware — the first
such on-hardware genuine-signal ladder for a cryptanalytic circuit. A positive pooled result
removes the "emulator" qualifier; the genuineness guard (§6.5) and the per-rung read-off make
even a null an informative, pre-committed outcome.

## 9. Conclusion
We give the field a recovery-free genuineness framework, prove its ceiling (the detected
correlation is classical → outcome statistics cannot defeat an answer-knower; genuineness is
protocol-borne), characterise its adversarial robustness (`2/(n−1)`, cross-platform), and
apply it across platforms: the verification-filter regime is universal on IBM-class noise, and
high-fidelity (H2-class) noise crosses into the signal regime on the *same* small circuit —
fidelity, not problem size, is the gate. Our 22-bit record is real and useful as a *regime
characterisation*. The framework, the limit theorem, and the boundary stand on emulator +
theory; the physical-QPU datapoint is the next milestone, expected at modest `m`.

## Appendix A — Reproducibility
All job IDs, raw counts, scripts public at `github.com/geoAlpine/ai-quantum-cryptanalysis`
(MIT). The classification is one command: `python scripts/hnp_score_matrix.py` (offline).
Framework/limit/robustness: `hnp_ratio_uniformity.py`, `hnp_genuineness_limit.py`,
`hnp_spoofer_defense.py`, `hnp_spoofer_nscaling.py`, `hnp_cross_platform_concordance.py`,
`hnp_ionq_analysis.py`, `hnp_m5_signature.py`.

## Appendix B — AI-agent provenance
Solver, oracle, extractor, framework, limit theorem, and this draft co-developed with an LLM
agent (Anthropic Claude via Claude Code); see `AGENT.md`. Documented as a methodological point.

## Appendix C — The m=5 exploration (compressed)
A long residual-score analysis at m=5 (n=31) hit a multiplicative-alias band and an isolated
`t=8` resonance, which a data-driven *index-space* readout (`d = s_k·s_j⁻¹`,
`hnp_m5_peaks.py`) resolved: the index-ratio recovers `d_true` at ~100% of readable mass at
all tested `m` and `t`, with no aliasing or ±d degeneracy — the "resonance" was a
wrong-statistic artifact. Under noise (`hnp_m5_noisy_quimb.py`) the index-ratio discriminates
at m=5 and m=7 (textbook decay to the uniform floor). The genuineness signature is
`m`-independent (§3.3). The blow-by-blow (with ~10 self-corrections) lives in the script
docstrings and lab memory; the defensible paper scope is the m=3 anchor + the index-ratio
framework, with m=5 as validated-in-simulation extension.

## References
Shor 1994; Beauregard 2003; Mosca–Ekert 1998; Cuccaro et al. 2004; Boneh–Venkatesan 1996 (HNP);
Ekerå short-DLP & post-processing (eprint 2016/1128, 2017/1122; arXiv:2309.01754 — sweep-verified);
Ekerå–Håstad 2017; Smolin–Smith–Vargo 2013 (Nature, nature12290);
De Mulder–Hutter–Tunstall CHES'13 (Bleichenbacher bias, eprint 2013/346); LadderLeak CCS'20
(eprint 2020/615); Aaronson–Chen 2017 (HOG/QUATH, arXiv:1612.05903); Aaronson–Gunn 2019
(linear XEB, arXiv:1910.12085); Barak–Chou–Gao 2020 (XEB spoofing, arXiv:2005.02421);
Yang–Markidis 2026 (arXiv:2605.16074); Yamaguchi et al. 2021 (arXiv:2111.06102);
Lelli 2026; Project Eleven Q-Day Prize 2026; ECDLP challenge ladder (arXiv:2508.14011);
Quantinuum H2 spec; IBM Heron r2 calibration.

---

