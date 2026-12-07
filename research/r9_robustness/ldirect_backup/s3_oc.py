"""s3_oc.py -- end-to-end operating characteristic of the fixed-N campaign v4.1 procedure (chunked, resumable).

Simulation only.  For each campaign: Job A (KAT k = 2, 3 @ N, KF @ N, CALA/CALB @ 8,192, CALC/CALD @ 2,048) -> gate
(rule S v3 with the design's visibilities, order guard, canaries, frozen KF alarm, KAT verdicts, KF-G STOP) -> Job B
(10 targets @ N, replica KATs @ N, KF replica @ N, CALA..CALD @ 2,048) -> strict-replica validity + KF-G INVALID ->
outcome.  Exact dmsim laws of the per-KEY circuits (out/laws_<design>_by_key.npz).  Job B is drawn for every
campaign (counterfactual) and used for the reported outcome only when the gate says RUN_B.
Each chunk (250 campaigns; 100 for N > 16,384) is written to out/chunks/<design>_N<N>_<setting>_<start>.npz
(KEY-indexed per-trial arrays, no IDs) and skipped on re-run; the run stops starting new chunks after the time budget.

Usage: OMP_NUM_THREADS=2 python -I -B s3_oc.py DESIGN(L|H) N SETTINGS(comma) T_PER_SETTING [BUDGET_S=780] [WORKERS=2]
"""
import sys

sys.dont_write_bytecode = True
import os  # noqa: E402
import time  # noqa: E402
from multiprocessing import Pool  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402

import ldlib as LD  # noqa: E402

CHUNKS = os.path.join(LD.OUT, "chunks")
_C = {}
T0 = time.time()


def chunk_size(N):
    return 250 if N <= 16384 else 100


def chunk_path(design, N, setting, start):
    return os.path.join(CHUNKS, f"{design}_N{N}_{setting}_{start:06d}.npz")


def ctx(design, N, setting):
    if ("c41",) not in _C:
        _C[("c41",)] = LD.load_campaign_v41()
    if ("cs", N) not in _C:
        _C[("cs", N)] = LD.campaign_structure(_C[("c41",)], None if N == 8192 else N)
    if ("rs", design) not in _C:
        _C[("rs", design)] = LD.WL.rule(LD.DESIGNS[design])[1]
    if ("laws", design, setting) not in _C:
        _C[("laws", design, setting)] = LD.KeyLaws(design, setting)
    return _C[("cs", N)], _C[("rs", design)], _C[("laws", design, setting)]


def task(a):
    design, N, setting, start, T, deadline = a
    if time.time() > deadline:
        return a, "skipped-time"
    path = chunk_path(design, N, setting, start)
    if os.path.exists(path):
        return a, "exists"
    cs, rs, laws = ctx(design, N, setting)
    t = time.time()
    tag = f"r9ld|{LD.CAMPAIGN_SHA[:16]}|{design}|{N}|{setting}|{start}"
    out = LD.run_batch(cs, laws, T, tag, rs)
    tmp = path[:-4] + ".tmp.npz"
    np.savez_compressed(tmp, **out)
    os.replace(tmp, path)
    return a, f"done {time.time() - t:.1f}s"


def main():
    design, N = sys.argv[1], int(sys.argv[2])
    settings = sys.argv[3].split(",")
    T = int(sys.argv[4])
    budget = float(sys.argv[5]) if len(sys.argv) > 5 else 780.0
    nw = int(sys.argv[6]) if len(sys.argv) > 6 else 2
    nw = min(nw, 2)                                  # task limit: at most 2 worker processes
    os.makedirs(CHUNKS, exist_ok=True)
    cs = chunk_size(N)
    deadline = T0 + budget
    jobs = []
    for s in settings:
        for start in range(0, T, cs):
            if not os.path.exists(chunk_path(design, N, s, start)):
                jobs.append((design, N, s, start, min(cs, T - start), deadline))
    print(f"{design} N={N} {settings} T={T}: {len(jobs)} chunks pending", flush=True)
    nd = 0
    with Pool(nw) as pool:
        for a, st in pool.imap_unordered(task, jobs, chunksize=1):
            if st.startswith("done"):
                nd += 1
                if nd % 10 == 0:
                    print(f"  {nd} chunks done, {time.time() - T0:.0f}s", flush=True)
    left = sum(1 for (d, n, s, st, t, _) in jobs if not os.path.exists(chunk_path(d, n, s, st)))
    print(f"finished: {nd} new chunks, {left} still pending, {time.time() - T0:.0f}s", flush=True)
    sys.exit(0 if left == 0 else 3)


if __name__ == "__main__":
    main()
