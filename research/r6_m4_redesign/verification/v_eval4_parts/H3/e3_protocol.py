"""e3_protocol.py -- Monte Carlo of the FULL campaign v4.1 procedure on the own exact laws (out/laws.npz), own code.

Per trial:  PRE-JOB (KF0, CALZ, CALT, CALZXT x 2,048; P1 modal cells, P2 S_leak, P3 S_q0, P4 S_q1)
            -> Job A (KAT k=2, k=3, KF x 8,192; CALA, CALB x 8,192; CALC, CALD x 2,048) -> gate v4.1
               (rev-1 gate + KF-G on the KF table)
            -> Job B (10 targets, KAT replicas, KF replica x 8,192; CALA..CALD x 2,048) submitted in the order derived
               from a fresh 256-bit seed (Fisher-Yates / HMAC-SHA256, commitment fixed before any data), results
               re-ordered by metadata ID to the registered order, verify() by the referee
            -> validity v4.1 (strict replica rule, KF replica alarms, KF-G on the KF replica, non-target order guard,
               PUB-order verification) -> per-target outcomes -> campaign outcome.
Shots are i.i.d. from the exact law of the circuit, in BitArray row order (the split t mod 8 < 2 and the order guard
use the row index).  The rev-1 procedure (no pre-job, no KF-G, no PUB-order rule) is evaluated on the same data.
Deterministic parts (sha256 pins, ISA audits, budget caps) are not sampled; the R5 usage check is computed once.
Truth: the key that each delivered target / KAT file implements (from its own noiseless law, in memory only).
Usage: python -I e3_protocol.py SCENARIO TRIALS [CHUNK] [SEED]  -> out/e3_<SCENARIO>.json
"""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402
import h3lib as H  # noqa: E402

OUT = os.path.join(HERE, "out")


def truth_in_memory(c):
    """file ID -> key implemented by the file (noiseless law vs own Fejer laws).  Never written to disk."""
    man = json.load(open(os.path.join(H.R6, "w8_hdirect/qasm/manifest.json")))
    ideal = np.array([H.ideal_law(d) for d in range(1, 11)])
    key = {}
    for e in man["circuits"]:
        if e["role"] not in ("target", "kat"):
            continue
        path = os.path.join(H.R6, "w8_hdirect", e["file"])
        if H.sha256_file(path) != e["sha256"]:
            raise RuntimeError("circuit sha256")
        P, _, _ = H.exact_law(H.parse_qasm(open(path).read()), None)
        tv = 0.5 * np.abs(ideal - P[None, :]).sum(1)
        d = int(np.argmin(tv)) + 1
        if tv[d - 1] > 1e-12 or np.sort(tv)[1] < 0.5:
            raise RuntimeError("noiseless identification failed")
        key[e["id"]] = d
    return key


def r5_usage(c, scen_dur_us):
    """R5 usage (base / pess) of PRE, A, B with the registered durations; and with the own simulated durations."""
    b = c["budget"]
    out = {}
    for model in ("base", "pess"):
        ov, rd = b["models"][model]["overhead_s"], b["models"][model]["rep_delay_s"]
        res = {}
        for j in c["jobs"]:
            sh = sum(p["shots"] * (rd + 1e-6 * b["durations_us"][p["role"]][model]) for p in j["pubs"])
            res[j["name"]] = dict(per_job=ov + sh, per_pub=ov * len(j["pubs"]) + sh, cap=j["max_execution_time_s"])
        pj = c["calibration_prejob"]
        sh = sum(p["shots"] * (rd + 1e-6 * (b["durations_us"]["kf"][model] if p["id"] == "KF0"
                                             else b["durations_us"]["cal"][model])) for p in pj["pubs"])
        res["PRE"] = dict(per_job=ov + sh, per_pub=ov * 4 + sh, cap=pj["budget"]["cap_s"])
        UA = res["A"]["per_pub"]
        res["rolling_cap_B"] = min(res["B"]["cap"], int(np.floor(b["limit_s"] - UA - b["rolling_cap"]["margin_s"])))
        res["all_within_caps_per_pub_model"] = all(res[k]["per_pub"] <= res[k]["cap"] for k in ("A", "B", "PRE")) and \
            res["B"]["per_pub"] <= res["rolling_cap_B"]
        out[model] = res
    out["own_duration_us_w8_max"] = scen_dur_us
    return out


def run(scen, trials, chunk, seed):
    t0 = time.time()
    c, csha = H.load_campaign()
    pre = H.load_prereg(c)
    rs = H.RuleS(pre)
    L = np.load(os.path.join(OUT, "laws.npz"))
    key_of = truth_in_memory(c)
    z, fr = float(c["order_guard"]["z"]), float(c["order_guard"]["frac"])
    thr_kfg = float(c["kf_g"]["threshold_log_E"])
    assert abs(thr_kfg - np.log(1 / c["kf_g"]["alpha_KF"])) < 1e-12
    assert c["kf_g"]["split"] == [rs.num, rs.den] and list(c["kf_g"]["lambdas"]) == list(H.KFG_LAMBDAS)
    pats = {k: H.pattern_cell(v) for k, v in c["calibration"]["patterns"].items()}
    jobs = {j["name"]: j for j in c["jobs"]}
    regB = [p["id"] for p in jobs["B"]["pubs"]]
    assert H.po_ids_digest(regB) == c["job_b_pub_order"]["registered_ids_sha256"]
    kat_ids = [p["id"] for p in jobs["A"]["pubs"] if p["role"] == "kat"]
    assert sorted(key_of[i] for i in kat_ids) == sorted(c["kat_key_set"])
    tgt_ids = [p["id"] for p in jobs["B"]["pubs"] if p["role"] == "target"]
    assert sorted(key_of[i] for i in tgt_ids) == list(range(1, 11))

    def law(pid, role):
        if role == "target":
            return L[f"{scen}|target_by_key"][key_of[pid] - 1]
        if role == "kat":
            return L[f"{scen}|katfile|{key_of[pid]}"]
        if role == "kf":
            return L[f"{scen}|kf"]
        if role == "cal":
            return L[f"{scen}|cal|{pid}"]
        if role == "prejob":
            return L[f"{scen}|prejob|{pid}"]
        raise KeyError(role)

    pj = c["calibration_prejob"]
    pj_h = {r: H.prejob_h(r, rule) for r, rule in pj["rules"].items()}
    agg = dict(trials=0, outcomes41={k: 0 for k in ("success", "failure-false-certification", "partial", "no-conclusion")},
               outcomes_rev1={k: 0 for k in ("success", "failure-false-certification", "partial", "no-conclusion")},
               prejob_dns=0, prejob_reasons={}, prejob_count_max={r: 0 for r in pj["rules"]},
               prejob_count_mean={r: 0.0 for r in pj["rules"]},
               stop_A_v41=0, stop_A_rev1=0, gate_reasons={}, invalid_B_v41=0, invalid_B_rev1=0, validity_reasons={},
               kfg_alarm_A=0, kfg_alarm_B=0, kfg_logE_A=[], kfg_logE_B=[],
               kf_cert_A=0, kf_cert_B=0, kf_indep_reject_A=0, kf_indep_reject_B=0, kf_LI_max=-np.inf,
               kat_wrong_key_A=0, kat_wrong_key_B=0, kat_notcert_A=0, kat_notcert_B=0,
               guard_flags={"target": 0, "kat": 0, "kf": 0, "cal": 0}, canary_fail_A=0, canary_fail_B=0,
               cal_min_frac=1.0,
               raw_target_false_cert=0, reported_false_cert_tables=0, raw_target_cert_correct_by_key=np.zeros(10, int),
               target_cert_correct_given_runB_valid_by_key=np.zeros(10, int), runB_valid=0,
               pair_margin_true_min=np.inf, wrong_key_lmin_max=-np.inf, target_LI_min=np.inf,
               pub_order_fail=0, pub_order_reorder_errors=0, paired_rev1_success_v41_not=0,
               paired_v41_success_rev1_not=0)
    ss = np.random.SeedSequence([seed, H.SCEN_ORDER.index(scen)])
    done = 0
    ci = 0
    while done < trials:
        C = min(chunk, trials - done)
        rng = np.random.default_rng(ss.spawn(1)[0])
        # ---------------------------------------------------------------- PRE-JOB
        pre_ok = np.ones(C, bool)
        cnt_pre = {}
        for p in pj["pubs"]:
            X = H.sample_cells(law(p["id"], "prejob"), C, p["shots"], rng)
            full = H._rowcount(X, 256)
            cnt_pre[p["id"]] = full
            bad = np.argmax(full, axis=1) != int(p["expected_cell"])
            if bad.any():
                agg["prejob_reasons"]["P1_MODAL_CELL_MISMATCH"] = agg["prejob_reasons"].get("P1_MODAL_CELL_MISMATCH", 0) + int(bad.sum())
            pre_ok &= ~bad
        for r, rule in pj["rules"].items():
            cnt = cnt_pre[rule["circuit"]] @ pj_h[r]
            agg["prejob_count_max"][r] = max(agg["prejob_count_max"][r], int(cnt.max()))
            agg["prejob_count_mean"][r] += float(cnt.sum())
            ex = cnt > int(rule["count_threshold"])
            if ex.any():
                agg["prejob_reasons"][rule["reason"]] = agg["prejob_reasons"].get(rule["reason"], 0) + int(ex.sum())
            pre_ok &= ~ex
        agg["prejob_dns"] += int((~pre_ok).sum())

        # ---------------------------------------------------------------- one job (registered order)
        def run_job(jname):
            res = {}
            for p in jobs[jname]["pubs"]:
                pid, role, N = p["id"], p["role"], p["shots"]
                X = H.sample_cells(law(pid, role), C, N, rng)
                g = H.order_guard_batch(X, z, fr)
                agg["guard_flags"][role] += int(g.sum())
                r = dict(role=role, guard=g)
                if role == "cal":
                    full = H._rowcount(X, 256)
                    r["canary_ok"] = np.argmax(full, axis=1) == pats[pid]
                    agg["cal_min_frac"] = min(agg["cal_min_frac"], float((full[:, pats[pid]] / N).min()))
                else:
                    full, d0, d1 = H.counts_batch(X, rs.split_mask(N))
                    dec = rs.decide(full, d0, d1)
                    r.update(dec)
                    r["cert"] = dec["certified"] & ~g
                    r["ckey"] = np.where(r["cert"], dec["d_hat"], 0)
                    if role == "kf":
                        r["kfg"] = H.kfg_log_e(d0, d1)
                res[pid] = r
            return res

        def kat_verdicts(res):
            v = {}
            for pid, r in res.items():
                if r["role"] != "kat":
                    continue
                k = key_of[pid]
                ck = r["ckey"]
                v[pid] = np.where(ck == k, "PASS", np.where(ck == 0, "NOT_CERTIFIED",
                                  np.where(ck == H.inv11(k), "SWAP_ALARM", "PIPELINE_ERROR")))
            return v

        def kf_flags(res):
            r = [x for x in res.values() if x["role"] == "kf"][0]
            return r, r["certified"] | r["indep_reject"] | r["guard"]

        def reason(dct, name, mask):
            if mask.any():
                dct[name] = dct.get(name, 0) + int(mask.sum())

        # ---------------------------------------------------------------- Job A + gate
        A = run_job("A")
        vA = kat_verdicts(A)
        kfA, kfalarmA = kf_flags(A)
        canA = np.all([r["canary_ok"] for r in A.values() if r["role"] == "cal"], axis=0)
        guardA = np.any([r["guard"] for r in A.values()], axis=0)
        swap = np.any([v == "SWAP_ALARM" for v in vA.values()], axis=0)
        pipe = np.any([v == "PIPELINE_ERROR" for v in vA.values()], axis=0)
        allpass = np.all([v == "PASS" for v in vA.values()], axis=0)
        kfgA = kfA["kfg"] >= thr_kfg
        alarm_rev1 = ~canA | swap | pipe | kfalarmA | guardA
        runB_rev1 = ~alarm_rev1 & allpass
        runB_41 = runB_rev1 & ~kfgA
        gr = agg["gate_reasons"]
        reason(gr, "CANARY_FAILURE", ~canA)
        reason(gr, "SWAP_ALARM", swap)
        reason(gr, "PIPELINE_ERROR", pipe)
        reason(gr, "KF_CERTIFIED", kfA["certified"])
        reason(gr, "KF_INDEPENDENCE_REJECT", kfA["indep_reject"])
        reason(gr, "ORDER_GUARD", guardA)
        reason(gr, "KAT_NOT_CERTIFIED_ONLY", ~alarm_rev1 & ~allpass)
        reason(gr, "KF_G_ALARM", kfgA)
        agg["kfg_alarm_A"] += int(kfgA.sum())
        agg["kfg_logE_A"] += kfA["kfg"].tolist()
        agg["kf_cert_A"] += int(kfA["certified"].sum())
        agg["kf_indep_reject_A"] += int(kfA["indep_reject"].sum())
        agg["kf_LI_max"] = max(agg["kf_LI_max"], float(kfA["LI"].max()))
        agg["kat_wrong_key_A"] += int((swap | pipe).sum())
        agg["kat_notcert_A"] += int(sum((v == "NOT_CERTIFIED").sum() for v in vA.values()))
        agg["canary_fail_A"] += int((~canA).sum())
        agg["stop_A_rev1"] += int((~runB_rev1).sum())
        agg["stop_A_v41"] += int((pre_ok & ~runB_41).sum())

        # ---------------------------------------------------------------- Job B (randomised submission order)
        po_ok = np.ones(C, bool)
        for t in range(C):
            seed_hex = rng.bytes(32).hex()                        # referee's sealed seed (drawn at freeze)
            commitment = H.po_commit(seed_hex, regB)              # published with the registration
            submitted = H.po_derive(seed_hex, regB)               # operator: submission order
            returned = list(submitted)                            # primitive returns PUB results in submission order
            handles = [("res", i) for i in submitted]             # result objects carry their metadata id
            try:
                back = H.po_reorder(handles, returned, submitted, regB)
                if [h[1] for h in back] != regB:
                    raise ValueError("re-order produced a different list")
            except ValueError:
                agg["pub_order_reorder_errors"] += 1
                po_ok[t] = False
                continue
            if H.po_verify(seed_hex, commitment, regB, submitted, returned):
                po_ok[t] = False
        agg["pub_order_fail"] += int((~po_ok).sum())
        B = run_job("B")
        vB = kat_verdicts(B)
        kfB, kfalarmB = kf_flags(B)
        canB = np.all([r["canary_ok"] for r in B.values() if r["role"] == "cal"], axis=0)
        wrongB = np.any([(v == "SWAP_ALARM") | (v == "PIPELINE_ERROR") for v in vB.values()], axis=0)
        notcB = np.any([v == "NOT_CERTIFIED" for v in vB.values()], axis=0)
        guard_nt = np.any([r["guard"] for r in B.values() if r["role"] != "target"], axis=0)
        kfgB = kfB["kfg"] >= thr_kfg
        inval_rev1 = ~canB | wrongB | notcB | kfalarmB | guard_nt
        inval_41 = inval_rev1 | kfgB | ~po_ok
        vr = agg["validity_reasons"]
        for nm, m in (("CANARY_FAILURE", ~canB), ("REPLICA_KAT_WRONG_KEY", wrongB), ("REPLICA_KAT_NOT_CERTIFIED", notcB),
                      ("KF_REPLICA_ALARM", kfalarmB), ("ORDER_GUARD_NON_TARGET", guard_nt),
                      ("KF_REPLICA_KF_G_ALARM", kfgB), ("PUB_ORDER", ~po_ok)):
            reason(vr, nm, m & runB_41)
        agg["kfg_alarm_B"] += int(kfgB.sum())
        agg["kfg_logE_B"] += kfB["kfg"].tolist()
        agg["kf_cert_B"] += int(kfB["certified"].sum())
        agg["kf_indep_reject_B"] += int(kfB["indep_reject"].sum())
        agg["kf_LI_max"] = max(agg["kf_LI_max"], float(kfB["LI"].max()))
        agg["kat_wrong_key_B"] += int(wrongB.sum())
        agg["kat_notcert_B"] += int(sum((v == "NOT_CERTIFIED").sum() for v in vB.values()))
        agg["canary_fail_B"] += int((~canB).sum())
        agg["invalid_B_rev1"] += int((runB_rev1 & inval_rev1).sum())
        agg["invalid_B_v41"] += int((pre_ok & runB_41 & inval_41).sum())
        # ---------------------------------------------------------------- targets
        n_corr = np.zeros(C, int)
        n_false = np.zeros(C, int)
        n_cert = np.zeros(C, int)
        for pid in tgt_ids:
            r = B[pid]
            d = key_of[pid]
            corr = r["ckey"] == d
            fals = r["cert"] & (r["ckey"] != d)
            n_corr += corr
            n_false += fals
            n_cert += r["cert"]
            agg["raw_target_false_cert"] += int(fals.sum())
            agg["raw_target_cert_correct_by_key"][d - 1] += int(corr.sum())
            ok41 = pre_ok & runB_41 & ~inval_41
            agg["target_cert_correct_given_runB_valid_by_key"][d - 1] += int((corr & ok41).sum())
            agg["pair_margin_true_min"] = min(agg["pair_margin_true_min"], float((r["Lmin"][:, d - 1] - rs.thr1).min()))
            wl = np.delete(r["Lmin"], d - 1, axis=1).max()
            agg["wrong_key_lmin_max"] = max(agg["wrong_key_lmin_max"], float(wl))
            agg["target_LI_min"] = min(agg["target_LI_min"], float(r["LI"].min()))
        for nm, okB in (("outcomes41", pre_ok & runB_41 & ~inval_41), ("outcomes_rev1", runB_rev1 & ~inval_rev1)):
            succ = okB & (n_corr == 10)
            ffc = okB & (n_false > 0)
            part = okB & (n_false == 0) & (n_corr >= 1) & (n_corr <= 9)
            agg[nm]["success"] += int(succ.sum())
            agg[nm]["failure-false-certification"] += int(ffc.sum())
            agg[nm]["partial"] += int(part.sum())
            agg[nm]["no-conclusion"] += int((~(succ | ffc | part)).sum())
            if nm == "outcomes41":
                s41 = succ
                agg["reported_false_cert_tables"] += int(np.where(okB, n_false, 0).sum())
                agg["runB_valid"] += int(okB.sum())
            else:
                sr1 = succ
        agg["paired_rev1_success_v41_not"] += int((sr1 & ~s41).sum())
        agg["paired_v41_success_rev1_not"] += int((s41 & ~sr1).sum())
        done += C
        ci += 1
        agg["trials"] = done
        print(f"[{scen}] chunk {ci} done {done}/{trials} success41 {agg['outcomes41']['success']} "
              f"t={time.time() - t0:.0f}s", flush=True)
    # ---------------------------------------------------------------- summary
    T = agg["trials"]
    kA, kB = np.array(agg.pop("kfg_logE_A")), np.array(agg.pop("kfg_logE_B"))
    agg["kfg_logE_A_max"], agg["kfg_logE_B_max"] = float(kA.max()), float(kB.max())
    agg["kfg_logE_quantiles_A_B_50_99_999"] = [float(np.quantile(kA, q)) for q in (0.5, 0.99, 0.999)] + \
        [float(np.quantile(kB, q)) for q in (0.5, 0.99, 0.999)]
    for r in pj["rules"]:
        agg["prejob_count_mean"][r] /= T
    agg["prejob_thresholds"] = {r: int(rule["count_threshold"]) for r, rule in pj["rules"].items()}
    agg["raw_target_cert_correct_by_key"] = agg["raw_target_cert_correct_by_key"].tolist()
    agg["target_cert_correct_given_runB_valid_by_key"] = agg["target_cert_correct_given_runB_valid_by_key"].tolist()
    s = agg["outcomes41"]["success"]
    agg["p_success_v41"] = s / T
    agg["wilson95_success_v41"] = H.wilson(s, T)
    agg["p_success_rev1"] = agg["outcomes_rev1"]["success"] / T
    agg["wilson95_success_rev1"] = H.wilson(agg["outcomes_rev1"]["success"], T)
    agg["p_kfg_false_stop_A"] = agg["kfg_alarm_A"] / T
    agg["wilson95_kfg_alarm_A"] = H.wilson(agg["kfg_alarm_A"], T)
    agg["p_kfg_alarm_B"] = agg["kfg_alarm_B"] / T
    agg["wilson95_kfg_alarm_B"] = H.wilson(agg["kfg_alarm_B"], T)
    agg["false_cert_reported_total"] = agg["outcomes41"]["failure-false-certification"]
    agg["false_cert_any_table_total"] = agg["raw_target_false_cert"] + agg["kat_wrong_key_A"] + \
        agg["kat_wrong_key_B"] + agg["kf_cert_A"] + agg["kf_cert_B"]
    durs = json.load(open(os.path.join(OUT, "e1_laws.json")))["diagnostics"][scen]["duration_us_range_w8"]
    agg["r5_usage"] = r5_usage(c, durs[1])
    agg["campaign_sha256"] = csha
    agg["campaign_sha256_at_end"] = H.sha256_file(os.path.join(H.R6, H.CAMPAIGN_REL))
    agg["scenario"] = scen
    agg["settings"] = H.SCEN[scen]
    agg["seed"] = seed
    agg["seconds"] = time.time() - t0
    json.dump(agg, open(os.path.join(OUT, f"e3_{scen}.json"), "w"), indent=1, default=float)
    print(json.dumps({k: agg[k] for k in ("trials", "outcomes41", "outcomes_rev1", "p_success_v41",
                                          "wilson95_success_v41", "prejob_dns", "stop_A_v41", "invalid_B_v41",
                                          "kfg_alarm_A", "kfg_alarm_B", "kfg_logE_A_max", "kfg_logE_B_max",
                                          "false_cert_any_table_total", "pair_margin_true_min",
                                          "wrong_key_lmin_max", "seconds")}, indent=1, default=float))


if __name__ == "__main__":
    scen = sys.argv[1]
    trials = int(sys.argv[2])
    chunk = int(sys.argv[3]) if len(sys.argv) > 3 else 500
    seed = int(sys.argv[4]) if len(sys.argv) > 4 else 41207
    run(scen, trials, chunk, seed)
