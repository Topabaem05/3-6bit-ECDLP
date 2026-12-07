"""Figure 11: hard QPU budget per allowed path -- sums of the registered per-job caps
(max_execution_time) of campaign v4.1 and of the DRAFT caps of campaign v4.2 (variant S), with the
calibration pre-job counted, against the 480 s hard budget and the 600 s allowance.  Arithmetic
only (no QPU use); the cost model behind the caps (R5) is an assumption.

Rows:
  v4.1 as registered: paths A and A->B (the pre-job is outside the 480 s by decision H-D6, an
       auto-approved accounting choice) and the same paths with the pre-job counted (PRE->A,
       PRE->A->B), which exceeds 480 s;
  v4.2 DRAFT, variant S (w14_campaign_v4_2/caps; not a registration, not frozen, not verified):
       every allowed full path P1 -> [P1b] -> [P2] -> PRE -> A -> B, probes and pre-job inside the
       480 s; the hatched part of P2 is its reserve above its 3 s cap (P2 tests whether the cap is
       honoured and is expected to be cut).  Prefixes of each path are also allowed and cost less.

Evidence (read-only):
  r6_m4_redesign/verification/v_eval4_parts/H4/results.json       (v4.1 caps, pre-job cap, sums)
  r6_m4_redesign/w14_campaign_v4_2/caps/out/campaign_v4_2_budget_fragment_DRAFT.json  (draft caps, paths)
  r6_m4_redesign/w14_campaign_v4_2/caps/results.json              (all checks true; chosen variant)
"""
from __future__ import annotations

import sys
from pathlib import Path

PAPER = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PAPER))
import evlib as ev  # noqa: E402
import figlib as fl  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

NAME = "fig11_budget"
H4 = "r6_m4_redesign/verification/v_eval4_parts/H4/results.json"
FRAG = "r6_m4_redesign/w14_campaign_v4_2/caps/out/campaign_v4_2_budget_fragment_DRAFT.json"
CAPS = "r6_m4_redesign/w14_campaign_v4_2/caps/results.json"

COL = {"P1": fl.PALETTE["teal"], "P1b": "#7FB9C0", "P2": "#B9DADE", "PRE": fl.PALETTE["violet"],
       "A": fl.PALETTE["blue_secondary"], "B": fl.PALETTE["green_3"]}
JOB_LABEL = {"P1": "probe P1", "P1b": "probe P1b", "P2": "probe P2 (cap test)", "PRE": "calibration pre-job",
             "A": "Job A (gate)", "B": "Job B (targets)"}


def main():
    rec = ev.Recorder()
    h4 = rec.json(H4)
    fr = rec.json(FRAG)
    cp = rec.json(CAPS)
    if not str(fr["status"]).startswith("DRAFT"):
        raise ValueError("the v4.2 budget fragment is no longer a DRAFT: revise the labels")
    if cp["all_checks_true"] is not True or cp["chosen_variant"] != fr["variant"]["chosen"]:
        raise ValueError("caps checks or chosen variant inconsistent")
    dn = h4["deciding_numbers"]
    lim = dn["limit_s"]
    allow = dn["allowance"]["limit_s"]
    if lim != fr["limit_s"] or allow != fr["allowance_s"]:
        raise ValueError("limits differ between v4.1 H4 and the v4.2 draft")
    ca, cb, cpre = dn["caps_s"]["A"], dn["caps_s"]["B"], dn["prejob"]["cap_s"]
    if cpre != int(cpre):
        raise ValueError("non-integer pre-job cap")
    cpre = int(cpre)
    vc = fr["v41_comparison"]
    if [vc["v41_caps"]["A"], vc["v41_caps"]["B"], vc["v41_prejob_cap_s"]] != [ca, cb, cpre]:
        raise ValueError("v4.1 caps differ between H4 and the draft's v4.1 comparison")
    if dn["cap_sum_if_prejob_counted_in_480_s"] != cpre + ca + cb or vc["v41_with_prejob_inside_s"]["with_prejob_30"] \
            != cpre + ca + cb:
        raise ValueError("v4.1 pre-job-counted sum inconsistent")
    caps = {k: fr["caps"][k] for k in ("P1", "P1b", "P2", "PRE", "A", "B")}
    res = {k: fr["reserves"][k] for k in caps}
    rows = [("v4.1 registered: A", [("A", ca, 0)]),
            ("v4.1 registered: A→B", [("A", ca, 0), ("B", cb, 0)]),
            ("v4.1, pre-job counted: PRE→A", [("PRE", cpre, 0), ("A", ca, 0)]),
            ("v4.1, pre-job counted: PRE→A→B", [("PRE", cpre, 0), ("A", ca, 0), ("B", cb, 0)])]
    tab = fr["paths"]["table"]
    for i in range(len(tab)):
        path = tab[i]["path"]
        jobs = path.split("->")
        segs = [(j, caps[j], res[j] - caps[j]) for j in jobs]
        if sum(c for _, c, _ in segs) != tab[i]["cap_sum_s"] or sum(c + r for _, c, r in segs) != tab[i]["reserve_sum_s"]:
            raise ValueError(f"path table inconsistent for {path}")
        rows.append((f"v4.2 draft S: {path.replace('->', '→')}", segs))

    fl.apply_publication_style(fl.FigureStyle(font_size=14, axes_linewidth=1.8))
    fig, axes = fl.create_subplots(1, 1, figsize=(15.5, 7.8))
    ax = axes[0]
    ys = []
    y = 0.0
    for k, (lab, segs) in enumerate(rows):
        if k == 4:
            y += 0.7
        ys.append(y)
        x = 0.0
        for j, c, r in segs:
            ax.barh(y, c, left=x, height=0.62, color=COL[j], edgecolor="white", lw=1.0, zorder=3)
            if c >= 18:
                ax.text(x + c / 2, y, f"{j} {c}" if c >= 40 else j, ha="center", va="center", fontsize=10.5,
                        color="white" if j in ("A", "PRE", "P1") else fl.PALETTE["grey_3"], zorder=5)
            x += c
            if r:
                ax.barh(y, r, left=x, height=0.62, color="white", edgecolor=COL[j], hatch="///", lw=1.0, zorder=3)
                x += r
        tot = sum(c for _, c, _ in segs)
        totr = sum(c + r for _, c, r in segs)
        txt = f"{tot} s" + (f" (reserve {totr} s)" if totr != tot else "")
        over = tot > lim
        ax.text(allow + 12, y, txt, va="center", ha="left", fontsize=12,
                color=fl.PALETTE["red_strong"] if over else fl.PALETTE["grey_3"],
                fontweight="bold" if over else "normal", zorder=5)
        y += 1.0
    ax.axvline(lim, color=fl.PALETTE["red_strong"], lw=2.2, ls="--", zorder=4)
    ax.axvline(allow, color=fl.PALETTE["grey_2"], lw=2.0, ls=":", zorder=4)
    ax.text(lim - 4, -0.62, f"{lim:g} s hard budget", ha="right", va="center",
            fontsize=11.5, color=fl.PALETTE["red_strong"])
    ax.text(allow - 4, -0.62, f"{allow:g} s allowance", ha="right", va="center", fontsize=11.5,
            color=fl.PALETTE["grey_2"])
    ax.text(allow + 12, -0.62, "sum of caps", ha="left", va="center", fontsize=12, fontweight="bold",
            color=fl.PALETTE["grey_3"])
    ax.set_yticks(ys)
    ax.set_yticklabels([r[0] for r in rows], fontsize=12)
    ax.set_ylim(y - 0.4, -0.9)
    ax.set_xlim(0, allow + 175)
    ax.spines["right"].set_visible(False)
    ax.set_xticks(list(range(0, int(allow) + 1, 100)))
    ax.set_xlabel("sum of per-job caps max_execution_time on the path (s)")
    handles = [Patch(facecolor=COL[j], edgecolor="white", label=JOB_LABEL[j]) for j in COL]
    handles.append(Patch(facecolor="white", edgecolor=COL["P2"], hatch="///", label="P2 reserve above its cap"))
    ax.legend(handles=handles, loc="upper left", bbox_to_anchor=(-0.02, -0.12), ncol=4, fontsize=11.5)
    fl.add_caveat(fig, "Arithmetic on registered (v4.1) and DRAFT (v4.2, not registered, not verified) caps; the "
                  "R5 cost model behind them is an assumption. Nothing was submitted to IBM.", y=-0.1, x=0.02)
    outs = fl.finalize_figure(fig, PAPER / "figures" / NAME, formats=["png", "pdf"], dpi=300)
    worst = max(tab[i]["cap_sum_s"] for i in range(len(tab)))
    worst_r = max(tab[i]["reserve_sum_s"] for i in range(len(tab)))
    caption = (
        f"Hard QPU budget per allowed path: sums of per-job caps (max_execution_time). Campaign v4.1 as "
        f"registered: A {ca} s, A->B {ca + cb} s <= {lim:g} s, because decision H-D6 counts the calibration pre-job "
        f"({cpre} s cap) outside the {lim:g} s; counted inside, PRE->A->B needs {cpre + ca + cb} s > {lim:g} s. "
        f"Campaign v4.2 DRAFT (variant S; not registered, not verified): probes, pre-job and both jobs inside the "
        f"{lim:g} s on every allowed path, largest cap sum {worst} s (reserve {worst_r} s, hatched: the probe P2 "
        f"reserve above its 3 s cap). Dashed: {lim:g} s hard budget; dotted: {allow:g} s allowance. Arithmetic only; "
        "the R5 cost model is an assumption."
    )
    ev.update_manifest(NAME, Path(__file__), outs, rec, caption,
                       notes=["v4.2 caps are the DRAFT of w14_campaign_v4_2/caps (variant S); campaign v4.2 results "
                              "are not shown or used."])
    print("wrote", *[str(p) for p in outs])


if __name__ == "__main__":
    main()
