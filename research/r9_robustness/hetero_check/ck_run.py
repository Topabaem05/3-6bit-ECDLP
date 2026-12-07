"""ck_run.py -- checker runs (resumable).  Usage:
  python -I -B ck_run.py <scenario> <n_devices_or_trials> <worker> <n_workers> <time_cap_s>
Random scenarios (ck_lib.SC): device i (i % n_workers == worker) -> runs/<sc>/dev_<i>.json.
Fixed scenarios (FIXED below): chunk i of 200 campaigns -> runs/<sc>/chunk_<i>.json.
Each file is written atomically; existing files are skipped (resume by re-running the same command)."""
import os
import sys
import time

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402

import ck_lib as K  # noqa: E402

M_PRE = 4000      # pre-job verdict samples per device (device-level P(START) estimate)
T1, T2 = 40, 120  # stage-1 campaigns per device; stage 2 if 0 < successes < T1
CHUNK = 200


def fixed_dev(name):
    km = K.KM
    base = dict(T1=[km["T1"]] * 5, T2=[km["T2"]] * 5, e1=[km["e1"]] * 5, e01=[km["ero"]] * 5, e10=[km["ero"]] * 5,
                e2={e: km["e2"] for e in K.EDGES})
    if name.startswith("B_"):
        return K.uniform_setting({"B_Kmedian": "K-median", "B_x1.5": "K-median-x1.5", "B_x2": "K-median-x2"}[name])
    if name.startswith("D2_tls_q"):
        q = int(name[-1])
        base["T1"][q], base["T2"][q] = 12e-6, 24e-6
    elif name.startswith("D2_cz_"):
        e = (int(name[-2]), int(name[-1]))
        base["e2"][e] = 2.5e-2
    elif name == "D2_ro_ctrl20_r3":
        base["e01"][1], base["e10"][1] = 0.10, 0.30
    elif name == "D_ro_ctrl10_r3":
        base["e01"][1], base["e10"][1] = 0.05, 0.15
    else:
        raise KeyError(name)
    return K.Dev(**base)


FIXED = ["B_Kmedian", "B_x1.5", "B_x2", "D2_tls_q1", "D2_tls_q4", "D2_cz_12", "D2_cz_34", "D2_ro_ctrl20_r3",
         "D_ro_ctrl10_r3"]


def summarize(r, pre_dns, pre_p):
    """per-batch counts (no IDs; key order only)."""
    T = len(r["success"])
    s = lambda a: int(np.sum(a))  # noqa: E731
    rb = r["run_b"]
    out = dict(T=T, start=s(~pre_dns), run_b=s(rb), b_valid=s(r["valid_rep"]), success=s(r["success"]),
               start_and_success=s(r["success"] & ~pre_dns), n_ok_reported=s(r["n_ok_reported"]),
               reported_false=s(r["reported_false"]), raw_false_tables=s(r["n_false_raw"]),
               raw_false_trials=s(r["n_false_raw"] > 0),
               stopA=dict(canary=s(r["canaryA"]), swap=s(r["swapA"]), pipe=s(r["pipeA"]), kf_alarm=s(r["kfA"]),
                          order_guard=s(r["ogA"]), kfg=s(r["kfgA"]), kat_not_cert_only=s(r["kat_nc_only"])),
               invalidB_among_runb=dict(replica_wrong=s(rb & r["rep_wrong"]), replica_nc=s(rb & r["rep_nc"]),
                                        kf_alarm=s(rb & r["kfB"]), kfg=s(rb & r["kfgB"]), canary=s(rb & r["canB"]),
                                        order_guard=s(rb & r["ogB"]), any=s(rb & ~r["validB"])),
               pre=dict(dns=s(pre_dns), p1=s(pre_p["p1"]), p2=s(pre_p["p2"]), p3=s(pre_p["p3"]), p4=s(pre_p["p4"])),
               twobytwo=dict(start_succ=s(~pre_dns & r["success"]), start_fail=s(~pre_dns & ~r["success"]),
                             dns_succ=s(pre_dns & r["success"]), dns_fail=s(pre_dns & ~r["success"])),
               kfgA_logE_max=float(np.nanmax(r["kfA_logE"])))
    return out


def device_record(name, i):
    rng_dev = np.random.default_rng(K.seed_of(f"dev|{name}|{i}"))
    devA, devB, info = K.draw_device(name, rng_dev)
    names = K.CAMP_CIRCS + K.PRE_CIRCS
    LA = K.device_laws(devA, names)
    LB = K.device_laws(devB, K.CAMP_CIRCS) if devB is not None else LA
    etaA = [K.eta_star(LA[f"d{d}"], d) for d in K.KEYS]
    etaB = [K.eta_star(LB[f"d{d}"], d) for d in K.KEYS]
    rng_pre = np.random.default_rng(K.seed_of(f"pre|{name}|{i}"))
    pj = K.prejob_sample(LA, M_PRE, rng_pre)
    rec = dict(scenario=name, i=i, info=info, devA=devA.to_dict(), devB=devB.to_dict() if devB else None,
               eta_min_A=min(etaA), eta_min_B=min(etaB), eta_min=min(min(etaA), min(etaB)),
               kf_mi=K.kf_mi(LA["KF"]), kf0_cell0=float(LA["KF0"][0]), score_A=K.score(devA),
               p_start_mc=float(1 - pj["dns"].mean()), pre_rates=dict(p1=float(pj["p1"].mean()), p2=float(pj["p2"].mean()),
                                                                   p3=float(pj["p3"].mean()), p4=float(pj["p4"].mean())),
               pre_means=dict(s2=pj["mean_s2"], s3=pj["mean_s3"], s4=pj["mean_s4"]))
    stages = []
    for st, T in ((1, T1), (2, T2)):
        if st == 2 and not (0 < stages[0]["success"] < T1):
            break
        rng_c = np.random.default_rng(K.seed_of(f"camp|{name}|{i}|{st}"))
        r = K.run_campaigns(LA, LB, T, rng_c)
        pc = K.prejob_sample(LA, T, rng_c)
        stages.append(summarize(r, pc["dns"], pc))
    rec["stages"] = stages
    return rec


def main():
    name, n, w, nw, cap = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]), float(sys.argv[5])
    t0 = time.time()
    d = os.path.join(HERE, "runs", name)
    os.makedirs(d, exist_ok=True)
    if name in FIXED:
        dev = fixed_dev(name)
        L = K.device_laws(dev, K.CAMP_CIRCS + K.PRE_CIRCS)
        info = dict(eta_min=min(K.eta_star(L[f"d{k}"], k) for k in K.KEYS), kf0_cell0=float(L["KF0"][0]),
                    kf_mi=K.kf_mi(L["KF"]))
        nch = (n + CHUNK - 1) // CHUNK
        for ci in range(nch):
            if ci % nw != w:
                continue
            p = os.path.join(d, f"chunk_{ci:03d}.json")
            if os.path.exists(p):
                continue
            if time.time() - t0 > cap:
                print("time cap", flush=True)
                return
            rng = np.random.default_rng(K.seed_of(f"fixed|{name}|{ci}"))
            T = min(CHUNK, n - ci * CHUNK)
            r = K.run_campaigns(L, L, T, rng)
            pc = K.prejob_sample(L, T, rng)
            K.dumpj(dict(scenario=name, chunk=ci, info=info, dev=dev.to_dict(), summary=summarize(r, pc["dns"], pc)), p)
            print(name, "chunk", ci, "succ", int(r["success"].sum()), "/", T, "sec", round(time.time() - t0), flush=True)
    else:
        for i in range(n):
            if i % nw != w:
                continue
            p = os.path.join(d, f"dev_{i:04d}.json")
            if os.path.exists(p):
                continue
            if time.time() - t0 > cap:
                print("time cap", flush=True)
                return
            rec = device_record(name, i)
            K.dumpj(rec, p)
            s1 = rec["stages"][0]
            print(name, "dev", i, "succ", s1["success"], "/", s1["T"], "eta_min", round(rec["eta_min"], 4),
                  "sec", round(time.time() - t0), flush=True)
    print("done", name, round(time.time() - t0), flush=True)


if __name__ == "__main__":
    main()
