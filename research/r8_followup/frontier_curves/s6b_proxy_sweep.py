"""s6b_proxy_sweep.py -- FR-C step 5 input: exact noisy laws of PROXY circuits for every r of the frontier and a grid
of full-domain block costs B (CZ per full-domain controlled translation), then the worst-key N90 of rule S-g.

Design "H-direct-like" (the R6 hardware recommendation generalised): register a uses R-variant a-stages (domain
D_k = first 2^k multiples of [2^(m-k)]G), register b full-domain blocks.  Stage CZ budgets:
  L = 4 (T5, 5 qubits):  a = [4, 9, 20, 33] (W1c measured, T5 placement [0,2,3,4]), b = [B] * 4
  L = 5 (T6, 6 qubits):  a = [4, 10, 22, 45, 0.75 B] (EXTRAPOLATED from W1c; a4 has a 16-point domain), b = [B] * 5
Proxy noise per stage = kappa * budget identity-CZ-pair noise + 2.2 * kappa * budget one-qubit gate noise (fc_sim);
kappa = fitted error-propagation factor of s6a (per setting).  m_a = m_b = ceil(log2 r).
Keys: the two keys of the least-separated pair of the ideal law (s3, min D2) -- not all keys are simulated.
Rule S-g: visibilities fitted (in-sample, as W6a) to the two simulated laws of each (r, setting, B);
alpha1 = 9e-7/(r-2), alpha2 = 1e-7.  N90 by Monte-Carlo log-bisection (400 tables/point, 5 %), capped at 2^18.

Output: out/s6b_laws.npz, out/s6b_proxy_sweep.json
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s6b_proxy_sweep.py [workers] [stage: sims|power|all]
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
import fc_lib as F  # noqa: E402
import fc_rules as R  # noqa: E402
import fc_sim as S  # noqa: E402

RS = [11, 13, 17, 19, 23, 29, 31]
SETTINGS = ["K-median", "K-good"]
GRID = {4: [40, 64, 90, 130, 180], 5: [64, 110, 170, 250, 360]}
LAYS = {4: dict(n=5, edges=[(0, 1), (1, 2), (1, 3), (3, 4)], ctrl=1, reg=[0, 2, 3, 4]),
        5: dict(n=6, edges=[(0, 3), (0, 4), (1, 4), (1, 5), (2, 4)], ctrl=4, reg=[0, 1, 2, 3, 5])}
ONEQ = 2.2
N_CAP = 1 << 18
LAWS = os.path.join(HERE, "out", "s6b_laws.npz")


def kappas():
    js = json.load(open(os.path.join(HERE, "out", "s6a_proxy_calib.json")))
    return {st: js["fitted"][f"H-direct|{st}"]["kappa_mean"] for st in SETTINGS}


def curve_of(r):
    if r == 11:
        return F.Curve(7, 2, 6, (1, 3))
    c = json.load(open(os.path.join(HERE, "out", "s1_catalog.json")))["canonical"][str(r)]
    return F.Curve(c["p"], c["a"], c["b"], tuple(c["G"]))


def keys_of(r):
    m = math.ceil(math.log2(r))
    t = json.load(open(os.path.join(HERE, "out", "s3_identify.json")))["table"][str(r)]["rows"][f"{m},{m}"]
    return list(t["min_d2_pair"])


def budgets(r, B):
    L = (r - 1).bit_length()
    m = math.ceil(math.log2(r))
    if L == 4:
        a = [4, 9, 20, 33][:m]
    else:
        a = [4, 10, 22, 45, 0.75 * B][:m]
    return a + [B] * m


def sim_job(args):
    r, st, B, d, kap = args
    t0 = time.time()
    C = curve_of(r)
    L = (r - 1).bit_length()
    m = math.ceil(math.log2(r))
    N = 1 << L

    def pk(k):
        return np.concatenate([C.perm(C.mul(k)), np.arange(r, N)])

    bud = budgets(r, B)
    ops = S.proxy_circuit(r, m, m, d, [kap * b for b in bud], [ONEQ * kap * b for b in bud], LAYS[L], pk)
    Q, dur = S.simulate(ops, S.SETTINGS[st], L + 1, m, m)
    return dict(key=f"{r}|{st}|{B}|{d}", Q=Q.ravel(), dur=dur, budget_cz=float(sum(bud)),
                proxy_cz=float(sum(kap * b for b in bud)), sec=time.time() - t0)


def power_job(args):
    r, st, B, laws = args          # laws: {d: Q}
    t0 = time.time()
    m = math.ceil(math.log2(r))
    fits = [R.fit_vis(Q, d, r, m, m) for d, Q in laws.items()]
    Va = np.mean([f[0] for f in fits], axis=0)
    Vb = np.mean([f[1] for f in fits], axis=0)
    rule = R.RuleSg(r, m, m, Va, Vb)
    res = {}
    for d, Q in laws.items():
        Q = np.asarray(Q, float)
        Qm = Q.reshape(1 << m, 1 << m)
        Bq = np.outer(Qm.sum(1), Qm.sum(0)).ravel()
        mi = float((Q * np.log(np.clip(Q, 1e-300, None) / Bq)).sum())
        g, jw = rule.growth(Q, d)
        mg = rule.margin(Q, d)
        n_est = rule.thr1 / g if g > 0 else math.inf          # expected-growth crossing point (lower-bound scale)
        if g <= 0 or mg < 0 or n_est > N_CAP:
            n90, false = math.inf, 0
        else:
            n_lo = int(max(64, 2 ** math.floor(math.log2(max(64.0, 0.5 * n_est)))))
            n90, false = R.n_quantile(rule, Q, d, 0.9, trials=(400 if r <= 13 else 250), tag=f"sw|{r}|{st}|{B}|{d}",
                                      n_lo=n_lo, n_max=N_CAP, rel=(0.05 if r <= 13 else 0.08))
        res[str(d)] = dict(MI=mi, growth=g, weakest_competitor=jw, margin=mg, n90=n90, false_cert=false, n_est_thr_over_g=n_est,
                           eta_vis=[f[2] for f in fits][list(laws).index(d)])
    worst = max(v["n90"] for v in res.values())
    return dict(key=f"{r}|{st}|{B}", r=r, setting=st, B=B, Va=Va.tolist(), Vb=Vb.tolist(), per_key=res,
                n90_worst=worst, alpha1=rule.alpha1, sec=time.time() - t0)


def main():
    workers = int(sys.argv[1]) if len(sys.argv) > 1 else 4
    stage = sys.argv[2] if len(sys.argv) > 2 else "all"
    kap = kappas()
    if stage in ("sims", "all"):
        have = dict(np.load(LAWS)) if os.path.exists(LAWS) else {}
        meta_path = os.path.join(HERE, "out", "s6b_meta.json")
        meta = json.load(open(meta_path)) if os.path.exists(meta_path) else {}
        jobs = []
        for r in RS:
            L = (r - 1).bit_length()
            for st in SETTINGS:
                for B in GRID[L]:
                    for d in keys_of(r):
                        if f"{r}|{st}|{B}|{d}" not in have:
                            jobs.append((r, st, B, d, kap[st]))
        jobs.sort(key=lambda j: (j[0] > 13, j[2]))        # cheap first
        print("sim jobs", len(jobs), flush=True)
        with Pool(workers) as pool:
            for res in pool.imap_unordered(sim_job, jobs):
                have[res["key"]] = res["Q"]
                meta[res["key"]] = dict(dur_us=res["dur"] * 1e6, budget_cz=res["budget_cz"], proxy_cz=res["proxy_cz"],
                                        sec=res["sec"])
                np.savez(LAWS, **have)
                json.dump(meta, open(meta_path, "w"), indent=1)
                print("sim", res["key"], f"{res['sec']:.0f}s budget {res['budget_cz']:.0f} dur {res['dur'] * 1e6:.1f}us",
                      flush=True)
    if stage in ("power", "all"):
        have = dict(np.load(LAWS))
        jobs = []
        for r in RS:
            L = (r - 1).bit_length()
            for st in SETTINGS:
                for B in GRID[L]:
                    ks = keys_of(r)
                    if all(f"{r}|{st}|{B}|{d}" in have for d in ks):
                        jobs.append((r, st, B, {d: have[f"{r}|{st}|{B}|{d}"] for d in ks}))
        out_path = os.path.join(HERE, "out", "s6b_proxy_sweep.json")
        out = json.load(open(out_path)) if os.path.exists(out_path) else dict(rows={})
        jobs = [j for j in jobs if f"{j[0]}|{j[1]}|{j[2]}" not in out["rows"]]
        print("power jobs", len(jobs), flush=True)
        with Pool(workers) as pool:
            for res in pool.imap_unordered(power_job, jobs):
                out["rows"][res["key"]] = res
                out["kappa"] = kap
                out["grid"] = GRID
                json.dump(out, open(out_path, "w"), indent=1, default=lambda x: (None if x != x else float(x)))
                print("power", res["key"], "N90 worst", res["n90_worst"],
                      {d: (round(v["MI"], 5), v["n90"]) for d, v in res["per_key"].items()}, f"{res['sec']:.0f}s",
                      flush=True)


if __name__ == "__main__":
    main()
