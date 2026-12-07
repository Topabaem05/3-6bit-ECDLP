"""s9_results.py -- assemble results.json of track X3 (w10_tools) from out/*.json, pin the tool hashes, and run the
leak scanner on this directory (self-scan) with every available sealed map.  Prints a short summary.
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s9_results.py
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import leakscan as LS  # noqa: E402
import w10lib as W  # noqa: E402

OUT = os.path.join(HERE, "out")


def load(name):
    p = os.path.join(OUT, name)
    return json.load(open(p)) if os.path.exists(p) else None


t1, t2, t3, t4, t5, t6, t7 = (load(f) for f in ("t1_analyst_unit.json", "t2_closure_audit.json", "t3_operator_aer.json",
                                                 "t4_referee_budget.json", "t5_leakscan.json", "t6_e2e.json",
                                                 "t7_circuit_audit.json"))
files = ["analyst/analyst.py", "analyst/rule_s_v3.py", "analyst/prereg_rule_s_v3.json", "analyst/ALLOWLIST.json",
         "operator/export_shots.py", "referee/referee.py", "referee/circuit_audit.py", "budget/budget.py", "leakscan.py",
         "w10lib.py"]
hashes = {f: W.sha(os.path.join(HERE, f)) for f in files if os.path.exists(os.path.join(HERE, f))}
maps = [p for p in (os.path.join(W.R6, "w6_ldirect", "referee_sealed", "sealed_manifest.json"),
                    os.path.join(W.R6, "w8_hdirect", "referee_sealed", "sealed_manifest.json")) if os.path.exists(p)]
res = dict(track="R6 / X3 (w10_tools): analyst, operator, referee, budget and leak-scan tools for campaign v4",
           date="2026-12-07", simulation_only=True, ibm_submissions=0, credentials_used=False,
           tool_sha256=hashes,
           pinned_rule=dict(rule_s_v3_py=W.A.RULE_S_V3_SHA256, prereg_rule_s_v3_json=W.A.PREREG_V3_SHA256))
res["t1_analyst_unit"] = t1 and dict(all_ok=t1["all_ok"], equal_to_x2=t1["a_equal_to_x2_module"],
                                     pinning_refusals=t1["b_pinning_refusals"], malformed=t1["c_malformed"],
                                     order_guard=t1["e_order_guard"], canary_all_ok=all(t1["e_canary"].values()))
res["t2_closure_audit"] = t2 and dict(all_ok=t2["all_ok"], allowlist_sha256=t2["allowlist_sha256"],
                                      runs=[{k: r[k] for k in ("tag", "python", "numpy_version", "scipy_importable",
                                                                "qiskit_importable", "third_party_modules_top",
                                                                "import_attempts_that_failed", "opened_by_class",
                                                                "open_violations", "disallowed_modules",
                                                                "forbidden_modules_imported", "code_files_by_class",
                                                                "code_violations", "closure_ok")} for r in t2["runs"]],
                                      same_commitments_both_runs=t2["same_commitments_both_runs"],
                                      referee_outcome_of_clean_run=t2["referee_outcome_of_clean_run"])
res["t3_operator_aer"] = t3
res["t4_referee_budget"] = t4 and dict(all_ok=t4["all_ok"], gate=t4["gate_truth_table"], validity=t4["validity_truth_table"],
                                       outcome=t4["outcome_truth_table"], walk=t4["campaign_walk"],
                                       rechecks=t4["referee_rechecks"], budget_toy=t4["budget_toy"],
                                       v4_skeleton_budget=t4["v4_skeleton_budget"])
res["t5_leakscan"] = t5 and dict(all_ok=t5["all_ok"],
                                 known_leaks={k: v for k, v in t5["known_leaks"].items() if k != "findings"},
                                 synthetic=t5["synthetic"],
                                 informational=dict(
                                     r6_tree_with_w6b_map={k: t5["informational"]["r6_tree_with_w6b_map"][k]
                                                           for k in ("n_files_scanned", "n_findings", "by_type", "files_flagged")},
                                     w8_hdirect_snapshot=t5["informational"].get("w8_hdirect_snapshot_with_w8_map"),
                                     w8_analyst_view_findings=t5["informational"].get("w8_analyst_view_findings"),
                                     self_scan=t5["informational"]["self_scan_w10_tools"]))
res["t6_e2e"] = t6 and {k: t6[k] for k in ("trials_per_cell", "scenarios", "errors", "silent_false_certifications",
                                           "silent_false_certifications_outside_expected",
                                           "expected_silent_without_extra_guard", "guards_that_close_them",
                                           "success_rate_none", "runs", "sec", "note", "all_ok")}
if t6:
    res["t6_e2e"]["outcomes"] = {e: {s: t6["table"][e][s]["outcomes"] for s in t6["scenarios"]} for e in t6["errors"]}
    res["t6_e2e"]["alarms"] = {e: {s: t6["table"][e][s]["alarms"] for s in t6["scenarios"]} for e in t6["errors"]}
res["t7_circuit_audit"] = t7
# self leak scan of this directory (reports, logs, results, scripts); referee_sealed/ is skipped
self_scan = {}
for m in maps:
    r = LS.scan([m], [HERE], rel_to=W.R6)
    self_scan[os.path.relpath(m, W.R6)] = dict(n_files=r["n_files_scanned"], n_findings=r["n_findings"],
                                               files_flagged=r["files_flagged"])
res["self_leak_scan"] = self_scan
res["all_tests_ok"] = bool(all(x and x.get("all_ok") for x in (t1, t2, t3, t4, t5, t6, t7)) and
                           all(v["n_findings"] == 0 for v in self_scan.values()))
res["reproduce"] = [
    "cd /Users/topamini/code/양자연구/research/r6_m4_redesign/w10_tools",
    "P=/Users/topamini/code/양자연구/.venv/bin/python; export TMPDIR=<scratch dir>",
    "OMP_NUM_THREADS=2 $P -I tests/t1_analyst_unit.py      # ~2 s",
    "OMP_NUM_THREADS=2 $P -I tests/t2_closure_audit.py     # ~2 s, rewrites analyst/ALLOWLIST.json",
    "OMP_NUM_THREADS=4 $P -I tests/t3_operator_aer.py      # ~40 s (Aer)",
    "OMP_NUM_THREADS=2 $P -I tests/t4_referee_budget.py    # ~1 s",
    "OMP_NUM_THREADS=2 $P -I tests/t7_circuit_audit.py     # ~2.5 min (exact audit of 7 x 13 circuits)",
    "OMP_NUM_THREADS=2 $P -I tests/t5_leakscan.py          # ~20 s",
    "OMP_NUM_THREADS=1 $P -I tests/t6_e2e.py 400 6         # needs out/t7_circuit_audit.json; ~10 min with 6 workers",
    "$P -I s9_results.py"]
W.dumpj(res, os.path.join(HERE, "results.json"))
print("all_tests_ok", res["all_tests_ok"], {k: (v and v.get("all_ok")) for k, v in
                                            dict(t1=t1, t2=t2, t3=t3, t4=t4, t5=t5, t6=t6, t7=t7).items()},
      "self-scan", {k: v["n_findings"] for k, v in self_scan.items()})
