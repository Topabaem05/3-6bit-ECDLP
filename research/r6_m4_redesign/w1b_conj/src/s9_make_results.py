"""Collect W1b outputs into results.json and print markdown tables (tables_out.md) for RESULTS.md."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import w1b_common as W  # noqa: E402
import models as MD  # noqa: E402

O = W.OUT
J = lambda n: json.load(open(os.path.join(O, n))) if os.path.exists(os.path.join(O, n)) else None
agg = J("aggregate.json") or {}
res = {"track": "R6/W1b (L-conj, L-merged)", "date": "2026-12-07",
       "policies": {"L-conj": "self-contained stage blocks tau_C . K . sigma_C, relabelings from C only",
                    "L-merged": "STRUCTURE-EXPOSING (SPEC s1): transition = multiply by d^-1 in the encoding; d readable from circuit"},
       "cost_models": json.load(open(os.path.join(O, "models_summary.json"))),
       "core_search": {}, "lconj": {}, "lmerged": {}, "lmerged_fixedframe": {}, "sanity": J("sanity_qpe.json"),
       "verifier_negative_controls": J("verifier_negative_controls.json"), "f13inv_side_result": None}
for lay in ("T5", "path5", "logical"):
    d = J(f"core_{lay}.json")
    if d:
        res["core_search"][lay] = {"min_inner_core_cost": d["min_cost"], "layers": d["layers"], "searched_up_to": d["searched_up_to"],
                                   "example_witness": d["goals"][0]["moves"], "status": "proved minimal within the core model (exhaustive Dijkstra)"}
for lay in ("T5", "path5"):
    f = J(f"lconj_{lay}_final.json")
    if f:
        res["lconj"][lay] = {"core_index": f["core_index"], "core_cost_model": f["core_cost_model"], "pi": f["pi"],
                             "register_qubits": f["register_qubits"], "models": f["models"],
                             "per_constant_model": {k: {kk: v[kk] for kk in ("C", "rho", "relabel_upper")} |
                                                    {"sigma": {x: v["sigma"][x] for x in ("model", "cost_eff", "lower_bound_eff", "exact")},
                                                     "tau": {x: v["tau"][x] for x in ("model", "cost_eff", "lower_bound_eff", "exact")}}
                                                    for k, v in f["per_constant"].items()}}
        if "lconj" in agg and lay in agg["lconj"]:
            res["lconj"][lay]["per_stage_native"] = agg["lconj"][lay]["per_stage"]
            res["lconj"][lay]["config_summary"] = agg["lconj"][lay]["config_summary"]
            res["lconj"][lay]["runs"] = agg["lconj"][lay]["runs"]
    m = J(f"lmerged_{lay}_final.json")
    if m:
        res["lmerged"][lay] = {"core_index": m["core_index"], "core_cost_model": m["core_cost_model"], "delta": m["delta"], "mask": m["mask"],
                               "encoding_E": m["encoding_E"], "R_relabel": {x: m["R"][x] for x in ("cost_eff", "model", "lower_bound_eff", "exact_in_model")},
                               "T_per_key": {r["key_d"]: {x: r["T"][x] for x in ("cost_eff", "model", "lower_bound_eff")} for r in m["runs"].values() if r["m_a"] == 4 and r["m_b"] == 4}}
        if "lmerged" in agg and lay in agg["lmerged"]:
            res["lmerged"][lay]["config_summary"] = agg["lmerged"][lay]["config_summary"]
            res["lmerged"][lay]["runs"] = agg["lmerged"][lay]["runs"]
    ff = J(f"lmerged_fixedframe_{lay}.json")
    if ff:
        res["lmerged_fixedframe"][lay] = ff
f13 = J("f13inv_exact.json")
if f13:
    r = f13["results"][0]
    res["f13inv_side_result"] = {"model": "X=0, CX=1, CCX=6 (R4 CZ-cost model), all-to-all", "cost": r["cost"], "exact": r["exact"],
                                 "decides_up_to": f13["decides_up_to"], "circuit": r.get("circuit")}
res["recheck_blocks"] = J("recheck_blocks.json")
res["negative_structure_searches"] = {
    "core_power_match": "no inner core among the 400 printed optimal/near-optimal witnesses has D_h = D_g^k (k=2,4,8) up to X-mask and layout symmetry (out/merged_match_*.json)",
    "self_similar_core": "no witness with A D A^-1 = D^k on the cycle support (scratch check; T5 7/400 and path5 16/400 witnesses even preserve the support)",
    "affine_chain": {lay: len(J(f"affine_chain_{lay}.json") or []) for lay in ("T5", "path5")},
    "status": "inconclusive about the full optimal-solution set (only printed witnesses searched)"}
res["hindsight_and_wiki"] = "llm-wiki CLI not found at configured path; Hindsight MCP not connected at write time -> no memory written"
json.dump(res, open(os.path.join(W.ROOT, "results.json"), "w"), indent=1)

# markdown tables
L = []
for pol in ("lconj", "lmerged"):
    for lay, v in agg.get(pol, {}).items():
        L.append(f"\n### {pol} {lay}: per-run total CZ (min / mean / max over keys d=1..10), sum of block CZ-depths (min-max)\n")
        L.append("| (m_a,m_b) | min | mean | max | per key d=1..10 | depth range |")
        L.append("|---|---|---|---|---|---|")
        for k, x in v["config_summary"].items():
            L.append(f"| ({k[0]},{k[1]}) | {x['min']} | {x['mean']:.1f} | {x['max']} | {' '.join(map(str, x['per_key']))} | {x['depth_min']}-{x['depth_max']} |")
for lay, v in agg.get("lconj", {}).items():
    L.append(f"\n### L-conj {lay}: per-stage block (key-independent)\n")
    L.append("| constant | point | CZ | CZ-depth | sigma / core / tau (raw templates) | raw total |")
    L.append("|---|---|---|---|---|---|")
    for k, x in v["per_stage"].items():
        p = x["parts"]
        L.append(f"| {k} | ({x['point'][0]},{x['point'][1]}) | {x['cz']} | {x['cz_depth']} | {p['sigma']} / {p['core']} / {p['tau']} | {p['raw_total']} |")
open(os.path.join(W.ROOT, "tables_out.md"), "w").write("\n".join(L) + "\n")
print("\n".join(L))
