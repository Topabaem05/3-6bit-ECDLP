"""p9_results.py -- V-proof2: collect out/*.json into results.json and run the leak scan over this directory.

Leak scan: the delivered v4 target / KAT IDs are read at run time from the public analyst view
(w8_hdirect/analyst_view.json) and the W6b-era IDs are generated from their pattern; no ID is written in this file.
Every file in this directory (scripts, out/, logs/, RESULTS.md, results.json) is searched for every ID.  The KF ID is
also searched (it carries no key, but this directory never needs it in text).
usage: python -I p9_results.py
"""
import glob
import hashlib
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))


def load(name):
    p = os.path.join(HERE, "out", name)
    return json.load(open(p)) if os.path.exists(p) else None


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def leak_scan():
    view = json.load(open(os.path.join(ROOT, "w8_hdirect", "analyst_view.json")))
    ids = list(view["target_ids"]) + list(view["kat_ids"]) + [view["kf_id"]]
    old = [f"L{n:02d}" for n in range(1, 11)] + ["LK1", "LK2"]
    pat_old = re.compile(r"(?<![A-Za-z0-9_])(" + "|".join(old) + r")(?![A-Za-z0-9_])")
    hits = []
    files = [p for p in glob.glob(os.path.join(HERE, "**", "*"), recursive=True)
             if os.path.isfile(p) and "__pycache__" not in p]
    for p in files:
        try:
            txt = open(p, encoding="utf-8", errors="ignore").read()
        except OSError:
            continue
        for t in ids:
            if t in txt:
                hits.append(dict(file=os.path.relpath(p, HERE), token_kind="v4_id"))
        if pat_old.search(txt):
            hits.append(dict(file=os.path.relpath(p, HERE), token_kind="w6b_id"))
    return dict(files_scanned=len(files), ids_searched=len(ids) + len(old), hits=hits, n_hits=len(hits))


def main():
    p1H, p1L = load("p1_compare_H.json"), load("p1_compare_L.json")
    p1b = load("p1b_dhat.json")
    p3a = {k: load(f"p3a_exact_{k}.json") for k in ("H", "L")}
    p3b = {k: load(f"p3b_mc_{k}.json") for k in ("M1H", "M1L", "M2", "M3")}
    p4 = load("p4_pin_isolation.json")
    p5 = load("p5_margins.json")
    res = dict(track="R6 / V-proof2 (adversarial review of rule S v3 and THEOREM_v4.md)", date="2026-12-07",
               scope="simulation only; nothing submitted to IBM; no credentials; assumed noise model (SPEC 6, 8)")
    # task 2
    t2 = dict(tables_total=0, by_design={})
    for des, p in (("H", p1H), ("L", p1L)):
        if p is None:
            continue
        b = p["buckets"]
        tie_b = [k for k in b if k.startswith("tie_")]
        t2["tables_total"] += p["totals"]["tables"]
        t2["by_design"][p["design"]] = dict(
            tables=p["totals"]["tables"], engineered_tie_tables=sum(b[k]["tables"] for k in tie_b),
            engineered_tie_N_values=sorted({n for k in tie_b for n in b[k]["N_values"]}),
            certification_decision_mismatch_any_alpha=p["totals"]["dec_mismatch_any_alpha"],
            alphas=p["alphas"],
            frozen_output_mismatch_incl_dhat=p["totals"]["dec_mismatch_frozen"],
            frozen_mismatch_examples=p["examples"],
            d0_key_mismatch=sum(v["d0_key_mismatch"] for v in b.values()),
            tie_size_mismatch=sum(v["tie_size_mismatch"] for v in b.values()),
            d0_tie_tables=sum(v["tie_tables"] for v in b.values()),
            logEI_maxabs_on_tie_tables=max(v["LI_maxabs_tie"] for v in b.values()),
            logEI_maxabs_all=max(v["LI_maxabs"] for v in b.values()),
            logEI_maxrel_all=max(v["LI_maxrel"] for v in b.values()),
            pair_logE_maxabs=max(v["LE_maxabs"] for v in b.values()),
            closest_to_tie_boundary_rel=min(v["min_gap_to_tol"] for v in b.values() if v["min_gap_to_tol"] is not None),
            decide_cells=p["decide_cells"], seconds=p["seconds"])
    t2["dhat_follow_up"] = p1b
    res["task2_reimplementation"] = t2
    # task 3
    t3 = dict(exact={}, mc={})
    for k, p in p3a.items():
        if p is None:
            continue
        for des, r in p.items():
            if not isinstance(r, dict) or "X1_realizable" not in r:
                continue
            t3["exact"][des] = dict(
                X1_pair_realizable_max={N: {a: v[a]["max"] for a in v} for N, v in r["X1_realizable"]["by_N"].items()},
                X1_pair_realizable_violations=sum(v[a]["violations"] for v in r["X1_realizable"]["by_N"].values() for a in v),
                X1_n_laws_distinct=r["X1_realizable"]["n_laws_distinct"],
                X1_pair_grid_max={N: {a: v[a]["max"] for a in v} for N, v in r["X1_grid"]["by_N"].items()},
                X1_pair_grid_violations=sum(v[a]["violations"] for v in r["X1_grid"]["by_N"].values() for a in v),
                X2_boundary=r["X2_boundary"], X2_product=r["X2_product"],
                X3_small_product=[{kk: vv for kk, vv in c.items()} for c in r["X3_small_product"]])
    t3["mc"] = {k: v for k, v in p3b.items() if v is not None}
    res["task3_loose_alpha"] = t3
    res["task4_pin_isolation"] = p4
    res["margins_recomputed"] = p5
    res["leak_scan"] = leak_scan()
    res["script_sha256"] = {os.path.basename(p): sha(p) for p in sorted(glob.glob(os.path.join(HERE, "*.py")))}
    with open(os.path.join(HERE, "results.json"), "w") as fh:
        json.dump(res, fh, indent=1, default=float)
    print(json.dumps(dict(leak=res["leak_scan"], t2_tables=t2["tables_total"]), indent=1))


if __name__ == "__main__":
    main()
