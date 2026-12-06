"""s8_campaign_json.py -- assemble campaign_v2.json and results.json from s1..s7 outputs (+ fixed-N alternatives:
P(cert) per key at N = worst-key N90/N99 under K-median and K-layered, 10,000 trials per key).
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s8_campaign_json.py
"""
import hashlib
import json
import math
import os
import secrets
import sys
from multiprocessing import Pool

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
import w5lib as V  # noqa: E402

OUT = os.path.join(V.HERE, "out")
J = lambda n: json.load(open(os.path.join(OUT, n)))  # noqa: E731
s1, s2, s3, s4, s5, s6, s7 = (J(f) for f in ("s1_verify.json", "s2_noise_shots.json", "s3_nulls_swap.json", "s4_kat_rule.json",
                                              "s5_budget.json", "s6_pipeline.json", "s7_user_tools_test.json"))
SEALED = json.load(open(os.path.join(V.HERE, "referee_sealed", "sealed_manifest.json")))
MAN = json.load(open(os.path.join(V.HERE, "qasm", "manifest.json")))
S = s2["summary"]


def seed(s):
    return int(hashlib.sha256(s.encode()).hexdigest()[:12], 16)


def pc_job(args):
    sc, d, N = args
    Z = np.load(os.path.join(OUT, "s2_dists.npz"))
    e = V.D.evaluate(Z[f"primary_m44|{d}|{sc}"], d, 4, 4, N, trials=10000, rng=np.random.default_rng(seed(f"FIX|{sc}|{d}|{N}")))
    return sc, d, N, e["p_cert"], e["n_false_cert"]


def main():
    # ---------------- fixed-N alternatives
    alts = {}
    for sc in ("K-median", "K-layered"):
        for tgt in ("N90", "N99"):
            alts[f"{sc} worst-key {tgt}"] = (sc, S[f"primary_m44|{sc}"][f"{tgt}_worst"])
    jobs = [(sc2, d, N) for (_, N) in alts.values() for sc2 in ("K-median", "K-layered") for d in range(1, 11)]
    with Pool(12) as pool:
        pr = pool.map(pc_job, sorted(set(jobs)))
    pcm = {(sc, d, N): (p, f) for sc, d, N, p, f in pr}
    dur = {r["d"]: r["duration_us"] * 1e-6 for r in s2["rows"] if r["set"] == "primary_m44" and r["scenario"] == "K-median"}
    fixed = []
    for name, (sc0, N) in list(alts.items()) + [("pre-registered nominal 4,096 (KAT-rule minimum level)", ("-", 4096))]:
        row = dict(name=name, N_per_circuit=N)
        for sc in ("K-median", "K-layered"):
            if (sc, 1, N) in pcm:
                p = [pcm[(sc, d, N)][0] for d in range(1, 11)]
            else:
                p = [S[f"primary_m44|{sc}"][f"Pcert_N{N}"]["by_key"][str(d)] for d in range(1, 11)]
            row[f"{sc}_min_p_cert"] = min(p)
            row[f"{sc}_p_all10"] = float(np.prod(p))
        pubs = [(N, dur[d]) for d in range(1, 11)] + [(N, dur[k]) for k in V.KAT_KEYS]
        row["shots_total"] = 12 * N
        row["qpu_one_subjob"] = V.qpu_seconds(pubs, 1)
        row["qpu_per_pub"] = V.qpu_seconds(pubs, 12)
        fixed.append(row)
    for r in fixed:
        print(r)

    # ---------------- PUB order of Job B (random, persisted; not secret)
    po_path = os.path.join(OUT, "pub_order.json")
    if os.path.exists(po_path):
        pub_order = json.load(open(po_path))
    else:
        ids = sorted(SEALED["targets"]) + sorted(SEALED["kats"])
        pub_order = []
        while ids:
            pub_order.append(ids.pop(secrets.randbelow(len(ids))))
        json.dump(pub_order, open(po_path, "w"))

    # ---------------- budget summaries
    def b(path, ass):
        return next(r for r in s5["rows"] if r["path"] == path and r["assumption"] == ass)
    base = "base: dur nominal, rep 250 us, 2 s/sub-job"
    pess = "all pessimistic (90 us, 500 us, 5 s)"
    paths = [p for p in s5["paths"]]
    budget_tab = [dict(path=p, base_one=b(p, base)["qpu_one_subjob_per_job"], base_per_pub=b(p, base)["qpu_subjob_per_pub"],
                       pess_one=b(p, pess)["qpu_one_subjob_per_job"], pess_per_pub=b(p, pess)["qpu_subjob_per_pub"],
                       shots=b(p, base)["shots"], jobs=b(p, base)["jobs"]) for p in paths]
    allowed = [r for r in budget_tab if not r["path"].startswith("[not allowed]")]
    worst_allowed_one = max(r["pess_one"] for r in allowed)
    worst_allowed_pub = max(r["pess_per_pub"] for r in allowed)

    def cap(N, n_pubs):  # max_execution_time suggestion: 1.5 x (sub-job per PUB, 90 us circuit, rep 250 us, 2 s), >= 20 s
        pubs = [(N, 90e-6)] * n_pubs
        return int(max(20, math.ceil(1.5 * V.qpu_seconds(pubs, n_pubs, rep_delay=250e-6, overhead=2.0))))

    # ---------------- protocol
    gd = s4["gd_table_worst_key_N99"]
    rule_tab = s4["rule_table"]
    protocol = dict(
        decoder=dict(module="research/r6_m4_redesign/w2_decoder/decoder.py",
                     sha256=V.sha256_file(os.path.join(V.R6, "w2_decoder", "decoder.py")), rule="R",
                     tau=V.D.TAU, g_min=V.D.G_MIN, z_v=V.D.Z_V, looks_per_table=1,
                     note="decode each table once at its pre-registered N; never pool KAT and target counts; never plug eta_hat_KAT into the target decode"),
        roles=dict(referee="holds referee_sealed/ (ID -> Q, d, k), runs layout/prepare/submission/export, unseals after the analyst's commitment",
                   analyst="receives analyst_view.json + tables.json only; runs campaign_tools.analyze; publishes the sha256 commitment"),
        jobs=[
            dict(id="P1", optional=True, pubs=[["K01", 100]], purpose="usage probe: job.metrics()['usage'] for 1 PUB x 100 shots; data to referee only, never decoded/pooled"),
            dict(id="P2", optional=True, pubs=[["K01", 8192]], purpose="usage probe: slope per shot (P2 - P1 ~ 2.4 s at 0.29 ms/shot; resolvable even if usage is reported in whole seconds)"),
            dict(id="P3", optional=True, pubs=[["K01", 100], ["K02", 100], ["K01", 100], ["K02", 100]],
                 purpose="sub-job split test: ~2 s => one sub-job per job, ~8 s => one per PUB"),
            dict(id="A", pubs=[["K01", 4096], ["K02", 4096]], max_execution_time_s=cap(4096, 2),
                 decision="referee_kat(stage='A'): any k^-1 certified -> SWAP_ALARM -> STOP; other wrong key -> PIPELINE_ERROR -> STOP; "
                          "both PASS -> N_T = RULE(min eta_hat); else -> A'"),
            dict(id="A'", conditional="only if a KAT of A is not certified and no alarm", pubs=[["K01", 16384], ["K02", 16384]],
                 max_execution_time_s=cap(16384, 2),
                 decision="fresh data (not pooled with A); both PASS -> N_T = max(16,384, RULE(eta_hat)); alarm -> STOP; else STOP (visibility below plan)"),
            dict(id="B", pubs_in_order=[[cid, "N_T"] for cid in pub_order],
                 max_execution_time_s_by_N_T={str(N): cap(N, 12) for N in (4096, 8192, 16384, 32768)},
                 max_execution_time_note="recompute after the P1-P3 usage probes; a job stopped by the cap is charged up to the cap",
                 decision="analyst decodes all 12 tables once (rule R) and commits; referee unseals; targets valid iff no in-job KAT "
                          "certifies a wrong key (a not-certified replica is reported as a visibility warning); claims = certified targets only"),
            dict(id="C", optional=True, conditional="only if N_T <= 8,192 and the 28-day budget left after B >= cost(C) + 20 %",
                 pubs="same as B, on another calibration day", purpose="reproducibility; analysed separately, never pooled with B"),
        ],
        rule=dict(N_A=4096, N_A2=16384, NT_levels=[4096, 8192, 16384, 32768], C=s4["protocol"]["C_chosen"], cap=32768,
                  definition="N_T = smallest level >= C * N99_GD(eta_hat_min); N99_GD = worst-key N99 (rule R, MC) of eta P_d + (1-eta) U; "
                             "eta_hat_min = min over the two KATs of the profiled eta of the certified key; STOP if no level suffices",
                  gd_table_worst_key_N99=gd, eta_to_NT=rule_tab),
        kat=dict(keys_sealed=True, kat_keys_note="k in {3, 2} (W2: k != k^-1, different inverse pairs {3,4}, {2,6}); which ID carries which k is sealed",
                 verdicts=["PASS", "SWAP_ALARM (k^-1)", "PIPELINE_ERROR (other key)", "NOT_CERTIFIED"],
                 phi_hat_warning_above=1.6, note="the KAT circuits coincide with two target circuits (all 10 keys are targets); "
                                                 "the analyst never sees circuits, so no comparison is possible on his side"),
        nulls_after_data=dict(permutation_null="campaign_tools.permutation_null: 1,000 v-permutations per table, must give 0 certifications",
                              urandom="feed os.urandom records of the same N to the same decoder (offline), must give 0 certifications"),
        transpile=dict(initial_layout="identity on the loaded physical indices", qubits_initially_zero=False, optimization_level=1,
                       checks="campaign_tools.prepare: CZ count unchanged, CZ only on the 4 chosen edges, 5 qubits only, exact noiseless "
                              "record distribution identical (<= 1e-12) to the verified file; keep the ISA QASM3 + sha256"),
        sampler_options=dict(shots="per PUB as above", twirling="off (incompatible with dynamic circuits)", dynamical_decoupling="off (IBM DD not applicable to dynamic circuits)",
                             init_qubits=True, rep_delay="backend default (250 us expected); record the value used"),
    )
    # ---------------- checklist (user's own account; submission is the user's action)
    checklist = [
        "Submission is YOUR action in YOUR IBM Quantum session. This package submitted nothing and holds no credentials.",
        "backend = service.backend('ibm_kingston'): confirm backend.num_qubits == 156, processor Heron r2, status operational, and that your Open Plan instance (us-east) can use it today.",
        "Dynamic circuits: 'if_else' in backend.target.operation_names (or backend.configuration().supported_features) -- required (20 conditionals per circuit).",
        "measure_2 (MidCircuitMeasure): check 'measure_2' in backend.target.operation_names; read target['measure_2'][(q,)].duration and .error for the control qubit, and target['measure'][(q,)] for comparison. If absent, plain measure is used: the K-slow scenario (t_meas 1.6 us, t_ff 2.0 us) applies (N99 worst 2,526 vs 1,669; the KAT rule absorbs it).",
        "Durations: target['cz'][edge].duration (~68 ns expected), target['sx'][(q,)].duration, measure duration; recompute the circuit length (~42 us nominal, <= 90 us pessimistic) with the ISA circuits.",
        "rep_delay: backend.default_rep_delay and backend.configuration().rep_delay_range; the budget assumes 250 us (500 us sensitivity still fits 480 s). Record the value used per job.",
        "Layout: run campaign_tools.layout(backend) in your session; pick a T5 embedding (hub = control, degree 3) from today's calibration; reject any qubit/edge flagged faulty or with CZ error > ~5e-3 or readout error > ~3e-2 on the control. The package qubits $2,$3,$4,$16,$23 are only a default.",
        "Prepare: campaign_tools.prepare(backend, phys) must report n_ok == 12 (CZ count unchanged, CZ only on the 4 chosen edges, exact noiseless match <= 1e-12). Keep the ISA QASM3 files and their sha256 in your log.",
        "Sampler options: no twirling, no dynamical decoupling, no other error mitigation; init_qubits=True; set max_execution_time per job as in campaign_v2.json (caps the charge if the usage model is wrong).",
        "Tiny usage probe first (jobs P1-P3, ~7-13 QPU s): read job.metrics()['usage'] (quantum_seconds) and job.usage(); fit usage = a + b*shots and check whether a 4-PUB job costs ~2 s or ~8 s of overhead. Re-run s5_budget.py logic with the measured a, b before Job A.",
        "Check your remaining Open Plan time (28-day rolling window) in the IBM Quantum dashboard before each job; the worst allowed path needs <= 288 s (one sub-job/job) / <= 368 s (sub-job per PUB) even with pessimistic assumptions.",
        "Open Plan: no session mode (job or batch only); check pending-job limits for your instance.",
        "Results: export with campaign_tools.export_tables(result, ids, 4, 4, path) (joins data.ca and data.cb PER SHOT by name). Never combine separately counted ca/cb histograms (that destroys the joint and nothing will certify).",
        "Blinding: give the analyst only analyst_view.json and the tables file; the analyst publishes the decode commitment (sha256) before you unseal referee_sealed/.",
        "Calibration snapshot: save backend.properties()/target error and T1/T2 values of the 5 chosen qubits at submission time with the job IDs.",
    ]
    milestone = dict(
        A=dict(status="met (V-synth reproduced, conditions)", w5="final files compiled from public Q only (W4 compile_stage_blocks, point-keyed blocks); "
                                                                   "IDs blinded, headers carry no Q/d/CZ; d appears only in the referee manifest and in verification"),
        B=dict(status="met (V-synth: own unitary builder + mqt.qcec; 0 failures, nothing refuted)"),
        C=dict(status="met for the final files", w5=f"{s1['summary']['n_ok']}/{s1['summary']['n_files']} files; max TVD {max(s1['summary']['max_tvd_A'], s1['summary']['max_tvd_B']):.1e} "
                                                       "on two independent paths; qiskit load; ISA after transpile also exact (s6)"),
        D=dict(status="met in the assumed model", w5=f"K-median, N_T = 4,096: min P(cert) {S['primary_m44|K-median']['Pcert_N4096']['min']} (1e4 trials/key); "
                                                  f"N = 2,048: {S['primary_m44|K-median']['Pcert_N2048']['min']}"),
        E=dict(status="met (arithmetic; verifier recomputation pending)", w5=f"nominal path {b(paths[0], base)['qpu_one_subjob_per_job']:.1f} s; worst allowed path "
                                                                             f"{worst_allowed_one:.0f} s (one sub-job, all pessimistic) <= 480 s; per-PUB {worst_allowed_pub:.0f} s"),
        F=dict(status="empirical part met; analytic 1e-6 bound still W2's asymptotic (CLT) argument -> partially met",
               w5="urandom 0/1e5, product 0/2e5, cross-key 0/2.62e6, permutation 0/1e4 (rule R)"),
        G=dict(status="pending (V-eval)"),
        claimed=False)
    camp = dict(
        title="R6 campaign v2 (W5): E(F_7) Shor-ECDLP dynamic circuits, 10 keys, blind certified recovery within the Open Plan budget",
        date="2026-12-07", status="SIMULATION-ONLY PLAN. Nothing was submitted to IBM. Submission is the user's own action.",
        noise_caveat="All performance numbers use the SPEC 6/8 noise assumptions (no crosstalk, leakage, coherent errors, drift, Stark shifts, DD); real hardware is likely worse. "
                     "The KAT gate exists to measure that before the target shots are spent.",
        design=dict(primary=dict(V.PRIMARY, name="H-direct / T5 / (4,4)", cz_range=s1["summary"]["cz_range"]["primary_m44"],
                                 a_stages="W1c R-variant (SPEC 8)", b_stages="W1a L-direct full domain", register_qubits=[0, 2, 3, 4], control_local=1,
                                 duration_us_K_median=S["primary_m44|K-median"]["duration_us"],
                                 reason="best worst-key N90 of all 40 W4 designs under K-median (1,364) and K-layered (2,786); every block verified by V-synth (two paths incl. qcec), none refuted"),
                    backup=dict(V.BACKUP, name="H-direct / T5 / (4,3)", cz_range=s1["summary"]["cz_range"]["backup_m43"],
                                reason="fewer CZ (258-272), similar N90; slightly better than primary only at strong degradation (x2: N99 30,228 vs 32,012). Use only if pre-registered instead of the primary"),
                    not_used=["L-merged (structure-exposing; d readable)", "path5 (worse; placeholders $0..$4)", "(2,2) aliasing, (2,3)/(3,2) near-aliasing"]),
        circuits=dict(dir="qasm/", sets={k: v for k, v in MAN["sets"].items()}, sealed_manifest="referee_sealed/sealed_manifest.json (referee only)",
                      analyst_view="analyst_view.json", physical_qubits_default=V.T5_PHYS, control_physical_default=3,
                      record_convention="ca[i] -> record bit i, cb[i] -> record bit 4+i; u = sum ca[i] 2^i, v = sum cb[i] 2^i"),
        protocol=protocol,
        shot_allocation=dict(
            per_key_K_median=dict(N90=S["primary_m44|K-median"]["N90_by_key"], N99=S["primary_m44|K-median"]["N99_by_key"]),
            per_key_K_layered=dict(N90=S["primary_m44|K-layered"]["N90_by_key"], N99=S["primary_m44|K-layered"]["N99_by_key"]),
            kat_N99=dict(K_median={str(k): S["primary_m44|K-median"]["N99_by_key"][str(k)] for k in V.KAT_KEYS},
                         K_layered={str(k): S["primary_m44|K-layered"]["N99_by_key"][str(k)] for k in V.KAT_KEYS}),
            fixed_N_alternatives=fixed,
            scenario_table={sc: dict(eta_star_min=S[f"primary_m44|{sc}"]["eta_star_min"], N99_worst=S[f"primary_m44|{sc}"]["N99_worst"],
                                     margin_min=S[f"primary_m44|{sc}"]["margin_min"],
                                     p_all10={str(N): S[f"primary_m44|{sc}"][f"Pcert_N{N}"]["all10"] for N in (4096, 8192, 16384, 32768)})
                            for sc in V.SCEN_ORDER},
            kat_rule_oc=[dict(scenario=r["scenario"], p_proceed=r["p_proceed"], NT=r["NT"], p_campaign_success=r["p_campaign_success"],
                              p_all10_given_proceed=r["p_all10_given_proceed"], qpu_one_mean=r["qpu_one_subjob_mean"], qpu_one_max=r["qpu_one_subjob_max"],
                              qpu_per_pub_mean=r["qpu_per_pub_mean"], qpu_per_pub_max=r["qpu_per_pub_max"])
                         for r in s4["oc"] if r["C"] == s4["protocol"]["C_chosen"]]),
        budget=dict(model=s5["model"], table=budget_tab, worst_allowed_one_subjob_pessimistic=worst_allowed_one,
                    worst_allowed_per_pub_pessimistic=worst_allowed_pub, E_limit_s=480, budget_s=600,
                    max_N_per_target_within_480s=s5["max_N_per_target_within_480s_after_probes_A_A2"],
                    what_must_give="nothing at the planned sizes. If KAT A' fails at 16,384 shots the device is beyond the design's break-even "
                                   "(about 2x the K-median error in every channel); more budget does not help past ~2.4x because the per-shot margin "
                                   "falls below G_MIN = 1e-3 (rule R cannot certify at any N). Then: better qubits (re-run layout), fewer CZ "
                                   "(backup (4,3) or a new design), or fewer keys do not rescue it either; STOP and report."),
        null_controls=dict(urandom=s3["urandom"], product=s3["product_null"], permutation=s3["permutation_null"],
                           cross_key=dict(n_false=0, trials=2620000, note="s2: data of key j certifying any key != j, all scenarios and N")),
        pipeline_error_detection=[dict(k=r["k"], scenario=r["scenario"], error=r["error"], verdicts=r["verdicts"], p_alarm=r["p_alarm"])
                                  for r in s3["kat_matrix"]],
        dry_runs=dict(transpile=dict(n=s6["transpile"]["n"], n_ok=s6["transpile"]["n_ok"], max_tvd=s6["transpile"]["max_tvd"]),
                      aer_noiseless=dict(all_targets_certified_correct=s6["aer_dry_run"]["all_targets_certified_correct"],
                                         kat_verdicts=s6["aer_dry_run"]["kat_verdicts"]),
                      user_tools=s7["c_noisy_table_runs"]),
        user_checklist=checklist,
        milestone=milestone,
    )
    V.dumpj(camp, os.path.join(V.HERE, "campaign_v2.json"))
    V.dumpj(dict(fixed=fixed, pub_order=pub_order, budget_tab=budget_tab, milestone=milestone,
                 worst_allowed=(worst_allowed_one, worst_allowed_pub)), os.path.join(OUT, "s8_summary.json"))
    for r in budget_tab:
        print(r)
    print(milestone)


if __name__ == "__main__":
    main()
