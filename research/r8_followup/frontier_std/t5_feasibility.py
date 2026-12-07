"""t5_feasibility.py -- verdicts per r and noise setting under the r = 11 hardware standard.

Inputs: out/t3_margins.json (all-key class (ii) margins), out/t4_parts/*.json (fixed-N campaign power), fs_budget.py.
Also: honest-noise checks of the two blocking guards that t4 does not simulate:
  * canary (modal cell = pattern, 2,048 shots): Chernoff bound P(N_j >= N_0) <= (2 sqrt(p0 pj) + 1 - p0 - pj)^n with
    a per-bit error of 6 % (K-median x2 readout 3 % + 3 % for relaxation), 10 record bits, union over all cells;
  * order guard (z = 8, frac = 0.01): per-shot i.i.d. rows of the KF law and of the weakest key's law of each feasible
    design at its N, T = 100 tables (row-order simulation, registered formula).
Verdict "feasible (H4)": N selected and confirmed (P(SUCCESS | x1.5) >= 0.90 and P(SUCCESS | x1) >= 0.99), the hard
budget H4 holds at N (pre-job inside 480 s, pessimistic per-PUB R5 cost within every cap, variant P), every key's
class (ii) margin > 0 at x1 and x1.5, no false certification in the Monte-Carlo.  "feasible with r = 11 billing margin":
also binding c* >= 1.5 ms/shot (v4.2 selection threshold; r = 11 v4.2-P has 1.83 ms).
Output: out/t5_feasibility.json
Run: /Users/topamini/code/양자연구/.venv/bin/python -I t5_feasibility.py
"""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fs_lib as FS  # noqa: E402

FS.limit_threads(1)
import glob  # noqa: E402
import math  # noqa: E402

import numpy as np  # noqa: E402

import fs_budget as BU  # noqa: E402


def canary_bound(n=2048, bits=10, e=0.06):
    p0 = (1 - e) ** bits
    pj = e * (1 - e) ** (bits - 1)                  # largest non-pattern cell (one flipped bit)
    one = (2 * math.sqrt(p0 * pj) + 1 - p0 - pj) ** n
    return dict(per_bit_error=e, bits=bits, shots=n, p_pattern=p0, p_max_other=pj,
                log10_union_bound=math.log10((2 ** bits - 1)) + n * math.log10(2 * math.sqrt(p0 * pj) + 1 - p0 - pj))


def order_guard_rows(cells, ncell, Ma, z=8.0, frac=0.01):
    T, N = cells.shape
    flag = np.zeros(T, bool)
    Mb = ncell // Ma
    for arr, nc in ((cells, ncell), (cells // Mb, Ma), (cells % Mb, Mb)):
        A = (arr[:, 1:] == arr[:, :-1]).sum(1)
        c = np.stack([np.bincount(row, minlength=nc) for row in arr]).astype(float)
        E = (c * (c - 1)).sum(1) / N
        flag |= A > E + z * np.sqrt(E + 1.0) + frac * N
    return flag


def guard_check(law_path, keys, N, ma, mb, T=100, tag=""):
    z = np.load(law_path)
    rng = np.random.default_rng(FS.seed_of("og|" + tag))
    out = {}
    for k in keys:
        Q = np.clip(z[k], 0, None)
        Q = Q / Q.sum()
        cdf = np.cumsum(Q)
        cells = np.minimum(np.searchsorted(cdf / cdf[-1], rng.random((T, N)), side="right"), len(Q) - 1)
        out[k] = int(order_guard_rows(cells, len(Q), 1 << ma).sum())
    return out


def main():
    mg = FS.loadj(os.path.join(FS.OUT, "t3_margins.json"))
    parts = {os.path.basename(p)[:-5]: FS.loadj(p) for p in glob.glob(os.path.join(FS.OUT, "t4_parts", "*.json"))}
    rows = []
    for name, t in sorted(parts.items()):
        r, (ma, mb), st, B = t["r"], t["cfg"], t["setting"], t["B"]
        gk = f"r{r}|{ma},{mb}|{st}|B{B:g}" if not isinstance(B, str) else None
        m = mg["groups"].get(gk) if gk else None
        if m is None and name.startswith("r11_delivered"):
            md = mg["r11_delivered_dmsim"]["settings"]
            marg = {"x1": md["K-median"]["min_margin"], "x1.5": md["K-median-x1.5"]["min_margin"],
                    "x2": md["K-median-x2"]["min_margin"]}
            nneg = {"x1": md["K-median"]["n_negative_margin"], "x1.5": md["K-median-x1.5"]["n_negative_margin"],
                    "x2": md["K-median-x2"]["n_negative_margin"]}
            argk = {"x1": md["K-median"]["argmin_key"], "x1.5": md["K-median-x1.5"]["argmin_key"],
                    "x2": md["K-median-x2"]["argmin_key"]}
            kfm = md["K-median"]["kf"]["max_pair_margin"]
        else:
            marg = {sc: v["min_margin"] for sc, v in m["scales"].items()}
            nneg = {sc: v["n_negative_margin"] for sc, v in m["scales"].items()}
            argk = {sc: v["argmin_key"] for sc, v in m["scales"].items()}
            kfm = m["scales"]["x1"]["kf"]["max_pair_margin"]
        row = dict(name=name, r=r, cfg=[ma, mb], setting=st, B=B, base_us=t["base_us"], n_max=t["n_max"],
                   mode=t["mode"], min_margin=marg, n_negative_margin=nneg, argmin_margin_key=argk,
                   kf_max_pair_margin_x1=kfm)
        margins_ok = all(marg.get(sc, -1) > 0 for sc in ("x1", "x1.5") if sc in marg) and "x1" in marg
        if t["mode"] == "selected":
            N = t["N_sel"]
            bud = {v: BU.caps(r, N, t["base_us"], ma, mb, v) for v in ("P", "S", "v4.1")}
            fin = t["final"]
            false = sum(v["false_cert_tables"] for v in fin.values())
            row.update(N=N, N_confirmed=t["N_sel_confirmed"], N_pow2=t["N_pow2"],
                       p_success={sc: v["p_success"] for sc, v in fin.items()},
                       p_success_lower={sc: v["p_success_wilson_product_lower"] for sc, v in fin.items()},
                       min_key_p={sc: (v["min_key_p"], v["argmin_key"]) for sc, v in fin.items()},
                       false_cert_tables_final=false, kf_alarm_final={sc: v["kf"] for sc, v in fin.items()},
                       budget={v: dict(caps=b["caps"], cap_sum_incl_pre=b["cap_sum_incl_pre"], h4_ok=b["h4_ok"],
                                       c_binding_ms=b["c_binding_ms"], c_rule_ms=b["c_rule_ms"],
                                       shots_A=b["shots"]["A"], shots_B=b["shots"]["B"],
                                       base_per_job_s=sum(b["cost"][j]["base_per_job"] for j in ("PRE", "A", "B")),
                                       base_per_pub_s=b["path_base_per_pub_s"], pess_per_pub_s=b["path_pess_per_pub_s"],
                                       pess_per_pub_by_job={j: b["cost"][j]["pess_per_pub"] for j in ("PRE", "A", "B")})
                               for v, b in bud.items()})
            if "final_pow2" in t:
                N2 = t["N_pow2"]
                b2 = BU.caps(r, N2, t["base_us"], ma, mb, "P")
                row["pow2"] = dict(N=N2, h4_ok=b2["h4_ok"], c_binding_ms=b2["c_binding_ms"],
                                   p_success={sc: v["p_success"] for sc, v in t["final_pow2"].items()})
            h4 = bud["P"]["h4_ok"]
            feas = bool(t["N_sel_confirmed"] and h4 and margins_ok and false == 0)
            row["feasible_h4"] = feas
            row["feasible_billing_1p5"] = bool(feas and bud["P"]["c_binding_ms"] >= 1.5)
            row["feasible_variant_S"] = bool(feas and bud["S"]["h4_ok"])
            row["reason"] = ("ok" if feas else
                             "; ".join(x for x, c in (("N not confirmed", not t["N_sel_confirmed"]),
                                                      ("budget H4 fails at N", not h4),
                                                      ("class (ii) margin <= 0", not margins_ok),
                                                      ("false certification in MC", false > 0)) if c))
        else:
            row.update(feasible_h4=False, feasible_billing_1p5=False, feasible_variant_S=False)
            if t["mode"] == "bracket_only":
                lo = max(t["N_req_bracket"][0], 1024)
                bl = BU.caps(r, lo, t["base_us"], ma, mb, "P")
                row.update(N_req_bracket=t["N_req_bracket"], p15_at_h4_limit=t["p15_at_h4_limit"],
                           p10_at_h4_limit=t["p10_at_h4_limit"],
                           cost_lower_bound_at_bracket_low=dict(
                               N=lo, base_per_job_s=sum(bl["cost"][j]["base_per_job"] for j in ("PRE", "A", "B")),
                               pess_per_pub_s=bl["path_pess_per_pub_s"]),
                           reason=f"N needed in ({t['N_req_bracket'][0]}, {t['N_req_bracket'][1]}] > H4 limit {t['n_max']['h4']}")
            elif t["mode"] == "infeasible_nonpositive_growth":
                row.update(N_req="inf", min_growth_x1p5=t.get("min_growth_x1.5"),
                           reason="x1.5: weakest pair test has non-positive expected growth on the registered theta grid "
                                  "(no N certifies the weakest key)")
            elif t["mode"] == "not_reached":
                row.update(N_req=t["N_req"], p15_at_h4_limit=t["p15_at_h4_limit"], p10_at_h4_limit=t["p10_at_h4_limit"],
                           reason=f"criterion not reached up to N = {t['N_req']}")
            elif t["mode"] == "nominal_only":
                row.update(p_success_x1_at_h4_limit=t["p_success_x1_at_h4_limit"], N_eval=t["N_eval"],
                           reason=f"P(SUCCESS | x1) = {t['p_success_x1_at_h4_limit']:.3g} at the H4 limit N = {t['N_eval']}")
            else:
                row["reason"] = t["mode"]
            if not margins_ok:
                row["reason"] += "; class (ii) margin <= 0"
        rows.append(row)
    # order guard on feasible designs (row-order simulation)
    for row in rows:
        if row.get("feasible_h4") and not row["name"].startswith("r11_delivered"):
            gk = f"r{row['r']}|{row['cfg'][0]},{row['cfg'][1]}|{row['setting']}|B{row['B']:g}"
            g = mg["groups"][gk]
            lp = os.path.join(FS.LAWS, g["scales"]["x1.5"]["law_group"] + ".npz")
            wk = f"d{g['scales']['x1.5']['argmin_growth_key']}"
            row["order_guard_flags_x1.5_T100"] = guard_check(lp, ["KF", wk], row["N"], row["cfg"][0], row["cfg"][1],
                                                             100, row["name"])
    sup = os.path.join(FS.OUT, "t4c_nominal.json")
    if os.path.exists(sup):
        nom = FS.loadj(sup)
        for row in rows:
            o = nom.get(row["name"])
            if o:
                row["supplement_nominal_only"] = {k: o.get(k) for k in ("nominal_mode", "nominal_N", "nominal_bracket",
                                                                        "nominal_p_success_x1")}
                row["supplement_any_theta"] = o["any_theta"]
    rc = os.path.join(FS.OUT, "t4b_recheck.json")
    if os.path.exists(rc):
        rcd = FS.loadj(rc)
        for row in rows:
            if row["name"] in rcd:
                row["recheck_fresh_seeds_T3000"] = rcd[row["name"]]["recheck"]
    out = dict(rows=rows, canary_bound=canary_bound(), note="verdict definitions in t5_feasibility.py docstring")
    # best design per (r, setting) at B_opt
    best = {}
    for row in rows:
        if row["name"].startswith("r11_delivered"):
            continue
        r = row["r"]
        Bopt = FS.DESIGNS[r]["B_opt"] if r != 11 else 66.0
        if abs(row["B"] - Bopt) > 1e-9:
            continue
        k = f"r{r}|{row['setting']}"
        cand = best.get(k)
        score = (0 if row["feasible_h4"] else 1, row.get("N", 1e12))
        if cand is None or score < cand[0]:
            best[k] = (score, row["name"])
    out["best_at_B_opt"] = {k: v[1] for k, v in sorted(best.items())}
    FS.dumpj(out, os.path.join(FS.OUT, "t5_feasibility.json"))
    for row in rows:
        print(row["name"], row.get("N"), row.get("feasible_h4"), row.get("feasible_billing_1p5"), row["reason"],
              {k: round(v, 5) for k, v in row["min_margin"].items()})


if __name__ == "__main__":
    main()
