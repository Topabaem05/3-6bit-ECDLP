"""c1_scan.py -- r9 / coherent: scenario scans (simulation only).

For every scenario point (base incoherent setting + coherent error spec, cohlib.coh_params):
  laws      19 exact laws (CohBranchDM), cached in laws/
  diag      law-level diagnostics: rule S v3 class-(ii) margin min_j E_Q[f_d - f_j] and weakest pair growth per key
            (key order), KF mutual information / TVD to its marginal product / largest key advantage of the pair
            statistic, max TVD of each circuit family to the K-median law, law-level CAL / pre-job modal cells
  prejob    calibration pre-job verdict probabilities (cohcamp.prejob: P1 modal, S_leak, S_q0, S_q1; 20,000 MC + exact)
  campaign  T end-to-end campaigns of v4.1 (cohcamp.run_campaigns, counterfactual Job B), chunks of 500, seeds from
            the point tag and the chunk index (resumable: a point file is reused if it has >= T trials)
Output: out/points/<hash>.json per point and out/scan_<grid>.json (list of point summaries).
Run: OMP_NUM_THREADS=2 python -I -B c1_scan.py <grid> <T> [workers=2]
Grids: coarse (log grid, both signs, base K-median and none), fine_* (dense grids chosen after 'coarse'),
       baseline (K-median, x1.5, x2 without coherent error).
"""
import hashlib
import json
import os
import sys
import time
from multiprocessing import Pool

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402

import cohlib as C  # noqa: E402

PTS = os.path.join(C.OUT, "points")
CHUNK = 500


def grid(name):
    g = []
    if name == "coarse":
        for base in ("K-median", "none"):
            for s in (1, -1):
                for e in (0.005, 0.01, 0.02, 0.03, 0.05, 0.07, 0.1, 0.15, 0.2, 0.3):
                    g.append(dict(base=base, kind="OR", eps=s * e))
                for p in (0.02, 0.05, 0.1, 0.15, 0.2, 0.3, 0.4, 0.6, 0.8, 1.2):
                    g.append(dict(base=base, kind="CP", phi=s * p))
                for t in (0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.7, 1.0, 1.3):
                    g.append(dict(base=base, kind="RB", theta=s * t))
        return g
    if name == "baseline":
        return [dict(base=b) for b in ("K-median", "K-median-x1.5", "K-median-x2")]
    if name.startswith("file:"):
        return C.loadj(os.path.join(HERE, name[5:]))
    raise ValueError(name)


def point_file(spec):
    return os.path.join(PTS, hashlib.sha256(C.spec_tag(spec).encode()).hexdigest()[:20] + ".json")


# ------------------------------------------------------------------ worker tasks
_X = {}


def _ctx():
    if not _X:
        import cohcamp as K
        _X["K"] = K
        _X["km"] = C.get_laws(dict(base="K-median"))
    return _X


def diag(spec):
    X = _ctx()
    K = X["K"]
    laws = C.get_laws(spec)
    _, _, rs = K.campaign()
    km = X["km"]
    marg = [rs.margins(C.norm(laws[f"d{d}"]), d) for d in C.KEYS]
    grow = [rs.growth(C.norm(laws[f"d{d}"]), d) for d in C.KEYS]
    wadv = []                                               # max_{j != d} min_{i != j} E_Q[f_j - f_i]  (> 0: a
    for d in C.KEYS:                                        # wrong key is the strict g-maximizer of target d's law)
        Ed = rs.f @ C.norm(laws[f"d{d}"])
        wadv.append(max(min(float(Ed[j] - Ed[i]) for i in range(10) if i != j) for j in range(10) if j != d - 1))
    kf = C.norm(laws["KF"])
    Ef = rs.f @ kf
    adv = max(min(float(Ef[j] - Ef[i]) for i in range(10) if i != j) for j in range(10))
    P2 = kf.reshape(16, 16)
    out = dict(
        class_ii_margin_by_key_in_key_order=[m[0] for m in marg],
        class_ii_margin_min=min(m[0] for m in marg),
        class_ii_all=all(m[0] > 0 for m in marg),
        n_keys_outside_class_ii=sum(1 for m in marg if m[0] <= 0),
        pair_growth_by_key_in_key_order=grow, pair_growth_min=min(grow),
        tvd_to_ideal_by_key_in_key_order=[C.tvd(laws[f"d{d}"], C.ideal_law(d)) for d in C.KEYS],
        kf_mi_nats=C.W8L.mutual_information(P2), kf_tvd_to_product=C.W8L.product_tvd(P2),
        kf_max_key_advantage=adv,
        wrong_key_strict_advantage_by_key_in_key_order=wadv,
        wrong_key_strict_advantage_max=max(wadv),
        n_keys_with_wrong_key_g_maximizer=sum(1 for a in wadv if a > 0),
        max_tvd_to_kmedian={fam: max(C.tvd(laws[n], km[n]) for n in names) for fam, names in
                            (("targets", [f"d{d}" for d in C.KEYS]), ("KF", ["KF"]), ("CAL", C.CAL_IDS),
                             ("prejob", C.PRE_IDS))},
    )
    c0 = C.loadj(C.CAMPAIGN)
    pats = c0["calibration"]["patterns"]
    import w11lib as WL
    out["cal_p_pattern_cell"] = {n: float(C.norm(laws[n])[WL.pattern_cell(pats[n])]) for n in C.CAL_IDS}
    out["cal_law_mode_is_pattern"] = {n: bool(int(np.argmax(laws[n])) == WL.pattern_cell(pats[n])) for n in C.CAL_IDS}
    pj = K.prejob(laws, n_mc=20000, seed_tag="pre|" + C.spec_tag(spec))
    return ("diag", C.spec_tag(spec), dict(diag=out, prejob=pj))


def camp(spec, i, T):
    X = _ctx()
    laws = C.get_laws(spec)
    b = X["K"].run_campaigns(laws, T, f"r9coh|{C.spec_tag(spec)}|{i}")
    return ("camp", C.spec_tag(spec), b)


def _run(task):
    kind = task[0]
    if kind == "diag":
        return diag(task[1])
    return camp(task[1], task[2], task[3])


def main():
    gname = sys.argv[1]
    T = int(sys.argv[2])
    nw = int(sys.argv[3]) if len(sys.argv) > 3 else 2
    os.makedirs(PTS, exist_ok=True)
    t0 = time.time()
    specs = grid(gname)
    todo, tasks = [], []
    for sp in specs:
        f = point_file(sp)
        if os.path.exists(f) and C.loadj(f)["trials"] >= T:
            continue
        todo.append(sp)
        C.get_laws(sp)                                      # laws first (fast, avoids duplicate work in workers)
        tasks.append(("diag", sp))
        for i, k in enumerate(range(0, T, CHUNK)):
            tasks.append(("camp", sp, i, min(CHUNK, T - k)))
    print(f"grid {gname}: {len(specs)} points, {len(todo)} to run, {len(tasks)} tasks", flush=True)
    by = {C.spec_tag(sp): dict(spec=sp, batches=[], diag=None) for sp in todo}
    if tasks:
        import cohcamp as K
        with Pool(nw) as pool:
            for kind, tag, res in pool.imap_unordered(_run, tasks, chunksize=1):
                e = by[tag]
                if kind == "diag":
                    e["diag"] = res
                else:
                    e["batches"].append(res)
                nchunks = len(range(0, T, CHUNK))
                if e["diag"] is not None and len(e["batches"]) == nchunks:
                    red = K.reduce_batches(e["batches"])
                    rec = dict(tag=tag, spec=e["spec"], kw=C.coh_params(e["spec"]), trials=red["trials"],
                               campaign=red, diag=e["diag"]["diag"], prejob=e["diag"]["prejob"])
                    C.dumpj(rec, point_file(e["spec"]))
                    v = red["v41"]
                    print(f"{tag:44s} T={red['trials']} RUN_B {v['p_run_b']:.3f} valid {v['p_valid_and_run']:.3f} "
                          f"succ {v['p_success']:.4f} E[ok] {v['expected_correct_certs']:.2f} "
                          f"FC {v['false_cert_tables_reported']} rawFC {v['raw_false_cert_tables_counterfactual']} "
                          f"START {rec['prejob']['p_start']:.3f} marg {rec['diag']['class_ii_margin_min']:+.4f} "
                          f"[{time.time() - t0:.0f}s]", flush=True)
                    e["batches"] = None
    rows = []
    for sp in specs:
        r = C.loadj(point_file(sp))
        rows.append(r)
    C.dumpj(dict(grid=gname, T=T, points=rows, sec=round(time.time() - t0, 1)),
            os.path.join(C.OUT, f"scan_{gname.replace('file:', '').replace('/', '_').replace('.json', '')}.json"))
    print("done", gname, round(time.time() - t0, 1), "s")


if __name__ == "__main__":
    main()
