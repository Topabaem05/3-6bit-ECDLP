"""s6c_stage_alternatives.py -- FR-C step 3 (alternatives to m_a = m_b = ceil(log2 r)): proxy laws and rule S-g
worst-key N90 for (m_a, m_b) in {(4,4), (4,5), (5,4), (5,5)} at r = 17 and r = 31 (L = 5, T6 layout), H-direct-like
budgets (a-stages R-variant [4, 10, 22, 45, (0.75 B if m_a = 5)], b-stages m_b x B), B in {64, 110},
K-median and K-good, kappa from s6a.  Keys: the least-separated ideal pair of each configuration (s3).
Same rule S-g construction and Monte-Carlo settings as s6b.
Output: out/s6c_stage_alternatives.json
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s6c_stage_alternatives.py [workers]
"""
import os

for _v in ("OMP_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "OPENBLAS_NUM_THREADS", "RAYON_NUM_THREADS"):
    os.environ[_v] = "1"
import json  # noqa: E402
import math  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402
from multiprocessing import Pool  # noqa: E402

import numpy as np  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fc_rules as R  # noqa: E402
import fc_sim as S  # noqa: E402
import s6b_proxy_sweep as SW  # noqa: E402

CONFIGS = [(4, 4), (4, 5), (5, 4), (5, 5)]
BS = [64, 110]


def keys(r, ma, mb):
    t = json.load(open(os.path.join(HERE, "out", "s3_identify.json")))["table"][str(r)]["rows"][f"{ma},{mb}"]
    return list(t["min_d2_pair"])


def job(args):
    r, ma, mb, st, B, kap = args
    t0 = time.time()
    C = SW.curve_of(r)
    L = 5
    N = 32

    def pk(k):
        return np.concatenate([C.perm(C.mul(k)), np.arange(r, N)])

    a = [4, 10, 22, 45, 0.75 * B][:ma] if ma == 5 else [4, 10, 22, 45][:ma]
    bud = a + [B] * mb
    laws = {}
    durs = []
    for d in keys(r, ma, mb):
        ops = S.proxy_circuit(r, ma, mb, d, [kap * b for b in bud], [SW.ONEQ * kap * b for b in bud], SW.LAYS[5], pk)
        Q, dur = S.simulate(ops, S.SETTINGS[st], 6, ma, mb)
        laws[d] = Q.ravel()
        durs.append(dur)
    fits = [R.fit_vis(Q, d, r, ma, mb) for d, Q in laws.items()]
    Va = np.mean([f[0] for f in fits], axis=0)
    Vb = np.mean([f[1] for f in fits], axis=0)
    rule = R.RuleSg(r, ma, mb, Va, Vb)
    res = {}
    for d, Q in laws.items():
        g, jw = rule.growth(Q, d)
        mg = rule.margin(Q, d)
        Qm = Q.reshape(1 << ma, 1 << mb)
        mi = float((Q * np.log(np.clip(Q, 1e-300, None) / np.outer(Qm.sum(1), Qm.sum(0)).ravel())).sum())
        n90 = math.inf if (g <= 0 or mg < 0) else R.n_quantile(rule, Q, d, 0.9, trials=400,
                                                               tag=f"alt|{r}|{ma}{mb}|{st}|{B}|{d}",
                                                               n_max=SW.N_CAP, rel=0.05)[0]
        res[str(d)] = dict(MI=mi, growth=g, margin=mg, n90=n90)
    return dict(key=f"{r}|{ma},{mb}|{st}|{B}", r=r, ma=ma, mb=mb, setting=st, B=B, budget_cz=float(sum(bud)),
                dur_us=float(np.mean(durs)) * 1e6, per_key=res, n90_worst=max(v["n90"] for v in res.values()),
                sec=time.time() - t0)


def main():
    workers = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    kap = SW.kappas()
    jobs = [(r, ma, mb, st, B, kap[st]) for r in (17, 31) for (ma, mb) in CONFIGS for st in SW.SETTINGS for B in BS]
    out = dict(rows={})
    with Pool(workers) as pool:
        for res in pool.imap_unordered(job, jobs):
            out["rows"][res["key"]] = res
            json.dump(out, open(os.path.join(HERE, "out", "s6c_stage_alternatives.json"), "w"), indent=1, default=float)
            print(res["key"], "N90", res["n90_worst"], {d: (round(v["MI"], 5), v["n90"]) for d, v in res["per_key"].items()},
                  f"{res['sec']:.0f}s", flush=True)


if __name__ == "__main__":
    main()
