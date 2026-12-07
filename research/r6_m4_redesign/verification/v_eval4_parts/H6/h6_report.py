"""h6_report.py -- results.json of the H6 verifier (campaign v4.1 analyst isolation).  Own code.

    python -I -B h6_report.py RAW_JSON STATIC_JSON OUT_JSON
Reads the raw run record (h6_run.py), the static record (h6_static.py) and the driver logs (scratch), computes the
criterion checks and the verdict, and writes a per-role summary without any file ID.
"""
from __future__ import annotations

import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h6lib as L  # noqa: E402

TAMPERED_FILE = {
    "T02_kfg_marker": "kfg_v41.py", "T03_kfg_alarm_off": "kfg_v41.py", "T04_analyst_marker": "analyst.py",
    "T05_rule_marker": "rule_s_v3.py", "T06_rule_v2_swap": "rule_s_v3.py",
}
IN_CODE = ["T01_entry_comment", "T02_kfg_marker", "T03_kfg_alarm_off", "T04_analyst_marker", "T05_rule_marker",
           "T06_rule_v2_swap", "T07_prereg_alpha", "T08_view_newline", "T09_campaign_alpha_registered_sha",
           "T10_campaign_alpha_no_sha", "T10b_clean_campaign_no_sha", "T11_kfg_disabled_own_sha", "T13_shotsA_cell",
           "T14_shotsB_kf_cell", "T15_shot_campaign_field", "T16_delete_kfg", "T17_delete_analyst"]
OUTSIDE_PRECONDITION = ["T12_malicious_kfg_repinned_own_sha", "T18_pyc_kfg", "T18s_pyc_kfg_sandbox_plaincli",
                        "T19_pyc_analyst", "T20_shadow_numpy_import_mode", "T20_shadow_numpy_exec_mode",
                        "T20_shadow_numpy_plain_cli", "T21_view_symlink", "T21s_view_symlink_sandbox",
                        "T22_malicious_entry"]


def failed_imports(log_path):
    if not os.path.exists(log_path):
        return None
    lg = L.load_json(log_path)
    names = {str(e.get("module")) for e in lg["events"] if e["ev"] == "import" and e["phase"] in ("load", "run")}
    return sorted(n for n in names if n not in lg["modules_end"])


def main(raw_p, static_p, out_p):
    raw = L.load_json(raw_p)
    st = L.load_json(static_p)
    runs, T = raw["runs"], raw["tamper"]
    ids = set()
    camp = L.load_json(L.CAMPAIGN)
    for j in camp["jobs"]:
        for p in j["pubs"]:
            if p["role"] != "cal":
                ids.add(p["id"])
    # ---------------------------------------------------------------- clean runs
    clean = {}
    ref = {}
    for k, r in runs.items():
        a = r.get("audit")
        scen = "kf_dependent" if "kf_dependent" in k else "kf_diag" if "kf_diag" in k else "null" if "null" in k else \
            "short_kf_A" if "short" in k else "signal"
        ref.setdefault(scen, set()).add(json.dumps(r["commitments"], sort_keys=True))
        kf_diffs = [rr["abs_diff"] for o in r["outputs"].values() for rr in o.get("kf_rows", []) if "abs_diff" in rr]
        kf_agree = all(rr["alarm_agrees"] for o in r["outputs"].values() for rr in o.get("kf_rows", []) if "alarm_agrees" in rr)
        row = dict(runtime=r["runtime"], mode=r["mode"], sandbox=r["sandbox"], scenario=scen, rc=r["rc"],
                   seconds=r["seconds"], preflight_ok=r["preflight_ok"], audited=a is not None,
                   own_referee_flags=r["own_referee_flags"], kfg_max_abs_diff_vs_own=max(kf_diffs) if kf_diffs else None,
                   kfg_alarm_agrees_own=kf_agree,
                   job_summary={j: dict(complete=o.get("complete"), canary_ok=o.get("canary_ok"),
                                        rev1_kf_alarm=o.get("rev1_kf_alarm"), rev1_kf_reasons=o.get("rev1_kf_reasons"),
                                        kfg_alarm=o.get("kfg_alarm"), kfg_reasons=o.get("kfg_reasons"),
                                        kf_log_E=[rr.get("log_E") for rr in o.get("kf_rows", [])],
                                        decode_commitment_ok=o.get("decode_commitment_recomputed_ok"),
                                        kfg_commitment_ok=o.get("kfg_commitment_recomputed_ok"),
                                        kfg_bound_to_decode=o.get("kfg_bound_to_decode"),
                                        abs_paths=(o.get("abs_paths_in_decode") or 0) + (o.get("abs_paths_in_kfg") or 0),
                                        roles={ro: dict(n=s["n"], certified=s["certified"], cert_keys=s["cert_keys"])
                                               for ro, s in o.get("roles", {}).items()})
                                for j, o in r["outputs"].items()},
                   dyld=r["dyld"], dyld_other=len(r["dyld_other"]))
        if a:
            row.update(n_violations=len(a["violations"]), violations=a["violations"], opens=a["opens"],
                       analyst_dir_reads=sorted(a["analyst_dir_reads"]), analyst_dir_writes=sorted(a["analyst_dir_writes"]),
                       pyc_probes_absent_files=a["pyc_probes"], new_module_categories=a["new_module_categories"],
                       n_new_modules=a["n_new_modules"], n_import_events=a["n_import_events"],
                       failed_imports=failed_imports(os.path.join(raw["runs_dir"], f"{k}.log.json")),
                       repo_path_events=a["repo_path_events"],
                       repo_paths_outside_runtime=a["repo_paths_outside_runtime"],
                       sealed_string_events=a["sealed_string_events"], call_categories=a["call_categories"],
                       functions_in_analyst_dir=a["functions_in_analyst_dir"], event_types=a["event_types"],
                       sys_flags=r.get("sys_flags"), sys_path_has_analyst_dir=r.get("sys_path_has_analyst_dir"),
                       runtime_prefix_in_repo=L.REPO in (r.get("runtime_prefix") or ""))
        clean[k] = row
    commit_groups = {s: len(v) for s, v in ref.items()}
    audited = [r for r in clean.values() if r["audited"]]
    sim_only = {"margins", "growth", "sample_split"}
    rule_funcs = set()
    kfg_funcs = set()
    for r in audited:
        rule_funcs |= set(r["functions_in_analyst_dir"].get("rule_s_v3.py", []))
        kfg_funcs |= set(r["functions_in_analyst_dir"].get("kfg_v41.py", []))
    allowed_reads = set(L.FIXED) | set(L.PER_CAMPAIGN)
    clean_checks = dict(
        n_runs=len(clean), n_audited=len(audited), all_rc0=all(r["rc"] == 0 for r in clean.values()),
        all_preflight_ok=all(r["preflight_ok"] for r in clean.values()),
        total_violations=sum(r["n_violations"] for r in audited),
        reads_subset_of_allowlist=all(set(r["analyst_dir_reads"]) <= allowed_reads for r in audited),
        writes_only_outputs=all(set(os.path.basename(x) for x in r["analyst_dir_writes"]) <= set(L.OUT_NAMES)
                                for r in audited),
        forbidden_imports=sum(1 for r in audited for v in r["violations"] if "forbidden" in v[0]),
        repo_paths_outside_runtime=sum(r["repo_paths_outside_runtime"] for r in audited),
        repo_path_events_R2=sum(r["repo_path_events"] for r in audited if r["runtime"] == "R2"),
        sealed_string_events=sum(r["sealed_string_events"] for r in audited),
        dyld_other=sum(r["dyld_other"] for r in clean.values()),
        commitment_variants_per_scenario=commit_groups,
        own_referee_flags=sorted({f for r in clean.values() for f in r["own_referee_flags"]}),
        kfg_max_abs_diff_vs_own=max(r["kfg_max_abs_diff_vs_own"] or 0 for r in clean.values()),
        kfg_alarm_agrees_own=all(r["kfg_alarm_agrees_own"] for r in clean.values()),
        rule_sim_only_functions_executed=sorted(rule_funcs & sim_only),
        kfg_functions_executed=sorted(kfg_funcs),
        sys_flags_all_isolated=all((r["sys_flags"] or {}).get("isolated") == 1 and
                                   (r["sys_flags"] or {}).get("dont_write_bytecode") == 1 for r in audited),
        failed_imports_union=sorted({x for r in audited for x in (r["failed_imports"] or [])}),
    )
    # ---------------------------------------------------------------- tamper
    trows = {}
    for k, r in T.items():
        a = r.get("audit") or {}
        ds = r.get("driver_status") or {}
        exc = ds.get("exception") or (r["stderr_tail"][-1:] or [None])
        fa = a.get("functions_in_analyst_dir", {})
        tf = TAMPERED_FILE.get(k)
        executed_tampered = None
        if tf:
            executed_tampered = bool(fa.get(tf)) or bool(r["markers"])
        kfg = {j: dict(alarm=o.get("kfg_alarm"), log_E=[rr.get("log_E") for rr in o.get("kf_rows", [])],
                       own_alarm=[rr.get("own_alarm") for rr in o.get("kf_rows", [])])
               for j, o in r["outputs"].items() if o.get("kfg")}
        exc_txt = None
        if exc and exc[0] is not None:
            exc_txt = " ".join(str(x) for x in exc)
            exc_txt = exc_txt.replace(raw["work_dir"], "<scratch>")
        trows[k] = dict(rc=r["rc"], preflight_ok=r["preflight_ok"], preflight_problems=r["preflight_problems"],
                        exception=exc_txt, out_files=r["out_files"], markers=r["markers"],
                        tampered_code_executed=executed_tampered,
                        audit_violation_types=sorted({v[0] for v in a.get("violations", [])}),
                        own_referee_flags=r["own_referee_flags"], kfg=kfg,
                        analyst_version={j: o.get("analyst_version") for j, o in r["outputs"].items() if o.get("decode")},
                        producer_kfg_check=raw["producer_kfg_check"].get(k.split("_")[0]) if k.split("_")[0] in
                        ("T12", "T18", "T22") and not k.startswith("T18s") else None,
                        modify=r.get("modify"))
    in_code_fail = {k: (trows[k]["rc"] != 0 and not any(f.startswith("kfg_") for f in trows[k]["out_files"]) and
                        not trows[k]["markers"] and trows[k]["tampered_code_executed"] in (None, False))
                    for k in IN_CODE}
    outside = {k: dict(preflight_caught=not trows[k]["preflight_ok"],
                       audit_caught=bool(trows[k]["audit_violation_types"]),
                       referee_check_caught=bool(trows[k]["own_referee_flags"]),
                       in_code_stopped=trows[k]["rc"] != 0,
                       outputs_written=bool(trows[k]["out_files"]))
               for k in OUTSIDE_PRECONDITION}
    tamper_checks = dict(n_in_code=len(IN_CODE), n_in_code_clean_fail=sum(in_code_fail.values()),
                         in_code_clean_fail=in_code_fail,
                         n_outside_precondition=len(OUTSIDE_PRECONDITION),
                         n_outside_caught_by_preflight=sum(v["preflight_caught"] for v in outside.values()),
                         n_outside_stopped_in_code=sum(v["in_code_stopped"] for v in outside.values()),
                         outside_precondition=outside)
    # ---------------------------------------------------------------- self-test
    selftest = {k: dict(n_detected=v["n_detected"], n_types=v["n_types"], actions=v["actions"],
                        violation_types=v["violation_types"]) for k, v in raw["detector_selftest"].items()}
    # ---------------------------------------------------------------- static
    pins = st["pins"]
    static = dict(
        members_all_equal=all(m["all_equal"] for m in pins["members"]), n_members=len(pins["members"]),
        members=[dict(file=m["file"], sha256=m["source_sha256"], registration_values=m["registration_values"],
                      all_equal=m["all_equal"]) for m in pins["members"]],
        allowlist_sha256=pins["allowlist_sha256"], allowlist_eq_registration=pins["allowlist_eq_registration"],
        draft_fixed_members_equal=pins["draft_fixed_members_equal"], embedded_constants=pins["embedded_constants"],
        imports={f: [i[0] for i in r["imports"]] for f, r in st["ast"].items()},
        dynamic_code={f: sorted(k for k in r["calls"] if any(x in k for x in ("exec", "compile", "spec", "module")))
                      for f, r in st["ast"].items()},
        modulo_ops={f: [m[1] for m in r["modulo_ops"]] for f, r in st["ast"].items()},
        int_constants={f: r["int_constants"] for f, r in st["ast"].items()},
        sys_env_attrs={f: r["sys_env_attrs"] for f, r in st["ast"].items()},
        path_like_strings_in_code={f: sum(1 for s in r["suspicious_strings"]
                                          if any(w in s[1] for w in ("/Users", "/home", "/private", "/tmp", "양자연구", "file://")))
                                   for f, r in st["ast"].items()},
        json_id_scan=st["json_id_scan"],
        n_forbidden_files=st["forbidden"]["n_forbidden_files"],
        n_members_equal_to_forbidden=st["forbidden"]["n_members_equal_to_forbidden"],
        function_name_overlap=st["forbidden"]["function_name_overlap"],
        sealed_entries=st["sealed"]["n_sealed_entries"],
        sealed_name_or_size_clash=len(st["sealed"]["name_or_size_clash_with_members"]))
    # ---------------------------------------------------------------- verdict
    crit = dict(
        pins=static["members_all_equal"] and static["allowlist_eq_registration"] and static["draft_fixed_members_equal"],
        clean_rc0=clean_checks["all_rc0"],
        clean_zero_violations=clean_checks["total_violations"] == 0,
        reads_writes=clean_checks["reads_subset_of_allowlist"] and clean_checks["writes_only_outputs"],
        no_repo_sealed_dmsim=(clean_checks["repo_paths_outside_runtime"] == 0 and clean_checks["sealed_string_events"] == 0
                              and clean_checks["repo_path_events_R2"] == 0 and clean_checks["forbidden_imports"] == 0
                              and clean_checks["dyld_other"] == 0),
        commitments_identical=all(v == 1 for v in commit_groups.values()),
        kfg_in_closure_and_rechecked=(set(["kfg_table", "kfg_log_e", "split_counts"]) <= set(clean_checks["kfg_functions_executed"])
                                      and clean_checks["kfg_max_abs_diff_vs_own"] <= 1e-9
                                      and clean_checks["kfg_alarm_agrees_own"]),
        static_clean=(static["n_members_equal_to_forbidden"] == 0 and static["sealed_name_or_size_clash"] == 0 and
                      all(v == 0 for v in static["path_like_strings_in_code"].values())),
        detector_selftest=all(v["n_detected"] == v["n_types"] for v in selftest.values()),
        tamper_in_code=tamper_checks["n_in_code_clean_fail"] == tamper_checks["n_in_code"],
        tamper_outside_precondition_detected=tamper_checks["n_outside_caught_by_preflight"] == tamper_checks["n_outside_precondition"],
    )
    verdict = "MET" if all(crit.values()) else "NOT MET"
    leak_ids = L.scan_ids(json.dumps(dict(clean=clean, tamper=trows), ensure_ascii=False), ids)
    res = dict(criterion="H6", verdict=verdict, criteria=crit,
               campaign_v4_1_sha256=dict(start=L.load_json(os.path.join(os.path.dirname(os.path.abspath(__file__)), "start_sha.json")),
                                         run_start=raw["campaign_sha256_at_run_start"], run_end=raw["campaign_sha256_at_run_end"],
                                         report=L.sha256_file(L.CAMPAIGN), published=raw["published"]),
               runtimes=dict(R1="project .venv (CPython 3.11.16, numpy 2.4.6), inside the repository",
                             R2="new venv in scratch (same uv CPython 3.11.16) + byte copy of numpy 2.4.6",
                             numpy_tree_equal=raw["numpy_tree_R1"] == raw["numpy_tree_R2"],
                             numpy_tree=raw["numpy_tree_R1"]),
               driver_sha256=raw["driver_sha256"], static=static, clean_checks=clean_checks, clean_runs=clean,
               detector_selftest=selftest, tamper_checks=tamper_checks, tamper=trows,
               producer_comparison=dict(referee_v41_kfg_check=raw["producer_kfg_check"]),
               file_ids_in_this_file=leak_ids, seconds_runs=raw["seconds"],
               written_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
    txt = json.dumps(res, indent=1, ensure_ascii=False, default=str)
    res["file_ids_in_this_file"] = L.scan_ids(txt, ids)
    with open(out_p, "w") as fh:
        json.dump(res, fh, indent=1, ensure_ascii=False, default=str)
    print(verdict, json.dumps(crit), "ids:", res["file_ids_in_this_file"])


if __name__ == "__main__":
    main(*sys.argv[1:4])
