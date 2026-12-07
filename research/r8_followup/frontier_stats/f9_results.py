"""f9_results.py -- collect the FR-S outputs into results.json (key numbers) and print the tables used in RESULTS.md.
Run: /Users/topamini/code/양자연구/.venv/bin/python -I f9_results.py
"""
import json
import math
import os

HERE = os.path.dirname(os.path.abspath(__file__))
O = os.path.join(HERE, "out")


def load(name):
    return json.load(open(os.path.join(O, name)))


def fin(x):
    return x if (isinstance(x, (int, float)) and math.isfinite(x)) else None


def main():
    f0, f1, f2, f2b = load("f0_selftest.json"), load("f1_alpha.json"), load("f2_family.json"), load("f2b_extra_stage.json")
    f3, f4, f5 = load("f3_power.json"), load("f4_candidate.json"), load("f5_validity.json")
    res = dict(task="FR-S (F1 / F-B): certification rule that scales with r", date="2026-12-07", simulation_only=True)
    res["selftest_f0"] = dict(ALL_PASS=f0["ALL_PASS"], equivalence_r11=f0["equivalence_r11_frozen_v2"],
                              double_centering_max_err=max(f0["double_centering_max_err"].values()),
                              swap_max_err=max(max(v.values()) for v in f0["swap_theorem_max_err"].values()))
    res["alpha_allocation"] = [{k: row[k] for k in ["r", "keys", "ordered_pairs", "tests_per_key", "A_alpha1", "A_thr1_nats",
                                                    "A_per_key_bound", "B_alpha1", "B_thr1_nats",
                                                    "campaign_all_keys_bound_A", "campaign_1e6_thr1"]} for row in f1["rows"]]
    # family sweep table
    sweep = {}
    for k, v in f2["sweep"].items():
        sweep.setdefault(v["r"], {})[v["V"]] = fin(v["summary"]["N90_an_r"])
    res["sweep_N90_analytic_uniformV_eta1"] = sweep
    print("\n## sweep N90 analytic (eta = 1, uniform V)")
    Vs = f2["vgrid"]
    print("| r | " + " | ".join(f"V={V}" for V in Vs) + " |")
    for r in sorted(sweep, key=int):
        print(f"| {r} | " + " | ".join(f"{sweep[r][V]:,.0f}" if sweep[r][V] else "inf" for V in Vs) + " |")
    dl = {}
    for k, v in f2["design_laws"].items():
        s = v["summary"]
        dl[k] = dict(min_margin=s["min_margin"], min_margin_norm=s["min_margin_norm"], min_growth=s["min_growth"],
                     min_MI=s["min_MI"], N90_an_r=s["N90_an_r"], N90_an_11=s["N90_an_11"],
                     N90_an_weakest_r=s["N90_an_weakest_r"], ideal_stat_min_margin=v["ideal_stat_summary"]["min_margin"],
                     ideal_stat_N90_an_r=fin(v["ideal_stat_summary"]["N90_an_r"]),
                     analytic_alpha_factor=s["N90_an_r"] / s["N90_an_11"],
                     analytic_intersection_factor=s["N90_an_r"] / s["N90_an_weakest_r"])
    res["design_laws_exact"] = dl
    res["calib_r11"] = f2["calib_r11"]
    res["cost"] = f2["cost"]
    res["extra_stage"] = {k: v["ratio_m_plus_1"] for k, v in f2b["extra_stage"].items()}
    res["b_ji_min_over_designs"] = min(f2b["b_positive"].values())

    # power
    s2 = {}
    for s in f3["stage2"]:
        key = f"{s['design']}|{s['variant']}|{s['r']}"
        s2.setdefault(key, []).append(s)
    power = {}
    for st in f3["stage1"]:
        key = f"{st['design']}|{st['variant']}|{st['r']}"
        pk = st["per_key"]
        w = {}
        for c in ["S_r", "S_11", "S_weak", "C_round", "C_map", "U_round", "U_map"]:
            vals = [pk[d]["N90"][c][0] for d in pk]
            w[c] = max(vals)
            w[c + "_key"] = int(max(pk, key=lambda d: pk[d]["N90"][c][0]))
        wrong = {c: sum(pk[d]["wrong_passes"][c] for d in pk) for c in ["S_r", "C_round", "C_map"]}
        full = s2.get(key, [])
        w["full_cert_r"] = max(x["res"]["N90"]["cert_r"][0] for x in full) if full else None
        w["full_cert_11"] = max(x["res"]["N90"]["cert_11"][0] for x in full) if full else None
        w["full_indep"] = max(x["res"]["N90"]["indep"][0] for x in full) if full else None
        w["full_wrong_cert"] = sum(x["res"]["wrong_cert"] for x in full)
        w["full_keys"] = [x["d"] for x in full]
        w["wrong_passes_stage1"] = wrong
        power[key] = w
    for dz in ["L", "H"]:
        for v in ["profile", "uniform"]:
            b = power[f"{dz}|{v}|11"]
            for r in [11, 13, 17, 19, 23, 29, 31]:
                w = power[f"{dz}|{v}|{r}"]
                w["alpha_factor"] = w["S_r"] / w["S_11"]
                w["signal_factor_vs_r11"] = w["S_11"] / b["S_11"]
                w["total_pair_factor_vs_r11"] = w["S_r"] / b["S_r"]
                w["intersection_factor"] = w["S_r"] / w["S_weak"]
                w["full_total_factor_vs_r11"] = (w["full_cert_r"] / b["full_cert_r"]) if (w["full_cert_r"] and b["full_cert_r"]) else None
                w["full_alpha_factor"] = (w["full_cert_r"] / w["full_cert_11"]) if (w["full_cert_r"] and w["full_cert_11"]) else None
                w["C_round_over_S"] = w["C_round"] / w["S_r"]
    res["power"] = power
    res["power_T1_T2"] = [f3["T1"], f3["T2"]]
    for dz in ["L", "H"]:
        for v in ["profile", "uniform"]:
            print(f"\n## power {dz} {v}")
            print("| r | N90 full rule S | N90 S pairs (thr r) | (thr 11) | weakest pair | alpha factor | signal factor | "
                  "intersection | indep-only | rule C round | rule C MAP | U round | wrong |")
            for r in [11, 13, 17, 19, 23, 29, 31]:
                w = power[f"{dz}|{v}|{r}"]

                def g(x):
                    return f"{x:,.0f}" if (x is not None and math.isfinite(x)) else "inf"
                print(f"| {r} | {g(w['full_cert_r'])} | {g(w['S_r'])} | {g(w['S_11'])} | {g(w['S_weak'])} | "
                      f"{w['alpha_factor']:.3f} | {w['signal_factor_vs_r11']:.3f} | {w['intersection_factor']:.3f} | "
                      f"{g(w['full_indep'])} | {g(w['C_round'])} | {g(w['C_map'])} | {g(w['U_round'])} | "
                      f"{w['full_wrong_cert']}+{sum(w['wrong_passes_stage1'].values())} |")
    # candidate part
    res["candidate"] = dict(A=f4["A"], B=f4["B"], C=f4["C"], D=f4["D"], E=f4["E"])
    print("\n## randomisation shots (key-averaged strict-top, T_exp experiments)")
    for k, v in f4["C"]["shots_randomisation"].items():
        if k.endswith("U_round") and "|profile|" in k:
            print(k, v["T_exp"], round(v["N_per_exp_keyavg"]) if math.isfinite(v["N_per_exp_keyavg"]) else "inf",
                  round(v["total_keyavg"]) if math.isfinite(v["total_keyavg"]) else "inf")
    print("\n## B margins (eta: S_neg, C_neg)")
    for k, rows in f4["B"].items():
        print(k, [(round(x["eta"], 3), x["S_neg_keys"], x["C_neg_keys"]) for x in rows])
    print("\n## D", json.dumps(f4["D"], indent=0)[:1500])
    # validity
    res["validity_f5"] = dict(ALL_PASS=f5["ALL_PASS"], violations=f5["violations"])
    mx = {}
    for x in f5["a1"]:
        for k in ["fixed_N1024", "fixed_N8192", "anytime_N1024"]:
            key = f"a1|r{x['r']}|alpha{x['alpha']}|{k}"
            mx[key] = max(mx.get(key, 0), x[k]["rate"])
    for x in f5["a2"]:
        for a in [0.1, 0.01]:
            mx[f"a2|r{x['r']}|alpha{a}|fixed_exact"] = max(x[f"fixed_max_alpha{a}"].values())
            mx[f"a2|r{x['r']}|alpha{a}|anytime_exact"] = x["anytime_max_N1024_worst10"][f"alpha{a}"]
    for x in f5["b"]:
        for a in [0.1, 0.01]:
            o = x["rates"][f"beta{a}"]
            for k in ["union_event_some_E_jd", "wrong_key_passes", "wrong_key_cert", "any_cert"]:
                mx[f"b|{x['kind']}|r{x['r']}|N{x['N']}|beta{a}|{k}"] = o[k]["rate"]
    for x in f5["c"]:
        for st in ["vis", "cand_round"]:
            for a in [0.1, 0.01]:
                o = x[st][f"beta{a}"]
                key_i = f"c|r{x['r']}|{st}|beta{a}|indep_reject_max"
                key_c = f"c|r{x['r']}|{st}|beta{a}|any_cert_max"
                mx[key_i] = max(mx.get(key_i, 0), o["indep_reject"]["rate"])
                mx[key_c] = max(mx.get(key_c, 0), o["any_cert"]["rate"])
    for x in f5["d"]:
        for a in [0.1, 0.01]:
            mx[f"d|r{x['r']}|N{x['N']}|beta{a}|pairs_only"] = x[f"beta{a}"]["pairs_only_some_key_passes"]["rate"]
            mx[f"d|r{x['r']}|N{x['N']}|beta{a}|full"] = x[f"beta{a}"]["full_rule_any_cert"]["rate"]
    for x in f5["e"]:
        for k, v in x.items():
            if k == "r":
                continue
            for a in [0.5, 0.25, 0.1]:
                key = f"e|r{x['r']}|alpha{a}"
                mx[key] = max(mx.get(key, 0), max(v[f"alpha{a}"].values()))
    res["validity_f5"]["max_rates"] = mx
    print("\n## validity max rates")
    for k, v in mx.items():
        print(k, round(v, 5))
    json.dump(res, open(os.path.join(HERE, "results.json"), "w"), indent=1, default=float)
    print("\nwritten results.json")


if __name__ == "__main__":
    main()
