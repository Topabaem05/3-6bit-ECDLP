# Paper: pre-registered, finitely certified benchmarking method for semiclassical Shor-ECDLP circuits on E(F_7), blind by design (draft v0.2)

English LaTeX draft of the R6 / M4 redesign results. **All results are simulation-only under an
assumed noise model; nothing was run on quantum hardware.** The circuits are hardware benchmarks,
not cryptanalysis (building the oracle enumerates the 11-point group). Computations, analysis and
drafting were done with AI agents (Claude) under the author's direction; the rule-S theorem has
not been reviewed by a human expert. Author placeholder: "Anonymous Author(s)".

## Layout

| path | content |
|:--|:--|
| `main.tex` | preamble, notation macros, status box, section inputs |
| `sections/*.tex` | abstract, 1 introduction ... 10 conclusion, back matter, appendices A-D |
| `numbers.tex` | **generated** `\newcommand` macros, one per number, each with its evidence file and key path |
| `numbers_manifest.json` | **generated** macro -> value, source, evidence sha256 |
| `references.bib` | **curated** since v0.2: refs.json entries (DOI-verified) with venue strings split into fields, plus the self-published sources of the `r7_literature/PRIOR_ART_CHECK.md` citation table; checked by `make_bib.py` |
| `figures/` | fig1-fig7 (PDF + PNG), `manifest.json` (figure -> script -> evidence sha256 -> caption draft), `scripts/` |
| `figlib.py`, `evlib.py` | figure style helpers (after figures4papers, CC BY-NC 4.0) and evidence recorder |
| `scripts/make_numbers.py` | writes `numbers.tex` from evidence files (`build()` figure numbers, `build_paper()` text numbers) |
| `scripts/make_bib.py` | checks `references.bib` (default; never rewrites it): refs.json keys DOI-verified with matching DOI/year, other keys in the PRIOR_ART_CHECK.md citation table with matching DOI/URL, no stale entries. `--regenerate-from-refs` rewrites it from refs.json and refuses if that would drop entries |
| `scripts/check_outputs.py` | figures exist, evidence hashes unchanged, leak scan, no Type 3 fonts, macro syntax |
| `scripts/check_tex.py` | static LaTeX checks (see below) |
| `scripts/build_all.sh` | runs all of the above |
| `scripts/build_pdf.sh` | compiles the PDF only if an offline engine/cache exists; never downloads |

## Build

```
research/r6_m4_redesign/paper/scripts/build_all.sh     # numbers, figures, bibliography check, all checks
research/r6_m4_redesign/paper/scripts/build_pdf.sh     # PDF, only if possible offline
```

Python is the project virtual environment (`.venv/bin/python -I` at the repository root, found
relative to `build_all.sh`; override with `PY=...`), matplotlib backend Agg. Status of the PDF
build (re-tried for v0.2 on 2026-12-07 with tectonic 0.17.0): `tectonic --only-cached main.tex`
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
2. To add a number: add one line to `build_paper()` in `scripts/make_numbers.py` (use `nb.num`,
   `nb.regex` or `nb.derived`), re-run `build_all.sh`, then use the macro. Never paste a value.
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
2. **Milestone M4H (running).** The macros `\MfourH...` print **[pending M4H]**. `make_numbers.py
   --m4h auto` (default) fills them only from a FINAL verdict in
   `../verification/v_eval3/results.json` (explicit `status` "final"/"complete"/"completed"/
   "done"/"closed" AND a bare REACHED / NOT REACHED / 도달 / 미도달 verdict; a missing status is
   not final); partial or running outputs are never used, and a non-final file prints a WARNING.
   When M4H finishes:
   - inspect the final `v_eval3/results.json` schema and extend the candidate key paths in
     `M4H_MACROS` (and add new macros in `build_paper()` for anything else Section 8 should quote);
   - run `M4H_MODE=require scripts/build_all.sh` (fails if there is no final verdict or a macro
     is unresolved);
   - rewrite Section 8 (`sections/hardware.tex`) from "pending" to results, update the abstract,
     introduction, limitations and conclusion, and add a CHANGELOG entry;
   - if M4H changes the recommended design or campaign, regenerate or add figures through new
     scripts in `figures/scripts/` (same evlib/figlib conventions).
3. **New literature**: add the entry to `references.bib` by hand, and first either add it to
   `r7_literature/refs.json` with `doi_verified: true` (verified against Crossref/DataCite) or, for
   a self-published source, to the citation table of `r7_literature/PRIOR_ART_CHECK.md` (section 6)
   with the URL or DOI that was checked; `make_bib.py` refuses anything else.
4. **Open items in the text** are marked `\todo{...}` (red); remove them before submission.

## Checks performed by `check_tex.py`

ASCII-only sources; balanced and properly nested environments and braces; every `\ref` resolves
and no label is duplicated; every `\cite` key is in `references.bib`; every control sequence is
defined (numbers.tex, main.tex) or standard; every `\input` and figure file exists; no file-ID
tokens; no math-only command, `^` or `_` in text mode; no hand-typed numbers. The checker was
verified on planted failures (hand number, undefined macro, unclosed environment, bad reference,
unknown citation, unbalanced brace, missing figure, file-ID token, non-ASCII byte, number in math,
text-mode math command, unescaped underscore) and passes on the clean sources.
