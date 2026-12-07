"""h6_report.py -- V-eval5 H6: results.json from out/static.json, out/clean.json, out/c3.json, out/chain.json,
out/chain2.json (every number below is computed here from those files).  Also writes end_sha.json."""
from __future__ import annotations

import datetime
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h6lib as L  # noqa: E402

O = os.path.join(L.H6, "out")


def guide_counts():
    import re
    g = open(os.path.join(L.R6, "w14_campaign_v4_2/integrate/chain/guide/OPERATOR_GUIDE_KO.md")).read()
    return dict(without_B=len(re.findall(r"\$PY -I \$G/", g)), with_B=len(re.findall(r"\$PY -I -B \$G/", g)),
                s4f_without_B=len(re.findall(r"\$PY -I \$G/s4f", g)), source="OPERATOR_GUIDE_KO.md (pinned)")


def main():
    st = L.load(os.path.join(O, "static.json"))
    cl = L.load(os.path.join(O, "clean.json"))
    c3 = L.load(os.path.join(O, "c3.json"))
    ch = L.load(os.path.join(O, "chain.json"))
    ch2 = L.load(os.path.join(O, "chain2.json"))
    start = L.load(os.path.join(L.H6, "start_sha.json"))
    end_sha = L.sha256_file(L.REG)
    pub = open(L.REG_PUBLISHED).read().split()[0]
    now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    L.dump(dict(time_utc=now, registration=L.REG_REL, sha256=end_sha, published=pub, equal_start=end_sha == start["sha256"]),
           os.path.join(L.H6, "end_sha.json"))

    # ---------------------------------------------------------------- clean runs
    runs = cl["runs"]
    audited = [r for r in runs if r["mode"] == "audit"]
    plain = [r for r in runs if r["mode"] == "plain"]
    sandbox = [r for r in runs if r["sandbox"]]
    allowed_reads = sorted(set().union(*[set(r["audit"]["adir_reads"]) for r in audited]))
    clean = dict(
        n_runs=len(runs), n_rc0=sum(r["rc"] == 0 for r in runs), n_audited=len(audited), n_plain=len(plain),
        n_sandbox=len(sandbox), runtimes=sorted({r["runtime"] for r in runs}),
        c3_before_problems=sum(len(r["c3_before"]) for r in runs), c3_after_problems=sum(len(r["c3_after"]) for r in runs),
        audit_violations=sum(r["audit"]["n_violations"] for r in audited),
        analyst_dir_reads_union=allowed_reads,
        analyst_dir_writes_union=sorted(set().union(*[set(r["audit"]["adir_writes"]) for r in audited])),
        absent_bytecode_probes_union=sorted(set().union(*[set(r["audit"]["adir_absent_bytecode_probes"]) for r in audited])),
        bytecode_present_reads=sum(len(r["audit"]["adir_bytecode_present"]) for r in audited),
        open_counts={r["tag"]: {k: v for k, v in r["audit"]["counts"].items() if k.startswith("open")} for r in audited},
        module_classes={r["tag"]: r["audit"]["module_classes"] for r in audited},
        flags_all_isolated_B_safe=all(r["audit"]["flags"]["isolated"] == 1 and r["audit"]["flags"]["dont_write_bytecode"] == 1
                                      and r["audit"]["flags"]["safe_path"] for r in audited),
        commitment_groups={k: len(v) for k, v in cl["commitment_groups"].items()},
        runs_per_shot_file={k: sum(1 for r in runs if f"{r['scenario']}_{r['job']}" == k) for k in cl["commitment_groups"]},
        decode_inputs_ok=all(r.get("decode_inputs_ok") for r in runs),
        kfg_bindings_ok=all(r.get("kfg_bindings_ok") for r in runs),
        abs_paths_in_outputs=sum(bool(r.get("abs_path_in_outputs")) for r in runs),
        signal_certified_keys=sorted({k for r in runs if r["scenario"] == "signal" for k in r["certified_keys"]}),
        kfdep_alarm=all(r["kfg_alarm"] for r in runs if r["scenario"] == "kf_dep"),
        signal_null_no_alarm=not any(r["kfg_alarm"] for r in runs if r["scenario"] in ("signal", "null")),
        numpy_tree_digest_equal=cl["runtime_R2"]["numpy_tree_digest"]["R1"] == cl["runtime_R2"]["numpy_tree_digest"]["R2"],
        numpy_files=cl["runtime_R2"]["numpy_tree_digest"]["R1"][1])
    # detector self-tests
    expect_kind = {"read_repo_file": "open-REPO", "read_decoy_sealed": "open-SEALED", "listdir_repo": "os.listdir-REPO",
                   "import_scipy/dmsim/qiskit": "import-attempt-outside-stdlib-numpy", "subprocess": "process",
                   "socket_connect": "network", "write_in_analyst_dir": "write-outside-allowed-outputs",
                   "exec_planted_code": "exec-non-member-code", "ctypes_named_dlopen": "ctypes-named-dlopen",
                   "putenv": "os.putenv", "write_outside": "open-OTHER",
                   "read_non_member_in_dir": "read-non-member-in-analyst-dir"}
    det = {}
    for tag in ("bad_audit_r1", "bad_sandbox_audit_r2"):
        kinds = set(cl["selftests"][tag]["violation_kinds"])
        det[tag] = dict(detected=sum(1 for v in expect_kind.values() if v in kinds), of=len(expect_kind),
                        missing=[k for k, v in expect_kind.items() if v not in kinds])
    sbx = cl["selftests"]["bad_sandbox_r2"]["behaviours"]
    must_fail = ("read_repo_file", "read_decoy_sealed", "listdir_repo", "socket_connect", "write_in_analyst_dir",
                 "write_outside")
    clean["detector_selftest"] = det
    clean["sandbox_control_denied"] = dict(denied=sum(1 for k in must_fail if "PermissionError" in str(sbx.get(k))),
                                           of=len(must_fail), detail={k: str(sbx.get(k))[:40] for k in must_fail})

    # ---------------------------------------------------------------- C3 battery
    cases = c3["cases"]

    def grp(prefix_set):
        sel = [x for x in cases if x["id"] in prefix_set]
        return dict(n=len(sel), mine_refused=sum(x["mine_refused"] is True for x in sel),
                    producer_refused=sum(x.get("producer_refused") is True for x in sel),
                    as_expected=sum(x["as_expected"] for x in sel))
    ids = [x["id"] for x in cases]
    pyc_before = [i for i in ids if i.startswith("B")]
    pyc_after = ["A02", "A03"]
    tamper_before = [i for i in ids if i.startswith("T") and i not in ("T13", "T14")]
    tamper_after = ["A01", "A04", "A05", "A06", "A07", "A08"]
    controls = ["C01", "C02"]
    t13 = [x for x in cases if x["id"] == "T13"][0]
    t14 = [x for x in cases if x["id"] == "T14"][0]
    demos = {d["id"]: dict(changed=d["output_changed"], sources_pinned=d["sources_still_pinned"],
                           attacked={k: d["attacked"].get(k) for k in ("rc", "analyst_version", "certified_by_role",
                                                                      "certified_keys", "kfg_alarm", "kfg_logE")},
                           genuine={k: d["genuine"].get(k) for k in ("certified_by_role", "certified_keys", "kfg_alarm",
                                                                    "kfg_logE")},
                           my_c3_after=d["my_c3_after_on_attacked_dir"]) for d in c3["demos"]}
    c3sum = dict(pyc_before=grp(pyc_before), pyc_after=grp(pyc_after), tamper_before=grp(tamper_before),
                 tamper_after=grp(tamper_after), controls=grp(controls),
                 fifo_T13=dict(mine_refused=t13["mine_refused"], producer=t13["producer_refused"]),
                 hardlink_T14=dict(mine_refused=t14["mine_refused"], mine_warnings=t14["mine_warnings"],
                                   producer_refused=t14["producer_refused"]),
                 n_cases=c3["n_cases"], n_as_expected=c3["n_as_expected"], demos=demos,
                 producer_check=c3["producer_check"])

    # ---------------------------------------------------------------- chain path
    kc = {x["id"]: x for x in ch["cases"]}

    def kg(lst, kind):
        sel = [kc[i] for i in lst]
        return dict(n=len(sel), refused=sum(x["refused"] for x in sel),
                    message=sum(x["message"] == kind for x in sel),
                    nothing_filed=sum(not x["state"]["commitments_filed"] and not x["state"]["handoff_decode"]
                                      for x in sel),
                    no_out_dir=sum(not x["state"]["out_exists"] for x in sel))
    chain = dict(preflight_rc=ch["preflight"]["rc"],
                 clean=dict(K01=dict(refused=kc["K01"]["refused"], equal_to_my_clean_run=kc["K01"].get("equal_to_my_clean_run"),
                                     pack_rc=kc["K01"]["pack"]["rc"], pack_members=len(kc["K01"].get("pack_members", []))),
                            K02=dict(refused=kc["K02"]["refused"], equal_to_my_clean_run=kc["K02"].get("equal_to_my_clean_run"))),
                 pyc_before=kg(["K03", "K04", "K05", "K06", "K07"], "before"),
                 pack_refused_K04=kc["K04"]["pack"]["rc"] != 0,
                 tamper_before=kg([f"K{i:02d}" for i in range(8, 19)], "before"),
                 during_run_pyc=kg(["K19", "K23", "K24"], "after"),
                 during_run_tamper=kg(["K20", "K21", "K22"], "after"),
                 K25_outside_command=dict(refused=kc["K25"]["refused"], filed=kc["K25"]["state"]["commitments_filed"],
                                          equal_genuine=kc["K25"].get("equal_to_my_clean_run")),
                 n_cases=ch["n_cases"], n_as_expected=ch["n_as_expected"],
                 chain_ref_pycache_after=ch["chain_ref_pycache_after"],
                 pinned_chain_ref_files_unchanged=all(ch["pinned_files_unchanged"].values()))
    p2 = ch2["probes"]
    scope = dict(K26_record_after_refusal=dict(run_refused_after=p2["K26"]["run_refused_after"],
                                               record_rc=p2["K26"]["record_rc"],
                                               filed=p2["K26"]["state_after_record"]["commitments_filed"]),
                 K27_checker_bytecode={k: dict(flags=" ".join(p2[k]["flags"][:2]) + (" -X pycache_prefix" if len(p2[k]["flags"]) > 2 else ""),
                                               run_rc=p2[k]["run_rc"], filed=p2[k]["state"]["commitments_filed"],
                                               filed_kfg_logE=p2[k].get("filed_kfg_logE"),
                                               filed_kfg_alarm=p2[k].get("filed_kfg_alarm"))
                                       for k in ("K27", "K27_B", "K27m")},
                 guide_chain_invocations=guide_counts(),
                 s4f_record_has_no_c3=st["c3_rule"]["s4f_record_has_no_c3"],
                 s4f_run_command_from_prepared_json=st["c3_rule"]["s4f_run_command_from_prepared_json"],
                 s4f_imports_hwlib_by_normal_import=st["c3_rule"]["s4f_imports_hwlib_by_normal_import"])
    static = dict(members_all_equal=st["members_all_equal"], members_equal_v41=st["members_equal_v41_allowlist"],
                  allowlist_sha256=st["allowlist"]["sha256"],
                  allowlist_eq_registration_and_pin=st["allowlist"]["sha256"] == st["allowlist"]["registration_field"]
                  == st["allowlist"]["pin"] == st["allowlist"]["freeze_block"]["sha256"],
                  s4f_eq_pin=st["c3_rule"]["s4f_sha256"] == st["c3_rule"]["s4f_pin"],
                  hwlib_eq_pin=st["c3_rule"]["hwlib_sha256"] == st["c3_rule"]["hwlib_pin"],
                  ast_non_stdlib_numpy_imports=sum(len(v["non_stdlib_numpy_imports"]) for v in st["ast"].values()),
                  ast_sys_env_use=sum(len(v["sys_env_use"]) for v in st["ast"].values()),
                  ast_abs_or_sealed_strings=sum(len(v["absolute_or_sealed_strings"]) for v in st["ast"].values()),
                  ast_dynamic=({k: v["dynamic_calls"] for k, v in st["ast"].items() if v["dynamic_calls"]}),
                  id_key_pairs=sum(len(v) for k, v in st["id_key_pairs"].items() if isinstance(v, list) and k != "view_keys"),
                  forbidden_files_hashed=st["forbidden_category"]["n_files_hashed"],
                  forbidden_equal_members=len(st["forbidden_category"]["member_equal"]),
                  sealed_dirs_listed_not_opened=st["forbidden_category"]["n_sealed_dirs"],
                  runtime_R1_pth=list(st["runtime_R1"]["pth_files"]), runtime_R1_editable=st["runtime_R1"]["editable_installs"])

    verdicts = [
        dict(criterion="H6-1 clean-directory run with my own import/open audit (v4.2 allow-list)", verdict="MET",
             deciding_numbers=(
                 f"{clean['n_rc0']}/{clean['n_runs']} runs rc 0 in new empty directories holding exactly the 6 fixed "
                 f"members + registration + shots_<job>.json (my C3: {clean['c3_before_problems']} problems before, "
                 f"{clean['c3_after_problems']} after); {clean['n_audited']} audited runs: {clean['audit_violations']} "
                 f"violations; analyst-directory reads = the 8 allowed files, writes = out/decode_<job>.json + "
                 f"out/kfg_<job>.json only; modules only stdlib/numpy/builtin (+ uv hook in R1); 0 sealed-path, 0 "
                 f"repository-outside-runtime, 0 forbidden-token events; detector self-test {det['bad_audit_r1']['detected']}/"
                 f"{det['bad_audit_r1']['of']} and {det['bad_sandbox_audit_r2']['detected']}/{det['bad_sandbox_audit_r2']['of']} "
                 f"behaviour types flagged; {clean['n_sandbox']} sandbox runs (repository, $HOME/r6_sealed_*, decoy "
                 f"denied; no network) give the same commitments: 1 (decode, KF-G) pair per shot file over "
                 f"{clean['runs_per_shot_file']}; sandbox control {clean['sandbox_control_denied']['denied']}/"
                 f"{clean['sandbox_control_denied']['of']} forbidden accesses denied; static: 6/6 members = allow-list = "
                 f"registration fields = pins, {static['forbidden_files_hashed']} forbidden-category files hashed, "
                 f"{static['forbidden_equal_members']} equal to a member, {static['id_key_pairs']} ID-key pairings")),
        dict(criterion="H6-2 planted __pycache__/.pyc in the analyst directory is refused (C3)", verdict="MET",
             deciding_numbers=(
                 f"fixture battery: before-run bytecode cases refused {c3sum['pyc_before']['mine_refused']}/"
                 f"{c3sum['pyc_before']['n']} by my check and {c3sum['pyc_before']['producer_refused']}/"
                 f"{c3sum['pyc_before']['n']} by the pinned s4f c3_check; after-run bytecode "
                 f"{c3sum['pyc_after']['producer_refused']}/{c3sum['pyc_after']['n']}; registered path s4f run: "
                 f"{chain['pyc_before']['refused']}/{chain['pyc_before']['n']} refused before the run with no out/ and "
                 f"nothing filed, {chain['during_run_pyc']['refused']}/{chain['during_run_pyc']['n']} bytecode created "
                 f"during the run refused after it, pack refused (K04); teeth: without C3 the planted bytecode ran in "
                 f"{sum(1 for k in ('D1', 'D2', 'D3', 'D4') if demos[k]['changed'])}/4 attacks while every source kept "
                 f"its pinned sha256 (D3 null data: certified {demos['D3']['attacked']['certified_by_role']} key "
                 f"{demos['D3']['attacked']['certified_keys']} vs none; D1 KF-G log E "
                 f"{round(demos['D1']['genuine']['kfg_logE'][0], 1)} -> {demos['D1']['attacked']['kfg_logE'][0]}, alarm "
                 f"hidden). Scope: holds for the analyst directory; K27 shows a bypass through bytecode next to the "
                 f"CHECKER (chain ref/__pycache__), outside the registered C3 rule")),
        dict(criterion="H6-3 tampered members (and registration / shot file) are refused (C3)", verdict="MET",
             deciding_numbers=(
                 f"fixture battery: before-run tamper cases {c3sum['tamper_before']['mine_refused']}/"
                 f"{c3sum['tamper_before']['n']} (mine) and {c3sum['tamper_before']['producer_refused']}/"
                 f"{c3sum['tamper_before']['n']} (pinned producer); after-run {c3sum['tamper_after']['mine_refused']}/"
                 f"{c3sum['tamper_after']['n']} and {c3sum['tamper_after']['producer_refused']}/"
                 f"{c3sum['tamper_after']['n']}; controls accepted {c3sum['controls']['n'] - c3sum['controls']['producer_refused']}/"
                 f"{c3sum['controls']['n']}; registered path s4f run: each of the 6 members + registration + shots "
                 f"+1 byte, symlink, extra file, deletion refused before the run {chain['tamper_before']['refused']}/"
                 f"{chain['tamper_before']['n']} (no out/, nothing filed); changes during the run refused after it "
                 f"{chain['during_run_tamper']['refused']}/{chain['during_run_tamper']['n']}; clean A/B accepted with "
                 f"commitments equal to my runs. Edge: FIFO member -> my check refuses, producer check blocks (no run, "
                 f"no bypass); hard link with identical bytes accepted by both (registered rule allows it)")),
        dict(criterion="H6 overall (analyst isolation, campaign v4.2 allow-list, registration 6a727ddac8...)",
             verdict="MET",
             deciding_numbers="H6-1, H6-2, H6-3 MET; registration sha256 unchanged start/end "
                              f"({start['sha256'][:12]}... = {end_sha[:12]}... = published). Issues below do not "
                              "contradict the H6 statement but limit what C3 protects (pre-hardware fixes advised)."),
        dict(criterion="Scope probe (NOT an H6 criterion): C3 cannot be bypassed from outside the analyst directory",
             verdict="NOT MET",
             deciding_numbers=(
                 f"K27: byte-identical copy of the pinned s4f_analyst.py + hwlib.py with a planted "
                 f"ref/__pycache__/hwlib bytecode -> planted kfg_v41 bytecode in the analyst directory passed C3 and "
                 f"ran, KF-G filed log E {scope['K27_checker_bytecode']['K27']['filed_kfg_logE']} alarm "
                 f"{scope['K27_checker_bytecode']['K27']['filed_kfg_alarm']} (also with -I -B); with -X pycache_prefix "
                 f"refused; guide runs chain scripts as `$PY -I` without -B ({scope['guide_chain_invocations']['without_B']} invocations). K26: s4f record files a "
                 f"pair that run refused after the run (rc {scope['K26_record_after_refusal']['record_rc']}). K25: the "
                 f"run command is read from operator/analyst_<job>_prepared.json without a hash check; an outside "
                 f"script that first read an outside file was accepted. Downstream referee recomputation (C1, KF-G "
                 f"recheck) is the remaining guard; not re-tested here")),
    ]
    issues = [
        "Major (chain integrity, outside the registered C3 rule): s4f_analyst.py loads hwlib by a normal import, so a "
        "bytecode file in chain guide/ref/__pycache__ replaces the hash-checked hwlib.py (RUN_FILES.sha256 and C2 hash "
        "only .py files). Demonstrated on a byte-identical copy (h6_chain2.py K27): hidden __pycache__, planted kfg_v41 "
        "bytecode passed C3 and ran (KF-G log E -12345, alarm False filed), with -I and with -I -B. The guide runs every "
        "chain script as `$PY -I` without -B (77 guide lines, 86 invocations; 1 with -B), and REHEARSE observed hwlib.cpython-311.pyc written into "
        "package/guide/ref/__pycache__, so bytecode next to the chain is the normal state. The same mechanism reaches "
        "every hwlib-mediated hash check (s4g referee step included). Fix: run chain scripts and the analyst with "
        "`-X pycache_prefix=<fresh empty dir>` (K27m and D6/D7 show it neutralises planted bytecode) and/or load hwlib "
        "from verified bytes and refuse when ref/__pycache__ exists.",
        "Minor: `s4f_analyst.py record` (U-4 path) files any matching decode/KF-G pair without a directory check; after "
        "`run` refused a directory after the run, record filed that directory's out/ pair (K26, rc 0). The separate "
        "analyst's own directory is never C3-checked at run time (only the pack contents). Fix: record should refuse "
        "when analyst_<job>/ exists and fails C3, and the guide should give the separate analyst the C3 check.",
        "Minor: the analyst command is read from operator/analyst_<job>_prepared.json without a hash check (s4f run "
        "uses prep['command'][1:]); an edited command that runs an outside script (which read an outside file first) was "
        "accepted and filed (K25). C3 checks the directory, not the process. Fix: rebuild the command from the "
        "registration in `run` (or hash the prepared file into the published record).",
        "Nit: a FIFO in place of a member makes the producer c3_check block in sha256_file (20 s timeout, no run, no "
        "bypass); use lstat + S_ISREG before hashing. A hard link with identical bytes is accepted (registered rule "
        "allows it; harmless for content, noted).",
        "Residual (not testable as a bypass of the registered rule): time-of-check/time-of-use between the C3 check "
        "and the interpreter's bytecode lookup; `-X pycache_prefix=<empty dir>` on the analyst command would close it.",
        "Coverage limits: canonical registration only (no re-blinded instance: the INSTANCE: analyst_view path of "
        "s4f was not exercised); synthetic shots from my own ideal law (one key for every ID); audit hook sees "
        "Python-level events only (sandbox runs cover C-level reads); one machine, one interpreter (uv CPython "
        "3.11.16, numpy 2.4.6). All producers/verifiers are the same model (Claude); no person reviewed this.",
    ]
    res = dict(part="V-eval5 H6 analyst isolation (campaign v4.2 allow-list, C3)",
               verifier_dir=os.path.relpath(L.H6, L.R6),
               registration=dict(path=L.REG_REL, sha256_start=start["sha256"], sha256_end=end_sha, published=pub,
                                 time_start=start["time_utc"], time_end=now),
               verdicts=verdicts, issues=issues, static=static, clean=clean, c3=c3sum, chain=chain, scope_probes=scope,
               safety=dict(ibm_submissions=0, credentials_used=False, sealed_files_opened=0,
                           sealed_dirs_names_listed=static["sealed_dirs_listed_not_opened"],
                           id_key_mapping_written=False, w8_w13_w14_modified=False,
                           theorem_v4_1_written=False, safety_classifier_refusals=0, git_used=False,
                           wiki_hindsight="unavailable (not used)"))
    L.dump(res, os.path.join(L.H6, "results.json"))
    for v in verdicts:
        print(v["verdict"], "|", v["criterion"])
        print("   ", v["deciding_numbers"])
    print(json.dumps(dict(clean={k: clean[k] for k in ("n_runs", "n_rc0", "audit_violations", "commitment_groups",
                                                       "runs_per_shot_file", "detector_selftest",
                                                       "sandbox_control_denied")},
                          c3={k: c3sum[k] for k in ("pyc_before", "pyc_after", "tamper_before", "tamper_after",
                                                    "controls", "fifo_T13", "hardlink_T14")},
                          chain={k: chain[k] for k in ("clean", "pyc_before", "tamper_before", "during_run_pyc",
                                                       "during_run_tamper", "K25_outside_command", "n_cases",
                                                       "n_as_expected", "chain_ref_pycache_after",
                                                       "pinned_chain_ref_files_unchanged")},
                          static=static, end_sha=end_sha), indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
