"""v7_breakeven.py -- check of W4's break-even CZ numbers (padding curve of H-direct / T5 / (4,4)).

(a) Re-derive the log-linear crossings from W4's own table (w4_eval/out/s5_breakeven.json).
(b) Direct bracket test with V-eval's own exact simulator: padded circuits (W4 assembler, pad = k identical CZ pairs per
    stage) are exported to QASM3 text, re-loaded with vlib.load_qasm and simulated with vlib.DM for all 10 keys.
    Claim "N90(worst) = X at about C CZ" holds iff min over keys of P(cert @ X) >= 0.9 at the bracket's low end and
    < 0.9 at its high end (rule R, W2 decoder, 3,000 trials per key).
(c) Package-size point (k = 130, K-median): projection margin per shot vs G_MIN for the W4-worst key.
Output: out/v7_breakeven.json
Run: /Users/topamini/code/양자연구/.venv/bin/python -I v7_breakeven.py [workers]
"""
import json
import math
import os
import sys
import time
from multiprocessing import Pool

os.environ.setdefault("OMP_NUM_THREADS", "1")
import numpy as np  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, "/Users/topamini/code/양자연구/research/r6_m4_redesign/w4_eval")
sys.path.insert(0, "/Users/topamini/code/양자연구/research/r6_m4_redesign/w2_decoder")
import vlib as V  # noqa: E402
import decoder as D  # noqa: E402

R6 = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
TRIALS = 3000


def crossing(xs, ys, target):
    for (x0, y0), (x1, y1) in zip(zip(xs, ys), zip(xs[1:], ys[1:])):
        if y0 <= target <= y1 and math.isfinite(y1):
            t = (math.log(target) - math.log(y0)) / (math.log(y1) - math.log(y0))
            return x0 + t * (x1 - x0)
    return None


def sim(args):
    k, d, setting = args
    import w4lib as W
    b = W.build("H-direct", "T5", d, 4, 4, pad=k)
    ops, _, _ = V.load_qasm(W.to_qasm3(b["ops"], "T5"))
    p, dur = V.dm_branches(ops, V.SETTINGS[setting])
    return (k, d, setting, V.rec_to_uv(p, 4, 4), b["cz"], dur)


def pcert(args):
    k, d, setting, Q, N = args
    e = D.evaluate(Q, d, 4, 4, N, trials=TRIALS, rng=np.random.default_rng(1000 * k + 10 * d + N % 7))
    return (k, d, setting, N, e["p_cert"], e["n_false_cert"])


if __name__ == "__main__":
    W_ = int(sys.argv[1]) if len(sys.argv) > 1 else 4
    t0 = time.time()
    w4 = json.load(open(os.path.join(R6, "w4_eval/out/s5_breakeven.json")))
    rederived = {}
    for st, c in w4["curves"].items():
        pts = [p for p in c["points"] if not p.get("emulated")]
        pts.sort(key=lambda p: p["cz_d7"] if "cz_d7" in p else p.get("cz"))
        xs = [p.get("cz_d7", p.get("cz")) for p in pts]
        ys = [p["n90_worst"] for p in pts]
        rederived[st] = {str(t): crossing(xs, ys, t) for t in (2048, 8192)}
        rederived[st]["w4_reported"] = c["crossings_worst_key"]
    print(json.dumps(rederived, indent=1), flush=True)
    brackets = [("K-median", 4, 2048), ("K-median", 6, 2048), ("K-median", 24, 8192), ("K-median", 32, 8192),
                ("K-good", 32, 2048), ("K-good", 48, 2048), ("K-good", 64, 8192), ("K-good", 96, 8192)]
    jobs = sorted({(k, d, st) for st, k, _ in brackets for d in range(1, 11)})
    jobs.append((130, 4, "K-median"))
    with Pool(W_) as pool:
        sims = pool.map(sim, jobs)
    S = {(k, d, st): (Q, cz, dur) for k, d, st, Q, cz, dur in sims}
    print("sims", f"{time.time() - t0:.0f}s", flush=True)
    pj = [(k, d, st, S[(k, d, st)][0], N) for st, k, N in brackets for d in range(1, 11)]
    with Pool(W_) as pool:
        pc = pool.map(pcert, pj)
    rows = []
    for st, k, N in brackets:
        vals = {d: p for kk, d, s, n, p, f in pc if (kk, s, n) == (k, st, N)}
        fc = sum(f for kk, d, s, n, p, f in pc if (kk, s, n) == (k, st, N))
        czs = [S[(k, d, st)][1] for d in range(1, 11)]
        rows.append(dict(setting=st, pad_k=k, cz_range=[min(czs), max(czs)], N=N, min_p_cert=min(vals.values()),
                         argmin_key=min(vals, key=vals.get), per_key=vals, false_cert=fc))
        print(rows[-1]["setting"], k, rows[-1]["cz_range"], N, rows[-1]["min_p_cert"], rows[-1]["argmin_key"], flush=True)
    Qp = S[(130, 4, "K-median")][0]
    pr = D.projection(Qp, 4, 4)
    package = dict(pad_k=130, d=4, cz=S[(130, 4, "K-median")][1], duration_us=S[(130, 4, "K-median")][2] * 1e6,
                   eta_star_true=pr["eta_star"][4], limit_decision=pr["limit_decision"], margin_per_shot=pr["margin_per_shot"],
                   g_min=D.G_MIN, certifiable=pr["margin_per_shot"] > D.G_MIN)
    print(package)
    json.dump(dict(rederived=rederived, brackets=rows, package_point=package, trials=TRIALS, seconds=time.time() - t0),
              open(os.path.join(HERE, "out", "v7_breakeven.json"), "w"), indent=1, default=float)
