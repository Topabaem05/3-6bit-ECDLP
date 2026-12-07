"""budget_rules_v42.py -- DRAFT reference implementation of the v4.2 budget rules (PART caps, decision H-D7 item 2).
Draft 2 (draft 1, kept in logs/budget_rules_v42_draft1_with_dead_zone.py.txt, refused honoured runs in variant S).

NOT pinned, NOT a registration.  It states the rules of out/campaign_v4_2_budget_fragment_DRAFT.json as code so that
c2_sweep.py can test them; the operator chain (PART 1) must implement the same rules and pass the same tests.
Nothing here submits anything to IBM or needs credentials.

Plan: ordered jobs of one attempt (probe set declared and published before the first QPU job; undeclared jobs are not
run).  Per job: name, kind, cap_s (registered max_execution_time), reserve_s = max(cap, ceil(pess per-PUB R5 cost)),
counted_in_480, pess_per_pub_cost_s, cont_s (largest usage after which the attempt may continue: cap + m; P2: cap + 1 s),
plus the registered minimum cap of Job B, capB_min_s.

Rules (m = 5 s, L = 480 s, rolling 28-day window of the IBM instance):
 U1 usage value: valid iff int/float, not bool, finite, >= 0.  Missing / None / NaN / inf / negative / non-numeric usage
    is never used as a number: it is counted as cap + m (the largest usage the cap rule accepts) and the job's cap
    honour is "unverified".  Exceptions (stop instead): PRE -> DO_NOT_START (registered P5_USAGE_NOT_REPORTED);
    P2 -> DO_NOT_START (P2 may legitimately exceed cap + m when caps are not honoured, so cap + m is no bound for it).
 U2 cap honour: valid usage > submitted cap + m (P2: > cap + 1 s or not cut, F12) -> stop: no further QPU job in this
    attempt (before A: DO_NOT_START; after A: B not submitted, no conclusion).
 H  hard budget, window accounting.  S_L = counted usage inside the current rolling window of every job of this
    registration that counts against the 480 s (S: probes, PRE, A, B; P: PRE, A, B), earlier attempts included.
    j != B (counted): submit only if S_L + cont_j + sum_{later counted k != B} cont_k + capB_min + m <= L   (caps of
    probes, PRE and A are never lowered);  and S_L + reserve_j + m <= L (P2 ending the attempt).
    j == B: cap_B' = min(cap_B, floor(L - S_L - m)); submit only if cap_B' >= capB_min.
 W  600 s allowance: R_j = min(reported remaining allowance, R_start - sum counted usage since R_start was read);
    missing / invalid reported value -> refuse.  Submit only if R_j >= (cap_B' if j == B else reserve_j) + m +
    sum_{later declared k} (reserve_k + m).
"""
import math

TOL_S = 5.0
P2_TOL_S = 1.0
LIMIT_S = 480.0


def valid_number(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) and x >= 0


def cont(job):
    return job["cap_s"] + (P2_TOL_S if job["kind"] == "probe_cap_honour" else TOL_S)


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


def before_job(plan, idx, executed, prior_L_s, R_start, R_reported, *, capB_min, rolling=True, need_tol=True,
               missing_rule="cap_plus_tol", reserve_full_B=False):
    """Decision before job plan[idx].  executed = list of (job, submitted_cap, usage) of this attempt so far.
    Returns dict(submit, cap_s, reason).  rolling / need_tol / reserve_full_B exist only for the negative controls."""
    job = plan[idx]
    later = plan[idx + 1:]
    cnt = [counted_usage(j, c, u, missing_rule)[0] for j, c, u in executed]
    if not valid_number(R_reported) or not valid_number(R_start):
        return dict(submit=False, cap_s=None, reason="REMAINING_NOT_GIVEN")
    R = min(float(R_reported), float(R_start) - sum(cnt))
    cap = int(job["cap_s"])
    if job["counted_in_480"]:
        S_L = float(prior_L_s) + sum(c for (j, _, _), c in zip(executed, cnt) if j["counted_in_480"])
        if job["name"] == "B":
            if rolling:
                cap = int(min(cap, math.floor(LIMIT_S - S_L - TOL_S)))
            if cap < capB_min:
                return dict(submit=False, cap_s=cap, reason="B_CAP_BELOW_MIN")
        else:
            bres = (next(k["cap_s"] for k in plan if k["name"] == "B") if reserve_full_B else capB_min)
            need_cont = cont(job) + sum(cont(k) for k in later if k["counted_in_480"] and k["name"] != "B") \
                + bres + TOL_S
            if S_L + need_cont > LIMIT_S + 1e-9 or S_L + job["reserve_s"] + TOL_S > LIMIT_S + 1e-9:
                return dict(submit=False, cap_s=cap, reason="HARD_BUDGET")
    own = cap if job["name"] == "B" else job["reserve_s"]
    if need_tol:
        need = own + TOL_S + sum(k["reserve_s"] + TOL_S for k in later)
    else:
        need = own + sum(k["reserve_s"] for k in later) + 10.0   # v4.1-style "caps + 10 s" (negative control only)
    if R < need - 1e-9:
        return dict(submit=False, cap_s=cap, reason="ALLOWANCE")
    return dict(submit=True, cap_s=cap, reason="OK")


def after_job(job, submitted_cap, usage):
    """Returns 'continue' or the stop reason."""
    if job["name"] == "PRE" and not valid_number(usage):
        return "P5_USAGE_NOT_REPORTED"
    if job["kind"] == "probe_cap_honour" and not valid_number(usage):
        return "P2_USAGE_NOT_REPORTED"
    h = honoured(job, submitted_cap, usage)
    if h is False:
        return "P2_F12_CAP_NOT_HONOURED" if job["kind"] == "probe_cap_honour" else "CAP_NOT_HONOURED"
    return "continue"


def capB_min_for(plan):
    """Registered minimum cap of B for a declared plan: floor(L - m - sum of cont over the counted jobs before B)."""
    return int(math.floor(LIMIT_S - TOL_S - sum(cont(k) for k in plan if k["counted_in_480"] and k["name"] != "B")))
