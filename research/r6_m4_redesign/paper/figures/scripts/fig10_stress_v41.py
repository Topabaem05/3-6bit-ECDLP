"""Figure 10: key-free stress families under the frozen campaign v4 rev 1 and under campaign v4.1
(H-direct / T5 / (4,4), N_T = 8,192, r = 11): share of simulated campaigns that report at least one
false certification, per stress point.  Simulation only.

Both procedures are evaluated on the SAME simulated records (common-mode rows: the same samples,
paired; slot rows: separate Job B draws, because rev 1 submits Job B in its registered order and
v4.1 in a fresh committed random order).  'rev 1' = the frozen v4 rev 1 rules (KAT gate, strict
replica KATs, frozen KF gate, canaries, order guard); 'v4.1' = rev 1 plus the v4.1 items that act on
data: the general-alternative KF independence e-value KF-G (alpha_KF = 1e-3, Job A STOP / Job B
INVALID) and the randomised Job B PUB order.  On the common-mode rows the difference is the KF-G
effect; on the slot rows it comes from the random order (which moves replica KATs and the KF replica
into the noisy slots) together with KF-G in Job B.  The grey tick is the share of campaigns in
which rule S alone, before any gate, certified a wrong key (the same for both procedures).

Rows (producer simulation w13_campaign_v4_1/protocol, p4_stress): (a) the same key-free record map
on every PUB (kf_gap families copy v <- u, mirror v <- -u, carry-over, reset failure, constructed
maps v <- 2u + 8 and v <- 10u at the points where rev 1 is weakest); (b) copy noise tied to Job B
submission slots; (c) the positive control: copy noise on the target circuits only, which no gate
sees.  Exact zeros are drawn in the '0' column; bars are Wilson 95 % intervals.

Evidence (read-only):
  r6_m4_redesign/w13_campaign_v4_1/protocol/results.json   (stress, item1_kf_g alpha)
  r6_m4_redesign/verification/v_eval4/results.json        (judge: the scoped H8 totals, for the note)
All inputs are aggregates per stress point; no file ID and no per-key row is read.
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

NAME = "fig10_stress_v41"
PROTO = "r6_m4_redesign/w13_campaign_v4_1/protocol/results.json"
VE4 = "r6_m4_redesign/verification/v_eval4/results.json"

ZERO = 2.0e-5
XLIM = (1.1e-5, 1.6)
C_R1 = fl.ROLE["L-direct"]            # blue: the frozen rev-1 procedure (as in fig9)
C_V41 = fl.ROLE["H-direct-line"]      # green: v4.1
C_RAW = fl.PALETTE["grey_1"]

FAMILY = [  # (regex on the point name, printed label, group)
    (r"^copy eps=(\S+)( \(risk window\))?$", "copy v←u", "a"),
    (r"^mirror eps=(\S+)( \(risk window\))?$", "mirror v←−u", "a"),
    (r"^carry_record_all eps=(\S+)$", "carry-over (record)", "a"),
    (r"^carry_ff_all eps=(\S+)( \(risk window\))?$", "carry-over (feed-forward)", "a"),
    (r"^reset_fail_all eps=(\S+)$", "reset failure (all)", "a"),
    (r"^reset_fail_cross eps=(\S+)$", "reset failure (cross)", "a"),
    (r"^map:2,8 eps=(\S+)( \(rev-1 worst with canaries\))?$", "map v←2u+8", "a"),
    (r"^mul10 eps=(\S+)( \(rev-1 worst\))?$", "map v←10u", "a"),
    (r"^slot: copy eps=(\S+) on Job B slots (0-\d)$", "copy v←u, Job B slots", "b"),
    (r"^slot: mul10 eps=(\S+) on Job B slots (0-\d)$", "map v←10u, Job B slots", "b"),
    (r"^positive control: copy eps=(\S+) on targets only$", "copy v←u, target circuits only", "c"),
]
GROUP_TITLE = {"a": "(a) the same key-free map on every PUB",
               "b": "(b) noise tied to Job B submission slots",
               "c": "(c) noise on the target circuits only (positive control)"}


def label_of(point: str, setting: str):
    for pat, lab, grp in FAMILY:
        m = re.match(pat, point)
        if m:
            eps = m.group(1)
            extra = ""
            if grp == "b":
                extra = f" {m.group(2).replace('-', '–')}"
            tag = " (rev-1 worst)" if "worst" in point else ""
            return f"{lab}{extra}, ε = {eps}, {setting}{tag}", grp
    raise ValueError(f"unknown stress point {point!r}: add it to FAMILY")


def xval(k, n):
    return ZERO if k == 0 else k / n


def main():
    rec = ev.Recorder()
    pr = rec.json(PROTO)
    ve4 = rec.json(VE4)
    if pr["simulation_only"] is not True or pr["submitted_to_ibm"] is not False:
        raise ValueError("protocol results are not marked simulation-only")
    alpha = pr["item1_kf_g"]["alpha_KF"]
    st = pr["stress"]
    rows = []
    for i in range(len(st)):
        r = st[i]
        lab, grp = label_of(r["point"], r["setting"])
        t = r["trials"]
        rows.append(dict(label=lab, grp=grp, T=t, r1=r["v4_false_cert"], v41=r["v41_false_cert"],
                         r1_ci=list(r["v4_wilson95"]), v41_ci=list(r["v41_wilson95"]),
                         raw=r["raw_false_v4"], raw41=r["raw_false_v41"]))
        if r["v41_false_cert"] > r["v4_false_cert"]:
            raise ValueError(f"v4.1 reports more false certifications than rev 1 at {r['point']}")
    order = {"a": 0, "b": 1, "c": 2}
    rows.sort(key=lambda d: order[d["grp"]])          # stable: keeps the producer order inside a group
    scoped = ve4["criteria"]["H8"]["deciding"]
    m = re.search(r"(\d+) scenarios, ([0-9,]+) campaigns, 0 reported false certifications \(rev-1 rules on the "
                  r"same samples: (\d+)\)", scoped)
    if not m:
        raise ValueError("V-eval4 H8 deciding string changed; revise the note")
    h8_scen, h8_camp, h8_r1 = int(m.group(1)), int(m.group(2).replace(",", "")), int(m.group(3))

    fl.apply_publication_style(fl.FigureStyle(font_size=14, axes_linewidth=1.8))
    # y positions with a gap between groups
    ys, y, prev = [], 0.0, None
    heads = {}
    for d in rows:
        if d["grp"] != prev:
            y += 1.0 if prev is not None else 0.0
            heads[d["grp"]] = y
            y += 1.0
            prev = d["grp"]
        ys.append(y)
        y += 1.0
    fig, axes = fl.create_subplots(1, 1, figsize=(15.5, 0.44 * y + 2.6))
    ax = axes[0]
    off = 0.17
    for d, yy in zip(rows, ys):
        if d["raw"] == d["raw41"]:
            ax.plot([xval(d["raw"], d["T"])], [yy], marker="|", ms=15, mew=2.2, color=C_RAW, ls="none", zorder=2)
        else:   # slot rows: separate draws for the two orders
            ax.plot([xval(d["raw"], d["T"])], [yy - off], marker="|", ms=9, mew=2.0, color=C_RAW, ls="none", zorder=2)
            ax.plot([xval(d["raw41"], d["T"])], [yy + off], marker="|", ms=9, mew=2.0, color=C_RAW, ls="none",
                    zorder=2)
        for key, ci, col, mk, dy in (("r1", "r1_ci", C_R1, "o", -off), ("v41", "v41_ci", C_V41, "D", off)):
            k = d[key]
            x = xval(k, d["T"])
            lo, hi = d[ci]
            ax.plot([max(lo, ZERO) if k else ZERO, hi], [yy + dy, yy + dy], color=col, lw=1.6,
                    alpha=0.55 if k == 0 else 0.9, zorder=3)
            ax.plot([x], [yy + dy], marker=mk, ms=8.5, color=col, mec="black", mew=0.6, ls="none", zorder=4)
        ax.text(XLIM[1] * 1.35, yy, f"{d['r1']:,} → {d['v41']:,} of {d['T']:,}", va="center", ha="left",
                fontsize=11.5, color=fl.PALETTE["grey_3"])
    for g, yy in heads.items():
        ax.text(0.018, yy, GROUP_TITLE[g], transform=ax.get_yaxis_transform(), ha="left", va="center",
                fontsize=12.5, fontweight="bold", color=fl.PALETTE["grey_3"])
    ax.set_yticks(ys)
    ax.set_yticklabels([d["label"] for d in rows], fontsize=11.5)
    ax.set_ylim(y - 0.4, -0.6)
    ax.set_xscale("log")
    ax.set_xlim(*XLIM)
    ax.xaxis.set_major_locator(FixedLocator([ZERO] + [10.0 ** e for e in range(-4, 1)]))
    ax.set_xticklabels(["0"] + [f"10$^{{{e}}}$" if e else "1" for e in range(-4, 1)])
    ax.xaxis.set_minor_locator(NullLocator())
    ax.xaxis.set_minor_formatter(NullFormatter())
    xt = ax.get_xaxis_transform()
    for xb in (3.4e-5, 4.0e-5):   # axis break between the zero column and the log scale
        ax.plot([xb / 1.06, xb * 1.06], [-0.012, 0.012], transform=xt, color="black", lw=1.6, clip_on=False, zorder=6)
    ax.axvspan(XLIM[0], 4.6e-5, color=fl.PALETTE["neutral"], alpha=0.25, lw=0, zorder=0)
    ax.set_xlabel("share of simulated campaigns that report a false certification")
    ax.text(XLIM[1] * 1.35, -0.45, "false certifications\nrev 1 → v4.1", va="bottom", ha="left", fontsize=11.5,
            fontweight="bold", color=fl.PALETTE["grey_3"])
    handles = [Line2D([], [], marker="o", color=C_R1, mec="black", lw=1.6, ms=8.5,
                      label="frozen v4 rev 1 (KAT gate, strict replicas, frozen KF gate, canaries)"),
               Line2D([], [], marker="D", color=C_V41, mec="black", lw=1.6, ms=8.5,
                      label=f"v4.1 = rev 1 + KF-G ($\\alpha_{{\\mathrm{{KF}}}}$ = {alpha:g}) + random Job B PUB order"),
               Line2D([], [], marker="|", color=C_RAW, ls="none", ms=13, mew=2.2,
                      label="rule S alone, before any gate (wrong key certified)")]
    ax.legend(handles=handles, loc="upper left", bbox_to_anchor=(-0.02, -0.09), fontsize=11.5, ncol=1,
              title="markers: point estimate; bars: Wilson 95 % interval", title_fontsize=11)
    fl.add_caveat(fig, fl.SIM_CAVEAT + "\nThe key-free noise families are assumptions (some constructed to defeat "
                  "the gates); there is no hardware evidence for them.", y=-0.07, x=0.02)
    outs = fl.finalize_figure(fig, PAPER / "figures" / NAME, formats=["png", "pdf"], dpi=300)

    def find(prefix):
        c = [d for d in rows if d["label"].startswith(prefix)]
        if len(c) != 1:
            raise ValueError(prefix)
        return c[0]

    w = find("map v←10u, ε = 0.4725, K-good")
    mp = find("map v←2u+8, ε = 0.45")
    sl = find("copy v←u, Job B slots 0–9")
    tg = find("copy v←u, target circuits only")
    caption = (
        f"Key-free stress families (producer simulation of {len(rows)} stress points, campaign v4.1 protocol "
        "part; simulation only): share of campaigns that report a false certification under the frozen v4 rev 1 "
        "rules and under v4.1, evaluated on the same simulated records (slot rows: separate draws for the "
        "registered and the random Job B order). (a) The same constructed or physically motivated key-free map on "
        f"every PUB: rev 1 leaks at three points (worst {w['r1']:,} of {w['T']:,} campaigns, map v <- 10u at K-good; "
        f"map v <- 2u + 8: {mp['r1']:,} of {mp['T']:,}); v4.1 reports none, because KF-G (alpha_KF = {alpha:g}) "
        f"fires in Job A and Job B. (b) Noise tied to Job B slots 0-9: {sl['r1']:,} of {sl['T']:,} under rev 1 "
        f"(targets always first) and {sl['v41']:,} under v4.1 (random order and KF-G in Job B): reduced, not "
        f"removed. (c) Noise on the target circuits only: {tg['r1']:,} of {tg['T']:,} under both; no gate sees it. "
        f"Grey ticks: rule S alone before any gate. The criterion verifier of H8 (V-eval4) found, on its own "
        f"{h8_camp:,} campaigns in {h8_scen} scoped scenarios, {h8_r1} false certifications under the rev-1 rules "
        "and none under v4.1. The noise families are assumptions without hardware evidence."
    )
    ev.update_manifest(NAME, Path(__file__), outs, rec, caption,
                       notes=["Producer numbers (w13_campaign_v4_1/protocol p4_stress); the independent H8 verifier "
                              "totals are quoted from verification/v_eval4/results.json only in the note.",
                              "Slot rows: rev 1 and v4.1 use separate Job B draws (registered vs random order); "
                              "raw (rule S alone) counts differ there and both are drawn."])
    print("wrote", *[str(p) for p in outs])


if __name__ == "__main__":
    main()
