"""s7_sensitivity.py -- scheduling-assumption sensitivity for the top designs (ASSUMPTIONS, not in SPEC section 6):

  base  : dmsim default (ASAP; register gates may run during the control's measurement / feed-forward; conditional
          rz corrections on OLD bits cost no time, t_if_old = 0)
  sync  : barrier before every stage: all five qubits idle until the conditional reset of the previous stage is done
          (models a scheduler that synchronises all qubits at control flow)
  cond  : every conditional on an old bit (the phase corrections) costs t_if_old = t_ff (0.6 us; 2.0 us for K-slow)
  both  : sync + cond
Settings K-median, K-layered, K-good, K-slow.  All 10 keys, W2 rule R, N90 by Monte Carlo (2,000 trials per point).
Output: out/s7_sensitivity.json
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s7_sensitivity.py
"""
import hashlib
import os
import sys
import time
from multiprocessing import Pool

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
import w4lib as W  # noqa: E402

OUT = os.path.join(W.HERE, "out")
DESIGNS = [("H-direct", "T5", 4, 4), ("H-direct", "T5", 4, 3), ("H-direct", "T5", 3, 4), ("H-direct", "path5", 4, 4)]
VARIANTS = ["base", "sync", "cond", "both"]
SETTINGS = ["K-median", "K-layered", "K-good", "K-slow"]


def seed_of(s):
    return int(hashlib.sha256(s.encode()).hexdigest()[:12], 16)


def run_variant(ops, setting, variant):
    s = W.SETTINGS[setting]
    nz = W.noise_of(setting)
    if variant in ("cond", "both"):
        nz.t_if_old = s["t_ff"]
    sim = W.dmsim.BranchDM(nz)
    for o in ops:
        k = o[0]
        if k == "barrier":
            if variant in ("sync", "both"):
                t = max(sim.time)
                for q in range(5):
                    sim.idle_to(q, t)
            continue
        if k == "cz":
            sim.cz(o[1], o[2])
        elif k in ("rz", "sx", "x"):
            sim.gate1(o)
        elif k == "measure":
            sim.measure(o[1], W.dmsim.bitpos(o[2]))
        elif k == "if":
            sim.cond(W.dmsim.bitpos(o[1]), o[2])
    for q in range(5):
        sim.flush(q)
    return sim.probs256(), max(sim.time)


def with_barriers(ops, ctrl):
    out = []
    for o in ops:
        # a stage starts with H on the control right after the previous stage's conditional reset
        out.append(o)
        if o[0] == "if" and o[2][0][0] == "x":
            out.append(("barrier",))
    return out


def job(args):
    pol, lay, ma, mb, d, st, var = args
    c = W.build(pol, lay, d, ma, mb)
    ops = with_barriers(c["ops"], W.LAYOUTS[lay]["control"])
    P256, T = run_variant(ops, st, var)
    Q = W.D.records_to_uv(P256, ma, mb, strict=True, tol=1e-9)
    if var == "base":  # consistency with s2 (W.noisy)
        Q2, _, T2 = W.noisy(c["ops"], ma, mb, st)
        assert np.abs(Q - Q2).max() < 1e-12 and abs(T - T2) < 1e-12
    rng = np.random.default_rng(seed_of(f"{pol}|{lay}|{ma}{mb}|{d}|{st}|{var}"))
    n = W.D.n90(Q, d, ma, mb, trials=2000, rng=rng, n_max=5e7)["n90"]
    return dict(policy=pol, layout=lay, ma=ma, mb=mb, d=d, setting=st, variant=var, duration_us=T * 1e6,
                eta_uniform=W.fit_eta_uniform(Q, W.D.ideal_joint(d, ma, mb)), n90=n)


if __name__ == "__main__":
    t0 = time.time()
    tasks = [(p, l, ma, mb, d, st, v) for (p, l, ma, mb) in DESIGNS for d in range(1, 11) for st in SETTINGS for v in VARIANTS]
    with Pool(12) as pool:
        rows = pool.map(job, tasks, chunksize=4)
    summ = {}
    for (p, l, ma, mb) in DESIGNS:
        for st in SETTINGS:
            for v in VARIANTS:
                rr = [r for r in rows if (r["policy"], r["layout"], r["ma"], r["mb"], r["setting"], r["variant"]) == (p, l, ma, mb, st, v)]
                summ[f"{p}|{l}|{ma},{mb}|{st}|{v}"] = dict(n90_worst=max(r["n90"] for r in rr), n90_median=float(np.median([r["n90"] for r in rr])),
                                                          eta_min=min(r["eta_uniform"] for r in rr),
                                                          duration_us_max=max(r["duration_us"] for r in rr))
    W.dumpj(dict(summary=summ, rows=rows, sec=time.time() - t0), os.path.join(OUT, "s7_sensitivity.json"))
    for k, v in summ.items():
        print(k, v)
    print("sec", time.time() - t0)
