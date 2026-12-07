"""Figure 12: Campaign v4.2 vs frozen v4.3 in-model H3 performance and R9 out-of-model robustness
(H-direct / T5 / (4,4), N_T = 8,192, r = 11; simulation only).

Panel (a): Full registered procedure P(all 10 targets certified, 0 false certifications) comparing
campaign v4.2 (V-eval5, NOT REACHED due to uncalibrated P1 probe rule F8) and frozen campaign v4.3
(V-eval6, REACHED in-model conditionally) across the three H3 target scenarios (K-median, K-layered,
K-median x1.5), with Wilson 95% intervals and the H3 thresholds (0.99, 0.95, 0.90).

Panel (b): Out-of-model robustness beyond SPEC (REPORT_R9.md, checker-verified values only):
  Top: campaign success probability P(all 10 certified, 0 false) under heterogeneity (H9s shared-day
  placement selection and H8 random day, with device-clustered 95% CIs), crosstalk bundles (plausible
  f_eq = 1.16 and pessimistic f_eq = 1.42 at K-median x1.5), and coherent controlled-phase error at
  its p50 cliff (phi = 0.093 rad).  All five out-of-model rows have 0 false certifications (fail-safe).
  Bottom: localized Job B one-PUB readout-discriminator failure (e01 >= 0.45), which breaks class (ii)
  and reaches the referee: checker-verified false-certification rate before (v4.1) vs after (v4.2/v4.3)
  duplicate-key blocking, with Wilson 95% intervals.

Evidence (read-only):
  r6_m4_redesign/verification/v_eval5/results.json          (V-eval5 verdict & scope check)
  r6_m4_redesign/verification/v_eval5_parts/H3H5/results.json (v4.2 H3 honest rows; laws not read)
  r6_m4_redesign/verification/v_eval6_parts/H3H5/results.json (v4.3 H3 required targets & totals)
  r9_robustness/results.json                                (checker-verified R9 track headlines)
No file-ID-bearing subtree is read or drawn.  Simulation only; nothing was run on hardware.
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
VE5 = "r6_m4_redesign/verification/v_eval5/results.json"
VE5_H3 = "r6_m4_redesign/verification/v_eval5_parts/H3H5/results.json"
VE6_H3 = "r6_m4_redesign/verification/v_eval6_parts/H3H5/results.json"
R9 = "r9_robustness/results.json"


def _parse_frac(s: str) -> tuple[int, int]:
    m = re.match(r"^(\d+)/(\d+)", str(s))
    if not m:
        raise ValueError(f"cannot parse k/n from {s!r}")
    return int(m.group(1)), int(m.group(2))


def main():
    rec = ev.Recorder()
    ve5 = rec.json(VE5)
    ve5_h3 = rec.json(VE5_H3)
    ve6_h3 = rec.json(VE6_H3)
    r9 = rec.json(R9)

    if ve5["verdict"] != "NOT REACHED" or ve5["ibm_submissions"] != 0:
        raise ValueError("unexpected V-eval5 verdict or submission count")
    if ve6_h3["verdicts"]["H3"] != "MET":
        raise ValueError("V-eval6 H3 verdict is not MET")
    if r9["simulation_only"] is not True or r9["ibm_run_performed"] is not False:
        raise ValueError("R9 results not marked simulation-only")

    # ---- Panel (a) data: v4.2 vs v4.3 H3 required scenarios -------------------------------
    scens = [
        ("K-median", "K-median"),
        ("K-layered", "K-layered"),
        ("K-median-x1.5", "K-median\n×1.5"),
    ]
    p42, p43, thr = [], [], []
    err42_lo, err42_hi, err43_lo, err43_hi = [], [], [], []
    for key, _ in scens:
        r42 = ve5_h3["H3"][f"honest|{key}"]
        r43 = ve6_h3["H3"]["required_targets"][key]
        v42, v43 = float(r42["P"]), float(r43["p_success"])
        w42 = [float(r42["wilson95"][0]), float(r42["wilson95"][1])]
        w43 = [float(r43["wilson95"][0]), float(r43["wilson95"][1])]
        p42.append(v42)
        p43.append(v43)
        thr.append(float(r43["threshold"]))
        err42_lo.append(max(0.0, v42 - w42[0]))
        err42_hi.append(max(0.0, w42[1] - v42))
        err43_lo.append(max(0.0, v43 - w43[0]))
        err43_hi.append(max(0.0, w43[1] - v43))

    h3_42_tot = sum(int(ve5_h3["H3"][k]["n"]) for k in ve5_h3["H3"].keys())
    h3_42_fc = sum(int(ve5_h3["H3"][k]["reported_false"]) for k in ve5_h3["H3"].keys())
    h3_43_tot = int(ve6_h3["H3"]["totals"]["total_campaigns"])
    h3_43_fc = int(ve6_h3["H3"]["totals"]["total_false_reported_campaigns"])
    if h3_42_fc != 0 or h3_43_fc != 0:
        raise ValueError("unexpected nonzero false certification in H3 totals")

    # ---- Panel (b) top data: R9 checker-verified out-of-model P(success) ------------------
    xt = r9["tracks"]["crosstalk"]["confirmed_headlines"]["bundles"]
    xt_plaus_feq = float(xt["plausible"]["f_eq"])
    xt_plaus_x = float(xt["plausible"]["x1_5_checker"])
    xt_pess_feq = float(xt["pessimistic"]["f_eq"])
    xt_pess_x = float(xt["pessimistic"]["x1_5"])

    het = r9["tracks"]["hetero"]
    h8 = het["confirmed_headlines"]["heron_mix_H8"]["checker_400dev"]
    h8_p = float(h8["p_success"])
    h8_ci = [float(h8["cluster_ci95"][0]), float(h8["cluster_ci95"][1])]
    m_h9 = re.search(r"0\.(\d+) \[([0-9.]+), ([0-9.]+)\]", str(het["discrepancies"][0]["checker"]))
    if not m_h9:
        raise ValueError("cannot parse H9s checker CI")
    h9s_p = float("0." + m_h9.group(1))
    h9s_ci = [float(m_h9.group(2)), float(m_h9.group(3))]

    coh = r9["tracks"]["coherent"]["confirmed_headlines"]["k_median_limits_rad"]["CP_plus"]
    cp_p50_lo, cp_p50_hi = float(coh["p50_range"][0]), float(coh["p50_range"][1])
    cp_p50_mid = 0.5 * (cp_p50_lo + cp_p50_hi)

    oom_rows = [
        ("Hetero H9s (shared-day sel.)*", h9s_p, h9s_ci, fl.PALETTE["teal"], None),
        ("Hetero H8 (random day)*", h8_p, h8_ci, fl.PALETTE["blue_secondary"], None),
        (f"Crosstalk plausible ($f_{{\\mathrm{{eq}}}}$={xt_plaus_feq:.2f}, ×1.5)", xt_plaus_x, None, fl.PALETTE["blue_main"], None),
        (f"Coherent CP+ cliff ($\\varphi$={cp_p50_mid:.3f} rad)*", 0.50, None, fl.PALETTE["violet"], "//"),
        (f"Crosstalk pessimistic ($f_{{\\mathrm{{eq}}}}$={xt_pess_feq:.2f}, ×1.5)", xt_pess_x, None, fl.PALETTE["red_strong"], None),
    ]

    # ---- Panel (b) bottom data: localized Job B readout failure false-cert rate -----------
    drf = r9["tracks"]["drift"]["confirmed_headlines"]["readout_failure_one_pub_window_job_b"]
    drf_keys = [("e01_0.5", "$e_{01}$ = 0.5"), ("e01_0.6", "$e_{01}$ = 0.6"), ("e01_0.7", "$e_{01}$ = 0.7")]
    d41_pct, d42_pct = [], []
    d41_err_lo, d41_err_hi, d42_err_lo, d42_err_hi = [], [], [], []
    d_counts = []
    for k, _ in drf_keys:
        k41, n41 = _parse_frac(drf[k]["v41_checker"])
        k42, n42 = _parse_frac(drf[k]["v42_rule_a_checker"])
        if n41 != n42:
            raise ValueError(f"drift denominator mismatch at {k}")
        p1, p2 = k41 / n41, k42 / n42
        lo1, hi1 = fl.wilson_interval(k41, n41)
        lo2, hi2 = fl.wilson_interval(k42, n42)
        d41_pct.append(100.0 * p1)
        d42_pct.append(100.0 * p2)
        d41_err_lo.append(100.0 * max(0.0, p1 - lo1))
        d41_err_hi.append(100.0 * max(0.0, hi1 - p1))
        d42_err_lo.append(100.0 * max(0.0, p2 - lo2))
        d42_err_hi.append(100.0 * max(0.0, hi2 - p2))
        d_counts.append((k41, k42, n41))

    # ---- Build figure ---------------------------------------------------------------------
    fl.apply_publication_style(fl.FigureStyle(font_size=13, axes_linewidth=1.8))
    fig = fl.plt.figure(figsize=(16.4, 7.0))
    outer = gridspec.GridSpec(1, 2, figure=fig, width_ratios=[0.96, 1.24], wspace=0.56,
                              left=0.055, right=0.985, top=0.90, bottom=0.14)
    ax_a = fig.add_subplot(outer[0, 0])
    right = gridspec.GridSpecFromSubplotSpec(2, 1, subplot_spec=outer[0, 1],
                                            height_ratios=[1.22, 1.0], hspace=0.52)
    ax_b1 = fig.add_subplot(right[0, 0])
    ax_b2 = fig.add_subplot(right[1, 0])

    # ---- Draw Panel (a) -------------------------------------------------------------------
    cats_a = [lab for _, lab in scens]
    containers = fl.make_grouped_bar(
        ax_a,
        cats_a,
        [p42, p43],
        labels=["v4.2 (V-eval5; F8 uncalibrated)", "v4.3 (V-eval6; F8 calibrated)"],
        ylabel="P(all 10 targets certified, 0 false)",
        colors=[fl.PALETTE["red_2"], fl.ROLE["H-direct"]],
        hatches=["//", None],
        width=0.66,
        edgecolor="black",
        linewidth=1.3,
        yerr=[np.vstack([err42_lo, err42_hi]), np.vstack([err43_lo, err43_hi])],
        capsize=3.5,
        return_all=True,
    )
    for bars, vals, hi_errs in zip(containers, (p42, p43), (err42_hi, err43_hi)):
        for rect, val, eh in zip(bars, vals, hi_errs):
            ax_a.text(rect.get_x() + rect.get_width() / 2.0, val + eh + 0.018, f"{val:.4f}",
                      ha="center", va="bottom", fontsize=10.2, color=fl.PALETTE["grey_3"])

    # Per-scenario H3 target guide segments with crisp white-backed badges (no bar/panel overlap)
    for i, t in enumerate(thr):
        ax_a.plot([i - 0.40, i + 0.40], [t, t], ls="--", lw=1.6, color=fl.PALETTE["grey_3"], zorder=5)
        y_badge = t - 0.055 if i < 2 else t - 0.06
        ax_a.text(i, y_badge, f"H3 ≥ {t:.2f}", ha="center", va="top", fontsize=9.2,
                  color=fl.PALETTE["grey_3"], fontweight="bold",
                  bbox=dict(boxstyle="round,pad=0.16", fc="white", ec=fl.PALETTE["neutral"], lw=0.8, alpha=0.92),
                  zorder=6)

    # Callout highlighting F8 fix on K-median x1.5
    b42_x = containers[0][2]
    b43_x = containers[1][2]
    ax_a.annotate(
        f"F8 fix:\n{p42[2]:.4f} → {p43[2]:.4f}",
        xy=(b43_x.get_x() + b43_x.get_width() * 0.12, 0.78),
        xytext=(b42_x.get_x() + b42_x.get_width() * 0.48, 0.56),
        ha="center", va="center", fontsize=10.0, fontweight="bold", color=fl.PALETTE["green_4"],
        bbox=dict(boxstyle="round,pad=0.25", fc="#F3FAF3", ec=fl.PALETTE["green_4"], lw=1.1),
        arrowprops=dict(arrowstyle="->", color=fl.PALETTE["green_4"], lw=1.7, connectionstyle="arc3,rad=-0.18"),
        zorder=7,
    )

    ax_a.set_ylim(0.0, 1.32)
    ax_a.set_xlim(-0.52, 2.52)
    ax_a.set_yticks([0.0, 0.2, 0.4, 0.6, 0.8, 1.0])
    ax_a.set_title("In-model H3: v4.2 vs frozen v4.3", fontsize=13.5, fontweight="bold", pad=10)
    ax_a.legend(loc="upper center", bbox_to_anchor=(0.50, 0.995), fontsize=10.0, ncol=1, frameon=True,
                facecolor="white", framealpha=0.95, edgecolor=fl.PALETTE["neutral"])
    ax_a.text(0.50, 0.04, f"0 false certs: {h3_42_tot:,} (v4.2) & {h3_43_tot:,} (v4.3) campaigns",
              transform=ax_a.transAxes, ha="center", va="bottom", fontsize=9.2, color=fl.PALETTE["grey_3"],
              bbox=dict(boxstyle="round,pad=0.22", fc="white", ec=fl.PALETTE["neutral"], lw=0.9, alpha=0.94),
              zorder=7)
    fl.panel_label(ax_a, "(a)", x=-0.14, y=1.03)

    # ---- Draw Panel (b) top: Out-of-model campaign success --------------------------------
    y_pos = np.arange(len(oom_rows))
    for i, (lab, val, ci, col, hat) in enumerate(oom_rows):
        ax_b1.barh(i, val, height=0.60, color=col, edgecolor="black", linewidth=1.1, hatch=hat, zorder=3)
        if ci is not None:
            ax_b1.errorbar(val, i, xerr=[[val - ci[0]], [ci[1] - val]], fmt="none",
                           ecolor="black", elinewidth=1.4, capsize=3.5, zorder=4)
            txt = f"{val:.3f} [{ci[0]:.3f}, {ci[1]:.3f}]"
            x_txt = ci[1] + 0.018
        elif val == 0.0:
            txt = "0.000 (fail-safe STOP)"
            x_txt = 0.025
        elif "CP+" in lab:
            txt = f"0.500 (cliff p50)"
            x_txt = val + 0.018
        else:
            txt = f"{val:.3f}"
            x_txt = val + 0.018
        ax_b1.text(x_txt, i, txt, va="center", ha="left", fontsize=9.8, color=fl.PALETTE["grey_3"], zorder=5)

    ax_b1.axvline(0.90, ls="--", lw=1.4, color=fl.PALETTE["grey_2"], zorder=2)
    ax_b1.text(0.915, len(oom_rows) - 0.50, "H3 ×1.5 (0.90)", ha="left", va="bottom",
               fontsize=8.8, color=fl.PALETTE["grey_2"],
               bbox=dict(boxstyle="round,pad=0.14", fc="white", ec="none", alpha=0.85), zorder=5)
    ax_b1.set_yticks(y_pos)
    ax_b1.set_yticklabels([r[0] for r in oom_rows], fontsize=10.3)
    ax_b1.invert_yaxis()
    ax_b1.set_xlim(0.0, 1.38)
    ax_b1.set_xticks([0.0, 0.25, 0.50, 0.75, 1.0])
    ax_b1.set_xlabel("Out-of-model campaign P(all 10 certified, 0 false)  [0 false certs in all 5 rows]", fontsize=10.6)
    ax_b1.set_title("Out-of-model robustness beyond SPEC (REPORT_R9, checker-verified)",
                    fontsize=13.0, fontweight="bold", pad=10)
    fl.panel_label(ax_b1, "(b)", x=-0.42, y=1.06)

    # ---- Draw Panel (b) bottom: Drift localized readout failure false-cert rate -----------
    cats_b2 = [lab for _, lab in drf_keys]
    bars_b2 = fl.make_grouped_bar(
        ax_b2,
        cats_b2,
        [d41_pct, d42_pct],
        labels=["v4.1 (no duplicate-key block)", "v4.2 / v4.3 (duplicate-key block)"],
        ylabel="False-cert rate (%)",
        colors=[fl.PALETTE["red_strong"], fl.PALETTE["blue_main"]],
        hatches=["//", None],
        width=0.62,
        edgecolor="black",
        linewidth=1.2,
        yerr=[np.vstack([d41_err_lo, d41_err_hi]), np.vstack([d42_err_lo, d42_err_hi])],
        capsize=3.0,
        return_all=True,
    )
    for bars, vals, hi_errs in zip(bars_b2, (d41_pct, d42_pct), (d41_err_hi, d42_err_hi)):
        for rect, val, eh in zip(bars, vals, hi_errs):
            ax_b2.text(rect.get_x() + rect.get_width() / 2.0, val + eh + 0.55, f"{val:.2f}%",
                       ha="center", va="bottom", fontsize=9.8, color=fl.PALETTE["grey_3"])
    ax_b2.set_ylim(0.0, 20.5)
    ax_b2.set_yticks([0, 5, 10, 15, 20])
    ax_b2.set_title("Drift exception: 1-PUB Job B readout-discriminator failure ($e_{01} \\geq 0.45$)",
                    fontsize=11.5, fontweight="bold", pad=7)
    ax_b2.legend(loc="upper left", fontsize=9.8, frameon=True, facecolor="white",
                 framealpha=0.94, edgecolor=fl.PALETTE["neutral"])

    fl.add_caveat(
        fig,
        "Simulation only (checker-verified); nothing was run on hardware.  "
        "*PARTLY CONFIRMED R9 tracks (checker values plotted; device-clustered 95% CIs on H8/H9s; "
        "Wilson 95% CIs on panels (a) and drift).",
        y=0.01, x=0.02, fontsize=8.8,
    )

    outs = fl.finalize_figure(fig, PAPER / "figures" / NAME, formats=["png", "pdf"], dpi=300)

    caption = (
        f"Campaign v4.2 vs frozen v4.3 in-model performance and out-of-model robustness beyond SPEC "
        f"(simulation only, checker-verified). (a) Full registered procedure P(all 10 targets certified, "
        f"0 false) in V-eval5 (v4.2, {h3_42_tot:,} campaigns, 0 false) vs V-eval6 (frozen v4.3, "
        f"{h3_43_tot:,} campaigns, 0 false) across K-median ({p42[0]:.4f} vs {p43[0]:.4f}, threshold "
        f"{thr[0]:.2f}), K-layered ({p42[1]:.4f} vs {p43[1]:.4f}, threshold {thr[1]:.2f}), and "
        f"K-median x1.5 ({p42[2]:.4f} vs {p43[2]:.4f}, threshold {thr[2]:.2f}); calibrating probe rule "
        f"F8 in H-D8 removes the false-stop cliff at x1.5. (b) Out-of-model R9 robustness (REPORT_R9.md, "
        f"checker-verified). Top: campaign success with 0 false certifications under shared-day placement "
        f"selection H9s ({h9s_p:.3f}, clustered 95% CI [{h9s_ci[0]:.3f}, {h9s_ci[1]:.3f}], PARTLY CONFIRMED), "
        f"random-day heterogeneity H8 ({h8_p:.3f}, [{h8_ci[0]:.3f}, {h8_ci[1]:.3f}]), plausible crosstalk "
        f"(f_eq = {xt_plaus_feq:.2f}, x1.5: {xt_plaus_x:.3f}), coherent CP+ p50 cliff (phi = "
        f"{cp_p50_lo:.4f}-{cp_p50_hi:.4f} rad, PARTLY CONFIRMED), and pessimistic crosstalk (f_eq = "
        f"{xt_pess_feq:.2f}, x1.5: {xt_pess_x:.3f}, fail-safe STOP). Bottom: localized 1-PUB Job B "
        f"readout-discriminator failure (e01 >= 0.45) breaks class (ii) and reaches the referee; "
        f"duplicate-key blocking cuts reported false certifications from {d41_pct[0]:.2f}%/{d41_pct[1]:.2f}%/"
        f"{d41_pct[2]:.2f}% (v4.1) to {d42_pct[0]:.2f}%/{d42_pct[1]:.2f}%/{d42_pct[2]:.2f}% (v4.2/v4.3)."
    )
    ev.update_manifest(
        NAME, Path(__file__), outs, rec, caption,
        notes=[
            "Panel (a): V-eval5 (v4.2) and V-eval6 (v4.3) independent verifier full-procedure H3 results; "
            "v_eval5_parts/H3H5 laws subtree is not read.",
            "Panel (b): checker-verified R9 values only (PARTLY CONFIRMED tracks marked with * and "
            "device-clustered 95% CIs used for H8/H9s).",
        ],
    )
    print("wrote", *[str(p) for p in outs])


if __name__ == "__main__":
    main()
