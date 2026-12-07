"""c1_laws.py -- proxy laws (all keys + KF) of every design group, with the UPSTREAM FR-C simulator fc_sim
(not the producer's fs_sim).  One npz per group in out/laws/ (keys 'd<k>' and 'KF'); durations in out/c1_index.json.
Groups: the 56 groups of the producer's design list (r, (m,m), setting, factor, B), B_opt and B_cons as in FR-C.
Resumable (existing groups are skipped).  Usage: python -I c1_laws.py [workers=2] [filter substring]
"""
import json
import os
import sys
import time
from multiprocessing import Pool

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ck_lib as CL  # noqa: E402
import numpy as np  # noqa: E402

LAWDIR = os.path.join(CL.OUT, "laws")
IDX = os.path.join(CL.OUT, os.environ.get("CK_IDX", "c1_index.json"))


def groups():
    g = []
    F3 = (1.0, 1.5, 2.0)
    for st in ("K-median", "K-good"):
        g += [(11, 4, st, f, 66.0) for f in F3]
        g += [(13, 4, st, f, 80.5) for f in F3]
        g += [(13, 4, st, f, 243.0) for f in F3]
        g += [(17, 4, st, f, 201.0) for f in F3]
        g += [(17, 4, st, 1.0, 606.0)]
        g += [(19, 4, st, f, 316.25) for f in F3]
        g += [(19, 4, st, 1.0, 955.0)]
        g += [(23, 4, st, f, 353.6) for f in (1.0, 1.5)]
        g += [(17, 5, st, f, 201.0) for f in F3]
        g += [(19, 5, st, f, 316.25) for f in F3]
        g += [(23, 5, st, f, 353.6) for f in F3]
    return g


def job(args):
    """per-key resumable: each key's law is cached in out/laws/partial/ before the group file is written."""
    r, m, st, f, B, kap = args
    t0 = time.time()
    name = CL.group_name(r, m, st, f, B)
    pdir = os.path.join(LAWDIR, "partial")
    os.makedirs(pdir, exist_ok=True)
    laws, durs = {}, {}
    bud = None
    for k in list(range(1, r)) + ["KF"]:
        fn = os.path.join(pdir, f"{name}__{k}.npz")
        if os.path.exists(fn):
            z = np.load(fn)
            laws[k], durs[k], bud = np.asarray(z["Q"]), float(z["dur"]), float(z["bud"])
            continue
        if k == "KF":
            L1, D1, bud = CL.sim_group(r, m, st, f, B, kap, keys=[])
        else:
            L1, D1, bud = CL.sim_group(r, m, st, f, B, kap, keys=[k], skip_kf=True)
        laws[k], durs[k] = L1[k], D1[k]
        np.savez(fn, Q=laws[k], dur=durs[k], bud=bud)
    np.savez(os.path.join(LAWDIR, name + ".npz"), **{("KF" if k == "KF" else f"d{k}"): v for k, v in laws.items()})
    return name, dict(r=r, m=m, setting=st, factor=f, B=B, kappa=kap, budget_cz=bud,
                      dur_us={str(k): v * 1e6 for k, v in durs.items()},
                      dur_us_mean_keys=float(np.mean([v for k, v in durs.items() if k != "KF"])) * 1e6,
                      sec=time.time() - t0)


def main():
    workers = int(sys.argv[1]) if len(sys.argv) > 1 else 2
    flt = sys.argv[2] if len(sys.argv) > 2 else ""
    os.makedirs(LAWDIR, exist_ok=True)
    idx = json.load(open(IDX)) if os.path.exists(IDX) else {}
    main_idx = os.path.join(CL.OUT, "c1_index.json")
    done = dict(idx, **(json.load(open(main_idx)) if os.path.exists(main_idx) else {}))
    kap = CL.kappas()
    jobs = []
    for (r, m, st, f, B) in groups():
        name = CL.group_name(r, m, st, f, B)
        excl = [e for e in os.environ.get("CK_EXCLUDE", "").split(",") if e]
        if name in done or flt not in name or any(e in name for e in excl):
            continue
        jobs.append((r, m, st, f, B, kap[st]))
    jobs.sort(key=lambda j: (j[1], j[0], j[4]))
    print("jobs", len(jobs), flush=True)
    with Pool(workers) as pool:
        for name, info in pool.imap_unordered(job, jobs):
            idx = json.load(open(IDX)) if os.path.exists(IDX) else {}
            idx[name] = info
            json.dump(idx, open(IDX, "w"), indent=1)
            print(name, f"{info['sec']:.0f}s dur {info['dur_us_mean_keys']:.3f}us KF {info['dur_us']['KF']:.3f}", flush=True)


if __name__ == "__main__":
    main()
