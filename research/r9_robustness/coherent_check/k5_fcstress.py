"""k5_fcstress.py -- checker's false-certification stress on laws where a WRONG key is favoured (simulation only).

For each scenario: my CkDM target laws (keys 1..10); for every true key d and wrong key j the pinned rule-S growth
g_j = rs.growth(Q_d, j) (expected per-shot log-growth of j's weakest pair test, best theta); for every law with some
g_j > 0: T tables of 8,192 shots (i.i.d. rows -> multinomial D0 / D1 counts), pinned rule S v3 decide_batch:
count tables where the wrong key passes all 9 of its pair tests, where independence is rejected, both, and wrong-key
certifications.  Output: out/k5_fcstress.json
Run: OMP_NUM_THREADS=1 python -I -B k5_fcstress.py [T=2000]
"""
import os
import sys
import time

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402

import cklib as K  # noqa: E402
import ckcamp as CC  # noqa: E402

SCEN = [("zero", dict(theta=1.3)), ("zero", dict(theta=-1.3)), ("K-median", dict(theta=1.3)),
        ("zero", dict(theta=1.0)), ("K-median", dict(theta=1.0)), ("K-median", dict(theta=0.8)),
        ("zero", dict(phi=0.6)), ("zero", dict(phi=-0.2)), ("K-median", dict(phi=-0.2)),
        ("zero", dict(eps=0.2)), ("K-median", dict(eps=0.2)), ("K-median", dict(eps=-0.2))]


def main():
    T = int(sys.argv[1]) if len(sys.argv) > 1 else 2000
    rs = CC.ctx()["rs"]
    C = K.circuits()
    rng = np.random.default_rng(812)
    rows, t0 = [], time.time()
    for base, coh in SCEN:
        s = K.setting(base)
        tag = base + "|" + ",".join(f"{k}={v:+g}" for k, v in coh.items())
        for d in range(1, 11):
            Q = K.law(C[f"T{d}"], s, **coh)
            g = {j: rs.growth(Q, j) for j in range(1, 11) if j != d}
            pos = {j: v for j, v in g.items() if v > 0}
            if not pos:
                continue
            d0 = rng.multinomial(2048, Q, size=T)
            d1 = rng.multinomial(6144, Q, size=T)
            r = rs.decide_batch(d0 + d1, d0, d1, return_pairs=False)
            wrong_cert = int(((r["certified"]) & (r["d_hat"] != d)).sum())
            for j, gv in pos.items():
                pj = r["passes"][:, j - 1]
                rows.append(dict(scenario=tag, key=d, wrong_key=j, g_wrong=gv, g_true=rs.growth(Q, d),
                                 p_wrong_passes_all9=float(pj.mean()), p_indep_reject=float(r["indep_reject"].mean()),
                                 p_both=float((pj & r["indep_reject"]).mean()),
                                 log_EI_median=float(np.median(r["log_EI"])), tables=T,
                                 wrong_key_certifications_this_law=wrong_cert))
        print(tag, "pairs so far", len(rows), round(time.time() - t0, 1), flush=True)
    laws_tested = {(r["scenario"], r["key"]) for r in rows}
    out = dict(T_per_law=T, n_pairs_g_wrong_positive=len(rows), n_laws=len(laws_tested),
               n_scenarios_with_positive=len({r["scenario"] for r in rows}),
               n_pairs_wrong_passes_ge_0_5=sum(1 for r in rows if r["p_wrong_passes_all9"] >= 0.5),
               n_pairs_wrong_passes_eq_1=sum(1 for r in rows if r["p_wrong_passes_all9"] == 1.0),
               max_p_indep_reject=max((r["p_indep_reject"] for r in rows), default=None),
               max_p_both=max((r["p_both"] for r in rows), default=None),
               total_tables=T * len(laws_tested),
               total_wrong_certifications=sum({(r["scenario"], r["key"]): r["wrong_key_certifications_this_law"]
                                               for r in rows}.values()),
               log_EI_median_range=[min((r["log_EI_median"] for r in rows), default=None),
                                    max((r["log_EI_median"] for r in rows), default=None)],
               rows=rows, sec=time.time() - t0)
    n = out["total_tables"]
    out["upper95_per_table"] = 1 - 0.05 ** (1 / n) if n and out["total_wrong_certifications"] == 0 else None
    K.dumpj(out, os.path.join(HERE, "out", "k5_fcstress.json"))
    print({k: v for k, v in out.items() if k != "rows"})


if __name__ == "__main__":
    main()
