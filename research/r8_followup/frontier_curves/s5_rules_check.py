"""s5_rules_check.py -- validation of rule S-g (fc_rules.py) against the frozen R6 rule S implementation
(research/r6_m4_redesign/w6_rigorous/rule_s.py, read-only import) for r = 11, (4,4), alpha1 = alpha2 = 1e-7:
  (a) decision identity on Monte-Carlo tables drawn from the exact W4 laws (H-direct and L-direct, K-median, all keys,
      N in {512, 1024, 2048, 4096});
  (b) worst-key N90 of H-direct / L-direct K-median and K-good with rule S-g vs the W6a values (1,046 / 3,370 / 413 /
      843; W6a used 2,000 tables per point and 3 % tolerance).
Output: out/s5_rules_check.json
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s5_rules_check.py
"""
import json
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fc_rules as R  # noqa: E402

sys.path.insert(0, "/Users/topamini/code/양자연구/research/r6_m4_redesign/w6_rigorous")
import rule_s as S0  # noqa: E402

W4NPZ = "/Users/topamini/code/양자연구/research/r6_m4_redesign/w4_eval/out/s2_noise.npz"
PRE = json.load(open("/Users/topamini/code/양자연구/research/r6_m4_redesign/w6_rigorous/prereg_rule_s.json"))["rule"]


def main():
    z = np.load(W4NPZ)
    out = dict(decision_check={}, n90={})
    for des, key in (("H-direct/T5/(4,4)", "H-direct|T5|4,4"), ("L-direct/T5/(4,4)", "L-direct|T5|4,4")):
        V = PRE["designs"][des]
        g = R.RuleSg(11, 4, 4, V["Va"], V["Vb"], alpha1=1e-7, alpha2=1e-7)
        s0 = S0.RuleS(design=des)
        mism = tot = 0
        maxdLI = maxdLm = 0.0
        rng = np.random.default_rng(1)
        for d in range(1, 11):
            Q = np.asarray(z[f"{key}|{d}|K-median"], float).ravel()
            for N in (512, 1024, 2048, 4096):
                n0, n1 = g.sizes(N)
                full, d0, d1 = R.sample_split(Q, n0, n1, 200, rng)
                dh, cert, LI, Lm = g.decide(full, d0, d1)
                r0 = s0.decide_batch(full, d0, d1, return_pairs=False)
                mism += int(((r0["cert_key"] > 0) != cert).sum() + ((r0["cert_key"] > 0) & cert & (r0["d_hat"] != dh)).sum())
                tot += len(cert)
                maxdLI = max(maxdLI, float(np.abs(r0["log_EI"] - LI).max()))
                maxdLm = max(maxdLm, float(np.abs(r0["pair_min_log_e"] - Lm).max()))
        out["decision_check"][des] = dict(tables=tot, decision_mismatches=mism, max_abs_dlogEI=maxdLI,
                                          max_abs_dpairmin=maxdLm)
        print(des, out["decision_check"][des])
        for st in ("K-median", "K-good"):
            t0 = time.time()
            rows = {}
            for d in range(1, 11):
                Q = np.asarray(z[f"{key}|{d}|{st}"], float).ravel()
                rows[d] = dict(growth=g.growth(Q, d)[0], margin=g.margin(Q, d))
            worst = sorted(rows, key=lambda d: rows[d]["growth"])[:3]
            n90 = {}
            for d in worst:
                Q = np.asarray(z[f"{key}|{d}|{st}"], float).ravel()
                n90[d] = R.n_quantile(g, Q, d, 0.9, trials=800, tag=f"chk|{des}|{st}|{d}")[0]
            out["n90"][f"{des}|{st}"] = dict(per_key_growth=rows, n90_lowest_growth_keys=n90,
                                             n90_worst=max(n90.values()), sec=time.time() - t0)
            print(des, st, "N90", n90, f"{time.time() - t0:.0f}s")
    out["w6a_reference_n90_worst"] = {"H-direct/T5/(4,4)|K-median": 1046, "L-direct/T5/(4,4)|K-median": 3370,
                                      "H-direct/T5/(4,4)|K-good": 413, "L-direct/T5/(4,4)|K-good": 843}
    with open(os.path.join(HERE, "out", "s5_rules_check.json"), "w") as fh:
        json.dump(out, fh, indent=1, default=float)


if __name__ == "__main__":
    main()
