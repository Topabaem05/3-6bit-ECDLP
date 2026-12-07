"""c1_caps.py -- PART caps (campaign v4.2 DRAFT, H-D7 item 2): caps, break-even c*, R5 costs and hard-cap tables of
variants S (strict) and P (probes outside the 480 s), with the pinned w10 budget functions (vendor copy) and an
independent exact-fraction recomputation.  Arithmetic only.  Run: python -I -B c1_caps.py -> out/c1_caps.json
"""
import itertools
import math
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import caps_common as C  # noqa: E402
from caps_common import F, BW  # noqa: E402

MODES = [("pess", "per_pub"), ("pess", "per_job"), ("base", "per_pub"), ("base", "per_job")]


def allowed_paths(V):
    """Own enumeration: P1 mandatory, P1b / P2 optional (in this order), then PRE, A, B; every prefix allowed."""
    names = [j["name"] for j in V["jobs"]]
    opt = [n for n in ("P1b", "P2") if n in names]
    head = ["P1"] if "P1" in names else []
    tail = [n for n in names if n not in ("P1", "P1b", "P2")]
    full = []
    for k in range(len(opt) + 1):
        for sub in itertools.combinations(opt, k):
            full.append(head + list(sub) + tail)
    paths = {tuple(p[:i]) for p in full for i in range(1, len(p) + 1)}
    return sorted(paths, key=lambda p: (len(p), p))


def binding(job, cap, reg):
    S = C.shots(job)
    out = {}
    for var in ("pess", "base"):
        ov = float(reg["budget"]["models"][var]["overhead_s"])
        for mode in ("per_pub", "per_job"):
            n = len(job["pubs"]) if mode == "per_pub" else 1
            out[f"c_star_ms_{var}_overhead_{mode}"] = 1e3 * (cap - n * ov) / S
    out["c_star_ms_all_in_no_overhead"] = 1e3 * cap / S
    return out


def analyse(reg, V):
    J = {j["name"]: j for j in V["jobs"]}
    m = float(reg["budget"]["rolling_cap"]["margin_s"])
    limit = float(V["limit"])
    jobs = {}
    for j in V["jobs"]:
        cap = int(j["max_execution_time_s"])
        costs = {f"{v}_{mo}": C.job_cost(reg, j, v, mo) for v in ("base", "pess") for mo in ("per_job", "per_pub")}
        fr = C.frac_cost_pess_pub(reg, j)
        rec = {}
        for c_ms in (R5 := (1.03, 1.28, 1.5, 2.0)):
            rec[f"{c_ms}ms_plus_5s_per_pub"] = round(5 * len(j["pubs"]) + C.shots(j) * c_ms * 1e-3, 3)
        jobs[j["name"]] = dict(
            kind=j["kind"], optional=j.get("optional", False), n_pubs=len(j["pubs"]), shots=C.shots(j),
            cap_s=cap, reserve_s=int(j["reserve_s"]), counted_in_480=j["counted_in_480"],
            registered_v41_cap_s=j.get("registered_v41_cap_s"),
            r5_cost_s={k: round(v, 4) for k, v in costs.items()},
            r5_pess_per_pub_exact=str(fr), r5_pess_per_pub_pinned_minus_exact=float(costs["pess_per_pub"] - float(fr)),
            pess_per_pub_over_cap=round(costs["pess_per_pub"] / cap, 4),
            pess_per_pub_within_cap=costs["pess_per_pub"] <= cap or j["kind"] == "probe_cap_honour",
            break_even=binding(j, cap, reg), cost_at_per_shot_rates_s=rec,
            within_cap_at_1_28ms=rec["1.28ms_plus_5s_per_pub"] <= cap,
            within_cap_at_1_5ms=rec["1.5ms_plus_5s_per_pub"] <= cap,
            cap_not_honoured_if_usage_above_s=(cap + C.HONOUR_TOL_P2_S) if j["kind"] == "probe_cap_honour" else cap + m)
    # ---- hard-cap tables: pinned (chain of the L-counted jobs) and own enumeration (optional probes skipped too)
    Ljobs = [j for j in V["jobs"] if j["counted_in_480"]]
    synthL = C.synth(reg, Ljobs, limit)
    hc = BW.hard_cap_table(synthL)
    pc = BW.path_costs(synthL)
    be = BW.break_even(synthL)
    exp = BW.expected_costs(synthL)
    own = []
    for p in allowed_paths(V):
        Lp = [n for n in p if J[n]["counted_in_480"]]
        own.append(dict(path="->".join(p), cap_sum_480_s=sum(J[n]["max_execution_time_s"] for n in Lp),
                        reserve_sum_480_s=sum(J[n]["reserve_s"] for n in Lp),
                        cap_sum_all_s=sum(J[n]["max_execution_time_s"] for n in p),
                        reserve_sum_all_s=sum(J[n]["reserve_s"] for n in p),
                        pess_per_pub_cost_all_s=round(sum(C.job_cost(reg, J[n], "pess", "per_pub") for n in p), 3)))
    worst = max(own, key=lambda r: r["reserve_sum_480_s"])
    # ---- 600 s allowance: Need_W(first job) = sum over the worst remaining path of (reserve + m)
    need_w = {}
    names = [j["name"] for j in V["jobs"]]
    for i, n in enumerate(names):
        need_w[n] = sum(J[k]["reserve_s"] + m for k in names[i:])
    # analytic worst actual usage of a continuing attempt under "caps honoured within m" (rolling rule for B):
    cont = 0.0
    for n in names[:-1]:
        cont += J[n]["max_execution_time_s"] + (C.HONOUR_TOL_P2_S if J[n]["kind"] == "probe_cap_honour" else m)
    L_before_B = sum(J[n]["max_execution_time_s"] + (C.HONOUR_TOL_P2_S if J[n]["kind"] == "probe_cap_honour" else m)
                     for n in names[:-1] if J[n]["counted_in_480"])
    capB_worst = min(J["B"]["max_execution_time_s"], math.floor(limit - L_before_B - m))
    worst_total_all = cont + capB_worst + m
    worst_total_L = L_before_B + capB_worst + m
    # ---- selection metric: binding c* (after floor, pessimistic 5 s per PUB) over the campaign jobs PRE, A, B
    camp = {n: jobs[n]["break_even"]["c_star_ms_pess_overhead_per_pub"] for n in ("PRE", "A", "B")}
    bind_job = min(camp, key=camp.get)
    cB_rolled = 1e3 * (capB_worst - 5 * len(J["B"]["pubs"])) / C.shots(J["B"])
    sel = dict(c_star_rule_ms=float(V["c_star"]) * 1e3, c_star_rule_exact_s_per_shot=str(V["c_star"]),
               binding_c_star_ms=camp[bind_job], binding_job=bind_job, per_job_binding_ms=camp,
               B_worst_rolled_cap_s=capB_worst, capB_min_s=capB_worst, B_worst_rolled_c_star_ms=cB_rolled,
               min_including_worst_rolled_B_ms=min(camp[bind_job], cB_rolled),
               probe_binding_ms={n: jobs[n]["break_even"]["c_star_ms_pess_overhead_per_pub"]
                                 for n in names if J[n]["kind"] == "probe"},
               threshold_ms=C.THRESH_MS)
    sel["meets_threshold"] = sel["binding_c_star_ms"] >= C.THRESH_MS
    sel["meets_threshold_with_worst_rolled_B"] = sel["min_including_worst_rolled_B_ms"] >= C.THRESH_MS
    return dict(
        variant=V["variant"], p1_cap_s=V["p1_cap"], probes_allowed=V["probes_allowed"], repeat_pre=V["repeat_pre"],
        caps_rule=dict(limit_s=limit, safety_s=float(V["safety"]), pess_overhead_per_pub_s=float(V["ov"]),
                       reserve_fixed_in_480_s=V["reserve_fixed_in_L"],
                       c_star_s_per_shot=str(V["c_star"]), c_star_ms=float(V["c_star"]) * 1e3,
                       formula="c* = (480 - 10 - sum reserve(fixed jobs in the 480 s) - 5 x 24) / 159,744; "
                               "cap_j = floor(5 n_PUB_j + shots_j c*) for j = A, B"),
        caps={n: J[n]["max_execution_time_s"] for n in names}, reserves={n: J[n]["reserve_s"] for n in names},
        jobs=jobs,
        hard_cap_pinned=dict(chain=[j["name"] for j in Ljobs], worst_path=hc["worst_path"],
                             worst_sum_caps_s=hc["worst_sum_caps_s"], ok=hc["ok"], n_paths=hc["n_paths"],
                             path_cost_worst_s={k: round(v, 3) for k, v in pc["worst"].items()},
                             expected_cost_covers_all_variants={k: v["cap_covers_all_variants"] for k, v in exp.items()},
                             break_even_jobs_pess_per_pub_ms={k: v["c_star_ms_pess_overhead_per_pub"]
                                                              for k, v in be["jobs"].items()}),
        paths_own=own, worst_path_480=worst["path"], worst_reserve_sum_480_s=worst["reserve_sum_480_s"],
        worst_cap_sum_480_s=max(r["cap_sum_480_s"] for r in own),
        reserve_sum_ok=worst["reserve_sum_480_s"] <= limit - float(V["safety"]),
        cap_sum_ok=max(r["cap_sum_480_s"] for r in own) <= limit,
        allowance_600=dict(need_before_job_s=need_w, need_before_first_s=need_w[names[0]],
                           need_before_PRE_s=need_w["PRE"],
                           worst_actual_continuing_all_jobs_s=worst_total_all,
                           worst_actual_counted_in_480_s=worst_total_L,
                           within_600=need_w[names[0]] <= 600.0 and worst_total_all <= 600.0,
                           note="need = sum over the remaining worst path of (reserve + 5 s); worst actual = every "
                                "job at cap + 5 s (P2 cap + 1 s) and B at its rolled cap + 5 s"),
        selection=sel)


def main():
    reg, sha = C.load_registration()
    src = C.check_probe_source()
    configs = [("S", C.P1_CAP_S, ("P1", "P1b", "P2"), "primary S"),
               ("P", C.P1_CAP_S, ("P1", "P1b", "P2"), "primary P"),
               ("S", 20, ("P1", "P1b", "P2"), "sensitivity: S with the package P1 cap 20 s"),
               ("P", 20, ("P1", "P1b", "P2"), "sensitivity: P with the package P1 cap 20 s"),
               ("S", C.P1_CAP_S, ("P1",), "sensitivity: S with P1 only (P1b, P2 not allowed)"),
               ("S", C.P1_CAP_S, ("P1", "P1b"), "sensitivity: S without P2")]
    res = {}
    configs += [("S", C.P1_CAP_S, ("P1", "P1b", "P2"), "sensitivity: S with one repeated pre-job reserved", True),
                ("P", C.P1_CAP_S, ("P1", "P1b", "P2"), "sensitivity: P with one repeated pre-job reserved", True)]
    for cfg in configs:
        var, p1, allowed, label = cfg[:4]
        rep = len(cfg) > 4 and cfg[4]
        V = C.build_variant(reg, var, p1, allowed, repeat_pre=rep)
        key = f"{var}_P1cap{p1}_" + "+".join(allowed) + ("_repeatPRE" if rep else "")
        res[key] = dict(label=label, **analyse(reg, V))
    # negative control: the v4.1 caps with the pre-job inside the 480 s (the H-D6 carve-out H-D7 reverts)
    A, B = C.campaign_jobs(reg)
    neg = dict(v41_caps=dict(A=A["registered_v41_cap_s"], B=B["registered_v41_cap_s"]),
               with_prejob_30=30 + A["registered_v41_cap_s"] + B["registered_v41_cap_s"],
               with_prejob_35=35 + A["registered_v41_cap_s"] + B["registered_v41_cap_s"])
    neg["exceeds_480"] = neg["with_prejob_30"] > 480 and neg["with_prejob_35"] > 480
    # v4.1 reference (pinned functions on the registration itself)
    v41 = dict(hard=BW.hard_cap_table(reg)["worst_sum_caps_s"],
               be={k: v["c_star_ms_pess_overhead_per_pub"] for k, v in BW.break_even(reg)["jobs"].items()},
               registered_c_star_ms=reg["budget"]["c_star_ms"])
    pS, pP = res[f"S_P1cap{C.P1_CAP_S}_P1+P1b+P2"], res[f"P_P1cap{C.P1_CAP_S}_P1+P1b+P2"]
    choice = "S" if pS["selection"]["binding_c_star_ms"] >= C.THRESH_MS else "P"
    out = dict(registration=C.REG, registration_sha256=sha, probe_source=src, configs=res,
               negative_control_v41_caps_with_prejob_inside=neg, v41_reference=v41,
               decision=dict(rule="choose S iff the binding c* of S (min over PRE, A, B; caps after floor; pessimistic "
                                  "5 s per PUB) >= 1.5 ms per shot, else P",
                             S_binding_c_star_ms=pS["selection"]["binding_c_star_ms"],
                             S_binding_job=pS["selection"]["binding_job"],
                             S_c_star_rule_ms=pS["selection"]["c_star_rule_ms"],
                             S_worst_rolled_B_ms=pS["selection"]["B_worst_rolled_c_star_ms"],
                             P_binding_c_star_ms=pP["selection"]["binding_c_star_ms"],
                             P_binding_job=pP["selection"]["binding_job"],
                             P_c_star_rule_ms=pP["selection"]["c_star_rule_ms"],
                             choice=choice))
    C.dumpj(out, os.path.join(C.OUT, "c1_caps.json"))
    for k, r in res.items():
        s = r["selection"]
        print(f"{k:32s} caps {r['caps']} reserve_sum480 {r['worst_reserve_sum_480_s']} cap_sum480 "
              f"{r['worst_cap_sum_480_s']} c*rule {s['c_star_rule_ms']:.4f} bind {s['binding_c_star_ms']:.4f} "
              f"({s['binding_job']}) B_rolled {s['B_worst_rolled_cap_s']} -> {s['B_worst_rolled_c_star_ms']:.4f} "
              f"need600 {r['allowance_600']['need_before_first_s']} worst_all {r['allowance_600']['worst_actual_continuing_all_jobs_s']}")
    print("negative control (v4.1 caps + pre-job):", neg)
    print("v4.1 reference:", v41)
    print("DECISION:", out["decision"])


if __name__ == "__main__":
    main()
