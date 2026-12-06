"""s4_kat_errors.py -- KAT pipeline-error detection of campaign v3, re-run with rule S (frozen v2).

KAT keys k = 3 and 2 (the delivered LK1 / LK2; key from the referee-side simulation truth).  KAT data = exact dmsim law
of the delivered KAT file (K-median, K-layered, K-good) passed through an injected pipeline error:
  E0 correct pipeline
  E1 compile-time G<->Q swap: REAL swapped circuit, compiled by W6b's compile_strict.compile_public with (G, Q)
     exchanged, simulated with dmsim (its noiseless law equals the ideal law of k^-1)
  E2 record transposition ca<->cb            E3 bit order reversed inside each register (MSB-first misread)
  E4 joined 8-bit string read backwards      E5 registers counted separately / shots misaligned (product of marginals)
  E6 sign error of the b-register phase corrections (v -> -v)          (E2..E6: W5 s3_nulls_swap.transform, imported)
  E7 rows grouped by outcome (e.g. a BitArray rebuilt from counts): per-shot order broken -> the D0/D1 index split
     becomes data-dependent.  Simulated per shot; analysed with and without the pre-registered order guard
  E5+E7 product law AND grouped rows (the case where a data-dependent split could matter for the independence test)
Verdicts (rule S at N_A = 8,192): PASS / SWAP_ALARM (k^-1) / PIPELINE_ERROR / NOT_CERTIFIED, 2,000 trials each.
Gate outcome: the pre-registered A (and A' at 16,384 with the error persisting) decision on the PAIR of KATs:
  STOP (alarm), STOP (not certified), RUN_B (= the error is missed), computed twice: KAT pair only, and KAT pair +
  the bit-order canary of the Job A calibration circuits CALA / CALB (exact CAL laws, 8,192 shots each, the same
  record-mapping error applied to them: E2, E3, E4, E5; E0, E1, E6, E7 leave the CAL records unchanged).
Target-side consequence: for every target key d (K-median law of the delivered file), the population f-maximizer of
rule S under each error (the key rule S would converge to if the error were not caught), and whether the KAT pair
would catch it (k = 3 and k = 2 not both mapped to themselves).
Output: out/s4_kat_errors.json
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s4_kat_errors.py [workers]
"""
import os
import sys
import time
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402
import w7lib as L  # noqa: E402

sys.path.append(L.W5)
S, D = L.S, L.D
TRIALS = 2000
SCEN = ["K-median", "K-layered", "K-good"]
ERRORS = ["E0_correct", "E1_compile_GQ_swap", "E2_transpose_ca_cb", "E3_msb_first_each_register",
          "E4_joined_string_reversed", "E5_product_of_marginals", "E6_b_phase_sign_error", "E7_rows_grouped_by_outcome",
          "E5+E7_product_and_grouped_rows"]
KPTS = {2: (2, 2), 3: (5, 1)}       # [k]G for the KAT keys (referee side; used only to build the swapped circuit)
G = (1, 3)


def transform(P, kind):
    import s3_nulls_swap as W5S3   # W5 definitions of E2..E6 (read-only import)
    return W5S3.transform(np.asarray(P, float).reshape(16, 16), kind)


def swapped_law(args):
    k, sc = args
    import compile_strict as CS
    res = CS.compile_public(7, 2, 6, KPTS[k], G)          # (G, Q) exchanged: a-stages from [k]G, b-stages from G
    ops = res["ops"]
    P0 = D.records_to_uv(L.dmsim.run_statevector_branches(ops), 4, 4, strict=True, tol=1e-9)
    tv = 0.5 * float(np.abs(P0 - D.ideal_joint(D.inverse_mod(k), 4, 4)).sum())
    P = D.records_to_uv(L.dmsim.BranchDM(L.noise_of(sc)).run_ops(ops).probs256(), 4, 4, strict=True, tol=1e-9)
    import w6lib as L6
    return (k, sc), P / P.sum(), tv, L6.cz_count(ops)


def law_for(k, sc, kind, base, swapped):
    if kind == "E1_compile_GQ_swap":
        return swapped[(k, sc)]
    if kind in ("E7_rows_grouped_by_outcome",):
        return base
    if kind == "E5+E7_product_and_grouped_rows":
        return transform(base, "E5_product_of_marginals")
    return transform(base, kind)


def run_grouped(rs, Q, N, T, rng, guard):
    """per-shot i.i.d. sequences from Q, rows then GROUPED by outcome (sorted), index split -> rule S (+ guard)."""
    ck = np.zeros(T, np.int64)
    flags = np.zeros(T, bool)
    LI = np.zeros(T)
    q = np.asarray(Q, float).ravel()
    q = q / q.sum()
    for t in range(T):
        cells = np.sort(rng.choice(256, size=N, p=q))
        full, d0, d1 = rs.counts_from_cells(cells)
        r = rs.decide_batch(full[None], d0[None], d1[None], return_pairs=False)
        og = L.order_guard(cells)
        flags[t] = og["flag"]
        LI[t] = r["log_EI"][0]
        c = int(r["cert_key"][0])
        ck[t] = 0 if (guard and og["flag"]) else c
    return ck, flags, LI


def verdict_job(args):
    k, sc, kind, Q, N, T, tag = args
    rs = L.rule_s()
    rng = np.random.default_rng(L.seed_of(f"s4|{k}|{sc}|{kind}|{N}|{tag}"))
    extra = {}
    if "E7" in kind:
        ck_g, flags, LI = run_grouped(rs, Q, N, T, rng, guard=True)
        # same sequences analysed without the guard (re-run with the same seed)
        rng2 = np.random.default_rng(L.seed_of(f"s4|{k}|{sc}|{kind}|{N}|{tag}"))
        ck_ng, _, _ = run_grouped(rs, Q, N, T, rng2, guard=False)
        extra = dict(guard_flag_rate=float(flags.mean()), indep_reject_rate_without_guard=float((LI >= rs.thr2).mean()),
                     max_log_EI=float(LI.max()), threshold=rs.thr2,
                     without_guard_verdicts={v: int(sum(L.kat_verdict(int(c), k) == v for c in ck_ng))
                                             for v in ("PASS", "SWAP_ALARM", "PIPELINE_ERROR", "NOT_CERTIFIED")})
        ck = ck_g
    else:
        full, d0, d1 = S.sample_split(Q, N, T, rng, rs.split_num, rs.split_den)
        r = rs.decide_batch(full, d0, d1, return_pairs=False)
        ck = r["cert_key"]
    v = [L.kat_verdict(int(c), k) for c in ck]
    return dict(k=k, scenario=sc, error=kind, N=N, trials=T, tag=tag, cert_key=ck.tolist(),
                verdicts={x: int(v.count(x)) for x in ("PASS", "SWAP_ALARM", "PIPELINE_ERROR", "NOT_CERTIFIED")},
                limit_key=int(np.argmax(rs.f @ np.asarray(Q, float).ravel()) + 1),
                margin=rs.margins(np.asarray(Q, float).ravel() / np.sum(Q), int(np.argmax(rs.f @ np.asarray(Q, float).ravel()) + 1))[0],
                **extra)


def main():
    nw = int(sys.argv[1]) if len(sys.argv) > 1 else 12
    t0 = time.time()
    truth = L.sim_truth()
    targets, kats = L.delivered_ids()
    kat_id = {truth[c]: c for c in kats}
    with Pool(nw) as pool:
        sw = pool.map(swapped_law, [(k, sc) for k in (3, 2) for sc in SCEN + ["K-median-x1.5"]])
    swapped = {key: P for key, P, _, _ in sw}
    swap_info = {f"k={key[0]}|{key[1]}": dict(noiseless_tvd_to_ideal_k_inverse=tv, cz=cz) for key, _, tv, cz in sw}
    print("swapped circuits:", swap_info, flush=True)
    base = {sc: L.laws(sc) for sc in SCEN}
    jobs = []
    for sc in SCEN:
        for kind in ERRORS:
            for k in (3, 2):
                Q = law_for(k, sc, kind, base[sc][kat_id[k]], swapped)
                T = TRIALS if "E7" not in kind else 400
                jobs.append((k, sc, kind, Q, L.N_KAT, T, "A"))
                jobs.append((k, sc, kind, Q, L.N_A2, T, "A2"))
    with Pool(nw) as pool:
        rows = pool.map(verdict_job, jobs, chunksize=1)
    R = {(r["k"], r["scenario"], r["error"], r["tag"]): r for r in rows}
    # canary of Job A (CALA / CALB, N_CAL_A shots each) under each error
    canary = {}
    rngc = np.random.default_rng(L.seed_of("s4_canary"))
    for sc in SCEN:
        claw = {}
        for name in L.CAL_IDS:
            P = L.dmsim.BranchDM(L.noise_of(sc)).run_ops(L.cal_ops(name)).probs256()
            claw[name] = D.records_to_uv(P, 4, 4, strict=True, tol=1e-9)
        for kind in ERRORS:
            T = TRIALS if "E7" not in kind else 400
            ok = np.ones(T, bool)
            for name in L.CAL_IDS:
                Pc = claw[name]
                if kind in ("E2_transpose_ca_cb", "E3_msb_first_each_register", "E4_joined_string_reversed",
                            "E5_product_of_marginals", "E5+E7_product_and_grouped_rows"):
                    Pc = transform(Pc, "E5_product_of_marginals" if kind.startswith("E5") else kind)
                q = np.asarray(Pc, float).ravel()
                C = rngc.multinomial(L.N_CAL_A, q / q.sum(), size=T)
                ok &= C.argmax(1) == L.pattern_cell(L.CAL_PATTERNS[name])
            canary[(sc, kind)] = ok
    # gate outcome on the KAT pair (trial i of k=3 paired with trial i of k=2; A' uses its own fresh trials)
    gate = []
    for sc in SCEN:
        for kind in ERRORS:
            a3, a2 = R[(3, sc, kind, "A")], R[(2, sc, kind, "A")]
            b3, b2 = R[(3, sc, kind, "A2")], R[(2, sc, kind, "A2")]
            T = a3["trials"]
            res_g = {}
            for use_canary in (False, True):
                out = {"STOP_canary_A": 0, "STOP_alarm_A": 0, "STOP_alarm_A2": 0, "STOP_not_certified_A2": 0,
                       "STOP_beyond_table": 0, "RUN_B": 0}
                for i in range(T):
                    can = bool(canary[(sc, kind)][i]) if use_canary else True
                    v = [L.kat_verdict(a3["cert_key"][i], 3), L.kat_verdict(a2["cert_key"][i], 2)]
                    d = L.gate_decision("A", v, [0.09, 0.09], canary=can)     # eta only matters for N_T: nominal value
                    if not can:
                        out["STOP_canary_A"] += 1
                        continue
                    if d["action"] == "RUN_A2":
                        v2 = [L.kat_verdict(b3["cert_key"][i], 3), L.kat_verdict(b2["cert_key"][i], 2)]
                        d2 = L.gate_decision("A2", v2, [0.09, 0.09])
                        if d2["action"] == "RUN_B":
                            out["RUN_B"] += 1
                        elif "alarm" in d2.get("reason", ""):
                            out["STOP_alarm_A2"] += 1
                        elif "not certified" in d2.get("reason", ""):
                            out["STOP_not_certified_A2"] += 1
                        else:
                            out["STOP_beyond_table"] += 1
                    elif d["action"] == "RUN_B":
                        out["RUN_B"] += 1
                    elif "alarm" in d.get("reason", ""):
                        out["STOP_alarm_A"] += 1
                    else:
                        out["STOP_beyond_table"] += 1
                res_g["with_canary" if use_canary else "kat_only"] = out
            miss = (lambda o: 0 if kind == "E0_correct" else o["RUN_B"])
            gate.append(dict(scenario=sc, error=kind, trials=T, outcomes_kat_only=res_g["kat_only"],
                             outcomes_with_canary=res_g["with_canary"], missed_kat_only=miss(res_g["kat_only"]),
                             missed_with_canary=miss(res_g["with_canary"]),
                             canary_alarm_rate=float(1 - canary[(sc, kind)].mean()),
                             p_run_B_with_canary=res_g["with_canary"]["RUN_B"] / T))
    # target-side consequences: limit key of rule S under each error, per target key and scenario
    rs = L.rule_s()
    cons = []
    for sc_c in SCEN:
      lawK = L.laws(sc_c)
      for kind in ERRORS:
          if "E7" in kind:
              continue
          lim = {}
          for c in targets:
              d = truth[c]
              if kind == "E1_compile_GQ_swap":
                  lim[d] = D.inverse_mod(d)          # by construction (noiseless law of the swapped circuit = law of d^-1)
                  continue
              Q = law_for(d, sc_c, kind, lawK[c], {}).ravel()
              Q = Q / Q.sum()
              Ef = rs.f @ Q
              lim[d] = int(np.argmax(Ef) + 1)
          wrong = sorted(d for d, m in lim.items() if m != d)
          both_fixed = lim.get(3) == 3 and lim.get(2) == 2
          record_error = kind in ("E2_transpose_ca_cb", "E3_msb_first_each_register", "E4_joined_string_reversed")
          cons.append(dict(scenario=sc_c, error=kind, limit_key_by_target_key={str(d): m for d, m in sorted(lim.items())},
                           keys_converging_to_wrong_key=wrong, kat_pair_maps_both_to_themselves=both_fixed,
                           caught_by=("independence test (product law: no key certified)" if kind == "E5_product_of_marginals"
                                      else "nothing needed" if not wrong else
                                      ("KAT pair" + (" + canary" if record_error else "")) if not both_fixed else
                                      ("canary only" if record_error else "NOT CAUGHT")),
                           undetected_by_kat_pair_and_harmful=bool(wrong) and both_fixed and kind != "E5_product_of_marginals",
                           undetected_and_harmful=bool(wrong) and both_fixed and not record_error
                           and kind != "E5_product_of_marginals"))
    for r in rows:
        r.pop("cert_key", None)
    out = dict(N_A=L.N_KAT, N_A2=L.N_A2, trials=TRIALS, swapped_circuits=swap_info, verdict_rows=rows, gate_rows=gate,
               target_consequences=cons, sec=time.time() - t0,
               missed_errors_total_kat_only=sum(g["missed_kat_only"] for g in gate),
               missed_errors_total_with_canary=sum(g["missed_with_canary"] for g in gate),
               note="E5 (product law): rule S's independence test blocks certification for every key (class (i)); the "
                    "f-maximizer listed for E5 has no effect.")
    L.dumpj(out, os.path.join(L.OUT, "s4_kat_errors.json"))
    for r in rows:
        if r["tag"] == "A":
            print(f"{r['scenario']:10s} k={r['k']} {r['error']:32s} {r['verdicts']} limit {r['limit_key']}"
                  + (f" guard_flag {r.get('guard_flag_rate')} indep_noguard {r.get('indep_reject_rate_without_guard')} "
                     f"maxLI {r.get('max_log_EI', 0):.1f} noguard {r.get('without_guard_verdicts')}" if "E7" in r["error"] else ""))
    for g in gate:
        print("gate", g["scenario"], g["error"], "KAT-only", g["outcomes_kat_only"], "| +canary", g["outcomes_with_canary"])
    for c in cons:
        print("target", c["scenario"], c["error"], c["limit_key_by_target_key"], "caught_by", c["caught_by"])
    print("missed total KAT-only", out["missed_errors_total_kat_only"], "with canary", out["missed_errors_total_with_canary"],
          "sec", round(out["sec"], 1))


if __name__ == "__main__":
    main()
