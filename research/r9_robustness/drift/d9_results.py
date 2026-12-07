"""d9_results.py -- collect out/*.json into results.json (key-ordered aggregates only; no file IDs anywhere).
Run: python -I -B d9_results.py
"""
import glob
import hashlib
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import driftlib as D  # noqa: E402


def sha(p):
    with open(p, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def load(name):
    p = os.path.join(D.OUT, name)
    return D.loadj(p) if os.path.exists(p) else None


def scen_row(r):
    mk = r.get("markov", {})
    return dict(
        desc=r["desc"], mode=r["mode"], trials=r["trials"], min_margin_over_grid=r["min_margin_over_grid"],
        p_run_b=r["p_run_b"], p_success=r["p_success"], wilson95_success=r["wilson95_success"],
        n_reported=r["n_reported"], reported_false_tables=r["false_cert_tables_reported"],
        reported_false_campaigns=r["false_cert_campaigns_reported"],
        reported_false_tables_with_v42_dup_block=r["v42_duplicate_key_block"]["false_cert_tables_reported"],
        raw_rule_S_false_tables=r["false_tables_rule_S_raw"], raw_target_tables=r["raw_target_tables"],
        raw_false_by_key=r["raw_false_by_key"], defence=r["defence"],
        target_order_guard_flags=r["target_og_flags"], stop_reasons_A=r["stop_reasons_A"],
        invalid_reasons_B_all_trials=r["invalid_reasons_B_all_trials"],
        kfg_logE_max_A_B=[r["kfg_logE_A_max"], r["kfg_logE_B_max"]],
        p_cert_correct_by_key_reported=r["p_cert_correct_by_key_reported"],
        markov_worst_bound_per_key=mk.get("worst_markov_bound_per_key"), markov_bound_kept=mk.get("bound_kept"))


def main():
    res = dict(track="r9_robustness/drift", producer="drift PRODUCER (simulation only)", date="2026-12-07",
               registration="campaign_v4_1.json sha256 ef50bd3b...4a56487", pins=D.PIN_REPORT)
    s0 = load("d0_selftest.json")
    if s0:
        res["selftest"] = {k: v for k, v in s0.items() if k != "pins"}
    fam = load("d1_families.json")
    if fam:
        res["margins_families"] = fam["summary"]
        res["margins_global_x_f"] = {p["label"]: p["min_margin"] for p in fam["points"]["global_x_f"]}
    for box in ("wide", "plausible", "tls"):
        r = load(f"d1_random_{box}_0.json")
        if r:
            res[f"margins_random_{box}"] = {k: r[k] for k in ("n", "min_margin", "n_negative", "quantiles")}
            res[f"margins_random_{box}"]["worst3"] = [dict(label=w["label"], min_margin=w["min_margin"],
                                                           d=w["worst_key"], j=w["worst_j"], prm=w["prm"])
                                                      for w in r["worst10"][:3]]
    ref = load("d1_refine.json")
    if ref:
        res["margins_refine"] = dict(min_margin=ref["min_margin"], best=ref["best"])
    det = load("d1_detuning.json")
    if det:
        res["margins_detuning"] = det["summary"]
    d2 = load("d2_extreme.json")
    if d2:
        res["extreme_iid"] = [dict(name=p["name"], min_margin=p["min_margin"],
                                   keys_outside=p["keys_outside_class_ii"], min_lambda_star=p["min_lambda_star"],
                                   wrong_cert=p["n_cert_wrong_total"], tables=p["tables"],
                                   p_cert_correct_min=min(v["p_cert_correct"] for v in p["mc"].values()),
                                   max_log_mean_E=max(v["max_log_mean_E"] for v in p["per_key"].values()))
                              for p in d2["points"]]
    for g in ("within", "ab", "extreme", "adv"):
        r = load(f"d3_{g}.json")
        if r:
            res[f"campaign_{g}"] = {k: scen_row(v) for k, v in r["scenarios"].items()}
    for part in ("part1", "part2", "part3"):
        r = load(f"d4_{part}.json")
        if r:
            res[f"memory_{part}"] = r["result"]
    d5 = load("d5_sensitivity.json")
    if d5:
        res["order_guard_sensitivity"] = {k: dict(targets=v["targets_max_ratio"], kf=v["kf_max_ratio"],
                                                  cal=v["cal_max_ratio"]) for k, v in d5["order_guard"].items()}
        res["kfg_sensitivity"] = d5["kf_g"]
    res["output_files_sha256"] = {os.path.basename(p): sha(p) for p in sorted(glob.glob(os.path.join(D.OUT, "*.json")))}
    D.dumpj(res, os.path.join(HERE, "results.json"))
    print("results.json written;", len(res), "top-level keys")


if __name__ == "__main__":
    main()
