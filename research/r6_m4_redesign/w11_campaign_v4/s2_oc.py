"""s2_oc.py -- end-to-end operating characteristic of the FROZEN campaign v4 (MILESTONE_H H3; task item 2).

Simulation only.  Run AFTER s1_freeze.py.  Every trial walks the registered graph A -> (RUN_B) -> B with per-shot
records drawn from X1's exact dmsim laws (13 delivered circuits) and the CAL laws (CALA/CALB: X1, CALC/CALD: s0), and
applies the registered analyst + referee decision path (w11sim.py; identity with the pinned tools: s2b_chain_check.py).
Scenarios: K-median, K-layered, K-median x1.5 (>= 10^4 trials each; H3 thresholds 0.99 / 0.95 / 0.90 on
P(all 10 CERTIFIED_CORRECT, n_false = 0, no invalidation)); K-good, K-slow, K-mcm3, K-mcm5, x2, x2.5 (>= 2,000 each).
Reports P(success) [Wilson 95 %], P(STOP at A) and reasons, invalidations, false certifications (raw and reported),
per-key P(certified correct) in KEY order, KAT gate pass rates, KF alarm counts, QPU usage distribution (R5 model).
Output: out/s2_oc.json (aggregates only; no file IDs).
Run: OMP_NUM_THREADS=1 /Users/topamini/code/양자연구/.venv/bin/python -I s2_oc.py [workers] [main_trials] [other_trials]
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

MAIN = ["K-median", "K-layered", "K-median-x1.5"]
OTHER = ["K-good", "K-slow", "K-mcm3", "K-mcm5", "K-median-x2", "K-median-x2.5"]
H3 = {"K-median": 0.99, "K-layered": 0.95, "K-median-x1.5": 0.90}
CHUNK = 500
_CTX = {}


def ctx():
    if not _CTX:
        c, sha = WS.load_campaign()
        _CTX.update(c=c, sha=sha, laws=WS.Laws("x1"), rs=L.rule()[1])
    return _CTX


def task(args):
    setting, T, tag = args
    X = ctx()
    b = WS.run_batch(X["c"], X["laws"], setting, T, tag, X["rs"])
    kf_id = next(p["id"] for p in X["c"]["jobs"][0]["pubs"] if p["role"] == "kf")
    b["kf_logEI_max_A"] = float(np.max(b["resA"][kf_id]["log_EI"]))
    b["kf_pair_margin_max_A"] = float(np.max(b["resA"][kf_id]["pair_margin"]))
    b.pop("resA")
    return setting, b


def main():
    nw = int(sys.argv[1]) if len(sys.argv) > 1 else 8
    TM = int(sys.argv[2]) if len(sys.argv) > 2 else 10000
    TO = int(sys.argv[3]) if len(sys.argv) > 3 else 2000
    t0 = time.time()
    c, csha = WS.load_campaign()
    jobs = []
    for s in MAIN + OTHER:
        T = TM if s in MAIN else TO
        for i in range(0, T, CHUNK):
            jobs.append((s, min(CHUNK, T - i), f"s2oc|{csha[:16]}|{s}|{i}"))
    with Pool(nw) as pool:
        res = pool.map(task, jobs, chunksize=1)
    by = {}
    for s, b in res:
        by.setdefault(s, []).append(b)
    out = {}
    for s in MAIN + OTHER:
        sm = WS.summarize(by[s], c, s)
        sm["kf_logEI_max_in_gate"] = max(b["kf_logEI_max_A"] for b in by[s])
        sm["kf_pair_margin_max_in_gate"] = max(b["kf_pair_margin_max_A"] for b in by[s])
        if s in H3:
            sm["h3_threshold"] = H3[s]
            sm["h3_pass_point"] = sm["p_success"] >= H3[s]
            sm["h3_pass_wilson_lower"] = sm["wilson95_success"][0] >= H3[s]
        out[s] = sm
        print(s, "T", sm["trials"], "P(success)", round(sm["p_success"], 5), "W95", [round(x, 4) for x in
              sm["wilson95_success"]], "stopA", sm["n_stop_at_A"], "inv", sm["invalidations"], "false raw/rep",
              sm["false_cert_raw"], sm["false_cert_reported"], "minkey", round(sm["min_p_cert_correct_key"], 4),
              flush=True)
    res_all = dict(
        campaign_sha256=csha, design="H-direct/T5/(4,4)", N_T=c["N_T"], laws="w8_hdirect/out/laws_dmsim.npz (X1 dmsim, "
        "13 delivered circuits) + CALA/CALB (X1) + CALC/CALD (out/cal_laws_x4.npz)",
        decision_path="w11sim.py vectorised analyst + referee (identity with the pinned tools: out/s2b_chain_check.json)",
        scenarios=out,
        h3=dict(thresholds=H3, all_pass_point=all(out[s]["h3_pass_point"] for s in H3),
                all_pass_wilson_lower=all(out[s]["h3_pass_wilson_lower"] for s in H3)),
        false_certifications_total=dict(raw=sum(v["false_cert_raw"] for v in out.values()),
                                        reported=sum(v["false_cert_reported"] for v in out.values())),
        trials_total=sum(v["trials"] for v in out.values()), sec=round(time.time() - t0, 1),
        note="per-key values in KEY order 1..10; no file IDs")
    L.dumpj(res_all, os.path.join(L.OUT, "s2_oc.json"))
    print("H3", res_all["h3"], "| false", res_all["false_certifications_total"], "| sec", res_all["sec"])


if __name__ == "__main__":
    main()
