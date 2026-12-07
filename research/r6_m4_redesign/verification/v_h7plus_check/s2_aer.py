"""s2_aer.py -- checker's own Aer runs ('ck' construction, cklib.build_aer) for the 39 H-direct configs
(3 settings x {kat_k2, kat_k3, target_k1..k10, kf}).  Circuits: compiled per key with the pinned public compiler
(kat_kX is the same compiled circuit as target_kX, run independently, as in the delivered set); kf = the delivered
file with manifest role 'kf'.

Tasks are (config, chunk) in round-robin order over configs; worker w of W takes task index i with i % W == w.
Each chunk writes out/aer/<setting>/<label>/c<chunk>.npy (16x16 int counts) and is skipped if present (resumable).
Seeds: 9.1e12 + cfg * 1e10 + chunk * 1e6 (Aer uses seed + i for shot i, so chunk ranges never overlap; far from
the producer's seed series >= 1e15).
Run: python -I s2_aer.py SHOTS_KEYED SHOTS_KF CHUNK WORKER NWORKERS
"""
import os
import resource
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cklib as K  # noqa: E402

AER = os.path.join(HERE, "out", "aer")


def configs():
    out = []
    for s in K.SETS3:
        for lab in K.LABELS + ["kf"]:
            out.append((s, lab))
    return out


def ops_of(lab):
    if lab == "kf":
        return K.kf_ops()
    return K.compile_key(int(lab.split("_k")[1]))


def seed_of(ci, ch):
    return 9_100_000_000_000 + ci * 10_000_000_000 + ch * 1_000_000


def main():
    shots_k, shots_kf, chunk = int(float(sys.argv[1])), int(float(sys.argv[2])), int(float(sys.argv[3]))
    w, W = int(sys.argv[4]), int(sys.argv[5])
    cfgs = configs()
    nch = {c: (shots_kf if c[1] == "kf" else shots_k) // chunk for c in cfgs}
    tasks = []
    for ch in range(max(nch.values())):
        for ci, c in enumerate(cfgs):
            if ch < nch[c]:
                tasks.append((ci, c, ch))
    mine = [t for i, t in enumerate(tasks) if i % W == w]
    circ = {}
    t_start = time.time()
    done = 0
    for ci, (s, lab), ch in mine:
        d = os.path.join(AER, s, lab)
        os.makedirs(d, exist_ok=True)
        f = os.path.join(d, f"c{ch:04d}.npy")
        if os.path.exists(f):
            continue
        if (s, lab) not in circ:
            circ[(s, lab)] = K.build_aer(ops_of(lab), K.SETTINGS[s])
        t0 = time.time()
        C, md = K.aer_counts(circ[(s, lab)], chunk, seed_of(ci, ch))
        assert int(C.sum()) == chunk and md.get("shot_branching_enabled", False)
        np.save(f + ".tmp.npy", C)
        os.replace(f + ".tmp.npy", f)
        done += chunk
        rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2 ** 30
        print(f"{s} {lab} c{ch:04d} {chunk} {time.time() - t0:.1f}s total {time.time() - t_start:.0f}s "
              f"new {done} maxrss {rss:.1f}GB", flush=True)
    print("worker done", w, done, round(time.time() - t_start), flush=True)


if __name__ == "__main__":
    main()
