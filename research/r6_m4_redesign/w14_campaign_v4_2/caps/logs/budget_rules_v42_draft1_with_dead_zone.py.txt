"""budget_rules_v42.py -- DRAFT reference implementation of the v4.2 budget rules (PART caps, decision H-D7 item 2).

NOT pinned, NOT a registration.  It states the rules of out/campaign_v4_2_budget_fragment_DRAFT.json as code so that
c2_sweep.py can test them; the operator chain (PART 1) must implement the same rules and pass the same tests.
Nothing here submits anything to IBM or needs credentials.

Plan: ordered jobs of one attempt, each with name, kind, cap_s (registered max_execution_time), reserve_s, counted_in_480,
pess_per_pub_cost_s.  The probe set is declared before the first QPU job (jobs not declared are not run).

Rules (m = 5 s tolerance, L = 480 s hard budget, rolling 28-day window):
 U1 usage value: valid iff int/float, not bool, finite, >= 0.  Missing / None / NaN / inf / negative / non-numeric
    usage is NOT a number for any rule: it is replaced by the counted value max(cap, reserve) + m (the largest usage
    the cap rule accepts) and the job's cap honour is "unverified".  PRE keeps its registered stricter rule: missing
    usage -> DO_NOT_START (P5_USAGE_NOT_REPORTED).
 U2 cap honour: valid usage > submitted cap + m (P2: > cap + 1 s, F12) -> CAP_NOT_HONOURED: no further QPU job in
    this attempt (before A: DO_NOT_START; after A: B is not submitted, no conclusion).
 H  hard budget (window accounting): S_L = counted usage, inside the current rolling window, of every job of this
    registration that counts against the 480 s (S: probes, PRE, A, B; P: PRE, A, B), earlier attempts included.
    room_j = floor(L - S_L - m - sum reserve of the later declared jobs that count against L).
    j != B: submit only if room_j >= reserve_j (caps of probes, PRE and A are never lowered);
    j == B: cap_B' = min(cap_B, room_B); submit only if cap_B' >= ceil(pessimistic per-PUB cost of B).
 W  600 s allowance: R_j = min(reported remaining allowance, R_start - sum counted usage since R_start was read);
    a missing / invalid reported value -> refuse.  Submit only if R_j >= (cap'_j or reserve_j) + m +
    sum over later declared jobs of (reserve_k + m).
"""
import math

TOL_S = 5.0
P2_TOL_S = 1.0
LIMIT_S = 480.0


def valid_number(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) and x >= 0


def counted_usage(job, submitted_cap, usage, missing_rule="cap_plus_tol"):
    """U1.  missing_rule 'cap_literal' exists only for the negative control of c2 (unsafe)."""
    if valid_number(usage):
        return float(usage), True
    base = float(max(submitted_cap, job["reserve_s"]))
    return (base if missing_rule == "cap_literal" else base + TOL_S), False


def honoured(job, submitted_cap, usage):
    """U2: True / False / None (unverified)."""
    if not valid_number(usage):
        return None
    tol = P2_TOL_S if job["kind"] == "probe_cap_honour" else TOL_S
    return usage <= submitted_cap + tol


def before_job(plan, idx, executed, prior_L_s, R_start, R_reported, *, rolling=True, need_tol=True,
               missing_rule="cap_plus_tol"):
    """Decision before job plan[idx].  executed = list of (job, submitted_cap, usage) of this attempt so far.
    Returns dict(submit, cap_s, reason).  rolling / need_tol switches exist only for the negative controls."""
    job = plan[idx]
    later = plan[idx + 1:]
    cnt = [counted_usage(j, c, u, missing_rule)[0] for j, c, u in executed]
    if not valid_number(R_reported) or not valid_number(R_start):
        return dict(submit=False, cap_s=None, reason="REMAINING_NOT_GIVEN")
    R = min(float(R_reported), float(R_start) - sum(cnt))
    cap = int(job["cap_s"])
    if job["counted_in_480"]:
        S_L = float(prior_L_s) + sum(c for (j, _, _), c in zip(executed, cnt) if j["counted_in_480"])
        after = sum(k["reserve_s"] for k in later if k["counted_in_480"])
        room = math.floor(LIMIT_S - S_L - TOL_S - after)
        if job["name"] == "B":
            if rolling:
                cap = int(min(cap, room))
            if cap < math.ceil(job["pess_per_pub_cost_s"]):
                return dict(submit=False, cap_s=cap, reason="B_CAP_BELOW_PESS_COST")
        elif room < job["reserve_s"]:
            return dict(submit=False, cap_s=cap, reason="HARD_BUDGET")
    own = cap if job["name"] == "B" else job["reserve_s"]
    need = own + (TOL_S if need_tol else 0.0) + sum(k["reserve_s"] + (TOL_S if need_tol else 0.0) for k in later)
    if not need_tol:
        need += 10.0      # v4.1-style "caps + 10 s safety" (negative control only)
    if R < need:
        return dict(submit=False, cap_s=cap, reason="ALLOWANCE")
    return dict(submit=True, cap_s=cap, reason="OK")


def after_job(job, submitted_cap, usage):
    """Returns 'continue' or the stop reason."""
    if job["name"] == "PRE" and not valid_number(usage):
        return "P5_USAGE_NOT_REPORTED"
    h = honoured(job, submitted_cap, usage)
    if h is False:
        return "P2_F12_CAP_NOT_HONOURED" if job["kind"] == "probe_cap_honour" else "CAP_NOT_HONOURED"
    return "continue"


def run_attempt(plan, usages, prior_L_s, R_start, R_reported_fn=None, **kw):
    """Simulate one attempt.  usages[name] = (reported_usage_or_None, actual_usage).  R_reported_fn(spent_actual) gives
    the reported remaining allowance (default: exact)."""
    executed, actual = [], []
    log = []
    for i, job in enumerate(plan):
        spent = sum(actual)
        Rrep = R_start - spent if R_reported_fn is None else R_reported_fn(spent)
        d = before_job(plan, i, executed, prior_L_s, R_start, Rrep, **kw)
        log.append((job["name"], d["reason"], d["cap_s"]))
        if not d["submit"]:
            return dict(completed=False, stopped_at=job["name"], reason=d["reason"], executed=executed,
                        actual=actual, log=log)
        rep, act = usages[job["name"]]
        executed.append((job, d["cap_s"], rep))
        actual.append(act(d["cap_s"]) if callable(act) else act)
        st = after_job(job, d["cap_s"], rep)
        if st != "continue":
            return dict(completed=False, stopped_at=job["name"], reason=st, executed=executed, actual=actual, log=log)
    return dict(completed=True, stopped_at=None, reason="DONE", executed=executed, actual=actual, log=log)
