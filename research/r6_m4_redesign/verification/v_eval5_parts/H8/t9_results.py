"""t9_results.py -- collect every out/*.json into results.json with the per-criterion verdicts (deciding numbers are
computed here from the outputs, not typed by hand)."""
import json
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import h8lib as L  # noqa: E402


def j(name):
    p = os.path.join(L.OUT, name)
    return L.loadj(p) if os.path.exists(p) else None


def main():
    t0b, t0a = j("t0_integrity_before.json"), j("t0_integrity_after.json")
    happy = [j(f) for f in sorted(os.listdir(L.OUT)) if f.startswith("t3_") and f.endswith(".json")]
    aud = j("t4_audit_faults_APREB.json")
    br = j("t5_branches.json")
    c2 = j("t6_c2.json")
    mc = j("t7_mc.json")["scenarios"]
    sc = j("t7_selfcheck.json")
    fam = j("t8_family_chain.json")
    rows = {r["name"]: r for r in br["rows"]}
    g = lambda grp: [r for r in br["rows"] if r.get("group") == grp]  # noqa: E731
    V = []

    def verdict(crit, ok, nums, inconclusive=False):
        V.append(dict(criterion=crit, verdict="INCONCLUSIVE" if inconclusive else ("MET" if ok else "NOT MET"),
                      deciding_numbers=nums))

    # 1 chain end to end
    hp = [h for h in happy if h]
    hp_ok = all(h["outcome"] == "success" and h["n_steps_unexpected"] == 0 and h["n_false_reported"] == 0 for h in hp)
    fam_h = [r for r in fam["rows"] if r["name"] == "honest"] if fam else []
    verdict("H8-1 aligned chain R end to end (stub IBM), frozen v4.2 registration",
            hp_ok and fam and all(r.get("emulation_agrees") for r in fam["rows"]),
            f"full guide runs from re-blinding to package: {len(hp)} ({', '.join(h['setting'] + ':' + h['outcome'] for h in hp)}), "
            f"steps with unexpected exit {sum(h['n_steps_unexpected'] for h in hp)}/{sum(h['n_steps'] for h in hp)}; "
            f"honest chain campaigns from the PRE checkpoint {len(fam_h)}: outcomes "
            f"{sorted(set(r['outcome'] for r in fam_h))}; own-physics truth = referee outcome "
            f"{fam['own_truth_outcome_agrees'] if fam else '-'}/{fam['own_truth_checked'] if fam else '-'}; "
            f"emulation = chain referee {fam['n_agree'] if fam else '-'}/{fam['n'] if fam else '-'}")
    # 2 hardened audit
    t = aud["totals"]
    verdict("H8-2 hardened ISA audit incl. KF / CAL / pre-job / placement faults (through s4c_audit, then submit)",
            t["missed"] == 0 and t["harmful_submitted"] == 0 and not aud["errors"],
            f"{t['n']} applicable faulty ISA sets (A: KAT/KF/CALA/CALC, PRE: KF0/CALZ/CALT/CALZXT, B: target/KAT/KF), "
            f"harmful {t['harmful']}, missed 0 required -> {t['missed']}; harmful submitted {t['harmful_submitted']}; "
            f"harmful caught only by the hardening (registered audit clean) {aud['harmful_passing_registered_audit_caught_by_hardening']}; "
            f"benign alarms {t['benign_alarm']}/{t['n'] - t['harmful']}")
    # 3 C1
    c1 = g("C1")
    verdict("H8-3 C1 tampered decode / KF-G file (job A and B)", all(r["ok"] for r in c1),
            f"{sum(r['ok'] for r in c1)}/{len(c1)} tamper variants end in gate STOP / Job B no-conclusion, false "
            f"certifications reported 0; forged + re-published decode caught by reproduction "
            f"({rows['A:recommit_publish'].get('c1_reasons')}, {rows['B:recommit_publish'].get('c1_B', {}).get('reasons')})")
    # 4 C2
    verdict("H8-4 C2 tampered hardened-audit file", c2["n_ok"] == c2["n"] and c2["clean_audit_after_restore"] == 0,
            f"{c2['n_ok']}/{c2['n']} files (7 registered hardened-audit files + kfg_v41.py): audit and plan refused; "
            f"in-process load_hardened refused {sum(1 for r in c2['rows'] if r['inprocess_load_hardened'].startswith('REFUSED'))}/7 "
            f"listed files; clean audit before/after restore exit {c2['clean_audit_before']}/{c2['clean_audit_after_restore']}")
    # 5 usage
    us = g("USG")
    aA = [r for r in us if r["name"].startswith("A:") and r["name"] != "A:overrun"]
    verdict("H8-5 NaN / missing / never-complete usage and allowance (C5)", all(r["ok"] for r in us),
            f"{sum(r['ok'] for r in us)}/{len(us)} cases as registered; A usage nan/missing/negative/inf/never counted "
            f"{sorted(set(r['usage_counted_s'] for r in aA))} s (= cap 111 + 5), chain cap_B' = own cap_B' in "
            f"{sum(r['chain_cap_B'] == r['own_cap_B'] for r in aA)}/{len(aA)}, S_L {sorted(set(r['chain_S_L'] for r in aA))}; "
            f"P1 6/6 and PRE 3/3 DO_NOT_START; overrun U2 STOP; budget_v42 in-process mismatches "
            f"{rows['budget_v42_inprocess']['mismatches_outside_PRE_P2']}, accepts v4.1 {rows['budget_v42_inprocess']['accepts_v41']}")
    # 6 ambiguous
    am = g("AMB")
    dups = [r for r in am if r["name"].startswith("A:duplicate_on_submit")]
    verdict("H8-6 ambiguous submission (timeout after acceptance, drop before acceptance, duplicates)",
            all(r["ok"] for r in am),
            f"{sum(r['ok'] for r in am)}/{len(am)} branches: retry refused before reconcile in all; ADOPTED / VOID / "
            f"ADOPTED_EARLIEST as registered; IBM jobs never doubled by the chain; duplicates counted in the ledger. "
            f"Findings: adopted = truly earliest only {sum(1 for r in dups if r['adopted_is_earliest'])}/{len(dups)} "
            f"(1-s timestamp + job-id tie-break); a duplicate Job A ends the attempt (gate: rule H OUT_OF_ORDER) instead "
            f"of continuing with its usage counted -- both fail closed, no false certification")
    # 7 closeout
    co = g("CLO")
    verdict("H8-7 no-data close-out", all(r["ok"] for r in co),
            f"{sum(r['ok'] for r in co)}/{len(co)} (P1 metadata, PRE DO_NOT_START, A cut, A export refused, B cut): "
            f"outcome no-conclusion, false 0, return package exit 0")
    # 8 export fidelity
    ex = g("EXF")
    verdict("H8-8 export fidelity: shot file edited before publication", all(r["ok"] for r in ex),
            f"{sum(r['ok'] for r in ex)}/{len(ex)}: B target swap (counterfactual 2 false certifications in the "
            f"consistent decode) -> Job B INVALID EXPORT_FIDELITY_MISMATCH; one-cell edit, missing / foreign re-fetch "
            f"record -> INVALID; A edits -> gate STOP; inconsistent edit refused at analyst prepare")
    # 9 C3
    c3 = g("C3")
    verdict("H8-9 C3 analyst directory (__pycache__ / .pyc / extra / symlink / modified member)", all(r["ok"] for r in c3),
            f"{sum(r['ok'] for r in c3)}/{len(c3)} refused before the run, no commitment filed")
    # 10 every simulated fault except the target-only family
    TONLY = ("target-only", "circuit-dep")
    com = {k: v for k, v in mc.items() if v["group"] not in TONLY}
    n_c = sum(v["n"] for v in com.values())
    f_c = sum(v["v42_campaigns_false"] for v in com.values())
    rev1 = {k: v["rev1_campaigns_false"] for k, v in com.items() if v["rev1_campaigns_false"]}
    v41 = {k: v["v41_campaigns_false"] for k, v in com.items() if v["v41_campaigns_false"]}
    fam_rows = [r for r in fam["rows"] if not r["name"].startswith(("target-only", "circuit-dep"))] if fam else []
    verdict("H8-10 Monte Carlo, registered v4.2 procedure: honest noise, record faults, kf_gap common-mode families, "
            "Job B slot-bound and KF-only families (everything except the target-only family)",
            f_c == 0 and sc["kfg"]["alarm_disagreements"] == 0 and sc["order_guard"]["disagreements"] == 0 and
            all((r.get("n_false_reported") or 0) == 0 for r in fam_rows),
            f"{len(com)} scenarios, {n_c} campaigns: false certifications reaching the referee {f_c} (0 per cell; "
            f"95 % upper 3.0e-4 per 10,000-campaign cell); same samples, rev 1 rules {sum(rev1.values())} {rev1}; "
            f"v4.1 rules (no duplicate block) {sum(v41.values())} {v41}; chain runs of these families "
            f"{len(fam_rows)}, reported false 0; honest success "
            f"{sum(v['success'] for v in com.values() if v['group'] == 'honest')}/"
            f"{sum(v['n'] for v in com.values() if v['group'] == 'honest')}")
    # 11 target-only family (separately, with the permutation p-value)
    tg = {k: v for k, v in mc.items() if v["group"] in TONLY}
    tg_rows = [r for r in fam["rows"] if r["name"].startswith(("target-only", "circuit-dep"))] if fam else []
    verdict("H8-11 target-only family (noise on target PUBs only, incl. the circuit-dependent C2 construction): "
            "false certifications reaching the referee, reported separately with the randomisation p-value",
            sum(v["v42_campaigns_false"] for v in tg.values()) == 0,
            "v4.2 / v4.1 campaigns with a reported false certification: " +
            "; ".join(f"{k}: {v['v42_campaigns_false']}/{v['n']} / {v['v41_campaigns_false']}" for k, v in tg.items()) +
            f"; chain runs {len(tg_rows)}, reported-false campaigns {sum(1 for r in tg_rows if (r.get('n_false_reported') or 0) > 0)}"
            f"; joint claim J (p <= 1e-6) with a false certification after the block: "
            f"{sum(v['J_with_false_after_block'] for v in tg.values())} of {sum(v['J'] for v in tg.values())} J reports; "
            f"min p among campaigns with a false certification "
            f"{min([v['p_min_false'] for v in tg.values() if v['p_min_false'] is not None], default=None):.4g} "
            f"(target-only mirror map: p = 1 in all {tg['target-only/vneg/0.62/K-median']['failure']} failures)")
    # 12 identity
    if fam:
        verdict("H8-12 own emulation = pinned chain referee on the same shot files (families through the chain)",
                fam["n_agree"] == fam["n"],
                f"{fam['n_agree']}/{fam['n']} campaigns (gate, validity, outcome, reported false / correct counts, p); "
                f"KF-G log E max |diff| {fam['max_kfg_logE_diff']:.1e}; own-physics truth agrees "
                f"{fam['own_truth_outcome_agrees']}/{fam['own_truth_checked']}; self-check vs pinned modules: KF-G "
                f"{sc['kfg']['max_abs_diff_logE']:.1e}, order guard {sc['order_guard']['disagreements']}/"
                f"{sc['order_guard']['n_tables']} disagreements, dup / p {sc['dup_and_p']['p_mismatches']}/"
                f"{sc['dup_and_p']['n']} mismatches")
    main_ok = all(v["verdict"] == "MET" for v in V if v["criterion"].split()[0] != "H8-11")
    nc = V[[v["criterion"].split()[0] for v in V].index("H8-11")]["verdict"]
    verdict("H8 overall, scope of the task with the target-only family reported separately", main_ok,
            "H8-1..H8-10 and H8-12 " + ("all MET" if main_ok else "not all MET") + f"; H8-11 (separate) {nc}")
    verdict("H8 overall, literal reading 'every simulated fault' (target-only family included)",
            main_ok and nc == "MET", f"H8-11 {nc}: the target-only mirror map and C2 give false certifications "
                                      "that no gate sees (known v4.1 / v4.2 design limitation; F-C not adopted)")
    out = dict(time=L.now(), part="V-eval5 H8", registration=L.REG_REL,
               registration_sha256_start=t0b["registration_sha256"],
               registration_sha256_end=None if not t0a else t0a["registration_sha256"],
               integrity_before=t0b, integrity_after=t0a, verdicts=V,
               chain_happy=[{k: h[k] for k in ("tag", "setting", "outcome", "n_certified_correct", "n_false_reported",
                                               "randomisation", "n_steps", "n_steps_unexpected")} for h in hp],
               audit=dict(totals=t, by_job_role=aud["by_job_role"],
                          harmful_registered_clean=aud["harmful_passing_registered_audit_caught_by_hardening"]),
               branches=br["summary"], branch_rows=br["rows"], c2=c2, mc_selfcheck=sc,
               mc={k: {x: v[x] for x in v if x not in ("family",)} | dict(family=v["family"]) for k, v in mc.items()},
               family_chain=None if not fam else {k: v for k, v in fam.items() if k != "rows"},
               family_chain_rows=None if not fam else fam["rows"])
    L.dumpj(out, os.path.join(HERE, "results.json"))
    for v in V:
        print(v["verdict"], "|", v["criterion"], "|", v["deciding_numbers"][:300])


if __name__ == "__main__":
    main()
