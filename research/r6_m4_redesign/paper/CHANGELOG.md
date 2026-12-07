# Changelog

All results are simulation-only under an assumed noise model; nothing was run on hardware.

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
