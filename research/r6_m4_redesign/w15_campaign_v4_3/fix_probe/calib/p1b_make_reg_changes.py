"""p1b_make_reg_changes.py -- Generate fix_probe/out/registration_changes.json for Campaign v4.3 (H-D8 item 1).

Reads out/p1_f8_calibration.json and computes exact sha256 digests of the patched files in tree/chain/ vs base/chain/.
Output: fix_probe/out/registration_changes.json
"""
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
    base_reg = json.load(open(os.path.join(FIX_DIR, "base", "campaign_v4_2.json")))
    thr = cal["thresholds"]
    dens = cal["calibration_design"]["denominators"]

    changed = [
        "guide/ref/hwlib.py",
        "guide/ref/s3_probe.py",
        "guide/OPERATOR_GUIDE_KO.md",
    ]
    file_hashes = {}
    for rel in changed:
        b = os.path.join(FIX_DIR, "base", "chain", rel)
        t = os.path.join(FIX_DIR, "tree", "chain", rel)
        file_hashes[rel] = dict(
            base_v4_2_sha256=sha256_file(b),
            patched_fix_probe_sha256=sha256_file(t),
            v4_2_pin_key=f"w14_campaign_v4_2/integrate/chain/{rel}",
            v4_2_pin_matches_base=(base_reg["pins"].get(f"w14_campaign_v4_2/integrate/chain/{rel}") == sha256_file(b)),
        )

    out = dict(
        format="r6-campaign-v4.3-fixer-registration-changes/1",
        fixer="probe",
        decision="MILESTONE_H.md H-D8 item 1",
        base_registration=dict(
            file="w14_campaign_v4_2/campaign_v4_2.json",
            sha256=sha256_file(os.path.join(FIX_DIR, "base", "campaign_v4_2.json")),
        ),
        calibration_evidence=dict(
            file="w15_campaign_v4_3/fix_probe/out/p1_f8_calibration.json",
            sha256=sha256_file(os.path.join(FIX_DIR, "out", "p1_f8_calibration.json")),
        ),
        field_updates={
            "operator_chain.settings.layout.sim_region.t1_min_us": dict(
                old=176.7, new=176.6,
                reason="floor(265 / 1.5 * 10) / 10 = 176.6 < 176.6666... so an exact K-median-x1.5 device is inside sim_region",
            ),
            "operator_chain.settings.layout.sim_region.t2_min_us": dict(
                old=90.7, new=90.6,
                reason="floor(136 / 1.5 * 10) / 10 = 90.6 < 90.6666... so an exact K-median-x1.5 device is inside sim_region",
            ),
            "operator_chain.probe_rules.F8": dict(
                old=base_reg["operator_chain"]["probe_rules"]["F8"],
                new=(
                    "exact integer count checks on PRB_PAT (512 shots, 10000111) + PRB_PATC (1,024 shots, 01111000) "
                    "for six statistics (first_1 /512, first_0 /1024, pooled_0 /5120, pooled_1 /5632, "
                    "fresh_0 /5120, fresh_1 /5632; fresh = cycle i>=1 error with err_{i-1}=0): "
                    "any count > thresholds.F8_do_not_start_counts (calibrated at sim_region corner e_ro=0.05, "
                    "T1=176.6 us, T2=90.6 us, sx=3.75e-4, nominal+slow timing, exact convolution alpha=0.01) -> DO_NOT_START; "
                    "any count > thresholds.F8_other_placement_counts (calibrated at control-filter corner e_ro=0.03, "
                    "same T1/T2/sx/timing, alpha=0.01) -> choose another placement before PRE (advisory only)"
                ),
            ),
            "operator_chain.probe_rules.thresholds": dict(
                old=base_reg["operator_chain"]["probe_rules"]["thresholds"],
                new=dict(
                    F5_min_frac_u_equals_v=0.5,
                    F13_min_pi1=0.05,
                    F13_max_p11_over_pi1_squared=1.0 / 3.0,
                    F8_expected_shots=thr["F8_expected_shots"],
                    F8_do_not_start_counts=thr["F8_do_not_start_counts"],
                    F8_other_placement_counts=thr["F8_other_placement_counts"],
                ),
            ),
            "operator_chain.probe_rules.F8_calibration": dict(
                old=None,
                new=dict(
                    decision="H-D8 item 1",
                    method="exact convolution power (conv_power) of exact branch density-matrix per-shot pmfs (cross-checked against h3h5lib.Sim and producer dmsim.BranchDM to <= 8.9e-16)",
                    denominators=dens,
                    alpha_do_not_start_total=0.01,
                    alpha_do_not_start_per_stat=0.01 / 6.0,
                    do_not_start_corners=cal["calibration_design"]["dns_calibration_points"],
                    do_not_start_exact_union_bound_at_worst_corner=cal["summary"]["worst_in_sim_region_exact_ub"]["p_dns_ub"],
                    alpha_other_placement_total=0.01,
                    alpha_other_placement_per_stat=0.01 / 6.0,
                    other_placement_corners=cal["calibration_design"]["adv_calibration_points"],
                    other_placement_exact_union_bound_at_worst_corner=cal["summary"]["worst_in_ctrl_filter_exact_ub"]["p_adv_ub"],
                    do_not_start_rates=thr["F8_do_not_start_rates"],
                    other_placement_rates=thr["F8_other_placement_rates"],
                ),
            ),
            "operator_chain.probe_rules.constants_note": dict(
                old=base_reg["operator_chain"]["probe_rules"]["constants_note"],
                new=(
                    "F5 / F8 / F13 thresholds and the PAT / PATC patterns are read from here by s3_probe.py "
                    "(integrate fix F3, H-D8 item 1); F6 uses order_guard, F9 / F12 the budget block"
                ),
            ),
        },
        changed_chain_files=file_hashes,
        guide_text_updates=[
            dict(
                file="guide/OPERATOR_GUIDE_KO.md", line=232,
                change="T1 ≥ 177 µs, T2 ≥ 91 µs -> T1 ≥ 176.6 µs, T2 ≥ 90.6 µs (x1.5 경계 내림)",
            ),
            dict(
                file="guide/OPERATOR_GUIDE_KO.md", line=269,
                change="Add F8 count thresholds (F8_expected_shots, F8_do_not_start_counts, F8_other_placement_counts) to the registered constants list read by s3_probe.py",
            ),
            dict(
                file="guide/OPERATOR_GUIDE_KO.md", line=277,
                change="Update F8 pass/advisory row to list the 6 exact-law calibrated integer count thresholds for DO_NOT_START and CHOOSE_ANOTHER_PLACEMENT",
            ),
        ],
        theory_edits_needed=dict(
            substantive_changes_needed=False,
            document="w14_campaign_v4_2/theory/THEOREM_v4_2.md",
            sha256="68c9b361da4607534e3371d13757b0cf393cb8f04f237a08c6c1b98838b9ccdb",
            reason=(
                "THEOREM_v4_2.md does not hardcode any F8 threshold value, sim_region T1/T2 value, or s3_probe/hwlib sha256. "
                "Lines 824 and 854 already state that probe rules F1-F12 and layout/sim_region filters are pre-data F_0-measurable "
                "blocking-only rules that leave the per-key bound b = 9.0e-7, campaign bound 9.0e-6, and randomisation Theorem B2 unchanged. "
                "The recalibrated F8 count thresholds and floored sim_region T1/T2 remain strictly pre-data F_0-measurable blocking-only rules."
            ),
        ),
        merge_notes=(
            "Only 3 chain files are touched (hwlib.py: 4 lines; s3_probe.py: F8 constants/counts/check only; "
            "OPERATOR_GUIDE_KO.md: lines 232, 269, 277). Final v4.3 pins and operator_chain.documents digests "
            "must be recomputed after merging with fix_integrity, fix_sigma, and fix_package."
        ),
    )
    out_path = os.path.join(FIX_DIR, "out", "registration_changes.json")
    with open(out_path, "w") as fh:
        json.dump(out, fh, indent=1, ensure_ascii=False)
    print(json.dumps(dict(out_path=out_path, sha256=sha256_file(out_path), changed_chain_files=file_hashes), indent=1))


if __name__ == "__main__":
    main()
