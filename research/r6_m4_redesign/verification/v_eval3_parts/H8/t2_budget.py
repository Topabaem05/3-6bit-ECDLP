"""t2: budget arithmetic of the frozen campaign_v4.json, own code, compared with the pinned w10_tools/budget/budget.py
(system under test) and with the registration's own numbers.  Also: own schedule durations (K-median timings) of the
delivered circuits (max over files, aggregated) vs the registered 42.7 us.
Writes out/t2_budget.json."""
import importlib.util
import json
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h8lib as H  # noqa: E402

c = json.load(open(H.CAMPAIGN))
B = c["budget"]
limit = float(B["limit_s"])
jobs = {j["name"]: j for j in c["jobs"]}
res = dict(campaign_sha256=H.sha256_file(H.CAMPAIGN))


def dur(role, var):
    return float(B["durations_us"][role][var]) * 1e-6


def cost(job, var, mode):
    m = B["models"][var]
    nsub = 1 if mode == "per_job" else len(job["pubs"])
    return nsub * float(m["overhead_s"]) + sum(int(p["shots"]) * (float(m["rep_delay_s"]) + dur(p["role"], var))
                                               for p in job["pubs"])


own = {}
for n, j in jobs.items():
    own[n] = dict(n_pubs=len(j["pubs"]), shots=sum(int(p["shots"]) for p in j["pubs"]), cap=j["max_execution_time_s"],
                  cost={f"{v}_{m}": cost(j, v, m) for v in ("base", "pess") for m in ("per_job", "per_pub")})
    own[n]["cap_covers_all_variants"] = all(x <= own[n]["cap"] for x in own[n]["cost"].values())
    own[n]["job_cut_break_even_ms"] = {
        f"{v}_overhead_{m}": 1e3 * (own[n]["cap"] - (1 if m == "per_job" else own[n]["n_pubs"]) *
                                    float(B["models"][v]["overhead_s"])) / own[n]["shots"]
        for v in ("base", "pess") for m in ("per_job", "per_pub")}
# allowed paths from the decision graph (own walk): A is the root; B follows A on RUN_B; prefixes included
paths = [["A"], ["A", "B"]]
assert [list(p) for p in c["paths"]] == paths
assert jobs["B"]["after"] == {"job": "A", "decision": "RUN_B"} and "after" not in jobs["A"]
assert c["second_attempt"]["registered"] is False and len(jobs) == 2
own_paths = []
for p in paths:
    caps = [jobs[n]["max_execution_time_s"] for n in p]
    row = dict(path="->".join(p), sum_caps_s=sum(caps), within_limit=sum(caps) <= limit,
               expected={k: sum(own[n]["cost"][k] for n in p) for k in own["A"]["cost"]},
               shots=sum(own[n]["shots"] for n in p))
    row["path_break_even_ms"] = {
        f"{v}_overhead_{m}": 1e3 * (limit - sum(1 if m == "per_job" else own[n]["n_pubs"] for n in p) *
                                    float(B["models"][v]["overhead_s"])) / row["shots"]
        for v in ("base", "pess") for m in ("per_job", "per_pub")}
    own_paths.append(row)
# caps rule (registered text): caps sum to 470 s, same per-shot break-even c* under 5 s per PUB:
#   cap_j = floor(5 n_pubs_j + shots_j c*)
S_tot = own["A"]["shots"] + own["B"]["shots"]
n_tot = own["A"]["n_pubs"] + own["B"]["n_pubs"]
c_star = (limit - float(c["constants"]["caps_safety_s"]) - 5.0 * n_tot) / S_tot
caps_rule = {n: math.floor(5 * own[n]["n_pubs"] + own[n]["shots"] * c_star) for n in ("A", "B")}
res["own"] = dict(jobs=own, paths=own_paths, c_star_ms=1e3 * c_star, caps_from_rule=caps_rule,
                  caps_registered={n: jobs[n]["max_execution_time_s"] for n in jobs},
                  caps_rule_reproduced=caps_rule == {n: jobs[n]["max_execution_time_s"] for n in jobs},
                  c_star_registered_ms=B["c_star_ms"], worst_sum_caps_s=max(r["sum_caps_s"] for r in own_paths),
                  H4_hard_caps_ok=all(r["within_limit"] for r in own_paths),
                  H4_expected_within_limit=all(all(x <= limit for x in r["expected"].values()) for r in own_paths),
                  H4_expected_within_caps=all(own[n]["cap_covers_all_variants"] for n in own))
# rolling cap (registered text) on a grid of measured U_A
margin = float(B["rolling_cap"]["margin_s"])
roll = []
worst_total = 0.0
for UA in np.arange(0, 160.01, 0.5):
    submit = not (UA > jobs["A"]["max_execution_time_s"] + margin)
    capB = min(jobs["B"]["max_execution_time_s"], math.floor(limit - UA - margin))
    tot = UA + (capB if submit else 0.0)
    if submit:
        worst_total = max(worst_total, tot)
    roll.append((float(UA), submit, capB, tot))
res["own"]["rolling_cap"] = dict(worst_total_if_submitted_s=worst_total, ua_threshold_no_submit=jobs["A"]["max_execution_time_s"] + margin,
                                 total_le_limit_on_grid=all(t <= limit for _, s, _, t in roll if s))

# ---- pinned tool (system under test)
bp = os.path.join(H.ROOT, "w10_tools", "budget", "budget.py")
assert H.sha256_file(bp) == c["pins"]["w10_tools/budget/budget.py"]
spec = importlib.util.spec_from_file_location("budget_pinned", bp)
BT = importlib.util.module_from_spec(spec)
spec.loader.exec_module(BT)
hc = BT.hard_cap_table(c)
ec = BT.expected_costs(c)
pc = BT.path_costs(c)
be = BT.break_even(c)
cmp = dict(paths_equal=[r["path"] for r in hc["rows"]] == paths,
           sum_caps_equal=all(abs(r["sum_caps_s"] - o["sum_caps_s"]) < 1e-9 for r, o in zip(hc["rows"], own_paths)),
           worst_equal=hc["worst_sum_caps_s"] == res["own"]["worst_sum_caps_s"])
dmax = 0.0
for n in own:
    for k, v in own[n]["cost"].items():
        dmax = max(dmax, abs(ec[n]["cost_s"][k] - v))
for r, o in zip(pc["rows"], own_paths):
    for k, v in o["expected"].items():
        dmax = max(dmax, abs(r["cost_s"][k] - v))
for r, o in zip(be["paths"], own_paths):
    for k, v in o["path_break_even_ms"].items():
        dmax = max(dmax, abs(r["c_star_ms_" + k] - v))
for n in own:
    for k, v in own[n]["job_cut_break_even_ms"].items():
        dmax = max(dmax, abs(be["jobs"][n]["c_star_ms_" + k] - v))
cmp["max_abs_difference_costs_and_break_even"] = dmax
nd = 0
for UA, submit, capB, tot in roll:
    t = BT.next_job_cap(c, "B", UA, margin)
    if t["cap_s"] != max(capB, 0):
        nd += 1
cmp["next_job_cap_disagreements_on_grid"] = nd
cmp["next_job_cap_note"] = ("budget.next_job_cap has no 'U_A > cap_A + margin -> do not submit' branch; that rule is in "
                            "campaign_v4.json budget.rolling_cap (operator procedure) and is checked by the own code")
# registration's s3_budget.json numbers
s3 = json.load(open(os.path.join(H.ROOT, "w11_campaign_v4", "out", "s3_budget.json")))
d3 = 0.0
for r, o in zip(s3["paths"], own_paths):
    for k, v in o["expected"].items():
        d3 = max(d3, abs(r["expected_cost_s"][k] - v))
    d3 = max(d3, abs(r["sum_caps_s"] - o["sum_caps_s"]))
cmp["max_abs_difference_vs_s3_budget_json"] = d3
res["pinned_tool_vs_own"] = cmp

# ---- own schedule durations of the delivered circuits (K-median timings; base model) -- aggregated only
durs = []
for p in c["jobs"][1]["pubs"]:
    if p["role"] in ("target", "kat", "kf"):
        _, dsec = H.law_of_ops(H.load_qasm_ops(os.path.join(H.QASM_DIR, p["id"] + ".qasm")), "noiseless")
        durs.append((p["role"], dsec * 1e6))
cal_d = []
for nme, path in c["calibration"]["circuits"].items():
    _, dsec = H.law_of_ops(H.load_qasm_ops(os.path.join(H.ROOT, path)), "noiseless")
    cal_d.append(dsec * 1e6)
res["own_durations_us_base_timings"] = dict(
    target_kat_min=min(d for r, d in durs if r != "kf"), target_kat_max=max(d for r, d in durs if r != "kf"),
    kf=[d for r, d in durs if r == "kf"][0], cal_max=max(cal_d), registered_target_base=B["durations_us"]["target"]["base"],
    registered_cal_base=B["durations_us"]["cal"]["base"])
json.dump(res, open(os.path.join(H.HERE, "out", "t2_budget.json"), "w"), indent=1)
print(json.dumps({k: res[k] for k in ("pinned_tool_vs_own", "own_durations_us_base_timings")}, indent=1))
print(json.dumps({k: res["own"][k] for k in ("c_star_ms", "caps_from_rule", "caps_rule_reproduced", "worst_sum_caps_s",
                                              "H4_hard_caps_ok", "H4_expected_within_limit", "H4_expected_within_caps",
                                              "rolling_cap")}, indent=1))
print(json.dumps(own_paths, indent=1))
