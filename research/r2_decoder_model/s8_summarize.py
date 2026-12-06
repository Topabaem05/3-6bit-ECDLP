#!/usr/bin/env python3
"""s8_summarize.py - merge results_s0..s6 into results.json and print the markdown tables used in
RESULTS.md (no new computation; every number below is read from the JSON outputs)."""
from __future__ import annotations

import json
import math
import os

HERE = os.path.dirname(os.path.abspath(__file__))
CAMPAIGN = {11: ("JOB-02/03 per key", 8192), 59: ("JOB-06", 40960), 113: ("JOB-07+08", 114688),
            241: ("JOB-09", 70656), 499: ("JOB-10/2", 35328), 983: ("JOB-10/2", 35328)}
NCZ = {11: 145, 59: 918, 113: 1301, 241: 1320, 499: 1596, 983: 1811}


def load(n):
    p = os.path.join(HERE, n)
    if not os.path.exists(p):
        return None
    with open(p) as f:
        return json.load(f)


def fmt(x, nd=3):
    if x is None:
        return "-"
    if isinstance(x, str):
        return "inf" if x.startswith("inf") else x
    if isinstance(x, bool):
        return str(x)
    if isinstance(x, (int,)) and not isinstance(x, bool):
        return f"{x:,}"
    if x == float("inf") or (isinstance(x, float) and math.isinf(x)):
        return "inf"
    if abs(x) >= 1e5 or (abs(x) < 1e-3 and x != 0):
        return f"{x:.{nd-1}e}"
    return f"{x:,.{nd}g}" if abs(x) < 1000 else f"{x:,.0f}"


def main():
    s0, s1, s2, s3, s4, s5, s6 = (load(f"results_s{i}.json") for i in range(7))
    s4b = load("results_s4b.json") or {}
    out = {"track": "R2 decoder model", "date": "2026-12-06"}
    md = []

    # ---------------- s0
    if s0:
        cl = s0["circuit_level"]
        out["s0"] = {"coherent_vs_formula_TVD_EF7": cl["E(F_7)"]["coherent_fullQFT_vs_formula_TVD"],
                     "semiclassical_vs_formula_TVD_EF7": cl["E(F_7)"]["semiclassical_vs_formula_TVD"],
                     "semiclassical_vs_formula_TVD_EF61_m6": cl["E(F_61)_m6"]["semiclassical_vs_formula_TVD"],
                     "EF7_Q56_is_d8_TVD": cl["E(F_7)_Q=(5,6)"]["TVD_vs_formula_d=8"],
                     "EF7_Q56_vs_d7_TVD": cl["E(F_7)_Q=(5,6)"]["TVD_vs_formula_d=7"],
                     "M5_curve_EF61": s0["curves"]["E(F_61) M5"],
                     "sampler_chi2_p": s0["sampler_check"]["chi2_pvalue"],
                     "fft_max_rel_err": max(v["max_rel_err_fft_vs_direct"] for v in s0["fft_check"].values())}
    # ---------------- s1
    if s1:
        out["s1"] = {"max_dev_b_marginal": {k: v["max_abs_dev_over_all_d_s_v"] for k, v in s1["b_marginal_independence"].items()},
                     "mutual_information": s1["mutual_information"]}
    # ---------------- s2
    if s2:
        out["s2"] = {"three_run": {k: {kk: vv["hits"] for kk, vv in v.items() if isinstance(vv, dict)} for k, v in s2["three_run"].items()},
                     "two_run": s2["two_run"]}
    # ---------------- s3 table
    if s3:
        md.append("\n### T3 (s3) blind decoders, noiseless, joint (u,v) data\n")
        md.append("| r | m | KL_min(d*) | N_cert=tau/KL | N90 ML | N90 tau | N90 guard | N90 vote | rand-key N90 tau | non-identifiable keys | FP(tau) uniform @N | FP(guard) |")
        md.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
        rows = []
        for k, d in sorted(s3.items(), key=lambda kv: (kv[1]["r"], kv[1]["m"])):
            sd, sr = d["success_dstar"], d["success_random_keys"]
            fp = d["uniform_noise_FP"]
            i16 = min(range(len(fp["N"])), key=lambda i: abs(math.log(fp["N"][i] / max(1e-9, (d["N_cert_dstar=tau/KLmin"] if isinstance(d["N_cert_dstar=tau/KLmin"], float) else 1e12) * 16))))
            fpmax = max(fp["FP_tau_rule"])
            Nfpmax = fp["N"][fp["FP_tau_rule"].index(fpmax)]
            nid = d.get("n_keys_not_identifiable(KLmin<1e-12)", "-")
            row = {"r": d["r"], "m": d["m"], "KLmin_dstar": d["KLmin_dstar"], "N_cert": d["N_cert_dstar=tau/KLmin"],
                   "N90_ml": sd["N90_ml"], "N90_tau": sd["N90_tau_ok"], "N90_guard": sd["N90_guard_ok"], "N90_vote": sd["N90_vote"],
                   "N90_tau_random": sr["N90_tau_ok"], "final_random_tau": sr["tau_ok"][-1], "Nmax": sd["N"][-1],
                   "nonident": nid, "FP_tau_max": fpmax, "FP_tau_max_at_N": Nfpmax, "FP_guard_max": max(fp["FP_guard_rule"])}
            rows.append(row)
            kl = d["KLmin_dstar"] if d["KLmin_dstar"] > 1e-12 else 0.0
            md.append(f"| {d['r']} | {d['m']} | {fmt(kl)} | {fmt(d['N_cert_dstar=tau/KLmin'])} | {fmt(sd['N90_ml'])} | {fmt(sd['N90_tau_ok'])} | "
                      f"{fmt(sd['N90_guard_ok'])} | {fmt(sd['N90_vote'])} | {fmt(sr['N90_tau_ok'])} (final {sr['tau_ok'][-1]:.2f} @ {sd['N'][-1]:,}) | {nid} | "
                      f"{fpmax:.2f} @ {Nfpmax:,} | {max(fp['FP_guard_rule']):.3f} |")
        out["s3"] = rows
    # ---------------- s5
    if s5:
        md.append("\n### T5 (s5) dark keys and asymptotic ceilings, m = 4 (16 bins), joint data, noiseless, N -> inf\n")
        md.append("| r | dark keys (P exactly uniform) | distribution classes | ceiling 1-run | ceiling 2-run (1,16) | ceiling 3-run (1,8,64) | d* dark? | 8d*,16d*,64d* dark? |")
        md.append("|---|---|---|---|---|---|---|---|")
        for k, v in s5["symmetric_m4_and_mc"].items():
            if v["m"] != 4:
                continue
            md.append(f"| {v['r']} | {v['n_dark_analytic']} ({v['frac_dark']:.1%}) | {v.get('n_distribution_classes','-')} | "
                      f"{v.get('ceiling_1run_s=(1)=#signatures/(r-1)', 0):.3f} | {v.get('ceiling_2run_s=(1,16)=#signatures/(r-1)', 0):.3f} | "
                      f"{v.get('ceiling_3run_s=(1,8,64)=#signatures/(r-1)', 0):.3f} | {v['dstar_dark']} | "
                      f"{v['multiples_dark']['8']},{v['multiples_dark']['16']},{v['multiples_dark']['64']} |")
        md.append("\n### T5b (s5) multi-run joint data, m = 4, key d*, CLT N90 bracket [single, union] (total shots)\n")
        md.append("| r, runs | F=1 | F=0.1 | F_claim e2=2e-3 | F_claim e2=3e-3 | campaign shots |")
        md.append("|---|---|---|---|---|---|")
        for k, v in s5["multirun_m4_noise"].items():
            r = int(k.split(",")[0].split("=")[1])
            def br(x):
                return f"[{fmt(x['N90_gauss_single_lower'])}, {fmt(x['N90_gauss_union_upper'])}]"
            md.append(f"| {k} | {br(v['F=1'])} | {br(v['F=0.1'])} | {br(v['F_claim(e2=2e-3)'])} (F={v['F_claim(e2=2e-3)']['F']:.3g}) | "
                      f"{br(v['F_claim(e2=3e-3)'])} (F={v['F_claim(e2=3e-3)']['F']:.3g}) | {CAMPAIGN[r][1]:,} ({CAMPAIGN[r][0]}) |")
        md.append("\n### T5c (s5) asymmetric registers (Ma = 2^ma, Mb = 2^mb), key d*\n")
        md.append("| r | ma | mb | additions/shot | dark keys | KL_min F=1 | N_cert F=1 | N_cert F_claim(2e-3) | N_cert F_claim(3e-3) |")
        md.append("|---|---|---|---|---|---|---|---|---|")
        for k, v in s5["asymmetric"].items():
            r = int(k.split(",")[0].split("=")[1])
            labs = [x for x in v if x.startswith("N_cert_M")]
            md.append(f"| {r} | {v['ma']} | {v['mb']} | {v['controlled_additions_per_shot']} | {v['n_dark']} | {fmt(max(v['KLmin_F=1'], 0.0))} | "
                      f"{fmt(v['N_cert_F=1'])} | {fmt(v[labs[0]])} | {fmt(v[labs[1]])} |")
        out["s5"] = {"symmetric": s5["symmetric_m4_and_mc"], "multirun_m4_noise": s5["multirun_m4_noise"], "asymmetric": s5["asymmetric"]}
    # ---------------- s4
    if s4:
        md.append("\n### T4 (s4) single run, key d*, tau_cert rule, CLT N90 union-bound estimate [MC-validated N90 where run]\n")
        Fb = [1.0, 0.5, 0.1, 0.03, 0.01, 0.003]
        md.append("| r | m | " + " | ".join(f"F={f}" for f in Fb) + " | F_claim(2e-3) | F_claim(3e-3) | N_CZ=1e4, e2=2e-3 (s4b exact F->0 limit) |")
        md.append("|---|---|" + "---|" * (len(Fb) + 3))
        s4rows = []
        for k, d in sorted(((k, v) for k, v in s4.items() if k.startswith("r")), key=lambda kv: (kv[1]["r"], kv[1]["m"])):
            r = d["r"]
            sims = {s["F"]: s["N90_tau_sim"] for s in d.get("simulation", [])}
            def cell(F):
                row = min(d["rows"], key=lambda x: abs(x["F"] - F))
                if abs(row["F"] - F) > 1e-9 * max(1, F):
                    return "-"
                s = fmt(row["N90_gauss_union_upper"])
                if F in sims and sims[F] is not None:
                    s += f" [{fmt(sims[F])}]"
                return s
            f2, f3 = (1 - 2e-3) ** NCZ[r], (1 - 3e-3) ** NCZ[r]
            b = s4b.get(k, {}).get("1e4(N_CZ=10000,e2=0.002)")
            ex = b["N90_union_upper"] if (b and b["quadratic_regime_ok(F*C*maxP<0.1)"]) else None
            md.append(f"| {r} | {d['m']} | " + " | ".join(cell(f) for f in Fb) + f" | {cell(f2)} | {cell(f3)} | {fmt(ex)} |")
            s4rows.append({"r": r, "m": d["m"], "rows": d["rows"], "sims": sims, "small_F_limit_s4b": s4b.get(k)})
        out["s4"] = s4rows
        out["F_vs_CZ"] = s4.get("F_vs_CZ")
    # ---------------- s6
    if s6:
        md.append("\n### T6 (s6) decision-rule safety at campaign shot counts (fraction of 200 trials each)\n")
        md.append("| r | m | N | F_assumed | case (F_true) | plain: any / wrong / d* | guard: any / wrong / d* |")
        md.append("|---|---|---|---|---|---|---|")
        for x in s6["rows"]:
            md.append(f"| {x['r']} | {x['m']} | {x['N']:,} | {x['F_assumed']:.3g} | {x['case']} ({x['F_true']:.3g}) | "
                      f"{x['plain_any']:.2f} / {x['plain_wrong']:.2f} / {x['plain_dstar']:.2f} | "
                      f"{x['guard_any']:.2f} / {x['guard_wrong']:.2f} / {x['guard_dstar']:.2f} |")
        out["s6"] = s6["rows"]
    with open(os.path.join(HERE, "results_tables.md"), "w") as f:
        f.write("\n".join(md) + "\n")
    with open(os.path.join(HERE, "results_merged_raw.json"), "w") as f:
        json.dump(out, f, indent=1)
    print("\n".join(md))


if __name__ == "__main__":
    main()
