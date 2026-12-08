"""c6_laws.py -- generate (and cache) the exact laws used by the C6 guard calibration / stress (simulation only).
Honest: SPEC base laws of the 10 target circuits d1..d10 + KF (r9 drift track's DriftDM at D.BASE = K-median-like), plus
the 9 SPEC corners of the KF/targets from w8_hdirect/out/laws_dmsim.npz (read-only, keyed by delivered ID -> key by decode).
Bad: readout-discriminator failure laws e01 in {0.45, 0.5, 0.6, 0.7, 0.9} (e10 = 0.015), the r9 drift track's 2-state fault.
Read-only imports: r9_robustness/drift/driftlib.py (frozen, sha256-pinned inside driftlib).  Output: ../out/c6_laws.npz.
Run: PYTHONDONTWRITEBYTECODE=1 python -I -B c6_laws.py"""
import os, sys, time
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
W18 = os.path.dirname(os.path.dirname(HERE))
R6 = os.path.dirname(W18)
RES = os.path.dirname(R6)
sys.path.insert(0, os.path.join(RES, "r9_robustness", "drift"))
import numpy as np

E01 = (0.45, 0.5, 0.6, 0.7, 0.9)


def main():
    import driftlib as D
    t0 = time.time()
    keys = [f"d{d}" for d in D.KEYS]
    out = {}
    PG = D.law_set(D.BASE, keys + ["KF"])
    for k, v in PG.items():
        out[f"good|{k}"] = v
    prms = [dict(D.BASE, e01=e, e10=0.015) for e in E01]
    PX = D.law_grid(prms, keys + ["KF"], procs=2)
    for e, ls in zip(E01, PX):
        for k, v in ls.items():
            out[f"e01_{e}|{k}"] = v
    os.makedirs(os.path.join(W18, "integrate", "out"), exist_ok=True)
    np.savez(os.path.join(W18, "integrate", "out", "c6_laws.npz"), **out)
    print("laws", len(out), "seconds", round(time.time() - t0, 1))


if __name__ == "__main__":
    main()
