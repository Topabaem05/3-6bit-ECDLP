"""s9_results.py -- results.json (headline numbers from out/*.json), leak scan and sealed-file audit.

Leak scan: every delivered file ID (w8_hdirect qasm/manifest.json, w8_hdirect/ldirect/manifest.json,
w6_ldirect/qasm/manifest.json, the v4.1 registration's PUB IDs) is searched in every file of this directory (text
files by content, npz files by member names, JSON keys and values).  Any hit fails.  This track never stores IDs, so
no ID -> key pairing can exist in its files.
Sealed-file audit: the runtime code path (ldlib import, per-key compile, law loading, one small campaign batch) is run
under sys.addaudithook('open'); any opened path containing 'referee_sealed' fails.
Run: python -I -B s9_results.py
"""
import sys

sys.dont_write_bytecode = True
import glob  # noqa: E402
import json  # noqa: E402
import os  # noqa: E402
import re  # noqa: E402
import zipfile  # noqa: E402

OPENED = []


def _hook(event, args):
    if event == "open" and args and isinstance(args[0], (str, bytes)):
        OPENED.append(os.fsdecode(args[0]))


sys.addaudithook(_hook)
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402

import ldlib as LD  # noqa: E402


def delivered_ids():
    ids = set()
    for f in (os.path.join(LD.W8, "qasm", "manifest.json"), os.path.join(LD.W8, "ldirect", "manifest.json"),
              os.path.join(LD.W6, "qasm", "manifest.json")):
        m = LD.loadj(f)
        for c in m["circuits"]:
            ids.add(c["id"] if isinstance(c, dict) else str(c))
    c41 = LD.load_campaign_v41()
    for j in c41["jobs"]:
        for p in j["pubs"]:
            if p["role"] != "cal":
                ids.add(p["id"])
    return sorted(ids)


def leak_scan(ids):
    pat = re.compile(r"(?<![A-Za-z0-9])(" + "|".join(re.escape(i) for i in ids) + r")(?![A-Za-z0-9])")
    hits, n = [], 0
    for f in sorted(glob.glob(os.path.join(HERE, "**", "*"), recursive=True)):
        if os.path.isdir(f) or "__pycache__" in f:
            continue
        n += 1
        rel = os.path.relpath(f, HERE)
        if f.endswith(".npz"):
            with zipfile.ZipFile(f) as z:
                for nm in z.namelist():
                    if pat.search(nm):
                        hits.append((rel, nm))
            continue
        try:
            txt = open(f, encoding="utf-8").read()
        except UnicodeDecodeError:
            continue
        for m in pat.finditer(txt):
            hits.append((rel, m.group(1)))
    return n, hits


def sealed_audit():
    OPENED.clear()
    c41 = LD.load_campaign_v41()
    cs = LD.campaign_structure(c41)
    for des in ("L", "H"):
        for d in LD.KEYS:
            LD.compile_key(des, d)
        laws = LD.KeyLaws(des, "K-median")
        rs = LD.WL.rule(LD.DESIGNS[des])[1]
        LD.run_batch(cs, laws, 10, "r9ld-audit", rs)
    LD.build_kf_l()
    bad = [p for p in OPENED if "referee_sealed" in p]
    return dict(paths_opened=len(OPENED), referee_sealed_opened=len(bad), ok=not bad)


def main():
    J = lambda n: LD.loadj(os.path.join(LD.OUT, n))  # noqa: E731
    s0, s1, s2, s4, s5 = J("s0_compile.json"), J("s1_kf_ldirect.json"), J("s2_laws.json"), J("s4_summary.json"), \
        J("s5_budget.json")
    idt = J("s3b_identity.json") if os.path.exists(os.path.join(LD.OUT, "s3b_identity.json")) else None
    L, H = LD.DESIGNS["L"], LD.DESIGNS["H"]
    cells = s4["cells"]

    def cell(d, N, s):
        c = cells.get(f"{d}|{N}|{s}")
        if c is None:
            return None
        return dict(trials=c["trials"], n_success=c["n_success"], p_success=c["p_success"],
                    wilson95=c["wilson95_success"], outcomes=c["outcomes"], p_stop_at_A=c["p_stop_at_A"],
                    n_invalid_B=c["n_invalid_B"], false_cert_reported=c["false_cert_campaigns_reported"],
                    raw_B_false_cert_tables=c["raw_B_false_cert_tables_total"],
                    gate_kat_pass_rate_by_k=c["gate_kat_pass_rate_by_k"],
                    p_cert_correct_reported_by_key=c["p_cert_correct_reported_by_key"],
                    raw_B_p_cert_correct_by_key=c["raw_B_p_cert_correct_by_key"],
                    kfg_alarms=[c["kfg_alarms_A"], c["kfg_alarms_B_all_trials"]],
                    kfg_logE_max=[c["kfg_logE_A"]["max"], c["kfg_logE_B"]["max"]],
                    qpu_usage_mean_s=c.get("qpu_usage_s", {}).get("pess_per_pub", {}).get("mean"),
                    h3_pass_wilson_lower=c.get("h3_pass_wilson_lower"))
    ids = delivered_ids()
    nfiles, hits = leak_scan(ids)
    audit = sealed_audit()
    res = dict(
        track="r9_robustness/ldirect_backup (PRODUCER): backup design L-direct / T5 / (4,4) under the fixed-N campaign "
              "v4.1 procedure, compared with H-direct",
        date="2026-12-07", simulation_only=True, registration_sha256=LD.CAMPAIGN_SHA, upstream_pins=LD.PINS,
        circuits=dict(ldirect=dict(compiler=s0["compilers"]["L-direct"]["compiler"],
                                   delivered_multiset_equal=s0["compilers"]["L-direct"]["delivered_multiset_equal"],
                                   noiseless_tvd_max=s0["compilers"]["L-direct"]["noiseless_tvd_max"],
                                   cz_by_key=s0["compilers"]["L-direct"]["cz_by_key"],
                                   duration_us_K_median=s0["compilers"]["L-direct"]["duration_us_K_median"]),
                      hdirect=dict(delivered_multiset_equal=s0["compilers"]["H-direct"]["delivered_multiset_equal"],
                                   cz_by_key=s0["compilers"]["H-direct"]["cz_by_key"])),
        kf_l=dict(spec=s1["spec"], cz=s1["cz"], blocks_max_abs_dev=s1["blocks_max_abs_dev"],
                  noiseless_tvd_to_ideal_product=s1["noiseless_tvd_to_ideal_product"],
                  stage_time_max_abs_diff_ns=s1["stage_meas_time_ns_K_median"]["max_abs_diff_vs_target_mean"],
                  duration_us_K_median=s1["duration_us_K_median"], transpile_cz_by_level=s1["transpile_cz_by_level"]),
        laws={d: {s: dict(eta_star=[v["eta_star_min"], v["eta_star_max"]], rule_s_v3_margin_min=v["rule_s_v3_margin_min"],
                          rule_s_v3_growth_min=v["rule_s_v3_growth_min"], kf_mi=v["kf_mi_nats_per_shot"],
                          kf_max_growth_any_key=v["kf_max_growth_any_key"],
                          delivered_multiset_max_abs_diff=v["delivered_multiset_max_abs_diff"])
                  for s, v in s2["designs"][d]["settings"].items()} for d in (L, H)},
        oc_N8192={d: {s: cell(k, 8192, s) for s in LD.SETTINGS if cell(k, 8192, s)} for k, d in (("L", L), ("H", H))},
        oc_ldirect_N_scan={str(N): {s: cell("L", N, s) for s in LD.SETTINGS if cell("L", N, s)}
                           for N in (16384, 24576, 32768, 36864, 40960)},
        comparison_N8192=s4["comparison_N8192"], hdirect_vs_frozen_p3_oc=s4["hdirect_vs_frozen_p3_oc"],
        ldirect_N_needed_scan=s4["ldirect_N_needed_scan"],
        budget={N: dict(caps_v41_rule=v["caps_v41_rule"], cap_sum_A_B=v["cap_sum_A_B"], c_star_v41_ms=v["c_star_v41_rule_ms"],
                        caps_v42_variant_S=v["caps_v42_variant_S"],
                        ldirect=dict(costs_s=v["designs"][L]["costs_s"]["A->B"],
                                     caps_cover_v41=v["designs"][L]["caps_cover_all_r5_costs_v41"],
                                     caps_cover_v42S=v["designs"][L]["caps_cover_all_r5_costs_v42S"],
                                     break_even_ms_v41=v["designs"][L]["break_even_ms_5s_per_pub_v41"]),
                        hdirect=dict(costs_s=v["designs"][H]["costs_s"]["A->B"]))
                for N, v in s5["by_N"].items()},
        prejob=s5["prejob"], allowance_600s_v41=s5["allowance_600s_v41"],
        totals=dict(campaigns=s4["campaigns_total"], false_cert_reported=s4["false_cert_reported_total"],
                    raw_B_false_cert_tables=s4["raw_B_false_cert_tables_total"], kfg_alarms=s4["kfg_alarms_total"]),
        identity=idt, leakscan=dict(ids_searched=len(ids), files_scanned=nfiles, hits=len(hits), ok=not hits),
        sealed_audit=audit)
    LD.dumpj(res, os.path.join(HERE, "results.json"))
    # scan again after writing results.json
    nfiles2, hits2 = leak_scan(ids)
    res["leakscan"] = dict(ids_searched=len(ids), files_scanned=nfiles2, hits=len(hits2), ok=not hits2)
    LD.dumpj(res, os.path.join(HERE, "results.json"))
    print("leakscan", res["leakscan"], "sealed audit", audit)
    assert not hits2 and audit["ok"]


if __name__ == "__main__":
    main()
