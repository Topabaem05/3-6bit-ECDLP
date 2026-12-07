"""t9_results.py -- collect out/*.json into results.json (aggregates only; no ID, no key per ID) and the verdict."""
import glob
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h8lib as L  # noqa: E402


def j(name):
    p = os.path.join(L.OUT, name)
    return L.loadj(p) if os.path.exists(p) else None


def main():
    R = {}
    t0b, t0a = j("t0_integrity_before.json"), j("t0_integrity_after.json")
    R["registration"] = dict(file=L.REG_REL, sha256_start=t0b["registration_sha256"],
                             sha256_end=(t0a or {}).get("registration_sha256"), pins_ok_start=not t0b["pins_bad"],
                             block_pins_ok_start=not t0b["block_pins_bad"],
                             pins_ok_end=(t0a is not None and not t0a["pins_bad"] and not t0a["block_pins_bad"]),
                             read_only_tree_changed=(t0a or {}).get("changed"),
                             read_only_tree_removed=(t0a or {}).get("removed"),
                             files_added_outside_v_eval4=len((t0a or {}).get("added", [])))
    t1 = j("t1_laws.json")
    R["own_laws"] = dict(ideal_vs_pinned_max_tvd=t1["own_ideal_vs_pinned_rule_ideal_max_tvd"], delivered=t1["delivered"],
                         cal=t1["cal"], prejob=t1["prejob"], input_data_sha256=t1["data_sha256"])
    t2 = j("t2_export.json")
    R["tools_export"] = {k: t2[k] for k in ("row_join", "get_counts_not_used", "row_order_preserved",
                                            "export_refusals", "export_refusals_expected_refused_all", "v41_jobB_aer",
                                            "v41_reorder_refusals", "export_hw_on_v41")}
    t3 = j("t3_budget.json")
    R["tools_budget"] = {k: t3[k] for k in t3 if k not in ("own_path_costs",)}
    t4 = j("t4_v41_modules.json")
    R["v41_modules"] = {k: t4[k] for k in t4 if k != "seconds"}
    R["referee_states"] = j("t5_referee_states.json")
    R["decode_tamper"] = j("t5b_decode_tamper.json")
    cm, cx = j("t8_chain_main.json"), j("t8_chain_mix400.json")
    R["chain_identity"] = dict(main=dict(n=cm["n_campaigns"], agree=cm["n_agree"], by_case=cm["by_case"]),
                               mix=dict(n=cx["n_campaigns"], agree=cx["n_agree"], by_case=cx["by_case"]),
                               kfg_own_vs_pinned_max_abs=max(cm["kfg_own_loop_vs_pinned_vectorised_max_abs"],
                                                             cx["kfg_own_loop_vs_pinned_vectorised_max_abs"]))
    # ISA audit
    isa = {}
    for part in ("benign", "faults1", "faults2", "wrong"):
        d = j(f"t6_isa_audit_{part}.json")
        if d is not None:
            isa[part] = d
    agg = dict(n_fault_rows=0, n_harmful=0, n_harmful_missed=0, n_harmless=0, n_harmless_alarm=0,
               n_harmful_caught_by_registered_checks_only=0)
    by_role = {}
    for part in ("faults1", "faults2"):
        if part in isa:
            for k in agg:
                agg[k] += isa[part][k]
            for r, v in isa[part]["by_role"].items():
                b = by_role.setdefault(r, dict(n=0, harmful=0, missed=0, registered_only_caught=0))
                for kk in b:
                    b[kk] += v[kk]
    R["isa_audit"] = dict(benign=(isa.get("benign") or {}).get("benign"), faults=agg, by_role=by_role,
                          by_fault={p: isa[p]["by_fault"] for p in ("faults1", "faults2") if p in isa},
                          wrong_and_placement=(isa.get("wrong") or {}).get("wrong_and_placement"),
                          wrong_missed_harmful=(isa.get("wrong") or {}).get("wrong_missed_harmful"),
                          e2e=(isa.get("wrong") or {}).get("e2e"), refusals=(isa.get("wrong") or {}).get("refusals"),
                          parts_present=sorted(isa))
    # pipeline
    rows = []
    for f in sorted(glob.glob(os.path.join(L.OUT, "t7_*.json"))):
        d = L.loadj(f)
        for r in d["rows"]:
            r = dict(r, group=d["group"])
            rows.append(r)
    t7 = j("t7_perm.json")
    noncommon_names = ("POS_copy_0.20_targets_only", "C2_vneg_0.62_circuits_key_not_2_3", "slot_copy_0.20_B_slots_0_9",
                       "slot_copy_0.20_B_slots_0_4", "slot_mul10_0.4725_B_slots_0_9")
    scoped = [r for r in rows if r["name"] not in noncommon_names]
    nonc = [r for r in rows if r["name"] in noncommon_names]
    R["pipeline"] = dict(
        n_scenarios=len(rows), n_campaigns=sum(r["T"] for r in rows),
        scoped=dict(n_scenarios=len(scoped), n_campaigns=sum(r["T"] for r in scoped),
                    v41_false_reported=sum(r["v41_false_reported"] for r in scoped),
                    rev1_false_reported_same_samples=sum(r["rev1_false_reported"] for r in scoped
                                                         if r.get("order_mode") != "random" or True),
                    v41_subset_of_rev1_all=all(r.get("v41_subset_of_rev1", True) for r in scoped)),
        perm_census=t7["census"],
        noncommon=[dict(name=r["name"], setting=r["setting"], order=r.get("order_mode"), T=r["T"],
                        v41_false_reported=r["v41_false_reported"],
                        rev1_false_reported_same_data=r["rev1_false_reported"],
                        wilson95=L.wilson(r["v41_false_reported"], r["T"])) for r in nonc],
        rows=[{k: r[k] for k in ("group", "name", "setting", "T", "v41_false_reported", "rev1_false_reported",
                                 "v41_success", "v41_partial", "v41_noconc", "stop_v41", "v41_runB", "v41_validB",
                                 "A_kfg", "B_kfg", "raw_false_campaigns_B", "A_kfg_logE_max") if k in r} for r in rows])
    # verdict (scope: tools + pipeline/tool error types + common-mode kf_gap families, registered v4.1 procedure)
    ok = dict(
        registration_unchanged=R["registration"]["sha256_start"] == R["registration"]["sha256_end"] == L.REG_SHA_START,
        export=(t2["row_join"]["rows_v_eq_u_xor5"] == 8192 and t2["get_counts_not_used"] and
                t2["row_order_preserved"] == "20/20" and t2["export_refusals_expected_refused_all"] and
                t2["v41_jobB_aer"]["pairing_by_law_correct_up_to_identical_laws"] == 17 and
                all(v.startswith("REFUSED") for v in t2["v41_reorder_refusals"].values())),
        budget=(t3["caps_equal"] and t3["w10_next_job_cap_grid"]["cap_mismatch_vs_own"] == 0 and
                t3["budget_hw_grid"]["own_no_but_hw_submits"] == 0 and t3["budget_hw_grid"]["hw_total_over_480"] == 0),
        referee=(R["referee_states"]["agree"] == R["referee_states"]["n_states"] and cm["n_agree"] == cm["n_campaigns"]
                 and cx["n_agree"] == cx["n_campaigns"]),
        kfg=t4["kfg_vs_own"]["alarm_mismatch"] == 0 and t4["kfg_vs_own"]["max_abs"] < 1e-9,
        pub_order=(t4["order_derivation"]["own_equal"] == t4["order_derivation"]["n"] and
                   not t4["order_verify_unexpected"]),
        prejob_no_false_start_on_faults=all(m["case"] in ("remaining_nan",) for m in t4["prejob_mismatches"]),
        isa_audit=(agg["n_harmful_missed"] == 0 and (R["isa_audit"]["wrong_missed_harmful"] or 0) == 0
                   and set(isa) == {"benign", "faults1", "faults2", "wrong"}),
        pipeline_scoped_zero=R["pipeline"]["scoped"]["v41_false_reported"] == 0)
    R["checks"] = ok
    R["verdict_scoped"] = "MET" if all(ok.values()) else "NOT MET"
    R["noncommon_families_blocked"] = all(r["v41_false_reported"] == 0 for r in nonc)
    R["verdict"] = dict(
        H8=R["verdict_scoped"],
        H8_scope="tools + pipeline/tool error types + kf_gap common-mode families, registered v4.1 procedure",
        conditions=[
            "decode commitment recompute (chain R s4g_referee.committed) must run before referee_v41 in the v4.1-aligned "
            "chain (referee_v41 alone accepted a decode changed after publication: t5b)",
            "registered + hardened ISA audits on the exact ISA circuits before every job (PRE, A, B); referee_v41 does not "
            "check audit receipts or the pre-job START",
            "non-common-mode key-free noise (targets only, circuit-bound C2, slot-bound) is not blocked by v4.1"],
        kf_gap_noncommon_mode="NOT MET (known limitation of the minimal v4.1; outside H8 pipeline-error scope and C_tau)")
    R["registration_sha256_start_end"] = [R["registration"]["sha256_start"], R["registration"]["sha256_end"]]
    L.dumpj(R, os.path.join(L.HERE, "results.json"))
    print(json.dumps(dict(checks=ok, verdict_scoped=R["verdict_scoped"], pipeline=R["pipeline"]["scoped"],
                          noncommon=R["pipeline"]["noncommon"], isa=agg, isa_wrong=R["isa_audit"]["wrong_missed_harmful"],
                          isa_benign=R["isa_audit"]["benign"]), indent=1))


if __name__ == "__main__":
    main()
