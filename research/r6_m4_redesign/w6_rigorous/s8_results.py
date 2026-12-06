"""s8_results.py -- collect out/*.json into results.json (machine-readable summary of W6a).
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s8_results.py
"""
import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rule_s as S  # noqa: E402

OUT = os.path.join(HERE, "out")


def load(name):
    p = os.path.join(OUT, name)
    return json.load(open(p)) if os.path.exists(p) else None


def main():
    pre = json.load(open(os.path.join(HERE, "prereg_rule_s.json")))
    s1, s2, s2b, s3, s5, s7 = (load(n) for n in ("s1_visfit.json", "s2_prereg.json", "s2b_prereg_round2.json",
                                                    "s3_validity.json", "s5_power.json", "s7_recommend.json"))
    s6 = {os.path.basename(p): json.load(open(p)) for p in sorted(glob.glob(os.path.join(OUT, "s6_nulls_N*.json")))}
    r1 = {(c["pair_family"], c["theta_grid"], c["independence"]): c for c in s2["candidates"]}
    spec_default = r1.get(("posterior_raw(SPEC)", "U49", "I1 split2/8 single ideal prodD0"))
    res = dict(
        track="R6 / W6a rigorous certification rule S", date="2026-12-07",
        prereg=dict(file="prereg_rule_s.json", file_sha256=S.file_sha256(os.path.join(HERE, "prereg_rule_s.json")),
                    rule_canonical_sha256=pre["rule_canonical_sha256"], rule=pre["rule"]),
        theorem=dict(file="THEOREM.md", alpha1=1e-7, alpha2=1e-7, bound_product_laws=1e-7,
                     bound_class_ii=9e-7, bound_per_key=9e-7, bound_campaign_10_targets_union=9e-6),
        visibility_fit={k: dict(Va=v["Va"], Vb=v["Vb"],
                                misfit={st: dict(MI_min=m["MI_min"], kl_ideal_eta_max=m["kl_ideal_eta_max"],
                                                 kl_vis_eta_max=m["kl_vis_eta_max"]) for st, m in v["misfit"].items()})
                        for k, v in s1["designs"].items()},
        prereg_round1=dict(n_candidates=s2["n_candidates"], best=dict((k, s2["best"][k]) for k in
                                                                         ("pair_family", "theta_grid", "independence", "J")),
                           spec_default_posterior_U49_I1=dict(J=spec_default["J"],
                                                              Kmedian_N90_worst=spec_default["K-median"]["N90_worst"],
                                                              Klayered_N90_worst=spec_default["K-layered"]["N90_worst"])
                           if spec_default else None,
                           indep_only=s2["diagnostics"]["indep_only_N90_worst"]),
        prereg_round2=dict(n_candidates=s2b["n_candidates"], n_admissible=s2b["n_admissible"],
                           best=dict((k, s2b["best"][k]) for k in ("pair_family", "theta_grid", "independence", "J")),
                           best_N90_worst=dict(Kmedian=s2b["best"]["K-median"]["N90_worst"],
                                               Klayered=s2b["best"]["K-layered"]["N90_worst"],
                                               Kmedian_stress=s2b["best"]["K-median-stress"]["N90_worst"]),
                           admissibility={k: dict(A1=v["A1"], A2=v["A2"], min_margin=min(v["margins"].values()))
                                          for k, v in s2b["admissibility"].items()},
                           indep_diag=s2b["indep_diag"]),
        validity=s3["summary"] if s3 else None,
        validity_own_tie_boundary=(load("s3c_ftie.json") or {}).get("summary"),
        selftest=load("s0_selftest.json"),
        margins_degradation_path=load("s5b_margins.json"),
        readout_bias_stress=(load("s5c_stress.json") or {}).get("summary"),
        amendment=pre.get("amendment"),
        prereg_v1_file_sha256=S.file_sha256(os.path.join(HERE, "prereg_rule_s_v1.json")),
        power=s5["summary"] if s5 else None,
        nulls_default_alpha={k: v["summary"] for k, v in s6.items()},
        recommendation=dict((k, s7[k]) for k in ("N_S", "K_median", "confirm_summary", "table", "powerlaw",
                                                  "qpu_seconds", "scenario_rows")) if s7 else None,
    )
    with open(os.path.join(HERE, "results.json"), "w") as fh:
        json.dump(res, fh, indent=1, default=float)
    print("results.json written")


if __name__ == "__main__":
    main()
