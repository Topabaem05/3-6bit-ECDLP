"""Exact 48x48 circuit-level qutrit leakage & reset-misclassification sweep: H-direct vs L-direct.

Executes all 10 target keys (d=1..10) + KF + KF0 for H-direct (w8_hdirect) and all 10 target keys (d=1..10)
for L-direct (w6_ldirect) through the exact 48x48 QutritLeakageDM simulator under K-median baseline noise
across p_leak in {0.0, 5e-4, 1e-3, 3e-3} (plus a T_L=inf / leak_cz='dephase' sensitivity check at p_leak=3e-3).

Evaluates:
  1. Exact work-register D_k^c unreachable-domain occupancy at each stage (a0..a3, b0..b3) & control |2> mass;
  2. Exact visibility eta, eta loss, KL / TVD vs p_leak=0;
  3. Exact Class (ii) margin RuleS.margins(Q, d) and log-growth RuleS.growth(Q, d) under v4.3.2 (theta_min=0.05)
     and v4.4 (theta_min=0.005);
  4. Campaign & table Monte Carlo (>= 10,000 target tables, 1,000 campaigns per design per p_leak) sampled
     directly from exact 48x48 probs256()/uv_law() distributions and evaluated with real RuleS v3 (v4.3.2),
     RuleS v4 (v4.4), and PRE KF0 gates (S_leak and R4 P6_KF0_LOW_P0) with 95% Wilson confidence intervals.
"""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
R6 = ROOT / "research" / "r6_m4_redesign"

for p in (
    HERE,
    ROOT / "research" / "r1_qasm_audit",
    R6 / "kf_gap" / "physics",
    R6 / "w8_hdirect",
    R6 / "w6_ldirect",
    R6 / "w2_decoder",
    R6 / "w10_tools" / "analyst",
    R6 / "w18_campaign_v4_4" / "analyst",
):
    sp = str(p)
    if sp not in sys.path:
        sys.path.insert(0, sp)

import decoder as DEC  # noqa: E402
import dmsim  # noqa: E402
import kf_build  # noqa: E402
import physlib  # noqa: E402
import rule_s_v3 as RS3  # noqa: E402
import rule_s_v4 as RS4  # noqa: E402
import w8lib as W8  # noqa: E402
from qutrit_dm import QutritLeakageDM  # noqa: E402

LEVELS = (0.0, 5e-4, 1e-3, 3e-3)
KEYS = list(range(1, 11))
N_SHOTS = 8192
N_PRE_SHOTS = 2048
SLEAK_THR = 92       # prejob v4.3.2 & v4.4 P2_LEAKAGE (> 92 / 2048)
R4_P0_MIN = 0.35     # prejob v4.4 R4 P6_KF0_LOW_P0 (< 0.35 -> count < 717)

S_LEAK_VEC = ((np.isin(np.arange(256) >> 4, (8, 12, 14, 15))) & ((np.arange(256) & 15) == 15)).astype(np.int64)


def wilson(k: int, n: int, z: float = 1.959963984540054) -> list[float]:
    if n == 0:
        return [0.0, 1.0]
    p = k / n
    d = 1.0 + z * z / n
    c = (p + z * z / (2.0 * n)) / d
    h = z * math.sqrt(p * (1.0 - p) / n + z * z / (4.0 * n * n)) / d
    return [max(0.0, float(c - h)), min(1.0, float(c + h))]


def load_circuits():
    s8 = json.loads((R6 / "w8_hdirect" / "referee_sealed" / "sealed_manifest.json").read_text())["circuits"]
    s6 = json.loads((R6 / "w6_ldirect" / "referee_sealed" / "sealed_manifest.json").read_text())["circuits"]

    h_targets = {}
    h_kf = None
    for cid, info in s8.items():
        ops = W8.to_ops(json.loads((R6 / "w8_hdirect" / info["ops"]).read_text())["ops"])
        if info["role"] == "target":
            d = int(info["key"])
            h_targets[d] = dict(id=cid, key=d, ops=ops, rq=tuple(info["register_qubits"]), cz=int(info["cz"]))
        elif info["role"] == "kf":
            h_kf = dict(id=cid, role="kf", ops=ops, rq=(0, 2, 3, 4), cz=int(info["cz"]))

    ops_kf0, _ = kf_build.build_kf(0.0, 0.0)
    h_kf0 = dict(id="KF0", role="kf0", ops=ops_kf0, rq=(0, 2, 3, 4), cz=sum(1 for o in ops_kf0 if o[0] == "cz"))

    l_targets = {}
    for cid, info in s6.items():
        if info["role"] == "target":
            d = int(info["key"])
            ops = W8.to_ops(json.loads((R6 / "w6_ldirect" / info["ops"]).read_text())["ops"])
            l_targets[d] = dict(id=cid, key=d, ops=ops, rq=tuple(info["register_qubits"]), cz=int(info["cz"]))

    assert sorted(h_targets) == KEYS and sorted(l_targets) == KEYS
    assert h_kf is not None
    return h_targets, h_kf, h_kf0, l_targets


def kl_div(p: np.ndarray, q: np.ndarray) -> float:
    p = np.asarray(p, dtype=float).ravel()
    q = np.asarray(q, dtype=float).ravel()
    m = p > 1e-30
    q_safe = np.maximum(q[m], 1e-300)
    return float(np.sum(p[m] * np.log(p[m] / q_safe)))


def tvd(p: np.ndarray, q: np.ndarray) -> float:
    return 0.5 * float(np.abs(np.asarray(p, float).ravel() - np.asarray(q, float).ravel()).sum())


def sample_paired_tables(Q_flat: np.ndarray, T: int, rng: np.random.Generator):
    """Sample T i.i.d. 8192-shot tables and return both v3 (d0, d1, full) and v4 (folds) on exact same tables."""
    Q = np.clip(np.asarray(Q_flat, dtype=float).ravel(), 0.0, None)
    Q = Q / Q.sum()
    d0_chunks = [rng.multinomial(512, Q, size=T) for _ in range(4)]
    d1_chunks = [rng.multinomial(1536, Q, size=T) for _ in range(4)]
    folds = np.stack([d0_chunks[m] + d1_chunks[m] for m in range(4)], axis=1)  # (T, 4, 256)
    d0 = np.sum(d0_chunks, axis=0)                                            # (T, 256)
    d1 = np.sum(d1_chunks, axis=0)                                            # (T, 256)
    full = d0 + d1                                                            # (T, 256)
    return full, d0, d1, folds


def eval_tables_both(rs3: RS3.RuleS, rs4: RS4.RuleS, Q_flat: np.ndarray, T: int, rng: np.random.Generator):
    full, d0, d1, folds = sample_paired_tables(Q_flat, T, rng)
    r3 = rs3.decide_batch(full, d0, d1, return_pairs=False)
    r4 = rs4.decide_batch(folds, return_pairs=False)
    return r3, r4


def run_circuit_sweep(
    h_targets,
    h_kf,
    h_kf0,
    l_targets,
    doms,
    nz_km: dmsim.Noise,
    rs3_h: RS3.RuleS,
    rs4_h: RS4.RuleS,
    rs3_l: RS3.RuleS,
    rs4_l: RS4.RuleS,
    *,
    p_leak: float,
    T_L: float,
    leak_cz,
    e01: float = 0.015,
    e10: float = 0.015,
    p21: float = 0.9,
    p_residue: float = 0.01,
    baseline_laws=None,
):
    sim_kw = dict(
        noise=nz_km,
        p_leak=p_leak,
        e01=e01,
        e10=e10,
        p21=p21,
        p_residue=p_residue,
        T_L=T_L,
        leak_cz=leak_cz,
    )

    laws = {"H-direct": {}, "L-direct": {}, "KF": None, "KF0": None}
    per_design = {}

    for design, targets, rs3, rs4 in (
        ("H-direct", h_targets, rs3_h, rs4_h),
        ("L-direct", l_targets, rs3_l, rs4_l),
    ):
        key_rows = {}
        stage_dkc_matrix = []
        stage_nc_matrix = []
        stage_p2_matrix = []
        etas = []
        m3s, m4s, g3s, g4s = [], [], [], []
        tvds_p0, kls_p0 = [], []
        max_terr, min_eig = 0.0, math.inf

        for d in KEYS:
            cinfo = targets[d]
            sim = QutritLeakageDM(**sim_kw)
            st = sim.run_ops_staged(cinfo["ops"], cinfo["rq"], doms)
            P = st["uv_law"]
            laws[design][d] = P
            terr = sim.trace_error()
            meig = sim.minimum_eigenvalue()
            max_terr = max(max_terr, terr)
            min_eig = min(min_eig, meig)

            pr = DEC.projection(P, 4, 4)
            eta_d = float(pr["eta_star"][d])
            etas.append(eta_d)

            P_flat = P.ravel()
            m3, arg3 = rs3.margins(P_flat, d)
            m4, arg4 = rs4.margins(P_flat, d)
            g3 = rs3.growth(P_flat, d)
            g4 = rs4.growth(P_flat, d)
            m3s.append(m3); m4s.append(m4)
            g3s.append(g3); g4s.append(g4)

            if baseline_laws is None:
                tvd0, kl0 = 0.0, 0.0
                eta_ref = eta_d
            else:
                P0 = baseline_laws[design][d]
                tvd0 = tvd(P, P0)
                kl0 = kl_div(P, P0)
                eta_ref = float(DEC.projection(P0, 4, 4)["eta_star"][d])
            tvds_p0.append(tvd0)
            kls_p0.append(kl0)

            dkc_stages = [s["Dk_plus_1_c_occ"] for s in st["stages"]]
            nc_stages = [s["non_curve_occ"] for s in st["stages"]]
            p2_stages = [s["p_ctrl_2"] for s in st["stages"]]
            stage_dkc_matrix.append(dkc_stages)
            stage_nc_matrix.append(nc_stages)
            stage_p2_matrix.append(p2_stages)

            key_rows[str(d)] = dict(
                id=cinfo["id"],
                key=d,
                cz=cinfo["cz"],
                eta=eta_d,
                eta_loss_vs_p0=eta_ref - eta_d,
                eta_retention=eta_d / eta_ref if eta_ref > 0 else 1.0,
                limit_decision=int(pr["limit_decision"]),
                tvd_vs_p0=tvd0,
                kl_vs_p0=kl0,
                margin_v432=m3,
                margin_v432_argmin=int(arg3),
                margin_v44=m4,
                margin_v44_argmin=int(arg4),
                growth_v432=g3,
                growth_v44=g4,
                trace_error=terr,
                minimum_eigenvalue=meig,
                a_register_D4c_occ=dkc_stages[3],
                b_register_D4c_occ=dkc_stages[7],
                Dk_plus_1_c_by_stage=dkc_stages,
                non_curve_by_stage=nc_stages,
                ctrl_p2_by_stage=p2_stages,
            )

        dkc_arr = np.asarray(stage_dkc_matrix)
        nc_arr = np.asarray(stage_nc_matrix)
        p2_arr = np.asarray(stage_p2_matrix)
        eta_mean = float(np.mean(etas))
        eta_base = eta_mean if baseline_laws is None else float(
            np.mean([DEC.projection(baseline_laws[design][d], 4, 4)["eta_star"][d] for d in KEYS])
        )
        stage_names = ["a0", "a1", "a2", "a3", "b0", "b1", "b2", "b3"]

        per_design[design] = dict(
            keys=key_rows,
            aggregate=dict(
                eta_mean=eta_mean,
                eta_min=float(np.min(etas)),
                eta_max=float(np.max(etas)),
                eta_loss_vs_p0=eta_base - eta_mean,
                eta_retention=eta_mean / eta_base if eta_base > 0 else 1.0,
                tvd_vs_p0_mean=float(np.mean(tvds_p0)),
                kl_vs_p0_mean=float(np.mean(kls_p0)),
                class_ii_margin_v432_min=float(np.min(m3s)),
                class_ii_margin_v432_mean=float(np.mean(m3s)),
                class_ii_margin_v44_min=float(np.min(m4s)),
                class_ii_margin_v44_mean=float(np.mean(m4s)),
                growth_v432_min=float(np.min(g3s)),
                growth_v432_mean=float(np.mean(g3s)),
                growth_v432_pos_keys=int(sum(1 for g in g3s if g > 0)),
                growth_v44_min=float(np.min(g4s)),
                growth_v44_mean=float(np.mean(g4s)),
                growth_v44_pos_keys=int(sum(1 for g in g4s if g > 0)),
                max_trace_error=max_terr,
                min_eigenvalue=min_eig,
                # k=0..3 stage-exit D_{k+1}^c (a0->D1c, a1->D2c, a2->D3c, a3->D4c) + b0..b3 D4c
                Dk_plus_1_c_mean_by_stage={stage_names[i]: float(dkc_arr[:, i].mean()) for i in range(8)},
                Dk_plus_1_c_max_by_stage={stage_names[i]: float(dkc_arr[:, i].max()) for i in range(8)},
                # k=0..3 stage-entry D_k^c (a0 entry D0c=0, a1 entry=a0 exit D1c, a2 entry=a1 exit D2c, a3 entry=a2 exit D3c)
                D_k_entry_c_mean_k0_to_3=[0.0, float(dkc_arr[:, 0].mean()), float(dkc_arr[:, 1].mean()), float(dkc_arr[:, 2].mean())],
                a_register_D4c_mean=float(dkc_arr[:, 3].mean()),
                b_register_D4c_mean=float(dkc_arr[:, 7].mean()),
                non_curve_mean_by_stage={stage_names[i]: float(nc_arr[:, i].mean()) for i in range(8)},
                ctrl_p2_mean_by_stage={stage_names[i]: float(p2_arr[:, i].mean()) for i in range(8)},
            ),
        )

    # KF & KF0
    sim_kf = QutritLeakageDM(**sim_kw)
    st_kf = sim_kf.run_ops_staged(h_kf["ops"], h_kf["rq"], doms)
    P_kf = st_kf["uv_law"]
    laws["KF"] = P_kf

    sim_kf0 = QutritLeakageDM(**sim_kw)
    st_kf0 = sim_kf0.run_ops_staged(h_kf0["ops"], h_kf0["rq"], doms)
    P_kf0 = st_kf0["uv_law"]
    laws["KF0"] = P_kf0

    p_kf0_cell0 = float(P_kf0[0, 0])
    p_kf0_sleak = float(P_kf0.ravel() @ S_LEAK_VEC)
    kf_summary = dict(
        trace_error=sim_kf.trace_error(),
        minimum_eigenvalue=sim_kf.minimum_eigenvalue(),
        mi_nats=physlib.mi(P_kf),
        tvd_to_product=physlib.tvd_product(P_kf),
        ctrl_p2_final=sim_kf.leaked_mass(),
        a_register_D4c_occ=st_kf["stages"][3]["Dk_plus_1_c_occ"],
        b_register_D4c_occ=st_kf["stages"][7]["Dk_plus_1_c_occ"],
    )
    kf0_summary = dict(
        trace_error=sim_kf0.trace_error(),
        minimum_eigenvalue=sim_kf0.minimum_eigenvalue(),
        p_cell0=p_kf0_cell0,
        p_S_leak=p_kf0_sleak,
        expected_S_leak_at_2048=2048.0 * p_kf0_sleak,
        mi_nats=physlib.mi(P_kf0),
        ctrl_p2_final=sim_kf0.leaked_mass(),
        a_register_D4c_occ=st_kf0["stages"][3]["Dk_plus_1_c_occ"],
        b_register_D4c_occ=st_kf0["stages"][7]["Dk_plus_1_c_occ"],
    )
    return laws, per_design, kf_summary, kf0_summary


def run_campaign_mc(
    laws,
    rs3_h: RS3.RuleS,
    rs4_h: RS4.RuleS,
    rs3_l: RS3.RuleS,
    rs4_l: RS4.RuleS,
    campaigns: int,
    rng: np.random.Generator,
):
    # Sample PRE KF0 (N_pre = 2048), Job A KF (8192), Job B KF (8192) once per campaign batch
    P_kf0 = laws["KF0"].ravel()
    P_kf0 = P_kf0 / P_kf0.sum()
    kf0_counts = rng.multinomial(N_PRE_SHOTS, P_kf0, size=campaigns)
    s_leak_cnt = kf0_counts @ S_LEAK_VEC
    cell0_cnt = kf0_counts[:, 0]
    r4_thr_cnt = int(math.ceil(R4_P0_MIN * N_PRE_SHOTS))  # 717 for 0.35 * 2048
    det_sleak = s_leak_cnt > SLEAK_THR
    det_r4 = cell0_cnt < r4_thr_cnt
    det_v44 = det_sleak | det_r4

    kf_a_v3, kf_a_v4 = eval_tables_both(rs3_h, rs4_h, laws["KF"].ravel(), campaigns, rng)
    kf_b_v3, kf_b_v4 = eval_tables_both(rs3_h, rs4_h, laws["KF"].ravel(), campaigns, rng)
    kf_alarm_a_v3 = kf_a_v3["certified"] | kf_a_v3["indep_reject"]
    kf_alarm_b_v3 = kf_b_v3["certified"] | kf_b_v3["indep_reject"]
    kf_alarm_a_v4 = kf_a_v4["certified"] | kf_a_v4["indep_reject"]
    kf_alarm_b_v4 = kf_b_v4["certified"] | kf_b_v4["indep_reject"]

    kf_block_v3 = kf_alarm_a_v3 | kf_alarm_b_v3
    kf_block_v4 = kf_alarm_a_v4 | kf_alarm_b_v4

    kf0_info = dict(
        pre_shots=N_PRE_SHOTS,
        campaigns=campaigns,
        S_leak_detected=int(det_sleak.sum()),
        S_leak_rate=float(det_sleak.mean()),
        S_leak_wilson95=wilson(int(det_sleak.sum()), campaigns),
        R4_P0_detected=int(det_r4.sum()),
        R4_P0_rate=float(det_r4.mean()),
        R4_P0_wilson95=wilson(int(det_r4.sum()), campaigns),
        v44_KF0_detected=int(det_v44.sum()),
        v44_KF0_rate=float(det_v44.mean()),
        v44_KF0_wilson95=wilson(int(det_v44.sum()), campaigns),
        KF_A_or_B_alarm_v432=int(kf_block_v3.sum()),
        KF_A_or_B_alarm_rate_v432=float(kf_block_v3.mean()),
        KF_A_or_B_alarm_v44=int(kf_block_v4.sum()),
        KF_A_or_B_alarm_rate_v44=float(kf_block_v4.mean()),
    )

    out_designs = {}
    for design, rs3, rs4 in (("H-direct", rs3_h, rs4_h), ("L-direct", rs3_l, rs4_l)):
        # 10 target keys + 4 KAT tables (A2, A3, B2, B3) + 2 KF tables = 16 tables/campaign for H-direct (14+2)
        tgt_cc_v3 = np.ones(campaigns, dtype=bool)
        tgt_cc_v4 = np.ones(campaigns, dtype=bool)
        tgt_fc_v3 = np.zeros(campaigns, dtype=bool)
        tgt_fc_v4 = np.zeros(campaigns, dtype=bool)

        tbl_cc_v3 = tbl_fc_v3 = 0
        tbl_cc_v4 = tbl_fc_v4 = 0
        per_key_tbl = {}

        for d in KEYS:
            r3, r4 = eval_tables_both(rs3, rs4, laws[design][d].ravel(), campaigns, rng)
            ck3, ck4 = r3["cert_key"], r4["cert_key"]
            cc3 = ck3 == d
            fc3 = (ck3 != 0) & (ck3 != d)
            cc4 = ck4 == d
            fc4 = (ck4 != 0) & (ck4 != d)

            tgt_cc_v3 &= cc3
            tgt_fc_v3 |= fc3
            tgt_cc_v4 &= cc4
            tgt_fc_v4 |= fc4

            n_cc3, n_fc3 = int(cc3.sum()), int(fc3.sum())
            n_cc4, n_fc4 = int(cc4.sum()), int(fc4.sum())
            tbl_cc_v3 += n_cc3; tbl_fc_v3 += n_fc3
            tbl_cc_v4 += n_cc4; tbl_fc_v4 += n_fc4
            per_key_tbl[str(d)] = dict(
                v432_cc_rate=n_cc3 / campaigns,
                v432_fc_rate=n_fc3 / campaigns,
                v44_cc_rate=n_cc4 / campaigns,
                v44_fc_rate=n_fc4 / campaigns,
            )

        # KATs (A2, A3, B2, B3)
        kat_ok_v3 = np.ones(campaigns, dtype=bool)
        kat_ok_v4 = np.ones(campaigns, dtype=bool)
        kat_fc_v3 = np.zeros(campaigns, dtype=bool)
        kat_fc_v4 = np.zeros(campaigns, dtype=bool)
        for k in (2, 3, 2, 3):
            r3, r4 = eval_tables_both(rs3, rs4, laws[design][k].ravel(), campaigns, rng)
            ck3, ck4 = r3["cert_key"], r4["cert_key"]
            kat_ok_v3 &= ck3 == k
            kat_fc_v3 |= (ck3 != 0) & (ck3 != k)
            kat_ok_v4 &= ck4 == k
            kat_fc_v4 |= (ck4 != 0) & (ck4 != k)

        n_target_tables = campaigns * len(KEYS)
        n_total_tables = campaigns * (len(KEYS) + 4 + 2)

        def _summarize(vname, tgt_cc, tgt_fc, kat_ok, kat_fc, pre_block, kf_block, n_cc_tbl, n_fc_tbl):
            raw_succ = tgt_cc & kat_ok
            gated_succ = raw_succ & (~pre_block) & (~kf_block)
            raw_fc_any = tgt_fc | kat_fc
            rep_fc_any = raw_fc_any & (~pre_block) & (~kf_block) & kat_ok
            ns_raw, ns_g = int(raw_succ.sum()), int(gated_succ.sum())
            nf_raw, nf_rep = int(raw_fc_any.sum()), int(rep_fc_any.sum())
            return dict(
                rule=vname,
                campaigns=campaigns,
                target_tables=n_target_tables,
                total_tables_incl_kat_kf=n_total_tables,
                table_correct_cert_rate=n_cc_tbl / n_target_tables,
                table_false_cert_count=n_fc_tbl,
                table_false_cert_rate=n_fc_tbl / n_target_tables,
                table_false_cert_wilson95=wilson(n_fc_tbl, n_target_tables),
                raw_certified_success=ns_raw,
                raw_success_rate=ns_raw / campaigns,
                raw_success_wilson95=wilson(ns_raw, campaigns),
                gated_certified_success=ns_g,
                gated_success_rate=ns_g / campaigns,
                gated_success_wilson95=wilson(ns_g, campaigns),
                raw_false_certifications=nf_raw,
                raw_false_cert_rate=nf_raw / campaigns,
                raw_false_cert_wilson95=wilson(nf_raw, campaigns),
                reported_false_certifications=nf_rep,
                reported_false_cert_rate=nf_rep / campaigns,
                reported_false_cert_wilson95=wilson(nf_rep, campaigns),
                pre_kf0_detected=int(pre_block.sum()),
                pre_kf0_detection_rate=float(pre_block.mean()),
                pre_kf0_detection_wilson95=wilson(int(pre_block.sum()), campaigns),
                kat_pass_rate=float(kat_ok.mean()),
                kf_alarm_rate=float(kf_block.mean()),
            )

        out_designs[design] = dict(
            v432=_summarize(
                "v4.3.2 (RuleS v3, theta_min=0.05, t mod 8 < 2, KF0 S_leak)",
                tgt_cc_v3, tgt_fc_v3, kat_ok_v3, kat_fc_v3, det_sleak, kf_block_v3, tbl_cc_v3, tbl_fc_v3
            ),
            v44=_summarize(
                "v4.4 (RuleS v4, theta_min=0.005, 4-fold crossfit, KF0 S_leak+R4)",
                tgt_cc_v4, tgt_fc_v4, kat_ok_v4, kat_fc_v4, det_v44, kf_block_v4, tbl_cc_v4, tbl_fc_v4
            ),
            per_key_tables=per_key_tbl,
        )

    return kf0_info, out_designs


def main(campaigns: int = 1000):
    tables = campaigns * len(KEYS)
    if tables < 10000 or campaigns < 1000:
        raise SystemExit("requires >=10,000 target tables and >=1,000 campaigns per leakage level")

    t_start = time.time()
    rng = np.random.default_rng(441209)

    h_targets, h_kf, h_kf0, l_targets = load_circuits()
    doms = W8.v_reachable_domains(4) + [list(range(11))]
    km = physlib.SETTINGS["K-median"]
    nz_km = dmsim.Noise(**km)
    T_L = km["T1"] / 2.0

    rs3_h = RS3.RuleS(design="H-direct/T5/(4,4)")
    rs4_h = RS4.RuleS(design="H-direct/T5/(4,4)")
    rs3_l = RS3.RuleS(design="L-direct/T5/(4,4)")
    rs4_l = RS4.RuleS(design="L-direct/T5/(4,4)")

    out_levels = {}
    baseline_laws = None
    t_sim_total = 0.0
    t_mc_total = 0.0

    for p_leak in LEVELS:
        ts = time.time()
        laws, per_design, kf_sum, kf0_sum = run_circuit_sweep(
            h_targets,
            h_kf,
            h_kf0,
            l_targets,
            doms,
            nz_km,
            rs3_h,
            rs4_h,
            rs3_l,
            rs4_l,
            p_leak=p_leak,
            T_L=T_L,
            leak_cz=("phase", math.pi / 2),
            baseline_laws=baseline_laws,
        )
        if baseline_laws is None:
            baseline_laws = laws
        dt_sim = time.time() - ts
        t_sim_total += dt_sim

        tm = time.time()
        kf0_mc, camp_mc = run_campaign_mc(laws, rs3_h, rs4_h, rs3_l, rs4_l, campaigns, rng)
        dt_mc = time.time() - tm
        t_mc_total += dt_mc

        out_levels[f"{p_leak:g}"] = dict(
            p_leak=p_leak,
            sim_seconds=dt_sim,
            mc_seconds=dt_mc,
            designs=per_design,
            KF=kf_sum,
            KF0=kf0_sum,
            campaign_mc=dict(kf0_and_kf=kf0_mc, designs=camp_mc),
        )
        h_agg = per_design["H-direct"]["aggregate"]
        l_agg = per_design["L-direct"]["aggregate"]
        h_mc4 = camp_mc["H-direct"]["v44"]
        l_mc4 = camp_mc["L-direct"]["v44"]
        print(
            f"p_leak={p_leak:g} | sim={dt_sim:.2f}s mc={dt_mc:.2f}s | "
            f"H eta={h_agg['eta_mean']:.4f} (loss={h_agg['eta_loss_vs_p0']:.4f}) a3_D4c={h_agg['a_register_D4c_mean']:.4f} succ44={h_mc4['gated_success_rate']:.3f} | "
            f"L eta={l_agg['eta_mean']:.4f} (loss={l_agg['eta_loss_vs_p0']:.4f}) a3_D4c={l_agg['a_register_D4c_mean']:.4f} succ44={l_mc4['gated_success_rate']:.3f} | "
            f"KF0_det44={kf0_mc['v44_KF0_rate']:.3f}",
            flush=True,
        )

    # Sensitivity check at p_leak=3e-3 with T_L=inf and leak_cz='dephase' (worst-case persistent leakage)
    ts = time.time()
    _, sens_design, sens_kf, sens_kf0 = run_circuit_sweep(
        h_targets,
        h_kf,
        h_kf0,
        l_targets,
        doms,
        nz_km,
        rs3_h,
        rs4_h,
        rs3_l,
        rs4_l,
        p_leak=3e-3,
        T_L=math.inf,
        leak_cz="dephase",
        baseline_laws=baseline_laws,
    )
    dt_sens = time.time() - ts

    total_sec = time.time() - t_start
    doc = dict(
        format="r10-qutrit-leakage-results/2",
        seed=441209,
        model=dict(
            simulator="exact 48x48 QutritLeakageDM (3-level control qutrit x 4-qubit work register)",
            baseline_noise="K-median (e1=2.5e-4, e2=2.0e-3, T1=265us, T2=136us, t1q=32ns, t2q=68ns, t_meas=0.6us, t_ff=0.6us)",
            qutrit_params=dict(e01=0.015, e10=0.015, p21=0.9, p_residue=0.01, T_L_s=T_L, leak_cz="phase(pi/2)"),
            circuits=dict(H_direct="w8_hdirect (d=1..10 + KF + KF0)", L_direct="w6_ldirect (d=1..10)"),
            note="L-direct standalone has no separate KF/KF0 circuit in w6_ldirect; gated L-direct campaign metrics pair L-direct targets/KATs with the H-direct KF/KF0 PRE gate for apples-to-apples comparison.",
        ),
        campaigns_per_level=campaigns,
        target_tables_per_design_per_level=campaigns * len(KEYS),
        total_tables_per_design_per_level=campaigns * (len(KEYS) + 6),
        runtime_seconds=dict(total=total_sec, circuit_sims=t_sim_total, campaign_mc=t_mc_total, sensitivity=dt_sens),
        levels=out_levels,
        sensitivity_p3e3_TL_inf_dephase=dict(designs=sens_design, KF=sens_kf, KF0=sens_kf0),
    )
    (HERE / "results.json").write_text(json.dumps(doc, indent=2) + "\n")

    # Build comprehensive RESULTS.md
    md = [
        "# Qutrit Leakage and Reset Misclassification (`B4` Exact 48x48 Circuit Closure)",
        "",
        "Exact `48 x 48` (`3`-level control qutrit `{|0>,|1>,|2>}` x `16`-state work register) branch density-matrix simulation across all 10 keys (`d=1..10`) of `H-direct` (`w8_hdirect`, plus `KF` and `KF0`) and `L-direct` (`w6_ldirect`) under `K-median` noise (`e01=e10=0.015`, `p21=0.9`, `p_residue=0.01`, `T_L=T1/2=132.5 us`, `leak_cz=phase(pi/2)`).",
        "",
        "## 1. Exact Visibility, Class (ii) Margins, & Campaign Outcomes (`1,000` campaigns / `16,000` tables per design per `p_leak`)",
        "",
        "| p_leak | H eta (loss) | L eta (loss) | H margin (min/mean) | L margin (min/mean) | H growth v4.3.2 / v4.4 | L growth v4.3.2 / v4.4 | H gated succ (v4.3.2 / v4.4) | L gated succ (v4.3.2 / v4.4) | KF0 det (S_leak / v4.4) |",
        "|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for p_leak in LEVELS:
        lv = out_levels[f"{p_leak:g}"]
        ha = lv["designs"]["H-direct"]["aggregate"]
        la = lv["designs"]["L-direct"]["aggregate"]
        hm3 = lv["campaign_mc"]["designs"]["H-direct"]["v432"]
        hm4 = lv["campaign_mc"]["designs"]["H-direct"]["v44"]
        lm3 = lv["campaign_mc"]["designs"]["L-direct"]["v432"]
        lm4 = lv["campaign_mc"]["designs"]["L-direct"]["v44"]
        kmc = lv["campaign_mc"]["kf0_and_kf"]
        md.append(
            f"| {p_leak:g} | {ha['eta_mean']:.4f} (-{ha['eta_loss_vs_p0']:.4f}) | "
            f"{la['eta_mean']:.4f} (-{la['eta_loss_vs_p0']:.4f}) | "
            f"{ha['class_ii_margin_v44_min']:.4f} / {ha['class_ii_margin_v44_mean']:.4f} | "
            f"{la['class_ii_margin_v44_min']:.4f} / {la['class_ii_margin_v44_mean']:.4f} | "
            f"{ha['growth_v432_min']:.5f} / {ha['growth_v44_min']:.5f} | "
            f"{la['growth_v432_min']:.5f} / {la['growth_v44_min']:.5f} | "
            f"{hm3['gated_success_rate']:.3f} / {hm4['gated_success_rate']:.3f} | "
            f"{lm3['gated_success_rate']:.3f} / {lm4['gated_success_rate']:.3f} | "
            f"{kmc['S_leak_rate']:.3f} / {kmc['v44_KF0_rate']:.3f} |"
        )

    md += [
        "",
        "## 2. Exact $D_k^c$ Unreachable-Domain Occupancy & Control $|2\\rangle$ Population (Key-Averaged)",
        "",
        "Stage-exit occupancies outside the exact `H-direct` reachable subsets ($D_1=\\{0,10\\}$ after `a0`, $D_2=\\{0,1,6,10\\}$ after `a1`, $D_3=\\{0,1,2,3,6,8,9,10\\}$ after `a2`, $D_4=\\{0..10\\}$ after `a3` and `b3`). Initial `a0`-entry $D_0^c$ occupancy is `0.0` everywhere.",
        "",
        "| p_leak | Design | a0 (D1^c) | a1 (D2^c) | a2 (D3^c) | a3 (a-reg D4^c) | b3 (b-reg D4^c) | final |2> mass |",
        "|---:|:---|---:|---:|---:|---:|---:|---:|",
    ]
    for p_leak in LEVELS:
        lv = out_levels[f"{p_leak:g}"]
        for design in ("H-direct", "L-direct"):
            agg = lv["designs"][design]["aggregate"]
            d = agg["Dk_plus_1_c_mean_by_stage"]
            p2 = agg["ctrl_p2_mean_by_stage"]["b3"]
            md.append(
                f"| {p_leak:g} | {design} | {d['a0']:.5f} | {d['a1']:.5f} | {d['a2']:.5f} | "
                f"{d['a3']:.5f} | {d['b3']:.5f} | {p2:.5f} |"
            )

    md += [
        "",
        "## 3. False-Certification Rates (Table-Level & Campaign-Level with 95% Wilson CIs)",
        "",
        "| p_leak | Design | Rule | Table FC (of 10,000) | Raw Campaign FC | Reported Campaign FC |",
        "|---:|:---|:---|---:|---:|---:|",
    ]
    for p_leak in LEVELS:
        lv = out_levels[f"{p_leak:g}"]
        for design in ("H-direct", "L-direct"):
            for rkey, rlabel in (("v432", "v4.3.2"), ("v44", "v4.4")):
                m = lv["campaign_mc"]["designs"][design][rkey]
                md.append(
                    f"| {p_leak:g} | {design} | {rlabel} | "
                    f"{m['table_false_cert_count']}/{m['target_tables']} ({m['table_false_cert_rate']:.4g}) | "
                    f"{m['raw_false_certifications']}/{m['campaigns']} ({m['raw_false_cert_rate']:.4g}) | "
                    f"{m['reported_false_certifications']}/{m['campaigns']} ({m['reported_false_cert_rate']:.4g}) |"
                )

    sh = sens_design["H-direct"]["aggregate"]
    sl = sens_design["L-direct"]["aggregate"]
    md += [
        "",
        "## 4. Worst-Case Persistent Leakage Sensitivity (`p_leak=3e-3`, `T_L=inf`, `leak_cz='dephase'`)",
        "",
        f"- `H-direct`: mean `eta={sh['eta_mean']:.4f}` (loss `-{sh['eta_loss_vs_p0']:.4f}`), `a3 D4^c={sh['a_register_D4c_mean']:.5f}`, `b3 D4^c={sh['b_register_D4c_mean']:.5f}`, min Class (ii) margin `{sh['class_ii_margin_v44_min']:.4f}`, final `|2>` `{sh['ctrl_p2_mean_by_stage']['b3']:.5f}`.",
        f"- `L-direct`: mean `eta={sl['eta_mean']:.4f}` (loss `-{sl['eta_loss_vs_p0']:.4f}`), `a3 D4^c={sl['a_register_D4c_mean']:.5f}`, `b3 D4^c={sl['b_register_D4c_mean']:.5f}`, min Class (ii) margin `{sl['class_ii_margin_v44_min']:.4f}`, final `|2>` `{sl['ctrl_p2_mean_by_stage']['b3']:.5f}`.",
        "",
        f"Total runtime: `{total_sec:.2f} s` (`circuit_sims={t_sim_total:.2f} s`, `campaign_mc={t_mc_total:.2f} s`).",
    ]
    (HERE / "RESULTS.md").write_text("\n".join(md) + "\n")
    print(f"done in {total_sec:.2f}s -> {HERE / 'results.json'}", flush=True)


if __name__ == "__main__":
    main()
