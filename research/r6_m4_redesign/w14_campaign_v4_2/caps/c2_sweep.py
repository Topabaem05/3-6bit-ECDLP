"""c2_sweep.py -- PART caps (campaign v4.2 DRAFT): exhaustive test of the draft budget rules (budget_rules_v42.py) for
variants S and P, with negative controls.  Arithmetic only, no IBM, no credentials.
Run: python -I -B c2_sweep.py  -> out/c2_sweep.json

Per job the usage outcomes (reported, actual) as functions of the submitted cap c (m = 5 s):
  zero (0,0) | pess (R5 pessimistic per-PUB cost) | cap (c,c) | cap+m (c+5,c+5) | over (c+5.5) -> CAP_NOT_HONOURED
  miss_lo (None, c) | miss_hi (None, c+5) | miss_over (None, c+12: hidden overrun, violates the honour assumption)
  P2 (cap 3 s, F12 tolerance 1 s): cut (3) | cut+1 (4) | model (13.68, not honoured) | rate1.5 (29.58, not honoured)
  | miss_cut (None, 4) | miss_model (None, 13.68) | miss_rate1.5 (None, 29.58: beyond the 19 s reserve, violates it)
Honour assumption A_h: every executed job has actual <= submitted cap + m (P2: actual <= reserve + m = 19 s).
Properties: H  (A_h) -> counted-in-480 actual total (prior window usage included) <= 480 s
            W  (A_h) -> total actual <= R_start (the 600 s allowance is never exceeded)
            D  R_start = need(first), prior 0, honoured outcomes -> every declared job is submitted (no dead zone)
            R  R_start = need(first) - 1 -> the first job is refused (the need rule binds exactly)
"""
import itertools
import math
import os
import sys
import time

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import caps_common as C  # noqa: E402
import budget_rules_v42 as R  # noqa: E402
from caps_common import BW  # noqa: E402

M = R.TOL_S


def _plan(reg, variant, probes):
    V = C.build_variant(reg, variant, C.P1_CAP_S, probes)
    plan = []
    for j in V["jobs"]:
        plan.append(dict(name=j["name"], kind=j["kind"], cap_s=int(j["max_execution_time_s"]),
                         reserve_s=int(j["reserve_s"]), counted_in_480=bool(j["counted_in_480"]),
                         pess_per_pub_cost_s=C.pess_pub_cost(reg, j)))
    return plan


def plan_for(reg, variant, probes):
    """Plan of a declared probe subset; caps and the registered capB_min come from the FULL probe set (P1, P1b, P2)
    of the variant (one registered value for every declared subset)."""
    full = _plan(reg, variant, ("P1", "P1b", "P2"))
    capB_min = R.capB_min_for(full)
    names = set(probes) | {"PRE", "A", "B"}
    return [dict(j) for j in full if j["name"] in names], capB_min


def outcomes(job):
    if job["kind"] == "probe_cap_honour":
        o = dict(cut=(3.0, 3.0), cut1=(4.0, 4.0), model=(13.68, 13.68), rate15=(29.58, 29.58),
                 miss_cut=(None, 4.0), miss_model=(None, 13.68), miss_rate15=(None, 29.58))
        return {k: (lambda v: (lambda c: v))(v) for k, v in o.items()}, {"miss_rate15"}
    pc = job["pess_per_pub_cost_s"]
    o = dict(zero=lambda c: (0.0, 0.0), pess=lambda c: (pc, pc), cap=lambda c: (float(c), float(c)),
             capm=lambda c: (c + M, c + M), over=lambda c: (c + M + 0.5, c + M + 0.5),
             miss_lo=lambda c: (None, float(c)), miss_hi=lambda c: (None, c + M),
             miss_over=lambda c: (None, c + 12.0))
    return o, {"miss_over"}


def need_first(plan):
    return plan[0]["reserve_s"] + M + sum(k["reserve_s"] + M for k in plan[1:])


def simulate(plan, choice, prior, R_start, capB_min, p2_missing_continue=False, **kw):
    """choice[name] = outcome function c -> (reported, actual).  p2_missing_continue: negative control N6 only."""
    executed, actual, viol_h = [], [], False
    for i, job in enumerate(plan):
        spent = sum(actual)
        d = R.before_job(plan, i, executed, prior, R_start, R_start - spent, capB_min=capB_min, **kw)
        if not d["submit"]:
            return dict(done=False, at=job["name"], reason=d["reason"], actual=actual, executed=executed, vio=viol_h)
        rep, act = choice[job["name"]](d["cap_s"])
        lim = (job["reserve_s"] + M) if job["kind"] == "probe_cap_honour" else d["cap_s"] + M
        if act > lim + 1e-9:
            viol_h = True
        executed.append((job, d["cap_s"], rep))
        actual.append(act)
        st = R.after_job(job, d["cap_s"], rep)
        if p2_missing_continue and st == "P2_USAGE_NOT_REPORTED":
            st = "continue"
        if st != "continue":
            return dict(done=False, at=job["name"], reason=st, actual=actual, executed=executed, vio=viol_h)
    return dict(done=True, at=None, reason="DONE", actual=actual, executed=executed, vio=viol_h)


def sweep(plan, prior, R_start, capB_min, keep=None, p2_missing_continue=False, **kw):
    """Exhaustive over the outcome sets.  keep: optional dict name -> allowed outcome keys."""
    sets, bad = [], set()
    for j in plan:
        o, b = outcomes(j)
        if keep and j["name"] in keep:
            o = {k: v for k, v in o.items() if k in keep[j["name"]]}
        sets.append(list(o.items()))
        bad |= {(j["name"], x) for x in b}
    st = dict(n=0, completed=0, worst_L=0.0, worst_all=0.0, worst_L_case=None, worst_all_case=None,
              H_violations=0, W_violations=0, H_viol_example=None, min_capB=None, reasons={},
              assumption_violated_runs=0, worst_L_when_assumption_violated=0.0)
    names = [j["name"] for j in plan]
    for combo in itertools.product(*sets):
        choice = {n: f for n, (_, f) in zip(names, combo)}
        r = simulate(plan, choice, prior, R_start, capB_min, p2_missing_continue, **kw)
        st["n"] += 1
        st["reasons"][r["reason"]] = st["reasons"].get(r["reason"], 0) + 1
        L = prior + sum(a for (j, _, _), a in zip(r["executed"], r["actual"]) if j["counted_in_480"])
        tot = sum(r["actual"])
        if r["done"]:
            st["completed"] += 1
            cB = r["executed"][-1][1]
            st["min_capB"] = cB if st["min_capB"] is None else min(st["min_capB"], cB)
        if r["vio"]:
            st["assumption_violated_runs"] += 1
            st["worst_L_when_assumption_violated"] = max(st["worst_L_when_assumption_violated"], L)
            continue
        if L > st["worst_L"]:
            st["worst_L"], st["worst_L_case"] = L, {n: k for n, (k, _) in zip(names, combo)}
        if tot > st["worst_all"]:
            st["worst_all"], st["worst_all_case"] = tot, {n: k for n, (k, _) in zip(names, combo)}
        if L > R.LIMIT_S + 1e-9:
            st["H_violations"] += 1
            if st["H_viol_example"] is None:
                st["H_viol_example"] = dict(case={n: k for n, (k, _) in zip(names, combo)}, L=L,
                                            caps=[(j["name"], c) for j, c, _ in r["executed"]])
        if tot > R_start + 1e-9:
            st["W_violations"] += 1
    return st


HONOURED = dict(non_p2={"zero", "pess", "cap", "capm", "miss_lo", "miss_hi"}, p2={"cut", "cut1"})


def honoured_keep(plan):
    return {j["name"]: (HONOURED["p2"] if j["kind"] == "probe_cap_honour" else
                        (HONOURED["non_p2"] - {"miss_lo", "miss_hi"} if j["name"] == "PRE" else HONOURED["non_p2"]))
            for j in plan}


def main():
    reg, sha = C.load_registration()
    t0 = time.time()
    out = dict(registration_sha256=sha, rule_module="budget_rules_v42.py (draft 2)",
               rule_module_sha256=C.sha(os.path.join(C.HERE, "budget_rules_v42.py")), variants={})
    subsets = [("P1",), ("P1", "P1b"), ("P1", "P2"), ("P1", "P1b", "P2")]
    for var in ("S", "P"):
        vres = {}
        for sub in subsets:
            plan, cbm = plan_for(reg, var, sub)
            nf = need_first(plan)
            key = "+".join(sub)
            full_need = sweep(plan, 0.0, nf, cbm)
            full_600 = sweep(plan, 0.0, 600.0, cbm)
            D = sweep(plan, 0.0, nf, cbm, keep=honoured_keep(plan))
            Rm1 = R.before_job(plan, 0, [], 0.0, nf - 1, nf - 1, capB_min=cbm)
            vres[key] = dict(
                caps={j["name"]: j["cap_s"] for j in plan}, reserves={j["name"]: j["reserve_s"] for j in plan},
                capB_min_s=cbm, need_before_first_s=nf,
                need_before_each_s={j["name"]: (j["reserve_s"] + M + sum(k["reserve_s"] + M for k in plan[i + 1:]))
                                    for i, j in enumerate(plan)},
                sweep_R_need=full_need, sweep_R_600=full_600,
                D_no_dead_zone=dict(n=D["n"], completed=D["completed"], ok=D["completed"] == D["n"],
                                    min_capB=D["min_capB"], reasons=D["reasons"]),
                R_need_minus_1_first_job=Rm1, R_binds=(not Rm1["submit"]) and Rm1["reason"] == "ALLOWANCE",
                H_ok=full_need["H_violations"] == 0 and full_600["H_violations"] == 0,
                W_ok=full_need["W_violations"] == 0 and full_600["W_violations"] == 0)
            print(var, key, "capBmin", cbm, "need", nf, "n", full_need["n"], "H_viol", full_need["H_violations"],
                  full_600["H_violations"], "W_viol", full_need["W_violations"], full_600["W_violations"],
                  "worst_L", round(full_600["worst_L"], 3), "worst_all", round(full_600["worst_all"], 3),
                  "D", D["completed"], "/", D["n"], "minB", D["min_capB"], "Rbinds", vres[key]["R_binds"],
                  "assump_viol_worst_L", round(full_600["worst_L_when_assumption_violated"], 2),
                  f"{time.time() - t0:.0f}s", flush=True)
        # repeat attempt in the same rolling window
        plan, cbm = plan_for(reg, var, ("P1", "P1b", "P2"))
        capm = {j["name"]: (lambda c: (c + M, c + M)) if j["kind"] != "probe_cap_honour" else (lambda c: (4.0, 4.0))
                for j in plan}
        best = None
        for p10 in range(0, 2001):
            if simulate(plan, capm, p10 / 10, 600.0, cbm)["done"]:
                best = p10 / 10
        # second attempt without probes (probes are not repeated), after a first attempt that ended after PRE
        plan2, _ = plan_for(reg, var, ())
        plan2 = [j for j in plan2 if j["name"] in ("PRE", "A", "B")]
        first = sum(R.cont(j) for j in plan if j["name"] in ("P1", "P1b", "P2", "PRE") and j["counted_in_480"])
        cm2 = {j["name"]: (lambda c: (c + M, c + M)) for j in plan2}
        r2 = simulate(plan2, cm2, first, 600.0, cbm)
        best2 = None
        for p10 in range(0, 2001):
            if simulate(plan2, cm2, p10 / 10, 600.0, cbm)["done"]:
                best2 = p10 / 10
        vres["repeat_in_window"] = dict(
            max_prior_counted_s_allowing_full_attempt_with_probes=best,
            max_prior_counted_s_allowing_attempt_PRE_A_B=best2,
            counted_usage_of_first_attempt_ending_after_PRE_s=first,
            second_attempt_after_it=dict(done=r2["done"], stopped_at=r2["at"], reason=r2["reason"]))
        out["variants"][var] = vres
    # ---------------- negative controls (each must FAIL in the intended way)
    planS, cbmS = plan_for(reg, "S", ("P1", "P1b", "P2"))
    planP, cbmP = plan_for(reg, "P", ("P1", "P1b", "P2"))
    keepS, keepP = honoured_keep(planS), honoured_keep(planP)
    n1 = sweep(planS, 0.0, 600.0, cbmS, keep=keepS, missing_rule="cap_literal")
    n1p = sweep(planP, 0.0, 600.0, cbmP, keep=keepP, missing_rule="cap_literal")
    n2 = sweep(planS, 0.0, 600.0, cbmS, keep=keepS, rolling=False)
    n2p = sweep(planP, 0.0, 600.0, cbmP, keep=keepP, rolling=False)
    need_v41 = sum(j["reserve_s"] for j in planS) + 10.0
    n4 = sweep(planS, 0.0, need_v41, cbmS, keep=keepS, need_tol=False)
    n5 = sweep(planS, 0.0, need_first(planS), cbmS, keep=keepS, reserve_full_B=True)
    # P2 missing usage counted as cap + m instead of stopping: hidden non-honoured P2 (29.58 s) breaks 480 s
    keepS6 = dict(keepS)
    keepS6["P2"] = {"miss_rate15"}
    n6 = sweep(planS, 0.0, 600.0, cbmS, keep=keepS6, p2_missing_continue=True)
    n6ok = sweep(planS, 0.0, 600.0, cbmS, keep=keepS6)
    synth = C.synth(reg, [dict(name=j["name"], kind=j["kind"], pubs=jj["pubs"], max_execution_time_s=j["cap_s"])
                          for j, jj in zip(planS, C.build_variant(reg, "S")["jobs"])], 480.0)
    n3 = {}
    for bad in (float("nan"), float("inf"), None, -1.0, True):
        try:
            r = BW.next_job_cap(synth, "B", bad, 5.0)
            n3[repr(bad)] = dict(pinned_next_job_cap="returned", cap_s=r["cap_s"], stop=r["stop"])
        except Exception as exc:  # noqa: BLE001
            n3[repr(bad)] = dict(pinned_next_job_cap=f"raised {type(exc).__name__}")
        try:
            naive_honoured = not (bad > 111 + 5)
        except TypeError as exc:
            naive_honoured = f"raised {type(exc).__name__}"
        n3[repr(bad)]["naive_not_(U > cap + 5)"] = naive_honoured
        n3[repr(bad)]["v42_valid_number"] = R.valid_number(bad)
        n3[repr(bad)]["v42_counted_s_for_A"] = R.counted_usage(planS[4], 111, bad)[0]
        n3[repr(bad)]["v42_after_job_PRE"] = R.after_job(planS[3], 35, bad)
        n3[repr(bad)]["v42_before_job_with_R_reported_bad"] = R.before_job(planS, 0, [], 0.0, 600.0, bad,
                                                                           capB_min=cbmS)["reason"]
    out["negative_controls"] = dict(
        N1_missing_usage_counted_as_literal_cap=dict(
            S=dict(H_violations=n1["H_violations"], worst_L=n1["worst_L"], example=n1["H_viol_example"]),
            P=dict(H_violations=n1p["H_violations"], worst_L=n1p["worst_L"]),
            expected="violations > 0 in S (literal cap is unsafe when several usages are missing)",
            detected=n1["H_violations"] > 0),
        N2_no_rolling_cap_for_B=dict(S=dict(H_violations=n2["H_violations"], worst_L=n2["worst_L"]),
                                     P=dict(H_violations=n2p["H_violations"], worst_L=n2p["worst_L"]),
                                     expected="violations > 0", detected=n2["H_violations"] > 0 and
                                     n2p["H_violations"] > 0),
        N3_invalid_usage_values=n3,
        N4_v41_style_need_without_per_job_tolerance=dict(R_start=need_v41, n=n4["n"], completed=n4["completed"],
                                                         refused=n4["n"] - n4["completed"], reasons=n4["reasons"],
                                                         expected="refusals although every job is honoured (dead zone)",
                                                         detected=n4["completed"] < n4["n"]),
        N5_draft1_reserve_full_B_before_earlier_jobs=dict(n=n5["n"], completed=n5["completed"],
                                                          refused=n5["n"] - n5["completed"], reasons=n5["reasons"],
                                                          expected="refusals although every job is honoured "
                                                                   "(draft-1 dead zone)",
                                                          detected=n5["completed"] < n5["n"]),
        N6_P2_missing_usage_not_stopping=dict(
            note="P2 usage not reported and actually 29.58 s (cap not honoured, 1.5 ms per shot + 5 s).  Control: "
                 "continue with P2 counted as cap + m (= reserve + m, 19 s); draft 2: stop (P2_USAGE_NOT_REPORTED).  "
                 "Actual 480-s totals are compared directly (these runs are outside A_h by construction).",
            control=dict(n=n6["n"], completed=n6["completed"],
                         worst_actual_L=n6["worst_L_when_assumption_violated"],
                         exceeds_480=n6["worst_L_when_assumption_violated"] > 480),
            draft2=dict(n=n6ok["n"], completed=n6ok["completed"], reasons=n6ok["reasons"],
                        worst_actual_L=n6ok["worst_L_when_assumption_violated"]),
            detected=n6["worst_L_when_assumption_violated"] > 480 and n6ok["completed"] == 0))
    out["seconds"] = round(time.time() - t0, 1)
    C.dumpj(out, os.path.join(C.OUT, "c2_sweep.json"))
    nc = out["negative_controls"]
    print("N1", nc["N1_missing_usage_counted_as_literal_cap"]["S"]["H_violations"],
          nc["N1_missing_usage_counted_as_literal_cap"]["S"]["worst_L"], "P",
          nc["N1_missing_usage_counted_as_literal_cap"]["P"])
    print("N2", nc["N2_no_rolling_cap_for_B"])
    print("N3", n3)
    print("N4", {k: v for k, v in nc["N4_v41_style_need_without_per_job_tolerance"].items() if k != "expected"})
    print("N5", {k: v for k, v in nc["N5_draft1_reserve_full_B_before_earlier_jobs"].items() if k != "expected"})
    print("N6", {k: v for k, v in nc["N6_P2_missing_usage_not_stopping"].items() if k != "note"})
    for v in ("S", "P"):
        print(v, "repeat", out["variants"][v]["repeat_in_window"])
    print("seconds", out["seconds"])


if __name__ == "__main__":
    main()
