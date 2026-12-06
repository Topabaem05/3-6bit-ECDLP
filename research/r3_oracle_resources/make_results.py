#!/usr/bin/env python3
"""Aggregate out/*.json into results.json (machine-readable) and print the tables used in RESULTS.md.
Also parses the ORIGINAL package QASM read-only for per-stage CZ counts.
usage:  python -I make_results.py
"""
from __future__ import annotations

import glob
import json
import math
import os
import re

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
QASM = "/Users/topamini/code/양자연구/original/shor_ecdlp_m1_m9_carbon_verified/quantum_circuits_and_decoders/heron_r2_gate_exact_ef7_d7.qasm"
TOL = 1e-6


def qasm_stage_cz(path):
    stages, cur, cz, total = [], None, 0, 0
    with open(path) as fh:
        for line in fh:
            m = re.match(r"// === Stage (\S+): Controlled \+(\S+) \((\d+),(\d+)\)", line)
            if m:
                if cur:
                    stages.append((cur, cz))
                cur, cz = f"{m.group(1)} +{m.group(2)}({m.group(3)},{m.group(4)})", 0
            elif re.match(r"\s*cz\s", line):
                cz += 1
                total += 1
    stages.append((cur, cz))
    return stages, total


def qasm_2q_depth(path):
    """2Q-gate depth (only cz counted; single-qubit gates, measurements and if-blocks ignored) - read-only parse."""
    t = {}
    per_stage, cur_max, stage_start = [], 0, 0
    with open(path) as fh:
        for line in fh:
            if line.startswith("// === Stage"):
                if t:
                    per_stage.append(max(t.values()) - stage_start)
                    stage_start = max(t.values())
            m = re.match(r"\s*cz\s+\$(\d+),\s*\$(\d+);", line)
            if m:
                a, b = int(m.group(1)), int(m.group(2))
                v = max(t.get(a, 0), t.get(b, 0)) + 1
                t[a] = t[b] = v
    per_stage.append(max(t.values()) - stage_start)
    return max(t.values()), per_stage


def ok_of(v):
    if v.get("max_basis_err") is None:
        return None
    return v["max_basis_err"] < TOL and v["superposition_fidelity"] > 1 - TOL


def main():
    res = {"track": "R3 oracle resources", "date": "2026-12-06"}
    # ---------------- g1
    g1 = {}
    for f in sorted(glob.glob(os.path.join(OUT, "g1_p*.json")), key=lambda s: int(re.findall(r"p(\d+)", s)[0])):
        d = json.load(open(f))
        p = d["p"]
        n = d["n_label_qubits"]
        verified, total, modes = 0, 0, set()
        for s in d["stages"]:
            for sp in ("spare0", "spare1"):
                for mp in ("all_to_all", "heavy_hex_d5", "T5_kingston"):
                    if mp in s[sp]:
                        total += 1
                        o = ok_of(s[sp][mp]["verify"])
                        verified += bool(o)
                        modes.add(s[sp][mp]["verify"]["mode"])
        summ = {"p": p, "a": d["a"], "b": d["b"], "r": d["r"], "n": n, "G": d["G"], "d_used": d["d_used"], "Q": d["Q"],
                "provenance": d["provenance"], "stages_lowered": len(d["stages"]), "stages_per_run_2m": 2 * n,
                "lowered_circuits_verified": f"{verified}/{total}", "verify_modes": sorted(modes),
                "settings": d.get("settings")}
        for key, v in d["per_run"].items():
            summ[key] = {k: (round(x, 1) if isinstance(x, float) else x) for k, x in v.items() if k != "all_verified"}
            # MCT stats
        mct = [s["spare1"]["mct_gates"] for s in d["stages"]]
        prox = [s["spare1"]["proxy_cz_best"] for s in d["stages"]]
        prox0 = [s["spare0"]["proxy_cz_best"] for s in d["stages"]]
        a2a1 = [s["spare1"]["all_to_all"]["cz"] for s in d["stages"]]
        a2a0 = [s["spare0"]["all_to_all"]["cz"] for s in d["stages"]]
        hh1 = [s["spare1"]["heavy_hex_d5"]["cz"] for s in d["stages"]]
        hh0 = [s["spare0"]["heavy_hex_d5"]["cz"] for s in d["stages"]]
        summ["mct_gates_per_stage_mean(spare1)"] = float(np.mean(mct))
        summ["ratio_transpiled_to_proxy_a2a"] = {"spare0": float(np.mean(np.array(a2a0) / np.array(prox0))),
                                                 "spare1": float(np.mean(np.array(a2a1) / np.array(prox)))}
        summ["ratio_heavyhex_to_a2a"] = {"spare0": float(np.mean(np.array(hh0) / np.array(a2a0))),
                                         "spare1": float(np.mean(np.array(hh1) / np.array(a2a1)))}
        summ["package_claim"] = d.get("package_claim")
        g1[p] = summ
    res["g1_lookup_oracles"] = g1
    # QASM comparison
    st, tot = qasm_stage_cz(QASM)
    dep, dep_st = qasm_2q_depth(QASM)
    res["p7_supplied_qasm"] = {"stage_cz": st, "total_cz": tot, "cz_depth_total(cz-only layering)": dep,
                               "cz_depth_per_stage(cz-only)": dep_st, "claimed_M4_cz": 145, "claimed_M4_depth2q": 88,
                               "claimed_M2_cz": 673, "claimed_M2_depth2q": 615,
                               "note": "parsed read-only from the original package file"}
    if 7 in g1:
        d7 = json.load(open(os.path.join(OUT, "g1_p7.json")))
        res["p7_ours_T5_per_stage"] = [(s["stage"], s["C"], s["spare0"]["T5_kingston"]["cz"], s["spare0"]["T5_kingston"]["depth2q"]) for s in d7["stages"]]
    # ---------------- growth fit (exponential in n) on transpiled data n<=7
    fits = {}
    for key in ("spare0/all_to_all", "spare1/all_to_all", "spare0/heavy_hex_d5", "spare1/heavy_hex_d5"):
        ns, ys = [], []
        for p, s in g1.items():
            if key in s:
                ns.append(s["n"])
                ys.append(s[key]["cz_per_stage_mean"])
        ns, ys = np.array(ns, float), np.array(ys, float)
        if len(ns) >= 3:
            A = np.vstack([np.ones_like(ns), ns]).T
            coef, *_ = np.linalg.lstsq(A, np.log(ys), rcond=None)
            # model 2: cz = c * n * 2^n
            c2 = float(np.exp(np.mean(np.log(ys / (ns * 2 ** ns)))))
            pred = {int(n): float(np.exp(coef[0] + coef[1] * n)) for n in (8, 9, 10)}
            pred2 = {int(n): c2 * n * 2 ** n for n in (8, 9, 10)}
            fits[key] = {"data(n, cz_per_stage_mean)": [[int(a), round(float(b), 1)] for a, b in zip(ns, ys)],
                         "model_exp": {"ln_cz = a + b n": [float(coef[0]), float(coef[1])], "growth_per_bit": float(np.exp(coef[1]))},
                         "extrapolated_cz_per_stage_exp": pred,
                         "model_n2^n": {"c": c2}, "extrapolated_cz_per_stage_n2^n": pred2,
                         "label": "EXTRAPOLATION (fit on n<=7 transpiled data)"}
    res["growth_fits"] = fits
    # ---------------- g1b large n (actual MMD synthesis on package curves, per-gate proxy) + calibration
    p_g1b = os.path.join(OUT, "g1b_large_n.json")
    if os.path.exists(p_g1b):
        b = json.load(open(p_g1b))
        ratios1 = [g1[p]["ratio_transpiled_to_proxy_a2a"]["spare1"] for p in g1]
        ratios0 = [g1[p]["ratio_transpiled_to_proxy_a2a"]["spare0"] for p in g1]
        hh1 = [g1[p]["ratio_heavyhex_to_a2a"]["spare1"] for p in g1 if g1[p]["n"] >= 5]
        hh0 = [g1[p]["ratio_heavyhex_to_a2a"]["spare0"] for p in g1 if g1[p]["n"] >= 5]
        large = {}
        nmax = max(g1[p]["n"] for p in g1)
        hh_top = {sp: float(np.mean([g1[p]["ratio_heavyhex_to_a2a"][sp] for p in g1 if g1[p]["n"] == nmax])) for sp in ("spare0", "spare1")}
        for p, d in b["curves"].items():
            n = d["n"]
            e = {"n": n, "r": d["r"], "stages_synthesized": len(d["stages"]), "n_random_completions": d.get("n_random_completions")}
            for sp, rt, hr in (("spare0", np.mean(ratios0), np.mean(hh0)), ("spare1", np.mean(ratios1), np.mean(hh1))):
                pc = d[f"summary_{sp}"]["proxy_cz_per_stage_mean"]
                e[sp] = {"proxy_cz_per_stage_mean": pc, "mct_gates_mean": d[f"summary_{sp}"]["mct_gates_mean"],
                         "est_a2a_cz_per_stage": pc * rt,
                         "est_heavyhex_cz_per_stage_range": [pc * rt * hr, pc * rt * hh_top[sp]],
                         "calibration": {"transpiled/proxy": float(rt), "heavyhex/a2a mean(n>=5)": float(hr),
                                         f"heavyhex/a2a at n={nmax}": hh_top[sp]}}
            large[int(p)] = e
        res["g1b_large_n_estimates"] = {"note": "MEASURED MCT synthesis on the package curves + per-gate CZ proxy; "
                                                "a2a/heavy-hex numbers are ESTIMATES via calibration ratios from n<=7 full transpiles",
                                        "curves": large}
    p_gen = os.path.join(OUT, "g1b_genericity.json")
    if os.path.exists(p_gen):
        res["genericity_check"] = json.load(open(p_gen))["summary"]
    for name, fn in (("g2_counting", "g2_counting.json"), ("g3_literature", "g3_literature.json"),
                     ("g4_dl_adders", "g4_dl_adders.json"), ("selftest", "selftest.json"),
                     ("g1c_n8_spotcheck", "g1c_n8_spotcheck.json")):
        pth = os.path.join(OUT, fn)
        if os.path.exists(pth):
            dd = json.load(open(pth))
            dd.pop("description", None)
            res[name] = dd
    with open(os.path.join(HERE, "results.json"), "w") as fh:
        json.dump(res, fh, indent=1, default=str)
    # ---------------- print compact tables
    print("== G1 lookup oracles (mean CZ per controlled oracle / per run of 2n stages) ==")
    for p, s in g1.items():
        row = [p, s["r"], s["n"], s["lowered_circuits_verified"]]
        for key in ("spare0/all_to_all", "spare1/all_to_all", "spare0/heavy_hex_d5", "spare1/heavy_hex_d5", "spare0/T5_kingston"):
            if key in s:
                row.append(f"{key}: {s[key]['cz_per_stage_mean']:.0f} (D2 {s[key]['depth2q_per_stage_mean']:.0f}) run {s[key]['cz_per_run_2m_stages']:.0f}"
                           + (f" pkgMCM {s[key]['cz_per_run_at_pkg_mcm']:.0f}" if "cz_per_run_at_pkg_mcm" in s[key] else ""))
        print(*row, sep=" | ")
        print("   mct", s["mct_gates_per_stage_mean(spare1)"], "tr/proxy", s["ratio_transpiled_to_proxy_a2a"], "hh/a2a", s["ratio_heavyhex_to_a2a"])
    print("QASM stage CZ", res["p7_supplied_qasm"]["stage_cz"], res["p7_supplied_qasm"]["total_cz"],
          "depth", res["p7_supplied_qasm"]["cz_depth_total(cz-only layering)"], res["p7_supplied_qasm"]["cz_depth_per_stage(cz-only)"])
    print(json.dumps(fits, indent=1))
    if "g1b_large_n_estimates" in res:
        print(json.dumps(res["g1b_large_n_estimates"], indent=1))
    if "genericity_check" in res:
        for k, v in sorted(res["genericity_check"].items(), key=lambda kv: (int(kv[0].split("/")[0][1:]), kv[0])):
            print(k, v)


if __name__ == "__main__":
    main()
