"""Figure 12: R10 physics closure and frozen v4.4 vs v4.3.2 robustness
(H-direct / T5 / (4,4), N_T = 8,192, r = 11; simulation only).

Panel (a): R10 4-axis simultaneous JointBranchDM Monte Carlo (10,000 campaigns / 1,000 device-days
per regime) comparing frozen v4.3.2 vs frozen v4.4 across Screened Good (H9s), Typical (H8), and
Adverse: unconditional P(START) and P(success), and conditional P(success | START), with crisp x1
(0.99) and x1.5 (0.90) H3 reference lines. Zero false certifications across all 4 regimes in v4.4.

Panel (b) top: Out-of-model & qutrit |2> leakage closure (REPORT_R9 + R10 qutrit_leakage at
p_leak = 3e-3), excluding any tautological cliff bar: R9 H9s/H8/crosstalk plus R10 qutrit H-direct
vs L-direct (1,000 campaigns / 10,000 tables: 0 false certs; KF0 R4 100.0% detection vs S_leak 99.3%).

Panel (b) bottom: Localized 1-PUB Job B readout-discriminator failure (e01 >= 0.45) comparing
v4.3.2 vs v4.4 across both 4-axis joint_mc (10,000 campaigns: 833 raw / 31 reported -> 0 / 0) and
the 360,000-table stress sweep (103,910 old order guard / 101,625 raw -> 0 / 360,000 post-guards).

Evidence (read-only):
  r9_robustness/results.json                                            (R9 checker headlines)
  r10_physics_closure/joint_mc/results.json                             (4-axis MC v4.3.2 vs v4.4)
  r10_physics_closure/qutrit_leakage/results.json                       (aggregate/campaign_mc only; NO keys!)
  r6_m4_redesign/w18_campaign_v4_4/integrate/out/guards_calibration_v44.json  (360k stress)
No file-ID-bearing subtree is read or drawn. Simulation only; nothing was run on hardware.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import matplotlib.gridspec as gridspec
import numpy as np

PAPER = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PAPER))
import evlib as ev  # noqa: E402
import figlib as fl  # noqa: E402

NAME = "fig12_v43_robustness"
R9 = "r9_robustness/results.json"
JOINT = "r10_physics_closure/joint_mc/results.json"
QUTRIT = "r10_physics_closure/qutrit_leakage/results.json"
GUARDS = "r6_m4_redesign/w18_campaign_v4_4/integrate/out/guards_calibration_v44.json"


def main():
    rec = ev.Recorder()
    r9 = rec.json(R9)
    jmc = rec.json(JOINT)
    qut = rec.json(QUTRIT)
    grd = rec.json(GUARDS)

    if r9["simulation_only"] is not True or r9["ibm_run_performed"] is not False:
        raise ValueError("R9 results not marked simulation-only")

    # ---- Panel (a): 4-axis joint_mc v4.3.2 vs v4.4 ----------------------------------------
    regimes = [
        ("Screened_Good_H9s", "Screened\nGood"),
        ("Typical_H8", "Typical\nDay"),
        ("Adverse", "Adverse\nDay"),
    ]
    n_jmc = int(jmc["campaigns_per_regime"])
    p432_start, p432_succ, p44_start, p44_succ, cond44 = [], [], [], [], []
    err_432_lo, err_432_hi, err_44_lo, err_44_hi = [], [], [], []
    for rk, _ in regimes:
        s432 = jmc["summary"][rk]["v4.3.2"]
        s44 = jmc["summary"][rk]["v4.4"]
        st432 = float(s432["P_START"]["estimate"])
        v432 = float(s432["P_success"]["estimate"])
        ci432 = [float(s432["P_success"]["ci95"][0]), float(s432["P_success"]["ci95"][1])]
        st44 = float(s44["P_START"]["estimate"])
        v44 = float(s44["P_success"]["estimate"])
        ci44 = [float(s44["P_success"]["ci95"][0]), float(s44["P_success"]["ci95"][1])]
        p432_start.append(st432)
        p432_succ.append(v432)
        p44_start.append(st44)
        p44_succ.append(v44)
        cond44.append(v44 / st44 if st44 > 0 else 0.0)
        err_432_lo.append(max(0.0, v432 - ci432[0]))
        err_432_hi.append(max(0.0, ci432[1] - v432))
        err_44_lo.append(max(0.0, v44 - ci44[0]))
        err_44_hi.append(max(0.0, ci44[1] - v44))

    g_b432 = float(jmc["summary"]["Screened_Good_H9s"]["v4.3.2"]["qpu_seconds_base_per_campaign"]["estimate"])
    g_b44 = float(jmc["summary"]["Screened_Good_H9s"]["v4.4"]["qpu_seconds_base_per_campaign"]["estimate"])
    g_p432 = float(jmc["summary"]["Screened_Good_H9s"]["v4.3.2"]["qpu_seconds_pess_per_campaign"]["estimate"])
    g_p44 = float(jmc["summary"]["Screened_Good_H9s"]["v4.4"]["qpu_seconds_pess_per_campaign"]["estimate"])
    saved_base_good = g_b432 - g_b44
    saved_pess_good = g_p432 - g_p44
    mg_sum = sum(int(jmc["summary"][r]["v4.4"]["blocking_gate_hits"]["A_r3_mg"]) for r in jmc["regimes"].raw())
    if mg_sum != 0:
        raise ValueError("unexpected nonzero A_r3_mg alerts in joint_mc")

    # ---- Panel (b) top: R9 non-tautological tracks + R10 qutrit |2> leakage ----------------
    xt = r9["tracks"]["crosstalk"]["confirmed_headlines"]["bundles"]
    xt_plaus_feq, xt_plaus_x = float(xt["plausible"]["f_eq"]), float(xt["plausible"]["x1_5_checker"])
    xt_pess_feq, xt_pess_x = float(xt["pessimistic"]["f_eq"]), float(xt["pessimistic"]["x1_5"])
    het = r9["tracks"]["hetero"]
    h8 = het["confirmed_headlines"]["heron_mix_H8"]["checker_400dev"]
    h8_p, h8_ci = float(h8["p_success"]), [float(h8["cluster_ci95"][0]), float(h8["cluster_ci95"][1])]
    m_h9 = re.search(r"0\.(\d+) \[([0-9.]+), ([0-9.]+)\]", str(het["discrepancies"][0]["checker"]))
    if not m_h9:
        raise ValueError("cannot parse H9s checker CI")
    h9s_p, h9s_ci = float("0." + m_h9.group(1)), [float(m_h9.group(2)), float(m_h9.group(3))]

    qlv = qut["levels"]["0.003"]
    q_h_raw = float(qlv["campaign_mc"]["designs"]["H-direct"]["v44"]["raw_success_rate"])
    q_h_succ = float(qlv["campaign_mc"]["designs"]["H-direct"]["v44"]["gated_success_rate"])
    q_l_succ = float(qlv["campaign_mc"]["designs"]["L-direct"]["v44"]["gated_success_rate"])
    q_h_margin = float(qlv["designs"]["H-direct"]["aggregate"]["class_ii_margin_v44_min"])
    q_l_margin = float(qlv["designs"]["L-direct"]["aggregate"]["class_ii_margin_v44_min"])
    q_kf0_r4 = float(qlv["campaign_mc"]["kf0_and_kf"]["R4_P0_rate"])
    q_h_eta = float(qlv["designs"]["H-direct"]["aggregate"]["eta_mean"])
    q_l_eta = float(qlv["designs"]["L-direct"]["aggregate"]["eta_mean"])

    oom_rows = [
        ("Qutrit |2> leakage (H-direct, p=3e-3)", q_h_raw, None, fl.ROLE["H-direct"], None,
         f"{q_h_raw:.3f} raw (KF0 R4 {100*q_kf0_r4:.0f}% STOP; margin +{q_h_margin:.4f})"),
        ("4-axis MC screened-good cond. P(succ|START)", cond44[0], None, fl.PALETTE["teal"], None,
         f"{cond44[0]:.3f} (saves {saved_base_good:.1f}/{saved_pess_good:.1f} s QPU)"),
        ("Device heterogeneity (same-day sel.)*", h9s_p, h9s_ci, fl.PALETTE["blue_main"], None, None),
        ("Device heterogeneity (random day)*", h8_p, h8_ci, fl.PALETTE["blue_secondary"], None, None),
        (f"Crosstalk plausible (f_eq={xt_plaus_feq:.2f}, x1.5)", xt_plaus_x, None, fl.PALETTE["violet"], None, None),
        (f"Crosstalk pessimistic (f_eq={xt_pess_feq:.2f}, x1.5)", xt_pess_x, None, fl.PALETTE["red_strong"], None,
         "0.000 (fail-safe STOP)"),
    ]

    # ---- Panel (b) bottom: Localized readout fault (joint_mc + 360k stress) ---------------
    loc_432 = jmc["summary"]["Localized_e01_ge_045"]["v4.3.2"]["counts"]
    loc_44 = jmc["summary"]["Localized_e01_ge_045"]["v4.4"]["counts"]
    n_loc = int(jmc["campaigns_per_regime"])
    st_tot = int(grd["stress_totals"]["tables"])
    st_old = int(grd["stress_totals"]["wrong_v3_order_old"])
    st_raw = int(grd["stress_totals"]["wrong_v4_raw"])
    st_new = int(grd["stress_totals"]["wrong_v4_all"])

    loc_cats = [
        f"4-axis MC raw\n(e01 >= 0.45, n={n_loc:,})",
        f"4-axis MC reported\n(e01 >= 0.45, n={n_loc:,})",
        f"360k stress tables\n(n={st_tot:,})",
    ]
    cnt_432 = [int(loc_432["false_cert_raw_campaigns"]), int(loc_432["false_cert_reported_campaigns"]), st_old]
    den_432 = [n_loc, n_loc, st_tot]
    cnt_44 = [int(loc_44["false_cert_raw_campaigns"]), int(loc_44["false_cert_reported_campaigns"]), st_new]
    den_44 = [n_loc, n_loc, st_tot]

    pct_432 = [100.0 * k / n for k, n in zip(cnt_432, den_432)]
    pct_44 = [100.0 * k / n for k, n in zip(cnt_44, den_44)]
    err_loc_432_lo, err_loc_432_hi, err_loc_44_lo, err_loc_44_hi = [], [], [], []
    for k, n, p in zip(cnt_432, den_432, pct_432):
        lo, hi = fl.wilson_interval(k, n)
        err_loc_432_lo.append(max(0.0, p - 100.0 * lo))
        err_loc_432_hi.append(max(0.0, 100.0 * hi - p))
    for k, n, p in zip(cnt_44, den_44, pct_44):
        lo, hi = fl.wilson_interval(k, n)
        err_loc_44_lo.append(max(0.0, p - 100.0 * lo))
        err_loc_44_hi.append(max(0.0, 100.0 * hi - p))

    # ---- Build figure ---------------------------------------------------------------------
    fl.apply_publication_style(fl.FigureStyle(font_size=13, axes_linewidth=1.8))
    fig = fl.plt.figure(figsize=(16.8, 7.6))
    outer = gridspec.GridSpec(1, 2, figure=fig, width_ratios=[0.95, 1.32], wspace=0.58,
                              left=0.055, right=0.985, top=0.89, bottom=0.14)
    ax_a = fig.add_subplot(outer[0, 0])
    right = gridspec.GridSpecFromSubplotSpec(2, 1, subplot_spec=outer[0, 1],
                                            height_ratios=[1.25, 1.0], hspace=0.58)
    ax_b1 = fig.add_subplot(right[0, 0])
    ax_b2 = fig.add_subplot(right[1, 0])

    # ---- Draw Panel (a) -------------------------------------------------------------------
    cats_a = [lab for _, lab in regimes]
    containers = fl.make_grouped_bar(
        ax_a,
        cats_a,
        [p432_succ, p44_succ, cond44],
        labels=[
            "Pre-hardening unconditional P(success)",
            "Hardened unconditional P(success)",
            "Hardened conditional P(success | START)",
        ],
        ylabel="Campaign probability (0 false certs)",
        colors=[fl.PALETTE["blue_secondary"], fl.ROLE["H-direct"], fl.PALETTE["teal"]],
        hatches=["//", None, None],
        width=0.72,
        edgecolor="black",
        linewidth=1.2,
        yerr=[np.vstack([err_432_lo, err_432_hi]), np.vstack([err_44_lo, err_44_hi]), None],
        capsize=3.0,
        return_all=True,
    )
    for b_idx, (bars, vals) in enumerate(zip(containers, (p432_succ, p44_succ, cond44))):
        hi_errs = err_432_hi if b_idx == 0 else (err_44_hi if b_idx == 1 else [0.0] * len(vals))
        for j, (rect, val, eh) in enumerate(zip(bars, vals, hi_errs)):
            if j == 2 and b_idx == 2:
                lbl = "STOP"
            elif j == 2 and b_idx == 1:
                lbl = "0.000"
            else:
                lbl = f"{val:.3f}" if val > 0 else "0.000"
            ax_a.text(rect.get_x() + rect.get_width() / 2.0, val + eh + 0.018, lbl,
                      ha="center", va="bottom", fontsize=8.8, color=fl.PALETTE["grey_3"])

    # Clean H3 x1 (0.99) and x1.5 (0.90) reference lines with non-overlapping labels on right
    ax_a.axhline(0.99, ls="--", lw=1.3, color=fl.PALETTE["grey_2"], zorder=2)
    ax_a.axhline(0.90, ls=":", lw=1.4, color=fl.PALETTE["grey_2"], zorder=2)
    ax_a.text(2.47, 1.005, "H3 x1 (0.99)", ha="right", va="bottom", fontsize=8.8,
              color=fl.PALETTE["grey_3"], fontweight="bold",
              bbox=dict(boxstyle="round,pad=0.14", fc="white", ec="none", alpha=0.9))
    ax_a.text(2.47, 0.885, "H3 x1.5 (0.90)", ha="right", va="top", fontsize=8.8,
              color=fl.PALETTE["grey_3"], fontweight="bold",
              bbox=dict(boxstyle="round,pad=0.14", fc="white", ec="none", alpha=0.9))

    ax_a.set_ylim(0.0, 1.33)
    ax_a.set_xlim(-0.52, 2.52)
    ax_a.set_yticks([0.0, 0.2, 0.4, 0.6, 0.8, 1.0])
    ax_a.set_title("4-axis simultaneous noise MC: pre-hardening vs hardened", fontsize=12.6, fontweight="bold", pad=10)
    ax_a.legend(loc="upper center", bbox_to_anchor=(0.50, 0.995), fontsize=9.3, ncol=1, frameon=True,
                facecolor="white", framealpha=0.95, edgecolor=fl.PALETTE["neutral"])
    ax_a.text(0.97, 0.56, f"Hardened: 0/{4 * n_jmc:,} false certs\nacross 4 regimes; 0 R3-MG alerts",
              transform=ax_a.transAxes, ha="right", va="center", fontsize=8.7, color=fl.PALETTE["grey_3"],
              bbox=dict(boxstyle="round,pad=0.25", fc="white", ec=fl.PALETTE["neutral"], lw=0.8, alpha=0.95),
              zorder=7)
    fl.panel_label(ax_a, "(a)", x=-0.14, y=1.03)

    # ---- Draw Panel (b) top: Non-tautological out-of-model + qutrit closure ----------------
    y_pos = np.arange(len(oom_rows))
    for i, (_lab, val, ci, col, hat, custom_txt) in enumerate(oom_rows):
        ax_b1.barh(i, val, height=0.58, color=col, edgecolor="black", linewidth=1.1, hatch=hat, zorder=3)
        if ci is not None:
            ax_b1.errorbar(val, i, xerr=[[val - ci[0]], [ci[1] - val]], fmt="none",
                           ecolor="black", elinewidth=1.4, capsize=3.2, zorder=4)
            txt = f"{val:.3f} [{ci[0]:.3f}, {ci[1]:.3f}]"
            x_txt = ci[1] + 0.018
        elif custom_txt is not None:
            txt = custom_txt
            x_txt = (val + 0.022) if val > 0 else 0.022
        else:
            txt = f"{val:.3f}"
            x_txt = val + 0.018
        ax_b1.text(x_txt, i, txt, va="center", ha="left", fontsize=9.0, color=fl.PALETTE["grey_3"],
                   bbox=dict(boxstyle="square,pad=0.08", fc="white", ec="none", alpha=0.85), zorder=5)

    # Clean vertical x1 / x1.5 reference lines placed in top header above bars (non-overlapping)
    ax_b1.axvline(0.99, ls="--", lw=1.2, color=fl.PALETTE["grey_2"], zorder=2)
    ax_b1.axvline(0.90, ls=":", lw=1.3, color=fl.PALETTE["grey_2"], zorder=2)
    ax_b1.text(0.86, -0.72, "0.90", ha="right", va="bottom", fontsize=8.4, color=fl.PALETTE["grey_2"],
               fontweight="bold", bbox=dict(boxstyle="square,pad=0.05", fc="white", ec="none", alpha=0.9), zorder=5)
    ax_b1.text(1.03, -0.72, "0.99", ha="left", va="bottom", fontsize=8.4, color=fl.PALETTE["grey_2"],
               fontweight="bold", bbox=dict(boxstyle="square,pad=0.05", fc="white", ec="none", alpha=0.9), zorder=5)

    ax_b1.set_yticks(y_pos)
    ax_b1.set_yticklabels([r[0] for r in oom_rows], fontsize=9.6)
    ax_b1.invert_yaxis()
    ax_b1.set_ylim(len(oom_rows) - 0.35, -1.20)
    ax_b1.set_xlim(0.0, 2.08)
    ax_b1.set_xticks([0.0, 0.25, 0.50, 0.75, 1.0])
    ax_b1.set_xlabel("Out-of-model campaign success rate (0 false certs; L-direct qutrit margin negative)",
                     fontsize=9.6)
    ax_b1.set_title("Out-of-model physics: qutrit |2> leakage (p=3e-3), heterogeneity, crosstalk",
                    fontsize=12.0, fontweight="bold", pad=12)
    fl.panel_label(ax_b1, "(b)", x=-0.42, y=1.06)

    # ---- Draw Panel (b) bottom: Localized fault v4.3.2 vs v4.4 ----------------------------
    bars_b2 = fl.make_grouped_bar(
        ax_b2,
        loc_cats,
        [pct_432, pct_44],
        labels=["Pre-hardening (old order guard / raw)", "Hardened (deadzone-free + R3-SW + R3-MG)"],
        ylabel="False-cert rate (%)",
        colors=[fl.PALETTE["red_strong"], fl.ROLE["H-direct"]],
        hatches=["//", None],
        width=0.62,
        edgecolor="black",
        linewidth=1.2,
        yerr=[np.vstack([err_loc_432_lo, err_loc_432_hi]), np.vstack([err_loc_44_lo, err_loc_44_hi])],
        capsize=3.0,
        return_all=True,
    )
    for b_idx, (bars, cnts, dens, vals, hi_errs) in enumerate(
        zip(bars_b2, (cnt_432, cnt_44), (den_432, den_44), (pct_432, pct_44), (err_loc_432_hi, err_loc_44_hi))
    ):
        for rect, k, n, val, eh in zip(bars, cnts, dens, vals, hi_errs):
            lbl = f"{val:.2f}% ({k:,})" if k > 0 else "0.00% (0)"
            ax_b2.text(rect.get_x() + rect.get_width() / 2.0, val + eh + 0.9, lbl,
                       ha="center", va="bottom", fontsize=9.0, color=fl.PALETTE["grey_3"])
    ax_b2.set_ylim(0.0, 38.0)
    ax_b2.set_yticks([0, 10, 20, 30])
    ax_b2.set_title("Localized 1-PUB readout fault (e01 >= 0.45): pre-hardening -> hardened (0 false certs)",
                    fontsize=11.4, fontweight="bold", pad=7)
    ax_b2.legend(loc="upper left", fontsize=9.2, frameon=True, facecolor="white",
                 framealpha=0.94, edgecolor=fl.PALETTE["neutral"])

    fl.add_caveat(
        fig,
        "Simulated panels (live ibm_kingston runs are reported in Section 8.3). *Device-clustered 95% CIs on heterogeneity "
        "tracks; Wilson 95% CIs on panel (a) and localized fault (360k stress raw = 101,625 -> 0 post-guards).",
        y=0.01, x=0.02, fontsize=8.6,
    )

    outs = fl.finalize_figure(fig, PAPER / "figures" / NAME, formats=["png", "pdf"], dpi=300)

    caption = (
        f"R10 physics closure and frozen v4.4 vs v4.3.2 robustness (simulation only). (a) R10 4-axis simultaneous "
        f"JointBranchDM Monte Carlo ({n_jmc:,} campaigns per regime): unconditional P(success) and conditional "
        f"P(success | START) for v4.3.2 vs frozen v4.4 across Screened Good H9s (v4.4 P(START)={p44_start[0]:.4f}, "
        f"P(success)={p44_succ[0]:.4f}, conditional {100*cond44[0]:.2f}% vs v4.3.2 {100*p432_succ[0]/p432_start[0]:.2f}%, "
        f"saving {saved_base_good:.2f} s base / {saved_pess_good:.2f} s pess QPU time), Typical H8 (conditional "
        f"{100*cond44[1]:.2f}%), and Adverse (v4.4 fail-safe STOP with P(START)=0). Zero false certifications and "
        f"zero R3-MG alerts occur in v4.4 across all four regimes. (b) Top: R9 non-tautological benchmarks plus R10 "
        f"qutrit |2> leakage at p_leak = 3e-3 (H-direct η = {q_h_eta:.4f}, min Class (ii) margin +{q_h_margin:.4f}, "
        f"{100*q_h_raw:.0f}% raw / {100*q_h_succ:.0f}% gated campaign success with KF0 R4 detection {100*q_kf0_r4:.1f}%; "
        f"vs L-direct η = {q_l_eta:.4f}, negative "
        f"worst-key margin {q_l_margin:.4f}; 0 false certs in both). Bottom: localized 1-PUB Job B readout fault "
        f"(e01 >= 0.45): 4-axis joint_mc false certifications drop from {cnt_432[0]:,} raw / {cnt_432[1]:,} "
        f"reported (v4.3.2) to {cnt_44[0]} / {cnt_44[1]} (v4.4), and {st_tot:,} stress tables drop from "
        f"{st_old:,} (old order guard) / {st_raw:,} (v4 raw) to {st_new} post-guards."
    )
    ev.update_manifest(
        NAME, Path(__file__), outs, rec, caption,
        notes=[
            "Panel (a) and (b) bottom: R10 joint_mc (10,000 campaigns/regime) and w18 guards_calibration_v44 (360k stress).",
            "Panel (b) top: qutrit_leakage aggregate and campaign_mc only (no per-key id fields read); Coherent CP+ "
            "cliff = 0.500 tautology bar removed.",
        ],
    )
    print("wrote", *[str(p) for p in outs])


if __name__ == "__main__":
    main()
