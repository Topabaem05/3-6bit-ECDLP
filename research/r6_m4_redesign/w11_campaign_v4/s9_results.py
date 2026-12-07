"""s9_results.py -- assemble results.json of track X4 and run the leak scan over every non-sealed file (task item 6).

Simulation only.  Reads out/*.json (aggregates only), records sha256 of every script and output, and runs X3's leak
scanner (w10_tools/leakscan.py, pinned) with BOTH sealed maps of X1 (H-direct and L-direct) as input over: the
registration files (campaign_v4.json, analyst_view.json, analyst_allowlist_v4.json), every script, RESULTS.md,
results.json, out/*, logs/* and circuits/* of this directory.  Writes out/s9_leakscan.json and results.json.
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s9_results.py
"""
import glob
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import w11lib as L  # noqa: E402

SEALED = [os.path.join(L.W8, "referee_sealed", "sealed_manifest.json"),
          os.path.join(L.W8, "referee_sealed", "ldirect_sealed_manifest.json")]


def files_to_scan():
    pats = ["*.py", "*.md", "*.json", "*.sha256", "out/*", "out/rev0/*", "logs/*", "logs/rev0/*", "circuits/*"]
    fs = []
    for p in pats:
        fs += [f for f in glob.glob(os.path.join(HERE, p)) if os.path.isfile(f)]
    return sorted(set(fs))


def leakscan(paths):
    args = [L.PY, "-I", os.path.join(L.W10, "leakscan.py")]
    for s in SEALED:
        args += ["--sealed", s]
    jout = os.path.join(L.OUT, "s9_leakscan.json")
    args += ["--rel-to", L.R6, "--json", jout] + paths
    pr = subprocess.run(args, capture_output=True, text=True)
    rep = L.loadj(jout) if os.path.exists(jout) else {}
    return pr.returncode, rep


def g(name):
    p = os.path.join(L.OUT, name)
    return L.loadj(p) if os.path.exists(p) else None


def main():
    c = L.loadj(os.path.join(HERE, "campaign_v4.json"))
    csha = open(os.path.join(HERE, "campaign_v4.sha256")).read().split()[0]
    oc, bud, nul, pe, aer, ld, isa, ch = (g(n) for n in ("s2_oc.json", "s3_budget.json", "s4_nulls.json",
                                                         "s5_pipeline_errors.json", "s6_aer_check.json",
                                                         "s7_ldirect.json", "s8_isa_audit.json", "s2b_chain_check.json"))
    s0, s0b, s0c = g("s0_prefreeze.json"), g("s0b_stage_errors.json"), g("s0c_second_attempt.json")
    ce = g("s2c_chain_errors.json")
    revs = L.loadj(os.path.join(HERE, "campaign_v4_revisions.json"))
    res = dict(
        track="R6 / X4 (w11_campaign_v4): campaign v4 assembled, frozen and simulated end to end",
        simulation_only=True, ibm_submissions=0, credentials_used=False,
        milestone_items=["H2", "H3", "H4", "H5 (empirical part)", "H8 (part)"],
        registration=dict(campaign_v4_sha256=csha, caps_s={j["name"]: j["max_execution_time_s"] for j in c["jobs"]},
                          shots={j["name"]: sum(p["shots"] for p in j["pubs"]) for j in c["jobs"]},
                          n_pubs={j["name"]: len(j["pubs"]) for j in c["jobs"]}, paths=c["paths"],
                          second_attempt=c["second_attempt"]["registered"], pins=c["pins"],
                          analyst=c["analyst"], design_screens=c["design_screens"]),
        prefreeze=dict(
            canary=dict(invisible_to_CALA_CALB=s0["invisible_to_CALA_CALB"], invisible_to_CALA_CALD=s0["invisible_to_CALA_to_CALD"],
                        dangerous_union=s0["n_dangerous_union"], mc_totals=s0["mc_totals"], decision=s0["decision"]),
            stage_errors=dict(summary=s0b["summary"], audit=s0b["audit"], decision=s0b["decision"]),
            second_attempt=dict(decision=s0c["decision"], caps=s0c["caps_with_second_attempt_1p5x_pess"])),
        operating_characteristic=dict(h3=oc["h3"], false_certifications=oc["false_certifications_total"],
                                      trials_total=oc["trials_total"],
                                      scenarios={s: {k: v[k] for k in ("trials", "p_success", "wilson95_success", "outcomes",
                                                                        "p_stop_at_A", "stop_reasons", "invalidations",
                                                                        "false_cert_raw", "false_cert_reported",
                                                                        "min_p_cert_correct_key",
                                                                        "p_cert_correct_by_key_in_key_order",
                                                                        "gate_kat_pass_rate_by_key", "job_B",
                                                                        "qpu_usage_s", "kf_logEI_max_in_gate")}
                                                 for s, v in oc["scenarios"].items()}) if oc else None,
        chain_identity=dict(identical=ch["identical"], n_trials=ch["n_trials"], n_tables=ch["n_rule_s_tables_compared"],
                            mismatches=ch["mismatches"], closure_audit=dict(
                                bad=ch["closure_audit"]["opened_outside_isolated_dir_stdlib_numpy"],
                                forbidden_imports=ch["closure_audit"]["forbidden_imports"],
                                files=ch["closure_audit"]["files_opened_in_isolated_dir"]),
                            error_paths=dict(identical=ce["identical"],
                                             cases=[dict(kind=x["case"]["kind"], trials=x["trials"],
                                                         outcomes=x["referee_outcomes"], mismatches=x["mismatches"])
                                                    for x in ce["cases"]]) if ce else None) if ch else None,
        revisions=revs,
        budget=dict(worst_sum_caps_s=bud["worst_sum_caps_s"], h4_hard_caps_ok=bud["h4_hard_caps_ok"],
                    h4_expected_within_caps=bud["h4_expected_within_caps"], x3_tool_agrees=bud["x3_tool_agrees_with_own"],
                    paths=bud["paths"], jobs=bud["jobs"], min_job_cut_break_even_ms=bud["min_job_cut_break_even_ms"],
                    min_path_break_even_ms=bud["min_path_break_even_ms"],
                    rolling_cap_examples=bud["rolling_cap_examples"]) if bud else None,
        nulls=dict(totals=nul["totals"], all_zero_false=nul["all_zero_false"],
                   rows=[{k: r[k] for k in ("kind", "setting", "tables", "false_cert", "cert_any", "indep_reject",
                                            "kf_alarm", "kf_alarm_rate", "max_logEI", "max_pair_margin_wrong")}
                         for r in nul["rows"]]) if nul else None,
        pipeline_errors=dict(h8=pe["h8_summary"], e_list=pe["part1_E_list"],
                             canary={k: v for k, v in pe["part2_canary"].items()},
                             stage=dict(single=pe["part3_stage_constant_wrong"]["single_target"],
                                        systematic={k: v for k, v in pe["part3_stage_constant_wrong"]["systematic"].items()
                                                    if k != "by_error"}),
                             e1=pe["e1_swapped_circuits_by_key_in_key_order"]) if pe else None,
        isa_audit=dict(delivered_ok=isa["delivered_audit_ok"], n=isa["n"], by_level=isa["by_level"],
                       mutations=isa["mutations_level1"]) if isa else None,
        aer=dict(h7_like=aer["h7_like"], per_setting={s: {k: v[k] for k in ("max_abs_delta_eta", "max_abs_delta_p_at_8192",
                                                                             "max_abs_delta_p_steep", "n_steep_points",
                                                                             "kf", "campaign")}
                                                      for s, v in aer["per_setting"].items()}) if aer else None,
        ldirect_report_only={N: dict(caps=v["caps"], c_star_ms=v["c_star_ms"], caps_cover=v["caps_cover_expected_costs"],
                                     path_costs=v["path_costs"],
                                     p_success={s: x["p_success"] for s, x in v["scenarios"].items()},
                                     false_cert={s: x["false_cert_raw"] for s, x in v["scenarios"].items()})
                             for N, v in ld["by_N"].items()} if ld else None,
    )
    arts = {}
    for f in files_to_scan():
        rel = os.path.relpath(f, HERE)
        if rel in ("results.json", "out/s9_leakscan.json"):
            continue
        arts[rel] = L.sha256_file(f)
    res["artifacts_sha256"] = arts
    res["reproduce"] = [
        "cd /Users/topamini/code/양자연구/research/r6_m4_redesign/w11_campaign_v4",
        "P=/Users/topamini/code/양자연구/.venv/bin/python; export OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1",
        "$P -I s0_prefreeze.py 10 2000        # canary screen + CALC/CALD laws and QASM (~6 min)",
        "$P -I s0b_stage_errors.py 5          # one-stage-wrong compile errors, laws + audit (~8 min)",
        "$P -I s0c_second_attempt.py 6 2000   # second-attempt screen (~1 min)",
        "$P -I s1_freeze.py                   # build + freeze campaign_v4.json (refuses to overwrite)",
        "$P -I s2_oc.py 9 10000 2000          # operating characteristic (~2 min)",
        "TMPDIR=<scratch> $P -I s2b_chain_check.py 200   # identity with the pinned tool chain (~3-11 min)",
        "TMPDIR=<scratch> $P -I s2c_chain_errors.py 40   # identity on error paths (~4 min)",
        "$P -I s3_budget.py                   # hard budget table",
        "$P -I s4_nulls.py 9 1.0              # nulls at N = 8,192 (~5 min)",
        "$P -I s5_pipeline_errors.py 9 2000   # pipeline errors (~10 min)",
        "$P -I s6_aer_check.py 8 2000 2000    # Aer vs dmsim P(cert) (~5 min)",
        "$P -I s7_ldirect.py 8 2000           # L-direct fallback, report only (~6 min)",
        "$P -I s8_isa_audit.py 4              # audit on transpiled ISA circuits (~1.5 min)",
        "$P -I s9_results.py                  # results.json + leak scan",
    ]
    rp = os.path.join(HERE, "results.json")
    L.dumpj(res, rp)
    rc, rep = leakscan(files_to_scan())
    res["leakscan"] = dict(exit_code=rc, n_files_scanned=rep.get("n_files_scanned"), n_findings=rep.get("n_findings"),
                           by_type=rep.get("by_type"), files_flagged=rep.get("files_flagged"),
                           sealed_maps=["w8_hdirect/referee_sealed/sealed_manifest.json",
                                        "w8_hdirect/referee_sealed/ldirect_sealed_manifest.json"])
    L.dumpj(res, rp)
    rc2, rep2 = leakscan([rp])
    print("leakscan", res["leakscan"], "| results.json rescan", rc2, rep2.get("n_findings"))


if __name__ == "__main__":
    main()
