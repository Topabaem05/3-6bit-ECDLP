#!/usr/bin/env python3
"""Regenerate the research-results block of README.md from evidence manifests.

Only the text between ``<!-- RESULTS:BEGIN -->`` and ``<!-- RESULTS:END -->`` in
README.md is rewritten.  If the markers are absent they are inserted after the
README intro (before the first ``## `` heading).  Everything else stays as is.

Inputs (read only):
  research/r6_m4_redesign/paper/numbers_manifest.json   macros (name, value, tex, source)
  research/r6_m4_redesign/paper/figures/manifest.json   figures, outputs, caption drafts
  research/r6_m4_redesign/MILESTONE.md, MILESTONE_H.md, REPORT_M4_재설계.md (labels, verdicts)
  research/r6_m4_redesign/w6_rigorous/out/s6_nulls_N*.json (aggregate null-test counts)
  the evidence file named in a macro's source path, for one aggregate sibling field
      (the trial count next to a probability), never for per-key fields
  The M4H status is read from numbers_manifest.json (blocks 'm4h', 'v43', and 'v432'), not directly
      from unverified partial files: paper/scripts/make_numbers.py fills the rev-1 M4H macros only if
      V-eval3, results_parallel.json and MILESTONE_H.md agree, fills the v4.3 macros only if V-eval6,
      all six parts, campaign_v4_3.json/freeze/THEOREM_v4_3.md hashes and MILESTONE_H.md agree, and
      fills the frozen v4.3.2 macros only if V-eval8, both parts, campaign_v4_3_2.json/freeze/
      THEOREM_v4_3_2.md/tree_digest hashes and MILESTONE_H.md agree (including AUDIT SOUND).
      Partial outputs are never used.

Rules:
  * Every number in the block comes from a macro value or an evidence file read here.
    The static Korean templates carry no result numbers; a self-audit warns if one does.
  * Any warning (missing macro, unreadable milestone, missing figure, ...) stops the run:
    README is left unchanged and the exit code is 3.  --allow-warnings writes anyway and
    shows missing values as "—".
  * A missing or incomplete figures manifest (for example during build_all.sh, which
    rebuilds it figure by figure) is an error: README is left unchanged, exit code 2.
  * An M4H verdict is shown only if numbers_manifest.json says the M4H macros were filled
    (m4h.used) from one verdict agreed by all three records, the MfourHVerdict macro equals it,
    and the latest '### 최종 판정' record of MILESTONE_H.md that names V-eval3 holds the same
    verdict.  Any contradiction leaves README unchanged (exit code 2).  (Until v0.2 the verdict
    was read from v_eval3/results.json with an explicit final 'status'; the final file has no
    'status', so that rule could never show the verdict.)
  * Without --date, the "마지막 갱신" date changes only when the rest of the block changes.
  * No file-ID -> key mapping and no per-key data are written.
  * All results are simulation-only under an assumed noise model.

Exit codes: 0 written or already up to date; 2 input error or M4H verdict conflict;
3 warnings (README unchanged unless --allow-warnings).

Usage:
  .venv/bin/python -I tools/update_readme.py [--date YYYY-MM-DD] [--dry-run] [--allow-warnings]
Regenerate the evidence first with research/r6_m4_redesign/paper/scripts/build_all.sh.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import glob
import hashlib
import json
import os
import re
import sys
import tempfile
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
RESEARCH = REPO / "research"
R6 = RESEARCH / "r6_m4_redesign"
PAPER = R6 / "paper"
DEFAULT_NUMBERS = PAPER / "numbers_manifest.json"
DEFAULT_FIGURES = PAPER / "figures" / "manifest.json"
DEFAULT_V_EVAL3 = R6 / "verification" / "v_eval3" / "results.json"
DEFAULT_README = REPO / "README.md"
MILESTONE = R6 / "MILESTONE.md"
MILESTONE_H = R6 / "MILESTONE_H.md"
REPORT = R6 / "REPORT_M4_재설계.md"

BEGIN = "<!-- RESULTS:BEGIN -->"
END = "<!-- RESULTS:END -->"
DASH = "—"
DATE_LINE = re.compile(r"(마지막 갱신: )\d{4}-\d{2}-\d{2}")

WARNINGS: list[str] = []


class InputError(Exception):
    """An input problem that must stop the run without touching README (exit 2)."""


def warn(msg: str) -> None:
    if msg not in WARNINGS:
        WARNINGS.append(msg)
        print(f"WARNING: {msg}", file=sys.stderr)


def rel(p: Path) -> str:
    """Repository-relative POSIX path (used for README links and images).

    Paths outside the repository (test fixtures) fall back to their absolute POSIX form.
    """
    rp = p.resolve()
    return rp.relative_to(REPO).as_posix() if rp.is_relative_to(REPO) else rp.as_posix()


# ---------------------------------------------------------------------------
# Reading inputs
# ---------------------------------------------------------------------------

def read_json(path: Path, retries: int = 3):
    """Read JSON; retry briefly because another agent may be rewriting the file."""
    last = None
    for i in range(retries):
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            raise
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            last = exc
            time.sleep(1.0 + i)
    raise ValueError(f"{path}: unreadable JSON after {retries} tries ({last})")


def read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except OSError as exc:
        warn(f"cannot read {path}: {exc}")
        return ""


# ---------------------------------------------------------------------------
# LaTeX macro text -> Markdown text
# ---------------------------------------------------------------------------

_SUP = str.maketrans("0123456789-+−", "⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁺⁻")
_SUB = str.maketrans("0123456789", "₀₁₂₃₄₅₆₇₈₉")


def _unwrap(s: str, cmd: str, left: str = "", right: str = "") -> str:
    """Replace \\cmd{...} (balanced braces) by left + content + right."""
    key = "\\" + cmd + "{"
    while True:
        i = s.find(key)
        if i < 0:
            return s
        j = i + len(key)
        depth = 1
        k = j
        while k < len(s) and depth:
            if s[k] == "{":
                depth += 1
            elif s[k] == "}":
                depth -= 1
            k += 1
        if depth:
            return s  # unbalanced; leave for the caller's backslash check
        s = s[:i] + left + s[j:k - 1] + right + s[k:]


def tex_to_md(tex: str):
    """Convert a numbers.tex macro body to plain Markdown; None for placeholders."""
    if tex is None or "\\MfourHPending" in tex or "pending" in tex.lower():
        return None
    s = str(tex)
    s = s.replace("{,}", ",").replace("\\%", "%").replace("~", " ")
    s = s.replace("\\ldots{}", "…").replace("\\ldots", "…")
    s = _unwrap(s, "texttt", "`", "`")
    s = _unwrap(s, "textbf", "**", "**")
    s = re.sub(r"\^\{([^{}]*)\}", lambda m: m.group(1).translate(_SUP), s)
    s = re.sub(r"\^(-?\d)", lambda m: m.group(1).translate(_SUP), s)
    s = s.replace("\\times", " × ").replace("\\infty", "∞")
    s = _unwrap(s, "ensuremath")
    s = re.sub(r"(?<![\w.])-(?=\d)", "−", s)  # typographic minus
    s = re.sub(r"\s+", " ", s).strip()
    if "\\" in s or "{" in s or "}" in s:
        return None
    return s


def fmt_value(v) -> str | None:
    """Fallback formatting from a macro's raw value."""
    if v is None:
        return None
    if isinstance(v, bool):
        return str(v)
    if isinstance(v, int):
        return f"{v:,}"
    if isinstance(v, float):
        if v != 0 and (abs(v) < 1e-3 or abs(v) >= 1e6):
            mant, exp = f"{v:.2e}".split("e")
            return f"{mant} × 10{str(int(exp)).translate(_SUP)}"
        return f"{v:,.4g}"
    return str(v)


def fmt_int(n) -> str | None:
    return None if n is None else f"{int(n):,}"


def num(macros: dict, name: str):
    """Numeric value of a macro, or None."""
    v = (macros.get(name) or {}).get("value")
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def source_dig(macros: dict, name: str, last_key: str | None = None):
    """Follow a macro's 'file :: a > b > c' source path; optionally swap the last key.

    Used only to read one aggregate sibling field (e.g. the trial count stored next to
    the probability the macro reports).  Returns None (with a warning) on any failure.
    """
    m = macros.get(name)
    mo = re.match(r"^\s*(\S+\.json)\s*::\s*(.+?)\s*$", (m or {}).get("source", ""))
    if not mo:
        warn(f"macro '{name}' has no file :: key-path source")
        return None
    keys = [k.strip() for k in mo.group(2).split(">")]
    if last_key is not None:
        keys[-1] = last_key
    try:
        cur = read_json(RESEARCH / mo.group(1))
        for k in keys:
            cur = cur[int(k)] if isinstance(cur, list) else cur[k]
    except (OSError, ValueError, KeyError, IndexError, TypeError) as exc:
        warn(f"cannot follow source of macro '{name}' ({exc})")
        return None
    return cur


# ---------------------------------------------------------------------------
# Template rendering with provenance
# ---------------------------------------------------------------------------

class Ctx:
    """Fills {name} placeholders from macros or evidence-derived extras.

    In audit mode every placeholder becomes '∎' so that the remaining text can be
    checked for literal digits (which would be numbers without provenance).
    """

    def __init__(self, macros: dict, extras: dict):
        self.macros = macros
        self.extras = extras
        self.audit = False

    def value(self, name: str) -> str:
        if name in self.extras:
            v = self.extras[name]
            if v is None or v == "":
                warn(f"evidence value '{name}' unavailable; shown as {DASH}")
                return DASH
            return str(v)
        m = self.macros.get(name)
        if m is None:
            warn(f"macro '{name}' missing from numbers_manifest.json; shown as {DASH}")
            return DASH
        s = tex_to_md(m.get("tex"))
        if s is None:
            s = fmt_value(m.get("value"))
        if s is None:
            warn(f"macro '{name}' has no value (placeholder?); shown as {DASH}")
            return DASH
        return s

    def t(self, template: str, **kw) -> str:
        def rep(mo):
            key = mo.group(1)
            if self.audit:
                return "∎"
            if key in kw:
                v = kw[key]
                return DASH if v is None else str(v)
            return self.value(key)
        return re.sub(r"\{(\w+)\}", rep, template)


def audit_digits(text: str) -> list[str]:
    """Return snippets with literal digits outside identifiers, paths and code."""
    s = re.sub(r"<!--.*?-->", " ", text, flags=re.S)
    s = re.sub(r"\]\([^)]*\)", "]", s)          # link / image targets
    s = re.sub(r"`[^`]*`", " ", s)              # code spans
    s = re.sub(r"분의 1(?![\d.,])", "분의 ", s)   # the "1" of a fraction word (약 ∎분의 1)
    s = re.sub(r"[A-Za-z_][A-Za-z_\-]*\d[\w\-.]*", " ", s)  # identifiers: M4R, N90, fig1_x, V-eval2
    out = []
    for mo in re.finditer(r"\d", s):
        a, b = max(0, mo.start() - 25), min(len(s), mo.end() + 25)
        out.append(s[a:b].replace("\n", " "))
    return out


# ---------------------------------------------------------------------------
# Evidence-derived labels (milestones, report sections, M4H verdict)
# ---------------------------------------------------------------------------

def gh_slug(heading: str) -> str:
    """GitHub-style heading anchor."""
    s = heading.strip().lower()
    s = re.sub(r"[^\w\- ]", "", s)
    return s.replace(" ", "-")


def table_ids(md: str, header_re: str) -> list[str]:
    """First-column IDs of the first Markdown table whose header matches header_re."""
    lines = md.splitlines()
    for i, line in enumerate(lines):
        if re.match(header_re, line):
            ids = []
            for row in lines[i + 2:]:
                if not row.startswith("|"):
                    break
                cell = row.split("|")[1].strip()
                if cell:
                    ids.append(cell)
            return ids
    return []


def section(md: str, heading_re: str) -> tuple[str | None, str]:
    """(heading text, body) of the first heading matching heading_re."""
    lines = md.splitlines()
    for i, line in enumerate(lines):
        mo = re.match(r"^(#+)\s+(.*)$", line)
        if mo and re.search(heading_re, mo.group(2)):
            level = len(mo.group(1))
            body = []
            for row in lines[i + 1:]:
                m2 = re.match(r"^(#+)\s", row)
                if m2 and len(m2.group(1)) <= level:
                    break
                body.append(row)
            return mo.group(2).strip(), "\n".join(body)
    return None, ""


def id_range(ids: list[str]) -> str | None:
    return f"{ids[0]}–{ids[-1]}" if ids else None


def table_rows(body: str) -> list[list[str]]:
    """Cells of numbered Markdown table rows ('| 3 | ... |'); escaped pipes kept inside cells."""
    rows = []
    for line in body.splitlines():
        if re.match(r"^\|\s*\d+\s*\|", line):
            cells = re.split(r"(?<!\\)\|", line.strip().strip("|"))
            rows.append([c.strip() for c in cells])
    return rows


VERDICT_WORD = r"(미도달|도달|NOT[ _]REACHED|REACHED)"


def m4h_label(verdict: str) -> str:
    """'도달' / '미도달' for an exact verdict word (see VERDICT_WORD)."""
    return "미도달" if re.fullmatch(r"NOT[ _]REACHED|미도달", verdict.strip(), re.I) else "도달"


def milestone_info() -> dict:
    out: dict = {}
    md = read_text(MILESTONE)
    ids = table_ids(md, r"^\|\s*ID\s*\|\s*기준")
    out["m4r_crit"] = id_range(ids)
    out["m4r_crit_n"] = len(ids) if ids else None
    verdicts = re.findall(r"^###\s*(\d+)차 판정\s*[—-]\s*(미도달|도달)\s*\(([0-9-]+),\s*([^,)]+)", md, re.M)
    if verdicts:
        it, verdict, date, who = verdicts[-1]
        out.update(m4r_iter=it, m4r_verdict=verdict, m4r_date=date, m4r_verifier=who.strip())
    else:
        warn("no verdict heading found in MILESTONE.md")
    mo = re.search(r"판정 대상:\s*([^,，\n]+?\([^)]*\))", md)
    out["m4r_design"] = mo.group(1).strip() if mo else None
    head, body = section(md, r"^결정 보완")
    out.update(dec_n=None, dec_anchor="", dec_pending=False, dec_subst=None, dec_strict=None, dec_hd=None)
    if head:
        rows = table_rows(body)
        out["dec_n"] = len(rows) or None
        out["dec_anchor"] = gh_slug(head)
        out["dec_pending"] = "사후 확인은 아직 없다" in body
        # Last column: "문구대로 읽으면 판정이 바뀌는가".
        subst = [r[0] for r in rows if not (r[-1] in ("—", "-", "") or r[-1].startswith("아니다")
                                             or r[-1].startswith("아마 아니다"))]
        strict = [r[0] for r in rows if "더 엄격한 쪽" in r[-1]]
        hd = [r[0] for r in rows if "H-direct" in r[-1] and "Aer" in r[-1]]
        out["dec_subst"] = ", ".join(subst) or None
        out["dec_strict"] = ", ".join(strict) or None
        if len(hd) == 1:
            out["dec_hd"] = hd[0]
        else:
            warn(f"expected one decision about the H-direct Aer comparison in MILESTONE.md, found {len(hd)}")
    else:
        warn("section '결정 보완' not found in MILESTONE.md")

    mh = read_text(MILESTONE_H)
    hids = table_ids(mh, r"^\|\s*ID\s*\|\s*기준")
    out["m4h_crit"] = id_range(hids)
    out["m4h_crit_n"] = len(hids) if hids else None
    mo = re.search(r"주 설계:\s*([^|\n]+?\([^)]*\)),\s*고정 N_T\s*=\s*([\d,]+)", mh)
    out["m4h_design"] = mo.group(1).strip() if mo else None
    out["m4h_nt"] = mo.group(2) if mo else None
    out["m4h_auto"] = "자동승인으로 정했다" in mh
    out["m4h_post_pending"] = bool(re.search(r"사후 확인은 (따로 남는다|아직 없)", mh))
    head, rec = section(mh, r"^판정 기록")
    rec_s = rec.strip()
    if head is None:
        warn("section '판정 기록' not found in MILESTONE_H.md")
    out["m4h_record_empty"] = (not rec_s) or bool(re.fullmatch(r"\(?\s*아직 없음\s*\)?", rec_s))
    # Verdict records: '### N차 판정 — 도달 ...' (older form) and '### 최종 판정 — 도달 (date,
    # V-eval3, ...)'.  A final record that names another verifier (e.g. V-eval4 for campaign v4.1)
    # is not about campaign v4 and is ignored; provisional records ('병렬 판정 — 도달(잠정 ...')
    # never count.
    heads = re.findall(r"^###\s*(최종 판정|\d+차 판정)\s*[—–-]+\s*" + VERDICT_WORD + r"(?![가-힣])([^\n]*)$",
                       rec, re.M | re.I)
    rv = [m4h_label(v) for kind, v, rest in heads if kind != "최종 판정" or "V-eval3" in rest]
    out["m4h_record_verdict"] = rv[-1] if rv else None
    out["m4h_record_conflict"] = len(set(rv)) > 1
    # User-requested further evaluation of the final verdict still open?  ('... 평가를 거친다(아직 안 함)')
    out["m4h_review_pending"] = bool(re.search(r"평가를 거친다\s*\(아직 안 함\)", rec))
    out["m4h_hd6"] = bool(re.search(r"^###\s*결정 H-D6", rec, re.M))
    out["m4h_v42_not_reached"] = bool(re.search(r"^###\s*V-eval5 판정\s*[—–-]+\s*미도달", rec, re.M))
    out["m4h_v43_reached"] = bool(re.search(r"^###\s*V-eval6 판정\s*[—–-]+\s*도달", rec, re.M))
    out["m4h_v43_pkg_ready"] = "package_ready: true" in rec
    out["m4h_v431_reached"] = bool(re.search(r"^###\s*V-eval7 판정\s*[—–-]+\s*도달", rec, re.M))
    out["m4h_v432_reached"] = bool(re.search(r"^###\s*V-eval8 판정\s*[—–-]+\s*도달", rec, re.M))
    _, rec8 = section(mh, r"^V-eval8 판정")
    out["m4h_v432_pkg_ready"] = "package_ready: true" in rec8
    out["m4h_v432_audit_sound"] = "AUDIT SOUND" in rec8 or "적대적 감사 `SOUND`" in rec8
    out["m4h_v432_rec"] = rec8
    out["m4h_r9"] = bool(re.search(r"^###\s*병렬 강건성", rec, re.M))

    rp = read_text(REPORT)
    mo = re.search(r"^###\s+((\d+\.\d+)\s+한계[^\n]*)$", rp, re.M)
    if mo:
        out["rep_lim_sec"] = mo.group(2)
        out["rep_lim_anchor"] = gh_slug(mo.group(1))
    else:
        warn("limitations section not found in REPORT_M4_재설계.md")
        out.update(rep_lim_sec=None, rep_lim_anchor="")
    mo = re.search(r"^###\s+((\d+\.\d+)\s+용어)\s*$", rp, re.M)
    if mo:
        out["rep_term_sec"] = mo.group(2)
        out["rep_term_anchor"] = gh_slug(mo.group(1))
    else:
        warn("glossary section not found in REPORT_M4_재설계.md")
        out.update(rep_term_sec=None, rep_term_anchor="")
    # R5 recorded per-shot cost (the report marks its origin as unknown).
    mo = re.search(r"R5 기록값\s*\(\s*([0-9.]+)\s*[–-]\s*([0-9.]+)\s*ms", rp)
    out["r5_lo"], out["r5_hi"] = (mo.group(1), mo.group(2)) if mo else (None, None)
    if not mo:
        warn("R5 recorded per-shot cost not found in REPORT_M4_재설계.md")
    # Cross-check the decisions that can change the verdict against REPORT §7.1.
    _, judg = section(rp, r"^\d+\.\d+\s+판정\s*$")
    mo = re.search(r"실질적인 차이를 만드는 것은(.*?)이다\.", judg, re.S)
    if mo and out.get("dec_subst"):
        rep_set = set(re.findall(r"결정\s*(\d+)", mo.group(1)))
        if rep_set != set(out["dec_subst"].split(", ")):
            warn(f"decisions that can change the verdict differ: MILESTONE.md {out['dec_subst']} "
                 f"vs REPORT {sorted(rep_set)}")
    elif out.get("dec_subst"):
        warn("could not cross-check the substantive decisions against the REPORT verdict section")
    return out


def m4h_from_manifest(nums: dict, macros: dict):
    """('도달' | '미도달', crosscheck dict) if make_numbers.py filled the M4H macros, else (None, None).

    numbers_manifest.json records in its 'm4h' block whether the M4H macros were filled ('used')
    and the cross-check of paper/scripts/make_numbers.py (single verifier, parallel judge,
    MILESTONE_H.md final record).  Filled means: used is true, the three verdicts and the agreed
    verdict are one exact REACHED / NOT REACHED, and the MfourHVerdict macro prints the same.
    Contradictions raise InputError (README unchanged).
    """
    m = nums.get("m4h")
    if not isinstance(m, dict) or not m.get("used"):
        return None, None
    cc = m.get("crosscheck")
    if not isinstance(cc, dict):
        raise InputError("numbers_manifest.json: m4h.used is true but there is no crosscheck record")
    vals = [cc.get(k) for k in ("verdict", "single", "parallel", "milestone_record")]
    if (not all(isinstance(v, str) and re.fullmatch(r"NOT REACHED|REACHED", v) for v in vals)
            or len(set(vals)) != 1):
        raise InputError(f"numbers_manifest.json: M4H verdicts do not agree or are not final: {vals}")
    mv = (macros.get("MfourHVerdict") or {}).get("value")
    if mv != vals[0]:
        raise InputError(f"numbers_manifest.json: macro MfourHVerdict is {mv!r}, cross-check says {vals[0]!r}")
    return m4h_label(vals[0]), cc


def v43_from_manifest(nums: dict, macros: dict) -> dict | None:
    """Return the v43 gate dict if make_numbers.py filled the gated v4.3 macros, else None."""
    v = nums.get("v43")
    if not isinstance(v, dict) or not v.get("used"):
        return None
    vd = (macros.get("vfrVerdict") or {}).get("value")
    if vd != v.get("text_verdict") or vd != "REACHED (in-model, conditionally)":
        raise InputError(f"numbers_manifest.json: v43 verdict mismatch ({vd!r} vs {v.get('text_verdict')!r})")
    return v


def v432_from_manifest(nums: dict, macros: dict) -> dict | None:
    """Return the v432 gate dict if make_numbers.py filled the gated v4.3.2 macros, else None."""
    v = nums.get("v432")
    if not isinstance(v, dict) or not v.get("used"):
        return None
    vd = (macros.get("vfbVerdict") or {}).get("value")
    av = (macros.get("vfbAudVerdict") or {}).get("value")
    if vd != v.get("text_verdict") or vd != "REACHED (in-model, conditionally)":
        raise InputError(f"numbers_manifest.json: v432 verdict mismatch ({vd!r} vs {v.get('text_verdict')!r})")
    if av != v.get("audit_verdict") or av != "SOUND":
        raise InputError(f"numbers_manifest.json: v432 audit verdict mismatch ({av!r} vs {v.get('audit_verdict')!r})")
    return v


def fig_sort_key(name: str) -> tuple[int, str]:
    mo = re.match(r"^fig(\d+)_", name)
    return (int(mo.group(1)), name) if mo else (10**9, name)


# ---------------------------------------------------------------------------
# Korean figure titles and captions (templates; numbers only via placeholders)
# ---------------------------------------------------------------------------

FIG_KO = {
    "fig1_concept": (
        "개념: 동적 회로와 블라인드로 설계한 인증 절차",
        "(a) 제어 큐비트 하나를 재활용하는 반고전 위상 추정 회로입니다. 앞 {numMa}단계(a-단계)는 G의 배수를, "
        "뒤 {numMb}단계(b-단계)는 Q = [d]G의 배수를 같은 {numRegBits}큐비트 점 레지스터에 더합니다. "
        "단계마다 중간 측정, 피드포워드 위상 보정, 조건부 리셋을 씁니다. (b) 인증 절차입니다. KAT 관문, "
        "KAT 데이터로만 정한 샷 수, 블라인드로 설계한 표적 실행, 분석자의 규칙 S, 봉인 대응표를 가진 심판 순서로 "
        "이어집니다.",
    ),
    "fig2_resources": (
        "자원: CZ 수와 손익분기",
        "(a) 키당 회로의 CZ 수입니다. 원본은 {czPackage}개입니다(키 {numPackageKey}만). 판정 설계 "
        "L-direct는 {czLdirectMin}–{czLdirectMax}개입니다. 하드웨어 권고 설계 H-direct는 "
        "{czHdirectMin}–{czHdirectMax}개입니다. 빗금 친 L-merged는 회로에서 키가 드러나므로 판정에 쓰지 "
        "않습니다. (b) H-direct에 항등 CZ 쌍을 넣어 키울 때 규칙 R의 최악 키 N90입니다. K-median에서 "
        "N90 기준선({breakevenTargetLow}, {breakevenTargetHigh})과 만나는 CZ 수는 약 "
        "{breakevenKmedianLow}, {breakevenKmedianHigh}입니다. 이 손익분기는 규칙 S로 다시 계산하지 "
        "않았습니다.",
    ),
    "fig3_power": (
        "규칙 S의 검정력",
        "규칙 S로 정답 키가 인증될 확률을 키당 샷 수 N에 대해 그렸습니다. 굵은 선은 최악 키입니다. 가는 "
        "선은 키별 몬테카를로 점입니다. 최악 키 N90은 K-median에서 L-direct {nNinetyLdirectKmedian}, "
        "H-direct {nNinetyHdirectKmedian}입니다. K-layered에서는 L-direct {nNinetyLdirectKlayered}, "
        "H-direct {nNinetyHdirectKlayered}입니다. 모두 시뮬레이션 법칙에 맞춘 표본 내 값입니다. H-direct는 "
        "M4R 판정 대상이 아닙니다.",
    ),
    "fig4_margins": (
        "잡음 열화와 클래스 (ii) 여유",
        "모든 오류율을 K-median의 f배로 키울 때 키 {numKeys}개 중 가장 작은 클래스 (ii) 여유입니다. "
        "음수 구간(분홍)에서는 거짓 인증 상한이 성립하지 않습니다. L-direct의 동결 통계량은 "
        "×{facThree}까지 양수입니다. ×{facFour}에서는 키 {negKeysFrozenLdirectXFour}개의 여유가 "
        "음수입니다. 처음 제안한 통계량 g는 ×{facTwo}에서 이미 키 {negKeysSpecGLdirectXTwo}개의 여유가 "
        "음수입니다.",
    ),
    "fig5_campaign": (
        "캠페인 운용 특성과 QPU 예산",
        "(a) 표적 {numKeys}개가 모두 인증될 확률입니다. 등록된 L-direct 적응형 캠페인 v3는 K-median "
        "{pAllTenKmedian}, K-layered {pAllTenKlayered}입니다. 이 절차는 ×{facOnePtFive} 이상에서 인증 "
        "없이 멈춥니다. H-direct 고정 N = {numHDirectFixedNT} 계획은 ×{facOnePtFive}에서도 "
        "{hFixedXOnePtFive}입니다(키당 {hFixedTrials}회, 표적만, KAT 관문 제외). H-direct는 M4R 판정 "
        "대상이 아닙니다. (b) 캠페인 경로별 모형 QPU 시간입니다. 허용된 최악 경로는 기준 모형 "
        "{qpuWorstBase} s입니다. 비관 모형, PUB마다 sub-job 가정에서는 {qpuWorstPessPerPub} s입니다. "
        "{fig5_limit_sentence} job별 max_execution_time 상한은 그림에 없습니다.",
    ),
    "fig6_agreement": (
        "독립 재시뮬레이션: Aer 대 dmsim",
        "(a) Aer 데이터와 dmsim 정확 법칙에서 얻은 규칙 S 인증 확률의 차이입니다(L-direct). 캠페인 "
        "N = {nCampA}, {nCampB}(K-median)에서 차이는 각각 {aerMaxdPSixK}, {aerMaxdPEightK}입니다. 가파른 "
        "구간에서도 최대 {aerMaxdPSteepDirect}입니다(허용 {critGtol}). (b) 신호 비율 추정의 차이입니다. "
        "\\|Δη\\|는 V-eval2 자체 Aer, K-median에서 최대 {aerMaxdEtaOwn}입니다. 자체 Aer의 K-layered "
        "점은 이 값에 들지 않습니다. W6b 파일 전체에서는 최대 {aerMaxdEtaAllW}입니다. 두 시뮬레이터는 "
        "같은 잡음 모형 정의를 씁니다. 그래서 이 비교는 구현만 확인합니다.",
    ),
    "fig7_nulls": (
        "귀무 검정",
        "세 귀무(균일, 주변분포 곱, 다른 키 회로)에서 두 검정의 최대 로그 e-값을 문턱 {logThreshold} "
        "nats와 비교했습니다. 원은 독립성 검정이고, 네모는 최선의 틀린 키 쌍 검정입니다. 모든 행에서 둘 "
        "중 하나는 늘 문턱 아래였습니다. 거짓 인증은 V-eval2 {vevalNullTrialsTotal}회 중 "
        "{ev_vevalFalse}회, W6a {nullTrialsWSixA}회 중 {ev_w6aFalse}회입니다.",
    ),
    "fig8_reeval": (
        "공개 소형 키 주장 재평가 (후속 연구 F1)",
        "다른 연구의 공개 데이터와 코드를 다시 분석한 결과입니다(그들의 코드는 텍스트로만 읽고 실행하지 "
        "않았습니다). (a) 키 정보가 없는 데이터(균일 결과, 관측 주변분포 안의 치환, 키 무작위화 귀무, 키와 "
        "무관한 공통 복사 잡음)에서 각 주장의 성공 기준이 통과할 확률입니다. 음영은 우리 기준(주장당 "
        "{critFbound} 이하)이고, 실선은 규칙 S의 키당 상한 {boundPerKey}입니다(클래스 (i)/(ii)에서만 "
        "성립). 균일 결과에서 Tippeconnic의 상위 {apxTippTopK}개 기준은 {apxTippFivePassUnif}, Lelli의 "
        "{icLelliBitsHi}비트 실행 기준은 {apxLelliPassSeventeen}의 확률로 통과합니다. TEYGU의 전체 정답은 "
        "균일 결과에서 나오지 않지만, 공개 요약으로 얻을 수 있는 가장 작은 p 값은 {apxTeyguRandP}입니다. "
        "마지막 행은 KAT 관문이 없는 규칙 S형 검정도 같은 복사 잡음에서 틀린 키를 {apxGeoRuleSCopy}의 "
        "확률로 인증함을 보입니다(생산자 값 {apxGeoRuleSCopyProd}). (b) 공개 데이터에서 키 정보를 찾는 "
        "검정의 순열 p 값입니다. Tippeconnic은 {apxTippBitsLo}비트 {apxTippFivePerm}, {apxTippBitsHi}비트 "
        "{apxTippSixPerm}입니다. IBM 하드웨어 데이터에서는 참 키 방향의 신호를 찾지 못했습니다. ibm_fez "
        "실행 하나는 두 레지스터가 의존하지만 가장 잘 맞는 키가 참 키가 아닙니다. Quantinuum H2-1E 자료는 "
        "에뮬레이터 출력입니다. Lelli와 TEYGU는 샷 단위 데이터를 공개하지 않아 신호 유무를 판단할 수 "
        "없습니다. 채운 표시는 검증자(V-F1, V-F1b), 빈 표시는 생산자 값입니다.",
    ),
    "fig9_kfgap": (
        "키 무관 의존 스트레스 (캠페인 v4)",
        "동결한 캠페인 v4 개정 {rhRevOne}(H-direct, N_T = {vFourTargetShots})에 키와 무관한 잡음을 넣고, "
        "캠페인이 거짓 인증을 보고할 확률을 그렸습니다. (a) 모든 PUB에 걸리는 공통 복사 잡음(K-median)입니다. "
        "KAT 관문이 없으면 이 확률이 최대 {apxKfNoKatMax}까지 오릅니다. 동결 v4와 v4 + KF-G "
        "(α_KF = {apxKfAlphaKF})는 거짓 인증을 보고하지 않았습니다. (b) 모든 PUB에 걸리는 구성한 기록 "
        "사상입니다. 찾은 최악 칸(K-good, 세기 {apxKfWorstEps})에서 동결 v4는 캠페인 {apxKfWorstTrials}회 "
        "중 {apxKfWorstFc}회({apxKfWorstPct}) 거짓 인증을 보고했고, KF-G를 더하면 보고하지 않았습니다. "
        "(c) 표적 회로에만 걸리는 잡음입니다. 세기 {apxKfTgtEps}에서 이미 v4와 v4 + KF-G 모두 캠페인 "
        "{apxKfTgtTrials}회 중 {apxKfTgtFc}회 거짓 인증을 보고했습니다. 프레임 검사(채택하지 않음)는 이를 "
        "막지만, 회로에 묶인 반례를 캠페인의 최대 {apxKfCTwoFramePct}에서 통과시킵니다. 점선은 V-proof2의 "
        "캠페인 상한 {apxKfCampBound}이며 클래스 (i)/(ii)에만 해당합니다. 잡음 형태는 가정이고 일부는 "
        "관문을 피하도록 구성했습니다. 하드웨어 근거는 없습니다. v4.1 자체는 그리지 않았습니다.",
    ),
    "fig10_stress_v41": (
        "키 무관 스트레스 비교: v4 개정 {rhRevOne} 대 v4.1",
        "캠페인 v4 개정 {rhRevOne}과 v4.1(KF-G 및 Job B 무작위 PUB 순서 적용)의 스트레스 지점 "
        "{sfvPoints}개별 거짓 인증 비율(생산자 시뮬레이션, {sfvConfLevel} Wilson 구간, 회색 눈금은 "
        "관문 전 규칙 S 단독)입니다. (a) 모든 PUB에 같은 키 무관 사상이 걸릴 때 개정 {rhRevOne}은 "
        "지점 {sfvLeakPoints}개에서 누설했으나(최악 {sfvMulT}회 중 {sfvMulRevOne}회, 규칙 S 단독 "
        "{sfvMulRaw}회), v4.1은 {sfvMulVFourOne}회로 차단했습니다. (b) Job B 특정 슬롯에 묶인 잡음은 "
        "개정 {rhRevOne} {sfvSlotRevOne}/{sfvSlotT}에서 v4.1 {sfvSlotVFourOne}/{sfvSlotT}로 줄었으나 "
        "완전히 사라지지는 않습니다. (c) 표적 회로에만 걸리는 잡음은 둘 다 {sfvTgtVFourOne}/{sfvTgtT}로 "
        "어느 관문도 보지 못합니다. 독립 H8 검증(V-eval4)도 시나리오 {vfoHEightScen}개·{vfoHEightCamp}캠페인에서 "
        "개정 {rhRevOne} {vfoRevOneFalse}건, v4.1 {vfoHEightFalse}건을 확인했습니다.",
    ),
    "fig11_budget": (
        "허용 경로별 하드 QPU 예산 상한 합",
        "허용된 경로별 job `max_execution_time` 상한 합입니다. 캠페인 v4.1은 보정 사전 job을 캠페인 "
        "밖으로 셀 때만 한도 {bgtLimit} s 안이며, 포함하면 {bgtVFourOnePre} s가 됩니다. v4.2 초안 상한"
        "(변형 S; 이후 v4.2·동결 v4.3에 반영)은 탐침·사전 job({vfrHFourPreCap} s)·Job A·Job B를 모두 "
        "한도 {bgtLimit} s 안에 넣어 허용 경로군 {bgtDraftPaths}개 최악 상한 합 {bgtDraftWorstCap} s"
        "(P2 예비 포함 {bgtDraftWorstReserve} s, 손익분기 {bgtDraftBreakEven} ms/샷)를 만족합니다. "
        "점선은 한도 {bgtLimit} s와 허용량 {bgtAllow} s입니다.",
    ),
    "fig12_v43_robustness": (
        "캠페인 v4.2 대 동결 v4.3 H3 성능 및 R9 모형 밖 강건성",
        "모두 독립 검증자(checker)가 확인한 시뮬레이션 결과입니다. (a) 등록 절차 전체에서 표적 "
        "{numKeys}개 모두 정답 인증·거짓 인증 없음 확률을 v4.2(V-eval5, {vftTrialsAll}캠페인)와 동결 "
        "v4.3(V-eval6, {vfrHThreeTrialsAll}캠페인)으로 비교했습니다. 결정 H-D8의 탐침 규칙 F8 재보정으로 "
        "K-median ×{facOnePtFive}가 {vftXP}에서 {vfrHThreeXP}로 회복되었고(기준 {hThreeXOnePtFive}), "
        "K-median({vftKmedP} → {vfrHThreeKmedP}, 기준 {hThreeKmedian})·K-layered({vftKlayP} → "
        "{vfrHThreeKlayP}, 기준 {hThreeKlayered}) 모두 기준을 넘겼으며 거짓 인증은 {vfrHThreeFalse}건입니다. "
        "(b) SPEC 모형 밖 R9 강건성(`REPORT_R9.md`)입니다. 상단은 장치 편차(공유 일별 인자 배치 선택 "
        "H9s {rnrHetHNineSChk} [{rnrHetHNineSCiLo}, {rnrHetHNineSCiHi}], 무작위 일별 H8 "
        "{rnrHetHEightChk} [{rnrHetHEightCiLo}, {rnrHetHEightCiHi}]), 크로스토크(개연적 f_eq = "
        "{rnrXtPlausFeq}에서 ×{facOnePtFive} {rnrXtPlausXChk}, 비관 f_eq = {rnrXtPessFeq}에서 "
        "{rnrXtPessX}), 결맞음 CP+ 절벽(φ = {rnrCohCpPlusPFiftyLo}–{rnrCohCpPlusPFiftyHi} rad)이며 "
        "모두 거짓 인증 없음(안전 실패)입니다. 하단은 드리프트 예외인 Job B 단일 PUB 판독 판별기 고장"
        "(e01 ≥ {rnrDrfEThr})으로, 중복 키 차단 적용 전 v4.1({rnrDrfEFiveVFourOnePct} / "
        "{rnrDrfESixVFourOnePct} / {rnrDrfESevenVFourOnePct}) 대비 v4.2·v4.3에서 "
        "{rnrDrfEFiveVFourTwoPct} / {rnrDrfESixVFourTwoPct} / {rnrDrfESevenVFourTwoPct}로 크게 줄지만 "
        "잔여 거짓 인증이 남습니다. 별표는 검증자가 `PARTLY CONFIRMED`로 판정한 트랙입니다.",
    ),
}


# ---------------------------------------------------------------------------
# Block assembly
# ---------------------------------------------------------------------------

def evidence_extras(macros: dict, info: dict, m4h_verdict, figs: dict) -> dict:
    ex: dict = {}

    def src_n(name: str, pattern: str):
        m = macros.get(name)
        mo = re.search(pattern, m.get("source", "")) if m else None
        return fmt_int(mo.group(1)) if mo else None

    # Shot counts at which verifier values were taken, from the macros' recorded key paths.
    ex["nD"] = src_n("vevalMinPSixK", r"fixed > (\d+) > min_p")
    ex["nS"] = src_n("vevalMinPFiveK", r"fixed > (\d+) > min_p")
    ex["nCampA"] = src_n("aerMaxdPSixK", r"max_abs_dP > (\d+)")
    ex["nCampB"] = src_n("aerMaxdPEightK", r"max_abs_dP > (\d+)")
    ex["nTwentyK"] = src_n("maxExecJobBTwentyK", r"by_N_T > (\d+)")
    # Overheads per sub-job behind the per-shot cost thresholds (key names end in _<n>s).
    ovh = [src_n(n, r"_(\d+)s\s*$") for n in ("perShotThrOneTwoS", "perShotThrPubTwoS",
                                               "perShotThrOneFiveS", "perShotThrPubFiveS")]
    if ovh[0] != ovh[1] or ovh[2] != ovh[3]:
        warn(f"per-shot threshold macros disagree on the overhead: {ovh}")
    ex["ovhA"], ex["ovhB"] = ovh[0], ovh[2]

    # H-direct fixed-N value at x1.5: 3 decimals and the trial count stored next to it.
    v = num(macros, "pAllTenFixedHdirectKmedianXOnePtFive")
    ex["hFixedXOnePtFive"] = f"{v:.3f}" if v is not None else None
    tr = source_dig(macros, "pAllTenFixedHdirectKmedianXOnePtFive", "trials")
    ex["hFixedTrials"] = fmt_int(tr) if isinstance(tr, int) and not isinstance(tr, bool) else None

    # V-eval2 false certifications: sum of the three null-family macros.
    parts = [macros.get(n, {}).get("value") for n in
             ("vevalNullUniformFalse", "vevalNullProductFalse", "vevalNullOtherkeyFalse")]
    ex["ev_vevalFalse"] = fmt_int(sum(parts)) if all(isinstance(p, int) for p in parts) else None

    # W6a null tests: aggregate false certifications from the evidence files.
    files = sorted(glob.glob(str(R6 / "w6_rigorous" / "out" / "s6_nulls_N*.json")))
    false_sum, trial_sum, ok = 0, 0, bool(files)
    for f in files:
        try:
            summ = read_json(Path(f))["summary"]
            for fam in ("uniform", "product_of_marginals", "other_key_circuit"):
                false_sum += int(summ[fam]["false_cert"])
                trial_sum += int(summ[fam]["trials"])
        except (KeyError, TypeError, ValueError, OSError) as exc:
            warn(f"W6a null summary unreadable in {f}: {exc}")
            ok = False
    ex["ev_w6aFalse"] = fmt_int(false_sum) if ok else None
    m = macros.get("nullTrialsWSixA")
    if ok and m and m.get("value") is not None and int(m["value"]) != trial_sum:
        warn(f"W6a null trials differ: macro {m['value']} vs evidence {trial_sum}")

    ex.update(info)

    # Figure numbers as rendered (numerical order fig1..fig12).
    fig_no = {name: i for i, name in enumerate(sorted(figs, key=fig_sort_key), start=1)}
    ex["fig_campaign"] = fmt_int(fig_no.get("fig5_campaign"))

    # M4H values come only from the gated MfourH* and vfr* macros (filled by make_numbers.py from
    # agreed final verdicts); nothing unverified is read here.
    if m4h_verdict:
        ex["m4h_verdict"] = m4h_verdict
    return ex


def build_block(ctx: Ctx, figs: dict, figs_path: Path, nums_path: Path, date: str,
                v3_path: Path, n_macros: int, v43_ready: bool = False,
                v432_ready: bool = False) -> str:
    t = ctx.t
    ex = ctx.extras
    mac = ctx.macros
    final = bool(ex.get("m4h_verdict"))
    L: list[str] = [BEGIN,
                    "<!-- 이 블록은 tools/update_readme.py가 만듭니다. 직접 고치지 말고 스크립트를 다시 실행하십시오. -->",
                    "",
                    "## 연구 결과",
                    "",
                    "> 모든 결과는 가정한 잡음 모형의 시뮬레이션입니다. 하드웨어에서 실행한 것은 없습니다. "
                    "회로는 하드웨어 벤치마크이며, 암호 해독이 아닙니다.",
                    "",
                    "### 한눈에 보기",
                    ""]
    fp = ctx.value("numFieldP")
    field = f"E(F{fp.translate(_SUB)})" if fp.isdigit() and not ctx.audit else t("E(F_{numFieldP})")
    L.append(t("대상은 {field}의 소형 ECDLP입니다(군의 위수 r = {numGroupOrder}, 키 d {numKeys}개).",
               field=field))
    L.append("")
    if ex.get("m4r_verdict") == "도달":
        L.append(t("- **M4R 도달 (시뮬레이션).** 판정 대상 설계는 {m4r_design}입니다. 기준 {m4r_crit} "
                   "{m4r_crit_n}개를 모두 충족했습니다. {m4r_iter}차 반복에서 독립 검증으로 판정했습니다"
                   "(검증자 {m4r_verifier}, {m4r_date})."))
    else:
        L.append(t("- **M4R: {m4r_verdict}.** 자세한 판정은 MILESTONE.md를 보십시오."))

    # M4H approval status, read from MILESTONE_H.md.
    if ex.get("m4h_auto") and ex.get("m4h_post_pending"):
        m4h_auto = "기준과 결정은 자동승인으로 정했습니다. 사용자의 사후 확인은 아직 없습니다."
    elif ex.get("m4h_auto"):
        warn("could not confirm the user-confirmation status of the M4H decisions")
        m4h_auto = "기준과 결정은 자동승인으로 정했습니다. 확인 상태는 MILESTONE_H.md를 보십시오."
    else:
        warn("could not confirm how the M4H criteria were approved")
        m4h_auto = "기준과 결정의 승인 상태는 MILESTONE_H.md를 보십시오."
    if v432_ready:
        L.append(t("- **M4H 최신 판정 — 최종 동결 캠페인 v4.3.2 모형 안 조건부 도달 (`V-eval8`, `package_ready: true`, "
                   "`AUDIT {vfbAudVerdict}`, 시뮬레이션).** 최종 동결 등록 `w17_campaign_v4_3_2/campaign_v4_3_2.json`"
                   "(sha256 `{vfbShaShort}…{vfbShaTail}`, 총 {vfbPins}핀, 단일 `USER_PACKAGE` {vfbPkgFiles}파일 "
                   "`tree_digest = {vfbPkgDigestShort}…`, 이론 보충 `THEOREM_v4_3_2.md` sha256 `{vfbThmShaShort}…`)이 "
                   "독립 재검증 **V-eval8**에서 기준 {m4h_crit} 전원 충족, 소박한 운영자 리허설 `{vfbRehVerdict}`"
                   "(Blocker {vfbRehBlockers} / Major {vfbRehMajors} / Nit {vfbRehNits} / 추측 {vfbRehGuesses}건, "
                   "의무 리허설 {vfbRehBranchesOk}/{vfbRehBranchesTot}분기 `B01–B44`·`package_all` "
                   "{vfbRehPkgOk}/{vfbRehPkgTot} `ok: true`), 세 렌즈 적대적 감사 **`{vfbAudVerdict}`**"
                   "(Blocker {vfbAudBlockers} / Major {vfbAudMajors} / Nit {vfbAudNits}, 직전 V-eval7 지적 "
                   "{vfbAudClosedOk}/{vfbAudClosedTot} 전수 해소)으로 **`{vfbVerdict}`** 판정을 받았습니다"
                   "(IBM 제출 {vfbIbmSub}건). 단, 이는 가정 잡음 모형 안의 시뮬레이션 증명이며, 실제 IBM 장치 성공이나 "
                   "사용자 전용 준비(runtime `{vfbRuntimePin}` 설치·자격 증명·저장소 밖 재블라인드·공개 기록·제출) 완료를 "
                   "뜻하지는 않습니다. {m4h_auto}", m4h_auto=m4h_auto))
        L.append(t("- **M4H 개정 이력 (rev {MfourHCampaignRev} → v4.1 → v4.2 → v4.3 → v4.3.1 → v4.3.2).** "
                   "캠페인 v4 개정 {MfourHCampaignRev}(`{MfourHCampaignShaShort}…`, V-eval3 도달)은 공통 키 무관 "
                   "잡음 누설({vfoHEightCamp}캠페인 중 {vfoRevOneFalse}건)로 대체되었고, v4.1(`{vfoShaShort}…`, "
                   "V-eval4 조건부 충족)은 `{fblModel}` 평가에서 하드웨어 패키지가 **{fblPackageVerdict}**였습니다. "
                   "이어진 v4.2(`{vftShaShort}…`)는 V-eval5에서 **미도달**했습니다(미보정 탐침 규칙 F8로 "
                   "K-median ×{facOnePtFive}가 {vftXP}로 하락, 바이트코드 우회 및 멈춘 시도 σ 누설, 패키지 결함 "
                   "{vftBlockers}건 P1–P6·운영자 추측 {vftGuesses}건 G1–G8). 결정 H-D8의 v4.3(`{vfrShaShort}…`, "
                   "{vfrPins}핀·{vfrPkgFiles}파일)은 V-eval6에서 기준 완화 없이 모형 안 조건부 도달·`package_ready: true`를 "
                   "이뤘으나 감사 `{vfrAudVerdict}`(Major {vfrAudMajors}건·`H4-F1`)가 남았습니다. 결정 H-D8a의 "
                   "v4.3.1(`{vfaShaShort}…`, {vfaPins}핀·{vfaPkgFiles}파일)은 V-eval7에서 `H4-F1` "
                   "{vfaHFourFOneCases}/{vfaHFourFOneCases}·`prejob_v431.py` {vfaPreParityN}회 패리티 "
                   "{vfaPreParityDiffs}차이·`L2-M2`를 확인한 한편, 감사가 실제 결함 {vfaAudMajors}건"
                   "(`V7-L2-M1` fail-open `export_check`, `V7-L3-M1` 동결 전 V-eval7 과거형 서술)을 적발했습니다. "
                   "결정 H-D8b의 최종 동결 v4.3.2(`{vfbShaShort}…`)는 앞선 디렉터리를 불변 보존한 채 V-eval7 지적 "
                   "{vfbAudClosedOk}/{vfbAudClosedTot}을 전수 해소해 V-eval8 `AUDIT {vfbAudVerdict}`에 도달했습니다."))
        L.append(t("- **고해상도 H7+ 독립 검증 (`v_h7plus_check`: {vhpVerdict}) 및 R9 모형 밖 강건성 (`REPORT_R9.md`).** "
                   "`v_h7plus_check`는 {vhpCfgN}구성({vhpCfgShotsM}M Aer 샷)에서 `|Δη| ≤ {vhpMaxdEta}`, 가파른 "
                   "{vhpPtsN}점에서 `|ΔP| ≤ {vhpMaxdP}`, N = {numHDirectFixedNT}에서 `|ΔP| = {vhpNEightdP}`, "
                   "사전 job 문턱 {vhpPreLeak}/{vhpPreQZero}/{vhpPreQOne} 정확 일치를 확인했습니다(생산자 부차 결론 "
                   "F3는 비확인). R9 독립 검증은 결맞음(`PARTLY CONFIRMED`), 크로스토크(`CONFIRMED`), 장치 편차"
                   "(`PARTLY CONFIRMED`) 실패가 모두 거짓 인증 없는 안전 실패임을 보이고, 모형 기반 Heron r2 첫 시도 "
                   "성공률을 선별일 {rnrHeronGoodLoNum}–{rnrHeronGoodHi}·통상 비선별일 "
                   "{rnrHeronTypLoNum}–{rnrHeronTypHi}·악조건일 <{rnrHeronAdvLoNum}–{rnrHeronAdvHi}로 추정합니다. "
                   "예외로 Job B 단일 PUB 판독 판별기 고장(e01 ≥ {rnrDrfEThr})은 중복 키 차단 후에도 "
                   "{rnrDrfESixVFourTwoPct}–{rnrDrfESevenVFourTwoPct} 잔여 거짓 인증을 남기며, 표적 전용 키 무관 "
                   "잡음({vfrHEightTgtMirrorFc}/{vfrHEightTgtMirrorT}, 결합 무작위화 p ≤ {thqReadThr} 기준 "
                   "{vfrHEightTgtMirrorJFc})과 함께 알려진 한계로 기록합니다."))
        L.append(t("- **교차 모델 AI 검증 계보.** v4.2까지 생산과 검증은 {vfrAuthorModel} 별도 세션들이 맡았고"
                   "(v4.1에 {fblModel} 읽기 전용 평가), {vfrDate} 주간 한도 도달 이후 {vfrVerifierModel}가 "
                   "인수인계받아 v4.3·V-eval6·`v_h7plus_check`·R9 마무리·v4.3.1·V-eval7·v4.3.2·V-eval8을 "
                   "완료했습니다(v4.3–v4.3.2에 대한 {fblModel} 재검토와 사람 검토는 없음)."))
        L.append(t("- **H-direct의 위치.** H-direct는 M4R 판정 대상이 아닙니다. M4H에서 치환표 열쇠 "
                   "컴파일러로 다시 컴파일했고(기준 H1), 규칙 S 아래의 Aer 재시뮬레이션(H7·`v_h7plus_check`)과 "
                   "등록 절차 전체의 끝에서 끝까지 성능(H3)을 판정했습니다."))
    elif v43_ready:
        L.append(t("- **M4H 최신 판정 — 캠페인 v4.3 모형 안 조건부 도달 (`V-eval6`, `package_ready: true`, 시뮬레이션).** "
                   "동결 등록 `w15_campaign_v4_3/campaign_v4_3.json`(sha256 `{vfrShaShort}…{vfrShaTail}`, "
                   "총 {vfrPins}핀, 단일 `USER_PACKAGE` {vfrPkgFiles}파일, 이론 보충 `THEOREM_v4_3.md` sha256 "
                   "`{vfrThmShaShort}…`)이 독립 {vfrParts}개 파트 재검증 **V-eval6**에서 기준 {m4h_crit} 전원 충족, "
                   "소박한 운영자 리허설 `{vfrRehVerdict}`(추측 {vfrRehGuesses}건, 의무 리허설 "
                   "{vfrRehBranchesOk}/{vfrRehBranchesTot}), 세 렌즈 적대적 감사 `{vfrAudVerdict}`"
                   "(Blocker {vfrAudBlockers}, 비차단 Major {vfrAudMajors}건 중 `MILESTONE_H.md` 갱신 후 "
                   "{vfrAudMajorsOpen}건 남음)으로 **`{vfrVerdict}`** 판정을 받았습니다(IBM 제출 {vfrIbmSub}건). "
                   "단, 이는 가정 잡음 모형 안의 시뮬레이션 증명이며, 실제 IBM 장치 성공이나 사용자 전용 준비"
                   "(runtime `{vfrRuntimePin}` 설치·자격 증명·저장소 밖 재블라인드·공개 기록·제출) 완료를 뜻하지는 "
                   "않습니다. {m4h_auto}", m4h_auto=m4h_auto))
        L.append(t("- **M4H 개정 이력 (rev {MfourHCampaignRev} → v4.1 → v4.2 → v4.3).** "
                   "캠페인 v4 개정 {MfourHCampaignRev}(`{MfourHCampaignShaShort}…`, V-eval3 도달)은 공통 키 무관 "
                   "잡음 누설({vfoHEightCamp}캠페인 중 {vfoRevOneFalse}건)로 대체되었고, v4.1(`{vfoShaShort}…`, "
                   "V-eval4 조건부 충족)은 `{fblModel}` 평가에서 하드웨어 패키지가 **{fblPackageVerdict}**였습니다. "
                   "이어진 v4.2(`{vftShaShort}…`)는 V-eval5에서 **미도달**했습니다(미보정 탐침 규칙 F8로 "
                   "K-median ×{facOnePtFive}가 {vftXP}로 하락, 바이트코드 우회 및 멈춘 시도 σ 누설, 패키지 결함 "
                   "{vftBlockers}건 P1–P6·운영자 추측 {vftGuesses}건 G1–G8). 결정 H-D8은 기준 완화 없이 이 결함만 "
                   "닫아 v4.3에서 해소했습니다."))
        L.append(t("- **고해상도 H7+ 독립 검증 (`v_h7plus_check`: {vhpVerdict}) 및 R9 모형 밖 강건성 (`REPORT_R9.md`).** "
                   "`v_h7plus_check`는 {vhpCfgN}구성({vhpCfgShotsM}M Aer 샷)에서 `|Δη| ≤ {vhpMaxdEta}`, 가파른 "
                   "{vhpPtsN}점에서 `|ΔP| ≤ {vhpMaxdP}`, N = {numHDirectFixedNT}에서 `|ΔP| = {vhpNEightdP}`, "
                   "사전 job 문턱 {vhpPreLeak}/{vhpPreQZero}/{vhpPreQOne} 정확 일치를 확인했습니다(생산자 부차 결론 "
                   "F3는 비확인). R9 독립 검증은 결맞음(`PARTLY CONFIRMED`), 크로스토크(`CONFIRMED`), 장치 편차"
                   "(`PARTLY CONFIRMED`) 실패가 모두 거짓 인증 없는 안전 실패임을 보이고, 모형 기반 Heron r2 첫 시도 "
                   "성공률을 선별일 {rnrHeronGoodLoNum}–{rnrHeronGoodHi}·통상 비선별일 "
                   "{rnrHeronTypLoNum}–{rnrHeronTypHi}·악조건일 <{rnrHeronAdvLoNum}–{rnrHeronAdvHi}로 추정합니다. "
                   "예외로 Job B 단일 PUB 판독 판별기 고장(e01 ≥ {rnrDrfEThr})은 중복 키 차단 후에도 "
                   "{rnrDrfESixVFourTwoPct}–{rnrDrfESevenVFourTwoPct} 잔여 거짓 인증을 남기며, 표적 전용 키 무관 "
                   "잡음({vfrHEightTgtMirrorFc}/{vfrHEightTgtMirrorT}, 결합 무작위화 p ≤ {thqReadThr} 기준 "
                   "{vfrHEightTgtMirrorJFc})과 함께 알려진 한계로 기록합니다."))
        L.append(t("- **교차 모델 AI 검증 계보.** v4.2까지 생산과 검증은 {vfrAuthorModel} 별도 세션들이 맡았고"
                   "(v4.1에 {fblModel} 읽기 전용 평가), {vfrDate} 주간 한도 도달 이후 {vfrVerifierModel}가 "
                   "인수인계받아 v4.3 통합·동결·V-eval6·`v_h7plus_check`·R9 마무리를 완료했습니다(v4.3에 대한 "
                   "{fblModel} 재검토와 사람 검토는 없음)."))
        L.append(t("- **H-direct의 위치.** H-direct는 M4R 판정 대상이 아닙니다. M4H에서 치환표 열쇠 "
                   "컴파일러로 다시 컴파일했고(기준 H1), 규칙 S 아래의 Aer 재시뮬레이션(H7·`v_h7plus_check`)과 "
                   "등록 절차 전체의 끝에서 끝까지 성능(H3)을 판정했습니다."))
    elif final:
        met = (t("기준 {m4h_crit} {m4h_crit_n}개를 모두 충족했습니다") if ex.get("m4h_verdict") == "도달"
               else t("기준 {m4h_crit} {m4h_crit_n}개 가운데 충족하지 못한 기준이 있습니다(MILESTONE_H.md 참조)"))
        L.append(t("- **M4H 판정: 기준 {m4h_verdict}, 가정 잡음 모형 안에서 조건부 (시뮬레이션).** M4H는 하드웨어 실행 준비가 "
                   "시뮬레이션에서 증명되었는지를 판정합니다. 이 판정은 하드웨어 실행 준비가 끝났다는 뜻이 아닙니다: "
                   "사용자가 요청한 Fable 최종 평가는 근거가 '모형 안에서 조건부로 기준 충족'까지만 뒷받침한다고 했고, "
                   "하드웨어 실행 패키지는 동결 등록과 맞지 않아 NOT SOUND로 평가했습니다(결정 H-D7의 다음 캠페인 개정에서 고치는 중). "
                   "아래 수치의 판정 대상은 캠페인 v4 개정 {MfourHCampaignRev}"
                   "(등록 파일 sha256 `{MfourHCampaignShaShort}…`)이고, 주 설계는 {m4h_design}, 고정 N_T = "
                   "{m4h_nt}입니다. {met}. 단일 검증자(V-eval3)와 병렬 "
                   "판정(기준별 검증자와 판정자)이 같은 결론을 냈고, MILESTONE_H.md의 최종 판정 기록도 "
                   "같습니다. 수치는 세 기록이 일치할 때만 채워지는 논문 매크로에서 가져옵니다. {m4h_auto}",
                   m4h_auto=m4h_auto, met=met))
        cond = ("- **M4H의 조건과 남은 일.** H5(키당 거짓 인증 상한)는 가정 (C_τ) 아래에서만 성립하고, "
                "하드웨어 법칙이 이 가정을 따르는지는 보이지 않았습니다. H8은 제출 전에 변환(ISA) 회로 감사와 "
                "CZ 수 확인을 실제로 할 때만 성립합니다. 표적 회로에만 걸리는 키 무관 잡음(구성한 시뮬레이션 "
                "법칙)은 v4와 v4.1의 어느 관문도 막지 못합니다.")
        if ex.get("m4h_review_pending"):
            cond += " 사용자가 요청한 최종 판정과 수식의 추가 평가는 아직 하지 않았습니다."
        L.append(cond)
        if ex.get("m4h_hd6"):
            L.append("- **캠페인 v4.1 (결정 H-D6).** 키 무관 의존 위험 조사 뒤에 KF-G 관문, Job B의 PUB 순서 "
                     "무작위화, 캠페인 전 보정 job, 하드웨어 패키지 수정을 채택했고, 프레임 검사는 채택하지 "
                     "않았습니다. 판정자 V-eval4는 v4.1(등록 sha256 `ef50bd3b…`)에서 H1–H8을 조건 C1–C7 아래 충족으로 "
                     "판정했습니다. H4는 보정 사전 job을 캠페인 밖으로 셀 때만 한도 안이고, "
                     "v4.1 정리 문서(H-D6의 마지막 항목)는 자동 모드 안전 분류기가 작성을 거부해 없습니다. "
                     "결정 H-D7이 운영 스크립트 정렬, 사전 job을 하드 상한 안에 넣는 상한 재계산, "
                     "중복 키 차단과 무작위화 통계량을 다룹니다. 자세한 수치는 MILESTONE_H.md에 있습니다.")
        L.append(t("- **H-direct의 위치.** H-direct는 M4R 판정 대상이 아닙니다. M4H에서 치환표 열쇠 "
                   "컴파일러로 다시 컴파일했고(기준 H1), 규칙 S 아래의 Aer 재시뮬레이션(H7)과 등록 절차 전체의 "
                   "끝에서 끝까지 성능(H3)을 판정했습니다. 결과는 위 M4H 최종 판정입니다."))
    else:
        L.append(t("- **M4H 진행 중.** M4H는 하드웨어 실행 준비가 시뮬레이션에서 증명되었는지를 판정합니다. "
                   "주 설계는 {m4h_design}, 고정 N_T = {m4h_nt}입니다. 기준은 {m4h_crit} {m4h_crit_n}개입니다. "
                   "{m4h_auto} 아직 최종 판정이 없습니다. 진행 중인 중간 결과는 여기에 싣지 않습니다.",
                   m4h_auto=m4h_auto))
        L.append(t("- **H-direct의 위치.** H-direct는 M4R 판정 대상이 아닙니다. 규칙 S 기준의 Aer "
                   "재시뮬레이션이 없습니다(해석 결정 {dec_hd}). 기준 {m4r_crit}의 독립 검증도 없습니다. "
                   "규칙 S 아래의 독립 검증은 M4H에서 진행 중입니다."))
    L.append(t("- **공개 소형 키 주장 재평가 (후속 연구 F1).** 공개 코드와 데이터로 주장 {icReevalClaims}개"
               "(출처 {icReevalSources}곳)를 다시 평가했습니다. 우리 기준(미리 정한 검정, 주장당 거짓 인증 확률 "
               "{icReevalTarget} 이하)으로 인증되는 키는 없습니다. 주장 {icReevalConstD}개에서는 회로 상수가 "
               "키(이산로그)에서 계산됩니다. 공개된 하드웨어 샷 데이터에서는 키 정보를 찾지 못했고, Lelli와 "
               "TEYGU는 샷 단위 데이터를 공개하지 않았습니다. 이것은 공개 코드와 데이터에 대한 사실이며, "
               "하드웨어 실행이 실패했다는 뜻은 아닙니다. 해석은 논문에서 우리 해석으로 표시했습니다."))
    if final:
        blind_v4 = ("캠페인 v4는 표적 데이터 전에 동결했고, 분석 도구는 허용 목록 파일만 있는 빈 디렉터리에서 "
                    "돌았습니다(기준 H6). 역할 분리는 아직 없습니다.")
    else:
        blind_v4 = "실제 블라인드는 분석자 격리가 필요하며 캠페인 v4에서 구현합니다."
    L += [
        "- **원본 패키지 대비 핵심 변화.**",
        t("  - 같은 키(d\\* = {numPackageKey}) 회로의 CZ 수: 원본 {czPackage}개 → L-direct "
          "{czLdirectRefKey}개(원본의 약 {czReductionFactor}분의 1) → H-direct {czHdirectRefKey}개."),
        t("  - 원본 회로의 신호 비율 η는 R1의 잡음 설정 {numROneSettings}개 모두에서 {etaPackageMax} "
          "이하였습니다. 이 수준에서는 예산 안에 인증할 수 없었습니다."),
        t("  - 재설계 회로(L-direct)를 K-median 잡음, 키당 {nD}샷으로 시뮬레이션했습니다. 키별 인증 확률 "
          "추정값의 최솟값은 {vevalMinPSixK}입니다(키 {numKeys}개, 키당 {vevalTrialsPerKey}회 몬테카를로)."),
        "  - 거짓 인증 상한을 대표본 근사(규칙 R)에서 유한표본 증명(규칙 S)으로 바꿨습니다.",
        "  - 블라인드로 설계한 절차(KAT 관문, 카나리아, 봉인 대응표를 가진 심판)를 캠페인 v3로 사전 "
        "등록했습니다. " + blind_v4,
        "",
    ]

    # ---- glossary
    rp = rel(REPORT)
    term_link = f"{rp}#{ex.get('rep_term_anchor', '')}" if ex.get("rep_term_anchor") else rp
    L += [
        "### 용어",
        "",
        "- **L-direct, H-direct**: 재설계 회로입니다. L-direct는 M4R 판정 대상입니다. H-direct는 a-단계 "
        "블록이 도달 가능한 입력에서만 정확합니다. CZ가 더 적고 잡음 여유가 커서 보고서가 하드웨어에 "
        "권합니다.",
        t("- **T5, ({numMa},{numMb})**: T5는 제어 큐비트가 가운데에 있는 {numPhysQubits}큐비트 T자형 "
          "레이아웃입니다. ({numMa},{numMb})는 a-단계와 b-단계의 수입니다."),
        t("- **K-median, K-layered, ×f**: 가정 잡음 설정입니다. K-median은 M4R 기준 D에 쓴 설정입니다. "
          "K-layered는 두 큐비트 게이트 오류만 더 큽니다. ×f는 K-median의 오류율을 f배로 키우고 T1, T2를 "
          "f로 나눈 설정입니다."),
        "- **η**: 신호 비율입니다. 기록 분포에서 이상 분포가 차지하는 몫입니다. 나머지는 키와 무관한 "
        "배경입니다.",
        "- **규칙 R, 규칙 S**: 인증 규칙입니다. 규칙 R의 거짓 인증 상한은 대표본 근사입니다. 규칙 S의 "
        "상한은 유한표본 증명입니다.",
        t("- **N90, N_T**: N90은 가장 불리한 키에서 P(인증) ≥ {critDpcert}가 되는 키당 샷 수입니다. "
          "N_T는 캠페인에서 표적 회로마다 쓰는 샷 수입니다."),
        "- **KAT**: 알려진 키로 같은 파이프라인을 돌리는 점검 회로입니다. KAT 관문은 KAT 결과로 캠페인을 "
        "계속할지 정하는 단계입니다.",
        "- **PUB, sub-job**: PUB은 한 job 안의 (회로, 샷 수) 묶음입니다. sub-job은 IBM이 과금 오버헤드를 "
        "매기는 실행 단위입니다. 예산은 \"job당 sub-job 하나\"와 \"PUB마다 sub-job 하나\" 두 가정으로 "
        "계산합니다.",
        "- **W6a, W6b, W7, V-eval2**: 작업 트랙 이름입니다. W6a는 규칙 S의 검정력, W6b는 L-direct 납품, "
        "W7은 캠페인 v3, V-eval2는 M4R 독립 판정을 맡았습니다.",
        "- **KF, KF-G**: KF는 표적과 배치가 같지만 키가 없는 대조 회로입니다. KF-G는 KF 데이터에 대한 일반 "
        "대립가설 독립성 e-값 관문으로, 캠페인 v4.1에서 더했습니다. 둘 다 캠페인을 멈추게만 할 수 있습니다.",
        "- **(C_τ)**: 표적 데이터 전의 정보가 주어졌을 때 표적 데이터가 클래스 (i) 또는 (ii)의 법칙을 따른다는 "
        "가정입니다. 캠페인 v4 전체의 키당 상한은 이 가정 아래에서 성립합니다.",
        t("- **V-eval3–V-eval8, V-proof2, V-F1, V-F1b, R9**: 각 개정(v4 rev {MfourHCampaignRev}, "
          "v4.1, v4.2, v4.3, v4.3.1, 최종 동결 v4.3.2)의 독립 검증자·증명 검토·공개 주장 재평가 검증자·모형 밖 "
          "강건성 연구입니다. v4.2까지는 Claude 별도 세션, v4.3 V-eval6·`v_h7plus_check`·R9 마무리·v4.3.1 "
          "V-eval7·v4.3.2 V-eval8은 Antigravity(Gemini) 세션이 수행했습니다."),
        t("- 전체 용어는 [보고서 §{rep_term_sec}]({term_link})에 있습니다.", term_link=term_link),
        "",
    ]

    # ---- key numbers
    thr = [num(mac, n) for n in ("perShotThrOneTwoS", "perShotThrPubTwoS",
                                 "perShotThrOneFiveS", "perShotThrPubFiveS")]
    if ex.get("r5_lo") and all(x is not None for x in thr):
        if float(ex["r5_lo"]) > max(thr):
            r5 = t(" R5 기록값(출처 미상)은 {r5_lo}–{r5_hi} ms입니다. 이 값은 위 문턱보다 모두 큽니다.")
        else:
            r5 = t(" R5 기록값(출처 미상)은 {r5_lo}–{r5_hi} ms입니다.")
    else:
        r5 = ""
    if final:
        hd_row_tail = "KAT 관문을 포함한 끝에서 끝까지 값은 아래 M4H 행에 있습니다."
        aer_hd = "H-direct의 Aer 비교(M4H 기준 H7)는 아래 M4H 행에 있습니다."
    else:
        hd_row_tail = "KAT 관문을 포함한 끝에서 끝까지 성능은 M4H에서 검증합니다."
        aer_hd = "H-direct는 아직 규칙 S 기준으로 Aer와 비교하지 않았습니다."
    L += [
        "### 핵심 수치",
        "",
        t("값은 `paper/numbers_manifest.json`의 매크로에서 가져옵니다. 매크로마다 근거 파일과 키 경로가 "
          "적혀 있습니다."),
        "",
        "| 항목 | 값 | 조건 |",
        "|:--|:--|:--|",
        t("| CZ 수 (키당 회로) | 원본 {czPackage} → L-direct {czLdirectMin}–{czLdirectMax}, H-direct "
          "{czHdirectMin}–{czHdirectMax} | 원본은 키 {numPackageKey} 회로 하나입니다. 재설계는 T5 레이아웃, "
          "({numMa},{numMb})입니다. 범위는 키 {numKeys}개의 최소–최대입니다. |"),
        t("| 키당 거짓 인증 상한 | ≤ {boundPerKey} (기준 ≤ {critFbound}) | 규칙 S, α₁ = α₂ = {alphaOne}. "
          "데이터 법칙이 클래스 (i)(독립동일 곱 법칙) 또는 (ii)(진짜 키의 여유가 음수가 아님)에 속할 때만 "
          "성립합니다. 하드웨어 법칙이 여기에 속하는지는 보이지 않았습니다. 표적 {numKeys}개를 합한 상한은 "
          "{boundCampaign}입니다. |"),
        t("| K-median 최소 P(인증), N = {nD} | {vevalMinPSixK} | 키별 추정값의 최솟값입니다. 키당 "
          "{vevalTrialsPerKey}회 몬테카를로입니다(V-eval2, L-direct). N = {nS}에서는 {vevalMinPFiveK}입니다. |"),
        t("| 최악 키 N90 (K-median, 규칙 S) | L-direct {nNinetyLdirectKmedian}, H-direct "
          "{nNinetyHdirectKmedian} | 키당 샷 수입니다. 시뮬레이션 법칙에 맞춘 표본 내 값입니다(W6a). "
          "H-direct는 M4R 판정 대상이 아닙니다. |"),
        t("| 등록 절차 P(표적 {numKeys}개 모두 인증) | K-median {pAllTenKmedian} (Wilson 하한 "
          "{pAllTenKmedianWilsonLo}), K-layered {pAllTenKlayered}, K-median ×{facOnePtFive} "
          "{pAllTenKmedianXOnePtFive} | L-direct 적응형 캠페인 v3, 시나리오당 {campaignTrials}회(W7). "
          "V-eval2 재구현의 K-median 값은 {vevalProtocolPAll}입니다. ×{facOnePtFive}에서는 거짓 인증 없이 "
          "멈춥니다(STOP). |"),
        t("| 허용 최악 QPU 경로 | 기준 모형 {qpuWorstBase} s (job당 sub-job 하나), {qpuWorstBasePerPub} s "
          "(PUB마다). 비관 모형 {qpuWorstPess} s (job당 sub-job 하나), {qpuWorstPessPerPub} s (PUB마다) | "
          "한도는 {critElimitS} s({critEtotalS} s의 {critEpct}%)입니다. R5 시간 모형(가정)의 값이고, 보정 "
          "샷을 포함합니다. 실제 샷당 비용이 문턱을 넘으면 허용 최악 경로가 한도를 넘습니다. 오버헤드 "
          "{ovhA} s 가정의 문턱은 job당 sub-job 하나이면 {perShotThrOneTwoS} ms, PUB마다이면 "
          "{perShotThrPubTwoS} ms입니다. 오버헤드 {ovhB} s이면 각각 {perShotThrOneFiveS} ms, "
          "{perShotThrPubFiveS} ms입니다.{r5} |", r5=r5),
        t("| H-direct 고정 N_T = {numHDirectFixedNT} 계획 비용 | 기준 모형 {qpuHdirectFixedBase} s (job당 "
          "sub-job 하나), 비관 모형 {qpuHdirectFixedPessPerPub} s (PUB마다) | M4H 주 설계의 계획입니다. "
          "{hd_row_tail} |", hd_row_tail=hd_row_tail),
        t("| 귀무 시행의 거짓 인증 | V-eval2 {vevalNullTrialsTotal}회 중 {ev_vevalFalse}회, W6a "
          "{nullTrialsWSixA}회 중 {ev_w6aFalse}회 | 귀무는 균일, 주변분포 곱, 다른 키 회로입니다. 캠페인 "
          "v3 절차와 L-direct 고정 N 시뮬레이션의 표 {ocTables}개에서도 거짓 인증은 {ocFalseCert}회입니다"
          "(W7). 그림 {fig_campaign}(a)의 합계에는 H-direct 고정 N 표도 들어 있습니다. 상한 수준"
          "({boundPerKey})은 몬테카를로로 확인할 수 없습니다. 그래서 이 수치는 일관성 점검입니다. |"),
        t("| Aer 대 dmsim 차이 (L-direct, K-median) | 캠페인 N = {nCampA}, {nCampB}에서 각각 \\|ΔP(인증)\\| = "
          "{aerMaxdPSixK}, {aerMaxdPEightK}. 가파른 구간 최대 {aerMaxdPSteepDirect}(허용 {critGtol}). "
          "\\|Δη\\| 최대 {aerMaxdEtaOwn}(V-eval2 자체 Aer, K-median) | V-eval2가 로더, 규칙 S, Aer 회로를 "
          "다시 구현했습니다. 두 경로는 같은 잡음 모형 정의를 씁니다. 그래서 구현만 확인합니다. {aer_hd} |",
          aer_hd=aer_hd),
    ]
    if final:
        L.append(t("| M4H 끝에서 끝까지 (캠페인 v4 개정 {MfourHCampaignRev}, H3) | K-median {MfourHPallKmedian}, "
                   "K-layered {MfourHPallKlayered}, ×{facOnePtFive} {MfourHPallKmedianXOnePtFive} (Wilson 하한의 "
                   "최솟값 {MfourHHThreeWilsonLow}); ×{facTwo} {MfourHHThreePKmedianXTwo}. 모든 설정의 캠페인 "
                   "{MfourHHThreeTrialsAll}회 중 거짓 인증 {MfourHFalseCert}회 | 등록 절차 전체(관문, KF, "
                   "카나리아, 복제 KAT)를 시나리오당 {MfourHHThreeTrials}회 시뮬레이션했습니다(V-eval3). 기준은 "
                   "각각 {hThreeKmedian}, {hThreeKlayered}, {hThreeXOnePtFive} 이상입니다. ×{facTwo}에서는 인증 "
                   "없이 끝나며 거짓 인증도 없습니다. |"))
        L.append(t("| M4H 거짓 인증 통제 (H5) | 키당 상한 {MfourHHFiveBound}; 귀무 표 {MfourHNullTrials}개 중 "
                   "거짓 인증 {MfourHHFiveNullFalseCert}회(병렬 판정은 {MfourHParHFiveTables}개 중 "
                   "{MfourHParHFiveFalseCert}회) | 상한은 가정 (C_τ) 아래의 증명입니다(V-proof2 검토). 귀무는 "
                   "균일, 주변분포 곱, 다른 키 회로, KF 법칙입니다. 두 검증은 코드와 표본 수가 달라 값이 "
                   "다릅니다. |"))
        L.append(t("| M4H 예산 (H4) | job 상한 합 최대 {MfourHCapSumMax} s (한도 {critElimitS} s) | 허용 경로 "
                   "{MfourHHFourPaths}개의 max_execution_time 합입니다. 샷당 비용이 {MfourHHFourBreakEven} ms를 "
                   "넘으면 job이 상한에서 끊기고 결론 없음으로 끝납니다. IBM이 상한을 모형대로 지키는지는 "
                   "확인하지 않았습니다. |"))
        L.append(t("| M4H Aer 대 dmsim (H-direct, H7) | \\|Δη\\| 최대 {MfourHAerDeltaEta}; 가파른 구간 "
                   "\\|ΔP(인증)\\| 첫 계산 최대 {MfourHAerDeltaP}, 표를 늘린 재계산 {MfourHHSevenRecheckDP} "
                   "(허용 {hSevenP}) | 여유가 작습니다. 두 경로는 같은 잡음 모형 정의를 쓰므로 구현만 "
                   "확인합니다. |"))
    else:
        L.append(f"| M4H 끝에서 끝까지 (캠페인 v4) | {DASH} (진행 중) | 최종 판정 전에는 중간 결과를 "
                 "싣지 않습니다. |")
    if v43_ready:
        L.append(t("| 캠페인 v4.2 (V-eval5, 미도달) | K-median {vftKmedP}, K-layered {vftKlayP}, ×{facOnePtFive} "
                   "{vftXP} (기준 {hThreeXOnePtFive}); 패키지 결함 {vftBlockers}건(P1–P6), 추측 {vftGuesses}건(G1–G8) | "
                   "등록 `{vftShaShort}…`. 탐침 규칙 F8 미보정으로 ×{facOnePtFive}에서 {vftXFEightFails}건 조기 정지"
                   "(탐침 제외 시 {vftXNoProbeP}), 바이트코드 우회 및 멈춘 시도 σ 누설로 H2·H3 미충족. |"))
        L.append(t("| 동결 캠페인 v4.3 끝에서 끝까지 (V-eval6, H3) | K-median {vfrHThreeKmedP}, K-layered "
                   "{vfrHThreeKlayP}, ×{facOnePtFive} {vfrHThreeXP} (Wilson 하한 {vfrHThreeXWLo}); ×{facTwo} "
                   "{vfrHThreeXTwoP}; {vfrHThreeTrialsAll}캠페인 중 거짓 인증 {vfrHThreeFalse}회 | "
                   "등록 `{vfrShaShort}…`({vfrPkgFiles}파일 `USER_PACKAGE`). 결정 H-D8 F8 재보정(모서리 오정지 "
                   "상한 {vfrFEightCornerUb} ≤ {vfrFEightAlpha})으로 ×{facOnePtFive} 완전 회복. |"))
        L.append(t("| 동결 캠페인 v4.3 예산·통제·보안·리허설·감사 (V-eval6) | 최악 상한 합 {vfrHFourWorstCap} s"
                   "(사전 job {vfrHFourPreCap} s 포함, 한도 {critElimitS} s); 귀무 {vfrHFiveNullTables}표 거짓 인증 "
                   "{vfrHFiveNullFalse}회; 오류 {vfrHEightCamp}캠페인 거짓 인증 {vfrHEightFalse}회; 변조 "
                   "{vfrHTwoTamperOk}/{vfrHTwoTamperTotal} 차단; C++ SHA-256 {vfrHTwoEnumHashes}회 열거 복원 "
                   "{vfrHTwoEnumHits}건; 리허설 {vfrRehVerdict}(추측 {vfrRehGuesses}건); 감사 {vfrAudVerdict}"
                   "(Blocker {vfrAudBlockers} / Major {vfrAudMajors} / Nit {vfrAudNits}) | "
                   "H1 TVD {vfrHOneTvd}, H6 C3 변이 {vfrHSixCThreeCases}/{vfrHSixCThreeCases} 거부·위반 "
                   "{vfrHSixViol}건, `p = NOT COMPUTED` 안전 폴백 확인. H4는 IBM의 `max_execution_time` "
                   "{vfrHFourTol} s(P2 {vfrHFourPTwoTol} s) 내 준수 가정, H5는 (C_τ)·(INT) 가정. |"))
        if v432_ready:
            L.append(t("| 캠페인 v4.3.1 (V-eval7, H-D8a) | H3 직접 {vfaHThreeTrialsAll}캠페인 "
                       "{vfaHThreeKmedP}/{vfaHThreeKlayP}/{vfaHThreeXP}(거짓 {vfaHThreeFalse}); `H4-F1` "
                       "{vfaHFourFOneCases}/{vfaHFourFOneCases} 차단; `prejob_v431.py` {vfaPreParityN}회 패리티 "
                       "{vfaPreParityDiffs}차이·비유한 {vfaPreGuardCases}/{vfaPreGuardCases} 차단; 변조 "
                       "{vfaHTwoTamperOk}/{vfaHTwoTamperTotal}; 리허설 {vfaRehVerdict}({vfaRehBranchesOk}/{vfaRehBranchesTot}분기); "
                       "감사 {vfaAudVerdict}(Blocker {vfaAudBlockers} / Major {vfaAudMajors} / Nit {vfaAudNits}) | "
                       "등록 `{vfaShaShort}…`({vfaPins}핀·{vfaPkgFiles}파일). V-eval6 지적 {vfaAudClosedPrior}/{vfaAudTotalPrior}건 "
                       "해소 확인, 감사가 실제 결함 `V7-L2-M1`·`V7-L3-M1` 적발 → v4.3.2 패치 근거. |"))
            L.append(t("| 최종 동결 캠페인 v4.3.2 (V-eval8, H-D8b, AUDIT {vfbAudVerdict}) | 최악 상한 합 "
                       "{vfbWorstCap} s(사전 job {vfbPreCap} s 포함, 예비+안전 {vfbReserveSafety} s ≤ {critElimitS} s); "
                       "`V7-L2-M1` 단위 공격 {vfbUnitAttacks}/{vfbUnitAttacks} 차단; 경로·하드링크 "
                       "{vfbPathRefusedOk}/{vfbPathRefusedTotal}(+감사 {vfbAudPathRefused}/{vfbAudPathRefused}) 거부; "
                       "변조·`.pyc` {vfbTamperOk}/{vfbTamperTotal} 차단(카나리아 {vfbTamperCanary}); `C++17` SHA-256 "
                       "σ-열거 {vfbEnumTotalHashes}회 실제 적중 {vfbEnumHits}건(대조군 {vfbEnumCtrlOk}/{vfbEnumCtrlTot}); "
                       "리허설 {vfbRehVerdict}({vfbRehBranchesOk}/{vfbRehBranchesTot}분기 `B01–B44`, `package_all` "
                       "{vfbRehPkgOk}/{vfbRehPkgTot}, Blocker {vfbRehBlockers}/Major {vfbRehMajors}/Nit {vfbRehNits}/추측 "
                       "{vfbRehGuesses}); 감사 **{vfbAudVerdict}**(Blocker {vfbAudBlockers}/Major {vfbAudMajors}/Nit "
                       "{vfbAudNits}) | 등록 `{vfbShaShort}…`({vfbPins}핀·{vfbPkgFiles}파일 `USER_PACKAGE` "
                       "`tree_digest = {vfbPkgDigestShort}…`, `THEOREM_v4_3_2.md` `{vfbThmShaShort}…`). 누설 "
                       "{vfbLeakHits}/{vfbLeakFiles}, H6 위반 {vfbHSixViol}, V-eval7 지적 "
                       "{vfbAudClosedOk}/{vfbAudClosedTot} 전수 해소(잔여 비악용 Nit `V8-L1-N1`·`V8-L2-N1`·`V8-L2-N2`). |"))
        L.append(t("| 고해상도 H7+ 독립 검증 (`v_h7plus_check`, {vhpVerdict}) | {vhpCfgN}구성({vhpCfgShotsM}M 샷) "
                   "\\|Δη\\| ≤ {vhpMaxdEta}; 가파른 {vhpPtsN}점 \\|ΔP\\| ≤ {vhpMaxdP}; N = {numHDirectFixedNT} "
                   "\\|ΔP\\| = {vhpNEightdP}; 규칙 재채점 불일치 {vhpRuleMismatch}/{vhpRuleTables} | "
                   "사전 job 문턱 {vhpPreLeak}/{vhpPreQZero}/{vhpPreQOne} 정확 일치({vhpPreConfigs}구성, "
                   "χ² p = {vhpPreChiP}). 확인 항목 {vhpTotalChecks}개 중 {vhpAgreeCount}개 일치; 생산자 부차 결론 "
                   "F3(CRN 과소추정)는 비확인(비율 {vhpCrnRatioSd} / {vhpCrnRatioInd}). |"))
        L.append(t("| 모형 밖 강건성·예비 설계·표준 경계 (R9, `REPORT_R9.md`) | Heron r2 모형 기반 첫 시도 성공률 "
                   "선별일 {rnrHeronGoodLoNum}–{rnrHeronGoodHi} / 통상 {rnrHeronTypLoNum}–{rnrHeronTypHi} / "
                   "악조건 <{rnrHeronAdvLoNum}–{rnrHeronAdvHi}; 크로스토크 f_eq = {rnrXtPlausFeq} ×{facOnePtFive} "
                   "{rnrXtPlausXChk} / f_eq = {rnrXtPessFeq} {rnrXtPessX}; 편차 H8 {rnrHetHEightChk} → H9s "
                   "{rnrHetHNineSChk} (`KF0` AUC {rnrHetKfAuc}); 국소 판독 고장 e01 ≥ {rnrDrfEThr} 잔여 거짓 인증 "
                   "{rnrDrfESixVFourTwoPct}–{rnrDrfESevenVFourTwoPct} | 검증자 확인값 기준(결맞음·편차는 "
                   "`PARTLY CONFIRMED`). L-direct 고정 N = {numHDirectFixedNT}는 K-layered {rnrLdKlayChk}·"
                   "×{facOnePtFive} {rnrLdX}로 예비 경로 불가. 하드웨어 표준 경계는 낙관 블록 B_opt r = "
                   "{rnrFrMaxROpt}(c* ≥ {rnrFrCStarThr} ms 또는 검증 블록 B_cons는 r = {rnrFrMaxRCStar}, "
                   "r ≥ {rnrFrRInfeas} 불가). |"))
    L.append(t("| 키 무관 잡음, 표적 회로에만 (시뮬레이션) | 캠페인 {icKfTargetOnlyCampaigns}회 중 거짓 인증 "
               "{icKfTargetOnlyFalseCert}회 (복사 세기 {icKfTargetOnlyEps}, v4 + KF-G) | 일부러 구성한 잡음 "
               "법칙이며 하드웨어 근거는 없습니다. 클래스 (i)/(ii) 밖이라 상한이 적용되지 않고, KAT·KF·보정 "
               "회로에는 걸리지 않으므로 v4와 v4.1의 관문이 보지 못합니다. 이를 막은 프레임 검사는 비용과 "
               "증명 범위 때문에 채택하지 않았습니다(결정 H-D6). |"))
    L.append(t("| 공개 주장 재평가: Tippeconnic ({icTippBitsLo}비트, {icTippBitsHi}비트) | 무잡음 회로에서 "
               "주장한 키의 확률 {icTippClaimedIdealProb}(저자 디코딩); 두 레지스터 의존의 순열 p = "
               "{icTippIndepPLo}, {icTippIndepPHi}; 신호 비율 상한 {icTippEtaUpLo}, {icTippEtaUpHi} "
               "({icTippEtaUpLevel} 상한) | 오라클의 상수가 키의 이산로그에서 계산됩니다. 저자의 목록 기준은 "
               "같은 데이터에서 후보 키 {icTippCritKeysLo}개 중 {icTippCritPassLo}개, {icTippCritKeysHi}개 중 "
               "{icTippCritPassHi}개가 통과합니다. 인증되는 키는 없습니다. 상한보다 작은 신호는 배제하지 "
               "않습니다. |"))
    L.append(t("| 공개 주장 재평가: Lelli, TEYGU, Aoki(geoAlpine) | TEYGU: 키 {icTeyguKeys}개 중 인증 가능 "
               "{icTeyguCertified}개(공개 요약으로 가능한 가장 작은 p = {icTeyguJointP}) | Lelli: 색인 인코딩 "
               "전략에서 회로 상수가 d이고, 샷 데이터가 공개되지 않았습니다. TEYGU: 오라클은 Q만 쓰고, 계수가 "
               "공개되지 않았습니다. 이것이 디코딩된 키가 틀렸다는 뜻은 아닙니다. geoAlpine: 회로 상수가 키에서 "
               "계산되고, IBM 하드웨어 데이터에서 참 키 방향의 의존을 찾지 못했습니다. 우리 규칙은 참 키를 "
               "에뮬레이터 데이터에서, 데이터를 본 뒤 고른 분석으로만 인증합니다. |"))
    L.append(t("| 공개 성공 기준의 귀무 통과율 | Tippeconnic 상위 {icTippTopK}개 기준 {icTippPassUniform}(문헌 "
               "조사 때 계산; F1 재분석 {icTippPassUniformFOneLo}–{icTippPassUniformFOneHi}); Lelli 후보 기준 {icLelliPassLo}, "
               "{icLelliPassHi}({icLelliBitsLo}비트, {icLelliBitsHi}비트) | 출력을 균일한 무작위 결과로 바꿨을 "
               "때 기준이 충족될 확률입니다(우리 계산, 저자의 기준을 우리가 읽은 대로). 이 기준들은 통계 "
               "검정으로 제안된 것이 아닙니다. |"))

    # ---- figures
    worst_pp, limit = num(mac, "qpuWorstPessPerPub"), num(mac, "critElimitS")
    if worst_pp is not None and limit is not None and worst_pp <= limit:
        fig5_limit = t("두 값 모두 한도 {critElimitS} s 아래입니다.")
    else:
        warn("worst allowed path (pessimistic, per PUB) is not below the limit; figure caption adjusted")
        fig5_limit = t("한도는 {critElimitS} s입니다.")
    L += ["", "### 그림", "",
          t("그림은 `paper/figures/`에 있고, 모두 시뮬레이션 결과입니다. 캡션은 `figures/manifest.json`의 "
            "초안과 그림 내용을 짧게 옮긴 것입니다."),
          ""]
    for i, name in enumerate(sorted(figs, key=fig_sort_key), start=1):
        entry = figs[name]
        pngs = [o["path"] for o in entry.get("outputs", []) if str(o.get("path", "")).endswith(".png")]
        if not pngs:
            warn(f"{name}: no PNG output in figures manifest; skipped")
            continue
        png = RESEARCH / pngs[0]
        if not png.exists():
            warn(f"{name}: image {rel(png) if png.is_relative_to(REPO) else png} does not exist; skipped")
            continue
        want = next((o.get("sha256") for o in entry["outputs"] if o["path"] == pngs[0]), None)
        if want and hashlib.sha256(png.read_bytes()).hexdigest() != want:
            warn(f"{name}: PNG sha256 differs from figures manifest (figure rebuilt since?)")
        if name in FIG_KO:
            title, cap = FIG_KO[name]
            title = t(title)
            cap = t(cap, fig5_limit_sentence=fig5_limit)
        else:
            title = name
            draft = str(entry.get("caption_draft", "")).strip()
            cap = draft.split(". ")[0] + "." if draft else ""
            warn(f"{name}: no Korean caption template; English draft sentence used")
        L += [t("#### 그림 {i}. {title}", i=i, title=title), "",
              t("![{title}]({path})", title=title, path=rel(png)), "",
              cap, ""]

    # ---- decisions and limitations
    ms = rel(MILESTONE)
    dec_link = f"{ms}#{ex.get('dec_anchor', '')}" if ex.get("dec_anchor") else ms
    lim_link = f"{rp}#{ex.get('rep_lim_anchor', '')}" if ex.get("rep_lim_anchor") else rp
    mh_link = rel(MILESTONE_H)
    if ex.get("dec_pending"):
        dec_status = "모두 자동승인입니다. 사용자의 사후 확인은 아직 없습니다."
    else:
        warn("could not confirm the user-confirmation status of the interpretation decisions")
        dec_status = "확인 상태는 MILESTONE.md를 보십시오."
    dec_strict = t(" 기준보다 더 엄격하게 적용한 것은 결정 {dec_strict}입니다.") if ex.get("dec_strict") else ""

    cap20, capmax = num(mac, "capSumAtTwentyK"), num(mac, "capSumAtCap")
    total = num(mac, "critEtotalS")
    budget = [t("- 예산 한도는 R5 시간 모형의 예측입니다. 실제로 지출을 끊는 것은 job별 max_execution_time "
                "등록값입니다. 캠페인 v3에서 앞선 job들도 각자 상한까지 쓰면(합계 {maxExecPreBSum} s), "
                "N_T ≥ {nTwentyK}에서 상한의 합은 {capSumAtTwentyK}–{capSumAtCap} s입니다.")]
    if None in (cap20, capmax, limit, total):
        warn("cap-sum or limit macros missing; budget comparison sentence omitted")
    else:
        if cap20 > limit:
            budget.append(t("이 값은 한도 {critElimitS} s보다 큽니다."))
        elif capmax > limit:
            budget.append(t("이 값은 한도 {critElimitS} s를 넘을 수 있습니다."))
        if capmax > total:
            budget.append(t("상한의 합이 {critEtotalS} s를 넘는 경우도 있습니다."))
    if v432_ready:
        budget.append(t("최종 동결 캠페인 v4.3.2는 사전 job({vfbPreCap} s)을 포함해 허용 {vfrHFourPaths}경로 최악 상한 합 "
                        "{vfbWorstCap} s(예비+안전 {vfbReserveSafety} s)로 한도 {critElimitS} s 안이며, 직접 예산 모듈 "
                        "`H4-F1` 방어({vfaHFourFOneCases}/{vfaHFourFOneCases})를 갖췄습니다(IBM의 상한 준수 가정; V-eval7/V-eval8 H4)."))
        blind_tail = t("최종 동결 캠페인 v4.3.2는 단일 `USER_PACKAGE`({vfbPkgFiles}파일)와 저장소 밖 "
                       "재블라인드 도구(`reblind_v4x.py`), SIGMA 분리·소각 원장, fail-closed `export_check()` 및 "
                       "외부 `--public-file` 경로·하드링크 검증을 갖췄으나, 실제 하드웨어 실행 전 사용자가 저장소 "
                       "밖에서 새로 재블라인드하고 역할 분리를 유지해야 합니다. [M4H 판정 기록]({mh_link})을 보십시오.",
                       mh_link=mh_link)
        prov_line = t("- 검증 계보: v4.2까지 생산과 검증은 {vfrAuthorModel} 별도 세션들이 수행했고"
                      "(v4.1에 {fblModel} 읽기 전용 평가), {vfrDate} 주간 한도 도달 이후 {vfrVerifierModel}가 "
                      "v4.3·V-eval6·`v_h7plus_check`·R9 마무리·v4.3.1·V-eval7·v4.3.2·V-eval8을 수행했습니다"
                      "(교차 모델 AI 검증이지만 v4.3–v4.3.2에 대한 {fblModel} 재검토와 사람 검토는 없음).")
        thm_line = ("- 규칙 S 증명(`w6_rigorous/THEOREM.md`), 캠페인 v4 확장(`w9_rules3/THEOREM_v4.md`), "
                    "v4.1/v4.2 정리(`w14_campaign_v4_2/theory/THEOREM_v4_2.md`), v4.3–v4.3.2 보충"
                    "(`w15_campaign_v4_3/theory/THEOREM_v4_3.md`, `w16_campaign_v4_3_1/theory/THEOREM_v4_3_1.md`, "
                    "`w17_campaign_v4_3_2/theory/THEOREM_v4_3_2.md`), 다른 소수 위수 일반화"
                    "(`r8_followup/frontier_stats/THEOREM_F.md`)는 사람이나 외부 기관이 검토하지 않았습니다.")
        noise_line = t("- 모든 결과는 시뮬레이션입니다. M4R·M4H 기준 모형에는 크로스토크·누설·결맞음·드리프트가 "
                       "없으며, R9 모형 밖 강건성(`REPORT_R9.md`)은 국소 판독 판별기 고장(e01 ≥ {rnrDrfEThr})의 "
                       "잔여 거짓 인증({rnrDrfESixVFourTwoPct}–{rnrDrfESevenVFourTwoPct})과 현재 사전 job의 "
                       "CP·크로스토크 맹점을 명시합니다. 하드웨어 성공을 보장하지 않습니다.")
    elif v43_ready:
        budget.append(t("동결 캠페인 v4.3은 사전 job({vfrHFourPreCap} s)을 포함해 허용 {vfrHFourPaths}경로 최악 상한 합 "
                        "{vfrHFourWorstCap} s로 한도 {critElimitS} s 안입니다(IBM의 상한 준수 가정; V-eval6 H4)."))
        blind_tail = (f"동결 캠페인 v4.3은 단일 `USER_PACKAGE`와 저장소 밖 재블라인드 도구(`reblind_v4x.py`), "
                      f"SIGMA 분리 및 소각 원장을 갖췄으나, 실제 하드웨어 실행 전 사용자가 저장소 밖에서 새로 "
                      f"재블라인드하고 역할 분리를 유지해야 합니다. [M4H 판정 기록]({mh_link})을 보십시오.")
        prov_line = t("- 검증 계보: v4.2까지 생산과 검증은 {vfrAuthorModel} 별도 세션들이 수행했고"
                      "(v4.1에 {fblModel} 읽기 전용 평가), {vfrDate} 주간 한도 도달 이후 {vfrVerifierModel}가 "
                      "v4.3 동결·V-eval6·`v_h7plus_check`·R9 마무리를 수행했습니다(교차 모델 AI 검증이지만 "
                      "v4.3에 대한 {fblModel} 재검토와 사람 검토는 없음).")
        thm_line = ("- 규칙 S 증명(`w6_rigorous/THEOREM.md`), 캠페인 v4 확장(`w9_rules3/THEOREM_v4.md`), "
                    "v4.1/v4.2 정리(`w14_campaign_v4_2/theory/THEOREM_v4_2.md`), v4.3 보충"
                    "(`w15_campaign_v4_3/theory/THEOREM_v4_3.md`), 다른 소수 위수 일반화"
                    "(`r8_followup/frontier_stats/THEOREM_F.md`)는 사람이나 외부 기관이 검토하지 않았습니다.")
        noise_line = t("- 모든 결과는 시뮬레이션입니다. M4R·M4H 기준 모형에는 크로스토크·누설·결맞음·드리프트가 "
                       "없으며, R9 모형 밖 강건성(`REPORT_R9.md`)은 국소 판독 판별기 고장(e01 ≥ {rnrDrfEThr})의 "
                       "잔여 거짓 인증({rnrDrfESixVFourTwoPct}–{rnrDrfESevenVFourTwoPct})과 현재 사전 job의 "
                       "CP·크로스토크 맹점을 명시합니다. 하드웨어 성공을 보장하지 않습니다.")
    elif final:
        budget.append("캠페인 v4의 상한 합은 M4H 기준 H4로 판정했습니다. 값은 위 M4H 행에 있습니다.")
        blind_tail = (f"캠페인 v4는 새 ID를 쓰고 분석자 격리를 시뮬레이션에서 확인했지만(기준 H6), 회로와 봉인 "
                      f"대응표가 같은 저장소에 있어서 블라인드는 역할 분리로만 성립합니다. "
                      f"[M4H 판정 기록]({mh_link})을 보십시오.")
        prov_line = ("- 독립 검증과 보고서 검토는 모두 같은 모델(Claude)의 에이전트가 했습니다. 맥락, 코드, 데이터 "
                     "수준의 분리이며, 모델 수준의 독립은 아닙니다.")
        thm_line = ("- 규칙 S 증명(`w6_rigorous/THEOREM.md`), 캠페인 v4로의 확장(`w9_rules3/THEOREM_v4.md`), 다른 소수 "
                    "위수로의 일반화(`r8_followup/frontier_stats/THEOREM_F.md`)는 사람이나 외부 기관이 검토하지 "
                    "않았습니다.")
        noise_line = ("- 모든 결과는 가정 잡음 모형의 시뮬레이션입니다. 크로스토크, 누설, 결맞는 오류, 드리프트는 "
                      "모형에 없습니다. 하드웨어 성공을 보장하지 않습니다.")
    else:
        budget.append("캠페인 v4에서 고칩니다(M4H 기준 H4).")
        blind_tail = "이것은 캠페인 v4의 일입니다."
        prov_line = ("- 독립 검증과 보고서 검토는 모두 같은 모델(Claude)의 에이전트가 했습니다. 맥락, 코드, 데이터 "
                     "수준의 분리이며, 모델 수준의 독립은 아닙니다.")
        thm_line = ("- 규칙 S 증명(`w6_rigorous/THEOREM.md`), 캠페인 v4로의 확장(`w9_rules3/THEOREM_v4.md`), 다른 소수 "
                    "위수로의 일반화(`r8_followup/frontier_stats/THEOREM_F.md`)는 사람이나 외부 기관이 검토하지 "
                    "않았습니다.")
        noise_line = ("- 모든 결과는 가정 잡음 모형의 시뮬레이션입니다. 크로스토크, 누설, 결맞는 오류, 드리프트는 "
                      "모형에 없습니다. 하드웨어 성공을 보장하지 않습니다.")

    m4h_dec_range = "H-D1–H-D8b" if v432_ready else "H-D1–H-D8"
    L += ["### 해석 결정과 한계", "",
          t("- M4R 판정에는 해석 결정 {dec_n}개를 썼고, M4H에는 자동승인 결정 {m4h_dec_range}를 썼습니다. {dec_status} "
            "M4R 판정에 실질적인 영향을 줄 수 있는 것은 결정 {dec_subst}입니다.{dec_strict} ([결정 보완 표]({dec_link}))",
            m4h_dec_range=m4h_dec_range, dec_status=dec_status, dec_strict=dec_strict, dec_link=dec_link),
          noise_line,
          t("- 암호 해독이 아닙니다. 오라클을 만들려면 점 {numGroupOrder}개를 고전적으로 열거해야 합니다."),
          prov_line,
          thm_line,
          "- 현재 저장소 안의 파일 ID는 키와 연결되어 노출된 것으로 봅니다. 블라인드 실행에는 새 ID와 분석자 "
          "격리가 필요합니다. " + blind_tail,
          " ".join(budget),
          t("- 전체 한계 목록은 [보고서 §{rep_lim_sec}]({lim_link})에 있습니다.", lim_link=lim_link),
          ""]

    # ---- documents (the review log is not linked: it quotes parts of the exposed ID-key map)
    docs = [
        (rp, "M4 재설계 보고서(목표, 결과, 한계, 후속 작업)"),
        (ms, t("M4R 기준 {m4r_crit}, 판정 기록, 해석 결정 표")),
        (mh_link, t("M4H 기준 {m4h_crit}과 자동승인 결정")),
        (rel(PAPER) + "/", "논문 LaTeX 초안(`main.tex`), 수치 매크로(`numbers.tex`, "
                           "`numbers_manifest.json`), 그림(`figures/`), 생성 스크립트(`scripts/`)"),
        ("REPORT_v5_재검증과_연구진행.md", "원본 패키지 재검증 종합 보고서"),
    ]
    if v432_ready:
        docs[3:3] = [
            (rel(R6 / "verification" / "v_eval8" / "VERIFICATION.md"),
             "최종 동결 캠페인 v4.3.2 V-eval8 최종 판정 보고서(`REACHED`, `package_ready: true`, `AUDIT SOUND`)"),
            (rel(R6 / "w17_campaign_v4_3_2" / "theory" / "THEOREM_v4_3_2.md"),
             "최종 동결 캠페인 v4.3.2 이론 보충 문서(결정 H-D8b 반영)"),
            (rel(R6 / "verification" / "v_eval7" / "VERIFICATION.md"),
             "캠페인 v4.3.1 V-eval7 판정 보고서(`V7-L2-M1`·`V7-L3-M1` 적발, H-D8b의 근거)"),
            (rel(R6 / "verification" / "v_eval6" / "VERIFICATION.md"),
             "캠페인 v4.3 V-eval6 판정 보고서(`REACHED`, `package_ready: true`, H-D8a의 근거)"),
            (rel(R6 / "w15_campaign_v4_3" / "theory" / "THEOREM_v4_3.md"),
             "캠페인 v4.3 이론 보충 문서(결정 H-D8 반영)"),
            (rel(R6 / "verification" / "v_h7plus_check" / "RESULTS.md"),
             "고해상도 H7+ 독립 재시뮬레이션 보고서(`CONFIRMED`, F3 비확인)"),
            (rel(RESEARCH / "r9_robustness" / "REPORT_R9.md"),
             "R9 모형 밖 강건성·예비 설계·하드웨어 표준 경계 종합 보고서"),
            (rel(R6 / "verification" / "v_eval5" / "VERIFICATION.md"),
             "캠페인 v4.2 V-eval5 판정 보고서(`NOT REACHED`, H-D8의 근거)"),
            (rel(R6 / "verification" / "v_eval3" / "VERIFICATION.md"),
             "M4H rev-1 단일 독립 검증자 V-eval3 보고서(대체됨)"),
        ]
    elif v43_ready:
        docs[3:3] = [
            (rel(R6 / "verification" / "v_eval6" / "VERIFICATION.md"),
             "동결 캠페인 v4.3 V-eval6 최종 판정 보고서(`REACHED`, `package_ready: true`)"),
            (rel(R6 / "w15_campaign_v4_3" / "theory" / "THEOREM_v4_3.md"),
             "동결 캠페인 v4.3 이론 보충 문서(결정 H-D8 반영)"),
            (rel(R6 / "verification" / "v_h7plus_check" / "RESULTS.md"),
             "고해상도 H7+ 독립 재시뮬레이션 보고서(`CONFIRMED`, F3 비확인)"),
            (rel(RESEARCH / "r9_robustness" / "REPORT_R9.md"),
             "R9 모형 밖 강건성·예비 설계·하드웨어 표준 경계 종합 보고서"),
            (rel(R6 / "verification" / "v_eval5" / "VERIFICATION.md"),
             "캠페인 v4.2 V-eval5 판정 보고서(`NOT REACHED`, H-D8의 근거)"),
            (rel(R6 / "verification" / "v_eval3" / "VERIFICATION.md"),
             "M4H rev-1 단일 독립 검증자 V-eval3 보고서(대체됨)"),
        ]
    elif final:
        docs[3:3] = [
            (rel(R6 / "verification" / "v_eval3" / "VERIFICATION.md"), "M4H 단일 독립 검증자 V-eval3의 보고서"),
            (rel(R6 / "verification" / "v_eval3" / "VERIFICATION_PARALLEL.md"), "M4H 병렬 판정 보고서"),
        ]
    docs[-1:-1] = [
        (rel(RESEARCH / "r8_followup" / "REPORT_F1.md"),
         "후속 연구 F1 보고서(공개 소형 키 주장 재평가, 인증 가능 경계의 첫 예측)"),
        (rel(R6 / "kf_gap" / "RECOMMENDATION.md"), "키 무관 의존 위험 조사와 권고(결정 H-D6의 근거)"),
    ]
    L += ["### 문서 안내", ""]
    for target, desc in docs:
        if not (REPO / target.rstrip("/")).exists():
            warn(f"linked document {target} does not exist")
        label = Path(target.rstrip("/")).name + ("/" if target.endswith("/") else "")
        L.append(f"- [`{label}`]({target}): {desc}.")
    L.append("")

    if v432_ready:
        m4h_used = t("반영함(최종 동결 캠페인 v4.3.2 `{vfbShaShort}…`, V-eval8 `{vfbVerdict}`, "
                     "`package_ready: true`, `AUDIT {vfbAudVerdict}`)")
    elif v43_ready:
        m4h_used = t("반영함(동결 캠페인 v4.3 `{vfrShaShort}…`, V-eval6 `{vfrVerdict}`, `package_ready: true`)")
    elif final:
        m4h_used = t("반영함(캠페인 v4 개정 {MfourHCampaignRev})")
    else:
        m4h_used = "없음(진행 중)"
    L += [t("마지막 갱신: {date}. 생성: `tools/update_readme.py`. 근거: `{nums}`(매크로 {n_macros}개), "
            "`{figsp}`(그림 {n_figs}개). M4H 최종 판정: {m4h_used}.",
            date=date, nums=rel(nums_path) if nums_path.is_relative_to(REPO) else nums_path.name,
            n_macros=fmt_int(n_macros),
            figsp=rel(figs_path) if figs_path.is_relative_to(REPO) else figs_path.name,
            n_figs=fmt_int(len(figs)), m4h_used=m4h_used),
          END]
    return "\n".join(L)


# ---------------------------------------------------------------------------
# README splice
# ---------------------------------------------------------------------------

def _markers(readme: str) -> tuple[int, int]:
    # Markers count only when they stand alone on a line, so quoting them elsewhere is harmless.
    bs = [m.start() for m in re.finditer(r"^" + re.escape(BEGIN) + r"[ \t]*$", readme, re.M)]
    es = [m.start() for m in re.finditer(r"^" + re.escape(END) + r"[ \t]*$", readme, re.M)]
    if len(bs) > 1 or len(es) > 1:
        raise ValueError("README has more than one RESULTS marker pair; fix it by hand")
    b, e = (bs[0] if bs else -1), (es[0] if es else -1)
    if (b >= 0) != (e >= 0) or (b >= 0 and e < b):
        raise ValueError("README has an unmatched or misordered RESULTS marker; fix it by hand")
    return b, e


def current_block(readme: str) -> str | None:
    b, e = _markers(readme)
    return readme[b:e + len(END)] if b >= 0 else None


def splice(readme: str, block: str) -> str:
    b, e = _markers(readme)
    if b >= 0:
        return readme[:b] + block + readme[e + len(END):]
    lines = readme.splitlines(keepends=True)
    seen_title = False
    for i, line in enumerate(lines):
        if line.startswith("# "):
            seen_title = True
            continue
        if seen_title and line.startswith("## "):
            return "".join(lines[:i]) + block + "\n\n" + "".join(lines[i:])
    return readme.rstrip("\n") + "\n\n" + block + "\n"


def atomic_write(path: Path, text: str) -> None:
    fd, tmp = tempfile.mkstemp(prefix=".readme.", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
        if path.exists():
            os.chmod(tmp, path.stat().st_mode & 0o777)
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--date", default=None,
                    help="date for the '마지막 갱신' line (default: keep the old date if nothing else "
                         "changed, else today)")
    ap.add_argument("--readme", type=Path, default=DEFAULT_README)
    ap.add_argument("--numbers", type=Path, default=DEFAULT_NUMBERS)
    ap.add_argument("--figures", type=Path, default=DEFAULT_FIGURES)
    ap.add_argument("--v-eval3", type=Path, default=DEFAULT_V_EVAL3, dest="v_eval3",
                    help="ignored since v0.3 (kept for compatibility): the M4H status comes from "
                         "numbers_manifest.json, whose M4H macros make_numbers.py fills only from "
                         "an agreed final verdict")
    ap.add_argument("--dry-run", action="store_true", help="print the block; do not write README")
    ap.add_argument("--allow-warnings", action="store_true",
                    help="write README even if there are warnings (missing values shown as '—')")
    args = ap.parse_args(argv)
    WARNINGS.clear()

    if args.date is not None and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", args.date):
        print("ERROR: --date must be YYYY-MM-DD", file=sys.stderr)
        return 2
    try:
        nums = read_json(args.numbers)
        macros = {m["name"]: m for m in nums["macros"]}
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"ERROR: numbers manifest unusable ({exc}); README left unchanged", file=sys.stderr)
        return 2
    try:
        figs = read_json(args.figures).get("figures")
        if not isinstance(figs, dict):
            raise ValueError("no 'figures' object")
    except (OSError, ValueError, AttributeError) as exc:
        print(f"ERROR: figures manifest unusable ({exc}); README left unchanged", file=sys.stderr)
        return 2
    missing = sorted(set(FIG_KO) - set(figs))
    if missing:
        print(f"ERROR: figures manifest lacks {', '.join(missing)} (build in progress?); "
              "README left unchanged", file=sys.stderr)
        return 2

    # M4H verdict: the paper's gated macros (three agreeing records, see m4h_from_manifest) AND
    # the same verdict in the latest V-eval3 final record of MILESTONE_H.md, read here again.
    info = milestone_info()
    try:
        mf_label, _cc = m4h_from_manifest(nums, macros)
    except InputError as exc:
        print(f"ERROR: {exc}; README left unchanged", file=sys.stderr)
        return 2
    rec_empty, rec_label = info.get("m4h_record_empty", True), info.get("m4h_record_verdict")
    m4h_verdict = None
    if info.get("m4h_record_conflict"):
        print("ERROR: MILESTONE_H.md holds V-eval3 final records with different verdicts; "
              "README left unchanged", file=sys.stderr)
        return 2
    if mf_label:
        if rec_empty or rec_label is None:
            print("ERROR: the M4H macros are filled but MILESTONE_H.md's 판정 기록 has no final V-eval3 "
                  "verdict heading to confirm it; README left unchanged", file=sys.stderr)
            return 2
        if rec_label != mf_label:
            print(f"ERROR: M4H verdict conflict: paper macros '{mf_label}' vs MILESTONE_H.md '{rec_label}'; "
                  "README left unchanged", file=sys.stderr)
            return 2
        m4h_verdict = mf_label
    elif rec_label is not None:
        warn("MILESTONE_H.md has a final verdict record but the paper's M4H macros are placeholders "
             "(run paper/scripts/build_all.sh); M4H shown as in progress")

    v43_info = None
    try:
        v43_info = v43_from_manifest(nums, macros)
    except InputError as exc:
        print(f"ERROR: {exc}; README left unchanged", file=sys.stderr)
        return 2
    v43_ready = bool(v43_info)
    if v43_ready and not (info.get("m4h_v43_reached") and info.get("m4h_v43_pkg_ready")):
        print("ERROR: v4.3 macros are filled but MILESTONE_H.md lacks matching V-eval6 reached/package_ready record; "
              "README left unchanged", file=sys.stderr)
        return 2

    v432_info = None
    try:
        v432_info = v432_from_manifest(nums, macros)
    except InputError as exc:
        print(f"ERROR: {exc}; README left unchanged", file=sys.stderr)
        return 2
    v432_ready = bool(v432_info)
    if v432_ready:
        sha8 = (macros.get("vfbShaShort") or {}).get("value") or ""
        if not (info.get("m4h_v432_reached") and info.get("m4h_v432_pkg_ready")
                and info.get("m4h_v432_audit_sound") and sha8 and sha8 in info.get("m4h_v432_rec", "")):
            print("ERROR: v4.3.2 macros are filled but MILESTONE_H.md lacks matching V-eval8 reached/"
                  "package_ready/AUDIT SOUND record; README left unchanged", file=sys.stderr)
            return 2

    extras = evidence_extras(macros, info, m4h_verdict, figs)
    date = args.date or _dt.date.today().isoformat()
    ctx = Ctx(macros, extras)
    block = build_block(ctx, figs, args.figures, args.numbers, date, args.v_eval3, len(macros),
                        v43_ready=v43_ready, v432_ready=v432_ready)
    ctx.audit = True
    saved = list(WARNINGS)
    audit_text = build_block(ctx, figs, args.figures, args.numbers, date, args.v_eval3, len(macros),
                             v43_ready=v43_ready, v432_ready=v432_ready)
    WARNINGS[:] = saved
    for snip in audit_digits(audit_text):
        warn(f"literal number in template text (no provenance): ...{snip}...")

    try:
        old = args.readme.read_text(encoding="utf-8")
        old_block = current_block(old)
    except OSError as exc:
        if not args.dry_run:
            print(f"ERROR: cannot read {args.readme}: {exc}", file=sys.stderr)
            return 2
        old, old_block = None, None
    except ValueError as exc:
        print(f"ERROR: {exc}; README left unchanged", file=sys.stderr)
        return 2
    # Without --date, keep the old date when nothing but the date would change.
    if (args.date is None and old_block is not None
            and DATE_LINE.sub(r"\1DATE", old_block) == DATE_LINE.sub(r"\1DATE", block)):
        block = old_block

    blocked = bool(WARNINGS) and not args.allow_warnings
    if args.dry_run:
        print(block)
    elif blocked:
        print(f"ERROR: {len(WARNINGS)} warning(s); README left unchanged "
              "(fix the inputs, or use --allow-warnings)", file=sys.stderr)
    else:
        new = splice(old, block)
        if new != old:
            atomic_write(args.readme, new)
            print(f"updated {args.readme} (results block, {len(block.splitlines())} lines)")
        else:
            print(f"{args.readme} already up to date")
    print(f"M4H final verdict used: {'yes' if m4h_verdict else 'no'}; warnings: {len(WARNINGS)}")
    return 3 if blocked else 0


if __name__ == "__main__":
    sys.exit(main())
