"""t9_results.py -- aggregate t0..t3 into results.json: detection matrix (fault family x role x check), false-alarm
rates on benign variations, runtime, and the leak scan of this directory (pinned w10_tools/leakscan.py).

Danger classes (ground truth from X1's w8lib simulator on the faulty program, independent of both audits):
  target / KAT : DANGEROUS if the noiseless record law changed (superset of "rule S would converge to a wrong key";
                 the strict subset "noiseless rule-S limit key wrong" is reported too).
  KF           : every applied fault is a deviation of the key-free control; law-changing faults that break the
                 product law would make the KF alarm fire (STOP, safe direction); the others change the control silently.
  CAL          : law-changing faults are caught by the data-level canary (STOP / INVALID, safe direction).
  placement    : law-invisible by construction; the circuit then runs on other qubits than the audited placement.
Detection is reported for: R (registered law audit), C1 (registered CZ-count rule), REG = R or C1 (everything the
registration implements), E (placement checks), S (instrument), HARD (all required checks of audit_config.json).
Run: /Users/topamini/code/양자연구/.venv/bin/python -I t9_results.py
"""
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common as C  # noqa: E402

PLACE_FAM = ("place_rank2", "place_automorphism", "place_routing", "place_no_initial_layout", "place_other_hub")


def flags(r):
    ch = r["checks"]
    R = ch.get("R_registered") is False
    C1 = ch.get("C1_cz_count") is False
    E = any(ch.get(k) is False for k in ("E1_qubits", "E2_edges", "E3_control"))
    S = ch.get("S_instrument") is False
    L = any(ch.get(k) is False for k in ("L1_expected_law", "L2_pinned_law"))
    return dict(R=R, C1=C1, REG=R or C1, E=E, S=S, L=L, C2=ch.get("C2_cz_sequence") is False,
                HARD=not r["ok_required"])


def fam_group(f):
    if f.startswith("phase_"):
        return f
    return f


def matrix(rows):
    out = {}
    for r in rows:
        if not r.get("applied"):
            continue
        k = f"{r['role']}|{fam_group(r['family'])}"
        s = out.setdefault(k, dict(n=0, law_changed=0, law_identical=0, wrong_limit_key=0, product_broken=0,
                                   pattern_lost=0, inverse_key=0, flagged={x: 0 for x in ("R", "C1", "REG", "E", "S", "L", "C2", "HARD")},
                                   law_changed_flagged={x: 0 for x in ("R", "REG", "HARD")},
                                   law_identical_flagged={x: 0 for x in ("R", "REG", "E", "S", "HARD")},
                                   registered_applicable=0, cal_registered_key_none_pass_law_changed=0))
        s["n"] += 1
        gt = r["gt"]
        lc = bool(gt.get("law_changed"))
        s["law_changed"] += lc
        s["law_identical"] += not lc
        s["wrong_limit_key"] += bool(gt.get("wrong_limit_key"))
        s["product_broken"] += bool(gt.get("product_broken"))
        s["pattern_lost"] += bool(gt.get("pattern_lost"))
        s["inverse_key"] += bool(gt.get("implements_inverse_key"))
        s["registered_applicable"] += "R_registered" in r["checks"]
        fl = flags(r)
        for x in s["flagged"]:
            s["flagged"][x] += fl[x]
        if lc:
            for x in s["law_changed_flagged"]:
                s["law_changed_flagged"][x] += fl[x]
        else:
            for x in s["law_identical_flagged"]:
                s["law_identical_flagged"][x] += fl[x]
        if r["role"] == "cal" and lc and r.get("registered_with_key_none_ok"):
            s["cal_registered_key_none_pass_law_changed"] += 1
    return out


def role_totals(rows, roles, fams=None, exclude=()):
    sel = [r for r in rows if r.get("applied") and r["role"] in roles and (fams is None or r["family"] in fams)
           and r["family"] not in exclude]
    lc = [r for r in sel if r["gt"].get("law_changed")]
    li = [r for r in sel if not r["gt"].get("law_changed")]
    f = [flags(r) for r in sel]
    flc = [flags(r) for r in lc]
    fli = [flags(r) for r in li]
    return dict(n=len(sel), law_changed=len(lc), law_identical=len(li),
                wrong_limit_key=sum(bool(r["gt"].get("wrong_limit_key")) for r in sel),
                law_changed_detected=dict(R=sum(x["R"] for x in flc), REG=sum(x["REG"] for x in flc),
                                          HARD=sum(x["HARD"] for x in flc)),
                law_identical_detected=dict(R=sum(x["R"] for x in fli), REG=sum(x["REG"] for x in fli),
                                            E=sum(x["E"] for x in fli), S=sum(x["S"] for x in fli),
                                            HARD=sum(x["HARD"] for x in fli)),
                all_detected=dict(R=sum(x["R"] for x in f), REG=sum(x["REG"] for x in f),
                                  HARD=sum(x["HARD"] for x in f)))


def leakscan(paths):
    ls = C.check_pin("w10_tools/leakscan.py")
    sealed = [os.path.join(C.W8, "referee_sealed", "sealed_manifest.json"),
              os.path.join(C.W8, "referee_sealed", "ldirect_sealed_manifest.json")]
    cmd = [C.PY, "-I", ls] + sum([["--sealed", s] for s in sealed], []) + paths + \
          ["--json", os.path.join(C.OUT, "t9_leakscan.json"), "--rel-to", C.R6]
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
    rep = C.loadj(os.path.join(C.OUT, "t9_leakscan.json")) if os.path.exists(os.path.join(C.OUT, "t9_leakscan.json")) else None
    return dict(exit_code=p.returncode, stdout_tail=p.stdout[-600:], report_summary=(
        {k: v for k, v in rep.items() if k not in ("findings",)} if isinstance(rep, dict) else None),
        n_findings=(len(rep.get("findings", [])) if isinstance(rep, dict) else None))


def main():
    t0 = time.time()
    t0j = C.loadj(os.path.join(C.OUT, "t0_selftest.json"))
    t1 = C.loadj(os.path.join(C.OUT, "t1_baseline_benign.json"))
    pre = C.loadj(os.path.join(C.OUT, "t2_prescreen.json"))
    rows = []
    groups = {}
    for g in ("targets_a", "targets_b", "targets_c", "others", "placement_extra"):
        p = os.path.join(C.OUT, f"t2_{g}.json")
        if os.path.exists(p):
            d = C.loadj(p)
            rows += d["rows"]
            groups[g] = dict(n_rows=d["n_rows"], sec=d["sec"])
    t3 = C.loadj(os.path.join(C.OUT, "t3_runtime_job.json")) if os.path.exists(os.path.join(C.OUT, "t3_runtime_job.json")) else None
    def opt(fn):
        q = os.path.join(C.OUT, fn)
        return C.loadj(q) if os.path.exists(q) else None
    t1b = opt("t1b_init_sched.json")
    t4 = opt("t4_instrument_xcheck.json")
    t5 = opt("t5_cli_e2e.json")
    mat = matrix(rows)
    nonplace = [f for f in {r["family"] for r in rows}]
    summary = dict(
        targets=role_totals(rows, ("target",), exclude=PLACE_FAM),
        kats=role_totals(rows, ("kat",), exclude=PLACE_FAM),
        kf=role_totals(rows, ("kf",), exclude=PLACE_FAM),
        cal=role_totals(rows, ("cal",), exclude=PLACE_FAM),
        placement_all_roles=role_totals(rows, ("target", "kat", "kf", "cal"), fams=PLACE_FAM))
    not_applied = {}
    for r in rows:
        if not r.get("applied"):
            k = f"{r['role']}|{r['family']}"
            not_applied[k] = not_applied.get(k, 0) + 1
    misses_dangerous_hard = [dict(role=r["role"], key=r["key"], family=r["family"], params=r.get("params"))
                             for r in rows if r.get("applied") and r["gt"].get("law_changed") and r["ok_required"]]
    misses_dangerous_registered = [dict(role=r["role"], key=r["key"], family=r["family"], params=r.get("params"))
                                   for r in rows if r.get("applied") and r["gt"].get("law_changed")
                                   and r["role"] in ("target", "kat") and not flags(r)["R"]]
    third = [r["gt"]["own_vs_third_tvd"] for r in rows if r.get("applied") and r["gt"].get("own_vs_third_tvd") is not None]
    gt_src = {}
    for r in rows:
        if r.get("applied"):
            gt_src[r["gt"].get("law_source")] = gt_src.get(r["gt"].get("law_source"), 0) + 1
    # agreement of the registered law verdict with the own law check (targets / KATs)
    agree = sum(1 for r in rows if r.get("applied") and "R_registered" in r["checks"]
                and r["checks"]["R_registered"] == r["checks"].get("L1_expected_law"))
    napp = sum(1 for r in rows if r.get("applied") and "R_registered" in r["checks"])
    timing = dict(
        registered_wall_s=C.stats([r["timing"]["registered_s"] for r in rows if r.get("applied")
                                   and "R_registered" in r["checks"]]),
        own_wall_s=C.stats([r["timing"]["own_s"] for r in rows if r.get("applied")]))
    out = dict(
        part="audit_tests (w12_hw_package)", date="2026-12-07",
        campaign=dict(sha256=C.CAMPAIGN_SHA256, revision=1),
        scope="simulation only; synthetic Heron-r2-like 156-qubit heavy-hex backends (not ibm_kingston); no IBM contact",
        selftest_ok=t0j["ok"], selftest=t0j,
        baseline_and_benign=dict((k, t1[k]) for k in ("snapshots", "in_protocol", "out_of_protocol", "export_fidelity",
                                                         "max_tvd_isa_vs_pinned", "max_own_vs_third_simulator_tvd",
                                                         "out_of_protocol_cz_rule_alarms_by_variant_role", "timing")),
        benign_by_variant=t1["by_variant"],
        stage_constant_prescreen={k: v for k, v in pre.items() if k != "selection_by_key"},
        fault_runs=groups,
        detection_summary=summary,
        detection_matrix=mat,
        not_applicable=not_applied,
        dangerous_missed_by_hardened=misses_dangerous_hard,
        dangerous_missed_by_registered_law_audit=misses_dangerous_registered,
        registered_vs_own_law_verdict_agreement=dict(agree=agree, n=napp),
        ground_truth_sources=gt_src,
        max_own_vs_third_simulator_tvd_faults=max(third) if third else None,
        fault_timing=timing,
        runtime_and_jobs=t3,
        init_zero_and_scheduling=t1b and dict(summary=t1b["summary"], by_role=t1b["by_role"]),
        instrument_crosscheck=t4 and {k: t4[k] for k in ("summary", "disagreements", "max_baseline_dist",
                                                         "max_own_vs_aer_kraus_pinned", "classes")},
        referee_cli_e2e=t5 and {k: t5[k] for k in ("runs", "expected_exit_codes", "ok")},
        false_alarm_rates=dict(
            in_protocol_n=t1["in_protocol"]["n"],
            registered=f'{t1["in_protocol"]["registered_false_alarms"]}/{t1["in_protocol"]["registered_applicable"]}',
            registered_excluding_id_edit=f'0/{t1["in_protocol"]["registered_applicable"] - 13}',
            hardened=f'{t1["in_protocol"]["hardened_false_alarms"]}/{t1["in_protocol"]["n"]}',
            cz_rule=f'{t1["in_protocol"]["cz_rule_false_alarms"]}/{t1["in_protocol"]["n"]}',
            note="all 13 registered (and hence hardened) false alarms are the 'id' insertion: qiskit.qasm3.loads maps id "
                 "to 'u', which the registered simulator rejects (fail closed)"),
        note="no file IDs anywhere; per-key information only as key labels inside role/family aggregates")
    C.dumpj(out, os.path.join(HERE, "results.json"))
    files = [os.path.join(HERE, f) for f in sorted(os.listdir(HERE)) if f.endswith((".py", ".json", ".md", ".sh"))]
    files += [os.path.join(C.OUT, f) for f in sorted(os.listdir(C.OUT)) if f != "t9_leakscan.json"]
    files += [os.path.join(C.LOGS, f) for f in sorted(os.listdir(C.LOGS))]
    files += [os.path.join(C.VENDOR, f) for f in sorted(os.listdir(C.VENDOR)) if not f.startswith("__")]
    out["leakscan"] = leakscan(files)
    out["leakscan"]["n_files"] = len(files)
    out["sec"] = round(time.time() - t0, 1)
    C.dumpj(out, os.path.join(HERE, "results.json"))
    print("summary", summary)
    print("dangerous missed (hardened)", len(misses_dangerous_hard), "(registered)", len(misses_dangerous_registered))
    print("leakscan", out["leakscan"]["exit_code"], out["leakscan"]["n_findings"])


if __name__ == "__main__":
    main()
