# Changelog

## v1.0 (2026-12-09) -- live ibm_kingston certification and Lean 4 formalization
- New Section `hardware:live` (Table `tab:hwlive`, Figure 13 `fig13_hardware`): v4.4.1 Attempt 1 (clean
  Gate A stop, SIGMA closed, 31 s), Amendment 2 (v4.4.2) registration, and the certification run
  (10/10 certified correct, p = 1/3,628,800, 76 s); five mandatory disclosures.
- `scripts/make_numbers.py`: block `build_live_hardware_v10` (macros `vfe*`, `vff*`, `hwa*`, `hwb*`,
  `hwCum*`) read from the sanitized public return files `w20_...` / `w22_...` and the frozen registrations
  `w19_...` / `w21_...`; decode tables are read only through `Node.raw()` (no file ID is read or written).
- Theory: new numbered statements `thm:kfg`, `lem:blocking`, `thm:randomisation`, `cor:randreading`,
  `thm:generalr` (Section `cert:formal`) and the formalization note (`cert:lean`).
- Abstract, introduction, results, limitations, conclusion, backmatter, status box: hardware results and
  limits; all "nothing was run on hardware" statements restricted to the simulation sections.
- `formal_paper/`: Lean 4 package in the layout of google-deepmind/formal-papers (see its README).
- `evlib.py` manifest caveat distinguishes simulation figures from the live hardware figure.


Versions up to v0.6: all results are simulation-only under an assumed noise model; nothing was run on hardware. Version 1.0 adds the live hardware runs (above).

## v0.6 - 2026-12-08 (frozen campaign v4.4, R10 physics closure, A2 Aoki reconciliation, V-eval9 AUDIT SOUND 0B/0M/3m/8N)

Evidence integrated: frozen campaign v4.4 (`w18_campaign_v4_4/campaign_v4_4.json`, sha256 `333e16d5...bc083a80`, 84 pins, 45-file `USER_PACKAGE`, `THEOREM_v4_4.md` sha256 `a19aee5b...f12d861f`, `rehearsal_summary.json` 41/41 branches and 39/39 `package_all`), R10 physics closure (`r10_physics_closure/REPORT_R10.md`, `joint_mc/results.json`, `qutrit_leakage/results.json`, `spec_plus/results.json`), Defect A2 reconciliation (`r8_followup/reconcile_f1b_geoalpine/{RECONCILIATION.md,results.json}`), and consolidated cross-model review **V-eval9** (`verification/v_eval9/{VERIFICATION.md,results.json}`, `track_ac/{REPORT_THEORY_3LENS.md,REPORT_PKG_STAT.md}`, `track_ab/{REPORT_A2_B5.md,REPORT_B3_B4.md}`: **AUDIT SOUND (in-model, simulation-only; 0 Blocker / 0 Major)**, 3 minors / 8 nits retained). Provenance: cross-model AI (`Claude Sonnet`, `Codex`, `Gemini`, zero same-model self-verification; no Fable 5.2 Max re-review on v4.3--v4.4; zero IBM Quantum shots; no human review).

- **v0.6 evidence-bound macros (`make_numbers.py`).** Synchronized `vfd*` (v4.4 & V-eval9), `aokirec*` (A2 20,000-replicate Aoki reconciliation), `rten*` (R10 B3 4-axis MC, B4 qutrit leakage, B5 `SPEC+`), and `\thqNotCovered` (`24` Section-F items in `THEOREM_v4_4.md`).
- **Figures (`fig8_reeval`, `fig11_budget`, `fig12_v43_robustness`, `figures/README.md`).** Updated `fig8_reeval.py` to keep the archived 200-rep independent-stream Aoki comparison (`25.5%` vs `36.5%`, `z=2.40`, `p=0.0166`) alongside the 20,000-rep matched-dataset A2 reconciliation (`30.675%` vs `30.690%`, `98.805%` paired agreement, McNemar `p=0.8461`) and record `reconcile_f1b_geoalpine/results.json`. Regenerated `fig9_kfgap`--`fig12_v43_robustness` (with `fig11_budget` showing frozen v4.4 caps `<= 480 s` under uniform shots, and `fig12_v43_robustness` polished so R10 4-axis MC, qutrit `|2>` leakage raw/gated `KF0` behavior, and localized `e01 >= 0.45` `0/10,000` & `0/360,000` closure match cleanly).
- **Manuscript synchronization.** Updated `main.tex` (Draft v0.6 & status box), `abstract.tex` (v4.4 8/8 defects, R10, A2, V-eval9, fair TEYGU framing), `introduction.tex`, `certification.tex` (resolved all 5 theoretical contradictions: F0 KAT non-independence, fixed-N permutation vs acquisition-order anytime stopping, deterministic `d-hat` and `D_0` `tie_rel_tol=1e-9`, exact `(H_sigma)` caveat on Theorem 7, and 24 not-covered items; added `sec:cert:vfourfour` for Rule S v4, exchangeable DM KF-G, Blocking Lemma A3.1, deadzone-free guards, C8 weakest-key honesty), `results.tex` (A2 reconciliation & fair TEYGU framing), `hardware.tex` (added `sec:hardware:vfourfour` and Table `tab:vfourfour`, updated `fig:budget` and `fig:vfourthree` captions), `limitations.tex`, `conclusion.tex`, `appendix.tex` (updated `fig8`/`fig9` captions, added H5 4th-null Class (i)/(ii) departure disclosure in `tab:m4hnum`, synced `app:repro`), `backmatter.tex`, and `paper/README.md`.
- **Checks run.** `PYTHONDONTWRITEBYTECODE=1 paper/scripts/build_all.sh` passes cleanly (all macros, `make_bib.py`, all 12 figures, `check_outputs.py`, `check_tex.py`) with zero `__pycache__`/`.pyc`.

## v0.5.1 - 2026-12-08 (campaign v4.3.1 V-eval7 -> frozen campaign v4.3.2 Decision H-D8b V-eval8 REACHED in-model conditionally, package_ready: true, REHEARSE PASS 41/41, AUDIT SOUND 0B/0M/3N)

Evidence integrated: campaign v4.3.1 (`w16_campaign_v4_3_1/campaign_v4_3_1.json`, sha256 `17bec9b8...93fe4c8`, 77 pins, 37-file `USER_PACKAGE`, `THEOREM_v4_3_1.md` `29dc689a...`) and its 3-track verification V-eval7 (`verification/v_eval7/results.json`, `v_eval7_parts/{H134567,REHEARSE_H2H8,AUDIT}/results.json`: REACHED in-model conditionally, `H4-F1` 86/86 closed, `prejob_v431.py` 10,000-draw parity 0 diffs, REHEARSE PASS 40/40 branches, AUDIT SOUND WITH ISSUES catching 2 Majors `V7-L2-M1` and `V7-L3-M1` + 7 Nits); Decision H-D8b and final frozen campaign v4.3.2 (`w17_campaign_v4_3_2/campaign_v4_3_2.json`, sha256 `cfc2a6b2...13fda95`, 78 pins, 37-file `USER_PACKAGE` tree digest `a40e48ce...`, `THEOREM_v4_3_2.md` `7285321b...`) and its independent verification V-eval8 (`verification/v_eval8/results.json`, `out/j_checks.json`, `v_eval8_parts/{REHEARSE_H1H8,AUDIT}/results.json`: REACHED in-model conditionally, `package_ready: true`, REHEARSE PASS 41/41 branches `B01-B44` / 39/39 `package_all` / 0B/0M/0N/0 guesses, AUDIT **SOUND** 0B/0M/3N closing 10/10 V-eval7 findings, 45/45 tamper refused, 30/30 + 19/19 path/hardlink refused, 500,774,436 C++17 SHA-256 sigma-enum hashes with 0 real hits and 82/82 controls recovered). Provenance: Claude Opus 5.5 through v4.2 / v0.4; Antigravity (Gemini 4) after the 2026-12-08 usage-limit handoff for v4.3 through v4.3.2 and v0.5--v0.5.1 (no Fable 5.2 Max re-review on v4.3--v4.3.2; no human review).

- **v0.5.1 evidence-bound macros (`make_numbers.py`, `build_all.sh`).** Added two macro groups (`vfa...`, 41 macros for v4.3.1 / V-eval7, and gated `vfb...`, 60 macros for frozen v4.3.2 / V-eval8; 1,551 macros total) with `V432_MODE=require` default in `build_all.sh` asserting both `REACHED (in-model, conditionally)` and `AUDIT SOUND`. `_v432_collect()` cross-checks `v_eval8/results.json`, `out/j_checks.json`, `campaign_v4_3_2.json` on disk, `.sha256`, revisions, `f3_freeze.json`, `THEOREM_v4_3_2.md`, `USER_PACKAGE` tree digest, both `v_eval8_parts`, and `MILESTONE_H.md` (status banner + V-eval8 record), plus synonym checks against v4.3 budget caps, runtime pin, and V-eval7 finding totals.
- **Text updates.** Updated `main.tex` (Draft v0.5.1 & status box), `abstract.tex`, `introduction.tex`, `certification.tex` (`THEOREM_v4_3_1.md` and `THEOREM_v4_3_2.md` Lens-1 SOUND status, strengthened `(INT)` enforcement), `hardware.tex` (Decisions H-D8a/H-D8b, new subsection `sec:hardware:vfourthreeb` and Table `tab:vfourthreeb` tracing the v4.3 -> v4.3.1 -> v4.3.2 chain), `limitations.tex` (closed `prejob_v431.py` L82 bug and V-eval6/V-eval7 items; residual V-eval8 nits `V8-L1-N1`, `V8-L2-N1`, `V8-L2-N2`), `conclusion.tex`, `backmatter.tex`, and `paper/README.md`.
- **Checks run.** `build_all.sh` (M4H, v4.1, v4.3, and v4.3.2 require modes: 1,551 evidence macros, bibliography check, all 12 figures regenerated against updated `MILESTONE_H.md`, `check_outputs.py`, `check_tex.py`) passes cleanly with zero `__pycache__`/`.pyc`. Offline PDF build (`tectonic --only-cached main.tex`) remains unavailable due to missing cached LaTeX format (nothing downloaded).

## v0.5 - 2026-12-08 (campaign v4.2 V-eval5 NOT REACHED; frozen campaign v4.3 V-eval6 REACHED in-model conditionally, package_ready: true; THEOREM_v4_3; v_h7plus_check CONFIRMED; R9 out-of-model robustness)

Evidence integrated: campaign v4.2 V-eval5 (`verification/v_eval5/results.json`, `v_eval5_parts/H3H5/results.json`: NOT REACHED), Decision H-D8 and frozen campaign v4.3 (`w15_campaign_v4_3/campaign_v4_3.json`, sha256 `668b8444...935fb48`, `freeze/out/f3_freeze.json`, `theory/THEOREM_v4_3.md` sha256 `3763be90...`), 6-part independent V-eval6 (`verification/v_eval6/results.json` and `v_eval6_parts/{H1H2,H3H5,H4H6,H8,REHEARSE,AUDIT}/results.json`: REACHED in-model conditionally, `package_ready: true`), high-resolution `verification/v_h7plus_check/results.json` (CONFIRMED; producer Finding F3 NOT CONFIRMED), and parallel R9 robustness synthesis (`research/r9_robustness/results.json`, `REPORT_R9.md`). Provenance: Claude Opus 5.5 through v4.2 / v0.4; Antigravity (Gemini 4) after the 2026-12-08 usage-limit handoff for frozen v4.3, V-eval6, R9 synthesis, and v0.5 (no Fable 5.2 Max re-review on v4.3; no human review).

- **v0.5 evidence-bound macros (`make_numbers.py`, `build_all.sh`).** Added four macro groups (`vft...` for v4.2 V-eval5, gated `vfr...` for frozen v4.3 V-eval6, `vhp...` for `v_h7plus_check`, and `rnr...` for checker-verified R9 results) with `V43_MODE=require` default in `build_all.sh` and `PYTHONDONTWRITEBYTECODE=1`. `_v43_collect()` cross-checks `v_eval6/results.json`, `campaign_v4_3.json` on disk, `.sha256`, revisions, `f3_freeze.json`, `THEOREM_v4_3.md`, all 6 `v_eval6_parts`, and `MILESTONE_H.md`, plus synonym checks against `boundPerKey`, `thqCampaign`, and budget cap sums. Removed `\VFourTwoPending` placeholders where resolved.
- **New figure (`fig12_v43_robustness.{png,pdf}`).** Added two-panel `figures4papers`-style figure comparing (a) full-procedure H3 `P(all 10 certified, 0 false)` for v4.2 (V-eval5) vs frozen v4.3 (V-eval6) showing the F8 calibration lifting `K-median x1.5` from `0.3591` to `0.9999` with `0` false certifications, and (b) checker-verified R9 out-of-model campaign success (heterogeneity H9s/H8 with device-clustered CIs, crosstalk plausible/pessimistic, coherent CP+ `p50` cliff) plus localized 1-PUB Job B readout-discriminator failure (`e01 >= 0.45`) false-certification rates before (`v4.1`) vs after (`v4.2/v4.3`) duplicate-key blocking. Registered in `figures/README.md` and cited in `hardware.tex`.
- **Text updates.** Updated `main.tex` (Draft v0.5 & status box), `abstract.tex`, `introduction.tex`, `certification.tex` (`THEOREM_v4_3.md`, `verified_with_corrections` status on `THEOREM_v4_2.md`, `p = NOT COMPUTED` fallback), `results.tex` (R9 hardware-standard frontier `r=13`/`r=11` and L-direct backup ruled out), `hardware.tex` (Decision H-D8, new subsections `sec:hardware:vfourtwo`, `sec:hardware:vfourthree` with Table `tab:vfourthree`, and `sec:hardware:rnine` with Figure `fig:vfourthree`), `limitations.tex`, `conclusion.tex`, `backmatter.tex`, `appendix.tex`, and `paper/README.md`.
- **Checks run.** `build_all.sh` (M4H, v4.1, and v4.3 require modes: 1,450 evidence macros, bibliography check, all 12 figures, `check_outputs.py`, `check_tex.py`) passes cleanly with zero `__pycache__`/`.pyc`. Offline PDF build (`tectonic --only-cached main.tex`) remains unavailable due to missing cached LaTeX format (nothing downloaded).

## v0.4 - 2026-12-07 (campaign v4.1: criteria met in-model, conditionally; Fable 5.2 Max evaluation; theory of v4.1/v4.2 under verification)

Evidence integrated: campaign v4.1 (`w13_campaign_v4_1/`: registration `campaign_v4_1.json`, sha256
`ef50bd3b...4a56487`, `protocol/results.json`, `freeze/results.json`), its verification V-eval4
(`verification/v_eval4/results.json`, judge; `verification/v_eval4_parts/H1..H6,H8/results.json`,
criterion verifiers; H7 carried over from rev 1), the updated `MILESTONE_H.md` (status banner
"조건부로 충족", rev-1 record marked "v4.1로 대체됨", V-eval4 record, decision H-D7), the Fable 5.2 Max
final evaluation (`verification/fable_egm_v41/REPORT_KO.md`, `egm_v41_raw.json`), the theory document
`w14_campaign_v4_2/theory/THEOREM_v4_2.md` (statement level only) and the DRAFT v4.2 caps
(`w14_campaign_v4_2/caps/`). Campaign v4.2 results are not read (`\VFourTwoPending`).

- **v4.1 binding (`make_numbers.py`, v0.4 block, `add_v41()`).** The placeholders
  `icVFourOnePending`, `lcVFourOnePending`, `rhVFourOnePending` and `apxVFourOnePending` are removed
  and replaced by 94 gated `\vfo...` macros. They fill only if the judge is final (status `final`,
  verdict REACHED, anchored final line), every criterion judgement starts with MET (H7 carried over,
  carry-over condition true), the conditions C1..Cn are present, H-D6 is recorded as incomplete, the
  judged sha256 equals the registration file on disk, its `.sha256` file, the revision record, the
  freeze record and the start/end sha256 of every criterion verifier (each MET), `MILESTONE_H.md`
  has the V-eval4 record "기준 충족, 조건부" with that sha256 and every condition, the status banner
  and the superseded mark on the rev-1 record, and the judge's deciding strings agree with the
  verifiers' structured numbers (H1 TVD, H2 leak files, H3 counts and totals, H4 cap sum, H8
  scenarios/campaigns/rev-1 leak count, ISA audit counts). Otherwise all `\vfo...` macros print
  `[pending v4.1]` (`V41_MODE=auto`) or the build stops (`V41_MODE=require`, default of
  `build_all.sh`, which also checks the printed wording). The verdict is printed as
  **"criteria met in-model, conditionally"** with conditions C1-C7, not as the judge's "REACHED".
  Tested in isolation on the correct case and 11 planted failures (status running, verdict NOT
  REACHED, sha256 mismatch, one verifier on another registration, H3 count vs judge string, H8
  rev-1 count, a NOT MET criterion, an unknown qualifier, H-D6 complete, milestone record without
  "조건부", rev-1 record not superseded): all or none filled; require mode stops.
- **Fable 5.2 Max evaluation (`fbl...`).** Reviewer verdicts (formula: incomplete review; verdict:
  sound with issues; hardware package: **not sound**; scope: sound with issues) and
  blocker/major/nit counts read from `egm_v41_raw.json` and checked against the `REPORT_KO.md`
  table; the ~1.6x noise-model tolerance and P(success) 0.2775 at x1.75 read from the verdict
  reviewer's finding (checked against the parallel judge's cliff macros when M4H is filled).
- **Theory of v4.1/v4.2 (`thq...`).** Statement-level macros, each read by regex from
  `THEOREM_v4_2.md` and recomputed exactly: per-key 9.0e-7 and campaign 9.0e-6 bounds (Theorem
  A3.3; equal to `boundPerKey`), corrected KF law parameters and P(v = 0) = 1/(256 sin^2(pi/32)),
  TVD to the point mass, 1/10!, the pre-fixed reading p <= 1e-6 <=> no false certification and
  r >= 8, its null probability 2/10!, the smallest p with a false certification 10/10!, and the 16
  not-covered items. `\thqStatus` is read from the new file `status/theory_v4_2.json` (default
  `under_verification`; `verified` / `verified_with_corrections` need the THEOREM sha256 on disk
  and an evidence list; `failed_verification` stops the build), so the orchestrator can flip it.
  Tested on 7 status cases.
- **Text.** `main.tex` (title v0.4, status box), abstract, introduction and conclusion now headline
  campaign v4.1 with its conditions, the superseded rev-1 verdict (rev-1 rules: 85 false
  certifications in 83,590 V-eval4 H8 campaigns with common-mode key-free noise), the Fable result
  (package not sound, ~1.6x tolerance) and v4.2 as pending. `hardware.tex`: rev-1 subsection marked
  superseded; new subsections `sec:hardware:vfourone` (registration, verification, Table
  `tab:vfourone`, conditions C1-C7, what v4.1 still does not stop, Figure `fig:stressvfourone`) and
  `sec:hardware:fable` (Table `tab:fable`, decision H-D7, v4.2 placeholder, Figure `fig:budget`).
  `certification.tex`: new subsection `sec:cert:vfourtwo` (theory of v4.1/v4.2 at statement level
  with its status). `limitations.tex`, `appendix.tex`, `backmatter.tex` (v4.1/v4.2 directories,
  v4.1 sealed directory, exposure found by the H2 verifier, Fable evaluation not a human review)
  and `results.tex` updated.
- **Figures.** New `fig10_stress_v41` (stress-family false-certification shares, rev 1 vs v4.1, from
  the v4.1 protocol stress results; KF-G effect on common-mode rows, random order + KF-G on slot
  rows, target-only control unchanged) and `fig11_budget` (cap sums per allowed path, v4.1 with and
  without the pre-job, DRAFT v4.2 variant S; 480 s and 600 s lines). Caption numbers are macros
  (`sfv...`, `bgt...`); `figures/README.md` lists both.
- **Other fixes.** `MILESTONE_H.md` H-D6 was reworded after the Fable evaluation; the regex of the
  limitations block that checks the quoted worst case now accepts both wordings (the three numbers
  are still checked). New synonym checks (v4.1 caps = registered caps, bounds = `boundPerKey`,
  v4.1 pre-job sum = budget-figure sum, Fable cliff = parallel-judge cliff).
- **Checks run.** `scripts/build_all.sh` (require modes for M4H and v4.1: numbers, bibliography,
  all eleven figures, `check_outputs.py`, `check_tex.py`) passes; isolated gate tests 19/19.
  Not done: PDF build (`tectonic --only-cached main.tex` still fails: no cached LaTeX format;
  nothing downloaded); verification of the theory document (in progress elsewhere; status file
  left at `under_verification`); campaign v4.2 results; human review.

## v0.3 - 2026-12-07 (M4H reached for campaign v4 rev 1; re-evaluation of public claims)

Evidence integrated: the final M4H records (`MILESTONE_H.md` 판정 기록, `verification/v_eval3/`
single verifier and parallel judge, `verification/v_proof2/` with "F-analytic-v4: PROVED"),
follow-up F1 (`r8_followup/`: re-evaluation of public small-key claims verified by V-F1 and
V-F1b; generalised rule S; a first frontier prediction that is not independently verified) and
the key-free dependence study (`kf_gap/`) with decision H-D6. Campaign v4.1 (H-D6) is being built
and re-verified (`w13_campaign_v4_1/`, `verification/v_eval4/`); nothing of it is read, and its
results print as `[pending v4.1]`.

- **M4H binding (core, `make_numbers.py`).** The v0.2 rule (audit m18: explicit final `status`
  and a bare verdict) could not accept the final single-verifier file, which has no `status` and
  a dict `verdict`. New gate `m4h_crosscheck()`: the M4H macros fill only if the single verifier
  (anchored `overall`, decided H1-H8), the parallel judge (final `status`, same verdict and
  H1-H8, same campaign sha256) and every `### 최종 판정` record of `MILESTONE_H.md` that names
  V-eval3 agree; otherwise all M4H macros stay placeholders (auto) or the build stops (require).
  A record naming V-eval4 is ignored. Tested on 25 gate cases and on planted spec failures (all
  or none filled). The 10 v0.2 names now read the final file; new `MfourH*` macros give the
  deciding numbers of H1-H8, the H5 per-key bound of V-proof2 (used only with its PROVED verdict)
  and the parallel judge's numbers (`MfourHPar*`, `MfourHRhPar*`). Verdict for campaign v4
  rev 1: REACHED.
- **Abstract, introduction, conclusion.** Now open with the re-evaluation of public claims and
  report M4R and M4H with their limits: assumption (C_tau) not shown for hardware, the
  pre-submission audit of transpiled circuits, the fall of the success probability beyond x1.5,
  key-free noise on target circuits only (not stopped by v4 or by the KF-G gate of v4.1), v4.1
  pending, same-model verifiers, no human review. Contributions list updated (H-direct compiled by
  the table-keyed compiler; rule S for prime orders up to 31; analyst isolation H6).
- **Results (`results.tex`).** New subsections on follow-up F1: part F-A, re-evaluation of the
  Tippeconnic (two key sizes), Lelli, TEYGU and Aoki/geoAlpine claims from their public code and
  data (facts about code and data; our interpretations labelled; their code read as text, never
  executed), and part F-B, an initial frontier prediction marked as not independently verified.
- **Hardware (`hardware.tex`).** Rewritten from "pending" to results: campaign v4 as registered
  (jobs, decision rules, caps, operator procedure, pre-freeze screens), revision 0 -> 1 and why
  (chosen after simulation results were seen; disclosed), Table `tab:m4hres` with both verifiers'
  values side by side and the two conditional criteria (H5 under (C_tau); H8 only with the
  delivery audit), margins (steep-region H7 difference close to its tolerance), open items, and
  the key-free dependence findings with decision H-D6 (frame check not adopted).
- **Limitations and certification.** Key-free u-v dependence of the frozen v4 (simulation), the
  v4.1 scope with its stated gap (target-only key-free noise), the generalised rule S for other
  prime orders (proposal; not pre-registered, not applied to data), gates that can only stop, and
  the remaining open items before hardware.
- **Appendices.** Deciding numbers of M4H (Table `tab:m4hnum`), data sources of the
  re-evaluation (pinned commits; Table `tab:reevalsrc`), key-free dependence stress, extended
  reproduction notes. New figures `fig8_reeval` (re-evaluation) and `fig9_kfgap` (key-free
  dependence stress), built by `figures/scripts/fig8_reeval.py` and `fig9_kfgap.py`.
- **Consistency pass (this entry's last step).** `main.tex` (title and status box to v0.3),
  `background.tex` (H-direct table-keyed compilation done in M4H; pointer to the re-evaluation
  instead of "running"), `design.tex` (the M4H recompilation reproduces the first-iteration
  H-direct gate lists, producer-reported; the verifier matched each delivered file to one key),
  `certification.tex` (the v4 theorem covers an optional KAT-only second attempt that the
  registration does not use; it had said "its second attempt"), `backmatter.tex` (M4H, kf_gap,
  hardware package, F1 and v4.1 directories; theorems not reviewed by a human), blinding wording
  aligned ("needs a separation of roles that has not been set up"). Figure caption drafts of
  fig3/fig5 no longer call v4 "not yet registered"; `figures/README.md` lists fig8/fig9.
  New block "consistency pass" at the end of `make_numbers.py`: 54 groups of macros that
  different sections print for the same quantity must print identically, 9 groups that use
  different formats (percent vs fraction, 2.191 vs 2.19) must agree within the printed
  precision, and 14 groups involving M4H macros are checked when those are filled; tested on
  planted mismatches. `build_all.sh` now defaults to `M4H_MODE=require` and fails if the filled
  verdict is not `M4H_TEXT_VERDICT` (REACHED), because the prose states that every criterion was
  met.
- **Checks run.** `scripts/build_all.sh` (require mode: numbers, bibliography check, all nine
  figures, `check_outputs.py`, `check_tex.py`) passes; the M4H gate and spec tests pass. Not
  done: PDF build (`tectonic --only-cached` still has no cached LaTeX format; nothing
  downloaded); the user-requested further review of the M4H verdict and formulas; human review of
  the proofs; v4.1 results.

## v0.2 - 2026-12-07 (response to the v0.1 audit; prior-art reframing)

Point-by-point mapping of every audit finding to its fix: `AUDIT_v0.1_RESPONSE.md`.

- **Framing.** Title, abstract, introduction and conclusion now present a benchmarking
  method, not a demonstration: a key-free table-keyed compiler (L-direct), rule S with its
  finite-sample per-key bound for data-law classes (i)/(ii), and a campaign protocol that is
  blind by design (blinding needs an isolated analyst and is not implemented). New
  "null pass rate" lens: how often a success criterion passes on uniformly random outcomes,
  with our re-computed values for two published criteria
  (`r7_literature/prior_art/noise_baselines.json`). No priority is claimed; the
  combination statement is limited to the sources searched up to the search-date macro.
- **Related work** (`background.tex`) rewritten from `r7_literature/PRIOR_ART_CHECK.md`, with a
  comparison table (Table `tab:related`): Tippeconnic (preprint and two Qwork pages), Lelli,
  Aoki/geoAlpine, TEYGU, Qrisp (Polimeni-Seidel), Jaques-Haener, Aono et al., Gidney, Adam,
  Dallaire-Demers et al. Statements about other work report what their papers, code and data
  show; our computations and readings are labelled.
- **Audit Majors M1-M8 and Minors m1-m24** addressed in the sections listed in
  `AUDIT_v0.1_RESPONSE.md` (H-direct scoped as point-keyed and outside the verdict; campaign v4
  described as unregistered requirements; recorded per-shot cost vs. break-even; register-a
  saving split by cause; Delta-eta maximum over all comparisons; "blind by design"; two
  evidence bindings; verifier code reuse disclosed).
- **Numbers.** New macro blocks at the end of `scripts/make_numbers.py` (prefixes `ic`, `app`,
  `pdc`, `rl`, `bg`), each reading evidence files with consistency asserts, chained onto
  `build_paper()`. A final consistency block stops the build if macros that different sections
  define for the same quantity print differently. M4H and F1 values remain placeholders.
- **Bibliography.** `references.bib` is now curated (59 entries): venue strings split into
  fields; eleven sources from the PRIOR_ART_CHECK.md citation table added (repositories, web
  pages and a blog post as `@misc` with URL and access date). `scripts/make_bib.py` now
  *checks* the file instead of regenerating it (refs.json keys DOI-verified with matching
  DOI/year; other keys in the PRIOR_ART_CHECK.md table with matching DOI/URL; no stale entries);
  `--regenerate-from-refs` keeps the old behaviour and refuses if it would drop entries.
  Tested on planted failures (wrong DOI, unknown key, stale entry, wrong URL).
- **Figures.** fig1 (blinding wording, STOP branch), fig2 (infinity markers), fig3/fig5 (v4 not
  registered, scopes), fig4/fig7 (symlog disclosed), fig6 (Delta-eta maximum over all entries,
  steep region) regenerated from evidence.
- **Tooling (audit m18, m19).** M4H placeholders are filled only if `v_eval3/results.json` has
  an explicit final `status` and a bare REACHED / NOT REACHED verdict (a missing status is not
  final; tested on eight cases). The leak scanners (`check_tex.py`, `check_outputs.py`) and the
  figure text audit now also match every ID listed in the delivery directories, including the
  running M4H deliveries (`evlib.delivered_file_ids`, directory listings only).
  `evlib.FORBIDDEN_FIELDS` lists the linkage fields the audit found. `build_all.sh` finds the
  interpreter relative to the repository instead of an absolute path.
- **Checks run.** `scripts/build_all.sh` (numbers, bibliography check, all seven figures,
  `check_outputs.py`, `check_tex.py`) passes; a separate cross-section script found every
  `\ref`/`\cite` resolved, no stale bibliography entry and equal values for all synonym
  macros. Not done: PDF build (`tectonic --only-cached main.tex` fails: no cached LaTeX
  format; no other TeX engine; nothing downloaded). M4H and follow-up F1 are still running;
  their results are placeholders and no partial output was used.

## v0.1 - 2026-12-07 (first draft)

- Wrote the complete English LaTeX draft: `main.tex` and `sections/` (abstract; introduction;
  background and related work; problem setup; circuit design; certification rule S with theorem,
  proof sketch and the negative result on the default statistic; noise model and simulation
  methodology; milestone M4R results; campaign v4 and milestone M4H; limitations; conclusion;
  acknowledgments with the AI-agent statement; data and code availability; appendices A-D: noise
  settings, frozen rule-S parameters, the seven interpretation decisions, reproduction commands).
- Uses figures fig1-fig7 from the figure track with captions rewritten in macros.
- Extended `scripts/make_numbers.py` with `build_paper()`: text-only numbers (curve parameters,
  derived combinatorial constants, full noise settings parsed from `w4_eval/w4lib.py`, block
  synthesis results and lower bounds, compilation counts, verifier counts, rule-R/rule-S frozen
  parameters and checks, campaign-v3 registered constants and outcomes, budget model, M4H criteria
  thresholds). `numbers.tex` now has one macro per number with its evidence key path.
- Added `scripts/make_bib.py` (references.bib only from cited, DOI-verified refs.json entries;
  48 entries), `scripts/check_tex.py` (static LaTeX and hand-number checks, verified on planted
  failures), `scripts/build_pdf.sh` (offline-only PDF build); `scripts/build_all.sh` now also runs
  the bibliography and LaTeX checks.
- M4H results are placeholders (`\MfourHPending`), filled only from a final M4H verdict.
- Not done: PDF build (no offline TeX cache or engine; nothing downloaded). Ville's 1939 paper is
  not in the verified reference list, so Ville's inequality is cited through Shafer et al. (2011)
  and Ramdas et al. (2023).
