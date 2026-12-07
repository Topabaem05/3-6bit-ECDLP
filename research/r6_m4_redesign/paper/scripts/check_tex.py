"""check_tex.py -- static checks of the LaTeX sources (no TeX engine needed).

Checks main.tex, sections/*.tex and references.bib:
  1. ASCII-only sources (pdfLaTeX/XeLaTeX/tectonic accept them without encoding setup).
  2. \\begin/\\end environments balanced and properly nested; braces balanced per file.
  3. every \\ref/\\eqref target has a \\label; no duplicate labels.
  4. every \\cite key is in references.bib.
  5. every control sequence used is defined in numbers.tex or main.tex, is a theorem
     environment name, or is a standard LaTeX/package command (allow-list below).
  6. every \\input and \\includegraphics file exists.
  7. leak scan: no delivered file-ID tokens anywhere in the paper sources or docs (static
     M4R families plus every ID listed in the delivery directories, evlib.delivered_file_ids).
  8. hand-typed-number lint: numbers in running text must come from numbers.tex macros.
     Digits are allowed only in identifiers (M4R, v3, H1, Heron r2, ...), in structural
     mathematics (small integers inside math, sub/superscripts), in paths/verbatim/labels,
     and in the explicit ALLOWED_SNIPPETS list (each with a reason).  Everything else is
     reported as an error.
Exit status 1 on any failure.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

PAPER = Path(__file__).resolve().parents[1]
TEX = [PAPER / "main.tex"] + sorted((PAPER / "sections").glob("*.tex"))
DOCS = [PAPER / "README.md", PAPER / "CHANGELOG.md"]
sys.path.insert(0, str(PAPER))
import evlib as ev  # noqa: E402

# Static M4R token families (written so this file does not match itself) plus every delivered
# file ID found in the delivery directories, including the running M4H deliveries (audit m18).
ID_TOKEN = ev.id_token_regex(r"L0[1-9]|L1[0]|LK[12]|T0[1-9]|T1[0]")

STANDARD = set("""
documentclass usepackage input begin end newcommand renewcommand providecommand newtheorem theoremstyle
title author date maketitle section subsection subsubsection paragraph appendix label ref eqref cite citep citet
textbf textit emph texttt textsf textrm textcolor small large Large footnotesize normalsize centering
caption includegraphics linewidth textwidth hline toprule midrule bottomrule multicolumn item fbox parbox
bibliographystyle bibliography path url href doi ldots dots cdot cdots times le ge leq geq neq approx in notin
sum prod frac tfrac dfrac sqrt log max min sup inf pi phi varphi theta eta alpha lambda mu sigma Delta Pr
mathbb mathcal mathrm mathsf colon mid langle rangle left right bigl bigr Bigl Bigr bmod pmod forall exists
equiv to mapsto infty ensuremath quad qquad hspace vspace noindent newline cos sin exp ell otimes oplus
hat bar tilde sigma Prob E sharp textbackslash textasciitilde rho tau omega Omega Gamma delta epsilon
varepsilon kappa nu xi zeta psi chi partial nabla cup cap subset subseteq supset setminus emptyset
let def relax ifx else fi expandafter csname endcsname textbar mathbf boldsymbol operatorname text ast
""".split())
ACCENT_CMDS = set("' ` \" ^ ~ = . u v H t c d b r aa AA ss i j o O l L ae AE".split())

# Each allowed literal pattern (regex) with the reason it is not an evidence number.
ALLOWED_PATTERNS = {
    r"[Dd]ecisions?~?\s?\d(--\d)?(,\s?\d)*": "row numbers of Table tab:decisions",
    r"(?m)^\d & ": "row index column of Table tab:decisions",
    r"CC BY-NC 4\.0": "licence name",
    r"OpenQASM~3": "language name",
    r"\\multicolumn\{\d\}\{[lcr]\}": "table layout",
    r"\\\\\[[0-9.]+em\]": "line-break spacing",
    r"\\tfrac\d\d": "math constant written as \\tfrac12, \\tfrac43",
    r"[0-9.]+\\(linewidth|textwidth)": "layout length",
}


def strip_comments(t: str) -> str:
    return re.sub(r"(?<!\\)%.*", "", t)


def strip_verbatim(t: str) -> str:
    return re.sub(r"\\begin\{verbatim\}.*?\\end\{verbatim\}", "", t, flags=re.S)


def defined_macros() -> set[str]:
    names = set()
    for f in (PAPER / "numbers.tex", PAPER / "main.tex"):
        for m in re.finditer(r"\\(?:newcommand|providecommand)\{\\([A-Za-z]+)\}", f.read_text(encoding="utf-8")):
            names.add(m.group(1))
    for m in re.finditer(r"\\newtheorem\{([A-Za-z]+)\}", (PAPER / "main.tex").read_text(encoding="utf-8")):
        names.add(m.group(1))
    return names


def bib_keys() -> set[str]:
    p = PAPER / "references.bib"
    if not p.is_file():
        return set()
    return set(re.findall(r"@\w+\{([^,\s]+),", p.read_text(encoding="utf-8")))


def mask_math(t: str) -> list[tuple[str, bool]]:
    """Split text into (segment, is_math) using $...$, \\[...\\] and equation-like environments."""
    out = []
    pat = re.compile(r"(\$[^$]*\$|\\\[.*?\\\]|\\begin\{(equation|align)\*?\}.*?\\end\{\2\*?\})", re.S)
    pos = 0
    for m in pat.finditer(t):
        out.append((t[pos:m.start()], False))
        out.append((m.group(0), True))
        pos = m.end()
    out.append((t[pos:], False))
    return out


def number_lint(path: Path, raw: str) -> list[str]:
    t = strip_verbatim(strip_comments(raw))
    if "\\begin{document}" in t:
        t = t.split("\\begin{document}", 1)[1]
    for pat in ALLOWED_PATTERNS:
        t = re.sub(pat, " ", t)
    errs = []
    for seg, is_math in mask_math(t):
        # arguments that are not prose
        seg = re.sub(r"\\(label|ref|eqref|cite|citep|citet|input|includegraphics|path|url|texttt|begin|end|"
                     r"Kmcm|textcolor)(\[[^\]]*\])?\{[^{}]*\}(\{[^{}]*\})?", " ", seg)
        seg = re.sub(r"\\[A-Za-z]+", " ", seg)        # control sequences (macro names are letters only)
        if is_math:
            s = re.sub(r"[_^]\{[^{}]*\}", " ", seg)   # sub/superscripts are structural
            s = re.sub(r"[_^]\w", " ", s)
            for m in re.finditer(r"(?<![A-Za-z])\d+(\.\d+)?", s):
                if m.group(0) not in {"0", "1", "2"}:
                    errs.append(f"{path.name}: number '{m.group(0)}' in math: ...{seg.strip()[:70]}...")
            continue
        s = re.sub(r"\b[A-Za-z]+[-']?\d+(\.\d+)*[A-Za-z]*\b", " ", seg)   # identifiers: M4R, v0.1, H1, r2
        s = re.sub(r"\b\d+[A-Za-z]+\b", " ", s)                          # e.g. 2Q
        for m in re.finditer(r"(?<![A-Za-z])\d+([.,]\d+)?", s):
            a, b = max(0, m.start() - 40), m.end() + 40
            errs.append(f"{path.name}: hand-typed number '{m.group(0)}' near: {s[a:b].strip()!r}")
    return errs


MATH_ONLY = {"NNinety", "NNinetyNine", "NT", "Pcert", "E", "Prob", "mathbb", "mathcal", "mathrm", "frac",
             "tfrac", "sum", "prod", "le", "ge", "neq", "colon", "mapsto", "to", "otimes", "lambda", "alpha",
             "theta", "eta", "pi", "phi", "varphi", "mu", "sigma", "Delta", "langle", "rangle", "bmod", "sqrt",
             "hat", "bar", "infty", "ell", "cdot", "notin", "in", "forall", "max", "min", "sup", "log", "cos",
             "sin", "bigl", "bigr", "Bigl", "Bigr", "left", "right", "mid", "approx", "text"}


def math_mode_lint(path: Path, raw: str) -> list[str]:
    """Math-only commands, '^' or '_' in text mode would stop LaTeX with 'Missing $ inserted'."""
    t = strip_verbatim(strip_comments(raw))
    if "\\begin{document}" in t:
        t = t.split("\\begin{document}", 1)[1]
    errs = []
    for seg, is_math in mask_math(t):
        if is_math:
            continue
        seg = re.sub(r"\\(label|ref|eqref|cite|citep|citet|input|includegraphics|path|url|begin|end)"
                     r"(\[[^\]]*\])?\{[^{}]*\}", " ", seg)
        seg = re.sub(r"\\ensuremath\{[^{}]*(\{[^{}]*\}[^{}]*)*\}", " ", seg)
        for m in re.finditer(r"\\([A-Za-z]+)", seg):
            if m.group(1) in MATH_ONLY:
                a0 = max(0, m.start() - 30)
                errs.append(f"{path.name}: math-only \\{m.group(1)} in text mode near {seg[a0:m.end()+20]!r}")
        for m in re.finditer(r"(?<!\\)[_^]", seg):
            a0 = max(0, m.start() - 30)
            errs.append(f"{path.name}: unescaped '{m.group(0)}' in text mode near {seg[a0:m.end()+20]!r}")
    return errs


def main() -> int:
    fails: list[str] = []
    macros = defined_macros()
    labels: dict[str, str] = {}
    refs: list[tuple[str, str]] = []
    keys = bib_keys()
    for f in TEX + [PAPER / "references.bib"]:
        raw = f.read_bytes()
        try:
            raw.decode("ascii")
        except UnicodeDecodeError as e:
            fails.append(f"{f.name}: non-ASCII byte at {e.start}")
    for f in TEX:
        raw = f.read_text(encoding="utf-8")
        t = strip_comments(raw)
        tv = strip_verbatim(t)
        # environments
        stack = []
        for m in re.finditer(r"\\(begin|end)\{([^}]*)\}", tv):
            if m.group(1) == "begin":
                stack.append(m.group(2))
            else:
                if not stack or stack[-1] != m.group(2):
                    fails.append(f"{f.name}: \\end{{{m.group(2)}}} does not match {stack[-1:] or 'nothing'}")
                    break
                stack.pop()
        if stack and f.name != "main.tex":
            fails.append(f"{f.name}: unclosed environments {stack}")
        if f.name == "main.tex" and stack:
            fails.append(f"main.tex: unclosed environments {stack}")
        # braces
        depth = 0
        for ch in re.sub(r"\\[{}]", "", tv):
            depth += (ch == "{") - (ch == "}")
            if depth < 0:
                fails.append(f"{f.name}: unbalanced '}}'")
                break
        if depth > 0:
            fails.append(f"{f.name}: {depth} unclosed '{{'")
        for m in re.finditer(r"\\label\{([^}]*)\}", tv):
            if m.group(1) in labels:
                fails.append(f"duplicate label {m.group(1)} in {f.name} and {labels[m.group(1)]}")
            labels[m.group(1)] = f.name
        for m in re.finditer(r"\\(?:ref|eqref|autoref)\{([^}]*)\}", tv):
            refs.append((m.group(1), f.name))
        for m in re.finditer(r"\\cite[pt]?\*?(?:\[[^\]]*\])*\{([^}]*)\}", tv):
            for k in m.group(1).split(","):
                if k.strip() not in keys:
                    fails.append(f"{f.name}: citation key {k.strip()!r} not in references.bib")
        for m in re.finditer(r"\\([A-Za-z]+)", tv):
            n = m.group(1)
            if n not in macros and n not in STANDARD and n not in ACCENT_CMDS:
                fails.append(f"{f.name}: undefined control sequence \\{n}")
        for m in re.finditer(r"\\input\{([^}]*)\}", tv):
            p = PAPER / (m.group(1) if m.group(1).endswith(".tex") else m.group(1) + ".tex")
            if not p.is_file():
                fails.append(f"{f.name}: \\input file missing {m.group(1)}")
        for m in re.finditer(r"\\includegraphics(?:\[[^\]]*\])?\{([^}]*)\}", tv):
            if not (PAPER / m.group(1)).is_file():
                fails.append(f"{f.name}: figure missing {m.group(1)}")
        fails += number_lint(f, raw)
        fails += math_mode_lint(f, raw)
    for lab, fn in refs:
        if lab not in labels:
            fails.append(f"{fn}: \\ref to undefined label {lab}")
    for f in TEX + [PAPER / "references.bib"] + [d for d in DOCS if d.is_file()]:
        hits = ID_TOKEN.findall(f.read_text(encoding="utf-8", errors="ignore"))
        if hits:
            fails.append(f"leak scan: {f.name} contains file-ID tokens {sorted(set(hits))}")
    # de-duplicate undefined-macro messages
    seen, uniq = set(), []
    for x in fails:
        if x not in seen:
            seen.add(x)
            uniq.append(x)
    if uniq:
        print("CHECK_TEX FAILED:")
        for x in uniq:
            print("  -", x)
        return 1
    print(f"check_tex ok: {len(TEX)} tex files, {len(labels)} labels, {len(refs)} refs resolved, "
          f"{len(keys)} bib entries, ASCII-only, environments/braces balanced, no hand-typed numbers, "
          f"no file-ID tokens")
    return 0


if __name__ == "__main__":
    sys.exit(main())
