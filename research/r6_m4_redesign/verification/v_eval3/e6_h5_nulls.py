"""e6_h5_nulls.py -- V-eval3 H5 Monte Carlo: four nulls at the registered N_T = 8,192 with the registered split
(D0 = rows t mod 8 < 2: n0 = 2048, n1 = 6144; for i.i.d. rows D0 ~ Mult(n0, p), D1 ~ Mult(n1, p) independently),
own rule S v3.  The order guard only blocks and is not applied (conservative).
  uniform        : p = 1/256
  product        : product of the marginals of the own noisy target laws (10 keys x K-median, K-layered, x1.5)
  other-key      : own noisy target laws (10 keys x K-median, K-layered, K-median-x1.5); false = certify j != true key
  KF             : own noisy KF law under all 9 settings; false = any certification; also count independence rejects
Usage: python -I e6_h5_nulls.py n_workers n_per_null
"""
import os
import sys
import time
from multiprocessing import Pool

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import v3lib as L

_RULE = None
CH = 2000


def work(arg):
    global _RULE
    name, lawkey, true_key, n, seedtag = arg
    if _RULE is None:
        _RULE = L.MyRuleS(os.path.join(L.W9, "prereg_rule_s_v3.json"))
    z = np.load(os.path.join(L.V3, "out", "e3_laws.npz"))
    if lawkey == "uniform":
        p = np.full(256, 1 / 256)
    elif lawkey.startswith("product:"):
        P = z[lawkey.split(":", 1)[1]]
        P = P / P.sum()
        p = L.cell_law(np.outer(P.sum(1), P.sum(0)))
    else:
        p = L.cell_law(z[lawkey])
    rng = np.random.default_rng(L.seed_of(seedtag))
    n0, n1 = _RULE.split_sizes(8192)
    d0 = rng.multinomial(n0, p, size=n)
    d1 = rng.multinomial(n1, p, size=n)
    dec = _RULE.decide(d0 + d1, d0, d1)
    ck = dec["cert_key"]
    false = (ck != 0) & (ck != true_key) if true_key else (ck != 0)
    wrong = np.ones((n, 10), bool)
    if true_key:
        wrong[:, true_key - 1] = False
    wm = np.where(wrong, dec["pair_min"], -np.inf).max(1) - _RULE.thr1
    return name, dict(tables=n, false_cert=int(false.sum()), any_cert=int((ck != 0).sum()),
                      correct_cert=int((ck == true_key).sum()) if true_key else 0, indep_rejects=int(dec["indep"].sum()),
                      max_logEI=float(dec["LI"].max()), max_wrong_key_pair_margin=float(wm.max()))


def main():
    nw, nper = int(sys.argv[1]), int(sys.argv[2])
    t0 = time.time()
    tasks = []

    def add(name, lawkey, tk, n, tag):
        for i in range(0, n, CH):
            tasks.append((name, lawkey, tk, min(CH, n - i), f"{tag}|{i}"))

    add("uniform", "uniform", 0, nper, "h5|uniform")
    sets3 = ["K-median", "K-layered", "K-median-x1.5"]
    per = -(-nper // 30)
    for s in sets3:
        for d in L.KEYS:
            add("product", f"product:target_k{d}|{s}", 0, per, f"h5|prod|{s}|{d}")
            add("other_key", f"target_k{d}|{s}", d, per, f"h5|other|{s}|{d}")
    perkf = -(-nper // 9)
    for s in L.SETTING_ORDER:
        add("kf", f"kf|{s}", 0, perkf, f"h5|kf|{s}")
    agg = {}
    with Pool(nw) as pool:
        for name, r in pool.imap_unordered(work, tasks):
            a = agg.setdefault(name, dict(tables=0, false_cert=0, any_cert=0, correct_cert=0, indep_rejects=0,
                                          max_logEI=-np.inf, max_wrong_key_pair_margin=-np.inf))
            for k in ("tables", "false_cert", "any_cert", "correct_cert", "indep_rejects"):
                a[k] += r[k]
            a["max_logEI"] = max(a["max_logEI"], r["max_logEI"])
            a["max_wrong_key_pair_margin"] = max(a["max_wrong_key_pair_margin"], r["max_wrong_key_pair_margin"])
    for a in agg.values():
        a["false_cert_rate_wilson95_upper"] = L.wilson(a["false_cert"], a["tables"])[1]
    out = dict(N=8192, split="t mod 8 < 2 -> D0", thresholds_nats=dict(pair=16.118, indep=16.118), nulls=agg,
               total_tables=sum(a["tables"] for a in agg.values()),
               total_false_cert=sum(a["false_cert"] for a in agg.values()), wall_s=time.time() - t0)
    L.dumpj(out, os.path.join(L.V3, "out", "e6_h5_nulls.json"))
    print(out)


if __name__ == "__main__":
    main()
