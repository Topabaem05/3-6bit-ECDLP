"""t4_referee_budget.py -- unit tests of referee/referee.py and budget/budget.py, and the v4 budget preview (track X3).

Referee: kat_verdict exhaustive table; gate_decision and job_b_validity truth tables on constructed decode dicts;
outcome classification (success / failure-false-certification / partial / no-conclusion, incl. false certifications
inside an invalidated job); campaign_referee path walk (STOP, second attempt, missing job); referee_canary recheck;
recheck_decisions detects a tampered decode.
Budget: hand-computed toy campaign (exact numbers); the v4 skeleton of SPEC_v4 section 3 (H-direct durations
42.7 / 86.2 us, CAL 10.0 / 29.2 us, R5 base 2 s + 250 us / pessimistic 5 s + 500 us) with caps = ceil(1.5 x pessimistic
per-PUB cost): hard-cap sums on every allowed path, expected costs vs caps, per-shot break-even, rolling caps; variants
with / without KF replica and second attempt, and the largest second-attempt N that keeps the hard cap <= 480 s.
Output: out/t4_referee_budget.json, out/v4_skeleton_campaign.json (role placeholders, no IDs)
Run: /Users/topamini/code/양자연구/.venv/bin/python -I tests/t4_referee_budget.py
"""
import json
import math
import os
import shutil
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
W10 = os.path.dirname(HERE)
sys.path.insert(0, W10)
import numpy as np  # noqa: E402
import w10lib as W  # noqa: E402

RF, BU = W.RF, W.BU
t0 = time.time()
res = {}

# ================================================================= referee: KAT verdicts
tab = {}
ok_kv = True
for k in range(1, 11):
    for ck in range(0, 11):
        v = RF.kat_verdict(ck, k)
        exp = "PASS" if ck == k else "SWAP_ALARM" if ck and ck == pow(k, -1, 11) else "PIPELINE_ERROR" if ck else "NOT_CERTIFIED"
        ok_kv &= v == exp
        if k in (2, 3):
            tab.setdefault(f"k={k}", {})[str(ck)] = v
res["kat_verdict_exhaustive_ok"] = bool(ok_kv)
res["kat_verdict_table_k2_k3"] = tab

# ================================================================= referee: constructed decodes
camp = dict(jobs=[dict(name="A", kind="gate", pubs=[dict(id="K1", role="kat", shots=10), dict(id="K2", role="kat", shots=10),
                                                    dict(id="CALA", role="cal", shots=10), dict(id="CALB", role="cal", shots=10),
                                                    dict(id="F", role="kf", shots=10)]),
                  dict(name="B", kind="targets", after=dict(job="A", decision="RUN_B"),
                       pubs=[dict(id=f"T{i}", role="target", shots=10) for i in range(1, 11)] +
                       [dict(id="K1", role="kat", shots=10), dict(id="K2", role="kat", shots=10),
                        dict(id="CALA", role="cal", shots=10), dict(id="CALB", role="cal", shots=10)]),
                  dict(name="A2", kind="gate", after=dict(job="A", decision="RUN_SECOND_ATTEMPT"),
                       pubs=[dict(id="K1", role="kat", shots=20), dict(id="K2", role="kat", shots=20),
                             dict(id="CALA", role="cal", shots=10), dict(id="CALB", role="cal", shots=10),
                             dict(id="F", role="kf", shots=10)]),
                  dict(name="B2", kind="targets", after=dict(job="A2", decision="RUN_B"),
                       pubs=[dict(id=f"T{i}", role="target", shots=20) for i in range(1, 11)] +
                       [dict(id="K1", role="kat", shots=20), dict(id="K2", role="kat", shots=20),
                        dict(id="CALA", role="cal", shots=10), dict(id="CALB", role="cal", shots=10)])],
            gate=dict(require_kf=True))
KEYS = {f"T{i}": i for i in range(1, 11)}
KEYS.update(K1=2, K2=3)
sealed = {"circuits": {c: dict(role="target" if c.startswith("T") else "kat", key=k) for c, k in KEYS.items()}}
sealed["circuits"]["F"] = dict(role="kf", key=None)


def mkdec(job, cert, flags=None, guard=()):
    """cert: {id: cert_key}; every registered PUB analysed."""
    J = [j for j in camp["jobs"] if j["name"] == job][0]
    tables = {}
    for p in J["pubs"]:
        ck = int(cert.get(p["id"], 0))
        tables[p["id"]] = dict(role=p["role"], status="ANALYZED", certified=bool(ck), cert_key=ck, d_hat=ck or 1,
                               rule_s_certified_before_guard=bool(ck), order_guard=dict(flag=p["id"] in guard))
    f = dict(complete=True, canary_present=True, canary_ok=True, kf_present=any(p["role"] == "kf" for p in J["pubs"]),
             kf_alarm=False, kf_reasons=[], n_order_guard_flags=len(guard),
             order_guard_flagged_roles=sorted({tables[c]["role"] for c in guard}))
    f.update(flags or {})
    return dict(job=job, tables=tables, job_flags=f)


def gate(dec):
    return RF.gate_decision(dec, RF.referee_kat(dec, sealed, camp), camp)


G = {}
G["both_pass"] = gate(mkdec("A", dict(K1=2, K2=3)))["action"]
G["one_not_certified"] = gate(mkdec("A", dict(K1=2)))["action"]
G["one_not_certified_attempt2"] = gate(mkdec("A2", dict(K1=2)))["action"]
G["swap_alarm"] = gate(mkdec("A", dict(K1=6, K2=3)))["action"]
G["pipeline_error"] = gate(mkdec("A", dict(K1=9, K2=3)))["action"]
G["canary_fail"] = gate(mkdec("A", dict(K1=2, K2=3), dict(canary_ok=False)))["action"]
G["kf_alarm"] = gate(mkdec("A", dict(K1=2, K2=3), dict(kf_alarm=True, kf_reasons=["KF_INDEPENDENCE_REJECT"])))["action"]
G["kf_missing"] = gate(mkdec("A", dict(K1=2, K2=3), dict(kf_present=False)))["action"]
G["guard_flag_on_kat"] = gate(mkdec("A", dict(K2=3), guard=("K1",)))["action"]
G["incomplete"] = gate(mkdec("A", dict(K1=2, K2=3), dict(complete=False)))["action"]
G["swap_alarm_and_not_cert"] = gate(mkdec("A", dict(K1=6)))["action"]
exp_G = dict(both_pass="RUN_B", one_not_certified="RUN_SECOND_ATTEMPT", one_not_certified_attempt2="STOP", swap_alarm="STOP",
             pipeline_error="STOP", canary_fail="STOP", kf_alarm="STOP", kf_missing="STOP", guard_flag_on_kat="STOP",
             incomplete="STOP", swap_alarm_and_not_cert="STOP")
res["gate_truth_table"] = dict(got=G, ok=G == exp_G)


def val(dec):
    return RF.job_b_validity(dec, RF.referee_kat(dec, sealed, camp), camp)["validity"]


allok = {f"T{i}": i for i in range(1, 11)}
V = {}
V["clean"] = val(mkdec("B", dict(allok, K1=2, K2=3)))
V["replica_not_cert"] = val(mkdec("B", dict(allok, K1=2)))
V["replica_swap"] = val(mkdec("B", dict(allok, K1=6, K2=3)))
V["replica_other"] = val(mkdec("B", dict(allok, K1=5, K2=3)))
V["canary_fail"] = val(mkdec("B", dict(allok, K1=2, K2=3), dict(canary_ok=False)))
V["incomplete"] = val(mkdec("B", dict(allok, K1=2, K2=3), dict(complete=False)))
V["guard_on_target_only"] = val(mkdec("B", dict(allok, K1=2, K2=3), guard=("T1",)))
V["guard_on_cal"] = val(mkdec("B", dict(allok, K1=2, K2=3), guard=("CALA",)))
exp_V = dict(clean="VALID", replica_not_cert="VALID_WITH_WARNING", replica_swap="INVALID", replica_other="INVALID",
             canary_fail="INVALID", incomplete="INVALID", guard_on_target_only="VALID", guard_on_cal="INVALID")
res["validity_truth_table"] = dict(got=V, ok=V == exp_V)


def outcome(cert, flags=None):
    d = mkdec("B", dict(cert, K1=2, K2=3), flags)
    v = RF.job_b_validity(d, RF.referee_kat(d, sealed, camp), camp)
    t = RF.referee_targets(d, sealed, camp, v)
    return t["outcome"], t["n_false_reported"], t["n_false_raw"], t["n_certified_correct"]


O = {}
O["all_correct"] = outcome(allok)
O["one_false"] = outcome(dict(allok, T4=8))
O["five_correct"] = outcome({f"T{i}": i for i in range(1, 6)})
O["none"] = outcome({})
O["invalid_with_false"] = outcome(dict(allok, T4=8), dict(canary_ok=False))
O["false_and_rest_not_cert"] = outcome(dict(T4=8))
exp_O = dict(all_correct=("success", 0, 0, 10), one_false=("failure-false-certification", 1, 1, 9),
             five_correct=("partial", 0, 0, 5), none=("no-conclusion", 0, 0, 0),
             invalid_with_false=("no-conclusion", 0, 1, 9), false_and_rest_not_cert=("failure-false-certification", 1, 1, 0))
res["outcome_truth_table"] = dict(got={k: list(v) for k, v in O.items()}, ok=O == exp_O)

# campaign walk
W_ = {}
W_["stop_at_A"] = RF.campaign_referee({"A": mkdec("A", dict(K1=6, K2=3))}, sealed, camp)["outcome"]
W_["A_B_success"] = RF.campaign_referee({"A": mkdec("A", dict(K1=2, K2=3)), "B": mkdec("B", dict(allok, K1=2, K2=3))},
                                        sealed, camp)["outcome"]
W_["second_attempt_success"] = RF.campaign_referee({"A": mkdec("A", dict(K1=2)), "A2": mkdec("A2", dict(K1=2, K2=3)),
                                                    "B2": mkdec("B2", dict(allok, K1=2, K2=3))}, sealed, camp)
W_["second_attempt_success"] = (W_["second_attempt_success"]["outcome"], [t["job"] for t in W_["second_attempt_success"]["trail"]])
W_["B_missing"] = RF.campaign_referee({"A": mkdec("A", dict(K1=2, K2=3))}, sealed, camp)["outcome"]
W_["B_used_instead_of_B2_ignored"] = RF.campaign_referee({"A": mkdec("A", dict(K1=2)), "B": mkdec("B", dict(allok, K1=2, K2=3))},
                                                         sealed, camp)["outcome"]
exp_W = dict(stop_at_A="no-conclusion", A_B_success="success", second_attempt_success=("success", ["A", "A2", "B2"]),
             B_missing="no-conclusion", B_used_instead_of_B2_ignored="no-conclusion")
res["campaign_walk"] = dict(got={k: (list(v) if isinstance(v, tuple) else v) for k, v in W_.items()},
                            ok={k: v for k, v in W_.items()} == exp_W)

# canary recheck and decision recheck on a real fixture export
tmp = tempfile.mkdtemp(prefix="x3_t4_")
try:
    fx = W.build_fixture(os.path.join(tmp, "fx"), W.seed_of("t4"))
    rng = np.random.default_rng(W.seed_of("t4-rng"))
    J = fx["campaign_obj"]["jobs"][0]
    prs, ids = W.simulate_job(fx, J, "K-median", "none", rng)
    sp = os.path.join(tmp, "shots_A.json")
    ex = W.EX.export_shots(prs, ids, sp, "A", campaign_path=fx["campaign"])
    dec = W.A.analyze([sp], fx["view"], fx["campaign"], fx["prereg"], os.path.join(tmp, "d"))["A"]
    rc_ok = all(v["ok"] for v in RF.referee_canary(ex, fx["campaign_obj"]).values())
    prs2, ids2 = W.simulate_job(fx, J, "K-median", "transpose", rng)
    ex2 = W.EX.export_shots(prs2, ids2, os.path.join(tmp, "shots_A_t.json"), "A", campaign_path=fx["campaign"])
    rc_bad = not all(v["ok"] for v in RF.referee_canary(ex2, fx["campaign_obj"]).values())
    rs, _ = W.A.load_rule(fx["prereg"], "H-direct/T5/(4,4)")
    diff0 = RF.recheck_decisions(dec, ex, rs)
    dec_t = json.loads(json.dumps(dec))
    kid = [c for c, t in dec_t["tables"].items() if t["role"] == "kat"][0]
    dec_t["tables"][kid]["d_hat"] = (dec_t["tables"][kid]["d_hat"] % 10) + 1
    diff1 = RF.recheck_decisions(dec_t, ex, rs)
    res["referee_rechecks"] = dict(canary_recheck_ok_on_clean=rc_ok, canary_recheck_detects_transpose=rc_bad,
                                   decision_recheck_clean_diffs=len(diff0), decision_recheck_tampered_diffs=len(diff1))
finally:
    shutil.rmtree(tmp, ignore_errors=True)
print("referee:", res["gate_truth_table"]["ok"], res["validity_truth_table"]["ok"], res["outcome_truth_table"]["ok"],
      res["campaign_walk"]["ok"], res["referee_rechecks"], flush=True)

# ================================================================= budget: hand-computed toy
toy = dict(jobs=[dict(name="J1", max_execution_time_s=10, pubs=[dict(id="a", role="x", shots=1000), dict(id="b", role="y", shots=2000)]),
                 dict(name="J2", after=dict(job="J1", decision="GO"), max_execution_time_s=20,
                      pubs=[dict(id="a", role="x", shots=4000)])],
           budget=dict(limit_s=25.0, models=dict(base=dict(overhead_s=1.0, rep_delay_s=1e-3), pess=dict(overhead_s=2.0, rep_delay_s=2e-3)),
                       durations_us=dict(x=dict(base=100.0, pess=200.0), y=dict(base=0.0, pess=0.0))))
ec = BU.expected_costs(toy)
hand = dict(J1_base_per_job=1 + 1000 * 1.1e-3 + 2000 * 1e-3, J1_base_per_pub=2 + 1000 * 1.1e-3 + 2000 * 1e-3,
            J1_pess_per_pub=4 + 1000 * 2.2e-3 + 2000 * 2e-3, J2_pess_per_job=2 + 4000 * 2.2e-3)
got = dict(J1_base_per_job=ec["J1"]["cost_s"]["base_per_job"], J1_base_per_pub=ec["J1"]["cost_s"]["base_per_pub"],
           J1_pess_per_pub=ec["J1"]["cost_s"]["pess_per_pub"], J2_pess_per_job=ec["J2"]["cost_s"]["pess_per_job"])
hc = BU.hard_cap_table(toy)
be = BU.break_even(toy)
nj = BU.next_job_cap(toy, "J1", spent_s=0.0, margin_s=1.0)
nj2 = BU.next_job_cap(toy, "J2", spent_s=9.0, margin_s=1.0)
toy_ok = (all(abs(hand[k] - got[k]) < 1e-12 for k in hand) and hc["worst_sum_caps_s"] == 30.0 and not hc["ok"] and
          hc["n_paths"] == 2 and abs(be["jobs"]["J1"]["c_star_ms_base_overhead_per_job"] - 1e3 * (10 - 1) / 3000) < 1e-12 and
          nj["cap_s"] == min(10, math.floor(25 - 0 - 1 - 20)) and nj2["cap_s"] == min(20, math.floor(25 - 9 - 1)))
res["budget_toy"] = dict(hand=hand, got=got, hard_cap_worst=hc["worst_sum_caps_s"], hard_cap_ok=hc["ok"],
                         next_cap_J1=nj["cap_s"], next_cap_J2_after_9s=nj2["cap_s"], ok=bool(toy_ok))
print("budget toy ok", toy_ok, flush=True)


# ================================================================= budget: v4 skeleton (SPEC_v4 section 3)
def skeleton(N=8192, N2=16384, kf_in_B=True, second=True, n_cal_b=2048):
    tg = [f"<TARGET_{i:02d}>" for i in range(1, 11)]
    kat = ["<KAT_1>", "<KAT_2>"]

    def P(c, r, s):
        return dict(id=c, role=r, shots=int(s))
    A_ = [P(k, "kat", N) for k in kat] + [P("CALA", "cal", N), P("CALB", "cal", N), P("<KF>", "kf", N)]
    B_ = [P(t, "target", N) for t in tg] + [P(k, "kat", N) for k in kat] + [P("CALA", "cal", n_cal_b), P("CALB", "cal", n_cal_b)] + \
        ([P("<KF>", "kf", N)] if kf_in_B else [])
    jobs = [dict(name="A", kind="gate", attempt=1, pubs=A_), dict(name="B", kind="targets", attempt=1,
                                                               after=dict(job="A", decision="RUN_B"), pubs=B_)]
    if second:
        A2 = [P(k, "kat", N2) for k in kat] + [P("CALA", "cal", N), P("CALB", "cal", N), P("<KF>", "kf", N)]
        B2 = [P(t, "target", N2) for t in tg] + [P(k, "kat", N2) for k in kat] + \
            [P("CALA", "cal", n_cal_b), P("CALB", "cal", n_cal_b)] + ([P("<KF>", "kf", N)] if kf_in_B else [])
        jobs += [dict(name="A2", kind="gate", attempt=2, after=dict(job="A", decision="RUN_SECOND_ATTEMPT"), pubs=A2),
                 dict(name="B2", kind="targets", attempt=2, after=dict(job="A2", decision="RUN_B"), pubs=B2)]
    c = dict(format="v4 skeleton (X3 budget preview; role placeholders, not a registration)", jobs=jobs,
             budget=dict(limit_s=480.0, models=W.MODELS, durations_us=W.DUR))
    caps = BU.propose_caps(c, factor=1.5)["caps"]
    for j in c["jobs"]:
        j["max_execution_time_s"] = caps[j["name"]]
    return c


variants = {}
for name, kw in (("primary_kfB_second16384", dict()), ("no_kf_replica_second16384", dict(kf_in_B=False)),
                 ("no_second_attempt", dict(second=False)), ("second_24576", dict(N2=24576)), ("second_32768", dict(N2=32768))):
    c = skeleton(**kw)
    hc = BU.hard_cap_table(c)
    pc = BU.path_costs(c)
    ec = BU.expected_costs(c)
    be = BU.break_even(c)
    worst = hc["worst_path"]
    bw = [r for r in be["paths"] if r["path"] == worst][0]
    variants[name] = dict(caps={j["name"]: j["max_execution_time_s"] for j in c["jobs"]},
                          hard_cap_worst_path=worst, hard_cap_worst_sum_s=hc["worst_sum_caps_s"], hard_cap_ok=hc["ok"],
                          paths={"->".join(r["path"]): r["sum_caps_s"] for r in hc["rows"]},
                          expected_worst_path_cost_s={k: round(v, 2) for k, v in pc["worst"].items()},
                          expected_A_B_cost_s={k: round(v, 2) for k, v in
                                               [r for r in pc["rows"] if r["path"] == ["A", "B"]][0]["cost_s"].items()},
                          caps_cover_all_variants=all(e["cap_covers_all_variants"] for e in ec.values()),
                          shots={n: e["shots"] for n, e in ec.items()},
                          break_even_ms_worst_path={k: round(v, 4) for k, v in bw.items() if k.startswith("c_star")},
                          break_even_ms_per_job_cap={n: round(r["c_star_ms_pess_overhead_per_pub"], 4) for n, r in be["jobs"].items()})
    if name == "primary_kfB_second16384":
        W.dumpj(c, os.path.join(W10, "out", "v4_skeleton_campaign.json"))
        roll = []
        for spentA in (12.0, 25.0, 48.0, 73.0):
            roll.append(dict(spent_after_A_s=spentA, B=BU.next_job_cap(c, "B", spentA), A2=BU.next_job_cap(c, "A2", spentA)))
        variants[name]["rolling_caps_examples"] = [dict(spent_after_A_s=r["spent_after_A_s"], cap_B=r["B"]["cap_s"],
                                                        cap_A2=r["A2"]["cap_s"], stop_B=r["B"]["stop"]) for r in roll]
# largest second-attempt N on the grid with a hard cap <= 480
grid = [16384, 20480, 24576, 28672, 32768, 40960]
fit = [n for n in grid if BU.hard_cap_table(skeleton(N2=n))["ok"]]
res["v4_skeleton_budget"] = dict(variants=variants, second_attempt_grid=grid, second_attempt_N_fitting_hard_cap=fit,
                                 assumptions="R5 model (SPEC section 6); H-direct duration 42.7 / 86.2 us (W7 s5_hdirect) for "
                                             "targets, KATs and KF (KF timing-matched by design); CAL 10.0 / 29.2 us; caps = "
                                             "ceil(1.5 x pessimistic per-PUB cost); IBM integer-second / minimum-cap rules "
                                             "not verified")
print(json.dumps({k: (v["hard_cap_worst_sum_s"], v["hard_cap_ok"], v["caps"]) for k, v in variants.items()}), fit, flush=True)

res["all_ok"] = bool(res["kat_verdict_exhaustive_ok"] and res["gate_truth_table"]["ok"] and res["validity_truth_table"]["ok"] and
                     res["outcome_truth_table"]["ok"] and res["campaign_walk"]["ok"] and
                     res["referee_rechecks"]["canary_recheck_ok_on_clean"] and
                     res["referee_rechecks"]["canary_recheck_detects_transpose"] and
                     res["referee_rechecks"]["decision_recheck_clean_diffs"] == 0 and
                     res["referee_rechecks"]["decision_recheck_tampered_diffs"] == 1 and res["budget_toy"]["ok"] and
                     variants["primary_kfB_second16384"]["hard_cap_ok"])
res["sec"] = round(time.time() - t0, 1)
W.dumpj(res, os.path.join(W10, "out", "t4_referee_budget.json"))
print("ALL_OK", res["all_ok"], "sec", res["sec"])
