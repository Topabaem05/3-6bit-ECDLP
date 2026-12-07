"""s4_nulls.py -- null laws at the registered N_T = 8,192 (MILESTONE_H H5 empirical part; task item 4).

Simulation only.  Rule S v3 (pinned) on count tables drawn i.i.d. with the pre-registered index split (D0 ~ Mult(n0, Q),
D1 ~ Mult(n1, Q)); the order guard is NOT applied (it can only block, so omitting it is conservative).
Nulls (each >= 10^5 tables):
  U    uniform law                                                                       -> any certification = false
  PM   product of the marginals of each target law (K-median and K-layered; 10 laws x 10^4) -> any certification = false
  OK   other-key noisy-circuit data: data from the noisy law of the circuit with key d, every setting (9), every key
       (10 x 10^4 per setting); for every hypothesis j != d these data are a null -> certification of j != d = false
  KF   KF's noisy law in every setting (9 x 10^5) -> any certification = false; also the KF alarm rate (certification or
       independence e-value >= 1/alpha2) = the KF-caused false-STOP probability of the gate
  KF0  diagnostic only (not a delivered circuit): X1's pure-identity control KF0, whose noisy law has a model-made
       readout-coupling u-v dependence (10^4 per setting): KF alarm rate
Output: out/s4_nulls.json (aggregates; per-key values in KEY order only; no file IDs)
Run: OMP_NUM_THREADS=1 /Users/topamini/code/양자연구/.venv/bin/python -I s4_nulls.py [workers] [scale]
"""
import os
import sys
import time
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402
import w11lib as L  # noqa: E402
import w11sim as WS  # noqa: E402

N = 8192
BATCH = 1000


def law(kind, setting, d):
    if kind == "U":
        return np.full(256, 1 / 256)
    tg, kt, kf = L.key_laws(setting)
    if kind == "PM":
        M = tg[d].reshape(16, 16)
        return np.outer(M.sum(1), M.sum(0)).ravel()
    if kind == "OK":
        return tg[d]
    if kind == "KF":
        return kf
    if kind == "KF0":
        z = np.load(os.path.join(L.W8, "out", "kf0_laws_dmsim.npz"))
        key = [k for k in z.files if k.startswith("KF0") and k.endswith("|" + setting)]
        P = np.asarray(z[key[0]], float).ravel()
        return np.clip(P, 0, None) / np.clip(P, 0, None).sum()
    raise ValueError(kind)


def task(args):
    kind, setting, d, n, tag = args
    S, rs = L.rule()
    Q = law(kind, setting, d)
    rng = np.random.default_rng(L.seed_of(tag))
    out = dict(kind=kind, setting=setting, d=d, tables=0, cert_any=0, false_cert=0, indep_reject=0, kf_alarm=0,
               max_logEI=-np.inf, max_pair_margin=-np.inf, max_npass=0, max_pair_margin_wrong=-np.inf)
    done = 0
    while done < n:
        T = min(BATCH, n - done)
        full, d0, d1 = S.sample_split(Q, N, T, rng, rs.split_num, rs.split_den)
        r = rs.decide_batch(full, d0, d1, return_pairs=False)
        ck = r["cert_key"]
        out["tables"] += T
        out["cert_any"] += int((ck != 0).sum())
        if kind == "OK":
            out["false_cert"] += int(((ck != 0) & (ck != d)).sum())
            Lm = r["pair_min_log_e"].copy()
            Lm[:, d - 1] = -np.inf
            out["max_pair_margin_wrong"] = max(out["max_pair_margin_wrong"], float(Lm.max() - rs.thr1))
        else:
            out["false_cert"] += int((ck != 0).sum())
            out["max_pair_margin_wrong"] = max(out["max_pair_margin_wrong"], float(r["pair_margin"].max()))
        out["indep_reject"] += int(r["indep_reject"].sum())
        out["kf_alarm"] += int((r["certified"] | r["indep_reject"]).sum())
        out["max_logEI"] = max(out["max_logEI"], float(r["log_EI"].max()))
        out["max_pair_margin"] = max(out["max_pair_margin"], float(r["pair_margin"].max()))
        out["max_npass"] = max(out["max_npass"], int(r["n_pass"].max()))
        done += T
    return out


def main():
    nw = int(sys.argv[1]) if len(sys.argv) > 1 else 8
    scale = float(sys.argv[2]) if len(sys.argv) > 2 else 1.0
    t0 = time.time()
    c, csha = WS.load_campaign()
    assert c["N_T"] == N
    n1 = int(100000 * scale)
    jobs = []
    for i in range(0, n1, 10000):
        jobs.append(("U", "none", None, min(10000, n1 - i), f"s4|U|{i}"))
    for s in ("K-median", "K-layered"):
        for d in range(1, 11):
            jobs.append(("PM", s, d, n1 // 10, f"s4|PM|{s}|{d}"))
    for s in L.SETTINGS:
        for d in range(1, 11):
            jobs.append(("OK", s, d, n1 // 10, f"s4|OK|{s}|{d}"))
        for i in range(0, n1, 10000):
            jobs.append(("KF", s, None, min(10000, n1 - i), f"s4|KF|{s}|{i}"))
        jobs.append(("KF0", s, None, max(1000, n1 // 10), f"s4|KF0|{s}"))
    with Pool(nw) as pool:
        rows = pool.map(task, jobs, chunksize=1)
    agg = {}
    for r in rows:
        k = (r["kind"], r["setting"])
        a = agg.setdefault(k, dict(kind=r["kind"], setting=r["setting"], tables=0, cert_any=0, false_cert=0,
                                   indep_reject=0, kf_alarm=0, max_logEI=-np.inf, max_pair_margin=-np.inf, max_npass=0,
                                   max_pair_margin_wrong=-np.inf, by_key_tables={}, by_key_false={}))
        for f in ("tables", "cert_any", "false_cert", "indep_reject", "kf_alarm"):
            a[f] += r[f]
        for f in ("max_logEI", "max_pair_margin", "max_pair_margin_wrong"):
            a[f] = max(a[f], r[f])
        a["max_npass"] = max(a["max_npass"], r["max_npass"])
        if r["d"] is not None:
            a["by_key_tables"][r["d"]] = a["by_key_tables"].get(r["d"], 0) + r["tables"]
            a["by_key_false"][r["d"]] = a["by_key_false"].get(r["d"], 0) + r["false_cert"]
    out_rows = []
    for (kind, s), a in sorted(agg.items()):
        if a["by_key_tables"]:
            a["tables_by_key_in_key_order"] = [a["by_key_tables"][d] for d in range(1, 11)]
            a["false_cert_by_key_in_key_order"] = [a["by_key_false"][d] for d in range(1, 11)]
        a.pop("by_key_tables")
        a.pop("by_key_false")
        a["kf_alarm_rate"] = a["kf_alarm"] / a["tables"]
        a["kf_alarm_rate_wilson95"] = L.wilson(a["kf_alarm"], a["tables"])
        out_rows.append(a)
        print(kind, s, "tables", a["tables"], "false", a["false_cert"], "indep_rej", a["indep_reject"], "max logEI",
              round(a["max_logEI"], 2), "max pair margin (wrong)", round(a["max_pair_margin_wrong"], 2), flush=True)
    totals = {k: dict(tables=sum(r["tables"] for r in out_rows if r["kind"] == k),
                      false_cert=sum(r["false_cert"] for r in out_rows if r["kind"] == k))
              for k in ("U", "PM", "OK", "KF", "KF0")}
    S, rs = L.rule()
    out = dict(campaign_sha256=csha, N=N, thresholds=dict(pair=rs.thr1, indep=rs.thr2), rows=out_rows, totals=totals,
               all_zero_false=all(r["false_cert"] == 0 for r in out_rows if r["kind"] != "KF0"),
               note=("count-level i.i.d. tables with the registered index split; order guard not applied (conservative). "
                     "KF0 rows are a diagnostic of a non-delivered circuit.  max_pair_margin_wrong = largest (min pair "
                     "log e-value - threshold) over wrong keys; < 0 means no wrong key came close to passing all 9 pair "
                     "tests."),
               sec=round(time.time() - t0, 1))
    L.dumpj(out, os.path.join(L.OUT, "s4_nulls.json"))
    print("totals", totals, "| all zero", out["all_zero_false"], "| sec", out["sec"])


if __name__ == "__main__":
    main()
