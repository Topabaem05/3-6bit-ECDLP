"""s9_results.py -- collect kf_gap / stress outputs into results.json and markdown tables (out/tables.md).

Reads only this track's out/ files (aggregated, key-ordered; no file IDs) plus sha256 of the frozen inputs.
Run: /Users/topamini/code/양자연구/.venv/bin/python -I -B s9_results.py
"""
import glob
import json
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import stresslib as S  # noqa: E402

MAIN = [s["variant"] for s in S.family_specs()]


def grid_class(setting, variant, eps):
    """analytic class of a grid cell from the exact laws (no sampling)."""
    nl = S.NoisyLaws(S.spec_by_variant(variant), eps, setting)
    fm = {d: S.margin_profile(nl.law("target", d), d) for d in S.KEYS}
    if any(fm[k]["fmax"] != k for k in S.KAT_KEYS):
        return "KAT_FMAX_LOST", 1e-14
    if all(fm[d]["fmax"] == d for d in S.KEYS):
        return "CLASS_II_ALL", 9e-6
    return "DANGER", None


def load_s3():
    out = {}
    for fn in sorted(glob.glob(os.path.join(S.OUT, "s3", "*.json"))):
        r = S.loadj(fn)
        out.setdefault(r["tag"], {}).setdefault(r["setting"], {}).setdefault(r["variant"], {})[S.eps_tag(r["eps"])] = r
    return out


def fmt(x, nd=3):
    if x is None:
        return "-"
    if isinstance(x, float):
        if x == 0:
            return "0"
        if abs(x) < 1e-3 or abs(x) >= 1e4:
            return f"{x:.2e}"
        return f"{x:.{nd}f}"
    return str(x)


def _s7_summary():
    p = os.path.join(S.OUT, "s7_markov.json")
    if not os.path.exists(p):
        return None
    r = S.loadj(p)

    def phys(v):
        last = v.split("_")[-1]
        return not (last.startswith("mul") and last != "mul2")
    cells = r["cells"]
    ph = [c for c in cells if phys(c["variant"])]
    nm = [c for c in cells if not c["variant"].endswith("mul10")]
    le = [c for c in cells if c["eps"] <= 0.2 + 1e-12]
    pick = lambda xs, k: max(xs, key=lambda c: c[k]) if xs else None  # noqa: E731
    gcount = {}
    for g in r.get("grid_cells", []):
        gcount.setdefault(g["setting"], {}).setdefault(g["analytic_class"], 0)
        gcount[g["setting"]][g["analytic_class"]] += 1
    return dict(n_cells=len(cells), cells_upper_above_1e6=r["cells_upper_above_1e6"],
                grid_max_upper=r.get("grid_max_upper"), grid_class_counts=gcount,
                grid_cells=r.get("grid_cells"),
                max_upper_eps_le_0p2=pick(le, "upper_combined"), max_point_eps_le_0p2=pick(le, "point_estimate"),
                max_upper_physical_maps=pick(ph, "upper_combined"), max_point_physical_maps=pick(ph, "point_estimate"),
                max_upper_without_mul10=pick(nm, "upper_combined"),
                physical_maps="id, neg, rev (task list) and bit-wiring copies mul2 (cb[i] <- ca[i-1]), shr1, rot1, rotr1; "
                              "all N2 / N3 variants; N4 with these maps")


def main():
    s1 = S.loadj(os.path.join(S.OUT, "s1_exact_laws.json"))
    s2 = S.loadj(os.path.join(S.OUT, "s2_margins.json"))
    s3 = load_s3()
    s4p = os.path.join(S.OUT, "s4_factorized.json")
    s4 = S.loadj(s4p) if os.path.exists(s4p) else None
    s4w = S.loadj(os.path.join(S.OUT, "s4_windows.json"))
    s4b = os.path.join(S.OUT, "s4_factorized_top.json")
    s4top = S.loadj(s4b) if os.path.exists(s4b) else None
    camp_sha = open(os.path.join(S.W11, "campaign_v4.sha256")).read().split()[0]
    inputs = {
        "campaign_v4.json": camp_sha,
        "w8_hdirect/out/laws_dmsim.npz": S.sha256_file(os.path.join(S.W8, "out", "laws_dmsim.npz")),
        "w11_campaign_v4/out/cal_laws_x4.npz": S.sha256_file(os.path.join(S.W11, "out", "cal_laws_x4.npz")),
        "w9_rules3/rule_s_v3.py": S.sha256_file(os.path.join(S.R6, "w9_rules3", "rule_s_v3.py")),
        "w9_rules3/prereg_rule_s_v3.json": S.sha256_file(os.path.join(S.R6, "w9_rules3", "prereg_rule_s_v3.json")),
        "w11_campaign_v4/w11sim.py": S.sha256_file(os.path.join(S.W11, "w11sim.py")),
        "r1_qasm_audit/dmsim.py": S.sha256_file(os.path.join(S.R1, "dmsim.py")),
    }
    # ---------------------------------------------------------------- margins summary (main variants + scan extremes)
    msum = {}
    for st, rs in s2["settings"].items():
        msum[st] = {}
        for v, r in rs["variants"].items():
            t = r["thresholds"]
            msum[st][v] = dict(first_wrong_fmax=t["eps_first_wrong_fmax"], kat_fmax_lost=t["eps_first_kat_fmax_lost"],
                               kat_not_certifiable=t["eps_first_kat_not_certifiable"],
                               danger_interval=t["danger_interval"],
                               per_target_eps_flip_key_order=t["per_target_eps_flip"],
                               per_target_flip_key_key_order=t["per_target_flip_key"],
                               kf_n_mi_on_grid=t["kf_n_mi_at"])
    # ---------------------------------------------------------------- grid
    grid = {}
    md = []
    for tag in ("grid",):
        for st in s3.get(tag, {}):
            grid[st] = {}
            md.append(f"\n#### {st} (N_T = 8,192, 표 안 숫자는 횟수)\n")
            md.append("| 변형 | ε | 실행 | 심판에 간 거짓 인증 | 95% Wilson 상한 | 해석 분류 | B 실행 | 반사실 원시 거짓(B) | KAT_A | KF_A | REP_B | KF_B | 카나리아 | KF 없으면 FC | KAT·복제 없으면 FC |")
            md.append("|:--|--:|--:|--:|--:|:--|--:|--:|--:|--:|--:|--:|--:|--:|--:|")
            for v in [x for x in MAIN if x in s3[tag][st]] + [x for x in s3[tag][st] if x not in MAIN]:
                grid[st][v] = {}
                for et in sorted(s3[tag][st][v], key=float):
                    r = s3[tag][st][v][et]
                    e = float(et)
                    cls, ab = grid_class(st, v, e) if "_targets_only" not in v else ("CONTROL", None)
                    row = dict(T=r["T"], fc_reported=r["fc_reported"], p_fc_reported=r["p_fc_reported"],
                               wilson95=r["wilson95_fc_reported"], cp_upper95_one_sided=r["upper95_one_sided_cp"],
                               analytic_class=cls, analytic_bound=ab, run_b=r["run_b"],
                               raw_false_cf=r["raw_false_cf"], defence_fires=r["defence_fires"],
                               defence_fires_given_raw_false=r["defence_fires_given_raw_false"],
                               sole_blocker_given_raw_false=r["sole_blocker_given_raw_false"],
                               fc_if_kf_gate_removed=r["fc_if_kf_gate_removed"],
                               fc_if_kat_gate_and_replicas_removed=r["fc_if_kat_gate_and_replicas_removed"],
                               fc_if_only_canary_and_order_guard=r["fc_if_only_canary_and_order_guard"],
                               kf_A=r["kf_A"], kat_verdict_counts_A=r["kat_verdict_counts_A"],
                               kat_verdict_counts_B=r["kat_verdict_counts_B"], gate_stop_reasons=r["gate_stop_reasons"],
                               wrong_key_hist_cf=r["wrong_key_hist_cf"], per_key_false_cf=r["per_key_false_cf"],
                               success=r["success"])
                    grid[st][v][et] = row
                    f = r["defence_fires"]
                    md.append(f"| {v} | {e:g} | {r['T']} | {r['fc_reported']} | {fmt(r['wilson95_fc_reported'][1])} | "
                              f"{cls} | {r['run_b']} | {r['raw_false_cf']} | {f['KAT_A']} | {f['KF_A']} | {f['REP_B']} | "
                              f"{f['KF_B']} | {f['CAN_A'] + f['CAN_B']} | {r['fc_if_kf_gate_removed']} | "
                              f"{r['fc_if_kat_gate_and_replicas_removed']} |")
    extra = {t: s3[t] for t in s3 if t != "grid"}
    extra_rows = []
    for t, dd in extra.items():
        for st in dd:
            for v in dd[st]:
                for et, r in sorted(dd[st][v].items(), key=lambda kv: float(kv[0])):
                    extra_rows.append(dict(tag=t, setting=st, variant=v, eps=float(et), T=r["T"],
                                           fc_reported=r["fc_reported"], wilson95=r["wilson95_fc_reported"],
                                           p_fc_reported=r["p_fc_reported"], run_b=r["run_b"],
                                           raw_false_cf=r["raw_false_cf"], defence_fires=r["defence_fires"],
                                           fc_if_kf_gate_removed=r["fc_if_kf_gate_removed"],
                                           fc_if_kat_gate_and_replicas_removed=r["fc_if_kat_gate_and_replicas_removed"],
                                           kat_verdict_counts_A=r["kat_verdict_counts_A"], kf_A=r["kf_A"],
                                           wrong_key_hist_cf=r["wrong_key_hist_cf"],
                                           per_key_false_reported=r["per_key_false_reported"]))
    # ---------------------------------------------------------------- factorised worst cases
    worst = None
    md4 = []
    if s4:
        cells = s4["cells"]
        cells_sorted = sorted(cells, key=lambda c: -c["point_estimate"])
        worst = dict(by_point_estimate=cells_sorted[:15],
                     n_cells=len(cells), n_point_positive=sum(c["point_estimate"] > 0 for c in cells),
                     n_upper_above_1e6=sum(c["best_upper_bound"] > 1e-6 for c in cells),
                     max_upper_physical_maps=max((c["best_upper_bound"] for c in cells
                                                  if not c["variant"].split("_")[-1].startswith("mul")), default=None),
                     cells_in_grid_range=[c for c in cells if c["eps"] <= 0.2 + 1e-12])
        md4.append("| 설정 | 변형 | ε | P(KAT2 PASS) | P(KAT3 PASS) | P(KF 경보 없음) | P(틀린 인증 ≥1) | 점추정 P(FC) | 95% 상한 | 틀린 f-최대 표적→키 |")
        md4.append("|:--|:--|--:|--:|--:|--:|--:|--:|--:|:--|")
        for c in cells_sorted[:25]:
            an = c["analytic"]
            tk = ", ".join(f"{d}→{k}" for d, k in zip(an["wrong_fmax_targets"], an["wrong_fmax_keys"]))
            md4.append(f"| {c['setting']} | {c['variant']} | {c['eps']:g} | {fmt(c['p_pass_kat2'])} | {fmt(c['p_pass_kat3'])} | "
                       f"{fmt(c['p_kf_no_alarm'])} | {fmt(c['q_any_false_point'])} | {fmt(c['point_estimate'])} | "
                       f"{fmt(c['best_upper_bound'])} | {tk} |")
    # ---------------------------------------------------------------- s1b fine exact grid, s6 KF power, grid classes
    s1b = S.loadj(os.path.join(S.OUT, "s1b_exact_fine.json"))
    s1b_sum = {f: {st: {k: v[k] for k in ("first_wrong", "first_kat_lost", "danger_interval", "max_score",
                                          "argmax_eps")} for st, v in d.items()} for f, d in s1b["results"].items()}
    s6 = S.loadj(os.path.join(S.OUT, "s6_kf_power.json"))["results"]
    s6_sum = {st: {v: {et: dict(kf_n1_G=r["kf"]["n1_G"], kf_n1_MI=r["kf"]["n1_MI"],
                                kf_d0_keys=[c["d0_key"] for c in r["kf"]["components"].values()],
                                target_n1_G_min=r["target_n1_G_min"]) for et, r in dd.items()}
                   for v, dd in s6[st].items()} for st in s6}
    cls_count = {st: {} for st in grid}
    for st in grid:
        for v in grid[st]:
            for et, row in grid[st][v].items():
                cls_count[st][row["analytic_class"]] = cls_count[st].get(row["analytic_class"], 0) + 1
    physical = {"id", "neg", "rev", "mul2", "shr1", "rot1", "rotr1"}

    def is_physical(variant):
        last = variant.split("_")[-1]
        return not (last.startswith("mul") and last != "mul2")
    if worst is not None:
        cells = s4["cells"]
        phys = [c for c in cells if is_physical(c["variant"])]
        worst["physical_maps"] = sorted(physical)
        worst["max_point_physical"] = max(phys, key=lambda c: c["point_estimate"]) if phys else None
        worst["max_upper_physical"] = max(phys, key=lambda c: c["best_upper_bound"]) if phys else None
        gr = [c for c in cells if c["eps"] <= 0.2 + 1e-12]
        worst["max_point_eps_le_0p2"] = max(gr, key=lambda c: c["point_estimate"]) if gr else None
        worst["max_upper_eps_le_0p2"] = max(gr, key=lambda c: c["best_upper_bound"]) if gr else None
        worst["cells_point_above_1e6"] = [dict(setting=c["setting"], variant=c["variant"], eps=c["eps"],
                                               point=c["point_estimate"], upper=c["best_upper_bound"])
                                          for c in cells if c["point_estimate"] > 1e-6]
        worst.pop("cells_in_grid_range", None)
    res = dict(
        track="kf_gap/stress (R6 M4H campaign v4, r = 11 H-direct)", date="2026-12-07", simulation_only=True,
        inputs_sha256=inputs, eps_grid=S.EPS_GRID, N_T=S.N_T,
        s1_exact_laws=dict(validation=s1["validation_eps0_max_abs_diff_vs_frozen_v4_laws"],
                           affine_check=s1["affine_in_eps_check_max_abs"], settings=s1["settings"], eps=s1["eps"]),
        margins=msum, margins_exact_fine=s1b_sum, kf_power_population=s6_sum, grid_analytic_class_counts=cls_count,
        danger_windows=s4w, grid=grid, extra_runs=extra_rows, factorised=worst,
        factorised_top=s4top,
        markov_combined=_s7_summary(),
        note="per-key lists in KEY order 1..10; no file IDs; counts are campaigns (trials)")
    S.dumpj(res, os.path.join(HERE, "results.json"))
    with open(os.path.join(S.OUT, "tables.md"), "w") as fh:
        fh.write("\n".join(md) + "\n\n### factorised\n\n" + "\n".join(md4) + "\n")
    print("wrote results.json and out/tables.md;", sum(len(v) for st in grid.values() for v in st.values()), "grid cells")


if __name__ == "__main__":
    main()
