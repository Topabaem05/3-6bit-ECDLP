"""s5c_stress.py -- power robustness (NOT validity) of the frozen rule under unmodelled readout bias: the exact
L-direct K-median laws are passed through an asymmetric flip channel on all 8 record bits (p01, p10), then the frozen
rule (independence part I7: no split, uniform-background mixture) is compared with the round-2 alternative I9
(split 2/8, components {uniform, product of D0 marginals}).  Worst key over d = 1..10, 2,000 trials per point.
Output: out/s5c_stress.json
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s5c_stress.py [workers]
"""
import hashlib
import json
import os
import sys
import time
from multiprocessing import Pool

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rule_s as S  # noqa: E402

LNPZ = os.path.join(HERE, "out", "s4_ldirect_laws.npz")
DESIGN = "L-direct/T5/(4,4)"
STRESS = [(0.0, 0.0), (0.005, 0.03), (0.01, 0.06), (0.02, 0.10)]
NS = [5120, 8192, 16384]
T = 2000


def seed(s):
    return int(hashlib.sha256(s.encode()).hexdigest()[:12], 16)


def rules():
    pre = json.load(open(S.PREREG_PATH))
    r2 = json.load(open(os.path.join(HERE, "out", "s2b_prereg_round2.json")))
    alt = json.loads(json.dumps(pre))
    ind = json.loads(json.dumps(r2["indep"]["I9 split2/8 vis {unif,prodD0}"]))
    for c in ind["components"]:
        c["Va"] = c["Vb"] = "design"
    alt["rule"]["independence"] = ind
    return {"frozen(I7)": S.RuleS(pre, design=DESIGN), "alt(I9)": S.RuleS(alt, design=DESIGN)}


def job(args):
    p01, p10, d, N = args
    Q = np.load(LNPZ)[f"L-direct|T5|4,4|{d}|K-median"]
    Q = S.D.bitflip_channel(Q / Q.sum(), 4, 4, p01, p10).ravel()
    out = dict(p01=p01, p10=p10, d=d, N=N)
    for name, rs in rules().items():
        rng = np.random.default_rng(seed(f"s5c|{p01}|{p10}|{d}|{N}"))
        full, d0, d1 = S.sample_split(Q, N, T, rng, rs.split_num, rs.split_den)
        r = rs.decide_batch(full, d0, d1, return_pairs=False)
        out[name] = dict(p_cert=float((r["cert_key"] == d).mean()), p_indep=float(r["indep_reject"].mean()),
                         p_pair=float(r["passes"][:, d - 1].mean()),
                         false=int(((r["cert_key"] > 0) & (r["cert_key"] != d)).sum()))
    out["margin_frozen_stat"] = rules()["frozen(I7)"].margins(Q, d)[0]
    return out


def main():
    nw = int(sys.argv[1]) if len(sys.argv) > 1 else 8
    t0 = time.time()
    with Pool(nw) as pool:
        rows = pool.map(job, [(a, b, d, N) for a, b in STRESS for d in range(1, 11) for N in NS])
    summ = []
    for a, b in STRESS:
        for N in NS:
            rr = [r for r in rows if (r["p01"], r["p10"], r["N"]) == (a, b, N)]
            summ.append(dict(p01=a, p10=b, N=N, margin_min=min(r["margin_frozen_stat"] for r in rr),
                             **{f"{k}_{q}_min": min(r[k][q] for r in rr) for k in ("frozen(I7)", "alt(I9)")
                                for q in ("p_cert", "p_indep", "p_pair")},
                             false=sum(r[k]["false"] for r in rr for k in ("frozen(I7)", "alt(I9)"))))
    with open(os.path.join(HERE, "out", "s5c_stress.json"), "w") as fh:
        json.dump(dict(rows=rows, summary=summ, sec=time.time() - t0), fh, indent=1)
    for s in summ:
        print(s)


if __name__ == "__main__":
    main()
