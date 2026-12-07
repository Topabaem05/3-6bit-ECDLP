# Response to the audit of draft v0.1 (draft v0.2)

- Audit: `AUDIT_v0.1.md` (0 Blocker, 8 Major, 24 Minor). Response written 2026-12-07 for draft v0.2.
- Author of this response and of the v0.2 edits: AI agent sessions of the same model family as the
  authors and the auditor (one session per section group, then one consistency session). This is
  not a human review.
- Everything in the paper is simulation-only under an assumed noise model; nothing was run on
  hardware. M4H (campaign v4) and follow-up F1 are still running: their values stay placeholders
  (`\MfourHPending`, `\FOnePending`) and no partial output was read as a result.
- v0.3 note (2026-12-07): M4H and follow-up F1 have since finished; draft v0.3 reports them (see
  `CHANGELOG.md`). The M4H rule of item m18 below was revised for v0.3, because the final
  `v_eval3/results.json` has no `status` and its `verdict` is a dict: the macros are now filled
  only if the single verifier, the parallel judge (`results_parallel.json`, final `status`) and
  the final-verdict record of `MILESTONE_H.md` agree on the verdict, H1-H8 and the campaign
  sha256 (`m4h_crosscheck()`; 25 gate cases tested). The rest of this response describes v0.2.
- This file contains no file-ID -> key mapping and no per-key data in file-ID order.
- Line numbers refer to the v0.2 sources on 2026-12-07 and will drift with later edits; the
  paragraph names stay valid.

Status legend: **fixed**; **no change needed** (with reason); **deferred** (with reason).

## Majors

| # | Status | Where (v0.2) | What changed |
|:--|:--|:--|:--|
| M1 H-direct attributed to the key-free table-keyed compiler | fixed | `abstract.tex` 36-40; `introduction.tex` contribution 4 (110-117) and 5 (119-128); `conclusion.tex` 12-20; `design.tex` "Key-free, table-keyed compilation" 52-58, "Assembled circuits", Table 1 caption; `background.tex` Table `tab:related` (our row) and "What we take ..."; `hardware.tex` 12-16; `limitations.tex` "The recommended design was not judged in M4R" | "Key-free, table-keyed" and "exactly verified" are scoped to L-direct. H-direct is described as assembled by the first-iteration point-keyed compiler (blocks chosen by constant point from a library named by multiples of G, which the narrow reading of criterion A excludes), register-a blocks exact on reachable inputs only, outside the verdict; table-keyed compilation is M4H criterion H1 (pending). |
| M2 "registered for campaign v4" | fixed | Fig. 3 caption (`results.tex` 150-153), Table 3 caption (229-231), Fig. 5 caption (297-301): "chosen by decision H-D1 ... (not registered in this draft)"; `hardware.tex` 36-40 and "Budget and registration requirements" rewritten as requirements ("must pin", "must read", "is to use"); `limitations.tex` 39 "the v4 design adds one (KF)"; `abstract.tex` 39, `introduction.tex` 142-143 and 166, `conclusion.tex` 30-32 | No text states or implies that a v4 registration exists; the conclusion says M4H must register it before any target data exist. |
| M3 recorded per-shot cost above the break-even omitted | fixed | `abstract.tex` 28-32; `introduction.tex` 136-144 (honest-account item); `results.tex` Table 2 row E (70-74) and "Budget" (251-272); `limitations.tex` "Budget model and hard caps" (64-78); `conclusion.tex` 15-18 | The R5-recorded 1.03-1.28 ms per shot (macros `\icShotCostRFiveLo/Hi`, `\rlShotCostRFiveLo/Hi`, unsourced job times) is stated to exceed the 0.821 ms break-even (all four thresholds in Results), and the pessimistic per-PUB margin (6.7 s, `\icPessPubMargin`/`\rlPessPubMargin`) is quoted wherever the 188.6 s headline appears. Limitations adds the budget-guard consequence at that cost. |
| M4 1,218 -> 66 CZ mixes two savings | fixed | `introduction.tex` contribution 5 (119-123); `design.tex` "Reachable-domain blocks" (97-106) | Both comparisons are given and attributed: package full-domain 1,218 CZ -> L-direct full-domain 266 CZ in the assembled package-key circuit (256 at per-constant best placements; `\pdcARegLdirectRefKey`, `\pdcARegLdirectBestPlacements` = `\icARegLdirectFullTFive`), factor 4.6 from synthesis; 266 -> 66 CZ, factor 4.0, from the reachable-domain relaxation. |
| M5 false "all files and settings" Delta-eta maximum | fixed | `methods.tex` "Aer cross-check" (84-91); `results.tex` "Final verifier" (330-336), Table 2 row G, Fig. 6 caption (346-349); `figures/scripts/fig6_agreement.py` | The maximum is now computed by script over all `e9_G.json` summary entries (0.0013, own K-layered runs; `\pdcAerMaxdEtaAny` = `\rlAerMaxdEtaAllEntries` = `\rlAerMaxdEtaOwnKlayered`), with 0.0009 (own K-median) and 0.0012 (W6b's 120 pairs) named separately. The script stops if the maximising entry changes. |
| M6 "blind" overclaims | fixed | `main.tex` title and subtitle; Fig. 1 caption (`design.tex` 156-163) and `figures/scripts/fig1_concept.py` panel (b); `abstract.tex` 16-17; `introduction.tex` contribution 2; `background.tex` table row and combination statement ("designed to be blind"; "its blinding needs new file IDs and an isolated analyst") | Title: "A pre-registered, finitely certified benchmarking method ... (blind by design)"; subtitle: blinding needs an isolated analyst and is not yet implemented. Fig. 1b: "new random file IDs; ... blind only with an isolated analyst". |
| M7 two evidence-binding defects | fixed | `results.tex` Table 2 rows B and D; `scripts/make_numbers.py` (`E6_D_N_KEY`, `rlBlocksPassPathOne`, `rlNDevalVevalTwo`) | Criterion B prints the verifier's own-path pass count (`e2_B.json summary > pass_path1`). The N of criterion D is the `e6_D.json` key that `\vevalMinPSixK` is read from; the script asserts that it equals the smallest K-median N_T of campaign v3 and that the trial count matches. |
| M8 verifier independence overstated | fixed | `introduction.tex` 82-86 ("largely separate code"; reuse of the producer's estimator and the first verifier's density-matrix code); `results.tex` 36-43 and 327; `methods.tex` 9-11 and 85-86; `limitations.tex` "Same-model verification"; `abstract.tex` 33; `conclusion.tex` 26; `main.tex` status box; `backmatter.tex` Acknowledgments | Every independence statement now says "largely separate code" or names the reused components. |

## Minors

| # | Status | Where (v0.2) | What changed |
|:--|:--|:--|:--|
| m1 R1 settings span two model variants | fixed | `abstract.tex` 21; `introduction.tex` 74-76; `results.tex` 13-16; `appendix.tex` "Settings of the original-circuit audit" | Additive and relaxation-subtracted counts and maxima are given (macros `\rlROneSettings*`, `\rlEtaPackageMax*`, `\appROne*`). |
| m2 producer validity numbers mislabelled | fixed | `certification.tex` "Checks of the proof and implementation" (164-171) | Rates labelled by law family and method: two-point exact fixed N, two-point exact anytime (new `\pdcValidityTwoPointAnytime`), Monte Carlo on tilted boundary laws; V-proof's two values labelled likewise. |
| m3 D0 tie effect understated | fixed | `certification.tex` 177-189; `appendix.tex` Table `tab:frozen` row "D0 key ties" | V-proof (up to 8.4 nats on N <= 16 tables) and V-eval2 (up to 0.015 nats on two tables) quantified; no decision changed; v3 tie rule only as the planned H-D4 item. |
| m4 cap-sum sentence | fixed | `results.tex` "Budget" 268-271 | "above the 480 s limit" and "above the whole 600 s budget" attached to the right values. |
| m5 worst path and job count | fixed | `results.tex` "Procedure" 178-180 and "Budget" 253-255 | Probes P1-P3 named with their shots; job count from evidence (`\rlJobsWorstPath`); Job C described as a diagnostic replicate that never certifies. |
| m6 fixed-N trial counts; KAT caveat | fixed | `results.tex` Table 3 caption (226-231), "Fixed-N alternatives" (281-292), Fig. 5 caption | Trial counts per scenario stated; the four-decimal resolution caveat added; the W7 H-direct plan's KAT shots and the weak-KAT probability at x1.5 quoted (macros `\rlKatShotsHdirPlan`, `\rlKatWeakKey`, `\rlKatWeakP`, `\rlKatGatePassPct`). |
| m7 steep-region definition | fixed | `results.tex` Table 2 row G (`\rlSteepLo/Hi` from REPORT); `figures/scripts/fig6_agreement.py` (V-eval2's definition) | M4R text reads the interval from REPORT; `hardware.tex` H7 keeps the MILESTONE_H values, which belong to M4H. |
| m8 145-CZ claim source | fixed | `introduction.tex` 73 (`\icCzPackageClaimed`) | Read from the REPORT sentence that states it as a claim; checked equal to the SPEC value. |
| m9 criterion C value one path only | fixed | `results.tex` Table 2 row C (`\rlTvdMaxThreePaths`) | Maximum over the three simulation paths. |
| m10 provenance mismatches | fixed | `results.tex` Table 2 row E (`\rlVevalQpuWorst*`), "Procedure" (`\rlKatTrialsEFourKgood`), 91-93 (`\rlNWFourLow/High`); `limitations.tex` "Campaign-wide bound" (`\rlAlphaWide`, `\rlShotFactorWide` from REPORT section 5.2); `appendix.tex` decision 5 (`\appVevalOneLdirectN`) | Each value now comes from the file the text attributes it to; N labels come from the evidence key the value is read from. |
| m11 infinity in Table 1 | fixed | `design.tex` Table 1 caption (124-129) | Meaning given, with the rule-R margin (`\pdcMarginRuleRLconjKlayered`) and the floor. |
| m12 figure encodings and captions | fixed | Fig. 7 caption (`results.tex` 361-363, symlog with `\rlFigSevenLinthresh`); Fig. 4 caption (167-171) and `fig4_margins.py` (only same-sign segments joined); Fig. 2 (`fig2_resources.py`, arrows above the axis; caption `design.tex` 178-181); Fig. 3 caption (147-149, interpolation stated); Fig. 5 caption (304-306, table-count scopes); Fig. 1 (`fig1_concept.py` STOP box; caption 161-163) | All seven figures regenerated by `build_all.sh`. |
| m13 feed-forward on photons | fixed | `introduction.tex` 9-12; `background.tex` paragraph 1 and table row | Photonic recycling used post-selection; feed-forward attributed to the ion and superconducting experiments. |
| m14 citation depth | fixed | `background.tex` (whole section), `references.bib` | Royall, Wilks, Chernoff, Self-Liang cited at title level; MMD2003 "as described in the survey"; Ekera items cut to their abstracts; Bagourd "several cloud quantum platforms"; the Sampler decoupling limitation attributed to the R5 record (`\bgRFiveAccessed`); venue strings split into fields. |
| m15 Open Plan budget uncited | fixed | `introduction.tex` 63-67 | Allowance read from `r5_context/sources.json` with its access date (`\icOpenPlanAccessed`) and path. |
| m16 criterion F paraphrase | fixed | `certification.tex` 6-10; `appendix.tex` "Wording of criterion F" | "Finite-sample" marked as our reading of "analytic", not the wording. |
| m17 hand-typed numbers | no change needed | `methods.tex` noise paragraph; `certification.tex` visibility model | Only definitional constants remain (the depolarising parameter is now written as the general formula lambda = De/(D-1); 1/2 as `\tfrac12`). `check_tex.py` passes. |
| m18 M4H integration robustness | fixed | `scripts/make_numbers.py` (`M4H_FINAL`, `M4H_FINAL_STATUS`, `m4h_final_verdict`, warning in `add_m4h`); `evlib.py` (`FORBIDDEN_FIELDS`, `delivered_file_ids`, `id_token_regex`); `scripts/check_tex.py`, `scripts/check_outputs.py`, `figlib.py` (`FILE_ID_RE`); `README.md` | A verdict is final only with an explicit final `status` and a bare REACHED / NOT REACHED / 도달 / 미도달 verdict (anchored; "H1-H3 reached" and a missing status are rejected; eight cases tested). Leak scanners and the figure text audit also match every ID listed in the delivery directories, including the M4H deliveries (directory listings only; an M4H-format ID was detected in a planted string, clean text was not flagged). `FORBIDDEN_FIELDS` adds `min_file`, `min_key`, `noiseless_keys`, `cz_per_file`, `delivered_match_per_key`, `p_by_key` (blocking tested). e3_C's `kat_keys` dict cannot be listed (same name as a harmless list in `w6_ldirect/results.json`); README now says this field is kept out by review only. |
| m19 absolute interpreter path | fixed | `scripts/build_all.sh` | Default interpreter found relative to the repository; no absolute local path remains in `paper/`. |
| m20 data availability | fixed | `backmatter.tex` "Data and code availability" | All paths relative to `research/`; M4H list includes `w11_campaign_v4/` and `v_eval3_parts/`; PRIOR_ART_CHECK.md named as the source of the self-published citations. |
| m21 abstract Aer caveat | fixed | `abstract.tex` 27-28 | "Aer re-simulation of the same noise model (an implementation check)". |
| m22 model judgement as device statement | fixed | `hardware.tex` 9-10; `conclusion.tex` 11-12 | "under the assumed noise model"; "could not be certified within its shot budget under the assumed Heron r2-class noise model". |
| m23 L-conj relabelling share | fixed | `design.tex` "L-conj and L-merged" (82-84) | Stated as a share of the pre-optimisation count, mean over constants, not of the final counts. |
| m24 "rigorous" | fixed | `results.tex` "Power of rule S" (105-109) | Qualified: bound for classes (i)/(ii), proof not reviewed by a human expert. |

## Prior-art reframing (from `r7_literature/PRIOR_ART_CHECK.md`, not an audit item)

| Item | Where | Note |
|:--|:--|:--|
| Small-curve hardware runs exist; no priority claim | `introduction.tex` "Small elliptic-curve runs already exist", "What we did"; `background.tex` "What we take ... and what we add"; `limitations.tex` "No hardware data", "Scope of the literature search" | Explicit no-priority statement; the combination statement is limited to the sources searched up to `\icPriorArtDate` / `\bgAccessDate`. |
| Null pass rates of prior criteria | `abstract.tex` 3-9; `introduction.tex` "Null pass rates"; `background.tex`; `results.tex` F1 subsection | Values from `noise_baselines.json` (our re-computation), labelled as describing the criteria, not the devices. |
| Provenance limit (Aoki) | `certification.tex` Remark (f); `background.tex` "Statistical tests ..."; `limitations.tex` "Correct key, not quantum provenance"; `introduction.tex` honest-account item | The bound limits wrong keys; it does not show quantum provenance. |
| Citations of self-published sources | `introduction.tex` (the v0.2 `\todo` replaced by `\citep{Lelli2026, Aoki2026, TEYGU2026, Gidney2026QDay, Adam2026urandom}` and a note that these five sources are self-published and not peer reviewed); `references.bib`; `scripts/make_bib.py` | `make_bib.py` now checks the curated file: refs.json keys must be DOI-verified with matching DOI/year; the eleven other keys must be rows of the PRIOR_ART_CHECK.md citation table with a matching DOI/URL; no stale entries (tested on planted failures). |

## Consistency pass (v0.2)

- `scripts/build_all.sh` passes end to end: numbers (590 macros; M4H placeholders kept, because
  `v_eval3/results.json` does not exist), bibliography check (59 entries: 48 from refs.json, 11
  from PRIOR_ART_CHECK.md), all seven figures, `check_outputs.py`, `check_tex.py` (49 labels,
  123 references resolved, no hand-typed numbers, no file-ID tokens).
- A separate cross-section script (scratch, read-only) found every `\ref` and `\cite` resolved,
  no stale bibliography entry, all macros defined, and equal printed values for all synonym
  macro pairs that different section owners defined (for example `\icTippPassUniform` and
  `\bgTippFivePassUniform`). A new final block in `make_numbers.py` now enforces that equality
  on every build (tested with a planted divergence).
- Text aligned across sections: main.tex status box and Acknowledgments ("largely separate code");
  background combination statement ("designed to be blind"); hardware.tex ("larger margins at
  every degradation factor examined", which `w6_rigorous/out/s5b_margins.json` supports for all
  seven factors, raw and normalised); appendix tables now referenced in the text.

## Deferred or open

- **PDF not built.** `tectonic --only-cached main.tex` (tectonic 0.17.0) fails with
  `failed to open input file "tectonic-format-latex.tex"`: no cached LaTeX format. No other TeX
  engine is installed and nothing was downloaded. LaTeX compile errors, the width of Table
  `tab:related` and float placement are untested.
- **M4H and F1 results** remain placeholders; abstract, introduction, results (Section on F1),
  hardware, limitations and conclusion must be updated when final verdicts exist.
- **Abstract length** (about 430 words) exceeds typical venue limits; trimming is deferred to
  venue selection.
- **Gutmann-Neuhaus 2025** is not cited: refs.json marks it unverified.
- **Aono et al. 2022 and Dallaire-Demers et al.** were read as abstracts only; Aoki's Zenodo
  body was not read; TEYGU and Aoki's code were not re-run. The text labels these limits.
- **Self-published sources can change**; the prior-art search must be repeated before
  submission (stated in the text).
- **Duplicate macros** (ic/bg/pdc/rl synonyms) are kept, because merging them would touch every
  section block; their equality is enforced by the build instead.
- **User decisions.** The seven M4R interpretation decisions and five M4H decisions are still
  unconfirmed by the user.
