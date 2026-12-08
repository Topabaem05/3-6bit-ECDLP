"""Figure 1: concept.  (a) Semiclassical phase-estimation dynamic circuit with one
recycled control qubit: a-register stages add [2^k]G, b-register stages add
[2^k]Q, each stage ends with a mid-circuit measurement, a conditional reset and
feed-forward phase corrections for later stages of the same register.
(b) Certification pipeline, blind by design: KAT gate -> targets -> rule S -> referee.
Blinding needs new random file IDs AND an analyst who receives allow-listed files only
(audit v0.1 M6); the figure says so instead of claiming that file IDs hide the keys.

Numbers shown (register sizes, KAT keys, alpha, split, bound) are read from:
  r6_m4_redesign/SPEC.md                         (group order r -> register/block/record sizes)
  r6_m4_redesign/w4_eval/out/s5_breakeven.json   (m_a, m_b, layout)
  r6_m4_redesign/w6_ldirect/results.json         (targets, KAT keys -- sorted, no file IDs)
  r6_m4_redesign/w6_rigorous/results.json        (alpha1, alpha2, split, bounds)
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

PAPER = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PAPER))
import evlib as ev  # noqa: E402
import figlib as fl  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Arc, FancyArrowPatch, FancyBboxPatch  # noqa: E402

NAME = "fig1_concept"
P = fl.PALETTE


def box(ax, x, y, w, h, text, fc="white", ec="black", lw=1.6, fs=12, color="black", z=4,
        style="round,pad=0.02,rounding_size=0.25", weight="normal", ls="-"):
    ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h, boxstyle=style, fc=fc, ec=ec,
                                lw=lw, zorder=z, linestyle=ls))
    if text:
        ax.text(x, y, text, ha="center", va="center", fontsize=fs, color=color, zorder=z + 1,
                fontweight=weight)


def dline(ax, x0, y0, x1, y1, color=None, gap=0.18, lw=1.2, z=2):
    """Double line for classical bits."""
    color = color or P["grey_1"]
    v = np.array([x1 - x0, y1 - y0], dtype=float)
    n = np.array([-v[1], v[0]]) / (np.hypot(*v) + 1e-12) * gap
    for s in (+1, -1):
        ax.plot([x0 + s * n[0], x1 + s * n[0]], [y0 + s * n[1], y1 + s * n[1]], color=color, lw=lw,
                zorder=z, solid_capstyle="butt")


def meter(ax, x, y, w=1.7, h=1.7):
    box(ax, x, y, w, h, "", fc=P["neutral"])
    ax.add_patch(Arc((x, y - 0.35), 1.15, 1.0, theta1=0, theta2=180, lw=1.4, color="black", zorder=6))
    ax.plot([x, x + 0.45], [y - 0.35, y + 0.4], color="black", lw=1.4, zorder=6)


def main():
    rec = ev.Recorder()
    r_order = rec.regex("r6_m4_redesign/SPEC.md", r"#E = r = (\d+)", cast=int)
    n_reg = int(np.ceil(np.log2(r_order)))          # register qubits (labels 0..r-1)
    be = rec.json("r6_m4_redesign/w4_eval/out/s5_breakeven.json")
    w6b = rec.json("r6_m4_redesign/w6_ldirect/results.json")
    w6a = rec.json("r6_m4_redesign/w6_rigorous/results.json")
    ma, mb, layout = be["design"]["ma"], be["design"]["mb"], be["design"]["layout"]
    n_targets = w6b["delivery"]["targets"]
    kat_keys = sorted(w6b["delivery"]["kat_keys"].raw())  # sorted: carries no file-ID linkage
    a1 = w6a["theorem"]["alpha1"]
    a2 = w6a["theorem"]["alpha2"]
    split = w6a["prereg"]["rule"]["independence"]["split"]
    bound = w6a["theorem"]["bound_per_key"]
    thr = float(np.log(1.0 / a1))

    fl.apply_publication_style(fl.FigureStyle(font_size=14, axes_linewidth=2))
    fig = plt.figure(figsize=(17.5, 10.6))
    gs = fig.add_gridspec(2, 1, height_ratios=[1.3, 0.85], hspace=0.08, left=0.02, right=0.99)

    # ======================= (a) dynamic circuit ==============================
    ax = fig.add_subplot(gs[0])
    ax.set_xlim(0, 100)
    ax.set_ylim(-1.8, 31)
    ax.set_axis_off()
    yc, yr, yb = 24.0, 14.0, 5.0
    x_start, x_end = 9.0, 99.0
    ax.plot([x_start, x_end], [yc, yc], color="black", lw=1.6, zorder=1)
    for k in range(n_reg):
        ax.plot([x_start, x_end], [yr - 1.2 + 0.8 * k, yr - 1.2 + 0.8 * k], color="black", lw=1.0,
                zorder=1)
    dline(ax, x_start, yb, x_end, yb)
    ax.text(x_start - 0.6, yc, "control $c$\n$|0\\rangle$, recycled", ha="right", va="center", fontsize=13)
    ax.text(x_start - 0.6, yr, f"register\n{n_reg} qubits, $|O\\rangle$\n({layout} layout)", ha="right",
            va="center", fontsize=13)
    ax.text(x_start - 0.6, yb, "classical\nrecord", ha="right", va="center", fontsize=13)

    def callout(x, y, n):
        ax.text(x, y, str(n), ha="center", va="center", fontsize=10.5, color="white",
                fontweight="bold", zorder=8,
                bbox=dict(boxstyle="circle,pad=0.22", fc=P["grey_2"], ec="none"))

    def stage(x0, reg, s, const, corr, marks=False):
        """One stage: H, controlled +const, Rz corrections, H, measure, conditional reset."""
        col = fl.ROLE["L-direct"] if reg == "a" else P["blue_secondary"]
        box(ax, x0, yc, 1.7, 1.7, "H", fs=12)
        xd = x0 + 3.2
        ax.plot([xd, xd], [yc, yr + 2.0], color="black", lw=1.5, zorder=2)
        ax.plot([xd], [yc], marker="o", ms=8, color="black", zorder=5)
        box(ax, xd, yr, 4.6, 4.0, f"+{const}", fc=col, ec="black", fs=13, color="white",
            weight="bold")
        xr = x0 + 7.6
        if corr:
            box(ax, xr, yc, 3.9, 1.9, "$R_z(\\phi_s)$", fc=P["green_2"], fs=11.5)
            dline(ax, xr, yb + 0.2, xr, yc - 0.95, color=P["green_4"])
        xh = x0 + 11.0
        box(ax, xh, yc, 1.7, 1.7, "H", fs=12)
        xm = x0 + 13.6
        meter(ax, xm, yc)
        dline(ax, xm, yc - 0.85, xm, yb)
        ax.text(xm + 0.45, yb + 0.9, f"{'ca' if reg == 'a' else 'cb'}[{s}]", fontsize=11.5,
                ha="left", va="bottom", color=P["grey_2"])
        xx = x0 + 16.4
        box(ax, xx, yc, 1.8, 1.7, "X", fc=P["red_1"], fs=12, ls="--")
        dline(ax, xm + 0.55, yc + 1.55, xx, yc + 1.55, color=P["grey_1"], gap=0.12)
        ax.plot([xm + 0.55, xm + 0.55], [yc + 0.85, yc + 1.55], color=P["grey_1"], lw=1.0, zorder=2)
        ax.plot([xx, xx], [yc + 0.85, yc + 1.55], color=P["grey_1"], lw=1.0, zorder=2)
        if marks:
            callout(xd + 3.3, yr + 2.6, 1)
            if corr:
                callout(xr + 2.6, yc - 2.0, 2)
            callout(xm - 1.6, yc + 2.0, 3)
            callout(xx + 1.6, yc + 2.0, 4)

    # stage list: a-register uses [2^(ma-1)]G ... [1]G, b-register [2^(mb-1)]Q ... [1]Q
    a_consts = [f"[{2 ** (ma - 1 - s)}]G" if 2 ** (ma - 1 - s) > 1 else "G" for s in range(ma)]
    b_consts = [f"[{2 ** (mb - 1 - s)}]Q" if 2 ** (mb - 1 - s) > 1 else "Q" for s in range(mb)]
    xs = [11.0, 30.0, 55.0, 74.0]
    shown = [("a", 0, a_consts[0], False), ("a", 1, a_consts[1], True),
             ("b", 0, b_consts[0], False), ("b", 1, b_consts[1], True)]
    for i, (x0, (reg, sidx, c, corr)) in enumerate(zip(xs, shown)):
        stage(x0, reg, sidx, c, corr, marks=(i == 1))
    for xe in (50.4, 94.9):
        for y_ in (yc, yr, yb):
            ax.text(xe, y_, "···", ha="center", va="center", fontsize=20, color=P["grey_2"],
                    bbox=dict(fc="white", ec="none", pad=0.6), zorder=6)
    # register brackets
    for (xa, xb_, lab) in ((10.0, 52.5, f"register a: {ma} stages adding "
                                          f"{', '.join(a_consts)}  →  u"),
                           (54.0, 97.5, f"register b: {mb} stages adding "
                                        f"{', '.join(b_consts)}  →  v")):
        ax.plot([xa, xa, xb_, xb_], [28.0, 28.6, 28.6, 28.0], color=P["grey_2"], lw=1.4)
        ax.text((xa + xb_) / 2, 29.0, lab, ha="center", va="bottom", fontsize=12.5,
                color=P["grey_3"])
    items = [(11.0, 1.9, f"controlled point addition ({1 + n_reg}-qubit block)"),
             (11.0, -0.3, "feed-forward phase correction (earlier bits, same register)"),
             (47.0, 1.9, "mid-circuit measurement"),
             (47.0, -0.3, "conditional reset of c")]
    for i, (xk, yk, txt) in enumerate(items, start=1):
        callout(xk, yk, i)
        ax.text(xk + 1.0, yk, txt, ha="left", va="center", fontsize=11.5, color=P["grey_2"])
    ax.text(99.0, 0.8, f"one shot → {ma + mb}-bit record (u, v)\nu = Σ ca[i]·2$^i$,  v = Σ cb[i]·2$^i$\n"
            "d enters only the joint law of (u, v)",
            ha="right", va="center", fontsize=12, color=P["grey_3"], linespacing=1.35)
    fl.panel_label(ax, "(a)", x=0.0, y=0.98)

    # ======================= (b) certification pipeline =======================
    ax = fig.add_subplot(gs[1])
    ax.set_xlim(0, 100)
    ax.set_ylim(-1.0, 25)
    ax.set_axis_off()
    yb_, h = 17.0, 12.0
    steps = [
        (10.5, "Job A: KAT gate",
         f"known-answer circuits\n(keys {kat_keys[0]} and {kat_keys[1]}) + canary\ncalibration circuits",
         P["neutral"], "black"),
        (30.0, "Fix N per key",
         "from KAT data only,\nbefore any target data\n(adaptive rule or fixed N)", "white", "black"),
        (50.0, f"Job B: {n_targets} targets",
         "new random file IDs;\nKAT replicas + canaries;\nblind only with an isolated analyst",
         P["blue_light"], "black"),
        (70.0, "Analyst: rule S",
         f"{n_targets - 1} pair e-processes per key\n+ independence e-value\n"
         f"(rows t mod {split['den']} < {split['num']} vs rest)", fl.ROLE["rule S"], "white"),
        (89.5, "Referee",
         "sealed file→key map:\nCERTIFIED_CORRECT /\nFALSE / NOT_CERTIFIED", P["green_1"], "black"),
    ]
    w = 16.0
    for x, title, body, fc, tc in steps:
        box(ax, x, yb_, w, h, "", fc=fc, lw=1.8, style="round,pad=0.02,rounding_size=0.8")
        ax.text(x, yb_ + h / 2 - 1.6, title, ha="center", va="top", fontsize=13.5,
                fontweight="bold", color=tc, zorder=6)
        ax.text(x, yb_ - 0.9, body, ha="center", va="center", fontsize=11.5, color=tc, zorder=6,
                linespacing=1.3)
    for (x0, *_), (x1, *_) in zip(steps[:-1], steps[1:]):
        ax.add_patch(FancyArrowPatch((x0 + w / 2 + 0.2, yb_), (x1 - w / 2 - 0.2, yb_),
                                     arrowstyle="-|>", mutation_scale=20, lw=2.0, color="black",
                                     zorder=3))
    # STOP branches
    ax.add_patch(FancyArrowPatch((10.5, yb_ - h / 2 - 0.2), (10.5, 7.2), arrowstyle="-|>",
                                 mutation_scale=16, lw=1.6, color=P["red_strong"], zorder=3))
    # v3: a KAT that is not certified at Job A leads to the escalation job A'; only a KAT still
    # not certified after A' stops the campaign (audit v0.1 m12).
    box(ax, 10.5, 3.9, 16.0, 6.2, "STOP (no certification):\ncanary failure, swap or pipeline\n"
        "alarm; KAT not certified\n(adaptive: after escalation job A')",
        fc=P["red_1"], ec=P["red_strong"], fs=10.5)
    ax.text(70.0, yb_ - h / 2 - 1.2,
            f"certify key j only if all its pair tests and the\nindependence test reach log(1/α) = "
            f"{thr:.2f} nats  (α1 = α2 = {a1:.0e})".replace("e-0", "e−"),
            ha="center", va="top", fontsize=11.5, color=fl.ROLE["rule S"])
    ax.text(60.0, 1.6,
            f"Proved per-key false-certification bound ≤ {bound:.0e} if the data law is an i.i.d. product law "
            "(class i)\nor the true key is a weak f-maximiser (class ii); hardware laws are not shown to be "
            "in either class.".replace("e-0", "e−"),
            ha="center", va="center", fontsize=12, color=P["grey_3"])
    fl.panel_label(ax, "(b)", x=0.0, y=0.98)

    fl.add_caveat(fig, fl.SIM_CAVEAT + f"  Oracle construction enumerates the {r_order}-point group: a hardware "
                  "benchmark, not cryptanalysis.", y=0.03)
    outs = fl.finalize_figure(fig, PAPER / "figures" / NAME, formats=["png", "pdf"], dpi=300)

    caption = (
        f"Concept. (a) Semiclassical phase-estimation dynamic circuit for E(F_7), r = {r_order}, with one recycled "
        f"control qubit and a {n_reg}-qubit point register ({layout} layout). Register a uses {ma} stages adding "
        f"{', '.join(a_consts)}; register b uses {mb} stages adding {', '.join(b_consts)} with Q = [d]G. Each "
        "stage applies H, the controlled point addition, feed-forward phase corrections conditioned on earlier "
        "bits of the same register, H, a mid-circuit measurement and a conditional reset of the control. "
        "(b) Certification pipeline (blind by design): a known-answer (KAT) gate with canary calibration "
        "circuits, a shot number fixed from KAT data only, target circuits under new random file IDs, rule S "
        "applied mechanically by an analyst, and a referee holding the sealed file-to-key map. Blinding holds "
        "only if the analyst receives allow-listed files alone; in campaign v3 a KAT that is not certified "
        "first triggers the escalation job A' and stops the campaign only if it is still not certified."
        f" Rule S uses alpha1 = alpha2 = {a1:g}; the per-key "
        f"false-certification bound {bound:g} holds only for data laws in classes (i) or (ii). Building the "
        "oracle requires enumerating the group, so the circuits are hardware benchmarks, not cryptanalysis."
    )
    ev.update_manifest(NAME, Path(__file__), outs, rec, caption,
                       notes=[f"Schematic: gate positions are illustrative, not to scale; stages a2-a{ma - 1} and "
                              f"b2-b{mb - 1} are elided (···).", "KAT keys are shown sorted; no file-ID linkage."])
    print("wrote", *[str(p) for p in outs])


if __name__ == "__main__":
    main()
