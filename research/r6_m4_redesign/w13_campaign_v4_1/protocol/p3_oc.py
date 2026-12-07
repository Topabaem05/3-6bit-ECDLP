"""p3_oc.py -- end-to-end operating characteristic of campaign v4.1 (protocol part) vs rev 1 on the SAME samples.

Simulation only.  Honest noise (exact dmsim laws of the 13 delivered circuits + CALA..CALD), every trial walks
A -> gate -> (RUN_B) -> B -> referee (v41sim.py: rule S v3, order guard, canaries, KF alarm, KAT verdicts, strict replica,
plus KF-G at A and B and a fresh uniformly random Job B submission order per campaign).  H3 scenarios K-median,
K-layered, K-median x1.5 with >= 10^4 campaigns each (H3 thresholds 0.99 / 0.95 / 0.90 on P(all 10 certified
correct, no false certification, no invalidation)); K-good, K-slow, K-mcm3, K-mcm5, x2, x2.5 with 2,000 each.
Output: out/p3_oc.json (aggregates, key order only).  Run: OMP_NUM_THREADS=1 python -I -B p3_oc.py [workers] [main] [other]
"""
import os
import sys
import time
from multiprocessing import Pool

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402

import v41lib as V  # noqa: E402
import v41sim as S  # noqa: E402

MAIN = ["K-median", "K-layered", "K-median-x1.5"]
OTHER = ["K-good", "K-slow", "K-mcm3", "K-mcm5", "K-median-x2", "K-median-x2.5"]
H3 = {"K-median": 0.99, "K-layered": 0.95, "K-median-x1.5": 0.90}
CHUNK = 500
_C = {}


def ctx():
    if not _C:
        c, sha = V.WS.load_campaign()
        _C.update(c=c, sha=sha, rs=V.WL.rule()[1], truth=V.Truth())
    return _C


def task(a):
    setting, T, tag = a
    X = ctx()
    b = S.run_batch(X["c"], V.LawSource(setting, None, X["truth"]), T, tag, X["rs"])
    diff = dict(v4_success_v41_not=int(((b["per"]["v4"]["outcome"] == "success") &
                                        (b["per"]["v41"]["outcome"] != "success")).sum()),
                v41_success_v4_not=int(((b["per"]["v41"]["outcome"] == "success") &
                                        (b["per"]["v4"]["outcome"] != "success")).sum()))
    for k in ("cellsA", "cellsB", "resA"):
        b.pop(k, None)
    return setting, b, diff


def main():
    nw = int(sys.argv[1]) if len(sys.argv) > 1 else 12
    TM = int(sys.argv[2]) if len(sys.argv) > 2 else 10000
    TO = int(sys.argv[3]) if len(sys.argv) > 3 else 2000
    t0 = time.time()
    c, sha = V.WS.load_campaign()
    jobs = []
    for s in MAIN + OTHER:
        T = TM if s in MAIN else TO
        for i in range(0, T, CHUNK):
            jobs.append((s, min(CHUNK, T - i), f"p3oc|{sha[:16]}|{s}|{i}"))
    with Pool(nw) as pool:
        res = pool.map(task, jobs, chunksize=1)
    by, dif = {}, {}
    for s, b, d in res:
        by.setdefault(s, []).append(b)
        for k, v in d.items():
            dif.setdefault(s, {}).setdefault(k, 0)
            dif[s][k] += v
    out = {}
    for s in MAIN + OTHER:
        sm = S.summarize(by[s], s)
        sm["paired_difference"] = dif[s]
        if s in H3:
            sm["h3_threshold"] = H3[s]
            for proto in ("v4", "v41"):
                sm[proto]["h3_pass_point"] = sm[proto]["p_success"] >= H3[s]
                sm[proto]["h3_pass_wilson_lower"] = sm[proto]["wilson95_success"][0] >= H3[s]
        out[s] = sm
        print(s, "T", sm["trials"], "v4", sm["v4"]["n_success"], "v4.1", sm["v41"]["n_success"],
              sm["v41"]["wilson95_success"], "FC", sm["v4"]["false_cert_campaigns_reported"],
              sm["v41"]["false_cert_campaigns_reported"], "KF-G A", sm["gate_reasons_A"]["kf_g_A"], "B",
              sm["kf_g_B_alarms_in_run_trials"], "maxlogE", round(sm["kfg_logE_A_max"], 2), round(sm["kfg_logE_B_max"], 2),
              flush=True)
    res_all = dict(campaign_rev1_sha256=sha, scenarios=out,
                   h3=dict(thresholds=H3, v41_all_pass_point=all(out[s]["v41"]["h3_pass_point"] for s in H3),
                           v41_all_pass_wilson_lower=all(out[s]["v41"]["h3_pass_wilson_lower"] for s in H3)),
                   false_certifications_total=dict(v4=sum(v["v4"]["false_cert_campaigns_reported"] for v in out.values()),
                                                   v41=sum(v["v41"]["false_cert_campaigns_reported"] for v in out.values())),
                   kf_g_stops_total=sum(v["gate_reasons_A"]["kf_g_A"] for v in out.values()),
                   kf_g_b_invalid_total=sum(v["kf_g_B_alarms_in_run_trials"] for v in out.values()),
                   trials_total=sum(v["trials"] for v in out.values()), sec=round(time.time() - t0, 1),
                   laws="w8_hdirect/out/laws_dmsim.npz (X1 dmsim) + CALA/CALB (X1) + CALC/CALD (w11 out/cal_laws_x4.npz)",
                   note="per-key values in KEY order 1..10; no file IDs; same samples for rev 1 and v4.1")
    V.dumpj(res_all, os.path.join(V.OUT, "p3_oc.json"))
    print("H3", res_all["h3"], "| FC", res_all["false_certifications_total"], "| sec", res_all["sec"])


if __name__ == "__main__":
    main()
