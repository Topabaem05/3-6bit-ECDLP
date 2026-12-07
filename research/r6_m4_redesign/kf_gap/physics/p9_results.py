"""p9_results.py -- assemble results.json of kf_gap/physics from out/*.json (no new simulation except the KF
conditional sticky statistic, read from the stored laws).  Per-key data are in key order only; no file IDs exist.
Run: python -I p9_results.py
"""
import glob
import json
import math
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
PY = "/Users/topamini/code/양자연구/.venv/bin/python"


def J(name):
    p = os.path.join(OUT, name)
    return json.load(open(p)) if os.path.exists(p) else None


MECHANISMS = [
    dict(id="M1", name="imperfect conditional reset after an assignment error (record wrong, state right)",
         record_map="control starts the next stage in |1>: next bit flipped (Z-type: H|1> = Z H|0>), later rz corrections "
                    "use the flipped record; couples u and v only at the a->b boundary (ca[3] -> cb[0]); the same error "
                    "flips ca[3] and cb[0] together (common-mode)",
         key_free="event yes; its effect deforms the key-dependent law", in_dmsim="yes (every symmetric e_ro error is of this type: pessimistic share)",
         seen_by_KF="no at a->b (b0 kick makes cb[0] a fair coin); yes inside u (consecutive 1s)", seen_by_KF0="yes",
         simulated="base, ro_asym"),
    dict(id="M2", name="T1 decay of |1> during t_meas + t_ff before the conditional X",
         record_map="failed reset only after outcome 1: v-LSB flip conditioned on u-MSB (u3 -> v0)",
         key_free="yes", in_dmsim="yes (idle relaxation after collapse)", seen_by_KF="no at a->b; yes inside u",
         seen_by_KF0="yes", simulated="base, K-slow"),
    dict(id="M3", name="measurement-induced state transitions, non-QND (record right, state flipped)",
         record_map="outcome-conditioned failed reset (q0 after 0, q1 after 1): u3-dependent v0 flip at a->b, "
                    "consecutive-bit coupling inside each register",
         key_free="yes", in_dmsim="no", seen_by_KF="no at a->b; yes inside u", seen_by_KF0="yes (one-sided)",
         simulated="nq_all, nq_ab, nq1_ab, nq0_ab"),
    dict(id="M4", name="leakage of the control to |2> (CZ-induced and measurement-induced)",
         record_map="|2> reads as 1 and the conditional X does not act: sticky 1s for ~T1/2; a leak in the a-register "
                    "gives u with trailing 1s AND v = 15 (cells on the key-1 diagonal ridge): the most copy-like "
                    "physical channel",
         key_free="yes", in_dmsim="no", seen_by_KF="yes (KF a-marginal is delta(u=0))", seen_by_KF0="yes",
         simulated="leak_cz_def, leak_cz_worst, leak_meas_worst"),
    dict(id="M5", name="classical feed-forward latency",
         record_map="IBM's controller waits for the result before branching (no missed branch); the cost is idling: "
                    "control T1 during the wait (= M2) and register dephasing (key-dependent visibility loss)",
         key_free="yes", in_dmsim="yes (t_ff idle; K-slow 2.0 us); latency of conditionals on OLD bits (t_if_old) = 0",
         seen_by_KF="M2 part: no", seen_by_KF0="M2 part: yes", simulated="base K-slow"),
    dict(id="M6", name="assignment correlations between consecutive measurements (resonator ring-down, classifier memory)",
         record_map="bit i+1 error correlated with bit i; across a->b the b0 oracle (60-74 CZ, ~5 us) separates the "
                    "two measurements, far longer than ring-down (~0.1-0.5 us): negligible u-v coupling; inside the "
                    "a-register (a0 -> a1 gap ~0.5-1 us) only within-u",
         key_free="yes", in_dmsim="no", seen_by_KF="within u only", seen_by_KF0="within u only",
         simulated="not simulated (argued negligible across a->b)"),
    dict(id="M7", name="register -> control readout crosstalk (control assignment error depends on its register neighbours)",
         record_map="record flip rate depends on the register state (key-dependent in b-stages); partial dephasing of "
                    "the neighbours",
         key_free="physics yes, induced pattern key-dependent", in_dmsim="no",
         seen_by_KF="no (register stays |0000>)", seen_by_KF0="no", simulated="xt"),
    dict(id="M8", name="control measurement -> spectator Stark Z phase (Govia et al. 2023)",
         record_map="coherent Z on register qubits at every MCM: key-dependent phase error",
         key_free="physics yes, effect key-dependent", in_dmsim="no", seen_by_KF="no (|0000> is a Z eigenstate)",
         seen_by_KF0="no", simulated="stark"),
    dict(id="M9", name="drift within a job (mixture of noise laws over shots)",
         record_map="mixture of near-product laws -> weak u-v dependence; violates the i.i.d. part of class (i)",
         key_free="yes", in_dmsim="no", seen_by_KF="in principle (weak)", seen_by_KF0="yes", simulated="drift (p2b)"),
    dict(id="M10", name="imperfect shot initialisation (residual excitation)",
         record_map="register starts away from O: R-variant a-blocks are unconstrained off the reachable domain -> "
                    "key-free admixture; control excitation flips ca[0]",
         key_free="yes", in_dmsim="no", seen_by_KF="control part only", seen_by_KF0="control part only",
         simulated="init"),
]

MAGNITUDES = [
    dict(component="MCM assignment error e_MCM (in-circuit)", range="1.08e-2 (kingston terminal readout median, R5 table "
         "2026-12-06) to 5e-2 (SPEC K-mcm5)", label="fact (calibration) / assumption (in-circuit)",
         source="R5 table; Hothem et al. 2025 (in-circuit MCM error 4-26x the calibration-based prediction, ibmq_algiers)"),
    dict(component="share of assignment errors with the state NOT following the record (f_sr)", range="0.3-1 (dmsim: 1)",
         label="estimate", source="physics argument: T1-during-readout errors leave state = record"),
    dict(component="T1 decay of |1> during t_meas + t_ff", range="0.45 % (1.2 us, K-median) - 1.35 % (3.6 us, K-slow); "
         "0.7 % for Eagle's 1.9 us", label="calculation", source="T1 = 265 us; Baeumer 2024b (1244 + 653 ns); "
         "IBM blog 2025-11-19 (feed-forward ~600 ns, measure_2 940 ns faster)"),
    dict(component="non-QND flips q0 / q1", range="plausible 0.1-1 % / 0.2-2 %; stress 3.3 % / 6.3 %", label="estimate",
         source="Rudinger et al. 2022 (post-measurement state fidelity 96.7 % / 93.7 %, transmon, delay >= 1000 ns)"),
    dict(component="conditional-X error", range="1.5 e1 = 3.75e-4", label="calculation (dmsim)", source="SPEC section 6"),
    dict(component="reset error after measure + conditional X (cross-check)", range="0.01 after TWO cycles (2021 device); "
         "single cycle ~1-3 %", label="literature / interpretation", source="Corcoles et al. 2021"),
    dict(component="control leakage per CZ from |1>_c (pL_cz)", range="plausible 1e-4 - 2e-3", label="estimate",
         source="Sung et al. 2021 (tunable-coupler CZ, non-IBM: 0.06 +- 0.07 % per CZ, web search 2026-12-07, not "
                "checked against the paper text); no Heron number found"),
    dict(component="control leakage per measurement (pL_meas)", range="plausible 1e-4 - 1e-3", label="estimate",
         source="no Heron number found"),
    dict(component="register -> control readout crosstalk kappa per excited neighbour", range="plausible <= 1e-3 - 3e-3",
         label="estimate", source="tunable couplers suppress static ZZ; no Heron number found"),
    dict(component="spectator Stark phase per MCM (no DD)", range="0.02-0.1 rad plausible, 0.2 rad stress", label="estimate",
         source="Govia et al. 2023 (coherent Z dominant, spectator errors up to ~1.4e-2)"),
    dict(component="residual excitation at shot start", range="0.5-2 %", label="estimate", source="no Heron number found"),
]


def kf_cond_v15(L):
    L = np.asarray(L, float).reshape(16, 16)
    rows = [8, 12, 14, 15]
    den = L[rows].sum()
    return float(L[rows, 15].sum() / den) if den > 0 else None


def main():
    res = dict(track="R6 / kf_gap / physics", date="2026-12-07",
               scope="E(F_7), r = 11, H-direct / T5 / (4,4), rule S v3 (frozen statistic), N_T = 8,192; simulation only; "
                     "all magnitudes are assumptions or estimates",
               labels=dict(fact="read from data / documents", calc="computed by our scripts", est="estimate (no direct "
                           "Heron measurement found)"),
               wiki_note="llm-wiki CLI (.venv missing) and Hindsight endpoint (connection refused) were unavailable; "
                         "work used local files, the collected literature and two web searches")
    res["selftest"] = J("p1_selftest.json")
    res["mechanisms"] = MECHANISMS
    res["magnitudes"] = MAGNITUDES
    p5 = J("p5_boundary.json")
    if p5:
        ce = {k: dict(target_key7=[round(x["P_ctrl_1"] + x["P_leaked"], 5) for x in v["target_key7"]],
                      KF0=[round(x["P_ctrl_1"] + x["P_leaked"], 5) for x in v["KF0"]])
              for k, v in p5["carry_eps_after_reset"].items()}
        res["carry_eps_per_boundary"] = dict(note="P(control not in |0>) right after each of the 8 conditional resets "
                                                  "(exact branch state, K-median unless named)", values=ce)
        res["control_cz"] = dict(a_register=p5["control_cz_a_register"], total=p5["control_cz_total"])
        res["leaked_mass"] = p5["leaked_mass"]
    # p2 summaries
    fams = {}
    for path in sorted(glob.glob(os.path.join(OUT, "p2_*.json"))):
        d = json.load(open(path))
        if "configs" not in d:
            continue
        lawsp = path.replace(".json", "_laws.npz")
        Z = np.load(lawsp) if os.path.exists(lawsp) else None
        rows = []
        for c in d["configs"]:
            s = c["summary"]
            row = dict(name=c["name"], setting=c["setting"], label=c["label"], **{k: s[k] for k in (
                "min_margin", "min_margin_key", "min_margin_competitor", "n_negative", "max_wrong_adv",
                "max_wrong_adv_true_key", "max_wrong_adv_wrong_key", "KAT2_margin", "KAT3_margin", "MI_target_min",
                "MI_target_max", "leaked_end_target_mean")},
                KF_MI=c["KF"]["MI"], KF_n1_MI=c["KF"]["n1_MI"], KF_TVD_product=c["KF"]["TVD_product"],
                KF_key_adv=c["KF"]["key_adv"], KF_key_adv_key=c["KF"]["key_adv_key"], KF_P_u_nonzero=c["KF"]["P_u_nonzero"],
                KF_sticky=c["KF"]["P_sticky_u_v15"], KF0_MI=c["KF0"]["MI"], KF0_n1_MI=c["KF0"]["n1_MI"],
                KF0_key_adv=c["KF0"]["key_adv"])
            if Z is not None and f"{c['name']}|KF" in Z:
                row["KF_P_v15_given_u_trailing1s"] = kf_cond_v15(Z[f"{c['name']}|KF"])
            rows.append(row)
        fams[d["family"]] = rows
    res["p2_mechanism_laws"] = fams
    ref = J("p2b_reference.json")
    if ref:
        res["p2b_reference"] = {k: [dict(name=c["name"], **c["summary"], KF_MI=c["KF"]["MI"], KF_n1_MI=c["KF"]["n1_MI"],
                                         KF_key_adv=c["KF"]["key_adv"], KF_key_adv_key=c["KF"]["key_adv_key"],
                                         KF0_MI=c["KF0"]["MI"]) for c in v] for k, v in ref.items()}
    # thresholds: first grid level with a negative class-(ii) margin
    thr = {}
    for fam, rows in fams.items():
        for prefix in ("leak_cz_def", "leak_cz_worst", "leak_meas_worst", "nq_all", "nq_ab", "nq1_ab", "nq0_ab", "xt",
                       "stark", "init", "ro_asym"):
            sel = [r for r in rows if r["name"].startswith(prefix + "|") and r["name"].count("|") == 1]
            if not sel:
                continue
            neg = [r["name"] for r in sel if r["n_negative"] > 0]
            thr[prefix] = dict(first_negative=neg[0] if neg else None, max_level_simulated=sel[-1]["name"],
                               min_margin_at_max=sel[-1]["min_margin"])
    if ref:
        neg = [c["name"] for c in ref["copy"] if c["summary"]["n_negative"] > 0]
        thr["copy"] = dict(first_negative=neg[0] if neg else None)
    res["class_ii_thresholds"] = thr
    # p3
    mc = {}
    for path in sorted(glob.glob(os.path.join(OUT, "p3_*.json"))):
        d = json.load(open(path))
        rows = []
        for c in d["configs"]:
            t = c["targets_in_key_order"]
            rows.append(dict(name=c["name"], T=d["T"], n_fc_total=sum(x["n_fc"] for x in t),
                             P_fc_max_key=max(x["P_fc"] for x in t),
                             fc_by_key_in_key_order=[x["n_fc"] for x in t], P_cc_by_key_in_key_order=[x["P_cc"] for x in t],
                             KAT2_pass=c["KAT"]["2"]["P_pass"] if "2" in c["KAT"] else c["KAT"][2]["P_pass"],
                             KAT3_pass=c["KAT"]["3"]["P_pass"] if "3" in c["KAT"] else c["KAT"][3]["P_pass"],
                             KF_alarm=c["KF"]["P_alarm"], KF_cert=c["KF"]["n_cert"], KF_cert_keys=c["KF"]["cert_keys"],
                             KF_indep_reject=c["KF"]["n_indep_reject"], KF_logEI_max=c["KF"]["logEI_max"],
                             KF0_alarm=c["KF0"]["P_alarm"], **c["composite"]))
        mc[d["group"]] = rows
    res["p3_gate_mc"] = mc
    p6 = J("p6_alarms.json")
    if p6:
        res["p6_proposed_kf_alarms"] = dict(
            note="PROPOSED blocking-only alarms, not in the frozen campaign: A1 = some key passes all 9 pair tests on KF; "
                 "A2 = #(u in {8,12,14,15}, v=15)/#(u in {8,12,14,15}) >= tau_leak (den >= 50)",
            N=p6["N"], T=p6["T"], tau_leak=p6["tau_leak"],
            laws=[{k: x[k] for k in ("name", "P_A1", "P_A2", "P_A1_or_A2", "r_expected", "r_q99")} for x in p6["laws"]])
    p4 = J("p4_calibration.json")
    if p4:
        res["p4_calibration"] = dict(costs=p4["costs"], power=p4["power"],
                                     signatures=dict(circuits=p4["circuits"], kf=p4["kf"]))
    res["commands"] = [
        f"cd {HERE}",
        f"{PY} -I p1_selftest.py                                  # simulator checks (~10 s)",
        f"OMP_NUM_THREADS=2 {PY} -I p2_laws.py base nq_all nq_ab ro xt stark init   # (~5 min)",
        f"OMP_NUM_THREADS=2 {PY} -I p2_laws.py leak combo robust                    # (~10 min)",
        f"{PY} -I p2b_reference.py                                # copy / drift references (~5 s)",
        f"{PY} -I p5_boundary.py                                  # carry epsilon, leaked mass, CZ counts (~1 min)",
        f"OMP_NUM_THREADS=2 {PY} -I p3_gate_mc.py base nq copy leak   # rule S v3 Monte Carlo (~15 min)",
        f"OMP_NUM_THREADS=2 {PY} -I p3_gate_mc.py combo robust        # (~10 min)",
        f"OMP_NUM_THREADS=2 {PY} -I p3_gate_mc.py drift               # (~2 min)",
        f"{PY} -I p4_calibration.py                               # calibration signatures, costs (~10 s)",
        f"OMP_NUM_THREADS=1 {PY} -I p6_alarms.py                  # proposed KF alarms A1 / A2 (~2 min)",
        f"{PY} -I p9_results.py                                   # this file",
    ]
    with open(os.path.join(HERE, "results.json"), "w") as f:
        json.dump(res, f, indent=1)
    print("results.json written;", {k: len(v) for k, v in fams.items()}, list(mc))


if __name__ == "__main__":
    main()
