"""e5_h4_budget.py -- V-eval3 H4: hard budget recomputed from campaign_v4.json with own arithmetic.
Allowed paths are derived from the job graph ('after' links + gate decisions); caps summed over every allowed path
(and every prefix); R5 expected costs (base / pessimistic x one sub-job per job / one per PUB); cap >= cost per job;
per-shot break-even costs; rolling-cap rule.  X3's budget.py is run only for side-by-side comparison.
"""
import importlib.util
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import v3lib as L


def main():
    camp = L.loadj(os.path.join(L.W11, "campaign_v4.json"))
    jobs = {j["name"]: j for j in camp["jobs"]}
    # graph: roots = jobs without 'after'; edges: after.job -> job (decision)
    roots = [j for j in jobs if "after" not in jobs[j]]
    paths = []

    def walk(p):
        paths.append(list(p))
        for n, j in jobs.items():
            a = j.get("after")
            if a and a["job"] == p[-1]:
                walk(p + [n])

    for r in roots:
        walk([r])
    bud = camp["budget"]
    lim = float(bud["limit_s"])
    caps = {n: float(j["max_execution_time_s"]) for n, j in jobs.items()}
    cap_sums = {"->".join(p): sum(caps[n] for n in p) for p in paths}

    def dur(role, var):
        return bud["durations_us"][role][var] * 1e-6

    def cost(n, var, mode):
        m = bud["models"][var]
        pubs = jobs[n]["pubs"]
        sub = 1 if mode == "per_job" else len(pubs)
        return sub * m["overhead_s"] + sum(p["shots"] * (m["rep_delay_s"] + dur(p["role"], var)) for p in pubs)

    exp = {}
    for var in ("base", "pess"):
        for mode in ("per_job", "per_pub"):
            exp[f"{var}/{mode}"] = {n: cost(n, var, mode) for n in jobs}
    path_cost = {f"{k}|{'->'.join(p)}": sum(v[n] for n in p) for k, v in exp.items() for p in paths}
    cap_ge_cost = all(caps[n] >= v[n] for v in exp.values() for n in jobs)
    # break-even per-shot cost c (s/shot) at which a job reaches its cap: overhead + shots * c = cap
    be = {}
    for var in ("base", "pess"):
        for mode in ("per_job", "per_pub"):
            m = bud["models"][var]
            for n, j in jobs.items():
                sub = 1 if mode == "per_job" else len(j["pubs"])
                shots = sum(p["shots"] for p in j["pubs"])
                be[f"{var}/{mode}/job {n}"] = (caps[n] - sub * m["overhead_s"]) / shots * 1e3
            for p in paths:
                sub = sum(1 if mode == "per_job" else len(jobs[n]["pubs"]) for n in p)
                shots = sum(q["shots"] for n in p for q in jobs[n]["pubs"])
                be[f"{var}/{mode}/path {'->'.join(p)} reaches limit"] = (lim - sub * m["overhead_s"]) / shots * 1e3
    rc = bud.get("rolling_cap", {})
    # rolling cap check: worst case spend of A = its cap; B cap after A
    margin = float(rc.get("margin_s", 0))
    capB_roll = min(caps["B"], int(lim - caps["A"] - margin))
    out = dict(limit_s=lim, paths=["->".join(p) for p in paths], paths_registered=camp.get("paths"),
               caps=caps, cap_sums=cap_sums, all_cap_sums_le_limit=all(v <= lim for v in cap_sums.values()),
               expected_costs=exp, path_expected_costs=path_cost,
               all_path_expected_le_limit=all(v <= lim for v in path_cost.values()),
               cap_ge_expected_cost_every_job_variant=cap_ge_cost, break_even_ms_per_shot=be,
               min_break_even_job_ms=min(v for k, v in be.items() if "/job " in k),
               rolling_cap_B_if_A_spent_its_full_cap=capB_roll, rolling_rule=rc.get("rule"),
               second_attempt_registered=camp["second_attempt"]["registered"])
    # side-by-side with X3's budget.py (comparison only)
    spec = importlib.util.spec_from_file_location("x3_budget", os.path.join(L.W10, "budget", "budget.py"))
    B = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(B)
    try:
        x3 = B.hard_cap_table(camp)
        out["x3_hard_cap_table"] = x3
        x3e = B.expected_costs(camp)
        out["x3_expected_costs_sample"] = x3e if len(str(x3e)) < 4000 else str(x3e)[:4000]
    except Exception as ex:  # noqa
        out["x3_compare_error"] = repr(ex)
    L.dumpj(out, os.path.join(L.V3, "out", "e5_h4_budget.json"))
    print({k: out[k] for k in ("paths", "cap_sums", "all_cap_sums_le_limit", "all_path_expected_le_limit",
                               "cap_ge_expected_cost_every_job_variant", "min_break_even_job_ms",
                               "rolling_cap_B_if_A_spent_its_full_cap")})
    print({k: round(v, 3) for k, v in path_cost.items()})


if __name__ == "__main__":
    main()
