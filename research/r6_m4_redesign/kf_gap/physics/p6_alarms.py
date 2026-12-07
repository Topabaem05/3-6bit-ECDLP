"""p6_alarms.py -- two PROPOSED blocking-only KF alarms (not part of the frozen campaign v4), evaluated on every KF law
of p2 / p2b (exact laws, ASSUMED mechanisms), N_KF = 8,192 shots, T tables per law:

  A1 'KF pair-pass':  STOP if any key passes all 9 of its rule-S v3 pair tests on the KF table (log E_ji >= ln 1e7 for
                      all i != j), i.e. the frozen KF certification condition WITHOUT the independence e-value.
  A2 'KF leak':       STOP if  r = #(u in {8,12,14,15}, v = 15) / #(u in {8,12,14,15}) >= TAU_LEAK  and the
                      denominator >= 50.  Sticky-1 (leakage) signature; TAU_LEAK fixed here from simulation only.
Both only block, so THEOREM_v4 Proposition 2 keeps the per-key bound; their cost is a false STOP (power).
Output: out/p6_alarms.json.  Run: python -I p6_alarms.py
"""
import glob
import hashlib
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import physlib as P  # noqa: E402

N = 8192
T = 2000
TAU_LEAK = 0.12
MIN_DEN = 50
ROWS = [8, 12, 14, 15]


def seed(tag):
    return int(hashlib.sha256(tag.encode()).hexdigest()[:12], 16)


def main():
    rs, S3 = P.import_rule()
    res = dict(N=N, T=T, tau_leak=TAU_LEAK, min_den=MIN_DEN, laws=[])
    files = sorted(glob.glob(os.path.join(HERE, "out", "p2_*_laws.npz"))) + [os.path.join(HERE, "out", "p2b_reference_laws.npz")]
    for f in files:
        Z = np.load(f)
        for k in sorted(Z.files):
            if not k.endswith("|KF"):
                continue
            name = k[:-3]
            L = np.clip(np.asarray(Z[k], float).ravel(), 0, None)
            L = L / L.sum()
            rng = np.random.default_rng(seed("p6|" + name))
            C = rng.multinomial(N, L, size=T).astype(float)
            LE = rs.pair_log_e(C)
            Lm = np.where(np.isnan(LE), np.inf, LE).min(2)
            a1 = (Lm >= rs.thr1).any(1)
            C3 = C.reshape(T, 16, 16)
            den = C3[:, ROWS, :].sum((1, 2))
            num = C3[:, ROWS, 15].sum(1)
            r = np.where(den > 0, num / np.maximum(den, 1), 0.0)
            a2 = (r >= TAU_LEAK) & (den >= MIN_DEN)
            Lm16 = L.reshape(16, 16)
            res["laws"].append(dict(name=name, P_A1=float(a1.mean()), P_A2=float(a2.mean()), P_A1_or_A2=float((a1 | a2).mean()),
                                    r_expected=float(Lm16[ROWS, 15].sum() / Lm16[ROWS].sum()),
                                    den_expected=float(N * Lm16[ROWS].sum()), r_mean=float(r.mean()),
                                    r_q99=float(np.quantile(r, 0.99)), r_q01=float(np.quantile(r, 0.01))))
    with open(os.path.join(HERE, "out", "p6_alarms.json"), "w") as f:
        json.dump(res, f, indent=1)
    for x in res["laws"]:
        print(f"{x['name']:48s} A1 {x['P_A1']:.3f}  A2 {x['P_A2']:.3f}  r_exp {x['r_expected']:.3f} (q01 {x['r_q01']:.3f}, "
              f"q99 {x['r_q99']:.3f}) den {x['den_expected']:.0f}")


if __name__ == "__main__":
    main()
