"""Figure 2: two-qubit gate (CZ) cost per key circuit by design, and the rule-R
break-even curve of the padded H-direct family (W4).

Evidence (read-only):
  r1_qasm_audit/out_s5_resources.json      original package circuit CZ count
  r6_m4_redesign/w4_eval/results.json       noiseless/cz_by_design (T5, (4,4))
  r6_m4_redesign/w4_eval/out/s5_breakeven.json  padded H-direct N90 curves
Simulation-only, assumed noise model.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

PAPER = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PAPER))
import evlib as ev  # noqa: E402
import figlib as fl  # noqa: E402
from matplotlib import transforms  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch, Rectangle  # noqa: E402

NAME = "fig2_resources"


def main():
    rec = ev.Recorder()
    r1 = rec.json("r1_qasm_audit/out_s5_resources.json")
    w4 = rec.json("r6_m4_redesign/w4_eval/results.json")
    be = rec.json("r6_m4_redesign/w4_eval/out/s5_breakeven.json")

    cz_pkg = r1["cz_total"]
    dstar = rec.regex("r6_m4_redesign/SPEC.md", r"package key is d\* = (\d+)", cast=int)
    czd = w4["noiseless"]["cz_by_design"]
    designs = [  # (label, cz_by_design key, colour, hatch)
        ("L-conj", "L-conj|T5|4,4", fl.ROLE["L-conj"], None),
        ("L-merged\n(structure-\nexposing)", "L-merged|T5|4,4", fl.ROLE["L-merged"], "//"),
        ("L-direct\n(judged)", "L-direct|T5|4,4", fl.ROLE["L-direct"], None),
        ("H-direct\n(recommended\nfor hardware)", "H-direct|T5|4,4", fl.ROLE["H-direct"], None),
    ]
    rng = {lab: (czd[k]["cz_range"][0], czd[k]["cz_range"][1]) for lab, k, _, _ in designs}
    cz_ldirect_ref = czd["L-direct|T5|4,4"]["cz_d7"]  # same key as the package circuit (d* = 7)

    fl.apply_publication_style(fl.FigureStyle(font_size=16, axes_linewidth=2))
    fig, axes = fl.create_subplots(1, 2, figsize=(15.5, 5.9),
                                   gridspec_kw={"width_ratios": [1.0, 1.55], "wspace": 0.28})

    # ---------------- (a) CZ per key circuit -------------------------------
    ax = axes[0]
    labels = [f"Original\npackage\n(key {dstar} only)"] + [d[0] for d in designs]
    colors = [fl.ROLE["package"]] + [d[2] for d in designs]
    hatches = [None] + [d[3] for d in designs]
    hi = [cz_pkg] + [rng[d[0]][1] for d in designs]
    lo = [cz_pkg] + [rng[d[0]][0] for d in designs]
    x = np.arange(len(labels))
    for i in range(len(labels)):
        ax.bar(x[i], hi[i], 0.68, color=colors[i], edgecolor="black", linewidth=1.5,
               hatch=hatches[i], zorder=2)
        if lo[i] != hi[i]:
            # lighter segment marks the spread over the 10 key circuits
            ax.bar(x[i], hi[i] - lo[i], 0.68, bottom=lo[i], color="white", alpha=0.55,
                   edgecolor="black", linewidth=1.0, zorder=3)
        txt = fl.fmt_int(hi[i]) if lo[i] == hi[i] else f"{lo[i]}–{hi[i]}"
        ax.annotate(txt, (x[i], hi[i]), xytext=(0, 4), textcoords="offset points",
                    ha="center", va="bottom", fontsize=13)
    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=12)
    ax.set_ylabel("CZ gates per key circuit")
    ax.set_ylim(0, cz_pkg * 1.16)
    factor = cz_pkg / cz_ldirect_ref
    ax.annotate("", xy=(x[3], cz_ldirect_ref * 1.05), xytext=(x[0] + 0.25, cz_pkg * 0.93),
                arrowprops=dict(arrowstyle="->", color=fl.PALETTE["grey_2"], lw=1.8,
                                connectionstyle="arc3,rad=-0.25"))
    ax.text(x[1] + 0.05, cz_pkg * 0.78,
            f"{factor:.1f}× fewer CZ\n(same key: {fl.fmt_int(cz_pkg)} → {cz_ldirect_ref})",
            fontsize=12, color=fl.PALETTE["grey_2"], ha="left", va="center")
    ax.legend(handles=[Patch(facecolor="white", edgecolor="black", alpha=0.55,
                             label="spread over keys 1–10")],
              loc="upper right", fontsize=11, handlelength=1.2)
    fl.panel_label(ax, "(a)", x=-0.2)
    ax.set_title("Exact circuits, T5 layout, (m_a, m_b) = (4, 4)", fontsize=13, pad=8)

    # ---------------- (b) break-even curve (rule R, padded H-direct) --------
    ax = axes[1]
    curves = be["curves"]
    styles = {"K-median": ("-", "o", fl.ROLE["H-direct-line"]),
              "K-good": ("--", "s", fl.PALETTE["teal"])}
    ymax_plot = 2.0e6
    base_cz = be["design"]["base_cz_d7"]
    for setting, (ls, mk, col) in styles.items():
        pts = curves[setting]["points"]
        czs = np.array([p["cz_d7"] for p in pts], dtype=float)
        n90 = np.array([p["n90_worst"] for p in pts], dtype=float)
        fin = np.isfinite(n90)
        ax.plot(czs[fin], n90[fin], ls, marker=mk, color=col, lw=2.4, ms=6.5, zorder=4,
                label=f"{setting}, padded circuits")
        if (~fin).any():
            ax.plot(czs[~fin], np.full((~fin).sum(), ymax_plot * 0.62), linestyle="none",
                    marker=r"$\uparrow$", ms=15, color=col, zorder=4)
        em = curves[setting]["emulated_below_base"]
        ecz = np.array([p["cz_effective_d7"] for p in em], dtype=float)
        en = np.array([p["n90_worst"] for p in em], dtype=float)
        ax.plot(np.r_[ecz, czs[0]], np.r_[en, n90[0]], ":", color=col, lw=1.8, zorder=3)
        ax.plot(ecz, en, linestyle="none", marker=mk, mfc="white", mec=col, mew=1.8, ms=6.5,
                zorder=4)
    ninf = [p["cz_d7"] for p in curves["K-median"]["points"] if not np.isfinite(p["n90_worst"])]
    ax.text(min(ninf), ymax_plot * 0.98, "K-median: not certifiable\n(N90 = ∞)", fontsize=11,
            color=fl.ROLE["H-direct-line"], ha="left", va="top")

    # reference shot budgets and crossings
    cross_keys = sorted(curves["K-median"]["crossings_worst_key"].keys(),
                        key=lambda k: int(k.split("=")[1]))
    for key in cross_keys:
        target = int(key.split("=")[1])
        ax.axhline(target, color=fl.ROLE["guide"], lw=1.2, ls=(0, (4, 3)), zorder=1)
        ax.text(150, target * 1.08, f"N90 = {target:,}", fontsize=11, color=fl.ROLE["guide"],
                va="bottom")
        for setting, (_, _, col) in styles.items():
            cz_cross = curves[setting]["crossings_worst_key"][key]["cz"]
            ax.plot([cz_cross], [target], marker="D", ms=8, mfc="white", mec=col, mew=2,
                    zorder=5)
            ax.annotate(f"{cz_cross:.0f}", (cz_cross, target), xytext=(4, -15),
                        textcoords="offset points", fontsize=11, color=col)

    # design CZ ranges as coloured bands along the bottom of the axis
    trans = transforms.blended_transform_factory(ax.transData, ax.transAxes)
    bands = [("H-direct", rng[designs[3][0]], fl.ROLE["H-direct"], None),
             ("L-merged", rng[designs[1][0]], fl.ROLE["L-merged"], "//"),
             ("L-direct", rng[designs[2][0]], fl.ROLE["L-direct"], None),
             ("L-conj", rng[designs[0][0]], fl.ROLE["L-conj"], None),
             ("package", (cz_pkg, cz_pkg), fl.ROLE["package"], None)]
    for j, (lab, (a, b), col, hat) in enumerate(bands):
        w = max(b - a, cz_pkg * 0.012)
        y0 = 0.035 if j % 2 == 0 else 0.095
        ax.add_patch(Rectangle(
            (a, y0), w, 0.045, transform=trans, facecolor=col, edgecolor="black", lw=1.0,
            hatch=hat, zorder=6, clip_on=False))
        ax.text(a + w / 2, y0 + 0.055, lab, transform=trans, ha="center", va="bottom",
                fontsize=10.5, zorder=6)
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlim(120, 3000)
    ax.set_ylim(60, ymax_plot)
    ax.set_xticks([150, 200, 300, 500, 700, 1000, 1500, 2000, 3000])
    ax.set_xticklabels(["150", "200", "300", "500", "700", "1000", "1500", "2000", "3000"])
    ax.set_xlabel(f"CZ gates in the circuit (padded H-direct family, reference key {dstar})")
    ax.set_ylabel("Worst-key N90 under rule R (shots per key)")
    handles = [Line2D([], [], color=styles["K-median"][2], ls="-", marker="o", lw=2.4,
                      label="K-median noise"),
               Line2D([], [], color=styles["K-good"][2], ls="--", marker="s", lw=2.4,
                      label="K-good noise"),
               Line2D([], [], color=fl.ROLE["guide"], ls=":", marker="o", mfc="white", lw=1.8,
                      label=f"below {base_cz} CZ: error-scaled emulation"),
               Line2D([], [], color=fl.ROLE["guide"], ls="none", marker="D", mfc="white",
                      mew=2, label="interpolated crossing")]
    ax.legend(handles=handles, loc="upper left", fontsize=11, ncol=2, columnspacing=1.0)
    fl.panel_label(ax, "(b)", x=-0.12)
    ax.set_title("Break-even: identity CZ pairs added to H-direct (W4, rule R)", fontsize=13, pad=8)

    fl.add_caveat(fig, fl.SIM_CAVEAT, y=-0.07)
    outs = fl.finalize_figure(fig, PAPER / "figures" / NAME, formats=["png", "pdf"], dpi=300)

    cross = curves["K-median"]["crossings_worst_key"]
    spread = max(max(p["cz_max"] - p["cz_d7"], p["cz_d7"] - p["cz_min"])
                 for s_ in styles for p in curves[s_]["points"])
    caption = (
        f"Two-qubit-gate cost and break-even. (a) CZ count per key circuit for the original package "
        f"circuit ({fl.fmt_int(cz_pkg)} CZ, key {dstar} only) and the redesigned (4,4) circuits on the T5 layout; "
        f"bars span the minimum to maximum over keys 1-10 (L-conj {rng[designs[0][0]][0]}-{rng[designs[0][0]][1]}, "
        f"L-merged {rng[designs[1][0]][0]}-{rng[designs[1][0]][1]} [structure-exposing, d readable from the "
        f"circuit, hatched], L-direct {rng[designs[2][0]][0]}-{rng[designs[2][0]][1]}, H-direct "
        f"{rng[designs[3][0]][0]}-{rng[designs[3][0]][1]}). (b) Worst-key N90 under rule R for H-direct circuits "
        f"padded with logically trivial CZ pairs (W4); K-median crossings at about {cross[cross_keys[0]]['cz']:.0f} "
        f"CZ (N90 = {int(cross_keys[0].split('=')[1]):,}) and {cross[cross_keys[1]]['cz']:.0f} CZ (N90 = {int(cross_keys[1].split('=')[1]):,}). Points below {base_cz} CZ (the unpadded key-{dstar} circuit) are an "
        f"error-scaled emulation (estimate); arrows mark N90 = infinity (rule R margin below its floor). The curve "
        f"was not recomputed under rule S. Simulation only, assumed noise model."
    )
    ev.update_manifest(NAME, Path(__file__), outs, rec, caption,
                       notes=[f"x-axis of (b) uses the CZ count of the key-{dstar} member of each padded family;"
                              f" the per-key spread is at most +-{spread} CZ (cz_min/cz_max in the evidence).",
                              "Per-key CZ values are shown only as ranges (no per-key or per-file values)."])
    print("wrote", *[str(p) for p in outs])


if __name__ == "__main__":
    main()
