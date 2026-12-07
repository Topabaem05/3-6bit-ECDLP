"""h4_budget.py -- INDEPENDENT recomputation of MILESTONE_H criterion H4 (hard budget) for campaign v4.1.

Verifier code (V-eval4 part H4).  Reads ONLY the registration file campaign_v4_1.json (sha256 checked against the value
given on the command line) and imports NO producer code.  Standard library only, exact rational arithmetic
(fractions.Fraction from the decimal strings of the registered numbers).

What is computed (all from the registration):
  A. job graph -> every allowed path (each prefix: a campaign may stop after any job), checked against the registered
     "paths" list; second attempt / probes registration flags.
  B. hard caps: sum of max_execution_time_s on every allowed path; max over paths <= budget.limit_s (480 s).
  C. R5 model costs (SPEC section 6, assumption): usage = n_subjobs x overhead + sum_pubs shots x (rep_delay + duration
     (role)); variants base / pess x per_job (1 sub-job per job) / per_pub (1 sub-job per PUB).  Per job (cost <= cap?)
     and per path (cost <= 480 s?).
  D. caps rule: c* = (470 - 5 x n_pubs) / shots, cap_j = floor(5 n_j + shots_j c*), compared with the registered caps and
     the registered c_star_ms.
  E. per-shot break-even: per job, the per-shot cost c at which overhead + shots x c reaches the cap (4 overhead
     structures); per path, the c at which the path cost reaches 480 s (no caps); multipliers of the R5 per-shot costs.
  F. rolling cap before Job B (registered sentence) over a dense grid of measured U_A: worst total.
  G. calibration PRE-JOB (outside the campaign; 600 s allowance): R5 costs, cap, break-even, allowance arithmetic.
  H. registered "no conclusion" wording for a job cut by max_execution_time (outcome table / gate / validity / pre-job).

Output: out/h4_budget.json.  Nothing is submitted anywhere; no key, no sealed file is read.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import sys
from fractions import Fraction as Fr

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))          # research/r6_m4_redesign
REG_REL = "w13_campaign_v4_1/campaign_v4_1.json"


def F(x):
    """Exact rational from a JSON number (via its shortest decimal repr)."""
    if isinstance(x, bool):
        raise TypeError("bool is not a number")
    if isinstance(x, int):
        return Fr(x)
    return Fr(repr(float(x)))


def fl(x, nd=9):
    return round(float(x), nd)


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def main(argv):
    expected = argv[1] if len(argv) > 1 else None
    path = os.path.join(ROOT, REG_REL)
    raw = open(path, "rb").read()
    sha = sha256_bytes(raw)
    if expected is not None and sha != expected:
        raise SystemExit(f"registration sha256 {sha} != expected {expected}: refused")
    reg = json.loads(raw.decode("utf-8"))
    out = dict(registration=REG_REL, registration_sha256=sha, checks={}, notes=[])
    chk = out["checks"]

    # ------------------------------------------------------------------ A. jobs and allowed paths
    jobs = reg["jobs"]
    names = [j["name"] for j in jobs]
    assert len(set(names)) == len(names), "duplicate job names"
    J = {j["name"]: j for j in jobs}
    children = {n: [] for n in names}
    roots = []
    for j in jobs:
        a = j.get("after")
        if a:
            if a["job"] not in J:
                raise SystemExit(f"job {j['name']} follows an unknown job")
            children[a["job"]].append(j["name"])
        else:
            roots.append(j["name"])
    # all root-to-node sequences (= every prefix of every full path); cycle guard
    paths = []

    def walk(n, acc):
        if n in acc:
            raise SystemExit("cycle in the job graph")
        acc = acc + [n]
        paths.append(acc)
        for c in children[n]:
            walk(c, acc)

    for r in roots:
        walk(r, [])
    reg_paths = [list(p) for p in reg.get("paths", [])]
    # registered prefixes (registered list may give full paths only)
    reg_prefixes = sorted({tuple(p[:i]) for p in reg_paths for i in range(1, len(p) + 1)})
    my_paths = sorted(tuple(p) for p in paths)
    chk["A_paths_graph_equals_registered"] = my_paths == reg_prefixes
    chk["A_second_attempt_not_registered"] = reg.get("second_attempt", {}).get("registered") is False
    chk["A_probes_not_registered"] = reg.get("probes", {}).get("registered") is False
    chk["A_prejob_not_a_campaign_job"] = (reg["calibration_prejob"]["job_name"] not in J
                                          and reg["calibration_prejob"].get("outside_campaign") is True)
    out["jobs"] = {n: dict(n_pubs=len(J[n]["pubs"]), shots=sum(int(p["shots"]) for p in J[n]["pubs"]),
                           cap_s=J[n]["max_execution_time_s"],
                           roles={r: sum(1 for p in J[n]["pubs"] if p["role"] == r)
                                  for r in sorted({p["role"] for p in J[n]["pubs"]})},
                           after=J[n].get("after")) for n in names}
    out["allowed_paths"] = ["->".join(p) for p in my_paths]

    # ------------------------------------------------------------------ B. hard caps
    limit = F(reg["budget"]["limit_s"])
    chk["B_limit_is_480"] = limit == 480 and F(reg["constants"]["budget_limit_s"]) == 480
    caps = {}
    for n in names:
        c = J[n]["max_execution_time_s"]
        if isinstance(c, bool) or not isinstance(c, (int, float)) or not math.isfinite(c) or c <= 0:
            raise SystemExit(f"job {n}: malformed cap {c!r}")
        caps[n] = F(c)
    cap_sums = {"->".join(p): caps_sum for p, caps_sum in ((p, sum(caps[n] for n in p)) for p in my_paths)}
    worst_cap_sum = max(cap_sums.values())
    out["cap_sums_s"] = {k: fl(v) for k, v in cap_sums.items()}
    out["worst_cap_sum_s"] = fl(worst_cap_sum)
    out["worst_cap_sum_margin_s"] = fl(limit - worst_cap_sum)
    chk["B_every_path_cap_sum_le_480"] = all(v <= limit for v in cap_sums.values())
    # consistency with the registered budget block (caps listed there)
    v41 = reg["budget"]["v4_1_caps"]
    chk["B_jobs_caps_equal_budget_block"] = all(F(v41["caps"][n]) == caps[n] for n in names) and set(v41["caps"]) == set(names)
    chk["B_registered_path_cap_sums_equal"] = all(
        F(v41["paths"][k]["cap_sum_s"]) == cap_sums[k] for k in cap_sums if k in v41["paths"]) and set(v41["paths"]) == set(cap_sums)

    # ------------------------------------------------------------------ C. R5 model costs
    models = {v: dict(overhead=F(m["overhead_s"]), rep=F(m["rep_delay_s"])) for v, m in reg["budget"]["models"].items()}
    dur = {role: {v: F(x) / 10**6 for v, x in d.items()} for role, d in reg["budget"]["durations_us"].items()}
    chk["C_model_values_as_SPEC_v4"] = (models["base"]["overhead"] == 2 and models["base"]["rep"] == Fr(1, 4000)
                                        and models["pess"]["overhead"] == 5 and models["pess"]["rep"] == Fr(1, 2000))
    roles_used = sorted({p["role"] for j in jobs for p in j["pubs"]})
    chk["C_every_campaign_role_has_duration"] = all(r in dur for r in roles_used)

    def pub_shot_cost(p, v):
        return models[v]["rep"] + dur[p["role"]][v]

    def job_cost(j, v, mode):
        n_sub = 1 if mode == "per_job" else len(j["pubs"])
        return n_sub * models[v]["overhead"] + sum(int(p["shots"]) * pub_shot_cost(p, v) for p in j["pubs"])

    VM = [(v, m) for v in ("base", "pess") for m in ("per_job", "per_pub")]
    costs = {n: {f"{v}_{m}": job_cost(J[n], v, m) for v, m in VM} for n in names}
    out["job_costs_s"] = {n: {k: fl(x, 7) for k, x in c.items()} for n, c in costs.items()}
    out["job_cost_over_cap"] = {n: {k: fl(x / caps[n], 5) for k, x in c.items()} for n, c in costs.items()}
    chk["C_every_job_cost_le_cap_all_4_variants"] = all(x <= caps[n] for n in names for x in costs[n].values())
    path_costs = {"->".join(p): {k: sum(costs[n][k] for n in p) for k in costs[names[0]]} for p in my_paths}
    out["path_costs_s"] = {k: {kk: fl(x, 7) for kk, x in c.items()} for k, c in path_costs.items()}
    chk["C_every_path_cost_le_480_all_4_variants"] = all(x <= limit for c in path_costs.values() for x in c.values())
    chk["C_every_path_cost_le_cap_sum"] = all(x <= cap_sums[k] for k, c in path_costs.items() for x in c.values())
    worst_pess = max(c["pess_per_pub"] for c in path_costs.values())
    out["worst_path_pess_per_pub_s"] = fl(worst_pess, 6)
    out["worst_path_base_per_job_s"] = fl(max(c["base_per_job"] for c in path_costs.values()), 6)
    # registered producer numbers (budget block) vs mine (rounded to the registered 3 decimals)
    rp = {}
    for k, c in path_costs.items():
        if k in v41["paths"]:
            r = v41["paths"][k]
            for kk in ("base_per_job", "base_per_pub", "pess_per_job", "pess_per_pub"):
                rp[f"{k}:{kk}"] = dict(mine=fl(c[kk], 6), registered=r[f"{kk}_s"],
                                       abs_diff=fl(abs(c[kk] - F(r[f"{kk}_s"])), 9))
    out["registered_path_cost_comparison"] = rp
    chk["C_registered_path_costs_match_to_1ms"] = all(x["abs_diff"] <= 1e-3 for x in rp.values())

    # ------------------------------------------------------------------ D. caps rule and c*
    total_pubs = sum(len(J[n]["pubs"]) for n in names)
    total_shots = sum(int(p["shots"]) for n in names for p in J[n]["pubs"])
    safety = F(reg["constants"]["caps_safety_s"])
    target_sum = limit - safety                                      # 470 s
    o_p = models["pess"]["overhead"]                                  # 5 s per PUB
    c_star = (target_sum - o_p * total_pubs) / total_shots           # exact
    caps_rule = {n: math.floor(o_p * len(J[n]["pubs"]) + sum(int(p["shots"]) for p in J[n]["pubs"]) * c_star) for n in names}
    out["caps_rule"] = dict(total_pubs=total_pubs, total_shots=total_shots, target_sum_s=fl(target_sum),
                            c_star_exact=f"{c_star.numerator}/{c_star.denominator} s", c_star_ms=fl(c_star * 1000, 12),
                            registered_c_star_ms=reg["budget"]["c_star_ms"],
                            caps_from_rule=caps_rule, caps_registered={n: int(caps[n]) for n in names},
                            sum_caps_from_rule=sum(caps_rule.values()))
    chk["D_caps_equal_caps_rule"] = all(caps_rule[n] == caps[n] for n in names)
    chk["D_registered_c_star_matches"] = abs(float(c_star * 1000) - float(reg["budget"]["c_star_ms"])) < 1e-12
    chk["D_sum_caps_le_limit_minus_safety"] = sum(caps.values()) <= target_sum

    # ------------------------------------------------------------------ E. per-shot break-even
    structures = {"2s_per_job": (Fr(2), "per_job"), "5s_per_job": (Fr(5), "per_job"),
                  "2s_per_pub": (Fr(2), "per_pub"), "5s_per_pub": (Fr(5), "per_pub")}
    be_job = {}
    for n in names:
        j = J[n]
        S = sum(int(p["shots"]) for p in j["pubs"])
        be_job[n] = {}
        for s, (o, mode) in structures.items():
            n_sub = 1 if mode == "per_job" else len(j["pubs"])
            be_job[n][s] = (caps[n] - o * n_sub) / S
        be_job[n]["all_inclusive_no_overhead"] = caps[n] / S
    be_bind = {s: min(be_job[n][s] for n in names) for s in be_job[names[0]]}
    be_bind_job = {s: min(names, key=lambda n: be_job[n][s]) for s in be_job[names[0]]}
    be_path = {}
    for p in my_paths:
        k = "->".join(p)
        S = sum(int(q["shots"]) for n in p for q in J[n]["pubs"])
        be_path[k] = {}
        for s, (o, mode) in structures.items():
            n_sub = len(p) if mode == "per_job" else sum(len(J[n]["pubs"]) for n in p)
            be_path[k][s] = (limit - o * n_sub) / S
    # multipliers on the R5 per-shot cost (rep_delay + duration) at which each job's per-PUB cost reaches its cap
    mult = {}
    for n in names:
        j = J[n]
        mult[n] = {}
        for v in ("base", "pess"):
            var = sum(int(p["shots"]) * pub_shot_cost(p, v) for p in j["pubs"])
            mult[n][f"{v}_per_pub"] = (caps[n] - models[v]["overhead"] * len(j["pubs"])) / var
            mult[n][f"{v}_per_job"] = (caps[n] - models[v]["overhead"]) / var
    out["break_even"] = dict(
        definition="per-shot cost c (s) at which n_sub x overhead + shots x c = cap (job) or = 480 s (path, no caps); "
                   "a real per-shot cost above the job value means max_execution_time cuts that job -> no conclusion",
        per_job_ms={n: {s: fl(x * 1000, 6) for s, x in d.items()} for n, d in be_job.items()},
        binding_ms={s: fl(x * 1000, 6) for s, x in be_bind.items()}, binding_job=be_bind_job,
        per_path_limit_ms={k: {s: fl(x * 1000, 6) for s, x in d.items()} for k, d in be_path.items()},
        registered_c_star_ms=reg["budget"]["c_star_ms"],
        effective_minus_registered_c_star_ms=fl((be_bind["5s_per_pub"] - c_star) * 1000, 6),
        r5_model_per_shot_ms=dict(base_hdirect=fl((models["base"]["rep"] + dur["target"]["base"]) * 1000, 6),
                                  pess_hdirect=fl((models["pess"]["rep"] + dur["target"]["pess"]) * 1000, 6),
                                  base_cal=fl((models["base"]["rep"] + dur["cal"]["base"]) * 1000, 6),
                                  pess_cal=fl((models["pess"]["rep"] + dur["cal"]["pess"]) * 1000, 6)),
        multiplier_on_r5_per_shot_cost_to_reach_cap={n: {k: fl(x, 4) for k, x in d.items()} for n, d in mult.items()},
        r5_package_recorded_ms=[1.03, 1.28],
        r5_package_note="research/r5_context/RESULTS.md section 2: seconds per shot implied by the earlier package's job "
                        "table (source unknown); used by H-D6 as the comparison range for break-even values")
    # R5-recorded per-shot values against the caps (both readings: per-shot + overhead, and all-inclusive)
    r5rec = {}
    for c_ms in (Fr(103, 100), Fr(128, 100)):
        c = c_ms / 1000
        for n in names:
            S = sum(int(p["shots"]) for p in J[n]["pubs"])
            for s, (o, mode) in structures.items():
                n_sub = 1 if mode == "per_job" else len(J[n]["pubs"])
                u = o * n_sub + S * c
                r5rec[f"{n}@{float(c_ms)}ms:{s}"] = dict(usage_s=fl(u, 4), cap_s=int(caps[n]), cut=bool(u > caps[n]))
            u = S * c
            r5rec[f"{n}@{float(c_ms)}ms:all_inclusive"] = dict(usage_s=fl(u, 4), cap_s=int(caps[n]), cut=bool(u > caps[n]))
    out["r5_recorded_range_vs_caps"] = r5rec
    chk["E_campaign_jobs_not_cut_at_r5_recorded_range"] = not any(v["cut"] for v in r5rec.values())

    # ------------------------------------------------------------------ F. rolling cap before Job B
    rc = reg["budget"]["rolling_cap"]
    margin = F(rc["margin_s"])
    chk["F_rolling_margin_is_5"] = margin == 5 and F(reg["constants"]["rolling_cap_margin_s"]) == 5
    # registered sentence: before B, cap_B' = min(cap_B, floor(limit - U_A - margin)); U_A > cap_A + margin -> no B.
    # every allowed path with >= 2 jobs: check the second job (generic over the graph)
    roll = {}
    for p in my_paths:
        if len(p) < 2:
            continue
        first, nxt = p[0], p[1]
        worst, worst_u, worst_with_tol = Fr(0), None, Fr(0)
        stop_threshold = caps[first] + margin
        # dense grid of measured U_A in steps of 1 ms up to 200 s (reported usage is a non-negative real)
        for k in range(0, 200001):
            u = Fr(k, 1000)
            if u > stop_threshold:
                tot = u                                   # B not submitted
            else:
                cap_n = min(caps[nxt], Fr(math.floor(limit - u - margin)))
                cap_n = max(cap_n, Fr(0))
                tot = u + cap_n
            if u <= stop_threshold and tot > worst:
                worst, worst_u = tot, u
            if u <= stop_threshold:
                worst_with_tol = max(worst_with_tol, tot + margin)
        roll["->".join(p)] = dict(stop_if_U_first_gt_s=fl(stop_threshold), worst_total_honoured_s=fl(worst),
                                  at_U_first_s=fl(worst_u), worst_total_if_next_overruns_by_margin_s=fl(worst_with_tol),
                                  le_480=bool(worst <= limit), le_480_with_overrun_tolerance=bool(worst_with_tol <= limit))
    out["rolling_cap"] = roll
    chk["F_rolling_worst_total_le_480"] = all(v["le_480"] for v in roll.values())
    out["notes"].append("rolling-cap worst totals assume the platform honours max_execution_time (registered assumption; "
                        "the 'cap not honoured' rule only stops the NEXT job)")

    # ------------------------------------------------------------------ G. calibration pre-job (outside the campaign)
    pre = reg["calibration_prejob"]
    pb = pre["budget"]
    pre_pubs = pre["pubs"]
    pre_cap = F(pb["cap_s"])
    # duration type: KF0 is a KF-type circuit (330 CZ, H-direct length); CALZ/CALT/CALZXT are 8-cycle CAL-type
    # circuits.  The registration gives role "prejob" (no duration entry): mapping by circuit type is my assumption,
    # cross-checked by h4_duration.py; a fully pessimistic bound uses the H-direct duration for all four.
    pre_type = {p["id"]: ("kf" if p["id"].startswith("KF") else "cal") for p in pre_pubs}
    chk["G_prejob_role_has_no_registered_duration"] = all(p["role"] not in dur for p in pre_pubs)
    pre_cost = {}
    for v in ("base", "pess"):
        per_pub = {p["id"]: models[v]["overhead"] + int(p["shots"]) * (models[v]["rep"] + dur[pre_type[p["id"]]][v])
                   for p in pre_pubs}
        var = sum(int(p["shots"]) * (models[v]["rep"] + dur[pre_type[p["id"]]][v]) for p in pre_pubs)
        pre_cost[v] = dict(per_pub={k: fl(x, 7) for k, x in per_pub.items()}, per_pub_total=sum(per_pub.values()),
                           per_job_total=models[v]["overhead"] + var)
        allhd = sum(int(p["shots"]) * (models[v]["rep"] + dur["kf"][v]) for p in pre_pubs)
        pre_cost[v]["per_pub_total_all_hdirect_duration"] = models[v]["overhead"] * len(pre_pubs) + allhd
    pre_shots = sum(int(p["shots"]) for p in pre_pubs)
    out["prejob"] = dict(
        n_pubs=len(pre_pubs), shots=pre_shots, cap_s=fl(pre_cap), overrun_margin_s=pb["overrun_margin_s"],
        duration_type_assumed=pre_type,
        cost_s={v: dict(per_pub=c["per_pub"], per_pub_total=fl(c["per_pub_total"], 7), per_job_total=fl(c["per_job_total"], 7),
                        per_pub_total_all_hdirect_duration=fl(c["per_pub_total_all_hdirect_duration"], 7))
                for v, c in pre_cost.items()},
        cost_over_cap={v: fl(c["per_pub_total"] / pre_cap, 5) for v, c in pre_cost.items()},
        break_even_ms={s: fl((pre_cap - o * (1 if mode == "per_job" else len(pre_pubs))) / pre_shots * 1000, 6)
                       for s, (o, mode) in structures.items()},
        break_even_all_inclusive_ms=fl(pre_cap / pre_shots * 1000, 6))
    pre_be = {s: (pre_cap - o * (1 if mode == "per_job" else len(pre_pubs))) / pre_shots for s, (o, mode) in structures.items()}
    rr = {}
    for c_ms in (Fr(103, 100), Fr(128, 100)):
        c = c_ms / 1000
        for s, (o, mode) in structures.items():
            n_sub = 1 if mode == "per_job" else len(pre_pubs)
            u = o * n_sub + pre_shots * c
            rr[f"PRE@{float(c_ms)}ms:{s}"] = dict(usage_s=fl(u, 4), cap_s=fl(pre_cap), cut=bool(u > pre_cap))
    out["prejob"]["r5_recorded_range_vs_cap"] = rr
    out["prejob"]["pess_per_pub_break_even_in_r5_recorded_range"] = bool(
        Fr(103, 100000) <= pre_be["5s_per_pub"] <= Fr(128, 100000))
    # registered pre-job numbers vs mine
    regc = pb["cost_s"]
    pd = {}
    for v in ("base", "pess"):
        for k in ("per_pub_total", "per_job_total"):
            pd[f"{v}:{k}"] = dict(mine=fl(pre_cost[v][k], 7), registered=regc[v][k],
                                  abs_diff=fl(abs(pre_cost[v][k] - F(regc[v][k])), 12))
        for pid, x in regc[v]["per_pub"].items():
            pd[f"{v}:{pid}"] = dict(mine=pre_cost[v]["per_pub"][pid], registered=x,
                                    abs_diff=abs(pre_cost[v]["per_pub"][pid] - x))
    out["prejob"]["registered_comparison"] = pd
    chk["G_prejob_registered_costs_match"] = all(x["abs_diff"] <= 1e-6 for x in pd.values())
    chk["G_prejob_cost_le_cap_all_variants"] = all(
        pre_cost[v][k] <= pre_cap for v in ("base", "pess") for k in ("per_pub_total", "per_job_total",
                                                                       "per_pub_total_all_hdirect_duration"))
    chk["G_prejob_outside_480"] = "NOT against the campaign" in pb.get("counted", "")
    # allowance arithmetic (600 s / 28-day rolling Open Plan)
    al = reg["budget"]["allowance_600s"]
    camp_caps = sum(caps.values())
    need_before_pre = pre_cap + camp_caps + safety
    need_before_A = camp_caps + safety
    probes = sum(F(x) for x in al["probes_s"].values())
    worst_chain = (pre_cap + F(pb["overrun_margin_s"])) + max(v["worst_total_honoured_s"] for v in roll.values())
    worst_chain_tol = (pre_cap + F(pb["overrun_margin_s"])) + max(F(v["worst_total_if_next_overruns_by_margin_s"]) for v in roll.values())
    out["allowance"] = dict(
        limit_s=al["limit_s"], need_before_prejob_s=fl(need_before_pre), registered_before_prejob_s=pb["remaining_needed_before_prejob_s"],
        need_before_A_s=fl(need_before_A), registered_before_A_s=pb["remaining_needed_after_prejob_s"],
        probes_listed_s=fl(probes), total_with_probes_s=fl(need_before_pre + probes), registered_total_worst_s=al["total_worst_s"],
        worst_honoured_chain_PRE_A_B_s=fl(worst_chain), worst_chain_with_B_overrun_tolerance_s=fl(worst_chain_tol),
        dead_zone_note=("remaining in [509, 514) s before the pre-job + a pre-job usage in (remaining-479, 35] s -> the "
                        "before-A rule (>= 479 s) stops the campaign; safe side (no campaign), no overspend"))
    chk["G_allowance_arithmetic_matches"] = (need_before_pre == F(pb["remaining_needed_before_prejob_s"])
                                             and need_before_A == F(pb["remaining_needed_after_prejob_s"])
                                             and need_before_pre == F(al["total_without_probes_s"])
                                             and abs(need_before_pre + probes - F(al["total_worst_s"])) < Fr(1, 10**9))
    chk["G_allowance_within_600"] = need_before_pre + probes <= F(al["limit_s"]) and worst_chain_tol <= F(al["limit_s"])
    out["cap_sum_if_prejob_were_counted_in_480_s"] = fl(pre_cap + worst_cap_sum)

    # ------------------------------------------------------------------ H. cut job -> no conclusion (registered text)
    nc = reg["outcome_table"]["campaign"]["no-conclusion"]
    chk["H_outcome_table_cut_is_no_conclusion"] = "job cut by max_execution_time" in nc
    chk["H_gate_stops_on_incomplete"] = any("incomplete" in r for r in reg["gate"]["rules"])
    chk["H_jobB_invalid_on_incomplete"] = any("incomplete" in r for r in reg["job_b_validity"]["rules"])
    chk["H_per_target_not_analyzed_on_cut"] = any("cut" in r for r in reg["outcome_table"]["per_target"])
    chk["H_prejob_integrity_and_cap_rules"] = ("P5_CAP_NOT_HONOURED" in pre["reasons_do_not_start"]
                                               and any(r.startswith("P0") for r in pre["reasons_do_not_start"]))

    out["all_checks_true"] = all(chk.values())
    out["failed_checks"] = sorted(k for k, v in chk.items() if not v)
    # end-of-run re-hash (the file must not change during the run)
    out["registration_sha256_end"] = sha256_bytes(open(path, "rb").read())
    os.makedirs(os.path.join(HERE, "out"), exist_ok=True)
    with open(os.path.join(HERE, "out", "h4_budget.json"), "w") as fh:
        json.dump(out, fh, indent=1, sort_keys=True)
    # console summary
    print("registration", sha, "(end", out["registration_sha256_end"] + ")")
    print("allowed paths", out["allowed_paths"], "cap sums", out["cap_sums_s"], "worst", out["worst_cap_sum_s"])
    for k, c in out["path_costs_s"].items():
        print("path", k, c)
    print("c*", out["caps_rule"]["c_star_ms"], "ms; caps rule", caps_rule, "registered", {n: int(caps[n]) for n in names})
    print("break-even binding (ms)", out["break_even"]["binding_ms"], out["break_even"]["binding_job"])
    print("rolling", roll)
    print("prejob", json.dumps(out["prejob"]["cost_s"]), "break-even", out["prejob"]["break_even_ms"])
    print("allowance", out["allowance"])
    print("checks:", sum(chk.values()), "/", len(chk), "true; failed:", out["failed_checks"])


if __name__ == "__main__":
    main(sys.argv)
