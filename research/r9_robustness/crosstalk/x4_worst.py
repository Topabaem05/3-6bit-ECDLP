"""x4_worst.py -- where crosstalk breaks class (ii): exact scan beyond the campaign grid, and per-table rule S on the
laws with the largest wrong-key advantage (no gate: what a single 8,192-shot target table would certify).

Part 1 (exact): ZZ 50..300 kHz, drive phase 0.01..0.1 rad, md 0.2..0.5, spill 3..10, two combinations; per point the
  minimum class (ii) margin, the largest wrong-key advantage max_j min_{i != j} E_Q[f_j - f_i] over targets whose
  f-maximiser is wrong, the number of keys whose f-maximiser is wrong, and the KAT (k = 2, 3) margins.
Part 2 (Monte Carlo, rule S v3 registered decision on full / D0 / D1 with the index split + order guard, exactly as the
  analyst path in w11sim.analyse_pub): for the 3 scanned laws with the largest wrong-key advantage, T tables of
  N = 8,192 shots per key -> P(certify the true key), P(certify a wrong key) with 95 % upper bound.
Output: out/x4_worst.json.  Run: OMP_NUM_THREADS=2 python -I -B x4_worst.py [T]
"""
import os
import sys
import time

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402

import xtlib as X  # noqa: E402
import xtcamp as XC  # noqa: E402

WS = XC.V.WS


def points():
    P = []
    for z in (50, 60, 70, 80, 100, 130, 160, 200, 300):
        P.append((f"zz {z} kHz", X.XT(zz_khz=float(z))))
    for z in (-70, -100):
        P.append((f"zz {z} kHz", X.XT(zz_khz=float(z))))
    for d in (0.01, 0.015, 0.02, 0.03, 0.05, 0.07, 0.1):
        P.append((f"drive {d} rad", X.XT(drive_phase=d)))
    for p in (0.2, 0.3, 0.5):
        P.append((f"md {p}", X.XT(p_md=p)))
    for cc in (3.0, 5.0, 10.0):
        P.append((f"spill {cc}", X.XT(spill_c=cc)))
    P.append(("zz 50 kHz + drive 0.01", X.XT(zz_khz=50.0, drive_phase=0.01)))
    P.append(("zz 30 kHz + md 0.05 + spill 0.5", X.XT(zz_khz=30.0, p_md=0.05, spill_c=0.5)))
    return P


def main():
    T = int(sys.argv[1]) if len(sys.argv) > 1 else 2000
    t0 = time.time()
    C = X.circuits()
    rs = X.rule()
    k = XC.ctx()
    guard = (float(k["c"]["order_guard"]["z"]), float(k["c"]["order_guard"]["frac"]))
    rows = []
    laws_keep = {}
    for name, xt in points():
        L = {f"d{d}": X.law(C[f"d{d}"], "K-median", xt).ravel() for d in X.KEYS}
        m = X.margins(L)
        wrong = [d for d in X.KEYS if m[d]["f_maximiser"] != d]
        adv = max((m[d]["best_key_advantage"] for d in X.KEYS if m[d]["best_key"] != d), default=None)
        rows.append(dict(point=name, xt=xt.to_dict(), min_margin=min(v["margin"] for v in m.values()),
                         n_keys_wrong_f_maximiser=len(wrong),
                         wrong_f_maximiser_by_key_in_key_order=[m[d]["f_maximiser"] for d in X.KEYS],
                         max_wrong_key_advantage=adv,
                         kat_margins={"2": m[2]["margin"], "3": m[3]["margin"]}))
        laws_keep[name] = L
        print(f"{name:34s} minm {rows[-1]['min_margin']:+.4f} wrongF {len(wrong)} advW {adv}", flush=True)
    worst = sorted([r for r in rows if r["max_wrong_key_advantage"] is not None],
                   key=lambda r: -r["max_wrong_key_advantage"])[:3]
    mc = []
    rng = np.random.default_rng(X.seed_of("r9xt|x4_worst"))
    for r in worst:
        L = laws_keep[r["point"]]
        per = []
        for d in X.KEYS:
            cells = WS.draw_cells(L[f"d{d}"] / L[f"d{d}"].sum(), 8192, T, rng)
            a = WS.analyse_pub(rs, cells, "target", None, guard)
            ck = a["cert_key"]
            n_wrong = int(((ck != 0) & (ck != d)).sum())
            per.append(dict(p_cert_true=float((ck == d).mean()), n_cert_wrong=n_wrong,
                            upper95_cert_wrong=XC.upper95(n_wrong, T),
                            p_rule_s_certifies_wrong_key_before_order_guard=float(
                                ((a["d_hat"] != d) & a["cert_s"]).mean())))
        tot_wrong = sum(p["n_cert_wrong"] for p in per)
        mc.append(dict(point=r["point"], tables_per_key=T, N=8192, by_key_in_key_order=per,
                       total_wrong_certifications=tot_wrong, upper95_per_table=XC.upper95(tot_wrong, 10 * T)))
        print(r["point"], "wrong certs", tot_wrong, "/", 10 * T, "true cert", [round(p["p_cert_true"], 3) for p in per],
              flush=True)
    X.dumpj(dict(scan=rows, per_table_mc=mc, sec=round(time.time() - t0, 1),
                 note="base setting K-median; per-table rule S without the gate (the KAT gate is evaluated in "
                      "x3_campaign); key-indexed only"), os.path.join(X.OUT, "x4_worst.json"))
    print("sec", round(time.time() - t0, 1))


if __name__ == "__main__":
    main()
