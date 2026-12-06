"""s2b_prereg_round2.py -- pre-registration ROUND 2 (SIMULATION ONLY).  Why a second round (stated before running):
round 1 (s2_prereg.py, out/s2_prereg.json) selected an uncentred statistic (vis_llr_0.5 | G4).  An exact check made
AFTER round 1 showed that every uncentred family -- including the SPEC section 9 default posterior g -- loses class-(ii)
membership (negative margin min_j E_Q[f_d - f_j] for some key) for L-direct under K-median-x2 (and H-direct under
x2.5): a wrong key becomes the f-maximiser while u and v are still dependent, i.e. rule S would certify a wrong key
for large N.  Cause: the product-background part of the noisy law biases E[f_d - f_j].  Remedy candidates: double-
centred statistics (rule_s.double_center), whose background bias is second order.  The round-1 winner's theta grid G4
(theta >= 0.2) also loses most of its growth for weak signals.

Declared selection rule of round 2 (fixed before this script was run):
  admissible  (A1) exact class-(ii) margin > 0 for every key of L-direct T5 (4,4) under the 6 SPEC settings and
                   K-median-x{1.5, 2, 2.5, 3};
              (A2) theta-grid adequacy: worst-pair expected growth with the grid >= 0.9 x the growth with a fine grid
                   (999 points), exact, under K-median-x1.5 and K-median-x2.
  objective   J = sqrt(N90_worst(K-median) * N90_worst(K-layered)) (as round 1), Monte Carlo on common tables.
  ties (J within 1 %): smallest independence-only worst N90 under the readout-bias stress law (K-median laws passed
              through an asymmetric flip channel p01 = 0.005, p10 = 0.03 on all 8 record bits), then smallest
              independence-only J.
Output: out/s2b_prereg_round2.json
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s2b_prereg_round2.py [workers]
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
from s2_prereg import n90_interp  # noqa: E402

LNPZ = os.path.join(HERE, "out", "s4_ldirect_laws.npz")
VIS = json.load(open(os.path.join(HERE, "out", "s1_visfit.json")))["designs"]["L-direct/T5/(4,4)"]
VA, VB = VIS["Va"], VIS["Vb"]
T = 2000
ALPHA = 1e-7
NGRID = {"K-median": [1600, 2000, 2400, 2800, 3200, 3600, 4000, 4800, 5600, 6400, 8000, 9600, 12000],
         "K-layered": [4800, 5600, 6400, 7200, 8000, 9600, 11200, 12800, 14400, 16000, 19200, 24000, 28800, 33600,
                       40000],
         "K-median-stress": [1600, 2000, 2400, 2800, 3200, 3600, 4000, 4800, 5600, 6400, 8000, 9600, 12000, 16000]}
STRESS = dict(p01=0.005, p10=0.03)
A1_SCEN = ["K-median", "K-layered", "K-good", "K-slow", "K-mcm3", "K-mcm5", "K-median-x1.5", "K-median-x2",
           "K-median-x2.5", "K-median-x3"]
A2_SCEN = ["K-median-x1.5", "K-median-x2"]

V = dict(model="vis", Va=VA, Vb=VB)
C = dict(center="uniform")
PAIR_FAMILIES = {
    "posterior_raw(SPEC)": dict(family="posterior", model="ideal", normalize=False),
    "vis_llr_0.5": dict(family="llr_etamix", eta0=0.5, **V),
    "c_posterior": dict(family="posterior", model="ideal", **C),
    "c_etamix_0.3": dict(family="etamix_post", eta0=0.3, model="ideal", **C),
    "c_etamix_0.5": dict(family="etamix_post", eta0=0.5, model="ideal", **C),
    "c_llr_0.1": dict(family="llr_etamix", eta0=0.1, model="ideal", **C),
    "c_vis_llr_0.3": dict(family="llr_etamix", eta0=0.3, **V, **C),
    "c_vis_llr_0.5": dict(family="llr_etamix", eta0=0.5, **V, **C),
    "c_vis_etamix_0.3": dict(family="etamix_post", eta0=0.3, **V, **C),
    "c_vis_etamix_0.6": dict(family="etamix_post", eta0=0.6, **V, **C),
    "c_vis_posterior": dict(family="posterior", **V, **C),
}
GRIDS = {
    "U49": dict(kind="uniform", lo=0.02, hi=0.98, K=49),
    "G12": dict(kind="geometric", lo=0.05, hi=0.95, K=12),
    "G8": dict(kind="geometric", lo=0.1, hi=0.9, K=8),
    "G5": dict(kind="geometric", lo=0.15, hi=0.75, K=5),
    "G4": dict(kind="geometric", lo=0.2, hi=0.6, K=4),
    "G8w": dict(kind="geometric", lo=0.05, hi=0.8, K=8),
    "G10w": dict(kind="geometric", lo=0.03, hi=0.9, K=10),
    "G6w": dict(kind="geometric", lo=0.06, hi=0.7, K=6),
}
ETAG = dict(lo=0.03, hi=1.0, K=12)
FS = lambda bg: dict(kind="fitted_single", model="vis", Va=VA, Vb=VB, background=bg, smooth_pseudocounts=16,  # noqa
                     smooth_reference="ideal_marginals", eps=0.01)
INDEP = {
    "I4 split2/8 single vis prodD0": dict(split=dict(num=2, den=8), components=[FS("product_d0")]),
    "I5 split2/8 single vis unif": dict(split=dict(num=2, den=8), components=[FS("uniform")]),
    "I7 nosplit mix vis unif": dict(split=dict(num=0, den=8), components=[
        dict(kind="mixture", model="vis", Va=VA, Vb=VB, eta_grid=ETAG, backgrounds=["uniform"], eps=0.0)]),
    "I9 split2/8 vis {unif,prodD0}": dict(split=dict(num=2, den=8), components=[FS("uniform"), FS("product_d0")]),
    "I11 split1/8 vis {unif,prodD0}": dict(split=dict(num=1, den=8), components=[FS("uniform"), FS("product_d0")]),
}


def rule_dict(fam, grid, ind):
    return dict(alpha1=ALPHA, alpha2=ALPHA, statistic=PAIR_FAMILIES[fam], theta_grid=GRIDS[grid],
                independence=INDEP[ind])


def seed(s):
    return int(hashlib.sha256(s.encode()).hexdigest()[:12], 16)


_Z = {}


def law(setting, d):
    if "z" not in _Z:
        _Z["z"] = dict(np.load(LNPZ))
    z = _Z["z"]
    if setting == "K-median-stress":
        Q = z[f"L-direct|T5|4,4|{d}|K-median"]
        Q = S.D.bitflip_channel(Q / Q.sum(), 4, 4, STRESS["p01"], STRESS["p10"])
    else:
        Q = z[f"L-direct|T5|4,4|{d}|{setting}"]
    Q = np.asarray(Q, float).ravel()
    return Q / Q.sum()


def job(args):
    setting, d, N = args
    rng = np.random.default_rng(seed(f"prereg2|{setting}|{d}|{N}"))
    Q = law(setting, d)
    parts = rng.multinomial(N // 8, Q, size=(T, 8)).astype(float)
    full = parts.sum(1)
    ind_res = {}
    for name in INDEP:
        rs = S.RuleS(rule_dict("c_vis_llr_0.5", "G8", name))
        k = rs.split_num
        d0 = parts[:, :k].sum(1) if k > 0 else np.zeros_like(full)
        ind_res[name] = rs.log_e_indep(d0, full - d0) >= rs.thr2
    out = {}
    first = next(iter(INDEP))
    for fam, grid in itertools.product(PAIR_FAMILIES, GRIDS):
        rs = S.RuleS(rule_dict(fam, grid, first))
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


def admissibility():
    fine = dict(kind="uniform", lo=0.001, hi=0.999, K=999)
    res = {}
    for fam in PAIR_FAMILIES:
        base = dict(alpha1=ALPHA, alpha2=ALPHA, statistic=PAIR_FAMILIES[fam], independence=INDEP["I5 split2/8 single vis unif"])
        rf = S.RuleS(dict(base, theta_grid=fine))
        margins = {sc: min(rf.margins(law(sc, d), d)[0] for d in range(1, 11)) for sc in A1_SCEN}
        A1 = all(m > 0 for m in margins.values())
        gfine = {sc: min(rf.growth(law(sc, d), d) for d in range(1, 11)) for sc in A2_SCEN}
        for grid in GRIDS:
            rg = S.RuleS(dict(base, theta_grid=GRIDS[grid]))
            g = {sc: min(rg.growth(law(sc, d), d) for d in range(1, 11)) for sc in A2_SCEN}
            ratio = {sc: (g[sc] / gfine[sc] if gfine[sc] > 0 else -math.inf) for sc in A2_SCEN}
            A2 = all(r >= 0.9 for r in ratio.values())
            res[f"{fam}|{grid}"] = dict(margins=margins, A1=A1, growth_grid=g, growth_fine=gfine, ratio=ratio, A2=A2,
                                        b_min=float(rg.b.min()))
    return res


def main():
    nw = int(sys.argv[1]) if len(sys.argv) > 1 else 12
    t0 = time.time()
    adm = admissibility()
    print("admissibility done", round(time.time() - t0, 1), flush=True)
    tasks = [(st, d, N) for st in NGRID for d in range(1, 11) for N in NGRID[st]]
    tasks.sort(key=lambda t: -t[2])
    with Pool(nw) as pool:
        res = pool.map(job, tasks, chunksize=1)
    print("mc done", round(time.time() - t0, 1), flush=True)
    idx = {(r["setting"], r["d"], r["N"]): r for r in res}
    ind_diag = {}
    for ind in INDEP:
        ind_diag[ind] = {st: max(n90_interp(NGRID[st], [idx[(st, d, N)]["indep_only"][ind] / T for N in NGRID[st]])
                                 for d in range(1, 11)) for st in NGRID}
        ind_diag[ind]["J_indep"] = math.sqrt(ind_diag[ind]["K-median"] * ind_diag[ind]["K-layered"])
    cands = []
    for fam, grid in itertools.product(PAIR_FAMILIES, GRIDS):
        key = f"{fam}|{grid}"
        po = {st: max(n90_interp(NGRID[st], [idx[(st, d, N)]["res"][key]["pair_only"] / T for N in NGRID[st]])
                      for d in range(1, 11)) for st in NGRID}
        for ind in INDEP:
            row = dict(pair_family=fam, theta_grid=grid, independence=ind, A1=adm[key]["A1"], A2=adm[key]["A2"],
                       pair_only_N90_worst=po, indep_only_N90_worst=ind_diag[ind])
            for st in NGRID:
                n90s, false = [], 0
                for d in range(1, 11):
                    ps = [idx[(st, d, N)]["res"][key][ind][0] / T for N in NGRID[st]]
                    false += sum(idx[(st, d, N)]["res"][key][ind][1] for N in NGRID[st])
                    n90s.append(n90_interp(NGRID[st], ps))
                row[st] = dict(N90_by_key=n90s, N90_worst=max(n90s), false_cert=false)
            row["J"] = math.sqrt(row["K-median"]["N90_worst"] * row["K-layered"]["N90_worst"])
            cands.append(row)
    adm_c = [r for r in cands if r["A1"] and r["A2"]]
    adm_c.sort(key=lambda r: r["J"])
    bestJ = adm_c[0]["J"]
    tied = [r for r in adm_c if r["J"] <= 1.01 * bestJ]
    tied.sort(key=lambda r: (r["indep_only_N90_worst"]["K-median-stress"], r["indep_only_N90_worst"]["J_indep"], r["J"]))
    best = tied[0]
    cands.sort(key=lambda r: r["J"])
    out = dict(selection_rule=__doc__, T=T, ngrid=NGRID, stress=STRESS, pair_families=PAIR_FAMILIES, grids=GRIDS,
               indep=INDEP, vis_vector=dict(Va=VA, Vb=VB), admissibility=adm, indep_diag=ind_diag,
               n_candidates=len(cands), n_admissible=len(adm_c), candidates=cands, tied_within_1pct=tied, best=best,
               sec=time.time() - t0)
    with open(os.path.join(HERE, "out", "s2b_prereg_round2.json"), "w") as fh:
        json.dump(out, fh, indent=0, default=float)
    print("candidates", len(cands), "admissible", len(adm_c))
    print("admissibility by pair candidate (A1 margins>0, A2 grid adequacy):")
    for k, v in adm.items():
        print(f"   {k:30s} A1={v['A1']!s:5s} A2={v['A2']!s:5s} minmargin={min(v['margins'].values()):+.5f} "
              f"ratio1.5={v['ratio']['K-median-x1.5']:.3f} ratio2={v['ratio']['K-median-x2']:.3f}")
    for r in cands[:40]:
        print(f"{r['J']:9.0f} med {r['K-median']['N90_worst']:7.0f} lay {r['K-layered']['N90_worst']:7.0f} "
              f"str {r['K-median-stress']['N90_worst']:7.0f} adm={r['A1'] and r['A2']!s:5s} "
              f"{r['pair_family']} | {r['theta_grid']} | {r['independence']}")
    print("indep diag:", json.dumps(ind_diag, default=float))
    print("BEST:", best["pair_family"], best["theta_grid"], best["independence"], best["J"])
    print("sec", round(time.time() - t0, 1))


if __name__ == "__main__":
    main()
