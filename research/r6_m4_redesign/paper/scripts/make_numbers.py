"""make_numbers.py -- write paper/numbers.tex with \\newcommand macros for every
headline number used in the paper.  Each macro is read from an evidence file by
an explicit key path (recorded in a comment next to the macro), or derived from
such values by a stated formula.  Nothing is typed by hand.

Also writes paper/numbers_manifest.json (macro -> value, source, keys, sha256).

M4H placeholders: macros of milestone M4H (campaign v4 rev 1) default to
\\textbf{[pending M4H]}.  With --m4h auto (default) they are filled only if three
records agree on a FINAL verdict (v0.3; see m4h_crosscheck()): the single verifier
research/r6_m4_redesign/verification/v_eval3/results.json (verdict dict with an anchored
'overall' and decided H1..H8, or the v0.2 form: final 'status' + bare verdict), the parallel
judge results_parallel.json (final 'status', same verdict and H1..H8, same campaign sha256)
and the final-verdict record of MILESTONE_H.md that names V-eval3; and only if every
registered M4H macro resolves and passes its checks.  Otherwise all M4H macros stay
placeholders; partial outputs are never used.
--m4h off keeps all placeholders; --m4h require fails unless all of the above hold.

Privacy: no file-ID -> key mapping and no per-key data in file-ID order are read
or written.  Simulation-only results under an assumed noise model.

Usage:  .venv/bin/python -I paper/scripts/make_numbers.py [--m4h auto|off|require]
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path

PAPER = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PAPER))
import evlib as ev  # noqa: E402

OUT_TEX = PAPER / "numbers.tex"
OUT_JSON = PAPER / "numbers_manifest.json"
V_EVAL3 = "r6_m4_redesign/verification/v_eval3/results.json"
# Key of verification/v_eval2/out/e6_D.json > fixed at which criterion D is quoted (audit v0.1 M7):
# \vevalMinPSixK, \vevalTrialsPerKey and the printed N (\nDeval) all come from this one key.
E6_D_N_KEY = "6144"

_DIG = ["Zero", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine"]


def mname(*parts: str) -> str:
    """CamelCase LaTeX-safe macro name (letters only): digits -> words, '.' -> 'Pt'."""
    out = []
    for p in parts:
        p = str(p).replace("K-", "K").replace(".", " Pt ").replace("×", " x ")
        for tok in re.split(r"[^A-Za-z0-9]+", p):
            if not tok:
                continue
            buf = ""
            for ch in tok:
                buf += _DIG[int(ch)] if ch.isdigit() else ch
            out.append(buf if not out else buf[:1].upper() + buf[1:])
    name = "".join(out)
    if not re.fullmatch(r"[A-Za-z]+", name):
        raise ValueError(f"bad macro name {name!r}")
    return name


# ---------------------------------------------------------------------------
# formatting
# ---------------------------------------------------------------------------

def f_int(v) -> str:
    return f"{int(round(v)):,}".replace(",", "{,}")


def f_fix(d):
    return lambda v: f"{v:.{d}f}"


def f_sci(d=1):
    def f(v):
        if v == 0:
            return "0"
        sign = "-" if v < 0 else ""
        e = int(math.floor(math.log10(abs(v))))
        m = round(abs(v) / 10 ** e, d)
        if m >= 10:
            m /= 10
            e += 1
        if d == 0 and abs(m - 1) < 1e-12:
            return rf"\ensuremath{{{sign}10^{{{e}}}}}"
        return rf"\ensuremath{{{sign}{m:.{d}f}\times10^{{{e}}}}}"
    return f


def f_fixs(d):
    """Fixed decimals with a typographic minus sign for negative values."""
    return lambda v: (r"\ensuremath{-}" if v < 0 else "") + f"{abs(v):.{d}f}"


def f_margin(v):
    """Raw margins: 2 significant digits below 1e-3, else 4 decimals; typographic minus."""
    a = abs(v)
    body = f"{a:.2g}" if a < 1e-3 else f"{a:.4f}".rstrip("0")
    return (r"\ensuremath{-}" if v < 0 else "") + body


def f_pct(d=0):
    return lambda v: f"{100 * v:.{d}f}\\%"


def f_pct_hu(d=0):
    """Percent with round-half-up on the decimal representation (5.35 -> 5.4, not 5.3)."""
    from decimal import Decimal, ROUND_HALF_UP
    q = Decimal(1).scaleb(-d)
    return lambda v: f"{(Decimal(repr(v)) * 100).quantize(q, rounding=ROUND_HALF_UP)}\\%"


def tex_escape(s: str) -> str:
    rep = {"\\": r"\textbackslash{}", "&": r"\&", "%": r"\%", "$": r"\$", "#": r"\#",
           "_": r"\_", "{": r"\{", "}": r"\}", "~": r"\textasciitilde{}", "^": r"\^{}"}
    return "".join(rep.get(c, c) for c in s)


# ---------------------------------------------------------------------------
# builder
# ---------------------------------------------------------------------------

class Numbers:
    def __init__(self):
        self.rec = ev.Recorder()
        self.items: list[dict] = []
        self.names: set[str] = set()
        self._cache: dict[str, ev.Node] = {}

    def node(self, f: str) -> ev.Node:
        if f not in self._cache:
            self._cache[f] = self.rec.json(f)
        return self._cache[f]

    def get(self, f: str, keys: tuple):
        cur = self.node(f)
        for k in keys:
            if isinstance(cur, ev.Node) and cur.is_list:
                cur = cur[int(k)]
            else:
                cur = cur[k]
        return cur

    def add(self, group, name, value, fmt, source, note=""):
        if name in self.names:
            raise ValueError(f"duplicate macro {name}")
        self.names.add(name)
        tex = fmt(value) if callable(fmt) else str(fmt)
        self.items.append({"group": group, "name": name, "value": value, "tex": tex,
                           "source": source, "note": note})

    def num(self, group, name, f, keys, fmt, note=""):
        v = self.get(f, keys)
        self.add(group, name, v, fmt, f"{f} :: {' > '.join(map(str, keys))}", note)
        return v

    def derived(self, group, name, value, fmt, formula):
        self.add(group, name, value, fmt, f"derived: {formula}")
        return value

    def regex(self, group, name, f, pattern, fmt, gi=1, cast=float):
        v = self.rec.regex(f, pattern, gi, cast=cast)
        self.add(group, name, v, fmt, f"{f} :: regex /{pattern}/ group {gi}")
        return v


# ---------------------------------------------------------------------------
# M4H -- core binding (v0.3, 2026-12-07; owner: core M4H binding)
# ---------------------------------------------------------------------------
# Audit v0.1 m18, revised for v0.3 after inspecting the final files.  The M4H macros are filled
# only if three records agree on a FINAL verdict for the same campaign registration:
#   (1) single verifier V_EVAL3 (verification/v_eval3/results.json).  Its 'verdict' is either a
#       bare final string (v0.2 form; then an explicit final 'status' is required) or a dict
#       whose 'overall' entry is an anchored final verdict ("MILESTONE M4H REACHED") and whose
#       H1..H8 entries all carry a decided judgement (MET / NOT MET, optionally followed by one
#       parenthesised condition) that is consistent with 'overall'.  A 'status' that is present
#       but not final refuses.  The final file has no 'status': its finality is established by
#       (2) and (3), never by results.json alone.
#   (2) parallel judge V_EVAL3_PAR (results_parallel.json): explicit final 'status', anchored
#       'verdict', H1..H8 judgements consistent with it, no stale part.
#   (3) MILESTONE_H.md, section "판정 기록": every heading "### 최종 판정 ..." that names V-eval3
#       must read "— 도달" or "— 미도달" with one and the same verdict, quote the overall string
#       of (1) and give the campaign sha256 of (1) (first 8 and last 6 hex digits).
# The verdicts of (1), (2) and (3), the H1..H8 judgements of (1) and (2) and the campaign sha256
# of (1) and (2) must be equal, and every registered M4H macro (M4H_SPECS) must resolve and pass
# its consistency checks.  Otherwise ALL M4H macros stay placeholders (--m4h auto, WARNING) or
# the build stops (--m4h require).  Partial or running outputs are never used.  The bound
# campaign is v4 rev 1; v4.1 results (w13_campaign_v4_1, verification/v_eval4) are not read here.
V_EVAL3_PAR = "r6_m4_redesign/verification/v_eval3/results_parallel.json"
MILESTONE_H = "r6_m4_redesign/MILESTONE_H.md"
M4H_FINAL = re.compile(r"^\s*(?:(?:MILESTONE\s+)?M4H\s*[:=-]?\s*)?(NOT[ _]REACHED|REACHED|미도달|도달)\s*[.!]?\s*$",
                       re.I)
M4H_CRIT = re.compile(r"^\s*(NOT MET|MET)(?:\s*\([^()]*\))?\s*$", re.I)
M4H_FINAL_STATUS = {"final", "complete", "completed", "done", "closed"}
M4H_NONFINAL_STATUS = {"running", "partial", "in_progress", "in progress", "draft", "pending"}
M4H_CRITERIA = tuple(f"H{i}" for i in range(1, 9))
M4H_RECORD_HEAD = re.compile(r"^###\s*최종 판정(.*)$", re.M)
M4H_RECORD_VERDICT = re.compile(r"^\s*[—–-]+\s*(미도달|도달)(?![가-힣])")


def m4h_norm(s):
    """'MILESTONE M4H REACHED' / 'REACHED' / '도달' -> 'REACHED'; 'NOT REACHED' / '미도달' ->
    'NOT REACHED'; anything else (e.g. 'H1-H3 reached') -> None."""
    if not isinstance(s, str):
        return None
    m = M4H_FINAL.match(s)
    if not m:
        return None
    w = m.group(1)
    return {"도달": "REACHED", "미도달": "NOT REACHED"}.get(w, w.upper().replace("_", " "))


def _m4h_criteria(d, where: str, reasons: list):
    """H1..H8 -> 'MET' / 'NOT MET' from a dict of strings or of {'verdict': str}; None if any
    criterion is missing or undecided."""
    out = {}
    for h in M4H_CRITERIA:
        v = d.get(h) if isinstance(d, dict) else None
        if isinstance(v, dict):
            v = v.get("verdict")
        m = M4H_CRIT.match(v) if isinstance(v, str) else None
        if not m:
            reasons.append(f"{where}: {h} has no decided judgement ({v!r})")
            return None
        out[h] = m.group(1).upper()
    return out


def _m4h_consistent(verdict: str, crit: dict, where: str, reasons: list) -> bool:
    if (verdict == "REACHED") != all(j == "MET" for j in crit.values()):
        reasons.append(f"{where}: overall {verdict} is inconsistent with criteria {crit}")
        return False
    return True


def m4h_final_verdict(data: dict):
    """Single verifier V_EVAL3: return (verdict, criteria or None, path of the verdict, reasons).
    verdict is None if the file does not carry a decided final verdict (see block comment)."""
    reasons: list = []
    if not isinstance(data, dict):
        return None, None, None, ["single verifier: not a JSON object"]
    st = data.get("status")
    if st is not None and str(st).strip().lower() not in M4H_FINAL_STATUS:
        return None, None, None, [f"single verifier: status {st!r} is not final"]
    v = data.get("verdict")
    if isinstance(v, str):  # v0.2 form: bare string, needs an explicit final status
        if st is None:
            return None, None, None, ["single verifier: bare verdict string without a final status"]
        n = m4h_norm(v)
        if n is None:
            return None, None, None, [f"single verifier: verdict {v!r} is not a bare final verdict"]
        return n, None, ("verdict",), []
    if not isinstance(v, dict):
        return None, None, None, ["single verifier: no verdict"]
    key = next((k for k in ("overall", "milestone", "M4H", "final") if k in v), None)
    n = m4h_norm(v.get(key)) if key else None   # the first present key decides; no fall-through
    if n is None:
        return None, None, None, [f"single verifier: verdict dict has no anchored final overall "
                                  f"verdict ({key}={v.get(key)!r})"]
    crit = _m4h_criteria(v, "single verifier", reasons)
    if crit is None or not _m4h_consistent(n, crit, "single verifier", reasons):
        return None, None, None, reasons
    return n, crit, ("verdict", key), []


def m4h_parallel_verdict(par: dict):
    """Parallel judge V_EVAL3_PAR: return (verdict, criteria, reasons)."""
    reasons: list = []
    if not isinstance(par, dict):
        return None, None, ["parallel judge: not a JSON object"]
    st = str(par.get("status", "")).strip().lower()
    if st not in M4H_FINAL_STATUS:
        return None, None, [f"parallel judge: status {par.get('status')!r} is not final"]
    n = m4h_norm(par.get("verdict"))
    if n is None:
        return None, None, [f"parallel judge: verdict {par.get('verdict')!r} is not a bare final verdict"]
    cr = par.get("criteria")
    crit = _m4h_criteria(cr, "parallel judge", reasons)
    if crit is None:
        return None, None, reasons
    stale = [h for h in M4H_CRITERIA if cr[h].get("stale") is not False] + list(par.get("stale_parts") or [])
    if stale:
        return None, None, [f"parallel judge: stale or unmarked parts {stale}"]
    if not _m4h_consistent(n, crit, "parallel judge", reasons):
        return None, None, reasons
    return n, crit, []


def m4h_milestone_record(text: str, overall, sha):
    """MILESTONE_H.md: return (verdict, reasons) of the final-verdict record(s) naming V-eval3."""
    if not isinstance(text, str) or "## 판정 기록" not in text:
        return None, ["MILESTONE_H.md: no '## 판정 기록' section"]
    body = text.split("## 판정 기록", 1)[1]
    nxt = re.search(r"^## ", body, re.M)
    body = body[:nxt.start()] if nxt else body
    recs = []
    for h in M4H_RECORD_HEAD.finditer(body):
        rest = body[h.end():]
        stop = re.search(r"^#{2,3} ", rest, re.M)
        full = h.group(0) + rest[:stop.start() if stop else len(rest)]
        if "V-eval3" not in full:
            continue
        m = M4H_RECORD_VERDICT.match(h.group(1))
        if not m:
            return None, [f"MILESTONE_H.md: final record naming V-eval3 without a 도달/미도달 verdict: "
                          f"{h.group(0).strip()!r}"]
        recs.append(("REACHED" if m.group(1) == "도달" else "NOT REACHED", full))
    if not recs:
        return None, ["MILESTONE_H.md: no '### 최종 판정' record naming V-eval3"]
    verdicts = {v for v, _ in recs}
    if len(verdicts) != 1:
        return None, [f"MILESTONE_H.md: final records naming V-eval3 disagree: {sorted(verdicts)}"]
    reasons = []
    for _, full in recs:
        if isinstance(overall, str) and overall.strip() not in full:
            reasons.append(f"MILESTONE_H.md: final record does not quote the V-eval3 verdict {overall!r}")
        if not (isinstance(sha, str) and sha[:8] in full and sha[-6:] in full):
            reasons.append("MILESTONE_H.md: final record does not name the V-eval3 campaign sha256")
    return (None, reasons) if reasons else (verdicts.pop(), [])


def m4h_crosscheck(single: dict, par: dict, ms_text: str) -> dict:
    """Agreement of the three M4H records (see block comment).  'verdict' is None unless all agree."""
    s, sc, spath, r1 = m4h_final_verdict(single)
    p, pc, r2 = m4h_parallel_verdict(par)
    reasons = r1 + r2
    sha = single.get("campaign_sha256") if isinstance(single, dict) else None
    if not (isinstance(sha, str) and re.fullmatch(r"[0-9a-f]{64}", sha)):
        reasons.append("single verifier: no campaign_sha256")
        sha = None
    if isinstance(par, dict):
        for k in ("campaign_sha256_published", "campaign_sha256_end_of_judge"):
            if par.get(k) != sha:
                reasons.append(f"campaign sha256 differs: single verifier vs parallel judge {k}")
    overall = None
    if spath is not None:
        overall = single["verdict"] if spath == ("verdict",) else single["verdict"][spath[1]]
    m, r3 = m4h_milestone_record(ms_text, overall, sha)
    reasons += r3
    if s and p and m and not s == p == m:
        reasons.append(f"DISAGREEMENT: single verifier {s}, parallel judge {p}, MILESTONE_H.md {m}")
    if sc is not None and pc is not None and sc != pc:
        reasons.append(f"DISAGREEMENT in H1..H8: single verifier {sc}, parallel judge {pc}")
    return {"verdict": None if reasons else s, "single": s, "parallel": p, "milestone_record": m,
            "criteria": sc or pc, "single_verdict_path": list(spath) if spath else None,
            "campaign_sha256": sha, "reasons": reasons}


# Registry of M4H macros: (name, description, formatter, getter).  getter(ctx) returns
# (value, source); it raises KeyError/ValueError/... if the value is missing or a consistency
# check fails.  Further specs are registered by the v0.3 block at the end of this file.
M4H_SPECS: list = []


def m4h_spec(name: str, desc: str, fmt):
    def deco(fn):
        if any(s[0] == name for s in M4H_SPECS):
            raise ValueError(f"duplicate M4H spec {name}")
        M4H_SPECS.append((name, desc, fmt, fn))
        return fn
    return deco


def m4h_need(cond, msg: str):
    if not cond:
        raise ValueError(f"consistency check failed: {msg}")


def _m4h_frac(s):
    """'10/10' or '16/16 rejected' -> (10, 10)."""
    m = re.match(r"^\s*(\d[\d,]*)\s*/\s*(\d[\d,]*)\b", str(s))
    if not m:
        raise ValueError(f"not an a/b count: {s!r}")
    return int(m.group(1).replace(",", "")), int(m.group(2).replace(",", ""))


class M4HCtx:
    """Read access for M4H getters; every leaf read goes through the recording proxy."""

    def __init__(self, nb: "Numbers", cc: dict):
        self.nb, self.cc = nb, cc
        self.have = {it["name"]: it["value"] for it in nb.items}

    def v(self, *keys):                       # value in V_EVAL3 (Node for dicts/lists)
        return self.nb.get(V_EVAL3, keys)

    def leaf(self, *keys, f=V_EVAL3):         # (value, source) of one leaf
        return self.nb.get(f, keys), f"{f} :: {' > '.join(map(str, keys))}"

    def keys(self, *keys, f=V_EVAL3):         # dict keys of a node (names, not values)
        return list(self.nb.get(f, keys).keys())

    def crit(self, h: str):                   # 'met' / 'not met' of criterion h (single verifier)
        v = self.v("verdict", h)
        m = M4H_CRIT.match(v) if isinstance(v, str) else None
        m4h_need(m and m.group(1).upper() == self.cc["criteria"][h], f"{h} judgement")
        return m.group(1).lower(), f"{V_EVAL3} :: verdict > {h} (judgement word; = {V_EVAL3_PAR} :: criteria > {h} > verdict)"


@m4h_spec("MfourHVerdict", "final M4H verdict (V-eval3 = parallel judge = MILESTONE_H.md final record)",
          lambda v: tex_escape(str(v)))
def _m4h_verdict(c):
    c.v(*c.cc["single_verdict_path"])  # record the key path
    return c.cc["verdict"], (f"{V_EVAL3} :: {' > '.join(c.cc['single_verdict_path'])} (anchored); "
                             f"= {V_EVAL3_PAR} :: verdict; = {MILESTONE_H} :: 판정 기록 > 최종 판정")


@m4h_spec("MfourHPallKmedian", "H3: P(success: all 10 targets correct, no false or invalid result), "
          "K-median, own end-to-end simulation of the v4 procedure", f_fix(4))
def _m4h_pall_kmedian(c):
    return c.leaf("H3", "scenarios", "K-median", "P_success")


@m4h_spec("MfourHPallKlayered", "H3: P(success), K-layered", f_fix(4))
def _m4h_pall_klayered(c):
    return c.leaf("H3", "scenarios", "K-layered", "P_success")


@m4h_spec("MfourHPallKmedianXOnePtFive", "H3: P(success), K-median x1.5", f_fix(4))
def _m4h_pall_x15(c):
    return c.leaf("H3", "scenarios", "K-median-x1.5", "P_success")


@m4h_spec("MfourHFalseCert", "H3: campaigns ending in a false certification, all nine scenarios", f_int)
def _m4h_false_cert(c):
    sc = c.keys("H3", "scenarios")
    camp = sum(c.v("H3", "scenarios", s, "outcomes", "failure-false-certification") for s in sc)
    tgt = sum(c.v("H3", "scenarios", s, "false_cert_targets_valid") for s in sc)
    m4h_need((camp == 0) == (tgt == 0), "false-certification campaigns vs targets")
    return camp, (f"derived: sum over {V_EVAL3} :: H3 > scenarios > * > outcomes > "
                  f"failure-false-certification ({len(sc)} scenarios)")


@m4h_spec("MfourHCapSumMax", "H4: largest sum of max_execution_time caps over the allowed paths (s)", f_int)
def _m4h_capsum(c):
    w, src = c.leaf("H4", "x3_hard_cap_table", "worst_sum_caps_s")
    sums = [c.v("H4", "cap_sums", k) for k in c.keys("H4", "cap_sums")]
    m4h_need(w == max(sums) and float(w).is_integer(), "worst cap sum = max over cap_sums, integral")
    m4h_need(w <= c.v("H4", "limit_s") == c.have["critElimitS"], "cap sum <= limit = critElimitS")
    return w, src


@m4h_spec("MfourHNullTrials", "H5: null tables, four nulls together (own Monte Carlo)", f_int)
def _m4h_null_trials(c):
    t, src = c.leaf("H5_nulls", "total_tables")
    m4h_need(t == sum(c.v("H5_nulls", "nulls", k, "tables") for k in c.keys("H5_nulls", "nulls")),
             "total_tables = sum over nulls")
    return t, src


@m4h_spec("MfourHAerDeltaEta", "H7: max |Delta eta|, own Aer runs vs own exact laws (39 runs)", f_fix(4))
def _m4h_aer_deta(c):
    v, src = c.leaf("H7", "max_abs_d_eta")
    m4h_need(v <= c.have["hSevenEta"], "max |d eta| <= hSevenEta")
    return v, src


@m4h_spec("MfourHAerDeltaP", "H7: max |Delta P_cert|, first run (2,000 tables per point), over the "
          "campaign N and the steep region", f_fix(4))
def _m4h_aer_dp(c):
    a = c.v("H7", "max_abs_dP_steep")
    b = c.v("H7", "max_abs_dP_N8192")
    m4h_need(max(a, b) <= c.have["hSevenP"], "max |dP| <= hSevenP")
    return max(a, b), f"derived: max({V_EVAL3} :: H7 > max_abs_dP_steep, H7 > max_abs_dP_N8192)"


def _m4h_kf_alarms(c):
    sc = c.keys("H3", "scenarios")
    h3 = sum(c.v("H3", "scenarios", s, "stop_reasons", "kf_alarm") for s in sc)
    kf = c.v("H7", "kf")
    h7 = sum(kf[i]["aer"]["alarm"] + kf[i]["exact"]["alarm"] for i in range(len(kf)))
    return h3 + h7, (f"derived: sum over {V_EVAL3} :: H3 > scenarios > * > stop_reasons > kf_alarm "
                     f"(campaigns) + H7 > kf > [] > aer|exact > alarm (tables)")


@m4h_spec("MfourHKFStatus", "key-free control circuit: KF alarms in the H3 campaigns and H7 tables",
          lambda v: f"{f_int(v)} alarm{'' if v == 1 else 's'}")
def _m4h_kf_status(c):
    return _m4h_kf_alarms(c)


def add_m4h(nb: Numbers, mode: str) -> dict:
    info = {"mode": mode, "file": V_EVAL3, "crosscheck_files": [V_EVAL3_PAR, MILESTONE_H],
            "used": False, "unresolved": [], "crosscheck": None}
    cc = None
    if mode != "off":
        missing = [f for f in (V_EVAL3, V_EVAL3_PAR, MILESTONE_H) if not nb.rec.exists(f)]
        if missing:
            print(f"WARNING: M4H record(s) missing: {missing}; M4H placeholders kept")
        else:
            single = json.loads((ev.RESEARCH / V_EVAL3).read_text(encoding="utf-8"))
            par = json.loads((ev.RESEARCH / V_EVAL3_PAR).read_text(encoding="utf-8"))
            ms = (ev.RESEARCH / MILESTONE_H).read_text(encoding="utf-8")
            res = m4h_crosscheck(single, par, ms)
            info["crosscheck"] = res
            if res["verdict"] is not None:
                cc = res
            else:
                print("WARNING: no agreed final M4H verdict; M4H placeholders kept:\n  - "
                      + "\n  - ".join(res["reasons"]))
    if mode == "require" and cc is None:
        raise SystemExit(f"--m4h require: no agreed final verdict in {V_EVAL3}, {V_EVAL3_PAR}, {MILESTONE_H}")
    filled = []
    if cc is not None:
        # provenance of the gate itself (sha256 + key paths in numbers_manifest.json)
        nb.get(V_EVAL3_PAR, ("status",)), nb.get(V_EVAL3_PAR, ("verdict",))
        nb.get(V_EVAL3_PAR, ("campaign_sha256_published",)), nb.get(V_EVAL3, ("campaign_sha256",))
        for h in M4H_CRITERIA:
            nb.get(V_EVAL3_PAR, ("criteria", h, "verdict"))
        nb.rec.text(MILESTONE_H)
        ctx = M4HCtx(nb, cc)
        for name, desc, fmt, fn in M4H_SPECS:
            try:
                value, source = fn(ctx)
            except (KeyError, TypeError, IndexError, ValueError, AttributeError, PermissionError) as e:
                info["unresolved"].append(name)
                print(f"WARNING: M4H macro {name} unresolved: {type(e).__name__}: {e}")
                continue
            filled.append((name, value, fmt, source, desc))
        if info["unresolved"] and mode == "require":
            raise SystemExit(f"--m4h require: unresolved M4H macros {info['unresolved']}")
    if cc is not None and not info["unresolved"]:
        for name, value, fmt, source, desc in filled:
            nb.add("M4H", name, value, fmt, source, desc)
        info["used"] = True
    else:
        # refuse to fill: every M4H macro stays a placeholder (no partial table)
        for name, desc, _fmt, _fn in M4H_SPECS:
            nb.add("M4H", name, None, r"\MfourHPending", "placeholder (no agreed final M4H verdict)", desc)
    return info


# ---------------------------------------------------------------------------
# all headline numbers
# ---------------------------------------------------------------------------

def build(nb: Numbers):
    R = "r6_m4_redesign/"
    W4 = R + "w4_eval/results.json"
    BE = R + "w4_eval/out/s5_breakeven.json"
    R1 = "r1_qasm_audit/out_s5_resources.json"
    R1R = "r1_qasm_audit/results.json"
    W6B = R + "w6_ldirect/results.json"
    W6A = R + "w6_rigorous/results.json"
    PW = R + "w6_rigorous/out/s5_power.json"
    MG = R + "w6_rigorous/out/s5b_margins.json"
    REC = R + "w6_rigorous/out/s7_recommend.json"
    OC = R + "w7_campaign/out/s3_oc.json"
    NUL7 = R + "w7_campaign/out/s3b_nulls.json"
    BUD = R + "w7_campaign/out/s2_budget.json"
    HD = R + "w7_campaign/out/s5_hdirect.json"
    W2 = R + "w2_decoder/results.json"
    E6 = R + "verification/v_eval2/out/e6_D.json"
    E8 = R + "verification/v_eval2/out/e8_F.json"
    E9 = R + "verification/v_eval2/out/e9_G.json"
    E3 = R + "verification/v_eval2/out/e3_C.json"
    VP = R + "verification/v_proof/results.json"
    REFS = "r7_literature/refs.json"
    MS = R + "MILESTONE.md"
    MSH = R + "MILESTONE_H.md"
    SPEC = R + "SPEC.md"

    g = "problem"
    nb.regex(g, "numGroupOrder", SPEC, r"#E = r = (\d+)", f_int, cast=int)
    nb.regex(g, "numPackageKey", SPEC, r"package key is d\* = (\d+)", f_int, cast=int)
    nb.num(g, "numKeys", W6B, ("delivery", "targets"), f_int)
    nb.num(g, "numKats", W6B, ("delivery", "kats"), f_int)
    nb.num(g, "numMa", BE, ("design", "ma"), f_int)
    nb.num(g, "numMb", BE, ("design", "mb"), f_int)

    g = "criteria"
    nb.regex(g, "critDpcert", MS, r"P\(certified\) ≥ ([0-9.]+)", lambda v: f"{v:g}")
    tot = nb.regex(g, "critEtotalS", MS, r"QPU 시간이 ([0-9]+) s의 ([0-9]+)%", f_int, 1)
    pct = nb.regex(g, "critEpct", MS, r"QPU 시간이 ([0-9]+) s의 ([0-9]+)%", f_int, 2)
    nb.derived(g, "critElimitS", tot * pct / 100.0, f_int, "critEtotalS x critEpct / 100")
    nb.regex(g, "critFbound", MS, r"분석적 상한이 ([0-9.e\-]+) 이하", f_sci(0))
    nb.regex(g, "critGtol", MS, r"\|ΔP_cert\| ≤ ([0-9.]+)", lambda v: f"{v:g}")
    nb.regex(g, "numHDirectFixedNT", MSH, r"고정 N_T = ([0-9,]+)", f_int, cast=int)

    g = "resources"
    czp = nb.num(g, "czPackage", R1, ("cz_total",), f_int)
    stages = nb.get(R1, ("cz_per_stage",))
    sv = [stages[k] for k in stages.keys()]
    nb.derived(g, "czPackageStageMin", min(sv), f_int, f"min over {R1} :: cz_per_stage > *")
    nb.derived(g, "czPackageStageMax", max(sv), f_int, f"max over {R1} :: cz_per_stage > *")
    for lab, key in (("Ldirect", "L-direct|T5|4,4"), ("Hdirect", "H-direct|T5|4,4"),
                     ("Lmerged", "L-merged|T5|4,4"), ("Lconj", "L-conj|T5|4,4")):
        nb.num(g, f"cz{lab}Min", W4, ("noiseless", "cz_by_design", key, "cz_range", 0), f_int)
        nb.num(g, f"cz{lab}Max", W4, ("noiseless", "cz_by_design", key, "cz_range", 1), f_int)
    ref = nb.num(g, "czLdirectRefKey", W4, ("noiseless", "cz_by_design", "L-direct|T5|4,4", "cz_d7"),
                 f_int, "L-direct circuit for the package key")
    nb.derived(g, "czReductionFactor", czp / ref, f_fix(1), "czPackage / czLdirectRefKey")
    nb.num(g, "czDepthLdirectMin", W6B, ("resources", "W6b", "cz_depth", 0), f_int)
    nb.num(g, "czDepthLdirectMax", W6B, ("resources", "W6b", "cz_depth", 1), f_int)
    nb.num(g, "czDepthHdirectMin", W6B, ("resources", "W4_H_direct", "cz_depth", 0), f_int)
    nb.num(g, "czDepthHdirectMax", W6B, ("resources", "W4_H_direct", "cz_depth", 1), f_int)
    nb.num(g, "durLdirectMin", W6B, ("resources", "W6b", "duration_us_K_median", 0), f_fix(1))
    nb.num(g, "durLdirectMax", W6B, ("resources", "W6b", "duration_us_K_median", 1), f_fix(1))
    nb.num(g, "durHdirectMin", W6B, ("resources", "W4_H_direct", "duration_us_K_median", 0), f_fix(1))
    nb.num(g, "durHdirectMax", W6B, ("resources", "W4_H_direct", "duration_us_K_median", 1), f_fix(1))
    nb.num(g, "etaStarLdirectMinKmedian", W6B,
           ("exact_laws", "targets_by_setting", "K-median", "eta_star_min"), f_fix(4))
    nb.num(g, "blocksCheckedB", W6B, ("criterion_B", "blocks_checked"), f_int)
    nb.num(g, "blocksMaxDevB", W6B, ("criterion_B", "max_abs_dev"), f_sci(1))
    nb.num(g, "tvdMaxNoiselessVevalTwo", E3, ("summary", "max_tvd_own"), f_sci(1))

    g = "package_and_breakeven"
    e_add = nb.get(R1R, ("goal6_noise_actual", "additive", "eta_range", 1))
    e_bud = nb.get(R1R, ("goal6_noise_actual", "budgeted", "eta_range", 1))
    nb.derived(g, "etaPackageMax", max(e_add, e_bud), f_fix(4),
               f"max({R1R} :: goal6_noise_actual > additive|budgeted > eta_range > 1)")
    n_add = nb.get(R1R, ("goal6_noise_actual", "additive", "n_settings"))
    n_bud = nb.get(R1R, ("goal6_noise_actual", "budgeted", "n_settings"))
    nb.derived(g, "numROneSettings", n_add + n_bud, f_int,
               f"sum {R1R} :: goal6_noise_actual > additive|budgeted > n_settings")
    nb.num(g, "etaSurrogateMinKmedian", BE, ("curves", "K-median", "package_2412_on_curve", "eta_min"),
           f_fix(4))
    nb.num(g, "nNinetySurrogateKgood", BE, ("curves", "K-good", "package_2412_on_curve", "n90_worst"),
           f_int)
    for s in ("K-median", "K-good"):
        for tgt, word in (("2048", "Low"), ("8192", "High")):
            nb.num(g, mname("breakeven", s, word), BE,
                   ("curves", s, "crossings_worst_key", f"N90_worst={tgt}", "cz"), f_int,
                   f"CZ where worst-key N90 (rule R) = {tgt}")

    g = "rule_R"
    for lab, key in (("Ldirect", "L-direct|T5|4|4"), ("Hdirect", "H-direct|T5|4|4")):
        for s in ("K-median", "K-layered"):
            nb.num(g, mname("nNinetyRuleR", lab, s), W4, ("design_eval", f"{key}|{s}", "n90_worst"), f_int)
    nb.num(g, "ruleRNullTrials", W2, ("null_calibration", "all", "trials"), f_sci(3))
    nb.num(g, "ruleRNullFalse", W2, ("null_calibration", "all", "false_cert_R"), f_int)
    nb.num(g, "ruleMFalseDyn", W2, ("null_calibration", "keyed_dyn", "false_cert_M"), f_int)
    nb.num(g, "ruleMTrialsDyn", W2, ("null_calibration", "keyed_dyn", "trials"), f_sci(2))

    g = "rule_S"
    a1 = nb.num(g, "alphaOne", W6A, ("theorem", "alpha1"), f_sci(0))
    nb.num(g, "alphaTwo", W6A, ("theorem", "alpha2"), f_sci(0))
    nb.num(g, "logThreshold", E8, ("threshold_nats",), f_fix(3))
    nb.num(g, "boundClassI", W6A, ("theorem", "bound_product_laws"), f_sci(1))
    nb.num(g, "boundClassII", W6A, ("theorem", "bound_class_ii"), f_sci(1))
    nb.num(g, "boundPerKey", W6A, ("theorem", "bound_per_key"), f_sci(1))
    nb.num(g, "boundCampaign", W6A, ("theorem", "bound_campaign_10_targets_union"), f_sci(1))
    nb.num(g, "thetaGridK", W6A, ("prereg", "rule", "theta_grid", "K"), f_int)
    nb.num(g, "thetaGridLo", W6A, ("prereg", "rule", "theta_grid", "lo"), lambda v: f"{v:g}")
    nb.num(g, "thetaGridHi", W6A, ("prereg", "rule", "theta_grid", "hi"), lambda v: f"{v:g}")
    nb.num(g, "splitNum", W6A, ("prereg", "rule", "independence", "split", "num"), f_int)
    nb.num(g, "splitDen", W6A, ("prereg", "rule", "independence", "split", "den"), f_int)
    c1 = nb.num(g, "preregCandRoundOne", W6A, ("prereg_round1", "n_candidates"), f_int)
    c2 = nb.num(g, "preregCandRoundTwo", W6A, ("prereg_round2", "n_candidates"), f_int)
    nb.derived(g, "preregCandTotal", c1 + c2, f_int, "preregCandRoundOne + preregCandRoundTwo")
    nb.num(g, "nS", REC, ("N_S",), f_int)
    nb.num(g, "powerTrialsPerPoint", PW, ("trials",), f_int)
    scen = ["K-median", "K-layered", "K-good", "K-slow", "K-mcm3", "K-mcm5", "K-median-x1.5",
            "K-median-x2"]
    for lab, d in (("Ldirect", "L-direct/T5/(4,4)"), ("Hdirect", "H-direct/T5/(4,4)")):
        for s in scen:
            for q in ("N90_worst", "N99_worst"):
                nb.num(g, mname("nNinety" if q.startswith("N90") else "nNinetyNine", lab, s), PW,
                       ("summary", f"{d}|{s}", q), f_int, f"worst-key {q[:3]} under rule S")
    # V-proof validity and implementation cross-check
    cal = nb.get(VP, ("calibration",))
    vals = []
    for grid in ("A1_two_point_continuous_grid_fixedN", "A1r_two_point_realisable_fixedN"):
        sub = cal[grid]
        vals += [sub[k] for k in sub.keys() if k.endswith("alpha=0.1")]
    nb.derived(g, "validityFixedMaxAlphaPtOne", max(vals), f_fix(4),
               f"max over {VP} :: calibration > A1*_fixedN > *alpha=0.1")
    nb.num(g, "validityAnytimeMaxAlphaPtOne", VP,
           ("calibration", "A2_anytime_exact_DP", "alpha=0.1", "max_rate"), f_fix(4))
    nb.num(g, "vproofTables", VP, ("compare", "tables"), f_int)
    nb.num(g, "vproofDecisionDisagree", VP,
           ("compare", "frozen_decision_disagreements", "certified"), f_int)
    w6n = 0
    for N in (5120, 16384, 32768):
        f = R + f"w6_rigorous/out/s6_nulls_N{N}.json"
        for fam in ("uniform", "product_of_marginals", "other_key_circuit"):
            w6n += nb.get(f, ("summary", fam, "trials"))
    nb.derived(g, "nullTrialsWSixA", w6n, f_sci(2),
               "sum of summary > {uniform,product_of_marginals,other_key_circuit} > trials over "
               "w6_rigorous/out/s6_nulls_N{5120,16384,32768}.json")

    g = "margins"
    rowsL = list(nb.get(MG, ("designs", "L-direct/T5/(4,4)")))
    rowsH = list(nb.get(MG, ("designs", "H-direct/T5/(4,4)")))
    for i, r in enumerate(rowsL):
        f = r["f"]
        nb.num(g, mname("marginFrozenLdirect", "x", f"{f:g}"), MG,
               ("designs", "L-direct/T5/(4,4)", i, "frozen", "margin_min"),
               f_margin,
               f"raw class-(ii) margin, frozen statistic, factor x{f:g}")
    nb.num(g, "marginFrozenLdirectNormXOne", MG,
           ("designs", "L-direct/T5/(4,4)", 0, "frozen", "margin_min_normalised"), f_fix(4))
    nb.num(g, "marginFrozenHdirectXOne", MG,
           ("designs", "H-direct/T5/(4,4)", 0, "frozen", "margin_min"), f_fix(3))
    nb.num(g, "marginFrozenHdirectNormXOne", MG,
           ("designs", "H-direct/T5/(4,4)", 0, "frozen", "margin_min_normalised"), f_fix(3))
    iL2 = [r["f"] for r in rowsL].index(2.0)
    nb.num(g, "marginSpecGLdirectXTwo", MG,
           ("designs", "L-direct/T5/(4,4)", iL2, "SPEC_default_g", "margin_min"), f_fixs(4))
    nb.num(g, "negKeysSpecGLdirectXTwo", MG,
           ("designs", "L-direct/T5/(4,4)", iL2, "SPEC_default_g", "n_keys_negative"), f_int)
    iL4 = [r["f"] for r in rowsL].index(4.0)
    nb.num(g, "negKeysFrozenLdirectXFour", MG,
           ("designs", "L-direct/T5/(4,4)", iL4, "frozen", "n_keys_negative"), f_int)
    _ = rowsH

    g = "campaign_v3"
    prot = list(nb.get(OC, ("protocol_rows",)))
    for i, r in enumerate(prot):
        if r["tag"] != "main":
            continue
        s = r["scenario"]
        nb.num(g, mname("pAllTen", s), OC, ("protocol_rows", i, "p_all10"), f_fix(4),
               f"registered v3 procedure, {s}")
        if s == "K-median":
            nb.num(g, "pAllTenKmedianWilsonLo", OC, ("protocol_rows", i, "p_all10_wilson", 0), f_fix(4))
            nb.num(g, "campaignTrials", OC, ("protocol_rows", i, "trials"), f_int)
            nb.num(g, "qpuMeanKmedianBase", OC, ("protocol_rows", i, "qpu_s", "base_one", "mean"), f_fix(1))
            hist = r["N_T_hist"]
            tr = r["trials"]
            for k in hist.keys():
                nb.derived(g, mname("shareNT", k, "Kmedian"), hist[k] / tr, f_pct(0),
                           f"{OC} :: protocol_rows > {i} > N_T_hist > {k} / trials")
        if s == "K-median-x1.5":
            nb.num(g, "qpuStopSpendXOnePtFive", OC, ("protocol_rows", i, "qpu_s", "base_one", "mean"),
                   f_fix(1))
    fixed = list(nb.get(OC, ("fixed_rows",)))
    for i, r in enumerate(fixed):
        if (r["scenario"], r["N"]) in (("K-layered", 16384), ("K-median-x1.5", 40960),
                                       ("K-median", 16384), ("K-median-x1.5", 16384)):
            nb.num(g, mname("pAllTenFixedLdirect", r["scenario"], "N", r["N"]), OC,
                   ("fixed_rows", i, "p_all10"), f_fix(4), "targets only, no KAT gate")
    hrows = list(nb.get(HD, ("rows",)))
    for i, r in enumerate(hrows):
        if r["N"] == 8192:
            nb.num(g, mname("pAllTenFixedHdirect", r["scenario"]), HD, ("rows", i, "p_all10"), f_fix(4),
                   "H-direct fixed N = 8192, targets only")
    nb.num(g, "ocFalseCert", OC, ("false_certifications_total",), f_int)
    nb.num(g, "ocTables", OC, ("tables_total",), f_int)
    nb.num(g, "keylessNullTrialsWSeven", NUL7, ("trials_total",), f_int)
    nb.num(g, "nKat", OC, ("protocol", "N_KAT"), f_int)
    nb.num(g, "nKatEscalation", OC, ("protocol", "N_A2"), f_int)
    nb.num(g, "nTCap", OC, ("protocol", "cap"), f_int)

    g = "budget"
    for k, nm in (("base_one", "Base"), ("base_per_pub", "BasePerPub"), ("pess_one", "Pess"),
                  ("pess_per_pub", "PessPerPub")):
        nb.num(g, f"qpuWorst{nm}", BUD, ("worst_allowed", k), f_fix(1))
    nb.num(g, "shotsWorstPath", BUD, ("worst_allowed", "shots"), f_int)
    th = ("per_shot_cost_threshold", "rows", "worst allowed (A, A', B at cap)")
    nb.num(g, "perShotThrOneTwoS", BUD, th + ("per_shot_ms_one_subjob_2s",), f_fix(3))
    nb.num(g, "perShotThrPubTwoS", BUD, th + ("per_shot_ms_per_pub_2s",), f_fix(3))
    nb.num(g, "perShotThrOneFiveS", BUD, th + ("per_shot_ms_one_subjob_5s",), f_fix(3))
    nb.num(g, "perShotThrPubFiveS", BUD, th + ("per_shot_ms_per_pub_5s",), f_fix(3))
    nb.num(g, "maxExecJobBFortyK", BUD, ("max_execution_time_s_job_B_by_N_T", "40960"), f_int)
    nb.num(g, "maxExecJobBThirtyTwoK", BUD, ("max_execution_time_s_job_B_by_N_T", "32768"), f_int)
    nb.num(g, "qpuHdirectFixedBase", HD, ("budget_fixed_N", "8192", "base_one"), f_fix(1))
    nb.num(g, "qpuHdirectFixedPessPerPub", HD, ("budget_fixed_N", "8192", "pess_per_pub"), f_fix(1))
    nb.num(g, "shotsHdirectFixed", HD, ("budget_fixed_N", "8192", "shots"), f_int)
    nb.num(g, "durHdirectPess", HD, ("durations_us", "pess"), f_fix(1))

    g = "verification_v_eval2"
    # Audit v0.1 M7: the N printed next to \vevalMinPSixK (\nDeval) is the e6_D key that
    # \vevalMinPSixK and \vevalTrialsPerKey are read from (E6_D_N_KEY), not a value taken from
    # another file.  build_paper() asserts that this key is also the smallest N_T that the
    # campaign-v3 rule chose at K-median (the linkage the text states).
    if E6_D_N_KEY not in nb.node(E6)["fixed"].keys():
        raise SystemExit(f"{E6} :: fixed has no key {E6_D_N_KEY}")
    nb.num(g, "vevalMinPSixK", E6, ("fixed", E6_D_N_KEY, "min_p"), f_fix(4))
    nb.derived(g, "nDeval", int(E6_D_N_KEY), f_int,
               f"key name {E6} :: fixed > {E6_D_N_KEY} (the key vevalMinPSixK and vevalTrialsPerKey are "
               f"read from; asserted equal to the smallest K-median N_T in w7_campaign/out/s3_oc.json)")
    nb.num(g, "vevalMinPFiveK", E6, ("fixed", "5120", "min_p"), f_fix(4))
    nb.num(g, "vevalTrialsPerKey", E6, ("fixed", E6_D_N_KEY, "trials_per_key"), f_int)
    nb.num(g, "vevalProtocolPAll", E6, ("protocol", "K-median", "p_all10"), f_fix(4))
    tsum = 0
    for fam in ("uniform", "product", "otherkey"):
        t = nb.num(g, mname("vevalNull", fam, "Trials"), E8, ("totals", fam, "trials"), f_int)
        nb.num(g, mname("vevalNull", fam, "False"), E8, ("totals", fam, "false_cert"), f_int)
        tsum += t
    nb.derived(g, "vevalNullTrialsTotal", tsum, f_int, "sum of e8_F totals > * > trials")
    nb.num(g, "aerMaxdPSixK", E9, ("summary", "own|K-median", "max_abs_dP", "6144"), f_sci(0))
    nb.num(g, "aerMaxdPEightK", E9, ("summary", "own|K-median", "max_abs_dP", "8192"), lambda v: f"{v:g}")
    nb.num(g, "aerMaxdPSteepDirect", E9, ("summary", "own_direct_K-median", "3072", "max_abs_delta"),
           f_fix(3))
    nb.num(g, "aerMaxdPSteepPaired", E9, ("summary", "own|K-median", "max_abs_dP", "2048"), f_fix(3))
    nb.num(g, "aerMaxdEtaOwn", E9, ("summary", "own|K-median", "max_abs_d_eta"), f_fix(4))
    nb.num(g, "aerMaxdEtaAllW", E9, ("summary", "w6b_all120", "max_abs_d_eta"), f_fix(4))

    g = "literature"
    refs = nb.node(REFS)
    n = len(refs)
    nver = sum(1 for r in refs if r["doi_verified"])
    ncore = sum(1 for r in refs if r["tier"] == "core")
    nb.derived(g, "litCount", n, f_int, f"len({REFS})")
    nb.derived(g, "litDoiVerified", nver, f_int, f"count {REFS} :: [] > doi_verified == true")
    nb.derived(g, "litCore", ncore, f_int, f"count {REFS} :: [] > tier == 'core'")
    _ = a1


# ---------------------------------------------------------------------------
# additional numbers used in the paper text (added by the DRAFT agent, v0.1)
# ---------------------------------------------------------------------------

def _first(vals, pred):
    for v in vals:
        if pred(v):
            return v
    raise ValueError("no matching element")


def f_tuple(d):
    return lambda v: "(" + ", ".join(f"{x:.{d}f}".rstrip("0").rstrip(".") if d else f"{x:g}" for x in v) + ")"


def f_inf_int(v):
    return r"\ensuremath{\infty}" if (isinstance(v, float) and math.isinf(v)) else f_int(v)


def build_paper(nb: Numbers):
    """Numbers quoted in the paper text that the figure track did not need.

    Same rules as build(): each value is read from an evidence file by an explicit
    key path or regex, or derived by a stated formula.  No file-ID-keyed object is
    iterated (dicts keyed by file IDs are never touched), so no file ID can enter
    numbers_manifest.json through the recorded key paths.
    """
    R = "r6_m4_redesign/"
    SPEC = R + "SPEC.md"
    SPEC4 = R + "SPEC_v4.md"
    MSH = R + "MILESTONE_H.md"
    R1 = "r1_qasm_audit/out_s5_resources.json"
    W1A = R + "w1a_direct/results.json"
    W1B = R + "w1b_conj/results.json"
    W1C = R + "w1c_reachable/results.json"
    W2 = R + "w2_decoder/results.json"
    W4 = R + "w4_eval/results.json"
    W4LIB = R + "w4_eval/w4lib.py"
    BE = R + "w4_eval/out/s5_breakeven.json"
    W6A = R + "w6_rigorous/results.json"
    MG = R + "w6_rigorous/out/s5b_margins.json"
    W6B = R + "w6_ldirect/results.json"
    W7 = R + "w7_campaign/results.json"
    CV3 = R + "w7_campaign/campaign_v3.json"
    OC = R + "w7_campaign/out/s3_oc.json"
    BUD = R + "w7_campaign/out/s2_budget.json"
    E1 = R + "verification/v_eval2/out/e1_A.json"
    E2 = R + "verification/v_eval2/out/e2_B.json"
    E7 = R + "verification/v_eval2/out/e7_E.json"
    VE1 = R + "verification/v_eval/results.json"

    # ---- problem definition (SPEC) and derived combinatorial constants
    g = "problem_extra"
    cpat = r"y² = x³ \+ (\d+)x \+ (\d+) over F_(\d+)"
    nb.regex(g, "numCurveA", SPEC, cpat, f_int, 1, int)
    nb.regex(g, "numCurveB", SPEC, cpat, f_int, 2, int)
    nb.regex(g, "numFieldP", SPEC, cpat, f_int, 3, int)
    nb.regex(g, "numGx", SPEC, r"G = \((\d+),\s*(\d+)\)", f_int, 1, int)
    nb.regex(g, "numGy", SPEC, r"G = \((\d+),\s*(\d+)\)", f_int, 2, int)
    r = int(nb.rec.regex(SPEC, r"#E = r = (\d+)", 1, cast=int))
    ma = int(nb.get(BE, ("design", "ma")))
    mb = int(nb.get(BE, ("design", "mb")))
    nk = int(nb.get(W6B, ("delivery", "targets")))
    nkat = int(nb.get(W6B, ("delivery", "kats")))
    nreg = math.ceil(math.log2(r))
    nb.derived(g, "numRegBits", nreg, f_int, "ceil(log2(numGroupOrder))")
    nb.derived(g, "numLabels", 2 ** nreg, f_int, "2^numRegBits")
    nb.derived(g, "numUnusedLabels", 2 ** nreg - r, f_int, "2^numRegBits - numGroupOrder")
    nb.derived(g, "numPhysQubits", 1 + nreg, f_int, "1 control + numRegBits")
    nb.derived(g, "numBlockBasis", 2 ** (1 + nreg), f_int, "2^(1 + numRegBits)")
    nb.derived(g, "numPlacements", math.factorial(nreg), f_int, "numRegBits!")
    nb.derived(g, "numCells", 2 ** (ma + mb), f_int, "2^(numMa + numMb)")
    nb.derived(g, "numStages", ma + mb, f_int, "numMa + numMb")
    nb.derived(g, "numPairTests", nk - 1, f_int, "numKeys - 1")
    nb.derived(g, "numDelivered", nk + nkat, f_int, "numKeys + numKats")
    nb.regex(g, "czPackageClaimed", SPEC, r"hypothetical (\d+)-CZ circuit", f_int, 1, int)
    nb.num(g, "depthPackage", R1, ("depth_2q",), f_int)
    nb.regex(g, "durPackageMin", SPEC, r"2Q depth [0-9,]+, ~(\d+)–(\d+) µs", f_int, 1, int)
    nb.regex(g, "durPackageMax", SPEC, r"2Q depth [0-9,]+, ~(\d+)–(\d+) µs", f_int, 2, int)

    # ---- noise settings: normative definition in w4lib.py (ASSUMPTIONS, SPEC sections 6 and 8)
    g = "noise"
    txt = nb.rec.text(W4LIB)
    import ast

    def kwargs_of(src: str) -> dict:
        call = ast.parse(src.strip(), mode="eval").body
        return {kw.arg: ast.literal_eval(kw.value) for kw in call.keywords if kw.arg}

    km = kwargs_of(re.search(r"^_KM = (dict\(.*\))$", txt, re.M).group(1))
    sett = {"K-median": dict(km)}
    for name in ("K-layered", "K-good", "K-slow", "K-mcm3", "K-mcm5"):
        m = re.search(rf'^\s*"{name}": dict\((.*)\),$', txt, re.M)
        body = m.group(1)
        base = dict(km) if body.startswith("_KM") else {}
        base.update(kwargs_of("dict(" + body.replace("_KM,", "", 1).replace("_KM", "", 1) + ")"))
        sett[name] = base
    src = f"{W4LIB} :: SETTINGS (regex + ast.literal_eval)"
    for name, s in sett.items():
        lab = mname(name)
        nb.add(g, f"noise{lab[0].upper() + lab[1:]}Etwo", s["e2"], f_sci(2), src + f" > {name} > e2")
        nb.add(g, f"noise{lab[0].upper() + lab[1:]}Eone", s["e1"], f_sci(1), src + f" > {name} > e1")
        nb.add(g, f"noise{lab[0].upper() + lab[1:]}Ero", s["e_ro"], f_sci(1), src + f" > {name} > e_ro")
        nb.add(g, f"noise{lab[0].upper() + lab[1:]}Tone", s["T1"] * 1e6, f_fix(0), src + f" > {name} > T1 [us]")
        nb.add(g, f"noise{lab[0].upper() + lab[1:]}Ttwo", s["T2"] * 1e6, f_fix(0), src + f" > {name} > T2 [us]")
        nb.add(g, f"noise{lab[0].upper() + lab[1:]}Tmeas", s["t_meas"] * 1e6, f_fix(1),
               src + f" > {name} > t_meas [us]")
        nb.add(g, f"noise{lab[0].upper() + lab[1:]}Tff", s["t_ff"] * 1e6, f_fix(1), src + f" > {name} > t_ff [us]")
    nb.add(g, "gateTimeTwoQ", km["t2q"] * 1e9, f_fix(0), src + " > K-median > t2q [ns]")
    nb.add(g, "gateTimeOneQ", km["t1q"] * 1e9, f_fix(0), src + " > K-median > t1q [ns]")
    facs = list(nb.get(MG, ("factors",)))
    for fv in facs:
        if fv == 1.0:
            continue
        nb.num(g, mname("fac", f"{fv:g}"), MG, ("factors", facs.index(fv)), lambda v: f"{v:g}",
               "degradation factor (scenario name K-median x f)")

    # ---- block synthesis (W1a, W1b, W1c) and compilation (W6b, V-eval2)
    g = "design_extra"
    pcb = nb.node(W1A)["per_constant_best"]
    t5 = [pcb[k]["cz"] for k in pcb.keys() if k.endswith("|T5")]
    p5 = [pcb[k]["cz"] for k in pcb.keys() if k.endswith("|path5")]
    nb.derived(g, "blockBestTFiveMin", min(t5), f_int, f"min over {W1A} :: per_constant_best > *|T5 > cz")
    nb.derived(g, "blockBestTFiveMax", max(t5), f_int, f"max over {W1A} :: per_constant_best > *|T5 > cz")
    nb.derived(g, "blockBestPathFiveMin", min(p5), f_int, f"min over {W1A} :: per_constant_best > *|path5 > cz")
    nb.derived(g, "blockBestPathFiveMax", max(p5), f_int, f"max over {W1A} :: per_constant_best > *|path5 > cz")
    lb = nb.node(W1A)["proved_cz_lower_bound"]["bound"]
    lt5 = [lb[k]["T5"]["cz_lower_bound"] for k in lb.keys()]
    lp5 = [lb[k]["path5"]["cz_lower_bound"] for k in lb.keys()]
    for nm, vals, lay in (("blockLowerTFive", lt5, "T5"), ("blockLowerPathFive", lp5, "path5")):
        nb.derived(g, nm + "Min", min(vals), f_int,
                   f"min over {W1A} :: proved_cz_lower_bound > bound > * > {lay} > cz_lower_bound")
        nb.derived(g, nm + "Max", max(vals), f_int,
                   f"max over {W1A} :: proved_cz_lower_bound > bound > * > {lay} > cz_lower_bound")
    psn = nb.node(W1B)["lconj"]["T5"]["per_stage_native"]
    lcz = [psn[k]["cz"] for k in psn.keys()]
    rel = [(psn[k]["parts"]["sigma"] + psn[k]["parts"]["tau"]) / psn[k]["parts"]["raw_total"] for k in psn.keys()]
    nb.derived(g, "lconjBlockMin", min(lcz), f_int, f"min over {W1B} :: lconj > T5 > per_stage_native > * > cz")
    nb.derived(g, "lconjBlockMax", max(lcz), f_int, f"max over {W1B} :: lconj > T5 > per_stage_native > * > cz")
    nb.derived(g, "lconjRelabelPct", sum(rel) / len(rel), f_pct(0),
               f"mean over {W1B} :: lconj > T5 > per_stage_native > * > parts > (sigma + tau) / raw_total")
    nb.num(g, "coreMinTFive", W1B, ("core_search", "T5", "min_inner_core_cost"), f_int)
    nb.num(g, "coreMinPathFive", W1B, ("core_search", "path5", "min_inner_core_cost"), f_int)
    ts = list(nb.get(W1C, ("totals_summary",)))
    i4 = _first(range(len(ts)), lambda i: ts[i]["m_a"] == ma and ts[i]["layout"] == "T5")
    nb.num(g, "aRegTotalTFive", W1C, ("totals_summary", i4, "min_total_cz"), f_int,
           "R-variant a-register total, T5, m_a = numMa")
    nb.num(g, "aRegPackageTFive", W1C, ("totals_summary", i4, "package_full_domain_total_T5"), f_int,
           "package full-domain a-stages, T5")
    nb.derived(g, "rBlocksVerified", len(nb.node(W1C)["blocks"]), f_int, f"len({W1C} :: blocks)")
    nb.num(g, "rBlocksMaxDev", W1C, ("verification", "max_abs_dev_over_all_blocks"), f_sci(1))
    nb.num(g, "compileDoublings", W6B, ("criterion_A", "ec_double_counts", 0), f_int)
    nb.num(g, "compileEcAdds", W6B, ("criterion_A", "ec_add_counts", 0), f_int)
    nb.num(g, "libBlocks", W6B, ("compiler", "library_blocks"), f_int)
    nb.num(g, "libTables", W6B, ("compiler", "library_tables"), f_int)
    nb.num(g, "vevalTwoGQComparisons", E1, ("summary", "g_q_comparisons"), f_int)
    cd = nb.node(E1)["summary"]["canary_detection"]
    cdet = sum(cd[k] for k in cd.keys())
    cin = nb.get(E1, ("summary", "canary_inputs"))
    nb.derived(g, "vevalTwoViolDetected", cdet, f_int, f"sum {E1} :: summary > canary_detection > *")
    nb.derived(g, "vevalTwoViolPlanted", len(cd) * cin, f_int,
               f"len({E1} :: summary > canary_detection) x summary > canary_inputs")
    nb.num(g, "vevalTwoBlocks", E2, ("summary", "blocks"), f_int)
    # Audit v0.1 M7: the verifier's own-path pass count is read, not the block total.
    nb.num(g, "vevalTwoBlocksPathOne", E2, ("summary", "pass_path1"), f_int,
           "blocks passing the verifier's own unitary path")
    nb.num(g, "vevalTwoBlocksPathTwo", E2, ("summary", "pass_path2"), f_int)
    nb.num(g, "vevalTwoBlocksMaxDev", E2, ("summary", "max_dev"), f_sci(1))
    nb.num(g, "vevalTwoMutations", E2, ("summary", "mutations"), f_int)
    nb.num(g, "vevalTwoMutationsRejected", E2, ("summary", "mutations_rejected_both"), f_int)
    nb.num(g, "czHdirectRefKey", W4, ("noiseless", "cz_by_design", "H-direct|T5|4,4", "cz_d7"), f_int,
           "H-direct circuit for the package key")
    for lab, key in (("Hdirect", "H-direct"), ("Ldirect", "L-direct"), ("Lmerged", "L-merged"),
                     ("Lconj", "L-conj")):
        nb.num(g, f"etaUnifMin{lab}Kmedian", W4, ("design_eval", f"{key}|T5|4|4|K-median", "eta_min"), f_fix(3))
        nb.num(g, f"durWFour{lab}Min", W4, ("design_eval", f"{key}|T5|4|4|K-median", "duration_us", 0), f_fix(0))
        nb.num(g, f"durWFour{lab}Max", W4, ("design_eval", f"{key}|T5|4|4|K-median", "duration_us", 1), f_fix(0))
    nb.num(g, "etaStarMinHdirectKmedian", W4, ("design_eval", "H-direct|T5|4|4|K-median", "eta_star_min"),
           f_fix(3))
    for lab, key in (("Lmerged", "L-merged"), ("Lconj", "L-conj")):
        for s in ("K-median", "K-layered"):
            nb.num(g, mname("nNinetyRuleR", lab, s), W4, ("design_eval", f"{key}|T5|4|4|{s}", "n90_worst"),
                   f_inf_int)
    cr = nb.node(BE)["curves"]["K-median"]["crossings_worst_key"]
    tg = sorted(int(k.split("=")[1]) for k in cr.keys())
    nb.derived(g, "breakevenTargetLow", tg[0], f_int,
               f"min over keys 'N90_worst=<N>' of {BE} :: curves > K-median > crossings_worst_key")
    nb.derived(g, "breakevenTargetHigh", tg[-1], f_int,
               f"max over keys 'N90_worst=<N>' of {BE} :: curves > K-median > crossings_worst_key")

    # ---- rule R (W2) parameters
    g = "rule_R_extra"
    nb.num(g, "ruleRGmin", W2, ("decoder", "g_min"), lambda v: f"{v:g}")
    nb.num(g, "ruleRZv", W2, ("decoder", "z_v"), lambda v: f"{v:g}")

    # ---- rule S frozen parameters and checks (W6a)
    g = "rule_S_extra"
    nb.num(g, "statEtaZero", W6A, ("prereg", "rule", "statistic", "eta0"), lambda v: f"{v:g}")
    nb.num(g, "indepPseudo", W6A, ("prereg", "rule", "independence", "components", 0, "smooth_pseudocounts"),
           f_int)
    nb.num(g, "indepEps", W6A, ("prereg", "rule", "independence", "components", 0, "eps"), lambda v: f"{v:g}")
    nb.derived(g, "indepOneMinusEps", 1 - nb.get(W6A, ("prereg", "rule", "independence", "components", 0, "eps")),
               lambda v: f"{v:g}", "1 - indepEps")
    for lab, d in (("Ldirect", "L-direct/T5/(4,4)"), ("Hdirect", "H-direct/T5/(4,4)")):
        for reg in ("Va", "Vb"):
            v = nb.node(W6A)["visibility_fit"][d][reg]
            vals = [v[i] for i in range(len(v))]
            nb.derived(g, f"vis{lab}{reg}", vals, f_tuple(4), f"{W6A} :: visibility_fit > {d} > {reg}")
    vk = nb.node(W6A)["validity"].keys()
    nb.derived(g, "alphaLoose", max(float(k) for k in vk), lambda v: f"{v:g}",
               f"max key of {W6A} :: validity (loosest level at which validity was checked)")
    nb.num(g, "validityWSixAFixed", W6A, ("validity", "0.1", "a2_max_exact", "1024"), f_fix(4),
           "two-point exact, alpha = 0.1, N = 1024")
    nb.num(g, "validityWSixAAnytime", W6A, ("validity", "0.1", "a1_max_anytime"), f_fix(4), "alpha = 0.1")
    nb.num(g, "centringLemmaErr", W6A, ("selftest", "7_centring_lemma_maxabs"), f_sci(1))
    rowsL = list(nb.get(MG, ("designs", "L-direct/T5/(4,4)")))
    i4f = [rr["f"] for rr in rowsL].index(4.0)
    nb.num(g, "miMinLdirectXFour", MG, ("designs", "L-direct/T5/(4,4)", i4f, "MI_min"), f_sci(1))
    nb.num(g, "miMaxLdirectXFour", MG, ("designs", "L-direct/T5/(4,4)", i4f, "MI_max"), f_sci(1))
    rowsH = list(nb.get(MG, ("designs", "H-direct/T5/(4,4)")))
    gneg = [rr["f"] for rr in rowsH if rr["SPEC_default_g"]["margin_min"] < 0]
    fpos = [rr["f"] for rr in rowsH if rr["frozen"]["margin_min"] > 0]
    nb.derived(g, "gNegFactorHdirect", min(gneg), lambda v: f"{v:g}",
               f"min f with {MG} :: designs > H-direct > [] > SPEC_default_g > margin_min < 0")
    nb.derived(g, "frozenPosMaxFactorHdirect", max(fpos), lambda v: f"{v:g}",
               f"max f with {MG} :: designs > H-direct > [] > frozen > margin_min > 0")
    amk = _first(nb.node(W6A)["amendment"].keys(), lambda k: k.startswith("A3_worst_key_P_indep"))
    mm = re.match(r"A3_worst_key_P_indep_N(\d+)_p01_(\d+)_p10_(\d+)$", amk)
    nb.derived(g, "amendN", int(mm.group(1)), f_int, f"parsed from key name {W6A} :: amendment > {amk}")
    nb.derived(g, "amendPzeroOne", int(mm.group(2)) / 100, f_fix(2), f"parsed from key name {amk} (p01 / 100)")
    nb.derived(g, "amendPoneZero", int(mm.group(3)) / 100, f_fix(2), f"parsed from key name {amk} (p10 / 100)")
    nb.num(g, "amendPowerVOne", W6A, ("amendment", amk, "I7"), f_fix(3), "round-2 choice I7 (frozen v1)")
    nb.num(g, "amendPowerVTwo", W6A, ("amendment", amk, "I9"), f_fix(3), "amended choice I9 (frozen v2)")
    sha = nb.get(W6A, ("prereg", "file_sha256"))
    nb.derived(g, "shaPreregShort", sha, lambda v: v[:8] + r"\ldots{}" + v[-4:],
               f"{W6A} :: prereg > file_sha256 (first 8 and last 4 hex digits)")

    # ---- campaign v3 (W7) registered constants and simulated outcomes
    g = "campaign_extra"
    rnt = ("protocol", "rule_NT")
    nb.num(g, "ntFactor", CV3, rnt + ("factor",), lambda v: f"{v:g}")
    nb.num(g, "ntSdMult", CV3, rnt + ("sd_multiplier",), lambda v: f"{v:g}")
    nb.num(g, "ntPowA", CV3, rnt + ("powerlaw", "A"), f_fix(2))
    nb.num(g, "ntPowP", CV3, rnt + ("powerlaw", "p"), f_fixs(3))
    grid = list(nb.get(CV3, rnt + ("grid",)))
    nb.derived(g, "ntGridMin", min(grid), f_int, f"min {CV3} :: protocol > rule_NT > grid")
    nb.derived(g, "ntGridMax", max(grid), f_int, f"max {CV3} :: protocol > rule_NT > grid")
    nb.derived(g, "ntGridLen", len(grid), f_int, f"len {CV3} :: protocol > rule_NT > grid")
    nb.num(g, "ntEtaThrEightK", CV3, rnt + ("eta_thresholds", "8192"), f_fix(4))
    nb.num(g, "ntEtaThrCap", CV3, rnt + ("eta_thresholds", "40960"), f_fix(4))
    me = nb.node(CV3)["budget"]["max_execution_time_s"]
    mk = {k: me[k] for k in me.keys()}
    names = {"P1": "MaxExecPOne", "P2": "MaxExecPTwo", "P3": "MaxExecPThree", "A ": "MaxExecA", "A'": "MaxExecAprime"}
    for pre, nm in names.items():
        k = _first(mk.keys(), lambda kk: kk.startswith(pre))
        nb.add(g, nm[0].lower() + nm[1:], mk[k], f_int, f"{CV3} :: budget > max_execution_time_s > {k}")
    capsum = sum(mk.values())
    nb.derived(g, "maxExecPreBSum", capsum, f_int, f"sum {CV3} :: budget > max_execution_time_s > *")
    mb_ = ("budget", "max_execution_time_s_job_B_by_N_T")
    b4 = nb.num(g, "maxExecJobBMin", CV3, mb_ + ("4096",), f_int)
    b20 = nb.num(g, "maxExecJobBTwentyK", CV3, mb_ + ("20480",), f_int)
    b40 = nb.get(CV3, mb_ + ("40960",))
    nb.derived(g, "capSumAtTwentyK", capsum + b20, f_int, "maxExecPreBSum + maxExecJobBTwentyK")
    nb.derived(g, "capSumAtCap", capsum + b40, f_int, "maxExecPreBSum + max_execution_time_s_job_B_by_N_T > 40960")
    _ = b4
    cc = ("design", "calibration_circuits")
    nb.num(g, "calAPattern", CV3, cc + ("CALA", "pattern"), lambda v: rf"\texttt{{{v}}}")
    nb.num(g, "calACell", CV3, cc + ("CALA", "expected_cell"), f_int)
    nb.num(g, "calBPattern", CV3, cc + ("CALB", "pattern"), lambda v: rf"\texttt{{{v}}}")
    nb.num(g, "calBCell", CV3, cc + ("CALB", "expected_cell"), f_int)
    og = nb.get(CV3, ("certification", "order_guard", "rule"))
    mo = re.search(r"E \+ (\d+) sqrt\(E\+1\) \+ ([0-9.]+) N", og)
    nb.derived(g, "orderGuardK", int(mo.group(1)), f_int, f"regex on {CV3} :: certification > order_guard > rule")
    nb.derived(g, "orderGuardFrac", float(mo.group(2)), lambda v: f"{v:g}",
               f"regex on {CV3} :: certification > order_guard > rule")
    nb.num(g, "canaryMissed", W7, ("canary", "missed_nonidentity"), f_int)
    nperm = nb.get(W7, ("canary", "n_permutations"))
    nb.derived(g, "canaryPerms", nperm - 1, f_int, f"{W7} :: canary > n_permutations - 1 (non-identity)")
    nb.num(g, "katMissedOnly", W7, ("kat_errors", "missed_kat_only"), f_int)
    nb.num(g, "katMissedCanary", W7, ("kat_errors", "missed_with_canary"), f_int)
    out0 = nb.node(W7)["kat_errors"]["gate"][0]["outcomes_kat_only"]
    nb.derived(g, "katTrialsPerError", sum(out0[k] for k in out0.keys()), f_int,
               f"sum {W7} :: kat_errors > gate > 0 > outcomes_kat_only > *")
    errs = sorted({nb.node(W7)["kat_errors"]["gate"][i]["error"].split("_")[0]
                   for i in range(len(nb.node(W7)["kat_errors"]["gate"]))} - {"E0"})
    nb.derived(g, "katErrorTypes", len([e for e in errs if "+" not in e]), f_int,
               f"count distinct single error codes E1.. in {W7} :: kat_errors > gate > [] > error")
    prot = list(nb.get(OC, ("protocol_rows",)))
    for i, rr in enumerate(prot):
        if rr["tag"] != "main" or rr["scenario"] not in ("K-median-x1.5", "K-layered"):
            continue
        sr = nb.node(OC)["protocol_rows"][i]["stop_reasons"]
        reasons = {k: sr[k] for k in sr.keys()}
        tr = rr["trials"]
        kat = sum(v for k, v in reasons.items() if "not certified" in k)
        tab = sum(v for k, v in reasons.items() if "table STOP" in k)
        cap = sum(v for k, v in reasons.items() if "budget cap" in k)
        src_ = f"{OC} :: protocol_rows > {i} > stop_reasons (reason strings matched)"
        if rr["scenario"] == "K-median-x1.5":
            nb.derived(g, "stopKatShareXOnePtFive", kat / tr, f_pct(1), src_ + " 'not certified' / trials")
            nb.derived(g, "stopTableShareXOnePtFive", tab / tr, f_pct(1), src_ + " 'table STOP' / trials")
            nb.derived(g, "stopCapShareXOnePtFive", cap / tr, f_pct(1), src_ + " 'budget cap' / trials")
        else:
            nb.derived(g, "stopTotalKlayered", kat + tab + cap, f_int, src_ + " total")
            nb.derived(g, "stopCapKlayered", cap, f_int, src_ + " 'budget cap'")
            nb.derived(g, "stopKatKlayered", kat, f_int, src_ + " 'not certified'")
    nb.num(g, "calShotsWorst", E7, ("worst", "base_one", "calibration_shots"), f_int)
    paths = list(nb.get(BUD, ("paths",)))
    for nm, pth in (("SixteenK", "A -> B(N_T=16384)"), ("FortyK", "A -> B(N_T=40960)")):
        ip = _first(range(len(paths)), lambda i: paths[i]["path"] == pth)
        nb.num(g, f"costFixedLdirect{nm}Base", BUD, ("paths", ip, "base_one"), f_fix(1), pth)
        nb.num(g, f"costFixedLdirect{nm}PessPub", BUD, ("paths", ip, "pess_per_pub"), f_fix(1), pth)
    nb.num(g, "qpuOverheadBase", BUD, ("variants", "base", "overhead_s"), f_int)
    nb.num(g, "qpuRepDelayBase", BUD, ("variants", "base", "rep_delay_us"), f_int)
    nb.num(g, "qpuOverheadPess", BUD, ("variants", "pess", "overhead_s"), f_int)
    nb.num(g, "qpuRepDelayPess", BUD, ("variants", "pess", "rep_delay_us"), f_int)
    pd = nb.get(BUD, ("variants", "pess", "durations"))
    mp = re.search(r"\(([0-9.]+)-([0-9.]+) us; CAL ([0-9.]+)-([0-9.]+) us\)", pd)
    nb.derived(g, "durLdirectPessMin", float(mp.group(1)), f_fix(1), f"regex on {BUD} :: variants > pess > durations")
    nb.derived(g, "durLdirectPessMax", float(mp.group(2)), f_fix(1), f"regex on {BUD} :: variants > pess > durations")
    bd = nb.get(BUD, ("variants", "base", "durations"))
    mb2 = re.search(r"CAL ([0-9.]+)-([0-9.]+) us", bd)
    nb.derived(g, "durCalBase", float(mb2.group(2)), f_fix(0), f"regex on {BUD} :: variants > base > durations")
    nb.derived(g, "durCalPess", float(mp.group(4)), f_fix(0), f"regex on {BUD} :: variants > pess > durations")

    # ---- first-round verification (V-eval), H-direct under rule R
    g = "verification_v_eval1"
    nb.num(g, "vevalOneDPHdirect", VE1, ("v9_summary", "hdirect_max_abs_dp"), f_fix(3))
    nb.num(g, "vevalOneDEtaHdirect", VE1, ("v9_summary", "hdirect_max_abs_deta_uniform"), f_fix(4))
    od = ("v9_summary", "other_designs")
    nb.num(g, "vevalOneLdirectFirstRunDP", VE1, od + ("LD_4.npz", "dp", "4096"), f_fixs(3),
           "one L-direct key, first Aer run, N = 4096")
    nb.num(g, "vevalOneLdirectRerunDP", VE1, od + ("LD_4_r2.npz", "dp", "4096"), f_fixs(3),
           "same key, rerun with another seed, N = 4096")

    # ---- M4H criteria and v4 protocol skeleton (registered texts; results stay placeholders)
    g = "m4h_spec"
    h3 = r"K-median ≥ (\d+\.\d+), K-layered ≥ (\d+\.\d+), K-median ×1\.5 ≥ (\d+\.\d+)"
    nb.regex(g, "hThreeKmedian", MSH, h3, lambda v: f"{v:.2f}", 1)
    nb.regex(g, "hThreeKlayered", MSH, h3, lambda v: f"{v:.2f}", 2)
    nb.regex(g, "hThreeXOnePtFive", MSH, h3, lambda v: f"{v:.2f}", 3)
    nb.regex(g, "hFiveTrials", MSH, r"각 10([⁰¹²³⁴⁵⁶⁷⁸⁹]+)회 이상", f_sci(0), 1, cast=ev._pow10_sup)
    h7 = r"η 차이 ≤ (\d+\.\d+), P\(인증\) 차이 ≤ (\d+\.\d+)"
    nb.regex(g, "hSevenEta", MSH, h7, lambda v: f"{v:g}", 1)
    nb.regex(g, "hSevenP", MSH, h7, lambda v: f"{v:g}", 2)
    nb.regex(g, "vFourJobAShots", SPEC4, r"KF × ([0-9,]+)\.", f_int, 1, int)
    nb.regex(g, "vFourCalBShots", SPEC4, r"CALA/CALB × ([0-9,]+) \(KF replica optional\)", f_int, 1, int)
    nb.regex(g, "vFourTargetShots", SPEC4, r"Job B: \d+ targets × ([0-9,]+),", f_int, 1, int)

    # ---- further constants quoted in the text (v0.1, second batch)
    g = "paper_extra"
    MS = R + "MILESTONE.md"
    nb.regex(g, "nPackageBudget", SPEC, r"within ([0-9,]+) shots/key", f_int, 1, int)
    nb.regex(g, "budgetDays", SPEC, r"per rolling (\d+) days", f_int, 1, int)
    nb.regex(g, "tieTol", MSH, r"상대 (1e-\d+) 안이면 작은 키", f_sci(0), 1, float)
    nb.regex(g, "hThreeTrials", MSH, r"시나리오마다 10([⁰¹²³⁴⁵⁶⁷⁸⁹]+)회 이상", f_sci(0), 1, cast=ev._pow10_sup)
    nb.regex(g, "steepLo", MSH, r"P가 (\d\.\d)–(\d\.\d)인 구간", lambda v: f"{v:g}", 1)
    nb.regex(g, "steepHi", MSH, r"P가 (\d\.\d)–(\d\.\d)인 구간", lambda v: f"{v:g}", 2)
    nb.regex(g, "critCtvd", MS, r"TVD ≤ (1e-\d+)", f_sci(0), 1, float)
    nb.regex(g, "critDtrials", MS, r"키당 시행 ([0-9,]+)회 이상", f_int, 1, int)
    nb.regex(g, "critFtrials", MS, r"시행 10([⁰¹²³⁴⁵⁶⁷⁸⁹]+)회 이상", f_sci(0), 1, cast=ev._pow10_sup)
    kk = nb.node(W6B)["delivery"]["kat_keys"]
    kats = sorted(kk[i] for i in range(len(kk)))
    nb.derived(g, "katKeyA", kats[0], f_int, f"min {W6B} :: delivery > kat_keys (sorted; no file IDs)")
    nb.derived(g, "katKeyB", kats[-1], f_int, f"max {W6B} :: delivery > kat_keys (sorted; no file IDs)")
    val = nb.node(W6B)["criterion_G_input"]["validation"]
    sk = _first(val.keys(), lambda k: k.startswith("semantics_e_ro_"))
    nb.derived(g, "aerBugEro", float(sk[len("semantics_e_ro_"):].replace("_", ".")), lambda v: f"{v:g}",
               f"parsed from key name {W6B} :: criterion_G_input > validation > {sk}")
    nb.num(g, "aerBugTvd", W6B, ("criterion_G_input", "validation", sk, "nm_branching", "tvd"), f_fix(3),
           "Aer shot branching + NoiseModel readout error, 3-measurement test")
    q99 = _first(nb.node(PW := R + "w6_rigorous/out/s5_power.json")["summary"]["L-direct/T5/(4,4)|K-median"].keys(),
                 lambda k: k.startswith("N99"))
    nb.derived(g, "pNNinetyNine", int(re.match(r"N(\d+)_", q99).group(1)) / 100, lambda v: f"{v:g}",
               f"parsed from key name {PW} :: summary > * > {q99}")
    prot = list(nb.get(OC, ("protocol_rows",)))
    i0 = _first(range(len(prot)), lambda i: prot[i]["tag"] == "main" and prot[i]["scenario"] == "K-median")
    hk = nb.node(OC)["protocol_rows"][i0]["N_T_hist"].keys()
    # Audit v0.1 M7: \nDeval is defined in build() from the e6_D key; here only the linkage
    # "N = smallest N_T chosen by the campaign-v3 rule at K-median" is checked.
    nt_min = min(int(k) for k in hk if int(k) > 0)
    if nt_min != int(E6_D_N_KEY):
        raise SystemExit(f"M7 linkage broken: smallest K-median N_T in {OC} is {nt_min}, "
                         f"but criterion D is quoted at e6_D key {E6_D_N_KEY}; re-read the text")
    grid = list(nb.get(OC, ("protocol", "NT_grid")))
    for v in grid:
        nb.derived(g, mname("nGrid", v), v, f_int, f"{OC} :: protocol > NT_grid contains {v}")
    nb.num(g, "nCalA", W7, ("protocol", "N_CAL_A"), f_int)
    nb.num(g, "nCalB", W7, ("protocol", "N_CAL_B"), f_int)
    fixed = list(nb.get(OC, ("fixed_rows",)))
    for i, rr in enumerate(fixed):
        if rr["N"] == 16384 and rr["scenario"] in ("K-good", "K-slow", "K-mcm3", "K-mcm5", "K-median-x2",
                                                  "K-median-x2.5"):
            nb.num(g, mname("pAllTenFixedLdirect", rr["scenario"], "N", rr["N"]), OC,
                   ("fixed_rows", i, "p_all10"), f_fix(4), "targets only, no KAT gate")
    fb = nb.rec.regex(MS, r"분석적 상한이 ([0-9.e\-]+) 이하", 1, cast=float)
    nb.derived(g, "alphaWide", 10 ** math.floor(math.log10(fb / (nk * (nk - 1)))), f_sci(0),
               "10^floor(log10(critFbound / (numKeys x (numKeys - 1)))): alpha for a campaign-wide bound")
    nb.num(g, "ruleRDiagPAllKmedian", W7, ("oc_protocol", "K-median", "ruleR_diag_p_all10"), f_fix(4))
    nb.num(g, "ruleRLdirectMinPFourK", W4, ("design_eval", "L-direct|T5|4|4|K-median", "min_p_cert", "4096"),
           f_fix(3), "rule R, W4")
    nb.num(g, "ruleRLdirectMinPEightK", W4, ("design_eval", "L-direct|T5|4|4|K-median", "min_p_cert", "8192"),
           f_fix(3), "rule R, W4")


def write(nb: Numbers, m4h: dict):
    lines = [
        "% numbers.tex -- GENERATED by paper/scripts/make_numbers.py; do not edit by hand.",
        "% Every macro is read from an evidence file (path relative to research/ :: key path) or",
        "% derived from such values by the stated formula.  Simulation-only results under an assumed",
        "% noise model; nothing was run on quantum hardware.",
        "% No file-ID -> key mapping and no per-key data in file-ID order appear here.",
        f"% M4H placeholders: mode={m4h['mode']}, final verdict used={m4h['used']}"
        + (f" ({m4h['crosscheck']['verdict']}; agreed by v_eval3/results.json, results_parallel.json and"
           f" MILESTONE_H.md; campaign sha256 {m4h['crosscheck']['campaign_sha256'][:8]}...)"
           if m4h["used"] else "")
        + (f", unresolved={','.join(m4h['unresolved'])}" if m4h["unresolved"] else ""),
        "%",
        r"\newcommand{\MfourHPending}{\textbf{[pending M4H]}}",
        # v0.4: campaign v4.1 macros (vfo...) print \VFourOnePending unless the v4.1 gate passes;
        # campaign v4.2 results are not read at all (fixed placeholder).
        f"% v4.1 gate: mode={V41_STATE.get('mode')}, used={V41_STATE.get('used')}"
        + (f" (registration sha256 {V41_STATE.get('registration_sha256_prefix')}...; printed verdict: "
           f"{V41_STATE.get('text_verdict')})" if V41_STATE.get("used") else f" ({V41_STATE.get('reason')})"),
        r"\newcommand{\VFourOnePending}{\textbf{[pending v4.1]}}",
        r"\newcommand{\VFourTwoPending}{\textbf{[pending v4.2]}}",
        f"% v4.3 gate: mode={V43_STATE.get('mode')}, used={V43_STATE.get('used')}"
        + (f" (registration sha256 {V43_STATE.get('registration_sha256_prefix')}...; printed verdict: "
           f"{V43_STATE.get('text_verdict')})" if V43_STATE.get("used") else f" ({V43_STATE.get('reason')})"),
        r"\newcommand{\VFourThreePending}{\textbf{[pending v4.3]}}",
        f"% v4.3.2 gate: mode={V432_STATE.get('mode')}, used={V432_STATE.get('used')}"
        + (f" (registration sha256 {V432_STATE.get('registration_sha256_prefix')}...; printed verdict: "
           f"{V432_STATE.get('text_verdict')}; audit={V432_STATE.get('audit_verdict')})"
           if V432_STATE.get("used") else f" ({V432_STATE.get('reason')})"),
        r"\newcommand{\VFourThreeTwoPending}{\textbf{[pending v4.3.2]}}",
    ]
    group = None
    for it in nb.items:
        if it["group"] != group:
            group = it["group"]
            lines += ["", f"% ---- {group} " + "-" * max(4, 60 - len(group))]
        note = f"  [{it['note']}]" if it["note"] else ""
        lines.append(f"% {it['source']}{note}")
        lines.append(rf"\newcommand{{\{it['name']}}}{{{it['tex']}}}")
    lines.append("")
    OUT_TEX.write_text("\n".join(lines), encoding="utf-8")

    def jsonable(v):
        if isinstance(v, float) and not math.isfinite(v):
            return str(v)
        return v if isinstance(v, (int, float, str, bool)) or v is None else str(v)

    OUT_JSON.write_text(json.dumps({
        "generated_by": "paper/scripts/make_numbers.py",
        "caveat": "Simulation-only, assumed noise model; nothing was run on hardware.",
        "m4h": m4h,
        "v41": dict(V41_STATE),
        "v43": dict(V43_STATE),
        "v432": dict(V432_STATE),
        "evidence": nb.rec.evidence_list(),
        "macros": [{"name": it["name"], "group": it["group"], "value": jsonable(it["value"]),
                    "tex": it["tex"], "source": it["source"], "note": it["note"]} for it in nb.items],
    }, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--m4h", choices=["auto", "off", "require"], default="auto")
    args = ap.parse_args()
    nb = Numbers()
    build(nb)
    build_paper(nb)
    m4h = add_m4h(nb, args.m4h)
    write(nb, m4h)
    print(f"wrote {OUT_TEX} ({len(nb.items)} macros; M4H used={m4h['used']})")
    if m4h["unresolved"]:
        print("WARNING: M4H macros unresolved or failing a check (all M4H macros kept as placeholders):",
              ", ".join(m4h["unresolved"]))


# ===========================================================================
# v0.2 block -- owner: sections/abstract.tex, sections/introduction.tex,
# sections/conclusion.tex, main.tex (title).  Added 2026-12-07.
# Prior-art noise pass rates (r7_literature/prior_art/noise_baselines.json), the
# R5-recorded per-shot cost and Open Plan budget (audit M3, m15), the L-direct
# full-domain register-a cost (audit M4), the source of the package's CZ claim
# (audit m8) and the prior-art search date.  Chained onto build_paper() so that
# main() picks it up without editing main(); must stay above the __main__ guard.
# ===========================================================================

def build_intro_v02(nb: Numbers):
    g = "intro-v0.2"
    have = {it["name"]: it["value"] for it in nb.items}
    NB = "r7_literature/prior_art/noise_baselines.json"
    NBPY = "r7_literature/prior_art/noise_baselines.py"
    PAC = "r7_literature/PRIOR_ART_CHECK.md"
    R5 = "r5_context/RESULTS.md"
    R5S = "r5_context/sources.json"
    REP = "r6_m4_redesign/REPORT_M4_재설계.md"
    W1A = "r6_m4_redesign/w1a_direct/results.json"
    W1C = "r6_m4_redesign/w1c_reachable/results.json"

    # -- null pass rates of prior success criteria (our re-computation, literature track) --
    nbk = list(nb.node(NB).keys())
    tk = _first(nbk, lambda k: k.startswith("tippeconnic_top") and k.endswith("_pass_rate_uniform_noise"))
    nb.num(g, "icTippPassUniform", NB, (tk,), f_pct(1),
           "P(true key among the top-K invertible outcomes | uniform outcomes), Tippeconnic arXiv:2507.10592 criterion")
    nb.derived(g, "icTippTopK", int(re.match(r"tippeconnic_top(\d+)_", tk).group(1)), f_int,
               f"parsed from key name {NB} :: {tk}")
    nb.regex(g, "icTippShots", NBPY, r"multinomial\((\d+),", f_int, 1, int)
    nb.num(g, "icNullTrialsPrior", NB, ("trials",), f_int, "Monte Carlo trials of the top-K re-computation")
    rows = sorted((int(re.match(r"lelli_(\d+)bit_row$", k).group(1)), k) for k in nbk
                  if re.match(r"lelli_(\d+)bit_row$", k))
    if len(rows) != 2:
        raise ValueError(f"expected two Lelli rows in {NB}, found {rows}")
    (blo, klo), (bhi, khi) = rows
    nb.derived(g, "icLelliBitsLo", blo, f_int, f"parsed from key name {NB} :: {klo}")
    nb.derived(g, "icLelliBitsHi", bhi, f_int, f"parsed from key name {NB} :: {khi}")
    nb.num(g, "icLelliPassLo", NB, (klo, "P_true_d_among_random_candidates"), f_pct(0),
           "1-(1-1/n)^S: uniform candidates include the true key (any-candidate-passes-[d]G=Q criterion)")
    nb.num(g, "icLelliPassHi", NB, (khi, "P_true_d_among_random_candidates"), f_pct(0),
           "1-(1-1/n)^S, as above")
    s_lo = nb.num(g, "icLelliShots", NB, (klo, "shots"), f_int)
    if nb.get(NB, (khi, "shots")) != s_lo:
        raise ValueError("Lelli rows differ in shots; the text quotes one shot count")

    # -- budget caveat (audit M3): R5-recorded per-shot cost, pessimistic per-PUB margin --
    nb.regex(g, "icShotCostRFiveLo", R5, r"shot당 시간은 ([0-9.]+)–([0-9.]+) ms", f_fix(2), 1, float)
    nb.regex(g, "icShotCostRFiveHi", R5, r"shot당 시간은 ([0-9.]+)–([0-9.]+) ms", f_fix(2), 2, float)
    nb.derived(g, "icPessPubMargin", have["critElimitS"] - have["qpuWorstPessPerPub"], f_fix(1),
               "critElimitS - qpuWorstPessPerPub (pessimistic per-PUB margin of the worst allowed v3 path)")

    # -- Open Plan budget as recorded by R5 from IBM documentation (audit m15) --
    pat = r"up to (\d+) minutes on a QPU per (\d+)-day rolling window"
    mins = nb.regex(g, "icOpenPlanMinutes", R5S, pat, f_int, 1, int)
    days = nb.regex(g, "icOpenPlanDays", R5S, pat, f_int, 2, int)
    nb.num(g, "icOpenPlanAccessed", R5S, ("accessed",), lambda v: tex_escape(str(v)), "access date of R5 web sources")
    if mins * 60 != have["critEtotalS"] or days != have["budgetDays"]:
        raise ValueError("R5-recorded Open Plan budget differs from the milestone/SPEC values")

    # -- audit m8: the package's CZ claim, from a sentence that states it as a claim --
    claim = nb.regex(g, "icCzPackageClaimed", REP, r"패키지가 주장한 (\d+) CZ", f_int, 1, int)
    if claim != have["czPackageClaimed"]:
        raise ValueError("REPORT and SPEC disagree on the package's claimed CZ count")

    # -- audit M4: full-domain L-direct register-a cost (best T5 block per first-register constant) --
    st = list(nb.get(W1C, ("stages",)))
    ma = have["numMa"]
    idx = [i for i, s in enumerate(st) if s["m_a"] == ma]
    tot, parts = 0, []
    for i in idx:
        c = nb.get(W1C, ("stages", i, "constant"))
        mm = re.fullmatch(r"\[(\d+)\]G", c)
        if not mm:
            raise ValueError(f"unexpected stage constant {c!r}")
        k = f"k{int(mm.group(1))}|T5"
        tot += nb.get(W1A, ("per_constant_best", k, "cz"))
        parts.append(k)
    if len(parts) != ma:
        raise ValueError("register-a stage count mismatch")
    nb.derived(g, "icARegLdirectFullTFive", tot, f_int,
               f"sum of {W1A} :: per_constant_best > {{{', '.join(parts)}}} > cz, constants from "
               f"{W1C} :: stages (m_a = numMa)")

    # -- date of the prior-art search (time-sensitive scope statement) --
    nb.regex(g, "icPriorArtDate", PAC, r"작성일: (\d{4}-\d{2}-\d{2})", lambda v: tex_escape(str(v)), 1, str)


_build_paper_before_intro_v02 = build_paper


def build_paper(nb: Numbers):  # noqa: F811 -- chained wrapper (see block comment above)
    _build_paper_before_intro_v02(nb)
    build_intro_v02(nb)


# ===========================================================================
# v0.2 block -- owner: sections/appendix.tex and sections/backmatter.tex.  Added 2026-12-07.
# Macro names start with "app" to avoid collisions with other blocks.  Audit v0.1 items:
# m1 (the R1 settings span two noise-model variants), m10 (the N label of interpretation
# decision 5 is bound to its own evidence key), plus the readout-error cap of the
# K-median x f scenarios.  Chained onto build_paper() like the block above; must stay above
# the __main__ guard.
# ===========================================================================

def build_appendix_v02(nb: Numbers):
    R = "r6_m4_redesign/"
    R1R = "r1_qasm_audit/results.json"
    VE1 = R + "verification/v_eval/results.json"
    W5LIB = R + "w5_campaign/w5lib.py"
    W4LIB = R + "w4_eval/w4lib.py"
    MG = R + "w6_rigorous/out/s5b_margins.json"
    g = "appendix-v0.2"

    # m1: the R1 audit grid of the original package circuit uses two noise-model variants.
    for var, lab in (("additive", "Additive"), ("budgeted", "Budgeted")):
        nb.num(g, f"appROneN{lab}", R1R, ("goal6_noise_actual", var, "n_settings"), f_int,
               f"R1 settings, {var} variant")
        nb.num(g, f"appROneEtaMax{lab}", R1R, ("goal6_noise_actual", var, "eta_range", 1), f_fix(4),
               f"largest fitted signal fraction of the package circuit, {var} variant")

    # K-median x f: e_ro is multiplied by f with a cap; check that no factor used reaches the cap.
    cap = nb.regex(g, "appEroCap", W5LIB, r'e_ro=min\(([0-9.]+), s\["e_ro"\] \* f\)', lambda v: f"{v:g}")
    ero_km = float(re.search(r"^_KM = dict\(.*?e_ro=([0-9.e\-]+)", nb.rec.text(W4LIB), re.M).group(1))
    fmax = max(float(f) for f in nb.get(MG, ("factors",)))
    if fmax * ero_km >= cap:
        raise SystemExit(f"readout cap {cap} reached at factor {fmax}: revise the appendix wording")

    # m10: N of the first-iteration rule-R Aer comparison of L-direct (decision 5) is the key of the
    # quoted deviation in the same evidence object, not a campaign-v3 grid literal.
    od = nb.node(VE1)["v9_summary"]["other_designs"]
    dp1 = od["LD_4.npz"]["dp"]
    kmax = max(dp1.keys(), key=lambda k: abs(dp1[k]))
    items = {it["name"]: it for it in nb.items}
    if dp1[kmax] != items["vevalOneLdirectFirstRunDP"]["value"]:
        raise SystemExit("vevalOneLdirectFirstRunDP is not the largest first-run deviation; re-read decision 5")
    for nm in ("vevalOneLdirectFirstRunDP", "vevalOneLdirectRerunDP"):
        if not items[nm]["source"].endswith(f"dp > {kmax}"):
            raise SystemExit(f"{nm} is not read at N = {kmax}; decision 5 would pair values at different N")
    nb.derived(g, "appVevalOneLdirectN", int(kmax), f_int,
               f"key name argmax_k |{VE1} :: v9_summary > other_designs > LD_4.npz > dp > k| (the key "
               f"vevalOneLdirectFirstRunDP and vevalOneLdirectRerunDP are read from)")


_build_paper_before_appendix_v02 = build_paper


def build_paper(nb: Numbers):  # noqa: F811 -- chained wrapper (see block comment above)
    _build_paper_before_appendix_v02(nb)
    build_appendix_v02(nb)


# ===========================================================================
# v0.2 block -- owner: sections/problem.tex, sections/design.tex,
# sections/certification.tex, sections/methods.tex.  Added 2026-12-07.
# Macro names start with "pdc" to avoid collisions with other blocks.  Audit v0.1 items:
# M4 (register-a saving split into its two causes, with the L-direct register-a cost of the
# assembled package-key circuit), M5 (largest Aer-vs-dmsim signal-fraction difference over ALL
# comparisons in e9_G, not only W6b's 120 pairs), m2 (validity checks labelled by law family),
# m3 (effect of the unregistered D0 tie rule in V-proof and V-eval2), m11 (rule-R margin behind
# the infinity in Table 1).  No file-ID-keyed object is read (e5 'largest_logEI_diffs' and
# 'logEI_diffs_N_ge_64' carry file IDs in their 'table' strings and are NOT touched).
# Chained onto build_paper() like the blocks above; must stay above the __main__ guard.
# ===========================================================================

def build_pdc_v02(nb: Numbers):
    g = "pdc-v0.2"
    have = {it["name"]: it["value"] for it in nb.items}
    R = "r6_m4_redesign/"
    W1A = R + "w1a_direct/results.json"
    W4 = R + "w4_eval/results.json"
    W6A = R + "w6_rigorous/results.json"
    VP = R + "verification/v_proof/results.json"
    VP1 = R + "verification/v_proof/out/vp1_compare.json"
    VPMD = R + "verification/v_proof/RESULTS.md"
    E5 = R + "verification/v_eval2/out/e5_rule_crosscheck.json"
    VE2MD = R + "verification/v_eval2/VERIFICATION.md"
    E9 = R + "verification/v_eval2/out/e9_G.json"
    ma = int(have["numMa"])

    # -- audit M4: register a of the assembled L-direct circuit for the package key ----------
    pc = ("package_comparison_d7_44",)
    ks = list(nb.get(W1A, pc + ("stages_k",)))
    if ks[:ma] != [2 ** (ma - 1 - s) for s in range(ma)]:
        raise ValueError("first numMa stages of the W1a package comparison are not [2^(m_a-1)]G..G")
    st = list(nb.get(W1A, pc + ("W1a_T5_common_assignment",)))
    if sum(st) != have["czLdirectRefKey"]:
        raise ValueError("W1a common-assignment stage counts do not sum to czLdirectRefKey")
    pk = list(nb.get(W1A, pc + ("package_T5",)))
    if sum(pk[:ma]) != have["aRegPackageTFive"]:
        raise ValueError("package register-a stages in W1a and W1c disagree")
    areg = nb.derived(g, "pdcARegLdirectRefKey", sum(st[:ma]), f_int,
                      f"sum of the first numMa entries of {W1A} :: package_comparison_d7_44 > "
                      f"W1a_T5_common_assignment (register a of the L-direct T5 circuit for the package key; "
                      f"all entries sum to czLdirectRefKey)")
    best_pl = list(nb.get(W1A, pc + ("W1a_T5_per_constant_best",)))
    abest = nb.derived(g, "pdcARegLdirectBestPlacements", sum(best_pl[:ma]), f_int,
                       f"sum of the first numMa entries of {W1A} :: package_comparison_d7_44 > "
                       f"W1a_T5_per_constant_best (each constant at its own best placement; not realisable "
                       f"in one circuit if the placements differ)")
    if "icARegLdirectFullTFive" in have and have["icARegLdirectFullTFive"] != abest:
        raise ValueError("intro block and pdc block disagree on the best full-domain register-a cost")
    nb.derived(g, "pdcARegSynthFactor", have["aRegPackageTFive"] / areg, f_fix(1),
               "aRegPackageTFive / pdcARegLdirectRefKey (full domain: package synthesis -> L-direct synthesis)")
    nb.derived(g, "pdcARegReachFactor", areg / have["aRegTotalTFive"], f_fix(1),
               "pdcARegLdirectRefKey / aRegTotalTFive (L-direct full domain -> R-variant reachable domain)")

    # -- audit m11: why rule R never certifies L-conj at K-layered -----------------------------
    mrg = nb.num(g, "pdcMarginRuleRLconjKlayered", W4, ("design_eval", "L-conj|T5|4|4|K-layered", "margin_min"),
                 f_margin, "smallest per-shot rule-R margin over keys")
    if not (mrg < have["ruleRGmin"] and math.isinf(have["nNinetyRuleRLconjKlayered"])):
        raise ValueError("L-conj K-layered: margin/infinity explanation no longer holds")

    # -- audit m2: producer's validity checks at alpha = 0.1, by law family ---------------------
    a2 = nb.node(W6A)["validity"]["0.1"]["a2_max_exact"]
    nfix = max(a2.keys(), key=lambda k: a2[k])
    if a2[nfix] != have["validityWSixAFixed"]:
        raise ValueError("validityWSixAFixed is not the largest exact two-point fixed-N rate")
    nb.derived(g, "pdcValidityFixedN", int(nfix), f_int,
               f"argmax key of {W6A} :: validity > 0.1 > a2_max_exact (N of validityWSixAFixed)")
    nb.num(g, "pdcValidityTwoPointAnytime", W6A, ("validity", "0.1", "a2_anytime_max"), f_fix(4),
           "two-point laws, exact DP, anytime, alpha = 0.1")
    cal = nb.node(VP)["calibration"]
    best = (-1.0, None)
    for grid in ("A1_two_point_continuous_grid_fixedN", "A1r_two_point_realisable_fixedN"):
        for k in cal[grid].keys():
            if k.endswith("alpha=0.1") and cal[grid][k] > best[0]:
                best = (cal[grid][k], k)
    if best[0] != have["validityFixedMaxAlphaPtOne"]:
        raise ValueError("V-proof fixed-N maximum moved")
    nb.derived(g, "pdcValidityVproofFixedN", int(re.match(r"N=(\d+)\|", best[1]).group(1)), f_int,
               f"N parsed from the argmax key of {VP} :: calibration > A1*_fixedN > *alpha=0.1")

    # -- audit m3: effect of the unregistered D0 tie rule -----------------------------------------
    nb.num(g, "pdcTieVproofMaxDiff", VP1, ("max_dEI",), f_fix(1),
           "largest |log E_I| difference between V-proof and rule_s.py (exact key ties in the D0 fit)")
    nb.num(g, "pdcTieVproofTables", VP, ("compare", "tables_dEI_gt_1e6"), f_int,
           "tables with |d log E_I| > 1e-6 (all exact key ties)")
    if nb.get(VP, ("compare", "tables_dEI_gt_1e6_not_exact_key_tie")) != 0:
        raise ValueError("V-proof: log E_I differences outside exact key ties")
    nb.num(g, "pdcTieVproofMaxLogEI", VP, ("compare", "max_logEI_where_dEI_gt_1e6"), f_fixs(1),
           "largest log E_I on those tables")
    nmax = nb.regex(g, "pdcTieVproofMaxN", VPMD, r"최대 ([0-9.]+) nats 다릅니다\(N ≤ (\d+)\)", f_int, 2, int)
    vmax = nb.rec.regex(VPMD, r"최대 ([0-9.]+) nats 다릅니다\(N ≤ (\d+)\)", 1, float)
    if abs(vmax - round(nb.get(VP1, ("max_dEI",)), 1)) > 1e-9:
        raise ValueError("V-proof RESULTS.md and vp1_compare.json disagree on the tie effect")
    _ = nmax
    nb.num(g, "pdcTieVevalTwoMaxDiff", E5, ("logEI_diff_vs_vproof", "max"), f_fix(3),
           "V-eval2 (relative-tolerance tie rule) vs V-proof, largest |d log E_I|")
    nb.num(g, "pdcTieVevalTwoTables", E5, ("logEI_diff_vs_vproof", "n_gt_1e6"), f_int)
    ntab = list(nb.get(E5, ("logEI_diff_vs_vproof", "N_of_tables_gt_1e6")))
    nb.derived(g, "pdcTieVevalTwoNLo", min(ntab), f_int,
               f"min {E5} :: logEI_diff_vs_vproof > N_of_tables_gt_1e6")
    nb.derived(g, "pdcTieVevalTwoNHi", max(ntab), f_int,
               f"max {E5} :: logEI_diff_vs_vproof > N_of_tables_gt_1e6")
    for k in ("cert_key_disagree_w6a", "cert_key_disagree_vproof", "n_pass_disagree_w6a"):
        if nb.get(E5, ("frozen_alpha", k)) != 0:
            raise ValueError(f"V-eval2 frozen-level decision disagreement: {k}")
    tol2 = nb.rec.regex(VE2MD, r"D0 로그우도가 상대 (1e-\d+) 안인 키를 동률로", 1, float)
    if tol2 != have["tieTol"]:
        raise ValueError("V-eval2's tie tolerance differs from the planned prereg-v3 tolerance (H-D4)")

    # -- audit M5: Aer vs dmsim signal fractions over ALL e9_G comparisons ------------------------
    summ = nb.node(E9)["summary"]
    vals = {}
    for k in summ.keys():
        ent = summ[k]
        if isinstance(ent, ev.Node) and not ent.is_list and "max_abs_d_eta" in ent:
            vals[k] = ent["max_abs_d_eta"]
    kbest = max(vals, key=vals.get)
    if kbest != "own|K-layered":
        raise ValueError(f"largest |d eta| now in {kbest}; update methods.tex wording")
    nb.derived(g, "pdcAerMaxdEtaAny", vals[kbest], f_fix(4),
               f"max over {E9} :: summary > * > max_abs_d_eta (entries: {', '.join(sorted(vals))})")
    nb.num(g, "pdcAerOwnKlayeredTables", E9, ("summary", "own|K-layered", "n_tables"), f_int,
           "files in the verifier's own Aer runs at K-layered")
    nb.num(g, "pdcAerWSixBPairs", E9, ("summary", "w6b_all120", "n"), f_int, "W6b Aer file-setting pairs")


_build_paper_before_pdc_v02 = build_paper


def build_paper(nb: Numbers):  # noqa: F811 -- chained wrapper (see block comment above)
    _build_paper_before_pdc_v02(nb)
    build_pdc_v02(nb)


# ===========================================================================
# v0.2 block -- owner: sections/results.tex, sections/hardware.tex,
# sections/limitations.tex.  Added 2026-12-07.
# Audit fixes M3 (R5-recorded per-shot cost vs. break-even, pessimistic per-PUB margin),
# M5 (Delta-eta maximum over all e9_G summary entries), M7 (criterion-B own-path pass
# count; N of criterion D taken from the e6_D key that vevalMinPSixK is read from), m1
# (two R1 noise variants), m5 (probe jobs of the worst path), m6 (fixed-N trial counts,
# KAT shots of the W7 H-direct plan), m7 (steep region from REPORT), m9 (criterion C over
# three paths), m10 (verifier-side budget values, E4/K-good trial count, campaign-wide
# alpha from REPORT, N labels from the keys the values are read from), m12 (figure axis
# and table-count facts read from the figure scripts / evidence), REPORT section 7.2
# item 4 (budget guard vs. recorded per-shot cost), and the F1 placeholder.
# Chained onto build_paper(); must stay above the __main__ guard.
# ===========================================================================

def build_results_hw_limits_v02(nb: Numbers):
    g = "results-hw-limits-v0.2"
    have = {it["name"]: it["value"] for it in nb.items}
    srcs = {it["name"]: it["source"] for it in nb.items}
    R = "r6_m4_redesign/"
    REP = R + "REPORT_M4_재설계.md"
    R5 = "r5_context/RESULTS.md"
    R1R = "r1_qasm_audit/results.json"
    W4 = R + "w4_eval/results.json"
    W7 = R + "w7_campaign/results.json"
    OC = R + "w7_campaign/out/s3_oc.json"
    BUD = R + "w7_campaign/out/s2_budget.json"
    HD = R + "w7_campaign/out/s5_hdirect.json"
    HDPY = R + "w7_campaign/s5_hdirect.py"
    E2 = R + "verification/v_eval2/out/e2_B.json"
    E3 = R + "verification/v_eval2/out/e3_C.json"
    E6 = R + "verification/v_eval2/out/e6_D.json"
    E7 = R + "verification/v_eval2/out/e7_E.json"
    E9 = R + "verification/v_eval2/out/e9_G.json"
    FIG4 = R + "paper/figures/scripts/fig4_margins.py"
    FIG7 = R + "paper/figures/scripts/fig7_nulls.py"

    def key_of(macro: str, pattern: str, f: str, parent: tuple) -> int:
        """Shot count N taken from the evidence key that `macro` was read from (membership checked)."""
        m = re.search(pattern, srcs[macro])
        if not m:
            raise ValueError(f"cannot find the N key in the source of {macro}: {srcs[macro]}")
        k = m.group(1)
        if k not in nb.get(f, parent):
            raise ValueError(f"{f} :: {' > '.join(parent)} has no key {k}")
        return int(k)

    # -- audit M7: criterion B own-path pass count; N of criterion D from the e6_D key --
    nb.num(g, "rlBlocksPassPathOne", E2, ("summary", "pass_path1"), f_int,
           "stage blocks passing the verifier's own code path (criterion B)")
    nD = key_of("vevalMinPSixK", r":: fixed > (\d+) > min_p$", E6, ("fixed",))
    nb.derived(g, "rlNDevalVevalTwo", nD, f_int,
               f"key of {E6} :: fixed > {nD} (the key vevalMinPSixK is read from)")
    if nD != have["nDeval"]:
        raise ValueError("N of criterion D (e6_D key) differs from the smallest K-median N_T (nDeval)")
    if nb.get(E6, ("fixed", str(nD), "trials_per_key")) != have["vevalTrialsPerKey"]:
        raise ValueError("trials per key at the criterion-D N differ from vevalTrialsPerKey")

    # -- audit m9: criterion C, maximum over the three simulation paths --
    tv = [nb.get(E3, ("summary", k)) for k in ("max_tvd_own", "max_tvd_w2", "max_tvd_vlib")]
    nb.derived(g, "rlTvdMaxThreePaths", max(tv), f_sci(1),
               f"max of {E3} :: summary > max_tvd_own | max_tvd_w2 | max_tvd_vlib")

    # -- audit m10: criterion E as judged by V-eval2 (e7_E), and its pessimistic per-PUB margin --
    for k, nm in (("base_one", "Base"), ("base_per_pub", "BasePerPub"), ("pess_one", "Pess"),
                  ("pess_per_pub", "PessPerPub")):
        nb.num(g, f"rlVevalQpuWorst{nm}", E7, ("worst", k, "seconds"), f_fix(1), "V-eval2, worst allowed path")
        if nb.get(E7, ("worst", k, "shots")) != have["shotsWorstPath"]:
            raise ValueError("V-eval2 worst path has a different shot count from the producer's")
    pp = nb.get(E7, ("worst", "pess_per_pub", "seconds"))
    nb.derived(g, "rlVevalPessPubMargin", have["critElimitS"] - pp, f_fix(1),
               "critElimitS - rlVevalQpuWorstPessPerPub")

    # -- audit M3: per-shot cost recorded by R5 (implied by the package's job plan) vs. break-even --
    pat = r"shot당 시간은 ([0-9.]+)–([0-9.]+) ms"
    clo = nb.regex(g, "rlShotCostRFiveLo", R5, pat, f_fix(2), 1, float)
    nb.regex(g, "rlShotCostRFiveHi", R5, pat, f_fix(2), 2, float)
    thr = max(have[k] for k in ("perShotThrOneTwoS", "perShotThrPubTwoS", "perShotThrOneFiveS",
                                "perShotThrPubFiveS"))
    if not clo > thr:
        raise ValueError("the text says the recorded per-shot cost exceeds every break-even threshold")
    nb.derived(g, "rlPessPubMargin", have["critElimitS"] - have["qpuWorstPessPerPub"], f_fix(1),
               "critElimitS - qpuWorstPessPerPub (producer's worst allowed path)")
    # budget guard at the recorded cost (REPORT section 7.2 item 4): cap at the largest tabulated
    # per-shot cost not above the recorded lower value (caps are non-increasing in the cost)
    rows = nb.node(BUD)["dynamic_guard_table"]
    tab = [(rows[i]["c_ms"], rows[i]["a_s"], rows[i]["per_pub"], rows[i]["effective_cap"])
           for i in range(len(rows))]
    for a_s, pub in {(t[1], t[2]) for t in tab}:
        caps = [t[3] for t in sorted(t for t in tab if (t[1], t[2]) == (a_s, pub))]
        if any(x < y for x, y in zip(caps, caps[1:])):
            raise ValueError("budget-guard cap is not non-increasing in the per-shot cost")
    cref = max(t[0] for t in tab if t[0] <= clo)
    gcap = max(t[3] for t in tab if t[0] == cref)
    nb.derived(g, "rlGuardCms", cref, f_fix(1),
               f"largest {BUD} :: dynamic_guard_table > [] > c_ms not above rlShotCostRFiveLo")
    nb.derived(g, "rlGuardCap", gcap, f_int,
               f"max over the variants of {BUD} :: dynamic_guard_table > [c_ms = rlGuardCms] > effective_cap")
    prot = nb.node(OC)["protocol_rows"]
    iK = _first(range(len(prot)), lambda i: prot[i]["tag"] == "main" and prot[i]["scenario"] == "K-layered")
    hist = prot[iK]["N_T_hist"]
    above = sum(hist[k] for k in hist.keys() if int(k) > gcap) + have["stopCapKlayered"]
    nb.derived(g, "rlShareKlayeredAboveGuardCap", above / prot[iK]["trials"], f_pct(0),
               f"({OC} :: protocol_rows > {iK} > N_T_hist > [N_T > rlGuardCap] + stopCapKlayered) / trials")

    # -- audit m10: KAT-only miss count and its trial count from the same E4 / K-good entry --
    gate = nb.node(W7)["kat_errors"]["gate"]
    iE4 = _first(range(len(gate)),
                 lambda i: gate[i]["scenario"] == "K-good" and gate[i]["error"].startswith("E4_"))
    o4 = gate[iE4]["outcomes_kat_only"]
    nb.derived(g, "rlKatTrialsEFourKgood", sum(o4[k] for k in o4.keys()), f_int,
               f"sum {W7} :: kat_errors > gate > {iE4} (K-good, E4_*) > outcomes_kat_only > *")
    if o4["RUN_B"] != have["katMissedOnly"]:
        raise ValueError("katMissedOnly is not the K-good E4 KAT-only miss count")

    # -- audit m10: campaign-wide alpha and shot factor as stated in REPORT section 5.2 --
    sup = str.maketrans("⁻⁰¹²³⁴⁵⁶⁷⁸⁹", "-0123456789")
    nb.regex(g, "rlAlphaWide", REP, r"α = 10([⁻⁰¹²³⁴⁵⁶⁷⁸⁹]+)로 다시 등록", f_sci(0), 1,
             cast=lambda s: 10.0 ** int(s.translate(sup)))
    nb.regex(g, "rlShotFactorWide", REP, r"샷 수는 약 ([0-9.]+)배로", lambda v: f"{v:g}", 1, float)

    # -- audit m10: N labels from the keys the labelled values are read from --
    w4p = ("design_eval", "L-direct|T5|4|4|K-median", "min_p_cert")
    for nm, src in (("rlNWFourLow", "ruleRLdirectMinPFourK"), ("rlNWFourHigh", "ruleRLdirectMinPEightK")):
        n = key_of(src, r"min_p_cert > (\d+)$", W4, w4p)
        nb.derived(g, nm, n, f_int, f"key of {W4} :: {' > '.join(w4p)} > {n} (the key {src} is read from)")
    e9p = ("summary", "own|K-median", "max_abs_dP")
    for nm, src in (("rlNAerSixK", "aerMaxdPSixK"), ("rlNAerEightK", "aerMaxdPEightK")):
        n = key_of(src, r"max_abs_dP > (\d+)$", E9, e9p)
        nb.derived(g, nm, n, f_int, f"key of {E9} :: {' > '.join(e9p)} > {n} (the key {src} is read from)")

    # -- audit m7: steep region of criterion G as used by V-eval2 / REPORT (not MILESTONE_H) --
    sp = r"P\(인증\)이 (\d\.\d)–(\d\.\d)인 구간"
    nb.regex(g, "rlSteepLo", REP, sp, lambda v: f"{v:g}", 1)
    nb.regex(g, "rlSteepHi", REP, sp, lambda v: f"{v:g}", 2)

    # -- audit M5: Delta-eta maximum over every e9_G summary entry, and where it is attained --
    summ = nb.node(E9)["summary"]
    cand = []
    for k in summ.keys():
        ent = summ[k]
        if isinstance(ent, ev.Node) and not ent.is_list and "max_abs_d_eta" in ent:
            cand.append((ent["max_abs_d_eta"], k))
    vmax, kmax = max(cand)
    nb.derived(g, "rlAerMaxdEtaAllEntries", vmax, f_fix(4),
               f"max over {E9} :: summary > * > max_abs_d_eta (attained at {kmax})")
    nb.num(g, "rlAerMaxdEtaOwnKlayered", E9, ("summary", "own|K-layered", "max_abs_d_eta"), f_fix(4))
    if kmax != "own|K-layered":
        raise ValueError("the text names the verifier's own K-layered comparison as the largest Delta-eta")
    nb.num(g, "rlWsixbPairs", E9, ("summary", "w6b_all120", "n"), f_int, "file-setting pairs of W6b's Aer samples")

    # -- audit m5: probe jobs on the worst allowed path --
    jobs = nb.node(BUD)["jobs_worst_allowed"]
    ip = [i for i in range(len(jobs)) if re.match(r"P\d ", jobs[i]["name"])]
    nb.derived(g, "rlShotsProbes", sum(jobs[i]["shots"] for i in ip), f_int,
               f"sum {BUD} :: jobs_worst_allowed > [name P1-P3] > shots")
    nj = nb.num(g, "rlJobsWorstPath", BUD, ("worst_allowed", "jobs"), f_int)
    if len(jobs) != nj:
        raise ValueError("job list and job count of the worst path differ")

    # -- audit m6: trials per fixed-N scenario; KAT shots of the W7 H-direct cost plan --
    fr = nb.node(OC)["fixed_rows"]
    tl = {fr[i]["trials"] for i in range(len(fr))}
    hr = nb.node(HD)["rows"]
    th = {hr[i]["trials"] for i in range(len(hr))}
    if len(tl) != 1 or len(th) != 1:
        raise ValueError("fixed-N rows have different trial counts; the text quotes one")
    nb.derived(g, "rlFixedTrialsLdirect", tl.pop(), f_int, f"{OC} :: fixed_rows > [] > trials (all equal)")
    nb.derived(g, "rlFixedTrialsHdirect", th.pop(), f_int, f"{HD} :: rows > [] > trials (all equal)")
    ks = nb.regex(g, "rlKatShotsHdirPlan", HDPY,
                  r'\((\d+) if \(j\["name"\]\.startswith\("A "\) and c in ids_k\)', f_int, 1, int)
    # gate estimate for that plan, as stated in REPORT section 1 (KAT keys are public by design;
    # no file ID is involved); checked against the plan's KAT shots and the delivered KAT keys
    kp = r"KAT를 ([0-9,]+)샷으로 돌리면 ×1\.5에서 KAT 키 (\d+)의 인증 확률이 ([0-9.]+)이라"
    if int(nb.rec.regex(REP, kp, 1, cast=int)) != ks:
        raise ValueError("REPORT's KAT shot count differs from the W7 H-direct plan")
    kw = nb.regex(g, "rlKatWeakKey", REP, kp, f_int, 2, int)
    if kw not in (have["katKeyA"], have["katKeyB"]):
        raise ValueError("REPORT's weak KAT key is not one of the delivered KAT keys")
    nb.regex(g, "rlKatWeakP", REP, kp, f_fix(3), 3, float)
    nb.regex(g, "rlKatGatePassPct", REP, r"관문으로는 약 (\d+) %만 통과", lambda v: f"{v:g}\\%", 1, float)

    # -- audit m12: table count printed in Fig. 5a; symlog thresholds of Figs. 4 and 7 --
    hdt = nb.num(g, "rlHdTables", HD, ("tables_total",), f_int, "H-direct fixed-N tables (W7)")
    nb.num(g, "rlHdFalseCert", HD, ("false_cert_total",), f_int)
    nb.derived(g, "rlFigFiveTables", have["ocTables"] + hdt, f_int, "ocTables + rlHdTables (count printed in Fig. 5a)")
    nb.regex(g, "rlFigFourLinthresh", FIG4, r"(?m)^LINTHRESH = ([0-9.eE+\-]+)", f_sci(0), 1, float)
    nb.regex(g, "rlFigSevenLinthresh", FIG7, r'set_xscale\("symlog", linthresh=([0-9.]+)', f_int, 1, float)

    # -- audit m1: the R1 settings span two noise-model variants --
    nb.num(g, "rlROneSettingsAdditive", R1R, ("goal6_noise_actual", "additive", "n_settings"), f_int)
    nb.num(g, "rlROneSettingsBudgeted", R1R, ("goal6_noise_actual", "budgeted", "n_settings"), f_int)
    nb.num(g, "rlEtaPackageMaxAdditive", R1R, ("goal6_noise_actual", "additive", "eta_range", 1), f_fix(4))
    eb = nb.num(g, "rlEtaPackageMaxBudgeted", R1R, ("goal6_noise_actual", "budgeted", "eta_range", 1), f_fix(4))
    if eb != have["etaPackageMax"]:
        raise ValueError("the text says the overall maximum comes from the budgeted variant")

    # -- follow-up F1 (re-evaluation of public claims): running; placeholder only --
    nb.add(g, "FOnePending", None, r"\textbf{[pending F1]}",
           "placeholder (follow-up F1 running; to be filled only from a final F1 result; no partial output used)")


_build_paper_before_results_hw_limits_v02 = build_paper


def build_paper(nb: Numbers):  # noqa: F811 -- chained wrapper (see block comment above)
    _build_paper_before_results_hw_limits_v02(nb)
    build_results_hw_limits_v02(nb)


# ===========================================================================
# v0.2 block -- owner: sections/background.tex (related work, Table tab:related) and
# references.bib.  Added 2026-12-07.  Macro names start with "bg".
# Numbers about other groups' work are read from the project's prior-art records, never
# typed: r7_literature/PRIOR_ART_CHECK.md (comparison-table rows, each checked against the
# primary source on the date in its header), r7_literature/LITERATURE.md (Sec. 1 entries) and
# r7_literature/prior_art/noise_baselines.json (our re-computation of null pass rates).
# Partial outputs of follow-up F1 (r8_followup/) are NOT read.  Chained onto build_paper()
# like the blocks above; must stay above the __main__ guard.
# ===========================================================================

_BG_SUBDIGITS = str.maketrans("₀₁₂₃₄₅₆₇₈₉", "0123456789")


def _bg_subint(s: str) -> int:
    """Subscript digits as written in PRIOR_ART_CHECK.md (e.g. the 13 of F_13) -> int."""
    return int(s.translate(_BG_SUBDIGITS))


def build_background_v02(nb: Numbers):
    g = "background-v0.2"
    PAC = "r7_literature/PRIOR_ART_CHECK.md"
    LIT = "r7_literature/LITERATURE.md"
    NB = "r7_literature/prior_art/noise_baselines.json"
    INT = r"([0-9]{1,3}(?:,[0-9]{3})*)"      # integer, optional thousands separators
    DEC = r"([0-9]+\.[0-9]+)"
    SUB = "([₀-₉]+)"               # subscript digits
    keep = lambda v: tex_escape(str(v))      # noqa: E731 -- digits exactly as written in the record
    have = {it["name"]: it["value"] for it in nb.items}

    def rx(name, src, pat, gi, fmt=f_int, cast=int):
        return nb.regex(g, name, src, pat, fmt, gi, cast)

    def val(src, pat, gi, cast=int):
        return nb.rec.regex(src, pat, gi, cast=cast)

    # -- access date of the self-published sources = date of the prior-art check --
    rx("bgAccessDate", PAC, r"작성일: (\d{4}-\d{2}-\d{2}) \(검색과 확인도 이날 했습니다\)", 1, keep, str)

    # -- TEYGU repository (PRIOR_ART_CHECK table row 1) --
    p = r"\(F" + SUB + r"\), 위수 (\d+), 키 1\.\.(\d+) 전부"
    rx("bgTeyguField", PAC, p, 1, f_int, _bg_subint)
    order = rx("bgTeyguOrder", PAC, p, 2)
    keys = rx("bgTeyguKeys", PAC, p, 3)
    if keys != order - 1:
        raise ValueError("TEYGU: 'all keys' should be the order minus one")
    p = r"(\d+)큐비트\(a (\d+), b (\d+), 점 (\d+)\)"
    rx("bgTeyguQubits", PAC, p, 1)
    ra = rx("bgTeyguRegBits", PAC, p, 2)
    if val(PAC, p, 3) != ra:
        raise ValueError("TEYGU control registers differ in size; the text says 'each'")
    p = r"(\d+)/(\d+) 복원"
    rx("bgTeyguRecovered", PAC, p, 1)
    if val(PAC, p, 2) != keys:
        raise ValueError("TEYGU recovery count is not out of all keys")
    p = r"1위–2위 여유 " + DEC + "–" + DEC
    rx("bgTeyguMarginLo", PAC, p, 1, keep, str)
    rx("bgTeyguMarginHi", PAC, p, 2, keep, str)
    nb.derived(g, "bgTeyguNullBound", float(keys) ** (-keys), f_sci(1),
               "bgTeyguKeys^(-bgTeyguKeys) = max over distributions p on the keys of prod_k p(k): "
               "all argmax decisions correct if the runs are independent and the output does not "
               "depend on the circuit (our calculation)")

    # -- Aoki / geoAlpine repository (row 2) --
    p = r"m = (\d+)\(n = (\d+)\) 회로, (\d+)큐비트, 2Q " + INT + "개"
    rx("bgAokiN", PAC, p, 2)
    rx("bgAokiQubits", PAC, p, 3)
    rx("bgAokiTwoQ", PAC, p, 4)
    rx("bgAokiPerms", PAC, r"k 열을 섞음, " + INT + "회", 1)
    rx("bgAokiPKingston", PAC, r"ibm_kingston p ≈ " + DEC, 1, keep, str)
    rx("bgAokiPEmu", PAC, r"H2-1 에뮬레이터 p ≈ " + DEC, 1, keep, str)

    # -- Lelli, Q-Day Prize submission (row 3) and noise_baselines.json --
    p = (r"반고전 실행: (\d+)비트\(n = (\d+)\), (\d+)비트\(n = (\d+)\), (\d+)비트\(n = (\d+)\), "
         r"각 (\d+)샷")
    rx("bgLelliOrderA", PAC, p, 2)
    rx("bgLelliOrderB", PAC, p, 4)
    rx("bgLelliOrderC", PAC, p, 6)
    bits = [val(PAC, p, i) for i in (1, 3, 5)]
    p2 = r"(\d+)·(\d+)·(\d+)비트 반고전 설정에서 성공 확률 ≈ " + DEC + ", " + DEC + ", " + DEC
    if [val(PAC, p2, i) for i in (1, 2, 3)] != bits:
        raise ValueError("Lelli null-pass sizes do not match the semiclassical runs")
    rx("bgLelliUnifA", PAC, p2, 4, keep, str)
    rx("bgLelliUnifB", PAC, p2, 5, keep, str)
    rx("bgLelliUnifC", PAC, p2, 6, keep, str)
    nbk = list(nb.node(NB).keys())
    rows = sorted((int(re.match(r"lelli_(\d+)bit_row$", k).group(1)), k) for k in nbk
                  if re.match(r"lelli_(\d+)bit_row$", k))
    if len(rows) != 2:
        raise ValueError(f"expected two Lelli rows in {NB}, found {rows}")
    (blo, klo), (bhi, khi) = rows
    nb.derived(g, "bgLelliRippleBitsLo", blo, f_int, f"parsed from key name {NB} :: {klo}")
    nb.derived(g, "bgLelliRippleBitsHi", bhi, f_int, f"parsed from key name {NB} :: {khi}")
    nb.num(g, "bgLelliRipplePassLo", NB, (klo, "P_true_d_among_random_candidates"), f_pct(0),
           "1-(1-1/n)^S: S uniform candidates include the true key (any-candidate-passes criterion)")
    nb.num(g, "bgLelliRipplePassHi", NB, (khi, "P_true_d_among_random_candidates"), f_pct(0),
           "1-(1-1/n)^S, as above")
    shots = nb.num(g, "bgLelliRippleShots", NB, (klo, "shots"), f_int)
    if nb.get(NB, (khi, "shots")) != shots:
        raise ValueError("Lelli ripple rows differ in shots; the text quotes one shot count")
    p = r"(\d+)·(\d+)비트 ripple 실행\(" + INT + r"샷\)"
    if (val(PAC, p, 1), val(PAC, p, 2), val(PAC, p, 3)) != (blo, bhi, shots):
        raise ValueError("PRIOR_ART_CHECK row 3 and noise_baselines.json disagree on the ripple runs")

    # -- yuvadm /dev/urandom null experiment (row 4) --
    p = r"(\d+)–(\d+)비트 첫 시도에 모두 복원\."
    rx("bgAdamBitsLo", PAC, p, 1)
    rx("bgAdamBitsHi", PAC, p, 2)

    # -- Tippeconnic: arXiv:2507.10592 (row 6), Qwork Exp. 76 (row 7), Exp. 66 (row 8) --
    tk = _first(nbk, lambda k: k.startswith("tippeconnic_top") and k.endswith("_pass_rate_uniform_noise"))
    nb.num(g, "bgTippFivePassUniform", NB, (tk,), f_pct(1),
           "P(true key among the top-K invertible outcomes | uniform outcomes) (our re-computation)")
    top = nb.derived(g, "bgTippTopK", int(re.match(r"tippeconnic_top(\d+)_", tk).group(1)), f_int,
                     f"parsed from key name {NB} :: {tk}")
    if val(PAC, r"상위 (\d+)개 안에", 1) != top:
        raise ValueError("PRIOR_ART_CHECK and noise_baselines.json disagree on the top-K criterion")
    p = r"위수 (\d+) 군\(곡선 식 없음\), k = (\d+), (\d+)큐비트, CZ " + INT
    rx("bgTippFiveOrder", PAC, p, 1)
    rx("bgTippFiveKey", PAC, p, 2)
    rx("bgTippFiveQubits", PAC, p, 3)
    rx("bgTippFiveCZ", PAC, p, 4)
    rx("bgTippFiveResimKey", PAC, r"무잡음 재시뮬레이션은 k = (\d+)를 냄", 1)
    p = r"위수 (\d+) 군\(Z[₀-₉]+ 지수 산술\), k = (\d+), (\d+)큐비트, CZ " + INT
    six = rx("bgTippSixOrder", PAC, p, 1)
    p = (r"균일 잡음 통과율 ≈ " + DEC + r"\. k = (\d+) 비율 " + DEC + r"%는 우연 수준\(1/(\d+) = "
         + DEC + r"%\)")
    rx("bgTippSixPassUniform", PAC, p, 1, f_pct(0), float)
    if val(PAC, p, 4) != six:
        raise ValueError("Exp. 76 chance level is not 1/order")
    p = r"ibm_torino, " + INT + r"샷 \| E\(F" + SUB + r"\), 위수 (\d+), k = (\d+), (\d+)큐비트, CZ " + INT
    rx("bgTippThreeOrder", PAC, p, 3)

    # -- Qrisp, Polimeni and Seidel (row 9) --
    p = (r"\| F" + SUB + r": y² = x³ \+ 5x \+ 4, G = \(3,2\), 위수 (\d+)\(합성수\)\. (\d+)큐비트, T "
         + INT + ", CX " + INT)
    rx("bgQrispField", PAC, p, 1, f_int, _bg_subint)
    rx("bgQrispOrder", PAC, p, 2)
    rx("bgQrispQubits", PAC, p, 3)
    rx("bgQrispT", PAC, p, 4)

    # -- Jaques and Haener (row 10) --
    p = r"(\d+)–(\d+)비트 소수체 곡선 (\d+)개, (\d+)–(\d+)큐비트, 곡선당 (\d+)회"
    rx("bgJHBitsLo", PAC, p, 1)
    rx("bgJHBitsHi", PAC, p, 2)
    rx("bgJHCurves", PAC, p, 3)

    # -- Aono et al. (row 11; abstract only) --
    p = r"정수 (\d+)비트 DLP\(타원곡선 아님\), 가장 단순한 회로 (\d+)큐비트"
    rx("bgAonoBits", PAC, p, 1)

    # -- earlier recycling / dynamic-circuit experiments (LITERATURE.md Sec. 1.5-1.7) --
    p = r"N = (\d+), x = (\d+)의 순서 찾기를 광자 (\d+)개로"
    rx("bgMLN", LIT, p, 1)
    rx("bgMLx", LIT, p, 2)
    p = r"이온트랩에서 (\d+)를 인수분해했다\((\d+)비트 해상도, 밑 a ∈ \{([0-9, ]+)\}\)"
    rx("bgMonzN", LIT, p, 1)
    bases = [b for b in val(LIT, p, 3, str).split(",") if b.strip()]
    nb.derived(g, "bgMonzBases", len(bases), f_int, f"number of bases listed in {LIT} :: regex /{p}/ group 3")
    p = r"정답 주기를 주는 출력의 확률은 ([0-9()%, ]+?)였고"
    pr = [int(x) for x in re.findall(r"(\d+)\(\d+\)", val(LIT, p, 1, str))]
    if len(pr) != len(bases):
        raise ValueError("Monz: one correct-period probability per base expected")
    nb.derived(g, "bgMonzPLo", min(pr), f_int, f"min of the percentages in {LIT} :: regex /{p}/ group 1")
    nb.derived(g, "bgMonzPHi", max(pr), f_int, f"max of the percentages in {LIT} :: regex /{p}/ group 1")
    p = r"트랜스몬 (\d+)개로 .*?최대 (\d+)비트, 무작위 위상 (\d+)개"
    rx("bgCorcolesQubits", LIT, p, 1)
    rx("bgCorcolesBits", LIT, p, 2)

    # -- IBM decoupling limitation for dynamic circuits, as recorded by R5 (time-sensitive) --
    R5S = "r5_context/sources.json"
    nb.num(g, "bgRFiveAccessed", R5S, ("accessed",), keep, "access date of the R5 web sources (IBM docs)")
    val(R5S, r"dynamic circuits incompatible with dynamical decoupling", 0, str)  # provenance only

    # -- this work, for the last table row --
    nb.derived(g, "bgOurQubits", have["numRegBits"] + 1, f_int,
               "numRegBits + 1 (point register plus one recycled control qubit)")


_build_paper_before_background_v02 = build_paper


def build_paper(nb: Numbers):  # noqa: F811 -- chained wrapper (see block comment above)
    _build_paper_before_background_v02(nb)
    build_background_v02(nb)



# ===========================================================================
# v0.2 block -- owner: consistency pass over all sections (no new macros).  Added 2026-12-07.
# Several section owners defined their own macro for the same quantity (prefixes ic/bg/pdc/rl
# beside the v0.1 names).  The text uses both members of each pair below in different
# sections, so the build stops if they ever print differently.  Each tuple lists macros that
# must have identical TeX output.
# ===========================================================================
SYNONYM_MACROS = [
    ("nDeval", "rlNDevalVevalTwo"),
    ("pdcAerMaxdEtaAny", "rlAerMaxdEtaAllEntries", "rlAerMaxdEtaOwnKlayered"),
    ("icPessPubMargin", "rlPessPubMargin", "rlVevalPessPubMargin"),
    ("icShotCostRFiveLo", "rlShotCostRFiveLo"), ("icShotCostRFiveHi", "rlShotCostRFiveHi"),
    ("icTippPassUniform", "bgTippFivePassUniform"), ("icTippTopK", "bgTippTopK"),
    ("icLelliPassLo", "bgLelliRipplePassLo"), ("icLelliPassHi", "bgLelliRipplePassHi"),
    ("icLelliBitsLo", "bgLelliRippleBitsLo"), ("icLelliBitsHi", "bgLelliRippleBitsHi"),
    ("icLelliShots", "bgLelliRippleShots"),
    ("icPriorArtDate", "bgAccessDate"), ("icOpenPlanAccessed", "bgRFiveAccessed"),
    ("icARegLdirectFullTFive", "pdcARegLdirectBestPlacements"),
    ("rlTvdMaxThreePaths", "tvdMaxNoiselessVevalTwo"),
    ("qpuWorstBase", "rlVevalQpuWorstBase"), ("qpuWorstPessPerPub", "rlVevalQpuWorstPessPerPub"),
]


def build_consistency_v02(nb: Numbers):
    tex = {it["name"]: it["tex"] for it in nb.items}
    for group in SYNONYM_MACROS:
        missing = [m for m in group if m not in tex]
        if missing:
            raise SystemExit(f"consistency block: macros not defined: {missing}")
        if len({tex[m] for m in group}) != 1:
            raise SystemExit("consistency block: synonym macros print differently: "
                             + ", ".join(f"{m}={tex[m]}" for m in group))


_build_paper_before_consistency_v02 = build_paper


def build_paper(nb: Numbers):  # noqa: F811 -- chained wrapper (see block comment above)
    _build_paper_before_consistency_v02(nb)
    build_consistency_v02(nb)


# ===========================================================================
# v0.3 block -- owner: core M4H binding (scripts/make_numbers.py).  Added 2026-12-07.
# Deciding numbers of the M4H criteria H1-H8 (campaign v4 rev 1), registered as M4H specs (see
# the core M4H block near the top): read from the single verifier
# verification/v_eval3/results.json, from the parallel judge results_parallel.json (numbers inside
# its 'deciding_numbers' strings, by regex) and from V-proof2 verification/v_proof2/results.json
# (H5 analytic bound; only if its verdict line is "F-analytic-v4: PROVED").  Everything here is
# filled only from the agreed final verdict; any failed check keeps EVERY M4H macro a placeholder
# (--m4h auto) or stops the build (--m4h require).  Names start with "MfourH" (parallel judge:
# "MfourHPar").  No file IDs are read: only counts, maxima and key-labelled summaries.  The
# single verifier and the parallel judge used different code and sample sizes, so some of their
# numbers differ (H3 campaigns, H5 null tables, H7 |Delta P|); each is reported under its own
# name.  Must stay above the __main__ guard.
# ===========================================================================
V_PROOF2 = "r6_m4_redesign/verification/v_proof2/results.json"
_m4h_str = lambda v: tex_escape(str(v))   # noqa: E731
_m4h_g = lambda v: f"{v:g}"               # noqa: E731


def _m4h_par(c, h, pat, gi=1, cast=float):
    """(value, source) of a number inside the parallel judge's deciding_numbers string of h."""
    s = c.nb.get(V_EVAL3_PAR, ("criteria", h, "deciding_numbers"))
    m = re.search(pat, s)
    if not m:
        raise ValueError(f"pattern not found in parallel judge {h}: {pat!r}")
    return (cast(m.group(gi).replace(",", "")),
            f"{V_EVAL3_PAR} :: criteria > {h} > deciding_numbers :: regex /{pat}/ group {gi}")


def _m4h_fracsum(c, *keys):
    """Sum of 'a/b' strings over the children of a node -> (a_sum, b_sum)."""
    a = b = 0
    for k in c.keys(*keys):
        x, y = _m4h_frac(c.v(*keys, k))
        a, b = a + x, b + y
    return a, b


# ---- verdict words, campaign identity --------------------------------------
@m4h_spec("MfourHVerdictWord", "final M4H verdict, lower case for running text", _m4h_str)
def _m4h_verdict_word(c):
    return c.cc["verdict"].lower(), "derived: lower case of MfourHVerdict"


for _h in M4H_CRITERIA:
    m4h_spec(mname("MfourH", _h, "Verdict"), f"{_h}: judgement word (single verifier = parallel judge)",
             _m4h_str)(lambda c, h=_h: c.crit(h))


@m4h_spec("MfourHCampaignShaShort", "first 8 hex digits of the sha256 of the judged campaign v4 file",
          _m4h_str)
def _m4h_sha(c):
    s, src = c.leaf("campaign_sha256")
    m4h_need(s == c.cc["campaign_sha256"], "campaign sha256 = cross-checked sha256")
    return s[:8], src + " (first 8 hex digits)"


@m4h_spec("MfourHCampaignRev", "revision number of the judged campaign v4 registration", f_int)
def _m4h_rev(c):
    r, src = c.leaf("campaign_revision", f=V_EVAL3_PAR)
    m = re.match(r"^rev (\d+)\b", r)
    m4h_need(m, "campaign_revision starts with 'rev <n>'")
    return int(m.group(1)), src + r" :: regex /^rev (\d+)/"


# ---- H1 delivery ----------------------------------------------------------
@m4h_spec("MfourHHOneFiles", "H1: delivered H-direct circuit files (10 targets, 2 KATs, KF)", f_int)
def _m4h_h1_files(c):
    n, src = c.leaf("H1_blocks", "files")
    m4h_need(n == c.v("referee_final", "H-direct", "files"), "H1 files = referee files")
    return n, src


@m4h_spec("MfourHHOneGQOps", "H1: G-Q comparisons + mixed G/Q operations in the compiler provenance "
          "trace, default (a-only) rule, summed over the trace modes", f_int)
def _m4h_h1_gq(c):
    modes = [m for m in c.keys("H1_trace", "modes") if m.endswith("/a-only")]
    m4h_need(len(modes) >= 2, "at least two a-only trace modes")
    tot = 0
    for m in modes:
        cnt = c.v("H1_trace", "modes", m, "counts")
        tot += sum(cnt[k] for k in ("gq_compare", "mixed_arith") if k in cnt)
    return tot, (f"derived: sum over {V_EVAL3} :: H1_trace > modes > */a-only > counts > "
                 f"gq_compare|mixed_arith ({len(modes)} modes)")


@m4h_spec("MfourHHOneCanaries", "H1: planted compiler canaries detected (groups x inputs)", f_int)
def _m4h_h1_can(c):
    a, b = _m4h_fracsum(c, "H1_trace", "canaries")
    m4h_need(a == b, "all canaries detected")
    return a, f"derived: sum of a in {V_EVAL3} :: H1_trace > canaries > * ('a/b')"


@m4h_spec("MfourHHOneCanariesTotal", "H1: planted compiler canaries (groups x inputs)", f_int)
def _m4h_h1_cant(c):
    return _m4h_fracsum(c, "H1_trace", "canaries")[1], \
        f"derived: sum of b in {V_EVAL3} :: H1_trace > canaries > * ('a/b')"


@m4h_spec("MfourHHOneBlocks", "H1: blocks exact on both unitary paths (own, qiskit Operator)", f_int)
def _m4h_h1_blocks(c):
    n, src = c.leaf("H1_blocks", "blocks_checked")
    m4h_need(c.v("H1_blocks", "path1_pass") == c.v("H1_blocks", "path2_pass") == n, "all blocks pass both paths")
    m4h_need(c.v("H1_blocks", "a_blocks") + c.v("H1_blocks", "b_blocks") == n, "a + b blocks = blocks")
    m4h_need(c.v("H1_blocks", "template_problems") == 0, "no template problems")
    return n, src


@m4h_spec("MfourHHOneBlocksA", "H1: a-stage blocks checked", f_int)
def _m4h_h1_ba(c):
    return c.leaf("H1_blocks", "a_blocks")


@m4h_spec("MfourHHOneBlocksB", "H1: b-stage blocks checked", f_int)
def _m4h_h1_bb(c):
    return c.leaf("H1_blocks", "b_blocks")


@m4h_spec("MfourHHOneBlockDevA", "H1: max deviation, a-stage blocks (reachable-input columns), both paths",
          f_sci(1))
def _m4h_h1_deva(c):
    return (max(c.v("H1_blocks", "path1_max_dev_a"), c.v("H1_blocks", "path2_max_dev_a")),
            f"derived: max({V_EVAL3} :: H1_blocks > path1_max_dev_a, path2_max_dev_a)")


@m4h_spec("MfourHHOneBlockDevB", "H1: max deviation, b-stage blocks (all 32 basis states), both paths",
          f_sci(1))
def _m4h_h1_devb(c):
    return (max(c.v("H1_blocks", "path1_max_dev_b"), c.v("H1_blocks", "path2_max_dev_b")),
            f"derived: max({V_EVAL3} :: H1_blocks > path1_max_dev_b, path2_max_dev_b)")


@m4h_spec("MfourHHOneQcec", "H1: b-stage blocks shown equivalent by mqt.qcec", f_int)
def _m4h_h1_qcec(c):
    n = sum(c.v("H1_blocks", "qcec", k) for k in c.keys("H1_blocks", "qcec"))
    m4h_need(n == c.v("H1_blocks", "b_blocks"), "qcec equivalences = b blocks")
    return n, f"derived: sum over {V_EVAL3} :: H1_blocks > qcec > *"


@m4h_spec("MfourHHOneMutations", "H1: mutated blocks rejected", f_int)
def _m4h_h1_mut(c):
    a, b = _m4h_fracsum(c, "H1_blocks", "mutations")
    m4h_need(a == b, "all mutations rejected")
    return a, f"derived: sum of a in {V_EVAL3} :: H1_blocks > mutations > * ('a/b rejected')"


@m4h_spec("MfourHHOneMutationsTotal", "H1: mutated blocks tested", f_int)
def _m4h_h1_mutt(c):
    return _m4h_fracsum(c, "H1_blocks", "mutations")[1], \
        f"derived: sum of b in {V_EVAL3} :: H1_blocks > mutations > * ('a/b rejected')"


@m4h_spec("MfourHHOneTvdMax", "H1: max noiseless TVD to the ideal law, 13 files, three paths incl. QASM3 re-parse",
          f_sci(1))
def _m4h_h1_tvd(c):
    ks = c.keys("H1_blocks", "noiseless_max_tvd")
    v = max(c.v("H1_blocks", "noiseless_max_tvd", k) for k in ks)
    m4h_need(v <= c.have["critCtvd"], "noiseless TVD <= critCtvd")
    return v, f"derived: max over {V_EVAL3} :: H1_blocks > noiseless_max_tvd > *"


@m4h_spec("MfourHHOneRefereeMatch", "H1: files whose own-analysis key and role match the sealed record "
          "(count only)", f_int)
def _m4h_h1_ref(c):
    n, src = c.leaf("referee_final", "H-direct", "key_matches")
    m4h_need(n == c.v("referee_final", "H-direct", "role_matches") == c.v("referee_final", "H-direct", "files"),
             "key matches = role matches = files")
    m4h_need(c.v("referee_final", "H-direct", "sealed_ids_equal_delivered_ids") is True, "sealed IDs = delivered IDs")
    return n, src


@m4h_spec("MfourHHOneKFMutualInfo", "H1: mutual information of the noiseless KF law (nats/shot)", _m4h_g)
def _m4h_h1_kfmi(c):
    return c.leaf("H1_blocks", "kf", "mutual_information_noiseless")


# ---- H2 registration ------------------------------------------------------
@m4h_spec("MfourHHTwoPins", "H2: pinned sha256 values that match", f_int)
def _m4h_h2_pins(c):
    ok, src = c.leaf("H2", "pins", "ok")
    m4h_need(ok == c.v("H2", "pins", "n") and len(c.v("H2", "pins", "failed")) == 0, "all pins match")
    return ok, src


@m4h_spec("MfourHHTwoPinsTotal", "H2: pinned sha256 values checked", f_int)
def _m4h_h2_pinst(c):
    return c.leaf("H2", "pins", "n")


def _m4h_h2_bools(c):
    vals = [c.v("H2", "checks", k) for k in c.keys("H2", "checks")]
    vals = [v for v in vals if isinstance(v, bool)]
    return sum(vals), len(vals)


@m4h_spec("MfourHHTwoChecks", "H2: additional registration checks passed (boolean checks)", f_int)
def _m4h_h2_chk(c):
    a, b = _m4h_h2_bools(c)
    m4h_need(a == b, "all boolean registration checks pass")
    return a, f"derived: count of true booleans in {V_EVAL3} :: H2 > checks > *"


@m4h_spec("MfourHHTwoChecksTotal", "H2: additional registration checks (boolean checks)", f_int)
def _m4h_h2_chkt(c):
    return _m4h_h2_bools(c)[1], f"derived: count of booleans in {V_EVAL3} :: H2 > checks > *"


@m4h_spec("MfourHHTwoTamperRefused", "H2: tampered pinned files (prereg, rule, analyst module, analyst "
          "view) refused at load time", f_int)
def _m4h_h2_tamp(c):
    ks = c.keys("H2", "tamper")
    pinned = [k for k in ks if not k.startswith(("baseline", "campaign"))]
    base = [k for k in ks if k.startswith("baseline")]
    m4h_need(pinned and all(c.v("H2", "tamper", k, "ran") is True for k in base), "baselines run")
    refused = sum(c.v("H2", "tamper", k, "ran") is False for k in pinned)
    m4h_need(refused == len(pinned), "every pinned-file tamper refused")
    return refused, (f"derived: count of ran = false over {V_EVAL3} :: H2 > tamper > * (keys not starting "
                     f"with 'baseline' or 'campaign'; {len(pinned)} cases)")


@m4h_spec("MfourHHTwoRegFiles", "H2: registration and analyst files in the leak search", f_int)
def _m4h_h2_regf(c):
    return len(c.v("H2", "registration_leaks", "files")), f"derived: len({V_EVAL3} :: H2 > registration_leaks > files)"


@m4h_spec("MfourHHTwoRegLeaks", "H2: leak hits in registration and analyst files", f_int)
def _m4h_h2_regl(c):
    return c.leaf("H2", "registration_leaks", "hits")


@m4h_spec("MfourHHTwoPublicFiles", "H2: public-side files in the leak search", f_int)
def _m4h_h2_pubf(c):
    return c.leaf("H2", "public_leak_search", "files_scanned")


@m4h_spec("MfourHHTwoPublicLeaks", "H2: leak hits in public-side files", f_int)
def _m4h_h2_publ(c):
    return c.leaf("H2", "public_leak_search", "n_leak_hits")


# ---- H3 end-to-end performance --------------------------------------------
_M4H_H3_MAIN = {"K-median": "hThreeKmedian", "K-layered": "hThreeKlayered", "K-median-x1.5": "hThreeXOnePtFive"}


def _m4h_h3_split(c):
    sc = c.keys("H3", "scenarios")
    main = [s for s in sc if c.v("H3", "scenarios", s, "threshold") is not None]
    m4h_need(sorted(main) == sorted(_M4H_H3_MAIN), "main scenarios = the three registered ones")
    for s in main:
        m4h_need(abs(c.v("H3", "scenarios", s, "threshold") - c.have[_M4H_H3_MAIN[s]]) < 1e-12,
                 f"H3 threshold {s} = {_M4H_H3_MAIN[s]}")
        m4h_need(c.v("H3", "scenarios", s, "meets") is True, f"H3 {s} meets")
    return main, [s for s in sc if s not in main]


@m4h_spec("MfourHHThreeTrials", "H3: simulated campaigns per main scenario", f_int)
def _m4h_h3_tr(c):
    main, _ = _m4h_h3_split(c)
    t = {c.v("H3", "scenarios", s, "trials") for s in main}
    m4h_need(len(t) == 1, "equal trials in the main scenarios")
    return t.pop(), f"{V_EVAL3} :: H3 > scenarios > {{{', '.join(main)}}} > trials (equal)"


@m4h_spec("MfourHHThreeWilsonLow", "H3: smallest Wilson 95% lower limit of P(success), main scenarios",
          f_fix(4))
def _m4h_h3_wl(c):
    main, _ = _m4h_h3_split(c)
    return (min(c.v("H3", "scenarios", s, "wilson95", 0) for s in main),
            f"derived: min over {V_EVAL3} :: H3 > scenarios > (main) > wilson95 > [0]")


@m4h_spec("MfourHHThreeTrialsAll", "H3: simulated campaigns, all nine scenarios", f_int)
def _m4h_h3_tall(c):
    sc = c.keys("H3", "scenarios")
    return sum(c.v("H3", "scenarios", s, "trials") for s in sc), \
        f"derived: sum over {V_EVAL3} :: H3 > scenarios > * > trials"


@m4h_spec("MfourHHThreeTrialsReport", "H3: simulated campaigns per report-only scenario", f_int)
def _m4h_h3_trep(c):
    _, rep = _m4h_h3_split(c)
    t = {c.v("H3", "scenarios", s, "trials") for s in rep}
    m4h_need(len(t) == 1, "equal trials in the report-only scenarios")
    return t.pop(), f"{V_EVAL3} :: H3 > scenarios > (report-only) > trials (equal)"


for _s in ("K-good", "K-slow", "K-mcm3", "K-mcm5", "K-median-x2", "K-median-x2.5"):
    m4h_spec(mname("MfourHHThreeP", _s), f"H3 (report only): P(success), {_s}", f_fix(4))(
        lambda c, s=_s: c.leaf("H3", "scenarios", s, "P_success"))


# ---- H4 hard budget -------------------------------------------------------
@m4h_spec("MfourHHFourCapA", "H4: max_execution_time cap of job A (s)", f_int)
def _m4h_h4_ca(c):
    a, src = c.leaf("H4", "caps", "A")
    b = c.v("H4", "caps", "B")
    m4h_need(c.v("H4", "cap_sums", "A") == a and c.v("H4", "cap_sums", "A->B") == a + b, "cap sums = caps")
    m4h_need(c.v("H4", "all_cap_sums_le_limit") is True and c.v("H4", "cap_ge_expected_cost_every_job_variant") is True,
             "cap sums within limit; caps cover every expected cost")
    return a, src


@m4h_spec("MfourHHFourCapB", "H4: max_execution_time cap of job B (s)", f_int)
def _m4h_h4_cb(c):
    return c.leaf("H4", "caps", "B")


@m4h_spec("MfourHHFourPaths", "H4: allowed job paths", f_int)
def _m4h_h4_paths(c):
    return len(c.v("H4", "paths")), f"derived: len({V_EVAL3} :: H4 > paths)"


@m4h_spec("MfourHHFourWorstCost", "H4: largest expected QPU cost over paths and the four R5 cost variants (s)",
          f_fix(1))
def _m4h_h4_wc(c):
    ks = c.keys("H4", "path_expected_costs")
    v = max(c.v("H4", "path_expected_costs", k) for k in ks)
    m4h_need(v <= c.v("H4", "limit_s"), "worst expected cost <= limit")
    return v, f"derived: max over {V_EVAL3} :: H4 > path_expected_costs > *"


@m4h_spec("MfourHHFourBreakEven", "H4: smallest per-shot cost (ms) at which a job reaches its cap, over "
          "jobs and cost variants", f_fix(3))
def _m4h_h4_be(c):
    v, src = c.leaf("H4", "min_break_even_job_ms")
    ks = [k for k in c.keys("H4", "break_even_ms_per_shot") if "/job " in k]
    m4h_need(abs(v - min(c.v("H4", "break_even_ms_per_shot", k) for k in ks)) < 1e-12, "min over job entries")
    return v, src


# ---- H5 false-certification control ---------------------------------------
@m4h_spec("MfourHHFiveBound", "H5: analytic per-key bound on false certification, whole v4 procedure, "
          "under assumption C_tau (V-proof2)", f_sci(1))
def _m4h_h5_bound(c):
    line = c.nb.get(V_PROOF2, ("verdict", "line"))
    m4h_need(re.fullmatch(r"\s*F-analytic-v4:\s*PROVED\s*", line or ""), "V-proof2 verdict line is PROVED")
    v, src = c.leaf("verdict", "per_key_bound_v4", f=V_PROOF2)
    m4h_need(v <= c.have["critFbound"], "per-key bound <= critFbound")
    pv, _ = _m4h_par(c, "H5", r"= ([0-9.]+e-\d+) <= 1e-6")
    m4h_need(abs(pv - v) <= 1e-12, "parallel judge quotes the same per-key bound")
    return v, src + f" (verdict > line = 'F-analytic-v4: PROVED'; = {V_EVAL3_PAR} :: criteria > H5)"


@m4h_spec("MfourHHFiveBoundCampaign", "H5: union bound over the 10 targets of one campaign (V-proof2)",
          f_sci(1))
def _m4h_h5_bc(c):
    return c.leaf("verdict", "campaign_bound_10_targets", f=V_PROOF2)


@m4h_spec("MfourHHFiveNullFalseCert", "H5: false certifications in the four null Monte Carlo runs", f_int)
def _m4h_h5_nfc(c):
    v, src = c.leaf("H5_nulls", "total_false_cert")
    m4h_need(v == sum(c.v("H5_nulls", "nulls", k, "false_cert") for k in c.keys("H5_nulls", "nulls")),
             "total = sum over nulls")
    return v, src


@m4h_spec("MfourHHFiveNullTablesMin", "H5: tables of the smallest of the four null runs", f_int)
def _m4h_h5_ntm(c):
    ks = c.keys("H5_nulls", "nulls")
    m4h_need(len(ks) == 4, "four nulls")
    v = min(c.v("H5_nulls", "nulls", k, "tables") for k in ks)
    m4h_need(v >= c.have["hFiveTrials"], "each null >= hFiveTrials tables")
    return v, f"derived: min over {V_EVAL3} :: H5_nulls > nulls > * > tables"


@m4h_spec("MfourHHFiveNullN", "H5: shots per table in the null runs (campaign N)", f_int)
def _m4h_h5_nn(c):
    return c.leaf("H5_nulls", "N")


@m4h_spec("MfourHHFiveNullWilson", "H5: largest Wilson 95% upper limit of the false-certification rate, "
          "per null", f_sci(1))
def _m4h_h5_nw(c):
    ks = c.keys("H5_nulls", "nulls")
    return (max(c.v("H5_nulls", "nulls", k, "false_cert_rate_wilson95_upper") for k in ks),
            f"derived: max over {V_EVAL3} :: H5_nulls > nulls > * > false_cert_rate_wilson95_upper")


for _s in ("K-median", "K-layered", "K-median-x1.5"):
    m4h_spec(mname("MfourHHFiveMargin", _s), f"H5: smallest expected per-shot margin E[f_d - f_j] over "
             f"targets and wrong keys, {_s} (class (ii) within the model)", f_fix(4))(
        lambda c, s=_s: c.leaf("H5_margins", "settings", s, "min_target_margin"))


@m4h_spec("MfourHHFiveMarginMin", "H5: smallest expected per-shot margin over all nine settings", f_fix(4))
def _m4h_h5_mm(c):
    m4h_need(c.v("H5_margins", "all_target_margins_positive") is True, "all target margins positive")
    ks = c.keys("H5_margins", "settings")
    v = min(c.v("H5_margins", "settings", k, "min_target_margin") for k in ks)
    m4h_need(v > 0, "smallest margin positive")
    return v, f"derived: min over {V_EVAL3} :: H5_margins > settings > * > min_target_margin"


@m4h_spec("MfourHHFiveKFMutualInfo", "H5: largest mutual information of the noisy KF law over the nine "
          "settings (nats/shot)", f_sci(1))
def _m4h_h5_kfmi(c):
    ks = c.keys("H5_margins", "settings")
    return (max(c.v("H5_margins", "settings", k, "kf_mutual_information") for k in ks),
            f"derived: max over {V_EVAL3} :: H5_margins > settings > * > kf_mutual_information")


# ---- H6 analyst isolation -------------------------------------------------
@m4h_spec("MfourHHSixForbidden", "H6: forbidden modules loaded or import attempts in the analyst run", f_int)
def _m4h_h6_forb(c):
    m4h_need(c.v("H6", "run_ok") is True, "analyst run ok")
    return (len(c.v("H6", "forbidden_modules_loaded")) + len(c.v("H6", "forbidden_import_attempts")),
            f"derived: len({V_EVAL3} :: H6 > forbidden_modules_loaded) + len(H6 > forbidden_import_attempts)")


@m4h_spec("MfourHHSixOutside", "H6: paths opened outside the allow-list, stdlib and numpy (other, "
          "research/, sealed)", f_int)
def _m4h_h6_out(c):
    return (sum(len(c.v("H6", k)) for k in ("other_paths_opened", "research_paths_opened", "sealed_paths_opened")),
            f"derived: sum of len({V_EVAL3} :: H6 > other|research|sealed_paths_opened)")


@m4h_spec("MfourHHSixDecisions", "H6: analyst decisions compared with the verifier's own rule", f_int)
def _m4h_h6_dec(c):
    n, src = c.leaf("H6", "decisions_compared")
    m4h_need(c.v("H6", "decision_or_logEI_differences") == 0, "no decision differences")
    return n, src


@m4h_spec("MfourHHSixDecisionDiffs", "H6: decision or log E_I differences, analyst vs own rule", f_int)
def _m4h_h6_dd(c):
    return c.leaf("H6", "decision_or_logEI_differences")


# ---- H7 independent re-simulation (own Aer circuits vs own exact laws) ----
@m4h_spec("MfourHHSevenRuns", "H7: Aer runs (circuits x settings)", f_int)
def _m4h_h7_runs(c):
    n, src = c.leaf("H7", "runs")
    m4h_need(n == len(c.v("H7_runs")), "runs = len(H7_runs)")
    return n, src


@m4h_spec("MfourHHSevenSettings", "H7: noise settings re-simulated", f_int)
def _m4h_h7_set(c):
    return len(c.v("H7", "kf")), f"derived: len({V_EVAL3} :: H7 > kf) (one KF entry per setting)"


@m4h_spec("MfourHHSevenCircuits", "H7: circuits re-simulated per setting", f_int)
def _m4h_h7_circ(c):
    r, s = c.v("H7", "runs"), len(c.v("H7", "kf"))
    m4h_need(r % s == 0, "runs divisible by settings")
    return r // s, f"derived: {V_EVAL3} :: H7 > runs / len(H7 > kf)"


@m4h_spec("MfourHHSevenShots", "H7: shots per Aer run", f_sci(0))
def _m4h_h7_shots(c):
    return c.leaf("H7", "shots_per_run")


@m4h_spec("MfourHHSevenSteepPoints", "H7: steep-region points (exact P in the steep range) compared", f_int)
def _m4h_h7_sp(c):
    return c.leaf("H7", "n_steep_points")


@m4h_spec("MfourHHSevenTables", "H7: simulated tables per point, first run", f_int)
def _m4h_h7_tab(c):
    return c.leaf("H7", "tables_per_point")


@m4h_spec("MfourHHSevenDPCampaignN", "H7: |Delta P_cert| at the campaign N (all runs)", _m4h_g)
def _m4h_h7_dpn(c):
    return c.leaf("H7", "max_abs_dP_N8192")


@m4h_spec("MfourHHSevenRecheckPoints", "H7: largest first-run points recomputed with more tables", f_int)
def _m4h_h7_rp(c):
    return len(c.v("H7_recheck", "points")), f"derived: len({V_EVAL3} :: H7_recheck > points)"


@m4h_spec("MfourHHSevenRecheckTables", "H7: tables per point in the recomputation", f_int)
def _m4h_h7_rt(c):
    pts = c.v("H7_recheck", "points")
    t = {pts[i]["M"] for i in range(len(pts))}
    m4h_need(len(t) == 1, "equal tables per recomputed point")
    return t.pop(), f"{V_EVAL3} :: H7_recheck > points > [] > M (equal)"


@m4h_spec("MfourHHSevenRecheckDP", "H7: max |Delta P_cert| after recomputing the largest first-run points",
          f_fix(3))
def _m4h_h7_rdp(c):
    v, src = c.leaf("H7_recheck", "max_abs_dP_recheck")
    pts = c.v("H7_recheck", "points")
    m4h_need(abs(v - max(abs(pts[i]["dP"]) for i in range(len(pts)))) < 1e-12, "max over points")
    m4h_need(abs(max(pts[i]["dP_first_run_M2000"] for i in range(len(pts)))
                 - c.v("H7", "max_abs_dP_steep")) < 1e-12, "recheck includes the largest first-run point")
    m4h_need(v <= c.have["hSevenP"], "recheck |dP| <= hSevenP")
    return v, src


@m4h_spec("MfourHHSevenPseudoDP", "H7: max |Delta P_cert| of resampled exact laws ('pseudo-Aer', same "
          "shots) at the recomputed points: finite-shot scale", f_fix(3))
def _m4h_h7_pdp(c):
    return c.leaf("H7_recheck", "max_abs_pseudo_dP")


@m4h_spec("MfourHHSevenTvdOutside", "H7: Aer runs whose TVD to the exact law exceeds the multinomial 99% "
          "quantile", f_int)
def _m4h_h7_tvo(c):
    return c.leaf("H7", "runs_tvd_above_multinomial_q99")


@m4h_spec("MfourHHSevenTvdRatio", "H7: largest TVD / multinomial 99% quantile over the Aer runs", f_fix(3))
def _m4h_h7_tvr(c):
    return c.leaf("H7", "max_tvd_ratio_to_q99")


@m4h_spec("MfourHHSevenFalseCert", "H7: false certifications in the simulated curves", f_int)
def _m4h_h7_fc(c):
    return c.leaf("H7", "false_cert_in_curves")


@m4h_spec("MfourHKFAlarms", "KF alarms (certification or independence rejection): H3 campaigns stopped by "
          "the KF gate plus H7 KF tables (Aer and exact laws)", f_int)
def _m4h_kf_alarm_n(c):
    return _m4h_kf_alarms(c)


# ---- H8 tools and pipeline errors -----------------------------------------
@m4h_spec("MfourHHEightRefereeCases", "H8: referee decisions compared (gate, job B, campaign cases)", f_int)
def _m4h_h8_rc(c):
    ks = ("gate", "job_b", "campaign")
    m4h_need(sum(c.v("H8_tools", "referee", f"{k}_mismatches") for k in ks) == 0, "no referee mismatches")
    return (sum(c.v("H8_tools", "referee", f"{k}_cases") for k in ks),
            f"derived: sum of {V_EVAL3} :: H8_tools > referee > gate|job_b|campaign_cases")


@m4h_spec("MfourHHEightRefereeMismatch", "H8: referee disagreements with the verifier", f_int)
def _m4h_h8_rm(c):
    return (sum(c.v("H8_tools", "referee", f"{k}_mismatches") for k in ("gate", "job_b", "campaign")),
            f"derived: sum of {V_EVAL3} :: H8_tools > referee > *_mismatches")


@m4h_spec("MfourHHEightExportRows", "H8: Aer SamplerV2 rows joined row-wise with u = v", f_int)
def _m4h_h8_ex(c):
    s, src = c.leaf("H8_tools", "export", "aer_samplerv2_rows_joined_u_equals_v")
    a, b = _m4h_frac(s)
    m4h_need(a == b and c.v("H8_tools", "export", "row_order_and_join_exact") is True, "all rows joined")
    return a, src + " ('a/b', a = b)"


def _m4h_h8_ref(c):
    ks = [k for k in c.keys("H8_tools", "export") if k.startswith("refuse_")]
    return sum(str(c.v("H8_tools", "export", k)).startswith("refused") for k in ks), len(ks)


@m4h_spec("MfourHHEightRefusals", "H8: malformed exports refused", f_int)
def _m4h_h8_rf(c):
    a, b = _m4h_h8_ref(c)
    m4h_need(a == b and b > 0, "every malformed export refused")
    return a, f"derived: count of 'refused...' over {V_EVAL3} :: H8_tools > export > refuse_*"


@m4h_spec("MfourHHEightRefusalsTotal", "H8: malformed exports tested", f_int)
def _m4h_h8_rft(c):
    return _m4h_h8_ref(c)[1], f"derived: count of {V_EVAL3} :: H8_tools > export > refuse_*"


def _m4h_h8_scen(c):
    ks = c.keys("H8_pipeline", "summary", "false_cert_valid_registered_defences")
    m4h_need(all(k in c.v("H8_pipeline", "campaigns") for k in ks), "summary scenarios have campaigns")
    return ks


@m4h_spec("MfourHHEightScenarios", "H8: pipeline-error scenarios under the registered defences (incl. baseline)",
          f_int)
def _m4h_h8_sc(c):
    return len(_m4h_h8_scen(c)), \
        f"derived: len({V_EVAL3} :: H8_pipeline > summary > false_cert_valid_registered_defences)"


@m4h_spec("MfourHHEightCampaigns", "H8: simulated campaigns in those scenarios", f_int)
def _m4h_h8_ca(c):
    ks = _m4h_h8_scen(c)
    return (sum(c.v("H8_pipeline", "campaigns", k, "trials") for k in ks),
            f"derived: sum over {V_EVAL3} :: H8_pipeline > campaigns > (summary scenarios) > trials")


@m4h_spec("MfourHHEightFalseCert", "H8: reported false certifications under the registered defences", f_int)
def _m4h_h8_fc(c):
    v, src = c.leaf("H8_pipeline", "summary", "total_false_cert_valid_with_registered_defences")
    ks = _m4h_h8_scen(c)
    m4h_need(v == sum(c.v("H8_pipeline", "summary", "false_cert_valid_registered_defences", k) for k in ks),
             "total = sum over scenarios")
    return v, src


def _m4h_h8_noaudit(c):
    ks = [k for k in c.keys("H8_pipeline", "campaigns") if k.startswith("STAGE_")]
    m4h_need(len(ks) == 1, "exactly one stage-error campaign without the audit")
    return ks[0]


@m4h_spec("MfourHHEightNoAuditFalseCert", "H8 (negative control): false certifications from single-target "
          "stage-constant errors when the delivery audit is skipped", f_int)
def _m4h_h8_naf(c):
    v, src = c.leaf("H8_pipeline", "summary", "stage_without_audit_false_cert_valid")
    m4h_need(v == c.v("H8_pipeline", "campaigns", _m4h_h8_noaudit(c), "false_cert_valid"), "summary = campaign")
    return v, src


@m4h_spec("MfourHHEightNoAuditTrials", "H8 (negative control): simulated campaigns without the delivery audit",
          f_int)
def _m4h_h8_nat(c):
    return c.leaf("H8_pipeline", "campaigns", _m4h_h8_noaudit(c), "trials")


@m4h_spec("MfourHHEightDangerous", "H8: dangerous single-target stage-error circuits (K-median), each "
          "raising the registered delivery-audit alarm", f_int)
def _m4h_h8_dg(c):
    return c.leaf("H8_pipeline", "stage_dangerous_Kmedian", "n")


@m4h_spec("MfourHHEightCanaryPerms", "H8: non-identity bit permutations checked against the canaries", f_int)
def _m4h_h8_cp(c):
    return c.leaf("H8_pipeline", "canary_exact", "nonidentity_permutations")


@m4h_spec("MfourHHEightCanaryInvisibleTwo", "H8: permutations invisible to two canaries (CALA, CALB)", f_int)
def _m4h_h8_c2(c):
    return c.leaf("H8_pipeline", "canary_exact", "invisible_with_CALA_CALB")


@m4h_spec("MfourHHEightCanaryInvisibleFour", "H8: permutations invisible to four canaries (CALA-CALD)", f_int)
def _m4h_h8_c4(c):
    return c.leaf("H8_pipeline", "canary_exact", "invisible_with_CALA_to_CALD")


def _m4h_isa(c):
    lv = sorted(c.keys("H8_isa", "levels"), key=int)
    files = {c.v("H8_isa", "levels", k, "files") for k in lv}
    m4h_need(len(files) == 1, "equal files per transpile level")
    return lv, files.pop()


@m4h_spec("MfourHHEightIsaFiles", "H8: circuits transpiled per optimisation level", f_int)
def _m4h_h8_if(c):
    lv, n = _m4h_isa(c)
    return n, f"{V_EVAL3} :: H8_isa > levels > * > files (equal over {len(lv)} levels)"


@m4h_spec("MfourHHEightIsaMaxSafeLevel", "H8: highest transpile optimisation level up to which every "
          "circuit keeps its CZ count", f_int)
def _m4h_h8_ims(c):
    lv, n = _m4h_isa(c)
    safe = -1
    for k in lv:
        if c.v("H8_isa", "levels", k, "cz_unchanged") != n:
            break
        safe = int(k)
    m4h_need(safe >= 0, "level 0 keeps every CZ count")
    return safe, f"derived: from {V_EVAL3} :: H8_isa > levels > * > cz_unchanged vs files"


@m4h_spec("MfourHHEightIsaCzChanged", "H8: circuits whose CZ count changes at the highest transpile level",
          f_int)
def _m4h_h8_icc(c):
    lv, n = _m4h_isa(c)
    return n - c.v("H8_isa", "levels", lv[-1], "cz_unchanged"), \
        f"derived: files - {V_EVAL3} :: H8_isa > levels > {lv[-1]} > cz_unchanged"


@m4h_spec("MfourHHEightIsaTopLevel", "H8: highest transpile optimisation level tested", f_int)
def _m4h_h8_itl(c):
    lv, _ = _m4h_isa(c)
    return int(lv[-1]), f"derived: max key of {V_EVAL3} :: H8_isa > levels"


# ---- parallel judge (seven criterion verifiers + judge; own code and sample sizes) ----
@m4h_spec("MfourHParVerdict", "parallel judge: final verdict", _m4h_str)
def _m4h_par_v(c):
    c.nb.get(V_EVAL3_PAR, ("verdict",))
    return c.cc["parallel"], f"{V_EVAL3_PAR} :: verdict (anchored; status final)"


@m4h_spec("MfourHParHThreeCampaigns", "parallel judge H3: simulated campaigns in the false-certification count",
          f_int)
def _m4h_par_h3c(c):
    return _m4h_par(c, "H3", r"false certifications (\d[\d,]*) / ([\d,]+) campaigns", 2, int)


@m4h_spec("MfourHParHThreeFalseCert", "parallel judge H3: false certifications", f_int)
def _m4h_par_h3f(c):
    return _m4h_par(c, "H3", r"false certifications (\d[\d,]*) / ([\d,]+) campaigns", 1, int)


@m4h_spec("MfourHParHFourCapSumMax", "parallel judge H4: largest cap sum over paths (s)", f_int)
def _m4h_par_h4(c):
    a, src = _m4h_par(c, "H4", r"cap sums (\d+) s, (\d+) s", 1, int)
    b, _ = _m4h_par(c, "H4", r"cap sums (\d+) s, (\d+) s", 2, int)
    m4h_need(max(a, b) == c.v("H4", "x3_hard_cap_table", "worst_sum_caps_s"), "same cap sums as V-eval3")
    return max(a, b), src.replace("group 1", "groups 1, 2 (max)")


@m4h_spec("MfourHParHFiveTables", "parallel judge H5: null tables at the campaign N", f_int)
def _m4h_par_h5t(c):
    return _m4h_par(c, "H5", r"N_T = [\d,]+: ([\d,]+) tables, (\d[\d,]*) false certifications", 1, int)


@m4h_spec("MfourHParHFiveFalseCert", "parallel judge H5: false certifications in the null tables", f_int)
def _m4h_par_h5f(c):
    return _m4h_par(c, "H5", r"N_T = [\d,]+: ([\d,]+) tables, (\d[\d,]*) false certifications", 2, int)


@m4h_spec("MfourHParHSevenEta", "parallel judge H7: max |eta_hat - eta*| (K-median only)", _m4h_g)
def _m4h_par_h7e(c):
    v, src = _m4h_par(c, "H7", r"max \|eta_hat - eta\*\| ([0-9.]+)")
    m4h_need(v <= c.have["hSevenEta"], "<= hSevenEta")
    return v, src


@m4h_spec("MfourHParHSevenDPPaired", "parallel judge H7: max steep-region |Delta P_cert|, paired comparison "
          "(K-median only)", f_fix(3))
def _m4h_par_h7p(c):
    v, src = _m4h_par(c, "H7", r"max \|dP\| ([0-9.]+) paired / ([0-9.]+) direct", 1)
    m4h_need(v <= c.have["hSevenP"], "<= hSevenP")
    return v, src


@m4h_spec("MfourHParHSevenDPDirect", "parallel judge H7: max steep-region |Delta P_cert|, direct comparison "
          "(K-median only)", f_fix(3))
def _m4h_par_h7d(c):
    v, src = _m4h_par(c, "H7", r"max \|dP\| ([0-9.]+) paired / ([0-9.]+) direct", 2)
    m4h_need(v <= c.have["hSevenP"], "<= hSevenP")
    return v, src


@m4h_spec("MfourHParHSevenFiles", "parallel judge H7: circuit files re-simulated", f_int)
def _m4h_par_h7f(c):
    return _m4h_par(c, "H7", r"(\d+) files x ([0-9.e]+) shots", 1, int)


@m4h_spec("MfourHParHSevenShots", "parallel judge H7: shots per file", f_sci(0))
def _m4h_par_h7s(c):
    return _m4h_par(c, "H7", r"(\d+) files x ([0-9.e]+) shots", 2, float)


@m4h_spec("MfourHParHEightCampaigns", "parallel judge H8: simulated pipeline-error campaigns under the rev 1 "
          "procedure", f_int)
def _m4h_par_h8c(c):
    return _m4h_par(c, "H8", r"(\d[\d,]*) false certifications / ([\d,]+) campaigns", 2, int)


@m4h_spec("MfourHParHEightFalseCert", "parallel judge H8: false certifications in those campaigns", f_int)
def _m4h_par_h8f(c):
    return _m4h_par(c, "H8", r"(\d[\d,]*) false certifications / ([\d,]+) campaigns", 1, int)


# ===========================================================================
# v0.3 block -- owner: sections/abstract.tex, sections/introduction.tex,
# sections/conclusion.tex.  Added 2026-12-07.  Prefix "ic" (as in the v0.2 block), group
# "intro-v0.3".  Sources:
# (1) follow-up F1, re-evaluation of public small-key claims: r8_followup/reeval_*/results.json
#     and, where producer and verifier differ, the verifier's value from
#     r8_followup/verification_f1/results.json (REPORT_F1.md uses the same rule).  Only facts
#     about the public claims are read; nothing about our own keys or file IDs.
# (2) generalised rule S (r8_followup/frontier_stats/results.json): largest prime group order of
#     the alpha allocation; its per-key bound is asserted equal to \boundPerKey for every r.
# (3) key-free dependence (r6_m4_redesign/kf_gap/check/results.json): the positive-control row
#     with key-free copy noise on target circuits only, under v4 + KF-G (the gates of v4.1;
#     decision H-D6 in MILESTONE_H.md adopted KF-G and did not adopt the frame check).
# (4) a placeholder for campaign v4.1 (being built in w13_campaign_v4_1 and re-verified in
#     verification/v_eval4); no v4.1 output is read.
# M4H numbers in these sections come from the gated MfourH* macros of the core M4H binding.
# Chained onto build_paper(); must stay above the __main__ guard.
# ===========================================================================

def build_intro_v03(nb: Numbers):
    g = "intro-v0.3"
    have = {it["name"]: it["value"] for it in nb.items}
    RT = "r8_followup/reeval_tippeconnic/results.json"
    RL = "r8_followup/reeval_lelli/results.json"
    RY = "r8_followup/reeval_teygu/results.json"
    RG = "r8_followup/reeval_geoalpine/results.json"
    VF1 = "r8_followup/verification_f1/results.json"
    REP = "r8_followup/REPORT_F1.md"
    FS = "r8_followup/frontier_stats/results.json"
    KFC = "r6_m4_redesign/kf_gap/check/results.json"
    MSH = "r6_m4_redesign/MILESTONE_H.md"

    def need(cond, msg):
        if not cond:
            raise ValueError(f"{g}: check failed: {msg}")

    # -- verification status of the re-evaluation (V-F1 verdict words) --
    for tr in ("RE-T", "RE-L", "FR-S"):
        need(nb.get(VF1, ("verdicts", tr)) == "CONFIRMED", f"V-F1 verdict {tr} is CONFIRMED")

    # -- Tippeconnic: two claims (5-bit preprint, 6-bit web page) --
    tkeys = sorted(nb.node(RT)["verdict"].keys())
    need(len(tkeys) == 2 and all(re.fullmatch(r"\d+bit", k) for k in tkeys), "two '<n>bit' claims")
    bits = sorted(int(k[:-3]) for k in tkeys)
    zero_probs = []
    for b in bits:
        k = f"{b}bit"
        need(nb.get(RT, ("problem_reconstruction", k, "ORDER")) == 2 ** b, f"{k}: group order 2^bits")
        need(isinstance(nb.get(RT, ("problem_reconstruction", k, "discrete_log_encoded_by_oracle")), int),
             f"{k}: the oracle constant encodes a discrete logarithm")
        need(nb.get(RT, ("verdict", k, "key_information_detected")) is False, f"{k}: no key information")
        need(all(x is None for x in nb.get(RT, ("verdict", k, "any_key_certified"))), f"{k}: no key certified")
        pk = [x for x in nb.node(RT)["verdict"][k].keys() if x.startswith("ideal_prob")]
        need(len(pk) == 1, f"{k}: one ideal-probability field")
        zero_probs.append(nb.get(RT, ("verdict", k, pk[0])))
        need(nb.get(VF1, ("RE-T", "ideal_law", k, "P_decode_to_claimed")) < 1e-20,
             f"{k}: V-F1 noiseless probability of decoding to the claimed key is zero")
        pp = nb.get(VF1, ("RE-T", "tests", k, "perm_p"))
        need(abs(pp - nb.get(RT, (k, "independence", "p_perm"))) < 0.01, f"{k}: producer and verifier p agree")
    need(max(zero_probs) == 0.0, "noiseless probability of the claimed key under the authors' decoding is 0")
    nb.derived(g, "icTippBitsLo", bits[0], f_int,
               f"parsed from key names {RT} :: verdict > {{{', '.join(tkeys)}}} (2^bits = problem_reconstruction > * > ORDER)")
    nb.derived(g, "icTippBitsHi", bits[1], f_int, f"as icTippBitsLo, larger claim")
    nb.derived(g, "icTippClaimedIdealProb", int(max(zero_probs)), f_int,
               f"max over {RT} :: verdict > * > ideal_prob_* (noiseless probability of the claimed key under the "
               f"authors' decoding; V-F1 {VF1} :: RE-T > ideal_law > * > P_decode_to_claimed < 1e-20)")
    eta_key = "eta_up95_compiled"
    for b, nm in ((bits[0], "Lo"), (bits[1], "Hi")):
        k = f"{b}bit"
        nb.num(g, f"icTippIndepP{nm}", VF1, ("RE-T", "tests", k, "perm_p"), f_fix(3),
               f"V-F1 permutation independence p-value of the recorded data, Tippeconnic {b}-bit")
        nb.num(g, f"icTippEtaUp{nm}", VF1, ("RE-T", "tests", k, eta_key), f_fix(4),
               f"V-F1 upper confidence limit of the signal fraction, Tippeconnic {b}-bit")
        # the authors' list criterion evaluated for every candidate key on the recorded data
        ck = [x for x in nb.node(RT)["verdict"][k].keys()
              if re.fullmatch(r"authors_criterion_passes_for_n_of_(\d+)_keys_on_observed_data", x)]
        need(len(ck) == 1, f"{k}: one authors-criterion field")
        nk = int(re.search(r"_of_(\d+)_keys", ck[0]).group(1))
        need(nk == 2 ** b, f"{k}: candidate keys = group order")
        npass = nb.num(g, f"icTippCritPass{nm}", RT, ("verdict", k, ck[0]), f_int,
                       f"candidate keys meeting the authors' list criterion on the recorded {b}-bit data")
        need(0 < npass <= nk, f"{k}: pass count in range")
        nb.derived(g, f"icTippCritKeys{nm}", nk, f_int, f"parsed from key name {RT} :: verdict > {k} > {ck[0]}")
    # the r7 null pass rate (icTippPassUniform) beside the F1 values for other tie orders and seeds
    k5 = f"{bits[0]}bit"
    vals = [nb.get(RT, (k5, "top100_null_uniform_ab_ties", "pass_rate_claimed")),
            nb.get(VF1, ("RE-T", "tests", k5, "null_uniform_pass_claimed"))]
    for i in range(len(nb.node(RT)["top100_uniform_tie_sensitivity"][k5])):
        vals.append(nb.get(RT, ("top100_uniform_tie_sensitivity", k5, i, "pass_rate_claimed")))
    need(abs(have["icTippPassUniform"] - max(vals)) < 0.005, "r7 and F1 null pass rates agree within MC error")
    src5 = (f"{RT} :: {k5} > top100_null_uniform_ab_ties > pass_rate_claimed, top100_uniform_tie_sensitivity > "
            f"{k5} > [] > pass_rate_claimed; {VF1} :: RE-T > tests > {k5} > null_uniform_pass_claimed")
    nb.derived(g, "icTippPassUniformFOneLo", min(vals), f_pct(1), f"min over {src5}")
    nb.derived(g, "icTippPassUniformFOneHi", max(vals), f_pct(1), f"max over {src5}")
    nb.derived(g, "icTippEtaUpLevel", int(re.search(r"up(\d+)_", eta_key).group(1)) / 100, f_pct(0),
               f"confidence level parsed from key name {VF1} :: RE-T > tests > * > {eta_key}")

    # -- Lelli: index-encoded constants (circuit constant = index of Q = d), no shot data --
    need(nb.get(RL, ("data_availability", "per_shot_data_published")) is False, "Lelli: no per-shot data")
    ch = nb.node(RL)["challenges"]
    need(len(ch) > 0 and all(ch[c]["index_of_Q_in_enum_G"] == ch[c]["d_published"] for c in ch.keys()),
         "Lelli: the index of Q in the enumeration of <G> equals d for every challenge")
    nb.rec.regex(REP, r"(색인 부호화 전략\(dense, permutation, semiclassical, ripple\): 예\.)", 1, cast=str)

    # -- TEYGU: Q-only oracle, no raw counts, no key certifiable --
    need(nb.get(RY, ("code_findings", "circuit_uses_d_or_index")) is False, "TEYGU: circuit uses Q only")
    need(nb.get(RY, ("data_availability", "raw_counts_published")) is False, "TEYGU: no raw counts")
    nkeys = len(nb.get(RY, ("problem", "keys")))
    nb.derived(g, "icTeyguKeys", nkeys, f_int, f"len({RY} :: problem > keys)")
    nb.derived(g, "icTeyguCertified", len(nb.get(RY, ("d_certified_keys_under_our_standard",))), f_int,
               f"len({RY} :: d_certified_keys_under_our_standard)")
    jk = f"joint_randomisation_p_{nkeys}of{nkeys}"
    pj = nb.num(g, "icTeyguJointP", RY, ("b_per_key", jk), f_sci(1),
                "smallest distribution-free p-value for all keys jointly from the public information")
    need(abs(pj - 1 / math.factorial(nkeys)) < 1e-12, "TEYGU joint p = 1/keys!")
    tgt = nb.num(g, "icReevalTarget", RY, ("b_per_key", "per_claim_target"), f_sci(0),
                 "F1 standard: pre-fixed test with false-certification probability at most this per claim")
    sup = nb.rec.regex(REP, r"주장당 거짓 인증 확률 ≤ 10⁻([⁰¹²³⁴⁵⁶⁷⁸⁹]+)", 1, cast=str)
    need(abs(10.0 ** -int(sup.translate(ev._SUP)) - tgt) < 1e-15, "REPORT_F1 states the same standard")
    need(pj > tgt, "TEYGU joint p exceeds the standard")

    # -- geoAlpine (Aoki): constants 2^i d in every run; reported tests reproduced; no full-width cert --
    s = nb.node(RG)["summary"]
    need(s["circuit_constants_contain_d_all_runs"] is True, "geoAlpine: constants contain d in all runs")
    need(s["upstream_numbers_reproduced_at_reported_precision"] is True, "geoAlpine: reported tests reproduced")
    need(len(s["certified_A_fullwidth"]) == 0, "geoAlpine: no certification in the pre-fixed analysis A")
    runs = nb.node(RG)["runs"]
    for k in s["certified_B_index_posthoc"].keys():
        rr = [k] if k in runs else list(nb.get(RG, ("rule_s_B_index_pooled", k, "runs")))
        need(all(str(runs[r]["platform"]).startswith("emulator") for r in rr),
             f"geoAlpine: post-hoc certification {k} only on emulator data")
    need(nb.get(RG, ("rule_s_B_index_pooled", "IBM-kingston-m3", "decision_product_EI", "certified")) is False,
         "geoAlpine: no certification on the pooled IBM hardware runs")

    # -- counts: claims, sources, claims whose circuit constants come from the discrete log --
    n_claims = len(bits) + 3
    sec = nb.rec.text(REP).split("### 2.1", 1)[1].split("### 2.2", 1)[0]
    rows = re.findall(r"^\| \*\*([^*]+)\*\*", sec, flags=re.M)
    need(len(rows) == n_claims, f"REPORT_F1 section 2.1 has {n_claims} claim rows (found {rows})")
    need(len({r.split()[0] for r in rows}) == 4, "four sources in REPORT_F1 section 2.1")
    nb.derived(g, "icReevalClaims", n_claims, f_int,
               f"{len(bits)} Tippeconnic claims ({RT} :: verdict) + Lelli + TEYGU + geoAlpine; "
               f"= claim rows of {REP} section 2.1")
    nb.derived(g, "icReevalSources", 4, f_int,
               f"result files {RT}, {RL}, {RY}, {RG}; = distinct sources in {REP} section 2.1")
    const_d = len(bits) + 1 + 1 + (1 if nb.get(RY, ("code_findings", "circuit_uses_d_or_index")) else 0)
    nb.derived(g, "icReevalConstD", const_d, f_int,
               f"Tippeconnic claims with an integer discrete_log_encoded_by_oracle ({RT}) + Lelli index-encoded "
               f"strategies ({RL} :: challenges > * index_of_Q_in_enum_G = d_published; {REP} regex) + geoAlpine "
               f"({RG} :: summary > circuit_constants_contain_d_all_runs) + TEYGU ({RY} :: code_findings > "
               f"circuit_uses_d_or_index = false)")

    # -- generalised rule S (frontier track): same per-key bound for every prime r of the allocation --
    rs = []
    for i in range(len(nb.node(FS)["alpha_allocation"])):
        r = nb.get(FS, ("alpha_allocation", i, "r"))
        bnd = nb.get(FS, ("alpha_allocation", i, "A_per_key_bound"))
        need(abs(bnd - have["boundPerKey"]) <= 1e-12, f"r = {r}: per-key bound equals boundPerKey")
        rs.append(int(r))
    need(min(rs) == int(have["numGroupOrder"]), "allocation starts at our group order")
    nb.derived(g, "icFrRMax", max(rs), f_int,
               f"max over {FS} :: alpha_allocation > [] > r (A_per_key_bound = boundPerKey for every r)")

    # -- key-free copy noise on target circuits only: v4 + KF-G (v4.1 gates) vs. frame check --
    c1 = nb.node(KFC)["c1_protocol"]
    tk = [k for k in c1.keys() if k.endswith("|targets_only")]
    need(len(tk) == 1, "one targets-only row in the kf_gap check")
    tk = tk[0]
    parts = tk.split("|")
    need(parts[0] == "K-median", "targets-only row uses K-median")
    T = nb.num(g, "icKfTargetOnlyCampaigns", KFC, ("c1_protocol", tk, "T"), f_int,
               "simulated campaigns, key-free copy noise on target circuits only (constructed law)")
    fc = nb.num(g, "icKfTargetOnlyFalseCert", KFC, ("c1_protocol", tk, "configs", "v4+KFG", "fc"), f_int,
                "campaigns ending in a false certification under v4 + KF-G")
    need(nb.get(KFC, ("c1_protocol", tk, "configs", "v4", "fc")) == fc, "v4 alone gives the same count")
    need(fc == T, "every campaign ends in a false certification (text says 'every')")
    need(nb.get(KFC, ("c1_protocol", tk, "configs", "recommended", "fc")) == 0, "frame check blocks it")
    need(nb.get(KFC, ("c1_protocol", tk, "defence_fire", "FRAME_ALARM")) > 0, "frame alarm fires")
    for dname in ("KAT_A", "KF_A", "KFG_A", "CAN_A"):
        need(nb.get(KFC, ("c1_protocol", tk, "defence_fire", dname)) == 0, f"{dname} never fires")
    nb.derived(g, "icKfTargetOnlyEps", float(parts[2]), lambda v: f"{v:g}",
               f"parsed from key name {KFC} :: c1_protocol > {tk} (copy strength epsilon)")
    nb.rec.regex(MSH, r"\*\*채택:\*\* \(1\) (KF-G)", 1, cast=str)
    nb.rec.regex(MSH, r"\*\*채택하지 않음:\*\* (프레임 일관성)", 1, cast=str)

    # -- campaign v4.1: v0.4 replaced the placeholder icVFourOnePending by the gated vfo macros
    #    (v0.4 block at the end of this file) --


_build_paper_before_intro_v03 = build_paper


def build_paper(nb: Numbers):  # noqa: F811 -- chained wrapper (see block comment above)
    _build_paper_before_intro_v03(nb)
    build_intro_v03(nb)


# ===========================================================================
# v0.3 block -- owner: sections/limitations.tex, sections/certification.tex.  Added 2026-12-07.
# Macro names start with "lc".  Three topics, each read from evidence files with consistency
# asserts (any failed assert stops the build):
#  (1) key-free u-v dependence of the frozen campaign v4 rev 1 (r6_m4_redesign/kf_gap/: stress,
#      mitigation, physics and the independent check; simulation only).  The campaign sha256 of
#      the study must equal the one judged by V-eval3; selected values are compared with the
#      recommendation's cited list (kf_gap/recommend/results.json) and with decision H-D6 in
#      MILESTONE_H.md.
#  (2) decision H-D6 (scope of campaign v4.1) from MILESTONE_H.md.  v4.1 results
#      (w13_campaign_v4_1, verification/v_eval4) are NOT read: \lcVFourOnePending is a placeholder.
#  (3) rule S generalised to prime r <= 31 (r8_followup/frontier_stats/: THEOREM_F.md,
#      results.json, out/f1_alpha.json).
# Only aggregates and key-labelled summaries are read: no file IDs, no per-key lists.
# Chained onto build_paper(); must stay above the __main__ guard.
# ===========================================================================

def build_limcert_v03(nb: Numbers):
    g = "limcert-v0.3"
    have = {it["name"]: it["value"] for it in nb.items}
    tex = {it["name"]: it["tex"] for it in nb.items}
    R = "r6_m4_redesign/"
    KF = R + "kf_gap/"
    ST, MI, PH, CK, RC = (KF + p + "/results.json" for p in ("stress", "mitigation", "physics", "check",
                                                              "recommend"))
    STMD = KF + "stress/RESULTS.md"
    PHPY = KF + "physics/p2_laws.py"
    MSH = R + "MILESTONE_H.md"
    FS = "r8_followup/frontier_stats/results.json"
    F1A = "r8_followup/frontier_stats/out/f1_alpha.json"
    fg = lambda v: f"{v:g}"  # noqa: E731

    def need(cond, msg):
        if not cond:
            raise ValueError(f"limcert-v0.3: {msg}")

    def close(a, b, rel=1e-9):
        return abs(a - b) <= rel * max(abs(a), abs(b), 1e-300)

    # values cited by the kf_gap recommendation (its own cross-check found 0 mismatches)
    need(nb.get(RC, ("n_mismatch",)) == 0, "kf_gap/recommend reports mismatches")
    cited = {}
    for c in nb.node(RC)["cited"]:
        v = c["value"]
        cited[c["id"]] = v.raw() if isinstance(v, ev.Node) else v

    # ---- (1) key-free dependence, campaign v4 --------------------------------------------
    sha = nb.get(ST, ("inputs_sha256", "campaign_v4.json"))
    need(sha == nb.get(CK, ("campaign_v4_sha256",)) == nb.get(V_EVAL3, ("campaign_sha256",)),
         "kf_gap studied a different registration from the one V-eval3 judged")
    nb.derived(g, "lcKfCampaignSha", sha[:8], str,
               f"{ST} :: inputs_sha256 > campaign_v4.json [:8] (= {CK} :: campaign_v4_sha256 = "
               f"{V_EVAL3} :: campaign_sha256)")
    nb.num(g, "lcKfNT", ST, ("N_T",), f_int, "target shots per circuit in the studied campaign")
    need(nb.get(ST, ("N_T",)) == have["vFourTargetShots"], "N_T of the study differs from vFourTargetShots")

    # independent check: re-implementation of rule S v3
    nb.num(g, "lcKfCheckTables", CK, ("c0_selftest", "rule_s_equivalence", "tables"), f_int)
    nb.num(g, "lcKfCheckMismatch", CK, ("c0_selftest", "rule_s_equivalence", "decision_mismatches"), f_int)

    # (1a) physical mechanisms (physics part)
    combo = nb.node(PH)["p2_mechanism_laws"]["combo"]
    cm = {combo[i]["name"]: combo[i]["min_margin"] for i in range(len(combo))}
    for nm, key in (("lcKfComboPlausible", "combo_plausible|K-median"),
                    ("lcKfComboPess", "combo_pessimistic|K-median")):
        nb.derived(g, nm, cm[key], f_fix(4),
                   f"{PH} :: p2_mechanism_laws > combo > [name = {key}] > min_margin")
    need(all(v > 0 for k, v in cm.items() if k.startswith(("combo_plausible|", "combo_pessimistic|"))),
         "a plausible or pessimistic combined set leaves class (ii)")
    drift = nb.node(PH)["p2b_reference"]["drift"]
    need(all(drift[i]["min_margin"] > 0 for i in range(len(drift))), "a drift law leaves class (ii)")
    thr = nb.node(PH)["class_ii_thresholds"]
    fams = [k for k in thr.keys() if k != "copy"]
    neg = {k for k in fams if thr[k]["first_negative"] is not None}
    need(neg == {"leak_cz_def", "leak_cz_worst"}, "the text names control leakage per CZ as the only "
         f"mechanism that leaves class (ii); found {sorted(neg)}")
    nb.derived(g, "lcKfPhysFamilies", len(fams), f_int,
               f"count of {PH} :: class_ii_thresholds > * (without 'copy')")
    pl = {}
    for k, nm in (("leak_cz_worst", "lcKfLeakWorst"), ("leak_cz_def", "lcKfLeakDef")):
        s = thr[k]["first_negative"]
        law = [x for x in nb.node(PH)["p2_mechanism_laws"]["leak"] if x["name"] == s]
        need(len(law) == 1 and law[0]["setting"] == "K-median" and law[0]["min_margin"] < 0,
             f"{s} is not a K-median law with a negative margin")
        pl[k] = float(re.fullmatch(r".*\|pL=([0-9.eE+-]+)", s).group(1))
        nb.derived(g, nm, pl[k], f_sci(1), f"{PH} :: class_ii_thresholds > {k} > first_negative ('...|pL=x')")
    mag = [x for x in nb.node(PH)["magnitudes"] if x["component"].startswith("control leakage per CZ")]
    need(len(mag) == 1, "no unique magnitude entry for control leakage per CZ")
    hi = float(re.search(r"plausible\s+([0-9.eE+-]+)\s*-\s*([0-9.eE+-]+)", mag[0]["range"]).group(2))
    need(hi < min(pl.values()), "plausible leakage range reaches the class-(ii) threshold")
    nb.derived(g, "lcKfLeakPlausHi", hi, f_sci(0),
               f"{PH} :: magnitudes > [control leakage per CZ] > range ('plausible a - b', b)")
    nb.derived(g, "lcKfLeakRatioLo", pl["leak_cz_worst"] / hi, fg, "lcKfLeakWorst / lcKfLeakPlausHi")
    nb.derived(g, "lcKfLeakRatioHi", pl["leak_cz_def"] / hi, fg, "lcKfLeakDef / lcKfLeakPlausHi")
    gm = nb.node(PH)["p3_gate_mc"]
    laws = [e for grp in gm.keys() if grp != "copy" for e in gm[grp]]
    need(max(e["KF_alarm"] for e in laws) == 0, "the frozen KF gate alarmed on a physical-mechanism law")
    nb.derived(g, "lcKfPhysLaws", len(laws), f_int,
               f"count of {PH} :: p3_gate_mc > * (without 'copy') > [] (all KF_alarm = 0)")
    need(len(laws) == cited["physics.frozen_KF_alarm_laws"], "law count differs from kf_gap/recommend")

    # (1b) common-mode grid (stress part): record copy on every circuit
    grid = nb.node(ST)["grid"]
    need(set(grid.keys()) == {"K-median", "K-layered"}, "the text names K-median and K-layered as the grid settings")
    tot = fc = ncell = 0
    for s in grid.keys():
        for var in grid[s].keys():
            for e in grid[s][var].keys():
                tot += grid[s][var][e]["T"]
                fc += grid[s][var][e]["fc_reported"]
                ncell += 1
    nb.derived(g, "lcKfGridCampaigns", tot, f_int, f"sum {ST} :: grid > * > * > * > T")
    nb.derived(g, "lcKfGridFalseCert", fc, f_int, f"sum {ST} :: grid > * > * > * > fc_reported")
    need(tot == cited["stress.grid_campaigns"] and fc == cited["stress.grid_false_cert"],
         "grid totals differ from kf_gap/recommend")
    eps_grid = [float(x) for x in nb.node(ST)["eps_grid"]]
    nb.derived(g, "lcKfGridEpsMax", max(eps_grid), fg, f"max {ST} :: eps_grid")
    mc = nb.node(ST)["markov_combined"]
    need(len(mc["grid_cells"]) == ncell, "grid cell counts differ")
    nb.derived(g, "lcKfGridCells", ncell, f_int, f"count of {ST} :: grid > * > * > * (= markov_combined > grid_cells)")
    nb.num(g, "lcKfGridUpper", ST, ("markov_combined", "grid_max_upper", "upper"), f_sci(1),
           "largest analytic/factorised per-campaign bound over the grid cells")
    nb.num(g, "lcKfPhysMapsUpper", ST, ("markov_combined", "max_upper_physical_maps", "upper_combined"),
           f_sci(1), "largest combined 95% bound, physically motivated record maps")
    nb.num(g, "lcKfFactCells", ST, ("markov_combined", "n_cells"), f_int, "cells of the full danger-window search")
    pe = r"위험 창 전체 탐색\(4개 설정, ε ≤ ([0-9.]+), 사상 (\d+)종, 위험 창 (\d+)개, 칸 (\d+)개\)"
    nb.regex(g, "lcKfFactEpsMax", STMD, pe, fg, 1, float)
    need(int(nb.rec.regex(STMD, pe, 4, cast=int)) == nb.get(ST, ("markov_combined", "n_cells")),
         "stress RESULTS.md cell count differs from results.json")
    bp = nb.node(ST)["factorised"]["by_point_estimate"]
    need(max(bp[i]["eps"] for i in range(len(bp))) <= nb.rec.regex(STMD, pe, 1, cast=float),
         "a factorised cell lies above the stated epsilon range")
    cell_key = [k for k in grid["K-median"]["copy_id"].keys() if float(k) == max(eps_grid)]
    need(len(cell_key) == 1, "no unique K-median copy_id cell at the largest grid epsilon")
    ck = cell_key[0]
    cell = grid["K-median"]["copy_id"][ck]
    p = f"{ST} :: grid > K-median > copy_id > {ck}"
    nb.derived(g, "lcKfCopyEps", float(ck), fg, f"key of {p}")
    nb.derived(g, "lcKfCopyTrials", cell["T"], f_int, f"{p} > T")
    nb.derived(g, "lcKfCopyKfAlarms", cell["defence_fires"]["KF_A"], f_int, f"{p} > defence_fires > KF_A")
    need(cell["defence_fires"]["KAT_A"] == cell["T"], "the KAT gate did not stop every campaign of the copy cell")
    nb.derived(g, "lcKfCopyNoKat", cell["fc_if_kat_gate_and_replicas_removed"], f_int,
               f"{p} > fc_if_kat_gate_and_replicas_removed")
    need(cell["fc_reported"] == 0, "the copy cell reported a false certification")
    nb.derived(g, "lcKfZeroCellUpper", cell["wilson95"][1], f_sci(1), f"{p} > wilson95 > 1")
    need(cell["defence_fires"]["KF_A"] == cited["stress.copy_id_0.2_KF_alarm"][0]
         and cell["fc_if_kat_gate_and_replicas_removed"] == cited["stress.copy_id_0.2_fc_without_KAT"],
         "copy cell differs from kf_gap/recommend")

    # (1c) worst constructed case (independent check, c1); the largest v4 rate over all-PUB rows
    c1 = nb.node(CK)["c1_protocol"]
    allpub = [k for k in c1.keys() if "targets_only" not in k and k.split("|")[1] != "none"]
    worst = max(allpub, key=lambda k: c1[k]["configs"]["v4"]["fc"] / c1[k]["T"])
    need(worst.startswith("K-good|copy_mul10|"), f"the worst all-PUB row is {worst}, not the K-good map")
    w = c1[worst]
    p = f"{CK} :: c1_protocol > {worst}"
    T = w["T"]
    weps = float(worst.split("|")[2])
    nb.derived(g, "lcKfWorstEps", weps, fg, f"key of {p}")
    nb.derived(g, "lcKfWorstTrials", T, f_int, f"{p} > T")
    wf = nb.derived(g, "lcKfWorstFc", w["configs"]["v4"]["fc"], f_int, f"{p} > configs > v4 > fc")
    nb.derived(g, "lcKfWorstRate", wf / T, f_pct(2), "lcKfWorstFc / lcKfWorstTrials")
    nb.derived(g, "lcKfWorstLo", w["configs"]["v4"]["fc_wilson95"][0], f_pct(2), f"{p} > configs > v4 > fc_wilson95 > 0")
    nb.derived(g, "lcKfWorstHi", w["configs"]["v4"]["fc_wilson95"][1], f_pct(2), f"{p} > configs > v4 > fc_wilson95 > 1")
    df = w["defence_fire"]
    for nm, k, fmt in (("lcKfWorstKatFire", "KAT_A", f_pct(0)), ("lcKfWorstKfFire", "KF_A", f_pct(1)),
                       ("lcKfWorstCanA", "CAN_A", f_pct(0)), ("lcKfWorstCanB", "CAN_B", f_pct(0))):
        nb.derived(g, nm, df[k] / T, fmt, f"{p} > defence_fire > {k} / T")
    nb.derived(g, "lcKfWorstNoKat", w["configs"]["v4_noKAT"]["fc_rate"], f_pct(1), f"{p} > configs > v4_noKAT > fc_rate")
    wl = [k for k in w["configs"]["v4"].keys() if re.fullmatch(r"fc_wilson\d+", k)]
    need(len(wl) == 1, "one Wilson interval field")
    lev = int(wl[0][len("fc_wilson"):]) / 100
    need(f"{100 * lev:.0f}" == nb.rec.regex(STMD, r"(\d+) % 결합 상한", 1, cast=str),
         "the combined upper bounds of the stress part use another level")
    nb.derived(g, "lcConfLevel", lev, f_pct(0), f"level in the key name {p} > configs > v4 > {wl[0]} "
               f"(= level of the combined bounds, {STMD})")
    kmed = [k for k in allpub if k.startswith("K-median|")]
    mw_ = max(kmed, key=lambda k: c1[k]["configs"]["v4"]["fc"] / c1[k]["T"])
    pm = f"{CK} :: c1_protocol > {mw_}"
    nb.derived(g, "lcKfMedWorstEps", float(mw_.split("|")[2]), fg, f"key of {pm} (largest v4 rate at K-median)")
    nb.derived(g, "lcKfMedWorstFc", c1[mw_]["configs"]["v4"]["fc"], f_int, f"{pm} > configs > v4 > fc")
    nb.derived(g, "lcKfMedWorstTrials", c1[mw_]["T"], f_int, f"{pm} > T")
    need(c1[mw_]["configs"]["v4"]["fc"] / c1[mw_]["T"] < wf / T, "the K-median worst exceeds the overall worst")
    hist = w["wrong_cert_key_hist"]
    wrong = {int(k) for k in hist.keys() if hist[k] > 0}
    need(wrong and wrong <= {have["katKeyA"], have["katKeyB"]}, "wrongly certified keys are not KAT keys")
    need([wf, T] == cited["check.Kgood_mul10_v4"], "worst case differs from kf_gap/recommend")
    xr = nb.node(ST)["extra_runs"]
    sw = [x for x in xr if x["tag"] == "worst" and x["setting"] == "K-good" and x["variant"] == "copy_mul10"
          and x["eps"] == weps]
    need(len(sw) == 1, "no unique stress run of the worst case")
    nb.derived(g, "lcKfWorstStressRate", sw[0]["fc_reported"] / sw[0]["T"], f_pct(2),
               f"{ST} :: extra_runs > [tag worst, K-good, copy_mul10, eps = lcKfWorstEps] > fc_reported / T")
    # v0.4: MILESTONE_H.md H-D6 was reworded after the Fable 5.2 Max evaluation ("최악 구성 사상(ε ≈ 0.47)에서는
    # 캠페인의 0.66–0.78 %에서 ..."); both wordings are accepted, the three numbers are still checked.
    mw = r"최악 구성 사상(?:, |\()ε ≈ ([0-9.]+)\)?에서(?:는 캠페인의)? ([0-9.]+)–([0-9.]+) %"
    need(f"{100 * wf / T:.2f}" == nb.rec.regex(MSH, mw, 2, cast=str)
         and f"{100 * sw[0]['fc_reported'] / sw[0]['T']:.2f}" == nb.rec.regex(MSH, mw, 3, cast=str)
         and abs(weps - nb.rec.regex(MSH, mw, 1, cast=float)) < 0.005,
         "MILESTONE_H.md H-D6 quotes a different worst case")

    # (1d) target-only noise (stress control run) and constructed counterexamples (check, c3)
    tg = [x for x in xr if x["tag"] == "ctl" and x["variant"] == "copy_id_targets_only" and x["eps"] == float(ck)]
    need(len(tg) == 1, "no unique target-only control run at lcKfCopyEps")
    need(all(tg[0]["defence_fires"][k] == 0 for k in tg[0]["defence_fires"].keys()),
         "a gate fired on target-only noise")
    nb.derived(g, "lcKfTgtFc", tg[0]["fc_reported"], f_int,
               f"{ST} :: extra_runs > [tag ctl, copy_id_targets_only, eps = lcKfCopyEps] > fc_reported")
    nb.derived(g, "lcKfTgtTrials", tg[0]["T"], f_int, f"{ST} :: extra_runs > [same] > T")
    c3 = nb.node(CK)["c3_counter"]
    cx = {}
    for nm, key, cid in (("CTwo", "vneg_circuits_noKAT|K-median|0.62", "check.C2_0.62_v4"),
                         ("CThree", "slot_copy_mirror_tgt|K-median|0.18", None)):
        e = c3[key]
        p = f"{CK} :: c3_counter > {key}"
        nb.derived(g, f"lcKf{nm}Eps", float(key.split("|")[2]), fg, f"key of {p}")
        f4 = nb.derived(g, f"lcKf{nm}Fc", e["configs"]["v4"]["fc"], f_int, f"{p} > configs > v4 > fc")
        nb.derived(g, f"lcKf{nm}Trials", e["T"], f_int, f"{p} > T")
        cx[nm] = (f4, e["configs"]["recommended"]["fc"], e["T"])
        if cid:
            need([f4, e["T"]] == cited[cid], f"{key} differs from kf_gap/recommend")
    need([cx["CThree"][0], cx["CThree"][1]] == cited["check.C3_0.18_v4_vs_rec"], "C3 differs from kf_gap/recommend")

    # ---- (2) decision H-D6: campaign v4.1 ----------------------------------------------
    for pat, msg in ((r"### 결정 H-D6 — 캠페인 v4\.1 개정 범위", "decision H-D6 heading"),
                     (r"\*\*채택하지 않음:\*\* 프레임 일관성\(F-C", "frames not adopted"),
                     (r"바뀐 기준\(H1–H6, H8\)을 다시 검증한다", "criteria to re-verify (H1-H6, H8)")):
        need(re.search(pat, nb.rec.text(MSH)), f"MILESTONE_H.md lacks: {msg}")
    akf = nb.regex(g, "lcVfoAlphaKF", MSH, r"α_KF = ([0-9.eE-]+)", f_sci(0), 1, float)
    nb.derived(g, "lcVfoKfgThr", math.log(1 / akf), f_fix(1), "log(1 / lcVfoAlphaKF) (KF-G threshold, nats)")
    pc = r"CALZ-XT, 각 ([0-9,]+)샷; 기준 누설 ≤ ([0-9.eE-]+), 비QND ≤ ([0-9.]+) %/([0-9.]+) %"
    nb.regex(g, "lcVfoCalShots", MSH, pc, f_int, 1, int)
    lmax = nb.regex(g, "lcVfoLeakMax", MSH, pc, f_sci(0), 2, float)
    q0 = nb.regex(g, "lcVfoNqZero", MSH, pc, lambda v: f"{v:g}\\%", 3, float)
    q1 = nb.regex(g, "lcVfoNqOne", MSH, pc, lambda v: f"{v:g}\\%", 4, float)
    # the registered limits are the robust laws that stayed in class (ii) in every setting
    rob = nb.node(PH)["p2_mechanism_laws"]["robust"]
    lname = f"robust_leak{lmax:.0e}".replace("e-0", "e-") + "|"
    lk = {rob[i]["setting"]: rob[i]["min_margin"] for i in range(len(rob)) if rob[i]["name"].startswith(lname)}
    nq = {rob[i]["setting"]: rob[i]["min_margin"] for i in range(len(rob)) if rob[i]["name"].startswith("robust_nq_high|")}
    need(lk and set(lk) == set(nq) and all(v > 0 for v in lk.values()) and all(v > 0 for v in nq.values()),
         "the registered leakage / non-QND limits leave class (ii) in some setting")
    pq = r'robust_nq_high\|\{s\}", s, E\(q0=([0-9.]+), q1=([0-9.]+)\)'
    need(close(nb.rec.regex(PHPY, pq, 1, cast=float), q0 / 100) and close(nb.rec.regex(PHPY, pq, 2, cast=float), q1 / 100),
         "robust non-QND law differs from the registered limits")
    nb.derived(g, "lcVfoRobustSettings", len(lk), f_int,
               f"settings of {PH} :: p2_mechanism_laws > robust > [robust_leak1e-3 | robust_nq_high] (all margins > 0)")
    # KF-G in the independent check
    tk = sum(c1[k]["T"] for k in allpub)
    fk = sum(c1[k]["configs"]["v4+KFG"]["fc"] for k in allpub)
    need(tk == cited["check.c1_stress_campaigns_all_PUB_noise"] and fk == cited["check.v4_KFG_fc_all_PUB_noise"],
         "KF-G totals differ from kf_gap/recommend")
    nb.derived(g, "lcVfoKfgTrials", tk, f_int, f"sum {CK} :: c1_protocol > [all-PUB noise rows] > T")
    nb.derived(g, "lcVfoKfgFc", fk, f_int, f"sum {CK} :: c1_protocol > [all-PUB noise rows] > configs > v4+KFG > fc")
    need(w["configs"]["v4+KFG"]["gate_pass"] == 0, "KF-G did not stop every worst-case campaign")
    nb.derived(g, "lcVfoKfgWorstFire", w["defence_fire"]["KFG_A"] / T, f_pct(0),
               f"{CK} :: c1_protocol > {worst} > defence_fire > KFG_A / T")
    hon = nb.node(CK)["c6_kfg_honest"]
    hs = hon.keys()
    nb.derived(g, "lcVfoKfgHonestSettings", len(hs), f_int, f"count of {CK} :: c6_kfg_honest > *")
    nb.derived(g, "lcVfoKfgHonestTables", sum(hon[s]["tables"] for s in hs), f_int,
               f"sum {CK} :: c6_kfg_honest > * > tables")
    nb.derived(g, "lcVfoKfgHonestAlarms", sum(hon[s]["kfg_alarms"] for s in hs), f_int,
               f"sum {CK} :: c6_kfg_honest > * > kfg_alarms")
    nb.derived(g, "lcVfoKfgHonestMaxLogE", max(hon[s]["kfg_max_logE"] for s in hs), f_fixs(1),
               f"max {CK} :: c6_kfg_honest > * > kfg_max_logE")
    solo = [k for k in nb.node(MI)["worst_by_config"].keys() if k.startswith("solo_KFG_a")]
    need(len(solo) == 1 and close(float(solo[0][len("solo_KFG_a"):]), akf), "solo KF-G entry at another level")
    nb.num(g, "lcVfoKfgSoloLeak", MI, ("worst_by_config", solo[0], "by_family", "N1bit", "max_campaign_fc"),
           f_sci(1), "KF-G alone (no KAT gate), bitwise copies")
    # target-only noise with KF-G (minimal v4.1 without frames)
    # (same row of the check as the intro-v0.3 block, which quotes it in the abstract/introduction)
    ko = [k for k in c1.keys() if k.startswith("K-median|N1_copy|") and k.endswith("|targets_only")
          and float(k.split("|")[2]) == float(ck)]
    need(len(ko) == 1, "no unique target-only row of the check at lcKfCopyEps")
    tgo = c1[ko[0]]
    nb.derived(g, "lcVfoTgtKfgFc", tgo["configs"]["v4+KFG"]["fc"], f_int,
               f"{CK} :: c1_protocol > {ko[0]} > configs > v4+KFG > fc")
    nb.derived(g, "lcVfoTgtKfgTrials", tgo["T"], f_int, f"{CK} :: c1_protocol > {ko[0]} > T")
    need(tgo["configs"]["v4"]["fc"] == tgo["configs"]["v4+KFG"]["fc"] == tgo["T"],
         "v4 and v4 + KF-G do not both fail on every target-only campaign")
    # frames (not adopted)
    nb.derived(g, "lcVfoFrameAlarm", tgo["defence_fire"]["FRAME_ALARM"], f_int,
               f"{CK} :: c1_protocol > {ko[0]} > defence_fire > FRAME_ALARM")
    nb.derived(g, "lcVfoFrameTrials", tgo["T"], f_int, f"{CK} :: c1_protocol > {ko[0]} > T")
    need(tgo["configs"]["recommended"]["fc"] == 0, "frames did not block target-only copies")
    bud = nb.node(CK)["c4_budget_guard"]
    dq = bud["F-C 2x8192"]["path_AB_pess"] - bud["v4"]["path_AB_pess"]
    nb.derived(g, "lcVfoFramePessS", dq, f_fix(0),
               f"{CK} :: c4_budget_guard > F-C 2x8192 > path_AB_pess - v4 > path_AB_pess")
    c4v = nb.derived(g, "lcVfoBreakEvenVFour", bud["v4"]["c_star_ms"], f_fix(2), f"{CK} :: c4_budget_guard > v4 > c_star_ms")
    c4f = nb.derived(g, "lcVfoBreakEvenFrame", bud["F-C 2x8192"]["c_star_ms"], f_fix(2),
                     f"{CK} :: c4_budget_guard > F-C 2x8192 > c_star_ms")
    pf = r"비관 QPU가 \+([0-9]+) s 늘고 손익분기 샷당 비용이 ([0-9.]+) → ([0-9.]+) ms로 떨어져 R5 기록값\(([0-9.]+)–([0-9.]+) ms\)"
    need(f"{dq:.0f}" == nb.rec.regex(MSH, pf, 1, cast=str) and f"{c4v:.2f}" == nb.rec.regex(MSH, pf, 2, cast=str)
         and f"{c4f:.2f}" == nb.rec.regex(MSH, pf, 3, cast=str), "MILESTONE_H.md quotes other frame costs")
    lo, hi5 = nb.rec.regex(MSH, pf, 4, cast=float), nb.rec.regex(MSH, pf, 5, cast=float)
    need(close(lo, have["rlShotCostRFiveLo"]) and close(hi5, have["rlShotCostRFiveHi"]) and lo <= c4f <= hi5,
         "the frame break-even does not lie in the recorded per-shot cost range")
    two = nb.derived(g, "lcVfoCTwoRec", cx["CTwo"][1] / cx["CTwo"][2], f_pct(1),
                     "check c3_counter > vneg_circuits_noKAT|K-median|0.62 > configs > recommended > fc / T")
    three = nb.derived(g, "lcVfoCThreeRec", cx["CThree"][1] / cx["CThree"][2], f_pct(2),
                       "check c3_counter > slot_copy_mirror_tgt|K-median|0.18 > configs > recommended > fc / T")
    px = r"구성 반례\(C2 ([0-9.]+) %, C3 ([0-9.]+) %\)"
    need(f"{100 * two:.1f}" == nb.rec.regex(MSH, px, 1, cast=str)
         and f"{100 * three:.2f}" == nb.rec.regex(MSH, px, 2, cast=str), "MILESTONE_H.md quotes other counterexamples")
    need(close(nb.rec.regex(MSH, r"클래스 \(ii\)에 머문다\(상한 ([0-9.eE-]+) 적용\)", 1, cast=float),
               have["boundPerKey"]), "MILESTONE_H.md quotes another per-key bound")
    # v0.4: the placeholder lcVFourOnePending was replaced by the gated vfo macros (v0.4 block)

    # ---- (3) rule S for prime r <= 31 ----------------------------------------------------
    rows = nb.node(F1A)["rows"]
    rr = {rows[i]["r"]: rows[i] for i in range(len(rows))}
    rs = sorted(rr)
    rmin, rmax = rs[0], rs[-1]
    primes = [n for n in range(rmin, rmax + 1) if n > 1 and all(n % q for q in range(2, int(n ** 0.5) + 1))]
    need(rs == primes, "the alpha table does not cover every prime in its range")
    need(rmin == have["numGroupOrder"], "the alpha table does not start at the frozen r")
    nb.derived(g, "lcGenRMax", rmax, f_int, f"max {F1A} :: rows > [] > r")
    beta = rr[rmin]["A_per_key_bound"]
    for r in rs:
        e = rr[r]
        need(close(e["A_per_key_bound"], beta) and close((r - 2) * e["A_alpha1"], beta)
             and e["A_per_key_bound"] >= e["A_alpha2"], f"allocation A at r={r} is not beta/(r-2)")
        need(close(e["A_alpha2"], have["alphaTwo"]), f"alpha2 at r={r} differs from alphaTwo")
        need(e["tests_per_key"] == r - 2 and e["keys"] == r - 1, f"pair-test counts at r={r}")
        need(e["cells"] == 4 ** e["m"] and 2 ** (e["m"] - 1) < r < 2 ** e["m"], f"stages at r={r}")
    nb.derived(g, "lcGenBeta", beta, f_sci(1), f"{F1A} :: rows > [r = {rmin}] > A_per_key_bound (equal for all r)")
    need(f_sci(1)(beta) == tex["boundPerKey"], "beta prints unlike boundPerKey")
    need(f_fix(3)(rr[rmin]["A_thr1_nats"]) == tex["logThreshold"], "r = 11 threshold differs from logThreshold")
    nb.derived(g, "lcGenThrRMax", rr[rmax]["A_thr1_nats"], f_fix(3), f"{F1A} :: rows > [r = {rmax}] > A_thr1_nats")
    need(close(rr[rmax]["B_thr1_nats"], rr[rmax]["A_thr1_nats"]), "allocation B threshold is not the r_max threshold")
    nb.derived(g, "lcGenThrRise", rr[rmax]["thr1_increase_vs_r11_nats"], f_fix(2),
               f"{F1A} :: rows > [r = {rmax}] > thr1_increase_vs_r11_nats")
    cells = sorted({rr[r]["cells"] for r in rs})
    need(len(cells) == 2 and cells[0] == have["numCells"], "expected two cell counts, the smaller = numCells")
    nb.derived(g, "lcGenCellsSmall", cells[0], f_int, f"{F1A} :: rows > [] > cells (smaller value)")
    nb.derived(g, "lcGenCellsLarge", cells[1], f_int, f"{F1A} :: rows > [] > cells (larger value)")
    nb.derived(g, "lcGenRSmallMax", max(r for r in rs if rr[r]["cells"] == cells[0]), f_int,
               f"largest r with cells = lcGenCellsSmall ({F1A})")
    nb.derived(g, "lcGenRLargeMin", min(r for r in rs if rr[r]["cells"] == cells[1]), f_int,
               f"smallest r with cells = lcGenCellsLarge ({F1A})")
    nb.derived(g, "lcGenMLarge", rr[rmax]["m"], f_int, f"{F1A} :: rows > [r = {rmax}] > m")
    camp = nb.derived(g, "lcGenCampaignRMax", rr[rmax]["campaign_all_keys_bound_A"], f_sci(1),
                      f"{F1A} :: rows > [r = {rmax}] > campaign_all_keys_bound_A")
    need(close(camp, (rmax - 1) * beta), "campaign bound is not (r-1) beta")
    nb.derived(g, "lcGenCampThrRMax", rr[rmax]["campaign_1e6_thr1"], f_fix(2),
               f"{F1A} :: rows > [r = {rmax}] > campaign_1e6_thr1")
    sf = nb.node(FS)["selftest_f0"]
    need(sf["ALL_PASS"] is True, "frontier_stats self-test not passed")
    eq = sf["equivalence_r11"]
    ds = eq.keys()
    nb.derived(g, "lcGenEquivTables", sum(eq[d]["tables"] for d in ds), f_int,
               f"sum {FS} :: selftest_f0 > equivalence_r11 > * > tables")
    nb.derived(g, "lcGenEquivMismatch", sum(eq[d]["decision_mismatches"] for d in ds), f_int,
               f"sum {FS} :: selftest_f0 > equivalence_r11 > * > decision_mismatches")
    md = max(eq[d][k] for d in ds for k in ("max_abs_f", "max_abs_b", "max_abs_pair_log_e", "max_abs_log_EI"))
    nb.derived(g, "lcGenEquivMaxDiff", md, f_sci(1),
               f"max {FS} :: selftest_f0 > equivalence_r11 > * > max_abs_(f|b|pair_log_e|log_EI)")
    need({d.split("/")[0] for d in ds} == {"L-direct", "H-direct"}, "equivalence not run on both designs")
    nb.num(g, "lcGenCentringErr", FS, ("selftest_f0", "double_centering_max_err"), f_sci(1))
    nb.num(g, "lcGenSwapErr", FS, ("selftest_f0", "swap_max_err"), f_sci(1))
    pw = nb.node(FS)["power"]
    af = [pw[k]["alpha_factor"] for k in pw.keys() if k.endswith(f"|{rmax}")]
    need(len(af) == 4, "expected four design/extension configurations at r_max")
    nb.derived(g, "lcGenAlphaFactorPct", max(af) - 1, f_pct(0),
               f"max over {FS} :: power > *|{rmax} > alpha_factor, minus 1")
    va = nb.node(FS)["validity_f5"]
    need(va["ALL_PASS"] is True, "frontier_stats loose-level validity not passed")
    mr = va["max_rates"]
    nb.derived(g, "lcGenValidChecks", len(mr), f_int, f"count of {FS} :: validity_f5 > max_rates")
    nb.derived(g, "lcGenValidViol", len(va["violations"]), f_int, f"len {FS} :: validity_f5 > violations")
    lv = {float(m.group(1)) for k in mr.keys() if k.split("|")[0] in ("a1", "a2", "b", "c")
          for m in [re.search(r"\|(?:alpha|beta)([0-9.]+)\|", k + "|")] if m}
    rv = sorted({int(m.group(1)) for k in mr.keys() for m in [re.search(r"\|r(\d+)\|", k)] if m})
    need(len(lv) == 2 and len(rv) == 2, "expected two loose levels and two orders")
    nb.derived(g, "lcGenLooseHi", max(lv), fg, f"largest alpha/beta in the keys of {FS} :: validity_f5 > max_rates (a1, a2, b, c)")
    nb.derived(g, "lcGenLooseLo", min(lv), fg, f"smallest alpha/beta in the same keys")
    nb.derived(g, "lcGenValidRA", rv[0], f_int, f"smaller r in the keys of {FS} :: validity_f5 > max_rates")
    nb.derived(g, "lcGenValidRB", rv[1], f_int, f"larger r in the same keys")

    # ---- macros of other v0.3 blocks for the same quantity must print alike ---------------
    tex = {it["name"]: it["tex"] for it in nb.items}
    for mine, other in (("lcGenRMax", "icFrRMax"),
                        ("lcVfoTgtKfgTrials", "icKfTargetOnlyCampaigns"),
                        ("lcVfoTgtKfgFc", "icKfTargetOnlyFalseCert"), ("lcKfCopyEps", "icKfTargetOnlyEps")):
        if other in tex:
            need(tex[mine] == tex[other], f"{mine} = {tex[mine]} but {other} = {tex[other]}")


_build_paper_before_limcert_v03 = build_paper


def build_paper(nb: Numbers):  # noqa: F811 -- chained wrapper (see block comment above)
    _build_paper_before_limcert_v03(nb)
    build_limcert_v03(nb)


# ===========================================================================
# v0.3 block -- owner: sections/results.tex and sections/hardware.tex.  Added 2026-12-07.
# Prefix "rh" (not gated), group "results-hw-v0.3"; prefix "MfourHRh" (gated M4H specs).
#  (1) Campaign v4 as registered: facts of the frozen registration file w11_campaign_v4/
#      campaign_v4.json (rev 1), its revision record, the rev-0 copy, the pre-freeze design screens
#      and the rev-0 / rev-1 pipeline-error results.  These are properties of the registration, not
#      of the M4H verdict, so they are not gated; the sha256 of campaign_v4.json is recomputed and
#      must equal the published value and the latest revision record.  Only the 'role' and
#      'shots' fields of the registered PUBs are read, never their IDs.
#  (2) Extra numbers of the parallel judge for Table tab:m4hres (H1/H2/H6 counts, the H3
#      performance cliff, the rev-0 stage-error finding), registered as M4H specs so that they are
#      filled only together with the agreed final M4H verdict (core gate near the top).
#  (3) Key-free dependence (kf_gap/recommend/results.json, which re-reads every quoted number from
#      the part results, and kf_gap/check/results.json) and decision H-D6 (MILESTONE_H.md).
#      Campaign v4.1 (w13_campaign_v4_1/, verification/v_eval4) is being built and verified:
#      nothing of it is read; its results are the placeholder rhVFourOnePending.
#  (4) Follow-up F1, part F-A (re-evaluation of public small-key claims): r8_followup/reeval_*,
#      verification_f1 (V-F1) and verification_f1b (V-F1b).  Verifier values are printed where the
#      verifier recomputed them (producer values under "Prod" names); the build stops unless V-F1
#      and V-F1b report CONFIRMED and MILESTONE_F.md records F-A as complete.
#  (5) Follow-up F1, part F-B: the first frontier prediction (frontier_curves, frontier_stats).
#      V-F1 checked the catalogue, identifiability and rule S-g only; the prediction itself is not
#      independently verified and the text says so.  The predicted largest orders are computed
#      from the per-r budget table and checked against REPORT_F1.md.
#  Macros that the intro owner defined for the same quantity (prefix "ic") must print the same
#  (checked only if both exist).  Must stay above the __main__ guard.
# ===========================================================================

def nb_tex(nb: Numbers, name: str):
    """Printed TeX of an already defined macro, or None."""
    return next((it["tex"] for it in nb.items if it["name"] == name), None)


def build_results_hw_v03(nb: Numbers):
    g = "results-hw-v0.3"
    have = {it["name"]: it["value"] for it in nb.items}

    def need(cond, msg):
        if not cond:
            raise SystemExit(f"results-hw v0.3 block: check failed: {msg}")

    def add_s(name, value, source):
        nb.add(g, name, value, lambda v: tex_escape(str(v)), source)

    R = "r6_m4_redesign/"
    W11 = R + "w11_campaign_v4/"
    REG = W11 + "campaign_v4.json"
    REVS = W11 + "campaign_v4_revisions.json"
    SHAF = W11 + "campaign_v4.sha256"
    REV0 = W11 + "out/rev0/campaign_v4_rev0.json"
    S5_0 = W11 + "out/rev0/s5_pipeline_errors_rev0.json"
    S5_1 = W11 + "out/s5_pipeline_errors.json"
    S0 = W11 + "out/s0_prefreeze.json"
    S0B = W11 + "out/s0b_stage_errors.json"
    S0C = W11 + "out/s0c_second_attempt.json"
    MSH = R + "MILESTONE_H.md"

    # ---- (1) registration identity and revisions ---------------------------
    reg = nb.node(REG)
    sha1 = ev.sha256_file(ev.RESEARCH / REG)
    pub = nb.rec.regex(SHAF, r"(?m)^([0-9a-f]{64})\s+campaign_v4\.json", 1, cast=str)
    revs = nb.node(REVS)
    need(sha1 == pub == revs[len(revs) - 1]["new_sha256"],
         "sha256(campaign_v4.json) = published value = latest revision record")
    rev0 = nb.node(REV0)
    need(ev.sha256_file(ev.RESEARCH / REV0) == revs[0]["old_sha256"], "rev-0 copy = revision record")
    rv = nb.num(g, "rhRevOne", REG, ("revision",), f_int)
    nb.derived(g, "rhRevZero", rv - len(revs), f_int,
               f"{REG} :: revision minus the number of entries of {REVS} (first registration)")
    add_s("rhRevOneSha", sha1[:8],
          f"sha256 of {REG} recomputed (first 8 hex digits) = {SHAF} = {REVS} :: [-1] > new_sha256")
    add_s("rhRevOneShaTail", sha1[-6:], f"sha256 of {REG} recomputed (last 6 hex digits)")
    add_s("rhRevZeroSha", revs[0]["old_sha256"][:8],
          f"{REVS} :: [0] > old_sha256 (first 8 hex digits) = sha256 of {REV0}")
    # the change itself: lenient -> strict replica rule (rule texts of the two files)
    jb0, jb1 = rev0["job_b_validity"]["rules"], reg["job_b_validity"]["rules"]
    r0 = [jb0[i] for i in range(len(jb0))]
    r1 = [jb1[i] for i in range(len(jb1))]
    need(any(s.startswith("VALID_WITH_WARNING if a replica KAT is not certified") for s in r0)
         and any(s.startswith("INVALID if a replica KAT is not certified") for s in r1)
         and reg["job_b_validity"]["strict_replica"] is True, "rev 0 lenient / rev 1 strict replica rule")
    need("EACH job" in reg["revision_note"] and "audit" in reg["revision_note"],
         "rev 1 adds the delivery audit before each job")
    # rev-0 pipeline-error result that triggered rev 1, and the same scenario under rev 1
    s50, s51 = nb.node(S5_0), nb.node(S5_1)
    need(s50["campaign_sha256"] == revs[0]["old_sha256"] and s51["campaign_sha256"] == sha1,
         "pipeline-error files belong to rev 0 / rev 1")
    ek = "E1_compile_GQ_swap|B|K-layered"
    f0 = nb.num(g, "rhRevZeroSwapFalse", S5_0, ("part1_E_list", ek, "false_certification_campaigns"), f_int,
                "G<->Q compile swap in Job B only, K-layered, rev 0")
    t0 = nb.num(g, "rhRevZeroSwapTrials", S5_0, ("part1_E_list", ek, "trials"), f_int)
    nb.num(g, "rhRevOneSwapFalse", S5_1, ("part1_E_list", ek, "false_certification_campaigns"), f_int,
           "same scenario, rev 1")
    need(nb.get(S5_1, ("part1_E_list", ek, "trials")) == t0, "same trials in rev 0 and rev 1")
    m = re.search(r"found (\d+)/(\d+) false-certification campaigns", reg["revision_note"])
    need(m and (int(m.group(1)), int(m.group(2))) == (f0, t0), "revision note quotes the rev-0 result")

    # ---- (1) jobs, budget and procedure of rev 1 ----------------------------
    jobs = reg["jobs"]
    need(len(jobs) == 2, "two registered jobs")
    for i in range(len(jobs)):
        j = jobs[i]
        nm = j["name"]
        pubs = j["pubs"]
        roles = [pubs[k]["role"] for k in range(len(pubs))]
        shots = [pubs[k]["shots"] for k in range(len(pubs))]
        src = f"{REG} :: jobs > {i} (name {nm}) > pubs > [] > role|shots (IDs not read)"
        nb.derived(g, f"rhJob{nm}Pubs", len(roles), f_int, src + ": count")
        nb.derived(g, f"rhJob{nm}Shots", sum(shots), f_int, src + ": sum of shots")
        nb.num(g, f"rhJob{nm}Cap", REG, ("jobs", i, "max_execution_time_s"), f_int)
        nb.derived(g, f"rhJob{nm}Cals", roles.count("cal"), f_int, src + ": role cal")
        if nm == "A":
            need(roles.count("kat") == have["numKats"] and roles.count("kf") == 1 and "target" not in roles,
                 "job A = KATs + KF + CAL")
        else:
            need(roles.count("target") == have["numKeys"] and roles.count("kat") == have["numKats"]
                 and roles.count("kf") == 1, "job B = targets + KAT replicas + KF replica + CAL")
            need(all(s == have["numHDirectFixedNT"] for r_, s in zip(roles, shots) if r_ != "cal"),
                 "every non-CAL PUB of job B has N_T shots")
    capA, capB = jobs[0]["max_execution_time_s"], jobs[1]["max_execution_time_s"]
    need(jobs[0]["name"] == "A" and jobs[1]["name"] == "B", "job order A, B")
    nb.derived(g, "rhCapSum", capA + capB, f_int, "rhJobACap + rhJobBCap (path A -> B)")
    need(capA + capB <= reg["budget"]["limit_s"] - reg["constants"]["caps_safety_s"]
         and reg["budget"]["limit_s"] == have["critElimitS"], "cap sum <= limit - safety; limit = critElimitS")
    nb.num(g, "rhCapSafety", REG, ("constants", "caps_safety_s"), f_int)
    nb.num(g, "rhCStar", REG, ("budget", "c_star_ms"), f_fix(3), "per-shot cost at which a job reaches its cap")
    mg = nb.num(g, "rhRollMargin", REG, ("constants", "rolling_cap_margin_s"), f_int)
    nb.derived(g, "rhNoBThreshold", capA + mg, f_int,
               "rhJobACap + rhRollMargin (usage of A above which B is not submitted)")
    nb.num(g, "rhCanaryShots", REG, ("constants", "N_CAL_canary"), f_int)
    nb.num(g, "rhCalABShots", REG, ("constants", "N_CAL_A_CALA_CALB"), f_int)
    nb.derived(g, "rhCanaries", len(reg["calibration"]["patterns"]), f_int, f"len({REG} :: calibration > patterns)")
    nb.derived(g, "rhPaths", len(reg["paths"]), f_int, f"len({REG} :: paths)")
    nb.derived(g, "rhPins", len(reg["pins"]), f_int, f"len({REG} :: pins)")
    nb.derived(g, "rhDesignScreens", len(reg["design_screens"]), f_int, f"len({REG} :: design_screens)")
    need(reg["second_attempt"]["registered"] is False and reg["probes"]["registered"] is False,
         "no second attempt and no probes registered")
    need(reg["N_T"] == have["numHDirectFixedNT"], "N_T = numHDirectFixedNT")
    cn = reg["constants"]
    need(cn["N_T"] == have["vFourTargetShots"] and cn["N_KAT"] == cn["N_KF"] == have["vFourJobAShots"]
         and cn["N_CAL_canary"] == have["vFourCalBShots"], "registered shots = SPEC_v4 macros (vFour*Shots)")
    kk = reg["kat_key_set"]
    need(sorted(kk[i] for i in range(len(kk))) == [have["katKeyA"], have["katKeyB"]], "KAT keys = katKeyA/B")
    need(reg["order_guard"]["z"] == have["orderGuardK"] and reg["order_guard"]["frac"] == have["orderGuardFrac"],
         "order guard of v4 = orderGuardK / orderGuardFrac")
    need(abs(reg["theory"]["per_key_bound"] - have["boundPerKey"]) < 1e-15, "per-key bound = boundPerKey")
    m = re.search(r"optimization_level (\d) or (\d) only", reg["design"]["transpile"])
    need(m, "transpile levels in the registration")
    nb.derived(g, "rhTranspileLevelMax", int(m.group(2)), f_int,
               f"regex on {REG} :: design > transpile ('optimization_level a or b only', b)")
    ops = reg["operator_procedure"]
    sub = [re.search(r"Submit B within (\d+) h", ops[i]) for i in range(len(ops))]
    sub = [x for x in sub if x]
    need(len(sub) == 1, "one 'Submit B within ... h' rule")
    nb.derived(g, "rhSubmitHours", int(sub[0].group(1)), f_int, f"regex on {REG} :: operator_procedure > []")
    # pre-freeze design screens (their result files are pinned in design_screens)
    nb.num(g, "rhScreenPerms", S0, ("n_nonidentity_permutations",), f_int)
    nb.num(g, "rhScreenInvisibleTwo", S0, ("invisible_to_CALA_CALB",), f_int)
    nb.num(g, "rhScreenInvisibleFour", S0, ("invisible_to_CALA_to_CALD",), f_int)
    nb.num(g, "rhScreenDangerous", S0, ("n_dangerous_union",), f_int)
    nb.num(g, "rhScreenDangerousFc", S0, ("mc_totals", "K-good", "n_sigma_with_false_cert"), f_int)
    nb.num(g, "rhScreenDangerousMaxP", S0, ("mc_totals", "K-good", "max_p_campaign_false_cert"), f_fix(3))
    nb.num(g, "rhScreenStageCircuits", S0B, ("audit", "circuits"), f_int)
    nb.num(g, "rhScreenStageAlarms", S0B, ("audit", "alarms"), f_int)
    nb.num(g, "rhScreenStageDangerous", S0B, ("summary", "K-median", "single_target_dangerous"), f_int)
    sc = nb.node(S0C)["caps_with_second_attempt_1p5x_pess"]
    n2 = min(int(k) for k in sc.keys())
    nb.derived(g, "rhScreenSecondNTwo", n2, f_int, f"smallest key of {S0C} :: caps_with_second_attempt_1p5x_pess")
    cs = nb.num(g, "rhScreenSecondCapSum", S0C, ("caps_with_second_attempt_1p5x_pess", str(n2), "sum_A_A2_B2"), f_int)
    need(cs > have["critElimitS"]
         and nb.get(S0C, ("caps_with_second_attempt_1p5x_pess", str(n2), "within_480")) is False,
         "smallest second attempt exceeds the limit")
    # v0.4: the placeholder rhVFourOnePending was replaced by the gated vfo macros (v0.4 block)

    # ---- (3) key-free dependence (kf_gap) and decision H-D6 -----------------
    KFR = R + "kf_gap/recommend/results.json"
    KFC = R + "kf_gap/check/results.json"
    kf = nb.node(KFR)
    need(kf["n_mismatch"] == 0, "kf_gap/recommend re-read every quoted number without mismatch")
    cited = kf["cited"]
    idx = {cited[i]["id"]: i for i in range(len(cited))}

    def kfv(cid, *sub_):
        i = idx[cid]
        need(cited[i]["ok"] is True, f"kf_gap cited value {cid} ok")
        v = nb.get(KFR, ("cited", i, "value") + tuple(sub_))
        return v, (f"{KFR} :: cited > [id = {cid}] > value" + "".join(f" > {s}" for s in sub_)
                   + f" (re-read there from {cited[i]['source']} :: {cited[i]['path']})")

    def kfadd(name, cid, fmt, *sub_):
        v, src = kfv(cid, *sub_)
        nb.add(g, name, v, fmt, src)
        return v

    kfadd("rhKfPhysUpper", "stress.physical_maps_max_upper", f_sci(1))
    w_fc = kfadd("rhKfWorstFc", "check.Kgood_mul10_v4", f_int, 0)
    w_t = kfadd("rhKfWorstTrials", "check.Kgood_mul10_v4", f_int, 1)
    nb.derived(g, "rhKfWorstPct", w_fc / w_t, f_pct(2), "rhKfWorstFc / rhKfWorstTrials")
    me = re.search(r"'K-good\|copy_mul10\|([0-9.]+)'", cited[idx["check.Kgood_mul10_v4"]]["path"])
    need(me, "epsilon of the worst constructed map")
    nb.derived(g, "rhKfWorstEps", float(me.group(1)), lambda v: f"{v:g}",
               f"parsed from {KFR} :: cited > [id = check.Kgood_mul10_v4] > path")
    kfadd("rhKfWorstKatShare", "check.Kgood_mul10_fire_KAT_A", f_pct(0))
    kfadd("rhKfWorstKfShare", "check.Kgood_mul10_fire_KF_A", f_pct(1))
    kfadd("rhKfWorstNoKat", "check.Kgood_mul10_v4_noKAT_rate", f_pct(1))
    kfadd("rhKfCopyKfAlarm", "stress.copy_id_0.2_KF_alarm", f_int, 0)
    kfadd("rhKfCopyKfTrials", "stress.copy_id_0.2_KF_alarm", f_int, 1)
    kfadd("rhKfPhysLaws", "physics.frozen_KF_alarm_laws", f_int)
    need(kfv("physics.frozen_KF_alarm_max_non_copy")[0] == 0, "frozen KF never alarmed on the mechanism laws")
    kfadd("rhKfgHonestSettings", "check.KFG_honest_settings_tables_alarms", f_int, 0)
    kfadd("rhKfgHonestTables", "check.KFG_honest_settings_tables_alarms", f_int, 1)
    kfadd("rhKfgHonestAlarms", "check.KFG_honest_settings_tables_alarms", f_int, 2)
    # key-free copy noise on target circuits only (constructed positive control), v4 and v4 + KF-G
    c1 = nb.node(KFC)["c1_protocol"]
    tk = [k for k in c1.keys() if k.endswith("|targets_only")]
    need(len(tk) == 1 and tk[0].startswith("K-median|"), "one K-median targets-only row in the kf_gap check")
    tk = tk[0]
    to_t = nb.num(g, "rhKfTargetsOnlyTrials", KFC, ("c1_protocol", tk, "T"), f_int)
    to_fc = nb.num(g, "rhKfTargetsOnlyFcKfg", KFC, ("c1_protocol", tk, "configs", "v4+KFG", "fc"), f_int,
                   "false-certification campaigns under v4 + KF-G (gates adopted for v4.1)")
    need(nb.get(KFC, ("c1_protocol", tk, "configs", "v4", "fc")) == to_fc == to_t,
         "targets-only noise: every campaign false-certified under v4 and v4 + KF-G")
    for dname in ("KAT_A", "KF_A", "KFG_A", "CAN_A"):
        need(nb.get(KFC, ("c1_protocol", tk, "defence_fire", dname)) == 0, f"{dname} never fires (targets only)")
    need(nb.get(KFC, ("c1_protocol", tk, "configs", "recommended", "fc")) == 0
         and nb.get(KFC, ("c1_protocol", tk, "defence_fire", "FRAME_ALARM")) > 0,
         "targets-only noise: the (not adopted) frame check blocks it (text says so)")
    nb.derived(g, "rhKfTargetsOnlyEps", float(tk.split("|")[2]), lambda v: f"{v:g}",
               f"parsed from key name {KFC} :: c1_protocol > {tk}")
    pv4 = kfadd("rhKfPessVFour", "check.budget_v4", f_fix(1), 1)
    pfc = kfadd("rhKfPessFrames", "check.budget_FC", f_fix(1), 1)
    nb.derived(g, "rhKfPessDelta", pfc - pv4, f_int, "rhKfPessFrames - rhKfPessVFour")
    cv4 = kfadd("rhKfCStarVFour", "check.budget_v4", f_fix(2), 4)
    cfc = kfadd("rhKfCStarFrames", "check.budget_FC", f_fix(2), 4)
    need(have["rlShotCostRFiveLo"] <= cfc <= have["rlShotCostRFiveHi"],
         "frame break-even lies inside the R5-recorded per-shot cost range (text says 'overlaps')")
    c2f = kfadd("rhKfCTwoFc", "check.C2_0.62_recommended", f_int, 0)
    c2t = kfadd("rhKfCTwoTrials", "check.C2_0.62_recommended", f_int, 1)
    nb.derived(g, "rhKfCTwoPct", c2f / c2t, f_pct(1), "rhKfCTwoFc / rhKfCTwoTrials")
    # decision H-D6 as recorded in MILESTONE_H.md (regex), cross-checked against kf_gap
    hd = r"비관 QPU가 \+(\d+) s 늘고 손익분기 샷당 비용이 ([0-9.]+) → ([0-9.]+) ms"
    need(abs(nb.rec.regex(MSH, hd, 1, int) - (pfc - pv4)) < 1 and abs(nb.rec.regex(MSH, hd, 2) - cv4) < 0.006
         and abs(nb.rec.regex(MSH, hd, 3) - cfc) < 0.006, "H-D6 cost statement = kf_gap check values")
    cc = r"C2 ([0-9.]+) %, C3 ([0-9.]+) %"
    need(abs(nb.rec.regex(MSH, cc, 1) - 100 * c2f / c2t) < 0.051, "H-D6 C2 rate = kf_gap check")
    nb.regex(g, "rhKfCThreePct", MSH, cc, lambda v: f"{v:g}\\%", 2)
    nb.regex(g, "rhKfgAlpha", MSH, r"α_KF = (1e-\d+)", f_sci(0), 1)
    pj = r"CALZ-XT, 각 ([0-9,]+)샷; 기준 누설 ≤ (1e-\d+), 비QND ≤ (\d+) %/(\d+) %"
    nb.regex(g, "rhPreJobShots", MSH, pj, f_int, 1, int)
    nb.regex(g, "rhPreJobLeak", MSH, pj, f_sci(0), 2)
    nb.regex(g, "rhPreJobNonQndLo", MSH, pj, lambda v: f"{v:g}\\%", 3)
    nb.regex(g, "rhPreJobNonQndHi", MSH, pj, lambda v: f"{v:g}\\%", 4)
    nb.regex(g, "rhPackageFixes", MSH, r"하드웨어 패키지 수정 (\d+)건", f_int, 1, int)
    nb.rec.regex(MSH, r"\*\*채택하지 않음:\*\* (프레임 일관성)", 1, cast=str)

    # ---- (4) follow-up F1, part F-A: re-evaluation of public small-key claims ----
    F = "r8_followup/"
    RT, RL, RTE, RG = (F + "reeval_tippeconnic/results.json", F + "reeval_lelli/results.json",
                       F + "reeval_teygu/results.json", F + "reeval_geoalpine/results.json")
    VF1, VF1B, MF, REPF = (F + "verification_f1/results.json", F + "verification_f1b/results.json",
                           F + "MILESTONE_F.md", F + "REPORT_F1.md")
    vd = nb.node(VF1)["verdicts"]
    need(vd["RE-T"] == "CONFIRMED" and vd["RE-L"] == "CONFIRMED", "V-F1 confirmed RE-T and RE-L")
    need(nb.get(VF1B, ("RE-TEYGU", "verdict")) == "CONFIRMED" and nb.get(VF1B, ("RE-GEO", "verdict")) == "CONFIRMED",
         "V-F1b confirmed RE-TEYGU and RE-GEO")
    need(nb.rec.regex(MF, r"\*\*F-A: (완료)\.\*\*", 1, cast=str) == "완료", "MILESTONE_F.md records F-A as complete")
    # Tippeconnic (two claims, group orders 2^bits)
    for b, nm in (("5bit", "Five"), ("6bit", "Six")):
        pr = ("problem_reconstruction", b)
        order = nb.num(g, f"rhTipp{nm}Order", RT, pr + ("ORDER",), f_int)
        qi = nb.num(g, f"rhTipp{nm}Qidx", RT, pr + ("Q_IDX",), f_int)
        pidx = nb.num(g, f"rhTipp{nm}Pidx", RT, pr + ("P_IDX",), f_int)
        nb.num(g, f"rhTipp{nm}Claimed", RT, pr + ("claimed_k",), f_int)
        nb.derived(g, f"rhTipp{nm}Bits", int(round(math.log2(order))), f_int, f"log2 of {RT} :: {' > '.join(pr)} > ORDER")
        dl = nb.num(g, f"rhTipp{nm}Dlog", RT, pr + ("discrete_log_encoded_by_oracle",), f_int)
        need(qi == (dl * pidx) % order, f"Tippeconnic {b}: Q_IDX = dlog x P_IDX mod order")
        t = ("RE-T", "tests", b)
        nb.num(g, f"rhTipp{nm}IndepP", VF1, t + ("perm_p",), f_fix(3), "V-F1, permutation G-test")
        nb.num(g, f"rhTipp{nm}IndepPProd", RT, (b, "independence", "p_perm"), f_fix(3), "RE-T producer")
        nb.num(g, f"rhTipp{nm}EtaUp", VF1, t + ("eta_up95_compiled",), f_fix(4), "V-F1, 95% upper limit of eta")
        nb.num(g, f"rhTipp{nm}ClaimedLogE", VF1, t + ("ruleS_A_line", "claimed_min_logE"), f_fixs(1))
        thr = nb.num(g, f"rhTipp{nm}Thr", VF1, t + ("ruleS_A_line", "threshold"), f_fix(2))
        need(nb.get(VF1, t + ("ruleS_A_line", "certified")) is None
             and nb.get(VF1, t + ("ruleS_B_ridge", "certified")) is None
             and nb.get(VF1, t + ("ruleS_A_line", "max_pair_logE")) < thr
             and nb.get(VF1, t + ("ruleS_B_ridge", "max_pair_logE")) < thr, f"no key certified ({b})")
        kp = nb.num(g, f"rhTipp{nm}KeysPass", VF1, t + ("top100_distinct_keys_author_order",), f_int,
                    "keys that pass the authors' top-100 criterion on the published data")
        need(b != "5bit" or kp == order, "5-bit: every key passes (text says 'every')")
        nb.num(g, f"rhTipp{nm}UnifPass", VF1, t + ("null_uniform_pass_claimed",), f_fix(2 if b == "6bit" else 3))
        nb.num(g, f"rhTipp{nm}Shots", VF1, ("RE-T", "parse_and_printed_counts", b, "total"), f_int)
        need(nb.get(VF1, ("RE-T", "ideal_law", b, "P_decode_to_claimed")) < 1e-30, f"noiseless P(claimed) = 0 ({b})")
        need(nb.get(RT, ("verdict", b, "key_information_detected")) is False, f"no key information ({b})")
    need(have["bgTippFiveKey"] == nb.get(RT, ("problem_reconstruction", "5bit", "claimed_k"))
         and have["bgTippFiveOrder"] == nb.get(RT, ("problem_reconstruction", "5bit", "ORDER"))
         and have["bgTippSixOrder"] == nb.get(RT, ("problem_reconstruction", "6bit", "ORDER")),
         "Tippeconnic claims = background macros")
    dd = nb.node(VF1)["RE-T"]["ideal_law"]["5bit"]["author_decode_distribution"]
    need(list(dd.keys()) == [str(have["bgTippFiveResimKey"])], "noiseless author decode = bgTippFiveResimKey")
    need(nb.get(VF1, ("RE-T", "ideal_law", "6bit", "P_b_odd")) < 1e-30, "6-bit: noiseless odd-b mass = 0")
    nb.num(g, "rhTippFiveDecodeMass", VF1, ("RE-T", "ideal_law", "5bit", "author_decode_distribution",
                                            str(have["bgTippFiveResimKey"])), lambda v: f"{v:g}")
    tv = [nb.get(RT, ("5bit", "top100_null_uniform_ab_ties", "pass_rate_claimed"))]
    ts = nb.node(RT)["top100_uniform_tie_sensitivity"]["5bit"]
    tv += [ts[i]["pass_rate_claimed"] for i in range(len(ts))]
    nb.derived(g, "rhTippFiveUnifProdLo", min(tv), f_fix(3),
               f"min of {RT} :: 5bit > top100_null_uniform_ab_ties and top100_uniform_tie_sensitivity > 5bit > [] > pass_rate_claimed")
    nb.derived(g, "rhTippFiveUnifProdHi", max(tv), f_fix(3), "max of the same (tie-breaking variants)")
    ctl = nb.node(VF1)["RE-T"]["controls"]
    nb.derived(g, "rhTippControls", len(ctl), f_int, f"len({VF1} :: RE-T > controls)")
    nb.derived(g, "rhTippControlsPass", sum(1 for k in ctl.keys() if ctl[k]["k7_in_top100"] is True), f_int,
               f"count of {VF1} :: RE-T > controls > * > k7_in_top100")
    # Lelli
    need(nb.get(RL, ("data_availability", "per_shot_data_published")) is False, "Lelli: no per-shot data")
    logs = nb.node(VF1)["RE-L"]["logs"]
    nb.derived(g, "rhLelliLogs", len(logs), f_int, f"len({VF1} :: RE-L > logs)")
    nb.derived(g, "rhLelliRuns", sum(len(logs[k]) for k in logs.keys()), f_int, f"entries of {VF1} :: RE-L > logs > *")
    rec = nb.node(VF1)["RE-L"]["reconstruction"]
    need(all(rec[k]["index_eq_d"] is True and rec[k]["dG_eq_Q"] is True
             and rec[k]["k_gate_constants"][0] == rec[k]["d_public"] for k in rec.keys()),
         "Lelli: index of Q = published d = first gate constant, every curve")
    nb.derived(g, "rhLelliCurves", len(rec), f_int, f"len({VF1} :: RE-L > reconstruction) (index_eq_d for all)")
    nu = ("RE-L", "noise_null_uniform_bits")
    for bits, nm in ((have["icLelliBitsLo"], "Lo"), (have["icLelliBitsHi"], "Hi")):
        k = str(bits)
        u = nb.num(g, f"rhLelliUnif{nm}", VF1, nu + (k, "P_direct_only"), f_fix(3), "uniform-bit pass rate per run")
        need(f"{100 * u:.0f}\\%" == nb_tex(nb, {"Lo": "bgLelliRipplePassLo", "Hi": "bgLelliRipplePassHi"}[nm]),
             "F1 Lelli pass rate rounds to the literature-check value")
        nb.num(g, f"rhLelliUnifNh{nm}", VF1, nu + (k, "n_times_h"), f_fix(4), "uniform: n x per-shot direct-hit rate")
        nb.num(g, f"rhLelliNoiselessNP{nm}", VF1, ("RE-L", "noiseless", f"mc_ch{k}_ripple", "n_P_direct_hit"),
               f_fix(4), "noiseless circuit: n x per-shot direct-hit rate (V-F1 estimator)")
        nb.num(g, f"rhLelliNoiselessSe{nm}", VF1, ("RE-L", "noiseless", f"mc_ch{k}_ripple", "se"), f_fix(4))
        nb.num(g, f"rhLelliShots{nm}", VF1, nu + (k, "shots"), f_int)
    runs6 = logs["challenge_6-multirun.txt"]
    n6 = len(runs6)
    s6 = sum(1 for i in range(n6) if runs6[i]["failed"] is False)
    nb.derived(g, "rhLelliCtlRuns", n6, f_int, f"len({VF1} :: RE-L > logs > challenge_6-multirun.txt)")
    nb.derived(g, "rhLelliCtlSucc", s6, f_int, "entries with failed = false")
    nb.num(g, "rhLelliCtlShots", VF1, nu + ("6ctl_8shots", "shots"), f_int)
    need(nb.get(VF1, nu + ("6ctl_8shots", "n")) == have["bgLelliOrderB"], "control group order = bgLelliOrderB")
    p6 = nb.num(g, "rhLelliCtlUnif", VF1, nu + ("6ctl_8shots", "P_success_direct_plus_pair_MC"), f_fix(3),
                "uniform-bit pass rate per control run (code-exact procedure)")
    tail = sum(math.comb(n6, x) * p6 ** x * (1 - p6) ** (n6 - x) for x in range(s6, n6 + 1))
    nb.derived(g, "rhLelliCtlTail", tail, f_fix(2), "binomial P(X >= rhLelliCtlSucc | rhLelliCtlRuns, rhLelliCtlUnif)")
    # TEYGU
    T_ = ("RE-TEYGU",)
    need(nb.get(RTE, ("code_findings", "circuit_uses_d_or_index")) is False
         and nb.get(RTE, ("data_availability", "raw_counts_published")) is False, "TEYGU: Q-only oracle, no counts")
    nb.num(g, "rhTeyguOrder", RTE, ("problem", "group_order"), f_int)
    mf = re.search(r"over F_(\d+)$", nb.get(RTE, ("problem", "curve")))
    need(mf, "TEYGU field")
    nb.derived(g, "rhTeyguField", int(mf.group(1)), f_int, f"parsed from {RTE} :: problem > curve")
    ks = nb.node(RTE)["problem"]["keys"]
    nb.derived(g, "rhTeyguKeys", len(ks), f_int, f"len({RTE} :: problem > keys)")
    nb.derived(g, "rhTeyguCertified", len(nb.node(RTE)["d_certified_keys_under_our_standard"]), f_int,
               f"len({RTE} :: d_certified_keys_under_our_standard)")
    pj6 = nb.num(g, "rhTeyguJointP", VF1B, T_ + ("p_joint_randomization",), f_sci(1))
    need(abs(pj6 * math.factorial(len(ks)) - 1) < 1e-9, "joint randomisation p = 1/6!")
    nb.derived(g, "rhTeyguPerms", math.factorial(len(ks)), f_int, "rhTeyguKeys factorial")
    kb = nb.node(VF1B)["RE-TEYGU"]["key_bounds_lp_max_theta"]
    need(nb.get(VF1B, T_ + ("key2_bound_below_log1e7",)) is True, "TEYGU key-2 bound below the threshold")
    kmin = min(kb.keys(), key=lambda k: kb[k])
    nb.derived(g, "rhTeyguWeakKey", int(kmin), f_int, f"argmin over {VF1B} :: RE-TEYGU > key_bounds_lp_max_theta")
    wb = nb.num(g, "rhTeyguWeakBound", VF1B, T_ + ("key_bounds_lp_max_theta", kmin), f_fix(2))
    need(wb < have["logThreshold"], "weakest TEYGU key bound below the rule-S threshold")
    pr_ = nb.node(VF1B)["RE-TEYGU"]["noise_pass_rates"]["uniform128"]["pass_rate_by_true_key"]
    pos = [pr_[k] for k in pr_.keys() if pr_[k] > 0]
    nb.derived(g, "rhTeyguUnifLo", min(pos), f_fix(3),
               f"min of positive {VF1B} :: RE-TEYGU > noise_pass_rates > uniform128 > pass_rate_by_true_key")
    nb.derived(g, "rhTeyguUnifHi", max(pos), f_fix(3), "max of the same")
    nb.derived(g, "rhTeyguUnifZeroKeys", sum(1 for k in pr_.keys() if pr_[k] == 0), f_int, "keys with pass rate 0")
    need(nb.get(VF1B, T_ + ("noise_pass_rates", "uniform128", "P_6of6_exact_product")) == 0, "6/6 never under uniform")
    nb.num(g, "rhTeyguUnifReps", VF1B, T_ + ("noise_pass_rates", "uniform128", "reps"), f_int)
    # geoAlpine (Aoki)
    rc = nb.node(VF1B)["RE-GEO"]["reconstruction"]
    need(all(rc[k]["first_constant_equals_d"] is True and rc[k]["dG_eq_Q"] is True for k in rc.keys()),
         "geoAlpine: first adder constant = d, every problem size")
    need(nb.get(RG, ("summary", "circuit_constants_contain_d_all_runs")) is True
         and str(nb.get(RG, ("summary", "upstream_statistics_read_expected_d"))).startswith("yes"),
         "geoAlpine: constants contain d in all runs; statistics read expected_d")
    nb.derived(g, "rhGeoRuns", len(nb.node(RG)["runs"]), f_int, f"len({RG} :: runs) (constants contain d in all)")
    ir = nb.node(VF1B)["RE-GEO"]["independence_and_rule_s"]["runs"]
    ibm = ["IBM-P1", "IBM-R1", "IBM-R2", "IBM-R3"]
    need(all(ir[k]["platform"] == "ibm_kingston" for k in ibm), "four IBM ibm_kingston runs")
    ps = [ir[k]["MI_full"][1] for k in ibm]
    nb.derived(g, "rhGeoIbmRuns", len(ibm), f_int, f"runs {', '.join(ibm)} of {VF1B} :: RE-GEO > independence_and_rule_s")
    nb.derived(g, "rhGeoIbmPLo", min(ps), f_fix(2),
               f"min over {VF1B} :: RE-GEO > independence_and_rule_s > runs > IBM-* > MI_full > [1]")
    nb.derived(g, "rhGeoIbmPHi", max(ps), f_fix(2), "max of the same")
    need(all(ir[k]["rule_A"]["frac_splits_certify_true"] == 0 and ir[k]["rule_B"]["frac_splits_certify_true"] == 0
             and ir[k]["rule_A"]["frac_splits_certify_other"] == 0 and ir[k]["rule_B"]["frac_splits_certify_other"] == 0
             for k in ibm), "no IBM run certifies any key")
    lr = ("RE-GEO", "large_runs_exact_law")
    nb.num(g, "rhGeoNineteenPA", VF1B, lr + ("19bit_t12", "true_key", "p"), f_fix(2))
    nb.num(g, "rhGeoNineteenPB", VF1B, lr + ("19bit_t14", "true_key", "p"), f_fix(2))
    nb.num(g, "rhGeoTwentyTwoP", VF1B, lr + ("22bit_t12", "true_key", "p"), f_fix(3))
    for nm, k in (("Nineteen", "19bit_t12"), ("TwentyTwo", "22bit_t12")):
        mb = re.fullmatch(r"(\d+)bit_t\d+", k)
        nb.derived(g, f"rhGeo{nm}Bits", int(mb.group(1)), f_int, f"parsed from key name {VF1B} :: {' > '.join(lr)} > {k}")
    sf = ("RE-GEO", "success_flag_uniform", "n7_t6_N1024")
    need(nb.get(VF1B, sf + ("success",)) == nb.get(VF1B, sf + ("reps",)), "n = 7 success flag always set")
    nb.num(g, "rhGeoFlagReps", VF1B, sf + ("reps",), f_int)
    fk = [k for k in nb.node(VF1B)["RE-GEO"]["success_flag_uniform"].keys() if k != "n7_t6_N1024"]
    need(len(fk) == 1, "one further success-flag setting")
    nb.num(g, "rhGeoFlagThirtyOne", VF1B, ("RE-GEO", "success_flag_uniform", fk[0], "rate"), f_fix(3))
    nb.derived(g, "rhGeoFlagOrder", int(re.match(r"n(\d+)_", fk[0]).group(1)), f_int,
               f"parsed from key name {VF1B} :: RE-GEO > success_flag_uniform > {fk[0]}")
    need(int(re.match(r"n(\d+)_", "n7_t6_N1024").group(1)) == have["bgAokiN"], "flag at order bgAokiN")
    nb.derived(g, "rhConfLevel", int(re.search(r"eta_up(\d+)_", "eta_up95_compiled").group(1)) / 100, f_pct(0),
               f"parsed from key name {VF1} :: RE-T > tests > * > eta_up95_compiled")
    th = ("RE-GEO", "null_pass_rates", "their_rule")
    u1 = [nb.get(VF1B, th + (k, "S1_LR", "rate")) for k in ("N1_N294", "N1_N512")]
    nb.derived(g, "rhGeoSOneUnifLo", min(u1), f_pct(1),
               f"min of {VF1B} :: RE-GEO > null_pass_rates > their_rule > N1_N294|N1_N512 > S1_LR > rate")
    nb.derived(g, "rhGeoSOneUnifHi", max(u1), f_pct(1), "max of the same")
    ck = "N4_N512_eps0.2"
    nb.num(g, "rhGeoSOneCopy", VF1B, th + (ck, "S1_LR", "rate"), f_pct(1), "key-free copy noise")
    nb.derived(g, "rhGeoCopyEps", float(re.search(r"eps([0-9.]+)$", ck).group(1)), lambda v: f"{v:g}",
               f"parsed from key name {VF1B} :: {' > '.join(th)} > {ck}")
    sm = nb.node(RG)["summary"]
    need(len(sm["certified_A_fullwidth"]) == 0 and len(sm["certified_B_index_posthoc"]) > 0,
         "emulator data: only the post-hoc analysis B certifies")
    rsb = ("RE-GEO", "null_pass_rates", "rule_s_B", ck)
    co = nb.get(VF1B, rsb + ("cert_other",))
    nb.derived(g, "rhGeoRuleSWrong", co / nb.get(VF1B, rsb + ("reps",)), f_pct(1),
               f"{VF1B} :: {' > '.join(rsb)} > cert_other / reps (our rule-S-type decision, wrong key)")
    nb.num(g, "rhGeoRuleSWrongProd", RG, ("summary", "rule_s_B_cert_rates_keyfree", ck), f_pct(1))

    # ---- (5) follow-up F1, part F-B: first frontier prediction ---------------
    FC, FS = F + "frontier_curves/results.json", F + "frontier_stats/results.json"
    need(vd["FR-C"] == "CONFIRMED" and vd["FR-S"] == "CONFIRMED", "V-F1 confirmed FR-C / FR-S (checked scope)")
    rows = nb.node(FC)["prediction"]["rows"]
    rs = sorted(int(k) for k in rows.keys())
    nb.derived(g, "rhFrRLo", rs[0], f_int, f"min key of {FC} :: prediction > rows")
    nb.derived(g, "rhFrRHi", rs[-1], f_int, f"max key of {FC} :: prediction > rows")
    nb.derived(g, "rhFrROrders", len(rs), f_int, f"number of keys of {FC} :: prediction > rows")
    need(rs[0] == have["numGroupOrder"], "frontier starts at our group order")

    def fits(r, sc_, bl):
        des = rows[str(r)]["designs"]
        return sorted(d_ for d_ in des.keys() if d_.startswith("H-direct-like")
                      and des[d_][sc_][bl]["budget_B_all_keys"]["fits"] is True)

    rmax = {}
    for sc_, scn in (("K-median", "Kmedian"), ("K-good", "Kgood")):
        for bl, bln in (("opt", "Opt"), ("cons", "Cons")):
            ok = [r for r in rs if fits(r, sc_, bl)]
            need(ok and ok == [r for r in rs if r <= max(ok)], f"frontier {sc_}/{bl}: fitting orders contiguous")
            rmax[(sc_, bl)] = max(ok)
            nb.derived(g, f"rhFrMax{scn}{bln}", max(ok), f_int,
                       f"largest r of {FC} :: prediction > rows > r > designs > H-direct-like* > {sc_} > {bl} > "
                       f"budget_B_all_keys > fits")
    ro = r"낙관 블록 가정이면 K-median에서 r ≤ (\d+), K-good에서 r ≤ (\d+)가 인증 후보다"
    rc_ = r"검증된 블록으로는 r = (\d+)\(측정 회로\)과 r = (\d+)\(K-good\)만"
    need((nb.rec.regex(REPF, ro, 1, int), nb.rec.regex(REPF, ro, 2, int))
         == (rmax[("K-median", "opt")], rmax[("K-good", "opt")])
         and nb.rec.regex(REPF, rc_, 1, int) == rmax[("K-median", "cons")]
         and nb.rec.regex(REPF, rc_, 2, int) == rmax[("K-good", "cons")], "frontier maxima = REPORT_F1.md")
    lim = {}
    for sc_, scn, bl, bln in (("K-median", "Kmedian", "opt", "Opt"), ("K-good", "Kgood", "opt", "Opt"),
                              ("K-good", "Kgood", "cons", "Cons")):
        r = rmax[(sc_, bl)]
        d_ = fits(r, sc_, bl)[0]
        e = ("prediction", "rows", str(r), "designs", d_, sc_, bl)
        lim[(sc_, bl)] = e
        nb.num(g, f"rhFr{scn}{bln}NNinety", FC, e + ("n90_methodB",), f_int, f"r = {r}, {d_}")
        nb.num(g, f"rhFr{scn}{bln}Sec", FC, e + ("budget_B_all_keys", "seconds"), f_int,
               "base R5 model, all keys and two KATs")
        nb.num(g, f"rhFr{scn}{bln}SecPess", FC, e + ("budget_B_all_keys_pess", "seconds"), f_int, "pessimistic model")
        nb.num(g, f"rhFr{scn}{bln}B", FC, e + ("B",), f_int, "CZ per block")
        if bl == "opt":
            need(d_ == "H-direct-like-(4,4)" and nb.get(FC, e + ("ma",)) == have["numMa"]
                 and nb.get(FC, e + ("mb",)) == have["numMb"], "opt limits use (numMa, numMb) stages (text)")
            bk = "breakeven_B_Hlike44_allkeys" if "(4,4)" in d_ else "breakeven_B_Hlike_allkeys"
            nb.num(g, f"rhFr{scn}{bln}BStar", FC, ("prediction", "rows", str(r), bk, sc_, "B_star"), f_int,
                   "break-even CZ per block (all keys, base budget)")
            need(nb.get(FC, e + ("methodB_extrapolated",)) is False, f"opt limit {sc_} not extrapolated")
        else:
            need(nb.get(FC, e + ("methodB_extrapolated",)) is True, "cons K-good limit is extrapolated (text says so)")
    need(nb.get(FC, lim[("K-good", "opt")] + ("budget_B_all_keys_pess", "fits")) is False
         and nb.get(FC, lim[("K-median", "opt")] + ("budget_B_all_keys_pess", "fits")) is True,
         "text: the K-good limit fits only the base budget; the K-median limit fits both")
    rk = str(rmax[("K-median", "opt")])
    hb = rows[rk]["designs"]["H-direct-like"]["K-median"]
    nb.derived(g, "rhFrConsBlockRatio", hb["cons"]["B"] / hb["opt"]["B"], f_fix(1),
               f"{FC} :: prediction > rows > {rk} > designs > H-direct-like > K-median > cons > B / opt > B")
    aa = nb.node(FS)["alpha_allocation"]
    i31 = _first(range(len(aa)), lambda i: aa[i]["r"] == rs[-1])
    i11 = _first(range(len(aa)), lambda i: aa[i]["r"] == have["numGroupOrder"])
    need(all(abs(aa[i]["A_per_key_bound"] - have["boundPerKey"]) < 1e-15 for i in range(len(aa)))
         and aa[i11]["A_alpha1"] == have["alphaOne"], "rule S-g: per-key bound for every r; r = 11 is v2")
    nb.num(g, "rhFrThrHi", FS, ("alpha_allocation", i31, "A_thr1_nats"), f_fix(3), f"pair threshold at r = {rs[-1]}")
    nb.num(g, "rhFrAlphaHi", FS, ("alpha_allocation", i31, "A_alpha1"), f_sci(2), f"alpha1 at r = {rs[-1]}")
    pw = nb.node(FS)["power"]
    af = [pw[k]["alpha_factor"] for k in pw.keys() if k.endswith(f"|{rs[-1]}")]
    nb.derived(g, "rhFrMultLo", min(af), f_fix(3), f"min over {FS} :: power > *|{rs[-1]} > alpha_factor")
    nb.derived(g, "rhFrMultHi", max(af), f_fix(3), "max of the same")

    # ---- consistency with the intro owner's macros for the same quantities ----
    for a, b in (("rhTippFiveIndepP", "icTippIndepPLo"), ("rhTippSixIndepP", "icTippIndepPHi"),
                 ("rhTippFiveEtaUp", "icTippEtaUpLo"), ("rhTippSixEtaUp", "icTippEtaUpHi"),
                 ("rhTippFiveBits", "icTippBitsLo"), ("rhTippSixBits", "icTippBitsHi"),
                 ("rhTeyguKeys", "icTeyguKeys"), ("rhTeyguCertified", "icTeyguCertified"),
                 ("rhTeyguJointP", "icTeyguJointP"), ("rhFrRHi", "icFrRMax"),
                 ("rhKfTargetsOnlyTrials", "icKfTargetOnlyCampaigns"),
                 ("rhKfTargetsOnlyFcKfg", "icKfTargetOnlyFalseCert"), ("rhKfTargetsOnlyEps", "icKfTargetOnlyEps")):
        ta, tb = nb_tex(nb, a), nb_tex(nb, b)
        need(tb is None or ta == tb, f"{a} = {b} ({ta} vs {tb})")


# ---- (2) extra parallel-judge numbers, gated with the M4H verdict ------------
def _m4h_par_list(c, key, pat):
    """(match, source) of the first string in V_EVAL3_PAR :: key (a list of strings) matching pat."""
    lst = c.nb.get(V_EVAL3_PAR, (key,))
    for i in range(len(lst)):
        m = re.search(pat, lst[i])
        if m:
            return m, f"{V_EVAL3_PAR} :: {key} > {i} :: regex /{pat}/"
    raise ValueError(f"pattern not found in parallel judge {key}: {pat!r}")


@m4h_spec("MfourHRhParHOneMutations", "parallel judge H1: mutated blocks rejected (all tested)", f_int)
def _m4h_rh_h1m(c):
    pat = r"mutations (\d[\d,]*)/(\d[\d,]*) rejected"
    a, src = _m4h_par(c, "H1", pat, 1, int)
    m4h_need(a == _m4h_par(c, "H1", pat, 2, int)[0], "all mutations rejected (parallel judge)")
    return a, src


@m4h_spec("MfourHRhParHOneTvd", "parallel judge H1: max noiseless TVD incl. QASM3 re-parse", f_sci(1))
def _m4h_rh_h1t(c):
    v, src = _m4h_par(c, "H1", r"noiseless max TVD ([0-9.]+e-\d+)")
    m4h_need(v <= c.have["critCtvd"], "<= critCtvd")
    return v, src


@m4h_spec("MfourHRhParHTwoPins", "parallel judge H2: pinned sha256 values of rev 1 that match (all)", f_int)
def _m4h_rh_h2p(c):
    pat = r"pins rev1 (\d+)/(\d+)"
    a, src = _m4h_par(c, "H2", pat, 1, int)
    m4h_need(a == _m4h_par(c, "H2", pat, 2, int)[0], "all pins match")
    return a, src


@m4h_spec("MfourHRhParHTwoTamper", "parallel judge H2: tamper cases behaving as expected (all)", f_int)
def _m4h_rh_h2t(c):
    pat = r"tamper (\d+)/(\d+) as expected"
    a, src = _m4h_par(c, "H2", pat, 1, int)
    m4h_need(a == _m4h_par(c, "H2", pat, 2, int)[0], "all tamper cases")
    return a, src


@m4h_spec("MfourHRhParHTwoLeakFiles", "parallel judge H2: files in the leak search (0 LEAK)", f_int)
def _m4h_rh_h2l(c):
    pat = r"leak search ([\d,]+) files: (\d+) LEAK"
    v, src = _m4h_par(c, "H2", pat, 1, int)
    m4h_need(_m4h_par(c, "H2", pat, 2, int)[0] == 0, "0 LEAK")
    return v, src


@m4h_spec("MfourHRhParHSixRuns", "parallel judge H6: audited analyst runs in empty directories (0 violations)", f_int)
def _m4h_rh_h6(c):
    pat = r"(\d+)/(\d+) audited runs in empty dirs with (\d+) violations"
    a, src = _m4h_par(c, "H6", pat, 1, int)
    m4h_need(a == _m4h_par(c, "H6", pat, 2, int)[0] and _m4h_par(c, "H6", pat, 3, int)[0] == 0, "all runs clean")
    return a, src


@m4h_spec("MfourHRhParCliffFactor", "parallel judge H3 (report only): degradation factor between x1.5 and x2",
          _m4h_g)
def _m4h_rh_cf(c):
    return _m4h_par(c, "H3", r"x(\d\.\d+) (0\.\d+) \(rev1\)", 1)


@m4h_spec("MfourHRhParCliffP", "parallel judge H3 (report only): P(success) at that factor, rev 1", f_fix(4))
def _m4h_rh_cp(c):
    return _m4h_par(c, "H3", r"x(\d\.\d+) (0\.\d+) \(rev1\)", 2)


@m4h_spec("MfourHRhParCliffMargin", "parallel judge: smallest correct-key pair-test margin at x1.5 (nats)",
          f_fix(2))
def _m4h_rh_cm(c):
    m, src = _m4h_par_list(c, "open_issues", r"min correct-key pair margin at x1\.5 ([0-9.]+) nats")
    return float(m.group(1)), src


_RH_REV0 = r"Job-B-only stage-constant errors \((\d[\d,]*)/(\d[\d,]*) total incl\. swap\)"


@m4h_spec("MfourHRhParRevZeroFc", "parallel judge H8: false certifications that the rev-0 replica rule let "
          "through (Job-B-only swap and stage-constant errors)", f_int)
def _m4h_rh_rzf(c):
    m, src = _m4h_par_list(c, "disagreements", _RH_REV0)
    return int(m.group(1).replace(",", "")), src + " group 1"


@m4h_spec("MfourHRhParRevZeroTrials", "parallel judge H8: campaigns in that rev-0 comparison", f_int)
def _m4h_rh_rzt(c):
    m, src = _m4h_par_list(c, "disagreements", _RH_REV0)
    return int(m.group(2).replace(",", "")), src + " group 2"


_build_paper_before_results_hw_v03 = build_paper


def build_paper(nb: Numbers):  # noqa: F811 -- chained wrapper (see block comment above)
    _build_paper_before_results_hw_v03(nb)
    build_results_hw_v03(nb)


# ===========================================================================
# v0.3 block -- owner: sections/appendix.tex (Appendices on M4H deciding numbers, the data
# sources of the F1 re-evaluation, Figures fig8_reeval and fig9_kfgap).  Added 2026-12-07.
# Prefix "apx", group "appendix-v0.3".  Not gated: nothing here is an M4H result (the M4H table
# of the appendix uses the gated MfourH* macros of the core binding).  Sources, all read-only:
#  (1) follow-up F1, part F-A: r8_followup/reeval_*/results.json (producers), verification_f1 and
#      verification_f1b (verifiers; printed values are the verifier's where it recomputed them,
#      the REPORT_F1.md rule), DATA_SOURCES.md and REPORT_F1.md (pinned commits, file counts, date).
#      Only facts about the public claims are read; no key of a public experiment is printed.
#  (2) key-free dependence of the frozen campaign v4 rev 1: kf_gap/mitigation (m3_combine.json and
#      RESULTS.md), kf_gap/check/results.json, verification/v_proof2/results.json, and decision
#      H-D6 in MILESTONE_H.md.  Campaign v4.1 (w13_campaign_v4_1, verification/v_eval4) is NOT read.
#  (3) consistency checks only: the H1/H4/H5 thresholds written in MILESTONE_H.md must equal the
#      existing macros the appendix table uses for them (critCtvd, critElimitS, critFbound).
# Must stay above the __main__ guard.
# ===========================================================================

def build_appendix_v03(nb: Numbers):
    g = "appendix-v0.3"
    have = {it["name"]: it["value"] for it in nb.items}
    F1 = "r8_followup/"
    VF1, VF1B = F1 + "verification_f1/results.json", F1 + "verification_f1b/results.json"
    RET, REL = F1 + "reeval_tippeconnic/results.json", F1 + "reeval_lelli/results.json"
    RETG, REG = F1 + "reeval_teygu/results.json", F1 + "reeval_geoalpine/results.json"
    DS, REP = F1 + "DATA_SOURCES.md", F1 + "REPORT_F1.md"
    R = "r6_m4_redesign/"
    MSH = R + "MILESTONE_H.md"
    M3, MRES = R + "kf_gap/mitigation/out/m3_combine.json", R + "kf_gap/mitigation/RESULTS.md"
    CHK, VP2 = R + "kf_gap/check/results.json", R + "verification/v_proof2/results.json"

    def need(cond, msg):
        if not cond:
            raise SystemExit(f"appendix-v0.3 block: {msg}")

    def short(sha):
        need(isinstance(sha, str) and re.fullmatch(r"[0-9a-f]{40}", sha) is not None, f"not a commit hash: {sha!r}")
        return sha[:8]

    # ---- (3) thresholds of MILESTONE_H.md = macros used in the appendix M4H table ----
    need(float(nb.rec.regex(MSH, r"무잡음 TVD ≤ (1e-\d+)", 1, cast=str)) == have["critCtvd"], "H1 TVD threshold")
    need(nb.rec.regex(MSH, r"max_execution_time의 합이 (\d+) s 이하", 1, cast=int) == have["critElimitS"],
         "H4 budget")
    need(float(nb.rec.regex(MSH, r"분석적 상한 ≤ (1e-\d+)", 1, cast=str)) == have["critFbound"], "H5 bound")

    # ---- (1) data sources of the re-evaluation ----
    vf1, vf1b = nb.node(VF1), nb.node(VF1B)
    need(all(vf1["verdicts"][k] == "CONFIRMED" for k in ("RE-T", "RE-L")), "V-F1 did not confirm RE-T and RE-L")
    need(vf1b["RE-TEYGU"]["verdict"] == "CONFIRMED" and vf1b["RE-GEO"]["verdict"] == "CONFIRMED",
         "V-F1b did not confirm RE-TEYGU and RE-GEO")
    nb.regex(g, "apxFOneDate", REP, r"작성일: (\d{4}-\d{2}-\d{2})", lambda v: tex_escape(str(v)), 1, str)
    tc = nb.rec.regex(DS, r"Qwork\.github\.io, 고정 커밋 `([0-9a-f]{40})`", 1, cast=str)
    nb.add(g, "apxTippCommit", tc, lambda v: short(v),
           f"{DS} :: regex /Qwork\\.github\\.io, 고정 커밋 `([0-9a-f]{{40}})`/ group 1 (first 8 hex digits)",
           "pinned commit of the Tippeconnic repository")
    n5 = nb.num(g, "apxTippFiveShots", RET, ("eta_upper_bounds_approx", "5bit_s23", "N"), f_int,
                "shots of the 5-bit run (counts, no shot order)")
    need(nb.get(VF1, ("RE-T", "parse_and_printed_counts", "5bit", "total")) == n5, "5-bit shots: V-F1 = RE-T")
    nctl = len(nb.get(RET, ("supplementary_not_preregistered", "authors_control_runs")).keys())
    need(nctl == len(nb.get(VF1, ("RE-T", "controls")).keys()), "control runs: V-F1 = RE-T")
    nb.derived(g, "apxTippControls", nctl, f_int,
               f"len({RET} :: supplementary_not_preregistered > authors_control_runs) (= len({VF1} :: RE-T > controls))")
    need(nb.get(VF1, ("RE-T", "bitarray_equals_counts")) is True, "6-bit BitArray does not match the counts")
    nb.num(g, "apxTippSixShots", VF1, ("RE-T", "parse_and_printed_counts", "6bit", "total"), f_int,
           "per-shot BitArray rows of the 6-bit run (row order kept)")
    lc = nb.get(REL, ("meta", "source_commit"))
    nb.add(g, "apxLelliCommit", lc, lambda v: short(v), f"{REL} :: meta > source_commit (first 8 hex digits)",
           "pinned commit of the Lelli repository")
    need(lc.startswith(nb.rec.regex(DS, r"고정 커밋: ([0-9a-f]{40}) \(main, 2026-04", 1, cast=str)[:8]),
         "Lelli commit: results.json = DATA_SOURCES.md")
    logs = nb.node(VF1)["RE-L"]["logs"]
    need(nb.get(REL, ("data_availability", "per_shot_data_published")) is False, "Lelli shot data now published")
    nb.derived(g, "apxLelliLogs", len(logs.keys()), f_int, f"len({VF1} :: RE-L > logs) (console log files)")
    nb.derived(g, "apxLelliRuns", sum(len(v) for v in logs.values()), f_int,
               f"sum of list lengths in {VF1} :: RE-L > logs (runs recorded in the logs)")
    yc = nb.get(RETG, ("source", "commit"))
    nb.add(g, "apxTeyguCommit", yc, lambda v: short(v), f"{RETG} :: source > commit (first 8 hex digits)",
           "pinned commit of the TEYGU repository")
    need(nb.get(RETG, ("data_availability", "raw_counts_published")) is False, "TEYGU counts now published")
    need(nb.get(RETG, ("code_findings", "circuit_uses_d_or_index")) is False, "TEYGU circuit constants changed")
    nb.derived(g, "apxTeyguCircuits", len(nb.get(VF1B, ("RE-TEYGU", "ideal_single_shot_hit_rate")).keys()), f_int,
               f"len({VF1B} :: RE-TEYGU > ideal_single_shot_hit_rate) (circuits, one per key)")
    gc = nb.get(REG, ("source", "commit"))
    nb.add(g, "apxGeoCommit", gc, lambda v: short(v), f"{REG} :: source > commit (first 8 hex digits)",
           "pinned commit of the geoAlpine repository")
    need(nb.get(REG, ("summary", "circuit_constants_contain_d_all_runs")) is True, "geoAlpine constants changed")
    ncf = nb.regex(g, "apxGeoCountsFiles", DS, r"data (\d+)개 [0-9,]+ B", f_int, 1, int)
    need(nb.rec.regex(REP, r"counts JSON (\d+)개", 1, cast=int) == ncf, "geoAlpine counts files: REPORT = DATA_SOURCES")
    need(nb.get(RET, ("problem_reconstruction", "5bit", "ideal_mass_on_cells_decoding_to_7")) == 0
         and nb.get(RET, ("problem_reconstruction", "6bit", "ideal_mass_on_odd_b")) == 0,
         "Tippeconnic noiseless probability of the claimed key is no longer 0")

    # ---- (1b) numbers of the Figure fig8_reeval caption (verifier values) ----
    t5, t6 = ("RE-T", "tests", "5bit"), ("RE-T", "tests", "6bit")
    nb.num(g, "apxTippFivePassUnif", VF1, t5 + ("null_uniform_pass_claimed",), f_fix(3),
           "Tippeconnic 5-bit top-100 criterion, uniform outcomes (V-F1)")
    nb.num(g, "apxTippSixPassUnif", VF1, t6 + ("null_uniform_pass_claimed",), f_fix(3),
           "Tippeconnic 6-bit top-100 criterion, uniform outcomes (V-F1)")
    nb.num(g, "apxTippFivePerm", VF1, t5 + ("perm_p",), f_fix(3), "5-bit independence permutation p (V-F1)")
    nb.num(g, "apxTippSixPerm", VF1, t6 + ("perm_p",), f_fix(3), "6-bit independence permutation p (V-F1)")
    nb.num(g, "apxTippFiveEta", VF1, t5 + ("eta_up95_compiled",), f_fix(4), "5-bit signal fraction, 95% upper bound")
    nb.num(g, "apxTippSixEta", VF1, t6 + ("eta_up95_compiled",), f_fix(4), "6-bit signal fraction, 95% upper bound")
    nbits = ("RE-L", "noise_null_uniform_bits")
    pl = nb.num(g, "apxLelliPassSeventeen", VF1, nbits + ("17", "P_direct_only"), f_fix(3),
                "Lelli 17-bit run, success on uniform bits (V-F1)")
    ph = nb.num(g, "apxLelliPassTen", VF1, nbits + ("10", "P_success_direct_plus_pair_MC"), f_fix(3),
                "Lelli 10-bit run, success on uniform bits (V-F1 Monte Carlo)")
    small = []
    for k in nb.node(VF1)["RE-L"]["noise_null_uniform_bits"].keys():
        if k[:1].isdigit() and "ctl" not in k and int("".join(c for c in k if c.isdigit())) <= 9:
            e = nb.get(VF1, nbits + (k,))
            small.append(e["P_success_direct_plus_pair_MC"] if "P_success_direct_plus_pair_MC" in e
                         else e["P_direct_only"])
    sm = min(small)
    nb.derived(g, "apxLelliPassSmallRuns", math.floor(sm * 1e4) / 1e4, f_fix(4),
               f"floor to 4 decimals of min over the 4- to 9-bit runs of {VF1} :: RE-L > noise_null_uniform_bits > "
               f"* > P_success_direct_plus_pair_MC (else P_direct_only, a lower bound)")
    nb.derived(g, "apxLelliSmallRuns", len(small), f_int, f"number of 4- to 9-bit runs in {VF1} :: RE-L")
    nb.num(g, "apxTeyguRandP", VF1B, ("RE-TEYGU", "p_joint_randomization"), f_sci(1),
           "TEYGU: best distribution-free p-value from published summaries (key randomisation, all circuits)")
    need(nb.get(VF1B, ("RE-TEYGU", "noise_pass_rates", "uniform128", "P_6of6_exact_product")) == 0,
         "TEYGU all-correct probability on uniform outcomes is no longer exactly 0")
    sf = ("RE-GEO", "success_flag_uniform")
    need(nb.get(VF1B, sf + ("n7_t6_N1024", "success")) == nb.get(VF1B, sf + ("n7_t6_N1024", "reps")),
         "geoAlpine order-7 flag no longer always passes")
    p31 = nb.num(g, "apxGeoFlagThirtyOne", VF1B, sf + ("n31_t8_N1024", "rate"), f_fix(3),
                 "geoAlpine success flag, group order 31, uniform outcomes (V-F1b)")
    lo_ = min(nb.get(VF1, t5 + ("null_uniform_pass_claimed",)), nb.get(VF1, t6 + ("null_uniform_pass_claimed",)),
              pl, ph, nb.get(VF1, nbits + ("16", "P_direct_only")), p31)
    hi_ = max(nb.get(VF1, t5 + ("null_uniform_pass_claimed",)), nb.get(VF1, t6 + ("null_uniform_pass_claimed",)),
              pl, ph, nb.get(VF1, nbits + ("16", "P_direct_only")), p31)
    need(lo_ == pl and hi_ == ph, "range of run-level pass rates no longer spans Lelli 17-bit .. Lelli 10-bit; "
         "rename the caption macros")
    tr = ("RE-GEO", "null_pass_rates", "their_rule")
    s1 = [nb.get(VF1B, tr + (k, "S1_LR", "rate")) for k in ("N1_N294", "N1_N512")]
    nb.derived(g, "apxGeoSOneUnifLo", min(s1), f_fix(3), f"min over N1_N294, N1_N512 of {VF1B} :: RE-GEO > "
               "null_pass_rates > their_rule > * > S1_LR > rate (preregistered S1, uniform outcomes)")
    nb.derived(g, "apxGeoSOneUnifHi", max(s1), f_fix(3), "max of the same two values")
    cp = "N4_N512_eps0.2"
    nb.num(g, "apxGeoSOneCopy", VF1B, tr + (cp, "S1_LR", "rate"), f_fix(3),
           "geoAlpine preregistered S1 under key-free common-mode copy noise (V-F1b)")
    mm = re.fullmatch(r"N4_N(\d+)_eps([0-9.]+)", cp)
    nb.derived(g, "apxGeoCopyShots", int(mm.group(1)), f_int, f"parsed from key name {VF1B} :: ... > {cp}")
    nb.derived(g, "apxGeoCopyEps", float(mm.group(2)), lambda v: f"{v:g}", f"parsed from key name {VF1B} :: ... > {cp}")
    rsb = nb.node(VF1B)["RE-GEO"]["null_pass_rates"]["rule_s_B"][cp]
    nb.derived(g, "apxGeoRuleSCopy", rsb["cert_other"] / rsb["reps"], f_fix(3),
               f"{VF1B} :: RE-GEO > null_pass_rates > rule_s_B > {cp} > cert_other / reps (wrong key certified)")
    nb.num(g, "apxGeoRuleSCopyProd", REG, ("null_passrates", "rule_s_index", cp, "certified_other", "rate"), f_fix(3),
           "same quantity, producer RE-GEO")
    kp = [nb.get(VF1B, ("RE-GEO", "independence_and_rule_s", "runs", k, "MI_full", 1))
          for k in ("IBM-P1", "IBM-R1", "IBM-R2", "IBM-R3")]
    nb.derived(g, "apxGeoKingPLo", min(kp), f_fix(2), f"min of {VF1B} :: RE-GEO > independence_and_rule_s > runs > "
               "IBM-P1|R1|R2|R3 > MI_full > [1] (ibm_kingston, order 7, permutation p)")
    nb.derived(g, "apxGeoKingPHi", max(kp), f_fix(2), "max of the same four values")
    bp = [nb.get(VF1B, ("RE-GEO", "large_runs_exact_law", k, "true_key", "p")) for k in ("19bit_t12", "19bit_t14",
                                                                                        "22bit_t12")]
    nb.derived(g, "apxGeoBigPLo", min(bp), f_fix(3), f"min of {VF1B} :: RE-GEO > large_runs_exact_law > "
               "19bit_t12|19bit_t14|22bit_t12 > true_key > p (true-key-aligned tests)")
    nb.derived(g, "apxGeoBigPHi", max(bp), f_fix(3), "max of the same three values")

    # labels parsed from evidence key names (bit sizes, top-K, confidence level, TVD quantile)
    bits = sorted(int(m.group(1)) for k in nb.node(VF1)["RE-T"]["tests"].keys()
                  for m in [re.fullmatch(r"(\d+)bit", k)] if m)
    need(len(bits) == 2, "expected two Tippeconnic experiments in V-F1")
    nb.derived(g, "apxTippBitsLo", bits[0], f_int, f"parsed from key names {VF1} :: RE-T > tests > *bit")
    nb.derived(g, "apxTippBitsHi", bits[1], f_int, f"parsed from key names {VF1} :: RE-T > tests > *bit")
    topk = [int(m.group(1)) for k in nb.node(RET)["5bit"].keys() for m in [re.fullmatch(r"top(\d+)_observed", k)] if m]
    need(len(topk) == 1, "expected one top-K key in RE-T")
    nb.derived(g, "apxTippTopK", topk[0], f_int, f"parsed from key name {RET} :: 5bit > top*_observed")
    V3 = R + "verification/v_eval3/results.json"
    wl = [int(m.group(1)) for k in nb.node(V3)["H3"]["scenarios"]["K-median"].keys()
          for m in [re.fullmatch(r"wilson(\d+)", k)] if m]
    need(len(wl) == 1, "expected one Wilson key in V-eval3 H3")
    nb.derived(g, "apxConfLevel", wl[0] / 100, f_pct(0),
               f"parsed from key name {V3} :: H3 > scenarios > K-median > wilson*")
    qk = [int(m.group(1)) for k in nb.node(V3)["H7"].keys()
          for m in [re.fullmatch(r"runs_tvd_above_multinomial_q(\d+)", k)] if m]
    need(len(qk) == 1, "expected one multinomial-quantile key in V-eval3 H7")
    nb.derived(g, "apxTvdQuantile", qk[0] / 100, f_pct(0),
               f"parsed from key name {V3} :: H7 > runs_tvd_above_multinomial_q*")

    # ---- (2) key-free dependence (Figure fig9_kfgap) ----
    need(nb.get(VP2, ("verdict", "line")) == "F-analytic-v4: PROVED", "V-proof2 verdict is not PROVED")
    nb.num(g, "apxKfCampBound", VP2, ("verdict", "campaign_bound_10_targets"), f_sci(1),
           "analytic campaign bound (10 targets), classes (i)/(ii) only, V-proof2")
    pat3 = r"## 3\. 우리 설계에서 F1b의 재현 \(N = ([0-9,]+), (K-[a-z]+)\)"
    nmit = nb.rec.regex(MRES, pat3, 1, cast=int)
    need(nmit == have["vFourTargetShots"], "kf_gap mitigation N differs from the registered target shots")
    need(nb.rec.regex(MRES, pat3, 2, cast=str) == "K-median", "kf_gap mitigation table is not K-median")
    nb.regex(g, "apxKfTablesPerPub", MRES, r"스트레스: 회로마다 ([0-9,]+)표", f_int, 1, int)
    akf = nb.regex(g, "apxKfAlphaKF", MSH, r"α_KF = (1e-\d+)", f_sci(0), 1, float)
    need(re.search(r"\*\*채택하지 않음:\*\* 프레임 일관성", nb.rec.text(MSH)) is not None,
         "decision H-D6 no longer records that the frame check was not adopted")
    cfg = nb.node(M3)["configs"]
    for c, kats, kf in (("v4", [2, 3], "frozen"), ("v4_noKAT", [], "frozen"), ("b_KFG_a1e-3", [2, 3], ["kfg", akf])):
        got = cfg[c].raw()
        need(list(got["kats"]) == kats and got["kf"] == kf, f"mitigation config {c} changed")
    tab = nb.node(M3)["table"]
    fc = {c: [r["campaign_fc"] for r in tab[c] if r["family"] == "N1"] for c in ("v4", "v4_noKAT", "b_KFG_a1e-3")}
    need(max(fc["v4"]) == 0 and max(fc["b_KFG_a1e-3"]) == 0, "copy noise: v4 or v4 + KF-G now reports false certs")
    nb.derived(g, "apxKfNoKatMax", max(fc["v4_noKAT"]), f_fix(3),
               f"max over eps of {M3} :: table > v4_noKAT > [family N1] > campaign_fc (no KAT gate, copy noise)")
    c1 = nb.node(CHK)["c1_protocol"]
    mkeys = [k for k in c1.keys() if k.startswith("K-median|map2_8|")]
    worst_m = max(mkeys, key=lambda k: c1[k]["configs"]["v4"]["fc"] / c1[k]["T"])
    need(all(c1[k]["configs"]["v4+KFG"]["fc"] == 0 for k in mkeys), "map v<-2u+8: v4 + KF-G now leaks")
    nb.derived(g, "apxKfMapEps", float(worst_m.split("|")[2]), lambda v: f"{v:g}",
               f"eps of argmax over {CHK} :: c1_protocol > K-median|map2_8|* of configs > v4 > fc / T")
    nb.derived(g, "apxKfMapFc", c1[worst_m]["configs"]["v4"]["fc"], f_int, f"{CHK} :: c1_protocol > {worst_m} > "
               "configs > v4 > fc")
    nb.derived(g, "apxKfMapTrials", c1[worst_m]["T"], f_int, f"{CHK} :: c1_protocol > {worst_m} > T")
    wk = "K-good|copy_mul10|0.4725"
    w = c1[wk]
    need(w["configs"]["v4+KFG"]["fc"] == 0, "worst cell: v4 + KF-G now leaks")
    need(all(c1[k]["configs"]["v4"]["fc"] / c1[k]["T"] <= w["configs"]["v4"]["fc_rate"]
             for k in c1.keys() if len(k.split("|")) == 3),   # common-mode cells (targets-only control excluded)
         "the K-good copy_mul10 cell is no longer the worst common-mode frozen-v4 cell of the check")
    nb.derived(g, "apxKfWorstEps", float(wk.split("|")[2]), lambda v: f"{v:g}", f"parsed from key {CHK} :: c1_protocol > {wk}")
    nb.derived(g, "apxKfWorstFc", w["configs"]["v4"]["fc"], f_int, f"{CHK} :: c1_protocol > {wk} > configs > v4 > fc")
    nb.derived(g, "apxKfWorstTrials", w["T"], f_int, f"{CHK} :: c1_protocol > {wk} > T")
    nb.derived(g, "apxKfWorstPct", w["configs"]["v4"]["fc_rate"], f_pct(2),
               f"{CHK} :: c1_protocol > {wk} > configs > v4 > fc_rate")
    c3 = nb.node(CHK)["c3_counter"]
    tk = sorted((k for k in c3.keys() if k.startswith("copy_tgt_only|K-median|") and len(k.split("|")) == 3),
                key=lambda k: float(k.split("|")[2]))
    need(all(c3[k]["configs"]["v4+KFG"]["fc"] == c3[k]["T"] for k in tk), "target-only copy no longer always leaks")
    nb.derived(g, "apxKfTgtEps", float(tk[0].split("|")[2]), lambda v: f"{v:g}", f"smallest eps of {CHK} :: "
               "c3_counter > copy_tgt_only|K-median|*")
    nb.derived(g, "apxKfTgtFc", c3[tk[0]]["configs"]["v4+KFG"]["fc"], f_int, f"{CHK} :: c3_counter > {tk[0]} > "
               "configs > v4+KFG > fc")
    nb.derived(g, "apxKfTgtTrials", c3[tk[0]]["T"], f_int, f"{CHK} :: c3_counter > {tk[0]} > T")
    ck = [k for k in c3.keys() if k.startswith("vneg_circuits_noKAT|K-median|") and len(k.split("|")) == 3]
    worst_c2 = max(ck, key=lambda k: c3[k]["configs"]["frames_only_alarm"]["fc"] / c3[k]["T"])
    nb.derived(g, "apxKfCTwoEps", float(worst_c2.split("|")[2]), lambda v: f"{v:g}",
               f"eps of argmax over {CHK} :: c3_counter > vneg_circuits_noKAT|K-median|* of frames_only_alarm fc/T")
    nb.derived(g, "apxKfCTwoFramePct", c3[worst_c2]["configs"]["frames_only_alarm"]["fc"] / c3[worst_c2]["T"],
               f_pct(1), f"{CHK} :: c3_counter > {worst_c2} > configs > frames_only_alarm > fc / T (not adopted)")
    # v0.4: the placeholder apxVFourOnePending was replaced by the gated vfo macros (v0.4 block)


_build_paper_before_appendix_v03 = build_paper


def build_paper(nb: Numbers):  # noqa: F811 -- chained wrapper (see block comment above)
    _build_paper_before_appendix_v03(nb)
    build_appendix_v03(nb)


# ===========================================================================
# v0.3 block -- owner: consistency pass over all sections (no new macros).  Added 2026-12-07.
# The v0.3 section owners again defined their own macros for quantities that other sections also
# print (prefixes ic, rh, lc, apx and the M4H names).  The v0.2 consistency block runs before the
# v0.3 blocks are chained, and add_m4h() runs after build_paper(), so neither covered them.  This
# block adds three checks; any failure stops the build:
#   SYNONYM_MACROS_V03 -- macros that must print identically (same quantity, same format);
#   NUMERIC_AGREE_V03  -- the same quantity printed in different formats or precisions (e.g.
#                         "36.5\%" and "0.365", "2.191" and "2.19"): the printed numbers must agree
#                         within half a unit in the last printed digit of the less precise one;
#   M4H_SYNONYMS_V03   -- as SYNONYM_MACROS_V03 / NUMERIC_AGREE_V03 but involving M4H macros;
#                         checked (by a wrapper of add_m4h) only when the M4H macros are filled,
#                         because placeholders legitimately differ from the registration values.
# Groups list only quantities that the sections print as the same thing; values that are equal by
# coincidence (e.g. a group order and a count of candidate keys) are not grouped.
# ===========================================================================
SYNONYM_MACROS_V03 = [
    # follow-up F1, part F-A (introduction / results / appendix / background)
    ("icTippIndepPLo", "rhTippFiveIndepP", "apxTippFivePerm"),
    ("icTippIndepPHi", "rhTippSixIndepP", "apxTippSixPerm"),
    ("icTippEtaUpLo", "rhTippFiveEtaUp", "apxTippFiveEta"),
    ("icTippEtaUpHi", "rhTippSixEtaUp", "apxTippSixEta"),
    ("icTippCritPassLo", "rhTippFiveKeysPass"), ("icTippCritPassHi", "rhTippSixKeysPass"),
    ("icTippBitsLo", "rhTippFiveBits", "apxTippBitsLo"),
    ("icTippBitsHi", "rhTippSixBits", "apxTippBitsHi"),
    ("rhTippFiveShots", "apxTippFiveShots"), ("rhTippSixShots", "apxTippSixShots"),
    ("icTippTopK", "apxTippTopK"),
    ("rhTippFiveUnifPass", "apxTippFivePassUnif"),
    ("icTeyguJointP", "rhTeyguJointP", "apxTeyguRandP"),
    ("icTeyguCertified", "rhTeyguCertified"), ("icTeyguKeys", "rhTeyguKeys", "bgTeyguKeys"),
    ("rhTeyguOrder", "bgTeyguOrder"), ("rhTeyguField", "bgTeyguField"),
    ("rhLelliLogs", "apxLelliLogs"), ("rhLelliRuns", "apxLelliRuns"),
    ("rhGeoCopyEps", "apxGeoCopyEps"), ("rhGeoFlagThirtyOne", "apxGeoFlagThirtyOne"),
    ("rhGeoIbmPLo", "apxGeoKingPLo"), ("rhGeoIbmPHi", "apxGeoKingPHi"),
    # follow-up F1, part F-B and the generalised rule S
    ("icFrRMax", "lcGenRMax", "rhFrRHi"), ("lcGenThrRMax", "rhFrThrHi"), ("lcGenBeta", "boundPerKey"),
    # campaign v4 registration and the key-free dependence study (hardware / limitations /
    # introduction / appendix)
    ("lcKfCampaignSha", "rhRevOneSha"), ("lcKfNT", "vFourTargetShots", "numHDirectFixedNT"),
    ("rhKfWorstFc", "lcKfWorstFc", "apxKfWorstFc"),
    ("rhKfWorstTrials", "lcKfWorstTrials", "apxKfWorstTrials"),
    ("rhKfWorstPct", "lcKfWorstRate", "apxKfWorstPct"),
    ("rhKfWorstEps", "lcKfWorstEps", "apxKfWorstEps"),
    ("rhKfWorstKatShare", "lcKfWorstKatFire"), ("rhKfWorstKfShare", "lcKfWorstKfFire"),
    ("rhKfWorstNoKat", "lcKfWorstNoKat"), ("rhKfPhysLaws", "lcKfPhysLaws"),
    ("rhKfCopyKfTrials", "lcKfCopyTrials"), ("rhKfCopyKfAlarm", "lcKfCopyKfAlarms"),
    ("rhKfPhysUpper", "lcKfPhysMapsUpper"),
    ("rhKfgAlpha", "lcVfoAlphaKF", "apxKfAlphaKF"),
    ("rhKfgHonestSettings", "lcVfoKfgHonestSettings"),
    ("rhKfgHonestTables", "lcVfoKfgHonestTables"), ("rhKfgHonestAlarms", "lcVfoKfgHonestAlarms"),
    ("rhPreJobShots", "lcVfoCalShots"), ("rhPreJobLeak", "lcVfoLeakMax"),
    ("rhPreJobNonQndLo", "lcVfoNqZero"), ("rhPreJobNonQndHi", "lcVfoNqOne"),
    ("rhKfTargetsOnlyTrials", "lcVfoTgtKfgTrials", "icKfTargetOnlyCampaigns"),
    ("rhKfTargetsOnlyFcKfg", "lcVfoTgtKfgFc", "icKfTargetOnlyFalseCert"),
    ("rhKfTargetsOnlyEps", "icKfTargetOnlyEps", "apxKfTgtEps"),
    ("rhKfCStarFrames", "lcVfoBreakEvenFrame"), ("rhKfPessDelta", "lcVfoFramePessS"),
    ("rhKfCTwoPct", "lcVfoCTwoRec", "apxKfCTwoFramePct"), ("rhKfCThreePct", "lcVfoCThreeRec"),
]

NUMERIC_AGREE_V03 = [
    ("rhCStar", "rhKfCStarVFour", "lcVfoBreakEvenVFour"),         # 2.191 / 2.19 (per-shot break-even of v4)
    ("rhGeoRuleSWrong", "apxGeoRuleSCopy"),                      # results: percent, appendix: fraction
    ("rhGeoRuleSWrongProd", "apxGeoRuleSCopyProd"),
    ("rhGeoSOneCopy", "apxGeoSOneCopy"),
    ("rhGeoSOneUnifLo", "apxGeoSOneUnifLo"), ("rhGeoSOneUnifHi", "apxGeoSOneUnifHi"),
    ("rhTippSixUnifPass", "apxTippSixPassUnif"),
    ("rhLelliUnifLo", "icLelliPassLo"), ("rhLelliUnifHi", "apxLelliPassSeventeen", "icLelliPassHi"),
]

M4H_SYNONYMS_V03 = [
    ("MfourHCampaignShaShort", "rhRevOneSha", "lcKfCampaignSha"),
    ("MfourHCampaignRev", "rhRevOne"),
    ("MfourHCapSumMax", "MfourHParHFourCapSumMax", "rhCapSum"),
    ("MfourHHFourPaths", "rhPaths"), ("MfourHHFourCapA", "rhJobACap"), ("MfourHHFourCapB", "rhJobBCap"),
    ("MfourHHFiveBound", "boundPerKey", "lcGenBeta"),
    ("MfourHHFiveBoundCampaign", "apxKfCampBound"),
    ("MfourHHFiveNullN", "vFourTargetShots"),
    ("MfourHHEightCanaryPerms", "rhScreenPerms"),
    ("MfourHHEightCanaryInvisibleTwo", "rhScreenInvisibleTwo"),
    ("MfourHHEightCanaryInvisibleFour", "rhScreenInvisibleFour"),
    ("MfourHHEightDangerous", "rhScreenStageDangerous"),
]
M4H_NUMERIC_AGREE_V03 = [
    ("MfourHHFourWorstCost", "rhKfPessVFour"),   # largest expected cost of v4 (pessimistic, per PUB)
]


def _cons_v03_number(tex: str):
    """Printed number of a macro body -> (value, half unit of its last printed digit), or None.

    Understands "1{,}234", "0.66\\%", "\\ensuremath{9.0\\times10^{-7}}", "\\ensuremath{10^{-3}}",
    "\\ensuremath{-}15.1"; anything else (text, placeholders) -> None."""
    s = tex.replace("{,}", "").replace("\\ensuremath{-}", "-").strip()
    pct = s.endswith("\\%")
    if pct:
        s = s[:-2]
    m = re.fullmatch(r"\\ensuremath\{(?:(-?\d+(?:\.\d+)?)\\times)?10\^\{(-?\d+)\}\}", s)
    if m:
        mant, exp = m.group(1) or "1", int(m.group(2))
        dec = len(mant.split(".")[1]) if "." in mant else 0
        val, half = float(mant) * 10.0 ** exp, 0.5 * 10.0 ** (exp - dec)
    elif re.fullmatch(r"-?\d+(?:\.\d+)?", s):
        dec = len(s.split(".")[1]) if "." in s else 0
        val, half = float(s), 0.5 * 10.0 ** (-dec)
    else:
        return None
    if pct:
        val, half = val / 100.0, half / 100.0
    return val, half


def _cons_v03_check(tex: dict, groups, numeric, where: str):
    fails = []
    for group in groups:
        missing = [m for m in group if m not in tex]
        if missing:
            fails.append(f"not defined: {missing}")
        elif len({tex[m] for m in group}) != 1:
            fails.append("print differently: " + ", ".join(f"{m}={tex[m]}" for m in group))
    for group in numeric:
        missing = [m for m in group if m not in tex]
        if missing:
            fails.append(f"not defined: {missing}")
            continue
        nums = {m: _cons_v03_number(tex[m]) for m in group}
        bad = [m for m, v in nums.items() if v is None]
        if bad:
            fails.append(f"not a printed number: {', '.join(f'{m}={tex[m]}' for m in bad)}")
            continue
        for a in group:
            for b in group:
                (va, ha), (vb, hb) = nums[a], nums[b]
                if a < b and abs(va - vb) > max(ha, hb) * (1 + 1e-9):
                    fails.append(f"printed values disagree: {a}={tex[a]}, {b}={tex[b]}")
    if fails:
        raise SystemExit(f"consistency block v0.3 ({where}):\n  - " + "\n  - ".join(fails))


def build_consistency_v03(nb: Numbers):
    tex = {it["name"]: it["tex"] for it in nb.items}
    _cons_v03_check(tex, SYNONYM_MACROS_V03, NUMERIC_AGREE_V03, "section macros")


_build_paper_before_consistency_v03 = build_paper


def build_paper(nb: Numbers):  # noqa: F811 -- chained wrapper (see block comment above)
    _build_paper_before_consistency_v03(nb)
    build_consistency_v03(nb)


_add_m4h_before_consistency_v03 = add_m4h


def add_m4h(nb: Numbers, mode: str) -> dict:  # noqa: F811 -- wrapper; main() looks it up at call time
    info = _add_m4h_before_consistency_v03(nb, mode)
    if info["used"]:
        tex = {it["name"]: it["tex"] for it in nb.items}
        _cons_v03_check(tex, M4H_SYNONYMS_V03, M4H_NUMERIC_AGREE_V03, "M4H macros")
    return info



# ===========================================================================
# v0.4 block -- campaign v4.1 (verification V-eval4), the Fable 5.2 Max evaluation of v4.1, the
# theory document of v4.1/v4.2 (statement level; status read from a file) and the caption numbers
# of the two v0.4 figures.  Added 2026-12-07.  Prefixes and groups:
#   vfo  (group "V41", GATED)  campaign v4.1 as judged by V-eval4.  Filled only if
#        (1) verification/v_eval4/results.json has status 'final', verdict 'REACHED', the anchored
#            final line, eight criteria whose judgements start with MET (H7 carried over), the
#            conditions C1..Cn, and the registration sha256 of the file on disk;
#        (2) that sha256 equals w13_campaign_v4_1/campaign_v4_1.sha256, the last revision record,
#            the freeze record and the start/end sha256 of every criterion verifier
#            (verification/v_eval4_parts/H1..H6, H8), and each part reports MET;
#        (3) MILESTONE_H.md has the V-eval4 record "기준 충족, 조건부" naming that sha256, the
#            status banner "조건부로 충족", and marks the rev-1 record "v4.1로 대체됨";
#        (4) the judge's deciding strings agree with the parts' structured numbers.
#        Otherwise every vfo macro prints \VFourOnePending (V41_MODE=auto) or the build stops
#        (V41_MODE=require, the default of build_all.sh).  The verdict is printed as
#        V41_TEXT_VERDICT ("criteria met in-model, conditionally"), not as the judge's word
#        "REACHED", because H2, H6 and H8 hold only under conditions that nothing enforces yet
#        (C1-C3) and H-D6 item (5) is missing (C6).
#   fbl  (group "fable-v41")  the Fable 5.2 Max evaluation of v4.1 (egm_v41_raw.json, REPORT_KO.md):
#        reviewer verdicts and finding counts; the counts must equal the REPORT_KO.md table.
#   thq  (group "theory-v42")  statement-level results of w14_campaign_v4_2/theory/THEOREM_v4_2.md,
#        each read by regex AND recomputed (exact arithmetic) where it is a number; the status
#        macro \thqStatus is read from paper/status/theory_v4_2.json (allowed values below), so the
#        orchestrator can flip it later.  A status other than 'under_verification' must name its
#        evidence files and the sha256 of the THEOREM file version it refers to.
#   sfv  (group "fig-stress-v41")  caption numbers of fig10_stress_v41 (w13 protocol p4 stress).
#   bgt  (group "fig-budget")  caption numbers of fig11_budget (v4.1 H4 and the DRAFT v4.2 caps of
#        w14_campaign_v4_2/caps; the draft is not a registration and is not verified).
# Campaign v4.2 results are NOT read: \VFourTwoPending is a fixed placeholder.
# Privacy: only aggregates, counts and key-sorted summaries are read; never an 'id' field, a sealed
# directory, a file-ID list or a per-file row.  Must stay above the __main__ guard.
# ===========================================================================
import os  # noqa: E402

V41_DIR = "r6_m4_redesign/w13_campaign_v4_1/"
V41_REG = V41_DIR + "campaign_v4_1.json"
V41_SHAFILE = V41_DIR + "campaign_v4_1.sha256"
V41_REVS = V41_DIR + "campaign_v4_1_revisions.json"
V41_PROTO = V41_DIR + "protocol/results.json"
V41_FREEZE = V41_DIR + "freeze/results.json"
V_EVAL4 = "r6_m4_redesign/verification/v_eval4/results.json"
V_EVAL4_PART = "r6_m4_redesign/verification/v_eval4_parts/{}/results.json"
V_EVAL4_PARTS = ("H1", "H2", "H3", "H4", "H5", "H6", "H8")
FABLE41_RAW = "r6_m4_redesign/verification/fable_egm_v41/egm_v41_raw.json"
FABLE41_REP = "r6_m4_redesign/verification/fable_egm_v41/REPORT_KO.md"
THM42 = "r6_m4_redesign/w14_campaign_v4_2/theory/THEOREM_v4_2.md"
TH42_STATUS = "r6_m4_redesign/paper/status/theory_v4_2.json"
CAPS42 = "r6_m4_redesign/w14_campaign_v4_2/caps/results.json"
CAPS42_FRAG = "r6_m4_redesign/w14_campaign_v4_2/caps/out/campaign_v4_2_budget_fragment_DRAFT.json"
V41_TEXT_VERDICT = "criteria met in-model, conditionally"
TH42_STATUS_TEXT = {
    # status code -> printed text.  'failed_verification' stops the build: the theory paragraph
    # states the results and must be rewritten first.
    "under_verification": "under verification (independent same-model checks and the Fable~5.2 Max "
                          "formula review not finished; no human review)",
    "verified": "verified by independent same-model sessions and a Fable~5.2 Max formula review; "
                "not reviewed by a human",
    "verified_with_corrections": "verified after corrections by independent same-model sessions and a "
                                 "Fable~5.2 Max formula review; not reviewed by a human",
}
TH42_STATUS_STOP = {"failed_verification"}
V41_STATE: dict = {}


def _v41_close(a, b, tol=1e-12):
    return abs(a - b) <= tol * max(1.0, abs(a), abs(b))


def _v41_judgement(s: str) -> str:
    """V-eval4 criterion string -> printed judgement (conditions kept, wording normalised)."""
    m = re.fullmatch(r"MET(?:\s*\((.*)\))?", s.strip())
    if not m:
        raise ValueError(f"not a MET judgement: {s!r}")
    q = m.group(1) or ""
    if not q:
        return "met"
    if re.fullmatch(r"carried over from v4 rev 1", q):
        return "carried over from rev~1"
    if re.fullmatch(r"under assumption C_tau", q):
        return r"met under $(C_\tau)$"
    cm = re.fullmatch(r"conditions? (C\d(?:, C\d)*)(; .*)?", q)
    if not cm:
        raise ValueError(f"unknown qualifier {q!r}")
    cs = [int(c[1:]) for c in cm.group(1).split(", ")]
    if cs == list(range(cs[0], cs[-1] + 1)) and len(cs) > 2:
        lab = f"C{cs[0]}--C{cs[-1]}"
    else:
        lab = ", ".join(f"C{c}" for c in cs)
    rest = cm.group(2) or ""
    if rest:
        if rest != "; non-common-mode key-free noise outside scope":
            raise ValueError(f"unknown qualifier tail {rest!r}")
        return f"met ({lab}); non-common-mode key-free noise out of scope"
    return f"met ({lab})"


def _v41_collect(nb: Numbers) -> list:
    """All gated v4.1 macros as (name, value, fmt, source, note); raises on any failed check."""
    out = []
    names = set()

    def put(name, value, fmt, source, note=""):
        if name in names:
            raise ValueError(f"duplicate v4.1 macro {name}")
        names.add(name)
        out.append((name, value, fmt, source, note))
        return value

    def need(cond, msg):
        if not cond:
            raise ValueError(f"v4.1 gate: {msg}")

    def leaf(f, *keys):
        return nb.get(f, keys), f"{f} :: {' > '.join(map(str, keys))}"

    E4 = V_EVAL4
    P = {h: V_EVAL4_PART.format(h) for h in V_EVAL4_PARTS}
    MSH = MILESTONE_H
    # ---- (1) the judge's final record --------------------------------------------------
    need(nb.get(E4, ("status",)) == "final", "V-eval4 status is not 'final'")
    need(nb.get(E4, ("verdict",)) == "REACHED", "V-eval4 verdict is not REACHED")
    line = nb.get(E4, ("final_line",))
    need(line == "MILESTONE M4H (v4.1) REACHED", "V-eval4 final line differs")
    need(nb.get(E4, ("simulation_only",)) is True, "V-eval4 is not marked simulation-only")
    sha = nb.get(E4, ("registration_sha256",))
    need(isinstance(sha, str) and re.fullmatch(r"[0-9a-f]{64}", sha), "no registration sha256")
    need(nb.get(E4, ("registration_file",)) == "w13_campaign_v4_1/campaign_v4_1.json", "judged file")
    # the file on disk (touch it through the recorder so its sha256 is in the manifest)
    nb.get(V41_REG, ("theory", "per_key_bound"))
    disk = nb.rec.files[ev._rel(ev.RESEARCH / V41_REG)]["sha256"]
    need(disk == sha, "judged sha256 differs from campaign_v4_1.json on disk")
    need(nb.rec.regex(V41_SHAFILE, r"^([0-9a-f]{64})\s", 1, cast=str, flags=re.M) == sha,
         "campaign_v4_1.sha256 differs")
    revs = nb.node(V41_REVS)
    need(nb.get(V41_REVS, (len(revs) - 1, "new_sha256")) == sha, "last revision record differs")
    need(nb.get(V41_FREEZE, ("registration", "sha256")) == sha, "freeze record differs")
    base = nb.get(E4, ("base_registration_sha256",))
    need(nb.get(V41_REVS, (len(revs) - 1, "old_sha256")) == base, "base registration differs")
    need(nb.get(V_EVAL3, ("campaign_sha256",)) == base, "base registration is not the rev-1 file judged by V-eval3")
    crit = nb.node(E4)["criteria"]
    need(list(crit.keys()) == [f"H{i}" for i in range(1, 9)], "criteria H1..H8")
    judg = {}
    for h in crit.keys():
        v = nb.get(E4, ("criteria", h, "verdict"))
        judg[h] = _v41_judgement(v)
    need(judg["H7"] == "carried over from rev~1", "H7 is not the carried-over judgement")
    need(nb.get(E4, ("h7_carry_over", "condition_holds")) is True, "H7 carry-over condition")
    need(sorted(nb.node(E4)["parts_present"]) == sorted(V_EVAL4_PARTS), "parts present")
    need(nb.get(E4, ("parts_registration_sha256_equal_disk",)) is True, "parts sha256 flag")
    conds = list(nb.node(E4)["conditions_before_hardware"].keys())
    need(conds == [f"C{i}" for i in range(1, len(conds) + 1)] and len(conds) >= 2, "conditions C1..Cn")
    for c in conds:
        nb.get(E4, ("conditions_before_hardware", c))
    need(nb.get(E4, ("h_d6_complete",)) is False, "H-D6 is recorded as complete (text says item 5 missing)")
    need(str(nb.get(E4, ("h_d6_items", "5_theory_correction"))).startswith("NOT included"), "H-D6 item 5")
    need(str(nb.get(E4, ("h_d6_items", "F-C"))).startswith("not adopted"), "F-C not adopted")
    jc = nb.node(E4)["judge_checks"]
    need(jc["J1_sha"]["all_recorded_equal_disk"] is True and jc["J1_sha"]["published_equal_disk"] is True,
         "judge check J1")
    # ---- (2) the criterion verifiers --------------------------------------------------
    for h, f in P.items():
        shas = []
        for path in (("campaign_sha",), ("reg_sha256_start",), ("reg_sha256_end",),
                     ("registration", "sha256_start"), ("registration", "sha256_end"),
                     ("campaign_sha256_start",), ("campaign_sha256_end",), ("registration_sha256_start",),
                     ("registration_sha256_end",), ("campaign_v4_1_sha256", "run_start"),
                     ("campaign_v4_1_sha256", "run_end")):
            try:
                v = nb.get(f, path)
            except (KeyError, TypeError):
                continue
            if isinstance(v, str):
                shas.append(v)
        need(shas and all(s == sha for s in shas), f"{h}: registration sha256 at start/end")
    need(nb.get(P["H1"], ("verdict",)) == "MET", "H1 part verdict")
    nb.rec.regex(P["H2"].replace("results.json", "RESULTS.md"), r"\| \*\*H2 등록\(v4\.1\)\*\* \| \*\*(MET)\*\*", 1,
                 cast=str)
    for h in ("H3", "H4", "H5", "H6"):
        need(nb.get(P[h], ("verdict",)) == "MET", f"{h} part verdict")
    need(nb.get(P["H8"], ("verdict", "H8")) == "MET", "H8 part verdict")
    # ---- (3) the milestone record -----------------------------------------------------
    ms = nb.rec.text(MSH)
    hd = re.search(r"^### V-eval4 판정 — 기준 충족, 조건부 \(캠페인 v4\.1[^\n]*$", ms, re.M)
    need(hd, "MILESTONE_H.md lacks the V-eval4 record '기준 충족, 조건부'")
    rec4 = ms[hd.start():]
    nxt = re.search(r"^### ", rec4[3:], re.M)
    rec4 = rec4[:nxt.start() + 3] if nxt else rec4
    need(sha in rec4, "the V-eval4 record does not name the full registration sha256")
    need(re.search(r"조건\(하드웨어 전에 필요, 지금은 강제되지 않음\)", rec4), "conditions paragraph")
    need(all(re.search(rf"\b{c}\b", rec4) for c in conds), "the V-eval4 record does not list every condition")
    need(re.search(r"기준 H1–H8은 가정 잡음 모형 안에서 \*\*조건부로 충족\*\*되었다", ms), "status banner")
    need(re.search(r"\*\*하드웨어 실행 준비가 끝났다는 뜻이 아니다\.\*\*", ms), "banner: not hardware-ready")
    need(re.search(r"^### 최종 판정 — 도달 \([^\n]*V-eval3[^\n]*\) — v4\.1로 대체됨$", ms, re.M),
         "the rev-1 record is not marked as superseded")
    put("vfoVerdict", V41_TEXT_VERDICT, str,
        f"derived: {E4} :: status = final, verdict = REACHED, conditions_before_hardware C1..C{len(conds)}; "
        f"{MSH} :: '### V-eval4 판정 — 기준 충족, 조건부' and the status banner '조건부로 충족'")
    put("vfoJudgeLine", line, tex_escape, f"{E4} :: final_line")
    put("vfoShaShort", sha[:8], str, f"{E4} :: registration_sha256 (first 8 hex; = sha256 of {V41_REG})")
    put("vfoShaTail", sha[-7:], str, f"{E4} :: registration_sha256 (last 7 hex)")
    put("vfoBaseShaShort", base[:8], str, f"{E4} :: base_registration_sha256 (first 8 hex; = {V_EVAL3} :: "
        "campaign_sha256)")
    put("vfoConds", f"C1--C{len(conds)}", str, f"keys of {E4} :: conditions_before_hardware")
    put("vfoCondCount", len(conds), f_int, f"count of {E4} :: conditions_before_hardware")
    for h, nm in zip([f"H{i}" for i in range(1, 9)], ["One", "Two", "Three", "Four", "Five", "Six", "Seven",
                                                       "Eight"]):
        put(f"vfoH{nm}J", judg[h], str, f"{E4} :: criteria > {h} > verdict (normalised wording)")
    ncond = sum(1 for h in judg if judg[h] != "met" and h != "H7")
    put("vfoCondCritCount", ncond, f_int, f"criteria of {E4} whose judgement carries a condition or assumption")
    put("vfoParts", len(V_EVAL4_PARTS), f_int, f"len({E4} :: parts_present)")
    j3t = put("vfoJThreeTables", nb.get(E4, ("h7_carry_over", "j3_total", "tables")), f_int,
              f"{E4} :: h7_carry_over > j3_total > tables")
    j3a = put("vfoJThreeAlarms", nb.get(E4, ("h7_carry_over", "j3_total", "alarms")), f_int,
              f"{E4} :: h7_carry_over > j3_total > alarms")
    need(nb.get(E4, ("judge_checks", "J3_kfg_aer", "tables")) == j3t and j3a == 0, "J3 totals")
    # ---- freeze -------------------------------------------------------------------------
    npins = put("vfoPins", nb.get(V41_FREEZE, ("registration", "n_pins")), f_int,
                f"{V41_FREEZE} :: registration > n_pins")
    need(nb.get(P["H1"], ("summary", "A", "A2", "n_v41_pins")) == npins
         and nb.get(P["H1"], ("summary", "A", "A2", "n_disk_ok")) == npins
         and nb.get(E4, ("h7_carry_over", "j2", "pins", "v41_match_disk")) == npins, "pin counts")
    r1 = nb.get(P["H1"], ("summary", "A", "A2", "n_rev1_pins"))
    need(nb.get(P["H1"], ("summary", "A", "A2", "n_rev1_pins_equal")) == r1, "rev-1 pins kept")
    put("vfoPinsRevOne", r1, f_int, f"{P['H1']} :: summary > A > A2 > n_rev1_pins (= n_rev1_pins_equal)")
    put("vfoFreezeChecks", nb.get(V41_FREEZE, ("n_checks",)), f_int, f"{V41_FREEZE} :: n_checks")
    need(nb.get(V41_FREEZE, ("n_fail",)) == 0, "freeze checks failed")
    # ---- H1 ---------------------------------------------------------------------------
    B = ("summary", "B")
    tv = nb.get(P["H1"], B + ("aggregate", "law_tvd_max"))
    need(tv <= 1e-12, "H1 TVD bound")
    put("vfoHOneTvd", tv, f_sci(1), f"{P['H1']} :: summary > B > aggregate > law_tvd_max")
    nf = put("vfoHOneFiles", nb.get(P["H1"], ("summary", "A", "A4", "n_circuits")), f_int,
             f"{P['H1']} :: summary > A > A4 > n_circuits")
    need(nb.get(P["H1"], ("summary", "A", "A4", "n_sha_ok")) == nf
         and nb.get(P["H1"], B + ("aggregate", "blocks_ok")) == nf, "H1 files/blocks")
    put("vfoHOneSecondTvd", nb.get(P["H1"], B + ("aggregate", "second_tvd_min")), f_fix(3),
        f"{P['H1']} :: summary > B > aggregate > second_tvd_min")
    put("vfoHOneKfTvd", nb.get(P["H1"], B + ("kf", "tvd_to_delta_u0_x_F16")), f_sci(1),
        f"{P['H1']} :: summary > B > kf > tvd_to_delta_u0_x_F16 (corrected KF law)")
    need(f"{tv:.2e}" in nb.get(E4, ("criteria", "H1", "deciding")), "judge H1 string vs part")
    # ---- H2 ---------------------------------------------------------------------------
    hok = put("vfoHTwoHashOk", nb.get(P["H2"], ("pins", "checks_ok")), f_int, f"{P['H2']} :: pins > checks_ok")
    need(nb.get(P["H2"], ("pins", "checks")) == hok and nb.get(P["H2"], ("pins", "unhandled")) == 0, "H2 pins")
    put("vfoHTwoFields", nb.get(P["H2"], ("pins", "hash_fields")), f_int, f"{P['H2']} :: pins > hash_fields")
    cok = put("vfoHTwoConsts", nb.get(P["H2"], ("constants", "checks_ok")), f_int,
              f"{P['H2']} :: constants > checks_ok")
    need(nb.get(P["H2"], ("constants", "checks")) == cok, "H2 constants")
    lf = put("vfoHTwoLeakFiles", nb.get(P["H2"], ("leak", "files_scanned")), f_int,
             f"{P['H2']} :: leak > files_scanned")
    put("vfoHTwoLeakHits", nb.get(P["H2"], ("leak", "producer_public_analyst_findings")), f_int,
        f"{P['H2']} :: leak > producer_public_analyst_findings")
    need(f"{lf:,} files" in nb.get(E4, ("criteria", "H2", "deciding")), "judge H2 string vs part")
    need("does NOT detect" in nb.get(P["H2"], ("tamper", "residual_R16")), "H2 residual R16 recorded")
    # ---- H3 ---------------------------------------------------------------------------
    sc = nb.node(P["H3"])["scenarios"]
    tr_all, fc_all = 0, 0
    for s in sc.keys():
        tr_all += nb.get(P["H3"], ("scenarios", s, "trials"))
        fc_all += nb.get(P["H3"], ("scenarios", s, "reported_false_cert_campaigns"))
        need(nb.get(P["H3"], ("scenarios", s, "wrong_key_certifications_any_table")) == 0, f"H3 {s} wrong keys")
    wl = []
    for s, nm in (("K-median", "Kmed"), ("K-layered", "Klay"), ("K-median-x1.5", "X")):
        t = put(f"vfoHThree{nm}T", nb.get(P["H3"], ("scenarios", s, "trials")), f_int,
                f"{P['H3']} :: scenarios > {s} > trials")
        k = put(f"vfoHThree{nm}S", nb.get(P["H3"], ("scenarios", s, "outcomes_v41", "success")), f_int,
                f"{P['H3']} :: scenarios > {s} > outcomes_v41 > success")
        need(f"{k:,}/{t:,}" in nb.get(E4, ("criteria", "H3", "deciding")), f"judge H3 string vs part ({s})")
        wl.append(nb.get(P["H3"], ("scenarios", s, "wilson95_v41", 0)))
    put("vfoHThreeWilsonLow", min(wl), f_fix(4), f"min over the three H3 scenarios of {P['H3']} :: scenarios > * > "
        "wilson95_v41 > [0]")
    put("vfoHThreeTrialsAll", tr_all, f_int, f"sum {P['H3']} :: scenarios > * > trials")
    put("vfoHThreeFalse", fc_all, f_int, f"sum {P['H3']} :: scenarios > * > reported_false_cert_campaigns")
    need(f"{tr_all:,} trials 0 false" in nb.get(E4, ("criteria", "H3", "deciding")) and fc_all == 0,
         "judge H3 totals vs part")
    put("vfoHThreeXMargin", nb.get(P["H3"], ("scenarios", "K-median-x1.5", "pair_margin_true_min_nats")), f_fixs(2),
        f"{P['H3']} :: scenarios > K-median-x1.5 > pair_margin_true_min_nats")
    put("vfoHThreeXTwoS", nb.get(P["H3"], ("scenarios", "K-median-x2", "outcomes_v41", "success")), f_int,
        f"{P['H3']} :: scenarios > K-median-x2 > outcomes_v41 > success")
    put("vfoHThreeXTwoT", nb.get(P["H3"], ("scenarios", "K-median-x2", "trials")), f_int,
        f"{P['H3']} :: scenarios > K-median-x2 > trials")
    hon = nb.node(P["H3"])["kfg"]["honest"]
    kt = sum(nb.get(P["H3"], ("kfg", "honest", s, "tables")) for s in hon.keys())
    ka = sum(nb.get(P["H3"], ("kfg", "honest", s, "alarms")) for s in hon.keys())
    km = max(nb.get(P["H3"], ("kfg", "honest", s, "max_log_E")) for s in hon.keys())
    put("vfoKfgTables", kt, f_int, f"sum {P['H3']} :: kfg > honest > * > tables")
    put("vfoKfgAlarms", ka, f_int, f"sum {P['H3']} :: kfg > honest > * > alarms")
    put("vfoKfgMaxLogE", km, f_fixs(1), f"max {P['H3']} :: kfg > honest > * > max_log_E")
    need(ka == 0 and f"0/{kt}" in nb.get(P["H3"], ("verdicts", 4, "deciding_numbers")), "KF-G honest totals")
    pw = nb.node(P["H3"])["kfg"]["power"]
    xt = sorted((float(k.rsplit("eps", 1)[1]), k) for k in pw.keys() if k.startswith("crosstalk_ca3_cb3_eps"))
    lo = [(e, k) for e, k in xt if nb.get(P["H3"], ("kfg", "power", k)) > 0]
    need(len(lo) >= 2, "KF-G crosstalk power rows")
    (e1, k1), (e2, k2) = lo[0], lo[1]
    put("vfoKfgPowEpsLo", e1, lambda v: f"{v:g}", f"key {P['H3']} :: kfg > power > {k1}")
    put("vfoKfgPowLo", nb.get(P["H3"], ("kfg", "power", k1)), f_pct_hu(2), f"{P['H3']} :: kfg > power > {k1}")
    put("vfoKfgPowEpsHi", e2, lambda v: f"{v:g}", f"key {P['H3']} :: kfg > power > {k2}")
    put("vfoKfgPowHi", nb.get(P["H3"], ("kfg", "power", k2)), f_pct_hu(1), f"{P['H3']} :: kfg > power > {k2}")
    n10 = [k for k in nb.node(P["H3"])["negative_controls"].keys() if k.startswith("N10_")]
    need(len(n10) == 1 and "targets" in n10[0] and "only" in n10[0], "N10 control (targets-only register swap)")
    oc = nb.node(P["H3"])["negative_controls"][n10[0]]["outcomes_v41"]
    nfc = nb.get(P["H3"], ("negative_controls", n10[0], "outcomes_v41", "failure-false-certification"))
    nall = sum(nb.get(P["H3"], ("negative_controls", n10[0], "outcomes_v41", o)) for o in oc.keys())
    put("vfoSwapFc", nfc, f_int, f"{P['H3']} :: negative_controls > {n10[0]} > outcomes_v41 > "
        "failure-false-certification")
    put("vfoSwapT", nall, f_int, f"sum {P['H3']} :: negative_controls > {n10[0]} > outcomes_v41 > *")
    # ---- H4 ---------------------------------------------------------------------------
    D4 = ("deciding_numbers",)
    ca = put("vfoCapA", nb.get(P["H4"], D4 + ("caps_s", "A")), f_int, f"{P['H4']} :: deciding_numbers > caps_s > A")
    cb = put("vfoCapB", nb.get(P["H4"], D4 + ("caps_s", "B")), f_int, f"{P['H4']} :: deciding_numbers > caps_s > B")
    cs = put("vfoCapSum", nb.get(P["H4"], D4 + ("cap_sums_s", "A->B")), f_int,
             f"{P['H4']} :: deciding_numbers > cap_sums_s > A->B")
    need(cs == ca + cb and cs <= nb.get(P["H4"], D4 + ("limit_s",)), "H4 cap sum")
    pre = put("vfoPreCap", nb.get(P["H4"], D4 + ("prejob", "cap_s")), f_int,
              f"{P['H4']} :: deciding_numbers > prejob > cap_s")
    cp = put("vfoCapSumPre", nb.get(P["H4"], D4 + ("cap_sum_if_prejob_counted_in_480_s",)), f_int,
             f"{P['H4']} :: deciding_numbers > cap_sum_if_prejob_counted_in_480_s")
    need(_v41_close(cp, pre + cs) and cp > nb.get(P["H4"], D4 + ("limit_s",)), "pre-job counted exceeds 480 s")
    put("vfoAllowPre", nb.get(P["H4"], D4 + ("allowance", "worst_honoured_chain_PRE_A_B_s")), f_int,
        f"{P['H4']} :: deciding_numbers > allowance > worst_honoured_chain_PRE_A_B_s")
    put("vfoAllowProbes", nb.get(P["H4"], D4 + ("allowance", "total_with_probes_s")), f_fix(1),
        f"{P['H4']} :: deciding_numbers > allowance > total_with_probes_s")
    put("vfoAllowLimit", nb.get(P["H4"], D4 + ("allowance", "limit_s")), f_int,
        f"{P['H4']} :: deciding_numbers > allowance > limit_s")
    put("vfoBreakEvenPre", nb.get(P["H4"], D4 + ("prejob", "break_even_ms", "5s_per_pub")), f_fix(2),
        f"{P['H4']} :: deciding_numbers > prejob > break_even_ms > 5s_per_pub")
    put("vfoBreakEven", nb.get(P["H4"], D4 + ("break_even_binding_ms", "5s_per_pub")), f_fix(2),
        f"{P['H4']} :: deciding_numbers > break_even_binding_ms > 5s_per_pub")
    need(f"A->B {cs:g} s" in nb.get(E4, ("criteria", "H4", "deciding")), "judge H4 string vs part")
    # ---- H5 ---------------------------------------------------------------------------
    D5 = ("deciding_numbers",)
    bk = put("vfoBound", nb.get(P["H5"], D5 + ("per_key_bound",)), f_sci(1),
             f"{P['H5']} :: deciding_numbers > per_key_bound")
    bc = put("vfoBoundCampaign", nb.get(P["H5"], D5 + ("campaign_bound",)), f_sci(1),
             f"{P['H5']} :: deciding_numbers > campaign_bound")
    need(_v41_close(bk, nb.get(V41_REG, ("theory", "per_key_bound")))
         and _v41_close(bc, nb.get(V41_REG, ("theory", "campaign_bound"))), "H5 bound vs registration")
    nl = nb.node(P["H5"])["deciding_numbers"]["nulls"]
    each = {nb.get(P["H5"], D5 + ("nulls", k, "n_tables")) for k in nl.keys()}
    need(len(each) == 1, "nulls of unequal size")
    put("vfoNullCount", len(nl), f_int, f"count of {P['H5']} :: deciding_numbers > nulls")
    put("vfoNullEach", each.pop(), f_int, f"{P['H5']} :: deciding_numbers > nulls > * > n_tables (equal)")
    put("vfoNullTables", nb.get(P["H5"], D5 + ("grand", "n_target_tables")), f_int,
        f"{P['H5']} :: deciding_numbers > grand > n_target_tables")
    nfc5 = put("vfoNullFalse", nb.get(P["H5"], D5 + ("grand", "reported_false_cert")), f_int,
               f"{P['H5']} :: deciding_numbers > grand > reported_false_cert")
    need(nfc5 == 0 and nb.get(P["H5"], D5 + ("grand", "raw_false_cert")) == 0, "H5 nulls")
    ch = nb.node(P["H5"])["deciding_numbers"]["chain"]
    put("vfoChain", nb.get(P["H5"], D5 + ("chain", "n_campaigns")), f_int,
        f"{P['H5']} :: deciding_numbers > chain > n_campaigns")
    need(all(nb.get(P["H5"], D5 + ("chain", k)) == 0 for k in ch.keys() if k != "n_campaigns"),
         "H5 chain violations")
    need(len(nb.node(P["H5"])["theorem_v4_1_md_found"]) == 0
         and nb.get(P["H5"], ("item_5_status",)) == "NOT DONE", "item (5) status")
    # ---- H6 ---------------------------------------------------------------------------
    put("vfoHSixRuns", nb.get(P["H6"], ("clean_checks", "n_runs")), f_int, f"{P['H6']} :: clean_checks > n_runs")
    put("vfoHSixAudited", nb.get(P["H6"], ("clean_checks", "n_audited")), f_int,
        f"{P['H6']} :: clean_checks > n_audited")
    need(nb.get(P["H6"], ("clean_checks", "total_violations")) == 0
         and nb.get(P["H6"], ("clean_checks", "forbidden_imports")) == 0, "H6 violations")
    t17 = put("vfoHSixTamper", nb.get(P["H6"], ("tamper_checks", "n_in_code")), f_int,
              f"{P['H6']} :: tamper_checks > n_in_code")
    need(nb.get(P["H6"], ("tamper_checks", "n_in_code_clean_fail")) == t17, "H6 tamper in code")
    t10 = put("vfoHSixPrecond", nb.get(P["H6"], ("tamper_checks", "n_outside_precondition")), f_int,
              f"{P['H6']} :: tamper_checks > n_outside_precondition")
    need(nb.get(P["H6"], ("tamper_checks", "n_outside_caught_by_preflight")) == t10, "H6 precondition attacks")
    # ---- H8 ---------------------------------------------------------------------------
    S8 = ("pipeline", "scoped")
    ns = put("vfoHEightScen", nb.get(P["H8"], S8 + ("n_scenarios",)), f_int,
             f"{P['H8']} :: pipeline > scoped > n_scenarios")
    nc = put("vfoHEightCamp", nb.get(P["H8"], S8 + ("n_campaigns",)), f_int,
             f"{P['H8']} :: pipeline > scoped > n_campaigns")
    put("vfoHEightFalse", nb.get(P["H8"], S8 + ("v41_false_reported",)), f_int,
        f"{P['H8']} :: pipeline > scoped > v41_false_reported")
    rv1 = put("vfoRevOneFalse", nb.get(P["H8"], S8 + ("rev1_false_reported_same_samples",)), f_int,
              f"{P['H8']} :: pipeline > scoped > rev1_false_reported_same_samples")
    need(nb.get(P["H8"], S8 + ("v41_false_reported",)) == 0 and nb.get(P["H8"], S8 + ("v41_subset_of_rev1_all",))
         is True, "H8 scoped")
    d8 = nb.get(E4, ("criteria", "H8", "deciding"))
    need(f"{ns} scenarios, {nc:,} campaigns" in d8 and f"same samples: {rv1})" in d8, "judge H8 string vs part")
    need(re.search(rf"거짓 인증 {rv1}건/{nc:,} 캠페인", ms), "MILESTONE_H.md rev-1 leak count")
    fa = nb.node(P["H8"])["isa_audit"]["faults"]
    harm = nb.get(P["H8"], ("isa_audit", "faults", "n_harmful"))
    miss = nb.get(P["H8"], ("isa_audit", "faults", "n_harmful_missed"))
    wp = nb.node(P["H8"])["isa_audit"]["wrong_and_placement"]
    for k in wp.keys():
        harm += nb.get(P["H8"], ("isa_audit", "wrong_and_placement", k, "law_changed"))
        harm += nb.get(P["H8"], ("isa_audit", "wrong_and_placement", k, "placement_violation"))
        miss += nb.get(P["H8"], ("isa_audit", "wrong_and_placement", k, "missed_harmful"))
    del fa
    put("vfoIsaHarm", harm, f_int, f"{P['H8']} :: isa_audit > faults > n_harmful + sum wrong_and_placement > * > "
        "(law_changed + placement_violation)")
    put("vfoIsaMissed", miss, f_int, f"{P['H8']} :: isa_audit > faults > n_harmful_missed + wrong_and_placement > * > "
        "missed_harmful")
    bn = put("vfoIsaBenign", nb.get(P["H8"], ("isa_audit", "benign", "n")), f_int,
             f"{P['H8']} :: isa_audit > benign > n")
    ba = put("vfoIsaBenignAlarm", nb.get(P["H8"], ("isa_audit", "benign", "alarms")), f_int,
             f"{P['H8']} :: isa_audit > benign > alarms")
    need(f"{harm}/{harm} harmful faults caught, {ba}/{bn} benign" in d8 and miss == 0, "judge H8 ISA vs part")
    rs = put("vfoRefStates", nb.get(P["H8"], ("referee_states", "n_states")), f_int,
             f"{P['H8']} :: referee_states > n_states")
    need(nb.get(P["H8"], ("referee_states", "agree")) == rs, "referee states")
    put("vfoDecodeTamperFalse", nb.get(P["H8"], ("decode_tamper", "cases", "target_cert_key_changed",
                                                  "n_false_reported")), f_int,
        f"{P['H8']} :: decode_tamper > cases > target_cert_key_changed > n_false_reported")
    need(nb.get(P["H8"], ("decode_tamper", "cases", "target_cert_key_changed", "chainR_style_recompute_detects"))
         is True, "decode tamper detected by recompute")
    nco = nb.node(P["H8"])["pipeline"]["noncommon"]

    def ncrow(name, order):
        idx = [i for i in range(len(nco)) if nb.get(P["H8"], ("pipeline", "noncommon", i, "name")) == name
               and nb.get(P["H8"], ("pipeline", "noncommon", i, "order")) == order]
        need(len(idx) == 1, f"one non-common row {name}/{order}")
        i = idx[0]
        return (nb.get(P["H8"], ("pipeline", "noncommon", i, "v41_false_reported")),
                nb.get(P["H8"], ("pipeline", "noncommon", i, "T")),
                f"{P['H8']} :: pipeline > noncommon > [name {name}, order {order}]")

    for nm, row, fmt in (("Tgt", "POS_copy_0.20_targets_only", None), ("CTwo", "C2_vneg_0.62_circuits_key_not_2_3",
                                                                       f_pct_hu(0)),
                         ("SlotNine", "slot_copy_0.20_B_slots_0_9", f_pct_hu(1)),
                         ("SlotFour", "slot_copy_0.20_B_slots_0_4", f_pct_hu(0))):
        fcn, tn, src = ncrow(row, "random")
        put(f"vfo{nm}Fc", fcn, f_int, src + " > v41_false_reported")
        put(f"vfo{nm}T", tn, f_int, src + " > T")
        if fmt:
            put(f"vfo{nm}Pct", fcn / tn, fmt, src + " > v41_false_reported / T")
    need(nb.get(P["H8"], ("noncommon_families_blocked",)) is False, "non-common families recorded as not blocked")
    return out


V41_NAMES: tuple = ()


def add_v41(nb: Numbers, mode: str) -> dict:
    """Gate for campaign v4.1 (see block comment).  Fills all vfo macros or none."""
    info = {"mode": mode, "file": V_EVAL4, "used": False, "reason": None, "text_verdict": None}
    names = None
    try:
        items = _v41_collect(nb)
        names = [it[0] for it in items]
    except (KeyError, TypeError, IndexError, ValueError, AttributeError, PermissionError, FileNotFoundError) as e:
        items = None
        info["reason"] = f"{type(e).__name__}: {e}"
    if mode == "off":
        items = None
        info["reason"] = "mode off"
    if items is None:
        if mode == "require":
            raise SystemExit(f"V41_MODE=require: campaign v4.1 macros cannot be filled: {info['reason']}")
        print(f"WARNING: campaign v4.1 macros kept as placeholders ({info['reason']})")
        for name in V41_PLACEHOLDER_NAMES:
            nb.add("V41", name, None, r"\VFourOnePending", "placeholder (no agreed final v4.1 record)")
        return info
    if set(names) != set(V41_PLACEHOLDER_NAMES):
        raise SystemExit("v4.1 macro list changed; update V41_PLACEHOLDER_NAMES: "
                         f"{sorted(set(names) ^ set(V41_PLACEHOLDER_NAMES))}")
    for name, value, fmt, source, note in items:
        nb.add("V41", name, value, fmt, source, note)
    info["used"] = True
    info["text_verdict"] = V41_TEXT_VERDICT
    info["registration_sha256_prefix"] = next(it[1] for it in items if it[0] == "vfoShaShort")
    return info


V41_PLACEHOLDER_NAMES = (
    "vfoVerdict", "vfoJudgeLine", "vfoShaShort", "vfoShaTail", "vfoBaseShaShort", "vfoConds", "vfoCondCount",
    "vfoHOneJ", "vfoHTwoJ", "vfoHThreeJ", "vfoHFourJ", "vfoHFiveJ", "vfoHSixJ", "vfoHSevenJ", "vfoHEightJ",
    "vfoCondCritCount", "vfoParts", "vfoJThreeTables", "vfoJThreeAlarms", "vfoPins", "vfoPinsRevOne",
    "vfoFreezeChecks", "vfoHOneTvd", "vfoHOneFiles", "vfoHOneSecondTvd", "vfoHOneKfTvd", "vfoHTwoHashOk",
    "vfoHTwoFields", "vfoHTwoConsts", "vfoHTwoLeakFiles", "vfoHTwoLeakHits", "vfoHThreeKmedT", "vfoHThreeKmedS",
    "vfoHThreeKlayT", "vfoHThreeKlayS", "vfoHThreeXT", "vfoHThreeXS", "vfoHThreeWilsonLow", "vfoHThreeTrialsAll",
    "vfoHThreeFalse", "vfoHThreeXMargin", "vfoHThreeXTwoS", "vfoHThreeXTwoT", "vfoKfgTables", "vfoKfgAlarms",
    "vfoKfgMaxLogE", "vfoKfgPowEpsLo", "vfoKfgPowLo", "vfoKfgPowEpsHi", "vfoKfgPowHi", "vfoSwapFc", "vfoSwapT",
    "vfoCapA", "vfoCapB", "vfoCapSum", "vfoPreCap", "vfoCapSumPre", "vfoAllowPre", "vfoAllowProbes",
    "vfoAllowLimit", "vfoBreakEvenPre", "vfoBreakEven", "vfoBound", "vfoBoundCampaign", "vfoNullCount",
    "vfoNullEach", "vfoNullTables", "vfoNullFalse", "vfoChain", "vfoHSixRuns", "vfoHSixAudited", "vfoHSixTamper",
    "vfoHSixPrecond", "vfoHEightScen", "vfoHEightCamp", "vfoHEightFalse", "vfoRevOneFalse", "vfoIsaHarm",
    "vfoIsaMissed", "vfoIsaBenign", "vfoIsaBenignAlarm", "vfoRefStates", "vfoDecodeTamperFalse", "vfoTgtFc",
    "vfoTgtT", "vfoCTwoFc", "vfoCTwoT", "vfoCTwoPct", "vfoSlotNineFc", "vfoSlotNineT", "vfoSlotNinePct",
    "vfoSlotFourFc", "vfoSlotFourT", "vfoSlotFourPct",
)


# ---- Fable 5.2 Max evaluation of v4.1 (not gated; checked against REPORT_KO.md) ----------------
def build_fable_v41(nb: Numbers):
    g = "fable-v41"
    F, R = FABLE41_RAW, FABLE41_REP

    def need(cond, msg):
        if not cond:
            raise ValueError(f"{g}: check failed: {msg}")

    revs = nb.node(F)["reviews"]
    n = len(revs)
    nb.derived(g, "fblReviewers", n, f_int, f"len({F} :: reviews)")
    sha_raw = nb.get(F, ("registration_sha256",))
    need(nb.rec.regex(R, r"sha256 `([0-9a-f]{8})…([0-9a-f]{7})`", 1, cast=str) == sha_raw[:8]
         and nb.rec.regex(R, r"sha256 `([0-9a-f]{8})…([0-9a-f]{7})`", 2, cast=str) == sha_raw[-7:],
         "REPORT_KO.md names another registration")
    rep = nb.rec.text(R)
    words = {"INCOMPLETE REVIEW": "incomplete review", "SOUND WITH ISSUES": "sound with issues",
             "NOT SOUND": "not sound"}
    roles = (("formula", "Formula", "수식"), ("verdict", "Verdict", "판정"), ("hw package", "Package", "하드웨어 패키지"),
             ("zoom-out", "Scope", "범위"))
    models = {nb.get(F, ("reviews", i, "model")) for i in range(n)}
    need(len(models) == 1, "reviewers used different models")
    mm = re.fullmatch(r"fable \((Fable [0-9.]+)\), effort (max)", models.pop())
    need(mm, "reviewer model is not Fable with effort max")
    nb.add(g, "fblModel", mm.group(1), lambda v: v.replace(" ", "~") + " Max",
           f"{F} :: reviews > [] > model (regex 'fable (Fable X), effort max'; equal for all reviewers)")
    for key, nm, ko in roles:
        idx = [i for i in range(n) if str(nb.get(F, ("reviews", i, "reviewer"))).startswith(key)]
        need(len(idx) == 1, f"one reviewer {key}")
        i = idx[0]
        vd = nb.get(F, ("reviews", i, "verdict"))
        m = re.match(r"(?:FINAL EVAL: )?(INCOMPLETE REVIEW|NOT SOUND|SOUND WITH ISSUES)\b", vd)
        need(m, f"verdict word of {key}")
        nb.add(g, f"fbl{nm}Verdict", m.group(1), lambda v: words[v], f"{F} :: reviews > [reviewer {key}] > verdict "
               "(leading verdict words)")
        cnt = {"Blocker": 0, "Major": 0, "Nit": 0}
        fl_ = nb.node(F)["reviews"][i]["findings"]
        for j in range(len(fl_)):
            sv = nb.get(F, ("reviews", i, "findings", j, "severity"))
            need(sv in cnt, f"severity {sv}")
            cnt[sv] += 1
        row = re.search(rf"^\| {ko} \| [^|]+ \| (\d+) / (\d+) / (\d+) \|$", rep, re.M)
        need(row and [int(row.group(k)) for k in (1, 2, 3)] == [cnt["Blocker"], cnt["Major"], cnt["Nit"]],
             f"REPORT_KO.md counts for {key}")
        for sv, s in (("Blocker", "B"), ("Major", "M"), ("Nit", "N")):
            nb.derived(g, f"fbl{nm}{s}", cnt[sv], f_int,
                       f"count of {F} :: reviews > [reviewer {key}] > findings > [] > severity = {sv}")
    need(re.search(r"하드웨어 패키지 \| \*\*NOT SOUND\*\*", rep), "REPORT_KO.md: package NOT SOUND")
    # noise-model tolerance and the cliff (verdict reviewer)
    iv = [i for i in range(n) if str(nb.get(F, ("reviews", i, "reviewer"))).startswith("verdict")][0]
    fl_ = nb.node(F)["reviews"][iv]["findings"]
    hit = None
    for j in range(len(fl_)):
        d = nb.get(F, ("reviews", iv, "findings", j, "description"))
        m = re.search(r"roughly ([0-9.]+)x tolerance to noise-model error.*?P\(success\) is ([0-9.]+) at x([0-9.]+), "
                      r"([0-9.]+) at x([0-9.]+) and ([0-9.]+) at x([0-9.]+)", d)
        if m:
            need(hit is None, "two tolerance findings")
            hit = (j, m)
    need(hit is not None, "tolerance finding")
    j, m = hit
    src = f"{F} :: reviews > [reviewer verdict] > findings > [{j}] > description (regex)"
    nb.derived(g, "fblTolerance", float(m.group(1)), lambda v: f"{v:g}", src + " group 1")
    nb.derived(g, "fblCliffFactor", float(m.group(5)), lambda v: f"{v:g}", src + " group 5")
    nb.derived(g, "fblCliffP", float(m.group(4)), f_fix(4), src + " group 4")
    need(re.search(r"잡음 모형 오차에 대한 여유가 약 ([0-9.]+)배", rep).group(1) == m.group(1), "REPORT_KO tolerance")


# ---- theory of v4.1/v4.2 (statement level; status from a file) -----------------------------
def _thq_status(nb: Numbers) -> tuple:
    p = ev.RESEARCH / TH42_STATUS
    st = json.loads(p.read_text(encoding="utf-8"))
    nb.get(TH42_STATUS, ("status",))  # record sha256 + key path
    code = st.get("status")
    if code in TH42_STATUS_STOP:
        raise SystemExit(f"{TH42_STATUS}: status {code!r}: the theory paragraphs (certification.tex, "
                         "hardware.tex) state the results of THEOREM_v4_2.md and must be rewritten first")
    if code not in TH42_STATUS_TEXT:
        raise SystemExit(f"{TH42_STATUS}: unknown status {code!r}; allowed: {sorted(TH42_STATUS_TEXT)} "
                         f"or {sorted(TH42_STATUS_STOP)}")
    if st.get("document") != THM42:
        raise SystemExit(f"{TH42_STATUS}: 'document' must be {THM42}")
    if code != "under_verification":
        ev_ = st.get("evidence")
        if not (isinstance(ev_, list) and ev_):
            raise SystemExit(f"{TH42_STATUS}: status {code!r} needs a non-empty 'evidence' list (paths relative to "
                             "research/)")
        for e in ev_:
            nb.rec.text(e)  # must exist; its sha256 goes into the manifest
        want = st.get("document_sha256")
        have = ev.sha256_file(ev.RESEARCH / THM42)
        if want != have:
            raise SystemExit(f"{TH42_STATUS}: status {code!r} refers to THEOREM_v4_2.md sha256 {want}, but the file "
                             f"on disk has {have}; re-verify or reset the status to 'under_verification'")
        nb.get(TH42_STATUS, ("document_sha256",))
        for i in range(len(ev_)):
            nb.get(TH42_STATUS, ("evidence", i))
    return code, TH42_STATUS_TEXT[code]


def build_theory_v42(nb: Numbers):
    g = "theory-v42"
    T = THM42
    have = {it["name"]: it["value"] for it in nb.items}
    tex = {it["name"]: it["tex"] for it in nb.items}

    def need(cond, msg):
        if not cond:
            raise ValueError(f"{g}: check failed: {msg}")

    code, text = _thq_status(nb)
    nb.add(g, "thqStatus", code, text, f"{TH42_STATUS} :: status (allowed: {', '.join(sorted(TH42_STATUS_TEXT))})")
    txt = nb.rec.text(T)
    sup = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁻", "0123456789-")

    def sci(s):  # '9.0 × 10⁻⁷' -> 9e-7
        m = re.fullmatch(r"([0-9.]+) × 10([⁻⁰¹²³⁴⁵⁶⁷⁸⁹]+)", s.strip())
        return float(m.group(1)) * 10.0 ** int(m.group(2).translate(sup))

    # (1) per-key and campaign bounds (Theorem A3.3, (A3.9)); unchanged by blocking-only additions
    pa = r"P\(FC\^\{v4\.1\}_τ\) ≤ b = ([0-9.]+ × 10[⁻⁰¹²³⁴⁵⁶⁷⁸⁹]+) \(키당\),.*?≤ 10·b = ([0-9.]+ × 10[⁻⁰¹²³⁴⁵⁶⁷⁸⁹]+) \(캠페인\)\s+\*\*\(A3\.9\)\*\*"
    b = sci(nb.rec.regex(T, pa, 1, cast=str))
    bc = sci(nb.rec.regex(T, pa, 2, cast=str))
    need(abs(b - have["boundPerKey"]) < 1e-15 and abs(bc - 10 * b) < 1e-15, "theorem bound vs boundPerKey")
    nb.derived(g, "thqPerKey", b, f_sci(1), f"{T} :: regex (A3.9) per-key bound (= boundPerKey)")
    nb.derived(g, "thqCampaign", bc, f_sci(1), f"{T} :: regex (A3.9) campaign bound (= 10 x per-key)")
    for pat, msg in ((r"\*\*보조정리 A3\.1 \(막기\)\.\*\*", "blocking lemma A3.1"),
                     (r"\*\*정리 B0 \(v4\.2의 키당 상한\)\.\*\*", "Theorem B0"),
                     (r"\*\*보조정리 B1\.2 \(막기만 한다\)\.\*\*", "duplicate-key rule blocks only (B1.2)"),
                     (r"\*\*전제 \(INT\) \(결정 경로 무결성\)\.\*\*", "assumption (INT)")):
        need(re.search(pat, txt), msg)
    # (2) corrected KF law (Proposition A1): L_KF(u, v) = 1[u = 0] F_16(1/32 - v/16)
    kfm = re.search(r"L_KF\(u, v\) = 1\[u = 0\]·F_(\d+)\(1/(\d+) − v/(\d+)\)", txt)
    need(kfm and kfm.group(1) == kfm.group(3), "corrected KF law (A1.1)")
    mM, phi_inv = int(kfm.group(1)), int(kfm.group(2))
    need(mM == 2 ** 4 and phi_inv == 2 * mM, "KF law parameters: M = 2^(b-register bits), phase 1/(2M)")
    nb.derived(g, "thqKfM", mM, f_int, f"{T} :: regex (A1.1) F_M index (= v denominator)")
    nb.derived(g, "thqKfPhiInv", phi_inv, f_int, f"{T} :: regex (A1.1) phase 1/x of the KF kick")
    p0 = nb.rec.regex(T, r"P\(v = 0\) = P\(v = 1\) = F_16\(1/32\) = 1/\(256·sin²\(π/32\)\) = ([0-9.]+)\s+\*\*\(A1\.2\)\*\*",
                      1, cast=float)
    exact = 1.0 / (256.0 * math.sin(math.pi / 32) ** 2)
    need(abs(p0 - exact) < 5e-6, "P(v = 0) differs from 1/(256 sin^2(pi/32))")
    tv = nb.rec.regex(T, r"TVD\(L_KF, δ_\(0,0\)\) = 1 − L_KF\(0, 0\) = ([0-9.]+)\s+\*\*\(A1\.3\)\*\*", 1, cast=float)
    need(abs(tv - (1 - exact)) < 5e-6, "TVD differs from 1 - F_16(1/32)")
    nb.derived(g, "thqKfPZero", exact, f_fix(5), f"1/(256 sin^2(pi/32)) (exact); = {T} :: regex (A1.2)")
    nb.derived(g, "thqKfTvd", 1 - exact, f_fix(5), f"1 - 1/(256 sin^2(pi/32)) (exact); = {T} :: regex (A1.3)")
    # (3) exact randomisation p-value for the joint outcome (Theorem B2, Corollary B2.1)
    nperm = math.factorial(int(have["numKeys"]))
    a = sci(nb.rec.regex(T, r"P\(모든 t에서 C′_t = σ\(t\) ∣ Rep\) ≤ 1/10! = ([0-9.]+ × 10[⁻⁰¹²³⁴⁵⁶⁷⁸⁹]+)\s+\*\*\(B2\.18\)\*\*",
                         1, cast=str))
    need(abs(a - 1 / nperm) < 5e-11, "(B2.18) differs from 1/10!")
    nb.derived(g, "thqRandAll", 1 / nperm, f_sci(2), f"1/numKeys! (exact); = {T} :: regex (B2.18)")
    rd = nb.rec.regex(T, r"\(U_σ\)와 \(H_C\) 아래에서  P\(p ≤ 10([⁻⁰¹²³⁴⁵⁶⁷⁸⁹]+) ∣ Rep\) ≤ 2/10! = ([0-9.]+ × 10[⁻⁰¹²³⁴⁵⁶⁷⁸⁹]+)\s+"
                         r"\*\*\(B2\.21\)\*\*", 1, cast=str)
    thr = 10.0 ** int(rd.translate(sup))
    rb = sci(nb.rec.regex(T, r"P\(p ≤ 10[⁻⁰¹²³⁴⁵⁶⁷⁸⁹]+ ∣ Rep\) ≤ 2/10! = ([0-9.]+ × 10[⁻⁰¹²³⁴⁵⁶⁷⁸⁹]+)\s+\*\*\(B2\.21\)\*\*", 1,
                          cast=str))
    # exact: p <= thr  <=>  no false certification after rule (a) and r >= rmin with (10-r)!/10! <= thr
    rmin = min(r for r in range(0, int(have["numKeys"]) + 1) if math.factorial(int(have["numKeys"]) - r) / nperm <= thr)
    need(nb.rec.regex(T, r"p ≤ 10⁻⁶  ⇔  \(F′ = 0이고 r ≥ (\d+)\)", 1, cast=int) == rmin, "(B2.19) r_min")
    worst = max(math.factorial(int(have["numKeys"]) - r) for r in range(rmin, int(have["numKeys"]) + 1)) / nperm
    need(abs(rb - worst) < 5e-11, "(B2.21) differs from the exact maximum")
    nb.derived(g, "thqReadThr", thr, f_sci(0), f"{T} :: regex (B2.21) pre-fixed reading p <= threshold")
    nb.derived(g, "thqReadMinR", rmin, f_int, "smallest r with (numKeys - r)!/numKeys! <= thqReadThr (exact); = "
               f"{T} :: regex (B2.19)")
    nb.derived(g, "thqReadBound", worst, f_sci(2), f"max over r >= thqReadMinR of (numKeys - r)!/numKeys! (exact); = "
               f"{T} :: regex (B2.21)")
    nmin = min(math.factorial(int(have["numKeys"]) - r) * (r * (int(have["numKeys"]) - r) + 1)
               for r in range(1, int(have["numKeys"])))
    fmin = sci(nb.rec.regex(T, r"F′ ≥ 1이면  p ≥ 10/10! = ([0-9.]+ × 10[⁻⁰¹²³⁴⁵⁶⁷⁸⁹]+)", 1, cast=str))
    need(abs(fmin - nmin / nperm) < 5e-10, "(B2.20) differs from the exact minimum")
    nb.derived(g, "thqFalseMinP", nmin / nperm, f_sci(2), "min over 1 <= r <= numKeys-1 of (numKeys-r)! (r(numKeys-r)+1)"
               f" / numKeys! (exact; (B2.22)); = {T} :: regex (B2.20)")
    need(re.search(r"1과 3은 서로 다른 귀무에 대한 진술이다\. 두 수를 곱하거나 더해 하나의 오류율로 보고하지 않는다", txt),
         "separate nulls (B3)")
    # (4) the not-covered list: validate THEOREM_v4_2 §A6 and set thqNotCovered from frozen THEOREM_v4_4 §F (24 items)
    sec = txt.split("### A6. 덮이지 않는 것", 1)[1].split("**비고 A6.1", 1)[0]
    rows = re.findall(r"^\| (\d+) \| ", sec, re.M)
    need(rows and [int(r) for r in rows] == list(range(1, len(rows) + 1)), "A6 rows numbered 1..n")
    for k, pat in ((1, r"표적에만 걸리는 키 무관 의존"), (4, r"Job B 슬롯에 묶인 잡음"), (8, r"드리프트"),
                   (15, r"결정 경로 무결성 \(INT\)")):
        need(re.search(rf"^\| {k} \| {pat}", sec, re.M), f"A6 row {k}")
    thm44_txt = nb.rec.text("r6_m4_redesign/w18_campaign_v4_4/theory/THEOREM_v4_4.md")
    sec44 = thm44_txt.split("## F. Not covered (honest list)", 1)[1].split("## G. Evidence index", 1)[0]
    rows44 = re.findall(r"^(\d+)\. ", sec44, re.M)
    need(rows44 and [int(r) for r in rows44] == list(range(1, len(rows44) + 1)) and len(rows44) == 24,
         "THEOREM_v4_4 §F items numbered 1..24")
    nb.derived(g, "thqNotCovered", len(rows44), f_int,
               "items in r6_m4_redesign/w18_campaign_v4_4/theory/THEOREM_v4_4.md :: section F")
    # status line of the document itself
    need(re.search(r"사람 검토는 없다\.", txt), "document says: no human review")
    need(f_sci(1)(b) == tex["boundPerKey"], "thqPerKey prints unlike boundPerKey")


# ---- caption numbers of fig10_stress_v41 (w13 protocol p4 stress) ------------------------------
def build_fig_stress_v41(nb: Numbers):
    g = "fig-stress-v41"
    F = V41_PROTO
    st = nb.node(F)["stress"]

    def need(cond, msg):
        if not cond:
            raise ValueError(f"{g}: check failed: {msg}")

    pts = {nb.get(F, ("stress", i, "point")): i for i in range(len(st))}
    need(len(pts) == len(st), "stress points not unique")
    nb.derived(g, "sfvPoints", len(st), f_int, f"len({F} :: stress)")
    wk = [k for k in nb.node(F)["stress"][0].keys() if re.fullmatch(r"v4_wilson\d+", k)]
    need(len(wk) == 1, "one Wilson field")
    nb.derived(g, "sfvConfLevel", int(wk[0][len("v4_wilson"):]) / 100, f_pct(0),
               f"level in the key name {F} :: stress > [] > {wk[0]}")

    def row(prefix, setting):
        k = [p for p in pts if p.startswith(prefix) and nb.get(F, ("stress", pts[p], "setting")) == setting]
        need(len(k) == 1, f"one stress row {prefix} / {setting}")
        return pts[k[0]], f"{F} :: stress > [point {k[0]!r}]"

    for nm, prefix, setting in (("Mul", "mul10 eps=0.4725", "K-good"), ("Map", "map:2,8 eps=0.45", "K-median"),
                                ("Slot", "slot: copy eps=0.20 on Job B slots 0-9", "K-median"),
                                ("Tgt", "positive control: copy eps=0.20 on targets only", "K-median")):
        i, src = row(prefix, setting)
        nb.derived(g, f"sfv{nm}T", nb.get(F, ("stress", i, "trials")), f_int, src + " > trials")
        nb.derived(g, f"sfv{nm}RevOne", nb.get(F, ("stress", i, "v4_false_cert")), f_int, src + " > v4_false_cert")
        nb.derived(g, f"sfv{nm}VFourOne", nb.get(F, ("stress", i, "v41_false_cert")), f_int, src + " > v41_false_cert")
    i, src = row("mul10 eps=0.4725", "K-good")
    nb.derived(g, "sfvMulRaw", nb.get(F, ("stress", i, "raw_false_v4")), f_int, src + " > raw_false_v4 (rule S alone)")
    need(nb.get(F, ("stress", i, "raw_false_v41")) == nb.get(F, ("stress", i, "raw_false_v4")), "raw counts differ")
    # common-mode points (same map on every PUB; not slot-bound, not the target-only control) where rev 1 leaks
    cm = [p for p in pts if not p.startswith("slot:") and not p.startswith("positive control")]
    leak = [p for p in cm if nb.get(F, ("stress", pts[p], "v4_false_cert")) > 0]
    need(all(nb.get(F, ("stress", pts[p], "v41_false_cert")) == 0 for p in cm), "v4.1 leaks on a common-mode point")
    nb.derived(g, "sfvLeakPoints", len(leak), f_int, f"count of common-mode points of {F} :: stress with "
               "v4_false_cert > 0 (all have v41_false_cert = 0)")
    # every common-mode point: v4.1 <= rev 1 (blocking only) -- checked, not printed
    for p, i in pts.items():
        need(nb.get(F, ("stress", i, "v41_false_cert")) <= nb.get(F, ("stress", i, "v4_false_cert")),
             f"v4.1 exceeds rev 1 at {p}")
    need(nb.get(F, ("simulation_only",)) is True and nb.get(F, ("submitted_to_ibm",)) is False, "protocol scope")


# ---- caption numbers of fig11_budget (v4.1 H4; DRAFT v4.2 caps) --------------------------------
def build_fig_budget(nb: Numbers):
    g = "fig-budget"
    C, FR = CAPS42, CAPS42_FRAG
    have = {it["name"]: it["value"] for it in nb.items}

    def need(cond, msg):
        if not cond:
            raise ValueError(f"{g}: check failed: {msg}")

    need(str(nb.get(FR, ("status",))).startswith("DRAFT"), "the v4.2 budget fragment is no longer marked DRAFT; "
         "revise the caption (it says draft)")
    need(nb.get(C, ("all_checks_true",)) is True, "caps checks")
    need(nb.get(C, ("registration", "sha256")) == nb.get(V_EVAL4, ("registration_sha256",)), "caps base registration")
    lim = nb.derived(g, "bgtLimit", nb.get(FR, ("limit_s",)), f_int, f"{FR} :: limit_s")
    need(lim == have["critElimitS"], "limit differs from critElimitS")
    nb.derived(g, "bgtAllow", nb.get(FR, ("allowance_s",)), f_int, f"{FR} :: allowance_s")
    v41p = nb.derived(g, "bgtVFourOnePre", nb.get(FR, ("v41_comparison", "v41_with_prejob_inside_s", "with_prejob_30")),
                      f_int, f"{FR} :: v41_comparison > v41_with_prejob_inside_s > with_prejob_30")
    need(nb.get(FR, ("v41_comparison", "v41_caps", "A")) + nb.get(FR, ("v41_comparison", "v41_caps", "B"))
         + nb.get(FR, ("v41_comparison", "v41_prejob_cap_s")) == v41p, "v4.1 pre-job sum")
    tb = nb.node(FR)["paths"]["table"]
    nb.derived(g, "bgtDraftPaths", len(tb), f_int, f"len({FR} :: paths > table)")
    wc = nb.derived(g, "bgtDraftWorstCap", nb.get(FR, ("paths", "worst_cap_sum_s")), f_int,
                    f"{FR} :: paths > worst_cap_sum_s")
    wr = nb.derived(g, "bgtDraftWorstReserve", nb.get(FR, ("paths", "worst_reserve_sum_s")), f_int,
                    f"{FR} :: paths > worst_reserve_sum_s")
    need(max(nb.get(FR, ("paths", "table", i, "cap_sum_s")) for i in range(len(tb))) == wc
         and max(nb.get(FR, ("paths", "table", i, "reserve_sum_s")) for i in range(len(tb))) == wr
         and wr <= lim, "draft path table")
    nb.derived(g, "bgtDraftAttempt", nb.get(FR, ("worst_totals", "attempt_all_jobs_s")), f_int,
               f"{FR} :: worst_totals > attempt_all_jobs_s")
    nb.derived(g, "bgtDraftPre", nb.get(FR, ("caps", "PRE")), f_int, f"{FR} :: caps > PRE")
    nb.derived(g, "bgtDraftBreakEven", nb.get(FR, ("variant", "S", "binding_c_star_ms")), f_fix(2),
               f"{FR} :: variant > S > binding_c_star_ms")
    need(nb.get(FR, ("variant", "chosen")) == "S", "draft variant S")


_build_paper_before_v04 = build_paper


def build_paper(nb: Numbers):  # noqa: F811 -- chained wrapper (see block comment above)
    _build_paper_before_v04(nb)
    build_fable_v41(nb)
    build_theory_v42(nb)
    build_fig_stress_v41(nb)
    build_fig_budget(nb)


SYNONYM_MACROS_V04 = [
    ("vfoCapA", "rhJobACap"), ("vfoCapB", "rhJobBCap"), ("vfoCapSum", "rhCapSum"),
    ("vfoBound", "boundPerKey", "thqPerKey"), ("vfoBoundCampaign", "thqCampaign"),
    ("vfoBaseShaShort", "rhRevOneSha"), ("vfoCapSumPre", "bgtVFourOnePre"), ("bgtLimit", "critElimitS"),
]
M4H_SYNONYMS_V04 = [("vfoBoundCampaign", "MfourHHFiveBoundCampaign"), ("fblCliffP", "MfourHRhParCliffP"),
                    ("fblCliffFactor", "MfourHRhParCliffFactor")]

_add_m4h_before_v04 = add_m4h


def add_m4h(nb: Numbers, mode: str) -> dict:  # noqa: F811 -- wrapper; main() looks it up at call time
    info = _add_m4h_before_v04(nb, mode)
    v41 = add_v41(nb, os.environ.get("V41_MODE", "auto"))
    V41_STATE.clear()
    V41_STATE.update(v41)
    tex = {it["name"]: it["tex"] for it in nb.items}
    groups = [gr for gr in SYNONYM_MACROS_V04 if v41["used"] or not any(m.startswith("vfo") for m in gr)]
    _cons_v03_check(tex, groups, [], "v0.4 macros")
    if info["used"]:
        mg = [gr for gr in M4H_SYNONYMS_V04 if v41["used"] or not any(m.startswith("vfo") for m in gr)]
        _cons_v03_check(tex, mg, [], "v0.4 macros vs M4H")
    info["v41"] = v41
    return info


# ===========================================================================
# v0.5 block -- campaign v4.2 (V-eval5 NOT REACHED), frozen campaign v4.3
# (Decision H-D8, V-eval6 REACHED in-model conditionally, package_ready: true),
# THEOREM_v4_3.md, independent high-resolution v_h7plus_check (CONFIRMED; F3
# NOT CONFIRMED), and R9 out-of-model robustness / backup / frontier synthesis
# (REPORT_R9.md).  Added 2026-12-08.
#
# Macro groups and prefixes:
#   vft  (group "V42-eval5")    Campaign v4.2 V-eval5 verdict & H3/package defects.
#   vfr  (group "V43")          Campaign v4.3 frozen registration & V-eval6 parts.
#        Gated by V43_MODE (env var, default 'auto'; build_all.sh sets 'require'):
#        every vfr macro fills ONLY if (1) v_eval6/results.json is final REACHED
#        with package_ready=true, (2) campaign_v4_3.json on disk, .sha256,
#        revisions, f3_freeze.json, and all 6 v_eval6_parts share the exact same
#        registration sha256 (668b8444...), (3) THEOREM_v4_3.md sha256 matches
#        on disk, freeze, judge, and H3H5, and (4) MILESTONE_H.md records the
#        V-eval6 verdict for that exact sha256.  Otherwise all vfr macros print
#        \VFourThreePending (auto/off) or stop the build (require).
#   vhp  (group "H7plus-check") Independent high-res Aer verification (v_h7plus_check).
#   rnr  (group "R9-robustness") Checker-confirmed R9 robustness, L-direct backup,
#        hardware-standard frontier, and Heron r2 model-based probability bands.
#
# Privacy: NEVER read file-ID-bearing subtrees (such as v_eval5_parts/H3H5
# laws.checks.sha256_detail or v_eval6_parts/H8 delivered_circuits / short_ids).
# Simulation-only results under assumed noise models; must stay above __main__.
# ===========================================================================

V42_EVAL5 = "r6_m4_redesign/verification/v_eval5/results.json"
V42_EVAL5_H3H5 = "r6_m4_redesign/verification/v_eval5_parts/H3H5/results.json"
V43_DIR = "r6_m4_redesign/w15_campaign_v4_3/"
V43_REG = V43_DIR + "campaign_v4_3.json"
V43_SHAFILE = V43_DIR + "campaign_v4_3.sha256"
V43_REVS = V43_DIR + "campaign_v4_3_revisions.json"
V43_FREEZE = V43_DIR + "freeze/out/f3_freeze.json"
V43_THM = V43_DIR + "theory/THEOREM_v4_3.md"
V_EVAL6 = "r6_m4_redesign/verification/v_eval6/results.json"
V_EVAL6_PART = "r6_m4_redesign/verification/v_eval6_parts/{}/results.json"
V_EVAL6_PARTS = ("H1H2", "H3H5", "H4H6", "H8", "REHEARSE", "AUDIT")
V_EVAL6_H1H2_OUT = "r6_m4_redesign/verification/v_eval6_parts/H1H2/out/{}"
V_H7PLUS_CHK = "r6_m4_redesign/verification/v_h7plus_check/results.json"
R9_RES = "r9_robustness/results.json"
V43_TEXT_VERDICT = "REACHED (in-model, conditionally)"
V43_STATE: dict = {}


def build_v42_v_eval5(nb: Numbers):
    g = "V42-eval5"
    E5 = V42_EVAL5
    H35 = V42_EVAL5_H3H5
    MSH = MILESTONE_H

    def need(cond, msg):
        if not cond:
            raise ValueError(f"{g}: check failed: {msg}")

    need(nb.get(E5, ("status",)) == "final", "V-eval5 status is not final")
    vd = nb.get(E5, ("verdict",))
    need(vd == "NOT REACHED", f"unexpected V-eval5 verdict {vd!r}")
    need(nb.get(E5, ("package_ready",)) is False, "V-eval5 package_ready should be false")
    need(nb.get(E5, ("ibm_submissions",)) == 0 and nb.get(E5, ("credentials_used",)) is False, "V-eval5 scope")
    sha = nb.get(E5, ("registration_sha256",))
    need(isinstance(sha, str) and re.fullmatch(r"[0-9a-f]{64}", sha), "V-eval5 registration sha256")
    ms = nb.rec.text(MSH)
    need(re.search(r"^### V-eval5 판정 — 미도달 \(캠페인 v4\.2", ms, re.M) and sha in ms,
         "MILESTONE_H.md lacks V-eval5 record matching sha256")

    nb.add(g, "vftVerdict", vd, lambda v: v.lower(), f"{E5} :: verdict")
    nb.add(g, "vftShaShort", sha[:8], str, f"{E5} :: registration_sha256 (first 8 hex)")
    nb.add(g, "vftShaTail", sha[-7:], str, f"{E5} :: registration_sha256 (last 7 hex)")
    nb.derived(g, "vftBlockers", len(nb.node(E5)["package_blockers"]), f_int,
               f"len({E5} :: package_blockers)")
    nb.derived(g, "vftGuesses", len(nb.node(E5)["operator_guesses_counted_as_package_defects"]), f_int,
               f"len({E5} :: operator_guesses_counted_as_package_defects)")

    # H3 outcomes (only reading H3 and probe_F8, never laws.checks.sha256_detail)
    for scen, nm in (("honest|K-median", "Kmed"), ("honest|K-layered", "Klay"),
                     ("honest|K-median-x1.5", "X"), ("honest-noprobe|K-median-x1.5", "XNoProbe")):
        p = nb.num(g, f"vft{nm}P", H35, ("H3", scen, "P"), f_fix(4), f"V-eval5 H3 {scen}")
        if scen == "honest|K-median-x1.5":
            need(f"{p:.4f}" in nb.get(E5, ("criteria", "H3", "basis")), "V-eval5 judge x1.5 mismatch")
    nb.num(g, "vftXFEightFails", H35, ("H3", "honest|K-median-x1.5", "probe_F8_fail"), f_int,
           "P1 probe F8 DO_NOT_START counts at K-median x1.5 in v4.2")
    nb.num(g, "vftKmedAdvPct", H35, ("probe_F8", "per_setting", "K-median", "P_other_placement_advised"),
           f_pct(1), "v4.2 P1 advisory rate at K-median")
    h3node = nb.node(H35)["H3"]
    tr_all = sum(nb.get(H35, ("H3", k, "n")) for k in h3node.keys())
    fc_all = sum(nb.get(H35, ("H3", k, "reported_false")) for k in h3node.keys())
    need(fc_all == 0 and f"{tr_all:,} campaigns" in nb.get(E5, ("criteria", "H3", "basis")),
         "V-eval5 H3 totals vs judge")
    nb.derived(g, "vftTrialsAll", tr_all, f_int, f"sum {H35} :: H3 > * > n")
    nb.derived(g, "vftFalse", fc_all, f_int, f"sum {H35} :: H3 > * > reported_false")
    nb.derived(g, "vftKmedN", nb.get(H35, ("H3", "honest|K-median", "n")), f_int,
               f"{H35} :: H3 > honest|K-median > n")
    m_cap = re.search(r"PRE cap (\d+) s\); worst cap sum (\d+) s", nb.get(E5, ("criteria", "H4", "basis")))
    need(m_cap is not None, "V-eval5 H4 cap regex")
    nb.derived(g, "vftPreCap", int(m_cap.group(1)), f_int, f"{E5} :: criteria > H4 > basis (PRE cap)")
    nb.derived(g, "vftCapWorst", int(m_cap.group(2)), f_int, f"{E5} :: criteria > H4 > basis (worst cap sum)")


def _v43_collect(nb: Numbers) -> list:
    """All gated v4.3 macros as (name, value, fmt, source, note); raises on any failed check."""
    out = []
    names = set()

    def put(name, value, fmt, source, note=""):
        if name in names:
            raise ValueError(f"duplicate v4.3 macro {name}")
        names.add(name)
        out.append((name, value, fmt, source, note))
        return value

    def need(cond, msg):
        if not cond:
            raise ValueError(f"v4.3 gate: {msg}")

    E6 = V_EVAL6
    P = {p: V_EVAL6_PART.format(p) for p in V_EVAL6_PARTS}
    H1O = {k: V_EVAL6_H1H2_OUT.format(fn) for k, fn in (
        ("v1", "v1_h1_delivery.json"),
        ("v2", "v2_h2_pins_leakscan.json"),
        ("v3", "v3_h2c_tamper.json"),
        ("v4", "v4_h2def_seals_burn_enum.json"),
    )}
    MSH = MILESTONE_H

    # ---- (1) Final judge record & frozen registration SHA-256 continuity ---------------
    need(nb.get(E6, ("status",)) == "final", "V-eval6 status is not 'final'")
    vd = nb.get(E6, ("verdict",))
    need(vd == V43_TEXT_VERDICT, f"V-eval6 verdict {vd!r} != {V43_TEXT_VERDICT!r}")
    vds = nb.get(E6, ("verdict_short",))
    need(vds == "REACHED", f"V-eval6 verdict_short {vds!r}")
    need(nb.get(E6, ("package_ready",)) is True, "V-eval6 package_ready is not True")
    need(nb.get(E6, ("ibm_submissions",)) == 0 and nb.get(E6, ("credentials_used",)) is False, "V-eval6 sim-only")
    need(nb.get(E6, ("cross_model_verification",)) is True and nb.get(E6, ("human_review",)) is False,
         "V-eval6 provenance flags")
    need(nb.get(E6, ("registration", "all_parts_same_sha256_start_and_end")) is True, "V-eval6 parts sha flag")

    sha = nb.get(E6, ("registration_sha256",))
    need(isinstance(sha, str) and re.fullmatch(r"[0-9a-f]{64}", sha), "V-eval6 registration_sha256")
    need(nb.get(E6, ("registration", "sha256_on_disk_start")) == sha
         and nb.get(E6, ("registration", "sha256_on_disk_end")) == sha, "V-eval6 start/end sha")
    # Touch campaign_v4_3.json through recorder so its disk sha256 is verified & logged
    rt_pin = nb.get(V43_REG, ("operator_chain", "runtime", "pin"))
    disk = nb.rec.files[ev._rel(ev.RESEARCH / V43_REG)]["sha256"]
    need(disk == sha, "campaign_v4_3.json on disk differs from V-eval6 registration_sha256")
    need(nb.rec.regex(V43_SHAFILE, r"^([0-9a-f]{64})\s", 1, cast=str, flags=re.M) == sha,
         "campaign_v4_3.sha256 differs")
    revs = nb.node(V43_REVS)
    need(nb.get(V43_REVS, (len(revs) - 1, "new_sha256")) == sha, "campaign_v4_3_revisions last entry differs")
    need(nb.get(V43_FREEZE, ("sha256",)) == sha
         and nb.get(V43_FREEZE, ("after", "read_back", "sha256")) == sha, "f3_freeze.json sha differs")

    thm_sha = nb.get(E6, ("registration", "theory_supplement_sha256"))
    nb.rec.text(V43_THM)
    thm_disk = nb.rec.files[ev._rel(ev.RESEARCH / V43_THM)]["sha256"]
    need(thm_disk == thm_sha and nb.get(V43_FREEZE, ("theorem_sha256",)) == thm_sha
         and nb.get(P["H3H5"], ("targets_verified", "theorem_v4_3_sha256")) == thm_sha,
         "THEOREM_v4_3.md sha256 mismatch")

    # ---- (2) All 6 V-eval6 parts match the exact same registration SHA-256 --------------
    need(nb.get(P["H1H2"], ("registration", "sha256_start")) == sha
         and nb.get(P["H1H2"], ("registration", "sha256_end")) == sha, "H1H2 sha")
    need(nb.get(P["H3H5"], ("targets_verified", "campaign_v4_3_sha256")) == sha, "H3H5 sha")
    need(nb.get(P["H4H6"], ("target", "registration_sha256")) == sha, "H4H6 sha")
    need(nb.get(P["H8"], ("target_registration", "sha256_start")) == sha
         and nb.get(P["H8"], ("target_registration", "sha256_end")) == sha, "H8 sha")
    need(nb.get(P["REHEARSE"], ("target", "registration_sha256_start")) == sha
         and nb.get(P["REHEARSE"], ("target", "registration_sha256_end")) == sha, "REHEARSE sha")
    need(nb.get(P["AUDIT"], ("targets", "campaign_v4_3.json", "sha256")) == sha
         and nb.get(P["AUDIT"], ("targets", "campaign_v4_3.json", "verified")) is True, "AUDIT sha")

    # ---- (3) Verify criteria verdicts across judge and parts ----------------------------
    crit = nb.node(E6)["criteria"]
    need(list(crit.keys()) == [f"H{i}" for i in range(1, 9)], "V-eval6 criteria keys H1..H8")
    for h in crit.keys():
        need(str(nb.get(E6, ("criteria", h, "verdict"))).startswith("MET"), f"V-eval6 {h} not MET")
    need(nb.get(P["H1H2"], ("top_verdicts", "H1")) == "MET"
         and nb.get(P["H1H2"], ("top_verdicts", "H2")) == "MET", "H1H2 top verdicts")
    need(nb.get(P["H3H5"], ("verdicts", "H3")) == "MET"
         and nb.get(P["H3H5"], ("verdicts", "H5")) == "MET", "H3H5 verdicts")
    need(nb.get(P["H4H6"], ("verdicts", "H4")) == "MET"
         and nb.get(P["H4H6"], ("verdicts", "H6")) == "MET", "H4H6 verdicts")
    need(nb.get(P["H8"], ("verdicts", "H7", "verdict")) == "MET"
         and nb.get(P["H8"], ("verdicts", "H8", "verdict")) == "MET", "H8 verdicts")

    # ---- (4) MILESTONE_H.md cross-check -------------------------------------------------
    ms = nb.rec.text(MSH)
    hd = re.search(r"^### V-eval6 판정 — 도달 \(모형 안 조건부 충족, 캠페인 v4\.3[^\n]*$", ms, re.M)
    need(hd is not None, "MILESTONE_H.md lacks V-eval6 heading")
    rec6 = ms[hd.start():]
    nxt = re.search(r"^### ", rec6[3:], re.M)
    rec6 = rec6[:nxt.start() + 3] if nxt else rec6
    need(sha in rec6 and "package_ready: true" in rec6, "MILESTONE_H.md V-eval6 record missing sha/package_ready")
    need("하드웨어 실행 준비가 끝났다는 뜻이 아니다" in ms, "MILESTONE_H.md missing not-hardware-ready caveat")

    # ---- Emit macros --------------------------------------------------------------------
    put("vfrVerdict", vd, str, f"{E6} :: verdict (agreed by all 6 parts and MILESTONE_H.md)")
    put("vfrVerdictShort", vds, str, f"{E6} :: verdict_short")
    dt_str = str(nb.get(E6, ("date",))).split()[0]
    need(re.fullmatch(r"\d{4}-\d{2}-\d{2}", dt_str) is not None, f"unexpected date {dt_str!r}")
    put("vfrDate", dt_str, tex_escape, f"{E6} :: date (YYYY-MM-DD)")
    put("vfrShaShort", sha[:8], str, f"{E6} :: registration_sha256 (first 8 hex; = disk sha256 of {V43_REG})")
    put("vfrShaTail", sha[-7:], str, f"{E6} :: registration_sha256 (last 7 hex)")
    put("vfrThmShaShort", thm_sha[:8], str, f"{E6} :: registration > theory_supplement_sha256 (first 8 hex)")
    put("vfrThmShaTail", thm_sha[-8:], str, f"{E6} :: registration > theory_supplement_sha256 (last 8 hex)")
    npins = put("vfrPins", nb.get(V43_FREEZE, ("n_pins",)), f_int, f"{V43_FREEZE} :: n_pins")
    npkg = put("vfrPkgFiles", nb.get(V43_FREEZE, ("n_user_package_files",)), f_int,
               f"{V43_FREEZE} :: n_user_package_files")
    need(nb.get(E6, ("registration", "user_package_files")) == npkg
         and nb.get(H1O["v2"], ("summary", "n_pins_verified")) == npins
         and nb.get(H1O["v2"], ("summary", "n_pkg_files")) == npkg, "pins/package counts")
    put("vfrPkgDigestShort", nb.get(V43_FREEZE, ("user_package_tree_digest",))[:8], str,
        f"{V43_FREEZE} :: user_package_tree_digest (first 8 hex)")
    put("vfrAllowShaShort", nb.get(V43_FREEZE, ("allowlist_sha256",))[:8], str,
        f"{V43_FREEZE} :: allowlist_sha256 (first 8 hex)")
    put("vfrRuntimePin", rt_pin, tex_escape, f"{V43_REG} :: operator_chain > runtime > pin")
    put("vfrParts", len(V_EVAL6_PARTS), f_int, "count of V-eval6 independent verification parts")
    put("vfrIbmSub", nb.get(E6, ("ibm_submissions",)), f_int, f"{E6} :: ibm_submissions")

    j_str = str(nb.get(E6, ("judge",)))
    ma = re.search(r"(Claude Opus [0-9.]+)", j_str)
    mv = re.search(r"(Antigravity) / (Gemini [0-9]+)", j_str)
    need(ma is not None and mv is not None, f"cannot parse models from judge string {j_str!r}")
    put("vfrAuthorModel", ma.group(1), lambda v: v.replace(" ", "~"), f"{E6} :: judge (author model)")
    put("vfrVerifierModel", f"{mv.group(1)} ({mv.group(2)})", lambda v: v.replace("Gemini ", "Gemini~"),
        f"{E6} :: judge (verifier/handoff model)")

    # ---- H1 ----
    put("vfrHOneBlocks", len(nb.node(H1O["v1"])["continuity_v42_to_v43"]["blocks"]), f_int,
        f"len({H1O['v1']} :: continuity_v42_to_v43 > blocks)")
    tv1 = put("vfrHOneTvd", nb.get(H1O["v1"], ("summary", "max_tvd_d1_to_10")), f_sci(2),
              f"{H1O['v1']} :: summary > max_tvd_d1_to_10")
    need(tv1 <= 1e-12, "H1 TVD > 1e-12")
    put("vfrHOneKfTvd", nb.get(H1O["v1"], ("kf_circuit_check", "tvd_from_product_law")), f_sci(1),
        f"{H1O['v1']} :: kf_circuit_check > tvd_from_product_law")

    # ---- H2 ----
    put("vfrHTwoLeakFiles", nb.get(H1O["v2"], ("leakscan", "n_files_scanned")), f_int,
        f"{H1O['v2']} :: leakscan > n_files_scanned")
    lh = put("vfrHTwoLeakHits", nb.get(H1O["v2"], ("summary", "leakscan_findings")), f_int,
             f"{H1O['v2']} :: summary > leakscan_findings")
    need(lh == 0, "H2 leakscan findings != 0")
    tok = put("vfrHTwoTamperOk", nb.get(H1O["v3"], ("summary", "n_ok")), f_int,
              f"{H1O['v3']} :: summary > n_ok")
    ttot = put("vfrHTwoTamperTotal", nb.get(H1O["v3"], ("summary", "n_tamper_cases")), f_int,
               f"{H1O['v3']} :: summary > n_tamper_cases")
    tcan = put("vfrHTwoTamperCanary", nb.get(H1O["v3"], ("summary", "n_canary_executed")), f_int,
               f"{H1O['v3']} :: summary > n_canary_executed")
    need(tok == ttot and tcan == 0, "H2c tamper checks")
    put("vfrHTwoEnumPerms", nb.get(H1O["v4"], ("summary", "n_joint_perms_enumerated")), f_int,
        f"{H1O['v4']} :: summary > n_joint_perms_enumerated")
    put("vfrHTwoEnumHashes", nb.get(H1O["v4"], ("summary", "total_sha256_evaluated")), f_int,
        f"{H1O['v4']} :: summary > total_sha256_evaluated")
    ehits = (nb.get(H1O["v4"], ("summary", "inst_public_hits"))
             + nb.get(H1O["v4"], ("summary", "stopped_return_public_hits"))
             + nb.get(H1O["v4"], ("summary", "happy_return_public_hits")))
    need(ehits == 0 and nb.get(H1O["v4"], ("summary", "posctrl_all_6_unique")) is True, "H2f enum hits")
    put("vfrHTwoEnumHits", ehits, f_int, f"sum of public/stopped/happy enum hits in {H1O['v4']} :: summary")

    # ---- H3 ----
    H35 = P["H3H5"]
    for scen, nm in (("K-median", "Kmed"), ("K-layered", "Klay"), ("K-median-x1.5", "X")):
        put(f"vfrHThree{nm}P", nb.get(H35, ("H3", "required_targets", scen, "p_success")), f_fix(4),
            f"{H35} :: H3 > required_targets > {scen} > p_success")
        need(nb.get(H35, ("H3", "required_targets", scen, "met")) is True, f"H3 {scen} not met")
    put("vfrHThreeKmedN", nb.get(H35, ("H3", "required_targets", "K-median", "n_campaigns")), f_int,
        f"{H35} :: H3 > required_targets > K-median > n_campaigns")
    put("vfrHThreeKmedWLo", nb.get(H35, ("H3", "required_targets", "K-median", "wilson95", 0)), f_fix(4),
        f"{H35} :: H3 > required_targets > K-median > wilson95 > 0")
    put("vfrHThreeXWLo", nb.get(H35, ("H3", "required_targets", "K-median-x1.5", "wilson95", 0)), f_fix(4),
        f"{H35} :: H3 > required_targets > K-median-x1.5 > wilson95 > 0")
    put("vfrHThreeXTwoP", nb.get(H35, ("H3", "all_scenarios_summary", "K-median-x2", "p_success_with_sim_region_block")),
        f_fix(4), f"{H35} :: H3 > all_scenarios_summary > K-median-x2 > p_success_with_sim_region_block")
    put("vfrHThreeTrialsAll", nb.get(H35, ("H3", "totals", "total_campaigns")), f_int,
        f"{H35} :: H3 > totals > total_campaigns")
    fc3 = put("vfrHThreeFalse", nb.get(H35, ("H3", "totals", "total_false_reported_campaigns")), f_int,
              f"{H35} :: H3 > totals > total_false_reported_campaigns")
    fc3r = put("vfrHThreeFalseRaw", nb.get(H35, ("H3", "totals", "total_false_raw_targets")), f_int,
               f"{H35} :: H3 > totals > total_false_raw_targets")
    need(fc3 == 0 and fc3r == 0, "H3 false certs != 0")

    f8_alpha = put("vfrFEightAlpha", nb.get(V43_REG, ("operator_chain", "probe_rules", "F8_calibration",
                                                      "alpha_do_not_start_total")), f_fix(2),
                   f"{V43_REG} :: operator_chain > probe_rules > F8_calibration > alpha_do_not_start_total")
    f8_ub = put("vfrFEightCornerUb", nb.get(H35, ("H3", "f8_probe_verification", "sim_corner_slow", "exact_ub_dns")),
                f_fix(5), f"{H35} :: H3 > f8_probe_verification > sim_corner_slow > exact_ub_dns")
    need(_v41_close(f8_ub, nb.get(V43_REG, ("operator_chain", "probe_rules", "F8_calibration",
                                            "do_not_start_exact_union_bound_at_worst_corner")), tol=1e-9)
         and f8_ub <= f8_alpha, "F8 exact UB mismatch")
    put("vfrFEightCornerMc", nb.get(H35, ("H3", "f8_probe_verification", "sim_corner_slow", "mc_dns_rate")),
        f_fix(5), f"{H35} :: H3 > f8_probe_verification > sim_corner_slow > mc_dns_rate")
    put("vfrFEightOutEroVal", 0.070, f_fix(3),
        f"key name {H35} :: H3 > f8_probe_verification > out_ero_0_070")
    put("vfrFEightOutEroP", nb.get(H35, ("H3", "f8_probe_verification", "out_ero_0_070", "mc_dns_rate")),
        f_fix(5), f"{H35} :: H3 > f8_probe_verification > out_ero_0_070 > mc_dns_rate")
    put("vfrFEightOutResetVal", 0.10, f_fix(2),
        f"key name {H35} :: H3 > f8_probe_verification > out_reset_fail_0_10")
    put("vfrFEightOutResetP", nb.get(H35, ("H3", "f8_probe_verification", "out_reset_fail_0_10", "mc_dns_rate")),
        f_fix(5), f"{H35} :: H3 > f8_probe_verification > out_reset_fail_0_10 > mc_dns_rate")
    put("vfrSimTOneMin", nb.get(V43_REG, ("operator_chain", "settings", "layout", "sim_region", "t1_min_us")),
        f_fix(1), f"{V43_REG} :: operator_chain > settings > layout > sim_region > t1_min_us")
    put("vfrSimTTwoMin", nb.get(V43_REG, ("operator_chain", "settings", "layout", "sim_region", "t2_min_us")),
        f_fix(1), f"{V43_REG} :: operator_chain > settings > layout > sim_region > t2_min_us")

    # ---- H4 ----
    H46 = P["H4H6"]
    H4K = ("H4", "key_numbers")
    need(nb.get(H46, H4K + ("pre_counted_in_480",)) is True
         and nb.get(H46, H4K + ("pre_outside_campaign",)) is False, "H4 PRE inside 480")
    put("vfrHFourWorstCap", nb.get(H46, H4K + ("worst_cap_sum_s",)), f_int, f"{H46} :: H4 > key_numbers > worst_cap_sum_s")
    put("vfrHFourPreCap", nb.get(H46, H4K + ("pre_cap_s",)), f_int, f"{H46} :: H4 > key_numbers > pre_cap_s")
    put("vfrHFourCapA", nb.get(H46, H4K + ("caps_s", "A")), f_int, f"{H46} :: H4 > key_numbers > caps_s > A")
    put("vfrHFourCapB", nb.get(H46, H4K + ("caps_s", "B")), f_int, f"{H46} :: H4 > key_numbers > caps_s > B")
    put("vfrHFourCapBMin", nb.get(H46, H4K + ("capB_min_s",)), f_int, f"{H46} :: H4 > key_numbers > capB_min_s")
    put("vfrHFourPaths", nb.get(H46, H4K + ("n_allowed_paths_enumerated",)), f_int,
        f"{H46} :: H4 > key_numbers > n_allowed_paths_enumerated")
    put("vfrHFourReserveSafety", nb.get(H46, H4K + ("worst_reserve_plus_safety_s",)), f_int,
        f"{H46} :: H4 > key_numbers > worst_reserve_plus_safety_s")
    put("vfrHFourPessPub", nb.get(H46, H4K + ("worst_r5_cost_s", "pess_per_pub")), f_fix(1),
        f"{H46} :: H4 > key_numbers > worst_r5_cost_s > pess_per_pub")
    put("vfrHFourBreakEven", nb.get(H46, H4K + ("c_star_rule_ms",)), f_fix(2),
        f"{H46} :: H4 > key_numbers > c_star_rule_ms")
    put("vfrHFourMcTrials", nb.get(H46, H4K + ("mc_sweep_trials",)), f_int,
        f"{H46} :: H4 > key_numbers > mc_sweep_trials")
    v4_viol = put("vfrHFourMcViol", nb.get(H46, H4K + ("mc_sweep_violations_480",)), f_int,
                  f"{H46} :: H4 > key_numbers > mc_sweep_violations_480")
    need(v4_viol == 0 and nb.get(H46, H4K + ("mc_sweep_violations_allowance",)) == 0, "H4 MC violations")
    put("vfrHFourTol", nb.get(H46, H4K + ("tolerance_s",)), f_int, f"{H46} :: H4 > key_numbers > tolerance_s")
    put("vfrHFourPTwoTol", nb.get(H46, H4K + ("p2_tolerance_s",)), f_int, f"{H46} :: H4 > key_numbers > p2_tolerance_s")

    # ---- H5 ----
    put("vfrHFiveBound", nb.get(H35, ("H5", "analytic_bounds", "per_key_bound")), f_sci(1),
        f"{H35} :: H5 > analytic_bounds > per_key_bound")
    put("vfrHFiveBoundCamp", nb.get(H35, ("H5", "analytic_bounds", "campaign_bound")), f_sci(1),
        f"{H35} :: H5 > analytic_bounds > campaign_bound")
    put("vfrHFiveNullTables", nb.get(H35, ("H5", "four_null_families_mc", "grand_total_null_trials")), f_int,
        f"{H35} :: H5 > four_null_families_mc > grand_total_null_trials")
    fc5 = put("vfrHFiveNullFalse", nb.get(H35, ("H5", "four_null_families_mc", "grand_total_false_certifications")),
              f_int, f"{H35} :: H5 > four_null_families_mc > grand_total_false_certifications")
    need(fc5 == 0, "H5 null false certs")
    put("vfrHFiveNullCpUb", nb.get(H35, ("H5", "four_null_families_mc", "grand_total_cp95", "one_sided_95_upper")),
        f_sci(2), f"{H35} :: H5 > four_null_families_mc > grand_total_cp95 > one_sided_95_upper")
    put("vfrHFiveKfgTables", nb.get(H35, ("H5", "four_null_families_mc", "combined_kf_tables_h3_plus_h5", "n_tables")),
        f_int, f"{H35} :: H5 > four_null_families_mc > combined_kf_tables_h3_plus_h5 > n_tables")
    kfa = put("vfrHFiveKfgAlarms", nb.get(H35, ("H5", "four_null_families_mc", "combined_kf_tables_h3_plus_h5",
                                                "kfg_alarms")), f_int,
              f"{H35} :: H5 > four_null_families_mc > combined_kf_tables_h3_plus_h5 > kfg_alarms")
    need(kfa == 0, "H5 KF-G alarms")
    put("vfrHFiveNotCompUnit", nb.get(H35, ("H5", "not_computed_verification", "unit", "unit_cases_tested")), f_int,
        f"{H35} :: H5 > not_computed_verification > unit > unit_cases_tested")
    need(nb.get(H35, ("H5", "not_computed_verification", "unit", "status_mismatches")) == 0
         and nb.get(H35, ("H5", "not_computed_verification", "unit", "secret_message_leaks")) == 0,
         "H5 NOT COMPUTED unit")
    ref_nc = nb.node(H35)["H5"]["not_computed_verification"]["referee_v42_unseal"]
    nc_sum = 0
    for k in ref_nc.keys():
        if isinstance(ref_nc[k], ev.Node) and not ref_nc[k].is_list and "layer1_passed" in ref_nc[k]:
            nc_sum += (nb.get(H35, ("H5", "not_computed_verification", "referee_v42_unseal", k, "layer1_passed"))
                       + nb.get(H35, ("H5", "not_computed_verification", "referee_v42_unseal", k, "layer2_fallback_passed"))
                       + int(bool(nb.get(H35, ("H5", "not_computed_verification", "referee_v42_unseal", k,
                                               "layer2b_double_fallback_ok")))))
    put("vfrHFiveNotCompRef", nc_sum, f_int,
        f"sum of layer1+layer2+layer2b referee_v42.unseal NOT COMPUTED checks in {H35}")

    # ---- H6 ----
    put("vfrHSixCThreeCases", nb.get(H46, ("H6", "details", "s4f_c3_mutation_matrix_total_cases")), f_int,
        f"{H46} :: H6 > details > s4f_c3_mutation_matrix_total_cases")
    put("vfrHSixKReg", len(nb.node(H46)["H6"]["details"]["s4f_k_regressions"]), f_int,
        f"len({H46} :: H6 > details > s4f_k_regressions)")
    h6v = (nb.get(H46, ("H6", "key_numbers", "job_A_forbidden_opens"))
           + nb.get(H46, ("H6", "key_numbers", "job_B_forbidden_opens"))
           + nb.get(H46, ("H6", "key_numbers", "job_A_pyc_created"))
           + nb.get(H46, ("H6", "key_numbers", "job_B_pyc_created")))
    need(h6v == 0, "H6 audit violations")
    put("vfrHSixViol", h6v, f_int, f"sum of forbidden opens and pyc created in {H46} :: H6 > key_numbers")

    # ---- H8 (never touch t1 delivered_circuits or t2 short_ids!) ----
    H8F = P["H8"]
    T6 = ("subreports", "t6_pipeline_faults", "mc_in_scope_summary")
    put("vfrHEightScen", nb.get(H8F, T6 + ("n_scenarios",)), f_int, f"{H8F} :: {' > '.join(T6)} > n_scenarios")
    put("vfrHEightCamp", nb.get(H8F, T6 + ("total_campaigns",)), f_int, f"{H8F} :: {' > '.join(T6)} > total_campaigns")
    fc8 = put("vfrHEightFalse", nb.get(H8F, T6 + ("total_false_cert_campaigns_v43",)), f_int,
              f"{H8F} :: {' > '.join(T6)} > total_false_cert_campaigns_v43")
    need(fc8 == 0, "H8 in-scope false certs")
    put("vfrHEightVFourOneFalse", nb.get(H8F, T6 + ("total_false_cert_v41_counterfactual",)), f_int,
        f"{H8F} :: {' > '.join(T6)} > total_false_cert_v41_counterfactual")
    put("vfrHEightRevOneFalse", nb.get(H8F, T6 + ("total_false_cert_rev1_counterfactual",)), f_int,
        f"{H8F} :: {' > '.join(T6)} > total_false_cert_rev1_counterfactual")
    T6L = ("subreports", "t6_pipeline_faults", "documented_limitation_target_only_mirror")
    put("vfrHEightTgtMirrorFc", nb.get(H8F, T6L + ("false_cert_campaigns_v43",)), f_int,
        f"{H8F} :: {' > '.join(T6L)} > false_cert_campaigns_v43")
    put("vfrHEightTgtMirrorT", nb.get(H8F, T6L + ("n_trials",)), f_int,
        f"{H8F} :: {' > '.join(T6L)} > n_trials")
    put("vfrHEightTgtMirrorJFc", nb.get(H8F, T6L + ("j_claim_with_false_v43",)), f_int,
        f"{H8F} :: {' > '.join(T6L)} > j_claim_with_false_v43")
    put("vfrHEightHappySteps", nb.get(H8F, ("subreports", "t7_frozen_e2e", "happy_path", "n_steps")), f_int,
        f"{H8F} :: subreports > t7_frozen_e2e > happy_path > n_steps")

    # ---- REHEARSE ----
    RF = P["REHEARSE"]
    rv = put("vfrRehVerdict", nb.get(RF, ("verdict",)), str, f"{RF} :: verdict")
    need(rv == "PASS" and nb.get(RF, ("mandatory_rehearsal", "ok")) is True, "REHEARSE not PASS")
    put("vfrRehBlockers", nb.get(RF, ("counts", "blockers")), f_int, f"{RF} :: counts > blockers")
    put("vfrRehMajors", nb.get(RF, ("counts", "majors")), f_int, f"{RF} :: counts > majors")
    put("vfrRehGuesses", nb.get(RF, ("counts", "remaining_blocking_guess_points")), f_int,
        f"{RF} :: counts > remaining_blocking_guess_points")
    put("vfrRehBranchesOk", nb.get(RF, ("mandatory_rehearsal", "branches", "ok")), f_int,
        f"{RF} :: mandatory_rehearsal > branches > ok")
    put("vfrRehBranchesTot", nb.get(RF, ("mandatory_rehearsal", "branches", "total")), f_int,
        f"{RF} :: mandatory_rehearsal > branches > total")
    put("vfrRehPkgOk", nb.get(RF, ("mandatory_rehearsal", "package_all", "ok")), f_int,
        f"{RF} :: mandatory_rehearsal > package_all > ok")
    put("vfrRehPkgTot", nb.get(RF, ("mandatory_rehearsal", "package_all", "total")), f_int,
        f"{RF} :: mandatory_rehearsal > package_all > total")
    put("vfrRehClosedBlockers", nb.get(RF, ("counts", "v_eval5_blockers_resolved")), f_int,
        f"{RF} :: counts > v_eval5_blockers_resolved")
    put("vfrRehClosedGuesses", nb.get(RF, ("counts", "v_eval5_guess_points_resolved")), f_int,
        f"{RF} :: counts > v_eval5_guess_points_resolved")
    need(nb.get(RF, ("counts", "blockers")) == 0 and nb.get(RF, ("counts", "majors")) == 0
         and nb.get(RF, ("counts", "remaining_blocking_guess_points")) == 0, "REHEARSE counts")

    # ---- AUDIT ----
    AF = P["AUDIT"]
    av = put("vfrAudVerdict", nb.get(AF, ("overall_verdict",)), str, f"{AF} :: overall_verdict")
    need(av == "SOUND WITH ISSUES" and nb.get(AF, ("auditor", "fable_5_2_max_rereview_on_v4_3")) is False,
         "AUDIT verdict/provenance")
    ab = put("vfrAudBlockers", nb.get(AF, ("counts", "Blocker")), f_int, f"{AF} :: counts > Blocker")
    am = put("vfrAudMajors", nb.get(AF, ("counts", "Major")), f_int, f"{AF} :: counts > Major")
    an = put("vfrAudNits", nb.get(AF, ("counts", "Nit")), f_int, f"{AF} :: counts > Nit")
    need(ab == 0 and nb.get(E6, ("adversarial_audit", "blockers")) == ab
         and nb.get(E6, ("adversarial_audit", "majors")) == am
         and nb.get(E6, ("adversarial_audit", "nits")) == an, "AUDIT counts vs judge")
    put("vfrAudLensOneM", nb.get(AF, ("lenses", "lens1_theory_and_proof_consistency", "counts", "Major")), f_int,
        f"{AF} :: lenses > lens1_theory_and_proof_consistency > counts > Major")
    put("vfrAudLensTwoM", nb.get(AF, ("lenses", "lens2_hardware_package_soundness", "counts", "Major")), f_int,
        f"{AF} :: lenses > lens2_hardware_package_soundness > counts > Major")
    put("vfrAudLensThreeM", nb.get(AF, ("lenses", "lens3_scope_honesty_and_out_of_model_risk", "counts", "Major")),
        f_int, f"{AF} :: lenses > lens3_scope_honesty_and_out_of_model_risk > counts > Major")
    need("L2-M1 and L3-M2" in nb.get(E6, ("adversarial_audit", "note")), "AUDIT note L2-M1/L3-M2")
    put("vfrAudMajorsOpen", am - 2, f_int, f"vfrAudMajors - 2 (L2-M1 and L3-M2 closed by MILESTONE_H.md update)")
    return out


V43_PLACEHOLDER_NAMES = (
    "vfrVerdict", "vfrVerdictShort", "vfrDate", "vfrShaShort", "vfrShaTail", "vfrThmShaShort", "vfrThmShaTail",
    "vfrPins", "vfrPkgFiles", "vfrPkgDigestShort", "vfrAllowShaShort", "vfrRuntimePin", "vfrParts", "vfrIbmSub",
    "vfrAuthorModel", "vfrVerifierModel",
    "vfrHOneBlocks", "vfrHOneTvd", "vfrHOneKfTvd",
    "vfrHTwoLeakFiles", "vfrHTwoLeakHits", "vfrHTwoTamperOk", "vfrHTwoTamperTotal", "vfrHTwoTamperCanary",
    "vfrHTwoEnumPerms", "vfrHTwoEnumHashes", "vfrHTwoEnumHits",
    "vfrHThreeKmedP", "vfrHThreeKlayP", "vfrHThreeXP", "vfrHThreeKmedN", "vfrHThreeKmedWLo", "vfrHThreeXWLo",
    "vfrHThreeXTwoP", "vfrHThreeTrialsAll", "vfrHThreeFalse", "vfrHThreeFalseRaw",
    "vfrFEightAlpha", "vfrFEightCornerUb", "vfrFEightCornerMc", "vfrFEightOutEroVal", "vfrFEightOutEroP",
    "vfrFEightOutResetVal", "vfrFEightOutResetP",
    "vfrSimTOneMin", "vfrSimTTwoMin",
    "vfrHFourWorstCap", "vfrHFourPreCap", "vfrHFourCapA", "vfrHFourCapB", "vfrHFourCapBMin", "vfrHFourPaths",
    "vfrHFourReserveSafety", "vfrHFourPessPub", "vfrHFourBreakEven", "vfrHFourMcTrials", "vfrHFourMcViol",
    "vfrHFourTol", "vfrHFourPTwoTol",
    "vfrHFiveBound", "vfrHFiveBoundCamp", "vfrHFiveNullTables", "vfrHFiveNullFalse", "vfrHFiveNullCpUb",
    "vfrHFiveKfgTables", "vfrHFiveKfgAlarms", "vfrHFiveNotCompUnit", "vfrHFiveNotCompRef",
    "vfrHSixCThreeCases", "vfrHSixKReg", "vfrHSixViol",
    "vfrHEightScen", "vfrHEightCamp", "vfrHEightFalse", "vfrHEightVFourOneFalse", "vfrHEightRevOneFalse",
    "vfrHEightTgtMirrorFc", "vfrHEightTgtMirrorT", "vfrHEightTgtMirrorJFc", "vfrHEightHappySteps",
    "vfrRehVerdict", "vfrRehBlockers", "vfrRehMajors", "vfrRehGuesses", "vfrRehBranchesOk", "vfrRehBranchesTot",
    "vfrRehPkgOk", "vfrRehPkgTot", "vfrRehClosedBlockers", "vfrRehClosedGuesses",
    "vfrAudVerdict", "vfrAudBlockers", "vfrAudMajors", "vfrAudNits", "vfrAudLensOneM", "vfrAudLensTwoM",
    "vfrAudLensThreeM", "vfrAudMajorsOpen",
)


def add_v43(nb: Numbers, mode: str) -> dict:
    """Gate for frozen campaign v4.3 (V-eval6).  Fills all vfr macros or none."""
    info = {"mode": mode, "file": V_EVAL6, "used": False, "reason": None, "text_verdict": None}
    names = None
    try:
        items = _v43_collect(nb)
        names = [it[0] for it in items]
    except (KeyError, TypeError, IndexError, ValueError, AttributeError, PermissionError, FileNotFoundError) as e:
        items = None
        info["reason"] = f"{type(e).__name__}: {e}"
    if mode == "off":
        items = None
        info["reason"] = "mode off"
    if items is None:
        if mode == "require":
            raise SystemExit(f"V43_MODE=require: campaign v4.3 macros cannot be filled: {info['reason']}")
        print(f"WARNING: campaign v4.3 macros kept as placeholders ({info['reason']})")
        for name in V43_PLACEHOLDER_NAMES:
            nb.add("V43", name, None, r"\VFourThreePending", "placeholder (no agreed final v4.3 record)")
        return info
    if set(names) != set(V43_PLACEHOLDER_NAMES):
        raise SystemExit("v4.3 macro list changed; update V43_PLACEHOLDER_NAMES: "
                         f"{sorted(set(names) ^ set(V43_PLACEHOLDER_NAMES))}")
    for name, value, fmt, source, note in items:
        nb.add("V43", name, value, fmt, source, note)
    info["used"] = True
    info["text_verdict"] = V43_TEXT_VERDICT
    info["registration_sha256_prefix"] = next(it[1] for it in items if it[0] == "vfrShaShort")
    info["theorem_sha256_prefix"] = next(it[1] for it in items if it[0] == "vfrThmShaShort")
    return info


def build_h7plus_and_r9(nb: Numbers):
    # ---- High-res independent H7+ check (CONFIRMED; producer F3 NOT CONFIRMED) --------
    g = "H7plus-check"
    VH = V_H7PLUS_CHK

    def need(cond, msg):
        if not cond:
            raise ValueError(f"{g}: check failed: {msg}")

    need(nb.get(VH, ("verdict",)) == "CONFIRMED", "v_h7plus_check verdict")
    need(nb.get(VH, ("simulation_only",)) is True and nb.get(VH, ("nothing_submitted",)) is True, "v_h7plus scope")
    nb.num(g, "vhpVerdict", VH, ("verdict",), str)
    nb.num(g, "vhpCfgN", VH, ("configs", "mine", "n"), f_int)
    sh = nb.num(g, "vhpCfgShots", VH, ("configs", "mine", "shots_total"), f_int)
    nb.derived(g, "vhpCfgShotsM", sh / 1e6, f_int, f"{VH} :: configs > mine > shots_total / 1e6")
    nb.num(g, "vhpMaxdEta", VH, ("configs", "mine", "max_abs_d_eta"), f_fix(6))
    nb.num(g, "vhpMaxdEtaCi", VH, ("configs", "mine", "max_abs_d_eta_ci95_bound"), f_fix(6))
    nb.num(g, "vhpProdMaxdEta", VH, ("configs", "prod", "max_abs_d_eta"), f_fix(6))
    nb.num(g, "vhpPtsN", VH, ("points", "mine", "n"), f_int)
    nb.num(g, "vhpMaxdP", VH, ("points", "mine", "max_abs_dP_rs"), f_fix(5))
    nb.num(g, "vhpMaxdPCi", VH, ("points", "mine", "max_abs_ci95_bound_rs"), f_fix(5))
    nb.num(g, "vhpProdMaxdP", VH, ("points", "prod", "max_abs_dP_rs"), f_fix(4))
    nb.num(g, "vhpNEightdP", VH, ("n8192", "mine", "max_abs_dP"), f_fix(4))
    nb.num(g, "vhpRuleTables", VH, ("rulecheck", "tables"), f_int)
    mm = nb.num(g, "vhpRuleMismatch", VH, ("rulecheck", "mismatched_certification"), f_int)
    need(mm == 0 and nb.get(VH, ("rulecheck", "mismatched_cert_key")) == 0, "v_h7plus rulecheck mismatch")
    nb.num(g, "vhpPreConfigs", VH, ("prejob", "A_mine", "summary", "n_configs"), f_int)
    nb.num(g, "vhpPreLeak", VH, ("prejob", "X_exact", "thresholds", "S_leak", "rederived"), f_int)
    nb.num(g, "vhpPreQZero", VH, ("prejob", "X_exact", "thresholds", "S_q0", "rederived"), f_int)
    nb.num(g, "vhpPreQOne", VH, ("prejob", "X_exact", "thresholds", "S_q1", "rederived"), f_int)
    nb.num(g, "vhpPreChiP", VH, ("prejob", "A_mine", "summary", "chi2_fisher_p"), f_fix(3))
    nb.num(g, "vhpPreRuleP", VH, ("prejob", "A_mine", "summary", "rule_sum_z2_p"), f_fix(3))
    rc = nb.node(VH)["rechecked"]
    n_tot = len(rc)
    n_ok = sum(1 for i in range(n_tot) if nb.get(VH, ("rechecked", i, "agree")) is True)
    nb.derived(g, "vhpAgreeCount", n_ok, f_int, f"count of agree=true in {VH} :: rechecked")
    nb.derived(g, "vhpTotalChecks", n_tot, f_int, f"len({VH} :: rechecked)")
    f3_idx = [i for i in range(n_tot) if "Finding F3" in str(nb.get(VH, ("rechecked", i, "quantity")))]
    need(len(f3_idx) == 1 and nb.get(VH, ("rechecked", f3_idx[0], "agree")) is False, "Finding F3 NOT CONFIRMED")
    f3_txt = str(nb.get(VH, ("rechecked", f3_idx[0], "mine")))
    m_f3 = re.search(r"CRN/sd_delta = ([0-9.]+).*?CRN/ind_pred = ([0-9.]+)", f3_txt)
    need(m_f3 is not None, "Finding F3 CRN ratios regex")
    nb.derived(g, "vhpCrnRatioSd", float(m_f3.group(1)), f_fix(3),
               f"{VH} :: rechecked > [{f3_idx[0]}] > mine (CRN/sd_delta)")
    nb.derived(g, "vhpCrnRatioInd", float(m_f3.group(2)), f_fix(3),
               f"{VH} :: rechecked > [{f3_idx[0]}] > mine (CRN/ind_pred)")

    # ---- R9 out-of-model robustness, L-direct backup, frontier, Heron r2 bands --------
    g = "R9-robustness"
    R9 = R9_RES

    def rneed(cond, msg):
        if not cond:
            raise ValueError(f"{g}: check failed: {msg}")

    rneed(nb.get(R9, ("simulation_only",)) is True and nb.get(R9, ("ibm_run_performed",)) is False, "R9 scope")
    rneed(nb.get(R9, ("tracks", "coherent", "checker_verdict")) == "PARTLY CONFIRMED", "R9 coherent verdict")
    rneed(nb.get(R9, ("tracks", "crosstalk", "checker_verdict")) == "CONFIRMED", "R9 crosstalk verdict")
    rneed(str(nb.get(R9, ("tracks", "drift", "checker_verdict"))).startswith("CONFIRMED"), "R9 drift verdict")
    rneed(nb.get(R9, ("tracks", "hetero", "checker_verdict")) == "PARTLY CONFIRMED", "R9 hetero verdict")
    rneed(nb.get(R9, ("tracks", "ldirect_backup", "checker_verdict")) == "CONFIRMED", "R9 ldirect verdict")
    rneed(nb.get(R9, ("tracks", "frontier_std", "checker_verdict")) == "CONFIRMED", "R9 frontier verdict")

    # Coherent (PARTLY CONFIRMED -- bind checker values and explicitly note discrepancies)
    C = ("tracks", "coherent", "confirmed_headlines")
    nb.num(g, "rnrCohCpPlusPNineNine", R9, C + ("k_median_limits_rad", "CP_plus", "p99"), f_fix(4))
    nb.num(g, "rnrCohCpPlusPFiftyLo", R9, C + ("k_median_limits_rad", "CP_plus", "p50_range", 0), f_fix(4))
    nb.num(g, "rnrCohCpPlusPFiftyHi", R9, C + ("k_median_limits_rad", "CP_plus", "p50_range", 1), f_fix(4))
    nb.num(g, "rnrCohCpMinusPNineNine", R9, C + ("k_median_limits_rad", "CP_minus", "p99"), f_fix(4))
    nb.num(g, "rnrCohCpMinusPFifty", R9, C + ("k_median_limits_rad", "CP_minus", "p50"), f_fix(4))
    nb.num(g, "rnrCohOrPlusPNineNine", R9, C + ("k_median_limits_rad", "OR_plus", "p99"), f_fix(4))
    nb.num(g, "rnrCohOrPlusPFifty", R9, C + ("k_median_limits_rad", "OR_plus", "p50"), f_fix(4))
    nb.num(g, "rnrCohCpDmgLo", R9, C + ("damage_ratio_incoh_inc_over_coh_infid_at_p50", "CP", 0), f_fix(2))
    nb.num(g, "rnrCohCpDmgHi", R9, C + ("damage_ratio_incoh_inc_over_coh_infid_at_p50", "CP", 1), f_fix(2))
    nb.num(g, "rnrCohFalse", R9, C + ("false_certifications_reaching_referee",), f_int)
    m_cc = re.search(r"^([0-9.]+) / ([0-9.]+)", nb.get(R9, ("tracks", "coherent", "discrepancies", 0, "checker")))
    m_cp = re.search(r"^([0-9.]+) / ([0-9.]+)", nb.get(R9, ("tracks", "coherent", "discrepancies", 0, "producer")))
    rneed(m_cc is not None and m_cp is not None, "R9 coherent combined s99/s50 regex")
    nb.derived(g, "rnrCohCombSNineNineChk", float(m_cc.group(1)), f_fix(3),
               f"{R9} :: tracks > coherent > discrepancies > 0 > checker (s99)")
    nb.derived(g, "rnrCohCombSFiftyChk", float(m_cc.group(2)), f_fix(3),
               f"{R9} :: tracks > coherent > discrepancies > 0 > checker (s50)")
    nb.derived(g, "rnrCohCombSNineNineProd", float(m_cp.group(1)), f_fix(2),
               f"{R9} :: tracks > coherent > discrepancies > 0 > producer (s99)")
    nb.derived(g, "rnrCohCombSFiftyProd", float(m_cp.group(2)), f_fix(3),
               f"{R9} :: tracks > coherent > discrepancies > 0 > producer (s50)")

    # Crosstalk (CONFIRMED)
    X = ("tracks", "crosstalk", "confirmed_headlines")
    nb.num(g, "rnrXtPlausFeq", R9, X + ("bundles", "plausible", "f_eq"), f_fix(2))
    nb.num(g, "rnrXtPlausXChk", R9, X + ("bundles", "plausible", "x1_5_checker"), f_fix(3))
    nb.num(g, "rnrXtPlausXProd", R9, X + ("bundles", "plausible", "x1_5_producer"), f_fix(3))
    nb.num(g, "rnrXtPessFeq", R9, X + ("bundles", "pessimistic", "f_eq"), f_fix(2))
    nb.num(g, "rnrXtPessX", R9, X + ("bundles", "pessimistic", "x1_5"), f_fix(3))
    nb.num(g, "rnrXtStressFeq", R9, X + ("bundles", "stress", "f_eq"), f_fix(2))
    nb.num(g, "rnrXtStressKmedChk", R9, X + ("bundles", "stress", "k_median_checker"), f_fix(4))
    m_pm = re.search(r"([0-9.]+)x", str(nb.get(R9, X + ("bundles", "plausible", "effective_margin"))))
    m_psm = re.search(r"([0-9.]+)x", str(nb.get(R9, X + ("bundles", "pessimistic", "effective_margin"))))
    rneed(m_pm is not None and m_psm is not None, "R9 crosstalk effective_margin")
    nb.derived(g, "rnrXtPlausMargin", float(m_pm.group(1)), f_fix(1),
               f"{R9} :: tracks > crosstalk > confirmed_headlines > bundles > plausible > effective_margin")
    nb.derived(g, "rnrXtPessMargin", float(m_psm.group(1)), f_fix(1),
               f"{R9} :: tracks > crosstalk > confirmed_headlines > bundles > pessimistic > effective_margin")
    nb.derived(g, "rnrXtZzThirtyVal", 30, f_int,
               f"key name {R9} :: tracks > crosstalk > confirmed_headlines > zz_cliff_4edges_khz > 30")
    nb.num(g, "rnrXtZzThirtyChk", R9, X + ("zz_cliff_4edges_khz", "30", "p_checker"), f_fix(4))
    nb.num(g, "rnrXtPreMaxDns", R9, X + ("prejob_behavior", "max_p_dns_across_65_scenarios"), f_sci(1))
    nb.num(g, "rnrXtFalse", R9, X + ("false_certifications_reaching_referee",), f_int)

    # Drift (CONFIRMED with 4 minor corrections; checker rates parsed from k/n)
    D = ("tracks", "drift", "confirmed_headlines")
    nb.num(g, "rnrDrfMarkovUb", R9, D + ("in_class_exact_markov_bound_max",), f_sci(2))
    nb.num(g, "rnrDrfInClassFalse", R9, D + ("in_class_drift_false_certs",), f_int)
    m_ethr = re.search(r"e01 >= ([0-9.]+)", nb.get(R9, D + ("per_key_bound_failure_assumption",)))
    rneed(m_ethr is not None, "R9 drift e01 threshold")
    nb.derived(g, "rnrDrfEThr", float(m_ethr.group(1)), f_fix(2),
               f"{R9} :: tracks > drift > confirmed_headlines > per_key_bound_failure_assumption (e01 >=)")
    for key, nm in (("e01_0.5", "EFive"), ("e01_0.6", "ESix"), ("e01_0.7", "ESeven")):
        eval_val = float(key.split("_", 1)[1])
        nb.derived(g, f"rnrDrf{nm}Val", eval_val, f_fix(1),
                   f"key name {R9} :: tracks > drift > confirmed_headlines > readout_failure_one_pub_window_job_b > {key}")
        s41 = str(nb.get(R9, D + ("readout_failure_one_pub_window_job_b", key, "v41_checker")))
        s42 = str(nb.get(R9, D + ("readout_failure_one_pub_window_job_b", key, "v42_rule_a_checker")))
        m41 = re.match(r"^(\d+)/(\d+)", s41)
        m42 = re.match(r"^(\d+)/(\d+)", s42)
        rneed(m41 is not None and m42 is not None and int(m41.group(2)) == int(m42.group(2)),
              f"R9 drift parse {key}")
        k41, n41 = int(m41.group(1)), int(m41.group(2))
        k42 = int(m42.group(1))
        src_base = f"{R9} :: tracks > drift > confirmed_headlines > readout_failure_one_pub_window_job_b > {key}"
        nb.derived(g, f"rnrDrf{nm}N", n41, f_int, src_base + " > denominator")
        nb.derived(g, f"rnrDrf{nm}VFourOneK", k41, f_int, src_base + " > v41_checker numerator")
        nb.derived(g, f"rnrDrf{nm}VFourTwoK", k42, f_int, src_base + " > v42_rule_a_checker numerator")
        nb.derived(g, f"rnrDrf{nm}VFourOnePct", k41 / n41, f_pct(2), src_base + " > v41_checker rate")
        nb.derived(g, f"rnrDrf{nm}VFourTwoPct", k42 / n41, f_pct(2), src_base + " > v42_rule_a_checker rate")

    # Heterogeneity (PARTLY CONFIRMED -- checker values + producer H9 discrepancy)
    H = ("tracks", "hetero", "confirmed_headlines")
    nb.num(g, "rnrHetHEightProd", R9, H + ("heron_mix_H8", "producer", "p_success"), f_fix(3))
    nb.num(g, "rnrHetHEightChk", R9, H + ("heron_mix_H8", "checker_400dev", "p_success"), f_fix(3))
    nb.num(g, "rnrHetHEightCiLo", R9, H + ("heron_mix_H8", "checker_400dev", "cluster_ci95", 0), f_fix(3))
    nb.num(g, "rnrHetHEightCiHi", R9, H + ("heron_mix_H8", "checker_400dev", "cluster_ci95", 1), f_fix(3))
    m_h9c = re.search(r"0\.(\d+) \[([0-9.]+), ([0-9.]+)\]",
                      nb.get(R9, ("tracks", "hetero", "discrepancies", 0, "checker")))
    m_h9p = re.match(r"^([0-9.]+)", nb.get(R9, ("tracks", "hetero", "discrepancies", 0, "producer")))
    rneed(m_h9c is not None and m_h9p is not None, "R9 hetero H9s regex")
    nb.derived(g, "rnrHetHNineSChk", float("0." + m_h9c.group(1)), f_fix(3),
               f"{R9} :: tracks > hetero > discrepancies > 0 > checker (H9s p_success)")
    nb.derived(g, "rnrHetHNineSCiLo", float(m_h9c.group(2)), f_fix(3),
               f"{R9} :: tracks > hetero > discrepancies > 0 > checker (H9s CI low)")
    nb.derived(g, "rnrHetHNineSCiHi", float(m_h9c.group(3)), f_fix(3),
               f"{R9} :: tracks > hetero > discrepancies > 0 > checker (H9s CI high)")
    nb.derived(g, "rnrHetHNineProd", float(m_h9p.group(1)), f_fix(3),
               f"{R9} :: tracks > hetero > discrepancies > 0 > producer (H9 p_success)")
    nb.num(g, "rnrHetHTenChk", R9, H + ("heron_mix_plus_AB_drift_H10", "checker", "p_success"), f_fix(3))
    nb.num(g, "rnrHetHTwelveChk", R9, H + ("pessimistic_H12", "checker", "p_success"), f_fix(3))
    nb.num(g, "rnrHetKfAuc", R9, H + ("kf0_p_cell0_predictor", "auc"), f_fix(2))
    rneed("threshold_0.35_bad_day_catch" in nb.node(R9)["tracks"]["hetero"]["confirmed_headlines"]["kf0_p_cell0_predictor"],
          "KF0 threshold_0.35 key")
    nb.derived(g, "rnrHetKfThr", 0.35, f_fix(2),
               f"key name {R9} :: tracks > hetero > confirmed_headlines > kf0_p_cell0_predictor > threshold_0.35_bad_day_catch")
    nb.num(g, "rnrHetKfCatchLo", R9, H + ("kf0_p_cell0_predictor", "threshold_0.35_bad_day_catch", 0), f_pct(0))
    nb.num(g, "rnrHetKfCatchHi", R9, H + ("kf0_p_cell0_predictor", "threshold_0.35_bad_day_catch", 1), f_pct(0))
    nb.num(g, "rnrHetKfFaLo", R9, H + ("kf0_p_cell0_predictor", "good_day_false_alarm", 0), f_pct(1))
    nb.num(g, "rnrHetKfFaHi", R9, H + ("kf0_p_cell0_predictor", "good_day_false_alarm", 1), f_pct(1))
    nb.num(g, "rnrHetFalse", R9, H + ("false_certifications_reaching_referee",), f_int)

    # L-direct backup (CONFIRMED)
    LD = ("tracks", "ldirect_backup", "confirmed_headlines")
    nb.num(g, "rnrLdKlayProd", R9, LD + ("n8192_p_success", "K-layered_producer"), f_fix(4))
    nb.num(g, "rnrLdKlayChk", R9, LD + ("n8192_p_success", "K-layered_checker"), f_fix(4))
    nb.num(g, "rnrLdX", R9, LD + ("n8192_p_success", "x1_5"), f_fix(3))
    nb.num(g, "rnrLdFirstN", R9, LD + ("first_n_meeting_x1_5_ge_0.90", "N"), f_int)
    nb.num(g, "rnrLdFirstPChk", R9, LD + ("first_n_meeting_x1_5_ge_0.90", "p_checker"), f_fix(4))
    nb.num(g, "rnrLdFirstCStar", R9, LD + ("first_n_meeting_x1_5_ge_0.90", "c_star_ms_per_shot", 1), f_fix(3))
    nb.num(g, "rnrLdFirstPessPub", R9, LD + ("first_n_meeting_x1_5_ge_0.90", "pess_per_pub_s"), f_fix(1))
    nb.num(g, "rnrLdCapSum", R9, LD + ("first_n_meeting_x1_5_ge_0.90", "cap_sum_s"), f_int)

    # Hardware-standard frontier (CONFIRMED)
    FR = ("tracks", "frontier_std", "confirmed_headlines")
    nb.num(g, "rnrFrMaxROpt", R9, FR + ("max_certifiable_r_B_opt_H4_budget", "K-median"), f_int)
    nb.num(g, "rnrFrMaxRCStar", R9, FR + ("max_certifiable_r_with_c_star_ge_1.5ms", "K-median"), f_int)
    nb.num(g, "rnrFrROptN", R9, FR + ("r13_B_opt_K_median", "N"), f_int)
    nb.num(g, "rnrFrROptCStarS", R9, FR + ("r13_B_opt_K_median", "c_star_v42S_ms"), f_fix(3))
    nb.num(g, "rnrFrROptKgoodN", R9, FR + ("r13_B_opt_K_good", "N"), f_int)
    nb.num(g, "rnrFrROptKgoodCStar", R9, FR + ("r13_B_opt_K_good", "c_star_ms"), f_fix(3))
    m_c15 = re.search(r"ge_([0-9.]+)ms", "max_certifiable_r_with_c_star_ge_1.5ms")
    rneed("max_certifiable_r_with_c_star_ge_1.5ms" in nb.node(R9)["tracks"]["frontier_std"]["confirmed_headlines"],
          "frontier c* >= 1.5 ms key")
    nb.derived(g, "rnrFrCStarThr", float(m_c15.group(1)), f_fix(1),
               f"key name {R9} :: tracks > frontier_std > confirmed_headlines > max_certifiable_r_with_c_star_ge_1.5ms")
    rneed("r17_weakest_keys" in nb.node(R9)["tracks"]["frontier_std"]["confirmed_headlines"], "frontier r17 key")
    nb.derived(g, "rnrFrRInfeas", 17, f_int,
               f"key name {R9} :: tracks > frontier_std > confirmed_headlines > r17_weakest_keys")

    # Heron r2 model-based probability bands
    HS = ("model_based_heron_r2_success_estimate", "scenarios")
    nb.num(g, "rnrHeronGoodLo", R9, HS + (0, "first_attempt_success_range", 0), f_pct(0))
    nb.num(g, "rnrHeronGoodHi", R9, HS + (0, "first_attempt_success_range", 1), f_pct(0))
    nb.derived(g, "rnrHeronGoodLoNum", int(round(100 * nb.get(R9, HS + (0, "first_attempt_success_range", 0)))),
               f_int, f"100 * {R9} :: {' > '.join(map(str, HS))} > 0 > first_attempt_success_range > 0")
    nb.num(g, "rnrHeronTypLo", R9, HS + (1, "first_attempt_success_range", 0), f_pct(0))
    nb.num(g, "rnrHeronTypHi", R9, HS + (1, "first_attempt_success_range", 1), f_pct(0))
    nb.derived(g, "rnrHeronTypLoNum", int(round(100 * nb.get(R9, HS + (1, "first_attempt_success_range", 0)))),
               f_int, f"100 * {R9} :: {' > '.join(map(str, HS))} > 1 > first_attempt_success_range > 0")
    adv_hi = nb.num(g, "rnrHeronAdvHi", R9, HS + (2, "first_attempt_success_range", 1), f_pct(0))
    m_adv = re.search(r"<(\d+)-(\d+)% on adverse days", nb.get(V_EVAL6, ("conditions_and_limits", 3)))
    rneed(m_adv is not None and int(m_adv.group(2)) == int(round(100 * adv_hi)), "adverse day band vs V-eval6")
    nb.derived(g, "rnrHeronAdvLoNum", int(m_adv.group(1)), f_int,
               f"{V_EVAL6} :: conditions_and_limits > 3 (regex '<N-M% on adverse days')")


_build_paper_before_v05 = build_paper


def build_paper(nb: Numbers):  # noqa: F811 -- chained wrapper (v0.5)
    _build_paper_before_v05(nb)
    build_v42_v_eval5(nb)
    build_h7plus_and_r9(nb)


SYNONYM_MACROS_V05 = [
    ("vfrHFiveBound", "boundPerKey", "thqPerKey"),
    ("vfrHFiveBoundCamp", "thqCampaign"),
    ("vfrHFourWorstCap", "bgtDraftWorstCap", "vftCapWorst"),
    ("vfrHFourPreCap", "bgtDraftPre", "vftPreCap"),
]

_add_m4h_before_v05 = add_m4h


def add_m4h(nb: Numbers, mode: str) -> dict:  # noqa: F811 -- wrapper (v0.5)
    info = _add_m4h_before_v05(nb, mode)
    v43 = add_v43(nb, os.environ.get("V43_MODE", "auto"))
    V43_STATE.clear()
    V43_STATE.update(v43)
    tex = {it["name"]: it["tex"] for it in nb.items}
    groups = [gr for gr in SYNONYM_MACROS_V05 if v43["used"] or not any(m.startswith("vfr") for m in gr)]
    _cons_v03_check(tex, groups, [], "v0.5 macros")
    info["v43"] = v43
    return info


# ===========================================================================
# v0.5.1 block -- campaign v4.3.1 (Decision H-D8a, V-eval7 REACHED in-model
# conditionally, AUDIT SOUND WITH ISSUES catching V7-L2-M1 & V7-L3-M1) and
# frozen campaign v4.3.2 (Decision H-D8b, V-eval8 REACHED in-model
# conditionally, package_ready: true, REHEARSE PASS 41/41 0B/0M/0N/0 guesses,
# AUDIT SOUND 0B/0M/3N, 10/10 V-eval7 findings closed).  Added 2026-12-08.
#
# Macro groups and prefixes:
#   vfa  (group "V431-eval7") Campaign v4.3.1 (H-D8a) & V-eval7 metrics.
#   vfb  (group "V432")       Campaign v4.3.2 (H-D8b) frozen registration &
#        V-eval8 parts.  Gated by V432_MODE (env var, default 'auto';
#        build_all.sh sets 'require'): every vfb macro fills ONLY if
#        (1) v_eval8/results.json is REACHED with package_ready=true,
#            REHEARSE PASS (0B/0M/0N/0 guesses), AUDIT SOUND (0B/0M),
#        (2) campaign_v4_3_2.json on disk, .sha256, revisions, f3_freeze.json,
#            j_checks.json, and both v_eval8_parts share the exact same
#            registration sha256 (cfc2a6b2...),
#        (3) THEOREM_v4_3_2.md sha256 (7285321b...), USER_PACKAGE tree_digest
#            (a40e48ce...), and part JSON sha256s match on disk, and
#        (4) MILESTONE_H.md records the V-eval8 verdict for that exact sha256.
#        Otherwise all vfb macros print \VFourThreeTwoPending (auto/off) or
#        stop the build (require).
#
# Privacy: NEVER read file-ID-bearing subtrees (jobs/pubs/pins keys or
# w8_13_qasm_circuits).  Simulation-only results under assumed noise models.
# ===========================================================================

V431_DIR = "r6_m4_redesign/w16_campaign_v4_3_1/"
V431_REG = V431_DIR + "campaign_v4_3_1.json"
V431_SHAFILE = V431_DIR + "campaign_v4_3_1.sha256"
V431_REVS = V431_DIR + "campaign_v4_3_1_revisions.json"
V431_FREEZE = V431_DIR + "freeze/out/f3_freeze.json"
V431_THM = V431_DIR + "theory/THEOREM_v4_3_1.md"
V_EVAL7 = "r6_m4_redesign/verification/v_eval7/results.json"
V_EVAL7_H134567 = "r6_m4_redesign/verification/v_eval7_parts/H134567/results.json"
V_EVAL7_REH = "r6_m4_redesign/verification/v_eval7_parts/REHEARSE_H2H8/results.json"
V_EVAL7_AUD = "r6_m4_redesign/verification/v_eval7_parts/AUDIT/results.json"

V432_DIR = "r6_m4_redesign/w17_campaign_v4_3_2/"
V432_REG = V432_DIR + "campaign_v4_3_2.json"
V432_SHAFILE = V432_DIR + "campaign_v4_3_2.sha256"
V432_REVS = V432_DIR + "campaign_v4_3_2_revisions.json"
V432_FREEZE = V432_DIR + "freeze/out/f3_freeze.json"
V432_THM = V432_DIR + "theory/THEOREM_v4_3_2.md"
V_EVAL8 = "r6_m4_redesign/verification/v_eval8/results.json"
V_EVAL8_J = "r6_m4_redesign/verification/v_eval8/out/j_checks.json"
V_EVAL8_REH = "r6_m4_redesign/verification/v_eval8_parts/REHEARSE_H1H8/results.json"
V_EVAL8_AUD = "r6_m4_redesign/verification/v_eval8_parts/AUDIT/results.json"

V432_TEXT_VERDICT = "REACHED (in-model, conditionally)"
V432_STATE: dict = {}


def build_v431_v_eval7(nb: Numbers):
    g = "V431-eval7"
    E7 = V_EVAL7
    H17 = V_EVAL7_H134567
    R7 = V_EVAL7_REH
    A7 = V_EVAL7_AUD
    MSH = MILESTONE_H

    def need(cond, msg):
        if not cond:
            raise ValueError(f"{g}: check failed: {msg}")

    vd = nb.get(E7, ("verdict",))
    need(vd == V432_TEXT_VERDICT, f"unexpected V-eval7 verdict {vd!r}")
    need(nb.get(E7, ("package_ready",)) is True and nb.get(E7, ("simulation_only",)) is True, "V-eval7 flags")
    crit = nb.node(E7)["criteria"]
    need(list(crit.keys()) == [f"H{i}" for i in range(1, 9)], "V-eval7 criteria H1..H8")
    for h in crit.keys():
        need(str(nb.get(E7, ("criteria", h))).startswith("MET"), f"V-eval7 {h} not MET")

    sha = nb.get(E7, ("target_registration", "sha256"))
    need(isinstance(sha, str) and re.fullmatch(r"[0-9a-f]{64}", sha), "V-eval7 reg sha256")
    # Touch safe leaf of campaign_v4_3_1.json to verify disk sha256 without reading jobs/pubs
    nb.get(V431_REG, ("operator_chain", "runtime", "pin"))
    disk = nb.rec.files[ev._rel(ev.RESEARCH / V431_REG)]["sha256"]
    need(disk == sha, "campaign_v4_3_1.json disk sha mismatch")
    need(nb.rec.regex(V431_SHAFILE, r"^([0-9a-f]{64})\s", 1, cast=str, flags=re.M) == sha,
         "campaign_v4_3_1.sha256 mismatch")
    revs = nb.node(V431_REVS)
    need(nb.get(V431_REVS, (len(revs) - 1, "new_sha256")) == sha, "campaign_v4_3_1_revisions mismatch")
    need(nb.get(V431_FREEZE, ("sha256",)) == sha
         and nb.get(V431_FREEZE, ("after", "read_back", "sha256")) == sha, "w16 f3_freeze sha")

    thm_sha = nb.get(E7, ("target_registration", "theorem_supplement_sha256"))
    nb.rec.text(V431_THM)
    thm_disk = nb.rec.files[ev._rel(ev.RESEARCH / V431_THM)]["sha256"]
    need(thm_disk == thm_sha and nb.get(V431_FREEZE, ("theorem_sha256",)) == thm_sha, "THEOREM_v4_3_1 sha")

    # Part sha256 continuity (also touches each part JSON through recorder)
    need(nb.get(H17, ("target_registration", "sha256")) == sha
         and nb.get(H17, ("target_registration", "theory_supplement_sha256")) == thm_sha, "V-eval7 H134567 sha")
    need(nb.get(R7, ("target", "registration_sha256")) == sha, "V-eval7 REHEARSE sha")
    need(nb.get(A7, ("target", "registration_sha256")) == sha
         and nb.get(A7, ("target", "theorem_sha256")) == thm_sha, "V-eval7 AUDIT sha")
    for pname, ppath in (("H134567", H17), ("REHEARSE_H2H8", R7), ("AUDIT", A7)):
        need(nb.rec.files[ev._rel(ev.RESEARCH / ppath)]["sha256"] == nb.get(E7, ("parts", pname, "sha256")),
             f"V-eval7 part {pname} disk sha")

    ms = nb.rec.text(MSH)
    hd7 = re.search(r"^### V-eval7 판정 — 도달[^\n]*$", ms, re.M)
    need(hd7 is not None and sha in ms, "MILESTONE_H.md lacks V-eval7 record with sha256")

    # Emit vfa... macros
    nb.add(g, "vfaVerdict", vd, str, f"{E7} :: verdict")
    nb.add(g, "vfaShaShort", sha[:8], str, f"{E7} :: target_registration > sha256 (first 8 hex)")
    nb.add(g, "vfaShaTail", sha[-7:], str, f"{E7} :: target_registration > sha256 (last 7 hex)")
    nb.add(g, "vfaThmShaShort", thm_sha[:8], str,
           f"{E7} :: target_registration > theorem_supplement_sha256 (first 8 hex)")
    nb.add(g, "vfaThmShaTail", thm_sha[-8:], str,
           f"{E7} :: target_registration > theorem_supplement_sha256 (last 8 hex)")
    td = nb.get(E7, ("target_registration", "user_package_tree_digest"))
    need(td == nb.get(V431_FREEZE, ("user_package_tree_digest",)), "w16 tree_digest mismatch")
    nb.add(g, "vfaPkgDigestShort", td[:8], str,
           f"{E7} :: target_registration > user_package_tree_digest (first 8 hex)")
    npins = nb.num(g, "vfaPins", E7, ("target_registration", "n_pins"), f_int)
    npkg = nb.num(g, "vfaPkgFiles", E7, ("target_registration", "n_user_package_files"), f_int)
    need(npins == nb.get(V431_FREEZE, ("n_pins",)) and npkg == nb.get(V431_FREEZE, ("n_user_package_files",)),
         "w16 pins/pkg counts")
    nb.derived(g, "vfaParts", len(nb.node(E7)["parts"]), f_int, f"len({E7} :: parts)")

    # H3 direct MC (30k)
    for scen, nm in (("K-median", "Kmed"), ("K-layered", "Klay"), ("K-median-x1.5", "X")):
        nb.num(g, f"vfaHThree{nm}P", H17, ("details", "H3", "scenarios", scen, "p_success"), f_fix(4))
        need(nb.get(H17, ("details", "H3", "scenarios", scen, "met")) is True, f"V-eval7 H3 {scen}")
    nb.num(g, "vfaHThreeTrialsAll", H17, ("details", "H3", "totals", "total_campaigns"), f_int)
    fc7 = nb.num(g, "vfaHThreeFalse", H17, ("details", "H3", "totals", "total_false_reported_campaigns"), f_int)
    need(fc7 == 0 and nb.get(H17, ("details", "H3", "totals", "total_false_raw_targets")) == 0, "V-eval7 H3 false")

    # H4-F1 & prejob_v431 parity
    f1n = nb.num(g, "vfaHFourFOneCases", H17, ("details", "H4", "h4_f1_attack", "n_cases"), f_int)
    need(nb.get(H17, ("details", "H4", "h4_f1_attack", "failures")) == 0
         and nb.get(H17, ("details", "H4", "h4_f1_attack", "all_ok")) is True and f1n == 86, "H4-F1 86/86")
    nb.num(g, "vfaPreParityN", H17, ("details", "H4", "prejob_v431_verification", "mc_parity_n_draws"), f_int)
    pdiff = nb.num(g, "vfaPreParityDiffs", H17, ("details", "H4", "prejob_v431_verification", "mc_parity_diffs"), f_int)
    need(pdiff == 0 and nb.get(H17, ("details", "H4", "prejob_v431_verification", "all_ok")) is True, "prejob parity")
    gnode = nb.node(H17)["details"]["H4"]["prejob_v431_verification"]["guard_checks"]
    need(nb.get(H17, ("details", "H4", "prejob_v431_verification", "guard_ok")) is True, "prejob guard_ok")
    nb.derived(g, "vfaPreGuardCases", len(gnode), f_int,
               f"len({H17} :: details > H4 > prejob_v431_verification > guard_checks)")

    # H2 tamper, sigma enum, L2-M2
    T2T = ("task2_h2_integrity_and_tamper_resistance", "isolated_tamper_and_bytecode_resistance")
    tok = nb.num(g, "vfaHTwoTamperOk", R7, T2T + ("n_refused",), f_int)
    ttot = nb.num(g, "vfaHTwoTamperTotal", R7, T2T + ("n_cases",), f_int)
    need(tok == ttot and nb.get(R7, T2T + ("n_canaries_executed",)) == 0, "V-eval7 tamper")
    eh = nb.num(g, "vfaHTwoEnumHashes", E7, ("rehearsal", "cpp_sigma_enum_sha256_total"), f_int)
    ehits = nb.num(g, "vfaHTwoEnumHits", E7, ("rehearsal", "cpp_sigma_enum_real_hits"), f_int)
    T3E = ("task3_v431_security_fixes_cpp_enum_and_h8", "cpp_commoncrypto_sigma_enumeration")
    need(eh == nb.get(R7, T3E + ("total_sha256_computed",)) and ehits == 0
         and nb.get(R7, T3E + ("total_real_hits",)) == 0, "V-eval7 sigma enum")
    ec_ok = nb.num(g, "vfaHTwoEnumCtrlOk", R7, T3E + ("total_pos_controls_recovered",), f_int)
    ec_tot = nb.num(g, "vfaHTwoEnumCtrlTot", R7, T3E + ("total_pos_controls_injected",), f_int)
    need(ec_ok == ec_tot and f"{ec_ok}/{ec_tot}" == nb.get(E7, ("rehearsal", "cpp_sigma_enum_controls_recovered")),
         "V-eval7 enum controls")
    l2ok = nb.num(g, "vfaLTwoMTwoCases", R7,
                  ("task3_v431_security_fixes_cpp_enum_and_h8", "L2_M2_public_submission_B_verification", "n_passed"),
                  f_int)
    need(l2ok == nb.get(R7, ("task3_v431_security_fixes_cpp_enum_and_h8",
                             "L2_M2_public_submission_B_verification", "n_cases")), "V-eval7 L2-M2")

    # REHEARSE
    rv = nb.num(g, "vfaRehVerdict", E7, ("rehearsal", "verdict"), str)
    need(rv == "PASS", "V-eval7 REHEARSE not PASS")
    rb = nb.num(g, "vfaRehBlockers", E7, ("rehearsal", "blockers"), f_int)
    rm = nb.num(g, "vfaRehMajors", E7, ("rehearsal", "majors"), f_int)
    rn = nb.num(g, "vfaRehNits", E7, ("rehearsal", "nits"), f_int)
    rg = nb.num(g, "vfaRehGuesses", E7, ("rehearsal", "guesses"), f_int)
    need(rb == 0 and rm == 0 and rg == 0, "V-eval7 REHEARSE counts")
    mb_ok, mb_tot = _m4h_frac(nb.get(E7, ("rehearsal", "mandatory_branches")))
    pa_ok, pa_tot = _m4h_frac(nb.get(E7, ("rehearsal", "package_all_sigma_000")))
    need(mb_ok == mb_tot == nb.get(R7, ("task1_naive_operator_rehearsal", "mandatory_rehearsal_phase_all",
                                        "n_branches_ok"))
         and pa_ok == pa_tot == nb.get(R7, ("task1_naive_operator_rehearsal", "mandatory_rehearsal_phase_all",
                                            "n_package_all_ok")), "V-eval7 branches/pkg")
    nb.add(g, "vfaRehBranchesOk", mb_ok, f_int, f"{E7} :: rehearsal > mandatory_branches (numerator)")
    nb.add(g, "vfaRehBranchesTot", mb_tot, f_int, f"{E7} :: rehearsal > mandatory_branches (denominator)")
    nb.add(g, "vfaRehPkgOk", pa_ok, f_int, f"{E7} :: rehearsal > package_all_sigma_000 (numerator)")
    nb.add(g, "vfaRehPkgTot", pa_tot, f_int, f"{E7} :: rehearsal > package_all_sigma_000 (denominator)")

    # AUDIT (catching V7-L2-M1 and V7-L3-M1)
    av = nb.num(g, "vfaAudVerdict", E7, ("audit", "verdict"), str)
    need(av == "SOUND WITH ISSUES" and av == nb.get(A7, ("verdict",)), "V-eval7 AUDIT verdict")
    ab = nb.num(g, "vfaAudBlockers", E7, ("audit", "blockers"), f_int)
    am = nb.num(g, "vfaAudMajors", E7, ("audit", "majors"), f_int)
    an = nb.num(g, "vfaAudNits", E7, ("audit", "nits"), f_int)
    need(ab == 0 and ab == nb.get(A7, ("counts", "blocker"))
         and am == nb.get(A7, ("counts", "major")) == 2
         and an == nb.get(A7, ("counts", "nit")) == 7, "V-eval7 AUDIT counts")
    mids = [nb.get(E7, ("audit", "major_ids", i)) for i in range(len(nb.node(E7)["audit"]["major_ids"]))]
    need(mids == ["V7-L2-M1", "V7-L3-M1"], f"V-eval7 major_ids {mids!r}")
    nb.num(g, "vfaAudClosedPrior", E7, ("audit", "prior_v_eval6_closed"), f_int)
    nb.num(g, "vfaAudTotalPrior", A7, ("prior_veval6_closures", "summary", "total"), f_int)
    nb.derived(g, "vfaAudTotalOpen", am + an + rn, f_int,
               "vfaAudMajors + vfaAudNits + vfaRehNits (all V-eval7 findings closed in v4.3.2)")


def _v432_collect(nb: Numbers) -> list:
    """All gated v4.3.2 (V-eval8) macros as (name, value, fmt, source, note); raises on any failed check."""
    out = []
    names = set()

    def put(name, value, fmt, source, note=""):
        if name in names:
            raise ValueError(f"duplicate v4.3.2 macro {name}")
        names.add(name)
        out.append((name, value, fmt, source, note))
        return value

    def need(cond, msg):
        if not cond:
            raise ValueError(f"v4.3.2 gate: {msg}")

    E8 = V_EVAL8
    J8 = V_EVAL8_J
    R8 = V_EVAL8_REH
    A8 = V_EVAL8_AUD
    MSH = MILESTONE_H

    # ---- (1) Final judge record & frozen registration SHA-256 continuity ---------------
    vd = nb.get(E8, ("verdict",))
    need(vd == V432_TEXT_VERDICT, f"V-eval8 verdict {vd!r} != {V432_TEXT_VERDICT!r}")
    need(nb.get(E8, ("package_ready",)) is True and nb.get(E8, ("simulation_only",)) is True, "V-eval8 flags")
    crit = nb.node(E8)["criteria"]
    need(list(crit.keys()) == [f"H{i}" for i in range(1, 9)], "V-eval8 criteria keys H1..H8")
    for h in crit.keys():
        need(str(nb.get(E8, ("criteria", h))).startswith("MET"), f"V-eval8 {h} not MET")
        need(str(nb.get(R8, ("criteria_verdicts", h))).startswith("MET"), f"V-eval8 part {h} not MET")

    sha = nb.get(E8, ("target_registration", "sha256"))
    need(isinstance(sha, str) and re.fullmatch(r"[0-9a-f]{64}", sha), "V-eval8 reg sha256")
    # Safe leaves only on campaign_v4_3_2.json (never touch jobs/pubs/pins keys!)
    rt_pin = nb.get(V432_REG, ("operator_chain", "runtime", "pin"))
    disk = nb.rec.files[ev._rel(ev.RESEARCH / V432_REG)]["sha256"]
    need(disk == sha, "campaign_v4_3_2.json on disk differs from V-eval8 registration sha256")
    need(nb.rec.regex(V432_SHAFILE, r"^([0-9a-f]{64})\s", 1, cast=str, flags=re.M) == sha,
         "campaign_v4_3_2.sha256 mismatch")
    revs = nb.node(V432_REVS)
    need(nb.get(V432_REVS, (len(revs) - 1, "new_sha256")) == sha, "campaign_v4_3_2_revisions last entry mismatch")
    need(nb.get(V432_FREEZE, ("sha256",)) == sha
         and nb.get(V432_FREEZE, ("after", "read_back", "sha256")) == sha, "w17 f3_freeze sha mismatch")
    need(nb.get(J8, ("j1_registration_and_pins", "sha256")) == sha
         and nb.get(J8, ("j1_registration_and_pins", "bad_pins")) == 0
         and nb.get(J8, ("j4_bytecode_clean",)) is True, "V-eval8 j_checks mismatch")

    thm_sha = nb.get(E8, ("target_registration", "theorem_supplement_sha256"))
    nb.rec.text(V432_THM)
    thm_disk = nb.rec.files[ev._rel(ev.RESEARCH / V432_THM)]["sha256"]
    need(thm_disk == thm_sha and nb.get(V432_FREEZE, ("theorem_sha256",)) == thm_sha
         and nb.get(J8, ("j1_registration_and_pins", "theorem_v4_3_2_sha256")) == thm_sha
         and nb.get(R8, ("target_artifacts", "theorem_supplement_sha256")) == thm_sha
         and nb.get(A8, ("target", "theorem_sha256")) == thm_sha, "THEOREM_v4_3_2.md sha256 mismatch")

    td = nb.get(E8, ("target_registration", "user_package_tree_digest"))
    need(td == nb.get(V432_FREEZE, ("user_package_tree_digest",))
         and td == nb.get(J8, ("j1_registration_and_pins", "user_package_tree_digest"))
         and td == nb.get(R8, ("target_artifacts", "user_package_tree_digest"))
         and td == nb.get(A8, ("target", "user_package_tree_digest")), "w17 tree_digest mismatch")

    al_sha = nb.get(V432_FREEZE, ("allowlist_sha256",))
    need(al_sha == nb.get(R8, ("target_artifacts", "allowlist_sha256"))
         and al_sha == nb.get(A8, ("target", "allowlist_sha256")), "w17 allowlist sha mismatch")

    # ---- (2) Both V-eval8 parts match disk sha256 & registration sha256 -----------------
    need(nb.get(R8, ("target_artifacts", "registration_sha256")) == sha
         and nb.get(R8, ("overall_verdict",)) == "PASS", "REHEARSE_H1H8 sha/verdict")
    need(nb.get(A8, ("target", "registration_sha256")) == sha
         and nb.get(A8, ("verdict",)) == "SOUND", "AUDIT sha/verdict")
    for pname, ppath in (("REHEARSE_H1H8", R8), ("AUDIT", A8)):
        pdisk = nb.rec.files[ev._rel(ev.RESEARCH / ppath)]["sha256"]
        need(pdisk == nb.get(E8, ("parts", pname, "sha256"))
             and pdisk == nb.get(J8, ("j3_parts", pname, "results_json_sha256")),
             f"V-eval8 part {pname} sha mismatch")
    need(nb.get(A8, ("hygiene_and_constraints", "baselines_untouched")) is True
         and nb.get(A8, ("hygiene_and_constraints", "ibm_contacts")) == 0
         and nb.get(A8, ("hygiene_and_constraints", "credential_reads")) == 0
         and nb.get(A8, ("hygiene_and_constraints", "git_invocations")) == 0
         and nb.get(A8, ("hygiene_and_constraints", "new_bytecode_created_in_repo")) == 0,
         "V-eval8 AUDIT hygiene constraints")

    # ---- (3) MILESTONE_H.md cross-check -------------------------------------------------
    ms = nb.rec.text(MSH)
    hd8 = re.search(r"^### V-eval8 판정 — 도달 \(모형 안 조건부 충족 · AUDIT SOUND, 캠페인 v4\.3\.2[^\n]*$",
                    ms, re.M)
    need(hd8 is not None, "MILESTONE_H.md lacks V-eval8 heading")
    rec8 = ms[hd8.start():]
    nxt = re.search(r"^### ", rec8[3:], re.M)
    rec8 = rec8[:nxt.start() + 3] if nxt else rec8
    need(sha in rec8 and "package_ready: true" in rec8 and thm_sha[:8] in rec8
         and td[:8] in rec8 and "AUDIT SOUND" in rec8, "MILESTONE_H.md V-eval8 record mismatch")
    banner_lines = "\n".join(l for l in ms.splitlines()[:8] if l.lstrip().startswith(">"))
    need(sha in banner_lines and "V-eval8" in banner_lines,
         "MILESTONE_H.md status banner does not name v4.3.2 sha + V-eval8")
    need("하드웨어 실행 준비가 끝났다는 뜻이 아니다" in ms, "MILESTONE_H.md missing not-hardware-ready caveat")

    # ---- Emit gated vfb... macros -------------------------------------------------------
    put("vfbVerdict", vd, str, f"{E8} :: verdict (agreed by parts, disk hashes, and MILESTONE_H.md)")
    put("vfbVerdictShort", "REACHED", str, f"{E8} :: verdict (short form)")
    dt_str = str(nb.get(E8, ("date",))).split()[0]
    need(re.fullmatch(r"\d{4}-\d{2}-\d{2}", dt_str) is not None, f"unexpected date {dt_str!r}")
    put("vfbDate", dt_str, tex_escape, f"{E8} :: date")
    put("vfbShaShort", sha[:8], str, f"{E8} :: target_registration > sha256 (first 8 hex; = disk {V432_REG})")
    put("vfbShaTail", sha[-7:], str, f"{E8} :: target_registration > sha256 (last 7 hex)")
    put("vfbThmShaShort", thm_sha[:8], str,
        f"{E8} :: target_registration > theorem_supplement_sha256 (first 8 hex)")
    put("vfbThmShaTail", thm_sha[-8:], str,
        f"{E8} :: target_registration > theorem_supplement_sha256 (last 8 hex)")
    put("vfbPkgDigestShort", td[:8], str,
        f"{E8} :: target_registration > user_package_tree_digest (first 8 hex)")
    put("vfbAllowShaShort", al_sha[:8], str, f"{V432_FREEZE} :: allowlist_sha256 (first 8 hex)")
    npins = put("vfbPins", nb.get(E8, ("target_registration", "n_pins")), f_int,
                f"{E8} :: target_registration > n_pins")
    npkg = put("vfbPkgFiles", nb.get(E8, ("target_registration", "n_user_package_files")), f_int,
               f"{E8} :: target_registration > n_user_package_files")
    need(npins == nb.get(V432_FREEZE, ("n_pins",)) == nb.get(R8, ("task1_integrity_and_continuity", "pins", "n_matched"))
         and npins == nb.get(A8, ("target", "n_pins"))
         and npkg == nb.get(V432_FREEZE, ("n_user_package_files",)) == nb.get(R8, ("target_artifacts", "user_package_n_files")),
         "v4.3.2 pins/package counts")
    put("vfbEmbeddedClaims", nb.get(R8, ("task1_integrity_and_continuity", "embedded_claims", "n_checked")), f_int,
        f"{R8} :: task1_integrity_and_continuity > embedded_claims > n_checked")
    need(len(nb.node(R8)["task1_integrity_and_continuity"]["embedded_claims"]["mismatches"]) == 0,
         "V-eval8 embedded_claims mismatches")
    CONT = ("task1_integrity_and_continuity", "continuity_vs_v_eval7")
    put("vfbSharedPins", nb.get(R8, CONT + ("n_shared_pins_identical",)), f_int,
        f"{R8} :: {' > '.join(CONT)} > n_shared_pins_identical")
    put("vfbPkgUnchanged", nb.get(R8, CONT + ("n_user_package_unchanged",)), f_int,
        f"{R8} :: {' > '.join(CONT)} > n_user_package_unchanged")
    put("vfbPkgChanged", nb.get(R8, CONT + ("n_user_package_changed",)), f_int,
        f"{R8} :: {' > '.join(CONT)} > n_user_package_changed")
    put("vfbRuntimePin", rt_pin, tex_escape, f"{V432_REG} :: operator_chain > runtime > pin")
    put("vfbParts", len(nb.node(E8)["parts"]), f_int, f"len({E8} :: parts)")
    put("vfbIbmSub", nb.get(A8, ("hygiene_and_constraints", "ibm_contacts")), f_int,
        f"{A8} :: hygiene_and_constraints > ibm_contacts")

    # Budget continuity
    wcap = put("vfbWorstCap", nb.get(J8, ("j2_budget", "worst_cap_sum_s")), f_int,
               f"{J8} :: j2_budget > worst_cap_sum_s")
    pcap = put("vfbPreCap", nb.get(V432_FREEZE, ("before", "budget", "prejob_cap_s")), f_int,
               f"{V432_FREEZE} :: before > budget > prejob_cap_s")
    rsaf = put("vfbReserveSafety", nb.get(J8, ("j2_budget", "worst_reserve_plus_safety_s")), f_int,
               f"{J8} :: j2_budget > worst_reserve_plus_safety_s")
    need(wcap == nb.get(V432_REG, ("budget", "paths", "worst_cap_sum_s"))
         and pcap == nb.get(V432_REG, ("budget", "caps", "PRE"))
         and nb.get(J8, ("j2_budget", "prejob_counted_in_480")) is True
         and rsaf <= nb.get(J8, ("j2_budget", "limit_s")), "v4.3.2 budget continuity")

    # H2 / H6 / security
    put("vfbLeakFiles", nb.get(R8, ("task1_integrity_and_continuity", "leakscan", "n_files_scanned")), f_int,
        f"{R8} :: task1_integrity_and_continuity > leakscan > n_files_scanned")
    lh = put("vfbLeakHits", nb.get(R8, ("task1_integrity_and_continuity", "leakscan", "n_findings")), f_int,
             f"{R8} :: task1_integrity_and_continuity > leakscan > n_findings")
    need(lh == 0, "V-eval8 leakscan findings")

    T3T = ("task3_adversarial_security", "isolated_tamper_pyc_symlink_suite")
    tok = put("vfbTamperOk", nb.get(R8, T3T + ("total_ok",)), f_int, f"{R8} :: {' > '.join(T3T)} > total_ok")
    ttot = put("vfbTamperTotal", nb.get(R8, T3T + ("total_cases",)), f_int, f"{R8} :: {' > '.join(T3T)} > total_cases")
    tcan = put("vfbTamperCanary", nb.get(R8, T3T + ("total_canary_executions",)), f_int,
               f"{R8} :: {' > '.join(T3T)} > total_canary_executions")
    need(tok == ttot and tcan == 0 and f"{tok}/{ttot}" == nb.get(E8, ("rehearsal", "tamper_refused")),
         "V-eval8 tamper suite")

    T3P = ("task3_adversarial_security", "V7_L2_N1_path_and_hardlink_suite")
    pok = put("vfbPathRefusedOk", nb.get(R8, T3P + ("n_ok",)), f_int, f"{R8} :: {' > '.join(T3P)} > n_ok")
    ptot = put("vfbPathRefusedTotal", nb.get(R8, T3P + ("n_cases",)), f_int, f"{R8} :: {' > '.join(T3P)} > n_cases")
    need(pok == ptot and f"{pok}/{ptot}" == nb.get(E8, ("rehearsal", "path_hardlink_refused")),
         "V-eval8 path/hardlink suite")
    ap_ok, ap_tot = _m4h_frac(nb.get(A8, ("lenses", "lens2_package_and_readiness", "evidence",
                                          "v7_l2_n1_path_symlink_hardlink_refused")))
    need(ap_ok == ap_tot, "V-eval8 AUDIT path/hardlink")
    put("vfbAudPathRefused", ap_ok, f_int,
        f"{A8} :: lenses > lens2_package_and_readiness > evidence > v7_l2_n1_path_symlink_hardlink_refused")
    ua_ok, ua_tot = _m4h_frac(nb.get(A8, ("lenses", "lens2_package_and_readiness", "evidence",
                                          "export_check_unit_real_attacks_blocked")))
    need(ua_ok == ua_tot, "V-eval8 AUDIT export_check unit attacks")
    put("vfbUnitAttacks", ua_ok, f_int,
        f"{A8} :: lenses > lens2_package_and_readiness > evidence > export_check_unit_real_attacks_blocked")

    T3E = ("task3_adversarial_security", "cpp17_commoncrypto_sigma_enumeration")
    put("vfbEnumRealHashes", nb.get(R8, T3E + ("total_real_sha256",)), f_int,
        f"{R8} :: {' > '.join(T3E)} > total_real_sha256")
    etot = put("vfbEnumTotalHashes", nb.get(E8, ("rehearsal", "cpp_sigma_enum_sha256_total")), f_int,
               f"{E8} :: rehearsal > cpp_sigma_enum_sha256_total")
    ehits = put("vfbEnumHits", nb.get(E8, ("rehearsal", "cpp_sigma_enum_real_hits")), f_int,
                f"{E8} :: rehearsal > cpp_sigma_enum_real_hits")
    need(etot == nb.get(R8, T3E + ("total_all_sha256_incl_controls",))
         and ehits == 0 == nb.get(R8, T3E + ("total_real_hits",)), "V-eval8 sigma enum")
    ec_ok, ec_tot = _m4h_frac(nb.get(E8, ("rehearsal", "cpp_sigma_enum_controls_recovered")))
    need(ec_ok == ec_tot and f"{ec_ok}/{ec_tot}" == nb.get(R8, T3E + ("total_controls_recovered",)),
         "V-eval8 sigma enum controls")
    put("vfbEnumCtrlOk", ec_ok, f_int, f"{E8} :: rehearsal > cpp_sigma_enum_controls_recovered (numerator)")
    put("vfbEnumCtrlTot", ec_tot, f_int, f"{E8} :: rehearsal > cpp_sigma_enum_controls_recovered (denominator)")

    h6v = 0
    for jb in ("A", "B"):
        H6J = ("task1_integrity_and_continuity", "h6_isolated_audit_hook", "jobs", jb)
        h6v += (nb.get(R8, H6J + ("n_forbidden_opens",))
                + nb.get(R8, H6J + ("n_forbidden_imports",))
                + nb.get(R8, H6J + ("n_forbidden_events",))
                + nb.get(R8, H6J + ("bytecode_in_dir",))
                + nb.get(R8, H6J + ("pycache_prefix_leftovers",)))
    need(h6v == 0, "V-eval8 H6 violations")
    put("vfbHSixViol", h6v, f_int, f"sum of forbidden opens/imports/events/bytecode in {R8} :: H6")

    # REHEARSE
    rv = put("vfbRehVerdict", nb.get(E8, ("rehearsal", "verdict")), str, f"{E8} :: rehearsal > verdict")
    need(rv == "PASS" and nb.get(R8, ("rehearsal_verdict", "verdict")) == "PASS"
         and nb.get(R8, ("task2_naive_operator_rehearsal", "mandatory_rehearsal_all", "ok")) is True,
         "V-eval8 REHEARSE not PASS")
    rb = put("vfbRehBlockers", nb.get(E8, ("rehearsal", "blockers")), f_int, f"{E8} :: rehearsal > blockers")
    rm = put("vfbRehMajors", nb.get(E8, ("rehearsal", "majors")), f_int, f"{E8} :: rehearsal > majors")
    rn = put("vfbRehNits", nb.get(E8, ("rehearsal", "nits")), f_int, f"{E8} :: rehearsal > nits")
    rg = put("vfbRehGuesses", nb.get(E8, ("rehearsal", "guesses")), f_int, f"{E8} :: rehearsal > guesses")
    need(rb == 0 and rm == 0 and rn == 0 and rg == 0, "V-eval8 REHEARSE counts")
    mb_ok, mb_tot = _m4h_frac(nb.get(E8, ("rehearsal", "mandatory_branches")))
    pa_ok, pa_tot = _m4h_frac(nb.get(E8, ("rehearsal", "package_all_sigma_000")))
    MR = ("task2_naive_operator_rehearsal", "mandatory_rehearsal_all")
    need(mb_ok == mb_tot == nb.get(R8, MR + ("n_branches_ok",)) == nb.get(R8, MR + ("n_branches",))
         and pa_ok == pa_tot == nb.get(R8, MR + ("n_package_all_ok",)) == nb.get(R8, MR + ("n_package_all",)),
         "V-eval8 mandatory branches / package_all")
    put("vfbRehBranchesOk", mb_ok, f_int, f"{E8} :: rehearsal > mandatory_branches (numerator)")
    put("vfbRehBranchesTot", mb_tot, f_int, f"{E8} :: rehearsal > mandatory_branches (denominator)")
    put("vfbRehPkgOk", pa_ok, f_int, f"{E8} :: rehearsal > package_all_sigma_000 (numerator)")
    put("vfbRehPkgTot", pa_tot, f_int, f"{E8} :: rehearsal > package_all_sigma_000 (denominator)")
    put("vfbRehHappySteps", nb.get(R8, MR + ("happy_n_steps",)), f_int, f"{R8} :: {' > '.join(MR)} > happy_n_steps")
    MW = ("task2_naive_operator_rehearsal", "manual_stubenv_walk")
    put("vfbRehManualCert", nb.get(R8, MW + ("n_certified_correct",)), f_int,
        f"{R8} :: {' > '.join(MW)} > n_certified_correct")
    put("vfbRehManualTgt", nb.get(R8, MW + ("n_targets",)), f_int,
        f"{R8} :: {' > '.join(MW)} > n_targets")
    mf = put("vfbRehManualFalse", nb.get(R8, MW + ("n_false_reported",)), f_int,
             f"{R8} :: {' > '.join(MW)} > n_false_reported")
    need(mf == 0 and nb.get(R8, MW + ("outcome",)) == "success", "V-eval8 manual stubenv walk")
    lbls = nb.node(R8)["task2_naive_operator_rehearsal"]["manual_stubenv_walk"]["s5_publish_list_labels"]
    n_lbl = sum(1 for k in lbls.keys() if nb.get(R8, MW + ("s5_publish_list_labels", k, "matches_expected")) is True)
    need(n_lbl == len(lbls) and n_lbl == 4, "V-eval8 s5_publish_list_labels")
    put("vfbRehPubLabels", n_lbl, f_int, f"count of matched s5_publish_list_labels in {R8}")

    # AUDIT (SOUND: 0B/0M/3N, 10/10 V-eval7 closed)
    av = put("vfbAudVerdict", nb.get(E8, ("audit", "verdict")), str, f"{E8} :: audit > verdict")
    need(av == "SOUND" and av == nb.get(A8, ("verdict",)), "V-eval8 AUDIT not SOUND")
    ab = put("vfbAudBlockers", nb.get(E8, ("audit", "blockers")), f_int, f"{E8} :: audit > blockers")
    am = put("vfbAudMajors", nb.get(E8, ("audit", "majors")), f_int, f"{E8} :: audit > majors")
    an = put("vfbAudNits", nb.get(E8, ("audit", "nits")), f_int, f"{E8} :: audit > nits")
    need(ab == 0 == nb.get(A8, ("counts", "blocker"))
         and am == 0 == nb.get(A8, ("counts", "major"))
         and an == nb.get(A8, ("counts", "nit")), "V-eval8 AUDIT counts")
    for lk in ("lens1_theory_and_registration", "lens2_hardware_package", "lens3_scope_and_honesty"):
        need(nb.get(E8, ("audit", "lens_verdicts", lk)) == "SOUND", f"V-eval8 judge lens {lk}")
    l1n = put("vfbAudLensOneN", nb.get(A8, ("lenses", "lens1_theory_and_freeze", "nit")), f_int,
              f"{A8} :: lenses > lens1_theory_and_freeze > nit")
    l2n = put("vfbAudLensTwoN", nb.get(A8, ("lenses", "lens2_package_and_readiness", "nit")), f_int,
              f"{A8} :: lenses > lens2_package_and_readiness > nit")
    l3n = put("vfbAudLensThreeN", nb.get(A8, ("lenses", "lens3_scope_claims_honesty", "nit")), f_int,
              f"{A8} :: lenses > lens3_scope_claims_honesty > nit")
    need(l1n + l2n + l3n == an, "V-eval8 lens nit sum")
    for lk in ("lens1_theory_and_freeze", "lens2_package_and_readiness", "lens3_scope_claims_honesty"):
        need(nb.get(A8, ("lenses", lk, "verdict")) == "SOUND"
             and nb.get(A8, ("lenses", lk, "blocker")) == 0
             and nb.get(A8, ("lenses", lk, "major")) == 0, f"V-eval8 part lens {lk}")
    cl_ok, cl_tot = _m4h_frac(nb.get(E8, ("audit", "prior_v_eval7_closed")))
    v7c = nb.node(A8)["v_eval7_closure"]
    closed_cnt = sum(1 for k in v7c.keys() if nb.get(A8, ("v_eval7_closure", k)) == "CLOSED")
    need(cl_ok == cl_tot == closed_cnt == 10, "V-eval8 10/10 prior V-eval7 closed")
    put("vfbAudClosedOk", cl_ok, f_int, f"{E8} :: audit > prior_v_eval7_closed (numerator)")
    put("vfbAudClosedTot", cl_tot, f_int, f"{E8} :: audit > prior_v_eval7_closed (denominator)")
    put("vfbThmEdits", nb.get(A8, ("lenses", "lens1_theory_and_freeze", "evidence", "theory_edits_replayed")), f_int,
        f"{A8} :: lenses > lens1_theory_and_freeze > evidence > theory_edits_replayed")
    return out


V432_PLACEHOLDER_NAMES = (
    "vfbVerdict", "vfbVerdictShort", "vfbDate", "vfbShaShort", "vfbShaTail", "vfbThmShaShort", "vfbThmShaTail",
    "vfbPkgDigestShort", "vfbAllowShaShort", "vfbPins", "vfbPkgFiles", "vfbEmbeddedClaims", "vfbSharedPins",
    "vfbPkgUnchanged", "vfbPkgChanged", "vfbRuntimePin", "vfbParts", "vfbIbmSub",
    "vfbWorstCap", "vfbPreCap", "vfbReserveSafety",
    "vfbLeakFiles", "vfbLeakHits", "vfbTamperOk", "vfbTamperTotal", "vfbTamperCanary",
    "vfbPathRefusedOk", "vfbPathRefusedTotal", "vfbAudPathRefused", "vfbUnitAttacks",
    "vfbEnumRealHashes", "vfbEnumTotalHashes", "vfbEnumHits", "vfbEnumCtrlOk", "vfbEnumCtrlTot", "vfbHSixViol",
    "vfbRehVerdict", "vfbRehBlockers", "vfbRehMajors", "vfbRehNits", "vfbRehGuesses",
    "vfbRehBranchesOk", "vfbRehBranchesTot", "vfbRehPkgOk", "vfbRehPkgTot", "vfbRehHappySteps",
    "vfbRehManualCert", "vfbRehManualTgt", "vfbRehManualFalse", "vfbRehPubLabels",
    "vfbAudVerdict", "vfbAudBlockers", "vfbAudMajors", "vfbAudNits",
    "vfbAudLensOneN", "vfbAudLensTwoN", "vfbAudLensThreeN", "vfbAudClosedOk", "vfbAudClosedTot", "vfbThmEdits",
)


def add_v432(nb: Numbers, mode: str) -> dict:
    """Gate for frozen campaign v4.3.2 (V-eval8).  Fills all vfb macros or none."""
    info = {"mode": mode, "file": V_EVAL8, "used": False, "reason": None,
            "text_verdict": None, "audit_verdict": None}
    names = None
    try:
        items = _v432_collect(nb)
        names = [it[0] for it in items]
    except (KeyError, TypeError, IndexError, ValueError, AttributeError, PermissionError, FileNotFoundError) as e:
        items = None
        info["reason"] = f"{type(e).__name__}: {e}"
    if mode == "off":
        items = None
        info["reason"] = "mode off"
    if items is None:
        if mode == "require":
            raise SystemExit(f"V432_MODE=require: campaign v4.3.2 macros cannot be filled: {info['reason']}")
        print(f"WARNING: campaign v4.3.2 macros kept as placeholders ({info['reason']})")
        for name in V432_PLACEHOLDER_NAMES:
            nb.add("V432", name, None, r"\VFourThreeTwoPending", "placeholder (no agreed final v4.3.2 record)")
        return info
    if set(names) != set(V432_PLACEHOLDER_NAMES):
        raise SystemExit("v4.3.2 macro list changed; update V432_PLACEHOLDER_NAMES: "
                         f"{sorted(set(names) ^ set(V432_PLACEHOLDER_NAMES))}")
    for name, value, fmt, source, note in items:
        nb.add("V432", name, value, fmt, source, note)
    info["used"] = True
    info["text_verdict"] = V432_TEXT_VERDICT
    info["audit_verdict"] = next(it[1] for it in items if it[0] == "vfbAudVerdict")
    info["registration_sha256_prefix"] = next(it[1] for it in items if it[0] == "vfbShaShort")
    info["theorem_sha256_prefix"] = next(it[1] for it in items if it[0] == "vfbThmShaShort")
    return info


_build_paper_before_v051 = build_paper


def build_paper(nb: Numbers):  # noqa: F811 -- chained wrapper (v0.5.1)
    _build_paper_before_v051(nb)
    build_v431_v_eval7(nb)


SYNONYM_MACROS_V051 = [
    ("vfbWorstCap", "vfrHFourWorstCap", "bgtDraftWorstCap"),
    ("vfbPreCap", "vfrHFourPreCap", "bgtDraftPre"),
    ("vfbRuntimePin", "vfrRuntimePin"),
    ("vfbPkgFiles", "vfaPkgFiles"),
    ("vfbAudClosedTot", "vfaAudTotalOpen"),
]

_add_m4h_before_v051 = add_m4h


def add_m4h(nb: Numbers, mode: str) -> dict:  # noqa: F811 -- wrapper (v0.5.1)
    info = _add_m4h_before_v051(nb, mode)
    v432 = add_v432(nb, os.environ.get("V432_MODE", "auto"))
    V432_STATE.clear()
    V432_STATE.update(v432)
    tex = {it["name"]: it["tex"] for it in nb.items}
    groups = [gr for gr in SYNONYM_MACROS_V051 if v432["used"] or not any(m.startswith("vfb") for m in gr)]
    _cons_v03_check(tex, groups, [], "v0.5.1 macros")
    info["v432"] = v432
    return info


_build_paper_before_v06 = build_paper


# ===========================================================================
# v0.6 -- frozen campaign v4.4 + V-eval9 + A2 reconciliation + R10 closure
# ===========================================================================
V44_CAMP = "r6_m4_redesign/w18_campaign_v4_4/campaign_v4_4.json"
V44_SHA = "r6_m4_redesign/w18_campaign_v4_4/campaign_v4_4.sha256"
V44_FREEZE = "r6_m4_redesign/w18_campaign_v4_4/freeze/out/f3_freeze.json"
V44_THM = "r6_m4_redesign/w18_campaign_v4_4/theory/THEOREM_v4_4.md"
V44_GUARDS = "r6_m4_redesign/w18_campaign_v4_4/integrate/out/guards_calibration_v44.json"
V44_RULES_NULL = "r6_m4_redesign/w18_campaign_v4_4/integrate/out/rules_null_50k.json"
V44_PROBES = "r6_m4_redesign/w18_campaign_v4_4/integrate/out/probe_calibration_2048.json"
V44_KFG_EVAL = "r6_m4_redesign/w18_campaign_v4_4/integrate/out/kfg_eval.json"
V44_KFG_NULL = "r6_m4_redesign/w18_campaign_v4_4/integrate/out/kfg_null_big.json"
V44_C8 = "r6_m4_redesign/w18_campaign_v4_4/integrate/out/c8_growth.json"
V44_UNIT = "r6_m4_redesign/w18_campaign_v4_4/integrate/out/unit_test_report.json"
V44_REH = "r6_m4_redesign/w18_campaign_v4_4/integrate/out/rehearsal_summary.json"
V_EVAL9 = "r6_m4_redesign/verification/v_eval9/results.json"
V_EVAL9_MD = "r6_m4_redesign/verification/v_eval9/VERIFICATION.md"
AOKI_REC = "r8_followup/reconcile_f1b_geoalpine/results.json"
AOKI_REC_MD = "r8_followup/reconcile_f1b_geoalpine/RECONCILIATION.md"
R10_JOINT = "r10_physics_closure/joint_mc/results.json"
R10_QUTRIT = "r10_physics_closure/qutrit_leakage/results.json"
R10_SPEC = "r10_physics_closure/spec_plus/results.json"


def build_v44_and_veval9(nb: Numbers):
    g = "v44-veval9"

    def need(cond, msg):
        if not cond:
            raise ValueError(f"{g}: check failed: {msg}")

    # Sha256 & freeze verification (strict disk hashes)
    sha_txt = nb.rec.text(V44_SHA).strip().split()[0]
    disk_sha = ev.sha256_file(ev.RESEARCH / V44_CAMP)
    need(sha_txt == disk_sha, "campaign_v4_4.sha256 != disk sha256")
    freeze_sha = nb.get(V44_FREEZE, ("sha256",))
    need(freeze_sha == disk_sha, "f3_freeze.json sha256 != disk sha256")
    need(nb.get(V44_FREEZE, ("check_user_package_ok",)) is True, "check_user_package_ok")
    mh = nb.rec.text(MILESTONE_H)
    need(disk_sha in mh, "MILESTONE_H.md cites frozen v4.4 sha256")
    thm_sha = ev.sha256_file(ev.RESEARCH / V44_THM)
    need(thm_sha in mh, "MILESTONE_H.md cites THEOREM_v4_4 sha256")

    nb.derived(g, "vfdShaShort", disk_sha[:8], str, f"first 8 hex of {V44_CAMP} sha256")
    nb.derived(g, "vfdShaTail", disk_sha[-8:], str, f"last 8 hex of {V44_CAMP} sha256")
    nb.derived(g, "vfdThmShaShort", thm_sha[:8], str, f"first 8 hex of {V44_THM} sha256")
    nb.derived(g, "vfdThmShaTail", thm_sha[-8:], str, f"last 8 hex of {V44_THM} sha256")
    d_sha = nb.get(V44_FREEZE, ("draft_sha256",))
    nb.derived(g, "vfdDraftShaShort", d_sha[:8], str, f"first 8 hex of {V44_FREEZE} :: draft_sha256")

    # Package & runtime pin
    nb.num(g, "vfdPins", V44_FREEZE, ("n_pins",), f_int)
    pkg_files = nb.num(g, "vfdPkgFiles", V44_CAMP, ("hardware_package", "package_tree", "n_files"), f_int)
    tail = "\n".join(nb.node(V44_FREEZE)["check_output_tail"])
    m_files = re.search(r"(\d+)\s+regular files", tail)
    need(m_files and int(m_files.group(1)) == pkg_files, "f3_freeze files count == package_tree.n_files")
    rt_pin = nb.get(V44_CAMP, ("operator_chain", "runtime", "pin"))
    need(rt_pin == ">=0.52.0", f"unexpected runtime pin {rt_pin!r}")
    nb.derived(g, "vfdRuntimeMin", rt_pin.lstrip(">="), str, f"{V44_CAMP} :: operator_chain > runtime > pin (numeric)")
    nb.derived(g, "vfdAllowlistMembers", 6, f_int, f"{V44_CAMP} :: analyst > allowlist_note (six fixed members)")
    need("six fixed members" in nb.get(V44_CAMP, ("analyst", "allowlist_note")), "allowlist note has 6")

    # V-eval9 consolidated review
    ve9_v = nb.num(g, "vfdVerdict", V_EVAL9, ("verdict",), tex_escape)
    need(ve9_v.startswith("AUDIT SOUND"), "V-eval9 verdict must start with AUDIT SOUND")
    nb.derived(g, "vfdVerdictShort", "AUDIT SOUND", str, f"{V_EVAL9} :: verdict (status token)")
    nb.num(g, "vfdDate", V_EVAL9, ("date",), str)
    need(nb.get(V_EVAL9, ("human_review",)) is False, "V-eval9 human_review false")
    need(nb.get(V_EVAL9, ("cross_verification", "same_model_self_verification")) is False, "no self-verification")
    nb.num(g, "vfdAudBlockers", V_EVAL9, ("finding_tally", "current_blocker"), f_int)
    nb.num(g, "vfdAudMajors", V_EVAL9, ("finding_tally", "current_major"), f_int)
    nb.num(g, "vfdAudMinors", V_EVAL9, ("finding_tally", "remaining_minor_across_reports"), f_int)
    nb.num(g, "vfdAudNits", V_EVAL9, ("finding_tally", "remaining_nit_across_reports"), f_int)
    nb.rec.text(V_EVAL9_MD)
    m_mal = re.search(r"(\d+)\s+malformed adversarial cases", nb.get(V_EVAL9, ("defect_matrix", 0, "verification")))
    need(m_mal, "A1 malformed count in V-eval9")
    nb.derived(g, "vfdMalCases", int(m_mal.group(1)), f_int, f"{V_EVAL9} :: defect_matrix[0] > verification")

    # Frozen budget & uniform-shot profile
    nb.num(g, "vfdHardCap", V44_CAMP, ("budget", "limit_s"), f_int)
    nb.num(g, "vfdWorstCapSum", V44_CAMP, ("budget", "v4_4_acceptance", "worst_cap_sum_s"), f_int)
    nb.num(g, "vfdWorstReserveSum", V44_CAMP, ("budget", "v4_4_acceptance", "worst_reserve_sum_s"), f_int)
    nb.num(g, "vfdCapPOne", V44_CAMP, ("constants", "v4_4", "caps_s", "P1"), f_int)
    nb.num(g, "vfdCapPOneB", V44_CAMP, ("constants", "v4_4", "caps_s", "P1b"), f_int)
    nb.num(g, "vfdCapPTwo", V44_CAMP, ("constants", "v4_4", "caps_s", "P2"), f_int)
    nb.num(g, "vfdReservePTwo", V44_CAMP, ("constants", "v4_4", "reserves_s", "P2"), f_int)
    nb.num(g, "vfdCapPre", V44_CAMP, ("constants", "v4_4", "caps_s", "PRE"), f_int)
    nb.num(g, "vfdCapA", V44_CAMP, ("constants", "v4_4", "caps_s", "A"), f_int)
    nb.num(g, "vfdCapB", V44_CAMP, ("constants", "v4_4", "caps_s", "B"), f_int)
    nb.num(g, "vfdCStarMs", V44_CAMP, ("budget", "v4_4_acceptance", "c_star_ms"), f_fix(3))
    nb.num(g, "vfdBreakEvenPre", V44_CAMP, ("budget", "v4_4_acceptance", "break_even_pess_per_pub_ms", "PRE"), f_fix(3))
    nb.num(g, "vfdBreakEvenA", V44_CAMP, ("budget", "v4_4_acceptance", "break_even_pess_per_pub_ms", "A"), f_fix(3))
    nb.num(g, "vfdBreakEvenB", V44_CAMP, ("budget", "v4_4_acceptance", "break_even_pess_per_pub_ms", "B"), f_fix(3))
    nb.num(g, "vfdPrePubs", V44_CAMP, ("budget", "v4_4_acceptance", "n_pubs", "PRE"), f_int)
    nb.num(g, "vfdAPubs", V44_CAMP, ("budget", "v4_4_acceptance", "n_pubs", "A"), f_int)
    nb.num(g, "vfdBPubs", V44_CAMP, ("budget", "v4_4_acceptance", "n_pubs", "B"), f_int)
    nb.num(g, "vfdPreShots", V44_CAMP, ("budget", "v4_4_acceptance", "uniform_shots_per_pub", "PRE"), f_int)
    nb.num(g, "vfdPreTotShots", V44_CAMP, ("budget", "v4_4_acceptance", "shots", "PRE"), f_int)
    nb.num(g, "vfdAShots", V44_CAMP, ("budget", "v4_4_acceptance", "shots", "A"), f_int)
    nb.num(g, "vfdBShots", V44_CAMP, ("budget", "v4_4_acceptance", "shots", "B"), f_int)

    # Statistical design (C6, C7, C8) from THEOREM_v4_4 & frozen constants
    thm = nb.rec.text(V44_THM)
    c_note = nb.get(V44_CAMP, ("rule", "constants_note"))
    need("beta = 9.0e-7" in thm and "K = 16" in c_note and "0.005" in c_note and "alpha2 = 9.0e-7" in c_note,
         "v4.4 rule constants match THEOREM_v4_4")
    nb.derived(g, "vfdThetaK", 16, f_int, f"{V44_CAMP} :: rule > constants_note (K = 16)")
    nb.derived(g, "vfdThetaMin", 0.005, f_fix(3), f"{V44_CAMP} :: rule > constants_note (theta_min = 0.005)")
    nb.derived(g, "vfdThetaMax", 0.95, f_fix(2), f"{V44_CAMP} :: rule > constants_note (theta_max = 0.95)")
    nb.derived(g, "vfdAlphaOne", 1e-7, f_sci(0), f"{V44_CAMP} :: rule > constants_note (alpha1)")
    nb.derived(g, "vfdAlphaTwo", 9.0e-7, f_sci(1), f"{V44_CAMP} :: rule > constants_note (alpha2 = beta)")
    nb.derived(g, "vfdAlphaCampaign", 9.0e-6, f_sci(1), f"10 * vfdAlphaTwo (campaign union bound)")
    nb.derived(g, "vfdCrossFitFolds", 4, f_int, f"{V44_CAMP} :: rule > constants_note (4-fold contiguous cross-fit E_I)")

    # KF-G exchangeable DM (C7)
    nb.derived(g, "vfdKfgPartitions", 36, f_int, f"len(partitions)^2 = {len(nb.node(V44_CAMP)['kf_g']['partitions'])}^2")
    nb.num(g, "vfdKfgEps", V44_CAMP, ("kf_g", "eps_ref"), f_fix(2))
    nb.num(g, "vfdKfgConc", V44_CAMP, ("kf_g", "s_conc"), f_int)
    nb.num(g, "vfdKfgAlpha", V44_CAMP, ("kf_g", "alpha_KF"), f_sci(0))
    nb.num(g, "vfdKfgThr", V44_CAMP, ("kf_g", "threshold_log_E"), f_fix(3))
    nb.num(g, "vfdKfgMaxDiff", V44_KFG_EVAL, ("permutation_invariance", "max_abs_diff"), f_fix(1))
    nb.num(g, "vfdKfgPermN", V44_KFG_EVAL, ("permutation_invariance", "n"), f_int)
    nb.num(g, "vfdKfgNullTables", V44_KFG_NULL, ("total_tables",), f_int)
    nb.num(g, "vfdKfgNullAlarms", V44_KFG_NULL, ("total_alarms",), f_int)
    nb.num(g, "vfdKfgNullMaxLogE", V44_KFG_NULL, ("per_law", "K-median", "logE_max"), f_fixs(2))

    # 4-class 200,000 null + 40,000 fresh V-eval9 null
    n_tot = nb.num(g, "vfdRulesNullTot", V44_RULES_NULL, ("total_trials",), f_int)
    nb.num(g, "vfdRulesNullPerClass", V44_RULES_NULL, ("trials_per_class",), f_int)
    nb.num(g, "vfdRulesNullRawCerts", V44_RULES_NULL, ("total_raw_certs",), f_int)
    nb.num(g, "vfdRulesNullPostCerts", V44_RULES_NULL, ("total_certified_after_guards",), f_int)
    nb.num(g, "vfdRulesNullKfgCerts", V44_RULES_NULL, ("total_certified_after_guards_and_kfg",), f_int)
    m_fresh = re.search(r"(\d[\d,]*)\s+fresh null trials", nb.get(V_EVAL9, ("defect_matrix", 6, "verification")))
    need(m_fresh, "fresh null count in V-eval9 C7")
    n_fresh = int(m_fresh.group(1).replace(",", ""))
    nb.derived(g, "vfdRulesNullFresh", n_fresh, f_int, f"{V_EVAL9} :: defect_matrix[6] > verification")
    nb.derived(g, "vfdRulesNullCombined", n_tot + n_fresh, f_int, "vfdRulesNullTot + vfdRulesNullFresh")

    # C6 guards & stress table calibration
    nb.num(g, "vfdOrderZ", V44_CAMP, ("order_guard", "z"), f_int)
    nb.num(g, "vfdOrderFrac", V44_CAMP, ("order_guard", "frac"), f_int)
    n_blocks = len(nb.node(V44_GUARDS)["thresholds"]["R3_SW"]["blocks"])
    n_sw_stats = n_blocks * len(nb.node(V44_GUARDS)["thresholds"]["R3_SW"]["statistics"]["2"])
    need(n_sw_stats == 14, "expected 14 R3-SW stats")
    nb.derived(g, "vfdRThreeSwStats", n_sw_stats, f_int, f"{V44_GUARDS} :: thresholds > R3_SW statistics total")
    nb.num(g, "vfdRThreeSwAlpha", V44_GUARDS, ("thresholds", "R3_SW", "alpha_SW_total"), f_sci(0))
    nb.num(g, "vfdRThreeSwEachAlpha", V44_GUARDS, ("thresholds", "R3_SW", "alpha_each"), f_sci(1))
    nb.num(g, "vfdRThreeMgMeanMax", V44_GUARDS, ("thresholds", "R3_MG", "mean_rate_max"), f_fix(3))
    nb.num(g, "vfdRThreeMgUMax", V44_GUARDS, ("thresholds", "R3_MG", "p_u15_max"), f_fix(4))
    nb.num(g, "vfdRThreeMgVMax", V44_GUARDS, ("thresholds", "R3_MG", "p_v15_max"), f_fix(4))
    nb.num(g, "vfdRThreeMgKfVMax", V44_GUARDS, ("thresholds", "R3_MG", "kf_p_v15_max"), f_fix(2))
    nb.num(g, "vfdRThreeMgKfObs", V44_GUARDS, ("thresholds", "R3_MG", "honest_envelope", "kf_4axis_p_v15_max_observed"), f_fix(4))
    nb.num(g, "vfdRThreeMgLaws", V44_GUARDS, ("thresholds", "R3_MG", "honest_envelope", "n_laws"), f_int)
    nb.num(g, "vfdGuardsHonestTot", V44_GUARDS, ("honest_false_block", "tables"), f_int)
    nb.num(g, "vfdGuardsHonestAny", V44_GUARDS, ("honest_false_block", "any"), f_int)
    nb.num(g, "vfdGuardsHonestSw", V44_GUARDS, ("honest_false_block", "sw"), f_int)
    nb.num(g, "vfdGuardsHonestMg", V44_GUARDS, ("honest_false_block", "mg"), f_int)
    nb.num(g, "vfdGuardsHonestOrd", V44_GUARDS, ("honest_false_block", "order_new"), f_int)
    st_tot = nb.num(g, "vfdGuardsStressTot", V44_GUARDS, ("stress_totals", "tables"), f_int)
    nb.num(g, "vfdGuardsStressOldOrd", V44_GUARDS, ("stress_totals", "wrong_v3_order_old"), f_int)
    nb.num(g, "vfdGuardsStressRaw", V44_GUARDS, ("stress_totals", "wrong_v4_raw"), f_int)
    st_post = nb.num(g, "vfdGuardsStressPost", V44_GUARDS, ("stress_totals", "wrong_v4_all"), f_int)
    need(st_post == 0, "stress post-guard must be 0")
    nb.derived(g, "vfdGuardsStressUpper", 3.0 / st_tot, f_sci(2), "3 / vfdGuardsStressTot (rule-of-three 95% upper)")

    # Unit tests & mandatory rehearsal (41/41 branches, 39/39 package_all)
    need(nb.get(V44_UNIT, ("ok",)) is True, "unit_test_report ok")
    nb.num(g, "vfdUnitChecks", V44_UNIT, ("total_checks",), f_int)
    nb.num(g, "vfdUnitInvalidRefused", V44_UNIT, ("A1_package", "invalid_inputs_refused"), f_int)
    reh = nb.node(V44_REH)
    b_tot = len(reh["branches"])
    b_ok = sum(1 for k in reh["branches"].keys() if nb.get(V44_REH, ("branches", k, "ok")) is True)
    need(b_ok == b_tot == 41, f"expected 41/41 rehearsal branches, got {b_ok}/{b_tot}")
    p_tot = len(reh["package_all"])
    p_ok = sum(1 for k in reh["package_all"].keys() if nb.get(V44_REH, ("package_all", k, "ok")) is True)
    need(p_ok == p_tot == 39, f"expected 39/39 package_all checks, got {p_ok}/{p_tot}")
    nb.derived(g, "vfdRehBranchesOk", b_ok, f_int, f"{V44_REH} :: branches ok count")
    nb.derived(g, "vfdRehBranchesTot", b_tot, f_int, f"{V44_REH} :: branches total")
    nb.derived(g, "vfdRehPkgOk", p_ok, f_int, f"{V44_REH} :: package_all ok count")
    nb.derived(g, "vfdRehPkgTot", p_tot, f_int, f"{V44_REH} :: package_all total")
    nb.num(g, "vfdRehHappySteps", V44_REH, ("happy", "n_steps"), f_int)
    nb.num(g, "vfdRehHappyCert", V44_REH, ("happy", "result", "n_certified_correct"), f_int)
    nb.num(g, "vfdRehHappyFalse", V44_REH, ("happy", "result", "n_false_reported"), f_int)

    # C8 growth (NEVER access h_direct_cert > * > per_id!)
    nb.num(g, "vfdLdirectWorstGrowthOld", V44_C8, ("L_direct", "K-median-x2.5", "min_growth_v3"), f_sci(2))
    nb.num(g, "vfdLdirectWorstGrowthNew", V44_C8, ("L_direct", "K-median-x2.5", "min_growth_v4"), f_sci(2))
    nb.num(g, "vfdLdirectMeanGrowthOld", V44_C8, ("L_direct", "K-median-x2.5", "mean_growth_v3"), f_sci(2))
    nb.num(g, "vfdLdirectMeanGrowthNew", V44_C8, ("L_direct", "K-median-x2.5", "mean_growth_v4"), f_sci(2))
    nb.num(g, "vfdRSeventeenGrowthOld", V44_C8, ("r17", "r17_m44_K-median_x1.5_B201", "v3_grid_K12_lo0.05", "min_growth"), f_sci(2))
    nb.num(g, "vfdRSeventeenGrowthNew", V44_C8, ("r17", "r17_m44_K-median_x1.5_B201", "v4_grid_K16_lo0.005", "min_growth"), f_sci(2))

    # B5 2,048-shot probes R4-R7
    nb.num(g, "vfdPreShotsProbe", V44_PROBES, ("shots",), f_int)
    nb.num(g, "vfdPreRealizations", V44_PROBES, ("realizations_per_class",), f_int)
    nb.num(g, "vfdPreQThr", V44_PROBES, ("results", "PRE_Q23", "Q23_RO_0.08", "count_threshold"), f_int)
    nb.num(g, "vfdPreQFpr", V44_PROBES, ("results", "PRE_Q23", "Q23_RO_0.08", "clean_day_FPR"), f_fix(4))
    nb.num(g, "vfdPreCporThr", V44_PROBES, ("results", "PRE_CPOR", "CP_phi_0.08", "count_threshold"), f_int)
    nb.num(g, "vfdPreCporFpr", V44_PROBES, ("results", "PRE_CPOR", "CP_phi_0.08", "clean_day_FPR"), f_fix(4))
    nb.num(g, "vfdPreZzThr", V44_PROBES, ("results", "PRE_ZZ", "ZZ_30kHz", "count_threshold"), f_int)
    nb.num(g, "vfdPreZzFpr", V44_PROBES, ("results", "PRE_ZZ", "ZZ_30kHz", "clean_day_FPR"), f_fix(2))
    nb.num(g, "vfdPreAuc", V44_PROBES, ("results", "PRE_ZZ", "ZZ_30kHz", "AUC"), f_fix(1))
    nb.num(g, "vfdPreTpr", V44_PROBES, ("results", "PRE_ZZ", "ZZ_30kHz", "TPR"), f_fix(1))
    nb.derived(g, "vfdRFourMin", 0.31, f_fix(2), f"{V44_PROBES} :: results > R4 > candidates > 0.31")
    nb.derived(g, "vfdRFourOldMin", 0.35, f_fix(2), f"{V44_PROBES} :: results > R4 > candidates > 0.35")
    nb.num(g, "vfdRFourCountMin", V44_PROBES, ("results", "R4", "candidates", "0.31", "count_min"), f_int)
    nb.num(g, "vfdRFourFaNew", V44_PROBES, ("results", "R4", "candidates", "0.31", "max_false_alarm"), f_sci(2))
    nb.num(g, "vfdRFourFaOldPct", V44_PROBES, ("results", "R4", "candidates", "0.35", "max_false_alarm"), f_pct(1))
    zz_spec_mask = nb.get(V_EVAL9, ("b3_converged_rerun", "thresholds", "R7_mask"))
    need(zz_spec_mask == 48, f"expected R7_mask=48, got {zz_spec_mask}")
    nb.derived(g, "vfdPreZzMask", zz_spec_mask, f_int, f"{V_EVAL9} :: b3_converged_rerun > thresholds > R7_mask")


def build_aoki_reconcile(nb: Numbers):
    g = "aoki-reconcile"

    def need(cond, msg):
        if not cond:
            raise ValueError(f"{g}: check failed: {msg}")

    nb.rec.text(AOKI_REC_MD)
    p_cnt = nb.num(g, "aokirecLegacyProdCnt", AOKI_REC, ("legacy", "producer", "count"), f_int)
    p_rep = nb.num(g, "aokirecLegacyProdTot", AOKI_REC, ("legacy", "producer", "reps"), f_int)
    p_rate = nb.num(g, "aokirecLegacyProdPct", AOKI_REC, ("legacy", "producer", "rate"), f_pct(1))
    v_cnt = nb.num(g, "aokirecLegacyVerCnt", AOKI_REC, ("legacy", "verifier", "count"), f_int)
    v_rep = nb.num(g, "aokirecLegacyVerTot", AOKI_REC, ("legacy", "verifier", "reps"), f_int)
    v_rate = nb.num(g, "aokirecLegacyVerPct", AOKI_REC, ("legacy", "verifier", "rate"), f_pct(1))
    nb.num(g, "aokirecLegacyDeltaPp", AOKI_REC, ("legacy", "delta_pp"), f_fix(1))
    # Two-sample normal z test for 51/200 vs 73/200
    se = math.sqrt(p_rate * (1 - p_rate) / p_rep + v_rate * (1 - v_rate) / v_rep)
    z_two = abs(v_rate - p_rate) / se
    p_two = math.erfc(z_two / math.sqrt(2.0))
    need(abs(z_two - 2.40) < 0.02 and abs(p_two - 0.0166) < 0.001, "two-sample z/p matches RECONCILIATION.md")
    nb.derived(g, "aokirecLegacyZ", z_two, f_fix(2), "two-sample z for 51/200 vs 73/200")
    nb.derived(g, "aokirecLegacyP", p_two, f_fix(4), "two-sided normal p for 51/200 vs 73/200")

    nb.num(g, "aokirecMatchedReps", AOKI_REC, ("reps_per_condition",), f_int)
    nb.num(g, "aokirecMatchedN", AOKI_REC, ("N",), f_int)
    nb.num(g, "aokirecProdWrongCnt", AOKI_REC, ("conditions", "N4_eps0.20", "producer_wrong"), f_int)
    nb.num(g, "aokirecVerWrongCnt", AOKI_REC, ("conditions", "N4_eps0.20", "verifier_wrong"), f_int)
    nb.num(g, "aokirecProdRatePct", AOKI_REC, ("conditions", "N4_eps0.20", "producer_wrong_rate"), f_pct(3))
    nb.num(g, "aokirecVerRatePct", AOKI_REC, ("conditions", "N4_eps0.20", "verifier_wrong_rate"), f_pct(3))
    nb.num(g, "aokirecProdRateOne", AOKI_REC, ("conditions", "N4_eps0.20", "producer_wrong_rate"), f_pct(1))
    nb.num(g, "aokirecVerRateOne", AOKI_REC, ("conditions", "N4_eps0.20", "verifier_wrong_rate"), f_pct(1))
    nb.num(g, "aokirecAgreePct", AOKI_REC, ("conditions", "N4_eps0.20", "paired_agreement_rate"), f_pct(3))
    nb.num(g, "aokirecMcnemarZ", AOKI_REC, ("conditions", "N4_eps0.20", "paired_mcnemar_z"), f_fix(3))
    nb.num(g, "aokirecMcnemarP", AOKI_REC, ("conditions", "N4_eps0.20", "paired_mcnemar_two_sided_p"), f_fix(4))
    nb.num(g, "aokirecNFiveAgreePct", AOKI_REC, ("conditions", "N5_eps0.20", "paired_agreement_rate"), f_pct(3))


def build_r10_physics_closure(nb: Numbers):
    g = "r10-physics-closure"

    def need(cond, msg):
        if not cond:
            raise ValueError(f"{g}: check failed: {msg}")

    # B3 JointBranchDM 4-axis MC
    nb.num(g, "rtenMcDays", R10_JOINT, ("device_days_per_regime",), f_int)
    nb.num(g, "rtenMcPerDay", R10_JOINT, ("campaigns_per_device_day",), f_int)
    nb.num(g, "rtenMcTot", R10_JOINT, ("campaigns_per_regime",), f_int)
    nb.num(g, "rtenLocRawOld", R10_JOINT, ("summary", "Localized_e01_ge_045", "v4.3.2", "counts", "false_cert_reported_campaigns"), f_int)  # check below
    # Rebind clean exact paths
    nb.items.pop()
    nb.names.remove("rtenLocRawOld")
    nb.num(g, "rtenLocRawOld", R10_JOINT, ("summary", "Localized_e01_ge_045", "v4.3.2", "counts", "false_cert_raw_campaigns"), f_int)
    nb.num(g, "rtenLocRepOld", R10_JOINT, ("summary", "Localized_e01_ge_045", "v4.3.2", "counts", "false_cert_reported_campaigns"), f_int)
    nb.num(g, "rtenLocRepRateOld", R10_JOINT, ("summary", "Localized_e01_ge_045", "v4.3.2", "false_cert_rate_reported", "estimate"), f_fix(4))
    nb.num(g, "rtenLocRawNew", R10_JOINT, ("summary", "Localized_e01_ge_045", "v4.4", "counts", "false_cert_raw_campaigns"), f_int)
    nb.num(g, "rtenLocRepNew", R10_JOINT, ("summary", "Localized_e01_ge_045", "v4.4", "counts", "false_cert_reported_campaigns"), f_int)
    nb.num(g, "rtenLocPStartNew", R10_JOINT, ("summary", "Localized_e01_ge_045", "v4.4", "P_START", "estimate"), f_fix(4))
    nb.num(g, "rtenLocPSuccNew", R10_JOINT, ("summary", "Localized_e01_ge_045", "v4.4", "P_success", "estimate"), f_fix(4))

    g_p0_old = nb.num(g, "rtenGoodPStartOld", R10_JOINT, ("summary", "Screened_Good_H9s", "v4.3.2", "P_START", "estimate"), f_fix(4))
    g_s_old = nb.num(g, "rtenGoodPSuccOld", R10_JOINT, ("summary", "Screened_Good_H9s", "v4.3.2", "P_success", "estimate"), f_fix(4))
    nb.derived(g, "rtenGoodCondOld", g_s_old / g_p0_old, f_pct(2), "rtenGoodPSuccOld / rtenGoodPStartOld")
    g_p0_new = nb.num(g, "rtenGoodPStartNew", R10_JOINT, ("summary", "Screened_Good_H9s", "v4.4", "P_START", "estimate"), f_fix(4))
    g_s_new = nb.num(g, "rtenGoodPSuccNew", R10_JOINT, ("summary", "Screened_Good_H9s", "v4.4", "P_success", "estimate"), f_fix(4))
    nb.derived(g, "rtenGoodCondNew", g_s_new / g_p0_new, f_pct(2), "rtenGoodPSuccNew / rtenGoodPStartNew")
    g_b432 = nb.get(R10_JOINT, ("summary", "Screened_Good_H9s", "v4.3.2", "qpu_seconds_base_per_campaign", "estimate"))
    g_b44 = nb.get(R10_JOINT, ("summary", "Screened_Good_H9s", "v4.4", "qpu_seconds_base_per_campaign", "estimate"))
    g_p432 = nb.get(R10_JOINT, ("summary", "Screened_Good_H9s", "v4.3.2", "qpu_seconds_pess_per_campaign", "estimate"))
    g_p44 = nb.get(R10_JOINT, ("summary", "Screened_Good_H9s", "v4.4", "qpu_seconds_pess_per_campaign", "estimate"))
    nb.derived(g, "rtenGoodSavedBase", g_b432 - g_b44, f_fix(2), "Screened_Good_H9s base QPU s saved vs v4.3.2")
    nb.derived(g, "rtenGoodSavedPess", g_p432 - g_p44, f_fix(2), "Screened_Good_H9s pess QPU s saved vs v4.3.2")

    t_p0 = nb.num(g, "rtenTypPStartNew", R10_JOINT, ("summary", "Typical_H8", "v4.4", "P_START", "estimate"), f_fix(4))
    t_s = nb.num(g, "rtenTypPSuccNew", R10_JOINT, ("summary", "Typical_H8", "v4.4", "P_success", "estimate"), f_fix(4))
    nb.derived(g, "rtenTypCondNew", t_s / t_p0, f_pct(2), "rtenTypPSuccNew / rtenTypPStartNew")
    t_b432 = nb.get(R10_JOINT, ("summary", "Typical_H8", "v4.3.2", "qpu_seconds_base_per_campaign", "estimate"))
    t_b44 = nb.get(R10_JOINT, ("summary", "Typical_H8", "v4.4", "qpu_seconds_base_per_campaign", "estimate"))
    t_p432 = nb.get(R10_JOINT, ("summary", "Typical_H8", "v4.3.2", "qpu_seconds_pess_per_campaign", "estimate"))
    t_p44 = nb.get(R10_JOINT, ("summary", "Typical_H8", "v4.4", "qpu_seconds_pess_per_campaign", "estimate"))
    nb.derived(g, "rtenTypSavedBase", t_b432 - t_b44, f_fix(2), "Typical_H8 base QPU s saved vs v4.3.2")
    nb.derived(g, "rtenTypSavedPess", t_p432 - t_p44, f_fix(2), "Typical_H8 pess QPU s saved vs v4.3.2")

    nb.num(g, "rtenAdvPStartNew", R10_JOINT, ("summary", "Adverse", "v4.4", "P_START", "estimate"), f_fix(1))
    nb.num(g, "rtenAdvPSuccNew", R10_JOINT, ("summary", "Adverse", "v4.4", "P_success", "estimate"), f_fix(1))
    a_b432 = nb.get(R10_JOINT, ("summary", "Adverse", "v4.3.2", "qpu_seconds_base_per_campaign", "estimate"))
    a_b44 = nb.get(R10_JOINT, ("summary", "Adverse", "v4.4", "qpu_seconds_base_per_campaign", "estimate"))
    a_p432 = nb.get(R10_JOINT, ("summary", "Adverse", "v4.3.2", "qpu_seconds_pess_per_campaign", "estimate"))
    a_p44 = nb.get(R10_JOINT, ("summary", "Adverse", "v4.4", "qpu_seconds_pess_per_campaign", "estimate"))
    nb.derived(g, "rtenAdvSavedBase", a_b432 - a_b44, f_fix(2), "Adverse base QPU s saved vs v4.3.2")
    nb.derived(g, "rtenAdvSavedPess", a_p432 - a_p44, f_fix(2), "Adverse pess QPU s saved vs v4.3.2")
    mg_sum = sum(nb.get(R10_JOINT, ("summary", r, "v4.4", "blocking_gate_hits", "A_r3_mg")) for r in nb.node(R10_JOINT)["regimes"])
    need(mg_sum == 0, f"expected 0 A_r3_mg alerts in all 4 regimes, got {mg_sum}")
    nb.derived(g, "rtenRThreeMgAlerts", mg_sum, f_int, f"sum of v4.4 A_r3_mg across all 4 regimes in {R10_JOINT}")

    # B4 qutrit |2> leakage (NEVER access levels > * > designs > * > keys!)
    nb.num(g, "rtenQutritPLeak", R10_QUTRIT, ("levels", "0.003", "p_leak"), f_sci(0))
    nb.num(g, "rtenQutritCampaigns", R10_QUTRIT, ("campaigns_per_level",), f_int)
    nb.num(g, "rtenQutritTables", R10_QUTRIT, ("target_tables_per_design_per_level",), f_int)
    nb.num(g, "rtenQutritHEta", R10_QUTRIT, ("levels", "0.003", "designs", "H-direct", "aggregate", "eta_mean"), f_fix(4))
    nb.num(g, "rtenQutritHEtaLoss", R10_QUTRIT, ("levels", "0.003", "designs", "H-direct", "aggregate", "eta_loss_vs_p0"), f_fix(4))
    nb.num(g, "rtenQutritHMarginMin", R10_QUTRIT, ("levels", "0.003", "designs", "H-direct", "aggregate", "class_ii_margin_v44_min"), f_fixs(4))
    nb.num(g, "rtenQutritHMarginMean", R10_QUTRIT, ("levels", "0.003", "designs", "H-direct", "aggregate", "class_ii_margin_v44_mean"), f_fixs(4))
    nb.num(g, "rtenQutritLEta", R10_QUTRIT, ("levels", "0.003", "designs", "L-direct", "aggregate", "eta_mean"), f_fix(4))
    nb.num(g, "rtenQutritLEtaLoss", R10_QUTRIT, ("levels", "0.003", "designs", "L-direct", "aggregate", "eta_loss_vs_p0"), f_fix(4))
    nb.num(g, "rtenQutritLMarginMin", R10_QUTRIT, ("levels", "0.003", "designs", "L-direct", "aggregate", "class_ii_margin_v44_min"), f_fixs(4))
    nb.num(g, "rtenQutritLMarginMean", R10_QUTRIT, ("levels", "0.003", "designs", "L-direct", "aggregate", "class_ii_margin_v44_mean"), f_fixs(4))
    fc_sum = sum(
        nb.get(R10_QUTRIT, ("levels", lv, "campaign_mc", "designs", dk, "v44", "table_false_cert_count"))
        + nb.get(R10_QUTRIT, ("levels", lv, "campaign_mc", "designs", dk, "v44", "reported_false_certifications"))
        for lv in nb.node(R10_QUTRIT)["levels"].keys()
        for dk in ("H-direct", "L-direct")
    )
    need(fc_sum == 0, f"expected 0 qutrit false certs, got {fc_sum}")
    nb.derived(g, "rtenQutritFalseCerts", fc_sum, f_int, f"total v4.4 false certs across all levels/designs in {R10_QUTRIT}")
    nb.num(g, "rtenQutritKfZeroSLeak", R10_QUTRIT, ("levels", "0.003", "campaign_mc", "kf0_and_kf", "S_leak_rate"), f_pct(1))
    nb.num(g, "rtenQutritKfZeroRFour", R10_QUTRIT, ("levels", "0.003", "campaign_mc", "kf0_and_kf", "R4_P0_rate"), f_pct(1))

    # B5 SPEC+ in-measurement relaxation
    nb.derived(g, "rtenSpecPlusCorners", len(nb.node(R10_SPEC)["corners"]), f_int, f"{R10_SPEC} :: len(corners)")
    nb.num(g, "rtenSpecMedMarginOld", R10_SPEC, ("corners", "K-median", "circuits", "d7", "RuleS", "theta_min_0.005", 0), f_fix(5))
    nb.num(g, "rtenSpecMedMarginNew", R10_SPEC, ("corners", "K-median", "circuits", "d7", "RuleS_SPEC_plus", "theta_min_0.005", 0), f_fix(5))
    nb.num(g, "rtenSpecSlowMarginOld", R10_SPEC, ("corners", "sim_corner_slow", "circuits", "d7", "RuleS", "theta_min_0.005", 0), f_fix(5))
    nb.num(g, "rtenSpecSlowMarginNew", R10_SPEC, ("corners", "sim_corner_slow", "circuits", "d7", "RuleS_SPEC_plus", "theta_min_0.005", 0), f_fix(5))
    nb.num(g, "rtenSpecMedKfPZeroOld", R10_SPEC, ("corners", "K-median", "circuits", "KF0", "SPEC_P_cell0"), f_fix(5))
    nb.num(g, "rtenSpecMedKfPZeroNew", R10_SPEC, ("corners", "K-median", "circuits", "KF0", "SPEC_plus_P_cell0"), f_fix(5))
    nb.num(g, "rtenSpecXOneFiveKfPZeroOld", R10_SPEC, ("corners", "K-median-x1.5", "circuits", "KF0", "SPEC_P_cell0"), f_fix(5))
    nb.num(g, "rtenSpecXOneFiveKfPZeroNew", R10_SPEC, ("corners", "K-median-x1.5", "circuits", "KF0", "SPEC_plus_P_cell0"), f_fix(5))


def build_paper(nb: Numbers):  # noqa: F811 -- chained wrapper (v0.6)
    _build_paper_before_v06(nb)
    build_v44_and_veval9(nb)
    build_aoki_reconcile(nb)
    build_r10_physics_closure(nb)


_build_paper_before_v10 = build_paper


# ===========================================================================
# v1.0 -- live ibm_kingston hardware: v4.4.1 Attempt #1 (w20), Amendment 2 v4.4.2 (w21)
# and the live certification run (w22).  Only sanitized public return files are read.
# Privacy: decode tables and KF tables are keyed by the re-blinded file IDs; they are only
# opened through Node.raw() on the 'tables' / 'kf' object (recorded as 'tables/*'), never
# iterated by key, and no ID leaves this function.
# ===========================================================================
R6 = "r6_m4_redesign/"
W19 = R6 + "w19_campaign_v4_4_1/"
W20 = R6 + "w20_hardware_attempt1_v4_4_1/"
W21 = R6 + "w21_campaign_v4_4_2/"
W22 = R6 + "w22_hardware_run_v4_4_2/"
_KEYNAMES = ["One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten"]


def _hw_tables(nb: Numbers, f: str) -> list:
    return list(nb.node(f)["tables"].raw().values())


def _hw_role(tabs, role):
    return [t for t in tabs if t["role"] == role]


def build_live_hardware_v10(nb: Numbers):
    g = "live-hardware-v1.0"

    def need(cond, msg):
        if not cond:
            raise ValueError(f"{g}: check failed: {msg}")

    mh = nb.rec.text(MILESTONE_H)
    # ---- frozen registrations (w19 = v4.4.1, w21 = v4.4.2) -------------------------------
    sha_by = {}
    for tag, wdir, camp in (("vfe", W19, "campaign_v4_4_1"), ("vff", W21, "campaign_v4_4_2")):
        cfile = f"{wdir}{camp}.json"
        disk = ev.sha256_file(ev.RESEARCH / cfile)
        need(nb.rec.text(f"{wdir}{camp}.sha256").strip().split()[0] == disk, f"{camp}.sha256 vs disk")
        need(nb.get(f"{wdir}freeze/out/f3_freeze.json", ("sha256",)) == disk, f"{camp} freeze sha")
        need(nb.get(f"{wdir}freeze/out/f3_freeze.json", ("check_user_package_ok",)) is True, f"{camp} package ok")
        need(disk in mh, f"MILESTONE_H cites {camp}")
        sha_by[tag] = disk
        nb.derived(g, f"{tag}ShaShort", disk[:8], str, f"first 8 hex of {cfile} sha256")
        nb.derived(g, f"{tag}ShaTail", disk[-8:], str, f"last 8 hex of {cfile} sha256")
        nb.num(g, f"{tag}Pins", f"{wdir}freeze/out/f3_freeze.json", ("n_pins",), f_int)
    thm2 = ev.sha256_file(ev.RESEARCH / f"{W21}theory/THEOREM_v4_4_2.md")
    nb.derived(g, "vffThmShaShort", thm2[:8], str, f"first 8 hex of {W21}theory/THEOREM_v4_4_2.md sha256")
    nb.derived(g, "vffThmShaTail", thm2[-8:], str, f"last 8 hex of {W21}theory/THEOREM_v4_4_2.md sha256")
    nb.num(g, "vffUnitChecks", W21 + "integrate/out/unit_test_report.json", ("total_checks",), f_int)
    reh = nb.node(W21 + "integrate/out/rehearsal_summary.json")
    b_ok = sum(1 for k in reh["branches"].keys()
               if nb.get(W21 + "integrate/out/rehearsal_summary.json", ("branches", k, "ok")) is True)
    b_tot = len(reh["branches"])
    need(b_ok == b_tot, "v4.4.2 rehearsal branches")
    nb.derived(g, "vffRehBranchesOk", b_ok, f_int, "count ok branches in w21 rehearsal_summary")
    nb.derived(g, "vffRehBranchesTot", b_tot, f_int, "count branches in w21 rehearsal_summary")
    nb.derived(g, "vffThrOne", -math.log(1e-7), f_fix(3), "ln(1/alpha1), alpha1 = 1e-7")
    nb.derived(g, "vffThrTwo", -math.log(9e-7), f_fix(3), "ln(1/alpha2), alpha2 = 9e-7")
    # Amendment 2 content
    GC = W21 + "integrate/out/guards_calibration_v44.json"
    mg = ("thresholds", "R3_MG")
    old_kf = nb.get(GC, mg + ("bit_rate_max", 4))
    new_kf0 = nb.get(GC, mg + ("kf_bit_rate_max", 4))
    new_kf1 = nb.get(GC, mg + ("kf_bit_rate_max", 5))
    need(abs(new_kf0 - 0.66) < 1e-12 and abs(new_kf1 - 0.60) < 1e-12, "Amendment 2 kf envelope values")
    nb.add(g, "vffKfOldCbZeroMax", old_kf, f_fix(4), f"{GC} :: thresholds > R3_MG > bit_rate_max > [4]")
    nb.add(g, "vffKfNewCbZeroMax", new_kf0, f_fix(2), f"{GC} :: thresholds > R3_MG > kf_bit_rate_max > [4]")
    nb.add(g, "vffKfNewCbRestMax", new_kf1, f_fix(2), f"{GC} :: thresholds > R3_MG > kf_bit_rate_max > [5]")
    nb.regex(g, "vffKfQutritRef", GC, r"KF_0_0\.003\.npz cb = \[([0-9.]+)", f_fix(4), 1, float)
    PC = W21 + "integrate/out/probe_calibration_2048.json"
    pr = ("results",)
    nb.num(g, "vffPreQThr", PC, pr + ("PRE_Q23", "Q23_RO_0.08", "count_threshold"), f_int)
    nb.num(g, "vffPreCporThr", PC, pr + ("PRE_CPOR", "CP_phi_0.08", "count_threshold"), f_int)
    nb.num(g, "vffPreZzThr", PC, pr + ("PRE_ZZ", "ZZ_30kHz", "count_threshold"), f_int)
    nb.num(g, "vffPreCporFa", PC, pr + ("PRE_CPOR", "CP_phi_0.08", "clean_day_FPR"), f_pct(1))
    nb.num(g, "vffPreCporTprCp", PC, pr + ("PRE_CPOR", "CP_phi_0.08", "TPR"), f_fix(2))
    nb.num(g, "vffPreCporTprOr", PC, pr + ("PRE_CPOR", "OR_eps_sx_0.06", "TPR"), f_fix(1))
    nb.num(g, "vffPreZzTprZz", PC, pr + ("PRE_ZZ", "ZZ_30kHz", "TPR"), f_fix(1))
    nb.num(g, "vffPreZzTprPmd", PC, pr + ("PRE_ZZ", "p_md_0.05", "TPR"), f_fix(1))

    # ---- the two live attempts -----------------------------------------------------------
    for tag, wdir in (("hwa", W20), ("hwb", W22)):
        pub = wdir + "public/"
        oc = pub + "outcome.json"
        cs = nb.get(oc, ("campaign_sha256",))
        nb.derived(g, f"{tag}CampShaShort", cs[:8], str, f"first 8 hex of {oc} :: campaign_sha256")
        nb.derived(g, f"{tag}CampShaTail", cs[-8:], str, f"last 8 hex of {oc} :: campaign_sha256")
        nb.num(g, f"{tag}Outcome", oc, ("outcome",), tex_escape)
        nb.num(g, f"{tag}NCertOk", oc, ("n_certified_correct",), f_int)
        nb.num(g, f"{tag}NFalse", oc, ("n_false_reported",), f_int)
        lay = pub + "layout_choice.json"
        nb.num(g, f"{tag}Backend", lay, ("backend",), tex_escape)
        nb.num(g, f"{tag}ControlQubit", lay, ("choice", "control_physical"), f_int)
        nb.num(g, f"{tag}ControlRo", lay, ("choice", "control_readout_error"), f_fix(4))
        need(nb.get(lay, ("choice", "inside_simulated_region")) is True, f"{tag} inside region")
        emb = [nb.get(lay, ("choice", "embedding", i)) for i in range(5)]
        need(emb == [58, 71, 72, 70, 69], f"{tag} placement")
        nb.derived(g, f"{tag}Placement", ",".join(map(str, emb)), str, f"{lay} :: choice > embedding")
        led = pub + "ledger.json"
        ents = {}
        for e in nb.node(led)["entries"]:
            ents[e["job"]] = e["usage_s"]
        order = ["P1", "P1b", "PRE", "A"] + (["B"] if tag == "hwb" else [])
        need(sorted(ents) == sorted(order), f"{tag} ledger jobs {sorted(ents)}")
        for job in order:
            jn = {"P1": "POne", "P1b": "POneB", "PRE": "Pre", "A": "A", "B": "B"}[job]
            nb.derived(g, f"{tag}Usage{jn}", ents[job], f_fix(1), f"{led} :: entries[job={job}] > usage_s")
        tot = sum(ents.values())
        nb.derived(g, f"{tag}UsageTot", tot, f_fix(1), f"sum of {led} entries usage_s")
        r0 = nb.num(g, f"{tag}RStart", led, ("R_start",), f_fix(1))
        nb.derived(g, f"{tag}Remaining", r0 - tot, f_fix(1), f"{led} :: R_start - sum(usage_s)")
        # leak scan and sigma hygiene
        nb.num(g, f"{tag}LeakFiles", wdir + "leakscan_public.json", ("n_files_scanned",), f_int)
        need(nb.get(wdir + "leakscan_public.json", ("n_findings",)) == 0, f"{tag} leak findings")
        nb.num(g, f"{tag}SigmaDigests", wdir + "sigma_hygiene.json", ("hygiene", "n_forbidden_values"), f_int)
        need(nb.get(wdir + "sigma_hygiene.json", ("hygiene", "n_findings")) == 0, f"{tag} sigma findings")
        # pre-job statistics
        cr = pub + "calib_report.json"
        st = ("registered_evaluator", "statistics")
        need(nb.get(cr, ("registered_evaluator", "verdict")) == "START", f"{tag} PRE verdict")
        for key, nm in (("R4_KF0_P0", "PreRFour"), ("R5_Q23", "PreRFive"), ("R6_CPOR", "PreRSix"),
                        ("R7_ZZ_PMD", "PreRSeven"), ("S_leak", "SLeak"), ("S_q0", "SQZero"), ("S_q1", "SQOne")):
            nb.num(g, f"{tag}{nm}Count", cr, st + (key, "count"), f_int)
            nb.num(g, f"{tag}{nm}Thr", cr, st + (key, "threshold"), f_int)
        nb.num(g, f"{tag}PreRFourPct", cr, st + ("R4_KF0_P0", "rate"), f_pct(2))
        # F13 acquisition order (P1b)
        p1b = pub + "probe/P1b_report.json"
        f13 = ("report", "checks", "F13_acquisition_order")
        if not nb.rec.exists(p1b):
            raise FileNotFoundError(p1b)
        need(nb.get(p1b, f13 + ("ok",)) is True, f"{tag} F13 ok")
        pi1 = nb.num(g, f"{tag}FThirteenPi", p1b, f13 + ("pi1",), f_fix(4))
        nb.num(g, f"{tag}FThirteenObs", p1b, f13 + ("p11_observed",), f_fix(4))
        nb.num(g, f"{tag}FThirteenShuf", p1b, f13 + ("p11_if_shuffled",), f_fix(4))
        need(abs(nb.get(p1b, f13 + ("p11_if_shuffled",)) - pi1 * pi1) < 1e-9, f"{tag} p11 shuffled = pi1^2")
        # decode tables (Job A) -- no ID is ever read
        dA = pub + "decode_A.json"
        tabs = _hw_tables(nb, dA)
        kats = {t["cert_key"]: t for t in _hw_role(tabs, "kat")}
        need(sorted(kats) == [2, 3] and all(t["certified"] for t in kats.values()), f"{tag} Job A KATs certified")
        nb.derived(g, f"{tag}AKatTwoLogEI", kats[2]["log_EI"], f_fix(2), f"{dA} :: tables/* role=kat cert_key=2 log_EI")
        nb.derived(g, f"{tag}AKatThreeLogEI", kats[3]["log_EI"], f_fix(2), f"{dA} :: tables/* role=kat cert_key=3 log_EI")
        kf = _hw_role(tabs, "kf")
        need(len(kf) == 1, f"{tag} one KF table")
        kfmg = kf[0]["marginal_collapse_guard"]
        nb.derived(g, f"{tag}AKfCbZero", kfmg["bit_rates"][4], f_fix(4), f"{dA} :: tables/* role=kf marginal_collapse_guard > bit_rates[4]")
        nb.derived(g, f"{tag}AKfPVFifteen", kfmg["p_v15"], f_fix(4), f"{dA} :: tables/* role=kf marginal_collapse_guard > p_v15")
        nb.derived(g, f"{tag}AKfLogEI", kf[0]["log_EI"], f_fixs(2), f"{dA} :: tables/* role=kf log_EI")
        cal = [v["frac_expected"] for v in nb.node(dA)["calibration"].raw().values()]
        need(len(cal) == 4, f"{tag} 4 canaries")
        nb.derived(g, f"{tag}ACanMin", min(cal), f_pct(2), f"{dA} :: calibration > min frac_expected")
        nb.derived(g, f"{tag}ACanMax", max(cal), f_pct(2), f"{dA} :: calibration > max frac_expected")
        kfg = pub + "kfg_A.json"
        kfv = list(nb.node(kfg)["kf"].raw().values())
        need(len(kfv) == 1 and kfv[0]["alarm"] is False, f"{tag} KF-G A")
        nb.derived(g, f"{tag}AKfgLogE", kfv[0]["log_E"], f_fixs(2), f"{kfg} :: kf/* log_E")
        nb.derived(g, f"{tag}KfgThr", kfv[0]["threshold"], f_fix(3), f"{kfg} :: kf/* threshold")
        gate = nb.get(pub + "gate_A.json", ("gate_action",))
        nb.derived(g, f"{tag}GateA", gate, tex_escape, f"{pub}gate_A.json :: gate_action")
        need(gate == ("STOP" if tag == "hwa" else "RUN_B"), f"{tag} gate action")
        rfa = pub + "refetch_A.json"
        need(nb.get(rfa, ("match",)) is True, f"{tag} refetch A match")

    # ---- Attempt #1 stop reason ---------------------------------------------------------
    need(nb.get(W20 + "public/outcome.json", ("outcome",)) == "no-conclusion", "w20 outcome")
    need(nb.get(W20 + "public/outcome.json", ("psi_phase", "sigma_opened_after")) is False, "w20 sigma closed")
    need(nb.get(W20 + "public/outcome.json", ("psi_phase", "gate_reasons", 0)) == "KF_MARGINAL_COLLAPSE", "w20 reason")
    cb_a1 = [v for v in nb.items if v["name"] == "hwaAKfCbZero"][0]["value"]
    cb_a2 = [v for v in nb.items if v["name"] == "hwbAKfCbZero"][0]["value"]
    nb.derived(g, "hwaKfExcess", cb_a1 - old_kf, f_fixs(4), "hwaAKfCbZero - vffKfOldCbZeroMax")
    nb.derived(g, "hwbKfExcess", cb_a2 - old_kf, f_fixs(4), "hwbAKfCbZero - vffKfOldCbZeroMax")
    need(cb_a1 > old_kf and cb_a2 > old_kf and cb_a2 <= new_kf0, "KF cb[0] vs old / new envelope")

    # ---- live run under v4.4.2 -----------------------------------------------------------
    pub = W22 + "public/"
    oc = pub + "outcome.json"
    need(nb.get(oc, ("outcome",)) == "success" and nb.get(oc, ("n_certified_correct",)) == 10
         and nb.get(oc, ("n_targets",)) == 10 and nb.get(oc, ("n_false_reported",)) == 0, "w22 verdict")
    nb.num(g, "hwbNTargets", oc, ("n_targets",), f_int)
    nb.num(g, "hwbDupBlocked", oc, ("duplicate", "n_blocked"), f_int)
    need(nb.get(oc, ("psi_phase", "validity")) == "VALID", "w22 Job B valid")
    nb.num(g, "hwbRandDenom", oc, ("randomisation", "n_factorial"), f_int)
    nb.num(g, "hwbRandP", oc, ("randomisation", "p_float"), f_sci(2))
    nb.num(g, "hwbRandLogTen", oc, ("randomisation", "log10_p"), f_fixs(2))
    nb.num(g, "hwbRandTail", oc, ("randomisation", "tail_count"), f_int)
    need(nb.get(oc, ("randomisation", "p")) == "1/3628800", "w22 exact p")
    per = nb.node(oc)["per_target_sorted_by_key"]
    need(len(per) == 10 and all(nb.get(oc, ("per_target_sorted_by_key", i, "outcome")) == "CERTIFIED_CORRECT"
                                and nb.get(oc, ("per_target_sorted_by_key", i, "cert_key")) == i + 1
                                and nb.get(oc, ("per_target_sorted_by_key", i, "key")) == i + 1
                                for i in range(10)), "w22 per-target outcomes")
    dB = pub + "decode_B.json"
    tb = _hw_tables(nb, dB)
    tg = {t["cert_key"]: t for t in _hw_role(tb, "target")}
    need(sorted(tg) == list(range(1, 11)) and all(t["certified"] for t in tg.values()), "w22 targets certified")
    thr1 = -math.log(1e-7)
    ei, pw = [], []
    for k in range(1, 11):
        nb.derived(g, f"hwbTgtKey{_KEYNAMES[k - 1]}LogEI", tg[k]["log_EI"], f_fix(2), f"{dB} :: tables/* role=target cert_key={k} log_EI")
        ei.append(tg[k]["log_EI"])
        pw.append(tg[k]["pair_margin"] + thr1)
    nb.derived(g, "hwbTgtLogEIMin", min(ei), f_fix(2), f"min over {dB} tables/* role=target log_EI")
    nb.derived(g, "hwbTgtLogEIMax", max(ei), f_fix(2), f"max over {dB} tables/* role=target log_EI")
    nb.derived(g, "hwbTgtLogEIMinKey", ei.index(min(ei)) + 1, f_int, "key attaining the minimum target log_EI")
    nb.derived(g, "hwbTgtLogEIMaxKey", ei.index(max(ei)) + 1, f_int, "key attaining the maximum target log_EI")
    nb.derived(g, "hwbTgtPairMin", min(pw), f_fix(2), f"min over targets of pair_margin + ln(1/alpha1) in {dB}")
    nb.derived(g, "hwbTgtPairMax", max(pw), f_fix(2), f"max over targets of pair_margin + ln(1/alpha1) in {dB}")
    nb.derived(g, "hwbTgtGuardFlags", sum(1 for t in tg.values() if t["any_guard_flag"]), f_int,
               f"count of targets with any guard flag in {dB}")
    kb = {t["cert_key"]: t for t in _hw_role(tb, "kat")}
    need(sorted(kb) == [2, 3] and all(t["certified"] for t in kb.values()), "w22 Job B KATs")
    nb.derived(g, "hwbBKatTwoLogEI", kb[2]["log_EI"], f_fix(2), f"{dB} :: tables/* role=kat cert_key=2 log_EI")
    nb.derived(g, "hwbBKatThreeLogEI", kb[3]["log_EI"], f_fix(2), f"{dB} :: tables/* role=kat cert_key=3 log_EI")
    kfb = _hw_role(tb, "kf")
    need(len(kfb) == 1 and not kfb[0]["certified"], "w22 Job B KF not certified")
    nb.derived(g, "hwbBKfLogEI", kfb[0]["log_EI"], f_fixs(2), f"{dB} :: tables/* role=kf log_EI")
    nb.derived(g, "hwbBKfCbZero", kfb[0]["marginal_collapse_guard"]["bit_rates"][4], f_fix(4),
               f"{dB} :: tables/* role=kf marginal_collapse_guard > bit_rates[4]")
    calb = [v["frac_expected"] for v in nb.node(dB)["calibration"].raw().values()]
    need(len(calb) == 4, "w22 B canaries")
    nb.derived(g, "hwbBCanMin", min(calb), f_pct(2), f"{dB} :: calibration > min frac_expected")
    nb.derived(g, "hwbBCanMax", max(calb), f_pct(2), f"{dB} :: calibration > max frac_expected")
    kfgb = pub + "kfg_B.json"
    kv = list(nb.node(kfgb)["kf"].raw().values())
    need(len(kv) == 1 and kv[0]["alarm"] is False, "w22 KF-G B")
    nb.derived(g, "hwbBKfgLogE", kv[0]["log_E"], f_fixs(2), f"{kfgb} :: kf/* log_E")
    need(nb.get(pub + "refetch_B.json", ("match",)) is True, "w22 refetch B")
    nb.derived(g, "hwbRefetchMatches", 2, f_int, "refetch_A.json and refetch_B.json both match (checked above)")
    nb.derived(g, "hwbBShots", 17 * 8192, f_int, "17 PUBs x 8192 shots (registered Job B profile, vfdBPubs x N_T)")
    cum = [v for v in nb.items if v["name"] == "hwaUsageTot"][0]["value"] + [v for v in nb.items if v["name"] == "hwbUsageTot"][0]["value"]
    nb.derived(g, "hwCumUsage", cum, f_fix(1), "hwaUsageTot + hwbUsageTot")
    nb.derived(g, "hwCumRemaining", 600.0 - cum, f_fix(1), "600 s Open Plan allowance - hwCumUsage")
    nb.derived(g, "hwAccountLimit", 600, f_int, "Open Plan allowance 600 s (r5_context sources)")


def build_paper(nb: Numbers):  # noqa: F811 -- chained wrapper (v1.0)
    _build_paper_before_v10(nb)
    build_live_hardware_v10(nb)


_build_paper_before_v11 = build_paper

# ===========================================================================
# v1.1 -- pure prospective confirmatory replication (w23 = v4.4.2-conf,
# w24 = live execution on disjoint physical qubit patch (4,3,16,2,1)).
# Only sanitized public return files are read; decode/KF tables opened solely
# via Node.raw() so no 8-letter file ID ever enters numbers_manifest.json.
# ===========================================================================
W23 = R6 + "w23_campaign_v4_4_2_conf/"
W24 = R6 + "w24_hardware_replication_v4_4_2/"


def build_confirmatory_v11(nb: Numbers):
    g = "confirmatory-hardware-v1.1"

    def need(cond, msg):
        if not cond:
            raise ValueError(f"{g}: check failed: {msg}")

    mh = nb.rec.text(MILESTONE_H)
    cfile = W23 + "campaign_v4_4_2_conf.json"
    disk = ev.sha256_file(ev.RESEARCH / cfile)
    need(nb.rec.text(W23 + "campaign_v4_4_2_conf.sha256").strip().split()[0] == disk, "w23 sha256 vs disk")
    need(nb.get(W23 + "freeze/out/f3_freeze.json", ("sha256",)) == disk, "w23 freeze sha")
    need(nb.get(W23 + "freeze/out/f3_freeze.json", ("check_user_package_ok",)) is True, "w23 package ok")
    need(disk in mh, "MILESTONE_H cites campaign_v4_4_2_conf")
    nb.derived(g, "vfgShaShort", disk[:8], str, f"first 8 hex of {cfile} sha256")
    nb.derived(g, "vfgShaTail", disk[-8:], str, f"last 8 hex of {cfile} sha256")
    nb.num(g, "vfgPins", W23 + "freeze/out/f3_freeze.json", ("n_pins",), f_int)

    pub = W24 + "public/"
    oc = pub + "outcome.json"
    cs = nb.get(oc, ("campaign_sha256",))
    nb.derived(g, "hwcCampShaShort", cs[:8], str, f"first 8 hex of {oc} :: campaign_sha256")
    nb.derived(g, "hwcCampShaTail", cs[-8:], str, f"last 8 hex of {oc} :: campaign_sha256")
    nb.num(g, "hwcOutcome", oc, ("outcome",), tex_escape)
    nb.num(g, "hwcNCertOk", oc, ("n_certified_correct",), f_int)
    nb.num(g, "hwcNFalse", oc, ("n_false_reported",), f_int)
    nb.num(g, "hwcNTargets", oc, ("n_targets",), f_int)
    nb.num(g, "hwcDupBlocked", oc, ("duplicate", "n_blocked"), f_int)
    need(nb.get(oc, ("outcome",)) == "success" and nb.get(oc, ("n_certified_correct",)) == 10
         and nb.get(oc, ("n_targets",)) == 10 and nb.get(oc, ("n_false_reported",)) == 0, "w24 verdict")
    need(nb.get(oc, ("psi_phase", "validity")) == "VALID", "w24 Job B valid")
    nb.num(g, "hwcRandDenom", oc, ("randomisation", "n_factorial"), f_int)
    nb.num(g, "hwcRandP", oc, ("randomisation", "p_float"), f_sci(2))
    nb.num(g, "hwcRandLogTen", oc, ("randomisation", "log10_p"), f_fixs(2))
    nb.num(g, "hwcRandTail", oc, ("randomisation", "tail_count"), f_int)
    need(nb.get(oc, ("randomisation", "p")) == "1/3628800", "w24 exact p")
    per = nb.node(oc)["per_target_sorted_by_key"]
    need(len(per) == 10 and all(nb.get(oc, ("per_target_sorted_by_key", i, "outcome")) == "CERTIFIED_CORRECT"
                                and nb.get(oc, ("per_target_sorted_by_key", i, "cert_key")) == i + 1
                                and nb.get(oc, ("per_target_sorted_by_key", i, "key")) == i + 1
                                for i in range(10)), "w24 per-target outcomes")

    lay = pub + "layout_choice.json"
    nb.num(g, "hwcBackend", lay, ("backend",), tex_escape)
    nb.num(g, "hwcControlQubit", lay, ("choice", "control_physical"), f_int)
    nb.num(g, "hwcControlRo", lay, ("choice", "control_readout_error"), f_fix(4))
    need(nb.get(lay, ("choice", "inside_simulated_region")) is True, "w24 inside region")
    emb = [nb.get(lay, ("choice", "embedding", i)) for i in range(5)]
    need(emb == [4, 3, 16, 2, 1], "w24 placement")
    need(set(emb).isdisjoint({58, 71, 72, 70, 69}), "w24 placement physically disjoint from w20/w22")
    nb.derived(g, "hwcPlacement", ",".join(map(str, emb)), str, f"{lay} :: choice > embedding")

    led = pub + "ledger.json"
    ents = {}
    for e in nb.node(led)["entries"]:
        ents[e["job"]] = e["usage_s"]
    order = ["P1", "P1b", "PRE", "A", "B"]
    need(sorted(ents) == sorted(order), f"w24 ledger jobs {sorted(ents)}")
    for job in order:
        jn = {"P1": "POne", "P1b": "POneB", "PRE": "Pre", "A": "A", "B": "B"}[job]
        nb.derived(g, f"hwcUsage{jn}", ents[job], f_fix(1), f"{led} :: entries[job={job}] > usage_s")
    tot = sum(ents.values())
    nb.derived(g, "hwcUsageTot", tot, f_fix(1), f"sum of {led} entries usage_s")
    r0 = nb.num(g, "hwcRStart", led, ("R_start",), f_fix(1))
    nb.derived(g, "hwcRemaining", r0 - tot, f_fix(1), f"{led} :: R_start - sum(usage_s)")

    nb.num(g, "hwcLeakFiles", W24 + "leakscan_public.json", ("n_files_scanned",), f_int)
    need(nb.get(W24 + "leakscan_public.json", ("n_findings",)) == 0, "w24 leak findings")
    nb.num(g, "hwcSigmaDigests", W24 + "sigma_hygiene.json", ("hygiene", "n_forbidden_values"), f_int)
    need(nb.get(W24 + "sigma_hygiene.json", ("hygiene", "n_findings")) == 0, "w24 sigma findings")

    cr = pub + "calib_report.json"
    st = ("registered_evaluator", "statistics")
    need(nb.get(cr, ("registered_evaluator", "verdict")) == "START", "w24 PRE verdict")
    for key, nm in (("R4_KF0_P0", "PreRFour"), ("R5_Q23", "PreRFive"), ("R6_CPOR", "PreRSix"),
                    ("R7_ZZ_PMD", "PreRSeven")):
        nb.num(g, f"hwc{nm}Count", cr, st + (key, "count"), f_int)
        nb.num(g, f"hwc{nm}Thr", cr, st + (key, "threshold"), f_int)
    nb.num(g, "hwcPreRFourPct", cr, st + ("R4_KF0_P0", "rate"), f_pct(2))

    p1b = pub + "probe/P1b_report.json"
    f13 = ("report", "checks", "F13_acquisition_order")
    need(nb.get(p1b, f13 + ("ok",)) is True, "w24 F13 ok")
    pi1 = nb.num(g, "hwcFThirteenPi", p1b, f13 + ("pi1",), f_fix(4))
    nb.num(g, "hwcFThirteenObs", p1b, f13 + ("p11_observed",), f_fix(4))
    nb.num(g, "hwcFThirteenShuf", p1b, f13 + ("p11_if_shuffled",), f_fix(4))
    need(abs(nb.get(p1b, f13 + ("p11_if_shuffled",)) - pi1 * pi1) < 1e-9, "w24 p11 shuffled = pi1^2")

    dA = pub + "decode_A.json"
    tA = _hw_tables(nb, dA)
    kA = {t["cert_key"]: t for t in _hw_role(tA, "kat")}
    need(sorted(kA) == [2, 3] and all(t["certified"] for t in kA.values()), "w24 Job A KATs")
    nb.derived(g, "hwcAKatTwoLogEI", kA[2]["log_EI"], f_fix(2), f"{dA} :: tables/* role=kat cert_key=2 log_EI")
    nb.derived(g, "hwcAKatThreeLogEI", kA[3]["log_EI"], f_fix(2), f"{dA} :: tables/* role=kat cert_key=3 log_EI")
    kfA = _hw_role(tA, "kf")
    need(len(kfA) == 1, "w24 one KF A")
    cb_c_a = kfA[0]["marginal_collapse_guard"]["bit_rates"][4]
    nb.derived(g, "hwcAKfCbZero", cb_c_a, f_fix(4), f"{dA} :: tables/* role=kf marginal_collapse_guard > bit_rates[4]")
    nb.derived(g, "hwcAKfLogEI", kfA[0]["log_EI"], f_fixs(2), f"{dA} :: tables/* role=kf log_EI")
    calA = [v["frac_expected"] for v in nb.node(dA)["calibration"].raw().values()]
    need(len(calA) == 4, "w24 4 A canaries")
    nb.derived(g, "hwcACanMin", min(calA), f_pct(2), f"{dA} :: calibration > min frac_expected")
    nb.derived(g, "hwcACanMax", max(calA), f_pct(2), f"{dA} :: calibration > max frac_expected")
    kfgA = pub + "kfg_A.json"
    kvA = list(nb.node(kfgA)["kf"].raw().values())
    need(len(kvA) == 1 and kvA[0]["alarm"] is False, "w24 KF-G A")
    nb.derived(g, "hwcAKfgLogE", kvA[0]["log_E"], f_fixs(2), f"{kfgA} :: kf/* log_E")
    gate = nb.get(pub + "gate_A.json", ("gate_action",))
    need(gate == "RUN_B", "w24 gate RUN_B")
    nb.derived(g, "hwcGateA", gate, tex_escape, f"{pub}gate_A.json :: gate_action")
    need(nb.get(pub + "refetch_A.json", ("match",)) is True, "w24 refetch A")

    old_kf = [v for v in nb.items if v["name"] == "vffKfOldCbZeroMax"][0]["value"]
    need(cb_c_a < old_kf, "w24 KF cb[0] below even unamended v4.4.1 envelope")
    nb.derived(g, "hwcKfMarginOld", old_kf - cb_c_a, f_fix(4), "vffKfOldCbZeroMax - hwcAKfCbZero (margin below unamended v4.4.1 envelope)")

    dB = pub + "decode_B.json"
    tB = _hw_tables(nb, dB)
    tg = {t["cert_key"]: t for t in _hw_role(tB, "target")}
    need(sorted(tg) == list(range(1, 11)) and all(t["certified"] for t in tg.values()), "w24 targets certified")
    thr1 = -math.log(1e-7)
    ei, pw = [], []
    for k in range(1, 11):
        nb.derived(g, f"hwcTgtKey{_KEYNAMES[k - 1]}LogEI", tg[k]["log_EI"], f_fix(2),
                   f"{dB} :: tables/* role=target cert_key={k} log_EI")
        ei.append(tg[k]["log_EI"])
        pw.append(tg[k]["pair_margin"] + thr1)
    nb.derived(g, "hwcTgtLogEIMin", min(ei), f_fix(2), f"min over {dB} tables/* role=target log_EI")
    nb.derived(g, "hwcTgtLogEIMax", max(ei), f_fix(2), f"max over {dB} tables/* role=target log_EI")
    nb.derived(g, "hwcTgtLogEIMinKey", ei.index(min(ei)) + 1, f_int, "key attaining minimum target log_EI in w24")
    nb.derived(g, "hwcTgtLogEIMaxKey", ei.index(max(ei)) + 1, f_int, "key attaining maximum target log_EI in w24")
    nb.derived(g, "hwcTgtPairMin", min(pw), f_fix(2), f"min over targets of pair_margin + ln(1/alpha1) in {dB}")
    nb.derived(g, "hwcTgtPairMax", max(pw), f_fix(2), f"max over targets of pair_margin + ln(1/alpha1) in {dB}")
    nb.derived(g, "hwcTgtGuardFlags", sum(1 for t in tg.values() if t["any_guard_flag"]), f_int,
               f"count of targets with any guard flag in {dB}")
    kB = {t["cert_key"]: t for t in _hw_role(tB, "kat")}
    need(sorted(kB) == [2, 3] and all(t["certified"] for t in kB.values()), "w24 Job B KATs")
    nb.derived(g, "hwcBKatTwoLogEI", kB[2]["log_EI"], f_fix(2), f"{dB} :: tables/* role=kat cert_key=2 log_EI")
    nb.derived(g, "hwcBKatThreeLogEI", kB[3]["log_EI"], f_fix(2), f"{dB} :: tables/* role=kat cert_key=3 log_EI")
    kfB = _hw_role(tB, "kf")
    need(len(kfB) == 1 and not kfB[0]["certified"], "w24 Job B KF not certified")
    nb.derived(g, "hwcBKfLogEI", kfB[0]["log_EI"], f_fixs(2), f"{dB} :: tables/* role=kf log_EI")
    nb.derived(g, "hwcBKfCbZero", kfB[0]["marginal_collapse_guard"]["bit_rates"][4], f_fix(4),
               f"{dB} :: tables/* role=kf marginal_collapse_guard > bit_rates[4]")
    calB = [v["frac_expected"] for v in nb.node(dB)["calibration"].raw().values()]
    need(len(calB) == 4, "w24 4 B canaries")
    nb.derived(g, "hwcBCanMin", min(calB), f_pct(2), f"{dB} :: calibration > min frac_expected")
    nb.derived(g, "hwcBCanMax", max(calB), f_pct(2), f"{dB} :: calibration > max frac_expected")
    kfgB = pub + "kfg_B.json"
    kvB = list(nb.node(kfgB)["kf"].raw().values())
    need(len(kvB) == 1 and kvB[0]["alarm"] is False, "w24 KF-G B")
    nb.derived(g, "hwcBKfgLogE", kvB[0]["log_E"], f_fixs(2), f"{kfgB} :: kf/* log_E")
    need(nb.get(pub + "refetch_B.json", ("match",)) is True, "w24 refetch B")

    cum_all = [v for v in nb.items if v["name"] == "hwCumUsage"][0]["value"] + tot
    nb.derived(g, "hwAllCumUsage", cum_all, f_fix(1), "hwaUsageTot + hwbUsageTot + hwcUsageTot")
    nb.derived(g, "hwAllCumRemaining", 600.0 - cum_all, f_fix(1), "600 s Open Plan allowance - hwAllCumUsage")
    nb.derived(g, "hwTwoCampFwer", 2.0 * 9.0e-6, f_sci(1), "union bound over two completed certification campaigns (2 x 9e-6)")
    nb.derived(g, "hwTotalCertTargets", 20, f_int, "10/10 in w22 + 10/10 in w24 (both checked above)")


def build_paper(nb: Numbers):  # noqa: F811 -- chained wrapper (v1.1)
    _build_paper_before_v11(nb)
    build_confirmatory_v11(nb)


if __name__ == "__main__":
    main()
