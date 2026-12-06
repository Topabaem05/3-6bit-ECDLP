#!/usr/bin/env python3
"""Collect the adversarial-verification numbers into verification/verification.json.
Compares the researcher's stored outputs (../out) with the sandbox reruns (rerun/out) and the independent checks
(out/v*.json).  usage: python -I make_verification_json.py"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
TRACK = os.path.dirname(HERE)


def load(p):
    try:
        return json.load(open(p))
    except FileNotFoundError:
        return None


res = {"reruns": {}, "independent": {}}
for f in ("g1_p7.json", "g1_p13.json", "g1_p61.json"):
    a, b = load(os.path.join(TRACK, "out", f)), load(os.path.join(HERE, "rerun", "out", f))
    if a and b:
        res["reruns"][f] = {k: {"stored_cz_per_stage": a["per_run"][k]["cz_per_stage_mean"],
                                "rerun_cz_per_stage": b["per_run"][k]["cz_per_stage_mean"],
                                "stored_all_verified": a["per_run"][k]["all_verified"],
                                "rerun_all_verified": b["per_run"][k]["all_verified"],
                                "rerun_cz_per_run_at_pkg_mcm": b["per_run"][k].get("cz_per_run_at_pkg_mcm")}
                            for k in a["per_run"]}
for f in ("g2_counting.json", "g3_literature.json", "selftest.json", "g4_dl_adders.json"):
    a, b = load(os.path.join(TRACK, "out", f)), load(os.path.join(HERE, "rerun", "out", f))
    if a and b:
        if f == "g4_dl_adders.json":
            res["reruns"][f] = {"identical_per_stage_means": all(x["per_stage_mean"] == y["per_stage_mean"]
                                                                  for x, y in zip(a["adders"], b["adders"])),
                                "per_run_at_pkg_mcm": {x["r"]: x.get("per_run_at_pkg_mcm") for x in b["adders"] if x.get("per_run_at_pkg_mcm")},
                                "aqft_max_basis_infidelity_range": [min(rw["verify_aqft"]["max_basis_infidelity"] for x in b["adders"] for rw in x["lowered_representatives"]),
                                                                    max(rw["verify_aqft"]["max_basis_infidelity"] for x in b["adders"] for rw in x["lowered_representatives"])],
                                "aqft_superposition_fidelity_range": [min(rw["verify_aqft"]["superposition_fidelity"] for x in b["adders"] for rw in x["lowered_representatives"]),
                                                                      max(rw["verify_aqft"]["superposition_fidelity"] for x in b["adders"] for rw in x["lowered_representatives"])],
                                "n4_r11_exact_all_to_all_cz_per_stage": b["adders"][0]["per_stage_mean"]["exact_all_to_all_cz"]}
        else:
            a.pop("description", None)
            b.pop("description", None)
            res["reruns"][f] = {"identical": a == b}
c = load(os.path.join(HERE, "rerun", "out", "g1c_n8_spotcheck.json"))
c0 = load(os.path.join(TRACK, "out", "g1c_n8_spotcheck.json"))
if c and c0:
    res["reruns"]["g1c_n8_spotcheck.json"] = {k: (c0.get(k), c.get(k)) for k in ("mct_gates", "proxy_cz", "transpiled_cz", "depth2q")}
    res["reruns"]["g1c_n8_spotcheck.json"]["rerun_verify_ok"] = c["verify"]["ok"]
for f in ("v1_qasm.json", "v2_curves.json", "v3_counting.json", "v4_p7.json", "v4b_pitfall.json", "v5_beauregard.json"):
    d = load(os.path.join(HERE, "out", f))
    if d is None:
        continue
    if f == "v1_qasm.json":
        d = {k: d[k] for k in ("n_lines", "totals", "cz_depth_global", "sum_stage_cz", "all_stage_constants_match")} | \
            {"stage_cz": [s["cz"] for s in d["stages"]]}
    if f == "v2_curves.json":
        d = {"all_curves_ok": all(x["r_prime"] and x["ord_G_is_r"] and x["Q_matches"] and x.get("is_smallest", True) for x in d["curves"]),
             "all_translations_single_r_cycles": all(x["all_single_r_cycles"] for x in d["translations"]),
             "conjugation_identity_all_curves": all(x["pi_C_equals_sigma_inv_add_k_sigma_all_stages"] for x in d["conjugation"]),
             "F127_squaring_vs_rotation": d["F127_squaring_vs_rotation"]}
    if f == "v4_p7.json":
        d = {k: d[k] for k in ("totals_cz", "all_operator_equal", "pitfall_stages_wrong_with_default_True")}
    res["independent"][f] = d
res["inconclusive"] = {f: open(os.path.join(HERE, "out", f)).read().strip()
                       for f in ("log_v6_K8_timeout.txt", "log_v6b_B18_proven_timeout.txt")
                       if os.path.exists(os.path.join(HERE, "out", f))}
json.dump(res, open(os.path.join(HERE, "verification.json"), "w"), indent=1, default=str)
print(json.dumps(res, indent=1, default=str))
