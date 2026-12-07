"""t9_results.py -- assemble results.json for w13_campaign_v4_1/theory and run the ID leak scan.

Usage: python -I -B t9_results.py results.json
"""
from __future__ import annotations

import glob
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tlib as T  # noqa: E402


def load(name):
    with open(os.path.join(T.OUT, name), encoding="utf-8") as f:
        return json.load(f)


def counterexamples():
    """C2 / C3 / target-only rows from the byte copies of kf_gap/check/out/c3 (config 'v4+KFG' = closest proxy of
    v4.1 without frames; PUB-order randomisation and the pre-job are not modelled there)."""
    rows = []
    for p in sorted(glob.glob(os.path.join(T.SRC, "kf_gap__check__out__c3__*.json"))):
        if "loose" in p:
            continue
        r = json.load(open(p, encoding="utf-8"))
        m = r["meta"]
        rows.append(dict(case=m["case"], setting=m["setting"], eps=m["eps"], tag=m["tag"],
                         **{c: f"{r[c]['fc']}/{r[c]['T']}" for c in ("v4", "v4+KFG", "recommended")}))
    return rows


def leak_scan():
    ids = T.registered_ids()
    hits = []
    n = 0
    for p in glob.glob(os.path.join(T.HERE, "**", "*"), recursive=True):
        if os.path.isdir(p) or "__pycache__" in p:
            continue
        n += 1
        txt = open(p, "rb").read().decode("utf-8", errors="replace")
        if T.ID_RE.search(txt) or any(i in txt for i in ids):
            hits.append(os.path.relpath(p, T.HERE))
    return dict(files_scanned=n, ids_checked=len(ids), pattern=T.ID_RE.pattern, hits=hits)


def main(out):
    t0, t1, t2, t3, t4 = (load(f) for f in ("t0_provenance.json", "t1_kf_law.json", "t2_kfg.json",
                                              "t3_blocking.json", "t4_formula_index.json"))
    res = dict(
        title="w13_campaign_v4_1 / PART theory", date=time.strftime("%Y-%m-%d"),
        status=("PARTIAL: THEOREM_v4_1.md was NOT produced (the write was stopped by a safety classifier and was not "
                "retried). Numerical checks, provenance and the formula index of THEOREM.md / THEOREM_FRAME.md exist."),
        campaign_v4_sha256=T.CAMPAIGN_SHA,
        provenance=dict(n_files=t0["n_files"], n_copied=t0["n_copied"], campaign_ok=t0["campaign_v4_sha256_ok"]),
        kf_law=dict(ideal=t1["ideal_delivered_KF"], summary=t1["summary"]),
        kfg=dict(structure=t2["structure"], equivalence=t2["equivalence_with_producer"],
                 exact_small_grids=t2["exact_small_grids"]["summary"], mc_N8192=t2["mc_N8192"]["summary"]),
        blocking_toy=dict(P_FC_boundary=t3["lemma_B"]["P_FC_boundary"], B1=t3["lemma_B"]["B1_F0_gate"],
                          B2=t3["lemma_B"]["B2_data_dependent_block"], X1=t3["lemma_B"]["X1_rerun_until_certified"],
                          X2=t3["lemma_B"]["X2_report_argmax_when_not_certified"],
                          ok_correct=t3["lemma_B"]["ok_correct"], incorrect_exceeds=t3["lemma_B"]["incorrect_exceeds"],
                          slots=t3["lemma_S"], drift_non_adaptive_ok=t3["prop6"]["ok_non_adaptive"],
                          drift_adaptive=t3["prop6"]["adaptive_incorrect"],
                          drift_adaptive_exceeds=t3["prop6"]["adaptive_exceeds"]),
        formula_index=dict(n=t4["n"], n_critical=t4["n_critical"], anchor_problems=t4["anchor_problems"],
                           doc_sha256=t4["doc_sha256"], not_indexed=t4["not_indexed"]),
        counterexamples_from_check=counterexamples(),
        leak_scan=leak_scan(),
    )
    T.dump(res, out)
    print(json.dumps(dict(status=res["status"], leak=res["leak_scan"]), ensure_ascii=False))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(T.HERE, "results.json"))
