"""f2b_extra_stage.py -- side analysis for FR-S task 3: does one EXTRA phase-estimation stage per register
(m = ceil(log2 r) + 1) pay for itself at fixed per-stage visibility?  Analytic N90 (same normal approximation as
f2_family.py) for the "uniform" variant (every stage = geometric mean of the 8 fitted K-median values) and the
"profile" variant (interpolated profile), m = ceil(log2 r) vs m + 1, eta fixed.  Also the pair-scale check
b_ji > 0 for every design statistic used in f2/f3.
Output: out/f2b_extra_stage.json
Run: /Users/topamini/code/양자연구/.venv/bin/python -I f2b_extra_stage.py <f2_family.json>
"""
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rule_sr as R  # noqa: E402
import f2_family as F  # noqa: E402  (functions only; its main() is not run)


def main():
    f2 = json.load(open(sys.argv[1]))
    dps = f2["designs"]
    theta, _ = R.theta_grid()
    out = {"extra_stage": {}, "b_positive": {}}
    for short, dp in dps.items():
        for variant in ["uniform", "profile"]:
            for r in R.PRIMES:
                m0 = R.mstages(r)
                row = {}
                for m in [m0, m0 + 1]:
                    Va, Vb = F.stage_vectors(dp, variant, m)
                    Q = R.model_laws(r, Va, Vb, dp["eta"])
                    f = R.stat_vis(r, Va, Vb)
                    thr_r = math.log(1 / R.alpha_alloc(r)[0])
                    rows = [F.key_stats(f, Q[d - 1], d, theta, thr_r, m, m) for d in range(1, r)]
                    s = F.summarize(rows)
                    row[f"m{m}"] = dict(N90_an_r=s["N90_an_r"], min_growth=s["min_growth"], min_MI=s["min_MI"],
                                        cells=(1 << m) ** 2, M_over_r=(1 << m) / r)
                    if m == m0:
                        Y = f[:, None, :] - f[None, :, :]
                        b = -(Y.min(2))
                        b = b[~np.eye(r - 1, dtype=bool)]
                        out["b_positive"][f"{short}|{variant}|{r}"] = float(b.min())
                row["ratio_m_plus_1"] = row[f"m{m0 + 1}"]["N90_an_r"] / row[f"m{m0}"]["N90_an_r"]
                out["extra_stage"][f"{short}|{variant}|{r}"] = row
                print(short, variant, r, {k: (round(v["N90_an_r"]) if isinstance(v, dict) else round(v, 3))
                                          for k, v in row.items()})
    print("min b_ji", min(out["b_positive"].values()))
    json.dump(out, open(os.path.join(HERE, "out", "f2b_extra_stage.json"), "w"), indent=1, default=float)


if __name__ == "__main__":
    main()
