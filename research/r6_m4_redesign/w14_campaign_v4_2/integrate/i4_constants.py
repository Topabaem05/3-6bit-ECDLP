"""i4_constants.py -- w14 PART integrate, step 4: "constants are read from the registration only".

  $PY -I -B i4_constants.py        # -> out/i4_constants.json

(1) Static scan: every numeric literal of the decision-path chain files (integrate/chain/guide/ref/*.py except the
    rehearsal tools, protocol42/*.py) is classified by an explicit rule table; a literal that no rule explains is a
    finding.  Registration-valued fallbacks (used only for a registration WITHOUT the v4.2 block) are listed as such.
(2) Perturbation: decision-relevant fields of the DRAFT are changed in memory one at a time; the chain's own parsing /
    rule functions must follow the changed registration value (and inconsistent changes must be refused).
No IBM, no ID, no key.
"""
import copy
import importlib.util
import io
import json
import os
import re
import sys
import tokenize

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
CHAIN = os.path.join(HERE, "chain")
REF = os.path.join(CHAIN, "guide", "ref")
sys.path.insert(0, REF)
import hwlib as H  # noqa: E402

DRAFT = os.path.join(HERE, "campaign_v4_2_DRAFT.json")
TRIVIAL = {"0", "1", "2", "3", "4", "0.0", "1.0", "8", "15", "16", "256", "6", "12", "0o077", "0o700", "64", "24"}
# (file regex, line regex, category)
RULES = [
    (r".*", r"\[:\d+\]|\[-\d+:\]", "string truncation of a message (no decision)"),
    (r"hwlib\.py", r"DEFAULT_SETTINGS|\"local_qubits\"|\"local_edges\"|\"transpile\"|\"layout\"|\"sim_region\"|"
                   r"\"t2_min_us\"|\"windows_h\"|\"usage\": \{|\"probe_jobs\"|\"P1b\": \[\[|\"probe_caps_v41\"",
     "fallback = DRAFT value, used ONLY for a registration without operator_chain.settings (v4.1 shape)"),
    (r"hwlib\.py", r"WINDOW_DAYS = ", "fallback = DRAFT value, used only without budget.allowance_window_days"),
    (r"hwlib\.py", r"/ 3600\.0|\* 1e6", "unit conversion"),
    (r"hwlib\.py", r"len\(\{a, h, b, c, d\}\) == 5", "T5 template has 5 qubits (graph search)"),
    (r"hwlib\.py", r"8\.0 \* ro|42\.7e-6", "placement RANKING heuristic (not a decision; filters and region are registered)"),
    (r"hwlib\.py", r"seed_simulator=20261207", "offline rehearsal sampler seed (no QPU path)"),
    (r"hwlib\.py", r"limit=50", "page size of the reconcile job listing"),
    (r"hwlib\.py", r"distance=5, seed=5", "offline fake backend (no QPU path)"),
    (r"hwlib\.py", r"1\.959963984540054", "normal quantile of a Wilson interval (report only)"),
    (r"api_smoke\.py", r"12\.5", "smoke-test fixture for the usage parser"),
    (r"s2_backend\.py", r">= 5", "T5 template has 5 qubits"),
    (r"s3_probe\.py", r"PROBE_DEFAULTS", "fallback = DRAFT value, used only without operator_chain.probe_rules.thresholds"),
    (r"s3_probe\.py", r"20e-6|30e-6", "fallback probe durations, used only when budget.jobs.<probe>.r5_cost_s is absent "
                                     "(the DRAFT registers r5_cost_s)"),
    (r"s3_probe\.py", r"else 38\)", "offline mode default qubit (no QPU path)"),
    (r"s3c_calib\.py", r"\(8, 12, 14, 15\)|range\(1, 7\)", "statistic DEFINITION of the cross-check evaluator (= the "
                                                          "registered definition text; the verdict is the pinned "
                                                          "prejob_v41's, disagreement -> DO_NOT_START)"),
    (r"s3c_calib\.py|s4d_submit\.py", r"600\.0", "offline / plan dry run only (simulated allowance; never submits)"),
    (r"s4c_audit\.py", r"default=1e-9", "numerical tolerance of the CAL point-mass check (pinned script)"),
    (r"s4e_fetch\.py", r"10 \*\* 6", "offline record marker (no QPU path)"),
    (r"budget_v42\.py", r"1e-9", "floating-point comparison tolerance"),
    (r"budget_v42\.py", r"\"margin_s\", 5\.0|\"limit_s\", 600\.0", "v4.1-shape fallback (the v4.2 shape reads every value)"),
    (r"budget_v42\.py", r"1e-6", "unit conversion (us -> s)"),
]


def scan():
    files = sorted([os.path.join("guide/ref", f) for f in os.listdir(REF) if f.endswith(".py")
                    and f not in ("rehearsal_v42.py", "stub_runtime_src.py")] + ["protocol42/budget_v42.py",
                                                                                 "protocol42/referee_v42.py"])
    rows, unexplained = [], []
    for f in files:
        lines = open(os.path.join(CHAIN, f)).read().splitlines()
        for tok in tokenize.generate_tokens(io.StringIO("\n".join(lines)).readline):
            if tok.type != tokenize.NUMBER or tok.string in TRIVIAL:
                continue
            ln = tok.start[0]
            text = lines[ln - 1]
            cat = None
            for fr, lr, c in RULES:
                if re.search(fr, f) and re.search(lr, text):
                    cat = c
                    break
            if cat is None:
                for back in range(1, 6):                     # multi-line literal blocks (DEFAULT_SETTINGS)
                    if ln - back >= 1 and re.search(r"DEFAULT_SETTINGS = \{|PROBE_DEFAULTS = \{", lines[ln - back - 1]):
                        cat = "fallback = DRAFT value, used ONLY for a registration without the v4.2 block"
                        break
            row = dict(file=f, line=ln, literal=tok.string, category=cat or "UNEXPLAINED")
            rows.append(row)
            if cat is None:
                unexplained.append(row)
    return files, rows, unexplained


def load_mod(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


def perturb():
    base = json.load(open(DRAFT))
    BV = load_mod(os.path.join(CHAIN, "protocol42", "budget_v42.py"), "i4_bv42")
    SP = load_mod(os.path.join(REF, "s3_probe.py"), "i4_s3_probe")
    R0 = BV.rules(base)
    plan0 = BV.plan(R0, ["P1b", "P2"])
    res = {}

    def case(name, mutate, check):
        c = copy.deepcopy(base)
        mutate(c)
        try:
            ok, detail = check(c)
        except Exception as exc:
            ok, detail = False, f"{type(exc).__name__}: {exc}"[:300]
        res[name] = dict(ok=bool(ok), detail=detail)

    def set_cap(c, job, v):
        c["budget"]["caps"][job] = v
        c["budget"]["jobs"][job]["max_execution_time_s"] = v
        c["budget"]["jobs"][job]["continue_bound_s"] = v + 5.0
        for j in c["jobs"]:
            if j["name"] == job:
                j["max_execution_time_s"] = v

    # budget: capB_min
    def ck_capbmin(c):
        R = BV.rules(c)
        # every earlier job at its continue bound (cap + 5 s; P2 cap + 1 s) and 3 s of an earlier attempt in the
        # window: S_L = 204 s -> rolled cap_B' = floor(480 - 204 - 5) = 271 s
        ex = [("P1", 21, 26.0), ("P1b", 10, 15.0), ("P2", 3, 4.0), ("PRE", 35, 40.0), ("A", 111, 116.0)]
        d1 = BV.before(R, BV.plan(R, ["P1b", "P2"]), "B", ex, 3.0, 600.0, 600.0)
        d0 = BV.before(R0, plan0, "B", ex, 3.0, 600.0, 600.0)
        return R["capB_min"] == 270 and d1["submit"] and not d0["submit"], dict(capB_min=R["capB_min"],
                                                                                 draft=d0["reason"], perturbed=d1["reason"],
                                                                                 cap=d1.get("cap_s"))
    case("budget.capB_min_s 274 -> 270 (B with rolled cap 271: refused by the DRAFT, submitted when perturbed)",
         lambda c: c["budget"].__setitem__("capB_min_s", 270), ck_capbmin)
    # budget: tolerance
    case("budget.tolerance_s 5 -> 4 (rule W table)",
         lambda c: c["budget"].__setitem__("tolerance_s", 4.0),
         lambda c: (lambda R: (R["tol"] == 4.0 and BV.min_remaining_table(R, BV.plan(R, ["P1b", "P2"]))["P1"] !=
                               BV.min_remaining_table(R0, plan0)["P1"],
                               dict(P1_need=BV.min_remaining_table(R, BV.plan(R, ["P1b", "P2"]))["P1"],
                                    draft=BV.min_remaining_table(R0, plan0)["P1"])))(BV.rules(c)))
    # caps B consistent change
    case("caps B 278 -> 276 everywhere (F9 ratio, rep_delay limit follow)",
         lambda c: set_cap(c, "B", 276),
         lambda c: (lambda R: (R["jobs"]["B"]["cap_s"] == 276 and BV.rep_delay_max_s(c, R)["max_s"] !=
                               BV.rep_delay_max_s(base, R0)["max_s"],
                               dict(rep_delay_max_ms=BV.rep_delay_max_s(c, R)["max_s"] * 1e3,
                                    draft_ms=BV.rep_delay_max_s(base, R0)["max_s"] * 1e3)))(BV.rules(c)))
    # inconsistent caps -> refused
    case("jobs[A].max_execution_time_s changed alone -> budget block refused",
         lambda c: [j.__setitem__("max_execution_time_s", 120) for j in c["jobs"] if j["name"] == "A"],
         lambda c: _refused(BV, c))
    case("calibration_prejob.budget.cap_s changed alone -> budget block refused",
         lambda c: c["calibration_prejob"]["budget"].__setitem__("cap_s", 34), lambda c: _refused(BV, c))
    # settings
    case("operator_chain.settings.windows_h.prejob_verdict_max_age 2.0 -> 1.5",
         lambda c: c["operator_chain"]["settings"]["windows_h"].__setitem__("prejob_verdict_max_age", 1.5),
         lambda c: (H.settings(c)["windows_h"]["prejob_verdict_max_age"] == 1.5, H.settings(c)["windows_h"]))
    case("operator_chain.settings.usage.max_reads 30 -> 7",
         lambda c: c["operator_chain"]["settings"]["usage"].__setitem__("max_reads", 7),
         lambda c: (H.settings(c)["usage"]["max_reads"] == 7, H.settings(c)["usage"]))
    case("operator_chain.probe_rules.thresholds.F5_min_frac_u_equals_v 0.5 -> 0.6",
         lambda c: c["operator_chain"]["probe_rules"]["thresholds"].__setitem__("F5_min_frac_u_equals_v", 0.6),
         lambda c: (SP.probe_constants(c)["F5_min_frac_u_equals_v"] == 0.6 and
                    SP.probe_constants(c)["source"].startswith("registration"), SP.probe_constants(c)))
    case("operator_chain.probe_rules.expected_patterns malformed -> refused",
         lambda c: c["operator_chain"]["probe_rules"]["expected_patterns"].__setitem__("PRB_PAT", "1000011"),
         lambda c: _refused_fn(lambda: SP.probe_constants(c)))
    if hasattr(H, "window_days"):
        case("budget.allowance_window_days 28 -> 21",
             lambda c: c["budget"].__setitem__("allowance_window_days", 21),
             lambda c: (H.window_days(c) == 21 and H.window_days(base) == 28, dict(perturbed=H.window_days(c),
                                                                                   draft=H.window_days(base))))

    def ck_region(c):
        st = H.settings(c)
        snap = dict(qubits={str(q): dict(t1_us=170.0, t2_us=150.0, measure_error=0.01, sx_error=2e-4)
                            for q in range(5)},
                    edges={"0-1": dict(error=2e-3), "1-2": dict(error=2e-3), "1-3": dict(error=2e-3),
                           "3-4": dict(error=2e-3)})
        emb = (0, 1, 2, 3, 4)
        r1 = H.score_layout(snap, emb, {}, st)
        r0 = H.score_layout(snap, emb, {}, H.settings(base))
        return r1["inside_simulated_region"] and not r0["inside_simulated_region"], dict(
            perturbed=r1["inside_simulated_region"], draft=r0["inside_simulated_region"])
    case("operator_chain.settings.layout.sim_region.t1_min_us 176.7 -> 160 (T1 = 170 us placement)",
         lambda c: c["operator_chain"]["settings"]["layout"]["sim_region"].__setitem__("t1_min_us", 160.0), ck_region)
    return res


def _refused(BV, c):
    try:
        BV.rules(c)
        return False, "accepted"
    except BV.BudgetError as exc:
        return True, f"refused: {exc}"[:200]


def _refused_fn(fn):
    try:
        fn()
        return False, "accepted"
    except SystemExit as exc:
        return True, f"refused: {exc}"[:200]


def main():
    files, rows, unexplained = scan()
    pert = perturb()
    by_cat = {}
    for r in rows:
        by_cat[r["category"]] = by_cat.get(r["category"], 0) + 1
    out = dict(format="w14-integrate-constants/1", draft_sha256=H.sha256_file(DRAFT), files=files,
               n_literals=len(rows), by_category=by_cat, unexplained=unexplained, literals=rows,
               perturbation=pert, perturbation_ok=all(v["ok"] for v in pert.values()),
               ok=not unexplained and all(v["ok"] for v in pert.values()))
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "i4_constants.json"), "w") as fh:
        json.dump(out, fh, indent=1, default=str)
    print(json.dumps(dict(n_literals=len(rows), by_category=by_cat, unexplained=unexplained,
                          perturbation={k: v["ok"] for k, v in pert.items()}, ok=out["ok"]), indent=1))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
