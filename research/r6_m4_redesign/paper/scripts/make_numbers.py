"""make_numbers.py -- write paper/numbers.tex with \\newcommand macros for every
headline number used in the paper.  Each macro is read from an evidence file by
an explicit key path (recorded in a comment next to the macro), or derived from
such values by a stated formula.  Nothing is typed by hand.

Also writes paper/numbers_manifest.json (macro -> value, source, keys, sha256).

M4H placeholders: macros for the running milestone M4H default to
\\textbf{[pending M4H]}.  With --m4h auto (default) they are filled only if
research/r6_m4_redesign/verification/v_eval3/results.json exists AND contains a
final verdict (see m4h_final_verdict()); partial outputs are never used.
--m4h off keeps all placeholders; --m4h require fails if no final verdict.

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
# M4H
# ---------------------------------------------------------------------------

M4H_FINAL = re.compile(r"(NOT[ _]REACHED|REACHED|미도달|도달)", re.I)
M4H_NONFINAL_STATUS = {"running", "partial", "in_progress", "in progress", "draft", "pending"}

# Placeholder macros and candidate key paths inside v_eval3/results.json.  The
# schema of that file is not known yet; extend the candidates once it exists.
M4H_MACROS = [
    ("MfourHVerdict", "final M4H verdict", [("verdict", "overall"), ("verdict", "milestone"),
                                            ("overall_verdict",), ("verdict",)], "str"),
    ("MfourHPallKmedian", "P(all 10 certified), K-median, v4 end-to-end",
     [("verdict", "H3", "p_all10", "K-median"), ("H3", "p_all10", "K-median")], f_fix(4)),
    ("MfourHPallKlayered", "P(all 10 certified), K-layered, v4 end-to-end",
     [("verdict", "H3", "p_all10", "K-layered"), ("H3", "p_all10", "K-layered")], f_fix(4)),
    ("MfourHPallKmedianXOnePtFive", "P(all 10 certified), K-median x1.5, v4 end-to-end",
     [("verdict", "H3", "p_all10", "K-median-x1.5"), ("H3", "p_all10", "K-median-x1.5")], f_fix(4)),
    ("MfourHFalseCert", "false certifications in all v4 simulations",
     [("verdict", "H3", "false_cert_total"), ("H3", "false_cert_total")], f_int),
    ("MfourHCapSumMax", "max over allowed paths of the summed max_execution_time caps (s)",
     [("verdict", "H4", "cap_sum_max_s"), ("H4", "cap_sum_max_s")], f_fix(1)),
    ("MfourHNullTrials", "null trials (four nulls) in the v4 check",
     [("verdict", "H5", "null_trials_total"), ("H5", "null_trials_total")], f_int),
    ("MfourHAerDeltaEta", "max |Delta eta| Aer vs dmsim (H-direct v4 and KF)",
     [("verdict", "H7", "max_abs_d_eta"), ("H7", "max_abs_d_eta")], f_fix(4)),
    ("MfourHAerDeltaP", "max |Delta P_cert| Aer vs dmsim (H-direct v4 and KF)",
     [("verdict", "H7", "max_abs_dP"), ("H7", "max_abs_dP")], f_fix(3)),
    ("MfourHKFStatus", "key-free control circuit result",
     [("verdict", "H5", "kf_status"), ("KF", "status")], "str"),
]


def m4h_final_verdict(data: dict):
    """Return the verdict string if `data` carries a FINAL M4H verdict, else None."""
    status = str(data.get("status", "final")).strip().lower()
    if status in M4H_NONFINAL_STATUS:
        return None
    for path in M4H_MACROS[0][2]:
        cur = data
        try:
            for k in path:
                cur = cur[k]
        except (KeyError, TypeError):
            continue
        if isinstance(cur, str) and M4H_FINAL.search(cur):
            return cur
        if isinstance(cur, dict):
            for k in ("overall", "milestone", "M4H", "final"):
                if isinstance(cur.get(k), str) and M4H_FINAL.search(cur[k]):
                    return cur[k]
    return None


def add_m4h(nb: Numbers, mode: str) -> dict:
    info = {"mode": mode, "file": V_EVAL3, "used": False, "unresolved": []}
    data = None
    if mode != "off" and nb.rec.exists(V_EVAL3):
        raw = json.loads((ev.RESEARCH / V_EVAL3).read_text(encoding="utf-8"))
        if m4h_final_verdict(raw) is not None:
            data = raw
    if mode == "require" and data is None:
        raise SystemExit(f"--m4h require: no final verdict in {V_EVAL3}")
    if data is not None:
        node = nb.node(V_EVAL3)  # records sha256 + keys through the proxy
        info["used"] = True
    for name, desc, cands, fmt in M4H_MACROS:
        filled = False
        if data is not None:
            for path in cands:
                try:
                    cur = node
                    for k in path:
                        cur = cur[k]
                except (KeyError, TypeError, IndexError):
                    continue
                if isinstance(cur, ev.Node):
                    if path == ("verdict",):
                        continue
                    cur = None
                if cur is None:
                    continue
                if fmt == "str":
                    nb.add("M4H", name, cur, lambda v: tex_escape(str(v)),
                           f"{V_EVAL3} :: {' > '.join(path)}", desc)
                else:
                    nb.add("M4H", name, cur, fmt, f"{V_EVAL3} :: {' > '.join(path)}", desc)
                filled = True
                break
        if not filled:
            nb.add("M4H", name, None, r"\MfourHPending", "placeholder (M4H running)", desc)
            if data is not None:
                info["unresolved"].append(name)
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
                   ("curves", s, "crossings_worst_key", f"N90_worst={tgt}", "cz"), f_fix(0),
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
    nb.num(g, "vevalMinPSixK", E6, ("fixed", "6144", "min_p"), f_fix(4))
    nb.num(g, "vevalMinPFiveK", E6, ("fixed", "5120", "min_p"), f_fix(4))
    nb.num(g, "vevalTrialsPerKey", E6, ("fixed", "6144", "trials_per_key"), f_int)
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


def write(nb: Numbers, m4h: dict):
    lines = [
        "% numbers.tex -- GENERATED by paper/scripts/make_numbers.py; do not edit by hand.",
        "% Every macro is read from an evidence file (path relative to research/ :: key path) or",
        "% derived from such values by the stated formula.  Simulation-only results under an assumed",
        "% noise model; nothing was run on quantum hardware.",
        "% No file-ID -> key mapping and no per-key data in file-ID order appear here.",
        f"% M4H placeholders: mode={m4h['mode']}, final verdict used={m4h['used']}"
        + (f", unresolved={','.join(m4h['unresolved'])}" if m4h["unresolved"] else ""),
        "%",
        r"\newcommand{\MfourHPending}{\textbf{[pending M4H]}}",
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
    m4h = add_m4h(nb, args.m4h)
    write(nb, m4h)
    print(f"wrote {OUT_TEX} ({len(nb.items)} macros; M4H used={m4h['used']})")
    if m4h["unresolved"]:
        print("WARNING: M4H macros not found in v_eval3 results:", ", ".join(m4h["unresolved"]))


if __name__ == "__main__":
    main()
