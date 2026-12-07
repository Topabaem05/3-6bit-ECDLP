"""s7_results.py -- machine-readable results.json for W8 (X1) + automated leak scan of every non-sealed text file.

Leak rule checked here: outside referee_sealed/ no file may contain a target or KAT ID of this delivery together with
key information.  Strict form used: target / KAT IDs may appear ONLY in the delivery files whose purpose is to list
them (qasm/*.qasm, ops/*.json, qasm/manifest.json, analyst_view.json and the ldirect/ equivalents) -- never in
RESULTS.md, results.json, out/*.json, logs/ or scripts.  npz files under out/ carry IDs in their array names by
design (laws / counts per file) and are operator / referee-side data (keys are computable from them).
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s7_results.py
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import w8lib as L  # noqa: E402

LISTING_FILES = {"qasm/manifest.json", "analyst_view.json", "ldirect/manifest.json", "ldirect/analyst_view.json"}


def load(p):
    with open(os.path.join(HERE, p)) as fh:
        return json.load(fh)


def leak_scan():
    s1 = load("referee_sealed/sealed_manifest.json")["circuits"]
    s8p = os.path.join(HERE, "referee_sealed", "ldirect_sealed_manifest.json")
    s8 = json.load(open(s8p))["circuits"] if os.path.exists(s8p) else {}
    keyed = sorted([c for c, v in s1.items() if v["role"] in ("target", "kat")] + list(s8))
    kf_ids = [c for c, v in s1.items() if v["role"] == "kf"]
    findings = []
    scanned = 0
    for root, dirs, files in os.walk(HERE):
        rel_root = os.path.relpath(root, HERE)
        if rel_root.startswith("referee_sealed") or "__pycache__" in rel_root:
            continue
        for f in files:
            rel = os.path.normpath(os.path.join(rel_root, f))
            if f.endswith(".npz") or f.endswith(".pyc"):
                continue
            if rel in LISTING_FILES or rel.startswith(("qasm/", "ops/", "ldirect/qasm/", "ldirect/ops/")):
                continue
            try:
                txt = open(os.path.join(root, f)).read()
            except UnicodeDecodeError:
                continue
            scanned += 1
            for cid in keyed:
                if cid in txt:
                    findings.append((rel, "target/KAT ID present"))
                    break
    # listing files: roles only, no per-ID numbers besides sha256
    lst = []
    for rel in sorted(LISTING_FILES):
        p = os.path.join(HERE, rel)
        if not os.path.exists(p):
            continue
        txt = open(p).read()
        bad = re.findall(r'"(key|d|k|Q|cz|cz_depth|register_qubits|table|eta[^"]*|duration[^"]*)"\s*:', txt)
        if bad:
            lst.append((rel, sorted(set(bad))))
    # npz name check: names must be '<ID>|<setting>' (or CALA/CALB/KF0) only
    import numpy as np
    npz_bad = []
    for rel in ("out/laws_dmsim.npz", "out/aer_counts.npz", "out/kf0_laws_dmsim.npz", "out/ldirect_laws_dmsim.npz"):
        p = os.path.join(HERE, rel)
        if os.path.exists(p):
            for k in np.load(p).files:
                if not re.fullmatch(r"(W8[A-Z0-9]{4}|CALA|CALB|KF0|KFsym)\|K-[a-z0-9.\-]+(\|\d+)?", k):
                    npz_bad.append((rel, k))
    return dict(text_files_scanned=scanned, id_findings=findings, listing_file_findings=lst, npz_name_findings=npz_bad,
                kf_ids_allowed_in_reports=kf_ids, ok=not findings and not lst and not npz_bad)


def main():
    s1 = load("out/s1_deliver.json")
    s2 = load("out/s2_atrace.json")
    s3 = load("out/s3_blocks.json")
    s4 = load("out/s4_noiseless.json")
    s5 = load("out/s5_laws.json")
    s6 = load("out/s6_aer.json") if os.path.exists(os.path.join(HERE, "out", "s6_aer.json")) else None
    s8 = load("out/s8_ldirect.json") if os.path.exists(os.path.join(HERE, "out", "s8_ldirect.json")) else None
    an = load("analyst_view.json")
    leak = leak_scan()
    res = dict(
        track="R6 / W8 (X1) H-direct campaign-v4 delivery", date="2026-12-07",
        milestone="M4H criterion H1 (+ inputs for H3, H5, H7)", simulation_only=True,
        design=dict(policy="H-direct", layout="T5", ma=4, mb=4, a_stages="W1c R-variant (SPEC section 8)",
                    b_stages="W1a L-direct full domain"),
        compiler=dict(file="compile_hdirect.py", sha256=L.sha256_file(os.path.join(HERE, "compile_hdirect.py")),
                      stdlib_only=s2["static"]["imports"], library="lib/lib_hdirect_T5_by_table.json",
                      library_sha256_pinned=s2["static"]["lib_sha256_pinned"],
                      library_sha256_matches_file=s2["static"]["lib_sha256_pinned"] == s2["static"]["lib_sha256_file"],
                      library_key="(translation table, reachable domain or 'full', placement)",
                      placement_rule_default="a-only", placement=s1["compile"]["placements_all"],
                      ops_equal_W4_H_direct=f'{s1["compile"]["ops_equal_W4_H_direct"]}/10',
                      W5_primary_files_matched=f'{s1["compile"]["W5_files_matched_by_some_key"]}/{s1["compile"]["W5_primary_files"]}',
                      rule_a_only_equals_rule_total=s1["compile"]["rule_a_only_equals_rule_total_W4"],
                      counts=s2["modes"]["V|a-only"]["counts"], opened_files=s2["modes"]["V|a-only"]["opened_files"]),
        trace={m: dict(violations=v["total_violations"], g_q_comparisons=v["g_q_comparisons"],
                       kinds=v["violation_kinds"], instrumented_equals_plain=v["instrumented_equals_plain"])
               for m, v in s2["modes"].items()},
        canaries=s2["canaries_detected_out_of_10"], static=s2["static"],
        b_tables_identical_over_G=s2["b_tables_identical_over_G"],
        stage_tables_and_domains_equal_referee_EC=s2["stage_tables_and_domains_equal_referee_EC"],
        blocks=dict(n_blocks=s3["n_blocks"], both_paths_ok=s3["blocks_both_paths_ok"], files_ok=s3["files_all_ok"],
                    max_own_dev_a_domain=s3["max_own_dev_a_domain"], max_own_dev_b_full=s3["max_own_dev_b_full"],
                    qcec=s3["qcec_results_count"], placement_unique_per_file=s3["placement_inference_unique_per_file"],
                    mutations=s3["mutations"], positive_controls=dict(n=s3["positive_controls"]["n"],
                                                                      as_expected=s3["positive_controls"]["as_expected"]),
                    kf_blocks={k: s3["kf_blocks"][k] for k in ("n", "own_ok", "qcec_ok", "max_own_dev")},
                    qcec_semantics_selftest_all_as_expected=all(v["as_expected"] for v in
                                                                s3["qcec_semantics_selftest"].values())),
        noiseless={k: s4[k] for k in ("max_tvd_vs_reference", "max_tvd_between_paths", "all_le_1e_12",
                                      "structure_all_ok", "targets_cover_keys_1_to_10", "kat_keys",
                                      "negative_controls", "kf")},
        kf=dict(design=s1["kf"]["design"], phi_a=s1["kf"]["phi_a"], phi_b=s1["kf"]["phi_b"], cz=s1["kf"]["cz"],
                cz_per_stage=s1["kf"]["cz_per_stage"], x_control_per_stage=s1["kf"]["x_control_per_stage"],
                duration_us_K_median=s1["kf"]["duration_us_K_median"], duration_us_K_slow=s1["kf"]["duration_us_K_slow"],
                stage_meas_time_max_abs_diff_ns=s1["kf"]["stage_meas_time_ns_K_median"]["max_abs_diff_vs_target_mean"],
                transpile=s1["kf"]["transpile_T5_cz_sxx_by_level"],
                mi_per_shot_by_setting={s: s5["per_setting"][s]["kf"]["mi_nats_per_shot"] for s in s5["settings"]},
                tvd_to_product_by_setting={s: s5["per_setting"][s]["kf"]["tvd_to_product"] for s in s5["settings"]},
                n_times_mi_8192_by_setting={s: s5["per_setting"][s]["kf"]["n_times_mi_at_8192"] for s in s5["settings"]},
                kf0_mi_per_shot_by_setting={s: s5["per_setting"][s]["kf0"]["mi_nats_per_shot"] for s in s5["settings"]},
                kf0_n_times_mi_8192_by_setting={s: s5["per_setting"][s]["kf0"]["n_times_mi_at_8192"]
                                                for s in s5["settings"]},
                max_key_pair_advantage_by_setting={s: s5["per_setting"][s]["kf"]["max_key_advantage_pair_stat"]
                                                   for s in s5["settings"]},
                kfsym_max_key_pair_advantage_by_setting={s: s5["per_setting"][s]["kfsym"]["max_key_advantage_pair_stat"]
                                                         for s in s5["settings"]},
                gate_rule_s_v2_N8192=(load("out/s9_kf_gate.json") if os.path.exists(os.path.join(
                    HERE, "out", "s9_kf_gate.json")) else None)),
        laws=dict(file="out/laws_dmsim.npz", sha256=s5["laws_file_sha256"], n_laws=s5["n_laws"],
                  per_setting={s: {k: v for k, v in s5["per_setting"][s].items() if k not in ("kf", "kf0", "cal")}
                               for s in s5["settings"]},
                  cal={s: s5["per_setting"][s]["cal"] for s in s5["settings"]},
                  crosscheck_same_ops_max_tvd=s5["crosscheck_same_ops_max_tvd"]),
        aer=(dict(file="out/aer_counts.npz", sha256=s6["counts_file_sha256"], n_runs=s6["n_runs"],
                  per_setting=s6["per_setting"], ks_uniformity_of_null_p=s6["ks_uniformity_of_null_p"],
                  bonferroni_min_p=s6["bonferroni_min_p"], validation=s6["validation"]) if s6 else None),
        analyst_view=dict(file="analyst_view.json", n_targets=len(an["target_ids"]), n_kats=len(an["kat_ids"]),
                          kf=1, cal=an["cal_ids"]),
        delivery={k: s1["delivery"][k] for k in ("n_files", "ids_reused_from_sealed", "id_format",
                                                 "old_id_patterns_avoided", "roles",
                                                 "roundtrip_qasm_and_ops_equal_compile", "all_qasm_sha256_distinct",
                                                 "headers_identical_except_id", "leak_scan")},
        ldirect_fallback=s8,
        leak_scan_reports=leak,
        reproduce=[
            "cd /Users/topamini/code/양자연구/research/r6_m4_redesign/w8_hdirect",
            "/Users/topamini/code/양자연구/.venv/bin/python -I s0_build_lib.py",
            "/Users/topamini/code/양자연구/.venv/bin/python -I s1_compile_deliver.py",
            "/Users/topamini/code/양자연구/.venv/bin/python -I s2_atrace.py",
            "/Users/topamini/code/양자연구/.venv/bin/python -I s3_blocks.py",
            "/Users/topamini/code/양자연구/.venv/bin/python -I s4_noiseless.py",
            "/Users/topamini/code/양자연구/.venv/bin/python -I s5_laws.py",
            "/Users/topamini/code/양자연구/.venv/bin/python -I s6_aer.py validate",
            "for s in K-median K-layered K-median-x1.5; do /Users/topamini/code/양자연구/.venv/bin/python -I s6_aer.py run $s 1000000; done",
            "/Users/topamini/code/양자연구/.venv/bin/python -I s6_aer.py summarize",
            "/Users/topamini/code/양자연구/.venv/bin/python -I s8_ldirect_redeliver.py",
            "/Users/topamini/code/양자연구/.venv/bin/python -I s9_kf_gate.py 2000",
            "/Users/topamini/code/양자연구/.venv/bin/python -I s7_results.py",
            "/Users/topamini/code/양자연구/.venv/bin/python -I compile_hdirect.py QX QY out.qasm"])
    L.dumpj(res, os.path.join(HERE, "results.json"))
    print("leak scan", leak)


if __name__ == "__main__":
    main()
