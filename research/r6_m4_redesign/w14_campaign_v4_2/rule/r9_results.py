"""r9_results.py -- w14 / PART rule: collect results.json, run the pinned leak scanner over this directory and compare
the upstream snapshots (start vs end).  Run after r0_snapshot.py end.  Run: python -I -B r9_results.py
"""
import hashlib
import json
import os
import subprocess
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
R6 = os.path.dirname(os.path.dirname(HERE))
PY = "/Users/topamini/code/양자연구/.venv/bin/python"


def sha(p):
    with open(p, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def lj(p):
    with open(p) as fh:
        return json.load(fh)


def row_brief(r):
    pv = r.get("pvalue_post_block", {})
    le = pv.get("P_p_le", {})
    return dict(name=r["name"], group=r["group"], setting=r["setting"], trials=r["trials"],
                reported=r["n_reported"], reproduces_w13=r.get("reproduces_w13"),
                fc_campaigns_v41=r["v41"]["false_cert_campaigns"], fc_campaigns_v42=r["v42"]["false_cert_campaigns"],
                fc_campaigns_strict_variant=r["v42_strict_variant_not_registered"]["false_cert_campaigns"],
                fc_tables_reported_v41=r["v41"]["false_cert_tables"], fc_tables_reported_v42=r["v42"]["false_cert_tables"],
                false_removed_reported=r["v42"]["false_removed"], correct_removed_reported=r["v42"]["correct_removed"],
                campaigns_with_duplicate_reported=r["v42"]["campaigns_with_duplicate"],
                raw_false_tables_v41=r["raw"]["false_tables_v41"], raw_false_tables_v42=r["raw"]["false_tables_v42"],
                raw_campaigns_with_false_v41=r["raw"]["campaigns_with_false_v41"],
                raw_campaigns_with_false_v42=r["raw"]["campaigns_with_false_v42"],
                raw_correct_removed=r["raw"]["correct_removed"],
                success_v41=r["v41"]["n_success"], success_v42=r["v42"]["n_success"],
                success_identical=r["success_identical_per_campaign"],
                identical_when_no_duplicate=r["decisions_identical_when_no_duplicate"],
                P_p_le_1e6=le.get("1e-6", {}).get("frac"), P_p_le_1e3=le.get("1e-3", {}).get("frac"),
                p_median=(pv.get("quantiles") or [None])[0],
                joint=r.get("joint_false_and_p"), exact_null_check=r.get("exact_null_check"))


def main():
    c4 = lj(os.path.join(R6, "w11_campaign_v4", "campaign_v4.json"))
    ls = os.path.join(R6, "w10_tools", "leakscan.py")
    assert sha(ls) == c4["pins"]["w10_tools/leakscan.py"], "leakscan pin"
    out_ls = os.path.join(HERE, "out", "r9_leakscan.json")
    pr = subprocess.run([PY, "-I", "-B", ls, "--sealed", os.path.join(R6, "w8_hdirect", "referee_sealed",
                                                                        "sealed_manifest.json"),
                         HERE, "--json", out_ls], capture_output=True, text=True)
    leak = lj(out_ls)
    s0 = lj(os.path.join(HERE, "logs", "upstream_snapshot_start.json"))["files"]
    s1 = lj(os.path.join(HERE, "logs", "upstream_snapshot_end.json"))["files"]
    changed = sorted(k for k in s0 if k in s1 and s0[k] != s1[k])
    added = sorted(k for k in s1 if k not in s0)
    removed = sorted(k for k in s0 if k not in s1)
    r1 = lj(os.path.join(HERE, "out", "r1_selftest.json"))
    h = lj(os.path.join(HERE, "out", "r2_honest.json"))
    s = lj(os.path.join(HERE, "out", "r2_stress.json"))
    frag = os.path.join(HERE, "campaign_v4_2_rule_fragment.json")
    mod = os.path.join(HERE, "rule_v42_extras.py")
    res = dict(
        title="w14 / PART rule: campaign v4.2 duplicate-key block and randomisation p-value (H-D7 item 3)",
        date="2026-12-07", simulation_only=True, submitted_to_ibm=False, credentials_used=False, ibm_account_calls=False,
        git_used=False, knowledge_store="llm-wiki / Hindsight not used (unavailable per task)",
        base_registration=dict(file="w13_campaign_v4_1/campaign_v4_1.json", sha256=sha(os.path.join(
            R6, "w13_campaign_v4_1", "campaign_v4_1.json"))),
        files=dict(rule_module=dict(file="rule_v42_extras.py", sha256=sha(mod)),
                   note=dict(file="RULE_V42_NOTE.md", sha256=sha(os.path.join(HERE, "RULE_V42_NOTE.md"))),
                   fragment=dict(file="campaign_v4_2_rule_fragment.json", sha256=sha(frag))),
        module_used_by_r2=dict(honest=h.get("rule_module_sha256"), stress=s.get("rule_module_sha256"),
                               equals_final=(h.get("rule_module_sha256") == sha(mod) == s.get("rule_module_sha256"))),
        selftest=dict(all_ok=r1["all_ok"], classes=r1["classes"]["n_classes"],
                      three_methods_equal=r1["classes"]["all_three_methods_equal"],
                      random_labelled_mismatches=r1["random_labelled"]["mismatches"],
                      known_values=r1["known_values"]["values"],
                      lemmas={k: v for k, v in r1["rule_a_vectorised"].items() if k.startswith("L")},
                      p_le_1e6_iff_no_false_and_r_ge_8=r1["post_block_table"]["p_le_1e6_iff_no_false_and_r_ge_8"],
                      min_p_given_false=r1["post_block_table"]["min_p_given_a_false_certification"],
                      validation=r1["validation"]),
        honest=[row_brief(r) for r in h["rows"]],
        h0_post_hoc=dict(perm=[dict(name=x["name"], n=x["n"], P_p_le={a: v["frac"] for a, v in
                                                                      x["pvalue_post_block"]["P_p_le"].items()},
                                    exact_null_check=x["exact_null_check"],
                                    mean_false_tables=x["mean_false_tables_per_campaign"]) for x in h["h0_post_hoc"]["perm"]],
                         iid=[dict(name=x["name"], n=x["n"], P_p_le={a: v["frac"] for a, v in
                                                                     x["pvalue_post_block"]["P_p_le"].items()},
                                   exact_null_check=x["exact_null_check"],
                                   false_tables_v41=x["false_tables_v41"], false_tables_v42=x["false_tables_v42"],
                                   campaigns_with_false_v41=x["campaigns_with_false_v41"],
                                   campaigns_with_false_v42=x["campaigns_with_false_v42"]) for x in h["h0_post_hoc"]["iid"]],
                         exact_reference_full_permutation=h["h0_post_hoc"]["exact_reference_full_permutation"]),
        stress=[row_brief(r) for r in s["rows"]],
        trials_total=h["trials_total"] + s["trials_total"],
        reproduces_w13_all=all(r.get("reproduces_w13") is not False for r in h["rows"] + s["rows"]),
        success_identical_all=all(r["success_identical_per_campaign"] for r in h["rows"] + s["rows"]),
        identical_when_no_duplicate_all=all(r["decisions_identical_when_no_duplicate"] for r in h["rows"] + s["rows"]),
        leakscan=dict(returncode=pr.returncode, n_files=leak.get("n_files_scanned"), n_findings=leak.get("n_findings")),
        upstream=dict(n_files_start=len(s0), n_files_end=len(s1), changed=changed, added=added, removed=removed,
                      unchanged=not (changed or added or removed)),
        refusals="none: no tool call of this part was refused by the safety classifier",
        not_written="THEOREM_v4_1.md and any restatement of its planned content (task rule)")
    with open(os.path.join(HERE, "results.json"), "w") as fh:
        json.dump(res, fh, indent=1, ensure_ascii=False)
    print("leakscan", res["leakscan"], "| upstream unchanged", res["upstream"]["unchanged"], changed[:5], added[:5],
          removed[:5], "| reproduces w13", res["reproduces_w13_all"], "| success identical", res["success_identical_all"],
          "| no-dup identical", res["identical_when_no_duplicate_all"], "| module equal", res["module_used_by_r2"])


if __name__ == "__main__":
    main()
