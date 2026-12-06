"""make_results: assemble results.json and out/tables.md from out/*.json (no new computation)."""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402
import decoder as D  # noqa: E402

O = os.path.join(HERE, "out")


def J(name):
    return json.load(open(os.path.join(O, name)))


def fmt(x):
    if x is None:
        return "-"
    if isinstance(x, str):
        return x
    if not np.isfinite(x):
        return "∞"
    if x >= 1e4:
        return f"{x:.2e}".replace("e+0", "e").replace("e+", "e")
    if x >= 100:
        return f"{x:.0f}"
    if x >= 1:
        return f"{x:.3g}"
    return f"{x:.3g}"


s0, s1, s1b, s2, s2b = J("s0_selftest.json"), J("s1_configs_ideal.json"), J("s1b_dynamic_proxies.json"), J("s2_null_calibration.json"), J("s2b_rule_R_recheck.json")
s3R, s3M, s4, s5, s6 = J("s3_n90_visibility_ruleR.json"), J("s3_n90_visibility_ruleM.json"), J("s4_r1_compare.json"), J("s5_swap_kat.json"), J("s6_misspec.json")
s7 = J("s7_dispersion.json")
s8 = J("s8_breakeven_proxy.json")
md = []

# ---------------------------------------------------------------- T1 ideal configs
md.append("### T1 ideal configs\n\n| (m_a,m_b) | KL_min worst..best | worst keys | classes | N90 R (min..max) | N90 M max | N90 known-model max |\n|---|---|---|---|---|---|---|")
t1 = {}
for ma, mb in D.CONFIGS:
    k = f"{ma},{mb}"
    rr = [r for r in s1["rows"] if (r["ma"], r["mb"]) == (ma, mb)]
    st = s1["structure"][k]
    sm = s1["summary"][k]
    t1[k] = dict(kl_min_worst=sm["kl_min_worst"], kl_min_best=sm["kl_min_best"], worst_keys=sm["worst_keys"],
                 aliasing_classes=st["classes"], dark_keys=st["dark_keys"], n90_R_min=sm["n90_w2_min"], n90_R_max=sm["n90_w2_max"],
                 n90_M_max=sm["n90_w2_M_max"], n90_known_model_max=sm["n90_known_max"],
                 marginal_uniform_a=st["tvd_marginal_a_uniform"] < 1e-12, marginal_uniform_b=st["tvd_marginal_b_uniform"] < 1e-12)
    cls = [c for c in st["classes"] if len(c) > 1]
    md.append(f"| ({ma},{mb}) | {max(sm['kl_min_worst'], 0):.4f}..{sm['kl_min_best']:.4f} | {sm['worst_keys']} | {len(st['classes'])}{' alias ' + str(cls) if cls else ''} | "
              f"{fmt(sm['n90_w2_min'])}..{fmt(sm['n90_w2_max'])} | {fmt(sm['n90_w2_M_max'])} | {fmt(sm['n90_known_max'])} |")

# ---------------------------------------------------------------- T2/T3 N90 vs visibility
def n90_table(s3, px, title):
    lams = s3["lams"]
    md.append(f"\n### {title}\n\n| (m_a,m_b) | " + " | ".join(f"λ={l}" for l in lams) + " |\n|---|" + "---|" * len(lams))
    out = {}
    for ma, mb in D.CONFIGS:
        row = []
        for l in lams:
            sm = s3["summary"][f"{px}|{ma},{mb}|{l}"]
            row.append(sm["n90_max"])
            out.setdefault(f"{ma},{mb}", {})[str(l)] = dict(n90_worst=sm["n90_max"], n90_median=sm["n90_median"], worst_key=sm["worst_key"])
        md.append(f"| ({ma},{mb}) | " + " | ".join(fmt(x) for x in row) + " |")
    return out


t2R = n90_table(s3R, "GD", "T2 N90 (worst key) vs GD visibility, rule R")
t2M = n90_table(s3M, "GD", "T2b N90 (worst key) vs GD visibility, rule M")
t3R = n90_table(s3R, "T1", "T3 N90 (worst key) vs T1-proxy visibility, rule R")
# scaling constants N90 * lam^2 at small lam (rule R, GD, worst key), lam = 0.05 and 0.1
md.append("\n### T4 N90·λ² (GD, worst key)\n\n| (m_a,m_b) | R λ=0.1 | R λ=0.05 | M(no floor) λ=0.02 | M(no floor) λ=0.01 |\n|---|---|---|---|---|")
t4 = {}
for ma, mb in D.CONFIGS:
    k = f"{ma},{mb}"
    a = s3R["summary"][f"GD|{k}|0.1"]["n90_max"] * 0.01
    b = s3R["summary"][f"GD|{k}|0.05"]["n90_max"] * 0.0025
    c = s3M["summary"][f"GD|{k}|0.02"]["n90_nofloor_max"] * 4e-4
    d = s3M["summary"][f"GD|{k}|0.01"]["n90_nofloor_max"] * 1e-4
    t4[k] = dict(R_lam0p1=a, R_lam0p05=b, M_nofloor_lam0p02=c, M_nofloor_lam0p01=d)
    md.append(f"| ({ma},{mb}) | {fmt(a)} | {fmt(b)} | {fmt(c)} | {fmt(d)} |")
# oracle-known-lambda reference (rule M file), key 7
md.append("\n### T4b cost of not knowing eta (GD, key 7): N90 oracle-known-λ / W2-M / W2-R\n\n| (m_a,m_b) | λ | oracle | W2-M | W2-R |\n|---|---|---|---|---|")
for ma, mb in [(4, 4), (3, 4), (3, 3)]:
    for l in (1.0, 0.3, 0.1, 0.05):
        rm = [r for r in s3M["rows"] if (r["ma"], r["mb"], r["d"], r["proxy"], r["lam"]) == (ma, mb, 7, "GD", l)][0]
        rr = [r for r in s3R["rows"] if (r["ma"], r["mb"], r["d"], r["proxy"], r["lam"]) == (ma, mb, 7, "GD", l)][0]
        md.append(f"| ({ma},{mb}) | {l} | {fmt(rm.get('n90_oracle_known_lam'))} | {fmt(rm['n90'])} | {fmt(rr['n90'])} |")

# ---------------------------------------------------------------- T5 null calibration
md.append("\n### T5 null calibration (s2 + s2b)\n\n| null group | cases | trials | false cert M | false cert R | pooled P(S≥7) | pooled P(S≥9) | pooled P(S≥12) | K·Φ̄(√2t) t=7/9/12 | K·e^-t t=12 |\n|---|---|---|---|---|---|---|---|---|---|")
t5 = {}
Rrows = {(r["ma"], r["mb"], r["kind"], r["d0"], r["N"]): r for r in s2b["rows"]}
for grp, sel in (("keyless", lambda r: r["d0"] is None), ("keyed_GD", lambda r: r["d0"] is not None and r["kind"].startswith("GD")),
                 ("keyed_T1", lambda r: r["d0"] is not None and r["kind"].startswith("T1")),
                 ("keyed_dyn", lambda r: r["d0"] is not None and r["kind"].startswith("dyn"))):
    rr = [r for r in s2["rows"] if sel(r)]
    K = 10 if grp == "keyless" else 9
    tr = sum(r["trials"] for r in rr)
    fm = sum(r["false_cert"] for r in rr)
    fr = sum(Rrows[(r["ma"], r["mb"], r["kind"], r["d0"], r["N"])]["false_cert_R"] if r["false_cert"] > 0 else 0 for r in rr)
    idx = {t: i for i, t in enumerate(s2["T_GRID"])}
    pooled = {t: sum(r["survival_counts"][idx[t]] for r in rr) / tr for t in (7, 9, 12)}
    an = {t: float(D.chernoff_boundary_tail(t, K)) for t in (7, 9, 12)}
    t5[grp] = dict(cases=len(rr), trials=tr, false_cert_M=fm, false_cert_R=fr, pooled_survival=pooled, analytic_gauss=an,
                   analytic_exp_12=K * math.exp(-12), upper95_R=D.wilson_upper(fr, tr),
                   max_case_rate_M=max(r["false_cert"] / r["trials"] for r in rr))
    md.append(f"| {grp} | {len(rr)} | {tr:.3g} | {fm} | {fr} | {pooled[7]:.2e} | {pooled[9]:.2e} | {pooled[12]:.2e} | "
              f"{an[7]:.1e}/{an[9]:.1e}/{an[12]:.1e} | {K * math.exp(-12):.1e} |")
tot_tr = sum(v["trials"] for v in t5.values())
tot_R = sum(v["false_cert_R"] for v in t5.values())
t5["all"] = dict(trials=tot_tr, false_cert_R=tot_R, upper95_R=D.wilson_upper(tot_R, tot_tr),
                 z_of_M_false_certs=sorted(z for r in s2b["rows"] for z in r["z_of_M_false_certs"]))
md.append(f"\nAll s2 cases: {tot_tr:.4g} trials, rule R false certifications {tot_R} (Wilson 95 % upper {t5['all']['upper95_R']:.1e}); "
          f"z_min of the {len(t5['all']['z_of_M_false_certs'])} rule-M false certifications: {[round(z, 2) for z in t5['all']['z_of_M_false_certs']]}")
# reduced-threshold check
red = {}
for grp in ("keyless", "keyed_GD", "keyed_T1"):
    a = s2["aggregate"][grp]
    red[grp] = dict(rate_at_tau_1e3_max_case=a["reduced_1e3"]["max_rate"], rate_at_tau_1e4_max_case=a["reduced_1e4"]["max_rate"],
                    total_1e3=a["reduced_1e3"]["total"], total_1e4=a["reduced_1e4"]["total"])
t5["reduced_threshold_check"] = red

# ---------------------------------------------------------------- T6 misspecification
md.append("\n### T6 misspecification (s6): semi-analytic max_N P(false cert)\n\n| source | n | wrong limit decision | max wrong drift (nats/shot) | rule R max | #>1e-6 R | rule M max | #>1e-6 M | no-floor max | margin ratio to GD (min / 1 % / median) |\n|---|---|---|---|---|---|---|---|---|---|")
t6 = {}
for grp in ("dyn", "T1", "R1"):
    sm = s6["summary"][grp]
    t6[grp] = sm
    q = sm["ratio_to_gd_quantiles"]
    md.append(f"| {grp} | {sm['n']} | {sm['n_wrong_limit']} | {sm['max_wrong_drift']:.2e} | {sm['max_cert_R']:.1e} | {sm['n_cert_R_gt_1e6']} | "
              f"{sm['max_cert_floor']:.1e} | {sm['n_cert_floor_gt_1e6']} | {sm['max_cert_nofloor']:.2g} | {q[0]:.3f} / {q[1]:.3f} / {q[3]:.3f} |")
mc_tot = dict(trials=sum(m["trials"] for m in s6["mc"]), false_R=sum(m["false_cert_R"] for m in s6["mc"]),
              false_M=sum(m["false_cert_floor"] for m in s6["mc"]), false_nofloor=sum(m["false_cert_nofloor"] for m in s6["mc"]))
t6["mc_dangerous_cases"] = mc_tot
md.append(f"\nMonte Carlo on the 6 most dangerous proxies x 7 shot counts (1e3..1e7): {mc_tot['trials']} trials, false certifications "
          f"R {mc_tot['false_R']}, M {mc_tot['false_M']}, no floor {mc_tot['false_nofloor']}.")
md.append("\n### T6b margin ratio (actual / GD-equivalent) by eta* (dyn + R1)\n\n| eta* bin | n | min ratio | median ratio | max bias (nats/shot) |\n|---|---|---|---|---|")
for b in s6["summary"]["bias_by_eta"]:
    md.append(f"| [{b['eta_lo']}, {b['eta_hi']}) | {b['n']} | {b['min_ratio']:.3f} | {b['median_ratio']:.3f} | {b['max_bias']:.2e} |")

# ---------------------------------------------------------------- T7 R1 comparison
sm = s4["summary"]
md.append("\n### T7 R1 data (96 gate-level distributions, d*=7, (4,4)), 8,192 shots x 2,000 trials\n\n| decoder | blind? | false cert min..max | total false | P_cert max | P_ML range | uniform data false cert |\n|---|---|---|---|---|---|---|")
for dec, bl in (("R1_ideal", "yes (η=1)"), ("R1_eta_oracle", "no (η from true key)"), ("R1_eta_x4", "no (η×4)"), ("W2_M", "yes"), ("W2_R", "yes")):
    x = sm[dec]
    md.append(f"| {dec} | {bl} | {x['false_cert_min']:.4f}..{x['false_cert_max']:.4f} | {x['total_false_cert']} | {x['p_cert_max']:.4f} | "
              f"{x['p_ml_min']:.3f}..{x['p_ml_max']:.3f} | {x['uniform']['p_false_cert']:.4f} |")
md.append("\n| shots (500 trials x 96) | W2_R false / max P_cert | W2_M | W2_M no floor | R1_ideal | R1_eta×4 |\n|---|---|---|---|---|---|")
for N, v in sm["big_N"].items():
    md.append(f"| {int(N):.0e} | {v['W2_R']['total_false_cert']} / {v['W2_R']['max_p_cert']} | {v['W2_M']['total_false_cert']} / {v['W2_M']['max_p_cert']} | "
              f"{v['W2_M_nofloor']['total_false_cert']} / {v['W2_M_nofloor']['max_p_cert']} | {v['R1_ideal']['total_false_cert']} / {v['R1_ideal']['max_p_cert']} | "
              f"{v['R1_eta_x4']['total_false_cert']} / {v['R1_eta_x4']['max_p_cert']} |")

# ---------------------------------------------------------------- T8 swap
md.append("\n### T8 a/b swap\n")
sw = s5["S1_compile_swap_noisy"]
md.append("| (m_a,m_b) | d -> d^-1 | gate noise | TVD(swapped circuit, unswapped circuit of d^-1) | shots | P(certify d^-1) |\n|---|---|---|---|---|---|")
for r in sw:
    md.append(f"| ({r['ma']},{r['mb']}) | {r['d']} -> {r['dinv']} | {r['variant']} | {r['tvd_swapped_vs_unswapped_dinv_circuit']:.1e} | {r['shots']} | {r['p_certify_dinv']:.3f} |")
md.append("\n| (m_a,m_b) | λ | d | strict records_to_uv | stuck-bit P(1) correct / swapped | shots to flag at 1e-6 | decode after dropping bits (any cert) |\n|---|---|---|---|---|---|---|")
for r in s5["S2_record_transposition"]:
    if r["ma"] != r["mb"]:
        md.append(f"| ({r['ma']},{r['mb']}) | {r['lam']} | {r['d']} | {'rejected' if r['strict'].startswith('rejected') else 'accepted'} | "
                  f"{r['p_topbit_one_correct']:.3f} / {r['p_topbit_one_swapped']:.3f} | {r['shots_to_detect_stuck_bit_at_1e-6']} | {r['dropped_bits_decode_10000']['p_any_cert']} |")
    elif r["lam"] == 1.0:
        md.append(f"| ({r['ma']},{r['mb']}) | {r['lam']} | {r['d']} | {'rejected' if r['strict'].startswith('rejected') else 'accepted'} | TVD to P_d^-1 = {r['tvd_to_P_dinv_gd']:.1e} | ∞ (indistinguishable) | - |")

# ---------------------------------------------------------------- T9 KAT
md.append("\n### T9 KAT (rule R)\n\n| (m_a,m_b) | KAT key k (k^-1) | source | eta* | N90 | N99 | P(pass, no swap) | P(flag, swap) | swap passes | QPU s (N99) |\n|---|---|---|---|---|---|---|---|---|---|")
for r in s5["KAT"]:
    src = r["source"]
    s_ = f"GD λ={src[1]}" if src[0] == "GD" else f"dyn {src[1][0]} CZ/stage {src[1][1]}"
    md.append(f"| ({r['ma']},{r['mb']}) | {r['kat_key']} ({r['kat_key_inverse']}) | {s_} | {r['eta_star']:.3f} | {fmt(r['n90'])} | {fmt(r['n99'])} | "
              f"{r.get('p_pass_no_swap', float('nan')):.3f} | {r.get('p_flag_swap', float('nan')):.3f} | {r.get('swap_false_pass_count', '-')} | {r.get('qpu_seconds_kat', float('nan')):.2f} |")

# ---------------------------------------------------------------- T10 dyn N90 vs CZ
md.append("\n### T10 N90 (rule R, worst key) vs CZ per stage, semi-exact dynamic proxy ('local' gate noise)\n\n| setting | (m_a,m_b) | 10 | 20 | 40 | 80 | stages |\n|---|---|---|---|---|---|---|")
t10 = {}
for st in ("K-median", "K-good"):
    for cfg in ("4,4", "3,4", "4,3", "3,3", "2,3", "3,2"):
        vals = [s6["n90_vs_cz"][f"{cfg}|{cz}|local|{st}"]["n90_worst"] for cz in (10, 20, 40, 80)]
        etas = [s6["n90_vs_cz"][f"{cfg}|{cz}|local|{st}"]["eta_star_median"] for cz in (10, 20, 40, 80)]
        t10[f"{st}|{cfg}"] = dict(n90_worst={str(cz): v for cz, v in zip((10, 20, 40, 80), vals)}, eta_star_median={str(cz): e for cz, e in zip((10, 20, 40, 80), etas)})
        ma, mb = map(int, cfg.split(","))
        md.append(f"| {st} | ({cfg}) | " + " | ".join(f"{fmt(v)} (η*{e:.2f})" for v, e in zip(vals, etas)) + f" | {ma + mb} |")

md.append("\n### T11 dispersion phi = Var[X]/(2E[X]) (true key vs runner-up, population)\n\n| source | n | phi min | median | q99 | max | wrong limit (phi<0) |\n|---|---|---|---|---|---|---|")
for src in ("GD", "T1", "dyn", "R1"):
    x = s7["summary"][src]
    md.append(f"| {src} | {x['n']} | {x['phi_min']:.2f} | {x['phi_median']:.2f} | {x['phi_q99']:.2f} | {x['phi_max']:.3g} | {x['n_negative']} |")
kp = s7["kat_phi_hat"]
md.append(f"\nKAT estimate phi_hat at N99 (GD/dyn proxies, (3,3),(3,4),(4,4)): median {min(k['phi_hat_median'] for k in kp):.2f}..{max(k['phi_hat_median'] for k in kp):.2f}, "
          f"10-90 % band within {min(k['phi_hat_q10'] for k in kp):.2f}..{max(k['phi_hat_q90'] for k in kp):.2f}")
md.append("\n### T12 preliminary break-even on the dynamic proxy (rule R, worst of the lowest-KL keys)\n\n| config | setting | CZ/stage | total CZ | eta* min | N90 | duration us |\n|---|---|---|---|---|---|---|")
for k, v in s8["summary"].items():
    cfg, st, cz = k.split("|")
    md.append(f"| ({cfg}) | {st} | {cz} | {v['total_cz']} | {v['eta_star_min']:.3f} | {fmt(v['n90_worst'])} | {v['duration_us']:.0f} |")
open(os.path.join(O, "tables.md"), "w").write("\n".join(md) + "\n")

res = dict(
    track="R6/W2 decoder, certification rule, phase-register configuration study", date="2026-12-07",
    decoder=dict(model="P_eta(u,v|d) = eta P(u,v|d) + (1-eta) B, B = outer(empirical marginals), eta profiled per candidate",
                 tau=D.TAU, g_min=D.G_MIN, z_v=D.Z_V, default_rule="R",
                 rule_R="gap >= max(TAU, G_MIN N) and min_e z_e >= Z_V (Vuong-type, empirical sd of per-shot log ratio)",
                 rule_M="gap >= max(TAU, G_MIN N)", library="decoder.py (API.md)", selftest_all_pass=s0["all_pass"]),
    ideal_configs=t1, n90_vs_visibility=dict(GD_rule_R=t2R, GD_rule_M=t2M, T1_rule_R=t3R, n90_lam2=t4),
    null_calibration=t5, misspecification=t6, r1_comparison=dict(summary=sm), swap=dict(S1=sw, S2=s5["S2_record_transposition"]),
    kat=dict(keys=s5["kat_keys"], rows=s5["KAT"], phi_hat=s7["kat_phi_hat"]), n90_vs_cz_dyn_proxy=t10,
    dispersion=dict(summary=s7["summary"], dyn_by_eta=s7["dyn_by_eta"]),
    breakeven_proxy=s8["summary"],
    dynamic_proxy_inconsistent=s1b["inconsistent"],
    evidence_labels=dict(executed="Monte Carlo / exact simulation in this directory", proved="analytic identities verified numerically",
                         estimate="CLT/asymptotic", assumption="noise numbers SPEC section 6"),
)
json.dump(res, open(os.path.join(HERE, "results.json"), "w"), indent=1, default=float)
print("\n".join(md))
