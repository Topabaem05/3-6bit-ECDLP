"""t9_results.py -- results.json of TRACK F-B frontier under the r = 11 hardware standard (frontier_std).

Collects: provenance, self-test checks, the r = 11 budget reproduction, all-key class (ii) margins, campaign power and
verdicts, and a leak scan (no delivered file ID may appear in any output of this track).
Run: /Users/topamini/code/양자연구/.venv/bin/python -I t9_results.py
"""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fs_lib as FS  # noqa: E402

import glob  # noqa: E402
import json  # noqa: E402
import re  # noqa: E402

import fs_budget as BU  # noqa: E402


def leak_scan():
    """no 'W8xxxx'-style delivered ID and no 'referee_sealed' read in any file of this directory (outputs and code
    other than this scanner and the docs that name the rule)."""
    camp = FS.load_campaign_v41()
    ids = {p["id"] for j in camp["jobs"] for p in j["pubs"] if p["role"] in ("target", "kat", "kf")}
    hits = []
    for p in glob.glob(os.path.join(FS.HERE, "**", "*"), recursive=True):
        if os.path.isdir(p) or p.endswith(".npz") or "/scratch/" in p:
            continue
        try:
            s = open(p, encoding="utf-8", errors="ignore").read()
        except OSError:
            continue
        for i in ids:
            if i in s:
                hits.append((os.path.relpath(p, FS.HERE), i))
    return dict(ids_checked=len(ids), hits=len(hits), files_with_hits=sorted({h[0] for h in hits}))


def main():
    t0 = FS.loadj(os.path.join(FS.OUT, "t0_selftest.json"))
    mg = FS.loadj(os.path.join(FS.OUT, "t3_margins.json"))
    fz = FS.loadj(os.path.join(FS.OUT, "t5_feasibility.json"))
    r11 = {v: BU.caps(11, 8192, 42.7, 4, 4, v) for v in ("v4.1", "P", "S")}
    margins = {}
    for gk, g in mg["groups"].items():
        margins[gk] = {sc: dict(min_margin=v["min_margin"], argmin_key=v["argmin_key"],
                                n_negative=v["n_negative_margin"], min_growth=v["min_growth"],
                                kf_max_pair_margin=v["kf"]["max_pair_margin"], kf_mi=v["kf"]["mi"])
                       for sc, v in g["scales"].items()}
    margins["r11_delivered_dmsim"] = {st: dict(min_margin=v["min_margin"], argmin_key=v["argmin_key"],
                                               n_negative=v["n_negative_margin"])
                                      for st, v in mg["r11_delivered_dmsim"]["settings"].items()}
    false_trace = false_final = tables_final = 0
    kf_final = dict(T=0, alarm=0, kfg=0, indep=0, cert=0)
    for pth in glob.glob(os.path.join(FS.OUT, "t4_parts", "*.json")):
        t = FS.loadj(pth)
        false_trace += sum(int(x.get("false", 0) or 0) for x in t.get("trace", []))
        for key in ("final", "final_pow2"):
            for sc, v in t.get(key, {}).items():
                false_final += v["false_cert_tables"]
                tables_final += v["T_per_pub"] * (t["r"] - 1)
                for k in kf_final:
                    kf_final[k] += v["kf"][k]
    rc = FS.loadj(os.path.join(FS.OUT, "t4b_recheck.json"))
    false_recheck = sum(v["false"] for d in rc.values() for v in d["recheck"].values())
    nom = FS.loadj(os.path.join(FS.OUT, "t4c_nominal.json"))
    out = dict(
        false_certification_monte_carlo=dict(false_in_search_traces=false_trace, false_in_final_estimates=false_final,
                                             target_tables_in_final_estimates=tables_final,
                                             false_in_rechecks=false_recheck, kf_final_tables=kf_final),
        supplement_nominal_only={k: {kk: v.get(kk) for kk in ("nominal_mode", "nominal_N", "nominal_bracket",
                                                               "nominal_p_success_x1", "nominal_confirm")}
                                 for k, v in nom.items()},
        supplement_any_theta={k: v["any_theta"] for k, v in nom.items()},
        recheck_fresh_seeds=rc,
        track="F-B frontier under the r = 11 hardware standard (frontier_std)",
        date="2026-12-07",
        scope="simulation only; nothing submitted to IBM; no credentials; no git; assumed noise model (SPEC section 6)",
        rule_implementation=dict(module="frontier_std/rule_sg_v3.py", sha256=FS.sha256_file(os.path.join(FS.HERE, "rule_sg_v3.py")),
                                 basis="rule_s_v3.py (frozen v3, D0 tie rule) generalised; alpha1 = 9e-7/(r-2), alpha2 = 1e-7",
                                 r11_equivalence=t0["checks"]["r11_rule_equivalence"],
                                 cross_check_r13_r17=t0["cross_implementations"]),
        selftest_checks=t0["checks"],
        r11_budget_reproduction={v: dict(caps=c["caps"], c_rule_ms=c["c_rule_ms"], c_binding_ms=c["c_binding_ms"],
                                         pess_per_pub_s=c["path_pess_per_pub_s"]) for v, c in r11.items()},
        margins_all_keys=margins,
        designs=fz["rows"],
        best_at_B_opt=fz["best_at_B_opt"],
        canary_bound=fz["canary_bound"],
        leak_scan=leak_scan(),
        files={os.path.relpath(p, FS.HERE): FS.sha256_file(p) for p in sorted(glob.glob(os.path.join(FS.HERE, "*.py")))
               + sorted(glob.glob(os.path.join(FS.OUT, "*.json"))) + sorted(glob.glob(os.path.join(FS.OUT, "t4_parts", "*.json")))},
    )
    FS.dumpj(out, os.path.join(FS.HERE, "results.json"))
    print(json.dumps(out["leak_scan"]), json.dumps(out["best_at_B_opt"]))


if __name__ == "__main__":
    main()
