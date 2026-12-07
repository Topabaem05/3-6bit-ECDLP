"""i9_results.py -- w14 PART integrate: results.json from the step outputs in out/ (no ID, no key).

  $PY -I -B i9_results.py
"""
import hashlib
import json
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
SETTINGS = ["K-median", "K-layered", "K-median-x1.5"]


def j(name):
    p = os.path.join(OUT, name)
    return json.load(open(p)) if os.path.exists(p) else None


def sha(p):
    with open(p, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def main():
    b = j("i1_build.json")
    fx = j("i2_fixes.json")
    su = j("i3_suite.json")
    co = j("i4_constants.json")
    gn = j("i5_guide_numbers.json")
    lk = j("i6_leakscan.json")
    cmp_ = j("i0_compare.json")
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
                         min_law_margin_nats=min(d["min_margin_nats"] for r in h["runs"] for d in r["law_diag"]
                                                 if d.get("min_margin_nats") is not None),
                         derive_check=dict(public=h["instance"]["derive_check"]["public"]["ok"],
                                           referee=h["instance"]["derive_check"]["referee"]["ok"]))
    draft = os.path.join(HERE, "campaign_v4_2_DRAFT.json")
    D = json.load(open(draft))
    out = dict(
        format="w14-integrate-results/1", part="integrate (H-D7: DRAFT v4.2 assembly + end-to-end guide runs)",
        date="2026-12-07", status=None,
        scope="simulation only; stub IBM runtime + qiskit-aer + exact dmsim laws; nothing submitted to IBM; no "
              "credential; no IBM account call; no git; produced and checked by the same model (no person, no "
              "independent verifier)",
        draft=dict(file="w14_campaign_v4_2/integrate/campaign_v4_2_DRAFT.json", sha256=sha(draft),
                   draft_revision=D.get("draft_revision"), n_pins=len(D["pins"]), pins_ok=(b or {}).get("pins_ok"),
                   caps=(b or {}).get("caps"), capB_min=(b or {}).get("capB_min"),
                   item5=D["theory"]["item_5"]["status"], frozen=False),
        fixes=None if fx is None else dict(n_changed_files=len(fx["changed"]), ids=[f["id"] for f in fx["fixes"]],
                                           unexplained=fx["unexplained_changes"]),
        honest=honest,
        suite=None if su is None else dict(n_branches=su["n_branches"], n_branches_ok=su["n_branches_ok"],
                                           failed=su["failed"], coverage_missing=su["coverage_missing"],
                                           all_steps_ok=su["all_steps_ok"], n_steps=su["n_steps"],
                                           happy_outcome=su["happy"]["outcome"], seconds=su["seconds"],
                                           branches={k: v["ok"] for k, v in su["branches"].items()}),
        constants=None if co is None else dict(n_literals=co["n_literals"], unexplained=len(co["unexplained"]),
                                               perturbation_ok=co["perturbation_ok"],
                                               n_perturbations=len(co["perturbation"])),
        guide_numbers=None if gn is None else dict(n=gn["n"], n_ok=gn["n_ok"]),
        leakscan=None if lk is None else dict(n_targets=lk["n_targets"], n_sealed_maps=lk["n_sealed_maps"],
                                              n_findings=lk["n_findings"], exit=lk["exit"]),
        protected_trees=None if cmp_ is None else dict(protected_unchanged=cmp_["protected"]["unchanged"],
                                                        other_w14_unchanged=cmp_["other_w14"]["unchanged"],
                                                        other_w14_changes=cmp_["other_w14"]["changes"]),
        safety_classifier_refusals=0,
        theorem_v4_1_written=False)
    ok = all([out["draft"]["pins_ok"], out["fixes"] and not out["fixes"]["unexplained"],
              all(h["all_steps_ok"] and h["n_false_reported_total"] == 0 for h in honest.values()),
              len(honest) == 3, out["suite"] and not out["suite"]["failed"] and out["suite"]["all_steps_ok"]
              and not out["suite"]["coverage_missing"],
              out["constants"] and out["constants"]["unexplained"] == 0 and out["constants"]["perturbation_ok"],
              out["guide_numbers"] and out["guide_numbers"]["n"] == out["guide_numbers"]["n_ok"],
              out["leakscan"] and out["leakscan"]["n_findings"] == 0,
              out["protected_trees"] and out["protected_trees"]["protected_unchanged"]])
    out["status"] = "DONE (simulation and stub only)" if ok else "INCOMPLETE (see the failing item)"
    with open(os.path.join(HERE, "results.json"), "w") as fh:
        json.dump(out, fh, indent=1, ensure_ascii=False)
    print(json.dumps(dict(status=out["status"], honest={k: (v["n_success"], v["n_campaigns"]) for k, v in honest.items()},
                          suite=(out["suite"] or {}).get("n_branches_ok"), draft=out["draft"]["sha256"]), indent=1))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
