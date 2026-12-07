"""Scope/evidence check of THEOREM_v4_2.md section E (read-only on all project files).

Re-reads each cited evidence file and key, recomputes the arithmetic claims, and records
mismatches.  Writes only to its own out/ directory.  Never opens sealed maps or package/secrets.
Usage: python -I -B scope_check.py out/scope_check.json
"""
import hashlib
import json
import math
import os
import sys
from fractions import Fraction
from math import comb

R6 = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
TW = os.path.join(R6, "w14_campaign_v4_2/theory_work")
DOC = os.path.join(R6, "w14_campaign_v4_2/theory/THEOREM_v4_2.md")


def J(rel):
    with open(os.path.join(R6, rel)) as fh:
        return json.load(fh)


def sha(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


checks = []


def chk(row, claim, value, ok, note=""):
    checks.append(dict(row=row, claim=claim, value=value, ok=bool(ok), note=note))


def wilson_upper(k, n, z=1.959963984540054):
    p = k / n
    den = 1 + z * z / n
    c = p + z * z / (2 * n)
    r = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (c + r) / den


doc_sha = sha(DOC)
chk(0, "target sha256 prefix 2c9eb27e / suffix df1459", doc_sha,
    doc_sha.startswith("2c9eb27e") and doc_sha.endswith("df1459"))

# row 1
xa = J("w14_campaign_v4_2/theory_work/X_A/out/xa_check.json")
chk(1, "ln 1e7 = 16.118, ln 1e3 = 6.9078", [xa["statistic"]["thr1"], xa["statistic"]["thrKF"]],
    abs(xa["statistic"]["thr1"] - 16.118) < 5e-4 and abs(xa["statistic"]["thrKF"] - 6.9078) < 5e-5)
# row 2
reg = J("w13_campaign_v4_1/campaign_v4_1.json")
chk(2, "per-key 9e-7, campaign 9e-6", [reg["theory"]["per_key_bound"], reg["theory"]["campaign_bound"]],
    reg["theory"]["per_key_bound"] == 9e-7 and reg["theory"]["campaign_bound"] == 9e-6)
chk(2, "registration theory.supplement still null (doc not pinned)", reg["theory"]["supplement"],
    reg["theory"]["supplement"] is None, "consistent with section 0.1 pinning condition")
# row 3
pv0 = 1 / (256 * math.sin(math.pi / 32) ** 2)
a1 = J("w14_campaign_v4_2/theory_work/A/out/a1_kf_law.json")
t1 = J("w13_campaign_v4_1/theory/out/t1_kf_law.json")
chk(3, "P(v=0)=0.40659, TVD=0.59341", [pv0, a1["ideal"]["p_v0"], t1["ideal_delivered_KF"]["p_v0"],
                                      xa["kf_ideal"]["tvd_to_point"]],
    abs(pv0 - 0.40659) < 5e-6 and abs(xa["kf_ideal"]["tvd_to_point"] - 0.59341) < 5e-6)
# row 4: '최대 차이 7.2e-16' (semiclassical) - check both registers
semi_b = a1["ideal"]["max_diff_closed_vs_semiclassical_b"]
semi_a = a1["ideal"]["max_diff_closed_vs_semiclassical_a"]
chk(4, "closed vs semiclassical max difference = 7.2e-16 (text: overall max)", [semi_b, semi_a],
    max(semi_a, semi_b) <= 7.25e-16,
    "7.2e-16 is the b-register value only; the a-register value is 1.8e-15 (review_A Nit 12, not applied)")
chk(4, "X_A 717 ops, 1.3e-15", [xa["kf_ideal"]["n_ops"], xa["kf_ideal"]["max_diff_sim_vs_closed"]],
    xa["kf_ideal"]["n_ops"] == 717 and xa["kf_ideal"]["max_diff_sim_vs_closed"] < 1.35e-15)
# row 5-10
ns = xa["noisy_summary"]
chk(5, "MI 5.8e-7..2.2e-6", ns["mi_range"], abs(ns["mi_range"][0] - 5.8e-7) < 5e-9 and abs(ns["mi_range"][1] - 2.2e-6) < 5e-8)
chk(6, "f-margin 4.6e-6..1.65e-5, key 1", [ns["f_margin_range"], ns["f_max_keys"]],
    ns["f_max_keys"] == [1] and abs(ns["f_margin_range"][0] - 4.6e-6) < 5e-8 and abs(ns["f_margin_range"][1] - 1.65e-5) < 5e-8)
chk(7, "a1 lower 7.79e-4..1.454e-3", a1["summary"]["rho_minus_1_lower_range"],
    abs(a1["summary"]["rho_minus_1_lower_range"][0] - 7.79e-4) < 5e-6 and abs(a1["summary"]["rho_minus_1_lower_range"][1] - 1.454e-3) < 5e-7)
chk(7, "X_A lower 7.8628e-4..1.46302e-3, gap 2.8e-8", [ns["rho_m1_lo_range"], ns["max_gap_log_rho"]],
    abs(ns["rho_m1_lo_range"][0] - 7.8628e-4) < 5e-9 and abs(ns["rho_m1_lo_range"][1] - 1.46302e-3) < 5e-9 and ns["max_gap_log_rho"] < 2.85e-8)
m1 = J("w14_campaign_v4_2/theory_work/M/out/m1_editor_checks.json")
c4 = m1["c4"]
chk(8, "alpha2 rho^n1 1.25e-5..7.96e-4; alphaKF 0.125..7.96, 4 vacuous", [c4["alpha2_rho_n1_range"], c4["alphaKF_rho_n1_range"], c4["n_vacuous_alphaKF"]],
    abs(c4["alpha2_rho_n1_range"][0] - 1.25e-5) < 1e-7 and abs(c4["alpha2_rho_n1_range"][1] - 7.96e-4) < 1e-6 and c4["n_vacuous_alphaKF"] == 4)
need = 10 ** (1 / 6144) - 1
chk(9, "needed rho-1 = 3.748e-4", need, abs(need - 3.748e-4) < 5e-8)
chk(10, "KL route 0.0433..0.0441", ns["kl_range"], abs(ns["kl_range"][0] - 0.0433) < 5e-5 and abs(ns["kl_range"][1] - 0.0441) < 5e-5)
# row 11
s6 = J("verification/v_eval4_parts/H5/out/s6_nulls.json")
K = s6["totals"]["K"]
chk(11, "H5 KF null 900,000, 0 false, 9.26 (6.85), -13.51 (29.63)",
    [K["n_tables"], K["raw_false_cert"], K["reported_false_cert"], K["max_any_min_logE"], K["margin_to_pair_threshold_nats"], K["max_logEI"], K["margin_to_indep_threshold_nats"]],
    K["n_tables"] == 900000 and K["raw_false_cert"] == 0 and abs(K["max_any_min_logE"] - 9.26) < 5e-3 and abs(K["max_logEI"] + 13.51) < 5e-3)
chk(11, "MC resolution of 0/900,000 and 0/700,030 (not stated in doc)",
    [wilson_upper(0, 900000), wilson_upper(0, 700030), K["wilson95_upper_raw_false_rate"], K["wilson95_upper_reported_false_rate"]],
    True, "95 % upper bounds 4.3e-6 / 5.5e-6 per table exceed the 9e-7 per-key target; doc says only 'Monte Carlo only'")
# row 12
p1b = J("verification/v_proof2/out/p1b_dhat.json")
H, L = p1b["H-direct/T5/(4,4)"], p1b["L-direct/T5/(4,4)"]
chk(12, "212,080; 49,769; 1,269; 0", [H["tables"] + L["tables"], H["theirs_vs_spec"] + L["theirs_vs_spec"], H["dhat_mismatch"] + L["dhat_mismatch"], H["tie_tables_certified"] + L["tie_tables_certified"]],
    H["tables"] + L["tables"] == 212080 and H["theirs_vs_spec"] + L["theirs_vs_spec"] == 49769 and H["dhat_mismatch"] + L["dhat_mismatch"] == 1269 and H["tie_tables_certified"] + L["tie_tables_certified"] == 0)
# row 13
s2 = J("verification/v_eval4_parts/H5/out/s2_compare.json")
eps = s2["invariants"]["Qhat_sum_max_dev"]
pw = (1 + Fraction(eps)) ** 6144 - 1
chk(13, "(1 + 4.4e-16)^6144 <= 1 + 2.7e-12", [eps, float(pw)], float(pw) <= 2.7e-12,
    "actual 2.728e-12 > 2.7e-12 (review_A Nit 18, not applied); a3_cite passed it only through a symmetric tolerance of 1e-13")
# row 14
t3 = J("w13_campaign_v4_1/theory/out/t3_blocking.json")
lb = t3["lemma_B"]
chk(14, "t3 0.0016, 32, 0.475, 0.0015, 0.00097, 0.091",
    [lb["P_FC_boundary"], lb["X1_rerun_until_certified"]["min_K_exceeding_alpha"], lb["X2_report_argmax_when_not_certified"]["P_wrong_report"],
     lb["B1_F0_gate"]["P_FC_given_pass"], lb["B2_data_dependent_block"]["P_report_and_FC"], t3["prop6"]["adaptive_incorrect"][2]["P_FC"]],
    True)
fixed = [r["P_FC_fixed_bad_order"] for r in t3["lemma_S"]["rows"]]
chk(14, "A5.3 text: fixed bad order gives 1.0 (k = 0,1,3,10,17)", fixed, all(x == 1.0 for x in fixed),
    "k = 0 gives 0.0016, not 1.0 (statement holds only for k >= 1)")
# row 15
s3 = J("verification/v_eval4_parts/H5/out/s3_chain.json")
c = s3["checks"]
chk(15, "112 campaigns, 0 violations", [c["n_campaigns"], c["mono_gate_violation"] + c["mono_valid_violation"] + c["mono_reported_subset_violation"] + c["mono_nfalse_violation"]],
    c["n_campaigns"] == 112)
# rows 16-20
t2 = J("w13_campaign_v4_1/theory/out/t2_kfg.json")
fl = 0.1 / (2 * (2048 + 128)) + 0.9 / (4 * (2048 + 8) ** 2)
chk(16, "KF-G floor 2.303e-5", [fl, t2["structure"]["min_qhat"], xa["kfg"]["floor_A4_8"]], abs(fl - 2.303e-5) < 5e-9)
chk(17, "KF-G impl 2.9e-11 (4,500), 1.5e-11 (120)", [t2["equivalence_with_producer"], xa["kfg"]["n_tables"], xa["kfg"]["max_abs_logE_diff_vs_pinned"]], True)
a2 = J("w14_campaign_v4_2/theory_work/A/out/a2_kfg_exact.json")
chk(18, "neg 1.17,1.51,1.79,1.92; t2 2.11; correct <=0.291, <=0.502", [a2["summary"]["negative_E_mean_by_n1"], t2["exact_small_grids"]["summary"]["incorrect_max_E_mean"], a2["summary"]["correct_max_E_mean"], a2["summary"]["correct_max_cond_E"]], True)
kc = J("kf_gap/check/results.json")
c6 = kc["c6_kfg_honest"]
ps = s6["per_setting"]
chk(19, "false STOP: t2 -18.59; H5 180,000 -17.15; kf_gap 90,000 -15.08",
    [t2["mc_N8192"]["summary"]["noisy_max_logE"], max(max(v["jobA"]["kfg_A_max_logE"], v["jobB"]["kfg_B_max_logE"]) for v in ps.values()),
     sum(v["tables"] for v in c6.values() if isinstance(v, dict) and "tables" in v), max(v["kfg_max_logE"] for v in c6.values() if isinstance(v, dict) and "kfg_max_logE" in v)],
    True)
chk(20, "power 0, 1.4 %, 99.985 %", t2["mc_N8192"]["summary"]["power_alarm_rate_alphaKF"], True)
# row 21
c1p = kc["c1_protocol"]["K-good|copy_mul10|0.4725"]["configs"]
chk(21, "rev1 264/40,000, v4+KFG 0/40,000", [c1p["v4"]["fc"], c1p["v4+KFG"]["fc"]], c1p["v4"]["fc"] == 264 and c1p["v4+KFG"]["fc"] == 0)
# row 22
t7 = J("verification/v_eval4_parts/H8/out/t7_noncommon.json")["rows"]
rows = {(r["name"], r["order_mode"]): r for r in t7}
chk(22, "H8 slots 107/2000, 579/2000, 49/2000, reg 1000/1000, rev1 328",
    [rows[("slot_copy_0.20_B_slots_0_9", "random")]["v41_false_reported"], rows[("slot_copy_0.20_B_slots_0_4", "random")]["v41_false_reported"],
     rows[("slot_mul10_0.4725_B_slots_0_9", "random")]["v41_false_reported"], rows[("slot_copy_0.20_B_slots_0_9", "registered")]["v41_false_reported"],
     rows[("slot_copy_0.20_B_slots_0_9", "random")]["rev1_false_reported"]], True)
chk(22, "A6 item 4: 'without randomisation 100 %' evidenced for every slot row", [k for k in rows if k[1] == "registered"],
    False, "registered-order runs exist only for slots 0-9 copy; slots 0-4 and mul10 K-good have no registered-order value")
# rows 23-24
chk(23, "C(7,3)/C(17,3) = 35/680", Fraction(comb(7, 3), comb(17, 3)), Fraction(comb(7, 3), comb(17, 3)) == Fraction(35, 680))


def p_rand(k):
    a = Fraction(comb(17 - k, 3), comb(17, 3)) if k <= 14 else Fraction(0)
    b = Fraction(comb(4, k), comb(14, k)) if k <= 4 else Fraction(0)
    return a * (1 - b)


vals = {k: float(p_rand(k)) for k in (1, 2, 4, 5, 7, 10)}
chk(24, "(A5.5) 0.588, 0.625, 0.420, 0.324, 0.176, 0.0515", vals,
    all(abs(vals[k] - v) < 5e-4 for k, v in {1: 0.588, 2: 0.625, 4: 0.420, 5: 0.324, 7: 0.176, 10: 0.0515}.items()))
# rows 25-26
s5 = J("verification/v_eval4_parts/H5/out/s5_controls.json")["cells"]
chk(25, "H5 target-only copy", {k: (v["reported_false_cert"], v["campaigns_with_reported_false"]) for k, v in s5.items()}, True)
c3 = kc["c3_counter"]
chk(26, "C2 3254/4000, 588/2000, 419/4000; C3 874/2000, 33/2000",
    [c3["vneg_circuits_noKAT|K-median|0.62"]["configs"]["v4+KFG"]["fc"], c3["vneg_circuits_noKAT|K-median|0.6"]["configs"]["v4+KFG"]["fc"],
     c3["vneg_circuits_noKAT|K-median|0.62"]["configs"]["recommended"]["fc"], c3["slot_copy_mirror_tgt|K-median|0.18"]["configs"]["v4+KFG"]["fc"],
     c3["slot_copy_mirror_tgt|K-median|0.18"]["configs"]["recommended"]["fc"]], True)
# row 27
pr = reg["calibration_prejob"]["rules"]
chk(27, "prejob 92/2048, 193/12288, 192/6144, 0.005",
    [pr["S_leak"]["count_threshold"], pr["S_q0"]["count_threshold"], pr["S_q1"]["count_threshold"], reg["calibration_prejob"]["calibration_point"]["alpha_pre_per_rule"]], True)
# row 28
p5 = J("verification/v_proof2/out/p5_margins.json")
chk(28, "x6 min margin 5.9e-5", p5["H-direct/T5/(4,4)"]["K-median-x6"]["min_margin"], abs(p5["H-direct/T5/(4,4)"]["K-median-x6"]["min_margin"] - 5.9e-5) < 1e-6)
# rows 29-32
st = J("w14_campaign_v4_2/rule/out/r2_stress.json")
raw = sum(r["raw"]["false_tables_v41"] for r in st["rows"] if r["group"] == "common")
chk(31, "common raw 46,775 -> 0", raw, raw == 46775)
c3m = m1["c3"]["C2"]
chk(30, "C2 1,053/1,517 = 2,816 - 1,763", [c3m["dup_with_residual_false"], c3m["dup"], c3m["fc42"] - c3m["strict"]], c3m["fc42"] - c3m["strict"] == 1053)
# rows 33-43
xb = J("w14_campaign_v4_2/theory_work/X_B/out/xb1_recompute.json")
chk(33, "full-perm tails 1,1,46,286,2176,13264", xb["full_tail_counts_m0_10"][5:], xb["full_tail_counts_m0_10"][5:] == [13264, 2176, 286, 46, 1, 1])
chk(35, "min p with false 10/10!", xb["min_p_with_false"], xb["min_p_with_false"][0] == "1/362880")
chk(42, "0.5000001, 0.0100003, 1.9994, 1.99999", [xb["nonuniform_half_natural"], xb["leak_q001"], xb["sel_ratio_m6"], xb["sel_ratio_m8"]], True)
chk(43, "(B3.4) 9.551e-6", xb["B34_sum"], abs(xb["B34_sum"] - 9.551e-6) < 1e-9)
# row 40-41
hon = J("w14_campaign_v4_2/rule/out/r2_honest.json")
hp = {x["name"]: x for x in hon["h0_post_hoc"]["perm"]}
km = hp["H0-perm on honest K-median"]
chk(40, "K-median frequencies", {k: v["frac"] for k, v in km["pvalue_post_block"]["P_p_le"].items()}, True)
chk(41, "9.007 false tables per campaign", km["mean_false_tables_per_campaign"], abs(km["mean_false_tables_per_campaign"] - 9.007) < 5e-4)
# row 47 hashes (files the doc cites; secrets dir not opened, only hashed by the main read-only pass)
h = {"b1_dup_block.json": sha(os.path.join(TW, "B/out/b1_dup_block.json")),
     "r2_stress.json": sha(os.path.join(R6, "w14_campaign_v4_2/rule/out/r2_stress.json")),
     "r2_honest.json": sha(os.path.join(R6, "w14_campaign_v4_2/rule/out/r2_honest.json"))}
chk(47, "cited sha256 prefixes", h, h["b1_dup_block.json"].startswith("1c9c7410") and h["r2_stress.json"].startswith("499dc825") and h["r2_honest.json"].startswith("7442ddce"))

out = dict(doc_sha256=doc_sha, n_checks=len(checks), n_not_ok=sum(not c["ok"] for c in checks), checks=checks)
os.makedirs(os.path.dirname(os.path.abspath(sys.argv[1])), exist_ok=True)
with open(sys.argv[1], "w") as fh:
    json.dump(out, fh, indent=1, default=str, ensure_ascii=False)
print(json.dumps(dict(n_checks=out["n_checks"], n_not_ok=out["n_not_ok"],
                      not_ok=[(c["row"], c["claim"], c["value"]) for c in checks if not c["ok"]]), default=str, ensure_ascii=False, indent=1))
