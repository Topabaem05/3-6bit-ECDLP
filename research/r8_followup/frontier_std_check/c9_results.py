"""c9_results.py -- assemble the independent check: per-design verdicts from the checker's own outputs (c0-c4), and
the comparison with the producer's headline numbers (frontier_std/out/t5_feasibility.json and RESULTS.md, read only
for comparison).  Output: results.json, out/c9_tables.md
"""
import hashlib
import json
import math
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ck_lib as CL  # noqa: E402
import c4_budget as B4  # noqa: E402

J = lambda n: json.load(open(os.path.join(CL.OUT, n)))  # noqa: E731
c0, c1b, c2, c3, c4 = J("c0_selftest.json"), J("c1b_compare_laws.json"), J("c2_margins.json"), J("c3_power.json"), J("c4_budget.json")
idx = J("c1_index.json")
PROD = json.load(open("/Users/topamini/code/양자연구/research/r8_followup/frontier_std/out/t5_feasibility.json"))
prod_rows = {r["name"]: r for r in PROD["rows"]}


def pts(design, f, tag="main"):
    return sorted([v for v in c3.values() if v["design"] == design and abs(v["factor"] - f) < 1e-9 and v["tag"] == tag],
                  key=lambda v: (v["N"], v["T"]))


def best(design, f, N):
    c = [v for v in c3.values() if v["design"] == design and abs(v["factor"] - f) < 1e-9 and v["N"] == N]
    return max(c, key=lambda v: v["T"]) if c else None


def length_of(r, m, B):
    for info in idx.values():
        if info["r"] == r and info["m"] == m and info["B"] == B and info["setting"] == "K-median" and info["factor"] == 1.0:
            return info["dur_us_mean_keys"] * B4.REAL_OVER_PROXY
    return None


rows = {}
for dkey, d in sorted(c2["designs"].items()):
    r, m, st, B = d["r"], d["m"], d["setting"], d["B"]
    fx = d["factors"]
    lb = length_of(r, m, B)
    cs = 10.0 / 8.0 if m == 5 else 1.0
    nmax = B4.h4_max_N(r, m, lb, cs)
    row = dict(r=r, m=m, setting=st, B=B, N_max_H4=nmax, len_base_us=lb,
               min_margin={k: v["min_margin"] for k, v in fx.items()}, min_margin_key={k: v["min_margin_key"] for k, v in fx.items()},
               n_negative={k: v["n_negative"] for k, v in fx.items()},
               min_growth={k: v["min_growth"] for k, v in fx.items()}, min_growth_key={k: v["min_growth_key"] for k, v in fx.items()},
               kf_max_pair_margin_x1=fx["x1"]["kf_max_pair_margin"], kf_MI_x1=fx["x1"]["kf_MI"])
    margins_ok = all(fx[k]["n_negative"] == 0 for k in ("x1", "x1.5") if k in fx)
    if "x1.5" not in fx:
        row["verdict"] = "not evaluated at x1.5 (B_cons x1 only)"
        rows[dkey] = row
        continue
    g15 = fx["x1.5"]["min_growth"]
    p15 = pts(dkey, 1.5)
    row["mc_x1.5"] = {str(v["N"]): round(v["P_success"], 4) for v in p15}
    row["mc_x1"] = {str(v["N"]): round(v["P_success"], 4) for v in pts(dkey, 1.0)}
    row["mc_x2"] = {str(v["N"]): v["P_success"] for v in pts(dkey, 2.0)}
    row["false_cert_all_points"] = int(sum(v["false_cert"] for v in c3.values() if v["design"] == dkey))
    if g15 <= 0:
        row["verdict"] = "infeasible: x1.5 weakest pair test has non-positive expected growth on the registered theta grid"
    else:
        ok = [v for v in p15 if v["P_success"] >= 0.9]
        Nsel = min(v["N"] for v in ok) if ok else None
        below = best(dkey, 1.5, Nsel - 1024) if Nsel else None
        at_lim = best(dkey, 1.5, nmax)
        if Nsel is not None and Nsel <= nmax:
            p1 = best(dkey, 1.0, Nsel)
            bud = B4.budget(r, m, Nsel, lb, cs)
            row.update(N_sel=Nsel, N_sel_minimal_checked=bool(below is not None and below["P_success"] < 0.9),
                       P_x15_at_N=best(dkey, 1.5, Nsel)["P_success"], P_x15_below=(below["P_success"] if below else None),
                       P_x1_at_N=(p1["P_success"] if p1 else None), budget_P=bud["P"], budget_S=bud["S"], budget_v41=bud["v41"],
                       base_total=bud["base_total"], pess_total=bud["pess_total"])
            h4 = bud["P"]["H4"] and margins_ok and (p1 is not None and p1["P_success"] >= 0.99) and row["false_cert_all_points"] == 0
            row["feasible_H4"] = bool(h4)
            row["feasible_cstar_1p5"] = bool(h4 and bud["P"]["binding_c_star_ms"] >= 1.5)
            row["verdict"] = ("feasible (H4)" if h4 else "infeasible") + ("; c* >= 1.5 ms" if row["feasible_cstar_1p5"] else "; c* < 1.5 ms")
        elif at_lim is not None and at_lim["P_success"] < 0.9:
            row["verdict"] = f"infeasible: P(success | x1.5) = {at_lim['P_success']:.3g} < 0.9 at the H4 limit N = {nmax}"
            if Nsel:
                row["N_needed_upper"] = Nsel
        else:
            row["verdict"] = "undetermined (no MC point at the H4 limit)"
    rows[dkey] = row

# ---------------------------------------------------------------- per (r, setting) verdict at B_opt
BOPT = {11: 66.0, 13: 80.5, 17: 201.0, 19: 316.25, 23: 353.6}
summary = {}
for r in (13, 17, 19, 23):
    for st in ("K-median", "K-good"):
        cand = {k: v for k, v in rows.items() if v["r"] == r and v["setting"] == st and v["B"] == BOPT[r]}
        summary[f"r{r}|{st}"] = dict(feasible_H4=any(v.get("feasible_H4", False) for v in cand.values()),
                                     feasible_cstar_1p5=any(v.get("feasible_cstar_1p5", False) for v in cand.values()),
                                     layouts={k: v["verdict"] for k, v in cand.items()})
maxr = {}
for st in ("K-median", "K-good"):
    maxr[st] = dict(H4=max([11] + [r for r in (13, 17, 19, 23) if summary[f"r{r}|{st}"]["feasible_H4"]]),
                    cstar_1p5=max([11] + [r for r in (13, 17, 19, 23) if summary[f"r{r}|{st}"]["feasible_cstar_1p5"]]))
# B_cons r = 13
bcons13 = {k: v["verdict"] for k, v in rows.items() if v["r"] == 13 and v["B"] == 243.0}

# ---------------------------------------------------------------- r = 11 anchor
anc = dict(margins=c2["r11_delivered"], mc={k: v for k, v in c3.items() if v["design"] == "r11_delivered"},
           budget_N8192=c4["anchor"]["r11_N8192"], budget_N6144=c4["anchor"]["r11_N6144"])

out = dict(
    track="frontier_std_check (independent checker of TRACK F-B frontier_std)",
    date="2026-12-08",
    simulation_only=True,
    implementation=dict(
        rule="rule_g.py (own generalisation of rule_s_v3 with the D0 tie rule, alpha1 = 9e-7/(r-2), alpha2 = 1e-7)",
        rule_r11_equal_rule_s_v3=c0["r11_all_equal"], r11_cases=c0["r11_vs_rule_s_v3"], kfg_max_abs_diff=c0["kfg_max_abs_diff"],
        cross_impl=c0["cross_impl"], noiseless=c0["noiseless"], curve_tables_equal_fc_lib=c0["curve_tables_equal_fc_lib"],
        laws="upstream FR-C fc_sim.py (not the producer's fs_sim.py); own KF proxy and curve tables",
        laws_vs_producer_max_abs=max(v["max_abs"] for v in c1b.values() if isinstance(v, dict)),
        laws_vs_producer_n_files=len([v for v in c1b.values() if isinstance(v, dict)])),
    designs=rows, summary=summary, max_certifiable_r=maxr, r13_B_cons=bcons13, anchor_r11=anc,
    budget=dict(h4_max=c4["h4_max"], selected=c4["designs"], canary_log10_bound=c4["canary_log10_bound"],
                order_guard_flags=c4.get("order_guard_flags")),
    mc_total_false_cert=int(sum(v["false_cert"] for v in c3.values())),
    mc_total_target_tables=int(sum(v["T"] * (len(v["p_key"])) for v in c3.values())),
    mc_kf_tables=int(sum(v["kf"]["T"] for v in c3.values())),
    mc_kf_alarms=dict(cert=int(sum(v["kf"]["cert"] for v in c3.values())), indep=int(sum(v["kf"]["indep_reject"] for v in c3.values())),
                      kfg=int(sum(v["kf"]["kfg_alarm"] for v in c3.values()))),
)
files = {}
for root, _, fs in os.walk(HERE):
    if "/out/laws" in root or "__pycache__" in root:
        continue
    for f in fs:
        if f.endswith((".py", ".json", ".md")) and f != "results.json":
            p = os.path.join(root, f)
            files[os.path.relpath(p, HERE)] = hashlib.sha256(open(p, "rb").read()).hexdigest()
out["files_sha256"] = files
json.dump(out, open(os.path.join(HERE, "results.json"), "w"), indent=1, default=float)
print(json.dumps(dict(summary=summary, max_certifiable_r=maxr, r13_B_cons=bcons13), indent=1))
for k, v in rows.items():
    print(k, v["verdict"], {kk: v.get(kk) for kk in ("N_sel", "P_x15_at_N", "P_x15_below", "P_x1_at_N", "N_max_H4")})

# ---------------------------------------------------------------- markdown tables (out/c9_tables.md)
pm = {r["name"]: r for r in PROD["rows"]}
L = ["## 표 A. 모든 키의 클래스 (ii) 여유 (검증자 / 생산자)", "",
     "| 설계 | ×1 | ×1.5 | ×2 | 음수 키 수 ×1/×1.5/×2 | 최약 쌍 성장률 ×1.5 (키) | KF 최대 쌍 여유 ×1 |", "|:--|:--|:--|:--|:--|:--|--:|"]


def fm(x):
    return "–" if x is None else (f"{x:.3g}")


for k, v in rows.items():
    p = pm.get(k, {})
    pmm = p.get("min_margin", {}) or {}
    pk = p.get("argmin_margin_key", {}) or {}
    cells = []
    for f in ("x1", "x1.5", "x2"):
        if f in v["min_margin"]:
            cells.append(f"{fm(v['min_margin'][f])} ({v['min_margin_key'][f]}) / {fm(pmm.get(f))} ({pk.get(f, '–')})")
        else:
            cells.append("–")
    neg = "/".join(str(v["n_negative"].get(f, "–")) for f in ("x1", "x1.5", "x2"))
    g = v["min_growth"].get("x1.5")
    gk = v["min_growth_key"].get("x1.5")
    L.append(f"| {k} | {cells[0]} | {cells[1]} | {cells[2]} | {neg} | {fm(g)} ({gk if g is not None else '–'}) | {v['kf_max_pair_margin_x1']:.2g} |")
ra = c2["r11_delivered"]
L.append(f"| r11 납품 dmsim (등록 가시도) | {ra['K-median']['min_margin']:.3g} ({ra['K-median']['min_margin_key']}) / 0.103 (7) | "
         f"{ra['K-median-x1.5']['min_margin']:.3g} ({ra['K-median-x1.5']['min_margin_key']}) / 0.0455 (7) | "
         f"{ra['K-median-x2']['min_margin']:.3g} ({ra['K-median-x2']['min_margin_key']}) / 0.0205 (7) | "
         f"{ra['K-median']['n_negative']}/{ra['K-median-x1.5']['n_negative']}/{ra['K-median-x2']['n_negative']} | "
         f"{ra['K-median-x1.5']['min_growth']:.3g} ({ra['K-median-x1.5']['min_growth_key']}) | {ra['K-median']['kf_max_pair_margin']:.2g} |")
L += ["", "## 표 B. 고정 N 캠페인 검정력 몬테카를로 (검증자)", "",
      "| 설계 | 배율 | N | PUB당 표 | P(성공) | 5 % 하한 | 최약 PUB 키 (p) | 거짓 인증 | KF 정상 비율 | 태그 |",
      "|:--|:--|--:|--:|--:|--:|:--|--:|--:|:--|"]
for k, v in sorted(c3.items(), key=lambda kv: (kv[1]["design"], kv[1]["factor"], kv[1]["N"], kv[1]["tag"])):
    L.append(f"| {v['design']} | ×{v['factor']:g} | {v['N']:,} | {v['T']:,} | {v['P_success']:.4g} | {v['P_lo5']:.4g} | "
             f"{v['worst_key']} ({v['p_worst']:.4f}) | {v['false_cert']} | {v['p_kf_fine']:.4f} | {v['tag']} |")
L += ["", "## 표 C. 예산 (변형 P, 사전 job 포함; H4 최대 N)", "",
      "| 설계 | 기준 길이 µs | H4 최대 N | c* ≥ 1.28 ms | c* ≥ 1.5 ms |", "|:--|--:|--:|--:|--:|"]
for k, v in c4["h4_max"].items():
    L.append(f"| {k} | {v['len_base_us']:.2f} | {v['N_max_H4']:,} | {v['N_max_cstar_1p28']:,} | {v['N_max_cstar_1p5']:,} |")
open(os.path.join(CL.OUT, "c9_tables.md"), "w").write("\n".join(L) + "\n")
print("tables written")
