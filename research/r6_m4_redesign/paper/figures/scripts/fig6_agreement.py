"""Figure 6: independent re-simulation (qiskit-aer, own circuit construction by the
V-eval2 verifier) versus the dmsim exact laws: |Delta P_cert| versus N and
Delta eta versus eta*.

Evidence (read-only):
  r6_m4_redesign/verification/v_eval2/out/e9_G.json
  r6_m4_redesign/verification/v_eval2/VERIFICATION.md  (P interval of the steep region, V-eval2's definition)
  r6_m4_redesign/MILESTONE.md   (criterion G tolerance)
Steep region (audit v0.1 m7): the N values at which at least one file's own-Aer P(certified) lies in
V-eval2's interval [lo, hi]; previously an ad hoc 0.1 < min P < 0.9 that disagreed with the text.
Delta-eta annotation (audit v0.1 M5): the maximum over ALL summary entries, with its entry named.
Per-file values are only plotted after sorting by value (no file-ID order, no
file or key labels); 'fid' and 'key' fields are never read.
Simulation-only, assumed noise model (both simulators share the model definition).
"""
from __future__ import annotations

import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

PAPER = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PAPER))
import evlib as ev  # noqa: E402
import figlib as fl  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.ticker import FixedLocator, NullFormatter  # noqa: E402

NAME = "fig6_agreement"


def main():
    rec = ev.Recorder()
    g = rec.json("r6_m4_redesign/verification/v_eval2/out/e9_G.json")
    crit = ev.milestone_constants(rec)
    tol = crit["G_dP_tol"]
    summ = g["summary"]
    oc = rec.json("r6_m4_redesign/w7_campaign/out/s3_oc.json")
    prow = [r for r in oc["protocol_rows"] if r["scenario"] == "K-median" and r["tag"] == "main"][0]
    camp_ns = sorted(int(k) for k, v in prow["N_T_hist"].items()
                     if int(k) > 0 and v / prow["trials"] >= 0.10)   # N_T used in >= 10 % of runs
    mp = summ["own|K-median"]["min_P_aer"]
    pat = r"P\(인증\)이 (\d\.\d)–(\d\.\d)인 가파른 구간"
    vf = "r6_m4_redesign/verification/v_eval2/VERIFICATION.md"
    s_lo, s_hi = rec.regex(vf, pat, 1), rec.regex(vf, pat, 2)
    p_own = defaultdict(list)   # N -> own-Aer P(certified) of each file (values only, no file IDs)
    for r in g["rows"]:
        if r["source"] == "own" and r["setting"] == "K-median":
            for n, pc in r["pcert"].items():
                p_own[int(n)].append(pc["aer"])
    steep_ns = sorted(n for n, ps in p_own.items() if any(s_lo <= v <= s_hi for v in ps))

    # ---- collect |dP| per (series, N) -----------------------------------------
    paired = defaultdict(lambda: defaultdict(list))  # series -> N -> [|delta|]
    shots = defaultdict(set)
    for r in g["rows"]:
        src, setting = r["source"], r["setting"]
        shots[(src, setting)].add(r["shots"])
        if setting not in ("K-median", "K-layered"):
            continue
        for n, pc in r["pcert"].items():
            if pc["delta"] is not None:
                paired[(src, setting)][int(n)].append(abs(pc["delta"]))
    direct = defaultdict(list)
    for d in g["direct"]:
        if d["setting"] == "K-median" and d["delta"] is not None:
            direct[int(d["N"])].append(abs(d["delta"]))

    fl.apply_publication_style(fl.FigureStyle(font_size=16, axes_linewidth=2))
    fig, axes = fl.create_subplots(1, 2, figsize=(16.5, 6.0),
                                   gridspec_kw={"width_ratios": [1.15, 1.0], "wspace": 0.28})

    # ---------------- (a) |dP_cert| vs N ---------------------------------------
    ax = axes[0]
    series = [
        (("own", "K-median"), "Verifier Aer, paired, K-median", fl.ROLE["L-direct"], "o", "-"),
        ("direct", "Verifier Aer, direct tables, K-median", fl.PALETTE["violet"], "s", "--"),
        (("w6b", "K-median"), "Producer Aer, K-median", fl.PALETTE["grey_1"], "^", ":"),
        (("w6b_1e7", "K-median"), "Producer Aer 10× shots, K-median", fl.PALETTE["teal"], "v", ":"),
        (("own", "K-layered"), "Verifier Aer, paired, K-layered", fl.PALETTE["blue_secondary"], "D", "-"),
    ]
    jit = {0: -0.06, 1: -0.02, 2: 0.02, 3: 0.06, 4: 0.0}
    maxima = {}
    for i, (key, lab, col, mk, ls) in enumerate(series):
        data = direct if key == "direct" else paired[key]
        ns = sorted(data)
        mx = [max(data[n]) for n in ns]
        maxima[lab] = dict(zip(ns, mx))
        xs = np.array(ns, dtype=float) * 2 ** jit[i]
        for x, n in zip(xs, ns):
            vals = np.sort(np.array(data[n], dtype=float))  # sorted: no file order
            ax.plot(np.full(vals.size, x), vals, linestyle="none", marker=mk, ms=4.5, color=col,
                    alpha=0.35, zorder=3)
        ax.plot(xs, mx, ls, marker=mk, color=col, lw=2.2, ms=8, mec="black", mew=0.8, zorder=4,
                label=lab)
    ax.axhline(tol, color=fl.PALETTE["red_strong"], lw=2.0, ls="--", zorder=2)
    ax.text(44000, tol + 0.0012, f"criterion G tolerance |ΔP| ≤ {tol:g}", fontsize=12,
            color=fl.PALETTE["red_strong"], va="bottom", ha="right")
    # P(cert) level at each N (own Aer, worst file), to show the steep region
    for n, v in mp.items():
        ax.text(int(n), -0.0062, f"{v:.2f}", ha="center", va="top", fontsize=11,
                color=fl.ROLE["L-direct"])
    ax.text(1450, -0.0062, "min P:", ha="right", va="top", fontsize=11, color=fl.ROLE["L-direct"])
    mpl = summ["own|K-layered"]["min_P_aer"]
    for n, v in mpl.items():
        ax.text(int(n), -0.0062, f"{v:.3f}", ha="center", va="top", fontsize=11,
                color=fl.PALETTE["blue_secondary"])
    c0, c1 = min(camp_ns) / 1.18, max(camp_ns) * 1.18
    ax.axvspan(c0, c1, color=fl.PALETTE["blue_light"], alpha=0.45, lw=0, zorder=0)
    ax.text(np.sqrt(c0 * c1), 0.0545, "campaign N", ha="center", fontsize=11.5,
            color=fl.ROLE["L-direct"])
    s0, s1 = min(steep_ns) / 1.18, max(steep_ns) * 1.18
    ax.axvspan(s0, s1, color=fl.PALETTE["neutral"], alpha=0.35, lw=0, zorder=0)
    ax.text(np.sqrt(s0 * s1), 0.0545, f"steep region\n(a file has P in {s_lo:g}–{s_hi:g})", ha="center",
            va="bottom", fontsize=11.5, color=fl.PALETTE["grey_2"], linespacing=1.15)
    ax.set_xscale("log", base=2)
    ax.set_xlim(1450, 45000)
    ax.xaxis.set_major_locator(FixedLocator([2048, 3072, 6144, 8192, 16384, 32768]))
    ax.set_xticklabels(["2,048", "3,072", "6,144", "8,192", "16,384", "32,768"], fontsize=12)
    ax.xaxis.set_minor_formatter(NullFormatter())
    ax.xaxis.set_minor_locator(FixedLocator([]))
    ax.set_ylim(-0.0005, 0.06)
    ax.set_xlabel("Shots per key N", labelpad=24)
    ax.set_ylabel("|ΔP(certified)|, Aer − dmsim")
    ax.legend(loc="upper right", fontsize=11, bbox_to_anchor=(1.02, 0.8),
              title="max over files (line); each file (faint)", title_fontsize=10.5)
    fl.panel_label(ax, "(a)", x=-0.13, y=1.02)

    # ---------------- (b) eta agreement ----------------------------------------
    ax = axes[1]
    groups = [("own", "Verifier own Aer", fl.ROLE["L-direct"], "o", 46),
              ("w6b", "Producer Aer (9 noise settings)", fl.PALETTE["grey_1"], "^", 34),
              ("w6b_1e7", "Producer Aer, 10× shots", fl.PALETTE["teal"], "v", 40)]
    max_by_src = {}
    for src, lab, col, mk, size in groups:
        pts = [(r["eta_star_dmsim"], r["d_eta"]) for r in g["rows"] if r["source"] == src]
        pts.sort()  # sorted by eta*: no file order
        x = np.array([p[0] for p in pts], dtype=float)
        y = np.array([p[1] for p in pts], dtype=float)
        max_by_src[src] = float(np.max(np.abs(y)))
        sh = sorted({s for (s_, _set), v in shots.items() if s_ == src for s in v})
        shtxt = "/".join(f"{s:.0e}".replace("e+0", "e") for s in sh)
        fl.make_scatter(ax, x, y, label=f"{lab} ({shtxt} shots/file)", color=col, size=size,
                        alpha=0.75, marker=mk, edgecolor="black", linewidths=0.4)
    ax.axhline(0, color="black", lw=1.6, zorder=2)
    ax.set_xscale("log")
    ax.set_xlabel("η* of the exact dmsim law (signal fraction)")
    ax.set_ylabel("Δη = η̂(Aer data) − η*(dmsim)")
    lim = max(max_by_src.values()) * 1.6
    ax.set_ylim(-lim, lim)
    own_km = summ["own|K-median"]["max_abs_d_eta"]
    all120 = summ["w6b_all120"]["max_abs_d_eta"]
    n120 = summ["w6b_all120"]["n"]
    by_entry = {k: summ[k]["max_abs_d_eta"] for k in summ.keys()
                if isinstance(summ[k], ev.Node) and "max_abs_d_eta" in summ[k]}
    top_entry = max(by_entry, key=by_entry.get)
    top_val = by_entry[top_entry]
    rows_max = max(abs(r["d_eta"]) for r in g["rows"])
    if abs(rows_max - top_val) > 1e-12:
        raise ValueError(f"max |d_eta| over rows {rows_max} != max over summary entries {top_val}")
    src_lab = {"own": "own Aer", "w6b": "W6b Aer", "w6b_1e7": "W6b Aer 10× shots"}
    s_, _, set_ = top_entry.partition("|")
    top_lab = f"{src_lab.get(s_, s_)}, {set_}" if set_ else top_entry
    ax.text(0.03, 0.05, f"largest |Δη| over all points: {top_val:.4f} ({top_lab})\n"
            f"own Aer K-median {own_km:.4f};  W6b, {n120} file-setting pairs {all120:.4f}",
            transform=ax.transAxes, fontsize=11.5, color=fl.PALETTE["grey_2"], linespacing=1.3)
    ax.legend(loc="upper left", fontsize=11)
    fl.panel_label(ax, "(b)", x=-0.16, y=1.02)

    fl.add_caveat(fig, fl.SIM_CAVEAT + "\nBoth simulators implement the same noise-model definition; "
                  "agreement checks the implementation, not the model.", y=-0.14)
    outs = fl.finalize_figure(fig, PAPER / "figures" / NAME, formats=["png", "pdf"], dpi=300)

    km = maxima[series[0][1]]
    dk = maxima[series[1][1]]
    caption = (
        "Independent re-simulation (criterion G). (a) Absolute difference in rule-S certification probability "
        "between tables drawn from Aer data and from the exact dmsim law, versus shots per key; lines are the "
        "maximum over the delivered files and faint markers the individual files (sorted, unlabelled). At the "
        f"campaign N ({', '.join(f'{n:,}' for n in camp_ns)}) the difference is at most "
        f"{max(km.get(n, 0) for n in camp_ns):.0e} (paired) and the "
        f"direct tables certify all keys; in the steep region it reaches {max(dk.values()):.3f} "
        f"(direct tables), inside the tolerance {tol:g}. Shaded 'steep region': N at which at least one file's "
        f"P(certified) lies in [{s_lo:g}, {s_hi:g}] (the interval V-eval2 uses). Numbers under the axis: smallest P(certified) "
        "over files in the own-Aer data. (b) Difference between the signal fraction estimated from Aer samples "
        f"and the projection eta* of the exact law, for all compared files and noise settings; the largest |Delta eta| "
        f"is {top_val:.4f} ({top_lab}), above the own-Aer K-median maximum {own_km:.4f} and the W6b maximum "
        f"{all120:.4f} over {n120} file-setting pairs. The verifier "
        "re-implemented the circuit loader, schedule, readout-error construction and rule S; both simulators "
        "share the noise-model definition. Simulation only, assumed noise model."
    )
    ev.update_manifest(NAME, Path(__file__), outs, rec, caption,
                       notes=["Per-file values plotted sorted by value; no file IDs or keys read or shown."])
    print("wrote", *[str(p) for p in outs])


if __name__ == "__main__":
    main()
