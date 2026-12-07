"""s9_results.py -- V-eval4 / H5: verdict and results.json (reads out/s0..s6 JSON files; re-hashes the registration)."""
import glob
import json
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h5lib as H  # noqa: E402


def J(name):
    return json.load(open(os.path.join(H.OUT, name)))


def main():
    reg, sha_end = H.load_registration(check=False)
    start = open(os.path.join(H.HERE, "logs", "s0_registration_sha256_start.txt")).read().split()[0]
    s0, s1, s2, s3, s5, s6 = (J(f) for f in ("s0_audit.json", "s1_laws.json", "s2_compare.json", "s3_chain.json",
                                             "s5_controls.json", "s6_nulls.json"))
    tot = s6["totals"]
    ok = s0["static_audit"]["ok"]
    chk = s3["checks"]
    crit = {
        "registration_unchanged_during_task": start == sha_end == H.REG_SHA256_EXPECTED,
        "pins_all_ok": s0["pins"]["n_ok"] == s0["pins"]["n"],
        "bound_b_le_1e6": s0["bound"]["per_key_le_1e6"] and s0["bound"]["matches_registration"],
        "one_target_analysis_per_key": s0["bound"]["n_target_analyses_per_key"] == 1 and
                                       not s0["structure"]["second_attempt_registered"],
        "static_only_blocks": all(v for k, v in ok.items() if k != "copy_note"),
        "rev1_rules_kept_as_prefix": s0["structure"]["rev1_gate_rules_prefix"] and s0["structure"]["rev1_validity_rules_prefix"],
        "pinned_chain_monotone": chk["mono_gate_violation"] == chk["mono_valid_violation"] ==
                                 chk["mono_reported_subset_violation"] == chk["mono_nfalse_violation"] == 0,
        "own_path_equals_pinned_chain": chk["own_vs_v41_gate_mismatch"] == chk["own_vs_v41_valid_mismatch"] ==
                                        chk["own_vs_v41_reported_mismatch"] == 0,
        "own_primitives_equal_pinned": all(v == 0 for v in s2["summary"].values()),
        "nulls_complete": s6["complete"],
        "nulls_each_ge_1e5": all(t["n_tables"] >= 100000 for t in tot.values()),
        "nulls_zero_raw_false": all(t["raw_false_cert"] == 0 for t in tot.values()),
        "nulls_zero_reported_false": all(t["reported_false_cert"] == 0 for t in tot.values()),
        "positive_controls_detected": s5["cells"]["K-median|W"]["reported_false_cert"] > 0,
    }
    verdict = "MET" if all(crit.values()) else "NOT MET"
    # leak scan of this directory (registered PUB IDs and the W8xxxx form)
    ids = sorted({p["id"] for j in reg["jobs"] for p in j["pubs"] if p["id"].startswith("W8")})
    pat = re.compile(r"W8[0-9A-Z]{4}")
    hits, nfiles = 0, 0
    for f in glob.glob(os.path.join(H.HERE, "**", "*"), recursive=True):
        if os.path.isfile(f) and not f.endswith((".npz", ".pyc")):
            nfiles += 1
            txt = open(f, errors="ignore").read()
            hits += len(pat.findall(txt)) + sum(txt.count(i) for i in ids)
    res = dict(
        part="H5", verifier="V-eval4 (independent)", date="2026-12-07", verdict=verdict,
        registration=dict(file="w13_campaign_v4_1/campaign_v4_1.json", sha256_start=start, sha256_end=sha_end),
        criteria=crit,
        deciding_numbers=dict(
            per_key_bound=s0["bound"]["b_per_key"], campaign_bound=s0["bound"]["campaign_10_targets"],
            nulls={k: dict(name=t["name"], n_tables=t["n_tables"], n_tables_reportable=t["n_tables_reportable"],
                           raw_false_cert=t["raw_false_cert"], reported_false_cert=t["reported_false_cert"],
                           raw_any_cert=t["raw_any_cert"], max_logEI=t["max_logEI"],
                           max_wrong_min_logE=t["max_wrong_min_logE"],
                           wilson95_upper_raw=t["wilson95_upper_raw_false_rate"]) for k, t in tot.items()},
            grand=s6["grand"],
            chain=dict(n_campaigns=chk["n_campaigns"], **{k: v for k, v in chk.items() if k.startswith(("mono", "own"))}),
            primitives=s2["summary"], rule_s_tables_compared=s2["rule_s"]["n_tables"],
            max_abs_d_logEI=s2["rule_s"]["max_abs_d_logEI"],
            laws_max_abs_diff_vs_producer=s1["summary"]["max_abs_diff_vs_producer"]),
        theorem_v4_1_md_found=s0["structure"]["theory"]["THEOREM_v4_1_files_found"],
        item_5_status=s0["structure"]["theory"]["item_5_status"],
        controls_outside_C_tau={k: dict(reported_false_cert=v["reported_false_cert"], run_b=v["run_b"], valid=v["valid"],
                                        n_campaigns=v["n_campaigns"]) for k, v in s5["cells"].items()},
        leak_scan=dict(files_scanned=nfiles, id_hits=hits),
        outputs={os.path.relpath(f, H.HERE): H.sha256_file(f) for f in sorted(glob.glob(os.path.join(H.OUT, "*.json")))},
        code={os.path.basename(f): H.sha256_file(f) for f in sorted(glob.glob(os.path.join(H.HERE, "*.py")))},
        written=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
    with open(os.path.join(H.HERE, "results.json"), "w") as fh:
        json.dump(res, fh, indent=1)
    print(verdict, json.dumps(crit, indent=0), json.dumps(res["deciding_numbers"]["nulls"], indent=0),
          res["leak_scan"], sha_end)


if __name__ == "__main__":
    main()
