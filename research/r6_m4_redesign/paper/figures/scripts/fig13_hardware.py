"""Figure 13: live ibm_kingston hardware execution -- v4.4.1 Attempt #1 (clean Gate A stop) and the
Amendment 2 run v4.4.2 (10/10 targets certified correct).  Reads only the sanitized public return
files of w20_hardware_attempt1_v4_4_1 and w22_hardware_run_v4_4_2 plus the Amendment 2 registration
numbers of w21_campaign_v4_4_2.  The decode tables are keyed by re-blinded file IDs: they are opened
only through Node.raw() on the 'tables' object and are never iterated by key.

Panel (a): per-table log e-values of the 4-fold cross-fit independence e-value and the minimum pair
           log e-value of the 10 certified targets, the two Job B known-answer tests and the Job B
           key-free control, against the registered thresholds ln(1/alpha2) and ln(1/alpha1).
Panel (b): KF cb[0] marginal rate in the three Job A / Job B observations against the v4.4.1
           envelope, the frozen qutrit-leakage reference and the Amendment 2 envelope; below it the
           measured QPU charge time per job of both runs against the 600 s allowance.
Evidence (read-only):
  r6_m4_redesign/w22_hardware_run_v4_4_2/public/{decode_A,decode_B,ledger,outcome}.json
  r6_m4_redesign/w20_hardware_attempt1_v4_4_1/public/{decode_A,ledger}.json
  r6_m4_redesign/w21_campaign_v4_4_2/integrate/out/guards_calibration_v44.json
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
GC = "r6_m4_redesign/w21_campaign_v4_4_2/integrate/out/guards_calibration_v44.json"
CAMP = "r6_m4_redesign/w21_campaign_v4_4_2/campaign_v4_4_2.json"
THR1 = -math.log(1e-7)
THR2 = -math.log(9e-7)
JOBCOL = {"P1": fl.PALETTE["teal"], "P1b": "#7FB9C0", "PRE": fl.PALETTE["violet"],
          "A": fl.PALETTE["blue_secondary"], "B": fl.PALETTE["green_3"]}


def tables(rec, f):
    return list(rec.json(f)["tables"].raw().values())


def ledger(rec, f):
    return {e["job"]: e["usage_s"] for e in rec.json(f)["entries"]}


def main():
    rec = ev.Recorder()
    dB = tables(rec, W22 + "decode_B.json")
    dA2 = tables(rec, W22 + "decode_A.json")
    dA1 = tables(rec, W20 + "decode_A.json")
    out = rec.json(W22 + "outcome.json")
    if not (out["outcome"] == "success" and out["n_certified_correct"] == 10 and out["n_false_reported"] == 0):
        raise ValueError("w22 outcome is not the registered success")
    tg = {t["cert_key"]: t for t in dB if t["role"] == "target" and t["certified"]}
    kat = {t["cert_key"]: t for t in dB if t["role"] == "kat"}
    kfb = [t for t in dB if t["role"] == "kf"]
    if sorted(tg) != list(range(1, 11)) or sorted(kat) != [2, 3] or len(kfb) != 1:
        raise ValueError("unexpected Job B table set")
    kfa2 = [t for t in dA2 if t["role"] == "kf"][0]
    kfa1 = [t for t in dA1 if t["role"] == "kf"][0]
    cb0 = {"v4.4.1\nJob A": kfa1["marginal_collapse_guard"]["bit_rates"][4],
           "v4.4.2\nJob A": kfa2["marginal_collapse_guard"]["bit_rates"][4],
           "v4.4.2\nJob B": kfb[0]["marginal_collapse_guard"]["bit_rates"][4]}
    g = rec.json(GC)
    old_max = g["thresholds"]["R3_MG"]["bit_rate_max"][4]
    new_max = g["thresholds"]["R3_MG"]["kf_bit_rate_max"][4]
    qref = rec.regex(GC, r"KF_0_0\.003\.npz cb = \[([0-9.]+)", 1, float)
    CAPSUM = rec.json(CAMP)["budget"]["v4_4_acceptance"]["worst_cap_sum_s"]
    led1 = ledger(rec, W20 + "ledger.json")
    led2 = ledger(rec, W22 + "ledger.json")

    fl.apply_publication_style(fl.FigureStyle(font_size=13, axes_linewidth=1.6))
    fig, axes = fl.create_subplots(2, 1, figsize=(13.5, 13.0), gridspec_kw={"height_ratios": [1.0, 1.15]})
    axa, axb = axes
    # ---- panel (a)
    labels, ei, pw, cols = [], [], [], []
    for k in range(1, 11):
        labels.append(f"target\nkey {k}")
        ei.append(tg[k]["log_EI"])
        pw.append(tg[k]["pair_margin"] + THR1)
        cols.append(fl.PALETTE["green_3"])
    for k in (2, 3):
        labels.append(f"KAT\nkey {k}")
        ei.append(kat[k]["log_EI"])
        pw.append(kat[k]["pair_margin"] + THR1)
        cols.append(fl.PALETTE["blue_secondary"])
    labels.append("KF\ncontrol")
    ei.append(kfb[0]["log_EI"])
    pw.append(float("nan"))
    cols.append(fl.PALETTE["grey_2"])
    xs = list(range(len(labels)))
    axa.bar([x - 0.12 for x in xs], ei, color=cols, edgecolor="white", width=0.46, zorder=3)
    axa.plot([x + 0.24 for x, v in zip(xs, pw) if v == v], [v for v in pw if v == v], "D",
             color=fl.PALETTE["violet"], ms=7, zorder=5, label="minimum pair log e-value (right of bar)")
    axa.axhline(THR2, color=fl.PALETTE["red_strong"], ls="--", lw=2.0, zorder=4,
                label=rf"$\ln(1/\alpha_2)={THR2:.2f}$ (independence threshold)")
    axa.axhline(THR1, color=fl.PALETTE["grey_2"], ls=":", lw=2.0, zorder=4,
                label=rf"$\ln(1/\alpha_1)={THR1:.2f}$ (pair threshold)")
    axa.axhline(0, color="black", lw=1.0, zorder=2)
    for x, v, w in zip(xs, ei, pw):
        top = max(v, w if w == w else v)
        axa.text(x - 0.12, (top + 8) if v > 0 else -34, f"{v:.1f}", ha="center", fontsize=10)
    axa.set_xticks(xs)
    axa.set_xticklabels(labels, fontsize=10.5)
    axa.set_ylabel(r"$\log\bar I_N$ (nats)")
    axa.set_ylim(-60, 440)
    axa.spines["top"].set_visible(False)
    axa.spines["right"].set_visible(False)
    hl = [h for h in axa.get_lines() if h.get_label() and not h.get_label().startswith("_")]
    axa.legend(handles=[Patch(facecolor=fl.PALETTE["green_3"], label="10 targets: certified correct"),
                        Patch(facecolor=fl.PALETTE["blue_secondary"], label="known-answer tests"),
                        Patch(facecolor=fl.PALETTE["grey_2"], label="key-free control (not certified)"),
                        *hl], loc="upper center", ncol=2, fontsize=10)
    fl.panel_label(axa, "(a)")
    axa.set_title("v4.4.2 Job B on ibm_kingston: 10 of 10 targets certified correct, no false certification", fontsize=13)
    # ---- panel (b): KF cb[0] and QPU time
    sub = axb.inset_axes([0.0, 0.57, 1.0, 0.43])
    names = list(cb0)
    sub.bar(range(3), [cb0[n] for n in names], color=[fl.PALETTE["red_strong"], fl.PALETTE["blue_secondary"],
                                                      fl.PALETTE["blue_secondary"]], width=0.42, zorder=3)
    for i, n in enumerate(names):
        sub.text(i, cb0[n] - 0.026, f"{cb0[n]:.4f}", ha="center", fontsize=11.5, color="white", fontweight="bold", zorder=6)
    sub.axhline(old_max, color=fl.PALETTE["red_strong"], ls="--", lw=1.9, zorder=4)
    sub.axhline(qref, color=fl.PALETTE["violet"], ls="-.", lw=1.9, zorder=4)
    sub.axhline(new_max, color=fl.PALETTE["green_3"], ls=":", lw=2.2, zorder=4)
    sub.text(3.0, old_max - 0.010, f"v4.4.1 envelope {old_max:.4f}", ha="right", va="top", color=fl.PALETTE["red_strong"], fontsize=10.5)
    sub.text(3.0, qref + 0.006, f"qutrit leakage reference {qref:.4f}", ha="right", va="bottom", color=fl.PALETTE["violet"], fontsize=10.5)
    sub.text(3.0, new_max + 0.006, f"Amendment 2 envelope {new_max:.2f}", ha="right", va="bottom", color=fl.PALETTE["green_3"], fontsize=10.5)
    sub.set_xticks(range(3))
    sub.set_xticklabels(names, fontsize=10.5)
    sub.set_ylim(0.45, 0.74)
    sub.set_xlim(-0.5, 3.05)
    sub.set_ylabel("KF control $c_b[0]$ rate")
    sub.spines["top"].set_visible(False)
    sub.spines["right"].set_visible(False)
    sub.text(-0.42, 0.715, "Job A of v4.4.1 stopped at Gate A (SIGMA stayed closed)", fontsize=10.5, color=fl.PALETTE["red_strong"])
    axb.axis("off")
    bot = axb.inset_axes([0.0, 0.0, 1.0, 0.36])
    rows = [("v4.4.1 Attempt #1", led1), ("v4.4.2 run", led2)]
    for yi, (lab, led) in enumerate(rows):
        x = 0.0
        for j in ("P1", "P1b", "PRE", "A", "B"):
            if j in led:
                bot.barh(yi, led[j], left=x, height=0.55, color=JOBCOL[j], edgecolor="white", zorder=3)
                if led[j] >= 15:
                    bot.text(x + led[j] / 2, yi, f"{j}\n{led[j]:g}", ha="center", va="center", fontsize=9.5,
                             color="white" if j in ("A", "PRE", "P1", "B") else "black", zorder=5)
                x += led[j]
        bot.text(x + 5, yi, f"{x:g} s", va="center", fontsize=11.5)
    cum = sum(led1.values()) + sum(led2.values())
    bot.axvline(600, color=fl.PALETTE["grey_2"], ls=":", lw=2.0)
    bot.text(598, 1.55, "600 s allowance", ha="right", fontsize=10.5, color=fl.PALETTE["grey_2"])
    bot.axvline(CAPSUM, color=fl.PALETTE["red_strong"], ls="--", lw=1.8)
    bot.text(CAPSUM - 2, 1.55, f"{CAPSUM:g} s worst cap sum", ha="right", fontsize=10.5, color=fl.PALETTE["red_strong"])
    bot.legend(handles=[Patch(facecolor=JOBCOL[j], label=f"{j} ({led2.get(j, led1.get(j)):g} s)") for j in ("P1", "P1b", "PRE", "A", "B")],
               loc="center right", ncol=1, fontsize=10, frameon=False)
    bot.set_yticks([0, 1])
    bot.set_yticklabels([r[0] for r in rows], fontsize=11)
    bot.set_ylim(1.75, -0.6)
    bot.set_xlim(0, 640)
    bot.set_xlabel(f"measured QPU charge time (s); both runs together {cum:g} s")
    bot.spines["top"].set_visible(False)
    bot.spines["right"].set_visible(False)
    fl.panel_label(sub, "(b)")
    fl.add_caveat(fig, "Live IBM Heron r2 (ibm_kingston) runs under a frozen registration; one operator, one day, one backend; "
                  "a hardware benchmark on a group of order 11, not cryptanalysis.", y=0.0, x=0.02)
    outs = fl.finalize_figure(fig, PAPER / "figures" / NAME, formats=["png", "pdf"], dpi=300)
    caption = (
        "Live hardware execution on ibm_kingston. (a) Campaign v4.4.2 (Amendment 2), Job B: log e-values of the 4-fold "
        "cross-fit independence e-value for the 10 targets (green), the two known-answer tests (blue) and the key-free "
        "control (grey), with the minimum pair log e-value of each certified table (diamonds), against the registered "
        "thresholds. All 10 targets are certified with the correct key; the randomisation p-value is 1/3,628,800. (b) Top: "
        "the KF control marginal rate c_b[0] of the stopped v4.4.1 Attempt #1 (red; above the v4.4.1 envelope), and of "
        "Job A and Job B of the v4.4.2 run (blue); Job A of v4.4.2 is 0.0002 above the v4.4.1 envelope. Bottom: measured "
        "QPU time per job of both runs."
    )
    ev.update_manifest(NAME, Path(__file__), outs, rec, caption,
                       notes=["Decode tables are read through Node.raw() on 'tables'; no file ID or file-ID to key mapping is used."])
    print("wrote", *[str(p) for p in outs])


if __name__ == "__main__":
    main()
