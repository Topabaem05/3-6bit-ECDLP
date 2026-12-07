"""e8_F_nulls.py -- MILESTONE F, empirical part: false certification of OWN rule-S code (frozen prereg v2, alpha 1e-7)
under the three SPEC nulls, >= 1e5 trials per null per N:
  uniform                       N = 8,192 and 40,960
  product of marginals          20 laws (marginal products of the 10 targets' K-median and K-layered own exact laws)
  other-key noisy-circuit data  data from target key e's own exact law; false = certify any key != e
                                K-median @ 8,192; K-layered @ 40,960; K-median x2 @ 40,960; K-median x2.5 @ 40,960
Also records the closest approach to the thresholds (max log E_I under key-free nulls, max over wrong keys of
min_i log E_ji) and the class-(ii) margins of all simulated laws (own statistic code, e4).
Usage: python -I e8_F_nulls.py [threads]"""
import json
import math
import os
import sys
import time
from multiprocessing import Pool

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ev2lib as L  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
KEYS = json.load(open(HERE + "/out/e3_C.json"))["summary"]["id_to_key"]
CHUNK = 4000


def job(args):
    kind, lawname, N, T, seed = args
    laws = np.load(HERE + "/out/e4_laws.npz")
    rs = L.MyRuleS()
    rng = np.random.default_rng(seed)
    if kind == "uniform":
        Q, d = np.full((16, 16), 1 / 256), None
    elif kind == "product":
        P = laws[lawname]
        Q, d = np.outer(P.sum(1), P.sum(0)), None
    else:
        Q, d = laws[lawname], KEYS[lawname.split("|")[0]]
    false = 0
    correct = 0
    max_LI = -np.inf
    max_wrong = -np.inf
    npass_wrong = 0
    done = 0
    while done < T:
        m = min(CHUNK, T - done)
        full, d0, d1 = L.sample_tables(Q, N, m, rng)
        r = rs.decide(full, d0, d1)
        ck = r["cert_key"]
        if d is None:
            false += int((ck > 0).sum())
            max_LI = max(max_LI, float(r["log_EI"].max()))
            max_wrong = max(max_wrong, float(r["pair_min"].max()))
            npass_wrong += int((r["n_pass"] > 0).sum())
        else:
            false += int(((ck > 0) & (ck != d)).sum())
            correct += int((ck == d).sum())
            pm = r["pair_min"].copy()
            pm[:, d - 1] = -np.inf
            max_wrong = max(max_wrong, float(pm.max()))
            npass_wrong += int((pm >= rs.t1).any(1).sum())
            max_LI = max(max_LI, float(r["log_EI"].max()))
        done += m
    return dict(kind=kind, law=lawname, N=N, T=T, false=false, correct=correct, max_logEI=max_LI,
                max_wrong_min_logE=max_wrong, wrong_key_pair_pass=npass_wrong)


def main():
    threads = int(sys.argv[1]) if len(sys.argv) > 1 else 12
    t0 = time.time()
    jobs = []
    seed = 31000
    for N in (8192, 40960):
        for i in range(10):
            jobs.append(("uniform", "uniform", N, 10000, seed)); seed += 1
        for f in L.TARGETS:
            for s in ("K-median", "K-layered"):
                jobs.append(("product", f"{f}|{s}", N, 5000, seed)); seed += 1
    for s, N in (("K-median", 8192), ("K-layered", 40960), ("K-median-x2", 40960), ("K-median-x2.5", 40960)):
        for f in L.TARGETS:
            jobs.append(("otherkey", f"{f}|{s}", N, 10000, seed)); seed += 1
    with Pool(threads) as pool:
        out = pool.map(job, jobs)
    groups = {}
    for o in out:
        g = (o["kind"], o["law"].split("|")[-1] if o["kind"] != "uniform" else "uniform", o["N"])
        groups.setdefault(g, []).append(o)
    summ = []
    for g, rows in sorted(groups.items()):
        T = sum(r["T"] for r in rows)
        fl = sum(r["false"] for r in rows)
        summ.append(dict(null=g[0], laws=g[1], N=g[2], trials=T, false_cert=fl, wilson_upper=L.wilson(fl, T)[1],
                         p_correct=(sum(r["correct"] for r in rows) / T if g[0] == "otherkey" else None),
                         max_logEI=max(r["max_logEI"] for r in rows),
                         max_wrong_min_logE=max(r["max_wrong_min_logE"] for r in rows),
                         wrong_key_pair_pass=sum(r["wrong_key_pair_pass"] for r in rows)))
    e4 = json.load(open(HERE + "/out/e4_laws.json"))
    margins = {s: dict(min=v["min_margin"], file=v["min_margin_file"]) for s, v in e4["by_setting"].items()}
    tot = {}
    for s in summ:
        tot.setdefault(s["null"], [0, 0])
        tot[s["null"]][0] += s["trials"]
        tot[s["null"]][1] += s["false_cert"]
    res = dict(threshold_nats=math.log(1e7), groups=summ, totals={k: dict(trials=v[0], false_cert=v[1], wilson_upper=L.wilson(v[1], v[0])[1]) for k, v in tot.items()},
               class_ii_margins=margins, seconds=time.time() - t0)
    L.dump(res, HERE + "/out/e8_F.json")
    for s in summ:
        print(s)
    print(res["totals"])


if __name__ == "__main__":
    main()
