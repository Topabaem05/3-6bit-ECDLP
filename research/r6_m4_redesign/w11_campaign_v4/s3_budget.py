"""s3_budget.py -- hard budget table of the FROZEN campaign v4 (MILESTONE_H H4; task item 3).

Simulation / arithmetic only (R5 QPU usage model, an ASSUMPTION; nothing is submitted).  Two independent computations:
  (1) X3's budget tool (w10_tools/budget/budget.py, pinned): allowed paths, hard-cap sums, expected costs, break-even;
  (2) own code written here from the campaign file only (no import of budget.py for the numbers).
They must agree to 1e-9.  Also: rolling-cap examples, the effect of the measured-but-unsourced per-shot cost of the
package jobs recorded by R5 (1.03-1.28 ms/shot), and a sensitivity with the longest target duration (42.72 us) instead
of the registered 42.7 us.
Output: out/s3_budget.json
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s3_budget.py
"""
import itertools
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import w11lib as L  # noqa: E402
import w11sim as WS  # noqa: E402


def own_paths(c):
    """Every prefix of every root-to-leaf path of the 'after' graph (own walk)."""
    names = [j["name"] for j in c["jobs"]]
    parent = {j["name"]: (j.get("after") or {}).get("job") for j in c["jobs"]}
    leaves = [n for n in names if n not in parent.values()]
    full = []
    for lf in leaves:
        p, n = [], lf
        while n is not None:
            p.append(n)
            n = parent[n]
        full.append(p[::-1])
    return sorted({tuple(p[:i]) for p in full for i in range(1, len(p) + 1)}, key=lambda p: (len(p), p))


def own_cost(c, job, var, mode, dur_override=None):
    m = c["budget"]["models"][var]
    ns = 1 if mode == "per_job" else len(job["pubs"])
    tot = ns * m["overhead_s"]
    for p in job["pubs"]:
        d = c["budget"]["durations_us"][p["role"]][var]
        if dur_override and p["role"] in dur_override:
            d = dur_override[p["role"]][var]
        tot += p["shots"] * (m["rep_delay_s"] + d * 1e-6)
    return tot


def main():
    c, csha = WS.load_campaign()
    J = WS.jobs_of(c)
    BU = L.load_mod(os.path.join(L.W10, "budget", "budget.py"), "budget_s3")
    limit = c["budget"]["limit_s"]
    # ---------------- (1) X3 tool
    x3 = dict(hard_cap=BU.hard_cap_table(c), expected=BU.expected_costs(c), paths=BU.path_costs(c),
              break_even=BU.break_even(c))
    # ---------------- (2) own
    paths = own_paths(c)
    rows = []
    agree = True
    for p in paths:
        caps = sum(J[n]["max_execution_time_s"] for n in p)
        shots = sum(sum(q["shots"] for q in J[n]["pubs"]) for n in p)
        costs = {f"{v}_{m}": sum(own_cost(c, J[n], v, m) for n in p) for v, m in itertools.product(("base", "pess"),
                                                                                                    ("per_job", "per_pub"))}
        be = {}
        for v, m in itertools.product(("base", "pess"), ("per_job", "per_pub")):
            ov = c["budget"]["models"][v]["overhead_s"]
            nsub = sum(1 if m == "per_job" else len(J[n]["pubs"]) for n in p)
            be[f"c_star_ms_{v}_overhead_{m}"] = 1e3 * (limit - nsub * ov) / shots
        x3row = next(r for r in x3["paths"]["rows"] if r["path"] == list(p))
        x3be = next(r for r in x3["break_even"]["paths"] if r["path"] == list(p))
        x3cap = next(r for r in x3["hard_cap"]["rows"] if r["path"] == list(p))
        agree &= abs(x3cap["sum_caps_s"] - caps) < 1e-9
        agree &= all(abs(x3row["cost_s"][k] - v) < 1e-9 for k, v in costs.items())
        agree &= all(abs(x3be[k] - v) < 1e-9 for k, v in be.items())
        rows.append(dict(path="->".join(p), shots=shots, sum_caps_s=caps, caps_within_limit=caps <= limit,
                         expected_cost_s=costs, all_expected_within_limit=all(v <= limit for v in costs.values()),
                         path_break_even_ms_per_shot=be))
    jobs = {}
    for n, j in J.items():
        cap = j["max_execution_time_s"]
        shots = sum(q["shots"] for q in j["pubs"])
        costs = {f"{v}_{m}": own_cost(c, j, v, m) for v, m in itertools.product(("base", "pess"), ("per_job", "per_pub"))}
        be = {}
        for v, m in itertools.product(("base", "pess"), ("per_job", "per_pub")):
            ov = c["budget"]["models"][v]["overhead_s"]
            nsub = 1 if m == "per_job" else len(j["pubs"])
            be[f"c_star_ms_{v}_overhead_{m}"] = 1e3 * (cap - nsub * ov) / shots
        agree &= all(abs(x3["expected"][n]["cost_s"][k] - v) < 1e-9 for k, v in costs.items())
        agree &= all(abs(x3["break_even"]["jobs"][n][k] - v) < 1e-9 for k, v in be.items())
        jobs[n] = dict(n_pubs=len(j["pubs"]), shots=shots, cap_s=cap, expected_cost_s=costs,
                       cap_covers_expected=all(v <= cap for v in costs.values()),
                       cap_over_pess_per_pub=cap / costs["pess_per_pub"], job_cut_break_even_ms_per_shot=be)
    # rolling cap examples (registered rule)
    marg = c["budget"]["rolling_cap"]["margin_s"]
    roll = []
    for ua in (14.5, 26.5, 30.2, 60.2, 100.0, J["A"]["max_execution_time_s"], J["A"]["max_execution_time_s"] + 6):
        capb = min(J["B"]["max_execution_time_s"], math.floor(limit - ua - marg))
        x3n = BU.next_job_cap(c, "B", ua, marg)
        roll.append(dict(U_A_s=ua, cap_B_prime_s=capb, x3_next_job_cap_s=x3n["cap_s"],
                         submit_B=bool(ua <= J["A"]["max_execution_time_s"] + marg),
                         worst_total_s=ua + capb))
    # per-shot cost recorded by R5 for the package jobs (source unknown): does a cap cut a normal run?
    r5 = {}
    for cps in (1.03e-3, 1.28e-3, 2.0e-3):
        r5[f"{cps * 1e3:.2f}ms"] = {n: dict(cost_pess_overhead_per_pub=5.0 * len(j["pubs"]) +
                                            sum(q["shots"] for q in j["pubs"]) * cps,
                                            cap=j["max_execution_time_s"],
                                            cut=bool(5.0 * len(j["pubs"]) + sum(q["shots"] for q in j["pubs"]) * cps >
                                                     j["max_execution_time_s"]))
                                    for n, j in J.items()}
    ovr = {"target": {"base": 42.72, "pess": 86.2}, "kat": {"base": 42.72, "pess": 86.2}}
    sens = {n: dict(base_per_pub_registered=own_cost(c, j, "base", "per_pub"),
                    base_per_pub_42p72us=own_cost(c, j, "base", "per_pub", ovr),
                    delta_s=own_cost(c, j, "base", "per_pub", ovr) - own_cost(c, j, "base", "per_pub"))
            for n, j in J.items()}
    out = dict(campaign_sha256=csha, limit_s=limit, model="R5 (SPEC section 6, ASSUMPTION)",
               paths=rows, jobs=jobs, worst_sum_caps_s=max(r["sum_caps_s"] for r in rows),
               h4_hard_caps_ok=all(r["caps_within_limit"] for r in rows),
               h4_expected_within_caps=all(v["cap_covers_expected"] for v in jobs.values()),
               h4_expected_within_limit=all(r["all_expected_within_limit"] for r in rows),
               x3_tool_agrees_with_own=bool(agree), x3_hard_cap=x3["hard_cap"],
               rolling_cap_examples=roll, r5_package_per_shot_cost_check=r5,
               sensitivity_longest_target_duration_base=sens,
               min_job_cut_break_even_ms=min(min(v["job_cut_break_even_ms_per_shot"].values()) for v in jobs.values()),
               min_path_break_even_ms=min(min(r["path_break_even_ms_per_shot"].values()) for r in rows),
               note="a job that hits its cap ends with no conclusion and is charged up to its cap; the sum of caps on "
                    "every allowed path is <= the limit, so the budget is never exceeded if the platform honours "
                    "max_execution_time (not verified offline)")
    L.dumpj(out, os.path.join(L.OUT, "s3_budget.json"))
    for r in rows:
        print(r["path"], "caps", r["sum_caps_s"], {k: round(v, 1) for k, v in r["expected_cost_s"].items()})
    for n, v in jobs.items():
        print(n, "cap", v["cap_s"], {k: round(x, 3) for k, x in v["job_cut_break_even_ms_per_shot"].items()})
    print("agree", agree, "| H4 caps", out["h4_hard_caps_ok"], "| expected<=caps", out["h4_expected_within_caps"])


if __name__ == "__main__":
    main()
