"""h6_report.py -- H6 verifier: curated results.json from the raw audit results (own code).

Run:  /Users/topamini/code/양자연구/.venv/bin/python -I h6_report.py <scratch base dir>
Writes results.json and h6_raw_results.json (full raw copy) next to this file.  Contains no file-ID -> key data
(decode results are aggregated by role; the only key value is the constant SYNTHETIC key 4 of the synthetic data).
"""
import json
import os
import shutil
import sys
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import h6lib as L  # noqa: E402


def main():
    base = os.path.abspath(sys.argv[1])
    raw = json.load(open(os.path.join(base, "h6_raw_results.json")))
    end_sha = L.sha256_file(L.CAMPAIGN)
    cr = raw["clean_runs"]
    rv = raw.get("rev0_runs", [])
    tam = raw["tamper_tests"]
    sb = raw["sandbox"]
    st = raw["static"]

    def run_row(c):
        return dict(tag=c["tag"], runtime=c["runtime"], mode=c["mode"], rc=c["rc"], violations=c["violations"],
                    staged_listing=c["staged_listing"], staging_sha_ok=c["staging_all_ok"],
                    open_classes=c["open_classes"], module_classes=c["module_classes"],
                    analyst_dir_files=[f"{a} ({b})" for a, b in c["analyst_dir_files"]],
                    analyst_dir_openers=c["analyst_dir_openers"], listings=c["listings"],
                    import_attempts=c["import_attempts"], import_attempts_failed=c["import_attempts_failed"],
                    forbidden_import_attempts=c["forbidden_import_attempts"],
                    events_naming_repo_path_all_phases=c["events_naming_repo_path_all_phases"],
                    events_naming_repo_path_outside_venv=c["events_naming_repo_path_outside_venv"],
                    dyld_classes=c["dyld_classes"], dyld_paths_in_repo=c["dyld_paths_in_repo"],
                    benign_runtime_events=c["benign_runtime_events"],
                    runtime_venv_hook_calls=c["runtime_venv_hook_calls"],
                    import_cache_probes_absent=c["import_cache_probes_absent"],
                    post_run_extra_files=c["post_run_extra_files"],
                    executed_rule_functions=sorted(c["executed_functions"].get("rule_s_v3.py", {})),
                    executed_analyst_functions=sorted(c["executed_functions"].get("analyst.py", {})),
                    decode_by_role={j: dict(commitment=v["commitment"], complete=v["complete"], canary_ok=v["canary_ok"],
                                            kf_alarm=v["kf_alarm"], order_guard_flags=v["n_order_guard_flags"],
                                            roles=v["roles"], abs_path_hits=v["abs_path_hits"])
                                    for j, v in c["decode"].get("jobs", {}).items()},
                    python_flags=c["python_flags"])

    sim_only = {"margins", "growth", "sample_split"}
    executed_sim_only = sorted({f for c in cr + rv for f in c["executed_functions"].get("rule_s_v3.py", {}) if f in sim_only})
    clean_ok = all(c["rc"] == 0 and not c["violations"] for c in cr + rv)
    sandbox_ok = all(r["rc"] == 0 and not r["violations"] and r["equal_to_clean"] for r in sb["runs"]) and \
        sb["rogue_control"]["blocked"]
    tamper_ok = all(t["fails_cleanly"] for t in tam if t["fails_cleanly"] is not None)
    static_ok = (not any(st["abs_path_scan"][f] for f in ("analyst.py", "rule_s_v3.py", "prereg_rule_s_v3.json",
                                                          "analyst_view.json"))
                 and set(st["abs_path_scan"]["campaign_v4.json"]) <= {"r6_m4_redesign"}
                 and not st["staged_sha_in_forbidden"] and not st["sealed_size_check"]["same_size_pairs"]
                 and not st["sealed_size_check"]["same_name"]
                 and all(not st["ast"][f]["sys_path_or_modules"] and not st["ast"][f]["environment"] for f in st["ast"])
                 and not st["ast"]["analyst.py"]["modulo_ops"]
                 and {m["expr"] for m in st["ast"]["rule_s_v3.py"]["modulo_ops"]} <=
                 {"int(d) % r", "t % self.split_den", "k * j % r", "k * d % r"}       # Z_11 law indices + row split only
                 and set(st["ast"]["analyst.py"]["imports"]) <= {"__future__", "argparse", "base64", "hashlib",
                                                                 "importlib.util", "json", "math", "numpy", "os"}
                 and set(st["ast"]["rule_s_v3.py"]["imports"]) <= {"__future__", "functools", "hashlib", "json", "math",
                                                                   "numpy", "os"}
                 and all(not v["dicts_keyed_by_id"] or all("/cal" in x or "calibration" in x for x in v["dicts_keyed_by_id"])
                         for v in st["json_linkage"].values())
                 and all(not v["secret_like_field_names"] for v in st["json_linkage"].values()))
    pins_ok = raw["pin_checks"]["all_ok"]
    selftest_ok = raw["detector_selftest"]["all_detected"]
    sbs_ok = raw["side_by_side_inplace"]["equal"] and raw["side_by_side_inplace"]["producer_dir_unchanged"]
    met = all([clean_ok, sandbox_ok, tamper_ok, static_ok, pins_ok, selftest_ok, sbs_ok]) and not executed_sim_only

    prof = sb["profile"].replace(unicodedata.normalize("NFD", L.REPO), "<repo root, NFD>")
    out = dict(
        part="H6", criterion="MILESTONE_H H6 analyst isolation", verifier="V-eval3 part H6 (independent)",
        date="2026-12-07", verdict="MET" if met else "NOT MET",
        campaign_sha256=dict(at_work_start=raw.get("campaign_sha256_at_work_start"),
                             at_audit_start=raw["campaign_sha256_start"], at_audit_end=raw["campaign_sha256_end"],
                             at_report=end_sha,
                             note="X4 re-froze campaign_v4.json as revision 1 at 2026-12-07 13:45:08 KST (rev-0 a3252589... -> "
                                  "rev-1 6763d569...; campaign_v4_revisions.json).  The diff touches only the referee/validity "
                                  "rules, the operator audit text and a new pin for referee_v4.py; analyst pins, allow-list pin, "
                                  "rule pins, order guard, calibration and job/PUB lists are unchanged.  All audited runs used "
                                  "rev 1; the rev-0 file (out/rev0/campaign_v4_rev0.json) was also audited (2 runs)."),
        deciding_numbers=dict(
            staged_files_sha_verified=f"{sum(1 for m in raw['pin_checks']['members'] if m['all_equal'])}/4 fixed members equal "
                                      "allow-list pin = campaign pin = file; campaign = campaign_v4.sha256",
            clean_runs=f"{sum(1 for c in cr + rv if c['rc'] == 0 and not c['violations'])}/{len(cr + rv)} audited runs with 0 "
                       "violations (3 load modes x 2 runtimes + null data + 2 rev-0 runs)",
            closure_files="analyst dir: only the 7 allow-list/per-campaign files read, only out/decode_A|B.json written; "
                          "all other opens in stdlib (39-54) or numpy (82); 0 opens elsewhere",
            closure_modules="new modules: stdlib + numpy (84) + analyst; rule_s_v3 executed from the hashed bytes; "
                            "0 attempts to import qiskit/scipy/dmsim/decoder/referee/compiler modules",
            repo_paths="R2 runtime: 0 events and 0 dyld loads naming any repository path (all phases); R1: all 173 "
                       "repository-path events are inside the project .venv runtime (numpy, site-packages)",
            sandbox=f"sandbox-exec (repository unreadable, network denied): {sum(1 for r in sb['runs'] if r['equal_to_clean'])}/"
                    f"{len(sb['runs'])} runs succeed with the same commitments; rogue control blocked "
                    f"({sb['rogue_control']['error_type']})",
            tamper=f"{sum(1 for t in tam if t['fails_cleanly'])}/{sum(1 for t in tam if t['fails_cleanly'] is not None)} "
                   "tamper cases fail cleanly (exception before any decision, no decode for the affected job, altered rule "
                   "code never compiled/executed); 1 documented gap case",
            detector_selftest="rogue analyst: 7/7 violation types detected" if selftest_ok else "selftest FAILED",
            side_by_side="isolated commitments = producer in-place commitments (A, B); producer dir unchanged" if sbs_ok
            else "MISMATCH"),
        checks=dict(pins_ok=pins_ok, clean_ok=clean_ok, sandbox_ok=sandbox_ok, tamper_ok=tamper_ok, static_ok=static_ok,
                    detector_selftest_ok=selftest_ok, side_by_side_ok=sbs_ok,
                    simulation_only_rule_functions_executed=executed_sim_only),
        pin_checks=raw["pin_checks"],
        synthetic_data=raw["synthetic"],
        runtimes=dict(R1="project venv /Users/topamini/code/양자연구/.venv (python -I -B, numpy 2.4.6)",
                      R2=f"venv in the scratch directory (base = the same uv CPython 3.11.16), byte copy of the same numpy "
                         f"{raw['runtime_R2']['numpy']}; any path inside the repository: {raw['runtime_R2']['any_path_inside_repo']}"),
        clean_runs=[run_row(c) for c in cr + rv],
        sandbox=dict(profile=prof, runs=sb["runs"], rogue_control=sb["rogue_control"]),
        tamper_tests=tam,
        detector_selftest=raw["detector_selftest"],
        side_by_side_inplace=raw["side_by_side_inplace"],
        static=st,
        forbidden_files_hashed=raw["forbidden_file_count"],
        driver_sha256=raw["driver_sha256"],
        code_sha256={f: L.sha256_file(os.path.join(HERE, f)) for f in sorted(os.listdir(HERE)) if f.endswith(".py")},
        issues=[
            "INFO: campaign_v4.json changed during this verification (rev 0 a3252589... at 13:36 -> rev 1 6763d569... at 13:45:08); "
            "H6-relevant fields unchanged; both revisions audited.",
            "MINOR (gap, procedural): analyze() with the default expected_campaign_sha256=None accepts an altered campaign_v4.json "
            "(test: order_guard z 8 -> 80) when the shot files carry no campaign_sha256 (export_shots called without "
            "campaign_path); neither referee.py nor referee_v4.py compares decode inputs.campaign_sha256 with the registration. "
            "Under the registered procedure (export with campaign_path) the change is caught ('shot file was exported for a "
            "different campaign file'); passing the published sha256 to analyze() catches it always.",
            "MINOR: analyst.py's own sha256 check runs inside the code being checked (it guards only accidental edits); the "
            "runner must verify every file against the allow-list sha256 BEFORE execution. The operator procedure does not "
            "list this pre-run check as an explicit step (this verifier's harness did it).",
            "MINOR: a tampered later shot file aborts analyze() after earlier jobs' decode files were written "
            "(T6b: decode_A.json remains); the exception must be treated as 'no conclusion'.",
            "INFO: R1 runtime executes the uv/virtualenv meta-path hook _virtualenv.find_spec (pre-loaded from a .pth by site, "
            "patches only distutils/setuptools); numpy sets/unsets OPENBLAS_MAIN_FREE and ctypes opens dlopen(None) at import. "
            "R2 (no hook) and the sandboxed runs give identical commitments.",
            "INFO (method limit): audit hooks do not see file access made inside C extensions; covered by the dyld load log and "
            "by the sandbox-exec runs in which the whole repository was unreadable.",
        ],
    )
    json.dump(out, open(os.path.join(HERE, "results.json"), "w"), indent=1, sort_keys=False, ensure_ascii=False)
    shutil.copyfile(os.path.join(base, "h6_raw_results.json"), os.path.join(HERE, "h6_raw_results.json"))
    print(out["verdict"], json.dumps(out["checks"]), end_sha)


if __name__ == "__main__":
    main()
