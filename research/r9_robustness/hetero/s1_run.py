"""s1_run.py -- run one scenario of the hetero track in resumable chunks (at most 2 worker processes).

Per device (random scenarios) or per campaign chunk (fixed scenarios):
  * exact laws of the 15 campaign circuits + 4 pre-job circuits (hlib.HBranchDM) for Job A (and the pre-job) and,
    with A->B drift, a second set for Job B;
  * pre-job: exact P(START) (rules P1-P4; P0 / P5 assumed to pass) and one sampled verdict per campaign;
  * M1 campaigns through the pinned v4.1 decision path (v41sim.run_batch, Job B simulated for every trial, reported
    outcomes only where the gate says RUN_B); if 0 < successes < M1, M2 more campaigns (refinement, used for the
    per-device P(success) only).
Writes out/runs/<scenario>/chunk_<i>.json (aggregates per device, key order only).  Existing chunks are skipped.
Run: OMP_NUM_THREADS=1 python -I -B s1_run.py <scenario> [n_devices or campaigns] [workers<=2] [chunk] [max_sec]
"""
import os
import sys
import time
from multiprocessing import get_context

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402

import hlib as H  # noqa: E402
import scenarios as SC  # noqa: E402

M1 = 40
M2 = 160
FIXED_CHUNK = 250


def counts(arr, mask=None):
    a = np.asarray(arr)
    if mask is not None:
        a = a[mask]
    return int(a.sum())


def summarize_campaigns(ca, pj):
    """aggregates of T campaigns (one device) + the sampled pre-job verdicts."""
    T = len(ca["success"])
    run = ca["run_b"]
    st = pj["start"]
    s = ca["success"]
    out = dict(
        T=T, n_run_b=counts(run), n_valid=counts(ca["valid"] & run), n_success=counts(s),
        n_partial=counts(ca["partial"]), n_fc_reported=counts(ca["fc_reported"]),
        sum_ok_reported=int(ca["n_ok_reported"].sum()), sum_false_reported=int(ca["n_false_reported"].sum()),
        sum_false_raw=int(ca["n_false_raw"].sum()), n_target_tables_raw=int(10 * T),
        sum_ok_raw=int(ca["n_ok_raw"].sum()),
        per_key_ok_raw=[int(x) for x in ca["per_key_ok_raw"].sum(0)],
        per_key_false_raw=[int(x) for x in ca["per_key_false_raw"].sum(0)],
        stopA=dict(canary=counts(ca["stopA_canary"]), kat=counts(ca["stopA_kat"]), kat_swap=counts(ca["stopA_swap"]),
                   kat_pipeline=counts(ca["stopA_pipe"]), kat_not_certified=counts(ca["stopA_kat_not_cert"]),
                   kf_alarm=counts(ca["stopA_kf"]), order_guard=counts(ca["stopA_og"]), kf_g=counts(ca["stopA_kfg"]),
                   kf_g_only=counts(ca["stopA_kfg"] & ~(ca["stopA_canary"] | ca["stopA_kat"] | ca["stopA_kf"] |
                                                        ca["stopA_og"]))),
        invalidB=dict(canary=counts(ca["invB_canary"], run), replica=counts(ca["invB_replica"], run),
                      kf_alarm=counts(ca["invB_kf"], run), order_guard=counts(ca["invB_og"], run),
                      kf_g=counts(ca["invB_kfg"], run)),
        prejob=dict(n_start=counts(st), start_success=counts(st & s), start_fail=counts(st & ~s),
                    dns_success=counts(~st & s), dns_fail=counts(~st & ~s),
                    start_and_success=counts(st & s), dns_reasons={k: counts(v) for k, v in pj["by"].items()},
                    kf0_frac_expected_mean=float(np.mean(pj["report"]["KF0_frac_expected"])),
                    calz_err_rate_mean=float(np.mean(pj["report"]["CALZ_err_rate"]))))
    return out


def device_task(args):
    name, i = args
    sc = SC.ALL[name]
    t0 = time.time()
    rng = np.random.default_rng(H.seed_of(f"hetero|dev|{name}|{i}"))
    dev = H.draw_device(sc, rng)
    lawsA = H.device_laws(H.to_noise(dev["pA"], sc))
    lawsB = H.device_laws(H.to_noise(dev["pB"], sc), H.CAMPAIGN_CIRCS) if sc.get("drift_AB") else lawsA
    t_laws = time.time() - t0
    ex = H.prejob_exact(lawsA)
    eta = [H.eta_star(lawsA[f"d{d}"], d) for d in H.KEYS]
    etaB = [H.eta_star(lawsB[f"d{d}"], d) for d in H.KEYS] if sc.get("drift_AB") else None
    b = H.run_campaigns(lawsA, lawsB, M1, f"hetero|camp|{name}|{i}|1")
    ca = H.campaign_arrays(b)
    pj = H.prejob_sample(lawsA, M1, np.random.default_rng(H.seed_of(f"hetero|pre|{name}|{i}|1")))
    s1 = summarize_campaigns(ca, pj)
    n_s, n_t = s1["n_success"], s1["T"]
    s2 = None
    if 0 < n_s < M1:
        b2 = H.run_campaigns(lawsA, lawsB, M2, f"hetero|camp|{name}|{i}|2")
        ca2 = H.campaign_arrays(b2)
        pj2 = H.prejob_sample(lawsA, M2, np.random.default_rng(H.seed_of(f"hetero|pre|{name}|{i}|2")))
        s2 = summarize_campaigns(ca2, pj2)
        n_s += s2["n_success"]
        n_t += s2["T"]
    kf = lawsA["KF"].reshape(16, 16)
    return dict(scenario=name, device=i, params_A=H.params_summary(dev["pA"]),
                params_B=H.params_summary(dev["pB"]) if sc.get("drift_AB") else None, info=dev["info"],
                prejob_exact=ex, eta_star_by_key=[e[0] for e in eta], limit_decision_ok=[e[1] == d for e, d in
                                                                                        zip(eta, H.KEYS)],
                eta_star_B_by_key=[e[0] for e in etaB] if etaB else None,
                kf_mi=float(H.L8.mutual_information(kf)), kf0_p_expected=float(lawsA["KF0"][0]),
                stage1=s1, stage2=s2, p_success_est=n_s / n_t, n_success_all=n_s, n_campaigns_all=n_t,
                sec=dict(laws=t_laws, total=time.time() - t0))


def fixed_noise(sc):
    if "setting" in sc:
        return H.setting_noise(sc["setting"])
    nz = H.setting_noise("K-median")
    if "defect" in sc:
        df = sc["defect"]
        if df["kind"] == "tls":
            nz.T1[df["q"]] = df["T1"]
            nz.T2[df["q"]] = df["T2"]
        elif df["kind"] == "cz":
            nz.e2[tuple(df["edge"])] = df["e2"]
        elif df["kind"] == "ro":
            nz.e01[df["q"]] = df["e01"]
            nz.e10[df["q"]] = df["e10"]
        return nz
    e01, e10 = sc["asym_fixed"]
    nz.e01 = [e01] * 5
    nz.e10 = [e10] * 5
    return nz


def fixed_task(args):
    name, i, T = args
    sc = SC.ALL[name]
    t0 = time.time()
    laws = H.device_laws(fixed_noise(sc))
    b = H.run_campaigns(laws, laws, T, f"hetero|fixed|{name}|{i}")
    ca = H.campaign_arrays(b)
    pj = H.prejob_sample(laws, T, np.random.default_rng(H.seed_of(f"hetero|fixedpre|{name}|{i}")))
    s1 = summarize_campaigns(ca, pj)
    out = dict(scenario=name, chunk=i, stage1=s1, sec=time.time() - t0)
    if i == 0:
        out.update(prejob_exact=H.prejob_exact(laws), eta_star_by_key=[H.eta_star(laws[f"d{d}"], d)[0] for d in H.KEYS],
                   kf_mi=float(H.L8.mutual_information(laws["KF"].reshape(16, 16))),
                   kf0_p_expected=float(laws["KF0"][0]), params=fixed_noise(sc).as_dict())
    return out


def _init():
    H.ctx()
    H.circuits()


def main():
    name = sys.argv[1]
    sc = SC.ALL[name]
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 0
    if n <= 0:
        n = sc.get("T", 2000) if sc["type"] == "fixed" else 250
    nw = min(2, int(sys.argv[3]) if len(sys.argv) > 3 else 2)
    chunk = int(sys.argv[4]) if len(sys.argv) > 4 else 10
    max_sec = float(sys.argv[5]) if len(sys.argv) > 5 else 840.0
    d = os.path.join(H.OUT, "runs", name.replace("/", "_"))
    os.makedirs(d, exist_ok=True)
    t0 = time.time()
    if sc["type"] == "fixed":
        tasks = [(name, i, min(FIXED_CHUNK, n - i * FIXED_CHUNK)) for i in range((n + FIXED_CHUNK - 1) // FIXED_CHUNK)]
        jobs = [(k, tasks[2 * k:2 * k + 2]) for k in range((len(tasks) + 1) // 2)]
        fn = fixed_task
    else:
        jobs = [(k, [(name, i) for i in range(k * chunk, min(n, (k + 1) * chunk))]) for k in range((n + chunk - 1) // chunk)]
        fn = device_task
    todo = [(k, a) for k, a in jobs if not os.path.exists(os.path.join(d, f"chunk_{k:04d}.json"))]
    print(name, "chunks", len(jobs), "todo", len(todo), flush=True)
    with get_context("fork").Pool(nw, initializer=_init) as pool:
        for k, a in todo:
            if time.time() - t0 > max_sec:
                print("time budget reached; resume later", flush=True)
                break
            res = pool.map(fn, a, chunksize=1)
            H.dumpj(dict(scenario=name, chunk=k, items=res), os.path.join(d, f"chunk_{k:04d}.json"))
            if sc["type"] == "fixed":
                for r in res:
                    s = r["stage1"]
                    print(f"chunk {k}/{r['chunk']} T {s['T']} succ {s['n_success']} runB {s['n_run_b']} "
                          f"start {s['prejob']['n_start']} sec {time.time() - t0:.0f}", flush=True)
            else:
                ps = [r["p_success_est"] for r in res]
                print(f"chunk {k} devices {len(res)} mean P {np.mean(ps):.3f} good {np.mean(np.array(ps) >= 0.9):.2f}"
                      f" fc {sum(r['stage1']['n_fc_reported'] for r in res)} sec {time.time() - t0:.0f}", flush=True)
    done = sum(os.path.exists(os.path.join(d, f"chunk_{k:04d}.json")) for k, _ in jobs)
    print(name, "done chunks", done, "/", len(jobs), "sec", round(time.time() - t0, 1), flush=True)


if __name__ == "__main__":
    main()
