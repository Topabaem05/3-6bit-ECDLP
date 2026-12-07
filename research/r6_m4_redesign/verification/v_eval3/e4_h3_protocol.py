"""e4_h3_protocol.py -- V-eval3 H3: end-to-end performance of the registered campaign v4 (rev 1) with OWN exact laws
(out/e3_laws.npz, own density matrix), OWN rule S v3 and OWN protocol implementation (v3proto.py).
Usage: python -I e4_h3_protocol.py n_workers n_main n_other
  main scenarios (n_main trials each): K-median, K-layered, K-median-x1.5
  others (n_other each): K-good, K-slow, K-mcm3, K-mcm5, K-median-x2, K-median-x2.5
"""
import os
import sys
import time
from multiprocessing import Pool

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import v3lib as L
import v3proto as VP

CHUNK = 250
_RULE = None


def laws_for(setting):
    z = np.load(os.path.join(L.V3, "out", "e3_laws.npz"))
    laws = {}
    for k in z.files:
        if k.startswith("dur_") or not k.endswith("|" + setting):
            continue
        laws[k.split("|")[0]] = L.cell_law(z[k])
    return laws


def work(arg):
    global _RULE
    setting, ci, n = arg
    if _RULE is None:
        _RULE = L.MyRuleS(os.path.join(L.W9, "prereg_rule_s_v3.json"))
    camp = L.loadj(os.path.join(L.W11, "campaign_v4.json"))
    jobA, jobB = VP.campaign_jobs(camp, laws_for(setting))
    return setting, VP.simulate(L.seed_of(f"h3|{setting}|{ci}"), n, jobA, jobB, _RULE,
                                z=camp["order_guard"]["z"], frac=camp["order_guard"]["frac"])


def main():
    nw, nmain, noth = int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])
    t0 = time.time()
    camp_sha = L.sha256_file(os.path.join(L.W11, "campaign_v4.json"))
    scen = [("K-median", nmain), ("K-layered", nmain), ("K-median-x1.5", nmain), ("K-good", noth), ("K-slow", noth),
            ("K-mcm3", noth), ("K-mcm5", noth), ("K-median-x2", noth), ("K-median-x2.5", noth)]
    tasks = []
    for s, n in scen:
        for ci in range(0, n, CHUNK):
            tasks.append((s, ci // CHUNK, min(CHUNK, n - ci)))
    parts = {}
    with Pool(nw) as pool:
        for s, r in pool.imap_unordered(work, tasks):
            parts.setdefault(s, []).append(r)
            done = sum(len(v) for v in parts.values())
            if done % 10 == 0:
                print(f"{done}/{len(tasks)} chunks {time.time()-t0:.0f}s", flush=True)
    out = dict(campaign_sha256=camp_sha, rule="own MyRuleS (prereg v3)", laws="own density matrix (e3_laws.npz)",
               scenarios={})
    thr = {"K-median": 0.99, "K-layered": 0.95, "K-median-x1.5": 0.90}
    for s, n in scen:
        m = VP.merge(parts[s])
        succ = m["outcomes"]["success"]
        lo, hi = L.wilson(succ, n)
        pk = {str(k): (m["per_key_correct"][k] / m["per_key_n"] if m["per_key_n"] else 0.0) for k in L.KEYS}
        out["scenarios"][s] = dict(trials=n, P_success=succ / n, wilson95=[lo, hi], threshold=thr.get(s),
                                   meets=(succ / n >= thr[s] and lo >= thr[s]) if s in thr else None,
                                   outcomes=m["outcomes"], stop_at_A=m["stop_at_A"], stop_reasons=m["stop_reasons"],
                                   n_B=m["n_B"], n_invalid_B=m["n_invalid_B"], invalid_reasons=m["invalid_reasons"],
                                   false_cert_targets_raw=m["false_cert_raw"],
                                   false_cert_targets_valid=m["false_cert_valid"],
                                   kat_wrong_key_events_A=m["stop_reasons"]["swap_alarm"] + m["stop_reasons"]["pipeline_error"],
                                   kf_certifications_A=m["kf_cert_A"], kf_indep_rejects_A=m["kf_indep_A"],
                                   kf_max_logEI_A=m["kf_maxLI_A"], per_key_P_correct_given_B=pk,
                                   min_per_key_P_correct_given_B=min(pk.values()))
        print(s, out["scenarios"][s]["P_success"], out["scenarios"][s]["wilson95"], m["outcomes"], flush=True)
    out["wall_s"] = time.time() - t0
    L.dumpj(out, os.path.join(L.V3, "out", "e4_h3_protocol.json"))


if __name__ == "__main__":
    main()
