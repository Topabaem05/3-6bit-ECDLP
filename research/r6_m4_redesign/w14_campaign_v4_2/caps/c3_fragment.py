"""c3_fragment.py -- PART caps: write the DRAFT budget fragment of campaign v4.2 (decision H-D7 item 2) from the outputs
of c1_caps.py and c2_sweep.py.  NOT a registration and NOT frozen: the freeze step of v4.2 merges, re-checks and pins.
Run: python -I -B c3_fragment.py  -> out/campaign_v4_2_budget_fragment_DRAFT.json
"""
import datetime
import json
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import caps_common as C  # noqa: E402


def main():
    reg, sha = C.load_registration()
    c1 = json.load(open(os.path.join(C.OUT, "c1_caps.json")))
    c2 = json.load(open(os.path.join(C.OUT, "c2_sweep.json")))
    if c1["registration_sha256"] != sha or c2["registration_sha256"] != sha:
        raise SystemExit("c1/c2 were computed on another registration")
    rule_sha = C.sha(os.path.join(C.HERE, "budget_rules_v42.py"))
    if c2["rule_module_sha256"] != rule_sha:
        raise SystemExit("c2 was run on another version of budget_rules_v42.py; rerun c2")
    choice = c1["decision"]["choice"]
    # the prose below quotes computed numbers; refuse to write the fragment if any of them drifted
    cfg = c1["configs"]
    nc = c2["negative_controls"]
    quoted = [(c1["decision"]["S_binding_c_star_ms"], 1.683), (c1["decision"]["S_worst_rolled_B_ms"], 1.648),
              (c1["decision"]["P_binding_c_star_ms"], 1.831),
              (cfg[f"S_P1cap{C.P1_CAP_S}_P1+P1b+P2"]["selection"]["capB_min_s"], 274),
              (cfg[f"P_P1cap{C.P1_CAP_S}_P1+P1b+P2"]["allowance_600"]["worst_actual_continuing_all_jobs_s"], 525),
              (nc["N1_missing_usage_counted_as_literal_cap"]["S"]["worst_L"], 484),
              (nc["N6_P2_missing_usage_not_stopping"]["control"]["worst_actual_L"], 490.6),
              (cfg[f"S_P1cap{C.P1_CAP_S}_P1+P1b+P2_repeatPRE"]["selection"]["binding_c_star_ms"], 1.465),
              (cfg[f"S_P1cap{C.P1_CAP_S}_P1+P1b+P2_repeatPRE"]["selection"]["B_worst_rolled_c_star_ms"], 1.386),
              (cfg[f"P_P1cap{C.P1_CAP_S}_P1+P1b+P2_repeatPRE"]["selection"]["binding_c_star_ms"], 1.731),
              (cfg[f"P_P1cap{C.P1_CAP_S}_P1+P1b+P2_repeatPRE"]["selection"]["B_worst_rolled_c_star_ms"], 1.674),
              (cfg[f"S_P1cap{C.P1_CAP_S}_P1+P1b+P2"]["jobs"]["P1"]["break_even"]["c_star_ms_pess_overhead_per_pub"],
               1.674),
              (cfg[f"S_P1cap20_P1+P1b+P2"]["jobs"]["P1"]["break_even"]["c_star_ms_pess_overhead_per_pub"], 1.395),
              (c2["variants"]["S"]["repeat_in_window"]["counted_usage_of_first_attempt_ending_after_PRE_s"], 85)]
    bad = [(a, b) for a, b in quoted if abs(a - b) > 0.0006 * max(1, abs(b))]
    if bad:
        raise SystemExit(f"quoted numbers drifted: {bad}")
    key = f"{choice}_P1cap{C.P1_CAP_S}_P1+P1b+P2"
    other = f"{'P' if choice == 'S' else 'S'}_P1cap{C.P1_CAP_S}_P1+P1b+P2"
    V, O = c1["configs"][key], c1["configs"][other]
    sw = c2["variants"][choice]
    full = sw["P1+P1b+P2"]
    jobs = {}
    for n, j in V["jobs"].items():
        jobs[n] = dict(n_pubs=j["n_pubs"], shots=j["shots"], max_execution_time_s=j["cap_s"], reserve_s=j["reserve_s"],
                       counted_in_480=j["counted_in_480"], optional=j["optional"],
                       r5_cost_s=j["r5_cost_s"],
                       break_even_ms=dict(pess_5s_per_pub=round(j["break_even"]["c_star_ms_pess_overhead_per_pub"], 6),
                                          pess_5s_per_job=round(j["break_even"]["c_star_ms_pess_overhead_per_job"], 6),
                                          base_2s_per_pub=round(j["break_even"]["c_star_ms_base_overhead_per_pub"], 6),
                                          base_2s_per_job=round(j["break_even"]["c_star_ms_base_overhead_per_job"], 6),
                                          all_in_no_overhead=round(j["break_even"]["c_star_ms_all_in_no_overhead"], 6)),
                       continue_bound_s=(j["cap_s"] + C.HONOUR_TOL_P2_S) if j["kind"] == "probe_cap_honour"
                       else j["cap_s"] + 5.0)
    jobs["P2"]["note"] = ("cap 3 s by design below its cost (F12 cap-honour test); reserve = ceil(pessimistic per-PUB "
                          "R5 cost 13.684 s) = 14 s; the attempt continues only if P2 is cut and U_P2 <= 4 s")
    jobs["PRE"]["note"] = "cap 35 s (V-eval4 C7); KF0 at the H-direct duration, CALZ/CALT/CALZXT at the CAL duration"
    jobs["P1"]["note"] = ("cap 21 s (package: 20 s).  21 s is the smallest cap with break-even >= 1.5 ms per shot "
                          "(1.674 ms); at 20 s it is 1.395 ms, below the 1.5 ms test and below the campaign's own "
                          "break-even, so P1 would be cut (DO_NOT_START) at rates the campaign survives")
    need_tables = {k: v["need_before_each_s"] for k, v in sw.items() if k != "repeat_in_window"}
    frag = dict(
        format="r6-campaign-v4.2-fragment/budget-DRAFT-1",
        status="DRAFT (PART caps, w14_campaign_v4_2/caps).  NOT a registration, NOT frozen.  Simulation and arithmetic "
               "only; nothing was submitted to IBM.  Decision H-D7 item 2 is auto-approved by the orchestrator; user "
               "confirmation pending.",
        created=datetime.date.today().isoformat(),
        decision="MILESTONE_H.md H-D7 item (2): count the calibration pre-job inside the 480 s hard cap; pre-job cap 35 s",
        base_registration=dict(file=C.REG, sha256=sha, revision="v4.1"),
        replaces=["budget (limit, caps_rule, c_star_ms, rolling_cap, usage_window, v4_1_caps, allowance_600s)",
                  "jobs[*].max_execution_time_s (A 133 -> %d, B 336 -> %d)" % (V["caps"]["A"], V["caps"]["B"]),
                  "calibration_prejob.budget (cap 30 -> 35 s; counted inside the 480 s, not outside)",
                  "calibration_prejob.outside_campaign (true -> false for the budget; the pre-job stays a no-target "
                  "job whose only outcomes are START / DO_NOT_START)",
                  "probes (registered false -> true in variant S: P1 mandatory, P1b and P2 optional, inside the 480 s)",
                  "constants.v4_1.prejob_cap_s, budget_limit_s / caps_safety_s / rolling_cap_margin_s (unchanged values)",
                  "paths"],
        variant=dict(
            chosen=choice,
            definition=("S strict: probes + pre-job + Job A + Job B inside the 480 s hard budget on every allowed path"
                        if choice == "S" else
                        "P: pre-job + Job A + Job B inside 480 s; probes counted separately against the 600 s"),
            selection_rule="choose S iff the binding per-shot break-even c* of S (minimum over PRE, A and B, caps after "
                           "floor, pessimistic overhead 5 s per PUB) >= 1.5 ms per shot, else P",
            S=dict(binding_c_star_ms=c1["decision"]["S_binding_c_star_ms"], binding_job=c1["decision"]["S_binding_job"],
                   c_star_rule_ms=c1["decision"]["S_c_star_rule_ms"],
                   with_minimum_B_cap_ms=c1["decision"]["S_worst_rolled_B_ms"]),
            P=dict(binding_c_star_ms=c1["decision"]["P_binding_c_star_ms"], binding_job=c1["decision"]["P_binding_job"],
                   c_star_rule_ms=c1["decision"]["P_c_star_rule_ms"],
                   with_minimum_B_cap_ms=O["selection"]["B_worst_rolled_c_star_ms"] if choice == "S" else
                   V["selection"]["B_worst_rolled_c_star_ms"]),
            reason=("S meets the 1.5 ms test (binding 1.683 ms, Job B; 1.648 ms at the minimum B cap 274 s), which is "
                    ">= 1.29 x the top of the R5 record 1.03-1.28 ms per shot (source unknown, and an all-in rate; the "
                    "break-even here adds 5 s per PUB on top).  S needs no carve-out: every QPU second of an attempt, "
                    "probes included, is inside the 480 s, so the worst attempt total is 480 s against the 600 s "
                    "allowance (P: 525 s).  P keeps more per-shot margin (binding 1.831 ms, PRE) but counts the probes "
                    "outside the 480 s, a carve-out of the kind H-D7 reverts.") if choice == "S" else "see c1"),
        limit_s=480.0, allowance_s=600.0, allowance_window="rolling 28 days of the IBM instance (Open Plan)",
        safety_s=10.0, tolerance_s=5.0, p2_tolerance_s=C.HONOUR_TOL_P2_S,
        models=reg["budget"]["models"], durations_us=reg["budget"]["durations_us"],
        durations_us_by_id=C.durations_by_id(reg),
        durations_note=reg["budget"]["durations_note"] + "  v4.2: probe circuits 20 / 30 us (package hwlib.py "
                       "probe_prediction); pre-job KF0 = H-direct, CALZ/CALT/CALZXT = CAL (as the v4.1 pre-job cost).",
        caps_rule=("reserve_j = max(cap_j, ceil(pessimistic per-PUB R5 cost_j)) for the fixed-cap jobs counted in the "
                   "480 s (S: P1 21, P1b 10, P2 3 -> 14, PRE 35; sum 80 s); c* = (480 - 10 - sum reserve - 5 x 24) / "
                   "159,744 s per shot; cap_j = floor(5 n_PUB_j + shots_j c*) for j = A, B"),
        c_star_rule_s_per_shot=V["caps_rule"]["c_star_s_per_shot"], c_star_rule_ms=V["caps_rule"]["c_star_ms"],
        caps={n: V["caps"][n] for n in V["caps"]}, reserves=V["reserves"],
        capB_min_s=V["selection"]["capB_min_s"],
        capB_min_rule="floor(480 - 5 - sum over the counted jobs before B of their continue bound (cap + 5 s; P2 cap + "
                      "1 s)), computed for the full declared probe set and used for every declared subset",
        jobs=jobs,
        order=["P1", "P1b (optional)", "P2 (optional)", "PRE", "A", "B"],
        paths=dict(rule="P1 mandatory; P1b and P2 optional and declared (published) before P1; then PRE -> A -> B; "
                        "every prefix allowed (any job may end the attempt)",
                   worst_path=V["worst_path_480"], worst_cap_sum_s=V["worst_cap_sum_480_s"],
                   worst_reserve_sum_s=V["worst_reserve_sum_480_s"],
                   table=[dict(path=p["path"], cap_sum_s=p["cap_sum_480_s"], reserve_sum_s=p["reserve_sum_480_s"],
                               pess_per_pub_cost_s=p["pess_per_pub_cost_all_s"])
                          for p in V["paths_own"] if p["path"].endswith("B")]),
        hard_budget_check=dict(cap_sum_ok=V["cap_sum_ok"], reserve_sum_ok=V["reserve_sum_ok"],
                               worst_pess_per_pub_path_cost_s=V["hard_cap_pinned"]["path_cost_worst_s"]["pess_per_pub"],
                               pinned_hard_cap_table=V["hard_cap_pinned"]),
        rules=dict(
            U1_unreported_usage=("A usage value is valid iff it is an int or float, not bool, finite and >= 0.  A "
                                 "missing, null, NaN, infinite, negative or non-numeric usage is never used as a "
                                 "number: it counts as the job's cap + 5 s (the largest usage the cap rule accepts; "
                                 "the literal cap is unsafe, negative control N1: 484 s) and its cap honour is "
                                 "'unverified'.  Exceptions that stop instead: PRE -> DO_NOT_START "
                                 "(P5_USAGE_NOT_REPORTED, registered v4.1 rule kept); P2 -> DO_NOT_START "
                                 "(P2_USAGE_NOT_REPORTED: P2 can exceed cap + 5 s by design, control N6: 490.6 s)."),
            U2_cap_honour=("After each job: valid usage > submitted cap + 5 s (P2: > 3 + 1 s or not cut, F12) -> "
                           "CAP_NOT_HONOURED: no further QPU job in this attempt (before A: DO_NOT_START; after A: "
                           "B not submitted, no conclusion)."),
            H_hard_budget=("Window accounting: S_L = counted usage, inside the current rolling 28-day window, of every "
                           "job of this registration counted in the 480 s (earlier attempts included; every IBM job "
                           "accepted under a registered job name counts, duplicates twice).  Before j != B: submit "
                           "only if S_L + cont_j + sum of cont_k over the later counted jobs other than B + capB_min + "
                           "5 <= 480 (cont = cap + 5 s; P2 cap + 1 s); caps of probes, PRE and A are never lowered.  "
                           "Before B: cap_B' = min(cap_B, floor(480 - S_L - 5)); submit only if cap_B' >= capB_min "
                           "(= %d s); submit with max_execution_time = cap_B'." % V["selection"]["capB_min_s"]),
            W_allowance=("R_j = min(remaining allowance read from the service or dashboard immediately before j, "
                         "R_start - sum of counted usage since R_start was read); a missing or invalid value -> do not "
                         "submit (REMAINING_NOT_GIVEN).  Submit j only if R_j >= own_j + 5 + sum over the later "
                         "declared jobs of (reserve_k + 5), own_j = reserve_j (B: cap_B')."),
            max_execution_time=("Every job is submitted with max_execution_time equal to its registered cap (B: the "
                                "rolled cap_B'); a larger value is refused before submission."),
            repeat_and_expiry=("A DO_NOT_START, an expired pre-job verdict (Job A not submitted within 2 h) or a "
                               "refused job ends the attempt.  A new attempt may start only when rules H and W hold "
                               "with the earlier usage that is still inside the rolling window: with these caps a "
                               "full attempt needs S_L = 0, and an attempt without probes (PRE -> A -> B) needs "
                               "S_L <= %s s, so a same-window repeat after a failed pre-job (85 s counted) is not "
                               "possible; it waits until that usage leaves the window." %
                               sw["repeat_in_window"]["max_prior_counted_s_allowing_attempt_PRE_A_B"]),
            cancelled_or_refused=("A job refused at submission counts 0 s; any job the service accepted counts its "
                                  "reported usage, or cap + 5 s if not reported [usage of cancelled / refused jobs: "
                                  "unverified against IBM documentation, PART 5]."),
            prejob_rules_kept="calibration_prejob rules P0-P4 unchanged; P5 becomes: U_PRE > 35 + 5 s -> "
                              "DO_NOT_START (cap not honoured); usage not reported -> DO_NOT_START; rules H and W "
                              "replace the 509 s / 479 s window rules of v4.1"),
        minimum_remaining_allowance_s=dict(
            rule="R_j >= own_j + 5 + sum over later declared jobs (reserve_k + 5)",
            by_declared_probe_set=need_tables,
            full_set=full["need_before_each_s"]),
        worst_totals=dict(
            attempt_counted_in_480_s=full["sweep_R_600"]["worst_L"],
            attempt_all_jobs_s=full["sweep_R_600"]["worst_all"],
            against_600_s="%.1f s of 600 s (requirement before P1: %.0f s)" % (full["sweep_R_600"]["worst_all"],
                                                                            full["need_before_first_s"]),
            assumption="max_execution_time honoured within 5 s (P2: its own test); a job above that stops the attempt "
                       "and is the only job whose overrun is not bounded"),
        verification=dict(
            reference_implementation="w14_campaign_v4_2/caps/budget_rules_v42.py (draft 2, not pinned)",
            reference_implementation_sha256=rule_sha,
            sweep="w14_campaign_v4_2/caps/c2_sweep.py: per variant and declared probe subset, all usage outcome "
                  "combinations (229,376 for the full set); hard-budget violations 0, allowance violations 0, no dead "
                  "zone, the allowance rule binds exactly; negative controls N1-N6 detected",
            independent_check="exact-fraction recomputation in c1 matches the pinned w10 budget functions"),
        v41_comparison=dict(v41_caps=dict(A=133, B=336), v41_prejob_cap_s=30, v41_prejob_counted="outside the 480 s",
                            v41_with_prejob_inside_s=c1["negative_control_v41_caps_with_prejob_inside"],
                            v41_binding_c_star_ms=c1["v41_reference"]["be"]),
        sensitivities={k: dict(caps=v["caps"], c_star_rule_ms=v["selection"]["c_star_rule_ms"],
                               binding_c_star_ms=v["selection"]["binding_c_star_ms"],
                               binding_job=v["selection"]["binding_job"], capB_min_s=v["selection"]["capB_min_s"],
                               with_minimum_B_cap_ms=v["selection"]["B_worst_rolled_c_star_ms"],
                               meets_1_5ms=v["selection"]["meets_threshold_with_worst_rolled_B"])
                       for k, v in c1["configs"].items()},
        open_items=[
            "Alignment (PART 1, chain R): s3_probe config P1_cap_s 20 -> 21; s3c_calib cap 30 -> 35 and the H/W rules "
            "instead of the 509 s / 479 s rules; s4d_submit / s4g_referee rolled cap_B' and capB_min; the U1 usage "
            "validation (NaN, None, bool, negative, inf) in every place that reads usage or remaining allowance "
            "(V-eval4 C5).",
            "Probes become registered jobs in S: their circuits and s3_probe.py must be pinned by the v4.2 freeze.",
            "IBM facts (PART 5, unverified here): whether max_execution_time is honoured and its minimum (3 s for P2, "
            "10 s for P1b), usage field names and units, what cancelled and refused jobs cost, how the remaining "
            "allowance is reported.",
            "R5 record 1.03-1.28 ms per shot: source unknown (r5_context/RESULTS.md section 2); the 1.5 ms test "
            "inherits that uncertainty.",
            "User decision: same-window repeat of the pre-job.  If wanted, reserve one repeated pre-job: S then fails "
            "the 1.5 ms test (1.465 ms; 1.386 ms at its minimum B cap) and P passes (1.731 ms; 1.674 ms)."]
    )
    C.dumpj(frag, os.path.join(C.OUT, "campaign_v4_2_budget_fragment_DRAFT.json"))
    print(json.dumps(dict(chosen=choice, caps=frag["caps"], capB_min=frag["capB_min_s"],
                          c_star_rule_ms=frag["c_star_rule_ms"], worst=frag["worst_totals"],
                          need=frag["minimum_remaining_allowance_s"]["full_set"]), indent=1))


if __name__ == "__main__":
    main()
