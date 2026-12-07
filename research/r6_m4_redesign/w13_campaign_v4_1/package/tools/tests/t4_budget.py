"""t4_budget.py -- item (4): next_job_cap implements 'U_A > cap_A + 5 s -> do not submit B' and
cap_B = min(registered cap, frozen rolling cap, ceil(1.5 x forecast), floor(480 - spent - reserve)).

On the REAL rev-1 registration (read only, sha256 from campaign_v4.sha256) and on a synthetic fixture:
(a) frozen tables (hard caps, expected costs, paths, break-even) reproduced exactly through the pinned frozen module;
(b) grid U_A = 0 .. 200 s (step 0.25 s): stop iff U_A > 138 (overrun branch) or the cap is below the forecast;
    the cap never exceeds the frozen rolling cap or the registered cap; the formula holds term by term (independent
    re-computation here); worst total U_A + cap_B <= 475 s for every submitted B; break points reported;
(c) forecast: measured-scaled max over the 4 R5 variants, floor = R5 base per-job; explicit forecast; first job (no
    measurement): registered cap kept, forecast reported only;
(d) submitted cap lower than registered (A submitted with 100 s): U_A = 106 -> stop;
(e) validation: measured jobs must be the registered path prefix; negative / NaN usage refused;
(f) manifest route: export_hw.record_usage + next_job_cap_from_manifest = explicit route;
(g) config-driven: amendment 'budget' block (factor 2.0, reserve 8 s) changes the terms; no block -> defaults
    (factor 1.5, reserve = tolerance = rolling_cap.margin_s = 5 s);
(h) usage window: remaining usage >= worst sum of caps + 10 s.
Output: out/t4_budget.json
"""
import json
import math
import os
import shutil
import sys
import tempfile
import time

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
import hwlib as H  # noqa: E402

t0 = time.time()
tmp = tempfile.mkdtemp(prefix="w12_t4_")
res = {}
P, BU = H.P, H.BUH
try:
    real = P.load_campaign(H.TEMPLATE_CAMPAIGN, P.read_sha256_file(H.TEMPLATE_SHA_FILE))
    fb = H.FB
    tb = BU.tables(real)
    res["a_tables_equal_frozen"] = bool(
        json.dumps(dict(hard_cap=tb["hard_cap"], expected=tb["expected"], paths=tb["paths"],
                        break_even=tb["break_even"]), sort_keys=True) ==
        json.dumps(dict(hard_cap=fb.hard_cap_table(H.TEMPLATE_CAMPAIGN), expected=fb.expected_costs(H.TEMPLATE_CAMPAIGN),
                        paths=fb.path_costs(H.TEMPLATE_CAMPAIGN), break_even=fb.break_even(H.TEMPLATE_CAMPAIGN)),
                   sort_keys=True))
    J = {j["name"]: j for j in real["jobs"]}
    capA, capB, limit = J["A"]["max_execution_time_s"], J["B"]["max_execution_time_s"], real["budget"]["limit_s"]

    def cost(job, v, m):
        return fb.job_cost(real, J[job], v, m)

    def comps(job):
        pubs = J[job]["pubs"]
        dur = real["budget"]["durations_us"]
        return dict(per_job=1.0, per_pub=float(len(pubs)), shots=float(sum(p["shots"] for p in pubs)),
                    dur_base=sum(p["shots"] * dur[p["role"]]["base"] for p in pubs),
                    dur_pess=sum(p["shots"] * dur[p["role"]]["pess"] for p in pubs))
    CA, CB = comps("A"), comps("B")
    RATIOS = {k: CB[k] / CA[k] for k in CA}

    def independent(UA):
        """Own re-computation of the rule from the registration (not using budget_hw): mediant bounds."""
        fc = max(UA * max(RATIOS.values()), cost("B", "base", "per_job"))
        certain = UA * min(RATIOS.values())
        frozen_cap = min(capB, math.floor(limit - UA - 5.0))
        cap = max(0, min(capB, frozen_cap, math.ceil(1.5 * fc), math.floor(limit - UA - 5.0)))
        reasons = []
        if UA > capA + 5.0:
            reasons.append("CAP_NOT_HONOURED:A")
        if cap < 1:
            reasons.append("CAP_BELOW_MINIMUM")
        if cap < certain:
            reasons.append("CAP_BELOW_CERTAIN_USAGE")
        return cap, sorted(reasons), fc

    grid = np.round(np.arange(0.0, 200.0001, 0.25), 2)
    mism, worst, over_cap, stops, warns = 0, 0.0, 0, {}, {}
    first_stop = None
    first_overrun_stop = None
    for UA in grid:
        r = BU.next_job_cap(real, "B", {"A": float(UA)})
        cap_i, reasons_i, fc_i = independent(float(UA))
        if r["cap_s"] != cap_i or r["reasons"] != reasons_i or abs(r["forecast"]["forecast_s"] - fc_i) > 1e-9:
            mism += 1
        for x in r["warnings"]:
            warns[x] = warns.get(x, 0) + 1
        if r["cap_s"] > r["frozen"]["cap_s"] or r["cap_s"] > capB:
            over_cap += 1
        if r["submit"]:
            worst = max(worst, float(UA) + r["cap_s"])
        else:
            for x in r["reasons"]:
                stops[x] = stops.get(x, 0) + 1
            if first_stop is None:
                first_stop = float(UA)
        if "CAP_NOT_HONOURED:A" in r["reasons"] and first_overrun_stop is None:
            first_overrun_stop = float(UA)
    r30 = BU.next_job_cap(real, "B", {"A": 30.0})
    r60 = BU.next_job_cap(real, "B", {"A": 60.244})
    res["b_grid"] = dict(points=len(grid), mismatches_vs_independent=mism, cap_above_frozen_or_registered=over_cap,
                         worst_total_submitted_s=worst, worst_total_bound_s=limit - 5.0,
                         first_U_A_with_stop=first_stop, first_U_A_with_overrun_stop=first_overrun_stop,
                         stop_reason_counts=stops,
                         warning_counts=warns,
                         example_U_A_30=dict(cap_B=r30["cap_s"], forecast_B=round(r30["forecast"]["forecast_s"], 3),
                                             terms=r30["terms"], frozen_cap=r30["frozen"]["cap_s"]),
                         example_U_A_pess_per_pub=dict(cap_B=r60["cap_s"],
                                                       forecast_B=round(r60["forecast"]["forecast_s"], 3),
                                                       terms=r60["terms"]))
    rf = BU.next_job_cap(real, "B", {"A": 30.0}, forecast_s=200.0)
    r0 = BU.next_job_cap(real, "A", {})
    r1 = BU.next_job_cap(real, "B", {"A": 1.0})
    res["c_forecast"] = dict(
        component_ratios_B_over_A=r30["forecast"]["ratios"], independent_ratios=RATIOS,
        upper_at_U_A_30=r30["forecast"]["upper_s"], certain_at_U_A_30=r30["forecast"]["certain_s"],
        central_at_U_A_30=r30["forecast"]["central_s"], floor_s=r30["forecast"]["floor_s"],
        floor_binds_at_U_A_1=r1["forecast"]["floor_binds"], cap_at_U_A_1=r1["cap_s"],
        explicit_forecast_cap=rf["cap_s"], explicit_forecast_mode=rf["forecast"]["mode"],
        first_job_cap=r0["cap_s"], first_job_registered=capA, first_job_forecast_term_applied=
        r0["terms"]["forecast_term_applied"], first_job_forecast_s=round(r0["forecast"]["forecast_s"], 3))
    rl = BU.next_job_cap(real, "B", {"A": 106.0}, submitted_caps={"A": 100})
    rl2 = BU.next_job_cap(real, "B", {"A": 104.0}, submitted_caps={"A": 100})
    res["d_lowered_submitted_cap"] = dict(stop_106=rl["stop"], reasons_106=rl["reasons"],
                                          overrun_flag_104="CAP_NOT_HONOURED:A" in rl2["reasons"])
    res["e_validation"] = dict(
        measured_B_for_B=H.refused(lambda: BU.next_job_cap(real, "B", {"B": 10.0}), ValueError),
        missing_A_for_B=H.refused(lambda: BU.next_job_cap(real, "B", {}), ValueError),
        negative=H.refused(lambda: BU.next_job_cap(real, "B", {"A": -1.0}), ValueError),
        nan=H.refused(lambda: BU.next_job_cap(real, "B", {"A": float("nan")}), ValueError),
        unknown_job=H.refused(lambda: BU.next_job_cap(real, "Z", {}), ValueError))
    # ---------------------------------------------------------------- (f) manifest route (synthetic fixture)
    fx = H.build_fixture(os.path.join(tmp, "fx"), H.seed_of("t4"))
    c = H.pinned(fx)
    prs, ids = H.simulate_job(fx, H.jobs_of(fx)["A"], "K-median", "none", np.random.default_rng(4))
    man = os.path.join(tmp, "manifest.json")
    H.EXH.export_shots(prs, ids, os.path.join(tmp, "shots_A.json"), "A", c, man, max_execution_time_s=133)
    H.EXH.record_usage(man, c, "A", 27.5)
    rm = BU.next_job_cap_from_manifest(c, "B", man)
    re_ = BU.next_job_cap(c, "B", {"A": 27.5}, submitted_caps={"A": 133})
    res["f_manifest_route"] = dict(equal=rm["cap_s"] == re_["cap_s"] and rm["reasons"] == re_["reasons"],
                                   cap_B=rm["cap_s"],
                                   record_usage_negative_refused=H.refused(
                                       lambda: H.EXH.record_usage(man, c, "A", -3), H.EXH.ExportRefused))
    # ---------------------------------------------------------------- (g) config-driven parameters
    fxa = H.build_fixture(os.path.join(tmp, "fxa"), H.seed_of("t4"), budget_spec=dict(forecast_factor=2.0,
                                                                                       reserve_s=8.0))
    ca = H.pinned(fxa)
    ra = BU.next_job_cap(ca, "B", {"A": 30.0})
    rd = BU.next_job_cap(c, "B", {"A": 30.0})
    res["g_config"] = dict(default_params=rd["params"], amended_params=ra["params"],
                           default_forecast_cap=rd["terms"]["forecast_cap_s"],
                           amended_forecast_cap=ra["terms"]["forecast_cap_s"],
                           amended_room=ra["terms"]["room_s"], default_room=rd["terms"]["room_s"],
                           caps_unchanged_by_budget_only_amendment=[j["max_execution_time_s"] for j in ca["jobs"]] ==
                           [j["max_execution_time_s"] for j in c["jobs"]])
    res["h_usage_window"] = dict(need=BU.usage_window_check(real, 0)["required_s"],
                                 ok_479=BU.usage_window_check(real, 479.0)["ok"],
                                 ok_478=BU.usage_window_check(real, 478.0)["ok"])
finally:
    shutil.rmtree(tmp, ignore_errors=True)

g = res["b_grid"]
res["all_ok"] = bool(res["a_tables_equal_frozen"] and g["mismatches_vs_independent"] == 0 and
                     g["cap_above_frozen_or_registered"] == 0 and g["worst_total_submitted_s"] <= 475.0 and
                     g["first_U_A_with_overrun_stop"] == 138.25 and
                     res["c_forecast"]["first_job_cap"] == res["c_forecast"]["first_job_registered"] and
                     not res["c_forecast"]["first_job_forecast_term_applied"] and
                     res["d_lowered_submitted_cap"]["stop_106"] and
                     not res["d_lowered_submitted_cap"]["overrun_flag_104"] and all(res["e_validation"].values()) and
                     res["f_manifest_route"]["equal"] and res["f_manifest_route"]["record_usage_negative_refused"] and
                     res["g_config"]["amended_params"]["factor"] == 2.0 and
                     res["g_config"]["amended_params"]["reserve_s"] == 8.0 and
                     res["g_config"]["default_params"]["factor"] == 1.5 and
                     res["g_config"]["default_params"]["reserve_s"] == 5.0 and
                     res["g_config"]["caps_unchanged_by_budget_only_amendment"] and
                     res["h_usage_window"]["ok_479"] and not res["h_usage_window"]["ok_478"])
res["sec"] = round(time.time() - t0, 1)
H.dumpj(res, os.path.join(H.OUT, "t4_budget.json"))
print(json.dumps(res, indent=1, default=str)[:5000])
print("ALL_OK", res["all_ok"], "sec", res["sec"])
