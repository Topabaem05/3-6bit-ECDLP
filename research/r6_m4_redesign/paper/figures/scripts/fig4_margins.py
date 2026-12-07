"""Figure 4: class-(ii) margin of rule S versus noise degradation factor x_f for the
frozen statistic and the SPEC default statistic g (L-direct and H-direct).

Evidence (read-only):
  r6_m4_redesign/w6_rigorous/out/s5b_margins.json   margins on exact degraded laws
Margin of a statistic f on law Q with true key d:  min_{j != d} E_Q[f_d - f_j];
the plotted value is the minimum over the 10 keys.  "Normalised" divides by the
statistic's range (max f - min f) so that different statistics are comparable;
"raw" is the unnormalised value quoted in the report text.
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
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.ticker import FixedLocator, NullFormatter  # noqa: E402

NAME = "fig4_margins"
LINTHRESH = 1e-4


def setup_symlog(ax, lo, hi):
    ax.set_yscale("symlog", linthresh=LINTHRESH, linscale=0.6)
    ax.set_ylim(lo, hi)
    ticks = [-1e-2, -1e-3, -1e-4, 0, 1e-4, 1e-3, 1e-2, 1e-1]
    ax.yaxis.set_major_locator(FixedLocator([t for t in ticks if lo <= t <= hi]))
    ax.set_yticklabels([("0" if t == 0 else f"{'−' if t < 0 else ''}10$^{{{int(np.log10(abs(t)))}}}$")
                        for t in ticks if lo <= t <= hi])
    minors = []
    for dec in (1e-4, 1e-3, 1e-2):
        for m in range(2, 10):
            minors += [m * dec, -m * dec]
    ax.yaxis.set_minor_locator(FixedLocator([v for v in minors if lo <= v <= hi]))
    ax.yaxis.set_minor_formatter(NullFormatter())


def main():
    rec = ev.Recorder()
    mg = rec.json("r6_m4_redesign/w6_rigorous/out/s5b_margins.json")
    designs = [("L-direct/T5/(4,4)", "L-direct"), ("H-direct/T5/(4,4)", "H-direct")]
    stats = [("frozen", "frozen statistic (rule S v2)", fl.ROLE["rule S"], "-", "o"),
             ("SPEC_default_g", "SPEC default g (not deployed)", fl.ROLE["rule R"], "--", "s")]

    fl.apply_publication_style(fl.FigureStyle(font_size=16, axes_linewidth=2))
    fig, axes = fl.create_subplots(1, 3, figsize=(17.5, 5.6),
                                   gridspec_kw={"wspace": 0.32, "width_ratios": [1, 1, 1]})
    lo, hi = -3e-2, 2.5e-1
    extracted = {}
    for ax, (dkey, dlab) in zip(axes[:2], designs):
        rows = list(mg["designs"][dkey])
        f = np.array([r["f"] for r in rows], dtype=float)
        for skey, slab, col, ls, mk in stats:
            y = np.array([r[skey]["margin_min_normalised"] for r in rows], dtype=float)
            nneg = [r[skey]["n_keys_negative"] for r in rows]
            extracted[(dlab, skey)] = (f, y, nneg)
            ax.plot(f, y, ls, marker=mk, color=col, lw=2.6, ms=7.5, label=slab, zorder=4)
            for fi, yi, ni in zip(f, y, nneg):
                if ni > 0:
                    ax.annotate(f"{ni}", (fi, yi), xytext=(0, -15), textcoords="offset points",
                                ha="center", va="top", fontsize=11, color=col)
        ax.axhspan(lo, 0, color=fl.PALETTE["red_1"], alpha=0.45, zorder=0, lw=0)
        ax.axhline(0, color="black", lw=2.6, zorder=3)
        setup_symlog(ax, lo, hi)
        ax.set_xticks(f)
        ax.set_xticklabels([f"×{v:g}" for v in f])
        ax.set_xlabel("Noise degradation factor $x_f$ (K-median ×f)")
        ax.set_title(dlab, fontsize=15, pad=10)
        ax.text(0.97, 0.06, "margin < 0: class (ii) fails,\nno false-certification bound",
                transform=ax.transAxes, ha="right", va="bottom", fontsize=11,
                color=fl.PALETTE["red_strong"])
    axes[0].set_ylabel("Normalised class-(ii) margin\n"
                       r"$\min_d\,\min_{j\neq d}\,E_Q[f_d-f_j]\;/\;(\max f-\min f)$", fontsize=14)
    axes[0].legend(loc="upper right", fontsize=11.5)

    # (c) raw (unnormalised) margin of the frozen statistic -- the value quoted in the text
    ax = axes[2]
    for (dkey, dlab), col, mk in zip(designs, (fl.ROLE["L-direct"], fl.ROLE["H-direct-line"]),
                                     ("o", "^")):
        rows = list(mg["designs"][dkey])
        f = np.array([r["f"] for r in rows], dtype=float)
        y = np.array([r["frozen"]["margin_min"] for r in rows], dtype=float)
        nneg = [r["frozen"]["n_keys_negative"] for r in rows]
        ax.plot(f, y, "-", marker=mk, color=col, lw=2.6, ms=7.5, label=dlab, zorder=4)
        for fi, yi, ni in zip(f, y, nneg):
            if ni > 0:
                ax.annotate(f"{ni}", (fi, yi), xytext=(0, -15), textcoords="offset points",
                            ha="center", va="top", fontsize=11, color=col)
    ax.axhspan(lo, 0, color=fl.PALETTE["red_1"], alpha=0.45, zorder=0, lw=0)
    ax.axhline(0, color="black", lw=2.6, zorder=3)
    setup_symlog(ax, lo, hi)
    ax.set_xticks(f)
    ax.set_xticklabels([f"×{v:g}" for v in f])
    ax.set_xlabel("Noise degradation factor $x_f$ (K-median ×f)")
    ax.set_ylabel("Raw class-(ii) margin, frozen statistic\n"
                  r"$\min_d\,\min_{j\neq d}\,E_Q[f_d-f_j]$ (unnormalised)", fontsize=14)
    ax.set_title("Frozen statistic, raw scale", fontsize=15, pad=10)
    ax.legend(loc="upper right", fontsize=11.5)
    for a, t in zip(axes, ("(a)", "(b)", "(c)")):
        fl.panel_label(a, t, x=-0.2, y=1.03)
    fig.text(0.5, -0.045, "Numbers next to markers: count of keys (of 10) whose margin is negative.  "
             f"Symmetric-log axis, linear within ±{LINTHRESH:g}.", ha="center", fontsize=12,
             color=fl.PALETTE["grey_2"])
    fl.add_caveat(fig, fl.SIM_CAVEAT, y=-0.1)
    outs = fl.finalize_figure(fig, PAPER / "figures" / NAME, formats=["png", "pdf"], dpi=300)

    fL, yL, nL = extracted[("L-direct", "frozen")]
    _, yG, nG = extracted[("L-direct", "SPEC_default_g")]
    first_neg_g = next((fv for fv, n in zip(fL, nG) if n > 0), None)
    first_neg_frozen = next((fv for fv, n in zip(fL, nL) if n > 0), None)
    caption = (
        "Class-(ii) margin of rule S under uniform noise degradation (all K-median error rates times f, "
        "T1/T2 divided by f; exact laws, W6a). (a, b) Normalised margin (margin divided by the statistic's range) "
        "of the frozen double-centred log-visibility statistic and of the statistic g first proposed in SPEC "
        f"section 9, for L-direct and H-direct. For L-direct, g turns negative at x{first_neg_g:g} "
        f"({nG[list(fL).index(first_neg_g)]} keys), whereas the frozen statistic stays positive up to the last "
        f"factor before x{first_neg_frozen:g}. (c) Raw (unnormalised) margin of the frozen statistic, the value "
        "quoted in the text. A negative margin means the data law leaves class (ii) and the false-certification "
        "bound no longer applies. Symmetric-log axes. Simulation only, assumed noise model; hardware laws are not "
        "shown to lie in class (i) or (ii)."
    )
    ev.update_manifest(NAME, Path(__file__), outs, rec, caption,
                       notes=["(a,b) use margin_min_normalised; (c) uses margin_min (raw).",
                              "Minimum over the 10 keys; counts of negative keys from n_keys_negative."])
    print("wrote", *[str(p) for p in outs])


if __name__ == "__main__":
    main()
