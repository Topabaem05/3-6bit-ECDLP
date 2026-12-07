"""h9_results.py -- assemble results.json of part H2_H4 from out/*.json (no ID -> key data).
Run: /Users/topamini/code/양자연구/.venv/bin/python -I h9_results.py <campaign_sha256_at_start>
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import h24lib as L  # noqa: E402


def lj(n):
    with open(os.path.join(HERE, "out", n)) as fh:
        return json.load(fh)


def main():
    start = sys.argv[1] if len(sys.argv) > 1 else None
    end = L.sha256_file(os.path.join(L.R6, "w11_campaign_v4", "campaign_v4.json"))
    pins = {t: lj(f"h2_pins_{t}.json") for t in ("rev0", "current")}
    tam = lj("h2_tamper.json")
    leak = lj("h2_leak.json")
    ctl = lj("h2_leak_controls.json")
    cmpr = lj("h2_referee_compare.json")
    bud = lj("h4_budget.json")
    cur = bud["campaigns"]["current"]
    out = dict(
        part="H2_H4", verifier="V-eval3 (independent)", date="2026-12-07",
        campaign_sha256_start=start, campaign_sha256_end=end,
        campaign_revisions_seen={"rev0": pins["rev0"]["campaign_sha256_start"], "rev1(current)": pins["current"]["campaign_sha256_start"]},
        verdicts={
            "H2": dict(verdict="MET", caveat="campaign file's own sha256 is checked by the analyst only when the caller passes "
                                             "it, and never by the referee path (see issues)"),
            "H4": dict(verdict="MET")},
        H2=dict(
            pins={t: dict(n_checks=p["n_checks"], n_mismatch=p["n_mismatch"], n_decision_pins=p["n_decision_pins"],
                          n_decision_pin_mismatch=p["n_decision_pin_mismatch"],
                          embedded_constants_agree=p["embedded_constants_agree_with_registration"],
                          code_fields_pinned=p["campaign_code_fields_pinned"],
                          calibration_circuits_pinned=p["calibration_circuits_pinned"],
                          manifest_ids_equal_campaign_ids=p["manifest_ids_equal_campaign_ids"],
                          v3_vs_v2_changed_rule_keys=p["rule_v3_vs_v2_changed_rule_keys"],
                          v3_vs_v2_changed_independence_keys=p["rule_v3_vs_v2_changed_independence_keys"])
                  for t, p in pins.items()},
            tamper=dict(n_cases=tam["n_cases"], n_as_expected=tam["n_as_expected"],
                        cases={c["case"]: dict(outcome=c["outcome"], expected_sha_passed=c["expected_campaign_sha256_passed"],
                                               error=c["error"]) for c in tam["cases"]},
                        referee=tam["referee"]),
            leak_scan=dict(n_files_scanned=leak["n_files_scanned"], per_class=leak["per_class"],
                           analyst_visible_structure=leak["analyst_visible_structure"],
                           n_files_with_leak_or_review=sum(1 for r in leak["report"] if r["findings"]),
                           controls=dict(positive=f"{ctl['n_positive_detected']}/{ctl['n_positive']}",
                                         negative=f"{ctl['n_negative_clean']}/{ctl['n_negative']}",
                                         producer_cz_by_key_table_in_key_order=ctl["producer_cz_by_key_table"])),
            truth_vs_sealed=cmpr),
        H4={t: dict(campaign_sha256=c["campaign_sha256"], derived_paths=c["derived_paths"],
                    registered_paths_equal_derived=c["registered_paths_equal_derived"],
                    sum_caps_by_path={"->".join(r["path"]): r["sum_caps_s"] for r in c["paths"]},
                    worst_sum_caps_s=c["worst_sum_caps_s"],
                    job_costs_registered_durations={n: j["registered_durations"]["cost_s"] for n, j in c["jobs"].items()},
                    job_caps={n: j["cap_s"] for n, j in c["jobs"].items()},
                    job_min_margin_own_durations_s={n: j["own_conservative_durations"]["min_margin_s"] for n, j in c["jobs"].items()},
                    path_max_expected_s={"->".join(r["path"]): r["max_expected_cost_s"] for r in c["paths"]},
                    break_even_job_ms_per_shot={n: j["break_even_ms_per_shot_job_reaches_cap"] for n, j in c["jobs"].items()},
                    break_even_path_ms_per_shot={"->".join(r["path"]): r["break_even_ms_per_shot_path_reaches_480"]
                                                 for r in c["paths"]},
                    rolling_cap=c["rolling_cap"], producer_comparison=c["producer_comparison"])
            for t, c in bud["campaigns"].items()},
        H4_durations=bud["duration_check"],
        reproduce=["/Users/topamini/code/양자연구/.venv/bin/python -I h2_pins.py",
                   "/Users/topamini/code/양자연구/.venv/bin/python -I h2_pins.py ../../../w11_campaign_v4/out/rev0/campaign_v4_rev0.json "
                   "a3252589b412947c14eb1d624a4f99db7285000b29f1a44564991358e27a18d2 rev0",
                   "/Users/topamini/code/양자연구/.venv/bin/python -I h2_tamper.py",
                   "/Users/topamini/code/양자연구/.venv/bin/python -I h2_leak.py",
                   "/Users/topamini/code/양자연구/.venv/bin/python -I h2_leak_controls.py",
                   "/Users/topamini/code/양자연구/.venv/bin/python -I h4_budget.py",
                   "/Users/topamini/code/양자연구/.venv/bin/python -I h2_referee_compare.py   # final referee comparison (opens the sealed manifest; aggregated output)",
                   "/Users/topamini/code/양자연구/.venv/bin/python -I h9_results.py <campaign sha256 at start>"],
        note="simulation only; nothing submitted to IBM; no ID -> key data in this file")
    L.dumpj(out, os.path.join(HERE, "results.json"))
    print("campaign sha256 start", start, "end", end)


if __name__ == "__main__":
    main()
