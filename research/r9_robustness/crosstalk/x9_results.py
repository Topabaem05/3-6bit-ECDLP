"""x9_results.py -- assemble results.json (machine-readable) and out/tables.md from x2_exact.json and the campaign
chunks (out/camp/<slug>/c*.npz).  Key-ordered / aggregated values only.
Run: python -I -B x9_results.py
"""
import glob
import os
import sys
import time

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402

import xtlib as X  # noqa: E402
import xtscen as SC  # noqa: E402
import xtcamp as XC  # noqa: E402

CAMPDIR = os.path.join(X.OUT, "camp")


def load_camp(slug):
    fs = sorted(glob.glob(os.path.join(CAMPDIR, slug, "c*.npz")))
    if not fs:
        return None
    reds = []
    for f in fs:
        z = np.load(f)
        reds.append({k: (int(z[k]) if k == "T" else z[k]) for k in z.files})
    return XC.concat(reds)


def mech(xt):
    d = xt.to_dict()
    parts = []
    if d["zz_edges_khz"]:
        parts.append("ZZ " + ",".join(f"{k}:{v:g}" for k, v in d["zz_edges_khz"].items()) + " kHz")
    elif d["zz_khz"]:
        parts.append(f"ZZ {d['zz_khz']:g} kHz")
    if d["p_th"] and d["zz_spec_khz"]:
        parts.append(f"spec {d['zz_spec_khz']:g} kHz p_th {d['p_th']:g}")
    if d["p_md"]:
        parts.append(f"md {d['p_md']:g}" + (f"/far {d['p_md_far']:g}" if d["p_md_far"] else ""))
    if d["spill_c"]:
        parts.append(f"spill {d['spill_c']:g}")
    if d["drive_phase"]:
        parts.append(f"drive {d['drive_phase']:g} rad")
    return "; ".join(parts) or "none"


PRIMARY = {"KAT_not_certified_only": "KAT 미인증", "KAT_swap_alarm": "KAT SWAP", "KAT_pipeline_error": "KAT PIPELINE",
           "KF_G": "KF-G", "KF_frozen_alarm": "KF 동결 경보", "canary": "카나리아", "order_guard": "순서 감시",
           "replica_KAT": "복제 KAT", "order_guard_non_target": "순서 감시", }


def dominant(dct):
    items = [(v, PRIMARY[k]) for k, v in dct.items() if v and k in PRIMARY]
    if not items:
        return "-"
    tot = sum(v for v, _ in items)
    return ", ".join(f"{k} {v}" for v, k in sorted(items, reverse=True))


def headline(rows, ex):
    tot = sum(r["campaign"]["campaigns"] for r in rows)
    fc = sum(r["campaign"]["false_cert_campaigns"] for r in rows)
    raw = sum(r["campaign"]["raw_false_certifications"]["raw_false_trials"] for r in rows)
    nonkat = sum(r["campaign"]["stop_reasons_A"][k] for r in rows
                 for k in ("KF_G", "KF_frozen_alarm", "canary", "order_guard", "KAT_swap_alarm", "KAT_pipeline_error"))
    nonrep = sum(r["campaign"]["invalid_reasons_B"][k] for r in rows
                 for k in ("KF_G", "KF_frozen_alarm", "canary", "order_guard_non_target"))
    return dict(
        scenarios=len(rows), campaigns=tot, target_tables=10 * tot,
        reported_false_cert_campaigns=fc, raw_false_cert_trials_counterfactual_B=raw,
        pooled_upper95_false_cert_per_campaign=XC.upper95(fc, tot),
        pooled_upper95_false_cert_per_target_table=XC.upper95(fc, 10 * tot),
        pooled_note="pooled over heterogeneous scenario laws; per-scenario bounds are in each scenario row",
        stops_by_non_KAT_rules_A=nonkat, invalid_by_non_replica_rules_B=nonrep,
        class_ii_broken_scenarios=[r["slug"] for r in rows if not r["exact"]["class_ii_all_keys"]],
        max_p_do_not_start=max(r["exact"]["prejob"]["p_do_not_start_mc"] for r in rows),
        pinned_prejob_report_emits_kappa=any(r["exact"]["prejob"]["pinned_report_has_kappa_key"] for r in rows),
        p_all10_by_f_eq=sorted([(r["exact"]["f_eq"], r["campaign"]["p_all10"], r["slug"]) for r in rows
                                if r["exact"]["f_eq"] is not None], key=lambda t: t[0]))


def main():
    t0 = time.time()
    ex = X.loadj(os.path.join(X.OUT, "x2_exact.json"))
    st = X.loadj(os.path.join(X.OUT, "x0_selftest.json"))
    rows = []
    for s in SC.SCEN:
        e = ex["scenarios"][s["slug"]]
        r = load_camp(s["slug"])
        cs = XC.summarize(r) if r is not None else None
        p_start = 1.0 - e["prejob"]["p_do_not_start_mc"]
        row = dict(slug=s["slug"], group=s["group"], setting=s["setting"], mechanism=mech(s["xt"]),
                   xt=s["xt"].to_dict(), exact=e, campaign=cs,
                   p_prejob_start=p_start,
                   p_start_and_all10=(p_start * cs["p_all10"]) if cs else None)
        rows.append(row)
    res = dict(
        title="r9 robustness / crosstalk: campaign v4.1 (H-direct / T5 / (4,4), N_T = 8,192) under always-on ZZ, "
              "spectator excitation, measurement-induced spectator dephasing and control-error spillover",
        date="2026-12-07", campaign_v4_1_sha256=ex["campaign_sha256"],
        simulation_only=True, nothing_submitted=True,
        layout=dict(t5_physical=X.T5_PHYS, control_local=X.CONTROL, t5_local_edges=X.T5_EDGES,
                    external_spectators_by_local=X.SPECTATORS,
                    source="w8_hdirect/w8lib.py (T5_PHYS, T5_EDGES, CONTROL); w12_hw_package/audit_tests/hwmodel.py "
                           "heavy_hex_156 (own Heron-r2-like construction of that tool, not kingston data)"),
        selftest=dict(all_ok=st["all_ok"], T1=st["T1"], T2_max_abs_diff=st["T2"]["max_abs_diff"],
                      T3_ok=st["T3"]["ok"], T4_ok=st["T4"]["ok"], T5_ok=st["T5"]["ok"], T6=st["T6"]),
        baseline_min_margins=ex["baseline_min_margins"],
        scenarios=rows,
        class_ii_break_scan=X.loadj(os.path.join(X.OUT, "x4_worst.json")),
        headline=headline(rows, ex),
        upstream_sha256=X.upstream_hashes(),
        assumptions=[
            "all crosstalk magnitudes are assumptions; no Heron ZZ / spectator / spillover measurement was found in "
            "local files (r5_context: ibm_kingston is Heron r2 with 176 tunable couplers; kf_gap: no Heron crosstalk "
            "value found)",
            "ZZ convention zeta |11><11| (frequencies calibrated with neighbours in |0>); constant in time; uniform "
            "over the 4 T5 edges unless stated",
            "spectators static over a shot; measurement-induced dephasing incoherent (the coherent Stark part is in "
            "kf_gap physlib, not repeated here); spillover depolarising; drive crosstalk = neighbour phase only",
            "no leakage, drift, TLS, dynamical decoupling in these runs; base noise = SPEC section 6 dmsim settings"],
        sec=round(time.time() - t0, 1))
    X.dumpj(res, os.path.join(HERE, "results.json"))
    # ------------------------------------------------------------------ tables
    L = []
    L.append("| 시나리오 | 설정 | 기제 | 최소 여유 | f_eq | 클래스(ii) | P(사전 START) | P(RUN_B) | P(B 유효\\|RUN_B) | "
             "P(10개 모두) [Wilson 95%] | E[정답 인증] | 거짓 인증 캠페인 (95% 상한) | 주된 중단 사유 | 캠페인 수 |")
    L.append("|:--|:--|:--|--:|--:|:--|--:|--:|--:|:--|--:|:--|:--|--:|")
    for row in rows:
        e, cs = row["exact"], row["campaign"]
        feq = "—" if e["f_eq"] is None else (f"{e['f_eq']:.2f}" + ("*" if "extrap" in e["f_eq_note"] else ""))
        if cs is None:
            L.append(f"| {row['slug']} | {row['setting']} | {row['mechanism']} | {e['min_margin']:+.4f} | {feq} | "
                     f"{'예' if e['class_ii_all_keys'] else '**아니오**'} | {row['p_prejob_start']:.4f} | (미실행) |||||||")
            continue
        w = cs["wilson95_all10"]
        stopA = dominant(cs["stop_reasons_A"]) if cs["p_run_b"] < 1 else "-"
        invB = dominant(cs["invalid_reasons_B"]) if cs["p_job_b_valid_given_run"] < 1 else "-"
        L.append(f"| {row['slug']} | {row['setting']} | {row['mechanism']} | {e['min_margin']:+.4f} | {feq} | "
                 f"{'예' if e['class_ii_all_keys'] else '**아니오**'} | {row['p_prejob_start']:.4f} | "
                 f"{cs['p_run_b']:.4f} | {cs['p_job_b_valid_given_run']:.4f} | {cs['p_all10']:.4f} "
                 f"[{w[0]:.4f}, {w[1]:.4f}] | {cs['e_correct_reported']:.2f} | {cs['false_cert_campaigns']} "
                 f"(≤ {cs['upper95_false_cert_campaign_rate']:.1e}) | A: {stopA}; B: {invB} | {cs['campaigns']} |")
    L.append("")
    L.append("| 시나리오 | 원시 거짓 인증 시행(가상 Job B) | 막은 곳 | KAT2/KAT3 통과율(A) | KF-G 경보율 A | KF I(u;v) | "
             "KF 키 우위 | 사전 job P(DNS) | κ 추정(CALZXT−CALZ) | 평균 TVD(기준 대비) | 최대 틀린 키 우위 |")
    L.append("|:--|--:|:--|:--|--:|--:|--:|--:|--:|--:|--:|")
    for row in rows:
        e, cs = row["exact"], row["campaign"]
        if cs is None:
            continue
        rf = cs["raw_false_certifications"]
        bl = ", ".join(f"{k.replace('blocked_by_', '')} {v}" for k, v in rf.items()
                       if k.startswith("blocked_by_") and v) or "-"
        if rf["not_blocked"]:
            bl += f", 막지 못함 {rf['not_blocked']}"
        kap = e["prejob"]["report_only_expected"]["CALZXT_minus_CALZ_err_recomputed"]
        adv = e["best_wrong_key_advantage"]
        L.append(f"| {row['slug']} | {rf['raw_false_trials']} | {bl} | {cs['kat_pass_rate_A']['2']:.3f}/"
                 f"{cs['kat_pass_rate_A']['3']:.3f} | {cs['kfg_alarm_rate_A']:.4f} | {e['kf']['mi']:.2e} | "
                 f"{e['kf']['key_advantage']:+.1e} | {e['prejob']['p_do_not_start_mc']:.4f} | {(kap if abs(kap) > 1e-12 else 0.0):+.1e} | "
                 f"{e['mean_tvd_to_baseline']:.4f} | {'—' if adv is None else f'{adv:+.4f}'} |")
    with open(os.path.join(X.OUT, "tables.md"), "w") as fh:
        fh.write("\n".join(L) + "\n")
    tot = sum(r["campaign"]["campaigns"] for r in rows if r["campaign"])
    fc = sum(r["campaign"]["false_cert_campaigns"] for r in rows if r["campaign"])
    print("scenarios", len(rows), "campaigns", tot, "reported false-cert campaigns", fc, "sec", res["sec"])


if __name__ == "__main__":
    main()
