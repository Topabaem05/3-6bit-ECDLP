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
labelled as such in the caption.  Their code was read as text and never executed.  No field that
links our blind file IDs to keys is read (none exists in these files); per-key rows of the TEYGU
experiment are only read as an unlabelled set of pass rates.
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

NAME = "fig8_reeval"
F1 = "r8_followup/"
VF1, VF1B = F1 + "verification_f1/results.json", F1 + "verification_f1b/results.json"
RET, REL = F1 + "reeval_tippeconnic/results.json", F1 + "reeval_lelli/results.json"
RETG, REG = F1 + "reeval_teygu/results.json", F1 + "reeval_geoalpine/results.json"
W6R = "r6_m4_redesign/w6_rigorous/results.json"

ZERO_A = 3e-8          # x position that represents an exact zero in panel (a)
XLIM_A = (1.4e-8, 2.2)
XLIM_B = (1.4e-5, 2.2)
C_THEIR = fl.PALETTE["red_strong"]
C_OURS = fl.ROLE["rule S"]
C_EMU = fl.PALETTE["grey_1"]


def fmt(v: float) -> str:
    """Compact value label: 0, 3 decimals, 4 decimals near 1, or a power of ten."""
    if v == 0:
        return "0"
    if v >= 0.9995:
        return f"{v:.4f}"
    if v >= 0.01:
        return f"{v:.3f}"
    e = int(math.floor(math.log10(v)))
    m = v / 10 ** e
    return f"{m:.1f}×10$^{{{e}}}$"


def frange(vals) -> str:
    vals = sorted(vals)
    return fmt(vals[0]) if len(vals) == 1 or fmt(vals[0]) == fmt(vals[-1]) else f"{fmt(vals[0])}–{fmt(vals[-1])}"


def main():
    rec = ev.Recorder()
    vf1, vf1b = rec.json(VF1), rec.json(VF1B)
    ret, rel, retg, reg = rec.json(RET), rec.json(REL), rec.json(RETG), rec.json(REG)
    w6 = rec.json(W6R)
    crit = ev.milestone_constants(rec)
    bound_key = w6["theorem"]["bound_per_key"]
    claim_target = crit["F_bound"]

    # ---------------------------------------------------------------- panel (a) rows
    # (group, label, [verifier values], [producer values], kind) ; kind: their | ours
    t5, t6 = vf1["RE-T"]["tests"]["5bit"], vf1["RE-T"]["tests"]["6bit"]
    rows_a = []
    grp = "Tippeconnic 5-bit: claimed key among keys decoded from the top-100 outcomes"
    rows_a.append((grp, "uniform outcomes", [t5["null_uniform_pass_claimed"]],
                   [ret["5bit"]["top100_null_uniform_ab_ties"]["pass_rate_claimed"]], "their"))
    rows_a.append((grp, "outcomes permuted within the observed marginals", [t5["null_perm_pass_claimed"]],
                   [ret["5bit"]["top100_null_permutation"]["pass_rate_claimed"]], "their"))
    grp = "Tippeconnic 6-bit: same criterion"
    rows_a.append((grp, "uniform outcomes", [t6["null_uniform_pass_claimed"]],
                   [ret["6bit"]["top100_null_uniform_ab_ties"]["pass_rate_claimed"]], "their"))
    rows_a.append((grp, "outcomes permuted within the observed marginals", [t6["null_perm_pass_claimed"]],
                   [ret["6bit"]["top100_null_permutation"]["pass_rate_claimed"]], "their"))

    grp = "Lelli: a run succeeds if some candidate d satisfies [d]G = Q (uniform bits)"
    nb = vf1["RE-L"]["noise_null_uniform_bits"]
    small_v, small_p = [], []
    runs = {r["file"]: r for r in rel["single_runs"]}
    for key in nb:
        if key[0].isdigit() and "ctl" not in key and int("".join(c for c in key if c.isdigit())) <= 9:
            e = nb[key]
            small_v.append(e["P_success_direct_plus_pair_MC"] if "P_success_direct_plus_pair_MC" in e
                           else e["P_direct_only"])          # direct-only is a lower bound on success
    for f, r in runs.items():
        if r["challenge"] <= 9:
            small_p.append(r["P_success_null_uniform"])
    if len(small_v) != len(small_p):
        raise ValueError("Lelli 4-9-bit run lists differ between verifier and producer")
    rows_a.append((grp, f"{len(small_v)} runs of 4 to 9 bits (smallest)", [min(small_v)], [min(small_p)], "their"))

    def lelli_run(bits):
        return [r for r in runs.values() if r["challenge"] == bits]

    (r10,), (r16,), (r17,) = lelli_run(10), lelli_run(16), lelli_run(17)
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

    grp = "TEYGU: decoder output equals the true key (claim: 6 of 6 circuits)"
    tg = vf1b["RE-TEYGU"]["noise_pass_rates"]["uniform128"]
    tgp = retg["c_noise_only_pass_rates"]["uniform_128"]
    per_v = [tg["pass_rate_by_true_key"][k] for k in sorted(tg["pass_rate_by_true_key"].keys())]
    per_p = [tgp["P_decoded_key"][k] for k in sorted(tgp["P_decoded_key"].keys())]
    pos_v, zero_v = [v for v in per_v if v > 0], [v for v in per_v if v == 0]
    pos_p, zero_p = [v for v in per_p if v > 0], [v for v in per_p if v == 0]
    if (len(pos_v), len(zero_v)) != (len(pos_p), len(zero_p)):
        raise ValueError("TEYGU: verifier and producer disagree on which circuits can pass under uniform outcomes")
    nk = len(per_v)
    rows_a.append((grp, f"one circuit, uniform outcomes ({len(pos_v)} of {nk} circuits)", pos_v, pos_p, "their"))
    rows_a.append((grp, f"one circuit, uniform outcomes ({len(zero_v)} of {nk} circuits)", zero_v, zero_p, "their"))
    reps6 = tg["reps"]
    rows_a.append((grp, f"{nk} of {nk}, uniform outcomes (exact; 0 of {reps6:,} simulated)",
                   [tg["P_6of6_exact_product"]], [tgp["P_6of6"]], "their"))
    rows_a.append((grp, f"{nk} of {nk}, key-randomisation null (published summaries only)",
                   [vf1b["RE-TEYGU"]["p_joint_randomization"]],
                   [retg["b_per_key"]["joint_randomisation_p_6of6"]], "their"))

    grp = "geoAlpine: success flag (true key among top-10 candidates); preregistered S1 (p < 0.05)"
    sf = vf1b["RE-GEO"]["success_flag_uniform"]
    cs = reg["null_passrates"]["C_succ"]
    n7v = sf["n7_t6_N1024"]
    n7p = cs["n7_hnp_top10_uniform_N1024"]
    rows_a.append((grp, "success flag, group order 7, uniform outcomes", [n7v["success"] / n7v["reps"]],
                   [n7p["success"] / n7p["reps"]], "their"))
    rows_a.append((grp, "success flag, group order 31, uniform outcomes", [sf["n31_t8_N1024"]["rate"]],
                   [cs["n31_hnp_top10_uniform_N1024"]["rate"]], "their"))
    tr, tg_ = vf1b["RE-GEO"]["null_pass_rates"]["their_rule"], reg["null_passrates"]["their_gates"]
    s1u = ["N1_N294", "N1_N512"]
    rows_a.append((grp, "S1, uniform outcomes (294 and 512 shots)", [tr[k]["S1_LR"]["rate"] for k in s1u],
                   [tg_[k]["S1_LR"]["rate"] for k in s1u], "their"))
    cp = "N4_N512_eps0.2"
    rows_a.append((grp, "S1, key-free common-mode copy noise, ε = 0.2 (512 shots)", [tr[cp]["S1_LR"]["rate"]],
                   [tg_[cp]["S1_LR"]["rate"]], "their"))

    grp = "Rule S (this paper)"
    rows_a.append((grp, "analytic per-key bound, data-law classes (i)/(ii) only", [bound_key], [], "ours"))
    rsb = vf1b["RE-GEO"]["null_pass_rates"]["rule_s_B"][cp]
    rsp = reg["null_passrates"]["rule_s_index"][cp]["certified_other"]
    if abs(reg["summary"]["rule_s_B_cert_rates_keyfree"][cp] - rsp["rate"]) > 1e-12:
        raise ValueError("RE-GEO summary and null_passrates disagree on the rule-S wrong-key rate")
    rows_a.append((grp, "rule-S-type test, same copy noise: wrong key certified (no KAT gate)",
                   [rsb["cert_other"] / rsb["reps"]], [rsp["rate"]], "ours"))

    # ---------------------------------------------------------------- panel (b) rows
    # (group, label, [(verifier p, kind)], [(producer p, kind)], right text, colour)
    rows_b = []
    eta5v, eta5p = t5["eta_up95_compiled"], ret["eta_upper_bounds_approx"]["5bit_s23"]["eta_upper_95"]
    eta6v, eta6p = t6["eta_up95_compiled"], ret["eta_upper_bounds_approx"]["6bit_s42"]["eta_upper_95"]
    ideal5 = ret["problem_reconstruction"]["5bit"]["ideal_mass_on_cells_decoding_to_7"]
    ideal6 = ret["problem_reconstruction"]["6bit"]["ideal_mass_on_odd_b"]
    if ideal5 != 0 or ideal6 != 0 or vf1["RE-T"]["ideal_law"]["5bit"]["P_decode_to_claimed"] > 1e-20:
        raise ValueError("noiseless probability of the claimed key changed; revise the annotation")
    n5 = ret["eta_upper_bounds_approx"]["5bit_s23"]["N"]
    n6 = vf1["RE-T"]["parse_and_printed_counts"]["6bit"]["total"]
    rows_b.append(("Tippeconnic", f"5-bit, ibm_torino, {n5:,} shots (counts)", [(t5["perm_p"], "ind")],
                   [(ret["5bit"]["independence"]["p_perm"], "ind")],
                   f"η ≤ {eta5v:.4f} ({eta5p:.4f}); noiseless P(claimed key) = 0", C_THEIR))
    rows_b.append(("Tippeconnic", f"6-bit, ibm_torino, {n6:,} per-shot rows", [(t6["perm_p"], "ind")],
                   [(ret["6bit"]["independence"]["p_perm"], "ind")],
                   f"η ≤ {eta6v:.4f} ({eta6p:.4f}); noiseless P(decoded cells) = 0", C_THEIR))
    gr = vf1b["RE-GEO"]["independence_and_rule_s"]["runs"]
    king = ["IBM-P1", "IBM-R1", "IBM-R2", "IBM-R3"]
    kv = [gr[k]["MI_full"][1] for k in king]
    kp = [reg["runs"][k]["independence"]["p_uv_full"] for k in king]
    if any(gr[k]["platform"] != "ibm_kingston" for k in king):
        raise ValueError("unexpected platform for the four geoAlpine n = 7 runs")
    rows_b.append(("geoAlpine", f"{len(king)} runs, ibm_kingston, order 7, {gr[king[0]]['N']:,} shots each",
                   [(v, "ind") for v in kv], [(v, "ind") for v in kp], f"p = {frange(kv)} ({frange(kp)})", C_THEIR))
    rows_b.append(("geoAlpine", f"ibm_kingston, order 31, {gr['IBM-m5']['N']:,} shots",
                   [(gr["IBM-m5"]["MI_full"][1], "ind")], [(reg["runs"]["IBM-m5-P2"]["independence"]["p_uv_full"], "ind")],
                   "", C_THEIR))
    lr = vf1b["RE-GEO"]["large_runs_exact_law"]
    big = [("19bit_t12", "P0-IBM-19bit-t12"), ("19bit_t14", "P0-IBM-19bit-t14"), ("22bit_t12", "P0-IBM-22bit-t12")]
    bv = [lr[a]["true_key"]["p"] for a, _ in big]
    bp = [reg["runs"][b]["key_aligned_test"]["p_perm"] for _, b in big]
    rows_b.append(("geoAlpine", "IBM, 19-bit (two runs) and 22-bit, true-key-aligned test",
                   [(v, "key") for v in bv], [(v, "key") for v in bp], f"p = {frange(bv)} ({frange(bp)})", C_THEIR))
    p0 = vf1b["RE-GEO"]["phase0_t3"]
    if p0["argmax_key_LLR"] == p0["meta"]["expected_d"]:
        raise ValueError("ibm_fez t=3 run: best-fitting key now equals the true key; revise the annotation")
    eta_true = p0["profile_LLR"][str(p0["meta"]["expected_d"])]["eta_hat"]
    rows_b.append(("geoAlpine", f"ibm_fez, order 7, {gr['IBM-P0-t3']['N']:,} shots",
                   [(gr["IBM-P0-t3"]["MI_full"][1], "ind")],
                   [(reg["runs"]["P0-IBM-fez-4bit-t3"]["independence"]["p_uv_full"], "ind")],
                   f"dependent; best-fitting key is not the true key (η̂ = {eta_true:.3f})", C_THEIR))
    rows_b.append(("geoAlpine", f"Quantinuum H2-1E emulator, {gr['H2-230']['N']:,} shots",
                   [(gr["H2-230"]["MI_full"][1], "ind")], [(reg["runs"]["H2E-230"]["independence"]["p_uv_full"], "ind")],
                   "emulator (noise-model simulation), not hardware", C_EMU))
    if rel["data_availability"]["per_shot_data_published"] or retg["data_availability"]["raw_counts_published"]:
        raise ValueError("shot data became available; the 'not testable' rows must be recomputed")
    nlogs = len(vf1["RE-L"]["logs"].keys())
    nruns_logs = sum(len(v) for v in vf1["RE-L"]["logs"].values())
    rows_b.append(("Lelli", f"{nlogs} console logs ({nruns_logs} runs)", [], [],
                   "no shot-level data published: not testable", C_THEIR))
    lpb = vf1b["RE-TEYGU"]["key_bounds_lp_max_theta"]
    lp_min = min(lpb[k] for k in lpb.keys())
    thr_ts = math.log(1 / vf1b["RE-GEO"]["large_runs_exact_law"]["n_perm"]) if False else None  # noqa: F841
    thr7 = gr["IBM-P1"]["rule_A"]["thr_pair"]
    rows_b.append(("TEYGU", "ibm_fez, per-circuit summaries", [], [],
                   f"no counts published: not testable; one circuit provably not certifiable "
                   f"(log E ≤ {lp_min:.2f} < {thr7:.2f})", C_THEIR))
    pfloor = 1.0 / (vf1b["RE-GEO"]["independence_and_rule_s"]["n_perm"] + 1)

    # ---------------------------------------------------------------- draw
    fl.apply_publication_style(fl.FigureStyle(font_size=15, axes_linewidth=2))
    n_a = len(rows_a) + len({r[0] for r in rows_a})
    n_b = len(rows_b)
    fig, axes = fl.create_subplots(2, 1, figsize=(15.5, 19.0),
                                   gridspec_kw={"height_ratios": [n_a, n_b * 1.15], "hspace": 0.16})

    # ---- (a)
    ax = axes[0]
    y = n_a - 1
    ypos, prev = [], None
    for r in rows_a:
        if r[0] != prev:
            ax.text(-0.01, y, r[0], transform=ax.get_yaxis_transform(), ha="right", va="center",
                    fontsize=12.5, fontweight="bold", color=C_OURS if r[4] == "ours" else fl.PALETTE["grey_3"])
            if prev is not None:
                ax.axhline(y + 0.5, color=fl.PALETTE["neutral"], lw=1.1, zorder=0)
            prev = r[0]
            y -= 1
        ypos.append(y)
        y -= 1
    ax.axvspan(XLIM_A[0], claim_target, color=fl.PALETTE["blue_light"], alpha=0.55, lw=0, zorder=0)
    ax.axvline(claim_target, color=C_OURS, lw=1.6, ls="--", zorder=1)
    ax.axvline(bound_key, color=C_OURS, lw=2.2, zorder=1)
    for yi, (g_, lab, vv, pp, kind) in zip(ypos, rows_a):
        col = C_OURS if kind == "ours" else C_THEIR
        mk = "D" if kind == "ours" else "o"
        xs_v = [ZERO_A if v == 0 else v for v in vv]
        xs_p = [ZERO_A if v == 0 else v for v in pp]
        ax.plot(xs_p, [yi - 0.12] * len(xs_p), ls="none", marker=mk, ms=9, mfc="white", mec=col, mew=1.8, zorder=4)
        ax.plot(xs_v, [yi + 0.12] * len(xs_v), ls="none", marker=mk, ms=9, color=col, mec="black", mew=0.6, zorder=5)
        ax.text(-0.01, yi, lab, transform=ax.get_yaxis_transform(), ha="right", va="center", fontsize=12)
        txt = frange(vv) + (f" ({frange(pp)})" if pp else "")
        ax.text(1.01, yi, txt, transform=ax.get_yaxis_transform(), ha="left", va="center", fontsize=12)
    ax.set_xscale("log")
    ax.set_xlim(*XLIM_A)
    ax.set_ylim(-0.7, n_a - 0.3)
    ax.set_yticks([])
    ax.spines["left"].set_visible(False)
    ticks = [ZERO_A] + [10.0 ** e for e in range(-7, 1)]
    ax.xaxis.set_major_locator(FixedLocator(ticks))
    ax.set_xticklabels(["0"] + [f"10$^{{{e}}}$" if e else "1" for e in range(-7, 1)])
    ax.xaxis.set_minor_locator(NullLocator())
    ax.xaxis.set_minor_formatter(NullFormatter())
    for xb in (5.0e-8, 5.6e-8):   # axis break between the zero position and the log scale
        ax.plot([xb / 1.06, xb * 1.06], [-0.95, -0.45], color="black", lw=1.6, clip_on=False, zorder=6,
                transform=ax.get_xaxis_transform() if False else ax.transData)
    ax.set_xlabel("Probability that the criterion passes without key information (log scale; exact zeros at '0')")
    ax.text(claim_target * 1.15, n_a - 0.45, f"our standard: ≤ {claim_target:.0e} per claim".replace("e-0", "e-"),
            color=C_OURS, fontsize=12, va="top", ha="left")
    ax.text(bound_key / 1.15, n_a - 0.45, f"rule S bound {bound_key:.0e}".replace("e-0", "e-"),
            color=C_OURS, fontsize=12, va="top", ha="right")
    ax.text(1.01, n_a - 0.45, "verifier (producer)", transform=ax.get_yaxis_transform(), ha="left",
            va="top", fontsize=12, fontstyle="italic", color=fl.PALETTE["grey_2"])
    handles = [Line2D([], [], ls="none", marker="o", ms=9, color=C_THEIR, mec="black", mew=0.6,
                      label="their success criterion, independent verifier (V-F1, V-F1b)"),
               Line2D([], [], ls="none", marker="o", ms=9, mfc="white", mec=C_THEIR, mew=1.8,
                      label="same, producer track (RE-T, RE-L, RE-TEYGU, RE-GEO)"),
               Line2D([], [], ls="none", marker="D", ms=9, color=C_OURS, mec="black", mew=0.6,
                      label="rule S (this paper)"),
               Patch(facecolor=fl.PALETTE["blue_light"], alpha=0.8, label="region of our standard")]
    ax.legend(handles=handles, loc="upper left", bbox_to_anchor=(-0.02, -0.075), ncol=2, fontsize=12)
    fl.panel_label(ax, "(a)", x=-0.62, y=1.0)

    # ---- (b)
    ax = axes[1]
    yb = np.arange(n_b)[::-1].astype(float)
    prev = None
    for yi, (g_, lab, vv, pp, txt, col) in zip(yb, rows_b):
        if prev is not None and g_ != prev:
            ax.axhline(yi + 0.5, color=fl.PALETTE["neutral"], lw=1.1, zorder=0)
        prev = g_
        ax.text(-0.01, yi, f"{g_}: {lab}", transform=ax.get_yaxis_transform(), ha="right", va="center", fontsize=12)
        for (v, kind), off, filled in [(x, 0.12, True) for x in vv] + [(x, -0.12, False) for x in pp]:
            mk = "o" if kind == "ind" else "^"
            if filled:
                ax.plot([v], [yi + off], ls="none", marker=mk, ms=9.5, color=col, mec="black", mew=0.6, zorder=5)
            else:
                ax.plot([v], [yi + off], ls="none", marker=mk, ms=9.5, mfc="white", mec=col, mew=1.8, zorder=4)
        if not vv and not pp:
            ax.text(np.sqrt(XLIM_B[0] * XLIM_B[1]), yi, "—", ha="center", va="center", fontsize=14, color=col)
        rt = txt if txt else (f"p = {frange([v for v, _ in vv])} ({frange([v for v, _ in pp])})" if vv else "")
        if vv and txt and not txt.startswith("p ="):
            rt = f"p = {frange([v for v, _ in vv])} ({frange([v for v, _ in pp])}); {txt}"
        ax.text(1.01, yi, rt, transform=ax.get_yaxis_transform(), ha="left", va="center", fontsize=11.5)
    ax.axvline(pfloor, color=fl.PALETTE["grey_1"], lw=1.2, ls=":", zorder=1)
    ax.text(pfloor * 1.1, n_b - 0.45, f"permutation floor 1/(B+1), B = {round(1 / pfloor) - 1:,}",
            fontsize=11.5, color=fl.PALETTE["grey_2"], va="top")
    ax.set_xscale("log")
    ax.set_xlim(*XLIM_B)
    ax.set_ylim(-0.7, n_b - 0.3)
    ax.set_yticks([])
    ax.spines["left"].set_visible(False)
    ax.xaxis.set_major_locator(FixedLocator([1e-4, 1e-3, 1e-2, 1e-1, 1.0]))
    ax.set_xticklabels(["10$^{-4}$", "10$^{-3}$", "0.01", "0.1", "1"])
    ax.xaxis.set_minor_formatter(NullFormatter())
    ax.set_xlabel("Permutation p-value of the test for key information in the public data (log scale)")
    handles = [Line2D([], [], ls="none", marker="o", ms=9, color=C_THEIR, mec="black", mew=0.6,
                      label="independence test, verifier"),
               Line2D([], [], ls="none", marker="^", ms=9, color=C_THEIR, mec="black", mew=0.6,
                      label="true-key-aligned test, verifier"),
               Line2D([], [], ls="none", marker="o", ms=9, mfc="white", mec=C_THEIR, mew=1.8,
                      label="open: producer track"),
               Line2D([], [], ls="none", marker="o", ms=9, color=C_EMU, mec="black", mew=0.6,
                      label="emulator data")]
    ax.legend(handles=handles, loc="upper left", bbox_to_anchor=(-0.02, -0.2), ncol=4, fontsize=12)
    fl.panel_label(ax, "(b)", x=-0.62, y=1.0)

    fl.add_caveat(fig, "Re-analysis of public data and code of other groups (their code was read as text, never "
                  "executed; we ran nothing on hardware). Null pass rates: our exact computations or Monte Carlo "
                  "under the stated nulls.\nStatements about their work are facts about their published data and "
                  "code; 'not testable' means that the public material cannot show a signal, not that there was none.",
                  y=0.035, x=0.0)
    outs = fl.finalize_figure(fig, PAPER / "figures" / NAME, formats=["png", "pdf"], dpi=300)

    their_unif = {lab: vv[0] for g_, lab, vv, pp, k in rows_a if k == "their" and len(vv) == 1 and 0 < vv[0] < 0.999}
    caption = (
        "Re-evaluation of four public small-key claims (follow-up F1, track F-A; Tippeconnic 5- and 6-bit, Lelli, "
        "TEYGU, geoAlpine/Aoki). (a) Probability that each claim's own success criterion passes on data without key "
        "information (uniform outcomes, outcomes permuted within the observed marginals, a key-randomisation null, or "
        "key-free common-mode copy noise), against our standard of at most "
        f"{claim_target:g} per claim (shaded) and the rule-S per-key bound {bound_key:g} (classes (i)/(ii) only). "
        f"Non-trivial pass rates of their criteria lie between {min(their_unif.values()):.3f} and "
        f"{max(their_unif.values()):.3f}; several criteria pass always. The last row shows that a rule-S-type test "
        f"without a KAT gate also certifies a wrong key under key-free copy noise ({rows_a[-1][2][0]:.3f}, producer "
        f"{rows_a[-1][3][0]:.3f}). (b) Permutation p-values of tests for key information in the public data: none "
        "detects key information on IBM hardware; the ibm_fez run is dependent but not toward the true key; the "
        "Quantinuum H2-1E data are emulator output. Lelli and TEYGU published no shot-level data. Filled markers: "
        "independent verifier (V-F1, V-F1b); open markers: producer track; right column: verifier (producer)."
    )
    ev.update_manifest(NAME, Path(__file__), outs, rec, caption,
                       notes=["Rows and values are read from the evidence; no key of any public experiment is "
                              "printed; TEYGU per-circuit pass rates are shown as an unlabelled set.",
                              "Tippeconnic uniform pass rates here are the F1 re-evaluation values (tie rule as in "
                              "RE-T/V-F1); the v0.2 literature-track value (r7_literature) uses another tie rule."])
    print("wrote", *[str(p) for p in outs])


if __name__ == "__main__":
    main()
