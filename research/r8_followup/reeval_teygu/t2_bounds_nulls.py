"""T2: what can be decided from TEYGU's published Exp-1 summary (no raw counts are published).

usage: python -I t2_bounds_nulls.py <LIVE_QPU_RESULTS.json> <out.json> [mc_reps]

Sections
  A. exact, distribution-free null pass rates of the published 6/6 criterion
     (permutation null; circuit-independent i.i.d. null)
  B. Monte-Carlo pass rates of TEYGU's per-circuit criterion under concrete noise-only laws
     (uniform over 128 outcomes; biased independent bit flips)
  C. rigorous summary-only upper bound on a rule-S pairwise e-value built from TEYGU's own
     template statistic (LP over cell counts consistent with the published margin)
  D. model-based reconstruction (INTERPRETATION): depolarising fits to the published summary,
     implied shots needed for our certification standard, implied decoder accuracy.
"""
from __future__ import annotations

import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # our own directory only

import numpy as np
from scipy.optimize import linprog

import teygu_model as tm

SHOTS = 4096
LOG_1E7 = math.log(1e7)
LOG_5E6 = math.log(5e6)  # per-claim 1e-6 with 5 competitor keys: alpha1 = 2e-7


# ------------------------------------------------------------------ helpers
def cell_index_of_outcome():
    """For val in 0..127: (kept, cell index in CELLS15 or -1)."""
    idx = np.full(128, -1)
    kept = np.zeros(128, dtype=bool)
    for val in range(128):
        u, v, st = val & 3, (val >> 2) & 3, (val >> 4) & 7
        if st < 7:
            kept[val] = True
            if not (u == 0 and v == 0):
                idx[val] = tm.CELLS15.index((u, v))
    return kept, idx


def outcome_law_to_filtered_counts_mc(p128, reps, rng, F, chunk=40000):
    """Simulate TEYGU's filter + decoder on reps x 4096 shots from law p128; return P(decoded=d)."""
    kept, idx = cell_index_of_outcome()
    M = np.zeros((128, 15))
    for val in range(128):
        if idx[val] >= 0:
            M[val, idx[val]] = 1.0
    tally = np.zeros(6)
    done = 0
    while done < reps:
        r = min(chunk, reps - done)
        c = rng.multinomial(SHOTS, p128, size=r).astype(float)
        dec = tm.decode_counts(c @ M, F)
        tally += np.bincount(dec - 1, minlength=6)
        done += r
    return tally / reps


def lp_upper_bound(F, d, margin_hi, n_hi, thetas):
    """Max over runner-up i != d and theta of max_c sum_x c_x log(1+theta y_x)
    s.t. sum_x c_x y_x <= n_hi*margin_hi/b (covers every n_f <= n_hi), sum c <= n_hi, c >= 0.
    y_x = (f_d - f_i)(x)/b_di on the 15 cells (cell (0,0) has y = 0 and contributes 0).
    Returns dict per i and the overall max (nats)."""
    out = {}
    for i in tm.KEYS:
        if i == d:
            continue
        diff = F[:, d - 1] - F[:, i - 1]
        b = float(np.max(-diff))  # b_di = max_x (f_i - f_d)
        y = diff / b
        best = -np.inf
        best_theta = None
        # realised sum S = n_f * margin / b ; worst case over n_f <= n_hi -> largest S
        S = n_hi * margin_hi / b
        for th in thetas:
            g = np.log1p(th * y)
            # maximise g.c  s.t. y.c = S, 1.c <= n_hi, c >= 0
            # relaxation y.c <= S covers every realised sum S' <= S_max (n_f <= n_hi, margin <= m_hi)
            res = linprog(-g, A_ub=np.vstack([np.ones((1, 15)), y.reshape(1, -1)]), b_ub=[n_hi, S],
                          bounds=[(0, None)] * 15, method="highs")
            if res.status == 0:
                val = -res.fun
                if val > best:
                    best, best_theta = val, float(th)
        out[i] = {"b_di": b, "S_max": S, "max_log_e": best, "theta": best_theta}
    overall = max(v["max_log_e"] for v in out.values())
    return out, overall


def filtered_from_uv16(P16):
    q = np.array([P16[u, v] for (u, v) in tm.CELLS15])
    return q / q.sum()


def double_centre(f44):
    return f44 - f44.mean(axis=1, keepdims=True) - f44.mean(axis=0, keepdims=True) + f44.mean()


def pair_growth(stat16, law16, d, thetas):
    """min over i != d of max_theta E_law[log(1+theta Y_di)], Y_di = (s_d - s_i)/b_di on 16 cells."""
    rates = {}
    for i in tm.KEYS:
        if i == d:
            continue
        diff = (stat16[d] - stat16[i]).reshape(-1)
        b = float(np.max(-diff))
        y = diff / b
        r, th = tm.growth_rate(y, law16.reshape(-1), thetas)
        rates[i] = (r, th)
    i_min = min(rates, key=lambda k: rates[k][0])
    return rates[i_min][0], i_min, rates[i_min][1]


# ------------------------------------------------------------------ main
def main(res_path, out_path, reps):
    rng = np.random.default_rng(20261207)
    res = json.loads(open(res_path, encoding="utf-8").read())
    rows = res["exp1_live_q_only_ef13_blind"]["rows"]
    T = tm.teygu_templates()
    logt = tm.teygu_logtemplates(T)
    F = tm.f_matrix(logt)
    ideal = {d: tm.ideal_joint_law(d) for d in tm.KEYS}
    P16 = {d: ideal[d].sum(axis=2) for d in tm.KEYS}

    preds = [r["filtered_pred_d"] for r in rows]
    truth = [r["true_d"] for r in rows]
    n_correct = sum(int(a == b) for a, b in zip(preds, truth))
    distinct = len(set(preds)) == 6

    # ---------------- A. exact distribution-free nulls
    # permutation null: assignment of the six output tables to the six keys is exchangeable
    from math import comb, factorial

    def derangements(n):
        return round(factorial(n) * sum((-1) ** k / factorial(k) for k in range(n + 1)))

    fixed_point_pmf = {k: comb(6, k) * derangements(6 - k) / factorial(6) for k in range(7)}
    p_perm_6of6 = fixed_point_pmf[6] if distinct else 0.0
    A = {
        "observed_correct": n_correct,
        "predictions_distinct": distinct,
        "permutation_null_P_6of6": p_perm_6of6,
        "permutation_null_fixed_point_pmf": fixed_point_pmf,
        "iid_circuit_independent_null_sup_P_6of6": 6.0 ** -6,
        "iid_null_proof": "P(6/6) = prod_d pi(d) <= (1/6)^6 by AM-GM, pi = law of the decoded key under any fixed circuit-independent output law",
        "permutation_null_per_key_P": 1.0 / 6.0,
        "per_claim_target": 1e-6,
    }

    # ---------------- B. Monte-Carlo noise-only laws
    kept, idx = cell_index_of_outcome()
    laws = {}
    laws["uniform_128"] = np.full(128, 1 / 128)
    for p1 in (0.2, 0.35):
        p = np.zeros(128)
        for val in range(128):
            k = bin(val).count("1")
            p[val] = (p1 ** k) * ((1 - p1) ** (7 - k))
        laws[f"iid_bitflip_p1_{p1}"] = p
    B = {}
    for name, p in laws.items():
        pi = outcome_law_to_filtered_counts_mc(p, reps, rng, F)
        per_circuit = {str(r["blind_idx"]): float(pi[r["true_d"] - 1]) for r in rows}
        B[name] = {
            "P_decoded_key": {str(d): float(pi[d - 1]) for d in tm.KEYS},
            "per_circuit_pass_prob": per_circuit,
            "P_6of6": float(np.prod(pi)),
            "expected_correct_of_6": float(sum(per_circuit.values())),
            "reps": reps,
        }
    # deterministic expected score under uniform 15-cell data (which key a flat law favours)
    B["uniform_expected_score_by_key"] = {str(d): float(F[:, d - 1].mean()) for d in tm.KEYS}

    # ---------------- C. rigorous summary-only bound for a rule-S-style e-value with TEYGU's f
    C = {"thresholds": {"log_1e7_alpha1_1e-7": LOG_1E7, "log_5e6_alpha1_2e-7": LOG_5E6}, "rows": []}
    thetas_fine = np.concatenate([tm.THETA_GRID, np.linspace(0.96, 0.999, 8)])
    for r in rows:
        forb = r["forbidden_111_filtered_pct"]
        n_hi = math.floor(SHOTS * (1 - (forb - 0.005) / 100.0))
        m_hi = r["ml_margin_top1_vs_top2"] + 5e-6
        per_i, overall = lp_upper_bound(F, r["true_d"], m_hi, n_hi, thetas_fine)
        C["rows"].append({
            "blind_idx": r["blind_idx"], "true_d": r["true_d"], "n_kept_upper": n_hi,
            "margin_reported": r["ml_margin_top1_vs_top2"],
            "template_LLR_upper_nats_not_an_e_value": n_hi * m_hi,
            "rule_s_pair_bound_by_runner_up": per_i,
            "rule_s_min_pair_log_e_upper": overall,
            "below_log_1e7": overall < LOG_1E7,
            "below_log_5e6": overall < LOG_5E6,
        })

    # ---------------- D. model-based reconstruction (INTERPRETATION)
    D = {"note": "interpretation: depolarising models fitted to published summary numbers; hardware noise is not known to follow them", "rows": []}
    thetas = tm.THETA_GRID
    cells_dec = {}
    for ci in range(15):
        cells_dec.setdefault(int(np.argmax(F[ci])) + 1, []).append(ci)
    # statistics on 16 cells for rule-S-style tests
    f16_teygu = {d: logt[d].copy() for d in tm.KEYS}  # f(0,0) identical across keys
    f16_dc = {d: double_centre(np.log(0.5 * P16[d] + 0.5 / 16)) for d in tm.KEYS}

    def model_law16(d, mu):
        return (1 - mu) * P16[d] + mu / 16.0

    def margin_and_ss(q15, d):
        sc = q15 @ F
        diffs = {j: float(sc[d - 1] - sc[j - 1]) for j in tm.KEYS if j != d}
        jmin = min(diffs, key=diffs.get)
        ss = float(sum(q15[ci] for ci in cells_dec.get(d, [])))
        return diffs[jmin], jmin, ss

    def fit_mu(target, fn):
        lo, hi = 0.0, 1.0
        flo, fhi = fn(lo) - target, fn(hi) - target
        if flo < 0:
            return 0.0, "target above ideal value"
        if fhi > 0:
            return 1.0, "target below fully-depolarised value"
        for _ in range(80):
            mid = 0.5 * (lo + hi)
            if fn(mid) - target > 0:
                lo = mid
            else:
                hi = mid
        return 0.5 * (lo + hi), "ok"

    for r in rows:
        d = r["true_d"]
        forb = r["forbidden_111_filtered_pct"] / 100.0
        n_kept = SHOTS * (1 - forb)
        # model A: global depolarising over 128 outcomes, lambda from the |111> fraction
        lamA = min(1.0, 8 * forb)
        lawA = (1 - lamA) * ideal[d] + lamA / 128.0
        qA = tm.filtered_uv_law(lawA)
        mA, jA, ssA = margin_and_ss(qA, d)
        # model B: (u,v)-depolarising with strength mu; fit mu to the reported margin
        fn_margin = lambda mu: margin_and_ss(filtered_from_uv16(model_law16(d, mu)), d)[0]
        muB, flagB = fit_mu(r["ml_margin_top1_vs_top2"], fn_margin)
        lawB = model_law16(d, muB)
        qB = filtered_from_uv16(lawB)
        mB, jB, ssB = margin_and_ss(qB, d)
        # sampling sd of the margin under model B (per-shot sd of f_d - f_jB, n_f shots)
        diffB = F[:, d - 1] - F[:, jB - 1]
        sdB = float(np.sqrt(qB @ diffB ** 2 - (qB @ diffB) ** 2))
        n_f = n_kept * (1 - lawB[0, 0])
        se_margin = sdB / math.sqrt(n_f)
        mu_lo, _ = fit_mu(r["ml_margin_top1_vs_top2"] + 2 * se_margin, fn_margin)
        mu_hi, _ = fit_mu(max(r["ml_margin_top1_vs_top2"] - 2 * se_margin, -1.0), fn_margin)
        # mu implied by the single-shot hit rate (200 draws, binomial sd)
        ss_rep = r["single_shot_hit_rate_pct"] / 100.0
        fn_ss = lambda mu: margin_and_ss(filtered_from_uv16(model_law16(d, mu)), d)[2]
        if cells_dec.get(d):
            mu_ss, flag_ss = fit_mu(ss_rep, fn_ss)
        else:
            mu_ss, flag_ss = None, "no cell decodes to this key: single-shot rate is 0 for every law"
        # rule-S-style needs under model B (kept shots carry the (u,v) law lawB)
        g_t, i_t, th_t = pair_growth(f16_teygu, lawB, d, thetas)
        g_dc, i_dc, th_dc = pair_growth(f16_dc, lawB, d, thetas)
        I_uv = tm.mutual_information(lawB)
        need = lambda g: (LOG_1E7 / g) if g > 0 else float("inf")
        # decoder accuracy under model B at the observed n (Monte Carlo)
        p128 = np.zeros(128)
        for val in range(128):
            u, v, st = val & 3, (val >> 2) & 3, (val >> 4) & 7
            p128[val] = lawB[u, v] * ((1 - forb) / 7 if st < 7 else forb)
        piB = outcome_law_to_filtered_counts_mc(p128, max(2000, reps // 20), rng, F)
        D["rows"].append({
            "blind_idx": r["blind_idx"], "true_d": d,
            "reported": {"forbidden_pct": r["forbidden_111_filtered_pct"], "single_shot_pct": r["single_shot_hit_rate_pct"],
                         "margin": r["ml_margin_top1_vs_top2"]},
            "modelA_global_depol": {"lambda_from_111": lamA, "pred_margin": mA, "pred_runner_up": jA, "pred_single_shot": ssA},
            "modelB_uv_depol": {"mu_fit_margin": muB, "fit_flag": flagB, "mu_2se_interval": [mu_lo, mu_hi],
                                "margin_se": se_margin, "runner_up": jB, "pred_single_shot": ssB,
                                "mu_from_single_shot": mu_ss, "single_shot_flag": flag_ss,
                                "single_shot_z_vs_modelB": ((ss_rep - ssB) / math.sqrt(ssB * (1 - ssB) / 200.0)) if 0 < ssB < 1 else None,
                                "single_shot_z_vs_modelA": ((ss_rep - ssA) / math.sqrt(ssA * (1 - ssA) / 200.0)) if 0 < ssA < 1 else None,
                                "P_decoder_correct_at_n": float(piB[d - 1])},
            "our_standard_under_modelB": {
                "teygu_stat_min_pair_growth_per_shot": g_t, "teygu_stat_weakest_pair": i_t,
                "teygu_stat_shots_needed_approx": need(g_t),
                "dc_ideal_stat_min_pair_growth_per_shot": g_dc, "dc_stat_weakest_pair": i_dc,
                "dc_stat_shots_needed_approx": need(g_dc),
                "I_uv_nats_per_shot": I_uv,
                "independence_shots_needed_lower_bound": need(I_uv),
                "kept_shots_available": n_kept,
            },
        })
    # ideal device (mu = 0) for reference
    D["ideal_device"] = {}
    for d in tm.KEYS:
        g_t, i_t, _ = pair_growth(f16_teygu, P16[d], d, thetas)
        g_dc, i_dc, _ = pair_growth(f16_dc, P16[d], d, thetas)
        D["ideal_device"][str(d)] = {"teygu_stat_shots_needed_approx": LOG_1E7 / g_t, "weakest_pair_teygu": i_t,
                                     "dc_stat_shots_needed_approx": LOG_1E7 / g_dc, "weakest_pair_dc": i_dc,
                                     "I_uv": tm.mutual_information(P16[d])}

    out = {"A_exact_nulls": A, "B_noise_only_mc": B, "C_summary_bound": C, "D_model_interpretation": D}
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2, default=str)

    # console summary
    print("A:", json.dumps({k: A[k] for k in ("observed_correct", "permutation_null_P_6of6", "iid_circuit_independent_null_sup_P_6of6")}))
    for name in laws:
        print("B", name, B[name]["P_decoded_key"], "P6/6=%.3e" % B[name]["P_6of6"], "E[correct]=%.3f" % B[name]["expected_correct_of_6"])
    print("B uniform expected score:", B["uniform_expected_score_by_key"])
    for c in C["rows"]:
        print("C d=%d n<=%d LLR<=%.2f ruleS_logE<=%.2f (<16.12: %s)" % (c["true_d"], c["n_kept_upper"], c["template_LLR_upper_nats_not_an_e_value"], c["rule_s_min_pair_log_e_upper"], c["below_log_1e7"]))
    for x in D["rows"]:
        a, b, s = x["modelA_global_depol"], x["modelB_uv_depol"], x["our_standard_under_modelB"]
        print("D d=%d A: lam=%.3f mA=%.4f ssA=%.3f | B: mu=%.3f [%.3f,%.3f] run=%d ss=%.3f mu_ss=%s Pc=%.3f | Nt=%.0f Ndc=%.0f NI>=%.0f" % (
            x["true_d"], a["lambda_from_111"], a["pred_margin"], a["pred_single_shot"], b["mu_fit_margin"], b["mu_2se_interval"][0], b["mu_2se_interval"][1],
            b["runner_up"], b["pred_single_shot"], b["mu_from_single_shot"], b["P_decoder_correct_at_n"],
            s["teygu_stat_shots_needed_approx"], s["dc_stat_shots_needed_approx"], s["independence_shots_needed_lower_bound"]))
    print("ideal device:", json.dumps(D["ideal_device"]))


if __name__ == "__main__":
    reps = int(sys.argv[3]) if len(sys.argv) > 3 else 200000
    main(sys.argv[1], sys.argv[2], reps)
