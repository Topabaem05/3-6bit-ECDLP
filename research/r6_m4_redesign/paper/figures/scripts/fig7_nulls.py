"""Figure 7 (optional): null-hypothesis tests of rule S.  For each null family the
largest independence log e-value (log E_I) and the largest wrong-key minimum
pair log e-value over all trials, against the threshold log(1/alpha) = 16.118.

Evidence (read-only):
  r6_m4_redesign/verification/v_eval2/out/e8_F.json     independent verifier (V-eval2)
  r6_m4_redesign/w6_rigorous/out/s6_nulls_N{5120,16384,32768}.json  producer (W6a)
A false certification needs, in the same trial, all 9 wrong-key pair tests AND
the independence test above threshold; the maxima are taken separately over
trials, so the display is conservative.  Simulation-only, assumed noise model.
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
from matplotlib.patches import Patch  # noqa: E402
from matplotlib.ticker import FixedLocator, NullFormatter  # noqa: E402

NAME = "fig7_nulls"
FAMILY = {"uniform": "uniform", "product": "product of marginals",
          "product_of_marginals": "product of marginals", "otherkey": "other-key circuit",
          "other_key_circuit": "other-key circuit"}


def sci(n):
    e = int(np.floor(np.log10(n)))
    m = n / 10 ** e
    return f"{m:g}×10$^{{{e}}}$" if abs(m - 1) > 1e-9 else f"10$^{{{e}}}$"


def main():
    rec = ev.Recorder()
    v = rec.json("r6_m4_redesign/verification/v_eval2/out/e8_F.json")
    thr = v["threshold_nats"]
    rows = []  # (source, family, laws, N, trials, false, max_logEI, max_wrong_min)
    for gr in v["groups"]:
        rows.append(("Verifier", FAMILY[gr["null"]], gr["laws"], gr["N"], gr["trials"],
                     gr["false_cert"], gr["max_logEI"], gr["max_wrong_min_logE"]))
    w6_files = sorted(Path(ev.R6 / "w6_rigorous" / "out").glob("s6_nulls_N*.json"),
                      key=lambda p: int(p.stem.split("N")[-1]))
    for fp in w6_files:
        w = rec.json(str(fp.relative_to(ev.RESEARCH)))
        n = w["N"]
        laws_by_kind = {}
        for row in w["rows"]:
            laws_by_kind.setdefault(row["kind"], set()).add(str(row["law"]).split("|")[0])
        for fam, s in w["summary"].items():
            laws = " + ".join(sorted(laws_by_kind[fam], key=lambda t: (t != "K-median", t)))
            rows.append(("Producer", FAMILY[fam], laws, n,
                         s["trials"], s["false_cert"], s["max_log_EI"], s["max_wrong_key_min_log_e"]))
    fam_order = ["uniform", "product of marginals", "other-key circuit"]
    rows.sort(key=lambda r: (fam_order.index(r[1]), r[0] != "Verifier", r[2], r[3]))

    fl.apply_publication_style(fl.FigureStyle(font_size=15, axes_linewidth=2))
    fig, axes = fl.create_subplots(1, 1, figsize=(13.5, 9.6))
    ax = axes[0]
    y = np.arange(len(rows))[::-1].astype(float)
    # family separators
    labels = []
    prev = None
    for yi, r in zip(y, rows):
        if prev is not None and r[1] != prev:
            ax.axhline(yi + 0.5, color=fl.PALETTE["neutral"], lw=1.2, zorder=0)
        prev = r[1]
        laws = "" if r[2] == "uniform" else f"{r[2].replace('-x', ' ×')} laws, "
        labels.append(f"{r[0]}: {laws}N = {r[3]:,}")
    ax.axvspan(thr, 5000, color=fl.PALETTE["red_1"], alpha=0.5, lw=0, zorder=0)
    ax.axvline(thr, color=fl.PALETTE["red_strong"], lw=2.2, zorder=2)
    for yi, r in zip(y, rows):
        ax.plot([r[6]], [yi + 0.13], marker="o", ms=10, color=fl.ROLE["L-direct"], mec="black",
                mew=0.7, zorder=4, linestyle="none")
        ax.plot([r[7]], [yi - 0.13], marker="s", ms=9, color=fl.PALETTE["red_strong"], mec="black",
                mew=0.7, zorder=4, linestyle="none")
        ax.text(1.005, yi, f"{sci(r[4])} trials, {r[5]} false", transform=ax.get_yaxis_transform(),
                va="center", ha="left", fontsize=12.5)
    ax.set_yticks(y)
    ax.set_yticklabels(labels, fontsize=12.5)
    ax.set_xscale("symlog", linthresh=10, linscale=1.0)   # the one place the threshold is set (read by make_numbers)
    LINTHRESH_X = float(ax.xaxis.get_transform().linthresh)  # stated in figure and caption (audit v0.1 m12)
    ax.set_xlim(-60, 3000)
    ax.xaxis.set_major_locator(FixedLocator([-50, -10, 0, 10, 100, 1000]))
    ax.set_xticklabels(["−50", "−10", "0", "10", "100", "1000"])
    ax.xaxis.set_minor_formatter(NullFormatter())
    ax.set_ylim(-0.7, len(rows) - 0.3)
    ax.set_xlabel(f"Largest log e-value over all trials (nats; symmetric-log axis, linear within ±{LINTHRESH_X:g})")
    ax.text(thr * 1.08, len(rows) - 0.45, f"threshold log(1/α) = {thr:.3f}", color=fl.PALETTE["red_strong"],
            fontsize=12.5, va="top", ha="left")
    # family titles on the left margin
    for fam in fam_order:
        ys = [yi for yi, r in zip(y, rows) if r[1] == fam]
        ax.text(-0.53, np.mean(ys), fam, transform=ax.get_yaxis_transform(), rotation=90,
                ha="center", va="center", fontsize=13.5, fontweight="bold")
    handles = [Line2D([], [], ls="none", marker="o", ms=10, color=fl.ROLE["L-direct"], mec="black",
                      label="independence test, max log E_I"),
               Line2D([], [], ls="none", marker="s", ms=9, color=fl.PALETTE["red_strong"],
                      mec="black", label="best wrong key, max of min over its 9 pair tests"),
               Patch(facecolor=fl.PALETTE["red_1"], alpha=0.8, label="certification region")]
    ax.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.45, -0.09), ncol=3, fontsize=12)
    tot = {}
    for r in rows:
        tot.setdefault(r[0], [0, 0])
        tot[r[0]][0] += r[4]
        tot[r[0]][1] += r[5]
    ax.set_title(" | ".join(f"{k}: {t[0]:,} null trials, {t[1]} false certifications"
                            for k, t in sorted(tot.items())), fontsize=13, pad=10)
    fl.add_caveat(fig, fl.SIM_CAVEAT + "\nA false certification needs both markers of one trial in the "
                  "shaded region; maxima are taken separately over trials.", y=-0.07, x=-0.12)
    outs = fl.finalize_figure(fig, PAPER / "figures" / NAME, formats=["png", "pdf"], dpi=300)

    caption = (
        "Null tests of rule S at alpha1 = alpha2 = 1e-7. For each null family (uniform, product of the "
        "marginals of target laws, and noisy data of a circuit for another key) and shot count, the largest "
        "independence log e-value (circles) and the largest wrong-key minimum pair log e-value (squares) over "
        f"all trials, against the threshold log(1/alpha) = {thr:.3f} nats. Product-law nulls never pass the "
        "independence test, and other-key data (dependent u, v, so log E_I is large) never make a wrong key win "
        "all nine pair tests. " + "; ".join(f"{k}: {t[0]:,} trials, {t[1]} false certifications"
                                             for k, t in sorted(tot.items())) +
        f". The x axis is symmetric-logarithmic (linear within +-{LINTHRESH_X:g} nats). The analytic per-key bound "
        "cannot be checked by Monte Carlo at this level; these runs are consistency checks. Simulation only, assumed "
        "noise model."
    )
    ev.update_manifest(NAME, Path(__file__), outs, rec, caption,
                       notes=["Law settings per row are read from the evidence (W6a rows[].law prefix; "
                              "V-eval2 groups[].laws). Design: L-direct."])
    print("wrote", *[str(p) for p in outs])


if __name__ == "__main__":
    main()
