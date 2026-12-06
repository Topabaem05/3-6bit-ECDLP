"""s2_noise.py -- exact branch density-matrix simulation (R1 dmsim.BranchDM, additive model) of every assembled circuit
(5 policies x 2 layouts x 7 configs x 10 keys) under the SPEC settings K-median, K-layered, K-good, K-slow (section 6)
and K-mcm3, K-mcm5 (section 8).  The real 32x32 action of every block is simulated from its ops (R-variant blocks leak
outside their domains under noise exactly as the hardware would).

Per run: P[u,v] (records_to_uv strict), duration (ASAP schedule end), eta of eta*P_d+(1-eta)U (oracle diagnostic),
TVD to ideal, W2 projection (limit decision, margin per shot, eta*), dispersion phi, misspec certificate (rule R).
Output: out/s2_noise.npz (all P_uv), out/s2_noise.json
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s2_noise.py [workers]
"""
import json
import os
import sys
import time
from multiprocessing import Pool

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
import w4lib as W  # noqa: E402

OUT = os.path.join(W.HERE, "out")


def job(args):
    pol, lay, ma, mb, d = args
    c = W.build(pol, lay, d, ma, mb)
    P = W.D.ideal_joint(d, ma, mb)
    res = []
    for st in W.SETTING_ORDER:
        Quv, P256, T = W.noisy(c["ops"], ma, mb, st)
        r = dict(policy=pol, layout=lay, ma=ma, mb=mb, d=d, setting=st, cz=c["cz"], cz_depth=c["cz_depth"],
                 n_sx_x=c["n_sx_x"], register_qubits=c["register_qubits"], duration_us=T * 1e6,
                 total_prob=float(P256.sum()), tvd_ideal=W.tvd(Quv, P), eta_uniform=W.fit_eta_uniform(Quv, P))
        if (ma, mb) != (2, 2):
            pr = W.D.projection(Quv, ma, mb)
            r.update(limit_decision=int(pr["limit_decision"]), margin_per_shot=float(pr["margin_per_shot"]),
                     runner_up=int(pr["runner_up"]), eta_star_true=float(pr["eta_star"][d]))
            ds = W.D.dispersion(Quv, d, ma, mb)
            r["phi"] = float(ds["phi"])
            mc = W.D.misspec_certificate(Quv, d, ma, mb, rule="R")
            r.update(misspec_p_false_cert_max=float(mc["p_false_cert_max"]), misspec_max_drift_wrong=float(mc["max_drift_wrong"]),
                     misspec_worst_wrong=int(mc["worst_wrong"]))
        res.append((r, Quv))
    return res


if __name__ == "__main__":
    nw = int(sys.argv[1]) if len(sys.argv) > 1 else 8
    t0 = time.time()
    tasks = [(p, l, ma, mb, d) for p in W.POLICIES for l in W.LAYOUTS for (ma, mb) in W.CONFIGS for d in range(1, 11)]
    rows, arrs = [], {}
    with Pool(nw) as pool:
        for i, res in enumerate(pool.imap_unordered(job, tasks, chunksize=2)):
            for r, Q in res:
                rows.append(r)
                arrs[f"{r['policy']}|{r['layout']}|{r['ma']},{r['mb']}|{r['d']}|{r['setting']}"] = Q
            if i % 50 == 0:
                print(i, len(tasks), round(time.time() - t0, 1), flush=True)
    np.savez_compressed(os.path.join(OUT, "s2_noise.npz"), **{k: v for k, v in arrs.items()})
    W.dumpj(dict(rows=rows, sec=time.time() - t0, settings=W.SETTINGS), os.path.join(OUT, "s2_noise.json"))
    print("done", len(rows), time.time() - t0)
