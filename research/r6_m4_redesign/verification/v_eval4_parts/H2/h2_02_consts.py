"""h2_02_consts.py -- V-eval4 / H2: constants of campaign_v4_1.json (own code).

(a) every duplicated / derived constant inside the registration is consistent (recomputed here);
(b) constants embedded in the pinned v4.1 modules equal the registration (ast, no import of producer code);
(c) static map of which registration fields the v4.1 decision modules read, and which numeric literals they hard-code;
(d) registered cells / CZ counts against this part's own noiseless simulation (h2truth.py), aggregates only.
"""
from __future__ import annotations

import ast
import math
import os
import re
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h2lib as L  # noqa: E402
import h2truth as T  # noqa: E402

MODS = ["w13_campaign_v4_1/protocol/analyst_v41.py", "w13_campaign_v4_1/protocol/kfg_v41.py",
        "w13_campaign_v4_1/protocol/referee_v41.py", "w13_campaign_v4_1/protocol/pub_order_v41.py",
        "w13_campaign_v4_1/protocol/operator_v41.py", "w13_campaign_v4_1/protocol/prejob_v41.py"]


def pattern_cell(bits):
    b = [int(ch) for ch in bits]
    return 16 * sum(b[i] << i for i in range(4)) + sum(b[4 + i] << i for i in range(4))


def main():
    c, sha = L.registration()
    chk = {}

    def ok(name, cond, note=""):
        chk[name] = dict(ok=bool(cond), note=str(note))

    K = c["constants"]
    V = K["v4_1"]
    jobs = {j["name"]: j for j in c["jobs"]}
    # ------------------------------------------------ (a) duplicates and derived values
    ok("N_T", c["N_T"] == K["N_T"] == K["N_KAT"] == K["N_KF"] == 8192)
    for jn, j in jobs.items():
        ok(f"shots_{jn}_target_kat_kf", all(p["shots"] == c["N_T"] for p in j["pubs"] if p["role"] in ("target", "kat", "kf")))
    calA = {p["id"]: p["shots"] for p in jobs["A"]["pubs"] if p["role"] == "cal"}
    calB = {p["id"]: p["shots"] for p in jobs["B"]["pubs"] if p["role"] == "cal"}
    ok("cal_shots_A", calA["CALA"] == calA["CALB"] == K["N_CAL_A_CALA_CALB"] and calA["CALC"] == calA["CALD"] == K["N_CAL_canary"])
    ok("cal_shots_B", set(calB.values()) == {K["N_CAL_canary"]})
    ok("order_guard", c["order_guard"]["z"] == K["order_guard_z"] and c["order_guard"]["frac"] == K["order_guard_frac"])
    ok("budget_limit", c["budget"]["limit_s"] == K["budget_limit_s"] == 480.0)
    ok("rolling_margin", c["budget"]["rolling_cap"]["margin_s"] == K["rolling_cap_margin_s"])
    ok("kat_keys", c["kat_key_set"] == K["kat_keys"])
    kg = c["kf_g"]
    ok("alpha_KF", kg["alpha_KF"] == V["alpha_KF"] == 1e-3)
    ok("kfg_split", kg["split"] == V["kf_g_split"])
    ok("kfg_lambdas", kg["lambdas"] == V["kf_g_lambdas"])
    thr = math.log(1.0 / kg["alpha_KF"])
    ok("kfg_threshold", abs(kg["threshold_log_E"] - thr) < 1e-15 and kg["threshold_log_E"] == V["kf_g_threshold_log_E"],
       f"ln(1/alpha) = {thr!r}")
    pre = L.loadj(L.ab("w9_rules3/prereg_rule_s_v3.json"))
    sp = pre["rule"]["independence"]["split"]
    ok("kfg_split_equals_prereg", kg["split"] == [int(sp["num"]), int(sp["den"])], sp)
    cp = c["calibration_prejob"]
    ok("prejob_shots", [p["shots"] for p in cp["pubs"]] == [V["N_PRE"][0]] * 4 and V["N_PRE"] == [2048])
    ok("prejob_cap", cp["budget"]["cap_s"] == V["prejob_cap_s"] and cp["budget"]["overrun_margin_s"] == V["prejob_overrun_margin_s"])
    al = c["budget"]["allowance_600s"]
    ok("allowance_limit", al["limit_s"] == V["allowance_limit_s"] == 600.0)
    caps = {jn: j["max_execution_time_s"] for jn, j in jobs.items()}
    v41c = c["budget"]["v4_1_caps"]
    ok("caps_equal_block", v41c["caps"] == caps and al["campaign_cap_sum_s"] == sum(caps.values()) == 469)
    # c* and caps from the cap rule (pessimistic 5 s per PUB, total 470 s)
    npub = {jn: len(j["pubs"]) for jn, j in jobs.items()}
    shots = {jn: sum(p["shots"] for p in j["pubs"]) for jn, j in jobs.items()}
    cs = (480.0 - K["caps_safety_s"] - 5 * sum(npub.values())) / sum(shots.values())
    ok("c_star", abs(cs * 1e3 - c["budget"]["c_star_ms"]) < 1e-9 and c["budget"]["c_star_ms"] == v41c["c_star_ms"],
       f"own c* = {cs * 1e3:.9f} ms")
    ok("caps_from_rule", all(caps[j] == math.floor(5 * npub[j] + shots[j] * cs) for j in caps),
       {j: 5 * npub[j] + shots[j] * cs for j in caps})
    ok("caps_sum_le_limit_minus_safety", sum(caps.values()) <= 480 - K["caps_safety_s"])
    ok("prejob_remaining_before", cp["budget"]["remaining_needed_before_prejob_s"] ==
       cp["budget"]["cap_s"] + sum(caps.values()) + K["caps_safety_s"] == al["total_without_probes_s"] == 509)
    ok("prejob_remaining_after", cp["budget"]["remaining_needed_after_prejob_s"] == sum(caps.values()) + K["caps_safety_s"] == 479)
    ok("allowance_total_worst", abs(al["total_worst_s"] - (al["total_without_probes_s"] + sum(al["probes_s"].values()))) < 1e-9
       and al["total_worst_s"] <= al["limit_s"], al["total_worst_s"])
    # pre-job R5 costs
    bm = c["budget"]["models"]
    du = c["budget"]["durations_us"]
    good = True
    for model in ("base", "pess"):
        tot = 0.0
        for p in cp["pubs"]:
            d = du["kf" if p["id"] == "KF0" else "cal"][model] * 1e-6
            v = bm[model]["overhead_s"] + p["shots"] * (bm[model]["rep_delay_s"] + d)
            good &= abs(v - cp["budget"]["cost_s"][model]["per_pub"][p["id"]]) < 1e-9
            tot += v
        good &= abs(tot - cp["budget"]["cost_s"][model]["per_pub_total"]) < 1e-9
        pj = bm[model]["overhead_s"] + sum(p["shots"] * (bm[model]["rep_delay_s"] +
                                                         du["kf" if p["id"] == "KF0" else "cal"][model] * 1e-6)
                                           for p in cp["pubs"])
        good &= abs(pj - cp["budget"]["cost_s"][model]["per_job_total"]) < 1e-9
    ok("prejob_costs_R5", good)
    good = all(cp["budget"]["cost_s"][m]["per_pub_total"] <= cp["budget"]["cap_s"] for m in ("base", "pess"))
    ok("prejob_cost_below_cap", good)
    # pre-job rules
    rl = cp["rules"]
    ok("S_leak_denominator", rl["S_leak"]["denominator"] == 2048 and rl["S_leak"]["rate_threshold"] == rl["S_leak"]["count_threshold"] / 2048)
    ok("S_q0_denominator", rl["S_q0"]["denominator"] == 2048 * 6 and abs(rl["S_q0"]["rate_threshold"] - rl["S_q0"]["count_threshold"] / 12288) < 1e-15)
    ok("S_q1_denominator", rl["S_q1"]["denominator"] == 2048 * 3 and rl["S_q1"]["rate_threshold"] == rl["S_q1"]["count_threshold"] / 6144)
    ok("prejob_rule_circuits", [rl[k]["circuit"] for k in ("S_leak", "S_q0", "S_q1")] == ["KF0", "CALZ", "CALT"])
    # calibration patterns vs analyst view; pattern cells vs own simulation of the CAL circuits
    view = L.loadj(L.ab("w11_campaign_v4/analyst_view.json"))
    vp = {k: v for k, v in view.get("cal_patterns", {}).items() if k != "order"}
    ok("cal_patterns_equal_view", vp == c["calibration"]["patterns"] and
       view["cal_patterns"].get("order") == c["calibration"]["order"], "view has an extra 'order' entry (equal)")
    sim = {}
    for nm, rel in c["calibration"]["circuits"].items():
        P, info = T.simulate(open(L.ab(rel)).read())
        sim[nm] = dict(modal=int(P.argmax()), p=float(P.max()), pattern_cell=pattern_cell(c["calibration"]["patterns"][nm]))
    ok("cal_cells_own_sim", all(v["modal"] == v["pattern_cell"] and v["p"] > 1 - 1e-12 for v in sim.values()), sim)
    # bit-position signatures of CALA, CALC, CALD distinct (registration claim)
    sig = [tuple(int(c["calibration"]["patterns"][n][i]) for n in ("CALA", "CALC", "CALD")) for i in range(8)]
    ok("cal_signatures_distinct", len(set(sig)) == 8, sig)
    psim = {}
    for p in cp["pubs"]:
        P, info = T.simulate(open(L.ab(p["circuit"])).read())
        psim[p["id"]] = dict(modal=int(P.argmax()), p=float(P.max()), expected=p["expected_cell"], cz=info["cz"])
    ok("prejob_cells_own_sim", all(v["modal"] == v["expected"] and v["p"] > 1 - 1e-12 for v in psim.values()), psim)
    ok("KF0_cz_330", psim["KF0"]["cz"] == 330 and "330 CZ" in cp["placement"])
    # pre-job statistic definitions (registration text) vs module code (ast-free regex on the pinned source)
    src = open(L.ab(cp["module_file"])).read()
    ok("S_leak_definition", "u in {8,12,14,15} and v = 15" in rl["S_leak"]["definition"]
       and "np.isin(u, (8, 12, 14, 15)) & (v == 15)" in src)
    ok("S_q0_definition", "cycles i = 1..6 (pattern 00000000)" in rl["S_q0"]["definition"]
       and 'h_iso_vec("00000000", range(1, 7))' in src)
    ok("S_q1_definition", "cycles i = 1, 3, 5" in rl["S_q1"]["definition"] and 'h_iso_vec("10101010", (1, 3, 5))' in src)
    # Job B order block
    po = c["job_b_pub_order"]
    ok("pub_order_job", po["job"] == "B" and jobs["B"]["kind"] == "targets")
    ok("pub_order_domain", "DOMAIN = r6-campaign-v4.1|job-B-pub-order|v1" in po["algorithm"])
    # frames disabled, second attempt / probes not registered, paths
    ok("frames_disabled", c["amendment"]["frames"]["enabled"] is False)
    ok("no_second_attempt_no_probes", c["second_attempt"]["registered"] is False and c["probes"]["registered"] is False)
    ok("paths", c["paths"] == [["A"], ["A", "B"]] and jobs["B"]["after"] == {"job": "A", "decision": "RUN_B"})
    ok("gate_flags", c["gate"]["require_kf"] is True and c["gate"]["stop_on_any_order_guard_flag"] is True
       and c["job_b_validity"]["strict_replica"] is True)

    # ------------------------------------------------ (b) embedded constants of the pinned modules
    def module_consts(rel):
        tree = ast.parse(open(L.ab(rel)).read())
        out = {}
        for node in tree.body:
            if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
                try:
                    out[node.targets[0].id] = ast.literal_eval(node.value)
                except Exception:
                    pass
            if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Tuple):
                try:
                    vals = ast.literal_eval(node.value)
                    for t, v in zip(node.targets[0].elts, vals):
                        out[t.id] = v
                except Exception:
                    pass
        return out
    kc = module_consts(kg["module_file"])
    emb = dict(kfg_LAMBDAS=list(kc.get("LAMBDAS", ())) == kg["lambdas"], kfg_ALPHA_KF=kc.get("ALPHA_KF") == kg["alpha_KF"],
               kfg_SPLIT=[kc.get("SPLIT_NUM"), kc.get("SPLIT_DEN")] == kg["split"])
    pc = module_consts(po["module_file"])
    emb["pub_order_DOMAIN"] = pc.get("DOMAIN") == b"r6-campaign-v4.1|job-B-pub-order|v1"
    ac = module_consts(kg["wrapper_file"])
    emb["analyst_v41_ANALYST_SHA256"] = ac.get("ANALYST_SHA256") == c["analyst"]["module_sha256"]

    # ------------------------------------------------ (c) static map: registration fields read, numeric literals
    smap = {}
    for rel in MODS:
        src = open(L.ab(rel)).read()
        tree = ast.parse(src)
        reads = set()
        lits = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Subscript) and isinstance(node.slice, ast.Constant) and isinstance(node.slice.value, str):
                reads.add(node.slice.value)
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "get" and \
                    node.args and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str):
                reads.add(node.args[0].value)
            if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
                if node.value not in (0, 1, 2, 3, 4, 8, 15, 16, 64, 128, 255, 256, -1, 0.5, 1.0, 0.0, 7, 6):
                    lits.append(node.value)
        smap[rel] = dict(registration_keys_read=sorted(reads), numeric_literals=sorted(set(lits), key=float))

    n_ok = sum(v["ok"] for v in chk.values())
    res = dict(script="h2_02_consts.py", registration_sha256=sha, n_checks=len(chk), n_ok=n_ok,
               failures={k: v for k, v in chk.items() if not v["ok"]}, checks=chk, embedded=emb,
               embedded_ok=all(emb.values()), static_map=smap)
    L.dumpj(res, "h2_02_consts.json")
    print("registration", sha)
    print("consistency checks", n_ok, "/", len(chk))
    for k, v in chk.items():
        if not v["ok"]:
            print("  FAIL", k, v["note"])
    print("embedded", emb)
    for rel, v in smap.items():
        print(os.path.basename(rel), "numeric literals:", v["numeric_literals"])


if __name__ == "__main__":
    main()
