"""budget_v44.py -- budget rules of the hardware chain R for a v4.x registration (H-D7 items 1-2; V-eval4 condition C5;
H-D8a / v4.3.1 defense-in-depth H4-F1).

v4.4 (defect A1, qiskit-ibm-runtime >= 0.52, Option (a) SHOT UNIFICATION): every registered job (P1, P1b, P2, PRE, A, B) uses
ONE shot count for all its PUBs (1 IBM job per registered job; `uniform_shots` fails closed otherwise).  Registered shots:
P1 3 x 1,024 (cap 21 s), P1b 1 x 2,048 (cap 10 s), P2 1 x 16,384 (cap 3 s, reserve 14 s), PRE 7 x 2,048 = 14,336 (KF0, CALZ,
CALT, CALZXT + the probes PRE_Q23, PRE_CPOR, PRE_ZZ; cap 57 s), A 7 x 8,192 = 57,344, B 17 x 8,192 = 139,264 (24 campaign PUBs,
196,608 shots).  `design()` implements the cap formula c* = (480 - 10 - sum reserve(P1, P1b, P2, PRE) - 5 * 24) / 196,608,
cap_j = floor(5 n_PUB_j + shots_j c*) (j = A, B).  The 1.5 ms per shot target of v4.3.2 is ALGEBRAICALLY impossible for 196,608
campaign shots plus the R5-R7 pre-job inside 480 s, so the v4.4 acceptance test is: worst-path cap sum <= 480 s, worst-path
reserve sum <= 480 s, c* >= 1.20 ms per shot and break-even (pessimistic, 5 s per PUB) >= 1.20 ms per shot for every job but P2.

DECISION-PATH CODE of chain R (pinned in the registration, and listed in RUN_FILES.sha256).
Standard library only.  Nothing here submits anything, reads a key or needs credentials.

Every number comes from the REGISTRATION (never hard-coded):
  v4.2+ shape (PART caps fragment merged as campaign["budget"]): limit_s, allowance_s, tolerance_s, p2_tolerance_s,
       caps {P1, P1b, P2, PRE, A, B}, reserves, capB_min_s, jobs {name: {max_execution_time_s, reserve_s,
       counted_in_480, optional, continue_bound_s, n_pubs, shots, r5_cost_s}}, order, models, durations_us(_by_id)
  v4.1 shape (campaign_v4_1.json): budget.limit_s, rolling_cap.margin_s, allowance_600s.rules (509 / 479 s), the
       pre-job outside the 480 s (calibration_prejob.budget), probes not registered.
Rules (v4.2+ = PART caps rules U1, U2, H, W; identical decisions to caps/budget_rules_v42.py on all finite in-cap
inputs, plus v4.3.1 H4-F1 direct post-hoc defense-in-depth):
  U1  a usage value is valid iff int/float, not bool, finite, >= 0.  Missing / None / NaN / inf / negative / text is
      never used as a number: it COUNTS as max(submitted cap, reserve) + tolerance (the conservative reading of "treat
      missing usage as the cap", C5) and the cap honour is 'unverified'.  PRE -> DO_NOT_START (P5_USAGE_NOT_REPORTED);
      P2 -> DO_NOT_START (P2_USAGE_NOT_REPORTED).
  U2  valid usage > min(submitted cap, registered cap) + tolerance (P2: > min(submitted, registered) + p2 tolerance, or
      P2 not cut) -> stop the attempt; invalid submitted_cap or submitted_cap > registered cap -> fail closed
      (honoured=False, after -> SUBMITTED_CAP_INVALID / SUBMITTED_CAP_ABOVE_REGISTERED, before -> submit=False).
  H   hard 480 s budget with window accounting S_L (earlier attempts of this registration inside the rolling window
      included); B gets the rolled cap min(cap_B, floor(480 - S_L - tol)) and is refused below capB_min_s.
  W   600 s allowance: R = min(reported remaining, R_start - counted usage since R_start); need own + tol + sum over
      the later declared jobs of (reserve + tol).
"""
from __future__ import annotations

import math

FORMAT = "r6-chain-budget-v44/1"


class BudgetError(ValueError):
    pass


def valid_number(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) and x >= 0


def _num(x, what):
    if not valid_number(x):
        raise BudgetError(f"registration value {what} is not a finite non-negative number: {x!r}")
    return float(x)


# ============================================================================================ registration -> rules
def rules(campaign):
    """Parse the budget of a v4.x registration.  Returns dict(mode, limit, allowance, tol, jobs, order, capB_min)."""
    b = campaign.get("budget")
    if not isinstance(b, dict):
        raise BudgetError("registration has no budget block")
    if isinstance(b.get("caps"), dict) and "PRE" in b["caps"] and isinstance(b.get("jobs"), dict):
        return _rules_v42(campaign, b)
    if isinstance(b.get("allowance_600s"), dict) and campaign.get("calibration_prejob"):
        return _rules_v41(campaign, b)
    raise BudgetError("budget block is neither the v4.2 shape (caps incl. PRE + jobs) nor the v4.1 shape")


def _rules_v42(campaign, b):
    limit = _num(b.get("limit_s"), "budget.limit_s")
    allowance = _num(b.get("allowance_s"), "budget.allowance_s")
    tol = _num(b.get("tolerance_s"), "budget.tolerance_s")
    p2tol = _num(b.get("p2_tolerance_s", tol), "budget.p2_tolerance_s")
    jobs = {}
    for name, j in b["jobs"].items():
        cap = int(_num(j.get("max_execution_time_s"), f"budget.jobs.{name}.max_execution_time_s"))
        if int(b["caps"].get(name, -1)) != cap:
            raise BudgetError(f"budget.caps.{name} != budget.jobs.{name}.max_execution_time_s")
        res = _num(j.get("reserve_s", cap), f"budget.jobs.{name}.reserve_s")
        cont = _num(j.get("continue_bound_s", cap + tol), f"budget.jobs.{name}.continue_bound_s")
        jtol = cont - cap
        kind = "probe_cap_honour" if abs(jtol - p2tol) < 1e-9 and abs(p2tol - tol) > 1e-9 else \
            ("prejob" if name == "PRE" else ("probe" if name.startswith("P") else "campaign"))
        jobs[name] = dict(name=name, cap_s=cap, reserve_s=res, counted_in_480=bool(j.get("counted_in_480", True)),
                          optional=bool(j.get("optional", False)), cont_s=cont, tol_s=jtol, u1_tol_s=tol, kind=kind,
                          n_pubs=j.get("n_pubs"), shots=j.get("shots"), r5_cost_s=j.get("r5_cost_s"))
    for reg in campaign.get("jobs", []):
        if reg["name"] in jobs and int(reg["max_execution_time_s"]) != jobs[reg["name"]]["cap_s"]:
            raise BudgetError(f"jobs[{reg['name']}].max_execution_time_s differs from budget.caps")
    pre = (campaign.get("calibration_prejob") or {}).get("budget") or {}
    if "PRE" in jobs and pre.get("cap_s") is not None and int(pre["cap_s"]) != jobs["PRE"]["cap_s"]:
        raise BudgetError("calibration_prejob.budget.cap_s differs from budget.caps.PRE")
    order = [str(x).split()[0] for x in b.get("order", [])]
    if sorted(order) != sorted(jobs):
        raise BudgetError("budget.order must list every budget job exactly once")
    capB_min = int(_num(b.get("capB_min_s"), "budget.capB_min_s"))
    return dict(format=FORMAT, mode="v4.2", limit=limit, allowance=allowance, tol=tol, p2tol=p2tol, jobs=jobs,
                order=order, capB_min=capB_min)


def _rules_v41(campaign, b):
    limit = _num(b.get("limit_s"), "budget.limit_s")
    tol = _num((b.get("rolling_cap") or {}).get("margin_s", 5.0), "budget.rolling_cap.margin_s")
    a6 = b["allowance_600s"]
    pre = campaign["calibration_prejob"]["budget"]
    jobs = {"PRE": dict(name="PRE", cap_s=int(pre["cap_s"]), reserve_s=float(pre["cap_s"]), counted_in_480=False,
                        optional=False, cont_s=float(pre["cap_s"]) + float(pre.get("overrun_margin_s", tol)),
                        tol_s=float(pre.get("overrun_margin_s", tol)), u1_tol_s=tol, kind="prejob")}
    for j in campaign["jobs"]:
        c = int(j["max_execution_time_s"])
        jobs[j["name"]] = dict(name=j["name"], cap_s=c, reserve_s=float(c), counted_in_480=True, optional=False,
                               cont_s=c + tol, tol_s=tol, u1_tol_s=tol, kind="campaign")
    return dict(format=FORMAT, mode="v4.1", limit=limit, allowance=_num(a6.get("limit_s", 600.0), "allowance"),
                tol=tol, p2tol=tol, jobs=jobs, order=["PRE", "A", "B"], capB_min=0,
                v41_need=dict(PRE=float(pre["remaining_needed_before_prejob_s"]),
                              A=float(pre["remaining_needed_after_prejob_s"])))


def plan(R, declared_optional=()):
    """Ordered job list of one attempt: every mandatory job + the declared optional ones (registered order)."""
    bad = sorted(set(declared_optional) - {n for n, j in R["jobs"].items() if j["optional"]})
    if bad:
        raise BudgetError(f"not optional / not registered: {bad}")
    return [R["jobs"][n] for n in R["order"] if (not R["jobs"][n]["optional"]) or n in set(declared_optional)]


# ============================================================================================ U1 / U2
def counted_usage(job, submitted_cap, usage):
    """U1.  Returns (counted seconds, reported?)."""
    if not valid_number(submitted_cap):
        raise BudgetError(f"submitted_cap is not a finite non-negative number: {submitted_cap!r}")
    if valid_number(usage):
        return float(usage), True
    return float(max(float(submitted_cap), job["reserve_s"])) + job.get("u1_tol_s", job["tol_s"]), False


def honoured(job, submitted_cap, usage, cut=None):
    """U2: True / False / None (unverified).  P2 (cap-honour probe) also needs cut is True.
    v4.3.1 (H4-F1): rejects invalid submitted_cap and submitted_cap > registered cap (False), and clamps the
    cap-not-honoured threshold to min(submitted_cap, registered_cap) + tol."""
    if not valid_number(submitted_cap):
        return False
    reg_cap = float(job["cap_s"])
    if float(submitted_cap) > reg_cap:
        return False
    if not valid_number(usage):
        return None
    eff_cap = min(float(submitted_cap), reg_cap)
    ok = usage <= eff_cap + job["tol_s"]
    if job["kind"] == "probe_cap_honour":
        if cut is None:
            return None if ok else False
        return bool(ok and cut)
    return bool(ok)


def after(R, name, submitted_cap, usage, cut=None):
    """'continue' or the registered stop reason after job `name` finished (usage = reported seconds or None).
    v4.3.1 (H4-F1): rejects invalid submitted_cap (SUBMITTED_CAP_INVALID) and submitted_cap > registered cap
    (SUBMITTED_CAP_ABOVE_REGISTERED) directly, in addition to clamping the U2 threshold."""
    job = R["jobs"][name]
    if not valid_number(submitted_cap):
        return "SUBMITTED_CAP_INVALID"
    if float(submitted_cap) > float(job["cap_s"]):
        return "SUBMITTED_CAP_ABOVE_REGISTERED"
    if name == "PRE" and not valid_number(usage):
        return "P5_USAGE_NOT_REPORTED"
    if job["kind"] == "probe_cap_honour" and not valid_number(usage):
        return "P2_USAGE_NOT_REPORTED"
    h = honoured(job, submitted_cap, usage, cut)
    if h is False:
        return "P2_F12_CAP_NOT_HONOURED" if job["kind"] == "probe_cap_honour" else \
            ("P5_CAP_NOT_HONOURED" if name == "PRE" else "CAP_NOT_HONOURED")
    return "continue"


# ============================================================================================ H / W before a job
def before(R, the_plan, name, executed, prior_S_L, R_start, R_reported):
    """Decision before job `name` of the attempt.  executed = [(name, submitted cap, usage or None)] of THIS attempt so
    far (in order); prior_S_L = counted usage of earlier attempts of this registration inside the rolling window.
    Returns dict(submit, cap_s, reason, R, S_L, need_s)."""
    names = [j["name"] for j in the_plan]
    if name not in names:
        return dict(submit=False, cap_s=None, reason="JOB_NOT_IN_DECLARED_PLAN")
    idx = names.index(name)
    done = [e[0] for e in executed]
    if done != names[:len(done)] or len(done) != idx:
        return dict(submit=False, cap_s=None, reason="OUT_OF_ORDER")
    for n, c, _u in executed:
        if not valid_number(c):
            return dict(submit=False, cap_s=None, reason="SUBMITTED_CAP_INVALID")
        if float(c) > float(R["jobs"][n]["cap_s"]):
            return dict(submit=False, cap_s=None, reason="SUBMITTED_CAP_ABOVE_REGISTERED")
    job, later = the_plan[idx], the_plan[idx + 1:]
    cnt = [counted_usage(R["jobs"][n], c, u)[0] for n, c, u in executed]
    if not valid_number(R_reported) or not valid_number(R_start) or not valid_number(prior_S_L):
        return dict(submit=False, cap_s=None, reason="REMAINING_NOT_GIVEN")
    Rv = min(float(R_reported), float(R_start) - sum(cnt))
    cap = int(job["cap_s"])
    tol = R["tol"]
    S_L = float(prior_S_L) + sum(c for (n, _, _), c in zip(executed, cnt) if R["jobs"][n]["counted_in_480"])
    if not valid_number(S_L):
        return dict(submit=False, cap_s=None, reason="SUBMITTED_CAP_INVALID")
    if R["mode"] == "v4.1":
        return _before_v41(R, name, job, executed, cnt, Rv, S_L)
    if job["counted_in_480"]:
        if name == "B":
            cap = int(min(cap, math.floor(R["limit"] - S_L - tol)))
            if cap < R["capB_min"]:
                return dict(submit=False, cap_s=cap, reason="B_CAP_BELOW_MIN", R=Rv, S_L=S_L)
        else:
            need_cont = job["cont_s"] + sum(k["cont_s"] for k in later if k["counted_in_480"] and k["name"] != "B") \
                + R["capB_min"] + tol
            if S_L + need_cont > R["limit"] + 1e-9 or S_L + job["reserve_s"] + tol > R["limit"] + 1e-9:
                return dict(submit=False, cap_s=cap, reason="HARD_BUDGET", R=Rv, S_L=S_L)
    own = cap if name == "B" else job["reserve_s"]
    need = own + tol + sum(k["reserve_s"] + tol for k in later)
    if Rv < need - 1e-9:
        return dict(submit=False, cap_s=cap, reason="ALLOWANCE", R=Rv, S_L=S_L, need_s=need)
    return dict(submit=True, cap_s=cap, reason="OK", R=Rv, S_L=S_L, need_s=need)


def _before_v41(R, name, job, executed, cnt, Rv, S_L):
    tol = R["tol"]
    if name in ("PRE", "A"):
        need = R["v41_need"][name]
        if Rv < need - 1e-9:
            return dict(submit=False, cap_s=job["cap_s"], reason="ALLOWANCE", R=Rv, S_L=S_L, need_s=need)
        return dict(submit=True, cap_s=job["cap_s"], reason="OK", R=Rv, S_L=S_L, need_s=need)
    if name == "B":
        uA = [c for (n, _, _), c in zip(executed, cnt) if n == "A"]
        if not uA:
            return dict(submit=False, cap_s=None, reason="OUT_OF_ORDER")
        cap = int(min(job["cap_s"], math.floor(R["limit"] - S_L - tol)))
        if Rv < cap + tol - 1e-9:
            return dict(submit=False, cap_s=cap, reason="ALLOWANCE", R=Rv, S_L=S_L, need_s=cap + tol)
        return dict(submit=cap > 0, cap_s=cap, reason="OK" if cap > 0 else "B_CAP_BELOW_MIN", R=Rv, S_L=S_L)
    return dict(submit=False, cap_s=None, reason="JOB_NOT_IN_DECLARED_PLAN")


def min_remaining_table(R, the_plan):
    """Smallest remaining allowance before each job of a declared plan (rule W with full caps)."""
    out = {}
    for i, j in enumerate(the_plan):
        own = j["cap_s"] if j["name"] == "B" else j["reserve_s"]
        out[j["name"]] = own + R["tol"] + sum(k["reserve_s"] + R["tol"] for k in the_plan[i + 1:])
    return out


# ============================================================================================ derived operator limits
def _durations(campaign):
    b = campaign["budget"]
    return b.get("durations_us", {}), b.get("durations_us_by_id", {}), b.get("models", {})


def job_pub_list(campaign, name):
    """[(id, role, shots)] of a registered job (A, B from jobs; PRE from calibration_prejob)."""
    if name == "PRE":
        return [(p["id"], "prejob", int(p["shots"])) for p in campaign["calibration_prejob"]["pubs"]]
    for j in campaign["jobs"]:
        if j["name"] == name:
            return [(p["id"], p["role"], int(p["shots"])) for p in j["pubs"]]
    raise BudgetError(f"no registered PUB list for {name}")


def _dur_us(campaign, cid, role, variant):
    by_role, by_id, _ = _durations(campaign)
    if cid in by_id:
        return float(by_id[cid][variant])
    if role in by_role:
        return float(by_role[role][variant])
    raise BudgetError(f"no registered duration for {cid} ({role})")


def pess_per_pub_cost(campaign, name):
    _, _, models = _durations(campaign)
    m = models["pess"]
    pubs = job_pub_list(campaign, name)
    return len(pubs) * float(m["overhead_s"]) + sum(s * (float(m["rep_delay_s"]) + 1e-6 * _dur_us(campaign, c, r, "pess"))
                                                    for c, r, s in pubs)


def rep_delay_max_s(campaign, R=None):
    """Largest rep_delay at which every campaign job (PRE, A, B) still fits its cap under the pessimistic overhead
    (5 s per PUB): min_j [(cap_j - overhead * n_pub_j) / shots_j - mean pessimistic duration_j].  Above it the
    registered caps would cut the jobs -> do not start (operator stop rule; blocks only)."""
    R = R or rules(campaign)
    _, _, models = _durations(campaign)
    ov = float(models["pess"]["overhead_s"])
    rows = {}
    for name in ("PRE", "A", "B"):
        pubs = job_pub_list(campaign, name)
        shots = sum(s for _, _, s in pubs)
        mean_d = sum(s * _dur_us(campaign, c, r, "pess") for c, r, s in pubs) / shots * 1e-6
        rows[name] = (R["jobs"][name]["cap_s"] - ov * len(pubs)) / shots - mean_d
    k = min(rows, key=rows.get)
    return dict(max_s=rows[k], binding_job=k, per_job_s=rows)


def f9_ratio_max(campaign, R=None):
    """Largest measured/predicted usage ratio of probe P1 at which PRE, A and B are still predicted inside their caps:
    min_j cap_j / pessimistic per-PUB R5 cost_j.  A larger P1 ratio -> do not start (operator stop rule; blocks only)."""
    R = R or rules(campaign)
    rows = {n: R["jobs"][n]["cap_s"] / pess_per_pub_cost(campaign, n) for n in ("PRE", "A", "B")}
    k = min(rows, key=rows.get)
    return dict(max_ratio=rows[k], binding_job=k, per_job=rows)


# ============================================================================================ v4.4 shot unification + design
OVERHEAD_PESS_S = 5.0
C_STAR_MIN_MS = 1.20
BREAK_EVEN_MIN_MS = 1.20
PROBE_BREAK_EVEN_MS = 1.50          # cap rule of PRE / P1: smallest integer cap with break-even >= 1.5 ms per shot


def uniform_shots(campaign):
    """Fail-closed check of the v4.4 shot rule (qiskit-ibm-runtime >= 0.52 refuses per-PUB shots inside one job): every
    registered job (A, B, PRE and the probe jobs of operator_chain.settings.probe_jobs) has ONE shot count over all its PUBs.
    Returns {job: shots_per_pub}; raises BudgetError on any mixed job."""
    out = {}
    pubs = {j["name"]: [int(p["shots"]) for p in j["pubs"]] for j in campaign["jobs"]}
    pubs["PRE"] = [int(p["shots"]) for p in campaign["calibration_prejob"]["pubs"]]
    pj = ((campaign.get("operator_chain") or {}).get("settings") or {}).get("probe_jobs") or {}
    for name, lst in pj.items():
        pubs[name] = [int(sh) for _, sh in lst]
    for name, lst in sorted(pubs.items()):
        if not lst or len(set(lst)) != 1 or lst[0] <= 0:
            raise BudgetError(f"job {name}: PUB shots {lst} are not one positive shot count (>= 0.52 needs uniform shots)")
        out[name] = lst[0]
    return out


def break_even_ms(cap_s, n_pubs, shots_total, overhead_s=OVERHEAD_PESS_S):
    """per-shot cost at which the pessimistic 5 s per PUB overhead plus the shots exactly fill the cap (ms per shot)."""
    return 1e3 * (float(cap_s) - overhead_s * n_pubs) / float(shots_total)


def design(n_pubs, shots_per_pub, caps_fixed, reserves_fixed, limit_s=480.0, safety_s=10.0, overhead_s=OVERHEAD_PESS_S):
    """Cap formula of v4.4.  n_pubs / shots_per_pub: {job: ...} for A and B; caps_fixed / reserves_fixed: P1, P1b, P2, PRE.
    Returns dict(c_star_s_per_shot, c_star_ms, caps, reserves, worst_cap_sum, worst_reserve_sum, break_even_ms, ok)."""
    shots_AB = {j: n_pubs[j] * shots_per_pub[j] for j in ("A", "B")}
    n_camp = n_pubs["A"] + n_pubs["B"]
    total = shots_AB["A"] + shots_AB["B"]
    c = (limit_s - safety_s - sum(reserves_fixed[j] for j in ("P1", "P1b", "P2", "PRE")) - overhead_s * n_camp) / total
    caps = dict(caps_fixed)
    for j in ("A", "B"):
        caps[j] = int(math.floor(overhead_s * n_pubs[j] + shots_AB[j] * c))
    reserves = dict(reserves_fixed, A=caps["A"], B=caps["B"])
    return dict(c_star_s_per_shot=c, c_star_ms=1e3 * c, caps=caps, reserves=reserves,
                worst_cap_sum=sum(caps.values()), worst_reserve_sum=sum(reserves.values()), shots_AB=shots_AB)


def summary(campaign, R=None):
    """v4.4 acceptance numbers of a registration: uniform shots, cap / reserve sums, c*, per-job break-even.
    ok iff uniform shots, worst-path cap sum <= limit, worst-path reserve sum <= limit, c* >= 1.20 ms and every non-P2
    job's pessimistic break-even >= 1.20 ms per shot."""
    R = R or rules(campaign)
    us = uniform_shots(campaign)
    b = campaign["budget"]
    caps = {n: j["cap_s"] for n, j in R["jobs"].items()}
    reserves = {n: j["reserve_s"] for n, j in R["jobs"].items()}
    counted = [n for n, j in R["jobs"].items() if j["counted_in_480"]]
    pre_counted = R["jobs"]["PRE"]["counted_in_480"]
    cap_sum = sum(caps[n] for n in counted)
    res_sum = sum(reserves[n] for n in counted)
    n_pub = {n: len(job_pub_list(campaign, n)) for n in ("PRE", "A", "B")}
    shots = {n: sum(s for _, _, s in job_pub_list(campaign, n)) for n in ("PRE", "A", "B")}
    be = {}
    for n in ("PRE", "A", "B"):
        be[n] = break_even_ms(caps[n], n_pub[n], shots[n])
    pj = ((campaign.get("operator_chain") or {}).get("settings") or {}).get("probe_jobs") or {}
    for n, lst in pj.items():
        be[n] = break_even_ms(caps[n], len(lst), sum(sh for _, sh in lst))
    c_star = 1e3 * (R["limit"] - b.get("safety_s", 10.0) - sum(reserves[n] for n in counted if n not in ("A", "B"))
                    - OVERHEAD_PESS_S * (n_pub["A"] + n_pub["B"])) / (shots["A"] + shots["B"])
    ok = (cap_sum <= R["limit"] + 1e-9 and res_sum <= R["limit"] + 1e-9 and pre_counted and c_star >= C_STAR_MIN_MS
          and all(v >= BREAK_EVEN_MIN_MS for n, v in be.items() if n != "P2"))
    return dict(ok=bool(ok), uniform_shots_per_pub=us, worst_cap_sum_s=cap_sum, worst_reserve_sum_s=res_sum,
                c_star_ms=c_star, break_even_pess_per_pub_ms=be, n_pubs=n_pub, shots=shots, caps=caps,
                reserves=reserves)
