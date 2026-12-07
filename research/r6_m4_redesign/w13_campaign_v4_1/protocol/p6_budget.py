"""p6_budget.py -- caps and hard budget of campaign v4.1 (protocol part), pre-job counted separately (simulation only).

v4.1 adds no PUB and no shot to Job A or Job B (KF-G reuses the KF tables; the PUB-order randomisation only permutes
Job B), so the registered caps rule of rev 1 is re-applied to the v4.1 job lists:
  c* = (limit - safety - 5 s x n_PUB) / total shots,  cap_j = floor(5 n_PUB_j + shots_j c*)   (pessimistic per-PUB
  overhead 5 s), limit 480 s, safety 10 s.
Checks: every allowed path ([A], [A, B]) has a cap sum <= 480 s; every job's pessimistic per-PUB R5 cost <= its cap;
rolling-cap rule (B is not submitted if U_A > cap_A + 5 s).  The calibration pre-job is outside the campaign: its cap
is counted against the 600 s / 28-day Open Plan allowance together with the probes (w12 guide section 5.5).
Output: out/p6_budget.json.  Run: python -I -B p6_budget.py
"""
import math
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import v41lib as V  # noqa: E402


def job_cost(c, job, var, mode):
    b = c["budget"]
    m = b["models"][var]
    ns = 1 if mode == "per_job" else len(job["pubs"])
    return ns * float(m["overhead_s"]) + sum(int(p["shots"]) * (float(m["rep_delay_s"]) +
                                                                float(b["durations_us"][p["role"]][var]) * 1e-6)
                                             for p in job["pubs"])


def main():
    c, sha = V.WS.load_campaign()
    J = {j["name"]: j for j in c["jobs"]}
    limit, safety, ov = 480.0, 10.0, 5.0
    npub = sum(len(j["pubs"]) for j in c["jobs"])
    shots = sum(int(p["shots"]) for j in c["jobs"] for p in j["pubs"])
    c_star = (limit - safety - ov * npub) / shots
    caps = {n: int(math.floor(ov * len(j["pubs"]) + sum(int(p["shots"]) for p in j["pubs"]) * c_star))
            for n, j in J.items()}
    jobs = {}
    for n, j in J.items():
        jobs[n] = dict(n_pubs=len(j["pubs"]), shots=sum(int(p["shots"]) for p in j["pubs"]), cap_s=caps[n],
                       registered_rev1_cap_s=j["max_execution_time_s"],
                       cost_s={f"{v}_{m}": round(job_cost(c, j, v, m), 3) for v in ("base", "pess")
                               for m in ("per_job", "per_pub")})
        jobs[n]["pess_per_pub_within_cap"] = jobs[n]["cost_s"]["pess_per_pub"] <= caps[n]
    paths = {}
    for p in c["paths"]:
        k = "->".join(p)
        paths[k] = dict(cap_sum_s=sum(caps[x] for x in p),
                        **{f"{v}_{m}_s": round(sum(job_cost(c, J[x], v, m) for x in p), 3)
                           for v in ("base", "pess") for m in ("per_job", "per_pub")})
        paths[k]["within_480"] = paths[k]["cap_sum_s"] <= limit
    margin = float(c["budget"]["rolling_cap"]["margin_s"])
    pre = V.loadj(os.path.join(V.OUT, "p1_prejob.json"))["budget"]
    cap_pre = float(pre["cap_s"])
    probes = dict(P1=20.0, P1b=10.0, P2_pess_if_cap_not_honoured=13.7)
    allowance = dict(limit_s=600.0, campaign_cap_sum_s=sum(caps.values()), campaign_safety_s=safety, prejob_cap_s=cap_pre,
                     probes_s=probes)
    allowance["total_worst_s"] = round(sum(caps.values()) + safety + cap_pre + sum(probes.values()), 2)
    allowance["within_600"] = allowance["total_worst_s"] <= 600.0
    allowance["total_without_probes_s"] = sum(caps.values()) + safety + cap_pre
    rules = dict(
        before_prejob=f"remaining allowance >= cap_PRE + campaign caps + safety = {cap_pre + sum(caps.values()) + safety:.0f} s"
                      " (else do not run the pre-job: no campaign)",
        prejob_overrun=f"U_PRE > cap_PRE + {margin:g} s = {cap_pre + margin:g} s -> DO_NOT_START (cap not honoured)",
        before_job_A=f"remaining allowance >= campaign caps + safety = {sum(caps.values()) + safety:.0f} s (rev 1 rule)",
        before_job_B=f"U_A > cap_A + {margin:g} s = {caps['A'] + margin:g} s -> do not submit B (no conclusion); else "
                     f"cap_B' = min(cap_B, floor(480 - U_A - {margin:g}))",
        with_all_probes=f"before the probes: remaining >= {allowance['total_worst_s']:.1f} s")
    out = dict(campaign_rev1_sha256=sha, n_pubs=npub, shots=shots, c_star_ms=1e3 * c_star, caps=caps,
               caps_equal_rev1=all(caps[n] == J[n]["max_execution_time_s"] for n in J), jobs=jobs, paths=paths,
               hard_budget_ok=all(p["within_480"] for p in paths.values()) and all(j["pess_per_pub_within_cap"]
                                                                                 for j in jobs.values()),
               prejob=dict(cost_s=pre["cost_s"], cap_s=cap_pre, counted="against the 600 s allowance, not the 480 s"),
               allowance=allowance, rules=rules,
               note="v4.1 adds no PUB / shot to A or B; KF-G costs 0 QPU s; PUB-order randomisation costs 0 QPU s")
    V.dumpj(out, os.path.join(V.OUT, "p6_budget.json"))
    print({k: out[k] for k in ("c_star_ms", "caps", "caps_equal_rev1", "hard_budget_ok")}, paths, allowance, rules)


if __name__ == "__main__":
    main()
