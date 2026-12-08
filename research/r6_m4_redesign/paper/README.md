# Paper: pre-registered, finitely certified benchmarking method for semiclassical Shor-ECDLP circuits on E(F_7), blind by design (draft v0.5.1)

English LaTeX draft of the R6 / M4 redesign results. **All results are simulation-only under
assumed noise models; nothing was run on quantum hardware.** The circuits are hardware benchmarks,
not cryptanalysis (building the oracle enumerates the 11-point group). Computations, analysis and
drafting were done with AI agents (Claude Opus 5.5 through v0.4; Antigravity / Gemini 4 from the
2026-12-08 handoff for v4.3, V-eval6, R9 synthesis, v4.3.1, V-eval7, frozen v4.3.2, V-eval8, and
v0.5--v0.5.1) under the author's direction; no Fable 5.2 Max re-review was run on v4.3--v4.3.2, and
the certification theorems have not been reviewed by a human expert. Author placeholder:
"Anonymous Author(s)".

Status of draft v0.5.1 (2026-12-08): campaign v4.2 was judged **NOT REACHED** by V-eval5; Decision
H-D8 closed all V-eval5 defects in campaign v4.3 (`w15_campaign_v4_3/campaign_v4_3.json`, sha256
`668b8444...935fb48`, V-eval6 REACHED in-model conditionally, `package_ready: true`, AUDIT SOUND
WITH ISSUES 0B/9M/12N); Decision H-D8a hardened v4.3.1 (`w16_campaign_v4_3_1/campaign_v4_3_1.json`,
sha256 `17bec9b8...93fe4c8`, 77 pins, 37-file `USER_PACKAGE`, closing `H4-F1` 86/86 and
`prejob_v431.py` 10k parity, while V-eval7 AUDIT caught `V7-L2-M1` and `V7-L3-M1`); and Decision
H-D8b closed all 10/10 V-eval7 findings in final frozen campaign v4.3.2
(`w17_campaign_v4_3_2/campaign_v4_3_2.json`, sha256 `cfc2a6b2...13fda95`, 78 pins, 37-file
`USER_PACKAGE` tree digest `a40e48ce...`, `THEOREM_v4_3_2.md` sha256 `7285321b...`). Independent
re-verification **V-eval8** judged frozen v4.3.2 **REACHED (in-model, conditionally)** with
`package_ready: true`, naive-operator rehearsal **PASS** (41/41 branches `B01-B44`, 39/39
`package_all`, 0B/0M/0N/0 guesses), and 3-lens adversarial audit **SOUND** (0 blockers, 0 majors,
3 non-exploitable wording/typing nits `V8-L1-N1`, `V8-L2-N1`, `V8-L2-N2`). Independent
high-resolution `v_h7plus_check` is **CONFIRMED** (producer Finding F3 not confirmed), and parallel
R9 out-of-model robustness (`research/r9_robustness/REPORT_R9.md`) quantifies coherent, crosstalk,
drift (localized Job B readout-discriminator failure residual 0.20-0.80% after duplicate-key
blocking), heterogeneity, L-direct backup infeasibility, the hardware-standard frontier, and
model-based Heron r2 success bands. Hardware submission remains user-only. See `CHANGELOG.md`.

## Layout

| path | content |
|:--|:--|
| `main.tex` | preamble, notation macros, status box, section inputs |
| `sections/*.tex` | abstract, 1 introduction ... 10 conclusion, back matter, appendices A-D |
| `numbers.tex` | **generated** `\newcommand` macros, one per number, each with its evidence file and key path |
| `numbers_manifest.json` | **generated** macro -> value, source, evidence sha256 |
| `references.bib` | **curated** since v0.2: refs.json entries (DOI-verified) with venue strings split into fields, plus the self-published sources of the `r7_literature/PRIOR_ART_CHECK.md` citation table; checked by `make_bib.py` |
| `figures/` | fig1-fig12 (PDF + PNG), `manifest.json` (figure -> script -> evidence sha256 -> caption draft), `scripts/` |
| `figlib.py`, `evlib.py` | figure style helpers (after figures4papers, CC BY-NC 4.0) and evidence recorder |
| `scripts/make_numbers.py` | writes `numbers.tex` from evidence files (`build()` figure numbers, `build_paper()` text numbers chained through per-section blocks at the end of the file, `add_m4h()` gated M4H numbers) and stops the build if macros of different sections for the same quantity disagree |
| `scripts/make_bib.py` | checks `references.bib` (default; never rewrites it): refs.json keys DOI-verified with matching DOI/year, other keys in the PRIOR_ART_CHECK.md citation table with matching DOI/URL, no stale entries. `--regenerate-from-refs` rewrites it from refs.json and refuses if that would drop entries |
| `scripts/check_outputs.py` | figures exist, evidence hashes unchanged, leak scan, no Type 3 fonts, macro syntax |
| `scripts/check_tex.py` | static LaTeX checks (see below) |
| `scripts/build_all.sh` | runs all of the above (defaults `M4H_MODE=require`, `V41_MODE=require`, `V43_MODE=require`, and since v0.5.1 `V432_MODE=require`; filled verdicts must match `M4H_TEXT_VERDICT`, `V41_TEXT_VERDICT`, `V43_TEXT_VERDICT`, `V432_TEXT_VERDICT`, and `AUDIT SOUND`) |
| `status/theory_v4_2.json` | verification status of `w14_campaign_v4_2/theory/THEOREM_v4_2.md`, printed by `\thqStatus` (see "Updating" item 4) |
| `scripts/build_pdf.sh` | compiles the PDF only if an offline engine/cache exists; never downloads |

## Build

```
research/r6_m4_redesign/paper/scripts/build_all.sh     # numbers, figures, bibliography check, all checks
research/r6_m4_redesign/paper/scripts/build_pdf.sh     # PDF, only if possible offline
```

Python is the project virtual environment (`.venv/bin/python -I` at the repository root, found
relative to `build_all.sh`; override with `PY=...`), matplotlib backend Agg. Status of the PDF
build (re-tried for v0.2, v0.3, v0.4, v0.5, and v0.5.1 on 2026-12-08 with tectonic): `tectonic --only-cached main.tex`
fails because the local tectonic cache has no LaTeX format (`tectonic-format-latex.tex`), and no
other TeX engine (pdflatex, xelatex, lualatex) is installed, so no PDF was produced. Nothing was downloaded. The sources use only
standard packages (amsmath, amssymb, amsthm, graphicx, booktabs, xcolor, geometry, natbib with
plainnat, url, hyperref), are ASCII-only, and pass `scripts/check_tex.py`. On a machine with TeX:
`tectonic main.tex`, or `pdflatex main && bibtex main && pdflatex main && pdflatex main`.

## Rules for every number

1. No number is typed by hand in `main.tex` or `sections/*.tex`. Each comes from a macro in
   `numbers.tex`, which `scripts/make_numbers.py` reads from an evidence file by an explicit key
   path or regex (recorded as a comment above the macro and in `numbers_manifest.json` with the
   file's sha256), or derives by a stated formula.
2. To add a number: add one line to the block of your section at the end of
   `scripts/make_numbers.py` (use `nb.num`, `nb.regex` or `nb.derived`; M4H numbers are
   registered with `m4h_spec`), re-run `build_all.sh`, then use the macro. Never paste a value.
   If another section already prints the same quantity, reuse its macro or add the pair to
   `SYNONYM_MACROS_V03` / `NUMERIC_AGREE_V03` (block "consistency pass", end of the file), which
   stop the build when the two print different numbers.
3. `scripts/check_tex.py` rejects hand-typed numbers in running text. Allowed digits: identifiers
   (M4R, v3, H1, Heron r2), structural mathematics (0, 1, 2 inside math, sub/superscripts), paths,
   labels and verbatim blocks, and the short explicit `ALLOWED_PATTERNS` list (each with a
   reason). Spelled-out small counts that enumerate visible items ("seven criteria A-G") are
   used sparingly.
4. Captions in `figures/manifest.json` are drafts written by the figure track; the LaTeX captions
   restate them with macros.

## Privacy and blinding

- No file-ID -> key mapping and no per-key data in file-ID order may appear in any file here.
  `evlib.Node` refuses a list of linkage field names (`evlib.FORBIDDEN_FIELDS`; the list is not
  exhaustive: e3_C's `kat_keys` dict shares its name with a harmless list elsewhere and is kept
  out by review only); the scripts never iterate objects keyed by file IDs (aggregates use
  whole-object reads or key-ordered data only). `check_outputs.py`, `check_tex.py` and the figure
  text audit (`figlib.FILE_ID_RE`) scan for the static M4R ID families and for every ID listed in
  the delivery directories, including the running M4H deliveries (`evlib.delivered_file_ids`, which
  reads directory listings only).
- No personal data. The data-availability section uses repository-relative paths.

## Updating the paper as the research progresses

1. **When evidence changes** (a track re-runs): run `build_all.sh`. `check_outputs.py` fails if a
   figure's evidence hash changed without a rebuild; `numbers.tex` is regenerated, so the text
   updates automatically. Re-read the sentences around changed macros (`git diff numbers.tex`
   shows which values moved) because wording such as "positive up to x3" may need to change.
2. **Milestone M4H (reached for campaign v4 rev 1; v0.3).** The `\MfourH...` macros are filled
   only if three records agree (`m4h_crosscheck()` in `make_numbers.py`): the single verifier
   `../verification/v_eval3/results.json` (its `verdict` is a dict: an anchored `overall` such as
   "MILESTONE M4H REACHED" and decided H1-H8; the file has no `status`, so its finality comes only
   from the other two records; a present but non-final `status` refuses), the parallel judge
   `results_parallel.json` (explicit final `status`, same verdict and H1-H8, same campaign
   sha256) and every `### 최종 판정` record of `../MILESTONE_H.md` that names V-eval3 (도달 /
   미도달, the quoted `overall` string and the campaign sha256). If any check or any single M4H
   macro fails, every M4H macro stays `[pending M4H]` in auto mode and the build stops in require
   mode (the v0.3 default); this replaces the v0.2 rule of audit item m18, under which a missing
   `status` was never final. `build_all.sh` also fails if the filled verdict differs from
   `M4H_TEXT_VERDICT` (REACHED), because the prose states that every criterion was met.
3. **Campaign v4.1 (v0.4: criteria met in-model, conditionally).** The `\vfo...` macros are filled
   only if `add_v41()` in `make_numbers.py` passes: `../verification/v_eval4/results.json` is final
   with verdict REACHED, eight MET judgements (H7 carried over) and conditions C1..Cn; its
   registration sha256 equals `campaign_v4_1.json` on disk, `campaign_v4_1.sha256`, the revision
   record, the freeze record and the start/end sha256 of every criterion verifier
   (`../verification/v_eval4_parts/H*/results.json`, each MET); `../MILESTONE_H.md` has the record
   "### V-eval4 판정 — 기준 충족, 조건부" with that sha256 and every condition, the status banner,
   and the rev-1 record marked "v4.1로 대체됨"; and the judge's deciding strings agree with the
   criterion verifiers' numbers. Otherwise every `\vfo...` macro prints `[pending v4.1]`
   (`V41_MODE=auto`) or the build stops (`require`, default). The printed verdict is
   "criteria met in-model, conditionally", not the judge's word REACHED. Tested on 11 planted
   failures (isolated, by patching reads; all or none filled). When v4.2 has a final verified
   verdict, bind it the same way and replace `\VFourTwoPending`.
4. **Theory document of v4.1/v4.2.** `\thq...` macros state its results (regex on
   `THEOREM_v4_2.md` plus exact recomputation). `\thqStatus` is read from
   `status/theory_v4_2.json`; allowed `status` values: `under_verification` (default),
   `verified`, `verified_with_corrections` (both need `document_sha256` equal to the file on disk and
   a non-empty `evidence` list of verification records relative to `research/`), and
   `failed_verification` (stops the build until the theory paragraphs in `certification.tex` and
   `hardware.tex` are rewritten). Tested on 7 status cases.
5. **New literature**: add the entry to `references.bib` by hand, and first either add it to
   `r7_literature/refs.json` with `doi_verified: true` (verified against Crossref/DataCite) or, for
   a self-published source, to the citation table of `r7_literature/PRIOR_ART_CHECK.md` (section 6)
   with the URL or DOI that was checked; `make_bib.py` refuses anything else.
6. **Open items in the text** are marked `\todo{...}` (red); remove them before submission.

## Checks performed by `check_tex.py`

ASCII-only sources; balanced and properly nested environments and braces; every `\ref` resolves
and no label is duplicated; every `\cite` key is in `references.bib`; every control sequence is
defined (numbers.tex, main.tex) or standard; every `\input` and figure file exists; no file-ID
tokens; no math-only command, `^` or `_` in text mode; no hand-typed numbers. The checker was
verified on planted failures (hand number, undefined macro, unclosed environment, bad reference,
unknown citation, unbalanced brace, missing figure, file-ID token, non-ASCII byte, number in math,
text-mode math command, unescaped underscore) and passes on the clean sources.
