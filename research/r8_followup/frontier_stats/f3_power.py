"""f3_power.py -- power of the generalised rule S vs r at fixed per-stage visibilities (FR-S task 3) and the
candidate-based alternatives on the same tables (FR-S task 4, power part).

Data laws (simulation only, f2_family.py): Q_d = eta m^vis_d(Va, Vb) + (1 - eta) pa x pb, K-median fits of W6a
(L-direct, H-direct; eta = mean fitted eta), m = ceil(log2 r), m = 5 extension "profile" or "uniform".
Rule: generalised rule S, statistic matched to the design visibilities, alpha1(r) = 9e-7/(r-2), alpha2 = 1e-7.

Stage 1 (all keys, T1 tables per key, nested N grid -- counts at N2 = counts at N1 + Mult(N2 - N1, Q)):
  S_r      pair part of rule S at thr1(r) (key d passes all r-2 tests and no other key passes)
  S_11     same at the r = 11 threshold log(1e7)               -> multiplicity (alpha) share
  S_weak   only the weakest pair (d, i*) of f2 at thr1(r)      -> intersection (number of pairs) share
  C_round  rule C pair part (indicator of the rounding candidate map), thr1(r), with uniqueness
  C_map    rule C pair part (indicator of the MAP candidate map)
  U_round, U_map   randomisation criterion: d is the strict top candidate (p-value 1/|K|, e-value |K|)
Stage 2 (2 worst keys of S_r, plus 2 lowest-I(u;v) keys, T2 tables, grid around the stage-1 N90): FULL rule S (pairs + independence e-value,
  index split t mod 8 < 2) at thr1(r) and at log(1e7); independence-only rate.
N90 = smallest N with P >= 0.9 (log-linear interpolation on the grid).  Every wrong-key pass is counted.
Output: out/f3_stage1.json (mode s1), out/f3_power.json (mode s2; contains stage 1 and stage 2)
Run: /Users/topamini/code/양자연구/.venv/bin/python -I f3_power.py <f2_family.json> s1|s2 [workers] [T1] [T2]
"""
import os

for _v in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_v] = "1"

import hashlib  # noqa: E402
import json  # noqa: E402
import math  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402

import numpy as np  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rule_sr as R  # noqa: E402

F2 = json.load(open(sys.argv[1]))
MODE = sys.argv[2] if len(sys.argv) > 2 else "s1"
WORKERS = int(sys.argv[3]) if len(sys.argv) > 3 else 6
T1 = int(sys.argv[4]) if len(sys.argv) > 4 else 1000
T2 = int(sys.argv[5]) if len(sys.argv) > 5 else 500
THR11 = math.log(1e7)
CRIT1 = ["S_r", "S_11", "S_weak", "C_round", "C_map", "U_round", "U_map"]


def seed(s):
    return int(hashlib.sha256(s.encode()).hexdigest()[:12], 16)


def setup(design, variant, r):
    e = F2["design_laws"][f"{design}|{variant}|{r}"]
    Va, Vb, eta = np.array(e["Va"]), np.array(e["Vb"]), e["eta"]
    Q = R.model_laws(r, Va, Vb, eta)
    return e, Va, Vb, Q


def n90(grid, P, target=0.9):
    P = np.asarray(P, float)
    idx = np.where(P >= target)[0]
    if len(idx) == 0:
        return math.inf, "above_grid"
    i = int(idx[0])
    if i == 0:
        return float(grid[0]), "at_or_below_grid_min"
    x0, x1 = math.log(grid[i - 1]), math.log(grid[i])
    p0, p1 = P[i - 1], P[i]
    t = (target - p0) / (p1 - p0) if p1 > p0 else 1.0
    return float(math.exp(x0 + t * (x1 - x0))), "interp"


def nested_grid(base, lo, hi, k):
    g = np.unique((np.round(np.geomspace(lo * base, hi * base, k) / 8) * 8).astype(int))
    return g[g >= 8]


PARTS = os.path.join(HERE, "out", "f3_parts")


def part_path(tag):
    return os.path.join(PARTS, tag.replace("|", "_") + ".json")


def min_log_e_chunked(pt, cnt, chunk=250):
    Lm, LE = [], []
    for s in range(0, len(cnt), chunk):
        a, b = pt.min_log_e(cnt[s:s + chunk])
        Lm.append(a)
        LE.append(b)
    return np.concatenate(Lm), np.concatenate(LE)


def stage1_key(args):
    """one (design, variant, r, key d) of stage 1; result written to out/f3_parts (resumable)."""
    design, variant, r, d = args
    tag = f"s1|{design}|{variant}|{r}|{d}"
    if os.path.exists(part_path(tag)):
        return tag
    t0 = time.time()
    e, Va, Vb, Q = setup(design, variant, r)
    m = len(Va)
    thr_r = math.log(1 / R.alpha_alloc(r)[0])
    rS = R.RuleSR(r, Va, Vb, stat="vis", indep=False)
    Fr = R.stat_candidate(R.cand_round(r, m, m), r)
    Fm = R.stat_candidate(R.cand_map(R.vis_laws(r, Va, Vb)), r)
    grid = nested_grid(e["summary"]["N90_an_r"], 0.05, 14.0, 40)
    rng = np.random.default_rng(seed(f"f3s1|{design}|{variant}|{r}|{d}"))
    istar = e["per_key"][d - 1]["weakest_competitor"] - 1
    cnt = np.zeros((T1, rS.ncell))
    prev = 0
    P = {c: [] for c in CRIT1}
    wrong = {"S_r": 0, "C_round": 0, "C_map": 0}
    others = np.delete(np.arange(r - 1), d - 1)
    for N in grid:
        cnt += rng.multinomial(int(N - prev), Q[d - 1], size=T1)
        prev = N
        Lm, LE = min_log_e_chunked(rS.pt, cnt)
        for name, thr in [("S_r", thr_r), ("S_11", THR11)]:
            ok = (Lm[:, d - 1] >= thr) & ((Lm[:, others] >= thr).sum(1) == 0)
            P[name].append(float(ok.mean()))
        wrong["S_r"] += int((Lm[:, others] >= thr_r).any(1).sum())
        P["S_weak"].append(float((LE[:, d - 1, istar] >= thr_r).mean()))
        for name, F in [("round", Fr), ("map", Fm)]:
            h = cnt @ F.T
            Lc = R.candidate_min_log_e_top2(h)
            okc = (Lc[:, d - 1] >= thr_r) & ((Lc[:, others] >= thr_r).sum(1) == 0)
            P[f"C_{name}"].append(float(okc.mean()))
            wrong[f"C_{name}"] += int((Lc[:, others] >= thr_r).any(1).sum())
            P[f"U_{name}"].append(float((h[:, d - 1] > h[:, others].max(1)).mean()))
    res = dict(design=design, variant=variant, r=r, d=d, grid=grid.tolist(), thr_r=thr_r, P=P, wrong_passes=wrong,
               N90={c: n90(grid, P[c]) for c in CRIT1}, seconds=time.time() - t0)
    tmp = part_path(tag) + ".tmp"
    json.dump(res, open(tmp, "w"), default=float)
    os.replace(tmp, part_path(tag))
    return tag


def stage2(args):
    design, variant, r, d, n90_pair = args
    tag = f"s2|{design}|{variant}|{r}|{d}"
    if os.path.exists(part_path(tag)):
        return tag
    t0 = time.time()
    e, Va, Vb, Q = setup(design, variant, r)
    thr_r = math.log(1 / R.alpha_alloc(r)[0])
    rule = R.RuleSR(r, Va, Vb, stat="vis", indep=True)
    ind = rule.ind
    grid = nested_grid(n90_pair, 0.65, 2.0, 8)
    rng = np.random.default_rng(seed(f"f3s2|{design}|{variant}|{r}|{d}"))
    c0 = np.zeros((T2, rule.ncell))
    c1 = np.zeros((T2, rule.ncell))
    p0 = p1 = 0
    res = dict(cert_r=[], cert_11=[], indep=[], pairs_r=[], wrong_cert=0)
    others = np.delete(np.arange(r - 1), d - 1)
    for N in grid:
        n0, n1 = ind.split_sizes(int(N))
        c0 += rng.multinomial(n0 - p0, Q[d - 1], size=T2)
        c1 += rng.multinomial(n1 - p1, Q[d - 1], size=T2)
        p0, p1 = n0, n1
        full = c0 + c1
        Lm, _ = min_log_e_chunked(rule.pt, full)
        LI = ind.log_e(c0, c1)
        for name, thr in [("cert_r", thr_r), ("cert_11", THR11)]:
            dec = rule.decide_from_parts(Lm, LI, thr1=thr)
            res[name].append(float((dec["cert_key"] == d).mean()))
            if name == "cert_r":
                res["wrong_cert"] += int(((dec["cert_key"] != d) & (dec["cert_key"] != 0)).sum())
        res["indep"].append(float((LI >= rule.thr2).mean()))
        res["pairs_r"].append(float(((Lm[:, d - 1] >= thr_r) & ((Lm[:, others] >= thr_r).sum(1) == 0)).mean()))
    res["N90"] = {k: n90(grid, res[k]) for k in ["cert_r", "cert_11", "indep", "pairs_r"]}
    out = dict(design=design, variant=variant, r=r, d=d, grid=grid.tolist(), res=res, seconds=time.time() - t0)
    tmp = part_path(tag) + ".tmp"
    json.dump(out, open(tmp, "w"), default=float)
    os.replace(tmp, part_path(tag))
    return tag


def run_jobs(fn, jobs):
    """ProcessPoolExecutor with restart: a killed worker raises BrokenProcessPool instead of hanging; finished
    jobs are on disk, so the loop simply resubmits the missing ones (at most 5 rounds)."""
    from concurrent.futures import ProcessPoolExecutor, as_completed
    from concurrent.futures.process import BrokenProcessPool
    for attempt in range(5):
        todo = [j for j in jobs if not os.path.exists(part_path(("s1|" if fn is stage1_key else "s2|") +
                                                                   "|".join(str(x) for x in j[:4])))]
        if not todo:
            return
        try:
            with ProcessPoolExecutor(WORKERS) as ex:
                futs = [ex.submit(fn, j) for j in todo]
                for f in as_completed(futs):
                    f.result()
        except BrokenProcessPool as err:
            print("worker lost, resubmitting:", err, flush=True)
    raise RuntimeError("jobs still missing after 5 rounds")


def main():
    t0 = time.time()
    os.makedirs(PARTS, exist_ok=True)
    configs = [(dz, v, r) for r in sorted(R.PRIMES, reverse=True) for dz in ["H", "L"] for v in ["profile", "uniform"]]
    if MODE == "s1":
        jobs = [(dz, v, r, d) for (dz, v, r) in configs for d in range(1, r)]
        run_jobs(stage1_key, jobs)
        s1 = []
        for dz, v, r in configs:
            parts = [json.load(open(part_path(f"s1|{dz}|{v}|{r}|{d}"))) for d in range(1, r)]
            s1.append(dict(design=dz, variant=v, r=r, grid=parts[0]["grid"], thr_r=parts[0]["thr_r"],
                           per_key={p["d"]: dict(P=p["P"], wrong_passes=p["wrong_passes"], N90=p["N90"]) for p in parts},
                           seconds=sum(p["seconds"] for p in parts)))
        json.dump(dict(T1=T1, stage1=s1, seconds=time.time() - t0), open(os.path.join(HERE, "out", "f3_stage1.json"), "w"),
                  default=float)
        for res in s1:
            w = {c: max(res["per_key"][d]["N90"][c][0] for d in res["per_key"]) for c in CRIT1}
            print(res["design"], res["variant"], res["r"], {c: round(v) if math.isfinite(v) else v for c, v in w.items()},
                  f"{res['seconds']:.0f}s")
        print(f"stage 1 done {time.time() - t0:.0f}s")
        return
    s1 = json.load(open(os.path.join(HERE, "out", "f3_stage1.json")))
    jobs = []
    for res in s1["stage1"]:
        res["per_key"] = {int(k): v for k, v in res["per_key"].items()}
        keys = sorted(res["per_key"], key=lambda d: -res["per_key"][d]["N90"]["S_r"][0])[:2]
        res["worst_keys_S_r"] = keys
        for d in keys:
            jobs.append((res["design"], res["variant"], res["r"], d, res["per_key"][d]["N90"]["S_r"][0]))
    jobs.sort(key=lambda j: -j[2])
    run_jobs(stage2, jobs)
    # phase B: the independence part can bind (m = 5, 1,024 cells).  Add the 2 keys with the smallest mutual
    # information I(u; v) (exact, f2_family per_key) that are not yet covered; their grid is centred on
    # max(own pair N90, largest full-rule N90 of phase A for the same configuration).
    done = {}
    for j in jobs:
        sj = json.load(open(part_path(f"s2|{j[0]}|{j[1]}|{j[2]}|{j[3]}")))
        key = (j[0], j[1], j[2])
        done.setdefault(key, []).append(sj["res"]["N90"]["cert_r"][0])
    jobsB = []
    for res in s1["stage1"]:
        key = (res["design"], res["variant"], res["r"])
        pk = F2["design_laws"][f"{key[0]}|{key[1]}|{key[2]}"]["per_key"]
        covered = set(res["worst_keys_S_r"])
        mi_keys = [x["d"] for x in sorted(pk, key=lambda x: x["MI"]) if x["d"] not in covered][:2]
        res["low_MI_keys"] = mi_keys
        base_full = max(v for v in done[key] if math.isfinite(v))
        for d in mi_keys:
            jobsB.append((key[0], key[1], key[2], d, max(base_full, res["per_key"][d]["N90"]["S_r"][0])))
    jobsB.sort(key=lambda j: -j[2])
    run_jobs(stage2, jobsB)
    jobs = jobs + jobsB
    s2 = [json.load(open(part_path(f"s2|{j[0]}|{j[1]}|{j[2]}|{j[3]}"))) for j in jobs]
    out = dict(T1=s1["T1"], T2=T2, stage1=s1["stage1"], stage2=s2, seconds_stage1=s1["seconds"],
               seconds_stage2=time.time() - t0)
    json.dump(out, open(os.path.join(HERE, "out", "f3_power.json"), "w"), default=float)
    for s in s2:
        print(s["design"], s["variant"], s["r"], s["d"], {k: (round(v[0]) if math.isfinite(v[0]) else v[0]) for k, v in
                                                          s["res"]["N90"].items()}, "wrong", s["res"]["wrong_cert"],
              f"{s['seconds']:.0f}s")
    print(f"stage 2 done {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
