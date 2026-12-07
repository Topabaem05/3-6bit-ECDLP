"""t3_budget.py -- budget arithmetic of campaign v4.1 recomputed from the registration (own code) and compared with the
pinned w10 budget.py and the package's fixed budget_hw.py (fix 1: submitted cap above the registered cap refused)."""
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402

import h8lib as L  # noqa: E402


def own_costs(c):
    """R5 model: usage = sub-jobs x overhead + sum shots x (rep_delay + duration); per_job / per_pub overhead."""
    m = c["budget"]["models"]
    dur = c["budget"]["durations_us"]
    jobs = {j["name"]: j for j in c["jobs"]}
    out = {}
    for path in c["paths"]:
        row = {}
        for var in ("base", "pess"):
            for mode in ("per_job", "per_pub"):
                tot = 0.0
                for jn in path:
                    J = jobs[jn]
                    n_sub = 1 if mode == "per_job" else len(J["pubs"])
                    tot += n_sub * m[var]["overhead_s"]
                    for p in J["pubs"]:
                        tot += int(p["shots"]) * (m[var]["rep_delay_s"] + dur[p["role"]][var] * 1e-6)
                row[f"{var}_{mode}"] = tot
        row["cap_sum"] = sum(int(jobs[j]["max_execution_time_s"]) for j in path)
        out["->".join(path)] = row
    return out


def own_caps(c):
    jobs = {j["name"]: j for j in c["jobs"]}
    shots = sum(int(p["shots"]) for j in c["jobs"] for p in j["pubs"])
    npub = sum(len(j["pubs"]) for j in c["jobs"])
    cstar = (float(c["budget"]["limit_s"]) - float(c["constants"]["caps_safety_s"]) - 5.0 * npub) / shots
    caps = {n: int(math.floor(5 * len(J["pubs"]) + sum(int(p["shots"]) for p in J["pubs"]) * cstar))
            for n, J in jobs.items()}
    return cstar, caps


def own_rolling(c, U_A, sub_cap_A=None):
    """Registered rolling-cap rule (+ fix 1): returns (submit_B, cap_B)."""
    capA = int(c["jobs"][0]["max_execution_time_s"])
    capB = int(c["jobs"][1]["max_execution_time_s"])
    margin = float(c["budget"]["rolling_cap"]["margin_s"])
    limit = float(c["budget"]["limit_s"])
    if sub_cap_A is not None and sub_cap_A > capA:
        return False, 0
    eff = capA if sub_cap_A is None else min(sub_cap_A, capA)
    if U_A > eff + margin:
        return False, 0
    cap = int(min(capB, math.floor(limit - U_A - margin)))
    return True, cap


def main():
    c, csha = L.registration()
    out = dict(registration_sha256=csha)
    cstar, caps = own_caps(c)
    reg_caps = {j["name"]: int(j["max_execution_time_s"]) for j in c["jobs"]}
    out["own_cstar_ms"] = cstar * 1e3
    out["registered_cstar_ms"] = c["budget"]["c_star_ms"]
    out["own_caps"] = caps
    out["registered_caps"] = reg_caps
    out["caps_equal"] = caps == reg_caps
    costs = own_costs(c)
    out["own_path_costs"] = costs
    reg_paths = c["budget"]["v4_1_caps"]["paths"]
    diffs = []
    for k, row in costs.items():
        rp = reg_paths["A" if k == "A" else "A->B"]
        for f in ("base_per_job", "base_per_pub", "pess_per_job", "pess_per_pub"):
            diffs.append(abs(row[f] - rp[f + "_s"]))
        diffs.append(abs(row["cap_sum"] - rp["cap_sum_s"]))
    out["path_costs_max_abs_diff_vs_registration"] = max(diffs)
    out["all_paths_cap_sum_le_480"] = all(r["cap_sum"] <= c["budget"]["limit_s"] for r in costs.values())
    out["all_expected_costs_le_job_caps"] = all(r["pess_per_pub"] <= r["cap_sum"] for r in costs.values())
    # pre-job cost and the 600 s allowance plan
    pj = c["calibration_prejob"]
    m = c["budget"]["models"]
    dur_pre = {"KF0": c["budget"]["durations_us"]["kf"], "CALZ": c["budget"]["durations_us"]["cal"],
               "CALT": c["budget"]["durations_us"]["cal"], "CALZXT": c["budget"]["durations_us"]["cal"]}
    pre = {}
    for var in ("base", "pess"):
        per = {p["id"]: m[var]["overhead_s"] + int(p["shots"]) * (m[var]["rep_delay_s"] + dur_pre[p["id"]][var] * 1e-6)
               for p in pj["pubs"]}
        pre[var] = dict(per_pub=per, per_pub_total=sum(per.values()),
                        per_job_total=sum(per.values()) - (len(per) - 1) * m[var]["overhead_s"])
    regpre = pj["budget"]["cost_s"]
    out["prejob_cost_own"] = pre
    out["prejob_cost_max_abs_diff"] = max(abs(pre[v][k] - regpre[v][k]) for v in pre for k in ("per_pub_total",
                                                                                              "per_job_total"))
    al = c["budget"]["allowance_600s"]
    own_total_wo = pj["budget"]["cap_s"] + sum(reg_caps.values()) + c["constants"]["caps_safety_s"]
    own_total_w = own_total_wo + sum(al["probes_s"].values())
    out["allowance"] = dict(own_without_probes=own_total_wo, reg_without_probes=al["total_without_probes_s"],
                            own_worst=own_total_w, reg_worst=al["total_worst_s"], within_600=own_total_w <= 600,
                            prejob_cap_covers_pess_per_pub=pj["budget"]["cap_s"] >= pre["pess"]["per_pub_total"],
                            after_prejob_needed=pj["budget"]["remaining_needed_after_prejob_s"],
                            own_after_prejob_needed=sum(reg_caps.values()) + c["constants"]["caps_safety_s"])
    # ---- pinned w10 budget.py
    B = L.load_sut("w10_tools/budget/budget.py", "budget_w10_sut")
    hc = B.hard_cap_table(c)
    out["w10_hard_cap"] = dict(worst=hc["worst_sum_caps_s"], ok=hc["ok"], n_paths=hc["n_paths"])
    grid = np.round(np.arange(0, 200.01, 0.25), 2)
    mism_w10 = 0
    worst_total = 0.0
    for U in grid:
        sub, cap = own_rolling(c, float(U))
        nb = B.next_job_cap(c, "B", float(U), 5.0)
        own_cap = int(min(336, math.floor(480 - U - 5)))
        if nb["cap_s"] != max(own_cap, 0):
            mism_w10 += 1
        if sub:
            worst_total = max(worst_total, U + cap)
    out["w10_next_job_cap_grid"] = dict(n=len(grid), cap_mismatch_vs_own=mism_w10,
                                        own_worst_total_when_B_submitted=worst_total)
    # ---- package budget_hw.py (fix 1) as SUT
    fx = c["hardware_package"]["fix_files_sha256"]["1"]
    bh_rel = "w13_campaign_v4_1/package/tools/budget/budget_hw.py"
    BH = L.load_sut(bh_rel, "budget_hw_sut", fx[bh_rel])
    PN = sys.modules.get("w12_common_pinning") or BH._common("pinning")
    camp41 = PN.load_campaign(L.REG_PATH, csha)
    try:
        BH.next_job_cap(camp41, "B", {"A": 50.0})
        out["budget_hw_on_v41_registration"] = "ACCEPTED"
    except Exception as e:                                          # noqa: BLE001
        out["budget_hw_on_v41_registration"] = f"REFUSED ({type(e).__name__}): {str(e)[:160]}"
    # fix-1 logic exercised on the rev-1 registration (same jobs, caps 133 / 336, margin 5, limit 480)
    rev1 = os.path.join(L.R6, c["base_registration"]["file"])
    camp = PN.load_campaign(rev1, c["base_registration"]["sha256"])
    assert [int(j["max_execution_time_s"]) for j in camp["jobs"]] == [133, 336]
    rows = dict(n=0, stop_when_own_says_no=0, own_no_but_hw_submits=0, hw_cap_above_own=0, hw_total_over_480=0,
                refused_inputs=0, reasons={})
    subs = [None, 100, 120, 133, 133.0, 134, 150, 200]
    for U in np.round(np.arange(0, 180.01, 0.5), 2):
        for sc in subs:
            rows["n"] += 1
            sub_ok, own_cap = own_rolling(c, float(U), sc)
            try:
                r = BH.next_job_cap(camp, "B", {"A": float(U)}, submitted_caps=None if sc is None else {"A": sc})
            except ValueError:
                rows["refused_inputs"] += 1
                continue
            for x in r["reasons"]:
                k = x.split(":")[0]
                rows["reasons"][k] = rows["reasons"].get(k, 0) + 1
            if not sub_ok:
                rows["stop_when_own_says_no"] += int(r["stop"])
                rows["own_no_but_hw_submits"] += int(not r["stop"])
            else:
                if not r["stop"]:
                    rows["hw_cap_above_own"] += int(r["cap_s"] > own_cap)
                    rows["hw_total_over_480"] += int(U + r["cap_s"] > 480)
    bad_inputs = {}
    for nm, sc in (("nan", float("nan")), ("bool", True), ("str", "133"), ("zero", 0), ("negative", -5),
                   ("inf", float("inf"))):
        try:
            r = BH.next_job_cap(camp, "B", {"A": 50.0}, submitted_caps={"A": sc})
            bad_inputs[nm] = "STOP" if r["stop"] else f"SUBMIT cap {r['cap_s']}"
        except (ValueError, TypeError) as e:
            bad_inputs[nm] = "REFUSED: " + str(e)[:60]
    for nm, U in (("usage_nan", float("nan")), ("usage_negative", -1.0), ("usage_inf", float("inf"))):
        try:
            r = BH.next_job_cap(camp, "B", {"A": U})
            bad_inputs[nm] = "STOP" if r["stop"] else f"SUBMIT cap {r['cap_s']}"
        except (ValueError, TypeError) as e:
            bad_inputs[nm] = "REFUSED: " + str(e)[:60]
    out["budget_hw_grid"] = rows
    out["budget_hw_bad_inputs"] = bad_inputs
    # chain R gate code path (s4g_referee.py lines 'spent = capA if U is None'): usage not reported -> B submitted
    out["note_chain_R_usage_none"] = ("guide/ref/s4g_referee.py: if the platform reports no usage for Job A, spent = cap_A "
                                     "and B is submitted with cap 336 s; the 'U_A > 138 s -> no B' rule cannot be "
                                     "evaluated (pre-job has P5_USAGE_NOT_REPORTED -> DO_NOT_START; Job A -> B has no "
                                     "analogue).  Budget only, not a certification risk.")
    L.dumpj(out, os.path.join(L.OUT, "t3_budget.json"))
    print(json.dumps({k: v for k, v in out.items() if k != "own_path_costs"}, indent=1)[:5000])


if __name__ == "__main__":
    main()
