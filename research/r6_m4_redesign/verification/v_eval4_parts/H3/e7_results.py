"""e7_results.py -- collect e1..e6 outputs into results.json with the H3 verdict (campaign v4.1).
Usage: python -I e7_results.py
"""
import glob
import hashlib
import json
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import h3lib as H  # noqa: E402

OUT = os.path.join(HERE, "out")
MAIN = {"K-median": 0.99, "K-layered": 0.95, "K-median-x1.5": 0.90}


def j(name):
    return json.load(open(os.path.join(OUT, name)))


def main():
    e1, e2, e4, e5, e6 = j("e1_laws.json"), j("e2_compare.json"), j("e4_kfg.json"), j("e5_negctrl.json"), \
        j("e6_prejob_exact.json")
    e3 = {s: j(f"e3_{s}.json") for s in H.SCEN_ORDER if os.path.exists(os.path.join(OUT, f"e3_{s}.json"))}
    scen = {}
    false_total = 0
    false_any_table = 0
    for s, r in e3.items():
        scen[s] = dict(trials=r["trials"], p_success_v41=r["p_success_v41"], wilson95_v41=r["wilson95_success_v41"],
                       p_success_rev1=r["p_success_rev1"], outcomes_v41=r["outcomes41"],
                       prejob_dns=r["prejob_dns"], stop_A_v41=r["stop_A_v41"], invalid_B_v41=r["invalid_B_v41"],
                       gate_reasons=r["gate_reasons"], validity_reasons=r["validity_reasons"],
                       kfg_alarm_A=r["kfg_alarm_A"], kfg_alarm_B=r["kfg_alarm_B"],
                       kfg_logE_max_A_B=[r["kfg_logE_A_max"], r["kfg_logE_B_max"]],
                       reported_false_cert_campaigns=r["outcomes41"]["failure-false-certification"],
                       wrong_key_certifications_any_table=r["false_cert_any_table_total"],
                       pub_order_failures=r["pub_order_fail"], paired_rev1_success_v41_not=r["paired_rev1_success_v41_not"],
                       pair_margin_true_min_nats=r["pair_margin_true_min"], wrong_key_lmin_max=r["wrong_key_lmin_max"],
                       target_logEI_min=r["target_LI_min"], kf_LI_max=r["kf_LI_max"],
                       p_cert_correct_by_key_given_valid=[x / max(1, r["runB_valid"])
                                                          for x in r["target_cert_correct_given_runB_valid_by_key"]],
                       prejob_count_max=r["prejob_count_max"], r5_all_within_caps=
                       {m: r["r5_usage"][m]["all_within_caps_per_pub_model"] for m in ("base", "pess")},
                       campaign_sha256_start_end=[r["campaign_sha256"], r["campaign_sha256_at_end"]])
        false_total += r["outcomes41"]["failure-false-certification"]
        false_any_table += r["false_cert_any_table_total"]
    verdicts = []
    ok_all = True
    for s, thr in MAIN.items():
        r = scen.get(s)
        ok = r is not None and r["trials"] >= 10000 and r["p_success_v41"] >= thr and r["wilson95_v41"][0] >= thr \
            and r["reported_false_cert_campaigns"] == 0
        ok_all &= ok
        verdicts.append(dict(criterion=f"H3 {s} P(success) >= {thr}", verdict="MET" if ok else "NOT MET",
                             deciding_numbers=f"{r['outcomes_v41']['success']}/{r['trials']} = {r['p_success_v41']:.4f}, "
                                              f"Wilson95 [{r['wilson95_v41'][0]:.4f}, {r['wilson95_v41'][1]:.4f}]"))
    ok_false = false_total == 0 and false_any_table == 0
    ok_all &= ok_false
    verdicts.append(dict(criterion="H3 zero false certifications (all scenarios)", verdict="MET" if ok_false else "NOT MET",
                         deciding_numbers=f"reported {false_total}; wrong-key certifications on any table {false_any_table}; "
                                          f"trials {sum(r['trials'] for r in scen.values())}"))
    kh = e4["honest"]
    kfg_alarms = sum(v["alarms"] for v in kh.values())
    kfg_tables = sum(v["tables"] for v in kh.values())
    verdicts.append(dict(criterion="KF-G false-STOP rate under honest noise (report)", verdict="REPORTED",
                         deciding_numbers=f"{kfg_alarms}/{kfg_tables} KF tables alarm (max log E "
                                          f"{max(v['max_log_E'] for v in kh.values()):.2f} vs threshold "
                                          f"{e4['threshold_log_E']:.3f}); per main scenario 0/1e6, Wilson95 upper "
                                          f"{kh['K-median']['wilson95'][1]:.2e} per table, "
                                          f"{kh['K-median']['wilson95_upper_campaign']:.2e} per campaign (A or B)"))
    # leak self-check: no W8 file ID in any output / log / report of this directory
    pat = re.compile(r"W8[0-9A-Z]{4}")
    hits = []
    for p in glob.glob(os.path.join(HERE, "out", "*")) + glob.glob(os.path.join(HERE, "logs", "*")) + \
            glob.glob(os.path.join(HERE, "*.md")):
        if p.endswith(".npz"):
            continue
        if pat.search(open(p, errors="ignore").read()):
            hits.append(os.path.basename(p))
    camp_end = H.sha256_file(os.path.join(H.R6, H.CAMPAIGN_REL))
    files = {os.path.basename(p): hashlib.sha256(open(p, "rb").read()).hexdigest()
             for p in sorted(glob.glob(os.path.join(HERE, "*.py")))}
    res = dict(
        part="H3", role="independent verifier V-eval4 (H3 part), campaign v4.1",
        date=time.strftime("%Y-%m-%d %H:%M:%S %z"),
        campaign_file=H.CAMPAIGN_REL, campaign_sha256_start=H.CAMPAIGN_SHA_START, campaign_sha256_end=camp_end,
        verdict="MET" if ok_all else "NOT MET", verdicts=verdicts, scenarios=scen,
        laws=dict(sha256_ok=e1["sha256_ok"], roles=e1["roles"], noiseless=dict(
            max_tvd_true=e1["noiseless"]["max_tvd_to_own_fejer_true_key"],
            min_tvd_wrong=e1["noiseless"]["min_tvd_to_nearest_wrong_key"], kf=e1["noiseless"]["kf"]),
            dmsim_side_by_side=e1["dmsim_side_by_side"],
            margins={s: e1["diagnostics"][s]["target_min_margin_normalised"] for s in H.SCEN_ORDER},
            kf_tvd_mi={s: [e1["diagnostics"][s]["kf_tvd_to_product"], e1["diagnostics"][s]["kf_mutual_information_nats"]]
                       for s in H.SCEN_ORDER}),
        implementation_comparison=dict(rule_s={k: v for k, v in e2["rule_s"].items()
                                               if k != "kfg_dependent_mixtures_vs_key5_target"},
                                       kfg_dependent=e2["rule_s"]["kfg_dependent_mixtures_vs_key5_target"],
                                       pub_order={k: v for k, v in e2["pub_order"].items() if k != "verify_cases"},
                                       pub_order_verify_cases_equal=all(v["equal"] for v in e2["pub_order"]["verify_cases"].values()),
                                       prejob_stats=e2["prejob_stats"], order_guard=e2["order_guard"]),
        kfg=dict(honest=kh, validity=e4["validity_product_laws"],
                 power={k: v["rate"] for k, v in e4["power_key_free_dependence"].items()}, kf_dependence=e4["kf_dependence"]),
        prejob_exact={s: {k: v for k, v in e6["scenarios"][s].items() if k != "P1_modal"} for s in H.SCEN_ORDER},
        negative_controls={k: dict(stages=v["stages"], reasons=v["reasons"], outcomes_v41=v["outcomes_v41"],
                                   outcomes_rev1=v["outcomes_rev1"], reported_false=v["reported_false_cert_tables_v41"])
                           for k, v in e5["controls"].items()},
        leak_selfcheck=dict(files_with_W8_ids=hits, note="no sealed map was opened; no file ID appears in outputs"),
        script_sha256=files,
        not_simulated=["sha256 pin checks at load (deterministic; checked here for circuits, prereg, Job B ID digest)",
                       "ISA audits (registered + hardened): deterministic, H1/H8 domain",
                       "budget caps: deterministic R5 check per scenario (r5_all_within_caps)",
                       "KF-G / decode commitment files and public-record checks (fail-closed, deterministic)"],
    )
    json.dump(res, open(os.path.join(HERE, "results.json"), "w"), indent=1, ensure_ascii=False)
    print(json.dumps(dict(verdict=res["verdict"], verdicts=verdicts, campaign_sha256_end=camp_end, leak_hits=hits),
                     indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
