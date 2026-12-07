"""xc1_laws.py -- exact cell laws of all circuits for every scenario with the checker's own simulator.
Usage: python -I -B xc1_laws.py [all|extra|name ...]   (2 worker processes, OMP_NUM_THREADS=2 set by caller)
Writes out/laws/<scenario>.npz (keys T1..T10, KF, CALA..CALD, KF0, CALZ, CALT, CALZXT; cell x = 16 u + v)."""
import os
import sys
import time

sys.dont_write_bytecode = True
HERE = "/Users/topamini/code/양자연구/research/r9_robustness/crosstalk_check"
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402
import xclib as X  # noqa: E402
import xccirc as XC  # noqa: E402
import xcscen as S  # noqa: E402

OUT = os.path.join(HERE, "out", "laws")
CIRC = None


def job(name):
    global CIRC
    path = os.path.join(OUT, name + ".npz")
    if os.path.exists(path):
        return name, 0.0, "cached"
    if CIRC is None:
        CIRC = XC.all_circuits()
    sc = dict(S.SC.get(name) or S.EXTRA[name])
    nz = X.setting(sc.pop("f"))
    t = time.time()
    res = {n: X.law(ops, nz, sc) for n, ops in CIRC.items()}
    np.savez(path + ".tmp.npz", **res)
    os.replace(path + ".tmp.npz", path)
    return name, time.time() - t, "done"


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    args = sys.argv[1:] or ["all"]
    if args == ["all"]:
        names = list(S.SC)
    elif args == ["extra"]:
        names = list(S.EXTRA)
    else:
        names = args
    names.sort(key=lambda n: ("spec_khz" in (S.SC.get(n) or S.EXTRA.get(n))), )
    from multiprocessing import Pool
    with Pool(2) as pool:
        for name, dt, st in pool.imap_unordered(job, names):
            print(f"{name:32s} {st} {dt:7.1f}s", flush=True)
