# Audit of paper draft v0.1 (adversarial, read-only)

- Audited: `research/r6_m4_redesign/paper/` (main.tex, sections/*.tex, numbers.tex, numbers_manifest.json,
  references.bib, figures/*.png + figures/scripts/*.py, scripts/*.py), against the evidence files that the draft cites.
- Date: 2026-12-07. Auditor: a separate agent session (same model family as the authors; not a human reviewer).
- Everything audited is simulation-only under an assumed noise model; nothing was run on hardware.
- This file contains no file-ID -> key mapping and no per-key data in file-ID order.

## 0. Summary

| Rank | Count | One-line gist |
|:--|--:|:--|
| Blocker | 0 | No leak, no hardware claim, no fabricated or mismatched headline number, no unverified citation. |
| Major | 8 | H-direct attributed to the table-keyed compiler; "registered for campaign v4" (nothing is registered yet); budget caveat (recorded per-shot cost above the threshold) omitted; misleading 1,218 -> 66 CZ comparison; false "all files and settings" Delta-eta maximum; "blind" overclaims (title, Fig. 1b); two evidence-binding defects (criterion-B pass count, N of criterion D); intro overstates verifier independence. |
| Minor | 24 | Wording, provenance, figure encodings, caption completeness, citation depth, M4H-integration robustness. |

Numbers: all 446 macros were checked (Section 5: 445 manifest entries plus the `\MfourHPending` wrapper). 264 key-path
macros were re-resolved by an independent script with 0 mismatches; 34 regex macros were re-run (all match); the 44
noise-setting, 93 derived/parsed and 10 placeholder macros were checked by hand against the evidence; rounding is correct everywhere; the 37 evidence files recorded in numbers_manifest.json still
have the recorded sha256 (0 stale). The defects found are about *meaning* (what a value is said to be), not about
transcription.

Leak check (Section 8): PASS.

---

## 1. Blocker

None found.

---

## 2. Major

### M1. Abstract, contributions and conclusion attribute the H-direct circuits to the key-free table-keyed compiler and to "exactly verified blocks"

- Where: `sections/abstract.tex:9-13` ("With a key-free, permutation-table-keyed compilation ... we obtain circuits for all
  10 keys with 509-530 CZ (L-direct ...) and 323-337 CZ (H-direct ...)"); `sections/conclusion.tex:4-7` ("can be rebuilt,
  with a key-free table-keyed compiler and exactly verified blocks, at 509-530 CZ (L-direct) or 323-337 CZ (H-direct)");
  `sections/introduction.tex:48-52` (contribution 2 follows contribution 1 and "give[s] the H-direct design").
- Evidence: `SPEC_v4.md` §1: "The existing W4/W5 H-direct circuits select blocks 'by constant point' from a library carrying
  [k]G names; v4 must instead use a coordinate-only, permutation-table-keyed compiler". `w4_eval/RESULTS.md:26`: blocks are
  chosen by constant *point*. `MILESTONE_H.md` H1 (table-keyed H-direct delivery) has no verdict yet. `REPORT_M4_재설계.md`
  §1 ("대가"): H-direct still needs the table-keyed compiler and has no A-G verification under rule S. H-direct register-a
  blocks are exact only on reachable inputs, so "exactly verified blocks" does not hold for H-direct in the sense of
  Definition 1.
- Why it matters: criterion A (no Q comparison, narrow reading) is the paper's defence against the Smolin-type critique;
  the point-keyed W4 compiler compares Q-derived points with a library of G-multiples, which is exactly what the narrow
  reading excludes. The table-keyed H-direct compile is pending (M4H, H1).
- Fix: scope "key-free, table-keyed" and "exactly verified" to L-direct. State that the H-direct circuits were assembled
  by the first-iteration point-keyed compiler, that their table-keyed compilation is M4H criterion H1 (pending), and that
  their register-a blocks are exact on reachable inputs only.

### M2. "Registered for campaign v4" and present-tense v4 registration properties, although no v4 registration exists

- Where: `sections/results.tex:137-138` (Fig. 3 caption: "the H-direct fixed N_T = 8,192 registered for campaign v4"),
  `results.tex:207-208` (Table 3 caption), `results.tex:266-267` (Fig. 5 caption); `sections/hardware.tex:47-55`
  ("The registration file pins the sha256 of every code and data file ..., the decision code reads all constants from it
  and checks the hashes on load, and no analyst-visible or public file links file IDs to keys ... Every certification
  decision ... uses rule S v3"); `sections/limitations.tex:16` ("v4 adds one (KF)").
- Evidence: no `campaign_v4*.json` exists anywhere under `r6_m4_redesign/` (searched); `w11_campaign_v4/` holds only
  pre-freeze scripts; `MILESTONE_H.md` "판정 기록: (아직 없음)"; N_T = 8,192 is decision H-D1 (`MILESTONE_H.md`), and the
  registration properties are requirements in `SPEC_v4.md` §2-§5 ("must"). `w7_campaign/out/s5_hdirect.json` `status`:
  "alternative plan, reported only".
- Fix: "the fixed N_T = 8,192 chosen by decision H-D1 for campaign v4 (not yet registered)"; rewrite hardware.tex 47-55 as
  requirements of M4H ("must pin ...", "must read ..."); "v4 is designed to add one (KF)".

### M3. Budget statements omit that the only recorded per-shot cost exceeds the break-even threshold

- Where: `sections/results.tex:233-236` ("if the true cost per shot exceeds 0.821 ms ... the worst path exceeds the
  limit"), `sections/limitations.tex:39-42`, `sections/abstract.tex:20-21`, `sections/conclusion.tex:10`.
- Evidence: `r5_context/RESULTS.md:61` records 1.03-1.28 ms per shot for the package job; `w7_campaign/RESULTS.md:98`:
  "R5는 패키지 job의 샷당 1.03-1.28 ms(출처 미상)를 기록했다. 이 값이 맞으면 정적 최악 경로는 넘는다."
  `REPORT_M4_재설계.md` §1 (QPU 예산 row) states the same, and that the pessimistic per-PUB margin is only 6.7 s
  (473.3 s vs 480 s).
- Why it matters: the paper presents 188.6 s vs 480 s as the headline budget result; the one recorded (unsourced)
  per-shot value would put the worst allowed v3 path above the limit.
- Fix: add one sentence (with macros read from R5/W7) that the recorded 1.03-1.28 ms (source unknown) exceeds the
  0.821 ms threshold; mention the 6.7 s pessimistic per-PUB margin where the 188.6 s headline appears.

### M4. The reachable-domain saving is presented as 1,218 -> 66 CZ, but 1,218 is the original package's cost, not the full-domain L-direct cost

- Where: `sections/introduction.tex:48-52` ("Blocks that are exact only on those inputs ... cut the first-register cost
  from 1,218 CZ (original, full domain) to 66 CZ"); `sections/design.tex:81-83`.
- Evidence: `w1c_reachable/results.json` `package_full_domain_T5_a_stage_cz` = {330, 302, 259, 327} (the package's own
  register-a stages; sum 1,218). The fair full-domain comparison is the L-direct register-a cost: the best T5 blocks for
  [8]G, [4]G, [2]G, G are 72 + 57 + 64 + 63 = 256 CZ (`w1a_direct/results.json` `per_constant_best`), consistent with the
  per-key gap L-direct minus H-direct of about 186-193 CZ (`w4_eval/results.json` `cz_range`: 509-530 vs 323-337).
- Why it matters: the reachable-domain idea gives roughly a 4x saving on register a; the 18x figure mixes in the L-direct
  synthesis gain already claimed in contribution 1.
- Fix: quote both comparisons (package full-domain 1,218; L-direct full-domain about 256, from evidence via a macro) and
  attribute each saving to its cause.

### M5. False universal statement on signal-fraction agreement ("0.0012 over all compared files and settings")

- Where: `sections/results.tex:294-295`.
- Evidence: `verification/v_eval2/out/e9_G.json` `summary`: `w6b_all120.max_abs_d_eta` = 0.00119 (the macro), but
  `own|K-layered.max_abs_d_eta` = 0.00133. Fig. 6b plots that own-Aer point at about -0.0013, below both annotated maxima
  (0.0009 own K-median, 0.0012 W6b).
- Fix: compute the maximum over all summary entries by script (0.0013), or restrict the wording to "W6b's 120
  file-setting pairs". Mention the own K-layered value in the Fig. 6 caption.

### M6. "Blind" overclaims: title and Fig. 1b

- Where: `main.tex:56` (title "A blind, finitely certified ... benchmark"); `figures/fig1_concept.png` panel (b), Job B
  box "random file IDs hide keys" (`figures/scripts/fig1_concept.py:172`).
- Evidence: the paper itself (`sections/limitations.tex:48-58`, `sections/hardware.tex:10-11`): current IDs are exposed,
  "Renaming is not enough", blinding holds only under role separation with allow-listed files, and the v3 tools cannot run
  that way. `REPORT_M4_재설계.md` §7.2 item 9.
- Fix: title e.g. "A pre-registered, finitely certified ... benchmark (blind by design)"; Fig. 1b text "new random file
  IDs; blinding requires an isolated analyst".

### M7. Two evidence-binding defects that could hide a change in the evidence

- Criterion B pass count: `sections/results.tex:52` prints `\vevalTwoBlocks/\vevalTwoBlocks` (total/total). The verifier's
  own-path pass count exists as `e2_B.json summary > pass_path1` but is never read. Today the value is 96/96 (correct), but
  a failure would still print 96/96.
- N of criterion D: `\nDeval` (6,144; used in `sections/abstract.tex:19` and `sections/results.tex:60`) is derived as
  "min key of `w7_campaign/out/s3_oc.json` protocol_rows > 0 > N_T_hist", i.e. from the producer's OC histogram, while the
  probability it qualifies (`\vevalMinPSixK`) is read from `v_eval2/out/e6_D.json fixed > 6144`. If the OC histogram
  changes, the text would pair a V-eval2 probability with a different N.
- Fix: read `pass_path1`; take the N from the `e6_D.json` key that `\vevalMinPSixK` is read from (and assert equality with
  the smallest K-median N_T if that linkage is wanted).

### M8. The introduction overstates verifier independence

- Where: `sections/introduction.tex:36-37` ("Agent sessions that did not write the producer code checked each criterion
  with their own code"); `sections/results.tex:289` ("computed exact noisy laws with a density-matrix code other than
  dmsim").
- Evidence: V-eval2 imports the producer's W2 `decode_batch` (`verification/v_eval2/e6_D_power.py:71-96` for the KAT
  eta-hat that sets N_T in the protocol part of criterion D; `e9_G_aer.py:140-150` for eta-hat in criterion G;
  `e4_laws.py:46-47`), and computes the exact noisy laws with the first verifier's `vlib.DM` (`e4_laws.py` docstring:
  "V-eval vlib.DM, not dmsim"). `results.tex:34-35` discloses the estimator reuse but not the vlib reuse.
- Fix: in the introduction, "checked each criterion with largely separate code (Section 7.5)"; in results.tex:289 name
  the density-matrix code as the first verifier's.

---

## 3. Minor

m1. **R1 settings span two noise-model variants.** `abstract.tex:8-9`, `introduction.tex:29-30`, `results.tex:10-12`:
"96 assumed noise settings ... at most 0.0144". Evidence `r1_qasm_audit/results.json goal6_noise_actual`: 64 "additive" +
32 "budgeted" settings; 0.0144 is the budgeted maximum, the additive (the paper's model, `methods.tex:16-17`) maximum is
0.0075. The bound remains true; say that the 96 settings include a relaxation-subtracted variant.

m2. **Producer validity numbers mislabelled.** `certification.tex:148-150`: "On adversarial two- and three-point laws ...
0.0127 (fixed N) and 0.0595 (anytime)". In `w6_rigorous/results.json validity > 0.1`, 0.0595 is `a1_max_anytime` from the
tilted realisable laws (Monte Carlo); the two-point anytime maximum is `a2_anytime_max` = 0.0235. "Tested exactly" also
does not apply to the a1 family.

m3. **D0 tie effect understated.** `certification.tex:155-156` "changes log E_I only on tiny tables". V-proof found up to
8.4 nats on N <= 16 tables, but `REPORT_M4_재설계.md` §5.4 item 1 also records V-eval2's tolerance rule differing by up to
0.015 nats on two x2.5 tables with N = 256 and 6,144 (no decision changed).

m4. **Cap-sum sentence.** `results.tex:241-243`: "the caps reach 487 s at N_T = 20,480 and 710 s at the cap, above both 480
and 600 s" - 487 s is below 600 s. Rephrase: "487 s (above 480 s) ... 710 s (above 600 s)".

m5. **Worst path description and job count.** `results.tex:231-232` "A -> A' -> B at the cap ... 569,844 shots": the
evidence path (`w7_campaign/out/s2_budget.json worst_allowed`, 6 jobs; `e7_E.json`) includes probes P1-P3 (8,692 shots,
part of the 20,680 calibration shots). `results.tex:160` "an optional usage-probe stage and three jobs" then adds Job C.

m6. **Fixed-N rows lack their trial counts and a known KAT caveat.** `results.tex:205-226` (Table 3) and `253-255`:
fixed-N columns come from 2,000 trials per scenario (`s3_oc.json fixed_rows[*].trials`, `s5_hdirect.json rows[*].trials`),
printed with four decimals, and "certifies all keys in every scenario up to x1.5" is stated without "in 2,000 trials"
(Fig. 5a states 2,000; the table does not). The W7 H-direct cost plan quoted at `results.tex:255-257` uses 4,096-shot
KATs, under which KAT key 2 certifies with probability 0.867 at x1.5 (`REPORT_M4_재설계.md` §1); not mentioned.

m7. **Steep-region definition.** `results.tex:71-72` uses `\steepLo/\steepHi` (0.2-0.9) read from `MILESTONE_H.md` (H7)
for an M4R claim; V-eval2/REPORT use the same interval, so the value is right but should be read from V-eval2/REPORT.
`figures/scripts/fig6_agreement.py:41` defines the steep region as 0.1 < min P < 0.9; at N = 2,048 min P is 0.18 (paired)
and 0.163 (direct), i.e. outside 0.2-0.9.

m8. **"Package claimed 145 CZ" sourced from a different sentence.** `introduction.tex:28`: `\czPackageClaimed` is read by
regex "hypothetical (\d+)-CZ circuit" in `SPEC.md:12`; the claim attribution is supported by `REPORT_M4_재설계.md` §2.
Use a source that states the claim.

m9. **Criterion C value is one path only.** `results.tex:56-57` "maximum distance 4.1e-15 over 12 files and three
simulation paths": `\tvdMaxNoiselessVevalTwo` is `e3_C.json summary > max_tvd_own`; the maximum over the three paths is
4.14e-15 (`max_tvd_w2`), same rounding. Read the max of the three fields.

m10. **Further provenance mismatches (values correct today).** Table 2 row E (`results.tex:62-64`, caption "as judged by
V-eval2") takes 188.6/228.6/373.3/473.3 s from the producer's `s2_budget.json`, while `e7_E.json worst` has the verifier's
identical values. `\katTrialsPerError` (2,000) is taken from `kat_errors > gate > 0` (E0, K-median) instead of the E4/K-good
entry it describes (also 2,000; note E7 entries have 400). `\alphaWide` comes from an ad hoc formula, not from
`REPORT_M4_재설계.md` §5.2. The `\nGrid...` macros are literals checked for membership in the v3 grid and then used as N
labels for W4 and e9_G values (e.g. `\ruleRLdirectMinPFourK` "at" `\nGridFourZeroNineSix`, `results.tex:81-82`).

m11. **Infinity in Table 1 unexplained.** `design.tex:116-117`: L-conj K-layered N90 printed as infinity; meaning (rule-R
margin 0.00039 below G_min = 0.001, `w4_eval/results.json design_eval > L-conj|T5|4|4|K-layered`) is given only in the
Fig. 2 caption. Add to the Table 1 caption.

m12. **Figure encodings and caption completeness.**
- Fig. 7: x axis is symlog (linear within +-10; `fig7_nulls.py:86`), not stated in the caption or footer.
- Fig. 4: lines cross zero inside the linear part of a symlog axis between categorical factors, suggesting a crossing near
  x3.4 that was not computed (footer states symlog/categorical; caption does not).
- Fig. 2b: "arrows mark N90 = infinity" (`design.tex:148`) but the markers are triangles drawn at an arbitrary finite
  y = 1.76e6 (`fig2_resources.py:98`), near real data on a log axis.
- Fig. 3: bold "worst key" lines are log-linear interpolations between sparse MC points (manifest caption says so);
  the LaTeX caption (`results.tex:134`) says only "pointwise minimum".
- Fig. 5a: "0 in 2,871,124 tables" includes 720,000 H-direct fixed-N tables (`fig5_campaign.py:85`), while the text
  (`results.tex:200`) quotes 2,151,124; align scopes.
- Fig. 1b: STOP box lists "KAT not certified"; in v3 that leads to A', not STOP (true for v4 only).

m13. **Feed-forward on photons.** `introduction.tex:10-11` "qubit recycling and feed-forward exist on photons ..." while
`background.tex:15-16` and LITERATURE note that Martin-Lopez 2012 used post-selection, not feed-forward.

m14. **Citation depth.** All 48 cited keys are in refs.json with `doi_verified: true`; DOI and year in references.bib are
identical to refs.json; the single unverified entry (GutmannNeuhaus2025) is not cited. However, several are cited for
content the literature track did not read: Royall2000, Wilks1938, Chernoff1954, SelfLiang1987 (metadata only, "원문
미열람", `r7_literature/LITERATURE.md:310-313, 334`), MMD2003 (secondary source), EkeraHastad2017, Ekera2020DCC,
Ekera2021JMC (abstract only), Bagourd2025 (abstract only; LITERATURE says "여러 클라우드 QPU", so "on IBM hardware" at
`background.tex:38-39` is unconfirmed). `background.tex:49` attributes "on IBM devices [DD] must be inserted by hand" to
Baumer2024QFT; the Sampler-incompatibility fact comes from R5 (LITERATURE.md:88). ShendeMarkov2009 DOI suffix "QIC8" vs
volume 9 is a recorded Crossref quirk (LITERATURE.md:248), not an error. Venue strings are placed in `journal` fields
(cosmetic).

m15. **Uncited time-sensitive external fact.** `introduction.tex:19-20` "IBM Open Plan budget of 600 QPU seconds per
rolling 28-day window" - from SPEC/R5; cite the R5 source with its access date.

m16. **Criterion F paraphrase.** `certification.tex:7` says the criterion "asks for an analytic finite-sample bound";
`MILESTONE.md` F says "분석적 상한" (analytic bound); "finite-sample" comes from SPEC §8 and V-eval's reading. Either quote
the wording or list it with the interpretation decisions.

m17. **Hand-typed numbers in the sources.** Only definitional ones were found: `methods.tex:14` lambda1 = 2 e1,
lambda2 = (4/3) e2 (matches `REPORT_M4_재설계.md` §0.3 and dmsim; not macro-sourced); `certification.tex:41` 1/2 in the
visibility model. Spelled-out counts verified against evidence: seven criteria, seven decisions, five H-decisions, three
nulls (M4R), four nulls (M4H), four budget variants, three simulation paths, two code paths, three-measurement test, two
pre-registration rounds, one amendment, nine package milestones, "about a third" (1,046/3,370 = 0.31). Figure-embedded
definitional numbers: "4 qubits", "5-qubit block", "11-point group" (fig1, figlib caveat).

m18. **M4H integration robustness.** `scripts/make_numbers.py:190` treats a missing `status` field as final, and
`M4H_FINAL` (line 159) accepts any string containing "REACHED"/"도달" (e.g. an interim "H1-H3 reached"). The leak
scanners (`scripts/check_tex.py:28`, `scripts/check_outputs.py:27`) match only the M4R token families, not the 6-character
ID format used by the M4H delivery. `evlib.FORBIDDEN_FIELDS` (`evlib.py:31`) omits linkage fields present in the evidence
(`min_file`/`min_key` in e6_D, `kat_keys` dict in e3_C, `noiseless_keys`/`cz_per_file` in e2_B, `delivered_match_per_key`
in e1_A); current scripts do not read them, but the README claim that evlib "refuses known linkage fields" is too strong.

m19. **Absolute path with the local account name.** `scripts/build_all.sh:11` hard-codes the interpreter path including
the local user directory; use a repository-relative default.

m20. **Data availability.** `backmatter.tex:16-27`: the M4H list omits `w11_campaign_v4/`; relative paths mix base
directories (`SPEC_v4.md` etc. after an `r6_m4_redesign/` prefix).

m21. **Abstract Aer caveat.** `abstract.tex:21-22` reports "agreement with an independent Aer re-simulation" without "same
noise-model definition" (stated in `methods.tex:75-77`).

m22. **Model-based judgement phrased as a device statement.** `hardware.tex:7-8` "the design most likely to survive a real
device is H-direct"; add "under the assumed model". Similarly `conclusion.tex:4-5` "far too large for a Heron r2-class
device" (simulation-based).

m23. **L-conj relabelling share.** `design.tex:68-69` "about 71% of it in the two uncontrolled relabellings": computed as
mean (sigma + tau)/raw_total over pre-optimisation counts (`w1b_conj/results.json lconj > T5 > per_stage_native > parts`),
not as a share of the final 103-119 CZ. REPORT says about 70%.

m24. **"Rigorous".** `results.tex:95` "rule S is both rigorous and ... cheaper": the bound is rigorous only for classes
(i)/(ii) and its proof has no human review; add the qualifier here (it is present elsewhere).

---

## 4. Claims stronger than the evidence, and missing caveats (index)

| Topic | Sentence (file:line) | Finding |
|:--|:--|:--|
| Hardware | none claims hardware execution; `backmatter.tex:8-9` "Nothing was submitted" | OK |
| Hardware (judgement) | `hardware.tex:7-8`, `conclusion.tex:4-5` | m22 |
| Independence | `introduction.tex:36-37`; `results.tex:289` | M8 |
| Independence | `main.tex:71-72`, `abstract.tex:23-24`, `results.tex:280-282`, `limitations.tex:77-82` | OK (accurate) |
| Proof status | `abstract.tex:14-17,25`, `certification.tex:151-153`, `backmatter.tex:5-7`, `limitations.tex:80-82` | OK; `results.tex:95` m24 |
| Blinding | `main.tex:56`; Fig. 1b | M6 |
| Blinding | `limitations.tex:48-61`, `hardware.tex:10-11` | OK (accurate) |
| Registration | Fig. 3/5 captions, Table 3, `hardware.tex:47-55`, `limitations.tex:16` | M2 |
| Compiler / criterion A | `abstract.tex:9-13`, `conclusion.tex:4-7`, `introduction.tex:48-52` | M1 |
| Budget | `abstract.tex:20-21`, `results.tex:229-243`, `limitations.tex:39-42` | M3, m4, m5 |
| Savings attribution | `introduction.tex:48-52`, `design.tex:81-83` | M4 |
| Aer agreement | `results.tex:294-295`; `abstract.tex:21-22` | M5, m21 |
| Theorem scope | `abstract.tex:15-17`, Theorem 1, Remark 1, Fig. 1/4 captions | OK (classes (i)/(ii) stated) |
| Interpretation decisions | `results.tex:77-89`, Appendix C | OK (match `MILESTONE.md` normative table); m16 |
| M4H placeholders | Table 6, abstract, conclusion | OK (`numbers_manifest.json` m4h.used = false; v_eval3 absent) |
| Missing caveats | R5 per-shot record (M3); H-direct KAT 4,096-shot plan (m6); budgeted-variant settings (m1); fixed-N trial counts (m6) | see items |

---

## 5. Numbers (task item 1)

Method: an independent resolver (scratchpad script, not in the paper directory) parsed every `source` string of
`numbers_manifest.json` and re-read the value from the evidence file.

| Class | Count | Result |
|:--|--:|:--|
| JSON key-path macros | 264 | 0 mismatches against the evidence; rounding of the printed TeX consistent with the raw value in every case |
| Regex macros (SPEC, MILESTONE, MILESTONE_H, SPEC_v4) | 34 | all reproduce; `critGtol` regex has 2 matches, both 0.05 |
| Noise settings parsed from `w4_eval/w4lib.py` | 44 | re-read from lines 57-64: all match (also match REPORT §0.3) |
| Derived / parsed macros | 93 | checked by hand: `critElimitS` 600x80% = 480; `czPackageStage*` 259/336 (r1 `cz_per_stage`); `czReductionFactor` 2,412/522 = 4.62 -> 4.6; `etaPackageMax`, `numROneSettings` (see m1); block-synthesis ranges (w1a, w1b; see m23); `rBlocksVerified` 394; `vevalTwoViol*` 4 types x 10 = 40 detected 40; N_T shares 10/85/5 %; stop reasons 7,970/1,943/87 of 10,000 at x1.5 and 20 + 2 at K-layered; `nullTrialsWSixA` 3e5 + 6e6 + 6e6 = 1.23e7; `vevalNullTrialsTotal` 8e5; `validityFixedMaxAlphaPtOne` 0.0166 (N = 5); `gNegFactorHdirect` 2.5, `frozenPosMaxFactorHdirect` 6; amendment p01/p10/N parsed from the key name, powers 0.0/0.999; `maxExecPreBSum` 8+15+30+58+45 = 156; `capSum*` 487/710; `durLdirectPess*`, `durCal*` from the s2_budget strings; `canaryPerms` 40,320 - 1; `katKeyA/B` sorted pair; `alphaWide` (m10); `nDeval` (M7); combinatorial constants (4 bits, 16 labels, 5 unused, 32 basis states, 24 placements, 256 cells, 8 stages, 9 pair tests, 12 files) |
| M4H placeholders | 10 | all `[pending M4H]`; no partial M4H output read |

Evidence freshness: the 37 files listed in `numbers_manifest.json evidence` hash to the recorded sha256 (0 stale);
`scripts/check_outputs.py` and `scripts/check_tex.py` both pass on the current sources.

Semantic checks of index-based keys: protocol rows, fixed rows and H-direct rows are selected by scenario name and N in
`make_numbers.py`, so the numeric indices in the source strings are correct by construction (verified for K-median,
K-layered, x1.5, x2). `s5b_margins` row indices match the `f` field (1, 1.5, 2, 2.5, 3, 4, 6).

---

## 6. Figures (task item 2)

All seven scripts read only evidence files (r1 `out_s5_resources.json`; w4 `results.json`, `out/s5_breakeven.json`;
`SPEC.md`/`MILESTONE*.md` by regex; w6_ldirect `results.json`; w6_rigorous `results.json`, `out/s5_power.json`,
`out/s5b_margins.json`, `out/s6_nulls_N*.json`; w7 `out/s3_oc.json`, `out/s5_hdirect.json`, `out/s2_budget.json`; v_eval2
`out/e6_D.json`, `out/e8_F.json`, `out/e9_G.json`). Hand-typed literals are layout coordinates or definitional labels.
No per-key data is shown in file-ID order (fig. 3 thin lines are in key order, unlabelled; fig. 6 per-file markers are
sorted by value, unlabelled).

| Figure | Points checked against evidence | Result | Encoding issues |
|:--|:--|:--|:--|
| 1 | 4+4 stages (`s5_breakeven design`), KAT keys 2 and 3 (sorted), 16.12 nats = ln 1e7, bound 9e-7, split t mod 8 < 2 | match | "random file IDs hide keys" (M6); STOP box (m12) |
| 2 | crossings 423/737 (K-median), 916/1,479 (K-good); CZ ranges 896-914, 447-486, 509-530, 323-337; 4.6x | match | infinity markers (m12) |
| 3 | N90 diamonds 1,046/3,370 (K-median), 2,139/10,554 (K-layered); N_T shares 10/85/5 %; V-eval2 stars 0.9979 (5,120), 1.0 (6,144/8,192/10,240) | match | interpolation not in LaTeX caption (m12); "registered" (M2) |
| 4 | raw L-direct x1 0.0394, x4 -0.00033 (5 keys), H-direct x6 5.9e-5; g negative-key counts 8,8,8,8,9 (L) and 6,8,8,8 (H) | match | symlog zero crossing (m12) |
| 5 | v3 K-layered 0.998 (0.9978); fixed 16,384 K-layered 0.998 (0.9975); fixed 40,960 x1.5 0.990; worst path 188.6/473.3 s; H-direct 49.0/198.3 s; thresholds 0.821/0.751 ms | match | table-count scope (m12); "registered" (M2) |
| 6 | direct steep max 0.041 (N = 3,072), paired 0.0249 (2,048), campaign N 1e-4 / 0; min-P labels 0.18/0.80/1.00/1.00 and 0.997/1.000 | match | Delta-eta point below both annotated maxima (M5); steep-region definition (m7) |
| 7 | V-eval2 trials 2e5/2e5/4e5; W6a 1.23e7; threshold 16.118; other-key max log E_I about 757 (K-layered, N = 40,960) | match | undisclosed symlog axis (m12) |

Each PNG carries the simulation-only footer.

---

## 7. Citations (task item 3)

- 48 cited keys = 48 entries in references.bib; every key exists in `r7_literature/refs.json` with `doi_verified: true`;
  DOI and year are identical to refs.json. No unverified or unknown citation. See m14 for content-depth caveats.

---

## 8. Leak check (task item 4): PASS

- Searched every file under `paper/` (excluding `__pycache__`) for delivered M4R file-ID tokens: the only hits are the
  token patterns inside `scripts/check_outputs.py` (docstring and regex), which carry no mapping.
- No M4H-format file IDs appear anywhere under `paper/`.
- `numbers_manifest.json` and `figures/manifest.json` record key paths only (e.g. `delivery/kat_keys/*`), never per-file
  values; KAT keys appear only as a sorted pair; `p_by_key` (file-ID order) and per-file durations are not read.
- No e-mail addresses. One absolute path containing the local account name (m19).

---

## 9. What this audit did not do

- No PDF build: in a scratchpad copy, `tectonic --only-cached main.tex` stops with `failed to open input file
  "tectonic-format-latex.tex"`, and no other TeX engine is installed. LaTeX compile errors are therefore untested
  (static review found no obvious ones). Nothing was downloaded.
- No simulations were re-run; the theorem was read against `w6_rigorous/THEOREM.md` and the V-proof results, not
  re-proved; bibliographic data were not re-checked online (no network use).
- M4H outputs (w8-w11, v_proof2, v_eval3) were not read as results; v_eval3 does not exist yet.
