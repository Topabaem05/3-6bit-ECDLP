"""t2_laws.py -- exact noisy PROXY laws of ALL r-1 keys and of the key-free control KF, per group
(r, (m_a, m_b), setting, noise scale, block CZ B).  Model and kappa: FR-C (fs_sim.py docstring).

Groups (B_opt = W1a-level optimistic block, B_cons = verified FR-C block, see fs_lib.DESIGNS):
  r = 11 (4,4) B 66 (proxy anchor; total 330 CZ as the delivered r = 11 H-direct circuits)   x1, x1.5, x2
  r = 13 (4,4) B_opt 80.5 and B_cons 243                                                      x1, x1.5, x2
  r = 17 (4,4) and (5,5) B_opt 201; (4,4) B_cons 606 (x1 only)                                x1, x1.5, x2
  r = 19 (4,4) and (5,5) B_opt 316.25; (4,4) B_cons 955 (x1 only)                             x1, x1.5, x2
  r = 23 (5,5) B_opt 353.6 (x1, x1.5, x2); (4,4) B_opt 353.6 (x1, x1.5)
Settings: K-median, K-good (SPEC section 6); x f scales e1, e2, e_ro by f and T1, T2 by 1/f (REPORT 0.3).
Output: out/laws/<group>.npz (arrays d1..d{r-1}, KF; dur_s per law), out/t2_laws_index.json
Run: /Users/topamini/code/양자연구/.venv/bin/python -I t2_laws.py [workers=2]
"""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fs_lib as FS  # noqa: E402

FS.limit_threads(1)
import time  # noqa: E402
from multiprocessing import Pool  # noqa: E402

import numpy as np  # noqa: E402

import fs_sim as SS  # noqa: E402

SETTINGS = ("K-median", "K-good")


def groups():
    D = FS.DESIGNS
    g = []
    for st in SETTINGS:
        for sc in (1.0, 1.5, 2.0):
            g.append((11, (4, 4), st, sc, 66.0))
            g.append((13, (4, 4), st, sc, D[13]["B_opt"]))
            g.append((13, (4, 4), st, sc, D[13]["B_cons"]))
            for r in (17, 19):
                g.append((r, (4, 4), st, sc, D[r]["B_opt"]))
                g.append((r, (5, 5), st, sc, D[r]["B_opt"]))
            g.append((23, (5, 5), st, sc, D[23]["B_opt"]))
            if sc < 2.0:
                g.append((23, (4, 4), st, sc, D[23]["B_opt"]))
        for r in (17, 19):
            g.append((r, (4, 4), st, 1.0, D[r]["B_cons"]))
    return g


def gname(r, cfg, st, sc, B):
    return f"r{r}_m{cfg[0]}{cfg[1]}_{st}_x{sc:g}_B{B:g}"


def job(args):
    r, cfg, st, sc, B = args
    t0 = time.time()
    kap = FS.kappas()[st]
    arrs, durs = {}, {}
    for d in list(range(1, r)) + ["KF"]:
        Q, dur, bud = SS.simulate_law(r, cfg[0], cfg[1], d, B, kap, st, sc)
        arrs[f"d{d}" if d != "KF" else "KF"] = Q.ravel()
        durs[str(d)] = dur
    path = os.path.join(FS.LAWS, gname(*args) + ".npz")
    tmp = path + ".tmp.npz"
    np.savez(tmp, dur_s=np.array([durs[str(d)] for d in list(range(1, r)) + ["KF"]]), **arrs)
    os.replace(tmp, path)
    return dict(name=gname(*args), r=r, cfg=list(cfg), setting=st, scale=sc, B=B, kappa=kap, budget_cz=bud,
                dur_us_mean_keys=float(np.mean([durs[str(d)] for d in range(1, r)]) * 1e6),
                dur_us_kf=durs["KF"] * 1e6, sec=time.time() - t0, sha256=FS.sha256_file(path))


def main():
    workers = int(sys.argv[1]) if len(sys.argv) > 1 else 2
    os.makedirs(FS.LAWS, exist_ok=True)
    idx_path = os.path.join(FS.OUT, "t2_laws_index.json")
    idx = FS.loadj(idx_path) if os.path.exists(idx_path) else {}
    todo = [g for g in groups() if gname(*g) not in idx or not os.path.exists(os.path.join(FS.LAWS, gname(*g) + ".npz"))]
    todo.sort(key=lambda g: (g[0], g[1][0] + g[1][1], g[4]))
    print("groups to simulate", len(todo), flush=True)
    with Pool(workers) as pool:
        for res in pool.imap_unordered(job, todo):
            idx[res["name"]] = res
            FS.dumpj(idx, idx_path)
            print(res["name"], f"{res['sec']:.0f}s dur {res['dur_us_mean_keys']:.1f}us", flush=True)


if __name__ == "__main__":
    main()
