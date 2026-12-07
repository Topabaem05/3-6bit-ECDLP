"""p3_write_results.py -- Assemble fix_probe/results.json directly from computed outputs and file sha256 digests."""
import hashlib
import json
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
FIX_DIR = os.path.dirname(HERE)


def sha256_file(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def main():
    cal = json.load(open(os.path.join(FIX_DIR, "out", "p1_f8_calibration.json")))
    regch = json.load(open(os.path.join(FIX_DIR, "out", "registration_changes.json")))
    unit = json.load(open(os.path.join(FIX_DIR, "out", "t_probe_unit.json")))
    oc = json.load(open(os.path.join(FIX_DIR, "out", "p2_full_oc.json")))

    power_by_name = {r["scenario"]: r for r in cal["power_table"]}
    power_highlights = {}
    for k in (
        "K-good", "K-median", "K-layered", "K-slow", "K-median-x1.5", "K-mcm3", "K-mcm5",
        "K-median-x2", "K-median-x2.5",
        "ctrl_corner_slow(e_ro=0.03,x1.5,slow)", "sim_corner(e_ro=0.05,x1.5)",
        "sim_corner_slow(e_ro=0.05,x1.5,slow)",
        "K-median e_ro=0.040", "K-median e_ro=0.045", "K-median e_ro=0.060", "K-median e_ro=0.065",
        "K-median e_ro=0.070", "K-median e_ro=0.080", "K-median e_ro=0.100",
        "asym e01=0.015,e10=0.080", "asym e01=0.080,e10=0.015",
        "mcm_only c0=0.015,m=0.065", "mcm_only c0=0.015,m=0.070", "mcm_only c0=0.015,m=0.080",
        "reset_fail=0.08", "reset_fail=0.10", "reset_fail=0.15",
        "init_err=0.08", "init_err=0.10",
        "nonQND 1%/2%", "nonQND 3.3%/6.3% (Rudinger)", "nonQND 5%/10%",
    ):
        r = power_by_name[k]
        power_highlights[k] = dict(
            in_sim_region=r["in_sim_region"],
            in_ctrl_filter=r["in_ctrl_filter"],
            exact_dns_union_bound=r["exact_dns_union_bound"],
            p_dns_mc=r["p_dns_mc"],
            p_adv_mc=r["p_adv_mc"],
            v42_old_p_dns_mc=r["v42_old_p_dns_mc"],
            v42_old_p_adv_mc=r["v42_old_p_adv_mc"],
        )

    oc_headline = {}
    for s, r in oc["scenarios"].items():
        oc_headline[s] = dict(
            n_trials=r["n_trials"],
            P_success=r["P_success"],
            P_success_wilson95=r["P_success_wilson95"],
            P_probe_DO_NOT_START=r["P_probe_DO_NOT_START"],
            P_probe_CHOOSE_ANOTHER_PLACEMENT=r["P_probe_CHOOSE_ANOTHER_PLACEMENT"],
            reported_false=r["reported_false"],
            ruleS_false=r["ruleS_false"],
            outcomes=r["aggregate"]["outcomes"],
        )

    out = dict(
        role="FIXER probe (w15 campaign v4.3, decision H-D8 item 1)",
        date="2026-12-08",
        status="COMPLETE (prior Claude session stopped on classifier refusal after p0_setup; completed in full by Antigravity)",
        provenance=dict(
            prior_session="Claude Code stopped during s3_probe.py edit after completing p0_setup.py (base/, sim/vendor_h3h5/, PROVENANCE_COPY.json).",
            completing_agent="Antigravity (simulation only; no IBM calls, no credentials, no sealed maps, no git).",
        ),
        base_registration=regch["base_registration"],
        theory_supplement=regch["theory_edits_needed"],
        law_crosscheck=cal["law_crosscheck"],
        sim_region_rounding_fix=cal["sim_region_rounding_fix"],
        f8_thresholds=cal["thresholds"],
        f8_calibration_summary=cal["summary"],
        other_p1_checks_at_sim_corner_slow=cal["other_p1_checks_at_sim_corner_slow"],
        power_table_highlights=power_highlights,
        full_oc_90k=dict(
            total_campaigns=oc["total_campaigns"],
            total_target_tables=oc["total_target_tables"],
            total_reported_false=oc["total_reported_false"],
            total_ruleS_false=oc["total_ruleS_false"],
            total_raw_kat_kf_false=oc["total_raw_kat_kf_false"],
            f8_counts_crosscheck_200_mismatches=oc["f8_counts_crosscheck_200_mismatches"],
            h3_verdict=oc["h3_verdict"],
            scenarios=oc_headline,
        ),
        unit_tests=dict(
            all_ok=unit["all_ok"],
            summary={k: v["ok"] for k, v in unit["tests"].items()},
            tmp_cleaned=unit["tmp_cleaned"],
        ),
        changed_chain_files=regch["changed_chain_files"],
        deliverables=dict(
            patch_diff=dict(file="patch.diff", sha256=sha256_file(os.path.join(FIX_DIR, "patch.diff"))),
            registration_changes=dict(file="out/registration_changes.json",
                                      sha256=sha256_file(os.path.join(FIX_DIR, "out", "registration_changes.json"))),
            calibration_json=dict(file="out/p1_f8_calibration.json",
                                  sha256=sha256_file(os.path.join(FIX_DIR, "out", "p1_f8_calibration.json"))),
            full_oc_json=dict(file="out/p2_full_oc.json",
                              sha256=sha256_file(os.path.join(FIX_DIR, "out", "p2_full_oc.json"))),
            unit_tests_json=dict(file="out/t_probe_unit.json",
                                 sha256=sha256_file(os.path.join(FIX_DIR, "out", "t_probe_unit.json"))),
        ),
        simulation_only=True,
        ibm_calls=0,
        git=False,
    )
    out_path = os.path.join(FIX_DIR, "results.json")
    with open(out_path, "w") as fh:
        json.dump(out, fh, indent=1, ensure_ascii=False)
    print(json.dumps(dict(out_path=out_path, sha256=sha256_file(out_path), status=out["status"],
                          h3_verdict=out["full_oc_90k"]["h3_verdict"]), indent=1))


if __name__ == "__main__":
    main()
