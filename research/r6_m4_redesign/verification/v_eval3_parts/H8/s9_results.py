"""s9: assemble results.json of part H8 from out/*.json (aggregates only) and run the pinned leak scanner on this
directory (sealed map as input; prints paths and leak types only).  Usage: python -I s9_results.py SHA_START"""
import glob
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h8lib as H  # noqa: E402

O = os.path.join(H.HERE, "out")


def J(name):
    return json.load(open(os.path.join(O, name)))


res = dict(part="H8", criterion="M4H H8: tools and pipeline errors", date="2026-12-07",
           campaign_sha256_start=sys.argv[1] if len(sys.argv) > 1 else None,
           campaign_sha256_end=H.sha256_file(H.CAMPAIGN))
res["t0_validate"] = J("t0_validate.json")
res["t1_export_aer"] = J("t1_export_aer.json")
res["t2_budget"] = {k: v for k, v in J("t2_budget.json").items()}
res["t3_referee"] = J("t3_referee.json")
res["t4_error_laws"] = J("t4_error_laws.json")
res["t5_rule_xcheck"] = J("t5_rule_xcheck.json")
res["t8_final_referee"] = J("t8_final_referee.json")
res["t9_canary_exact"] = {k: v for k, v in J("t9_canary_exact.json").items() if k != "c_false_alarm_no_error"}
if os.path.exists(os.path.join(O, "t10_audit_xcheck.json")):
    res["t10_audit_xcheck"] = J("t10_audit_xcheck.json")
res["t7_chain"] = {os.path.basename(f): json.load(open(f)) for f in sorted(glob.glob(os.path.join(O, "t7_chain_*.json")))}

# ---- pipeline errors table (error x scenario)
SC = ["K-median", "K-good", "K-layered"]
table = {}
for s in SC:
    for f in sorted(glob.glob(os.path.join(O, f"t6_main_{s}_*.json"))):
        for row in json.load(open(f))["rows"]:
            table.setdefault(row["error"], {})[s] = {k: row[k] for k in ("trials", "detected", "no_conclusion", "success",
                                                                            "partial", "false_cert", "n_false_raw_invalid")}
res["t6_main_table"] = table
perm = {s: J(f"t6_perm_{s}.json") for s in SC}
res["t6_perm_575_registered_canaries"] = {s: dict(n_sigma=v["n_sigma"], dangerous_limit_screen=v["n_dangerous_limit_screen"],
                                                  totals=v["totals"], sigma_with_false_cert=v["sigma_with_false_cert"])
                                          for s, v in perm.items()}
ctl = {s: J(f"t6_perm_v3ctl_{s}.json") for s in SC}
res["t6_perm_575_positive_control_CALA_CALB_only"] = {s: dict(totals=v["totals"], sigma_with_false_cert=v["sigma_with_false_cert"],
                                                              list=v["sigma_with_false_cert_list"]) for s, v in ctl.items()}
ss = {}
for s in SC:
    agg = {}
    for f in sorted(glob.glob(os.path.join(O, f"t6_stage_sys_{s}_*.json"))):
        for k, a in json.load(open(f))["aggregate"].items():
            b = agg.setdefault(k, {kk: 0 for kk in a})
            for kk, vv in a.items():
                b[kk] += vv
    ss[s] = agg
res["t6_stage_systematic_72"] = ss
sg = {}
for s in SC:
    acc = None
    dangerous = []
    for f in sorted(glob.glob(os.path.join(O, f"t6_stage_single_{s}_*.json"))):
        r = json.load(open(f))["single_target"]
        dangerous += r["dangerous"]
        if acc is None:
            acc = {k: v for k, v in r.items() if k not in ("dangerous",)}
        else:
            for k in ("circuits", "audit_alarms", "law_identical_benign", "tables", "false_cert_tables_data_only",
                      "circuits_with_false_cert_data_only"):
                acc[k] += r[k]
            acc["dangerous_all_caught_by_audit"] = acc["dangerous_all_caught_by_audit"] and r["dangerous_all_caught_by_audit"]
    acc["dangerous_circuits"] = [dict(label=d["label"], key=d["key"], false_cert_tables=d["false_cert_tables"], of=d["of"],
                                      audit_alarm=d["audit_alarm"]) for d in dangerous]
    e0 = table["E0 normal"][s]
    acc["p_runB_and_valid_E0"] = (e0["success"] + e0["partial"] + e0["false_cert"]) / e0["trials"]
    sg[s] = acc
res["t6_stage_single_720"] = sg

# ---- verdict numbers
fc_protocol = 0
fc_rows = 0
for err, d in table.items():
    if "data only" in err:
        continue
    for s, r in d.items():
        fc_protocol += r["false_cert"]
        fc_rows += r["trials"]
for s in SC:
    fc_protocol += perm[s]["totals"]["false_cert"]
    fc_rows += perm[s]["totals"]["trials"]
    fc_protocol += ss[s]["audit"]["false_cert"]
    fc_rows += ss[s]["audit"]["trials"]
res["verdict_numbers"] = dict(
    false_cert_under_registered_protocol=fc_protocol, campaigns_under_registered_protocol=fc_rows,
    single_target_stage_errors_with_audit_false_cert=sum(0 if sg[s]["dangerous_all_caught_by_audit"] else 1 for s in SC),
    data_only_false_cert_E_list=sum(r["false_cert"] for err, d in table.items() if "data only" in err for r in d.values()),
    data_only_systematic_stage_false_cert=sum(ss[s]["data-only"]["false_cert"] for s in SC),
    data_only_single_target_false_cert_tables=sum(sg[s]["false_cert_tables_data_only"] for s in SC),
    positive_control_CALA_CALB_only_false_cert=sum(ctl[s]["totals"]["false_cert"] for s in SC))

# ---- leak scan of this directory with the pinned scanner (input: sealed map; output: paths/types only)
try:
    p = subprocess.run([sys.executable, "-I", os.path.join(H.ROOT, "w10_tools", "leakscan.py"), "--sealed",
                        os.path.join(H.ROOT, "w8_hdirect", "referee_sealed", "sealed_manifest.json"), "--rel-to", H.HERE,
                        H.HERE, "--json", os.path.join(O, "leakscan_self.json")], capture_output=True, text=True,
                       timeout=600)
    ls = json.load(open(os.path.join(O, "leakscan_self.json")))
    res["leakscan_self"] = dict(exit_code=p.returncode, n_findings=ls.get("n_findings"), by_type=ls.get("by_type"),
                                files_flagged=ls.get("files_flagged"))
except Exception as e:  # pragma: no cover
    res["leakscan_self"] = dict(error=str(e)[:200])
json.dump(res, open(os.path.join(H.HERE, "results.json"), "w"), indent=1, default=str)
print(json.dumps(res["verdict_numbers"], indent=1))
print(json.dumps(res["leakscan_self"], indent=1))
print(res["campaign_sha256_start"], res["campaign_sha256_end"])
