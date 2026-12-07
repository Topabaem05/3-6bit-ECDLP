"""f1_alpha.py -- alpha allocation of the generalised rule S for prime r <= 31 (THEOREM_F section 2).

Allocation A (default): alpha1(r) = 9e-7 / (r - 2), alpha2 = 1e-7  -> per-key bound max((r-2) alpha1, alpha2) = 9e-7.
                        At r = 11 it is exactly the frozen v2 (alpha1 = alpha2 = 1e-7).
Allocation B (one rule for every r <= 31): alpha1 = 9e-7 / 29, alpha2 = 1e-7.
Campaign with T target circuits: union bound T x per-key bound; to keep a whole campaign <= 1e-6 use beta = 1e-6 / T.
Output: out/f1_alpha.json
Run: /Users/topamini/code/양자연구/.venv/bin/python -I f1_alpha.py
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rule_sr as R  # noqa: E402


def main():
    rows = []
    for r in R.PRIMES:
        a1, a2 = R.alpha_alloc(r)
        aB = R.BETA_KEY / 29
        row = dict(r=r, keys=r - 1, ordered_pairs=(r - 1) * (r - 2), tests_per_key=r - 2, m=R.mstages(r),
                   cells=(1 << R.mstages(r)) ** 2,
                   A_alpha1=a1, A_alpha2=a2, A_thr1_nats=math.log(1 / a1), A_thr2_nats=math.log(1 / a2),
                   A_per_key_bound=max((r - 2) * a1, a2),
                   B_alpha1=aB, B_thr1_nats=math.log(1 / aB), B_per_key_bound=max((r - 2) * aB, a2),
                   thr1_increase_vs_r11_nats=math.log(1 / a1) - math.log(1e7),
                   campaign_all_keys_bound_A=(r - 1) * max((r - 2) * a1, a2),
                   campaign_1e6_alpha1=1e-6 / (r - 1) / (r - 2), campaign_1e6_thr1=math.log((r - 1) * (r - 2) / 1e-6))
        rows.append(row)
        print({k: (round(v, 4) if isinstance(v, float) and v > 1e-3 else v) for k, v in row.items()})
    json.dump(dict(rows=rows, beta_key=R.BETA_KEY, alpha2=R.ALPHA2), open(os.path.join(HERE, "out", "f1_alpha.json"), "w"),
              indent=1)


if __name__ == "__main__":
    main()
