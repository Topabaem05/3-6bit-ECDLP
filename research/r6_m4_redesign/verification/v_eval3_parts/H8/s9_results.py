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
SC = ["K-median", "K-good", "K-layered"]
REVS = ("rev0", "rev1")
KEYS = ("trials", "detected", "no_conclusion", "success", "partial", "false_cert", "n_false_raw_invalid")


def J(name):
    return json.load(open(os.path.join(O, name)))


def short(d):
    return {k: d[k] for k in KEYS}


res = dict(part="H8", criterion="M4H H8: tools and pipeline errors", date="2026-12-07",
           campaign_sha256_start=sys.argv[1] if len(sys.argv) > 1 else None,
           campaign_sha256_end=H.sha256_file(H.CAMPAIGN),
           campaign_revisions=json.load(open(os.path.join(H.ROOT, "w11_campaign_v4", "campaign_v4_revisions.json"))))
for n in ("t0_validate", "t1_export_aer", "t2_budget", "t3_referee", "t4_error_laws", "t5_rule_xcheck", "t8_final_referee",
          "t10_audit_xcheck"):
    if os.path.exists(os.path.join(O, n + ".json")):
        res[n] = J(n + ".json")
res["t9_canary_exact"] = {k: v for k, v in J("t9_canary_exact.json").items() if k != "c_false_alarm_no_error"}
res["t7_chain"] = {os.path.basename(f): json.load(open(f)) for f in sorted(glob.glob(os.path.join(O, "t7_chain_*.json")))}

# ---- E list (main) table: error x scenario x revision
table = {}
for s in SC:
    for f in sorted(glob.glob(os.path.join(O, f"t6_main_{s}_*.json"))):
        for row in json.load(open(f))["rows"]:
            table.setdefault(row["error"], {})[s] = {r: short(row[r]) for r in REVS}
res["t6_main_table"] = table
# ---- circuit errors only in Job B
circ = {}
for s in SC:
    agg = {}
    rows = []
    for f in sorted(glob.glob(os.path.join(O, f"t6_circB_{s}_*.json"))):
        for row in json.load(open(f))["rows"]:
            lab = row["label"]
            kind = "stage" if lab.startswith("stage|") else lab
            key = f"{kind}|{'audit' if row['audit'] else 'data-only'}"
            for r in REVS:
                a = agg.setdefault(key, {}).setdefault(r, dict(errors=0, errors_with_false_cert=0, **{k: 0 for k in KEYS}))
                a["errors"] += 1
                for k in KEYS:
                    a[k] += row[r][k]
                a["errors_with_false_cert"] += int(row[r]["false_cert"] > 0)
            if row["rev0"]["false_cert"] or row["rev1"]["false_cert"]:
                rows.append(dict(error=row["error"], rev0=row["rev0"]["false_cert"], rev1=row["rev1"]["false_cert"],
                                 trials=row["rev0"]["trials"]))
    circ[s] = dict(aggregate=agg, errors_with_false_cert=rows)
res["t6_circuit_errors_job_B_only"] = circ
# ---- record-bit permutations
perm = {s: J(f"t6_perm_{s}.json") for s in SC}
res["t6_perm_575_registered_canaries"] = {s: dict(n_sigma=v["n_sigma"], dangerous_limit_screen=v["n_dangerous_limit_screen"],
                                                  totals={r: short(v["totals"][r]) for r in REVS},
                                                  reasons=v["totals"]["rev1"]["reasons"],
                                                  sigma_with_false_cert=v["sigma_with_false_cert"]) for s, v in perm.items()}
ctl = {s: J(f"t6_perm_v3ctl_{s}.json") for s in SC}
res["t6_perm_575_positive_control_CALA_CALB_only"] = {s: dict(totals={r: short(v["totals"][r]) for r in REVS},
                                                              sigma_with_false_cert=v["sigma_with_false_cert"],
                                                              list=v["sigma_with_false_cert_list"]) for s, v in ctl.items()}
# ---- systematic stage errors (every compiled circuit)
ss = {}
for s in SC:
    agg = {}
    for f in sorted(glob.glob(os.path.join(O, f"t6_stage_sys_{s}_*.json"))):
        for row in json.load(open(f))["rows"]:
            key = "audit" if row["audit"] else "data-only"
            for r in REVS:
                a = agg.setdefault(key, {}).setdefault(r, dict(errors=0, errors_with_false_cert=0, **{k: 0 for k in KEYS}))
                a["errors"] += 1
                for k in KEYS:
                    a[k] += row[r][k]
                a["errors_with_false_cert"] += int(row[r]["false_cert"] > 0)
    ss[s] = agg
res["t6_stage_systematic_72"] = ss
# ---- single-target stage errors
sg = {}
for s in SC:
    acc = None
    dangerous = []
    for f in sorted(glob.glob(os.path.join(O, f"t6_stage_single_{s}_*.json"))):
        r = json.load(open(f))["single_target"]
        dangerous += r["dangerous"]
        if acc is None:
            acc = {k: v for k, v in r.items() if k not in ("dangerous", "with_audit_false_cert")}
        else:
            for k in ("circuits", "audit_alarms", "law_identical_benign", "tables", "false_cert_tables_data_only",
                      "circuits_with_false_cert_data_only"):
                acc[k] += r[k]
            acc["dangerous_all_caught_by_audit"] = acc["dangerous_all_caught_by_audit"] and r["dangerous_all_caught_by_audit"]
    acc["dangerous_circuits"] = [dict(label=d["label"], key=d["key"], false_cert_tables=d["false_cert_tables"], of=d["of"],
                                      audit_alarm=d["audit_alarm"]) for d in dangerous]
    e0 = table["E0 normal"][s]
    acc["p_runB_and_valid_E0"] = {r: (e0[r]["success"] + e0[r]["partial"] + e0[r]["false_cert"]) / e0[r]["trials"]
                                  for r in REVS}
    sg[s] = acc
res["t6_stage_single_720"] = sg

# ---- verdict numbers
def fc_sum(rev, include_data_only):
    tot = trials = 0
    for err, d in table.items():
        if ("data only" in err) != include_data_only:
            continue
        for s in d:
            tot += d[s][rev]["false_cert"]
            trials += d[s][rev]["trials"]
    return tot, trials


reg = {}
for r in REVS:
    f1, t1 = fc_sum(r, False)
    f2 = sum(perm[s]["totals"][r]["false_cert"] for s in SC)
    t2 = sum(perm[s]["totals"][r]["trials"] for s in SC)
    f3 = sum(ss[s]["audit"][r]["false_cert"] for s in SC)
    t3 = sum(ss[s]["audit"][r]["trials"] for s in SC)
    f4 = sum(circ[s]["aggregate"][k][r]["false_cert"] for s in SC for k in circ[s]["aggregate"] if k.endswith("|audit"))
    t4 = sum(circ[s]["aggregate"][k][r]["trials"] for s in SC for k in circ[s]["aggregate"] if k.endswith("|audit"))
    reg[r] = dict(false_cert=f1 + f2 + f3 + f4, campaigns=t1 + t2 + t3 + t4,
                  parts=dict(E_list=[f1, t1], perm575=[f2, t2], stage_systematic=[f3, t3], circuit_errors_B_only=[f4, t4]))
data_only = {}
for r in REVS:
    f1, t1 = fc_sum(r, True)
    data_only[r] = dict(E1_E6_false_cert=[f1, t1],
                        stage_systematic=[sum(ss[s]["data-only"][r]["false_cert"] for s in SC),
                                          sum(ss[s]["data-only"][r]["trials"] for s in SC)],
                        circuit_errors_B_only={k.split("|")[0]: [sum(circ[s]["aggregate"][k][r]["false_cert"] for s in SC),
                                                                 sum(circ[s]["aggregate"][k][r]["trials"] for s in SC)]
                                               for k in circ["K-median"]["aggregate"] if k.endswith("|data-only")})
res["verdict_numbers"] = dict(
    registered_protocol_with_audit=reg,
    single_target_stage_errors=dict(audit_alarm_on_every_dangerous_circuit=all(sg[s]["dangerous_all_caught_by_audit"] for s in SC),
                                    data_only_false_cert_tables={s: [sg[s]["false_cert_tables_data_only"], sg[s]["tables"]]
                                                                 for s in SC}),
    data_only_audit_missed=data_only,
    positive_control_CALA_CALB_only={r: [sum(ctl[s]["totals"][r]["false_cert"] for s in SC),
                                         sum(ctl[s]["totals"][r]["trials"] for s in SC)] for r in REVS})

# ---- leak scan of this directory with the pinned scanner (input: sealed map; output: paths/types only)
try:
    p = subprocess.run([sys.executable, "-I", os.path.join(H.ROOT, "w10_tools", "leakscan.py"), "--sealed",
                        os.path.join(H.ROOT, "w8_hdirect", "referee_sealed", "sealed_manifest.json"), "--rel-to", H.HERE,
                        "--json", os.path.join(O, "leakscan_self.json"), H.HERE], capture_output=True, text=True,
                       timeout=900)
    ls = json.load(open(os.path.join(O, "leakscan_self.json")))
    res["leakscan_self"] = dict(exit_code=p.returncode, n_findings=ls.get("n_findings"), by_type=ls.get("by_type"),
                                files_flagged=ls.get("files_flagged"), n_files_scanned=ls.get("n_files_scanned"))
except Exception as e:  # pragma: no cover
    res["leakscan_self"] = dict(error=str(e)[:300])
res["campaign_sha256_end"] = H.sha256_file(H.CAMPAIGN)
json.dump(res, open(os.path.join(H.HERE, "results.json"), "w"), indent=1, default=str)
print(json.dumps(res["verdict_numbers"], indent=1))
print(json.dumps(res["leakscan_self"], indent=1))
print(res["campaign_sha256_start"], res["campaign_sha256_end"])
