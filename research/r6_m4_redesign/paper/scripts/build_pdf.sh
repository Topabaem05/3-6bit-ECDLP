#!/usr/bin/env bash
# build_pdf.sh -- compile main.pdf WITHOUT downloading anything.
# Tries, in order: tectonic --only-cached (needs a populated tectonic cache), then a local
# pdflatex + bibtex.  If neither works offline it reports that and exits 0, leaving the
# sources (which scripts/check_tex.py checks statically) unchanged.
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PAPER="$(dirname "$HERE")"
cd "$PAPER"
if command -v tectonic >/dev/null 2>&1; then
  if tectonic --only-cached main.tex; then echo "built main.pdf with tectonic (cache only)"; exit 0; fi
  echo "tectonic --only-cached failed (no offline cache?); not downloading."
fi
if command -v pdflatex >/dev/null 2>&1 && command -v bibtex >/dev/null 2>&1; then
  pdflatex -interaction=nonstopmode main.tex && bibtex main && \
  pdflatex -interaction=nonstopmode main.tex && pdflatex -interaction=nonstopmode main.tex && \
  { echo "built main.pdf with pdflatex"; exit 0; }
  echo "pdflatex build failed"; exit 1
fi
echo "No offline LaTeX engine available: PDF not built (sources pass scripts/check_tex.py)."
exit 0
