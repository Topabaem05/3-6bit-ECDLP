"""p9_results.py -- results.json of w13 / PART protocol (aggregates only; no file IDs paired with keys).

Also runs the pinned leak scanner (w10_tools/leakscan.py, sha256 checked against the rev-1 pin) over this directory
(referee_sealed/ is skipped by the scanner) and checks that rev 1 and every upstream pin are unchanged.
Run: python -I -B p9_results.py
"""
import os
import subprocess
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import v41lib as V  # noqa: E402


def main():
    c, csha = V.WS.load_campaign()
    ls = os.path.join(V.W10, "leakscan.py")
    assert V.sha256_file(ls) == c["pins"]["w10_tools/leakscan.py"]
    out_ls = os.path.join(V.OUT, "p9_leakscan.json")
    pr = subprocess.run([V.PY, "-I", "-B", ls, "--sealed", os.path.join(V.W8, "referee_sealed", "sealed_manifest.json"),
                         HERE, "--json", out_ls], capture_output=True, text=True)
    leak = V.loadj(out_ls)
    p0 = V.loadj(os.path.join(V.OUT, "p0_selftest.json"))
    p1 = V.loadj(os.path.join(V.OUT, "p1_prejob.json"))
    p2 = V.loadj(os.path.join(V.OUT, "p2_kfg_honest.json"))
    p3 = V.loadj(os.path.join(V.OUT, "p3_oc.json"))
    p4 = V.loadj(os.path.join(V.OUT, "p4_stress.json"))
    p5 = V.loadj(os.path.join(V.OUT, "p5_chain.json"))
    p6 = V.loadj(os.path.join(V.OUT, "p6_budget.json"))
    frag = V.loadj(os.path.join(HERE, "campaign_v4_1_protocol_fragment.json"))
    sc = p3["scenarios"]
    H3 = p3["h3"]["thresholds"]
    res = dict(
        title="w13 / PART protocol: campaign v4.1 protocol items (1) KF-G, (2) Job B PUB-order randomisation, "
              "(3) calibration pre-job; caps / budget; OC; stress families; draft fragment",
        date="2026-12-07", simulation_only=True, submitted_to_ibm=False, credentials_used=False, git_used=False,
        base_registration=dict(file="w11_campaign_v4/campaign_v4.json", sha256=csha, unchanged=True),
        decision="MILESTONE_H H-D6 (F-C not adopted; frames hook disabled)",
        fragment=dict(file="campaign_v4_1_protocol_fragment.json",
                      sha256=V.sha256_file(os.path.join(HERE, "campaign_v4_1_protocol_fragment.json")),
                      status=frag["status"], pins_add=frag["pins_add"],
                      job_b_order_commitment_DRAFT=frag["new_blocks"]["job_b_pub_order"]["commitment_sha256"],
                      not_in_this_fragment=frag["not_in_this_fragment"]),
        item1_kf_g=dict(
            alpha_KF=frag["new_blocks"]["kf_g"]["alpha_KF"], threshold_log_E=frag["new_blocks"]["kf_g"]["threshold_log_E"],
            module_sha256=frag["new_blocks"]["kf_g"]["module_sha256"],
            wrapper_sha256=frag["new_blocks"]["kf_g"]["wrapper_sha256"],
            equality_with_kf_gap=dict(vs_mitigation=p0["kfg_equality"]["max_abs_diff_vs_mitigation_kfg"],
                                      vs_check=p0["kfg_equality"]["max_abs_diff_vs_check_clib"],
                                      tables=p0["kfg_equality"]["tables"]),
            honest_false_stop_per_table={s: dict(alarms=v["alarms_alpha_1em3"], tables=v["tables"],
                                                 max_logE=v["logE_max"],
                                                 campaign_upper95=v["campaign_two_tables_upper95"])
                                         for s, v in p2["settings"].items()},
            physics_in_and_out_of_region={k: dict(alarms=v["alarms_alpha_1em3"], tables=v["tables"], max_logE=v["logE_max"])
                                          for k, v in p2["physics"].items()},
            end_to_end_kf_g_stops=p3["kf_g_stops_total"], end_to_end_kf_g_b_invalid=p3["kf_g_b_invalid_total"]),
        item2_pub_order=dict(module_sha256=frag["new_blocks"]["job_b_pub_order"]["module_sha256"],
                             deterministic=p0["pub_order"]["deterministic"],
                             uniformity=p0["pub_order"]["uniformity"],
                             tamper_unit=p0["pub_order"]["tamper_all_as_expected"],
                             chain_tamper=p5["tamper"], chain_tamper_ok=p5["tamper_all_blocked_as_expected"],
                             operator_refusals=p5["operator_refusals"]),
        item3_prejob=dict(circuits=p1["circuits"], thresholds={r: dict(count=v["count_threshold"], rate=v["rate_threshold"],
                                                                       circuit=v["circuit"], rule=v["rule"])
                                                               for r, v in p1["thresholds"].items()},
                          alpha_pre=p1["alpha_pre"], corner=p1["corner"], summary=p1["summary"],
                          p_do_not_start={m: {s: p1["table"][f"{m}|{s}"]["p_do_not_start_rules"] for s in p1["settings"]}
                                          for m in p1["mechanisms"]},
                          budget=p1["budget"], chain_tests=p5["prejob"]["summary"],
                          chain_all_as_expected=p5["prejob"]["all_as_expected"]),
        budget=dict(caps=p6["caps"], c_star_ms=p6["c_star_ms"], caps_equal_rev1=p6["caps_equal_rev1"], paths=p6["paths"],
                    hard_budget_ok=p6["hard_budget_ok"], allowance=p6["allowance"], rules=p6["rules"]),
        operating_characteristic={s: dict(trials=v["trials"], v4_success=v["v4"]["n_success"],
                                          v41_success=v["v41"]["n_success"], v41_wilson95=v["v41"]["wilson95_success"],
                                          v41_false_cert=v["v41"]["false_cert_campaigns_reported"],
                                          v41_stop_at_A=v["v41"]["n_stop_at_A"], v41_invalid_B=v["v41"]["n_invalid_B"],
                                          kf_g_stops=v["gate_reasons_A"]["kf_g_A"],
                                          kf_g_b_invalid=v["kf_g_B_alarms_in_run_trials"],
                                          paired_difference=v["paired_difference"],
                                          min_p_cert_correct_key=v["v41"]["min_p_cert_correct_key"],
                                          h3_threshold=H3.get(s), h3_pass_wilson_lower=v["v41"].get("h3_pass_wilson_lower"))
                                  for s, v in sc.items()},
        h3=p3["h3"],
        stress=[dict(point=r["point"], setting=r["setting"], trials=r["trials"],
                     v4_false_cert=r["v4"]["false_cert_campaigns"], v4_wilson95=r["v4"]["wilson95"],
                     v41_false_cert=r["v41"]["false_cert_campaigns"], v41_wilson95=r["v41"]["wilson95"],
                     raw_false_v4=r["defences"]["v4"]["raw_false_trials"],
                     raw_false_v41=r["defences"]["v41"]["raw_false_trials"],
                     kf_g_fire_A=r["defences"]["kf_g_A_fire_rate"], kf_g_fire_B=r["defences"]["kf_g_B_fire_rate"])
                for r in p4["points"]],
        chain_identity=dict(identical=p5["identical"], n_trials=p5["n_trials"], n_trials_with_B=p5["n_trials_with_B"],
                            mismatches=p5["mismatches"], max_abs_delta_kfg_logE=p5["max_abs_delta_kfg_logE_A_and_B"],
                            closure_audit_ok=p5["closure_audit"]["ok"],
                            test_registration_sha256=p5["test_campaign_sha256"]),
        selftest=dict(all_ok=p0["all_ok"], provenance=p0["provenance"], stress_laws=p0["stress_laws"]),
        leakscan=dict(returncode=pr.returncode, n_files=leak["n_files_scanned"], n_findings=leak["n_findings"]),
        theory_note=frag["replace_blocks"]["theory"]["v4_1_protocol_note"],
        knowledge_base="llm-wiki CLI path and Hindsight endpoint unavailable (ECONNREFUSED); project files only",
        outputs_hashes={f: V.sha256_file(os.path.join(HERE, f)) for f in sorted(
            ["campaign_v4_1_protocol_fragment.json", "analyst_allowlist_v4_1_DRAFT.json", "PROVENANCE.json",
             "kfg_v41.py", "analyst_v41.py", "pub_order_v41.py", "operator_v41.py", "referee_v41.py", "prejob_v41.py",
             "v41lib.py", "v41sim.py", "p0_selftest.py", "p1_prejob.py", "p2_kfg_honest.py", "p3_oc.py", "p4_stress.py",
             "p5_chain.py", "p6_budget.py", "p8_fragment.py", "p9_results.py", "circuits/KF0.qasm", "circuits/CALZ.qasm",
             "circuits/CALT.qasm", "circuits/CALZXT.qasm"] +
            [f"out/{x}" for x in sorted(os.listdir(V.OUT)) if x.endswith(".json")])},
        note="per-key values in KEY order; no file ID is paired with a key anywhere in this directory (pinned leakscan "
             "0 findings); the draft Job B order seed lives only in referee_sealed/ (git-ignored) and is SIMULATION ONLY")
    V.check_upstream()
    V.dumpj(res, os.path.join(HERE, "results.json"))
    print("leakscan", leak["n_findings"], "| chain identical", p5["identical"], "| H3", p3["h3"], "| selftest", p0["all_ok"])


if __name__ == "__main__":
    main()
