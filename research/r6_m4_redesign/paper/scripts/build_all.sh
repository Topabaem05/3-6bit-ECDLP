#!/usr/bin/env bash
# build_all.sh -- regenerate numbers.tex and every paper figure from evidence files, verify the
# curated references.bib, then run all static checks.  Does not compile the PDF (see build_pdf.sh).
# Usage: paper/scripts/build_all.sh   (v0.4: also V41_MODE=require by default, see below; v0.3 default M4H_MODE=require: the M4H macros must be filled,
#            i.e. v_eval3/results.json, results_parallel.json and the final-verdict record of
#            MILESTONE_H.md must agree; see make_numbers.py.  The build also fails unless the
#            filled verdict equals M4H_TEXT_VERDICT (default REACHED), the verdict for which the
#            v0.3 prose is written: "met every criterion of M4H" must never sit next to another
#            verdict or a placeholder.)
#        M4H_MODE=auto paper/scripts/build_all.sh   (fill only if the three records agree; otherwise
#            placeholders and a WARNING; the verdict check still applies when the macros are filled)
#        M4H_MODE=off paper/scripts/build_all.sh    (keep all M4H placeholders; for tests only: the
#            v0.3 prose then reads "[pending M4H]" where it states results)
# All outputs are simulation-only results under an assumed noise model.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PAPER="$(dirname "$HERE")"
# Default interpreter: the repository virtualenv, found relative to this script (audit v0.1 m19).
PY="${PY:-$(cd "$PAPER/../../.." && pwd)/.venv/bin/python}"
export MPLBACKEND=Agg
export PYTHONDONTWRITEBYTECODE=1
M4H_MODE="${M4H_MODE:-require}"
M4H_TEXT_VERDICT="${M4H_TEXT_VERDICT:-REACHED}"
# v0.4: campaign v4.1 macros (vfo...) are gated like M4H (see make_numbers.py, v0.4 block).  Default
# require: the v0.4 prose reports v4.1 as V41_TEXT_VERDICT ("criteria met in-model, conditionally");
# V41_MODE=auto keeps placeholders with a WARNING if the records disagree; off is for tests only.
export V41_MODE="${V41_MODE:-require}"
V41_TEXT_VERDICT="${V41_TEXT_VERDICT:-criteria met in-model, conditionally}"
# v0.5: frozen campaign v4.3 macros (vfr...) are gated like M4H and v4.1 (see make_numbers.py, v0.5
# block).  Default require: the v0.5 prose reports v4.3 as V43_TEXT_VERDICT
# ("REACHED (in-model, conditionally)"); auto keeps placeholders with a WARNING; off is for tests.
export V43_MODE="${V43_MODE:-require}"
V43_TEXT_VERDICT="${V43_TEXT_VERDICT:-REACHED (in-model, conditionally)}"
# v0.5.1: frozen campaign v4.3.2 macros (vfb...) are gated like v4.3 (see make_numbers.py, v0.5.1
# block).  Default require: V432_TEXT_VERDICT ("REACHED (in-model, conditionally)") + AUDIT SOUND.
export V432_MODE="${V432_MODE:-require}"
V432_TEXT_VERDICT="${V432_TEXT_VERDICT:-REACHED (in-model, conditionally)}"

echo "== numbers (M4H mode: $M4H_MODE; v4.1 mode: $V41_MODE; v4.3 mode: $V43_MODE; v4.3.2 mode: $V432_MODE)"
"$PY" -I -B "$HERE/make_numbers.py" --m4h "$M4H_MODE"
if [ "$M4H_MODE" != "off" ]; then
  if grep -Fqx '\newcommand{\MfourHVerdict}{\MfourHPending}' "$PAPER/numbers.tex"; then
    echo "WARNING: M4H macros are placeholders (mode $M4H_MODE); the v0.3 prose states M4H results" >&2
  elif ! grep -Fqx "\\newcommand{\\MfourHVerdict}{$M4H_TEXT_VERDICT}" "$PAPER/numbers.tex"; then
    echo "ERROR: the filled M4H verdict is not $M4H_TEXT_VERDICT, the verdict the v0.3 text is written for;" >&2
    echo "       rewrite the M4H prose (abstract, introduction, hardware, conclusion) first." >&2
    exit 1
  fi
fi

if [ "$V41_MODE" != "off" ]; then
  if grep -Fqx '\newcommand{\vfoVerdict}{\VFourOnePending}' "$PAPER/numbers.tex"; then
    echo "WARNING: campaign v4.1 macros are placeholders (mode $V41_MODE); the v0.4 prose states v4.1 results" >&2
  elif ! grep -Fqx "\\newcommand{\\vfoVerdict}{$V41_TEXT_VERDICT}" "$PAPER/numbers.tex"; then
    echo "ERROR: the filled v4.1 verdict is not '$V41_TEXT_VERDICT', the wording the v0.4 text is written for" >&2
    exit 1
  fi
fi

if [ "$V43_MODE" != "off" ]; then
  if grep -Fqx '\newcommand{\vfrVerdict}{\VFourThreePending}' "$PAPER/numbers.tex"; then
    echo "WARNING: campaign v4.3 macros are placeholders (mode $V43_MODE); the v0.5 prose states v4.3 results" >&2
  elif ! grep -Fqx "\\newcommand{\\vfrVerdict}{$V43_TEXT_VERDICT}" "$PAPER/numbers.tex"; then
    echo "ERROR: the filled v4.3 verdict is not '$V43_TEXT_VERDICT', the wording the v0.5 text is written for" >&2
    exit 1
  fi
fi

if [ "$V432_MODE" != "off" ]; then
  if grep -Fqx '\newcommand{\vfbVerdict}{\VFourThreeTwoPending}' "$PAPER/numbers.tex"; then
    echo "WARNING: campaign v4.3.2 macros are placeholders (mode $V432_MODE); the v0.5.1 prose states v4.3.2 results" >&2
  elif ! grep -Fqx "\\newcommand{\\vfbVerdict}{$V432_TEXT_VERDICT}" "$PAPER/numbers.tex"; then
    echo "ERROR: the filled v4.3.2 verdict is not '$V432_TEXT_VERDICT', the wording the v0.5.1 text is written for" >&2
    exit 1
  elif ! grep -Fqx '\newcommand{\vfbAudVerdict}{SOUND}' "$PAPER/numbers.tex"; then
    echo "ERROR: the filled v4.3.2 audit verdict is not 'SOUND'" >&2
    exit 1
  fi
fi

# references.bib is curated since v0.2; make_bib.py only verifies it: refs.json keys must be
# DOI-verified with matching DOI/year, other keys must be in the PRIOR_ART_CHECK.md citation
# table with a matching DOI/URL, and no entry may be stale.
echo "== bibliography check (make_bib.py; does not rewrite references.bib)"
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
