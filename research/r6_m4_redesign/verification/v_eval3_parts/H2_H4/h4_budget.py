"""h4_budget.py -- H4 (hard budget): own R5 implementation over the registered job list of campaign_v4.json.

For every allowed path (own derivation from the "after" links of the job graph, every prefix = stop after any job):
  * sum of the registered max_execution_time caps <= 480 s (the hard criterion; caps, not predictions);
  * expected cost of every job under the R5 model, base and pessimistic, one sub-job per job and one per PUB,
    must be <= the job's cap (so the caps do not cut normal runs) and every path's expected cost <= 480 s;
  * per-shot break-even costs (job reaches its cap / path reaches 480 s);
  * rolling-cap rule (before B) checked on a grid of measured Job-A usages;
  * own CAL duration estimate from the CAL circuits (SPEC section 6 timings) and the H-direct / KF durations of
    the producing tracks (W7 s5_hdirect, X1 w8 results) as a cross-check of the registered durations;
  * side-by-side comparison with the producer tool w10_tools/budget/budget.py (pinned; imported for comparison only).
R5 (SPEC section 6, ASSUMPTION): usage = n_subjobs x overhead + sum_pubs shots x (rep_delay + duration).
Run: /Users/topamini/code/양자연구/.venv/bin/python -I h4_budget.py
"""
import importlib.util
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import h24lib as L  # noqa: E402

R6 = L.R6
W11 = os.path.join(R6, "w11_campaign_v4")
LIMIT = 480.0
# own model constants (SPEC section 6 / SPEC_v4 section 4 text; not read from the campaign file)
MODEL = {"base": dict(overhead=2.0, rep=250e-6), "pess": dict(overhead=5.0, rep=500e-6)}
SPEC_DUR_US = {"hdirect": {"base": 42.7, "pess": 86.2}, "cal": {"base": 10.0, "pess": 29.0}}
TIMING = {"base": dict(t1q=0.032, tmeas=0.6, tff=0.6), "pess": dict(t1q=0.032, tmeas=1.6, tff=2.0)}   # K-median / K-slow


def own_cal_duration(path, var):
    """Serial duration on the single control qubit of a CAL circuit: x gates + measure + feed-forward per cycle."""
    ops = L.parse_qasm(path)
    t = TIMING[var]
    dur = 0.0
    for o in ops:
        if o[0] == "x" or o[0] == "sx":
            dur += t["t1q"]
        elif o[0] == "measure":
            dur += t["tmeas"]
        elif o[0] == "if":
            dur += t["tff"] + sum(t["t1q"] for b in o[2] if b[0] in ("x", "sx"))
    return dur


def allowed_paths(C):
    names = [j["name"] for j in C["jobs"]]
    after = {j["name"]: j.get("after") for j in C["jobs"]}
    roots = [n for n in names if not after[n]]
    kids = {n: [m for m in names if after[m] and after[m]["job"] == n] for n in names}
    full = []

    def walk(n, acc):
        acc = acc + [n]
        full.append(acc)                       # every prefix is allowed (STOP after any job)
        for m in kids[n]:
            walk(m, acc)
    for r in roots:
        walk(r, [])
    return roots, full, kids


def dur_us(C, role, var, own):
    if own:
        if role == "cal":
            return max(own["cal"][var], SPEC_DUR_US["cal"][var])
        return max(own["hdirect"][var], SPEC_DUR_US["hdirect"][var])
    return float(C["budget"]["durations_us"][role][var])


def job_cost(C, job, var, mode, own=None):
    m = MODEL[var]
    nsub = 1 if mode == "per_job" else len(job["pubs"])
    return nsub * m["overhead"] + sum(int(p["shots"]) * (m["rep"] + 1e-6 * dur_us(C, p["role"], var, own))
                                      for p in job["pubs"])


def analyse(cpath, own):
    with open(cpath) as fh:
        C = json.load(fh)
    J = {j["name"]: j for j in C["jobs"]}
    roots, paths, kids = allowed_paths(C)
    reg_paths = [list(p) for p in C.get("paths", [])]
    # model constants in the campaign vs SPEC
    mc = C["budget"]["models"]
    model_match = all(abs(mc[v]["overhead_s"] - MODEL[v]["overhead"]) < 1e-12 and abs(mc[v]["rep_delay_s"] - MODEL[v]["rep"]) < 1e-15
                      for v in MODEL)
    jobs = {}
    for n, j in J.items():
        cap = j["max_execution_time_s"]
        shots = sum(int(p["shots"]) for p in j["pubs"])
        row = dict(cap_s=cap, cap_is_positive_int=isinstance(cap, int) and cap > 0, n_pubs=len(j["pubs"]), shots=shots,
                   roles={r: sum(int(p["shots"]) for p in j["pubs"] if p["role"] == r)
                          for r in sorted({p["role"] for p in j["pubs"]})})
        for src, ow in (("registered_durations", None), ("own_conservative_durations", own)):
            c = {f"{v}_{m}": job_cost(C, j, v, m, ow) for v in MODEL for m in ("per_job", "per_pub")}
            row[src] = dict(cost_s=c, max_cost_s=max(c.values()), all_below_cap=all(x <= cap for x in c.values()),
                            min_margin_s=cap - max(c.values()))
        be = {}
        for v in MODEL:
            for m in ("per_job", "per_pub"):
                nsub = 1 if m == "per_job" else len(j["pubs"])
                be[f"{v}_overhead_{m}"] = 1e3 * (cap - nsub * MODEL[v]["overhead"]) / shots
        row["break_even_ms_per_shot_job_reaches_cap"] = be
        jobs[n] = row
    prow = []
    for p in paths:
        caps = [J[n]["max_execution_time_s"] for n in p]
        shots = sum(jobs[n]["shots"] for n in p)
        exp = {src: {k: sum(jobs[n][src]["cost_s"][k] for n in p) for k in jobs[p[0]][src]["cost_s"]}
               for src in ("registered_durations", "own_conservative_durations")}
        be = {}
        for v in MODEL:
            for m in ("per_job", "per_pub"):
                nsub = sum(1 if m == "per_job" else jobs[n]["n_pubs"] for n in p)
                be[f"{v}_overhead_{m}"] = 1e3 * (LIMIT - nsub * MODEL[v]["overhead"]) / shots
        prow.append(dict(path=p, sum_caps_s=sum(caps), caps=caps, sum_caps_le_480=sum(caps) <= LIMIT, shots=shots,
                         expected_cost_s=exp, max_expected_cost_s=max(max(e.values()) for e in exp.values()),
                         expected_le_480=all(x <= LIMIT for e in exp.values() for x in e.values()),
                         break_even_ms_per_shot_path_reaches_480=be))
    # rolling cap before B (registered rule): cap_B' = min(cap_B, floor(limit - U_A - margin)); skip B if U_A > cap_A + margin
    roll = None
    if "B" in J and "A" in J:
        margin = float(C["budget"]["rolling_cap"]["margin_s"])
        capA, capB = J["A"]["max_execution_time_s"], J["B"]["max_execution_time_s"]
        worst_total, n_grid = 0.0, 0
        for i in range(0, 2001):
            UA = i * 0.1                                      # 0 .. 200 s measured usage of A
            if UA > capA + margin:
                total = UA                                     # B not submitted
            else:
                capBp = min(capB, math.floor(LIMIT - UA - margin))
                total = UA + max(capBp, 0)
            worst_total = max(worst_total, total)
            n_grid += 1
        roll = dict(margin_s=margin, grid_points=n_grid, UA_range_s=[0, 200], worst_total_s=worst_total,
                    worst_total_if_platform_honours_caps_s=capA + min(capB, math.floor(LIMIT - capA - margin)),
                    note="total = U_A + cap_B'; U_A up to cap_A + margin is tolerated, beyond that B is not submitted. "
                         "If U_A itself overshoots far beyond cap_A (platform ignores the cap) the budget is exceeded by "
                         "job A alone; that case is outside any registration")
    out = dict(campaign_file=L.rel(cpath), campaign_sha256=L.sha256_file(cpath), roots=roots,
               derived_paths=paths, registered_paths=reg_paths,
               registered_paths_equal_derived=sorted(map(tuple, reg_paths)) == sorted(map(tuple, paths)),
               second_attempt_registered=C.get("second_attempt", {}).get("registered"),
               probes_registered=C.get("probes", {}).get("registered"),
               jobs_with_after_decisions={n: J[n].get("after") for n in J},
               model_constants_match_spec=model_match, registered_durations_us=C["budget"]["durations_us"],
               jobs=jobs, paths=prow,
               worst_sum_caps_s=max(r["sum_caps_s"] for r in prow), all_paths_caps_le_480=all(r["sum_caps_le_480"] for r in prow),
               all_jobs_expected_below_cap=all(jobs[n][s]["all_below_cap"] for n in jobs
                                               for s in ("registered_durations", "own_conservative_durations")),
               all_paths_expected_le_480=all(r["expected_le_480"] for r in prow), rolling_cap=roll)
    return out, C


def main():
    # own durations: CAL from the CAL circuits; H-direct / KF from the producing tracks (max over IDs)
    cal = {v: max(own_cal_duration(os.path.join(R6, p), v) for p in
                  ("w7_campaign/circuits/CALA.qasm", "w7_campaign/circuits/CALB.qasm",
                   "w11_campaign_v4/circuits/CALC.qasm", "w11_campaign_v4/circuits/CALD.qasm")) for v in TIMING}
    w7 = json.load(open(os.path.join(R6, "w7_campaign", "out", "s5_hdirect.json")))["durations_us"]
    w8 = json.load(open(os.path.join(R6, "w8_hdirect", "results.json")))
    w8d, stack = {}, [w8]
    while stack and not w8d:                                   # nested key search
        n = stack.pop()
        if isinstance(n, dict):
            if isinstance(n.get("duration_us_K_median"), dict) and "kf" in n["duration_us_K_median"]:
                w8d = n["duration_us_K_median"]
            stack.extend(n.values())
        elif isinstance(n, list):
            stack.extend(n)
    hd = {"base": max(w7["base"], w8d.get("targets_max", 0), w8d.get("kf", 0)), "pess": w7["pess"]}
    own = {"cal": cal, "hdirect": hd}
    dur_check = dict(own_cal_us=cal, w7_hdirect_us=w7, w8_kmedian_us=w8d, own_used_us=dict(cal={v: max(cal[v], SPEC_DUR_US["cal"][v]) for v in cal},
                     hdirect={v: max(hd[v], SPEC_DUR_US["hdirect"][v]) for v in hd}))
    results = {}
    files = {"current": os.path.join(W11, "campaign_v4.json")}
    rev0 = os.path.join(W11, "out", "rev0", "campaign_v4_rev0.json")
    if os.path.exists(rev0):
        files["rev0"] = rev0
    BU = None
    spec = importlib.util.spec_from_file_location("budget_cmp", os.path.join(R6, "w10_tools", "budget", "budget.py"))
    BU = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(BU)
    for tag, p in files.items():
        out, C = analyse(p, own)
        # producer comparison (registered durations)
        hc = BU.hard_cap_table(C)
        ec = BU.expected_costs(C)
        diff_cost = max(abs(ec[n]["cost_s"][k] - out["jobs"][n]["registered_durations"]["cost_s"][k])
                        for n in ec for k in ec[n]["cost_s"])
        out["producer_comparison"] = dict(producer_paths=[r["path"] for r in hc["rows"]],
                                          producer_worst_sum_caps_s=hc["worst_sum_caps_s"], producer_ok=hc["ok"],
                                          max_abs_cost_diff_s=diff_cost,
                                          paths_equal=sorted(tuple(r["path"]) for r in hc["rows"]) ==
                                          sorted(map(tuple, out["derived_paths"])))
        results[tag] = out
    res = dict(limit_s=LIMIT, model=MODEL, duration_check=dur_check, campaigns=results)
    L.dumpj(res, os.path.join(HERE, "out", "h4_budget.json"))
    print("durations (us):", json.dumps(dur_check))
    for tag, out in results.items():
        print(f"== {tag}: {out['campaign_file']} sha256 {out['campaign_sha256'][:12]}")
        print("   paths", out["derived_paths"], "registered == derived:", out["registered_paths_equal_derived"],
              "| second attempt registered:", out["second_attempt_registered"], "| probes:", out["probes_registered"])
        for r in out["paths"]:
            print(f"   path {'->'.join(r['path']):6s} caps {r['caps']} sum {r['sum_caps_s']} <= 480: {r['sum_caps_le_480']}"
                  f" | max expected {r['max_expected_cost_s']:.1f} s | break-even ms/shot "
                  + ", ".join(f"{k}={v:.3f}" for k, v in r["break_even_ms_per_shot_path_reaches_480"].items()))
        for n, j in out["jobs"].items():
            rd, od = j["registered_durations"], j["own_conservative_durations"]
            print(f"   job {n}: cap {j['cap_s']} pubs {j['n_pubs']} shots {j['shots']} | registered-dur costs "
                  + ", ".join(f"{k}={v:.2f}" for k, v in rd["cost_s"].items())
                  + f" | own-dur max {od['max_cost_s']:.2f} margin {od['min_margin_s']:.2f} | below cap: {rd['all_below_cap']}/"
                    f"{od['all_below_cap']} | break-even ms/shot "
                  + ", ".join(f"{k}={v:.3f}" for k, v in j["break_even_ms_per_shot_job_reaches_cap"].items()))
        print("   rolling cap:", json.dumps(out["rolling_cap"]))
        print("   producer:", json.dumps(out["producer_comparison"]))


if __name__ == "__main__":
    main()
