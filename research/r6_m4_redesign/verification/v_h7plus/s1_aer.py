"""s1_aer -- Aer shot counts of the 13 delivered H-direct circuits x {K-median, K-layered, K-median-x1.5}
(own Aer circuits: h7lib.schedule + h7lib.aer_circuit, ancilla-coin readout, density_matrix + shot branching).
Chunked and resumable: one file per chunk, out/aer/<setting>/<label>/c<k>.npy = 256 record counts (bit i = clbit i).
Labels are role + key (decoded in memory); no file ID is written anywhere.
Seeds: hplib.aer_seed(config index, chunk) -- [seed, seed + shots) ranges never overlap (Aer per-shot seed = seed + i).
Usage: python -I s1_aer.py M_K-median,M_K-layered,M_x1.5[,M_kf] chunk threads [filter|all] [rev]
Chunks are appended until the config holds M shots (chunk k uses seed aer_seed(config, k)).
"""
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hplib as L  # noqa: E402

H = L.H


def main():
    Ms = [int(float(x)) for x in sys.argv[1].split(",")]
    chunk = int(float(sys.argv[2]))
    threads = int(sys.argv[3])
    filt = sys.argv[4].split(",") if len(sys.argv) > 4 and sys.argv[4] != "all" else None
    rev = len(sys.argv) > 5 and sys.argv[5] == "rev"
    Mset = dict(zip(L.H7_SETTINGS, Ms[:3]))
    Mkf = Ms[3] if len(Ms) > 3 else Ms[0]
    cfgs = list(enumerate(L.config_list()))
    if rev:
        cfgs = cfgs[::-1]
    t0 = time.time()
    done_shots = 0
    for i, (s, lab) in cfgs:
        if filt and lab not in filt and s not in filt:
            continue
        M = Mset.get(s) if lab != "kf" else Mkf
        d = os.path.join(L.OUT, "aer", s, lab)
        os.makedirs(d, exist_ok=True)
        files = sorted(f for f in os.listdir(d) if f.startswith("c") and f.endswith(".npy") and ".tmp" not in f)
        have = int(sum(np.load(os.path.join(d, f)).sum() for f in files))
        k = len(files)
        if have >= M:
            continue
        prm = L.SETTINGS[s]
        ev, _ = H.schedule(L.by_label()[lab]["ops"], prm)
        qc = H.aer_circuit(ev, prm, readout="coin")
        while have < M:
            n = min(chunk, M - have)
            ta = time.time()
            cnt = L.run_aer_counts(qc, n, L.aer_seed(i, k), threads=threads)
            assert cnt.sum() == n
            tmp = os.path.join(d, f"c{k:04d}.tmp.npy")
            np.save(tmp, cnt)
            os.replace(tmp, os.path.join(d, f"c{k:04d}.npy"))
            have += n
            k += 1
            done_shots += n
            print(f"{s} {lab} chunk {k} {n} shots, have {have}/{M} {time.time() - ta:.1f}s total {time.time() - t0:.0f}s",
                  flush=True)
    print(f"s1 done: {done_shots} new shots in {time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
