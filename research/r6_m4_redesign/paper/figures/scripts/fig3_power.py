"""Figure 3: rule-S certification probability versus shots per key (worst key and
range over the 10 keys) for L-direct and H-direct under K-median and K-layered.

Evidence (read-only):
  r6_m4_redesign/w6_rigorous/out/s5_power.json   per-key MC estimates (2,000 trials per point)
  r6_m4_redesign/w7_campaign/out/s3_oc.json      L-direct campaign v3 N_T distribution
  r6_m4_redesign/verification/v_eval2/out/e6_D.json  independent worst-key P(cert), L-direct K-median
  r6_m4_redesign/MILESTONE.md                    criterion D threshold
  r6_m4_redesign/MILESTONE_H.md                  H-direct fixed N_T (decision H-D1)
Simulation-only, assumed noise model.
"""
from __future__ import annotations

import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

PAPER = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PAPER))
import evlib as ev  # noqa: E402
import figlib as fl  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.ticker import FixedLocator, NullFormatter  # noqa: E402

NAME = "fig3_power"
DESIGNS = {"L-direct/T5/(4,4)": ("L-direct", fl.ROLE["L-direct"]),
           "H-direct/T5/(4,4)": ("H-direct", fl.ROLE["H-direct-line"])}
SCENARIOS = ["K-median", "K-layered"]


def key_curves(rows, design, scenario):
    """Per-key {N: mean p} from the bisection histories and the fixed grid."""
    out = {}
    for r in rows:
        if r["design"] != design or r["scenario"] != scenario:
            continue
        acc = defaultdict(list)
        for hist in ("N90_hist", "N99_hist"):
            for pair in r[hist]:
                acc[int(pair[0])].append(float(pair[1]))
        for n, g in r["grid"].items():
            acc[int(n)].append(float(g["p_cert"]))
        out[r["d"]] = {n: float(np.mean(v)) for n, v in sorted(acc.items())}
    return out


def envelope(curves, n_dense=400):
    """Worst/best key P(cert) on a dense log grid inside the common N range."""
    lo = max(min(c) for c in curves.values())
    hi = min(max(c) for c in curves.values())
    grid = np.geomspace(lo, hi, n_dense)
    mat = []
    for c in curves.values():
        ns = np.array(list(c.keys()), dtype=float)
        ps = np.array(list(c.values()), dtype=float)
        mat.append(np.interp(np.log(grid), np.log(ns), ps))
    mat = np.array(mat)
    return grid, mat.min(axis=0), mat.max(axis=0)


def main():
    rec = ev.Recorder()
    pw = rec.json("r6_m4_redesign/w6_rigorous/out/s5_power.json")
    oc = rec.json("r6_m4_redesign/w7_campaign/out/s3_oc.json")
    e6 = rec.json("r6_m4_redesign/verification/v_eval2/out/e6_D.json")
    crit = ev.milestone_constants(rec)
    hd1 = ev.m4h_constants(rec)["HD1_fixed_NT"]
    trials = pw["trials"]
    rows = list(pw["rows"])

    fl.apply_publication_style(fl.FigureStyle(font_size=16, axes_linewidth=2))
    fig, axes = fl.create_subplots(1, 2, figsize=(15.5, 5.8), sharey=True,
                                   gridspec_kw={"wspace": 0.1})
    n90_text = {}
    label_pos = {  # (x multiplier, dy, ha) per design for the N90 label next to its diamond
        "L-direct": (1.07, -0.075, "left"),
        "H-direct": (1.07, -0.075, "left"),
    }
    for ax, scen in zip(axes, SCENARIOS):
        for design, (lab, col) in DESIGNS.items():
            curves = key_curves(rows, design, scen)
            # thin line per key through its evaluated points (key order, unlabelled)
            for c in curves.values():
                ax.plot(list(c.keys()), list(c.values()), "-", marker="o", ms=2.8, lw=0.9,
                        color=col, alpha=0.28, zorder=2)
            grid, worst, _best = envelope(curves)
            fl.make_trend(ax, grid, [worst], [f"{lab}, worst key"], colors=[col],
                          show_shadow=False, linewidth=3.0, zorder=4)
            n90 = pw["summary"][f"{design}|{scen}"]["N90_worst"]
            n90_text[(lab, scen)] = n90
            ax.plot([n90], [crit["D_p_cert"]], marker="D", ms=8.5, mfc="white", mec=col, mew=2.2,
                    zorder=6)
            mx, dy, ha = label_pos[lab]
            ax.text(n90 * mx, crit["D_p_cert"] + dy, f"N90 = {fl.fmt_int(n90)}", fontsize=12,
                    color=col, ha=ha, va="center", zorder=7,
                    bbox=dict(facecolor="white", edgecolor="none", pad=1.0, alpha=0.85))

        # criterion D threshold
        ax.axhline(crit["D_p_cert"], color=fl.ROLE["limit"], lw=1.3, ls=(0, (5, 3)), zorder=1)
        ax.text(50000, crit["D_p_cert"] + 0.015, f"criterion D: P ≥ {crit['D_p_cert']:g}",
                fontsize=11, color=fl.ROLE["limit"], va="bottom", ha="right")
        # H-direct fixed N_T chosen by decision H-D1 for campaign v4 (not yet registered; audit v0.1 M2)
        ax.axvline(hd1, color=fl.ROLE["H-direct-line"], lw=1.8, ls=(0, (2, 2)), zorder=1)
        ax.text(hd1 * 1.07, 0.04, f"H-direct fixed\nN_T = {fl.fmt_int(hd1)}\n(decision H-D1)", fontsize=11,
                color=fl.ROLE["H-direct-line"], va="bottom")
        # L-direct campaign v3: N_T chosen by the registered rule (share of runs)
        prow = [r for r in oc["protocol_rows"] if r["scenario"] == scen and r["tag"] == "main"][0]
        hist = {int(k): v for k, v in prow["N_T_hist"].items()}
        total = prow["trials"]
        lines = []
        for n_t, cnt in sorted(hist.items()):
            frac = cnt / total
            share = f"{100 * frac:.0f}%" if frac >= 0.005 else "<1%"
            if n_t > 0:
                ax.plot([n_t], [1.07], marker="v", ms=4 + 14 * np.sqrt(frac),
                        color=fl.ROLE["L-direct"], zorder=6, clip_on=False)
                lines.append(f"{n_t:>6,}: {share}")
            else:
                lines.append(f"STOP: {100 * frac:.1f}%")
        txt = (f"L-direct campaign v3,\nN_T chosen in {total:,} runs\n" + "\n".join(lines))
        ax.text(12500, 0.68, txt, fontsize=10.5, color=fl.ROLE["L-direct"], va="top",
                ha="left", linespacing=1.25)
        ax.set_xscale("log", base=2)
        ax.set_xlim(230, 52000)
        ax.xaxis.set_major_locator(FixedLocator([256, 1024, 4096, 16384]))
        ax.set_xticklabels(["256", "1,024", "4,096", "16,384"])
        ax.xaxis.set_minor_locator(FixedLocator([512, 2048, 8192, 32768]))
        ax.xaxis.set_minor_formatter(NullFormatter())
        ax.set_ylim(-0.02, 1.17)
        ax.set_yticks([0, 0.2, 0.4, 0.6, 0.8, 0.9, 1.0])
        ax.set_xlabel("Shots per key N")
        ax.set_title(f"{scen} noise", fontsize=15, pad=16)

    # independent V-eval2 checks (L-direct, K-median, worst key, 10^4 trials per key)
    vx, vy = [], []
    for n, g in e6["fixed"].items():
        vx.append(int(n))
        vy.append(g["min_p"])
    vtr = {g["trials_per_key"] for g in e6["fixed"].values()}
    axes[0].plot(vx, vy, linestyle="none", marker="*", ms=15, mfc="white",
                 mec=fl.PALETTE["grey_3"], mew=1.5, zorder=8)

    axes[0].set_ylabel("P(certified), rule S")
    fl.panel_label(axes[0], "(a)", x=-0.1, y=1.02)
    fl.panel_label(axes[1], "(b)", x=-0.03, y=1.02)
    handles = [Line2D([], [], color=fl.ROLE["L-direct"], lw=2.8,
                      label="L-direct, worst key (interpolated)"),
               Line2D([], [], color=fl.ROLE["H-direct-line"], lw=2.8,
                      label="H-direct, worst key (interpolated)"),
               Line2D([], [], ls="-", lw=0.9, marker="o", ms=4, color=fl.PALETTE["grey_1"],
                      alpha=0.6, label=f"each key: MC points ({fl.fmt_int(trials)} trials)"),
               Line2D([], [], ls="none", marker="*", ms=13, mfc="white",
                      mec=fl.PALETTE["grey_3"], label=f"V-eval2 independent, worst key "
                                                      f"({fl.fmt_int(min(vtr))} trials/key)"),
               Line2D([], [], ls="none", marker="v", ms=10, color=fl.ROLE["L-direct"],
                      label="L-direct campaign v3: N_T chosen by registered rule (share of runs)")]
    fig.legend(handles=handles, loc="lower center", ncol=3, bbox_to_anchor=(0.5, -0.13),
               fontsize=12, columnspacing=1.6)
    fl.add_caveat(fig, fl.SIM_CAVEAT, y=-0.17)
    outs = fl.finalize_figure(fig, PAPER / "figures" / NAME, formats=["png", "pdf"], dpi=300)

    caption = (
        "Power of rule S (frozen preregistration v2, alpha1 = alpha2 = 1e-7). Probability that the true key is "
        "certified versus shots per key under (a) K-median and (b) K-layered noise. Thin lines join each key's "
        f"Monte Carlo estimates ({trials:,} trials per point, at the N values visited by the N90/N99 bisection; W6a); "
        "bold lines are their pointwise minimum (worst key, log-linear interpolation, no extrapolation beyond the "
        "N range evaluated for all keys). Diamonds mark the "
        f"worst-key N90 (L-direct {n90_text[('L-direct', 'K-median')]:,} / {n90_text[('L-direct', 'K-layered')]:,}; "
        f"H-direct {n90_text[('H-direct', 'K-median')]:,} / {n90_text[('H-direct', 'K-layered')]:,} shots). "
        f"Dashed horizontal line: criterion D (P >= {crit['D_p_cert']:g}); dotted vertical line: the H-direct fixed "
        f"N_T = {hd1:,} chosen by decision H-D1 for campaign v4 (not yet registered); triangles (size ~ share): N_T values chosen by the L-direct "
        "campaign-v3 rule in 10^4 simulated campaigns (shares printed above each panel). Stars: independent V-eval2 worst-key estimates for L-direct under K-median. "
        "Power is in-sample (statistic and visibilities were fitted to these simulated laws). Simulation only, "
        "assumed noise model."
    )
    ev.update_manifest(NAME, Path(__file__), outs, rec, caption,
                       notes=["Curves interpolate per-key MC points linearly in log N; no extrapolation "
                              "outside the N range evaluated for every key.",
                              "Per-key points are plotted unlabelled, in key order (not file-ID order)."])
    print("wrote", *[str(p) for p in outs])


if __name__ == "__main__":
    main()
