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
  research/r6_m4_redesign/verification/v_eval3/results.json  only if it carries a FINAL
      M4H verdict; partial outputs are never used.

Rules:
  * Every number in the block comes from a macro value or an evidence file read here.
    The static Korean templates carry no result numbers; a self-audit warns if one does.
  * A missing macro prints a warning and shows "—"; the README is never left half-written.
  * No file-ID -> key mapping and no per-key data are read or written.
  * All results are simulation-only under an assumed noise model.

Usage:
  .venv/bin/python -I tools/update_readme.py [--date YYYY-MM-DD] [--dry-run]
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

WARNINGS: list[str] = []


def warn(msg: str) -> None:
    if msg not in WARNINGS:
        WARNINGS.append(msg)
        print(f"WARNING: {msg}", file=sys.stderr)


def rel(p: Path) -> str:
    """Repository-relative POSIX path (used for README links and images)."""
    return p.resolve().relative_to(REPO).as_posix()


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
    s = s.replace("{,}", ",").replace("\\%", "%")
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
    if head:
        out["dec_n"] = len(re.findall(r"^\|\s*\d+\s*\|", body, re.M)) or None
        out["dec_anchor"] = gh_slug(head)
        out["dec_pending"] = "사후 확인은 아직 없다" in body
    else:
        warn("section '결정 보완' not found in MILESTONE.md")
        out.update(dec_n=None, dec_anchor="", dec_pending=False)

    mh = read_text(MILESTONE_H)
    hids = table_ids(mh, r"^\|\s*ID\s*\|\s*기준")
    out["m4h_crit"] = id_range(hids)
    out["m4h_crit_n"] = len(hids) if hids else None
    mo = re.search(r"주 설계:\s*([^|\n]+?\([^)]*\)),\s*고정 N_T\s*=\s*([\d,]+)", mh)
    out["m4h_design"] = mo.group(1).strip() if mo else None
    out["m4h_nt"] = mo.group(2) if mo else None
    _, rec = section(mh, r"^판정 기록")
    out["m4h_record_empty"] = (not rec.strip()) or ("아직 없음" in rec)

    rp = read_text(REPORT)
    mo = re.search(r"^###\s+((\d+\.\d+)\s+한계[^\n]*)$", rp, re.M)
    if mo:
        out["rep_lim_sec"] = mo.group(2)
        out["rep_lim_anchor"] = gh_slug(mo.group(1))
    else:
        warn("limitations section not found in REPORT_M4_재설계.md")
        out.update(rep_lim_sec=None, rep_lim_anchor="")
    return out


M4H_FINAL = re.compile(r"(NOT[ _]REACHED|REACHED|미도달|도달)", re.I)
M4H_NONFINAL = {"running", "partial", "in_progress", "in progress", "draft", "pending"}
M4H_VERDICT_PATHS = [("verdict", "overall"), ("verdict", "milestone"), ("overall_verdict",), ("verdict",)]
# Same candidate key paths as paper/scripts/make_numbers.py (not imported on purpose).
M4H_FIELDS = {
    "MfourHPallKmedian": ([("verdict", "H3", "p_all10", "K-median"), ("H3", "p_all10", "K-median")], "p"),
    "MfourHPallKlayered": ([("verdict", "H3", "p_all10", "K-layered"), ("H3", "p_all10", "K-layered")], "p"),
    "MfourHPallKmedianXOnePtFive": ([("verdict", "H3", "p_all10", "K-median-x1.5"),
                                     ("H3", "p_all10", "K-median-x1.5")], "p"),
    "MfourHFalseCert": ([("verdict", "H3", "false_cert_total"), ("H3", "false_cert_total")], "int"),
    "MfourHCapSumMax": ([("verdict", "H4", "cap_sum_max_s"), ("H4", "cap_sum_max_s")], "s1"),
}


def _dig(data, path):
    cur = data
    for k in path:
        cur = cur[k]
    return cur


def m4h_final(path: Path):
    """(verdict string, data) if v_eval3 results carry a FINAL verdict, else (None, None)."""
    if not path.exists():
        return None, None
    try:
        data = read_json(path)
    except ValueError as exc:
        warn(f"{exc}; M4H treated as in progress")
        return None, None
    if not isinstance(data, dict):
        return None, None
    if str(data.get("status", "final")).strip().lower() in M4H_NONFINAL:
        return None, None
    for p in M4H_VERDICT_PATHS:
        try:
            cur = _dig(data, p)
        except (KeyError, TypeError, IndexError):
            continue
        cands = [cur] if isinstance(cur, str) else (
            [cur.get(k) for k in ("overall", "milestone", "M4H", "final")] if isinstance(cur, dict) else [])
        for c in cands:
            if isinstance(c, str) and M4H_FINAL.search(c):
                return c, data
    return None, None


def m4h_label(verdict: str) -> str:
    if re.search(r"NOT[ _]REACHED|미도달", verdict, re.I):
        return "미도달"
    return "도달"


# ---------------------------------------------------------------------------
# Korean figure titles and captions (templates; numbers only via placeholders)
# ---------------------------------------------------------------------------

FIG_KO = {
    "fig1_concept": (
        "개념: 동적 회로와 블라인드 인증 절차",
        "(a) 제어 큐비트 하나를 재활용하는 반고전 위상 추정 회로입니다. 레지스터 a는 G의 배수 "
        "{numMa}단계, 레지스터 b는 Q = [d]G의 배수 {numMb}단계를 더하고, 단계마다 중간 측정·피드포워드 "
        "위상 보정·조건부 리셋을 씁니다. (b) KAT 관문, KAT 데이터로만 정한 샷 수, 블라인드 표적, "
        "분석자의 규칙 S, 봉인 대응표를 가진 심판으로 이어지는 인증 절차입니다.",
    ),
    "fig2_resources": (
        "자원: CZ 수와 손익분기",
        "(a) 키당 회로의 CZ 수입니다. 원본 {czPackage}개(키 {numPackageKey}만)가 판정 설계 L-direct "
        "{czLdirectMin}–{czLdirectMax}개, 하드웨어 권고 설계 H-direct {czHdirectMin}–{czHdirectMax}개로 "
        "줄었고, 빗금 친 L-merged는 회로에서 키가 드러나므로 판정에 쓰지 않습니다. (b) H-direct에 항등 CZ "
        "쌍을 넣어 키울 때 규칙 R의 최악 키 N90입니다. K-median에서 N90 기준선({breakevenTargetLow}, "
        "{breakevenTargetHigh})과 만나는 CZ 수는 약 {breakevenKmedianLow}, {breakevenKmedianHigh}입니다"
        "(규칙 S로는 다시 계산하지 않음).",
    ),
    "fig3_power": (
        "규칙 S의 검정력",
        "규칙 S로 정답 키가 인증될 확률을 키당 샷 수 N에 대해 그렸습니다. 굵은 선은 최악 키, 가는 선은 "
        "키별 몬테카를로 점입니다. 최악 키 N90은 K-median에서 L-direct {nNinetyLdirectKmedian}, "
        "H-direct {nNinetyHdirectKmedian}, K-layered에서 L-direct {nNinetyLdirectKlayered}, "
        "H-direct {nNinetyHdirectKlayered}입니다(시뮬레이션 법칙에 맞춘 표본 내 값).",
    ),
    "fig4_margins": (
        "잡음 열화와 클래스 (ii) 여유",
        "모든 오류율을 K-median의 f배로 키울 때 키 {numKeys}개 중 가장 작은 클래스 (ii) 여유입니다. "
        "음수 구간(분홍)에서는 거짓 인증 상한이 성립하지 않습니다. L-direct의 동결 통계량은 "
        "×{facThree}까지 양수지만 ×{facFour}에서 키 {negKeysFrozenLdirectXFour}개가 음수가 되고, "
        "처음 제안한 통계량 g는 ×{facTwo}에서 이미 키 {negKeysSpecGLdirectXTwo}개가 음수입니다.",
    ),
    "fig5_campaign": (
        "캠페인 운용 특성과 QPU 예산",
        "(a) 표적 {numKeys}개가 모두 인증될 확률입니다. 등록된 L-direct 적응형 캠페인 v3는 K-median "
        "{pAllTenKmedian}, K-layered {pAllTenKlayered}이고 ×{facOnePtFive} 이상에서는 인증 없이 멈춥니다. "
        "H-direct 고정 N = {numHDirectFixedNT} 계획(표적만, KAT 관문 제외)은 ×{facOnePtFive}에서도 "
        "{pAllTenFixedHdirectKmedianXOnePtFive}입니다. (b) 캠페인 경로별 모형 QPU 시간입니다. 허용된 "
        "최악 경로는 {qpuWorstBase} s(비관·PUB마다 {qpuWorstPessPerPub} s)이고 한도 {critElimitS} s "
        "아래입니다. job별 max_execution_time 상한은 그림에 없습니다.",
    ),
    "fig6_agreement": (
        "독립 재시뮬레이션: Aer 대 dmsim",
        "(a) Aer 데이터와 dmsim 정확 법칙에서 얻은 규칙 S 인증 확률의 차이입니다. 캠페인 N "
        "{nCampA} / {nCampB}에서 차이는 {aerMaxdPSixK} / {aerMaxdPEightK}이고, 가파른 구간에서도 "
        "최대 {aerMaxdPSteepDirect}(허용 {critGtol})입니다. (b) 신호 비율 추정의 차이입니다. "
        "\\|Δη\\|는 V-eval2 자체 Aer에서 {aerMaxdEtaOwn}, W6b 파일 전체에서 {aerMaxdEtaAllW} "
        "이하입니다. 두 시뮬레이터는 같은 잡음 모형 정의를 쓰므로 구현만 확인합니다.",
    ),
    "fig7_nulls": (
        "귀무 검정",
        "세 귀무(균일, 주변분포 곱, 다른 키 회로)에서 독립성 검정(원)과 최선의 틀린 키 쌍 검정(네모)의 "
        "최대 로그 e-값을 문턱 {logThreshold} nats와 비교했습니다. 모든 행에서 둘 중 하나는 늘 문턱 "
        "아래였고, 거짓 인증은 V-eval2 {vevalNullTrialsTotal}회 중 {ev_vevalFalse}회, W6a "
        "{nullTrialsWSixA}회 중 {ev_w6aFalse}회입니다.",
    ),
}


# ---------------------------------------------------------------------------
# Block assembly
# ---------------------------------------------------------------------------

def evidence_extras(macros: dict, v3_verdict, v3_data) -> dict:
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

    ex.update(milestone_info())

    # M4H values: only with a FINAL v_eval3 verdict; macros first, else the file itself.
    if v3_verdict:
        ex["m4h_verdict"] = m4h_label(v3_verdict)
        for name, (paths, kind) in M4H_FIELDS.items():
            mm = macros.get(name)
            val = tex_to_md(mm.get("tex")) if mm else None
            if val is None:
                for p in paths:
                    try:
                        raw = _dig(v3_data, p)
                    except (KeyError, TypeError, IndexError):
                        continue
                    if isinstance(raw, (int, float)) and not isinstance(raw, bool):
                        val = (f"{raw:.4f}" if kind == "p" else fmt_int(raw) if kind == "int"
                               else f"{raw:.1f}")
                        break
            ex[name] = val
    return ex


def build_block(ctx: Ctx, figs: dict, figs_path: Path, nums_path: Path, date: str,
                v3_path: Path, n_macros: int) -> str:
    t = ctx.t
    ex = ctx.extras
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
    if ex.get("m4h_verdict"):
        L.append(t("- **M4H 최종 판정: {m4h_verdict}.** M4H는 하드웨어 실행 준비가 시뮬레이션에서 "
                   "증명되었는지를 판정합니다. 주 설계는 {m4h_design}, 고정 N_T = {m4h_nt}입니다. 기준은 "
                   "{m4h_crit} {m4h_crit_n}개입니다. 근거는 `verification/v_eval3/results.json`입니다."))
    else:
        L.append(t("- **M4H 진행 중.** M4H는 하드웨어 실행 준비가 시뮬레이션에서 증명되었는지를 판정합니다. "
                   "주 설계는 {m4h_design}, 고정 N_T = {m4h_nt}입니다. 기준은 {m4h_crit} {m4h_crit_n}개입니다. "
                   "아직 최종 판정이 없습니다. 진행 중인 중간 결과는 여기에 싣지 않습니다."))
    L += [
        "- **원본 패키지 대비 핵심 변화.**",
        t("  - 같은 키(d\\* = {numPackageKey}) 회로의 CZ 수: 원본 {czPackage}개 → L-direct "
          "{czLdirectRefKey}개(약 {czReductionFactor}배 감소) → H-direct {czHdirectRefKey}개."),
        t("  - 원본 회로의 신호 비율 η는 R1의 잡음 설정 {numROneSettings}개 모두에서 {etaPackageMax} "
          "이하였습니다. 이 수준에서는 예산 안에 인증할 수 없었습니다."),
        t("  - 재설계 회로(L-direct)는 K-median 잡음에서 키당 {nD}샷으로 키 {numKeys}개를 모두 인증합니다."),
        "  - 거짓 인증 상한을 대표본 근사(규칙 R)에서 유한표본 증명(규칙 S)으로 바꿨습니다.",
        "  - 블라인드 절차(KAT 관문, 카나리아, 봉인 대응표를 가진 심판)를 사전 등록했습니다.",
        "",
        "### 핵심 수치",
        "",
        t("값은 `paper/numbers_manifest.json`의 매크로에서 가져옵니다. 매크로마다 근거 파일과 키 경로가 "
          "적혀 있습니다."),
        "",
        "| 항목 | 값 | 조건 |",
        "|:--|:--|:--|",
        t("| CZ 수 (키당 회로) | 원본 {czPackage} → L-direct {czLdirectMin}–{czLdirectMax}, H-direct "
          "{czHdirectMin}–{czHdirectMax} | 원본은 키 {numPackageKey} 회로 하나입니다. 재설계는 T5 레이아웃, "
          "({numMa},{numMb})이고, 범위는 키 {numKeys}개의 최소–최대입니다. |"),
        t("| 키당 거짓 인증 상한 | ≤ {boundPerKey} (기준 ≤ {critFbound}) | 규칙 S, α₁ = α₂ = {alphaOne}. "
          "데이터 법칙이 클래스 (i)(독립동일 곱 법칙) 또는 (ii)(진짜 키의 여유가 음수가 아님)에 속할 때만 "
          "성립합니다. 하드웨어 법칙이 여기에 속하는지는 보이지 않았습니다. 표적 {numKeys}개를 합한 상한은 "
          "{boundCampaign}입니다. |"),
        t("| K-median 최소 P(인증), N = {nD} | {vevalMinPSixK} | 키별 최소, 키당 {vevalTrialsPerKey}회"
          "(V-eval2, L-direct). N = {nS}에서는 {vevalMinPFiveK}입니다. |"),
        t("| 최악 키 N90 (K-median, 규칙 S) | L-direct {nNinetyLdirectKmedian}, H-direct "
          "{nNinetyHdirectKmedian} | 키당 샷 수입니다. 시뮬레이션 법칙에 맞춘 표본 내 값입니다(W6a). |"),
        t("| 등록 절차 P(표적 {numKeys}개 모두 인증) | K-median {pAllTenKmedian} (Wilson 하한 "
          "{pAllTenKmedianWilsonLo}), K-layered {pAllTenKlayered}, K-median ×{facOnePtFive} "
          "{pAllTenKmedianXOnePtFive} | L-direct 적응형 캠페인 v3, 시나리오당 {campaignTrials}회(W7). "
          "V-eval2 재구현의 K-median 값도 {vevalProtocolPAll}입니다. ×{facOnePtFive}에서는 거짓 인증 없이 "
          "멈춥니다(STOP). |"),
        t("| 허용 최악 QPU 경로 | {qpuWorstBase} s (PUB마다 {qpuWorstBasePerPub} s, 비관 {qpuWorstPess} / "
          "{qpuWorstPessPerPub} s) | 한도는 {critElimitS} s({critEtotalS} s의 {critEpct}%)입니다. R5 시간 "
          "모형(가정)의 값이고, 보정 샷을 포함합니다. 실제 샷당 비용이 {perShotThrOneTwoS} ms를 넘으면 "
          "한도를 넘습니다. |"),
        t("| H-direct 고정 N_T = {numHDirectFixedNT} 계획 비용 | {qpuHdirectFixedBase} s (비관 PUB마다 "
          "{qpuHdirectFixedPessPerPub} s) | M4H 주 설계의 계획입니다. KAT 관문을 포함한 끝에서 끝까지 "
          "성능은 M4H에서 검증합니다. |"),
        t("| 귀무 시행의 거짓 인증 | V-eval2 {vevalNullTrialsTotal}회 중 {ev_vevalFalse}회, W6a "
          "{nullTrialsWSixA}회 중 {ev_w6aFalse}회 | 귀무는 균일, 주변분포 곱, 다른 키 회로입니다. W7 운용 "
          "특성 표 {ocTables}개에서도 거짓 인증은 {ocFalseCert}회입니다. 상한 수준({boundPerKey})은 "
          "몬테카를로로 확인할 수 없으므로 일관성 점검입니다. |"),
        t("| Aer 대 dmsim 차이 | 캠페인 N {nCampA} / {nCampB}에서 \\|ΔP(인증)\\| = {aerMaxdPSixK} / "
          "{aerMaxdPEightK}, 가파른 구간 최대 {aerMaxdPSteepDirect}(허용 {critGtol}), \\|Δη\\| ≤ "
          "{aerMaxdEtaOwn} | V-eval2가 로더, 규칙 S, Aer 회로를 다시 구현했습니다. 두 경로는 같은 잡음 "
          "모형 정의를 쓰므로 구현만 확인합니다. |"),
    ]
    if ex.get("m4h_verdict"):
        L.append(t("| M4H 끝에서 끝까지 (캠페인 v4) | K-median {MfourHPallKmedian}, K-layered "
                   "{MfourHPallKlayered}, ×{facOnePtFive} {MfourHPallKmedianXOnePtFive}; 거짓 인증 "
                   "{MfourHFalseCert}회; job 상한 합 최대 {MfourHCapSumMax} s | V-eval3 최종 판정"
                   "({m4h_verdict})의 값입니다. 기준은 각각 {hThreeKmedian}, {hThreeKlayered}, "
                   "{hThreeXOnePtFive} 이상입니다. |"))
    else:
        L.append(f"| M4H 끝에서 끝까지 (캠페인 v4) | {DASH} (진행 중) | 최종 판정 전에는 중간 결과를 "
                 "싣지 않습니다. |")

    # ---- figures
    L += ["", "### 그림", "",
          t("그림은 `paper/figures/`에 있고, 모두 시뮬레이션 결과입니다. 캡션은 `figures/manifest.json`의 "
            "초안과 그림 내용을 짧게 옮긴 것입니다."),
          ""]
    for i, name in enumerate(sorted(figs), start=1):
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
            cap = t(cap)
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
    rp = rel(REPORT)
    dec_link = f"{ms}#{ex.get('dec_anchor', '')}" if ex.get("dec_anchor") else ms
    lim_link = f"{rp}#{ex.get('rep_lim_anchor', '')}" if ex.get("rep_lim_anchor") else rp
    if ex.get("dec_pending"):
        dec_status = "사용자의 사후 확인은 아직 없습니다."
    else:
        warn("could not confirm the user-confirmation status of the interpretation decisions")
        dec_status = "확인 상태는 MILESTONE.md를 보십시오."
    L += ["### 해석 결정과 한계", "",
          t("- M4R 판정은 기준 문구와 다르게 적용한 자동승인 해석 결정 {dec_n}개에 기댑니다. {dec_status} "
            "([결정 보완 표]({dec_link}))", dec_status=dec_status, dec_link=dec_link),
          "- 모든 결과는 가정 잡음 모형의 시뮬레이션입니다. 크로스토크, 누설, 결맞는 오류, 드리프트는 "
          "모형에 없습니다. 하드웨어 성공을 보장하지 않습니다.",
          t("- 암호 해독이 아닙니다. 오라클을 만들려면 점 {numGroupOrder}개를 고전적으로 열거해야 합니다."),
          "- 독립 검증과 보고서 검토는 모두 같은 모델(Claude)의 에이전트가 했습니다. 맥락, 코드, 데이터 "
          "수준의 분리이며, 모델 수준의 독립은 아닙니다.",
          "- 규칙 S 증명(`w6_rigorous/THEOREM.md`)은 사람이나 외부 기관이 검토하지 않았습니다.",
          "- 현재 파일 ID는 키와 연결되어 모두 노출된 것으로 봅니다. 블라인드 실행에는 새 ID와 분석자 "
          "격리가 필요합니다. 이것은 캠페인 v4의 일입니다.",
          t("- 예산 한도는 R5 시간 모형의 예측입니다. 실제로 지출을 끊는 것은 job별 max_execution_time "
            "등록값입니다. 캠페인 v3의 등록값은 N_T가 크면 합이 {capSumAtTwentyK}–{capSumAtCap} s가 될 수 "
            "있어 한도 {critElimitS} s를 넘습니다. 캠페인 v4에서 고칩니다(M4H 기준 H4)."),
          t("- 전체 한계 목록은 [보고서 §{rep_lim_sec}]({lim_link})에 있습니다.", lim_link=lim_link),
          ""]

    # ---- documents
    docs = [
        (rp, "M4 재설계 보고서(목표, 결과, 한계, 후속 작업)"),
        (ms, t("M4R 기준 {m4r_crit}, 판정 기록, 해석 결정 표")),
        (rel(MILESTONE_H), t("M4H 기준 {m4h_crit}과 자동승인 결정")),
        (rel(PAPER) + "/", "논문 LaTeX 초안(`main.tex`), 수치 매크로(`numbers.tex`, "
                           "`numbers_manifest.json`), 그림(`figures/`), 생성 스크립트(`scripts/`)"),
        (rel(R6 / "goldfish_review_report.md"), "보고서 검토 기록"),
        ("REPORT_v5_재검증과_연구진행.md", "원본 패키지 재검증 종합 보고서"),
    ]
    L += ["### 문서 안내", ""]
    for target, desc in docs:
        if not (REPO / target.rstrip("/")).exists():
            warn(f"linked document {target} does not exist")
        label = Path(target.rstrip("/")).name + ("/" if target.endswith("/") else "")
        L.append(f"- [`{label}`]({target}): {desc}.")
    L.append("")

    m4h_used = "반영함" if ex.get("m4h_verdict") else "없음(진행 중)"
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

def splice(readme: str, block: str) -> str:
    # Markers count only when they stand alone on a line, so quoting them elsewhere is harmless.
    bs = [m.start() for m in re.finditer(r"^" + re.escape(BEGIN) + r"[ \t]*$", readme, re.M)]
    es = [m.start() for m in re.finditer(r"^" + re.escape(END) + r"[ \t]*$", readme, re.M)]
    if len(bs) > 1 or len(es) > 1:
        raise ValueError("README has more than one RESULTS marker pair; fix it by hand")
    b, e = (bs[0] if bs else -1), (es[0] if es else -1)
    if b >= 0 and e > b:
        return readme[:b] + block + readme[e + len(END):]
    if (b >= 0) != (e >= 0) or (b >= 0 and e < b):
        raise ValueError("README has an unmatched or misordered RESULTS marker; fix it by hand")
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
    ap.add_argument("--date", default=_dt.date.today().isoformat(), help="date for the '마지막 갱신' line")
    ap.add_argument("--readme", type=Path, default=DEFAULT_README)
    ap.add_argument("--numbers", type=Path, default=DEFAULT_NUMBERS)
    ap.add_argument("--figures", type=Path, default=DEFAULT_FIGURES)
    ap.add_argument("--v-eval3", type=Path, default=DEFAULT_V_EVAL3, dest="v_eval3")
    ap.add_argument("--dry-run", action="store_true", help="print the block; do not write README")
    args = ap.parse_args(argv)

    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", args.date):
        print("ERROR: --date must be YYYY-MM-DD", file=sys.stderr)
        return 2
    try:
        nums = read_json(args.numbers)
        macros = {m["name"]: m for m in nums["macros"]}
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"ERROR: numbers manifest unusable ({exc}); README left unchanged", file=sys.stderr)
        return 2
    try:
        figs = read_json(args.figures).get("figures", {})
    except (OSError, ValueError, AttributeError) as exc:
        warn(f"figures manifest unusable ({exc}); figures section left empty")
        figs = {}

    v3_verdict, v3_data = m4h_final(args.v_eval3)
    extras = evidence_extras(macros, v3_verdict, v3_data)
    if not v3_verdict and not extras.get("m4h_record_empty", True):
        warn("MILESTONE_H.md has a verdict record but v_eval3 has no final verdict; M4H shown as in progress")

    ctx = Ctx(macros, extras)
    block = build_block(ctx, figs, args.figures, args.numbers, args.date, args.v_eval3, len(macros))
    ctx.audit = True
    saved = list(WARNINGS)
    audit_text = build_block(ctx, figs, args.figures, args.numbers, args.date, args.v_eval3, len(macros))
    WARNINGS[:] = saved
    for snip in audit_digits(audit_text):
        warn(f"literal number in template text (no provenance): ...{snip}...")

    if args.dry_run:
        print(block)
    else:
        try:
            old = args.readme.read_text(encoding="utf-8")
        except OSError as exc:
            print(f"ERROR: cannot read {args.readme}: {exc}", file=sys.stderr)
            return 2
        try:
            new = splice(old, block)
        except ValueError as exc:
            print(f"ERROR: {exc}; README left unchanged", file=sys.stderr)
            return 2
        if new != old:
            atomic_write(args.readme, new)
            print(f"updated {args.readme} (results block, {len(block.splitlines())} lines)")
        else:
            print(f"{args.readme} already up to date")
    print(f"M4H final verdict used: {'yes' if v3_verdict else 'no'}; warnings: {len(WARNINGS)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
