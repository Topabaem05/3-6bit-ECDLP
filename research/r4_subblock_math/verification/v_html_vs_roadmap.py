#!/usr/bin/env python3
"""Cross-source table of per-milestone CZ / 2Q-depth / tau_cert numbers (extends R4-19/R4-21, catalogue items
not covered by catalogue_consistency.py): shipped roadmap MD, benchmarks JSONL, the roadmap copy embedded in the
workbench HTML (EMBEDDED_ARCHIVE_FILES.milestones_md), and the HTML CURVE_PRESETS optV2Cz/optV2Depth.
Also counts the fault-injection modes actually present in the HTML and the maximum throughput the HTML's own
states/s formula can report. All files read as text only.
Run: /Users/topamini/code/양자연구/.venv/bin/python -I v_html_vs_roadmap.py   (writes v_html_vs_roadmap.json)
"""
from __future__ import annotations
import json, math, pathlib, re

HERE = pathlib.Path(__file__).resolve().parent
ORIG = pathlib.Path("/Users/topamini/code/양자연구/original/shor_ecdlp_m1_m9_carbon_verified")


def num(s):
    return int(s.replace(",", ""))


def main():
    road = (ORIG / "docs/MILESTONES_M1_TO_M9_ROADMAP.md").read_text(encoding="utf-8")
    html = (ORIG / "workbench/ecdlp_quantum_lab.html").read_text(encoding="utf-8")
    jsonl = [json.loads(l) for l in (ORIG / "benchmarks/m1_to_m9_verified_benchmarks.jsonl").read_text().splitlines() if l.strip()]

    tab = {}
    for ln in road.splitlines():
        m = re.match(r"\| \*\*(M\d)\*\* \|(.*)", ln)
        if m:
            cols = [c.strip() for c in m.group(2).split("|")]
            cz = re.findall(r"`([\d,]+)`", cols[4])
            tau = re.findall(r"`([\d.]+) nats`", cols[5])
            tab.setdefault(m.group(1), {})["roadmap_md"] = {"cz_col": cols[4], "cz": num(cz[0]) if cz else None,
                                                            "depth": num(cz[-1]) if len(cz) > 1 else None,
                                                            "tau": float(tau[0]) if tau else None}
    for r in jsonl:
        tab.setdefault(r["milestone"], {})["jsonl"] = {"cz": r.get("cz"), "depth": r.get("depth_2q"), "tau": r.get("tau_cert")}
    i = html.find("milestones_md:")
    seg = html[i:i + 6000]
    seg = seg[: seg.find("`", seg.find("`") + 1)]
    for ln in seg.splitlines():
        m = re.match(r"\| (M\d) \|(.*)", ln)
        if m:
            cols = [c.strip() for c in m.group(2).split("|")]
            czm = re.search(r"([\d,]+) (?:논리 )?CZ / (\d+)층", cols[2])
            taum = re.search(r"τ_cert=([\d.]+)", cols[3])
            tab.setdefault(m.group(1), {})["html_embedded_md"] = {
                "text": cols[2], "cz": num(czm.group(1)) if czm else None, "depth": int(czm.group(2)) if czm else None,
                "tau": float(taum.group(1)) if taum else None, "arch": cols[1]}
    presets = re.findall(r"\{ bits: *(\d+), *p: *(\d+),.*?r: *(\d+),.*?litMinDepth: *(\d+), *optV2Cz: *(\d+), *optV2Depth: *(\d+)", html)
    pres = [{"bits": int(b), "p": int(p), "r": int(r), "litMinDepth": int(l), "optV2Cz": int(c), "optV2Depth": int(d)}
            for b, p, r, l, c, d in presets]
    # which milestone does each preset belong to (by p)
    pmap = {7: "M2/M4", 11: "M3", 13: "M3", 17: "M5", 31: "M5", 61: "M5", 127: "M6", 251: "M7", 509: "M8", 1021: "M9"}
    for x in pres:
        x["milestone"] = pmap[x["p"]]
    tau_formula = {m: round(math.log(1e6) + math.log(r - 1), 3) for m, r in
                   {"M7": 241, "M8": 499, "M9": 983}.items()}
    # mismatches
    mism = []
    for M, d in sorted(tab.items()):
        vals = {k: (v.get("cz"), v.get("depth")) for k, v in d.items()}
        if len({v for v in vals.values() if v[0] is not None}) > 1:
            mism.append({"milestone": M, **{k: list(v) for k, v in vals.items()}})
    fi = re.findall(r'<option value="(fi_[a-z0-9_]+)">', html)
    # HTML states/s formula: statesProcessed = 64*14, elapsed >= 0.05 ms
    max_rate = (64 * 14) / (0.05e-3) / 1e6
    res = {"per_milestone": tab, "html_curve_presets": pres, "cz_depth_mismatches_across_sources": mism,
           "tau_formula_M7_M9": tau_formula,
           "html_fault_injection_modes": fi, "n_fault_modes": len(fi),
           "html_states_per_sec_formula_max_Mstates": round(max_rate, 2),
           "readme_claim_states_per_sec": "8.02억~271.5억 (802M ~ 27.15B)"}
    (HERE / "v_html_vs_roadmap.json").write_text(json.dumps(res, indent=1, ensure_ascii=False))
    print(json.dumps({k: v for k, v in res.items() if k != "per_milestone"}, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
