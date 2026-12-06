"""s2_prereg.py -- pre-registration of rule S by SIMULATION ONLY (no target data exist; nothing from IBM).

Candidates (every one is reported in out/s2_prereg.json, no silent selection):
  pair statistic families x theta grids (PAIR_FAMILIES x GRIDS) and independence-test variants (INDEP).
Laws: exact dmsim laws of W4 for L-direct / T5 / (4,4), keys 1..10, settings K-median and K-layered.
Tables: for every (setting, key, N) T = 2000 tables, each drawn as 8 independent Mult(N/8, Q) parts ("index split
t mod 8"); D0 for split num/8 = first num parts.  The SAME tables are used for every candidate (common random
numbers), seeds = sha256("prereg|setting|d|N").  All candidates use alpha1 = alpha2 = 1e-7.
Objective (fixed before running): minimise J = sqrt(N90_worst(K-median) * N90_worst(K-layered)), N90 per key from
log-linear interpolation of P(certified & correct) on the N grid (isotonic envelope).
Output: out/s2_prereg.json (all candidates), printed ranking.
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s2_prereg.py [workers]
"""
import hashlib
import itertools
import json
import math
import os
import sys
import time
from multiprocessing import Pool

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rule_s as S  # noqa: E402

W4NPZ = "/Users/topamini/code/양자연구/research/r6_m4_redesign/w4_eval/out/s2_noise.npz"
VIS = json.load(open(os.path.join(HERE, "out", "s1_visfit.json")))["designs"]["L-direct/T5/(4,4)"]
VA, VB = VIS["Va"], VIS["Vb"]
T = 2000
NGRID = {"K-median": [1200, 1600, 2000, 2400, 2800, 3200, 3600, 4000, 4800, 5600, 6400, 8000, 9600, 12000, 16000],
         "K-layered": [3200, 4000, 4800, 5600, 6400, 7200, 8000, 9600, 11200, 12800, 14400, 16000, 19200, 24000,
                       28800, 33600, 40000, 48000]}
ALPHA = 1e-7

PAIR_FAMILIES = {
    "posterior_raw(SPEC)": dict(family="posterior", model="ideal", normalize=False),
    "posterior": dict(family="posterior", model="ideal"),
    "tempered_b0.5": dict(family="tempered", beta=0.5, model="ideal"),
    "tempered_b2": dict(family="tempered", beta=2.0, model="ideal"),
    "etamix_0.1": dict(family="etamix_post", eta0=0.1, model="ideal"),
    "etamix_0.3": dict(family="etamix_post", eta0=0.3, model="ideal"),
    "etamix_0.5": dict(family="etamix_post", eta0=0.5, model="ideal"),
    "etamix_0.7": dict(family="etamix_post", eta0=0.7, model="ideal"),
    "llr_0.05": dict(family="llr_etamix", eta0=0.05, model="ideal"),
    "llr_0.1": dict(family="llr_etamix", eta0=0.1, model="ideal"),
    "llr_0.2": dict(family="llr_etamix", eta0=0.2, model="ideal"),
    "vis_etamix_0.3": dict(family="etamix_post", eta0=0.3, model="vis", Va=VA, Vb=VB),
    "vis_etamix_0.6": dict(family="etamix_post", eta0=0.6, model="vis", Va=VA, Vb=VB),
    "vis_posterior": dict(family="posterior", model="vis", Va=VA, Vb=VB),
    "vis_llr_0.3": dict(family="llr_etamix", eta0=0.3, model="vis", Va=VA, Vb=VB),
    "vis_llr_0.5": dict(family="llr_etamix", eta0=0.5, model="vis", Va=VA, Vb=VB),
}
GRIDS = {
    "U49": dict(kind="uniform", lo=0.02, hi=0.98, K=49),
    "U20": dict(kind="uniform", lo=0.025, hi=0.975, K=20),
    "G12": dict(kind="geometric", lo=0.05, hi=0.95, K=12),
    "G8": dict(kind="geometric", lo=0.1, hi=0.9, K=8),
    "G5": dict(kind="geometric", lo=0.15, hi=0.75, K=5),
    "G4": dict(kind="geometric", lo=0.2, hi=0.6, K=4),
}
ETAG = dict(lo=0.03, hi=1.0, K=12)
FS = lambda model, bg, **kw: dict(kind="fitted_single", model=model, background=bg, smooth_pseudocounts=16,  # noqa
                                 smooth_reference="ideal_marginals", eps=0.01, **kw)
MIXC = lambda model, bgs: dict(kind="mixture", model=model, eta_grid=ETAG, backgrounds=bgs, eps=0.0,  # noqa
                               smooth_pseudocounts=16, smooth_reference="ideal_marginals")
INDEP = {
    "I1 split2/8 single ideal prodD0": dict(split=dict(num=2, den=8), components=[FS("ideal", "product_d0")]),
    "I2 split4/8 single ideal prodD0": dict(split=dict(num=4, den=8), components=[FS("ideal", "product_d0")]),
    "I3 split1/8 single ideal prodD0": dict(split=dict(num=1, den=8), components=[FS("ideal", "product_d0")]),
    "I4 split2/8 single vis prodD0": dict(split=dict(num=2, den=8), components=[FS("vis", "product_d0", Va=VA, Vb=VB)]),
    "I5 split2/8 single vis unif": dict(split=dict(num=2, den=8), components=[FS("vis", "uniform", Va=VA, Vb=VB)]),
    "I6 split1/8 single vis unif": dict(split=dict(num=1, den=8), components=[FS("vis", "uniform", Va=VA, Vb=VB)]),
    "I7 nosplit mix vis unif": dict(split=dict(num=0, den=8), components=[dict(MIXC("vis", ["uniform"]), Va=VA, Vb=VB)]),
    "I8 nosplit mix ideal unif": dict(split=dict(num=0, den=8), components=[MIXC("ideal", ["uniform"])]),
    "I9 split2/8 vis {unif,prodD0}": dict(split=dict(num=2, den=8), components=[FS("vis", "uniform", Va=VA, Vb=VB),
                                                                               FS("vis", "product_d0", Va=VA, Vb=VB)]),
    "I10 split2/8 mix vis {unif,prodD0}": dict(split=dict(num=2, den=8),
                                              components=[dict(MIXC("vis", ["uniform", "product_d0"]), Va=VA, Vb=VB)]),
}


def rule_dict(fam, grid, ind):
    return dict(alpha1=ALPHA, alpha2=ALPHA, statistic=PAIR_FAMILIES[fam], theta_grid=GRIDS[grid],
                independence=INDEP[ind])


def seed(s):
    return int(hashlib.sha256(s.encode()).hexdigest()[:12], 16)


_LAWS = None


def law(setting, d):
    global _LAWS
    if _LAWS is None:
        _LAWS = np.load(W4NPZ)
    return _LAWS[f"L-direct|T5|4,4|{d}|{setting}"].ravel()


def job(args):
    setting, d, N = args
    rng = np.random.default_rng(seed(f"prereg|{setting}|{d}|{N}"))
    Q = law(setting, d)
    Q = Q / Q.sum()
    parts = rng.multinomial(N // 8, Q, size=(T, 8)).astype(float)
    full = parts.sum(1)
    # independence variants
    ind_res = {}
    first_ind = next(iter(INDEP))
    for name in INDEP:
        rs = S.RuleS(rule_dict("posterior", "G8", name))
        k = rs.split_num
        d0 = parts[:, :k].sum(1) if k > 0 else np.zeros_like(full)
        ind_res[name] = rs.log_e_indep(d0, full - d0) >= rs.thr2
    # pair variants
    out = {}
    for fam, grid in itertools.product(PAIR_FAMILIES, GRIDS):
        rs = S.RuleS(rule_dict(fam, grid, first_ind))
        LE = rs.pair_log_e(full)
        Lm = np.where(np.isnan(LE), np.inf, LE).min(2)
        passes = Lm >= rs.thr1
        npass = passes.sum(1)
        ok_pair = passes[:, d - 1] & (npass == 1)
        bad_pair = (npass == 1) & ~passes[:, d - 1]
        rec = dict(pair_only=int(passes[:, d - 1].sum()))
        for name, ind in ind_res.items():
            rec[name] = (int((ok_pair & ind).sum()), int((bad_pair & ind).sum()))
        out[f"{fam}|{grid}"] = rec
    return dict(setting=setting, d=d, N=N, res=out, indep_only={k: int(v.sum()) for k, v in ind_res.items()})


def n90_interp(Ns, ps, target=0.9):
    ps = np.maximum.accumulate(np.asarray(ps, float))
    if ps[-1] < target:
        return math.inf
    i = int(np.argmax(ps >= target))
    if i == 0:
        return float(Ns[0]) if ps[0] >= target else math.inf
    x0, x1 = math.log(Ns[i - 1]), math.log(Ns[i])
    y0, y1 = ps[i - 1], ps[i]
    return float(math.exp(x0 + (target - y0) / (y1 - y0) * (x1 - x0))) if y1 > y0 else float(Ns[i])


def main():
    nw = int(sys.argv[1]) if len(sys.argv) > 1 else 12
    t0 = time.time()
    tasks = [(st, d, N) for st in NGRID for d in range(1, 11) for N in NGRID[st]]
    tasks.sort(key=lambda t: -t[2])
    with Pool(nw) as pool:
        res = pool.map(job, tasks, chunksize=1)
    print("mc done", round(time.time() - t0, 1), flush=True)
    idx = {(r["setting"], r["d"], r["N"]): r for r in res}
    cands = []
    for fam, grid in itertools.product(PAIR_FAMILIES, GRIDS):
        key = f"{fam}|{grid}"
        for ind in INDEP:
            row = dict(pair_family=fam, theta_grid=grid, independence=ind)
            for st in NGRID:
                n90s, n99s = [], []
                false = 0
                for d in range(1, 11):
                    ps = [idx[(st, d, N)]["res"][key][ind][0] / T for N in NGRID[st]]
                    false += sum(idx[(st, d, N)]["res"][key][ind][1] for N in NGRID[st])
                    n90s.append(n90_interp(NGRID[st], ps))
                    n99s.append(n90_interp(NGRID[st], ps, 0.99))
                row[st] = dict(N90_by_key=n90s, N90_worst=max(n90s), N99_worst=max(n99s), false_cert=false)
            row["J"] = math.sqrt(row["K-median"]["N90_worst"] * row["K-layered"]["N90_worst"])
            cands.append(row)
    # pair-only and indep-only N90 (diagnostics: which part is the bottleneck)
    diag = {}
    for st in NGRID:
        for fam, grid in itertools.product(PAIR_FAMILIES, GRIDS):
            key = f"{fam}|{grid}"
            w = max(n90_interp(NGRID[st], [idx[(st, d, N)]["res"][key]["pair_only"] / T for N in NGRID[st]])
                    for d in range(1, 11))
            diag.setdefault("pair_only_N90_worst", {}).setdefault(key, {})[st] = w
        for ind in INDEP:
            w = max(n90_interp(NGRID[st], [idx[(st, d, N)]["indep_only"][ind] / T for N in NGRID[st]])
                    for d in range(1, 11))
            diag.setdefault("indep_only_N90_worst", {}).setdefault(ind, {})[st] = w
    cands.sort(key=lambda r: r["J"])
    best = cands[0]
    out = dict(objective="min sqrt(N90_worst(K-median) * N90_worst(K-layered)), L-direct/T5/(4,4)", T=T, ngrid=NGRID,
               alpha=ALPHA, pair_families=PAIR_FAMILIES, grids=GRIDS, indep=INDEP, vis_vector=dict(Va=VA, Vb=VB),
               n_candidates=len(cands), candidates=cands, diagnostics=diag, best=best, sec=time.time() - t0)
    with open(os.path.join(HERE, "out", "s2_prereg.json"), "w") as fh:
        json.dump(out, fh, indent=0, default=float)
    print("candidates", len(cands))
    for r in cands[:25]:
        print(f"{r['J']:9.0f}  med {r['K-median']['N90_worst']:8.0f} lay {r['K-layered']['N90_worst']:8.0f}  "
              f"false {r['K-median']['false_cert'] + r['K-layered']['false_cert']}  "
              f"{r['pair_family']} | {r['theta_grid']} | {r['independence']}")
    print("pair-only worst N90 (K-median, K-layered):")
    for k, v in sorted(diag["pair_only_N90_worst"].items(), key=lambda kv: kv[1]["K-median"] * kv[1]["K-layered"]):
        print(f"   {k:32s} {v['K-median']:9.0f} {v['K-layered']:9.0f}")
    print("indep-only worst N90:")
    for k, v in diag["indep_only_N90_worst"].items():
        print(f"   {k:36s} {v['K-median']:9.0f} {v['K-layered']:9.0f}")
    print("sec", round(time.time() - t0, 1))


if __name__ == "__main__":
    main()
