"""a3_cite.py -- PART A: every number the section text cites, read back from the stored outputs (file + key) or
recomputed.  Usage:  python -I -B a3_cite.py out/a3_cite.json
A check fails (exit code 1) if a stored value differs from the value written in the text by more than the stated
tolerance.  Read only; nothing outside this directory is written.  No sealed file is read.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import sys
from math import comb

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))


def P(*a):
    return os.path.join(ROOT, *a)


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        h.update(f.read())
    return h.hexdigest()


def load(p):
    with open(p) as f:
        return json.load(f)


def get(d, path):
    for k in path:
        d = d[k]
    return d


def wilson(k, n, z=1.959963984540054):
    ph = k / n
    den = 1 + z * z / n
    c = (ph + z * z / (2 * n)) / den
    h = z * math.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n)) / den
    return [c - h, c + h]


CHECKS = []


def chk(cid, file_rel, path, text_value, tol, value=None, note=""):
    if value is None:
        value = get(load(P(*file_rel.split("/"))), path)
    ok = abs(float(value) - float(text_value)) <= tol
    CHECKS.append(dict(id=cid, file=file_rel, key="/".join(map(str, path)), stored=value, text=text_value,
                       tol=tol, ok=bool(ok), note=note))


def arith(cid, expr, value, text_value, tol):
    ok = abs(value - text_value) <= tol
    CHECKS.append(dict(id=cid, file="(arithmetic)", key=expr, stored=value, text=text_value, tol=tol, ok=bool(ok)))


def main(out):
    T1 = "w13_campaign_v4_1/theory/out/t1_kf_law.json"
    T2 = "w13_campaign_v4_1/theory/out/t2_kfg.json"
    T3 = "w13_campaign_v4_1/theory/out/t3_blocking.json"
    A1 = "w14_campaign_v4_2/theory_work/A/out/a1_kf_law.json"
    A2 = "w14_campaign_v4_2/theory_work/A/out/a2_kfg_exact.json"
    H5N = "verification/v_eval4_parts/H5/out/s6_nulls.json"
    H5C = "verification/v_eval4_parts/H5/out/s5_controls.json"
    H8N = "verification/v_eval4_parts/H8/out/t7_noncommon.json"
    KC = "kf_gap/check/results.json"
    VP = "verification/v_proof2/out/p1b_dhat.json"
    REG = "w13_campaign_v4_1/campaign_v4_1.json"
    PRE = "w9_rules3/prereg_rule_s_v3.json"

    # ---- registration and prereg constants
    reg = load(P(*REG.split("/")))
    pre = load(P(*PRE.split("/")))
    chk("reg.N_T", REG, ["N_T"], 8192, 0)
    chk("reg.kfg.alpha", REG, ["kf_g", "alpha_KF"], 1e-3, 0)
    chk("reg.kfg.thr", REG, ["kf_g", "threshold_log_E"], 6.9078, 5e-5)
    chk("reg.per_key", REG, ["theory", "per_key_bound"], 9e-7, 0)
    chk("reg.campaign", REG, ["theory", "campaign_bound"], 9e-6, 0)
    chk("reg.og.z", REG, ["order_guard", "z"], 8.0, 0)
    chk("reg.og.frac", REG, ["order_guard", "frac"], 0.01, 0)
    chk("reg.capA", REG, ["jobs", 0, "max_execution_time_s"], 133, 0)
    chk("reg.capB", REG, ["jobs", 1, "max_execution_time_s"], 336, 0)
    nA, nB = len(reg["jobs"][0]["pubs"]), len(reg["jobs"][1]["pubs"])
    arith("reg.n_pubs_A", "len(jobs[0].pubs)", nA, 7, 0)
    arith("reg.n_pubs_B", "len(jobs[1].pubs)", nB, 17, 0)
    roles_B = [p["role"] for p in reg["jobs"][1]["pubs"]]
    arith("reg.B.targets", "count role=target in Job B", roles_B.count("target"), 10, 0)
    arith("reg.B.kat", "count role=kat in Job B", roles_B.count("kat"), 2, 0)
    arith("reg.B.kf", "count role=kf in Job B", roles_B.count("kf"), 1, 0)
    arith("reg.B.cal", "count role=cal in Job B", roles_B.count("cal"), 4, 0)
    arith("reg.second_attempt", "second_attempt.registered (0/1)", int(reg["second_attempt"]["registered"]), 0, 0)
    arith("reg.frames", "amendment.frames.enabled (0/1)", int(reg["amendment"]["frames"]["enabled"]), 0, 0)
    chk("pre.alpha1", PRE, ["rule", "alpha1"], 1e-7, 0)
    chk("pre.alpha2", PRE, ["rule", "alpha2"], 1e-7, 0)
    chk("pre.tie_tol", PRE, ["rule", "independence", "d0_key_selection", "tie_rel_tol"], 1e-9, 0)
    chk("pre.split.num", PRE, ["rule", "independence", "split", "num"], 2, 0)
    chk("pre.split.den", PRE, ["rule", "independence", "split", "den"], 8, 0)
    chk("pre.eta_iters", PRE, ["rule", "independence", "eta_solver", "iters"], 40, 0)
    chk("pre.theta.K", PRE, ["rule", "theta_grid", "K"], 12, 0)
    arith("ln1e7", "ln(1e7)", math.log(1e7), 16.118, 5e-4)
    arith("ln1e3", "ln(1e3)", math.log(1e3), 6.908, 5e-4)
    arith("b", "max(1e-7, 9e-7)", max(1e-7, 9 * 1e-7), 9e-7, 1e-18)
    arith("campaign", "10 * 9e-7", 10 * 9e-7, 9e-6, 1e-18)
    arith("n0", "8192 * 2/8", 8192 * 2 // 8, 2048, 0)

    # ---- (A1) KF law
    chk("t1.pv0", T1, ["ideal_delivered_KF", "p_v0"], 0.4066, 5e-5)
    chk("t1.pv1", T1, ["ideal_delivered_KF", "p_v1"], 0.4066, 5e-5)
    chk("t1.tvd", T1, ["ideal_delivered_KF", "tvd_to_KF0_point_mass"], 0.593, 5e-4)
    chk("a1.pv0", A1, ["ideal", "p_v0"], 0.4066, 5e-5)
    chk("a1.closed", A1, ["ideal", "p_v0_closed_1_over_256sin2"], 0.4066, 5e-5)
    chk("a1.tvd", A1, ["ideal", "tvd_to_KF0_point_mass"], 0.5934, 5e-5)
    chk("a1.semi", A1, ["ideal", "max_diff_closed_vs_semiclassical_b"], 0.0, 1e-14)
    chk("a1.text", A1, ["ideal", "max_diff_closed_vs_textbook_b"], 0.0, 1e-14)
    chk("t1.mi.lo", T1, ["summary", "KF_mi_range", 0], 5.8e-7, 5e-9)
    chk("t1.mi.hi", T1, ["summary", "KF_mi_range", 1], 2.2e-6, 5e-8)
    chk("t1.rho.lo", T1, ["summary", "KF_rho_opt_minus_1_range", 0], 7.9e-4, 5e-6)
    chk("t1.rho.hi", T1, ["summary", "KF_rho_opt_minus_1_range", 1], 1.46e-3, 5e-6)
    chk("t1.need", T1, ["summary", "rho_minus_1_needed_for_factor_10"], 3.75e-4, 5e-7)
    chk("t1.factor.lo", T1, ["summary", "KF_min_log10_factor"], 2.10, 5e-3)
    chk("a1.rho.lower.lo", A1, ["summary", "rho_minus_1_lower_range", 0], 7.8e-4, 5e-6)
    chk("a1.rho.lower.hi", A1, ["summary", "rho_minus_1_lower_range", 1], 1.45e-3, 5e-6)
    chk("a1.bound.lo", A1, ["summary", "bound_alpha2_lower_range", 0], 1.2e-5, 5e-7)
    chk("a1.kl.hi", A1, ["summary", "kl_bound_range", 1], 0.044, 5e-4)
    chk("a1.margin.hi", A1, ["summary", "f_margin_raw_range", 1], 1.65e-5, 5e-8)
    chk("a1.vacKF", A1, ["summary", "n_settings_alphaKF_vacuous_by_lower"], 4, 0)
    t1n = load(P(*T1.split("/")))["noisy_KF"]
    b2 = [t1n[s]["markov_bound_alpha2"] for s in t1n]
    arith("t1.bound.alpha2.min", "min_s t1 markov_bound_alpha2", min(b2), 1.25e-5, 5e-7)
    arith("t1.bound.alpha2.max", "max_s t1 markov_bound_alpha2", max(b2), 7.96e-4, 5e-6)

    # ---- (A4) KF-G
    chk("t2.sum", T2, ["structure", "max_abs_sum_minus_1"], 5.6e-16, 1e-17)
    chk("t2.equiv", T2, ["equivalence_with_producer", "max_abs_diff_logE"], 2.9e-11, 1e-12)
    chk("t2.Emean", T2, ["exact_small_grids", "summary", "correct_max_E_mean"], 0.318, 5e-4)
    chk("t2.condE", T2, ["exact_small_grids", "summary", "correct_max_cond_E"], 0.499, 5e-4)
    chk("t2.incorrect", T2, ["exact_small_grids", "summary", "incorrect_max_E_mean"], 2.11, 5e-3)
    chk("t2.prodmax", T2, ["mc_N8192", "summary", "product_max_logE"], -17.63, 5e-3)
    chk("t2.noisymax", T2, ["mc_N8192", "summary", "noisy_max_logE"], -18.59, 5e-3)
    chk("t2.pow01", T2, ["mc_N8192", "summary", "power_alarm_rate_alphaKF", "KF K-median + copy eps=0.1"],
        0.014, 5e-4)
    chk("t2.pow02", T2, ["mc_N8192", "summary", "power_alarm_rate_alphaKF", "KF K-median + copy eps=0.2"],
        0.99985, 1e-6)
    chk("a2.Emean", A2, ["summary", "correct_max_E_mean"], 0.291, 5e-4)
    chk("a2.condE", A2, ["summary", "correct_max_cond_E"], 0.502, 5e-4)
    chk("a2.neg24", A2, ["summary", "negative_E_mean_by_n1", "24"], 1.92, 5e-3)
    h5 = load(P(*H5N.split("/")))
    kfgA = max(v["jobA"]["kfg_A_max_logE"] for v in h5["per_setting"].values())
    kfgB = max(v["jobB"]["kfg_B_max_logE"] for v in h5["per_setting"].values())
    arith("h5.kfg.max", "max over settings of kfg_A/B_max_logE (s6_nulls per_setting)", max(kfgA, kfgB), -17.15, 5e-3)
    nalarm = sum(v["jobA"]["stop_kfg"] + v["jobB"]["invalid_kfg"] for v in h5["per_setting"].values())
    arith("h5.kfg.alarms", "sum stop_kfg + invalid_kfg (s6_nulls per_setting)", nalarm, 0, 0)
    ncamp = sum(v["n_campaigns"] for v in h5["per_setting"].values())
    arith("h5.kfg.tables", "2 * sum n_campaigns", 2 * ncamp, 180000, 0)
    kc = load(P(*KC.split("/")))
    c6 = kc["c6_kfg_honest"]
    arith("kc.c6.alarms", "sum kfg_alarms (c6_kfg_honest)", sum(v["kfg_alarms"] for v in c6.values()
                                                                 if isinstance(v, dict) and "kfg_alarms" in v), 0, 0)
    arith("kc.c6.tables", "sum tables (c6_kfg_honest)", sum(v["tables"] for v in c6.values()
                                                             if isinstance(v, dict) and "tables" in v), 90000, 0)
    arith("kc.c6.max", "max kfg_max_logE (c6_kfg_honest)", max(v["kfg_max_logE"] for v in c6.values()
                                                                if isinstance(v, dict) and "kfg_max_logE" in v), -15.08, 5e-3)

    # ---- H5 nulls
    chk("h5.tables", H5N, ["grand", "n_target_tables"], 3600000, 0)
    chk("h5.fc", H5N, ["grand", "reported_false_cert"], 0, 0)
    chk("h5.raw", H5N, ["grand", "raw_false_cert"], 0, 0)
    chk("h5.K.maxwrong", H5N, ["totals", "K", "max_wrong_min_logE"], 9.26, 5e-3)
    chk("h5.K.maxEI", H5N, ["totals", "K", "max_logEI"], -13.51, 5e-3)

    # ---- (A3) toys
    chk("t3.B1", T3, ["lemma_B", "B1_F0_gate", "P_FC_given_pass"], 0.0015, 5e-5)
    chk("t3.X1", T3, ["lemma_B", "X1_rerun_until_certified", "min_K_exceeding_alpha"], 32, 0)
    chk("t3.X2", T3, ["lemma_B", "X2_report_argmax_when_not_certified", "P_wrong_report"], 0.475, 5e-4)
    chk("t3.adapt", T3, ["prop6", "adaptive_incorrect", 2, "P_FC"], 0.091, 5e-4)
    for i, k in enumerate([0, 1, 3, 10, 17]):
        row = load(P(*T3.split("/")))["lemma_S"]["rows"][i]
        arith(f"t3.slot.k{k}", f"P_FC_uniform_order <= bound (k = {k})", float(row["P_FC_uniform_order"] <= row["bound"]),
              1.0, 0)

    # ---- (A5) slot arithmetic
    arith("slot.k1", "1/17", 1 / 17, 0.0588, 5e-5)
    arith("slot.controls_avoid_10", "C(7,3)/C(17,3)", comb(7, 3) / comb(17, 3), 0.0515, 5e-5)
    arith("slot.controls_avoid_5", "C(12,3)/C(17,3)", comb(12, 3) / comb(17, 3), 0.324, 5e-4)
    arith("slot.some_target_k1", "1 - C(16,10)/C(17,10)", 1 - comb(16, 10) / comb(17, 10), 10 / 17, 1e-12)
    arith("slot.fact10", "1/10!", 1 / math.factorial(10), 2.7557e-7, 5e-11)

    # ---- (A6) not covered
    h5c = load(P(*H5C.split("/")))["cells"]
    for cell, rep, camp in [("K-median|C0.2", 539, 100), ("K-layered|C0.2", 900, 100), ("K-median|C0.3", 900, 100),
                            ("K-layered|C0.3", 900, 100), ("K-median|C0.1", 0, 0), ("K-median|Call0.3", 0, 0)]:
        arith(f"h5c.{cell}.rep", f"s5_controls cells[{cell}].reported_false_cert", h5c[cell]["reported_false_cert"], rep, 0)
        arith(f"h5c.{cell}.camp", f"s5_controls cells[{cell}].campaigns_with_reported_false",
              h5c[cell]["campaigns_with_reported_false"], camp, 0)
    h8 = {(r["name"], r.get("order_mode")): r for r in load(P(*H8N.split("/")))["rows"]}
    for nm, mode, k, T in [("POS_copy_0.20_targets_only", "random", 1000, 1000),
                           ("C2_vneg_0.62_circuits_key_not_2_3", "random", 1645, 2000),
                           ("slot_copy_0.20_B_slots_0_9", "random", 107, 2000),
                           ("slot_copy_0.20_B_slots_0_9", "registered", 1000, 1000),
                           ("slot_copy_0.20_B_slots_0_4", "random", 579, 2000),
                           ("slot_mul10_0.4725_B_slots_0_9", "random", 49, 2000)]:
        r = h8[(nm, mode)]
        arith(f"h8.{nm}.{mode}", f"t7_noncommon rows[name={nm}, order_mode={mode}].v41_false_reported",
              r["v41_false_reported"], k, 0)
        arith(f"h8.{nm}.{mode}.T", f"t7_noncommon rows[name={nm}, order_mode={mode}].T", r["T"], T, 0)
    arith("h8.slot09.rev1", "t7_noncommon rows[slot_copy_0.20_B_slots_0_9, random].rev1_false_reported",
          h8[("slot_copy_0.20_B_slots_0_9", "random")]["rev1_false_reported"], 328, 0)
    w2 = wilson(107, 2000)
    arith("h8.slot09.wilson.hi", "wilson(107,2000) upper", w2[1], 0.064, 5e-4)
    w = wilson(1645, 2000)
    arith("h8.C2.wilson.lo", "wilson(1645,2000) lower", w[0], 0.805, 5e-4)
    c3 = kc["c3_counter"]
    def fc(key, cfg):
        return c3[key]["configs"][cfg]["fc"], c3[key]["T"]
    for key, cfg, k, T in [("vneg_circuits_noKAT|K-median|0.62", "v4+KFG", 3254, 4000),
                           ("vneg_circuits_noKAT|K-median|0.62", "recommended", 419, 4000),
                           ("vneg_circuits_noKAT|K-median|0.6", "v4+KFG", 588, 2000),
                           ("vneg_circuits_noKAT|K-median|0.65", "v4+KFG", 2000, 2000),
                           ("slot_copy_mirror_tgt|K-median|0.18", "v4+KFG", 874, 2000),
                           ("slot_copy_mirror_tgt|K-median|0.18", "recommended", 33, 2000),
                           ("slot_copy_mirror_tgt|K-median|0.2", "v4+KFG", 2000, 2000),
                           ("copy_tgt_only|K-median|0.2", "v4+KFG", 2000, 2000),
                           ("copy_tgt_only|K-median|0.3", "v4+KFG", 2000, 2000)]:
        got = fc(key, cfg)
        arith(f"kc.{key}.{cfg}", f"check results.json c3_counter[{key}].configs[{cfg}].fc / T", got[0], k, 0)
        arith(f"kc.{key}.{cfg}.T", f"check results.json c3_counter[{key}].T", got[1], T, 0)
    c1 = kc["c1_protocol"]
    arith("kc.c1.kgood", "c1_protocol[K-good|copy_mul10|0.4725].configs.v4.fc", c1["K-good|copy_mul10|0.4725"]["configs"]["v4"]["fc"], 264, 0)
    arith("kc.c1.kgood.kfg", "c1_protocol[K-good|copy_mul10|0.4725].configs[v4+KFG].fc",
          c1["K-good|copy_mul10|0.4725"]["configs"]["v4+KFG"]["fc"], 0, 0)
    vp = load(P(*VP.split("/")))
    arith("vp.dhat", "p1b_dhat H + L dhat_mismatch", vp["H-direct/T5/(4,4)"]["dhat_mismatch"] + vp["L-direct/T5/(4,4)"]["dhat_mismatch"], 1269, 0)
    arith("vp.dhat.tables", "p1b_dhat H + L tables", vp["H-direct/T5/(4,4)"]["tables"] + vp["L-direct/T5/(4,4)"]["tables"], 212080, 0)
    arith("vp.dhat.cert", "p1b_dhat H + L cert_mismatch", vp["H-direct/T5/(4,4)"]["cert_mismatch"] + vp["L-direct/T5/(4,4)"]["cert_mismatch"], 0, 0)

    # ---- pre-job thresholds (registration) and margins (V-proof2)
    chk("pre.leak", REG, ["calibration_prejob", "rules", "S_leak", "count_threshold"], 92, 0)
    chk("pre.q0", REG, ["calibration_prejob", "rules", "S_q0", "count_threshold"], 193, 0)
    chk("pre.q1", REG, ["calibration_prejob", "rules", "S_q1", "count_threshold"], 192, 0)
    chk("pre.alpha", REG, ["calibration_prejob", "calibration_point", "alpha_pre_per_rule"], 0.005, 0)
    chk("pre.pL", REG, ["calibration_prejob", "calibration_point", "corner", "pL_cz"], 1e-3, 0)
    VM = "verification/v_proof2/out/p5_margins.json"
    chk("vp.x6", VM, ["H-direct/T5/(4,4)", "K-median-x6", "min_margin"], 5.9e-5, 1e-6)
    chk("vp.x6.neg", VM, ["H-direct/T5/(4,4)", "K-median-x6", "negative_keys"], 0, 0)
    chk("vp.kf.top.slow", VM, ["KF_laws_H_statistic", "KF|K-slow", "f_top_margin"], 1.65e-5, 5e-8)
    S5B = "w6_rigorous/out/s5b_margins.json"
    s5b = {r["f"]: r for r in load(P(*S5B.split("/")))["designs"]["L-direct/T5/(4,4)"]}
    arith("s5b.x4.neg", "s5b L-direct f=4 frozen.n_keys_negative", s5b[4.0]["frozen"]["n_keys_negative"], 5, 0)
    arith("s5b.x4.mi.lo", "s5b L-direct f=4 MI_min", s5b[4.0]["MI_min"], 3.6e-6, 5e-8)
    arith("s5b.x4.mi.hi", "s5b L-direct f=4 MI_max", s5b[4.0]["MI_max"], 1.32e-4, 5e-7)
    arith("s5b.x6.neg", "s5b L-direct f=6 frozen.n_keys_negative", s5b[6.0]["frozen"]["n_keys_negative"], 8, 0)
    arith("s5b.x6.mi.lo", "s5b L-direct f=6 MI_min", s5b[6.0]["MI_min"], 6.7e-8, 5e-10)
    arith("s5b.x6.mi.hi", "s5b L-direct f=6 MI_max", s5b[6.0]["MI_max"], 4.9e-6, 5e-8)
    shas_extra0 = [S5B]
    h5s2 = "verification/v_eval4_parts/H5/out/s2_compare.json"
    inv = load(P(*h5s2.split("/")))["invariants"]
    arith("h5.qhat.sumdev", "s2_compare invariants.Qhat_sum_max_dev", inv["Qhat_sum_max_dev"], 4.4e-16, 1e-17)
    arith("h5.qhat.factor", "(1 + 4.44e-16)^6144 - 1", (1 + inv["Qhat_sum_max_dev"]) ** 6144 - 1, 2.7e-12, 1e-13)
    h5s3 = load(P(*"verification/v_eval4_parts/H5/out/s3_chain.json".split("/")))["checks"]
    arith("h5.chain.n", "s3_chain checks.n_campaigns", h5s3["n_campaigns"], 112, 0)
    arith("h5.chain.viol", "s3_chain checks mono_* violations (sum)",
          sum(h5s3[k] for k in h5s3 if k.startswith("mono_")), 0, 0)
    shas_extra = [VM] + shas_extra0
    res_extra = load(P(*h5s2.split("/")))
    CHECKS.append(dict(id="h5.s2.keys", file=h5s2, key="top-level keys", stored=list(res_extra.keys())[:12],
                       text="(listed only)", tol=0, ok=True))

    shas = {f: sha(P(*f.split("/"))) for f in [T1, T2, T3, H5N, H5C, H8N, KC, VP, REG, PRE, A1, A2] + shas_extra}
    res = dict(n_checks=len(CHECKS), n_failed=sum(not c["ok"] for c in CHECKS), checks=CHECKS, input_sha256=shas)
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with open(out, "w") as f:
        json.dump(res, f, indent=1, default=str)
    for c in CHECKS:
        if not c["ok"]:
            print("FAIL", c["id"], c["stored"], c["text"])
    print("checks:", res["n_checks"], "failed:", res["n_failed"])
    return res["n_failed"]


if __name__ == "__main__":
    sys.exit(1 if main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "out", "a3_cite.json")) else 0)
