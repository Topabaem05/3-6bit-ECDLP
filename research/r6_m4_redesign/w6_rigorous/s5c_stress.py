"""s5c_stress.py -- power robustness (NOT validity) of the frozen rule under unmodelled readout bias: the exact
L-direct K-median laws are passed through an asymmetric flip channel on all 8 record bits (p01, p10), then the pair part
of the rule is combined with each round-2 tied independence variant (I5, I7, I9, I11).  This is the basis of the
amendment A3 (robustness of the independence test to readout bias), see RESULTS.md section 3.  Worst key over d = 1..10, 2,000 trials per point.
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


VARIANTS = {"I5": "I5 split2/8 single vis unif", "I7": "I7 nosplit mix vis unif",
            "I9": "I9 split2/8 vis {unif,prodD0}", "I11": "I11 split1/8 vis {unif,prodD0}"}
_R = {}


def rules():
    """the pair part of the frozen rule with each round-2 tied independence variant (A3 amendment check)."""
    if _R:
        return _R
    pre = json.load(open(S.PREREG_PATH))
    r2 = json.load(open(os.path.join(HERE, "out", "s2b_prereg_round2.json")))
    for short, name in VARIANTS.items():
        alt = json.loads(json.dumps(pre))
        ind = json.loads(json.dumps(r2["indep"][name]))
        for c in ind["components"]:
            if c.get("model") == "vis":
                c["Va"] = c["Vb"] = "design"
        alt["rule"]["independence"] = ind
        _R[short] = S.RuleS(alt, design=DESIGN)
    return _R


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
    out["margin_frozen_stat"] = rules()["I9"].margins(Q, d)[0]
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
                             **{f"{k}_{q}_min": min(r[k][q] for r in rr) for k in VARIANTS
                                for q in ("p_cert", "p_indep", "p_pair")},
                             false=sum(r[k]["false"] for r in rr for k in VARIANTS)))
    with open(os.path.join(HERE, "out", "s5c_stress.json"), "w") as fh:
        json.dump(dict(rows=rows, summary=summ, sec=time.time() - t0), fh, indent=1)
    for s in summ:
        print(s)


if __name__ == "__main__":
    main()
