"""budget.py -- BUDGET tools of R6 campaign v4 (track X3, w10_tools/budget).  Generic over the job list of a campaign JSON.

QPU usage model R5 (SPEC section 6, ASSUMPTION): usage(job) = n_subjobs * overhead + sum_pubs shots * (rep_delay +
duration(pub)); n_subjobs = 1 ("per_job") or the number of PUBs ("per_pub").  Variants: base (2 s, 250 us, base
durations) and pessimistic (5 s, 500 us, pessimistic durations).  Durations come from the campaign file by role
(optionally per ID).

Functions:
  allowed_paths(campaign)          every registered path (each prefix included: a campaign may stop after any job)
  hard_cap_table(campaign)         sum of max_execution_time over every allowed path; max <= limit?  (H4 hard cap)
  expected_costs(campaign)         per-job R5 cost in 4 variants (base/pess x per_job/per_pub) and cost <= cap checks
  path_costs(campaign)             expected cost of every path in the 4 variants
  break_even(campaign)             per-shot cost c* at which (a) each path's expected cost reaches the limit, (b) each
                                   job's expected cost reaches its cap (the cap then cuts the job -> no conclusion)
  propose_caps(campaign, factor)   caps = ceil(factor x pessimistic per-PUB cost), checked against the limit
  next_job_cap(campaign, job, spent, margin)  rolling cap before a job: min(registered cap,
                                   floor(limit - spent - margin - worst remaining caps after this job))
Nothing here submits anything to IBM or needs credentials.
"""
from __future__ import annotations

import json
import math

VARIANTS = ("base", "pess")
MODES = ("per_job", "per_pub")


def _load(c):
    if isinstance(c, dict):
        return c
    with open(c) as fh:
        return json.load(fh)


def jobs_by_name(campaign):
    return {j["name"]: j for j in campaign["jobs"]}


def allowed_paths(campaign):
    """All job sequences the registered decision graph allows, including every prefix (stop after any job).  Uses
    campaign["paths"] if present (validated against the graph), else derives the paths from the "after" links."""
    campaign = _load(campaign)
    J = jobs_by_name(campaign)
    children = {n: [] for n in J}
    roots = []
    for j in campaign["jobs"]:
        a = j.get("after")
        if a:
            if a["job"] not in J:
                raise ValueError(f"job {j['name']} follows unknown job {a['job']}")
            children[a["job"]].append(j["name"])
        else:
            roots.append(j["name"])
    full = []

    def walk(n, acc):
        acc = acc + [n]
        if not children[n]:
            full.append(acc)
        for c in children[n]:
            walk(c, acc)

    for r in roots:
        walk(r, [])
    derived = {tuple(p[:i]) for p in full for i in range(1, len(p) + 1)}
    if "paths" in campaign:
        reg = {tuple(p) for p in campaign["paths"]}
        bad = [p for p in reg if p not in derived]
        if bad:
            raise ValueError(f"registered paths not allowed by the job graph: {bad}")
        derived |= {tuple(p[:i]) for p in reg for i in range(1, len(p) + 1)}
    return sorted(derived, key=lambda p: (len(p), p))


def duration_s(campaign, pub, variant):
    b = campaign["budget"]
    per_id = b.get("durations_us_by_id", {})
    if pub["id"] in per_id:
        return float(per_id[pub["id"]][variant]) * 1e-6
    return float(b["durations_us"][pub["role"]][variant]) * 1e-6


def job_cost(campaign, job, variant, mode):
    m = campaign["budget"]["models"][variant]
    nsub = 1 if mode == "per_job" else len(job["pubs"])
    return nsub * float(m["overhead_s"]) + sum(int(p["shots"]) * (float(m["rep_delay_s"]) + duration_s(campaign, p, variant))
                                               for p in job["pubs"])


def job_shots(job):
    return sum(int(p["shots"]) for p in job["pubs"])


def hard_cap_table(campaign):
    """H4 hard cap: for every allowed path, the sum of the registered max_execution_time of its jobs."""
    campaign = _load(campaign)
    J = jobs_by_name(campaign)
    limit = float(campaign["budget"]["limit_s"])
    rows = []
    for p in allowed_paths(campaign):
        caps = [J[n].get("max_execution_time_s") for n in p]
        if any(c is None for c in caps):
            raise ValueError(f"path {p}: a job has no max_execution_time_s")
        if any(int(c) != c or c <= 0 for c in caps):
            raise ValueError(f"path {p}: max_execution_time_s must be positive integers (seconds)")
        rows.append(dict(path=list(p), sum_caps_s=float(sum(caps)), caps=caps, within_limit=sum(caps) <= limit))
    worst = max(rows, key=lambda r: r["sum_caps_s"])
    return dict(limit_s=limit, n_paths=len(rows), rows=rows, worst_path=worst["path"], worst_sum_caps_s=worst["sum_caps_s"],
                ok=all(r["within_limit"] for r in rows))


def expected_costs(campaign):
    campaign = _load(campaign)
    out = {}
    for j in campaign["jobs"]:
        cap = j.get("max_execution_time_s")
        c = {f"{v}_{m}": job_cost(campaign, j, v, m) for v in VARIANTS for m in MODES}
        out[j["name"]] = dict(shots=job_shots(j), n_pubs=len(j["pubs"]), cap_s=cap, cost_s=c,
                              cap_covers_all_variants=bool(cap is not None and all(x <= cap for x in c.values())),
                              cap_covers_base=bool(cap is not None and max(c["base_per_job"], c["base_per_pub"]) <= cap))
    return out


def path_costs(campaign):
    campaign = _load(campaign)
    J = jobs_by_name(campaign)
    limit = float(campaign["budget"]["limit_s"])
    rows = []
    for p in allowed_paths(campaign):
        c = {f"{v}_{m}": sum(job_cost(campaign, J[n], v, m) for n in p) for v in VARIANTS for m in MODES}
        rows.append(dict(path=list(p), shots=sum(job_shots(J[n]) for n in p), cost_s=c,
                         all_variants_within_limit=all(x <= limit for x in c.values())))
    return dict(limit_s=limit, rows=rows,
                worst={k: max(r["cost_s"][k] for r in rows) for k in rows[0]["cost_s"]})


def break_even(campaign):
    """Per-shot cost c (s/shot, replacing rep_delay + duration for every shot) at which
    (a) a path's expected usage n_sub * overhead + shots * c reaches the limit, and
    (b) a job's expected usage reaches its own cap (the cap would cut it: no conclusion, budget still safe)."""
    campaign = _load(campaign)
    J = jobs_by_name(campaign)
    limit = float(campaign["budget"]["limit_s"])
    paths = []
    for p in allowed_paths(campaign):
        S = sum(job_shots(J[n]) for n in p)
        row = dict(path=list(p), shots=S)
        for v in VARIANTS:
            ov = float(campaign["budget"]["models"][v]["overhead_s"])
            for m in MODES:
                nsub = sum(1 if m == "per_job" else len(J[n]["pubs"]) for n in p)
                row[f"c_star_ms_{v}_overhead_{m}"] = 1e3 * (limit - nsub * ov) / S
        paths.append(row)
    jobs = {}
    for n, j in J.items():
        cap = float(j["max_execution_time_s"])
        S = job_shots(j)
        r = dict(shots=S, cap_s=cap)
        for v in VARIANTS:
            ov = float(campaign["budget"]["models"][v]["overhead_s"])
            for m in MODES:
                nsub = 1 if m == "per_job" else len(j["pubs"])
                r[f"c_star_ms_{v}_overhead_{m}"] = 1e3 * (cap - nsub * ov) / S
        jobs[n] = r
    full = [r for r in paths if r["path"] in [list(x) for x in allowed_paths(campaign)]]
    worst_path = max(full, key=lambda r: r["shots"])
    return dict(paths=paths, jobs=jobs, worst_path_by_shots=worst_path["path"],
                note="model per-shot cost of the R5 model: base rep_delay + duration ~ 0.29 ms (target), pess ~ 0.59 ms")


def propose_caps(campaign, factor=1.5, mode="per_pub", variant="pess", minimum_s=1):
    """caps_j = max(minimum_s, ceil(factor * cost_j(variant, mode))).  Returns the caps and the hard-cap check with them
    (the campaign dict is not modified)."""
    campaign = _load(campaign)
    caps = {j["name"]: max(int(minimum_s), int(math.ceil(factor * job_cost(campaign, j, variant, mode))))
            for j in campaign["jobs"]}
    c2 = json.loads(json.dumps(campaign))
    for j in c2["jobs"]:
        j["max_execution_time_s"] = caps[j["name"]]
    return dict(factor=factor, variant=variant, mode=mode, caps=caps, hard_cap=hard_cap_table(c2),
                cost_check=expected_costs(c2))


def next_job_cap(campaign, job_name, spent_s, margin_s=5.0):
    """Rolling cap before submitting `job_name` given the MEASURED usage so far: the registered cap, lowered if needed so
    that spent + margin + cap(job) + (worst sum of registered caps of the jobs that may still follow) <= limit.
    Probes may only lower caps.  Returns dict(cap_s, stop) -- stop=True if the lowered cap is below the job's
    pessimistic per-PUB expected cost (then do not submit: the outcome would be "no conclusion" anyway)."""
    campaign = _load(campaign)
    J = jobs_by_name(campaign)
    limit = float(campaign["budget"]["limit_s"])
    after = 0.0
    for p in allowed_paths(campaign):
        if job_name in p:
            i = p.index(job_name)
            after = max(after, sum(float(J[n]["max_execution_time_s"]) for n in p[i + 1:]))
    room = math.floor(limit - float(spent_s) - float(margin_s) - after)
    cap = int(min(int(J[job_name]["max_execution_time_s"]), room))
    need = job_cost(campaign, J[job_name], "pess", "per_pub")
    return dict(job=job_name, registered_cap_s=J[job_name]["max_execution_time_s"], spent_s=spent_s, margin_s=margin_s,
                worst_remaining_caps_after_s=after, cap_s=max(cap, 0), pess_per_pub_cost_s=need,
                stop=bool(cap < need))


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description="hard-cap / expected-cost / break-even table of a campaign JSON")
    ap.add_argument("campaign")
    ap.add_argument("--propose-caps", type=float, default=None, help="factor x pessimistic per-PUB cost")
    ap.add_argument("--next-job", default=None)
    ap.add_argument("--spent", type=float, default=0.0)
    ap.add_argument("--margin", type=float, default=5.0)
    a = ap.parse_args(argv)
    c = _load(a.campaign)
    if a.propose_caps:
        p = propose_caps(c, factor=a.propose_caps)
        print(json.dumps(dict(caps=p["caps"], worst_sum_caps_s=p["hard_cap"]["worst_sum_caps_s"], ok=p["hard_cap"]["ok"]),
                         indent=1))
        return
    if a.next_job:
        print(json.dumps(next_job_cap(c, a.next_job, a.spent, a.margin), indent=1))
        return
    hc = hard_cap_table(c)
    print(json.dumps(dict(hard_cap=hc, expected=expected_costs(c), paths=path_costs(c), break_even=break_even(c)),
                     indent=1))


if __name__ == "__main__":
    main()
