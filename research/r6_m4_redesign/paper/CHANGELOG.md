# Changelog

All results are simulation-only under an assumed noise model; nothing was run on hardware.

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
