"""e4_results.py -- H3: aggregate the own protocol Monte Carlo, negative controls, cross-checks -> results.json.

Also (final referee comparison, aggregated only): own noiseless key of every keyed W8 file vs the sealed manifest
(count of agreements; the mapping itself is never printed or written), and the producer's s2_oc.json (aggregates).
"""
import glob
import hashlib
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import h3lib as H  # noqa: E402

R6 = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
CAMP = os.path.join(R6, "w11_campaign_v4", "campaign_v4.json")
H3THR = {"K-median": 0.99, "K-layered": 0.95, "K-median-x1.5": 0.90}
START_SHA = "a3252589b412947c14eb1d624a4f99db7285000b29f1a44564991358e27a18d2"


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def merge(files):
    tot = None
    for f in files:
        a = json.load(open(f))
        if tot is None:
            tot = a
            tot["chunks"] = [a["chunk"]]
            tot["campaign_sha256_runs"] = sorted({a["campaign_sha256_at_start_of_run"], a["campaign_sha256_at_end_of_run"]})
            continue
        tot["chunks"].append(a["chunk"])
        tot["campaign_sha256_runs"] = sorted(set(tot["campaign_sha256_runs"]) | {a["campaign_sha256_at_start_of_run"],
                                                                                 a["campaign_sha256_at_end_of_run"]})
        for k, v in a.items():
            if k in ("scenario", "chunk", "campaign_sha256_at_start_of_run", "campaign_sha256_at_end_of_run",
                     "campaign_revision_read", "negative_control"):
                continue
            if k in ("kf_max_logEI", "target_wrong_key_max_pairmin"):
                tot[k] = max(tot[k], v)
            elif k in ("cal_min_modal_frac", "target_min_logEI_min", "target_min_pairmargin_min"):
                tot[k] = min(tot[k], v)
            elif isinstance(v, dict):
                for kk, vv in v.items():
                    tot[k][kk] = tot[k].get(kk, 0) + vv
            elif isinstance(v, list):
                tot[k] = [x + y for x, y in zip(tot[k], v)]
            elif isinstance(v, (int, float)):
                tot[k] = tot[k] + v
    return tot


def summarize(a):
    n = a["trials"]
    out = dict(trials=n, chunks=sorted(a["chunks"]), campaign_sha256_runs=a["campaign_sha256_runs"])
    for rv in ("rev0", "rev1"):
        k = a["success_" + rv]
        lo, hi = H.wilson(k, n)
        out["success_" + rv] = dict(n=k, p=k / n, wilson95=[lo, hi], outcomes=a["outcome_" + rv],
                                    b_invalid=a["b_invalid_" + rv],
                                    false_cert_targets_reported=a["false_cert_targets_reported_" + rv])
    out["gate"] = dict(run_b=a["gate_run_b"], stop=a["gate_stop"], stop_reasons=a["stop_reasons"],
                       kat_A=a["kat_A"], kf_alarm_A=a["kf_alarm_A"], canary_fail_A=a["canary_fail_A"])
    out["job_b"] = dict(invalid_reasons_given_run_b=a["invalid_reasons"], kat_B=a["kat_B"], kf_alarm_B=a["kf_alarm_B"],
                        canary_fail_B=a["canary_fail_B"], b_warning_rev0=a["b_warning_rev0"],
                        guard_flags_nontarget=a["guard_flags_nontarget"], target_guard_flags=a["target_guard_flag"])
    out["false_certifications"] = dict(
        targets_raw=a["false_cert_targets_raw"],
        targets_reported_rev0=a["false_cert_targets_reported_rev0"],
        targets_reported_rev1=a["false_cert_targets_reported_rev1"],
        kat_wrong_key_A=a["kat_A"]["SWAP_ALARM"] + a["kat_A"]["PIPELINE_ERROR"],
        kat_wrong_key_B=a["kat_B"]["SWAP_ALARM"] + a["kat_B"]["PIPELINE_ERROR"],
        kf_certified=a["kf_cert_any"])
    out["p_target_cert_correct_by_key_in_key_order"] = [c / n for c in a["target_cert_correct_by_key"]]
    out["min_p_target_cert_correct"] = min(out["p_target_cert_correct_by_key_in_key_order"])
    out["false_by_key_in_key_order"] = a["target_false_by_key"]
    out["kat_pass_rate_A"] = a["kat_A"]["PASS"] / (2 * n)
    out["kat_pass_rate_B"] = a["kat_B"]["PASS"] / (2 * n)
    out["kf_independence_reject_tables"] = a["kf_indep_reject_any"]
    out["diagnostics"] = dict(kf_max_logEI=a["kf_max_logEI"], cal_min_modal_frac=a["cal_min_modal_frac"],
                              target_min_logEI=a["target_min_logEI_min"],
                              target_min_pair_margin_nats=a["target_min_pairmargin_min"],
                              target_wrong_key_max_pair_min_logE=a["target_wrong_key_max_pairmin"],
                              threshold_nats=math.log(1e7))
    return out


def budget(camp):
    """R5 model expected cost per job (base/pess, one sub-job per job / per PUB) vs the registered caps."""
    b = camp["budget"]
    rows = {}
    for j in camp["jobs"]:
        r = {}
        for m, mv in b["models"].items():
            shots = sum(p["shots"] * (mv["rep_delay_s"] + b["durations_us"][p["role"]][m] * 1e-6) for p in j["pubs"])
            r[m + "_per_job"] = mv["overhead_s"] + shots
            r[m + "_per_pub"] = mv["overhead_s"] * len(j["pubs"]) + shots
        r["cap_s"] = j["max_execution_time_s"]
        r["cap_covers_all_four"] = all(r[k] <= r["cap_s"] for k in r if k != "cap_s")
        rows[j["name"]] = r
    caps = {j["name"]: j["max_execution_time_s"] for j in camp["jobs"]}
    rows["sum_caps_path_A_B"] = caps["A"] + caps["B"]
    worstA = max(v for k, v in rows["A"].items() if k.endswith(("per_job", "per_pub")))
    rows["rolling_cap_B_after_worst_A"] = min(caps["B"], math.floor(b["limit_s"] - worstA - b["rolling_cap"]["margin_s"]))
    worstB = max(v for k, v in rows["B"].items() if k.endswith(("per_job", "per_pub")))
    rows["rolling_cap_B_covers_worst_B"] = rows["rolling_cap_B_after_worst_A"] >= worstB
    return rows


def sealed_check():
    """Final referee comparison (aggregated): own noiseless key vs sealed key for every keyed file."""
    man = json.load(open(os.path.join(R6, "w8_hdirect", "qasm", "manifest.json")))
    sealed = json.load(open(os.path.join(R6, "w8_hdirect", "referee_sealed", "sealed_manifest.json")))["circuits"]
    agree, n, kf_ok = 0, 0, False
    for c in man["circuits"]:
        ops = H.parse_qasm_text(open(os.path.join(R6, "w8_hdirect", c["file"])).read())
        p, _ = H.law256(ops, H.ZERO)
        if c["role"] in ("target", "kat"):
            d = int(np.argmin([H.tvd(p, H.fejer_law(k)) for k in range(1, 11)])) + 1
            n += 1
            agree += int(sealed[c["id"]]["key"] == d and sealed[c["id"]]["role"] == c["role"])
        else:
            kf_ok = sealed[c["id"]]["role"] == "kf"
    return dict(keyed_files=n, own_noiseless_key_equals_sealed_key=agree, kf_role_agrees=kf_ok)


def main():
    res = dict(part="H3", criterion="MILESTONE_H H3 end-to-end performance (own laws, own protocol, own rule S v3)")
    res["campaign_sha256_at_start_of_work"] = START_SHA
    res["campaign_sha256_at_end_of_work"] = sha(CAMP)
    camp = json.load(open(CAMP))
    res["campaign_revision_at_end"] = camp.get("revision", 0)
    res["laws"] = json.load(open(os.path.join(HERE, "out", "e1_laws.json")))
    res["rule_crosscheck"] = json.load(open(os.path.join(HERE, "out", "e2_rule_check.json")))
    scen = {}
    for s in H.SCENARIOS[:8] + ["K-median-x1.75"] + H.SCENARIOS[8:]:
        fs = sorted(glob.glob(os.path.join(HERE, "out", "proto", f"{s}__*.json")))
        if fs:
            scen[s] = summarize(merge(fs))
    res["scenarios"] = scen
    neg = {}
    for f in sorted(glob.glob(os.path.join(HERE, "out", "negctrl", "*.json"))):
        a = json.load(open(f))
        neg[a["scenario"] + ":" + a["negative_control"]] = dict(scenario=a["scenario"], trials=a["trials"],
                                          outcome_rev0=a["outcome_rev0"], outcome_rev1=a["outcome_rev1"],
                                          stop_reasons=a["stop_reasons"], invalid_reasons=a["invalid_reasons"],
                                          false_cert_targets_raw=a["false_cert_targets_raw"],
                                          false_cert_reported_rev0=a["false_cert_targets_reported_rev0"],
                                          false_cert_reported_rev1=a["false_cert_targets_reported_rev1"],
                                          target_guard_flags=a["target_guard_flag"], kat_A=a["kat_A"])
    res["negative_controls"] = neg
    res["budget_sanity"] = budget(camp)
    try:
        prod = json.load(open(os.path.join(R6, "w11_campaign_v4", "out", "s2_oc.json")))
        cmp = {}
        for s, v in prod["scenarios"].items():
            if s in scen:
                mine = scen[s]["success_rev1" if prod["campaign_sha256"].startswith("6763") else "success_rev0"]["p"]
                cmp[s] = dict(producer_p=v["p_success"], producer_trials=v["trials"], own_p=mine,
                              diff=mine - v["p_success"])
        res["producer_s2_oc_comparison"] = dict(producer_campaign_sha256=prod["campaign_sha256"], rows=cmp,
                                                note="producer outputs may still be changing (X4 running)")
    except Exception as e:  # noqa: BLE001
        res["producer_s2_oc_comparison"] = dict(error=str(e))
    res["sealed_comparison"] = sealed_check()
    # verdict
    rows = {}
    met = True
    for s, thr in H3THR.items():
        v = scen[s]
        r = {}
        for rv in ("rev0", "rev1"):
            p, lo = v["success_" + rv]["p"], v["success_" + rv]["wilson95"][0]
            r[rv] = dict(p=p, wilson_lower=lo, thr=thr, point_ok=p >= thr, wilson_lower_ok=lo >= thr)
        r["trials_ok"] = v["trials"] >= 10000
        rows[s] = r
        met &= r["trials_ok"] and r["rev0"]["point_ok"] and r["rev1"]["point_ok"]
    fc = sum(v["false_certifications"]["targets_raw"] + v["false_certifications"]["kat_wrong_key_A"]
             + v["false_certifications"]["kat_wrong_key_B"] + v["false_certifications"]["kf_certified"]
             for v in scen.values())
    res["verdict_rows"] = rows
    res["false_certifications_all_scenarios_all_roles"] = fc
    res["trials_total"] = sum(v["trials"] for v in scen.values())
    met &= fc == 0
    res["verdict"] = "MET" if met else "NOT MET"
    json.dump(res, open(os.path.join(HERE, "results.json"), "w"), indent=1, ensure_ascii=False,
              default=lambda o: float(o))
    print(json.dumps(dict(verdict=res["verdict"], rows=rows, fc=fc, trials=res["trials_total"],
                          sha_end=res["campaign_sha256_at_end_of_work"], sealed=res["sealed_comparison"],
                          producer=res["producer_s2_oc_comparison"], budget=res["budget_sanity"]), indent=1))


if __name__ == "__main__":
    main()
