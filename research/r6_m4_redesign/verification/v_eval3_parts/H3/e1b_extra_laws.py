"""e1b_extra_laws.py -- H3 (report only): own exact laws for extra degradation factors between x1.5 and x2
(K-median-x1.75), same construction as e1_laws.py (own parser, schedule, branch density matrices).
Output: out/e1b_laws_extra.npz (targets in KEY order, KATs in key order (2, 3), KF, CAL; no IDs)."""
import json
import os
import sys
from multiprocessing import Pool

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import h3lib as H  # noqa: E402
from e1_laws import load_inputs, task  # noqa: E402

EXTRA = ["K-median-x1.75"]


def main():
    camp, man, files = load_inputs()
    jobs = [(fid, f["path"], s) for s in ["noiseless"] + EXTRA for fid, f in files.items()]
    with Pool(int(os.environ.get("H3_NPROC", "4"))) as pool:
        res = pool.map(task, jobs, chunksize=1)
    law = {(fid, s): p for fid, s, p, d in res}
    key = {}
    for fid, f in files.items():
        if f["role"] in ("target", "kat"):
            key[fid] = int(np.argmin([H.tvd(law[(fid, "noiseless")], H.fejer_law(d)) for d in range(1, 11)])) + 1
    katkeys = sorted(camp["kat_key_set"])
    calnames = ["CALA", "CALB", "CALC", "CALD"]
    S = EXTRA
    tgt = np.zeros((len(S), 10, 256))
    kat = np.zeros((len(S), 2, 256))
    kfl = np.zeros((len(S), 256))
    cal = np.zeros((len(S), 4, 256))
    for si, s in enumerate(S):
        for fid, f in files.items():
            if f["role"] == "target":
                tgt[si, key[fid] - 1] = law[(fid, s)]
            elif f["role"] == "kat":
                kat[si, katkeys.index(key[fid])] = law[(fid, s)]
            elif f["role"] == "kf":
                kfl[si] = law[(fid, s)]
            else:
                cal[si, calnames.index(fid)] = law[(fid, s)]
    np.savez(os.path.join(HERE, "out", "e1b_laws_extra.npz"), target=tgt, kat=kat, kf=kfl, cal=cal,
             scenarios=np.array(S), kat_keys=np.array(katkeys), cal_names=np.array(calnames))
    prereg = json.load(open(os.path.join(os.path.dirname(HERE), "..", "..", "w9_rules3", "prereg_rule_s_v3.json")))
    rs = H.RuleS3(prereg)
    m = [rs.margins(tgt[0, d - 1], d)[1] for d in range(1, 11)]
    print("extra laws done; min normalised class-(ii) margin", min(m))


if __name__ == "__main__":
    main()
