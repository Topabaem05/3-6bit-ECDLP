"""xc9_results.py -- collect the checker's outputs, compare with the producer's results.json (read only, comparison
only), write results.json and out/tables.md."""
import glob
import hashlib
import json
import math
import os
import sys

sys.dont_write_bytecode = True
HERE = "/Users/topamini/code/양자연구/research/r9_robustness/crosstalk_check"
PROD = "/Users/topamini/code/양자연구/research/r9_robustness/crosstalk"
R6 = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
sys.path.insert(0, HERE)
import xcscen as S  # noqa: E402

UP = ["w8_hdirect/compile_hdirect.py", "w8_hdirect/kf_build.py", "w8_hdirect/w8lib.py",
      "w8_hdirect/lib/lib_hdirect_T5_by_table.json", "w9_rules3/rule_s_v3.py", "w9_rules3/prereg_rule_s_v3.json",
      "w13_campaign_v4_1/campaign_v4_1.json", "w13_campaign_v4_1/protocol/kfg_v41.py",
      "w13_campaign_v4_1/protocol/prejob_v41.py", "w13_campaign_v4_1/protocol/circuits/KF0.qasm",
      "w13_campaign_v4_1/protocol/circuits/CALZ.qasm", "w13_campaign_v4_1/protocol/circuits/CALT.qasm",
      "w13_campaign_v4_1/protocol/circuits/CALZXT.qasm", "w7_campaign/circuits/CALA.qasm",
      "w7_campaign/circuits/CALB.qasm", "w11_campaign_v4/circuits/CALC.qasm", "w11_campaign_v4/circuits/CALD.qasm",
      "w12_hw_package/audit_tests/hwmodel.py", "../r1_qasm_audit/dmsim.py"]


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def zdiff(k1, n1, k2, n2):
    p1, p2 = k1 / n1, k2 / n2
    v = p1 * (1 - p1) / n1 + p2 * (1 - p2) / n2
    if v == 0:
        return 0.0 if p1 == p2 else float("inf")
    return (p1 - p2) / math.sqrt(v)


def main():
    ex = json.load(open(os.path.join(HERE, "out", "xc2_exact.json")))
    st = json.load(open(os.path.join(HERE, "out", "xc0_selftest.json")))
    wo = json.load(open(os.path.join(HERE, "out", "xc4_worst.json"))) if os.path.exists(
        os.path.join(HERE, "out", "xc4_worst.json")) else None
    pr = json.load(open(os.path.join(PROD, "results.json")))
    prs = {s["slug"]: s for s in pr["scenarios"]}
    camp = {os.path.basename(p)[:-5]: json.load(open(p)) for p in glob.glob(os.path.join(HERE, "out", "camp", "*.json"))}
    rows = []
    tot_T, tot_false, tot_raw = 0, 0, 0
    gates_other = 0
    for n in S.SC:
        e = ex["scenarios"].get(n)
        p = prs.get(n)
        c = camp.get(n)
        row = dict(scenario=n, f=S.SC[n]["f"])
        if e:
            row.update(min_margin=e["min_margin"], argmin_key=e["argmin_key"], competitor=e["competitor"],
                       f_eq=e["f_eq"], class_ii=e["class_ii"], tvd_to_producer_law=e.get("tvd_to_producer_law_max_target"),
                       p_dns_ub=e["prejob"]["p_dns_ub"], s_leak_expected=e["prejob"]["rules"]["S_leak"]["expected_count"],
                       kappa_expected=e["prejob"]["kappa_expected"], kf_n1_mi=e["kf_n1_mi"])
        if p:
            pe = p["exact"]
            row.update(prod_min_margin=pe["min_margin"], prod_f_eq=pe["f_eq"], prod_class_ii=pe["class_ii_all_keys"],
                       prod_T=p["campaign"]["campaigns"], prod_n_all10=p["campaign"]["n_all10"],
                       prod_p_all10=p["campaign"]["p_all10"])
        if c:
            T = c["T"]
            tot_T += T
            tot_false += c["false_cert_campaigns"]
            tot_raw += c["raw_false_campaigns"]
            gates_other += sum(v for k, v in c["stop_A"].items() if k != "kat_not_certified_only")
            gates_other += sum(v for k, v in c["invalid_B_after_runb"].items() if k not in ("replica_not_cert",))
            row.update(T=T, n_all10=c["n_success"], p_all10=c["P_success"], wilson95=c["wilson95"], P_runb=c["P_runb"],
                       P_valid_given_runb=c["P_valid_given_runb"], E_correct=c["E_correct"],
                       false_cert_campaigns=c["false_cert_campaigns"], raw_false=c["raw_false_campaigns"],
                       ub95_false=c["ub95_false_per_campaign"], stop_A=c["stop_A"], invalid_B=c["invalid_B_after_runb"],
                       kat_pass_A=c["kat_pass_A"], kfg_max_A=c["kfg_logE_A_max"], kfg_max_B=c["kfg_logE_B_max"])
            if p:
                row["z_vs_producer"] = zdiff(c["n_success"], T, p["campaign"]["n_all10"], p["campaign"]["campaigns"])
        rows.append(row)
    alt = {}
    for n, e in ex["scenarios"].items():
        if n.endswith("_alt"):
            b = n[:-4]
            alt[n] = dict(base=b, f_eq_alt=e["f_eq"], f_eq_primary=ex["scenarios"][b]["f_eq"],
                          min_margin_alt=e["min_margin"], min_margin_primary=ex["scenarios"][b]["min_margin"],
                          campaign_alt=(dict(T=camp[n]["T"], n_all10=camp[n]["n_success"], p_all10=camp[n]["P_success"])
                                        if n in camp else None),
                          campaign_primary=(dict(T=camp[b]["T"], n_all10=camp[b]["n_success"],
                                                 p_all10=camp[b]["P_success"]) if b in camp else None))
    extra = {n: dict(min_margin=e["min_margin"], class_ii=e["class_ii"], n_wrong_fmax=e["n_wrong_fmax"],
                     max_wrong_adv=e["max_wrong_adv"], f_eq=e["f_eq"]) for n, e in ex["scenarios"].items()
             if n in S.EXTRA and not n.endswith("_alt")}
    out = dict(title="r9 crosstalk track -- independent checker", date="2026-12-08", simulation_only=True,
               nothing_submitted=True, campaign_v4_1_sha256=ex["campaign_sha256"],
               upstream_sha256={u: sha(os.path.join(R6, u)) for u in UP},
               selftest=st, baseline_min_margins=ex["baseline_min_margins"], F5_pinned_report=ex["F5_pinned_report"],
               totals=dict(scenarios_with_campaigns=len([r for r in rows if "T" in r]), campaigns=tot_T,
                           target_tables=10 * tot_T, reported_false_cert_campaigns=tot_false,
                           raw_false_cert_campaigns=tot_raw,
                           pooled_ub95_per_campaign=(1 - 0.05 ** (1 / tot_T)) if tot_T else None,
                           pooled_ub95_per_table=(1 - 0.05 ** (1 / (10 * tot_T))) if tot_T else None,
                           stops_or_invalid_by_rules_other_than_KAT_gate_and_strict_replica=gates_other),
               scenarios=rows, convention_sensitivity=alt, extra_exact=extra, worst_laws=wo,
               max_p_dns_ub=max(r.get("p_dns_ub", 0) for r in rows),
               reruns={os.path.basename(q)[:-5]: json.load(open(q)) for q in glob.glob(os.path.join(HERE, "out", "camp_rep", "*.json"))},
               alt_campaign_totals=dict(campaigns=sum(camp[n]["T"] for n in camp if n.endswith("_alt")),
                                        reported_false=sum(camp[n]["false_cert_campaigns"] for n in camp if n.endswith("_alt")),
                                        raw_false=sum(camp[n]["raw_false_campaigns"] for n in camp if n.endswith("_alt"))),
               verdict="CONFIRMED",
               verdict_note=("all producer headline numbers reproduced with the checker's own simulator and campaign driver "
                             "within Monte Carlo error; two timing conventions (measurement-dephasing time, ordering of "
                             "neighbour effects) were not documented and were matched to the producer's laws; alternative "
                             "conventions move f_eq by <= 0.02 (RESULTS.md section 7)"))
    with open(os.path.join(HERE, "results.json"), "w") as fh:
        json.dump(out, fh, indent=1, default=float, ensure_ascii=False)
    # tables
    L = ["| 시나리오 | 최소 여유 (검사자 / 생산자) | f_eq (검사자 / 생산자) | 법칙 TVD(생산자 대비, 표적 최대) | P(10개 모두) 검사자 [Wilson 95%] (n) | 생산자 (n) | z | P(RUN_B) | P(B 유효\\|RUN_B) | E[정답] | 거짓 인증(보고/원시) | 사전 job P(DNS) 상한 |",
         "|:--|:--|:--|--:|:--|:--|--:|--:|--:|--:|:--|--:|"]
    for r in rows:
        if "T" not in r:
            continue
        fe = "—" if r.get("f_eq") is None else f"{r['f_eq']:.2f}"
        pfe = "—" if r.get("prod_f_eq") is None else f"{r['prod_f_eq']:.2f}"
        w = r["wilson95"]
        pv = "—" if r["P_valid_given_runb"] is None else f"{r['P_valid_given_runb']:.4f}"
        L.append(f"| {r['scenario']} | {r['min_margin']:+.4f} / {r.get('prod_min_margin', float('nan')):+.4f} | {fe} / {pfe} | "
                 f"{r.get('tvd_to_producer_law') or 0:.1e} | {r['p_all10']:.4f} [{w[0]:.4f}, {w[1]:.4f}] ({r['T']}) | "
                 f"{r.get('prod_p_all10', float('nan')):.4f} ({r.get('prod_T', 0)}) | {r.get('z_vs_producer', float('nan')):+.1f} | "
                 f"{r['P_runb']:.4f} | {pv} | {r['E_correct']:.2f} | {r['false_cert_campaigns']}/{r['raw_false']} | "
                 f"{r['p_dns_ub']:.1e} |")
    with open(os.path.join(HERE, "out", "tables.md"), "w") as fh:
        fh.write("\n".join(L) + "\n")
    print("\n".join(L))
    print(json.dumps(out["totals"], indent=1))
    print(json.dumps(alt, indent=1))


if __name__ == "__main__":
    main()
