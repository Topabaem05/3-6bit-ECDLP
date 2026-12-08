"""Figure 13: live ibm_kingston hardware executions across all three runs --
(1) v4.4.1 Attempt #1 (clean Gate A stop on patch (58,71,72,70,69)),
(2) Amendment 2 v4.4.2 (10/10 targets certified correct on patch (58,71,72,70,69)), and
(3) unmodified prospective confirmatory replication v4.4.2-conf (10/10 targets certified
    correct on physically disjoint patch (4,3,16,2,1)).

Reads only sanitized public return files of w20, w22, and w24 plus the Amendment 2
registration parameters of w21. Decode tables are opened solely through Node.raw() on
'tables' and are never iterated by key.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

PAPER = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PAPER))
import evlib as ev  # noqa: E402
import figlib as fl  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

NAME = "fig13_hardware"
W20 = "r6_m4_redesign/w20_hardware_attempt1_v4_4_1/public/"
W22 = "r6_m4_redesign/w22_hardware_run_v4_4_2/public/"
W24 = "r6_m4_redesign/w24_hardware_replication_v4_4_2/public/"
GC = "r6_m4_redesign/w21_campaign_v4_4_2/integrate/out/guards_calibration_v44.json"
CAMP = "r6_m4_redesign/w21_campaign_v4_4_2/campaign_v4_4_2.json"
THR1 = -math.log(1e-7)
THR2 = -math.log(9e-7)
JOBCOL = {
    "P1": fl.PALETTE["teal"],
    "P1b": "#7FB9C0",
    "PRE": fl.PALETTE["violet"],
    "A": fl.PALETTE["blue_secondary"],
    "B": fl.PALETTE["green_3"],
}


def tables(rec, f):
    return list(rec.json(f)["tables"].raw().values())


def ledger(rec, f):
    return {e["job"]: e["usage_s"] for e in rec.json(f)["entries"]}


def extract_job_b(rec, wdir, label):
    dB = tables(rec, wdir + "decode_B.json")
    out = rec.json(wdir + "outcome.json")
    if not (out["outcome"] == "success" and out["n_certified_correct"] == 10 and out["n_false_reported"] == 0):
        raise ValueError(f"{label} outcome is not 10/10 success")
    tg = {t["cert_key"]: t for t in dB if t["role"] == "target" and t["certified"]}
    kat = {t["cert_key"]: t for t in dB if t["role"] == "kat"}
    kf = [t for t in dB if t["role"] == "kf"]
    if sorted(tg) != list(range(1, 11)) or sorted(kat) != [2, 3] or len(kf) != 1:
        raise ValueError(f"{label} unexpected Job B table set")
    return tg, kat, kf[0]


def main():
    rec = ev.Recorder()
    tg2, kat2, kfb2 = extract_job_b(rec, W22, "w22")
    tg3, kat3, kfb3 = extract_job_b(rec, W24, "w24")

    kfa1 = [t for t in tables(rec, W20 + "decode_A.json") if t["role"] == "kf"][0]
    kfa2 = [t for t in tables(rec, W22 + "decode_A.json") if t["role"] == "kf"][0]
    kfa3 = [t for t in tables(rec, W24 + "decode_A.json") if t["role"] == "kf"][0]

    cb0 = [
        ("Initial run\nJob A\n(q71)", kfa1["marginal_collapse_guard"]["bit_rates"][4], fl.PALETTE["red_strong"]),
        ("Amended run\nJob A\n(q71)", kfa2["marginal_collapse_guard"]["bit_rates"][4], fl.PALETTE["blue_secondary"]),
        ("Amended run\nJob B\n(q71)", kfb2["marginal_collapse_guard"]["bit_rates"][4], fl.PALETTE["blue_secondary"]),
        ("Confirmatory\nJob A\n(q3)", kfa3["marginal_collapse_guard"]["bit_rates"][4], fl.PALETTE["green_3"]),
        ("Confirmatory\nJob B\n(q3)", kfb3["marginal_collapse_guard"]["bit_rates"][4], fl.PALETTE["green_3"]),
    ]

    g = rec.json(GC)
    old_max = g["thresholds"]["R3_MG"]["bit_rate_max"][4]
    new_max = g["thresholds"]["R3_MG"]["kf_bit_rate_max"][4]
    qref = rec.regex(GC, r"KF_0_0\.003\.npz cb = \[([0-9.]+)", 1, float)
    CAPSUM = rec.json(CAMP)["budget"]["v4_4_acceptance"]["worst_cap_sum_s"]

    led1 = ledger(rec, W20 + "ledger.json")
    led2 = ledger(rec, W22 + "ledger.json")
    led3 = ledger(rec, W24 + "ledger.json")

    fl.apply_publication_style(fl.FigureStyle(font_size=12.5, axes_linewidth=1.5))
    fig, axes = fl.create_subplots(2, 1, figsize=(14.0, 13.4), gridspec_kw={"height_ratios": [1.05, 1.25]})
    axa, axb = axes

    # ---- Panel (a): Paired Job B log E_I and min pair log e-value across both certified runs
    labels = [f"key {k}" for k in range(1, 11)] + ["KAT 2", "KAT 3", "KF"]
    xs = list(range(len(labels)))
    ei2, pw2, ei3, pw3 = [], [], [], []
    for k in range(1, 11):
        ei2.append(tg2[k]["log_EI"])
        pw2.append(tg2[k]["pair_margin"] + THR1)
        ei3.append(tg3[k]["log_EI"])
        pw3.append(tg3[k]["pair_margin"] + THR1)
    for k in (2, 3):
        ei2.append(kat2[k]["log_EI"])
        pw2.append(kat2[k]["pair_margin"] + THR1)
        ei3.append(kat3[k]["log_EI"])
        pw3.append(kat3[k]["pair_margin"] + THR1)
    ei2.append(kfb2["log_EI"])
    pw2.append(float("nan"))
    ei3.append(kfb3["log_EI"])
    pw3.append(float("nan"))

    w = 0.36
    c2 = [fl.PALETTE["blue_secondary"]] * 10 + [fl.PALETTE["teal"]] * 2 + [fl.PALETTE["grey_2"]]
    c3 = [fl.PALETTE["green_3"]] * 10 + ["#7FB9C0"] * 2 + ["#B0B0B0"]
    axa.bar([x - w / 2 for x in xs], ei2, width=w, color=c2, edgecolor="white", zorder=3)
    axa.bar([x + w / 2 for x in xs], ei3, width=w, color=c3, edgecolor="white", zorder=3)

    axa.plot(
        [x - w / 2 for x, v in zip(xs, pw2) if v == v],
        [v for v in pw2 if v == v],
        "D",
        color="#1A237E",
        ms=5.2,
        zorder=5,
        label="min pair log e-value (amended, q71)",
    )
    axa.plot(
        [x + w / 2 for x, v in zip(xs, pw3) if v == v],
        [v for v in pw3 if v == v],
        "o",
        color=fl.PALETTE["violet"],
        ms=5.2,
        zorder=5,
        label="min pair log e-value (confirmatory, q3)",
    )
    axa.axhline(
        THR2,
        color=fl.PALETTE["red_strong"],
        ls="--",
        lw=1.9,
        zorder=4,
        label=rf"$\ln(1/\alpha_2)={THR2:.2f}$ (independence threshold)",
    )
    axa.axhline(
        THR1,
        color=fl.PALETTE["grey_2"],
        ls=":",
        lw=1.8,
        zorder=4,
        label=rf"$\ln(1/\alpha_1)={THR1:.2f}$ (pair threshold)",
    )
    axa.axhline(0, color="black", lw=1.0, zorder=2)
    axa.axvline(9.5, color="#CCCCCC", ls="-", lw=1.0, zorder=1)
    axa.axvline(11.5, color="#CCCCCC", ls="-", lw=1.0, zorder=1)
    axa.set_xticks(xs)
    axa.set_xticklabels(labels, fontsize=10.5)
    axa.set_ylabel(r"$\log\bar I_N$ (nats)")
    axa.set_ylim(-45, 430)
    axa.spines["top"].set_visible(False)
    axa.spines["right"].set_visible(False)
    hl = [h for h in axa.get_lines() if h.get_label() and not h.get_label().startswith("_")]
    axa.legend(
        handles=[
            Patch(facecolor=fl.PALETTE["blue_secondary"], label="Amended targets (58,71,72,70,69): 10/10"),
            Patch(facecolor=fl.PALETTE["green_3"], label="Confirmatory targets (4,3,16,2,1): 10/10"),
            Patch(facecolor=fl.PALETTE["teal"], label="KATs (left: amended, right: confirmatory)"),
            Patch(facecolor=fl.PALETTE["grey_2"], label="KF control (not certified in either run)"),
            *hl,
        ],
        loc="upper center",
        ncol=2,
        fontsize=9.3,
        frameon=True,
        facecolor="white",
        framealpha=0.92,
    )
    fl.panel_label(axa, "(a)")
    axa.set_title(
        "Live ibm_kingston Job B: 10/10 certified on patch (58,71,72,70,69) and 10/10 on disjoint patch (4,3,16,2,1)",
        fontsize=12.2,
    )

    # ---- Panel (b) top: KF cb[0] across all 5 observations
    axb.axis("off")
    sub = axb.inset_axes([0.0, 0.56, 1.0, 0.44])
    names = [r[0] for r in cb0]
    vals = [r[1] for r in cb0]
    cols = [r[2] for r in cb0]
    sub.bar(range(len(vals)), vals, color=cols, width=0.48, edgecolor="white", zorder=3)
    for i, v in enumerate(vals):
        y_txt = v - 0.032 if v > 0.46 else v + 0.012
        t_col = "white" if v > 0.46 else fl.PALETTE["green_3"]
        sub.text(i, y_txt, f"{v:.4f}", ha="center", va="bottom" if v <= 0.46 else "top",
                 fontsize=10.5, color=t_col, fontweight="bold", zorder=6)
    sub.axhline(old_max, color=fl.PALETTE["red_strong"], ls="--", lw=1.8, zorder=4)
    sub.axhline(qref, color=fl.PALETTE["violet"], ls="-.", lw=1.8, zorder=4)
    sub.axhline(new_max, color=fl.PALETTE["green_3"], ls=":", lw=2.1, zorder=4)
    sub.text(4.85, old_max - 0.010, f"unamended envelope {old_max:.4f}", ha="right", va="top",
             color=fl.PALETTE["red_strong"], fontsize=9.8)
    sub.text(4.85, qref + 0.008, f"qutrit leakage ref {qref:.4f}", ha="right", va="bottom",
             color=fl.PALETTE["violet"], fontsize=9.8)
    sub.text(4.85, new_max + 0.008, f"amended envelope {new_max:.2f}", ha="right", va="bottom",
             color=fl.PALETTE["green_3"], fontsize=9.8)
    sub.set_xticks(range(len(vals)))
    sub.set_xticklabels(names, fontsize=9.8)
    sub.set_ylim(0.38, 0.72)
    sub.set_xlim(-0.55, 4.95)
    sub.set_ylabel("KF control $c_b[0]$ rate")
    sub.spines["top"].set_visible(False)
    sub.spines["right"].set_visible(False)
    sub.text(
        -0.48,
        0.695,
        "Initial run stopped cleanly at Gate A; disjoint patch (q3) clears even the unamended envelope",
        fontsize=9.8,
        color="#333333",
    )
    fl.panel_label(sub, "(b)")

    # ---- Panel (b) bottom: QPU charge time across all three live runs
    bot = axb.inset_axes([0.0, 0.0, 1.0, 0.39])
    rows = [
        ("Initial run\n(q71, Gate A STOP)", led1),
        ("Amended run\n(q71, 10/10)", led2),
        ("Confirmatory replication\n(q3, 10/10)", led3),
    ]
    for yi, (lab, led) in enumerate(rows):
        x = 0.0
        for j in ("P1", "P1b", "PRE", "A", "B"):
            if j in led:
                bot.barh(yi, led[j], left=x, height=0.58, color=JOBCOL[j], edgecolor="white", zorder=3)
                if led[j] >= 15:
                    bot.text(
                        x + led[j] / 2,
                        yi,
                        f"{j}\n{led[j]:g}s",
                        ha="center",
                        va="center",
                        fontsize=8.2,
                        color="white",
                        fontweight="bold",
                        zorder=5,
                    )
                x += led[j]
        bot.text(x + 6, yi, f"{x:g} s", va="center", fontsize=10.8, fontweight="bold")
    cum = sum(led1.values()) + sum(led2.values()) + sum(led3.values())
    bot.axvline(600, color=fl.PALETTE["grey_2"], ls=":", lw=2.0)
    bot.text(596, 2.62, "600 s Open Plan", ha="right", fontsize=9.8, color=fl.PALETTE["grey_2"])
    bot.axvline(CAPSUM, color=fl.PALETTE["red_strong"], ls="--", lw=1.8)
    bot.text(CAPSUM - 4, 2.62, f"{CAPSUM:g} s worst cap sum", ha="right", fontsize=9.8, color=fl.PALETTE["red_strong"])
    bot.legend(
        handles=[Patch(facecolor=JOBCOL[j], label=f"{j} ({led3[j]:g} s)") for j in ("P1", "P1b", "PRE", "A", "B")],
        loc="center right",
        ncol=1,
        fontsize=9.5,
        frameon=False,
    )
    bot.set_yticks([0, 1, 2])
    bot.set_yticklabels([r[0] for r in rows], fontsize=10.0)
    bot.set_ylim(2.85, -0.6)
    bot.set_xlim(0, 640)
    bot.set_xlabel(f"measured QPU charge time (s); all three runs together {cum:g} s of 600 s ({600 - cum:g} s remaining)")
    bot.spines["top"].set_visible(False)
    bot.spines["right"].set_visible(False)

    fl.add_caveat(
        fig,
        "Live IBM Heron r2 (ibm_kingston) runs across two disjoint qubit patches and fresh calibration cycles; "
        "one operator (procedural separation); hardware benchmark on order-11 group, not cryptanalysis.",
        y=0.015,
        x=0.02,
    )
    outs = fl.finalize_figure(fig, PAPER / "figures" / NAME, formats=["png", "pdf"], dpi=300)
    caption = (
        "Live hardware executions on ibm_kingston across three frozen runs. (a) Job B log e-values of the 4-fold "
        "cross-fit independence e-value and minimum pair log e-value for all 10 blind targets, two known-answer tests, "
        "and the key-free control in both Amendment 2 (v4.4.2, patch (58,71,72,70,69), blue) and the unmodified "
        "prospective confirmatory replication (v4.4.2-conf, disjoint patch (4,3,16,2,1), green): 10/10 targets are "
        "certified correct with zero false certifications in both runs (p = 1/3,628,800 each). (b) Top: KF control "
        "marginal rate c_b[0] across all five Job A/B observations against the v4.4.1 envelope (0.5502), qutrit "
        "leakage reference (0.5681), and Amendment 2 envelope (0.66); the cleaner disjoint patch (q3) clears even the "
        "unamended v4.4.1 envelope. Bottom: measured QPU time per job across all three runs (183 s total of 600 s)."
    )
    ev.update_manifest(
        NAME,
        Path(__file__),
        outs,
        rec,
        caption,
        notes=["Decode tables are read through Node.raw() on 'tables'; no file ID or file-ID to key mapping is used."],
    )
    print("wrote", *[str(p) for p in outs])


if __name__ == "__main__":
    main()
