#!/usr/bin/env bash
# build_all.sh -- regenerate numbers.tex, references.bib and every paper figure from evidence
# files, then run all static checks.  Does not compile the PDF (see build_pdf.sh).
# Usage: paper/scripts/build_all.sh            (M4H placeholders auto-filled only from a FINAL v_eval3 verdict)
#        M4H_MODE=off paper/scripts/build_all.sh   (keep all M4H placeholders)
#        M4H_MODE=require paper/scripts/build_all.sh   (fail unless v_eval3 has a final verdict)
# All outputs are simulation-only results under an assumed noise model.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PAPER="$(dirname "$HERE")"
PY="${PY:-/Users/topamini/code/양자연구/.venv/bin/python}"
export MPLBACKEND=Agg
M4H_MODE="${M4H_MODE:-auto}"

echo "== numbers (M4H mode: $M4H_MODE)"
"$PY" -I -B "$HERE/make_numbers.py" --m4h "$M4H_MODE"

echo "== bibliography (cited, DOI-verified entries of r7_literature/refs.json only)"
"$PY" -I -B "$HERE/make_bib.py"

echo "== figures"
rm -f "$PAPER/figures/manifest.json"   # rebuilt from scratch so stale entries cannot survive
for s in "$PAPER"/figures/scripts/fig*.py; do
  echo "-- $(basename "$s")"
  "$PY" -I -B "$s"
done

echo "== checks (figures, evidence hashes, leak scan, numbers.tex)"
"$PY" -I -B "$HERE/check_outputs.py"

echo "== checks (LaTeX sources: environments, refs, citations, macros, hand-typed numbers)"
"$PY" -I -B "$HERE/check_tex.py"
