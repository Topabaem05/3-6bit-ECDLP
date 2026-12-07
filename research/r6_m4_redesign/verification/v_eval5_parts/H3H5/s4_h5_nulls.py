"""s4_h5_nulls.py -- H5 null Monte Carlo through the own v4.2 decision path (engine.py).

Families of the TARGET data (Job A, replica KATs, KF replica and canaries honest under the setting):
  uniform   1/256
  product   product of the marginals of key sigma(t)'s noisy law (setting)
  otherkey  key pi(t) with pi uniform and independent of sigma (each table's data key differs from the claimed key in
            every pair test j != pi(t)); rule-S-stage false = certified key != pi(t); also the exact H0-perm null of
            the randomisation p-value
  kf        the noisy KF law
Chain variant '-noprobe' (P1 probe verdict treated as PASS: removes a blocking rule, so the reported counts are
conservative and the chain behind the probe is exercised in every setting).
usage: s4_h5_nulls.py <campaigns per setting> ; writes out/s4_nulls.json
"""
import hashlib
import json
import math
import os
import sys
import time
from multiprocessing import Pool

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import engine as E  # noqa: E402
import h3h5lib as L  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))


def wilson_hi(k, n, z=1.959963984540054):
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return min(1.0, c + h)


def main():
    n_per = int(sys.argv[1])
    chunk = 100
    t0 = time.time()
    sha0 = L.sha256_file(L.REG)
    jobs, keys = [], []
    for fam in ("uniform", "product", "otherkey", "kf"):
        for s in L.SETTING_ORDER:
            base = int(hashlib.sha256(f"{s}|{fam}|nulls|v_eval5_H3H5".encode()).hexdigest()[:8], 16)
            seeds = np.random.SeedSequence(base).spawn((n_per + chunk - 1) // chunk)
            for i, sd in enumerate(seeds):
                jobs.append((s, fam + "-noprobe", min(chunk, n_per - i * chunk), sd))
                keys.append((fam, s))
    with Pool(14) as pool:
        parts = pool.starmap(E.run_chunk, jobs, chunksize=1)
    out = {}
    n10 = math.factorial(10)
    for fam in ("uniform", "product", "otherkey", "kf"):
        per_s = {}
        allp = []
        for s in L.SETTING_ORDER:
            ps = [p for p, k in zip(parts, keys) if k == (fam, s)]
            agg = E.merge(ps)
            pv = agg.pop("pvals_r_M_tailnum")
            allp += pv
            per_s[s] = {k: agg[k] for k in ("n_trials", "n_target_tables", "ruleS_any_cert", "ruleS_false_vs_datakey",
                                            "ruleS_false_vs_sealed", "reported_false", "reported_correct",
                                            "outcomes", "dup_campaigns", "J", "J_and_DUP", "p_not_computed",
                                            "max_wrong_key_minlogE", "max_target_logEI", "min_target_logEI")}
            per_s[s]["n_reported_campaigns"] = len(pv)
        tot = {k: sum(v[k] for v in per_s.values()) for k in ("n_trials", "n_target_tables", "ruleS_any_cert",
                                                              "ruleS_false_vs_datakey", "ruleS_false_vs_sealed",
                                                              "reported_false", "reported_correct",
                                                              "n_reported_campaigns", "dup_campaigns", "J",
                                                              "J_and_DUP", "p_not_computed")}
        tot["reported_target_tables"] = 10 * tot["n_reported_campaigns"]
        tot["max_wrong_key_minlogE"] = max(v["max_wrong_key_minlogE"] for v in per_s.values())
        tot["max_target_logEI"] = max(v["max_target_logEI"] for v in per_s.values())
        fc = tot["ruleS_false_vs_datakey"] if fam == "otherkey" else tot["ruleS_any_cert"]
        tot["false_cert_ruleS_stage"] = fc
        tot["false_cert_ruleS_stage_wilson95_hi"] = wilson_hi(fc, tot["n_target_tables"])
        if fam != "otherkey":
            tot["false_cert_reported_wilson95_hi"] = wilson_hi(tot["reported_false"], max(1, tot["reported_target_tables"]))
        # p-value super-uniformity under this family (exact H0 for otherkey: C' independent of sigma)
        from fractions import Fraction
        levels = [Fraction(1, n10), Fraction(2, n10), Fraction(1, 10 ** 6), Fraction(1, 10 ** 5), Fraction(1, 10 ** 4),
                  Fraction(1, 10 ** 3), Fraction(1, 100), Fraction(1, 20), Fraction(1, 10), Fraction(1, 4),
                  Fraction(1, 2), Fraction(1)]
        n = len(allp)
        tot["p_le_alpha"] = {f"{float(a):.6g}": dict(count=int(sum(1 for r, m, num in allp if num <= a * n10)),
                                                     freq=(sum(1 for r, m, num in allp if num <= a * n10) / n) if n
                                                     else None) for a in levels}
        rm = {}
        for r, m, num in allp:
            rm[f"r={r},M={m}"] = rm.get(f"r={r},M={m}", 0) + 1
        tot["r_M_counts"] = rm
        out[fam] = dict(total=tot, per_setting=per_s)
    res = dict(script="s4_h5_nulls.py", campaigns_per_setting_per_family=n_per, chain_variant="-noprobe",
               seconds=round(time.time() - t0, 1), registration_sha256_start=sha0,
               registration_sha256_end=L.sha256_file(L.REG), families=out)
    json.dump(res, open(os.path.join(HERE, "out", "s4_nulls.json"), "w"), indent=1)
    for fam, v in out.items():
        print(fam, json.dumps(v["total"]))


if __name__ == "__main__":
    main()
