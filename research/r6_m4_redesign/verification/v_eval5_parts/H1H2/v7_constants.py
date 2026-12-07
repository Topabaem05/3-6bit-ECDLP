"""v7_constants.py -- H2 (b): decision constants are READ FROM THE REGISTRATION (not hard-coded in chain R).

S  static: every numeric literal (tokenize; comments / strings excluded) in the chain R decision files (guide/ref/*.py,
   protocol42/*.py, the pinned rule_v42_extras.py, secrets/*.py) whose value equals a numeric value of the registration
   (trivial 0, 1, 2, -1 excluded) is listed with its enclosing assignment / function for classification:
   'fallback' (a default used only when the registration lacks the block), 'checked-equal' (compared with the
   registration), or 'decision literal' (a decision value not read from the registration) -> the latter fails.
D  dynamic (in-process, mirror copies of the pinned modules executed from verified bytes):
   D1 budget_v42.rules(registration) equals budget.* ; mutated registrations (limit, caps A consistently, tolerance,
      capB_min) change the parsed rules accordingly; inconsistent caps / PRE cap / NaN are refused.
   D2 hwlib.settings(v4.2 registration) IS operator_chain.settings; hwlib.window_days = budget.allowance_window_days;
      a mutated window value is followed; s3_probe.probe_constants follows a mutated threshold / pattern.
   D3 the registration's own repeated constants (constants block) equal the operative blocks.
"""
from __future__ import annotations

import copy
import importlib.util
import io
import json
import os
import sys
import tokenize

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vlib as V  # noqa: E402

CHAIN = os.path.join(V.R6, "w14_campaign_v4_2/integrate/chain")


def reg_numbers(c):
    out = set()
    for _p, v in V.walk_json(c):
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            out.add(float(v))
    return out


def enclosing(lines, i):
    """name of the enclosing def / top-level assignment of line i (0-based)"""
    for k in range(i, -1, -1):
        s = lines[k]
        if s.startswith("def ") or s.startswith("class "):
            return s.split("(")[0]
        if s and not s[0].isspace() and "=" in s and not s.startswith(("#", "@")):
            return s.split("=")[0].strip()
    return "?"


def static_scan(c):
    nums = reg_numbers(c) - {0.0, 1.0, 2.0, -1.0}
    files = []
    for sub in ("guide/ref", "protocol42", "secrets"):
        d = os.path.join(CHAIN, sub)
        files += [os.path.join(d, f) for f in sorted(os.listdir(d)) if f.endswith(".py")]
    files.append(os.path.join(V.R6, str(c["duplicate_key_block"]["code"]).split(":")[0].strip()))
    hits = []
    for p in files:
        src = V.read_bytes(p).decode()
        lines = src.splitlines()
        for tok in tokenize.generate_tokens(io.StringIO(src).readline):
            if tok.type != tokenize.NUMBER:
                continue
            try:
                v = float(eval(tok.string))                  # numeric literal only
            except Exception:
                continue
            if v in nums:
                ln = tok.start[0] - 1
                hits.append(dict(file=os.path.relpath(p, V.R6), line=tok.start[0], literal=tok.string,
                                 where=enclosing(lines, ln), text=lines[ln].strip()[:140]))
    return hits


def classify(h):
    w, t = h["where"], h["text"]
    if w in ("DEFAULT_SETTINGS", "PROBE_DEFAULTS", "WINDOW_DAYS") or "DEFAULT" in w:
        return "fallback (used only without the registration block)"
    if h["file"].endswith("stub_runtime_src.py") or h["file"].endswith("rehearsal_v42.py") or \
            h["file"].endswith("api_smoke.py"):
        return "rehearsal / stub only (not on the hardware decision path)"
    if h["file"].endswith("make_probe_qasm.py"):
        return "probe circuit generator (outputs pinned)"
    return "REVIEW"


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


def dynamic(c):
    out = {}
    bp = os.path.join(V.R6, c["operator_chain"]["modules"]["budget_v42"]["file"])
    assert V.sha_f(bp) == c["operator_chain"]["modules"]["budget_v42"]["sha256"]
    BV = load(bp, "v7_budget_v42")
    R = BV.rules(c)
    b = c["budget"]
    out["D1_base_equal"] = (R["limit"] == b["limit_s"] and R["allowance"] == b["allowance_s"] and R["tol"] == b["tolerance_s"]
                            and R["p2tol"] == b["p2_tolerance_s"] and R["capB_min"] == b["capB_min_s"] and
                            {k: v["cap_s"] for k, v in R["jobs"].items()} == b["caps"] and
                            R["order"] == [str(x).split()[0] for x in b["order"]])

    def mut(f):
        m = copy.deepcopy(c)
        f(m)
        try:
            return BV.rules(m), None
        except Exception as exc:
            return None, f"{type(exc).__name__}: {exc}"[:120]
    r, e = mut(lambda m: m["budget"].__setitem__("limit_s", 470.0))
    out["D1_limit_followed"] = bool(r and r["limit"] == 470.0)

    def capA(m):
        m["budget"]["caps"]["A"] = 100
        m["budget"]["jobs"]["A"]["max_execution_time_s"] = 100
        for j in m["jobs"]:
            if j["name"] == "A":
                j["max_execution_time_s"] = 100
    r, e = mut(capA)
    out["D1_capA_followed"] = bool(r and r["jobs"]["A"]["cap_s"] == 100)
    r, e = mut(lambda m: m["budget"].__setitem__("tolerance_s", 4.0))
    out["D1_tolerance_followed"] = bool(r and r["tol"] == 4.0)
    r, e = mut(lambda m: m["budget"].__setitem__("capB_min_s", 200))
    out["D1_capBmin_followed"] = bool(r and r["capB_min"] == 200)
    r, e = mut(lambda m: m["budget"]["caps"].__setitem__("A", 100))
    out["D1_inconsistent_capA_refused"] = r is None
    r, e = mut(lambda m: m["calibration_prejob"]["budget"].__setitem__("cap_s", 30))
    out["D1_prejob_cap_mismatch_refused"] = r is None
    r, e = mut(lambda m: m["budget"].__setitem__("limit_s", float("nan")))
    out["D1_nan_limit_refused"] = r is None
    # D2 hwlib / s3_probe (repository files executed read-only; -B: no bytecode written)
    hp = os.path.join(CHAIN, "guide/ref/hwlib.py")
    sys.path.insert(0, os.path.dirname(hp))
    H = load(hp, "hwlib")
    out["D2_settings_is_registration_block"] = H.settings(c) is c["operator_chain"]["settings"]
    out["D2_default_settings_equal_registration_except"] = sorted(
        k for k in set(H.DEFAULT_SETTINGS) | set(c["operator_chain"]["settings"])
        if H.DEFAULT_SETTINGS.get(k) != c["operator_chain"]["settings"].get(k))
    out["D2_window_days"] = [H.window_days(c), b.get("allowance_window_days")]
    m = copy.deepcopy(c)
    m["budget"]["allowance_window_days"] = 14
    out["D2_window_days_followed"] = H.window_days(m) == 14
    S3 = load(os.path.join(CHAIN, "guide/ref/s3_probe.py"), "v7_s3_probe")
    pc = S3.probe_constants(c)
    out["D2_probe_constants_source"] = pc["source"]
    th = c["operator_chain"]["probe_rules"]["thresholds"]
    out["D2_probe_constants_equal_registration"] = all(pc[k] == th[k] for k in th) and \
        pc["expected_patterns"] == c["operator_chain"]["probe_rules"]["expected_patterns"]
    m = copy.deepcopy(c)
    m["operator_chain"]["probe_rules"]["thresholds"]["F13_min_pi1"] = 0.07
    m["operator_chain"]["probe_rules"]["expected_patterns"]["PRB_PAT"] = "11110000"
    pc2 = S3.probe_constants(m)
    out["D2_probe_constants_followed"] = pc2["F13_min_pi1"] == 0.07 and pc2["expected_patterns"]["PRB_PAT"] == "11110000"
    m["operator_chain"]["probe_rules"]["thresholds"]["F13_min_pi1"] = float("nan")
    try:
        S3.probe_constants(m)
        out["D2_probe_nan_refused"] = False
    except SystemExit:
        out["D2_probe_nan_refused"] = True
    # D3 the registration's repeated constants
    k = c["constants"]
    shots = {p["role"]: p["shots"] for j in c["jobs"] if j["name"] == "B" for p in j["pubs"]}
    out["D3_constants_consistent"] = dict(
        N_T=k["N_T"] == c["N_T"] == shots["target"], N_KAT=k["N_KAT"] == shots["kat"], N_KF=k["N_KF"] == shots["kf"],
        order_guard=(k["order_guard_z"], k["order_guard_frac"]) == (c["order_guard"]["z"], c["order_guard"]["frac"]),
        kat_keys=k["kat_keys"] == c["kat_key_set"], limit=k["budget_limit_s"] == b["limit_s"] == k["v4_2"]["budget_limit_s"],
        caps=k["v4_2"]["caps_s"] == b["caps"], capB_min=k["v4_2"]["capB_min_s"] == b["capB_min_s"],
        tol=k["v4_2"]["tolerance_s"] == b["tolerance_s"], p2tol=k["v4_2"]["p2_tolerance_s"] == b["p2_tolerance_s"],
        prejob_cap=k["v4_2"]["prejob_cap_s"] == k["v4_1"]["prejob_cap_s"] == c["calibration_prejob"]["budget"]["cap_s"]
        == b["caps"]["PRE"],
        kf_g=(k["v4_1"]["alpha_KF"], k["v4_1"]["kf_g_split"], k["v4_1"]["kf_g_lambdas"], k["v4_1"]["kf_g_threshold_log_E"])
        == (c["kf_g"]["alpha_KF"], c["kf_g"]["split"], c["kf_g"]["lambdas"], c["kf_g"]["threshold_log_E"]),
        job_caps=all(j["max_execution_time_s"] == b["caps"][j["name"]] for j in c["jobs"]))
    return out


def main():
    reg0 = V.sha_f(V.REG)
    c = V.load_json(V.REG)
    hits = static_scan(c)
    for h in hits:
        h["class"] = classify(h)
    rev = [h for h in hits if h["class"] == "REVIEW"]
    res = dict(registration_sha256_start=reg0, n_literal_hits=len(hits),
               by_class={k: sum(1 for h in hits if h["class"] == k) for k in {h["class"] for h in hits}},
               review=rev, dynamic=dynamic(c), registration_sha256_end=V.sha_f(V.REG), hits=hits)
    p, s = V.dump(res, "v7_constants.json")
    print(json.dumps({k: v for k, v in res.items() if k != "hits"}, indent=1)[:12000])
    print("->", p, s)


if __name__ == "__main__":
    main()
