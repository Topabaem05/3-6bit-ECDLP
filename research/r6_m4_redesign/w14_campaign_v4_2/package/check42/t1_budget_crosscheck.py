"""t1_budget_crosscheck.py -- protocol42/budget_v42.py against the PART caps reference (caps/budget_rules_v42.py,
draft 2) on random plans and usage outcomes, plus the C5 cases (v4.1 registration accepted; missing / NaN / inf /
negative / bool / text usage counted as max(cap, reserve) + tolerance; PRE and P2 stop) and the derived operator
limits (rep_delay maximum, F9 ratio maximum).  Writes out/t1_budget_crosscheck.json.  No IBM, no sealed file.

Usage: /Users/topamini/code/양자연구/.venv/bin/python -I -B t1_budget_crosscheck.py --registration <rehearsal v4.2 file>
"""
import argparse
import importlib.util
import json
import math
import os
import random

HERE = os.path.dirname(os.path.abspath(__file__))
R6 = os.path.abspath(os.path.join(HERE, "..", "..", ".."))


def load(p, n):
    s = importlib.util.spec_from_file_location(n, p)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--registration", required=True)
    ap.add_argument("--cases", type=int, default=5000)
    a = ap.parse_args()
    BV = load(os.path.join(R6, "w14_campaign_v4_2/package/protocol42/budget_v42.py"), "bv")
    REF = load(os.path.join(R6, "w14_campaign_v4_2/caps/budget_rules_v42.py"), "ref")
    c = json.load(open(a.registration))
    R = BV.rules(c)
    rng = random.Random(20261207)
    tot = dict(cases=0, before_diff=0, after_decision_diff=0, after_label_only_diff=0)
    by_set = {}
    for dec in ([], ["P1b"], ["P2"], ["P1b", "P2"]):
        plan = BV.plan(R, dec)
        refplan = [dict(name=j["name"], kind=j["kind"], cap_s=j["cap_s"], reserve_s=j["reserve_s"],
                        counted_in_480=j["counted_in_480"]) for j in plan]
        nd = 0
        for _ in range(a.cases):
            k = rng.randrange(len(plan))
            ex = []
            for j in plan[:k]:
                u = rng.choice([None, float("nan"), float("inf"), -1.0, True, "x", rng.uniform(0, j["cap_s"] + 10),
                                j["cap_s"] + 5, j["cap_s"] + 5.0001, 0.0])
                ex.append((j["name"], j["cap_s"], u))
            prior = rng.choice([0.0, 0.0, 10.0, 45.0, rng.uniform(0, 100)])
            Rs = rng.choice([600.0, 499.0, 480.0, rng.uniform(250, 600)])
            Rr = rng.choice([Rs, Rs - rng.uniform(0, 50), None, float("nan")])
            x = BV.before(R, plan, plan[k]["name"], ex, prior, Rs, Rr)
            y = REF.before_job(refplan, k, [(rj, cc, u) for rj, (_n, cc, u) in zip(refplan, ex)], prior, Rs, Rr,
                               capB_min=R["capB_min"])
            tot["cases"] += 1
            if (x["submit"], x["cap_s"] if x["submit"] else None, x["reason"]) != \
                    (y["submit"], y["cap_s"] if y["submit"] else None, y["reason"]):
                nd += 1
            for (n, cc, u), rj in zip(ex, refplan):
                p, q = BV.after(R, n, cc, u, cut=True), REF.after_job(rj, cc, u)
                if (p == "continue") != (q == "continue"):
                    tot["after_decision_diff"] += 1
                elif p != q:
                    tot["after_label_only_diff"] += 1
        tot["before_diff"] += nd
        by_set["+".join(["P1"] + dec)] = dict(cases=a.cases, before_diff=nd, plan=[j["name"] for j in plan],
                                              min_remaining=BV.min_remaining_table(R, plan))
    # C5 cases
    jA = R["jobs"]["A"]
    c5 = {str(v): BV.counted_usage(jA, jA["cap_s"], v)[0] for v in (None, float("nan"), float("inf"), -3.0, True, "12")}
    c5_ok = all(v == jA["cap_s"] + R["tol"] for v in c5.values())
    stops = dict(PRE_missing=BV.after(R, "PRE", 35, None), P2_missing=BV.after(R, "P2", 3, None),
                 A_missing=BV.after(R, "A", 111, None), A_over=BV.after(R, "A", 111, 116.01), A_edge=BV.after(R, "A", 111, 116.0),
                 P2_not_cut=BV.after(R, "P2", 3, 3.5, cut=False), P2_cut=BV.after(R, "P2", 3, 3.5, cut=True))
    c41 = json.load(open(os.path.join(R6, "w13_campaign_v4_1/campaign_v4_1.json")))
    R41 = BV.rules(c41)
    v41 = dict(mode=R41["mode"], caps={k: v["cap_s"] for k, v in R41["jobs"].items()},
               before_PRE_509=BV.before(R41, BV.plan(R41), "PRE", [], 0.0, 509.0, 509.0)["submit"],
               before_PRE_508=BV.before(R41, BV.plan(R41), "PRE", [], 0.0, 508.0, 508.0)["submit"],
               B_cap_after_UA_unreported=BV.before(R41, BV.plan(R41), "B", [("PRE", 30, 9.0), ("A", 133, None)], 0.0,
                                                   600.0, 600.0))
    out = dict(format="r6-w14-chain-t1/1", registration_sha256=__import__("hashlib").sha256(
        open(a.registration, "rb").read()).hexdigest(), totals=tot, by_declared_set=by_set,
        c5_missing_usage_counted=c5, c5_ok=c5_ok, stop_rules=stops,
        rep_delay_max=BV.rep_delay_max_s(c, R), f9_ratio_max=BV.f9_ratio_max(c, R), v41_registration=v41,
        ok=tot["before_diff"] == 0 and tot["after_decision_diff"] == 0 and c5_ok and
        stops["PRE_missing"] == "P5_USAGE_NOT_REPORTED" and stops["P2_missing"] == "P2_USAGE_NOT_REPORTED" and
        stops["A_missing"] == "continue" and stops["A_over"] == "CAP_NOT_HONOURED" and stops["A_edge"] == "continue" and
        stops["P2_not_cut"] == "P2_F12_CAP_NOT_HONOURED" and stops["P2_cut"] == "continue" and
        v41["before_PRE_509"] and not v41["before_PRE_508"])
    os.makedirs(os.path.join(HERE, "out"), exist_ok=True)
    with open(os.path.join(HERE, "out", "t1_budget_crosscheck.json"), "w") as fh:
        json.dump(out, fh, indent=1, default=str)
    print(json.dumps(dict(ok=out["ok"], totals=tot, c5_ok=c5_ok, stops=stops,
                          rep_delay_max_ms=round(out["rep_delay_max"]["max_s"] * 1e3, 4),
                          f9_ratio_max=round(out["f9_ratio_max"]["max_ratio"], 4)), indent=1))
    _ = math


if __name__ == "__main__":
    main()
