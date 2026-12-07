"""i9_results.py -- w14 PART integrate: results.json from the step outputs in out/ (no ID, no key).

  $PY -I -B i9_results.py
Round 2 adds: orchestrator items 1-6 with their evidence (r1_selftest_v2, r3_jdup, i8_sigma_leak, i6_sigma_enum, suite
branches I41-I47, the DRAFT theory block) and the fixes F6-F14.
"""
import hashlib
import json
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
W14 = os.path.dirname(HERE)
R6 = os.path.dirname(W14)
OUT = os.path.join(HERE, "out")
SETTINGS = ["K-median", "K-layered", "K-median-x1.5"]


def j(name):
    p = os.path.join(OUT, name)
    return json.load(open(p)) if os.path.exists(p) else None


def sha(p):
    with open(p, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def br(su, *names):
    if not su:
        return None
    return {k: v["ok"] for k, v in su["branches"].items() if k.split("_")[0] in names}


def main():
    b = j("i1_build.json")
    fx = j("i2_fixes.json")
    su = j("i3_suite.json")
    co = j("i4_constants.json")
    gn = j("i5_guide_numbers.json")
    lk = j("i6_leakscan.json")
    en = j("i6_sigma_enum.json")
    cmp_ = j("i0_compare.json")
    r1 = j("r1_selftest_v2.json")
    r3 = j("r3_jdup.json")
    i8 = j("i8_sigma_leak.json")
    honest = {}
    for s in SETTINGS:
        h = j(f"i3_honest_{s}.json")
        if h is None:
            continue
        honest[s] = dict(n_campaigns=h["n_campaigns"], n_success=h["n_success"],
                         n_false_reported_total=h["n_false_reported_total"], all_steps_ok=h["all_steps_ok"],
                         n_steps=h["n_steps"], seconds=h["seconds"],
                         outcomes=[r["outcome"] for r in h["runs"]],
                         n_certified_correct=[r.get("n_certified_correct") for r in h["runs"]],
                         randomisation_p=sorted({(r.get("randomisation") or {}).get("p") for r in h["runs"]},
                                                key=str),
                         duplicate_flags=sum(1 for r in h["runs"] if (r.get("duplicate") or {}).get("flag")),
                         gate_actions=[(r.get("gate") or {}).get("action") for r in h["runs"]],
                         cap_B=sorted({(r.get("gate") or {}).get("cap_B") for r in h["runs"]}, key=str),
                         kfg_logE_A_max=max(max((r.get("gate") or {}).get("kfg_logE_A") or [-1e9]) for r in h["runs"]),
                         min_law_margin_nats=min((d["min_margin_nats"] for r in h["runs"] for d in r["law_diag"]
                                                  if d.get("min_margin_nats") is not None), default=None),
                         derive_check=dict(public=h["instance"]["derive_check"]["public"]["ok"],
                                           psi_operator=h["instance"]["derive_check"]["referee"]["ok"]))
    draft = os.path.join(HERE, "campaign_v4_2_DRAFT.json")
    D = json.load(open(draft))
    th = D["theory"]
    items = {
        "1_sigma_leak_blocker": dict(
            fix="F8", done=bool(i8 and i8["L1_ok"] and i8["L2_ok"] and i8["L3_ok"] and i8["L4_ok"] and
                                (en is None or en["all_clean"])),
            evidence=dict(v1_tool_sigma_recovered=None if not i8 else i8["L1_v1_enumeration"]["recovered_equals_sealed"],
                          v2_draft_instance_recoverable=None if not i8 else i8["L2_v2_enumeration"]["sigma_recoverable"],
                          v2_assignments_enumerated=None if not i8 else i8["L2_v2_enumeration"]["n_assignments"],
                          tool_leak_scan=None if not i8 else i8["L2_tool_leak_scan"],
                          injected_leaks_detected=None if not i8 else {k: v["detected"] for k, v in
                                                                       i8["L3_negative_controls"].items()},
                          derive_check_negative=None if not i8 else {k: v["exit"] for k, v in
                                                                     i8["L4_derive_check_negative"].items()},
                          e2e_instances_enumerated=None if not en else {k: dict(recoverable=v["sigma_recoverable"],
                                                                                 n_public_files=v["n_public_files"])
                                                                        for k, v in en["rows"].items()})),
        "2_split_seals": dict(fix="F9", done=bool(su and all((br(su, "I41", "I42", "I46", "I47") or {}).values())
                                              and len(br(su, "I41", "I42", "I46", "I47") or {}) == 4),
                              evidence=br(su, "I41", "I42", "I46", "I47")),
        "3_not_computed": dict(fix="F10", done=bool(r1 and r1["v2_checks"]["not_computed_keeps_statuses_and_outcome"]
                                                     and i8 and i8["U1_ok"] and (br(su, "I47") or {}).get(
                                                         "I47_F10_F9_referee_not_computed_and_binding_mismatch")),
                               evidence=dict(r1=None if not r1 else r1["v2_checks"]["not_computed_keeps_statuses_and_outcome"],
                                             i8_U1=None if not i8 else i8["U1_ok"], suite=br(su, "I47"))),
        "4_note_fragment_module_theory": dict(
            fix="F11, F12", done=bool(r1 and r1["v2_checks"]["all_ok"] and r3 and r3["totals"]["all_rerun_rows_reproduce"]
                                      and r3["totals"]["corollary_B2_2_on_every_J_and_DUP"]),
            evidence=dict(J_and_DUP=None if not r3 else r3["totals"],
                          enumeration_ge8_correct=None if not r1 else r1["v2_checks"]["enumeration_ge8_correct"],
                          label_branch=br(su, "B30"))),
        "5_export_fidelity": dict(fix="F13", done=bool(su and all((br(su, "I43", "I44", "I45") or {}).values()) and
                                                    len(br(su, "I43", "I44", "I45") or {}) == 3),
                                  evidence=br(su, "I43", "I44", "I45")),
        "6_theory_supplement": dict(fix="F14", done=bool(th.get("supplement") and th["supplement"]["sha256"] ==
                                                         sha(os.path.join(R6, th["supplement"]["file"])) and
                                                         th["item_5"].get("pending") is False),
                                    evidence=dict(file=(th.get("supplement") or {}).get("file"),
                                                  sha256=(th.get("supplement") or {}).get("sha256"),
                                                  status=(th.get("supplement") or {}).get("status"),
                                                  item_5=th["item_5"]["status"]))}
    out = dict(
        format="w14-integrate-results/2", part="integrate (H-D7: DRAFT v4.2 assembly + end-to-end guide runs; round 2 "
                                               "with the orchestrator items 1-6 from V-theory42 round 1)",
        date="2026-12-07", status=None,
        scope="simulation only; stub IBM runtime + qiskit-aer + exact dmsim laws; nothing submitted to IBM; no "
              "credential; no IBM account call; no git; produced and checked by the same model (no person, no "
              "independent verifier of this part)",
        draft=dict(file="w14_campaign_v4_2/integrate/campaign_v4_2_DRAFT.json", sha256=sha(draft),
                   draft_revision=D.get("draft_revision"), n_pins=len(D["pins"]), pins_ok=(b or {}).get("pins_ok"),
                   caps=(b or {}).get("caps"), capB_min=(b or {}).get("capB_min"),
                   theory_supplement=th.get("supplement"), item5=th["item_5"]["status"], frozen=False),
        orchestrator_items=items,
        fixes=None if fx is None else dict(n_changed_files=len(fx["changed"]), ids=[f["id"] for f in fx["fixes"]],
                                           unexplained=fx["unexplained_changes"]),
        rule_selftest_v2=None if r1 is None else dict(all_ok=r1["all_ok"], v2=r1["v2_checks"],
                                                      module_sha256=r1["module_sha256"]),
        j_and_dup=None if r3 is None else r3["totals"],
        sigma_leak=None if i8 is None else {k: i8[k] for k in ("L1_ok", "L2_ok", "L3_ok", "L4_ok", "U1_ok", "all_ok")},
        sigma_enum_e2e=None if en is None else dict(all_clean=en["all_clean"], n_instances=len(en["rows"])),
        honest=honest,
        suite=None if su is None else dict(n_branches=su["n_branches"], n_branches_ok=su["n_branches_ok"],
                                           failed=su["failed"], coverage_missing=su["coverage_missing"],
                                           all_steps_ok=su["all_steps_ok"], n_steps=su["n_steps"],
                                           happy_ok=su.get("happy_ok"), chunks=su.get("merged_from_chunks"),
                                           seconds_per_chunk=su.get("seconds_per_chunk"),
                                           branches={k: v["ok"] for k, v in su["branches"].items()}),
        constants=None if co is None else dict(n_literals=co["n_literals"], unexplained=len(co["unexplained"]),
                                               perturbation_ok=co["perturbation_ok"],
                                               n_perturbations=len(co["perturbation"])),
        guide_numbers=None if gn is None else dict(n=gn["n"], n_ok=gn["n_ok"]),
        leakscan=None if lk is None else dict(n_targets=lk["n_targets"], n_sealed_maps=lk["n_sealed_maps"],
                                              n_findings=lk["n_findings"], exit=lk["exit"]),
        protected_trees=None if cmp_ is None else dict(protected_unchanged=cmp_["protected"]["unchanged"],
                                                        protected_unchanged_outside_concurrent_rounds=cmp_["protected"]
                                                        .get("unchanged_outside_concurrent_rounds"),
                                                        concurrent_rounds=cmp_["protected"].get("concurrent_rounds"),
                                                        protected_changes=cmp_["protected"]["changes"],
                                                        other_w14_unchanged=cmp_["other_w14"]["unchanged"],
                                                        other_w14_changes=cmp_["other_w14"]["changes"]),
        safety_classifier_refusals=0,
        theorem_v4_1_written=False,
        theorem_v4_2_edited=False,
        discovery_run=j("i3_discovery_run.json"))
    ok = all([out["draft"]["pins_ok"], out["fixes"] and not out["fixes"]["unexplained"],
              all(v["done"] for v in items.values()),
              all(h["all_steps_ok"] and h["n_false_reported_total"] == 0 for h in honest.values()),
              len(honest) == 3, out["suite"] and not out["suite"]["failed"] and out["suite"]["all_steps_ok"]
              and not out["suite"]["coverage_missing"],
              out["constants"] and out["constants"]["unexplained"] == 0 and out["constants"]["perturbation_ok"],
              out["guide_numbers"] and out["guide_numbers"]["n"] == out["guide_numbers"]["n_ok"],
              out["leakscan"] and out["leakscan"]["n_findings"] == 0,
              out["protected_trees"] and out["protected_trees"]["protected_unchanged_outside_concurrent_rounds"]])
    out["status"] = "DONE (simulation and stub only)" if ok else "INCOMPLETE (see the failing item)"
    with open(os.path.join(HERE, "results.json"), "w") as fh:
        json.dump(out, fh, indent=1, ensure_ascii=False)
    print(json.dumps(dict(status=out["status"], items={k: v["done"] for k, v in items.items()},
                          honest={k: (v["n_success"], v["n_campaigns"]) for k, v in honest.items()},
                          suite=None if not out["suite"] else (out["suite"]["n_branches_ok"], out["suite"]["n_branches"],
                                                               out["suite"]["failed"]),
                          draft=out["draft"]["sha256"]), indent=1))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
