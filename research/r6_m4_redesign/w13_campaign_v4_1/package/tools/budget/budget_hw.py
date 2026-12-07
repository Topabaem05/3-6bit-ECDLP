"""budget_hw.py -- HARDENED budget tool of campaign v4 (w12).  Wraps the PINNED frozen w10_tools/budget/budget.py.

  (1) mandatory campaign sha256 (PinnedCampaign only; CLI --campaign-sha256 / --campaign-sha256-file);
  (4) next_job_cap implements the registered rolling-cap sentence and the forecast rule:
        * STOP (do not submit the next job; campaign ends with no conclusion) if a measured job used more than the
          cap it was submitted with plus the tolerance: U_j > min(cap_j submitted, cap_j registered) + tol
          (tol = rolling_cap.margin_s = 5 s);
        * STOP if a job was submitted with a cap above its registered cap (w13 fix: SUBMITTED_CAP_ABOVE_REGISTERED);
        * otherwise   cap_next = min( registered cap,
                                      frozen rolling cap  min(cap, floor(limit - spent - margin - after)),
                                      ceil(factor x forecast),                    factor = 1.5
                                      floor(limit - spent - reserve - after) )    reserve = 5 s
          spent = sum of MEASURED usage; after = worst sum of registered caps of jobs that may still follow.
          forecast (mediant bound): under the R5 family a job's usage is a non-negative combination of per-job
          overhead, per-PUB overhead, shots and shots x duration (base or pess durations), so
          U_next / U_measured lies between the smallest and the largest component ratio.  forecast = the largest
          ratio x U_measured (an upper bound if the next job behaves like the measured ones), floored by the R5 base
          per-job cost of the next job (guards against a zero / lagging usage report).
        * STOP also if cap_next < certain usage (smallest ratio x U_measured: the job would be cut for every cost
          structure of the family) or cap_next < 1 s.  cap_next below the central forecast (R5 pessimistic per-PUB
          scaling) is reported as a WARNING.
        * before the FIRST job nothing is measured: the forecast is reported (R5 pessimistic per-PUB) but does not
          lower the registered cap (only min(cap, floor(limit - reserve - after)) applies).
      The new cap is never above the frozen rolling cap, so every budget statement of rev 1 (sum of caps on every
      path <= 480 s; rolling worst case <= 475 s) still holds.  factor / reserve / tolerance can be changed only by
      the registration (budget.rolling_cap.{forecast_factor, reserve_s} or the amendment "budget" block).
  * usage_window_check: the registered 'remaining Open Plan usage >= sum of caps + safety' sentence.
Nothing here submits anything to IBM or needs credentials.
"""
from __future__ import annotations

import importlib.util
import json
import math
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_TOOLS = os.path.dirname(_HERE)


def _common(name):
    key = f"w12_common_{name}"
    mod = sys.modules.get(key)
    if mod is None:
        spec = importlib.util.spec_from_file_location(key, os.path.join(_TOOLS, "common", f"{name}.py"))
        mod = importlib.util.module_from_spec(spec)
        sys.modules[key] = mod
        spec.loader.exec_module(mod)
    return mod


P = _common("pinning")
AM = _common("amendment")
PinError = P.PinError
BUDGET_PIN = "w10_tools/budget/budget.py"
VARIANTS = [(v, m) for v in ("base", "pess") for m in ("per_job", "per_pub")]


def frozen_budget(campaign, frozen_dir=None):
    return P.load_frozen(campaign, BUDGET_PIN, "frozen_budget", frozen_dir)


def tables(campaign, frozen_dir=None):
    """Frozen hard-cap / expected-cost / path / break-even tables of the PINNED campaign."""
    B = frozen_budget(campaign, frozen_dir)
    return dict(campaign_sha256=campaign.sha256, hard_cap=B.hard_cap_table(campaign),
                expected=B.expected_costs(campaign), paths=B.path_costs(campaign), break_even=B.break_even(campaign))


def rolling_params(campaign, factor=None, reserve_s=None, overrun_tolerance_s=None):
    """Rolling-cap parameters: explicit arguments > amendment 'budget' block > registration > defaults."""
    rc = campaign.get("budget", {}).get("rolling_cap", {}) or {}
    am = AM.budget_overrides(campaign)
    margin = float(rc.get("margin_s", 5.0))
    out = dict(factor=float(am.get("forecast_factor", rc.get("forecast_factor", 1.5))),
               reserve_s=float(am.get("reserve_s", rc.get("reserve_s", margin))),
               overrun_tolerance_s=float(am.get("overrun_tolerance_s", rc.get("overrun_tolerance_s", margin))),
               frozen_margin_s=margin)
    if factor is not None:
        out["factor"] = float(factor)
    if reserve_s is not None:
        out["reserve_s"] = float(reserve_s)
    if overrun_tolerance_s is not None:
        out["overrun_tolerance_s"] = float(overrun_tolerance_s)
    if out["factor"] < 1.0 or out["reserve_s"] < 0 or out["overrun_tolerance_s"] < 0:
        raise ValueError("factor must be >= 1, reserve and tolerance >= 0")
    return out


def _finite_usage(x):
    u = float(x)
    if not (u >= 0.0 and math.isfinite(u)):
        raise ValueError("measured usage must be a finite non-negative number of seconds")
    return u


def _finite_cap(x):
    """A submitted max_execution_time: a finite positive number of seconds (bool, str and None refused)."""
    if isinstance(x, (bool, str)) or x is None:
        raise ValueError("submitted cap must be a number of seconds")
    c = float(x)
    if not (math.isfinite(c) and c > 0):
        raise ValueError("submitted cap must be a finite positive number of seconds")
    return int(c) if c == int(c) else c


def components(campaign, jobs, B):
    """Non-negative cost components of a set of jobs under the R5 family: usage = a * n_jobs + o * n_pubs +
    r * shots + k * sum(shots * duration) for unknown a, o, r, k >= 0 (durations: registered base or pess)."""
    out = dict(per_job_overhead=0.0, per_pub_overhead=0.0, per_shot=0.0, duration_base=0.0, duration_pess=0.0)
    for j in jobs:
        out["per_job_overhead"] += 1.0
        out["per_pub_overhead"] += len(j["pubs"])
        for p in j["pubs"]:
            n = int(p["shots"])
            out["per_shot"] += n
            out["duration_base"] += n * B.duration_s(campaign, p, "base")
            out["duration_pess"] += n * B.duration_s(campaign, p, "pess")
    return out


def forecast(campaign, job_name, measured, B):
    """Forecast of the next job's usage from the MEASURED usage of the jobs already run.
    Mediant bounds: under the R5 family every usage is a non-negative combination of the components, so
    U_next / U_measured lies between the smallest and the largest component ratio.  forecast_s = the UPPER bound
    (floored by the R5 base per-job cost of the next job), certain_s = the LOWER bound (the next job uses at least this
    much if it behaves like the measured jobs), central_s = scaling with the R5 pessimistic per-PUB variant."""
    J = B.jobs_by_name(campaign)
    nxt = J[job_name]
    model = {f"{v}_{m}": B.job_cost(campaign, nxt, v, m) for v, m in VARIANTS}
    if not measured:
        return dict(forecast_s=model["pess_per_pub"], mode="model_pess_per_pub", model_s=model, ratios=None,
                    certain_s=0.0, central_s=model["pess_per_pub"], upper_s=None, floor_s=None, floor_binds=False)
    total = sum(measured.values())
    cn = components(campaign, [nxt], B)
    cp = components(campaign, [J[n] for n in measured], B)
    ratios = {k: cn[k] / cp[k] for k in cn if cp[k] > 0}
    upper = total * max(ratios.values())
    lower = total * min(ratios.values())
    central = total * model["pess_per_pub"] / sum(B.job_cost(campaign, J[n], "pess", "per_pub") for n in measured)
    floor = model["base_per_job"]
    return dict(forecast_s=max(upper, floor), mode="measured_mediant_upper", model_s=model, ratios=ratios,
                upper_s=upper, certain_s=lower, central_s=central, floor_s=floor, floor_binds=bool(floor > upper))


def next_job_cap(campaign, job_name, measured_usage, submitted_caps=None, factor=None, reserve_s=None,
                 overrun_tolerance_s=None, forecast_s=None, min_cap_s=1, frozen_dir=None):
    """Rolling cap before submitting `job_name`.  measured_usage: {job: MEASURED usage s} of every job already run
    (must be exactly the registered path prefix before job_name).  submitted_caps: {job: max_execution_time the job
    was submitted with} (default: the registered caps; a submitted cap above the registered cap -> STOP with reason
    SUBMITTED_CAP_ABOVE_REGISTERED, w13 fix).  Returns dict(cap_s, stop, reasons, ...)."""
    P.require_pinned(campaign)
    B = frozen_budget(campaign, frozen_dir)
    J = B.jobs_by_name(campaign)
    if job_name not in J:
        raise ValueError(f"job {job_name!r} is not registered")
    measured = {str(k): _finite_usage(v) for k, v in (measured_usage or {}).items()}
    paths = B.allowed_paths(campaign)
    prefixes = [list(p[:p.index(job_name)]) for p in paths if job_name in p]
    if not any(sorted(pre) == sorted(measured) and len(pre) == len(measured) for pre in prefixes):
        raise ValueError("measured jobs are not the registered path prefix before this job")
    prm = rolling_params(campaign, factor, reserve_s, overrun_tolerance_s)
    caps_reg = {n: int(J[n]["max_execution_time_s"]) for n in measured}
    caps_sub = dict(caps_reg)
    reasons = []
    # w13 fix (check RESULTS 3-1): a job submitted with a cap ABOVE its registered cap is refused (STOP), and the
    # overrun rule is evaluated against the smaller of the submitted and the registered cap, so an operator deviation
    # can never move the registered "U > cap + 5 s -> do not submit the next job" threshold upwards.
    for n, c in (submitted_caps or {}).items():
        if n in caps_sub:
            cv = _finite_cap(c)
            caps_sub[n] = cv
            if cv > caps_reg[n]:
                reasons.append(f"SUBMITTED_CAP_ABOVE_REGISTERED:{n}")
    for n in sorted(measured):
        if measured[n] > min(caps_sub[n], caps_reg[n]) + prm["overrun_tolerance_s"]:
            reasons.append(f"CAP_NOT_HONOURED:{n}")
    spent = sum(measured.values())
    limit = float(campaign["budget"]["limit_s"])
    after = 0.0
    for p in paths:
        if job_name in p:
            i = p.index(job_name)
            after = max(after, sum(float(J[n]["max_execution_time_s"]) for n in p[i + 1:]))
    fz = B.next_job_cap(campaign, job_name, spent, prm["frozen_margin_s"])
    fc = forecast(campaign, job_name, measured, B)
    if forecast_s is not None:
        fc = dict(fc, forecast_s=float(forecast_s), mode="explicit")
    cap_reg = int(J[job_name]["max_execution_time_s"])
    cap_fc = int(math.ceil(prm["factor"] * fc["forecast_s"]))
    room = int(math.floor(limit - spent - prm["reserve_s"] - after))
    # the forecast term needs a MEASURED job (or an explicit forecast); before the first job the registered cap holds
    apply_fc = bool(measured) or forecast_s is not None
    cap = int(max(0, min(cap_reg, int(fz["cap_s"]), room, cap_fc if apply_fc else cap_reg)))
    warnings = []
    if cap < int(min_cap_s):
        reasons.append("CAP_BELOW_MINIMUM")
    if cap < fc["certain_s"]:
        reasons.append("CAP_BELOW_CERTAIN_USAGE")      # the job would be cut for every R5-family cost structure
    if apply_fc and cap < fc["central_s"]:
        warnings.append("CAP_BELOW_CENTRAL_FORECAST")   # likely cut (operator information; not a stop by itself)
    stop = bool(reasons)
    return dict(job=job_name, campaign_sha256=campaign.sha256, cap_s=cap, stop=stop, submit=not stop,
                reasons=sorted(reasons), warnings=warnings, spent_s=spent, measured_s=measured, submitted_caps_s=caps_sub,
                params=prm, forecast=fc,
                terms=dict(registered_cap_s=cap_reg, frozen_rolling_cap_s=int(fz["cap_s"]), forecast_cap_s=cap_fc,
                           forecast_term_applied=apply_fc, room_s=room, worst_remaining_caps_after_s=after),
                frozen=dict(cap_s=int(fz["cap_s"]), stop=bool(fz["stop"])),
                worst_total_if_submitted_s=spent + cap + after,
                within_limit=bool(spent + cap + after <= limit))


def next_job_cap_from_manifest(campaign, job_name, manifest_path, **kw):
    """Same, reading MEASURED usage and submitted caps from the operator manifest (record_usage)."""
    P.require_pinned(campaign)
    with open(manifest_path, "rb") as fh:
        m = json.loads(fh.read().decode("utf-8"))
    if m.get("campaign_sha256") != campaign.sha256:
        raise PinError("operator manifest belongs to another campaign file")
    meas, subs = {}, {}
    for n, rec in (m.get("jobs") or {}).items():
        if rec.get("usage_s") is None:
            raise ValueError(f"job {n} has no measured usage in the manifest (record_usage first)")
        meas[n] = rec["usage_s"]
        if rec.get("max_execution_time_s") is not None:
            subs[n] = rec["max_execution_time_s"]
    return next_job_cap(campaign, job_name, meas, submitted_caps=subs, **kw)


def usage_window_check(campaign, remaining_s, frozen_dir=None):
    """Registered sentence: before A the remaining usage must be >= worst sum of caps + safety (10 s)."""
    P.require_pinned(campaign)
    B = frozen_budget(campaign, frozen_dir)
    need = float(B.hard_cap_table(campaign)["worst_sum_caps_s"]) + float(
        campaign.get("constants", {}).get("caps_safety_s", 10.0))
    return dict(remaining_s=float(remaining_s), required_s=need, ok=bool(float(remaining_s) >= need))


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description="HARDENED budget tool (mandatory campaign sha256)")
    ap.add_argument("campaign")
    P.add_cli_args(ap)
    ap.add_argument("--next-job", default=None)
    ap.add_argument("--measured", nargs="*", default=[], help="JOB=SECONDS measured usage of finished jobs")
    ap.add_argument("--submitted-cap", nargs="*", default=[], help="JOB=SECONDS cap a finished job was submitted with")
    ap.add_argument("--manifest", default=None, help="read measured usage / submitted caps from the operator manifest")
    ap.add_argument("--usage-window", type=float, default=None, help="remaining Open Plan usage (s) before job A")
    a = ap.parse_args(argv)
    try:
        c = P.load_campaign(a.campaign, P.cli_expected(a))
    except PinError as e:
        print(f"REFUSED: {e}")
        return 2

    def kv(items):
        return {k: float(v) for k, v in (s.split("=", 1) for s in items)}
    if a.next_job:
        if a.manifest:
            r = next_job_cap_from_manifest(c, a.next_job, a.manifest)
        else:
            r = next_job_cap(c, a.next_job, kv(a.measured), submitted_caps=kv(a.submitted_cap))
        print(json.dumps(r, indent=1, sort_keys=True))
        return 0 if r["submit"] else 4
    if a.usage_window is not None:
        r = usage_window_check(c, a.usage_window)
        print(json.dumps(r, indent=1))
        return 0 if r["ok"] else 4
    print(json.dumps(tables(c), indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
