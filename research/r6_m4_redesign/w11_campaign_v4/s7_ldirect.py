"""s7_ldirect.py -- REPORT-ONLY: the L-direct fallback (H-D3) at fixed N = 16,384 and 40,960 (task item 8).

Simulation only.  Not part of the frozen registration (campaign_v4.json registers H-direct only).  X1 re-delivered the
W6b L-direct circuits under new IDs (w8_hdirect/ldirect/, laws w8_hdirect/out/ldirect_laws_dmsim.npz, sealed map
w8_hdirect/referee_sealed/ldirect_sealed_manifest.json, read in memory only).  No L-direct KF was delivered, so this
fallback protocol has NO key-free control: Job A = KAT x2 @ N + CALA/CALB @ 8,192 + CALC/CALD @ 2,048; Job B = 10 targets
+ 2 replica KATs @ N + CALA..CALD @ 2,048; same gate / validity / outcome rules (w11sim, require_kf = False), rule S v3
with the L-direct design visibilities.  Durations 62.5 / 106.0 us (W7 section 1).  Caps: same rule as v4 (sum 470 s,
equal per-shot break-even with pessimistic overhead per PUB).
Output: out/s7_ldirect.json (aggregates; per-key values in KEY order; no file IDs)
Run: OMP_NUM_THREADS=1 /Users/topamini/code/양자연구/.venv/bin/python -I s7_ldirect.py [workers] [T]
"""
import json
import math
import os
import sys
import time
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402
import w11lib as L  # noqa: E402
import w11sim as WS  # noqa: E402

SETS = ["K-median", "K-layered", "K-median-x1.5", "K-good", "K-slow", "K-mcm3", "K-mcm5", "K-median-x2", "K-median-x2.5"]
NS = [16384, 40960]
DUR = {"target": {"base": 62.5, "pess": 106.0}, "kat": {"base": 62.5, "pess": 106.0}, "cal": {"base": 10.0, "pess": 29.2}}
_CTX = {}


def build(N):
    v4, _ = WS.load_campaign()
    lv = L.loadj(os.path.join(L.W8, "ldirect", "analyst_view.json"))
    pats = v4["calibration"]["patterns"]
    A = [dict(id=c, role="kat", shots=N) for c in sorted(lv["kat_ids"])] + \
        [dict(id="CALA", role="cal", shots=8192), dict(id="CALB", role="cal", shots=8192),
         dict(id="CALC", role="cal", shots=2048), dict(id="CALD", role="cal", shots=2048)]
    B = [dict(id=c, role="target", shots=N) for c in sorted(lv["target_ids"])] + \
        [dict(id=c, role="kat", shots=N) for c in sorted(lv["kat_ids"])] + [dict(id=c, role="cal", shots=2048) for c in pats]
    c = dict(order_guard=v4["order_guard"], calibration=v4["calibration"], gate=dict(require_kf=False),
             jobs=[dict(name="A", kind="gate", pubs=A), dict(name="B", kind="targets", after=dict(job="A", decision="RUN_B"),
                                                              pubs=B)],
             paths=[["A"], ["A", "B"]],
             budget=dict(limit_s=480.0, models=v4["budget"]["models"], durations_us=DUR))
    SA, SB = sum(p["shots"] for p in A), sum(p["shots"] for p in B)
    oA, oB = 5.0 * len(A), 5.0 * len(B)
    cs = (470.0 - oA - oB) / (SA + SB)
    c["jobs"][0]["max_execution_time_s"] = int(math.floor(oA + SA * cs))
    c["jobs"][1]["max_execution_time_s"] = int(math.floor(oB + SB * cs))
    c["budget"]["c_star_ms"] = 1e3 * cs
    return c


def task(args):
    N, setting, T, tag = args
    if N not in _CTX:
        _CTX[N] = build(N)
    if "laws" not in _CTX:
        _CTX["laws"] = WS.Laws("ldirect")
        _CTX["rs"] = L.rule("L-direct/T5/(4,4)")[1]
    b = WS.run_batch(_CTX[N], _CTX["laws"], setting, T, tag, _CTX["rs"])
    b.pop("resA")
    return N, setting, b


def main():
    nw = int(sys.argv[1]) if len(sys.argv) > 1 else 8
    T = int(sys.argv[2]) if len(sys.argv) > 2 else 2000
    t0 = time.time()
    jobs = []
    for N in NS:
        for s in SETS:
            for i in range(0, T, 250):
                jobs.append((N, s, min(250, T - i), f"s7|{N}|{s}|{i}"))
    with Pool(nw) as pool:
        res = pool.map(task, jobs, chunksize=1)
    out = {}
    for N in NS:
        c = build(N)
        pc = WS.path_costs(c)
        caps_cover = {j["name"]: all(WS.job_cost(c, j, v, m) <= j["max_execution_time_s"]
                                     for v in ("base", "pess") for m in ("per_job", "per_pub")) for j in c["jobs"]}
        rows = {}
        for s in SETS:
            bs = [b for n, ss, b in res if n == N and ss == s]
            sm = WS.summarize(bs, c, s)
            rows[s] = {k: sm[k] for k in ("trials", "p_success", "wilson95_success", "outcomes", "p_stop_at_A",
                                          "stop_reasons", "invalidations", "false_cert_raw", "false_cert_reported",
                                          "p_cert_correct_by_key_in_key_order", "min_p_cert_correct_key",
                                          "gate_kat_pass_rate_by_key", "qpu_usage_s")}
            print("L-direct", N, s, "P(success)", round(sm["p_success"], 4), "stopA", sm["n_stop_at_A"], "false",
                  sm["false_cert_raw"], flush=True)
        out[str(N)] = dict(caps={j["name"]: j["max_execution_time_s"] for j in c["jobs"]}, c_star_ms=c["budget"]["c_star_ms"],
                           path_costs=pc, caps_cover_expected_costs=caps_cover, scenarios=rows)
    res_all = dict(design="L-direct/T5/(4,4) fallback (report-only, not registered)", kf="none (no L-direct KF delivered)",
                   laws="w8_hdirect/out/ldirect_laws_dmsim.npz (X1 re-delivery of W6b; identical to W6b laws)",
                   by_N=out, false_cert_total=sum(v["false_cert_raw"] for o in out.values() for v in o["scenarios"].values()),
                   sec=round(time.time() - t0, 1))
    L.dumpj(res_all, os.path.join(L.OUT, "s7_ldirect.json"))
    print(json.dumps({N: dict(caps=o["caps"], cover=o["caps_cover_expected_costs"], c_star=round(o["c_star_ms"], 3))
                      for N, o in out.items()}), "| sec", res_all["sec"])


if __name__ == "__main__":
    main()
