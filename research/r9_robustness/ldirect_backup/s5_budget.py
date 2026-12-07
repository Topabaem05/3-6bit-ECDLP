"""s5_budget.py -- QPU cost (R5 model, ASSUMPTION) and cap sums of the L-direct backup under the fixed-N v4.1 procedure,
compared with H-direct; N-scan with the registered cap rule; v4.2 (H-D7, variant S) cap accounting as a side note.

R5 model (SPEC section 6, campaign_v4_1.json budget.models): usage = sub-jobs x overhead + sum shots x (rep_delay +
duration); base: 2 s overhead, rep_delay 250 us; pess: 5 s, 500 us.  Durations (us, base / pess): L-direct targets,
KATs and KF-L 62.5 / 106.0 (W7 section 1: K-median ASAP max 62.52 us; pessimistic schedule 106.0 us; KF-L is
time-matched, s1), H-direct 42.7 / 86.2 (registered), CAL 10.0 / 29.2 (registered).
v4.1 cap rule (registered): caps sum 470 s, equal per-shot break-even c* under 5 s/PUB:  c* = (470 - 5 n_A - 5 n_B) /
(S_A + S_B),  cap_j = floor(5 n_j + S_j c*).  v4.2 variant S (w14 caps, PRE + probes inside 480 s):
c* = (480 - 10 - 80 - 5 x 24) / (S_A + S_B).
Pre-job (calibration, outside the campaign in v4.1): KF0 @ 2,048 + CALZ, CALT, CALZXT @ 2,048, cap 30 s; honest
P(DO_NOT_START) of the KF0 leakage rule P2 (count > 92 / 2,048) for the L-direct-timed KF0-L, from its exact law.
Output: out/s5_budget.json.  Run: python -I -B s5_budget.py
"""
import sys

sys.dont_write_bytecode = True
import math  # noqa: E402
import os  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402
from scipy.stats import binom  # noqa: E402

import ldlib as LD  # noqa: E402

NS = [8192, 16384, 24576, 32768, 36864, 40960]


def costs(cs, design, models):
    out = {}
    for jn in ("A", "B"):
        pubs = cs["jobs"][jn]["pubs"]
        out[jn] = {f"{v}_{m}": round(LD.job_cost(pubs, design, models, v, m), 3)
                   for v in ("base", "pess") for m in ("per_job", "per_pub")}
    out["A->B"] = {k: round(out["A"][k] + out["B"][k], 3) for k in out["A"]}
    return out


def caps_v42(cs, reserve=80.0):
    A, B = cs["jobs"]["A"]["pubs"], cs["jobs"]["B"]["pubs"]
    SA, SB = sum(p["shots"] for p in A), sum(p["shots"] for p in B)
    c = (480.0 - 10.0 - reserve - 5.0 * (len(A) + len(B))) / (SA + SB)
    return dict(c_star_ms=1e3 * c, A=int(math.floor(5 * len(A) + SA * c)), B=int(math.floor(5 * len(B) + SB * c)))


def main():
    c41 = LD.load_campaign_v41()
    models = c41["budget"]["models"]
    reg_caps = {j["name"]: int(j["max_execution_time_s"]) for j in c41["jobs"]}
    res = dict(models=models, durations_us=LD.DUR_US, registered_v41_caps=reg_caps,
               registered_c_star_ms=c41["budget"]["c_star_ms"], by_N={})
    for N in NS:
        cs = LD.campaign_structure(c41, None if N == 8192 else N)
        rule = LD.caps_rule_v41(cs)
        caps = {"A": rule["A"], "B": rule["B"]}
        if N == 8192:
            assert caps == reg_caps, (caps, reg_caps)        # the registered caps follow from the rule
        v42 = caps_v42(cs)
        row = dict(shots=dict(A=rule["SA"], B=rule["SB"]), pubs=dict(A=rule["nA"], B=rule["nB"]),
                   caps_v41_rule=caps, cap_sum_A=caps["A"], cap_sum_A_B=caps["A"] + caps["B"],
                   cap_sums_within_480=caps["A"] + caps["B"] <= 480, c_star_v41_rule_ms=rule["c_star_ms"],
                   caps_v42_variant_S=dict(A=v42["A"], B=v42["B"]), c_star_v42_rule_ms=v42["c_star_ms"],
                   designs={})
        for des in ("L", "H"):
            cc = costs(cs, des, models)
            be = {jn: LD.break_even_ms(cs["jobs"][jn]["pubs"], caps[jn]) for jn in ("A", "B")}
            be42 = {jn: LD.break_even_ms(cs["jobs"][jn]["pubs"], v42[jn]) for jn in ("A", "B")}
            per_shot_pess = {r: 1e3 * (models["pess"]["rep_delay_s"] + LD.DUR_US[des][r]["pess"] * 1e-6)
                             for r in ("target", "cal")}
            row["designs"][LD.DESIGNS[des]] = dict(
                costs_s=cc,
                pess_per_pub_over_cap_v41={jn: round(cc[jn]["pess_per_pub"] / caps[jn], 4) for jn in ("A", "B")},
                caps_cover_all_r5_costs_v41=all(cc[jn][k] <= caps[jn] for jn in ("A", "B") for k in cc[jn]),
                pess_per_pub_over_cap_v42S={jn: round(cc[jn]["pess_per_pub"] / v42[jn], 4) for jn in ("A", "B")},
                caps_cover_all_r5_costs_v42S=all(cc[jn][k] <= v42[jn] for jn in ("A", "B") for k in cc[jn]),
                break_even_ms_5s_per_pub_v41=be, break_even_ms_5s_per_pub_v42S=be42,
                r5_pess_per_shot_ms=per_shot_pess)
        res["by_N"][str(N)] = row
        print(N, "caps v4.1", caps, "sum", caps["A"] + caps["B"], "c*", round(rule["c_star_ms"], 4),
              "| L pess/PUB A->B", row["designs"][LD.DESIGNS["L"]]["costs_s"]["A->B"]["pess_per_pub"],
              "cover", row["designs"][LD.DESIGNS["L"]]["caps_cover_all_r5_costs_v41"],
              "| H pess/PUB A->B", row["designs"][LD.DESIGNS["H"]]["costs_s"]["A->B"]["pess_per_pub"], flush=True)
    # 600 s allowance (registered v4.1 accounting) -- design-independent caps
    al = c41["budget"]["allowance_600s"]
    res["allowance_600s_v41"] = dict(prejob_cap_s=al["prejob_cap_s"], campaign_cap_sum_s=al["campaign_cap_sum_s"],
                                     safety_s=al["campaign_safety_s"], probes_s=al["probes_s"],
                                     total_worst_s=al["total_worst_s"], within_600=al["within_600"],
                                     note="identical for L-direct at N = 8,192 (same PUBs, shots and caps)")
    # pre-job: honest P2 (KF0 leakage statistic > 92 / 2,048) for the L-direct-timed KF0-L, exact law per setting
    pj = c41["calibration_prejob"]
    thr = int(pj["rules"]["S_leak"]["count_threshold"])
    n = int(pj["rules"]["S_leak"]["denominator"])
    s2 = LD.loadj(os.path.join(LD.OUT, "s2_laws.json"))["designs"][LD.DESIGNS["L"]]["settings"]
    pre = {}
    for s in LD.SETTINGS:
        p = s2[s]["kf0_s_leak_prob_per_shot"]
        pre[s] = dict(p_per_shot=p, mean_count=n * p, p_count_above_threshold=float(binom.sf(thr, n, p)))
    pc = {v: dict(per_pub=sum(2048 * (models[v]["rep_delay_s"] + d * 1e-6) + models[v]["overhead_s"]
                              for d in (LD.DUR_US["L"]["kf"][v], 10.0 if v == "base" else 29.2,
                                        10.0 if v == "base" else 29.2, 10.0 if v == "base" else 29.2)))
          for v in ("base", "pess")}
    res["prejob"] = dict(
        registered="the registered pre-job (H-direct KF0, CALZ, CALT, CALZXT) is design-independent placement "
                   "calibration; reused unchanged it keeps its cap (30 s), cost and honest P(DO_NOT_START) = 0 "
                   "(w13 protocol p1 table, all 9 settings)",
        kf0_l_variant=dict(threshold=thr, denominator=n, honest_by_setting=pre,
                           max_p_dns=max(v["p_count_above_threshold"] for v in pre.values()),
                           r5_cost_s_kf0_l_variant=pc,
                           note="KF0-L (L-direct-timed KF0, 524 CZ) would need the leakage threshold re-derived "
                                "with kf_gap/physics (not done here); its honest model count is far below 92"),
        registered_cap_s=pj["budget"]["cap_s"])
    print("pre-job KF0-L honest max P(DNS)", res["prejob"]["kf0_l_variant"]["max_p_dns"])
    LD.dumpj(res, os.path.join(LD.OUT, "s5_budget.json"))


if __name__ == "__main__":
    main()
