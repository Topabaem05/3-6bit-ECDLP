"""s3_oc.py -- operating characteristic of campaign v3 under rule S (frozen v2), exact dmsim laws of the 12 files
delivered by W6b (L-direct / T5 / (4,4)), 9 noise scenarios (SPEC 6/8 + W5 degradations x1.5, x2, x2.5).

Protocol simulated exactly as pre-registered (w7lib.gate_decision / job_b_validity, the same functions the user tools
call): Job A (2 KATs x 8,192, rule S, eta_hat of the certified key) -> STOP / A' (2 x 16,384, fresh) / N_T from the
W6a eta_hat table (mean of the two KAT eta_hat, cap 40,960) -> Job B (10 targets + 2 KAT replicas x N_T, rule S).
Per-shot data are i.i.d. (index split == independent multinomials, W6a sample_split).  The order guard is not exercised
here (i.i.d. rows; its false-alarm rate is measured in s1_bitarray.py).  The bit-order canary of the calibration
circuits (CALA / CALB, exact dmsim laws of each scenario) IS part of the simulated decisions in Jobs A and B.  The key of each file comes from the
referee-side simulation truth (s0, noiseless match); the analyst-side functions never see it.
Also: fixed-N single-job alternatives (N = 5,120 [W6a N_S], 8,192, 16,384, 40,960) per key, which include a forced
look at x2 / x2.5 at the cap (false-certification stress where the gate would STOP); sensitivity of the protocol to
the eta aggregation (min instead of mean) and to the cap (65,536, which criterion E does not allow).
Rule R (W2) is evaluated on every Job B table as a diagnostic only.
Output: out/s3_oc.json
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s3_oc.py [workers] [trials]
"""
import json
import os
import sys
import time
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402
import w7lib as L  # noqa: E402

S, D = L.S, L.D
CHUNK = 2000


def decide_tables(rs, Q, N, T, rng, with_r=False):
    """T i.i.d. tables of N shots from law Q (index split) -> cert_key (T,), d_hat (T,), eta of d_hat (T,), ruleR."""
    ck, dh, eta, rR = [], [], [], []
    for a in range(0, T, CHUNK):
        m = min(CHUNK, T - a)
        full, d0, d1 = S.sample_split(Q, N, m, rng, rs.split_num, rs.split_den)
        r = rs.decide_batch(full, d0, d1, return_pairs=False)
        e, dec = L.eta_hat_batch(full, r["d_hat"])
        ck.append(r["cert_key"])
        dh.append(r["d_hat"])
        eta.append(e)
        if with_r:
            rR.append(np.where(dec["certified_R"], dec["d_hat"], 0))
    out = dict(cert_key=np.concatenate(ck), d_hat=np.concatenate(dh), eta=np.concatenate(eta))
    if with_r:
        out["ruleR_cert_key"] = np.concatenate(rR)
    return out


def simulate_protocol(args):
    sc, T, eta_agg, cap, tag = args
    L.ETA_AGG = eta_agg
    rs = L.rule_s()
    truth = L.sim_truth()
    targets, kats = L.delivered_ids()
    Q = L.laws(sc)
    rng = np.random.default_rng(L.seed_of(f"s3oc|{sc}|{eta_agg}|{cap}|{tag}"))
    t0 = time.time()
    # bit-order canary of the calibration circuits (exact dmsim CAL laws of this scenario), Job A and Job B
    rngc = np.random.default_rng(L.seed_of(f"s3can|{sc}|{eta_agg}|{cap}|{tag}"))
    canA = np.ones(T, bool)
    canB = np.ones(T, bool)
    for name in L.CAL_IDS:
        P = L.dmsim.BranchDM(L.noise_of(sc)).run_ops(L.cal_ops(name)).probs256()
        q = D.records_to_uv(P, 4, 4, strict=True, tol=1e-9).ravel()
        q = q / q.sum()
        cell = L.pattern_cell(L.CAL_PATTERNS[name])
        canA &= rngc.multinomial(L.N_CAL_A, q, size=T).argmax(1) == cell
        canB &= rngc.multinomial(L.N_CAL_B, q, size=T).argmax(1) == cell
    # ---------------- Job A
    A = {c: decide_tables(rs, Q[c], L.N_KAT, T, rng) for c in kats}
    verdA = np.array([[L.kat_verdict(int(A[c]["cert_key"][t]), truth[c]) for c in kats] for t in range(T)])
    decisions = []
    a2_idx = []
    for t in range(T):
        d = L.gate_decision("A", list(verdA[t]), [A[c]["eta"][t] for c in kats], cap, canary=bool(canA[t]))
        decisions.append(d)
        if d["action"] == "RUN_A2":
            a2_idx.append(t)
    a2_idx = np.array(a2_idx, dtype=int)
    verdA2 = {}
    if len(a2_idx):
        A2 = {c: decide_tables(rs, Q[c], L.N_A2, len(a2_idx), rng) for c in kats}
        for i, t in enumerate(a2_idx):
            v = [L.kat_verdict(int(A2[c]["cert_key"][i]), truth[c]) for c in kats]
            verdA2[t] = v
            decisions[t] = dict(L.gate_decision("A2", v, [A2[c]["eta"][i] for c in kats], cap), via="A2")
    NT = np.array([d.get("N_T", 0) if d["action"] == "RUN_B" else 0 for d in decisions])
    # ---------------- Job B
    all10 = np.zeros(T, bool)
    per_key_ok = {truth[c]: np.zeros(T, bool) for c in targets}
    false_tgt = 0
    false_rep = 0
    invalid = np.zeros(T, bool)
    warn = np.zeros(T, bool)
    rR_all10 = np.zeros(T, bool)
    rR_false = 0
    n_tables_B = 0
    for n in sorted(set(NT[NT > 0])):
        idx = np.where(NT == n)[0]
        m = len(idx)
        res = {c: decide_tables(rs, Q[c], int(n), m, rng, with_r=(c in targets)) for c in targets + kats}
        n_tables_B += m * (len(targets) + len(kats))
        rep_v = np.array([[L.kat_verdict(int(res[c]["cert_key"][i]), truth[c]) for c in kats] for i in range(m)])
        val = np.array([L.job_b_validity(list(rep_v[i]), canary=bool(canB[idx[i]])) for i in range(m)])
        invalid[idx] = val == "TARGETS_INVALID"
        warn[idx] = val == "TARGETS_VALID_WITH_WARNING"
        ok = np.ones(m, bool)
        okR = np.ones(m, bool)
        for c in targets:
            ck = res[c]["cert_key"]
            good = ck == truth[c]
            per_key_ok[truth[c]][idx] = good & (val != "TARGETS_INVALID")
            ok &= good
            false_tgt += int(((ck > 0) & (ck != truth[c])).sum())
            rk = res[c]["ruleR_cert_key"]
            okR &= rk == truth[c]
            rR_false += int(((rk > 0) & (rk != truth[c])).sum())
        for c in kats:
            ck = res[c]["cert_key"]
            false_rep += int(((ck > 0) & (ck != truth[c])).sum())
        all10[idx] = ok & (val != "TARGETS_INVALID")
        rR_all10[idx] = okR
    false_kat_A = int(sum(((A[c]["cert_key"] > 0) & (A[c]["cert_key"] != truth[c])).sum() for c in kats))
    false_kat_A2 = sum(int(v != "PASS" and v != "NOT_CERTIFIED") for vv in verdA2.values() for v in vv)
    # ---------------- QPU seconds per trial
    cache = {}
    qpu = {k: np.zeros(T) for k in ("base_one", "base_per_pub", "pess_one", "pess_per_pub")}
    for t in range(T):
        key = (int(NT[t]), t in verdA2)
        if key not in cache:
            jobs = L.jobs_for_path(key[0] or None, key[1])
            cache[key] = {"base_one": L.path_cost(jobs, L.BASE, False), "base_per_pub": L.path_cost(jobs, L.BASE, True),
                          "pess_one": L.path_cost(jobs, L.PESS, False), "pess_per_pub": L.path_cost(jobs, L.PESS, True)}
        for k in qpu:
            qpu[k][t] = cache[key][k]
    stop_reasons = {}
    for d in decisions:
        if d["action"] != "RUN_B":
            r = d.get("reason", d["action"]).split(":")[0][:60]
            stop_reasons[r] = stop_reasons.get(r, 0) + 1
    nt_hist = {str(int(n)): int((NT == n).sum()) for n in sorted(set(NT))}
    proceed = NT > 0
    vA_hist = {}
    for t in range(T):
        k = "|".join(verdA[t])
        vA_hist[k] = vA_hist.get(k, 0) + 1
    out = dict(scenario=sc, trials=T, eta_agg=eta_agg, cap=cap, tag=tag,
               p_proceed=float(proceed.mean()), p_A2=float(len(a2_idx) / T), N_T_hist=nt_hist, stop_reasons=stop_reasons,
               kat_A_verdicts=vA_hist,
               p_all10=float(all10.mean()), p_all10_wilson=S.wilson(int(all10.sum()), T),
               p_all10_given_proceed=float(all10[proceed].mean()) if proceed.any() else None,
               p_cert_by_key={str(k): float(v.mean()) for k, v in sorted(per_key_ok.items())},
               min_p_cert_key=float(min(v.mean() for v in per_key_ok.values())),
               false_cert_targets=false_tgt, false_cert_kat_replicas_B=false_rep, false_cert_kat_A=false_kat_A,
               false_cert_kat_A2=false_kat_A2, n_target_tables_B=int(proceed.sum()) * len(targets),
               n_tables_total=int(2 * T + 2 * len(a2_idx) + n_tables_B),
               targets_invalid=int(invalid.sum()), replica_warning=int(warn.sum()),
               canary_false_alarms_A=int((~canA).sum()), canary_false_alarms_B=int((~canB[proceed]).sum()),
               ruleR_diag=dict(p_all10=float(rR_all10.mean()), false_cert_targets=rR_false),
               qpu_s={k: dict(mean=float(v.mean()), max=float(v.max()), p95=float(np.quantile(v, 0.95))) for k, v in qpu.items()},
               sec=time.time() - t0)
    print(f"{sc:14s} {eta_agg:4s} cap {cap:5d} {tag:6s} proceed {out['p_proceed']:.4f} A2 {out['p_A2']:.3f} "
          f"all10 {out['p_all10']:.4f} min_key {out['min_p_cert_key']:.4f} false {false_tgt}/{false_rep}/{false_kat_A} "
          f"NT {nt_hist} qpu(base1) {out['qpu_s']['base_one']['mean']:.1f}/{out['qpu_s']['base_one']['max']:.1f} "
          f"{out['sec']:.0f}s", flush=True)
    return out


def fixed_n(args):
    sc, N, T = args
    rs = L.rule_s()
    truth = L.sim_truth()
    targets, _ = L.delivered_ids()
    Q = L.laws(sc)
    rng = np.random.default_rng(L.seed_of(f"s3fix|{sc}|{N}"))
    ok = np.ones(T, bool)
    pk = {}
    false = 0
    for c in targets:
        r = decide_tables(rs, Q[c], N, T, rng)
        g = r["cert_key"] == truth[c]
        pk[str(truth[c])] = float(g.mean())
        ok &= g
        false += int(((r["cert_key"] > 0) & (r["cert_key"] != truth[c])).sum())
    out = dict(scenario=sc, N=N, trials=T, p_all10=float(ok.mean()), min_p_key=min(pk.values()), p_by_key=pk,
               false_cert=false, n_tables=T * len(targets))
    print(f"fixed {sc:14s} N {N:6d} all10 {out['p_all10']:.4f} min {out['min_p_key']:.4f} false {false}", flush=True)
    return out


def main():
    nw = int(sys.argv[1]) if len(sys.argv) > 1 else 12
    T = int(sys.argv[2]) if len(sys.argv) > 2 else 10000
    t0 = time.time()
    jobs = [(sc, T, "mean", L.N_CAP_STATIC, "main") for sc in L.SCENARIOS]
    sens = [(sc, max(2000, T // 2), "min", L.N_CAP_STATIC, "sens") for sc in ("K-median", "K-layered", "K-slow", "K-mcm5", "K-median-x1.5")]
    sens += [(sc, max(2000, T // 2), "mean", 65536, "sens") for sc in ("K-layered", "K-mcm5", "K-median-x1.5")]
    fixed = [(sc, N, 2000) for sc in L.SCENARIOS for N in (5120, 8192, 16384, 40960)]
    with Pool(nw) as pool:
        main_rows = pool.map(simulate_protocol, jobs + sens, chunksize=1)
        fix_rows = pool.map(fixed_n, fixed, chunksize=1)
    prot = [r for r in main_rows if r["tag"] == "main"]
    tot_false = sum(r["false_cert_targets"] + r["false_cert_kat_replicas_B"] + r["false_cert_kat_A"] + r["false_cert_kat_A2"]
                    for r in main_rows) + sum(r["false_cert"] for r in fix_rows)
    tot_tables = sum(r["n_tables_total"] for r in main_rows) + sum(r["n_tables"] for r in fix_rows)
    out = dict(design=L.DESIGN, prereg_sha256=L.sha256_file(L.PREREG_PATH), trials_per_scenario=T,
               protocol=dict(N_KAT=L.N_KAT, N_A2=L.N_A2, cap=L.N_CAP_STATIC, eta_agg="mean", NT_grid=L.NT_GRID),
               protocol_rows=prot, sensitivity_rows=[r for r in main_rows if r["tag"] == "sens"], fixed_rows=fix_rows,
               false_certifications_total=tot_false, tables_total=tot_tables,
               false_cert_wilson95_upper=S.wilson(0, tot_tables)[1] if tot_false == 0 else None,
               milestone_D=dict(scenario="K-median", p_all10=prot[0]["p_all10"], min_p_cert_key=prot[0]["min_p_cert_key"],
                                trials=T, meets_0p9=prot[0]["min_p_cert_key"] >= 0.9),
               sec=time.time() - t0)
    L.dumpj(out, os.path.join(L.OUT, "s3_oc.json"))
    print("false certifications total", tot_false, "of", tot_tables, "tables; sec", round(out["sec"], 1))


if __name__ == "__main__":
    main()
