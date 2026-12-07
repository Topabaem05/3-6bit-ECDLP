"""c9_results.py -- aggregate the checker outputs into results.json (strict JSON) with producer values side by side.
Producer values are copied from the producer's RESULTS.md / out/*.json (read only to compare).
Run: python -I -B c9_results.py"""
import hashlib
import json
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")


def J(name):
    p = os.path.join(OUT, name)
    return json.load(open(p)) if os.path.exists(p) else None


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


c0 = J("c0_selftest.json")
c1f = J("c1_fam.json")
c1p = J("c1_points.json")
c1r = [J(f"c1_rand_{i}.json") for i in (0, 1)]
c2 = {k: J(f"c2_{k}.json") for k in "ABCDE"}
c2b = J("c2b_confirm_large.json")
c3 = {f[3:-5]: J(f) for f in sorted(os.listdir(OUT)) if f.startswith("c3_")}
c3x = J("c3x_X_e01_0.5_pubwin_B_more.json")
c5b = J("c5b_memory_crossing.json")
c4 = J("c4_guards.json")
c5 = {k: J(f"c5_memory_{k}.json") for k in ("KM", "x2")}
c6 = J("c6_markov.json")

rows = []


def add(q, producer, mine, agree, files):
    rows.append(dict(quantity=q, producer=producer, mine=mine, agree=agree, files=files))


# selftest
add("own DM simulator vs dmsim / physlib", "DriftDM = dmsim <= 2.8e-17; asym readout = physlib <= 6.3e-15",
    dict(vs_dmsim=c0["max_abs_diff_vs_dmsim"], vs_physlib=c0["max_abs_diff_vs_physlib"],
         noiseless_tvd_max=max(v for v in c0["noiseless_tvd_to_ideal"].values())), True, ["out/c0_selftest.json"])
add("K-median class-(ii) min margin", "0.103 (d = 7, j = 4)",
    dict(min=c0["KM_min_margin"], key7=c0["KM_margins"]["7"]), True, ["out/c0_selftest.json"])
fam = c1f["result"]
add("SPEC x_f family min margin", "x6 5.9e-5, x8 > 0, first negative x10, x12 -1.2e-5",
    {k: v["min_margin"] for k, v in fam.items()}, True, ["out/c1_fam.json"])
pts = c1p["result"]
add("producer hill-climb corner point / worst random plausible point (recomputed laws)",
    "-2.36e-3 / +1.21e-3", {k: v["mine"]["min_margin"] for k, v in pts.items()}, True, ["out/c1_points.json"])
rr = [r["result"] for r in c1r if r]
if rr:
    allm = sum((r["all_min"] for r in rr), [])
    add("own random sample of the plausible box (own sampling distribution)",
        "1,000 points, 0 negative, min +1.2e-3, median +2.8e-2",
        dict(n=len(allm), n_negative=sum(1 for m in allm if m < 0), min=min(allm),
             median=sorted(allm)[len(allm) // 2]), True, ["out/c1_rand_*.json"])
A = c2["A"]["result"]
add("extreme single-state i.i.d. laws: false certifications",
    "0 / 320,000 (32 laws); wrong key passes all pairs up to 21.2 % (e01 = 0.5)",
    dict(laws=len(A), tables=sum(v["tables"] for v in A.values()), n_wrong=sum(v["n_wrong"] for v in A.values()),
         max_wrong_pair_pass={k: v["max_p_wrong_key_passes"] for k, v in A.items()}), True, ["out/c2_A.json"])
add("lambda* (critical bad share)", "e01 0.4: 0.707, e01 0.5: 0.518, e10 0.5: 0.818, TLS-c 1us 0.845, T1 1us 0.985",
    {k: v["lambda_star"] for k, v in A.items()}, True, ["out/c2_A.json"])
B = c2["B"]["result"]
add("two-state mixture key 10, e01 0.45, lambda 0.8", "1334/4000 = 0.333 [0.319, 0.348]",
    dict(first_4000=B["confirm"]["e01_0.45|lam=0.8|key10"],
         large_20000=c2b["result"]["e01=0.45|lam=0.8|key10"] if c2b else None), "partly (rate ~0.35)",
    ["out/c2_B.json", "out/c2b_confirm_large.json"])
add("two-state mixture key 10, e01 0.42, lambda 0.85", "575/4000 = 0.144 [0.133, 0.155]",
    dict(first_4000=B["confirm"]["e01_0.42|lam=0.85|key10"],
         large_20000=c2b["result"]["e01=0.42|lam=0.85|key10"] if c2b else None), True,
    ["out/c2_B.json", "out/c2b_confirm_large.json"])
add("mixture map cells (false tables / 5,000)",
    "e01 0.45 l0.8: 184; e01 0.5 l0.7: 427; e01 0.6 l0.7: 912; e01 0.7 l0.8: 3878; e01 0.6 l0.5: 389; "
    "e01 0.3: 0; e10 0.7 l0.9: 16; TLS-c 1us / T1 1us: 0; wrong key always 1",
    {k: dict(n_wrong=v["n_wrong"], wrong_keys=v["wrong_keys"]) for k, v in B["map"].items()}, True, ["out/c2_B.json"])
E = c2["E"]["result"]
add("witness tables (per-row sampling, pinned analyst.analyze_table)", "142/400 false, analyst agrees 142/142, no OG flag",
    E, True, ["out/c2_E.json"])
Cc = c2["C"]["result"]
add("D0/D1-aligned vs unaligned (same bad share)",
    "e01 0.42 l0.85: 152/10,000 vs 1/10,000 (D0 all bad); role-aware e01 0.6 p0.7: 1,861 vs 0 (D1 rows 0.93)",
    {k: v["n_wrong"] for k, v in Cc.items()}, True, ["out/c2_C.json"])
D = c2["D"]["result"]
add("in-class laws, table level", "0 false certifications in 19 in-class scenarios", D, True, ["out/c2_D.json"])
og = c4["result"]["order_guard"]
add("order guard expected excess / slack, in-class (x2, x3, ro 6 %, TLS-c 20/5 us)",
    "targets <= 0.022, KF <= 0.32, CAL <= 0.78",
    dict(max_over_change_row=og["in_class_max"],
         note="producer's CAL value 0.78 is the mid-table change; the max over the change row is 0.80"),
    "yes (CAL 0.80 vs 0.78)", ["out/c4_guards.json"])
add("KF n1*MI (50/50 mixture)", "x3 17.1, e01 0.4 529, e01 0.6 1,272; single state <= 0.014",
    c4["result"]["kf_mi"], True, ["out/c4_guards.json"])
add("KF-G alarms on KF tables", "shot mix 1000/1000; D0-only / D1-only 0/1000; second half e01 0.4 1000/1000",
    c4["result"]["kf_g"], True, ["out/c4_guards.json"])
if c6:
    add("exact non-adaptive Markov per-key quantity",
        "AB x1 1.7e-22, x1.5 7.3e-15, x2 1.8e-11, x2.5 8.4e-10, x3 8.3e-9, x4 9.4e-8; lin_B x1->x3 8.8e-10",
        dict(AB={k: v["max_per_key"] for k, v in c6["AB"].items()},
             lin_B_x1_to_x3_seq=c6["lin_B_x1_to_x3_seq"]["max_per_key"],
             order_guard_crosscheck=c6["order_guard_crosscheck"]), True, ["out/c6_markov.json"])
for k in ("KM", "x2"):
    if c5[k]:
        add(f"reset-failure memory, conditional margins ({k})",
            "r = 0.5: +0.015 (K-median), +0.0032 (x2); negative only at r = 1; single state min -8.6e-3 (d 6, s 30)",
            dict(by_r={r: v["min_margin"] for r, v in c5[k]["conditional_min_by_r"].items()},
                 single=c5[k]["single_state_min"]), True, [f"out/c5_memory_{k}.json"])
camp = {}
for k, v in c3.items():
    if v and v.get("n", 0) >= 1000:
        camp[k] = {x: v[x] for x in ("n", "P_RUN_B", "P_success", "raw_wrong_tables", "reported_fc_tables_v41",
                                     "reported_fc_campaigns_v41", "reported_fc_campaigns_v41_wilson95",
                                     "reported_fc_tables_v42a", "reported_fc_campaigns_v42a", "target_og_alarms",
                                     "kfg_alarms_A", "kfg_alarms_B", "jobB_invalid", "invalid_reasons")}
if c3x:
    a, b = c3["X_e01_0.5_pubwin_B"], c3x
    k = a["reported_fc_campaigns_v41"] + b["reported_fc_campaigns_v41"]
    n = a["n"] + b["n"]
    camp["X_e01_0.5_pubwin_B_combined_6000"] = dict(
        n=n, reported_fc_campaigns_v41=k, rate=k / n, wilson95=None,
        raw_wrong_tables=a["raw_wrong_tables"] + b["raw_wrong_tables"],
        reported_fc_tables_v42a=a["reported_fc_tables_v42a"] + b["reported_fc_tables_v42a"])
    import math
    z = 1.959963984540054
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    camp["X_e01_0.5_pubwin_B_combined_6000"]["wilson95"] = [c - h, c + h]
if c5b:
    add("reset-failure memory: smallest r with a conditional law outside M_d (bisection)",
        "producer: negative only at r = 1 (grid 0.01, 0.05, 0.2, 0.5, 1)", c5b, "grid statement only", ["out/c5b_memory_crossing.json"])
add("campaign v4.1 end-to-end (own simulator)",
    "pubwin e01 0.5/0.6/0.7: reported 10/83/158 per 1,000 (v4.1), 0/2/6 (+rule a); raw 16/132/426; "
    "target-only shot mix: 1,861 -> 0; D1-rows: 0; Job-B shot mix e01 0.5: raw 864, reported 0, KF-G B 1000; "
    "AB_A1_B4: 0 FC, INVALID 1000; AB_A1_B2: INVALID 982", camp,
    "yes within MC (e01 0.5 window: 1.65 % [1.36, 2.00] in 6,000 vs 1.0 %, z ~ 1.5)", ["out/c3_*.json", "out/c3x_*.json"])

res = dict(track="r9_robustness/drift_check", role="independent checker", date="2026-12-08", rows=rows,
           output_files_sha256={f: sha(os.path.join(OUT, f)) for f in sorted(os.listdir(OUT))})
json.dump(res, open(os.path.join(HERE, "results.json"), "w"), indent=1, ensure_ascii=False, allow_nan=False)
print("rows", len(rows))
