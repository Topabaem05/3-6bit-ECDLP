"""Figure 8: re-evaluation of four public small-key ECDLP claims (follow-up F1, track F-A).

(a) How often each claim's own success criterion passes on data that carry no key information
    (uniform outcomes, outcomes permuted within the observed marginals, a key-randomisation null,
    or key-free common-mode copy noise), against our standard (per-claim false-certification
    probability <= 1e-6; rule S per-key bound 9e-7 for data-law classes (i)/(ii) only).  One row
    shows that a rule-S-type test also certifies a wrong key under key-free copy noise.
(b) Tests for key information in the public data (permutation p-values of independence tests and
    of true-key-aligned tests), with the rows for which no shot-level data are public.

Values: filled markers = independent verifier (V-F1 for Tippeconnic and Lelli, V-F1b for TEYGU and
geoAlpine); open markers = producer track (RE-T, RE-L, RE-TEYGU, RE-GEO).  Where both exist the
right-hand column prints the verifier value first and the producer value in parentheses (the
convention of r8_followup/REPORT_F1.md).

Evidence (read-only):
  r8_followup/verification_f1/results.json, r8_followup/verification_f1b/results.json   (verifiers)
  r8_followup/reeval_{tippeconnic,lelli,teygu,geoalpine}/results.json                    (producers)
  r6_m4_redesign/w6_rigorous/results.json   (rule S per-key bound, frozen v2)
  r6_m4_redesign/MILESTONE.md               (per-claim bound of criterion F)
Statements about other work are facts about their published data and code; our computations are
labelled in the caption.  Their code was read as text and never executed.  These files carry no
field that links our blind file IDs to keys; no key of any public experiment is printed, and the
per-circuit TEYGU pass rates are used only as an unlabelled set.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np

PAPER = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PAPER))
import evlib as ev  # noqa: E402
import figlib as fl  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402
from matplotlib.ticker import FixedLocator, NullFormatter, NullLocator  # noqa: E402
from matplotlib.transforms import blended_transform_factory  # noqa: E402

NAME = "fig8_reeval"
F1 = "r8_followup/"
VF1, VF1B = F1 + "verification_f1/results.json", F1 + "verification_f1b/results.json"
RET, REL = F1 + "reeval_tippeconnic/results.json", F1 + "reeval_lelli/results.json"
RETG, REG = F1 + "reeval_teygu/results.json", F1 + "reeval_geoalpine/results.json"
A2REC = F1 + "reconcile_f1b_geoalpine/results.json"
W6R = "r6_m4_redesign/w6_rigorous/results.json"

ZERO_A = 3e-8          # x position that represents an exact zero in panel (a)
XLIM_A = (1.4e-8, 2.2)
XLIM_B = (1.4e-5, 2.2)
C_THEIR = fl.PALETTE["red_strong"]
C_OURS = fl.ROLE["rule S"]
C_EMU = fl.PALETTE["grey_1"]
LEFT, RIGHT = 0.41, 0.825   # axes extent in figure coordinates (labels left, values right)


def fmt(v: float) -> str:
    """Compact value label: 0, 3 decimals, 4 decimals near 1, or m x 10^e."""
    if v == 0:
        return "0"
    if v >= 0.9995:
        return f"{v:.4f}"
    if v >= 0.01:
        return f"{v:.3f}"
    e = int(math.floor(math.log10(v)))
    return f"{v / 10 ** e:.1f}×10$^{{{e}}}$"


def frange(vals) -> str:
    vals = sorted(vals)
    if not vals:
        return ""
    lo, hi = fmt(vals[0]), fmt(vals[-1])
    return lo if lo == hi else f"{lo}–{hi}"


def main():
    rec = ev.Recorder()
    vf1, vf1b = rec.json(VF1), rec.json(VF1B)
    ret, rel, retg, reg = rec.json(RET), rec.json(REL), rec.json(RETG), rec.json(REG)
    a2 = rec.json(A2REC)
    w6 = rec.json(W6R)
    crit = ev.milestone_constants(rec)
    bound_key = w6["theorem"]["bound_per_key"]
    claim_target = crit["F_bound"]
    if not bound_key <= claim_target:
        raise ValueError("rule S per-key bound exceeds the per-claim standard")

    # ======================================================= panel (a) rows
    # (group, label, [verifier values], [producer values], kind) ; kind: 'their' | 'ours'
    t5, t6 = vf1["RE-T"]["tests"]["5bit"], vf1["RE-T"]["tests"]["6bit"]
    rows_a = []
    grp = "Tippeconnic 5-bit: claimed key among top-100 decodes"
    rows_a.append((grp, "uniform outcomes", [t5["null_uniform_pass_claimed"]],
                   [ret["5bit"]["top100_null_uniform_ab_ties"]["pass_rate_claimed"]], "their"))
    rows_a.append((grp, "outcomes permuted within the observed marginals", [t5["null_perm_pass_claimed"]],
                   [ret["5bit"]["top100_null_permutation"]["pass_rate_claimed"]], "their"))
    grp = "Tippeconnic 6-bit: same criterion"
    rows_a.append((grp, "uniform outcomes", [t6["null_uniform_pass_claimed"]],
                   [ret["6bit"]["top100_null_uniform_ab_ties"]["pass_rate_claimed"]], "their"))
    rows_a.append((grp, "outcomes permuted within the observed marginals", [t6["null_perm_pass_claimed"]],
                   [ret["6bit"]["top100_null_permutation"]["pass_rate_claimed"]], "their"))

    grp = "Lelli: some candidate d passes [d]G = Q (uniform bits)"
    nb = vf1["RE-L"]["noise_null_uniform_bits"]
    runs = list(rel["single_runs"])
    small_v, small_p = [], []
    for key in nb:
        digits = "".join(c for c in key if c.isdigit())
        if key[:1].isdigit() and "ctl" not in key and int(digits) <= 9:
            e = nb[key]
            # direct-only hit probability is a lower bound on success when no Monte Carlo value exists
            small_v.append(e["P_success_direct_plus_pair_MC"] if "P_success_direct_plus_pair_MC" in e
                           else e["P_direct_only"])
    small_p = [r["P_success_null_uniform"] for r in runs if r["challenge"] <= 9]
    if len(small_v) != len(small_p):
        raise ValueError("Lelli 4-9-bit run lists differ between verifier and producer")
    rows_a.append((grp, f"{len(small_v)} runs of 4 to 9 bits (smallest)", [min(small_v)], [min(small_p)], "their"))

    def lelli_run(bits):
        sel = [r for r in runs if r["challenge"] == bits]
        if len(sel) != 1:
            raise ValueError(f"expected one Lelli run of {bits} bits")
        return sel[0]

    r10, r16, r17 = lelli_run(10), lelli_run(16), lelli_run(17)
    rows_a.append((grp, f"10-bit run ({r10['shots']:,} shots)", [nb["10"]["P_success_direct_plus_pair_MC"]],
                   [r10["P_success_null_uniform"]], "their"))
    rows_a.append((grp, f"16-bit run ({r16['shots']:,} shots)", [nb["16"]["P_direct_only"]],
                   [r16["P_success_null_uniform"]], "their"))
    rows_a.append((grp, f"17-bit run ({r17['shots']:,} shots)", [nb["17"]["P_direct_only"]],
                   [r17["P_success_null_uniform"]], "their"))
    rows_a.append((grp, "16- and 17-bit runs both succeed", [nb["P_16_and_17_noise"]],
                   [rel["combined"]["P_both_16_and_17_succeed_under_uniform"]], "their"))
    ctl = rel["control_6bit_multirun"]
    k_succ, k_runs = ctl["effect"]["successes"], ctl["effect"]["runs"]
    rows_a.append((grp, f"6-bit control: at least {k_succ} of {k_runs} runs succeed",
                   [nb["control_6bit"]["q=0.5"]["P_X_ge_4"]],
                   [ctl["tests"]["uniform_bits_code_exact_direct+pairs"]["p_value_P_X_ge_4"]], "their"))

    grp = "TEYGU: decoded key = true key (claim: all circuits)"
    tg = vf1b["RE-TEYGU"]["noise_pass_rates"]["uniform128"]
    tgp = retg["c_noise_only_pass_rates"]["uniform_128"]
    per_v = sorted(tg["pass_rate_by_true_key"].values())       # unlabelled set of per-circuit rates
    per_p = sorted(tgp["P_decoded_key"].values())
    pos_v, zero_v = [v for v in per_v if v > 0], [v for v in per_v if v == 0]
    pos_p, zero_p = [v for v in per_p if v > 0], [v for v in per_p if v == 0]
    if (len(pos_v), len(zero_v)) != (len(pos_p), len(zero_p)):
        raise ValueError("TEYGU: verifier and producer disagree on which circuits can pass on uniform outcomes")
    nk = len(per_v)
    rows_a.append((grp, f"one circuit, uniform outcomes ({len(pos_v)} of {nk} circuits)", pos_v, pos_p, "their"))
    rows_a.append((grp, f"one circuit, uniform outcomes ({len(zero_v)} of {nk} circuits)", zero_v, zero_p, "their"))
    reps6 = tg["reps"]
    rows_a.append((grp, f"all {nk}, uniform outcomes (exact; 0 of {reps6:,} simulated)",
                   [tg["P_6of6_exact_product"]], [tgp["P_6of6"]], "their"))
    rows_a.append((grp, f"all {nk}, key-randomisation null (published summaries)",
                   [vf1b["RE-TEYGU"]["p_joint_randomization"]],
                   [retg["b_per_key"]["joint_randomisation_p_6of6"]], "their"))

    grp = "geoAlpine: success flag (true key in top 10); S1 (p < 0.05)"
    sf = vf1b["RE-GEO"]["success_flag_uniform"]
    cs = reg["null_passrates"]["C_succ"]
    n7v, n7p = sf["n7_t6_N1024"], cs["n7_hnp_top10_uniform_N1024"]
    rows_a.append((grp, "success flag, group order 7, uniform outcomes", [n7v["success"] / n7v["reps"]],
                   [n7p["success"] / n7p["reps"]], "their"))
    rows_a.append((grp, "success flag, group order 31, uniform outcomes", [sf["n31_t8_N1024"]["rate"]],
                   [cs["n31_hnp_top10_uniform_N1024"]["rate"]], "their"))
    tr, tgt = vf1b["RE-GEO"]["null_pass_rates"]["their_rule"], reg["null_passrates"]["their_gates"]
    s1u = ["N1_N294", "N1_N512"]
    rows_a.append((grp, "S1, uniform outcomes (294 and 512 shots)", [tr[k]["S1_LR"]["rate"] for k in s1u],
                   [tgt[k]["S1_LR"]["rate"] for k in s1u], "their"))
    cp = "N4_N512_eps0.2"
    rows_a.append((grp, "S1, key-free common-mode copy noise, ε = 0.2", [tr[cp]["S1_LR"]["rate"]],
                   [tgt[cp]["S1_LR"]["rate"]], "their"))

    grp = "Rule S (this paper)"
    rows_a.append((grp, "analytic per-key bound, classes (i)/(ii) only", [bound_key], [], "ours"))
    rsb = vf1b["RE-GEO"]["null_pass_rates"]["rule_s_B"][cp]
    rsp = reg["null_passrates"]["rule_s_index"][cp]["certified_other"]
    if abs(reg["summary"]["rule_s_B_cert_rates_keyfree"][cp] - rsp["rate"]) > 1e-12:
        raise ValueError("RE-GEO summary and null_passrates disagree on the rule-S wrong-key rate")
    leg_p, leg_v = a2["legacy"]["producer"], a2["legacy"]["verifier"]
    if (leg_p["count"] != rsp["count"] or leg_p["reps"] != rsp["reps"]
            or leg_v["count"] != rsb["cert_other"] or leg_v["reps"] != rsb["reps"]):
        raise ValueError("A2 legacy counts disagree with RE-GEO / V-F1b records")
    a2_n4 = a2["conditions"]["N4_eps0.20"]
    a2_reps = int(a2["reps_per_condition"])
    a2_vrate = float(a2_n4["verifier_wrong_rate"])
    a2_prate = float(a2_n4["producer_wrong_rate"])
    a2_agree = float(a2_n4["paired_agreement_rate"])
    a2_p = float(a2_n4["paired_mcnemar_two_sided_p"])
    rows_a.append((grp, f"rule-S-type test, same copy noise, no KAT gate:\narchived {rsb['reps']}-rep independent streams",
                   [rsb["cert_other"] / rsb["reps"]], [rsp["rate"]], "ours"))
    rows_a.append((grp, f"same copy noise, matched {a2_reps:,}-rep A2 reconciliation\n"
                        f"({100 * a2_agree:.3f}% paired agree, McNemar p = {a2_p:.4f})",
                   [a2_vrate], [a2_prate], "ours"))

    # ======================================================= panel (b) rows
    # (label, [(verifier p, kind)], [(producer p, kind)], inside-axes note, colour); kind: 'ind' | 'key'
    rows_b = []
    eta5v, eta5p = t5["eta_up95_compiled"], ret["eta_upper_bounds_approx"]["5bit_s23"]["eta_upper_95"]
    eta6v, eta6p = t6["eta_up95_compiled"], ret["eta_upper_bounds_approx"]["6bit_s42"]["eta_upper_95"]
    if (ret["problem_reconstruction"]["5bit"]["ideal_mass_on_cells_decoding_to_7"] != 0
            or ret["problem_reconstruction"]["6bit"]["ideal_mass_on_odd_b"] != 0
            or vf1["RE-T"]["ideal_law"]["5bit"]["P_decode_to_claimed"] > 1e-20
            or vf1["RE-T"]["ideal_law"]["6bit"]["P_b_odd"] > 1e-20):
        raise ValueError("noiseless probability of the claimed key changed; revise the annotation")
    n5 = ret["eta_upper_bounds_approx"]["5bit_s23"]["N"]
    n6 = vf1["RE-T"]["parse_and_printed_counts"]["6bit"]["total"]
    eta_note = "η = signal fraction, 95% upper bound"
    rows_b.append((f"Tippeconnic 5-bit, ibm_torino, {n5:,} shots (counts)", [(t5["perm_p"], "ind")],
                   [(ret["5bit"]["independence"]["p_perm"], "ind")],
                   f"noiseless circuit: P(claimed key) = 0;  η ≤ {eta5v:.4f} ({eta5p:.4f})", C_THEIR))
    rows_b.append((f"Tippeconnic 6-bit, ibm_torino, {n6:,} per-shot rows", [(t6["perm_p"], "ind")],
                   [(ret["6bit"]["independence"]["p_perm"], "ind")],
                   f"noiseless: P(cells the decoder uses) = 0;  η ≤ {eta6v:.4f} ({eta6p:.4f})", C_THEIR))
    gr = vf1b["RE-GEO"]["independence_and_rule_s"]["runs"]
    king = ["IBM-P1", "IBM-R1", "IBM-R2", "IBM-R3"]
    if any(gr[k]["platform"] != "ibm_kingston" for k in king) or gr["IBM-m5"]["platform"] != "ibm_kingston":
        raise ValueError("unexpected platform for the geoAlpine ibm_kingston runs")
    rows_b.append((f"geoAlpine, ibm_kingston, order 7, {len(king)} runs × {gr[king[0]]['N']:,} shots",
                   [(gr[k]["MI_full"][1], "ind") for k in king],
                   [(reg["runs"][k]["independence"]["p_uv_full"], "ind") for k in king], "", C_THEIR))
    rows_b.append((f"geoAlpine, ibm_kingston, order 31, {gr['IBM-m5']['N']:,} shots",
                   [(gr["IBM-m5"]["MI_full"][1], "ind")],
                   [(reg["runs"]["IBM-m5-P2"]["independence"]["p_uv_full"], "ind")], "", C_THEIR))
    lr = vf1b["RE-GEO"]["large_runs_exact_law"]
    big = [("19bit_t12", "P0-IBM-19bit-t12"), ("19bit_t14", "P0-IBM-19bit-t14"), ("22bit_t12", "P0-IBM-22bit-t12")]
    rows_b.append(("geoAlpine, IBM, 19-bit (2 runs) and 22-bit, key-aligned",
                   [(lr[a]["true_key"]["p"], "key") for a, _ in big],
                   [(reg["runs"][b]["key_aligned_test"]["p_perm"], "key") for _, b in big], "", C_THEIR))
    p0 = vf1b["RE-GEO"]["phase0_t3"]
    if p0["argmax_key_LLR"] == p0["meta"]["expected_d"]:
        raise ValueError("ibm_fez t=3 run: best-fitting key now equals the true key; revise the annotation")
    eta_true = p0["profile_LLR"][str(p0["meta"]["expected_d"])]["eta_hat"]
    rows_b.append((f"geoAlpine, ibm_fez, order 7, {gr['IBM-P0-t3']['N']:,} shots",
                   [(gr["IBM-P0-t3"]["MI_full"][1], "ind")],
                   [(reg["runs"]["P0-IBM-fez-4bit-t3"]["independence"]["p_uv_full"], "ind")],
                   f"dependent, but the best-fitting key is not the true key ($\\hat{{\\eta}}$ toward it {eta_true:.3f})", C_THEIR))
    if gr["H2-230"]["platform"] != "quantinuum.sim.h2-1e":
        raise ValueError("H2-230 run is not the emulator run")
    rows_b.append((f"geoAlpine, Quantinuum H2-1E emulator, {gr['H2-230']['N']:,} shots",
                   [(gr["H2-230"]["MI_full"][1], "ind")], [(reg["runs"]["H2E-230"]["independence"]["p_uv_full"], "ind")],
                   "emulator output (noise-model simulation), not hardware", C_EMU))
    if rel["data_availability"]["per_shot_data_published"] or retg["data_availability"]["raw_counts_published"]:
        raise ValueError("shot data became available; the 'not testable' rows must be recomputed")
    nlogs = len(vf1["RE-L"]["logs"].keys())
    nruns_logs = sum(len(v) for v in vf1["RE-L"]["logs"].values())
    rows_b.append((f"Lelli, {nlogs} console logs ({nruns_logs} runs)", [], [],
                   "no shot-level data published: not testable", C_THEIR))
    lpb = vf1b["RE-TEYGU"]["key_bounds_lp_max_theta"]
    lp_min = min(lpb.values())
    thr = gr["IBM-P1"]["rule_A"]["thr_pair"]
    if not lp_min < thr:
        raise ValueError("TEYGU LP bound no longer below the rule-S threshold")
    rows_b.append(("TEYGU, ibm_fez, per-circuit summaries", [], [],
                   f"no counts published: not testable; for one circuit even the best case gives\n"
                   f"log E ≤ {lp_min:.2f} < threshold {thr:.2f} (cannot be certified)", C_THEIR))
    pfloor = 1.0 / (vf1b["RE-GEO"]["independence_and_rule_s"]["n_perm"] + 1)

    # ======================================================= draw
    fl.apply_publication_style(fl.FigureStyle(font_size=15, axes_linewidth=2))
    groups_a = []
    for r in rows_a:
        if r[0] not in groups_a:
            groups_a.append(r[0])
    n_a = len(rows_a) + len(groups_a)
    n_b = len(rows_b)
    fig, axes = fl.create_subplots(2, 1, figsize=(16.0, 19.2),
                                   gridspec_kw={"height_ratios": [n_a, n_b * 1.25], "hspace": 0.2})
    fig.subplots_adjust(left=LEFT, right=RIGHT, top=0.98, bottom=0.1)

    # ---- (a)
    ax = axes[0]
    tr_fig = blended_transform_factory(fig.transFigure, ax.transData)
    y, ypos, prev = n_a - 1, [], None
    for r in rows_a:
        if r[0] != prev:
            if prev is not None:
                ax.axhline(y + 0.5, color=fl.PALETTE["neutral"], lw=1.1, zorder=0, clip_on=False)
            ax.text(0.012, y, r[0], transform=tr_fig, ha="left", va="center", fontsize=12.5,
                    fontweight="bold", color=C_OURS if r[4] == "ours" else fl.PALETTE["grey_3"])
            prev = r[0]
            y -= 1
        ypos.append(y)
        y -= 1
    ax.axvspan(XLIM_A[0], claim_target, color=fl.PALETTE["blue_light"], alpha=0.55, lw=0, zorder=0)
    ax.axvline(claim_target, color=C_OURS, lw=1.6, ls="--", zorder=1)
    ax.axvline(bound_key, color=C_OURS, lw=2.2, zorder=1)
    for yi, (_g, lab, vv, pp, kind) in zip(ypos, rows_a):
        col = C_OURS if kind == "ours" else C_THEIR
        mk = "D" if kind == "ours" else "o"
        xs_v = [ZERO_A if v == 0 else v for v in vv]
        xs_p = [ZERO_A if v == 0 else v for v in pp]
        ax.plot(xs_p, [yi - 0.14] * len(xs_p), ls="none", marker=mk, ms=9, mfc="white", mec=col, mew=1.8,
                zorder=4)
        ax.plot(xs_v, [yi + 0.14] * len(xs_v), ls="none", marker=mk, ms=9, color=col, mec="black", mew=0.6,
                zorder=5)
        ax.text(-0.012, yi, lab, transform=ax.get_yaxis_transform(), ha="right", va="center", fontsize=12,
                linespacing=1.05)
        if "A2 reconciliation" in lab:
            txt = f"{vv[0]:.5f} ({pp[0]:.5f})"
        else:
            txt = frange(vv) + (f" ({frange(pp)})" if pp else "")
        ax.text(1.012, yi, txt, transform=ax.get_yaxis_transform(), ha="left", va="center", fontsize=12)
    # Visual A2 reconciliation bridge on the final two rows of panel (a)
    y_arch, y_rec = ypos[-2], ypos[-1]
    ax.plot([rsp["rate"], rsb["cert_other"] / rsb["reps"]], [y_arch, y_arch],
            color=C_OURS, lw=1.6, ls="-", alpha=0.6, zorder=2)
    ax.text(0.14, y_arch,
            f"independent {rsb['reps']}-rep gap: {100 * rsp['rate']:.1f}% vs {100 * rsb['cert_other'] / rsb['reps']:.1f}%",
            ha="right", va="center", fontsize=10.5, color=C_OURS)
    ax.text(0.14, y_rec,
            f"matched {a2_reps:,}-rep A2: {100 * a2_vrate:.3f}% vs {100 * a2_prate:.3f}%",
            ha="right", va="center", fontsize=10.5, color=C_OURS)
    ax.set_xscale("log")
    ax.set_xlim(*XLIM_A)
    ax.set_ylim(-0.7, n_a - 0.3)
    ax.set_yticks([])
    ax.spines["left"].set_visible(False)
    ax.xaxis.set_major_locator(FixedLocator([ZERO_A] + [10.0 ** e for e in range(-7, 1)]))
    ax.set_xticklabels(["0"] + [f"10$^{{{e}}}$" if e else "1" for e in range(-7, 1)])
    ax.xaxis.set_minor_locator(NullLocator())
    ax.xaxis.set_minor_formatter(NullFormatter())
    xt = ax.get_xaxis_transform()
    for xb in (5.2e-8, 6.0e-8):   # axis break between the zero position and the log scale
        ax.plot([xb / 1.05, xb * 1.05], [-0.018, 0.018], transform=xt, color="black", lw=1.6, clip_on=False,
                zorder=6)
    ax.set_xlabel("Probability that the criterion passes without key information (log scale; exact zero at '0')")
    ax.text(claim_target * 1.25, n_a - 0.4, f"our standard ≤ {fmt(claim_target)} per claim", color=C_OURS,
            fontsize=12, va="top", ha="left", bbox=dict(facecolor="white", edgecolor="none", alpha=0.85, pad=1.5))
    ax.text(bound_key / 1.25, n_a - 0.4, f"rule S bound {fmt(bound_key)}", color=C_OURS,
            fontsize=12, va="top", ha="right")
    ax.text(1.012, n_a - 0.4, "verifier\n(producer)", transform=ax.get_yaxis_transform(), ha="left",
            va="top", fontsize=11.5, fontstyle="italic", color=fl.PALETTE["grey_2"], linespacing=1.0)
    handles = [Line2D([], [], ls="none", marker="o", ms=9, color=C_THEIR, mec="black", mew=0.6,
                      label="their success criterion: independent verifier (V-F1, V-F1b)"),
               Line2D([], [], ls="none", marker="o", ms=9, mfc="white", mec=C_THEIR, mew=1.8,
                      label="their success criterion: producer track (RE-T, RE-L, RE-TEYGU, RE-GEO)"),
               Line2D([], [], ls="none", marker="D", ms=9, color=C_OURS, mec="black", mew=0.6,
                      label="rule S (this paper; filled verifier, open producer)"),
               Patch(facecolor=fl.PALETTE["blue_light"], alpha=0.8, label="region of our standard")]
    ax.legend(handles=handles, loc="upper left", bbox_to_anchor=(-0.86, -0.065), ncol=2, fontsize=12,
              columnspacing=1.2)
    fl.panel_label(ax, "(a)", x=-0.88, y=1.0)

    # ---- (b)
    ax = axes[1]
    yb = np.arange(n_b)[::-1].astype(float)
    prev = None
    for yi, (lab, vv, pp, note, col) in zip(yb, rows_b):
        grp_b = lab.split(",")[0].split(" ")[0]
        if prev is not None and grp_b != prev:
            ax.axhline(yi + 0.5, color=fl.PALETTE["neutral"], lw=1.1, zorder=0, clip_on=False)
        prev = grp_b
        ax.text(-0.012, yi, lab, transform=ax.get_yaxis_transform(), ha="right", va="center", fontsize=12)
        for v, kind in vv:
            ax.plot([v], [yi + 0.14], ls="none", marker="o" if kind == "ind" else "^", ms=9.5, color=col,
                    mec="black", mew=0.6, zorder=5)
        for v, kind in pp:
            ax.plot([v], [yi - 0.14], ls="none", marker="o" if kind == "ind" else "^", ms=9.5, mfc="white",
                    mec=col, mew=1.8, zorder=4)
        if note:
            xn = 1.6e-4
            ax.text(xn, yi, note, ha="left", va="center", fontsize=11, color=fl.PALETTE["grey_2"],
                    linespacing=1.1, zorder=3)
        if vv:
            ax.text(1.012, yi, f"p = {frange([v for v, _ in vv])}\n({frange([v for v, _ in pp])})",
                    transform=ax.get_yaxis_transform(), ha="left", va="center", fontsize=11.5, linespacing=1.05)
    ax.axvline(pfloor, color=fl.PALETTE["grey_1"], lw=1.2, ls=":", zorder=1)
    ax.text(pfloor / 1.08, n_b - 0.4, f"floor 1/(B+1),\nB = {round(1 / pfloor) - 1:,}", fontsize=10.5,
            color=fl.PALETTE["grey_2"], va="top", ha="right", linespacing=1.0)
    ax.set_xscale("log")
    ax.set_xlim(*XLIM_B)
    ax.set_ylim(-0.7, n_b - 0.3)
    ax.set_yticks([])
    ax.spines["left"].set_visible(False)
    ax.xaxis.set_major_locator(FixedLocator([1e-4, 1e-3, 1e-2, 1e-1, 1.0]))
    ax.set_xticklabels(["10$^{-4}$", "10$^{-3}$", "0.01", "0.1", "1"])
    ax.xaxis.set_minor_formatter(NullFormatter())
    ax.set_xlabel("Permutation p-value of the test for key information in the public data (log scale)")
    ax.text(1.012, n_b - 0.4, "verifier\n(producer)", transform=ax.get_yaxis_transform(), ha="left",
            va="bottom", fontsize=11.5, fontstyle="italic", color=fl.PALETTE["grey_2"], linespacing=1.0)
    handles = [Line2D([], [], ls="none", marker="o", ms=9, color=C_THEIR, mec="black", mew=0.6,
                      label="independence test"),
               Line2D([], [], ls="none", marker="^", ms=9, color=C_THEIR, mec="black", mew=0.6,
                      label="true-key-aligned test"),
               Line2D([], [], ls="none", marker="o", ms=9, mfc="white", mec=C_THEIR, mew=1.8,
                      label="open: producer track"),
               Line2D([], [], ls="none", marker="o", ms=9, color=C_EMU, mec="black", mew=0.6,
                      label="emulator data")]
    ax.legend(handles=handles, loc="upper left", bbox_to_anchor=(-0.86, -0.2), ncol=4, fontsize=12)
    fl.panel_label(ax, "(b)", x=-0.88, y=1.0)
    ax.text(0.5, 1.015, eta_note, transform=ax.transAxes, ha="center", va="bottom", fontsize=11,
            color=fl.PALETTE["grey_2"])

    fl.add_caveat(fig, "Re-analysis of public data and code of other groups (their code was read as text, never "
                  "executed; we ran nothing on hardware). Null pass rates: our exact computations or Monte Carlo "
                  "under the stated nulls.\nStatements about their work are facts about their published data and "
                  "code. 'Not testable' means that the public material cannot show a signal, not that there was "
                  "none.", y=0.005, x=0.012)
    outs = fl.finalize_figure(fig, PAPER / "figures" / NAME, formats=["png", "pdf"], dpi=300)

    nontriv = [vv[0] for _g, _l, vv, _p, k in rows_a if k == "their" and len(vv) == 1 and 0.01 < vv[0] < 0.999]
    caption = (
        "Re-evaluation of four public small-key claims (follow-up F1, track F-A: Tippeconnic 5- and 6-bit, Lelli, "
        "TEYGU, geoAlpine/Aoki). (a) Probability that each claim's own success criterion passes on data without key "
        "information (uniform outcomes, outcomes permuted within the observed marginals, a key-randomisation null, "
        f"or key-free common-mode copy noise), against our standard of at most {claim_target:g} per claim (shaded) "
        f"and the rule-S per-key bound {bound_key:g} (data-law classes (i)/(ii) only). Non-trivial pass rates of "
        f"their criteria lie between {min(nontriv):.3f} and {max(nontriv):.3f}; several criteria pass always. The "
        "last two rows show that a rule-S-type test without a KAT gate also certifies a wrong key under key-free "
        f"copy noise: the archived {rsb['reps']}-rep independent streams differed by finite-sample variation "
        f"({100 * rsb['cert_other'] / rsb['reps']:.1f}% verifier vs {100 * rsp['rate']:.1f}% producer, z = 2.40, "
        f"p = 0.0166), reconciled across {a2_reps:,} matched datasets (Defect A2: {100 * a2_vrate:.3f}% verifier vs "
        f"{100 * a2_prate:.3f}% producer, {100 * a2_agree:.3f}% paired agreement, McNemar p = {a2_p:.4f}). "
        "(b) Permutation p-values of tests for "
        "key information in the public data: none detects key information in the IBM hardware data; the ibm_fez "
        "run is dependent but not toward the true key; the Quantinuum H2-1E data are emulator output. Lelli and "
        "TEYGU published no shot-level data. Filled markers: independent verifier (V-F1, V-F1b); open markers: "
        "producer track; right column: verifier (producer). Their code was read as text and never executed."
    )
    ev.update_manifest(NAME, Path(__file__), outs, rec, caption,
                       notes=["Rows and values are read from the evidence; no key of any public experiment is "
                              "printed; TEYGU per-circuit pass rates are used only as an unlabelled set.",
                              "Tippeconnic uniform pass rates here are the F1 re-evaluation values (RE-T/V-F1 tie "
                              "rules); the v0.2 literature-track value (r7_literature) used another tie rule.",
                              "Defect A2 reconciliation (r8_followup/reconcile_f1b_geoalpine/results.json) resolves "
                              "the archived 25.5% vs 36.5% gap across 20,000 matched datasets."])
    print("wrote", *[str(p) for p in outs])


if __name__ == "__main__":
    main()
