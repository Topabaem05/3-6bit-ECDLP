"""Figure 9: key-free dependence stress of the frozen campaign v4 rev 1 (r = 11, H-direct / T5 /
(4,4), N_T = 8,192) and of gate options: probability that a campaign reports a false certification
versus the strength eps of a key-free noise family, per gate configuration.  Simulation only.

(a) Common-mode copy noise on every PUB (with probability eps the recorded v is replaced by u),
    K-median.  Campaign-level probabilities combined exactly from per-PUB Monte Carlo distributions
    (kf_gap/mitigation m3_combine; canaries and the order guard not modelled there).  The dotted
    line is the mean per-target wrong-key certification of rule S alone (no gate).
(b) Common-mode constructed record map v <- 2u + 8 (mod 16) on every PUB, K-median: direct
    simulation of the registered procedure including canaries (kf_gap/check c1), Wilson 95 %
    intervals; star markers: the worst cell found (K-good, v <- 10u, eps = 0.4725).
(c) Noise on the target circuits only (the gate circuits are unaffected): copy v <- u on targets
    only, and a circuit-bound mirror v <- -v on all non-KAT circuits (check counterexample C2);
    direct simulation (kf_gap/check c3).  The frame-consistency check (F-C + FRAME_ALARM) was
    simulated but NOT adopted (decision H-D6); it is drawn in grey for reference.

Configurations: 'v4' = frozen KAT gate (keys 2, 3, strict replicate rule) + frozen KF gate (+ canaries
where modelled); 'v4 + KF-G' = v4 plus the general-alternative KF independence e-value at
alpha_KF = 1e-3, the gate set adopted for campaign v4.1 (decision H-D6; v4.1 itself is being
re-verified and is not shown).  Zero counts are drawn on the '0' row; for direct simulations a thin
bar shows the Wilson 95 % upper limit.

Evidence (read-only):
  r6_m4_redesign/kf_gap/mitigation/out/m3_combine.json, kf_gap/mitigation/RESULTS.md
  r6_m4_redesign/kf_gap/check/results.json
  r6_m4_redesign/verification/v_proof2/results.json   (analytic campaign bound, classes (i)/(ii))
  r6_m4_redesign/MILESTONE_H.md                       (decision H-D6, alpha_KF)
All inputs are aggregates indexed by key or role; no file-ID -> key linkage is read.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import numpy as np

PAPER = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PAPER))
import evlib as ev  # noqa: E402
import figlib as fl  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.ticker import FixedLocator, NullFormatter, NullLocator  # noqa: E402

NAME = "fig9_kfgap"
KG = "r6_m4_redesign/kf_gap/"
M3 = KG + "mitigation/out/m3_combine.json"
MRES = KG + "mitigation/RESULTS.md"
CHK = KG + "check/results.json"
VP2 = "r6_m4_redesign/verification/v_proof2/results.json"
MSH = "r6_m4_redesign/MILESTONE_H.md"

ZERO = 3e-8
YLIM = (1.3e-8, 2.5)
C_V4 = fl.ROLE["L-direct"]            # blue: the judged (frozen) procedure
C_V41 = fl.ROLE["H-direct-line"]      # green: the adopted improvement
C_NOKAT = fl.PALETTE["red_strong"]    # red: a gate removed (baseline)
C_SOLO = fl.PALETTE["teal"]
C_RAW = fl.PALETTE["grey_2"]
C_FRAME = fl.PALETTE["grey_1"]


def zfix(vals, k=0):
    """Map exact zeros to the '0' row (with a small per-series offset so series stay visible)."""
    return [ZERO * 1.28 ** k if v == 0 else v for v in vals]


def style_axis(ax, xlabel, xlim):
    ax.set_yscale("log")
    ax.set_ylim(*YLIM)
    ax.set_xlim(*xlim)
    ax.yaxis.set_major_locator(FixedLocator([ZERO] + [10.0 ** e for e in range(-7, 1)]))
    ax.set_yticklabels(["0"] + [f"10$^{{{e}}}$" if e else "1" for e in range(-7, 1)])
    ax.yaxis.set_minor_locator(NullLocator())
    ax.yaxis.set_minor_formatter(NullFormatter())
    yt = ax.get_yaxis_transform()
    for yb in (5.6e-8, 6.6e-8):   # axis break between the zero row and the log scale
        ax.plot([-0.022, 0.022], [yb / 1.06, yb * 1.06], transform=yt, color="black", lw=1.6, clip_on=False,
                zorder=6)
    ax.axhspan(YLIM[0], 7.5e-8, color=fl.PALETTE["neutral"], alpha=0.25, lw=0, zorder=0)
    ax.set_xlabel(xlabel)


def direct_series(ax, eps, recs, color, marker, ls, label, k, mfc=None, z=4):
    """Direct-simulation counts with Wilson 95 % intervals; zeros on the '0' row with an upper-limit bar."""
    rates = [r["fc"] / r["T"] for r in recs]
    ys = zfix(rates, k)
    ax.plot(eps, ys, ls=ls, marker=marker, ms=8.5, color=color, mfc=mfc or color, mec="black" if mfc is None
            else color, mew=0.7 if mfc is None else 1.8, lw=2.0, label=label, zorder=z)
    for x, r, y in zip(eps, recs, ys):
        lo, hi = r["fc_wilson95"]
        if r["fc"] == 0:
            ax.plot([x, x], [y, hi], color=color, lw=1.0, alpha=0.45, zorder=z - 1)
            ax.plot([x], [hi], marker="_", ms=9, color=color, alpha=0.6, zorder=z - 1)
        else:
            ax.plot([x, x], [max(lo, 1.1e-7), hi], color=color, lw=1.6, zorder=z - 1)


def main():
    rec = ev.Recorder()
    m3 = rec.json(M3)
    chk = rec.json(CHK)
    vp2 = rec.json(VP2)
    if vp2["verdict"]["line"] != "F-analytic-v4: PROVED":
        raise ValueError("V-proof2 verdict is not PROVED; the reference bound may not be drawn")
    camp_bound = vp2["verdict"]["campaign_bound_10_targets"]
    setting_m3 = rec.regex(MRES, r"## 3\. 우리 설계에서 F1b의 재현 \(N = ([0-9,]+), (K-[a-z]+)\)", 2, cast=str)
    n_m3 = rec.regex(MRES, r"## 3\. 우리 설계에서 F1b의 재현 \(N = ([0-9,]+), (K-[a-z]+)\)", 1, cast=int)
    tables_pub = rec.regex(MRES, r"스트레스: 회로마다 ([0-9,]+)표", 1, cast=int)
    alpha_kf = rec.regex(MSH, r"α_KF = (1e-\d+)", 1, cast=float)
    hd6 = rec.text(MSH)
    if not re.search(r"\*\*채택하지 않음:\*\* 프레임 일관성", hd6):
        raise ValueError("decision H-D6 no longer records that frames were not adopted; revise panel (c)")

    # ---- configuration definitions (asserted, not assumed) ----
    cfg = m3["configs"]
    want = {"v4": ([2, 3], "frozen"), "v4_noKAT": ([], "frozen"), "solo_KFG_a1e-3": ([], ["kfg", alpha_kf]),
            "b_KFG_a1e-3": ([2, 3], ["kfg", alpha_kf])}
    for c, (kats, kf) in want.items():
        got = cfg[c].raw()
        if list(got["kats"]) != kats or got["kf"] != kf or got["frames"] != 1:
            raise ValueError(f"mitigation config {c} differs from the expected definition: {got}")

    fl.apply_publication_style(fl.FigureStyle(font_size=15, axes_linewidth=2))
    fig, axes = fl.create_subplots(1, 3, figsize=(20.5, 7.2),
                                   gridspec_kw={"width_ratios": [1.25, 0.95, 1.1], "wspace": 0.3})

    def ref_line(ax, text=True):
        ax.axhline(camp_bound, color=fl.PALETTE["grey_3"], lw=1.4, ls="--", zorder=1)
        if text:
            ax.text(0.015, camp_bound * 1.5, f"analytic campaign bound {camp_bound:.0e} (classes (i)/(ii) only;\n"
                    "does not apply to these key-free laws)".replace("e-06", "×10$^{-6}$").replace("9×", "9 ×"),
                    transform=ax.get_yaxis_transform(), fontsize=11, color=fl.PALETTE["grey_3"], va="bottom",
                    linespacing=1.05)

    # ---------------- (a) common-mode copy N1, exact combination ----------------
    ax = axes[0]
    fam = "N1"
    tab = m3["table"]

    def series(c, key="campaign_fc"):
        rows = [r for r in tab[c] if r["family"] == fam]
        return [r["eps"] for r in rows], [r[key] for r in rows]

    e0, raw = series("v4", "target_fc_mean")
    for c in ("v4_noKAT", "solo_KFG_a1e-3", "b_KFG_a1e-3"):
        e1, raw1 = series(c, "target_fc_mean")
        if e1 != e0 or max(abs(a - b) for a, b in zip(raw, raw1)) > 1e-12:
            raise ValueError("per-target false certification differs between configurations")
    ax.plot(e0, zfix(raw, 4), ":", color=C_RAW, lw=2.4, label="rule S alone: mean per-target wrong-key rate")
    spec_a = [("v4_noKAT", C_NOKAT, "s", "-", "v4 without KAT gate (frozen KF only)", 0),
              ("solo_KFG_a1e-3", C_SOLO, "v", "-", "frozen KF + KF-G, no KAT gate", 1),
              ("v4", C_V4, "o", "-", "frozen v4 (KAT gate + frozen KF)", 2),
              ("b_KFG_a1e-3", C_V41, "D", "-", "v4 + KF-G (gate set adopted for v4.1)", 3)]
    worst_a = {}
    for c, col, mk, ls, lab, k in spec_a:
        e, v = series(c)
        worst_a[c] = max(v)
        ax.plot(e, zfix(v, k), ls, marker=mk, ms=6.5, color=col, mec="black", mew=0.5, lw=2.0, label=lab, zorder=4)
    ref_line(ax)
    style_axis(ax, "ε (probability of the copy v ← u on every PUB)", (min(e0) - 0.02, max(e0) + 0.02))
    ax.set_ylabel("P(campaign reports a false certification)")
    ax.set_title(f"(a) common-mode copy, {setting_m3}, exact combination", fontsize=14.5, loc="left")
    ax.legend(loc="upper left", bbox_to_anchor=(-0.02, -0.16), fontsize=11.5, ncol=1)

    # ---------------- (b) constructed map v <- 2u + 8, direct simulation ----------------
    ax = axes[1]
    c1 = chk["c1_protocol"]
    keys = sorted((k for k in c1.keys() if k.startswith("K-median|map2_8|")), key=lambda k: float(k.split("|")[2]))
    eps_b = [float(k.split("|")[2]) for k in keys]
    spec_b = [("v4_noKAT", C_NOKAT, "s", "-", None, "v4 without KAT gate", 0),
              ("v4_no_canary", C_V4, "o", "--", "white", "frozen v4 without canaries", 1),
              ("v4", C_V4, "o", "-", None, "frozen v4 (registered canaries)", 2),
              ("v4+KFG", C_V41, "D", "-", None, "v4 + KF-G", 3)]
    trials_b = {c1[k]["T"] for k in keys}
    for c, col, mk, ls, mfc, lab, k in spec_b:
        recs = [c1[kk]["configs"][c] for kk in keys]
        recs = [dict(fc=r["fc"], T=c1[kk]["T"], fc_wilson95=list(r["fc_wilson95"])) for r, kk in zip(recs, keys)]
        direct_series(ax, eps_b, recs, col, mk, ls, lab, k, mfc=mfc)
    wk = "K-good|copy_mul10|0.4725"
    wc = c1[wk]
    w_eps = float(wk.split("|")[2])
    for c, col, k in (("v4", C_V4, 2), ("v4+KFG", C_V41, 3)):
        r = wc["configs"][c]
        y = r["fc_rate"] if r["fc"] > 0 else ZERO * 1.28 ** k
        ax.plot([w_eps], [y], marker="*", ms=17, color=col, mec="black", mew=0.7, zorder=6, ls="none")
        if r["fc"] > 0:
            ax.plot([w_eps, w_eps], list(r["fc_wilson95"]), color=col, lw=1.6, zorder=5)
    worst_v4 = wc["configs"]["v4"]
    ax.annotate(f"worst cell found: K-good, v ← 10u,\nε = {w_eps:g}: {worst_v4['fc']:,}/{wc['T']:,} "
                f"({100 * worst_v4['fc_rate']:.2f}%)", xy=(w_eps, worst_v4["fc_rate"]), xytext=(0.385, 0.08),
                fontsize=11, arrowprops=dict(arrowstyle="-", color=fl.PALETTE["grey_2"], lw=1.0),
                color=fl.PALETTE["grey_2"])
    ref_line(ax, text=False)
    style_axis(ax, "ε (probability of the map v ← 2u + 8 on every PUB)", (0.38, 0.51))
    ax.set_title("(b) constructed map, K-median, direct", fontsize=14.5, loc="left")
    tr = sorted(trials_b)
    ax.legend(loc="upper left", bbox_to_anchor=(-0.02, -0.16), fontsize=11.5, ncol=1,
              title=f"{tr[0]:,}–{tr[-1]:,} campaigns per point; star: worst cell", title_fontsize=11)

    # ---------------- (c) noise on target circuits only ----------------
    ax = axes[2]
    c3 = chk["c3_counter"]

    def c3_keys(prefix):
        ks = [k for k in c3.keys() if k.startswith(prefix) and len(k.split("|")) == 3]
        return sorted(ks, key=lambda k: float(k.split("|")[2]))

    fams = [("copy_tgt_only|K-median|", "copy v ← u, target circuits only", "s"),
            ("vneg_circuits_noKAT|K-median|", "mirror v ← −v, non-KAT circuits (C2)", "^")]
    leak = {}
    for pre, lab, mk in fams:
        ks = c3_keys(pre)
        eps = [float(k.split("|")[2]) for k in ks]
        v4r = [c3[k]["configs"]["v4"] for k in ks]
        kfg = [c3[k]["configs"]["v4+KFG"] for k in ks]
        if any(a["fc"] != b["fc"] for a, b in zip(v4r, kfg)):
            raise ValueError(f"{pre}: v4 and v4 + KF-G differ; draw them separately")
        recs = [dict(fc=r["fc"], T=c3[k]["T"], fc_wilson95=list(r["fc_wilson95"])) for r, k in zip(v4r, ks)]
        direct_series(ax, eps, recs, C_V41, mk, "-", f"v4 and v4 + KF-G (identical): {lab}", 2)
        fr = [c3[k]["configs"]["frames_only_alarm"] for k in ks]
        frecs = [dict(fc=r["fc"], T=c3[k]["T"], fc_wilson95=list(r["fc_wilson95"])) for r, k in zip(fr, ks)]
        direct_series(ax, eps, frecs, C_FRAME, mk, "--", f"frame check, not adopted: {lab}", 0, mfc="white", z=3)
        leak[pre] = (recs, frecs, eps)
    ref_line(ax, text=False)
    style_axis(ax, "ε (strength of the target-only noise)", (0.15, 0.84))
    ax.set_title("(c) noise on target circuits only, K-median, direct", fontsize=14.5, loc="left")
    ax.legend(loc="upper left", bbox_to_anchor=(-0.02, -0.16), fontsize=11.5, ncol=1)

    fl.add_caveat(fig, fl.SIM_CAVEAT + "\nThe key-free noise families are assumptions (some constructed to defeat the "
                  "gates); there is no hardware evidence for them. Campaign v4.1 itself is being re-verified and is "
                  "not shown.", y=-0.47, x=0.07)
    outs = fl.finalize_figure(fig, PAPER / "figures" / NAME, formats=["png", "pdf"], dpi=300)

    tgt = leak["copy_tgt_only|K-median|"][0]
    c2 = leak["vneg_circuits_noKAT|K-median|"]
    i_c2 = max(range(len(c2[1])), key=lambda i: c2[1][i]["fc"] / c2[1][i]["T"])
    caption = (
        "Key-free dependence stress of the frozen campaign v4 rev 1 (r = 11, H-direct, N_T = "
        f"{n_m3:,}) and of gate options; simulation only. (a) Common-mode copy noise on every PUB ({setting_m3}): "
        "campaign-level false-certification probability combined exactly from per-PUB Monte Carlo distributions "
        f"({tables_pub:,} tables per circuit; canaries not modelled). Rule S alone certifies a wrong key for most "
        f"targets; without the KAT gate the campaign reports a false certification with probability up to "
        f"{worst_a['v4_noKAT']:.3f}; the frozen v4 and v4 + KF-G (alpha_KF = {alpha_kf:g}) report none. (b) A "
        "constructed record map on every PUB, direct simulation of the registered procedure with canaries (Wilson 95% "
        f"intervals); star: worst cell found (K-good, v <- 10u, eps = {w_eps:g}), {worst_v4['fc']:,} of {wc['T']:,} "
        f"campaigns for frozen v4 and 0 with KF-G. (c) Noise on the target circuits only: no gate of v4 or of the "
        f"v4.1 gate set sees it ({tgt[0]['fc']:,}/{tgt[0]['T']:,} false certifications for target-only copy); the "
        f"frame check (simulated, not adopted by decision H-D6) stops target-only copy but passes the circuit-bound "
        f"counterexample C2 at up to {c2[1][i_c2]['fc']:,}/{c2[1][i_c2]['T']:,}. Dashed line: analytic campaign bound "
        f"{camp_bound:g} of V-proof2, valid only for data-law classes (i)/(ii). Zero counts are drawn on the '0' "
        "row; thin bars show Wilson 95% upper limits. The noise families are assumptions without hardware evidence."
    )
    ev.update_manifest(NAME, Path(__file__), outs, rec, caption,
                       notes=["Configurations asserted against kf_gap/mitigation m3 config definitions; check c1/c3 "
                              "configurations named as in check/results.json.",
                              "v4.1 results (w13_campaign_v4_1, verification/v_eval4) are not read; the 'v4 + KF-G' "
                              "curves are kf_gap simulations of the gate set, not of the registered v4.1 campaign."])
    print("wrote", *[str(p) for p in outs])


if __name__ == "__main__":
    main()
