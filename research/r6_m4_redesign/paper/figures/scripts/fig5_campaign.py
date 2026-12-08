"""Figure 5: campaign operating characteristic (probability that all 10 targets are
certified) per noise scenario, and modelled QPU usage of campaign paths against
the 480 s limit.

Evidence (read-only):
  r6_m4_redesign/w7_campaign/out/s3_oc.json      v3 protocol and fixed-N OC (L-direct)
  r6_m4_redesign/w7_campaign/out/s5_hdirect.json fixed-N OC and budget (H-direct)
  r6_m4_redesign/w7_campaign/out/s2_budget.json  QPU-time model per campaign path
  r6_m4_redesign/MILESTONE.md                    criterion E (600 s x 80 %)
  r6_m4_redesign/MILESTONE_H.md                  H-direct fixed N_T (decision H-D1; registered in campaign v4)
  r6_m4_redesign/SPEC.md                         rolling budget window (days)
Only aggregated quantities are used (p_all10, path totals); per-key results in
file-ID order are never read.  Simulation-only, assumed noise and QPU-time model.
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
from matplotlib.lines import Line2D  # noqa: E402

NAME = "fig5_campaign"
SCEN_LABEL = {"K-median": "K-median", "K-layered": "K-layered", "K-good": "K-good",
              "K-slow": "K-slow", "K-mcm3": "K-mcm3", "K-mcm5": "K-mcm5",
              "K-median-x1.5": "×1.5", "K-median-x2": "×2", "K-median-x2.5": "×2.5"}


def wilson_err(p, n):
    lo, hi = fl.wilson_interval(round(p * n), n)
    return max(0.0, p - lo), max(0.0, hi - p)


def main():
    rec = ev.Recorder()
    oc = rec.json("r6_m4_redesign/w7_campaign/out/s3_oc.json")
    hd = rec.json("r6_m4_redesign/w7_campaign/out/s5_hdirect.json")
    bud = rec.json("r6_m4_redesign/w7_campaign/out/s2_budget.json")
    crit = ev.milestone_constants(rec)
    hd1 = ev.m4h_constants(rec)["HD1_fixed_NT"]
    limit = crit["E_total_s"] * crit["E_fraction_pct"] / 100.0
    days = rec.regex("r6_m4_redesign/SPEC.md", r"per rolling (\d+) days", cast=int)

    prot = {r["scenario"]: r for r in oc["protocol_rows"] if r["tag"] == "main"}
    scen = [s for s in SCEN_LABEL if s in prot]
    fixedL = {(r["scenario"], r["N"]): r for r in oc["fixed_rows"]}
    fixedH = {(r["scenario"], r["N"]): r for r in hd["rows"]}
    nL = sorted({n for (_, n) in fixedL})
    nL_show = [n for n in nL if n in (16384, 40960)]  # the two fixed-N options discussed in the report

    series, errs, labels, colors, hatches = [], [], [], [], []
    # L-direct registered adaptive campaign v3 (KAT gate included)
    p = [prot[s]["p_all10"] for s in scen]
    w = [prot[s]["p_all10_wilson"] for s in scen]
    series.append(p)
    errs.append(np.array([[pi - wi[0] for pi, wi in zip(p, w)], [wi[1] - pi for pi, wi in zip(p, w)]]))
    ntr = prot[scen[0]]["trials"]
    labels.append(f"L-direct, registered adaptive campaign (KAT gate incl.; {ntr:,} runs)")
    colors.append(fl.ROLE["L-direct"])
    hatches.append(None)
    for n, col, hat in zip(nL_show, (fl.PALETTE["blue_secondary"], fl.PALETTE["blue_light"]),
                           ("//", "..")):
        p = [fixedL[(s, n)]["p_all10"] for s in scen]
        t = fixedL[(scen[0], n)]["trials"]
        e = np.array([wilson_err(pi, fixedL[(s, n)]["trials"]) for pi, s in zip(p, scen)]).T
        series.append(p)
        errs.append(e)
        labels.append(f"L-direct, fixed N = {n:,}, targets only ({t:,} runs)")
        colors.append(col)
        hatches.append(hat)
    p = [fixedH[(s, hd1)]["p_all10"] for s in scen]
    tH = fixedH[(scen[0], hd1)]["trials"]
    e = np.array([wilson_err(pi, fixedH[(s, hd1)]["trials"]) for pi, s in zip(p, scen)]).T
    series.append(p)
    errs.append(e)
    labels.append(f"H-direct, fixed N = {hd1:,}, targets only ({tH:,} runs)")
    colors.append(fl.ROLE["H-direct"])
    hatches.append(None)

    # Scopes kept apart (audit v0.1 m12): the text quotes the L-direct (s3_oc) total on its own.
    falseL, tablesL = oc["false_certifications_total"], oc["tables_total"]
    falseH, tablesH = hd["false_cert_total"], hd["tables_total"]

    fl.apply_publication_style(fl.FigureStyle(font_size=16, axes_linewidth=2))
    fig = plt.figure(figsize=(17.0, 11.6))
    gs = fig.add_gridspec(2, 1, height_ratios=[1.0, 1.08], hspace=0.42)
    ax = fig.add_subplot(gs[0])
    conts = fl.make_grouped_bar(ax, [SCEN_LABEL[s] for s in scen], series, labels,
                                ylabel="P(all 10 targets certified)", colors=colors,
                                hatches=hatches, width=0.84, linewidth=1.2, yerr=errs,
                                capsize=2, return_all=True)
    for c in conts:
        vals = [r.get_height() for r in c]
        lab = ["" if v >= 0.9995 or v == 0 else f"{v:.3f}" for v in vals]
        fl.annotate_bars(ax, c, labels=lab, fontsize=10.5, rotation=90, padding=4)
        lab0 = ["0" if v == 0 else "" for v in vals]
        fl.annotate_bars(ax, c, labels=lab0, fontsize=11, rotation=0, padding=2)
    ax.set_ylim(0, 1.32)
    ax.set_yticks([0, 0.25, 0.5, 0.75, 1.0])
    ax.axhline(1.0, color=fl.ROLE["guide"], lw=0.8, ls=":", zorder=0)
    ax.legend(loc="upper center", ncol=2, fontsize=11.5, bbox_to_anchor=(0.5, 1.02),
              columnspacing=1.5)
    ax.text(0.995, 0.62, f"False certifications (W7 tables):\nL-direct: {falseL} in {tablesL:,}\n"
            f"H-direct fixed N: {falseH} in {tablesH:,}", transform=ax.transAxes, ha="right", va="center",
            fontsize=11.5, color=fl.PALETTE["grey_2"], linespacing=1.3)
    ax.text(0.995, 0.36, "Bars without a printed value are ≥ 0.9995.\nError bars: Wilson 95 %.",
            transform=ax.transAxes, ha="right", va="center", fontsize=11, color=fl.PALETTE["grey_2"])
    ax.set_xlabel("Noise scenario (×f: K-median degraded by factor f)", labelpad=8)
    fl.panel_label(ax, "(a)", x=-0.07, y=1.0)

    # ---------------- (b) QPU usage of campaign paths ------------------------
    gsb = gs[1].subgridspec(1, 2, width_ratios=[3.1, 1.0], wspace=0.03)
    ax = fig.add_subplot(gsb[0])
    lax = fig.add_subplot(gsb[1])
    lax.set_axis_off()
    variants = [("base_one", "base model, 1 sub-job per job", "o", True),
                ("base_per_pub", "base model, 1 sub-job per PUB", "o", False),
                ("pess_one", "pessimistic, 1 sub-job per job", "^", True),
                ("pess_per_pub", "pessimistic, 1 sub-job per PUB", "^", False)]
    paths = list(bud["paths"])
    allowed = [p for p in paths if p["allowed"]]
    blocked = [p for p in paths if not p["allowed"]]
    for key, _lab, mk, filled in variants:
        for group, col in ((allowed, fl.ROLE["L-direct"]), (blocked, fl.ROLE["package"])):
            xs = np.array([p["shots"] for p in group], dtype=float) / 1e3
            ys = np.array([p[key] for p in group], dtype=float)
            order = np.argsort(xs)
            ax.plot(xs[order], ys[order], linestyle="none", marker=mk, ms=8.5,
                    mfc=col if filled else "white", mec=col, mew=1.8, zorder=4)
        hb = hd["budget_fixed_N"]
        xs = np.array([hb[n]["shots"] for n in hb], dtype=float) / 1e3
        ys = np.array([hb[n][key] for n in hb], dtype=float)
        col = fl.ROLE["H-direct-line"]
        ax.plot(xs, ys, linestyle="none", marker="D" if mk == "o" else "v", ms=8.5,
                mfc=col if filled else "white", mec=col, mew=1.8, zorder=5)
    ax.axhline(limit, color=fl.ROLE["limit"], lw=2.2, ls="--", zorder=2)
    ax.text(15, limit + 8, f"limit {limit:.0f} s = {crit['E_fraction_pct']:.0f} % of "
            f"{crit['E_total_s']:.0f} s per {days} days (criterion E)", fontsize=12, va="bottom",
            color=fl.ROLE["limit"])
    ax.axhline(crit["E_total_s"], color=fl.ROLE["guide"], lw=1.2, ls=":", zorder=2)
    ax.text(15, crit["E_total_s"] + 8, f"{crit['E_total_s']:.0f} s Open Plan allowance",
            fontsize=11.5, va="bottom", color=fl.ROLE["guide"])
    worst = bud["worst_allowed"]
    ax.annotate(f"worst allowed path ({worst['jobs']} jobs):\nprobes → {worst['path'].replace('->', '→')}\n"
                f"{worst['base_one']:.1f} s (base) … {worst['pess_per_pub']:.1f} s "
                f"(pessimistic, per PUB)",
                (worst["shots"] / 1e3, worst["pess_per_pub"]), xytext=(600, 400),
                textcoords="data", ha="left", va="center", fontsize=11.5,
                arrowprops=dict(arrowstyle="->", color=fl.PALETTE["grey_2"], lw=1.4))
    hb = hd["budget_fixed_N"]
    hk = str(hd1) if str(hd1) in hb else hd1
    ax.annotate(f"H-direct fixed N = {hd1:,}:\n{hb[hk]['base_one']:.1f} s … "
                f"{hb[hk]['pess_per_pub']:.1f} s",
                (hb[hk]["shots"] / 1e3, hb[hk]["pess_per_pub"]), xytext=(15, 340),
                textcoords="data", ha="left", va="bottom", fontsize=11.5,
                color=fl.ROLE["H-direct-line"],
                arrowprops=dict(arrowstyle="->", color=fl.ROLE["H-direct-line"], lw=1.4))
    thr = bud["per_shot_cost_threshold"]["rows"]["worst allowed (A, A', B at cap)"]
    k1 = next(k for k in thr.keys() if k.startswith("per_shot_ms_one_subjob_"))
    k2 = next(k for k in thr.keys() if k.startswith("per_shot_ms_per_pub_") and k[-2:] == k1[-2:])
    ovh = k1.rsplit("_", 1)[1].rstrip("s")  # overhead per sub-job, from the key name (e.g. '2s')
    ax.text(0.995, 0.03, f"Worst allowed path exceeds {limit:.0f} s if the real per-shot cost "
            f"exceeds {thr[k1]:.3f} ms\n(1 sub-job per job) or "
            f"{thr[k2]:.3f} ms (per PUB), with {ovh} s overhead per sub-job.",
            transform=ax.transAxes, ha="right", va="bottom", fontsize=11,
            color=fl.PALETTE["grey_2"])
    ax.set_xlim(0, max(p["shots"] for p in paths) / 1e3 * 1.04)
    ax.set_ylim(0, 900)
    ax.set_xlabel("Total shots on the path, including calibration (×10³)")
    ax.set_ylabel("Modelled QPU time (s)")
    vh = [Line2D([], [], ls="none", marker=mk, ms=8.5, mfc="black" if f else "white", mec="black",
                 mew=1.6, label=lab) for _k, lab, mk, f in variants]
    gh = [Line2D([], [], ls="none", marker="s", ms=10, color=fl.ROLE["L-direct"],
                 label="L-direct adaptive campaign, allowed paths"),
          Line2D([], [], ls="none", marker="s", ms=10, color=fl.ROLE["package"],
                 label="paths not allowed by adaptive rules"),
          Line2D([], [], ls="none", marker="D", ms=9, color=fl.ROLE["H-direct-line"],
                 label="H-direct fixed-N plans\n(N = " + " / ".join(f"{int(k):,}" for k in sorted(hd["budget_fixed_N"].keys(), key=int)) + ";\ndiamond = base,\n"
                       "down-triangle = pessimistic)")]
    leg1 = lax.legend(handles=gh, loc="upper left", fontsize=11.5, bbox_to_anchor=(0.0, 1.0),
                      title="paths (colour)", title_fontsize=12, alignment="left")
    lax.add_artist(leg1)
    lax.legend(handles=vh, loc="upper left", fontsize=11.5, bbox_to_anchor=(0.0, 0.42),
               title="R5 cost variant (shape / fill)", title_fontsize=12, alignment="left")
    ax.set_yticks([0, 100, 200, 300, 400, 500, 600, 700, 800])
    fl.panel_label(ax, "(b)", x=-0.095, y=1.0)

    fl.add_caveat(fig, fl.SIM_CAVEAT + "  QPU time uses the R5 usage model (assumed overheads).",
                  y=0.035)
    outs = fl.finalize_figure(fig, PAPER / "figures" / NAME, formats=["png", "pdf"], dpi=300)

    caption = (
        "Campaign operating characteristic and budget (W7, simulated on exact laws). (a) Probability that all "
        "10 target keys are certified, per noise scenario, for the registered L-direct adaptive campaign v3 "
        f"(KAT gate, N_T rule and budget cap included; {ntr:,} simulated campaigns per scenario), for L-direct "
        "with fixed N per key, and for H-direct with the fixed N_T chosen by decision H-D1 and registered in campaign v4 "
        f"(N = {hd1:,}); the fixed-N rows simulate the targets only, without the KAT gate. The adaptive "
        "campaign stops without certifying (no false certification) at x1.5 and above, mainly because the KAT "
        f"escalation does not certify. False certifications: L-direct {falseL} in {tablesL:,} simulated tables, "
        f"H-direct fixed N {falseH} in {tablesH:,}. (b) Modelled QPU seconds for each campaign path versus total shots, under "
        "four variants of the R5 usage model; the dashed line is the 480 s limit of criterion E. All allowed "
        f"paths stay below the limit (worst: {worst['base_one']:.1f} s base, {worst['pess_per_pub']:.1f} s "
        "pessimistic per PUB). Registered per-job max_execution_time caps are not shown and can exceed the limit "
        "(see text). Simulation only; assumed noise and QPU-time models."
    )
    ev.update_manifest(NAME, Path(__file__), outs, rec, caption,
                       notes=["Only p_all10, p_all10_wilson and path totals are read; p_by_key (file-ID order) "
                              "and per-file durations are not accessed.",
                              "Wilson intervals for fixed-N rows are computed from p_all10 x trials."],
                       not_made=["End-to-end H-direct campaign with KAT gate (not simulated in M4R; pending M4H)."])
    print("wrote", *[str(p) for p in outs])


if __name__ == "__main__":
    main()
