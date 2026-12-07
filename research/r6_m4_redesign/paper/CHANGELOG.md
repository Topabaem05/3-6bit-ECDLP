# Changelog

All results are simulation-only under an assumed noise model; nothing was run on hardware.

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
