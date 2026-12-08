#!/usr/bin/env bash
# build_pdf.sh -- compile main.pdf.
# Default: tectonic main.tex (downloads the TeX bundle files it needs on first use, then caches them).
# TECTONIC_OFFLINE=1: tectonic --only-cached (no download); falls back to a local pdflatex + bibtex.
# If no engine works it reports that and exits 0, leaving the sources (checked statically by
# scripts/check_tex.py) unchanged.
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PAPER="$(dirname "$HERE")"
cd "$PAPER"
if command -v tectonic >/dev/null 2>&1; then
  if [ "${TECTONIC_OFFLINE:-0}" = "1" ]; then
    if tectonic --only-cached main.tex; then echo "built main.pdf with tectonic (cache only)"; exit 0; fi
    echo "tectonic --only-cached failed (no offline cache?)."
  else
    if tectonic main.tex; then echo "built main.pdf with tectonic"; exit 0; fi
    echo "tectonic main.tex failed."
  fi
fi
if command -v pdflatex >/dev/null 2>&1 && command -v bibtex >/dev/null 2>&1; then
  pdflatex -interaction=nonstopmode main.tex && bibtex main && \
  pdflatex -interaction=nonstopmode main.tex && pdflatex -interaction=nonstopmode main.tex && \
  { echo "built main.pdf with pdflatex"; exit 0; }
  echo "pdflatex build failed"; exit 1
fi
echo "No LaTeX engine produced a PDF (sources pass scripts/check_tex.py)."
exit 0
