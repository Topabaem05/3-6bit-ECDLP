"""kf_gap / recommend: collect every number quoted in ../RECOMMENDATION.md from the parts' results.json.

Reads only ../stress, ../mitigation, ../physics, ../check results.json (read-only).
Writes results.json in this directory: each quoted value, its source file and JSON path, and a check
that the value matches the rounded number written in RECOMMENDATION.md.
No file IDs, no key mapping: every per-key list stays in key order, and only aggregates are copied.

usage: python -I r1_cite.py results.json
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def load(part):
    with open(os.path.join(ROOT, part, "results.json")) as fh:
        return json.load(fh)


S, M, P, C = load("stress"), load("mitigation"), load("physics"), load("check")
OUT = []


def cite(cid, value, source, path, quoted, rel=0.02, absol=0.0):
    """quoted = the number as written in RECOMMENDATION.md; ok if |value - quoted| <= max(rel*|quoted|, absol)."""
    if isinstance(value, (list, tuple)):
        ok = all(abs(v - q) <= max(rel * abs(q), absol) for v, q in zip(value, quoted))
    else:
        ok = abs(value - quoted) <= max(rel * abs(quoted), absol)
    OUT.append({"id": cid, "value": value, "quoted": quoted, "ok": bool(ok),
                "source": "kf_gap/%s/results.json" % source, "path": path})


# ---------------- stress ----------------
tot_T = tot_fc = og = 0
for setting, variants in S["grid"].items():
    for var, cells in variants.items():
        for eps, c in cells.items():
            tot_T += c["T"]
            tot_fc += c["fc_reported"]
            og += c["defence_fires"]["OG_A"] + c["defence_fires"]["OG_B"]
for r in S["extra_runs"]:
    og += r["defence_fires"]["OG_A"] + r["defence_fires"]["OG_B"]
cite("stress.grid_campaigns", tot_T, "stress", "grid[*][*][*].T (sum)", 504000, absol=0)
cite("stress.grid_false_cert", tot_fc, "stress", "grid[*][*][*].fc_reported (sum)", 0, absol=0)
cite("stress.order_guard_fires", og, "stress", "grid + extra_runs defence_fires OG_A+OG_B (sum)", 0, absol=0)
mc = S["markov_combined"]
cite("stress.grid_max_upper", mc["grid_max_upper"]["upper"], "stress", "markov_combined.grid_max_upper.upper", 3.1e-11)
cite("stress.eps_le_0.2_max_upper", mc["max_upper_eps_le_0p2"]["upper_combined"], "stress",
     "markov_combined.max_upper_eps_le_0p2.upper_combined", 1.2e-7)
cite("stress.physical_maps_max_upper", mc["max_upper_physical_maps"]["upper_combined"], "stress",
     "markov_combined.max_upper_physical_maps.upper_combined", 6.2e-7)
w = [r for r in S["extra_runs"] if r["tag"] == "worst" and r["setting"] == "K-good"][0]
cite("stress.worst_Kgood_mul10_fc", [w["fc_reported"], w["T"]], "stress", "extra_runs[worst,K-good,copy_mul10,0.4725]", [31, 4000], absol=0)
cite("stress.worst_Kgood_mul10_wilson", w["wilson95"], "stress", "extra_runs[...].wilson95", [0.0055, 0.0110], rel=0.02)
cell = S["grid"]["K-median"]["copy_id"]["0.2000"]
cite("stress.copy_id_0.2_KF_alarm", [cell["defence_fires"]["KF_A"], cell["T"]], "stress",
     "grid.K-median.copy_id.0.2000.defence_fires.KF_A", [0, 4000], absol=0)
cite("stress.copy_id_0.2_KAT_fires", cell["defence_fires"]["KAT_A"], "stress",
     "grid.K-median.copy_id.0.2000.defence_fires.KAT_A", 4000, absol=0)
cite("stress.copy_id_0.2_fc_without_KAT", cell["fc_if_kat_gate_and_replicas_removed"], "stress",
     "grid.K-median.copy_id.0.2000.fc_if_kat_gate_and_replicas_removed", 3999, absol=0)
ctl = [r for r in S["extra_runs"] if r["tag"] == "ctl" and abs(r["eps"] - 0.2) < 1e-9][0]
cite("stress.targets_only_0.2", [ctl["fc_reported"], ctl["T"]], "stress", "extra_runs[ctl,copy_id_targets_only,0.2]", [2000, 2000], absol=0)

# ---------------- check ----------------
c1 = C["c1_protocol"]
g = c1["K-good|copy_mul10|0.4725"]
cf = g["configs"]
cite("check.Kgood_mul10_v4", [cf["v4"]["fc"], g["T"]], "check", "c1_protocol['K-good|copy_mul10|0.4725'].configs.v4.fc", [264, 40000], absol=0)
cite("check.Kgood_mul10_v4_wilson", cf["v4"]["fc_wilson95"], "check", "...configs.v4.fc_wilson95", [0.0059, 0.0074], rel=0.02)
cite("check.Kgood_mul10_v4_noKAT_rate", cf["v4_noKAT"]["fc_rate"], "check", "...configs.v4_noKAT.fc_rate", 0.117, rel=0.01)
cite("check.Kgood_mul10_recommended", cf["recommended"]["fc"], "check", "...configs.recommended.fc", 0, absol=0)
cite("check.Kgood_mul10_v4_KFG", cf["v4+KFG"]["fc"], "check", "...configs['v4+KFG'].fc", 0, absol=0)
df = g["defence_fire"]
cite("check.Kgood_mul10_fire_KAT_A", df["KAT_A"] / g["T"], "check", "...defence_fire.KAT_A / T", 0.75, rel=0.01)
cite("check.Kgood_mul10_fire_KF_A", df["KF_A"] / g["T"], "check", "...defence_fire.KF_A / T", 0.065, rel=0.01)
cite("check.Kgood_mul10_fire_CAN_A", df["CAN_A"] / g["T"], "check", "...defence_fire.CAN_A / T", 0.21, rel=0.02)
cite("check.Kgood_mul10_fire_CAN_B", df["CAN_B"] / g["T"], "check", "...defence_fire.CAN_B / T", 0.35, rel=0.01)
cite("check.Kgood_mul10_fire_KFG_A", df["KFG_A"] / g["T"], "check", "...defence_fire.KFG_A / T", 1.0, absol=0)
wk = g["wrong_cert_key_hist"]
cite("check.Kgood_mul10_wrong_key_is_2_share", wk["2"] / sum(wk.values()), "check", "...wrong_cert_key_hist", 1.0, absol=0)
m = c1["K-median|map2_8|0.45"]
cite("check.map28_0.45_v4", [m["configs"]["v4"]["fc"], m["T"]], "check", "c1_protocol['K-median|map2_8|0.45'].configs.v4.fc", [5, 5000], absol=0)
cite("check.map28_0.45_v4_wilson", m["configs"]["v4"]["fc_wilson95"], "check", "...fc_wilson95", [4.3e-4, 2.3e-3], rel=0.02)
m5 = c1["K-median|map2_8|0.5"]
cite("check.map28_0.5_v4", [m5["configs"]["v4"]["fc"], m5["T"]], "check", "c1_protocol['K-median|map2_8|0.5'].configs.v4.fc", [0, 20000], absol=0)
k37 = c1["K-median|copy_mul10|0.3725"]
cite("check.Kmed_mul10_0.3725_v4", [k37["configs"]["v4"]["fc"], k37["T"]], "check", "c1_protocol['K-median|copy_mul10|0.3725'].configs.v4.fc", [6, 20000], absol=0)
to = c1["K-median|N1_copy|0.2|targets_only"]
cite("check.targets_only_v4", to["configs"]["v4"]["fc"], "check", "c1_protocol['K-median|N1_copy|0.2|targets_only'].configs.v4.fc", 1000, absol=0)
cite("check.targets_only_recommended", to["configs"]["recommended"]["fc"], "check", "...configs.recommended.fc", 0, absol=0)
cite("check.targets_only_frame_alarm", to["defence_fire"]["FRAME_ALARM"], "check", "...defence_fire.FRAME_ALARM", 990, absol=0)
n1 = c1["K-median|N1_copy|0.1"]
cite("check.N1_0.1_success_v4_vs_rec", [n1["configs"]["v4"]["success"], n1["configs"]["recommended"]["success"], n1["T"]],
     "check", "c1_protocol['K-median|N1_copy|0.1'].configs.{v4,recommended}.success", [315, 75, 4000], absol=0)
rec_fc = sum(v["configs"]["recommended"]["fc"] for k, v in c1.items())
rec_T = sum(v["T"] for k, v in c1.items() if not k.endswith("|none|0.0") and "targets_only" not in k)
cite("check.recommended_fc_all_c1_rows", rec_fc, "check", "c1_protocol[*].configs.recommended.fc (sum)", 0, absol=0)
cite("check.c1_stress_campaigns_all_PUB_noise", rec_T, "check", "c1_protocol[*].T (sum over noisy all-PUB rows)", 143000, absol=0)
kfg_rows = [k for k in c1 if not k.endswith("|none|0.0") and "targets_only" not in k]
cite("check.v4_KFG_fc_all_PUB_noise", sum(c1[k]["configs"]["v4+KFG"]["fc"] for k in kfg_rows), "check",
     "c1_protocol[*].configs['v4+KFG'].fc (sum over noisy all-PUB rows)", 0, absol=0)
for key, quoted in [("K-median|none|0.0", [5000, 5000]), ("K-layered|none|0.0", [5000, 5000]), ("K-median-x1.5|none|0.0", [4999, 5000])]:
    h = c1[key]
    cite("check.honest_success_recommended." + key.split("|")[0], [h["configs"]["recommended"]["success"], h["T"]], "check",
         "c1_protocol['%s'].configs.recommended.success" % key, quoted, absol=0)
c3 = C["c3_counter"]
c2a = c3["vneg_circuits_noKAT|K-median|0.62"]["configs"]
cite("check.C2_0.62_v4", [c2a["v4"]["fc"], 4000], "check", "c3_counter['vneg_circuits_noKAT|K-median|0.62'].configs.v4.fc", [3254, 4000], absol=0)
cite("check.C2_0.62_recommended", [c2a["recommended"]["fc"], 4000], "check", "...configs.recommended.fc", [419, 4000], absol=0)
cite("check.C2_0.62_recommended_wilson", c2a["recommended"]["fc_wilson95"], "check", "...configs.recommended.fc_wilson95", [0.096, 0.115], rel=0.01)
c2b = c3["vneg_circuits_noKAT|K-median|0.65"]["configs"]
cite("check.C2_0.65_v4", c2b["v4"]["fc_rate"], "check", "c3_counter['vneg_circuits_noKAT|K-median|0.65'].configs.v4.fc_rate", 1.0, absol=0)
c3a = c3["slot_copy_mirror_tgt|K-median|0.18"]["configs"]
cite("check.C3_0.18_v4_vs_rec", [c3a["v4"]["fc"], c3a["recommended"]["fc"]], "check",
     "c3_counter['slot_copy_mirror_tgt|K-median|0.18'].configs.{v4,recommended}.fc", [874, 33], absol=0)
b4 = C["c4_budget_guard"]
cite("check.budget_v4", [b4["v4"]["path_AB_base"], b4["v4"]["path_AB_pess"], b4["v4"]["caps"]["A"], b4["v4"]["caps"]["B"], b4["v4"]["c_star_ms"]],
     "check", "c4_budget_guard.v4", [93.8, 212.0, 133, 336, 2.19], rel=0.005)
cite("check.budget_FC", [b4["F-C 2x8192"]["path_AB_base"], b4["F-C 2x8192"]["path_AB_pess"], b4["F-C 2x8192"]["caps"]["A"],
                         b4["F-C 2x8192"]["caps"]["B"], b4["F-C 2x8192"]["c_star_ms"], b4["F-C 2x8192"]["per_shot_pess_ms"]],
     "check", "c4_budget_guard['F-C 2x8192']", [137.8, 310.0, 90, 379, 1.24, 0.586], rel=0.005)
c6 = C["c6_kfg_honest"]
cite("check.KFG_honest_settings_tables_alarms", [len(c6), sum(v["tables"] for v in c6.values()), sum(v["kfg_alarms"] for v in c6.values())],
     "check", "c6_kfg_honest[*].{tables,kfg_alarms}", [9, 90000, 0], absol=0)
cite("check.KFG_honest_max_logE", max(v["kfg_max_logE"] for v in c6.values()), "check", "max c6_kfg_honest[*].kfg_max_logE", -15.1, rel=0.01)

# ---------------- mitigation ----------------
bb = M["budget_by_config"]
cite("mitigation.shots_v4_A_B", [bb["v4"]["jobs"]["A"]["shots"], bb["v4"]["jobs"]["B"]["shots"]], "mitigation",
     "budget_by_config.v4.jobs.{A,B}.shots", [45056, 114688], absol=0)
cite("mitigation.shots_rec_A_B", [bb["F2_8192_alarm+KFG"]["jobs"]["A"]["shots"], bb["F2_8192_alarm+KFG"]["jobs"]["B"]["shots"]],
     "mitigation", "budget_by_config['F2_8192_alarm+KFG'].jobs.{A,B}.shots", [45056, 196608], absol=0)
cite("mitigation.pubs_B_v4_rec", [bb["v4"]["jobs"]["B"]["n_pubs"], bb["F2_8192_alarm+KFG"]["jobs"]["B"]["n_pubs"]], "mitigation",
     "budget_by_config.{v4,F2_8192_alarm+KFG}.jobs.B.n_pubs", [17, 27], absol=0)
hs = M["honest_success_by_config"]
for s, q, ql in [("K-median", 1.0, 0.9950), ("K-layered", 1.0, 0.9950), ("K-median-x1.5", 0.9999, 0.9948)]:
    r = hs["F2_8192_alarm+KFG"][s]
    cite("mitigation.honest_rec." + s, [r["success"], r["success_lower95_conservative"]], "mitigation",
         "honest_success_by_config['F2_8192_alarm+KFG']['%s'].{success,success_lower95_conservative}" % s, [q, ql], rel=0.0002)
cite("mitigation.honest_v4_Kmedian_lower", hs["v4"]["K-median"]["success_lower95_conservative"], "mitigation",
     "honest_success_by_config.v4['K-median'].success_lower95_conservative", 0.9969, rel=0.0002)
cite("mitigation.F2_4096_x1.5_success", hs["F2_4096_alarm"]["K-median-x1.5"]["success"], "mitigation",
     "honest_success_by_config.F2_4096_alarm['K-median-x1.5'].success", 0.26, rel=0.01)
cite("mitigation.v4_worst_no_canary", M["worst_by_config"]["v4"]["overall_max_campaign_fc"], "mitigation",
     "worst_by_config.v4.overall_max_campaign_fc (map:2,8, eps 0.5, canaries not modelled)", 4.2e-4)
cite("mitigation.solo_KFG_N1bit", M["worst_by_config"]["solo_KFG_a1e-3"]["by_family"]["N1bit"]["max_campaign_fc"], "mitigation",
     "worst_by_config.solo_KFG_a1e-3.by_family.N1bit.max_campaign_fc", 1.7e-2)
kh = M["kf_honest_false_stop"]
cite("mitigation.KFG_honest_8192", [sum(kh[k]["T"] for k in kh if k.endswith("N8192")),
                                    sum(kh[k]["kfg_ge"]["0.001"] * kh[k]["T"] for k in kh if k.endswith("N8192"))],
     "mitigation", "kf_honest_false_stop[*|N8192].{T,kfg_ge['0.001']}", [60000, 0], absol=0)

# ---------------- physics ----------------
th = P["class_ii_thresholds"]
cite("physics.leak_def_first_negative_pL", 0.015 if th["leak_cz_def"]["first_negative"].endswith("0.015") else math.nan, "physics",
     "class_ii_thresholds.leak_cz_def.first_negative", 0.015)
cite("physics.leak_worst_first_negative_pL", 0.01 if th["leak_cz_worst"]["first_negative"].endswith("0.01") else math.nan, "physics",
     "class_ii_thresholds.leak_cz_worst.first_negative", 0.01)
cite("physics.copy_first_negative_eps", 0.2 if th["copy"]["first_negative"].endswith("0.2") else math.nan, "physics",
     "class_ii_thresholds.copy.first_negative", 0.2)
cite("physics.mechanisms_never_negative", sum(1 for k, v in th.items() if k != "copy" and v.get("first_negative") is None), "physics",
     "class_ii_thresholds[*].first_negative is null (count, copy excluded)", 9, absol=0)
combo = {r["name"]: r for r in P["p2_mechanism_laws"]["combo"]}
cite("physics.combo_margin_Kmedian", [combo["combo_plausible|K-median"]["min_margin"], combo["combo_pessimistic|K-median"]["min_margin"]],
     "physics", "p2_mechanism_laws.combo[{plausible,pessimistic}|K-median].min_margin", [0.0877, 0.0674], rel=0.002)
kf_alarm_phys = []
for grp, rows in P["p3_gate_mc"].items():
    for r in rows:
        if not r["name"].startswith("copy"):
            kf_alarm_phys.append(r["KF_alarm"])
cite("physics.frozen_KF_alarm_max_non_copy", max(kf_alarm_phys), "physics", "p3_gate_mc[*] (non-copy).KF_alarm (max)", 0.0, absol=0)
cite("physics.frozen_KF_alarm_laws", len(kf_alarm_phys), "physics", "p3_gate_mc[*] (non-copy) count", 59, absol=0)
pw = P["p4_calibration"]["power"]
cite("physics.KF_sticky_N8192_base_3e-4_1e-3", [pw["base"]["KF_sticky_N8192"]["value"], pw["leak_cz 3e-4"]["KF_sticky_N8192"]["value"],
                                               pw["leak_cz 1e-3"]["KF_sticky_N8192"]["value"]],
     "physics", "p4_calibration.power[base, leak_cz 3e-4, leak_cz 1e-3].KF_sticky_N8192.value", [6.9e-3, 1.25e-2, 2.5e-2], rel=0.03)
cite("physics.KF0_c_ab_N2048", [pw["base"]["KF0_c_ab_N2048"]["value"], pw["base"]["KF0_c_ab_N2048"]["se"], pw["leak_cz 1e-3"]["KF0_c_ab_N2048"]["value"]],
     "physics", "p4_calibration.power[base, leak_cz 1e-3].KF0_c_ab_N2048", [0.213, 0.026, 0.361], rel=0.02)
cite("physics.KF0_sticky_N2048", [pw["base"]["KF0_sticky_N2048"]["value"], pw["leak_cz 1e-3"]["KF0_sticky_N2048"]["value"]],
     "physics", "p4_calibration.power[base, leak_cz 1e-3].KF0_sticky_N2048.value", [7.7e-3, 2.5e-2], rel=0.03)
co = P["p4_calibration"]["costs"]
cite("physics.cost_KF0_2048", [co["KF0x2048"]["base_s"], co["KF0x2048"]["pess_s"]], "physics", "p4_calibration.costs.KF0x2048", [2.6, 6.2], rel=0.01)
cite("physics.cost_CAL_2048", [co["CALZx2048"]["base_s"], co["CALZx2048"]["pess_s"]], "physics", "p4_calibration.costs.CALZx2048", [2.5, 6.1], rel=0.015)
a6 = {r["name"]: r for r in P["p6_proposed_kf_alarms"]["laws"]}
cite("physics.A2_r_q99_pessimistic_Kmedian", a6["combo_pessimistic|K-median"]["r_q99"], "physics",
     "p6_proposed_kf_alarms.laws['combo_pessimistic|K-median'].r_q99", 0.20, rel=0.02)
cite("physics.A2_alarm_tau0.12_plausible_pessimistic_Kmedian", [a6["combo_plausible|K-median"]["P_A2"], a6["combo_pessimistic|K-median"]["P_A2"]],
     "physics", "p6_proposed_kf_alarms.laws[combo_{plausible,pessimistic}|K-median].P_A2", [0.038, 1.0], rel=0.01)
cite("physics.A2_r_expected_leak_def_0.015", a6["leak_cz_def|pL=0.015"]["r_expected"], "physics",
     "p6_proposed_kf_alarms.laws['leak_cz_def|pL=0.015'].r_expected", 0.55, rel=0.01)

# ---------------- extra checks for statements in RECOMMENDATION.md ----------------
cite("stress.grid_cells", sum(sum(v.values()) for v in S["grid_analytic_class_counts"].values()), "stress",
     "grid_analytic_class_counts (sum over K-median, K-layered)", 168, absol=0)
cite("stress.factorised_cells", mc["n_cells"], "stress", "markov_combined.n_cells", 231, absol=0)
cite("check.rule_s_equivalence_tables_mismatch", [C["c0_selftest"]["rule_s_equivalence"]["tables"],
                                                   C["c0_selftest"]["rule_s_equivalence"]["decision_mismatches"]],
     "check", "c0_selftest.rule_s_equivalence.{tables,decision_mismatches}", [15900, 0], absol=0)
cite("check.first_kappa_pos_eps_Klayered_x1.5", [min(e for _, e, _ in C["c7_misc"]["K-layered"]["first_kappa_pos"]),
                                                  min(e for _, e, _ in C["c7_misc"]["K-median-x1.5"]["first_kappa_pos"])],
     "check", "c7_misc[K-layered, K-median-x1.5].first_kappa_pos (min eps)", [0.25, 0.185], rel=0.001)
f45 = c1["K-median|map2_8|0.45"]
cite("check.map28_0.45_fires_KAT_KF_raw", [f45["defence_fire"]["KAT_A"] / f45["T"], f45["defence_fire"]["KF_A"] / f45["T"],
                                           f45["configs"]["v4"]["raw_fc"]],
     "check", "c1_protocol['K-median|map2_8|0.45'].{defence_fire.KAT_A/T, defence_fire.KF_A/T, configs.v4.raw_fc}", [0.09, 0.06, 7], rel=0.05)
f37 = c1["K-median|copy_mul10|0.3725"]
cite("check.Kmed_mul10_0.3725_KAT_fire", f37["defence_fire"]["KAT_A"] / f37["T"], "check",
     "c1_protocol['K-median|copy_mul10|0.3725'].defence_fire.KAT_A / T", 0.93, rel=0.01)
m5f = c1["K-median|map2_8|0.5"]["defence_fire"]
cite("check.map28_0.5_canary_fire_rate", [m5f["CAN_A"] / c1["K-median|map2_8|0.5"]["T"], m5f["CAN_B"] / c1["K-median|map2_8|0.5"]["T"]],
     "check", "c1_protocol['K-median|map2_8|0.5'].defence_fire.{CAN_A,CAN_B} / T", [1.0, 1.0], absol=0)
cite("mitigation.honest_v4_x1.5_success", hs["v4"]["K-median-x1.5"]["success"], "mitigation",
     "honest_success_by_config.v4['K-median-x1.5'].success", 0.99995, rel=1e-6)
cite("mitigation.honest_v4_Klayered_lower", hs["v4"]["K-layered"]["success_lower95_conservative"], "mitigation",
     "honest_success_by_config.v4['K-layered'].success_lower95_conservative", 0.9969, rel=0.0002)
pl = [x for x in P["magnitudes"] if x["component"].startswith("control leakage per CZ")][0]["range"]
cite("physics.pL_cz_plausible_upper_2e-3", 1.0 if "1e-4 - 2e-3" in pl else 0.0, "physics",
     "magnitudes[control leakage per CZ].range contains 'plausible 1e-4 - 2e-3'", 1.0, absol=0)

rob = P["p2_mechanism_laws"]["robust"]
cite("physics.robust_settings_positive_leak1e-3_nq12", [sum(1 for r in rob if r["name"].startswith("robust_leak1e-3|") and r["min_margin"] > 0),
                                                       sum(1 for r in rob if r["name"].startswith("robust_nq_high|") and r["min_margin"] > 0)],
     "physics", "p2_mechanism_laws.robust[leak1e-3 | nq_high].min_margin > 0 (count of SPEC settings)", [9, 9], absol=0)
cite("physics.robust_settings_negative_leak3e-3w", sum(1 for r in rob if r["name"].startswith("robust_leak3e-3w|") and r["min_margin"] < 0),
     "physics", "p2_mechanism_laws.robust[leak3e-3w].min_margin < 0 (count; K-median-x2, x2.5)", 2, absol=0)

bad = [o["id"] for o in OUT if not o["ok"]]
res = {
    "part": "kf_gap/recommend",
    "date": "2026-12-07",
    "simulation_only": True,
    "note": "every number quoted in kf_gap/RECOMMENDATION.md, read from the parts' results.json; aggregates only, no file IDs",
    "n_cited": len(OUT),
    "n_mismatch": len(bad),
    "mismatch_ids": bad,
    "cited": OUT,
}
with open(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "results.json"), "w") as fh:
    json.dump(res, fh, indent=1)
print("cited", len(OUT), "mismatch", len(bad), bad)
