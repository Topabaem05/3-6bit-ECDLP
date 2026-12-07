"""p2_kfg_honest.py -- KF-G false-STOP rate under honest noise (all 9 SPEC settings) and under in-region physical
mechanisms (kf_gap/physics laws, vendored), per KF table (simulation only).

A KF table of 8,192 i.i.d. shots split by row index (t mod 8 < 2 -> D0) has D0 ~ Mult(2,048, P), D1 ~ Mult(6,144, P)
(the index split of i.i.d. rows); KF-G (kfg_v41, alpha_KF = 1e-3) is computed on each table.  The gate uses the Job A
KF table and the Job B KF replica, so P(campaign blocked by KF-G) = 1 - (1 - p)^2 for both tables of the same law.
Output: out/p2_kfg_honest.json.  Run: python -I -B p2_kfg_honest.py [tables_per_setting]
"""
import math
import os
import sys
import time

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402

import v41lib as V  # noqa: E402
import kfg_v41 as KG  # noqa: E402

ALPHAS = (1e-7, 1e-4, 1e-3, 1e-2, 0.05)


def run_law(P, T, rng, chunk=10000):
    les = []
    done = 0
    while done < T:
        t = min(chunk, T - done)
        d0 = rng.multinomial(2048, P, size=t).astype(float)
        d1 = rng.multinomial(6144, P, size=t).astype(float)
        les.append(KG.kfg_log_e(d0, d1))
        done += t
    le = np.concatenate(les)
    a = int((le >= KG.threshold()).sum())
    return dict(tables=T, alarms_alpha_1em3=a, wilson95=V.wilson(a, T), upper95_if_zero=V.upper95_zero(T) if a == 0 else None,
                campaign_two_tables_upper95=(1 - (1 - (V.upper95_zero(T) if a == 0 else V.wilson(a, T)[1])) ** 2),
                alarms_by_alpha={str(al): int((le >= math.log(1 / al)).sum()) for al in ALPHAS},
                logE_max=float(le.max()), logE_quantiles={q: float(np.quantile(le, float(q)))
                                                         for q in ("0.5", "0.99", "0.999")},
                margin_to_threshold_nats=float(KG.threshold() - le.max()))


def mi(P):
    J = P.reshape(16, 16)
    pa, pb = J.sum(1), J.sum(0)
    B = np.outer(pa, pb)
    m = J > 0
    return float((J[m] * np.log(J[m] / B[m])).sum())


def main():
    T = int(sys.argv[1]) if len(sys.argv) > 1 else 50000
    t0 = time.time()
    c, _ = V.WS.load_campaign()
    kf_id = next(p["id"] for j in c["jobs"] for p in j["pubs"] if p["role"] == "kf")
    laws = V.WS.Laws("x1")
    out = dict(settings={}, physics={})
    for s in V.SETTINGS:
        P = V.norm(laws.get(kf_id, "kf", s))
        rng = np.random.default_rng(V.seed_of(f"p2|{s}|{T}"))
        r = run_law(P, T, rng)
        r.update(MI_nats_per_shot=mi(P), n1_MI=6144 * mi(P), P_u0=float(P.reshape(16, 16).sum(1)[0]))
        out["settings"][s] = r
        print(s, r["alarms_alpha_1em3"], round(r["logE_max"], 2), round(time.time() - t0, 1), flush=True)
    phys = [("physics_out_p2_combo_laws.npz", "combo_plausible|K-median|KF"),
            ("physics_out_p2_combo_laws.npz", "combo_plausible|K-mcm3|KF"),
            ("physics_out_p2_combo_laws.npz", "combo_plausible|K-median-x2|KF"),
            ("physics_out_p2_combo_laws.npz", "combo_pessimistic|K-median|KF"),
            ("physics_out_p2_combo_laws.npz", "combo_pessimistic|K-mcm3|KF"),
            ("physics_out_p2_combo_laws.npz", "combo_pessimistic|K-median-x2|KF"),
            ("physics_out_p2_leak_laws.npz", "leak_cz_def|pL=0.0003|KF"),
            ("physics_out_p2_leak_laws.npz", "leak_cz_def|pL=0.001|KF"),
            ("physics_out_p2_leak_laws.npz", "leak_cz_worst|pL=0.001|KF"),
            ("physics_out_p2_leak_laws.npz", "leak_meas_worst|pLm=0.001|KF"),
            ("physics_out_p2_nq_all_laws.npz", "nq_all|q0=0.01,q1=0.02|KF"),
            ("physics_out_p2_leak_laws.npz", "leak_cz_def|pL=0.003|KF"),
            ("physics_out_p2_leak_laws.npz", "leak_cz_def|pL=0.01|KF"),
            ("physics_out_p2_combo_laws.npz", "combo_extreme|K-median|KF")]
    Tp = max(5000, T // 5)
    for fn, key in phys:
        P = V.norm(np.load(os.path.join(V.VENDOR, fn))[key])
        rng = np.random.default_rng(V.seed_of(f"p2|phys|{key}|{Tp}"))
        r = run_law(P, Tp, rng)
        r.update(MI_nats_per_shot=mi(P), n1_MI=6144 * mi(P), source=f"vendor/{fn}")
        out["physics"][key] = r
        print(key, r["alarms_alpha_1em3"], round(r["logE_max"], 2), flush=True)
    out["all_honest_zero"] = all(v["alarms_alpha_1em3"] == 0 for v in out["settings"].values())
    out["max_logE_honest"] = max(v["logE_max"] for v in out["settings"].values())
    out["threshold"] = KG.threshold()
    out["tables_per_setting"] = T
    out["sec"] = round(time.time() - t0, 1)
    out["note"] = ("KF laws: W8 dmsim law of the delivered KF (campaign role 'kf') in the 9 SPEC settings; physics laws: "
                   "kf_gap/physics PhysBranchDM (assumed magnitudes; leakage / non-QND / bundles)")
    V.dumpj(out, os.path.join(V.OUT, "p2_kfg_honest.json"))


if __name__ == "__main__":
    main()
