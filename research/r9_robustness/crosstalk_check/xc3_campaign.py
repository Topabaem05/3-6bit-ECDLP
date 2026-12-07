"""xc3_campaign.py -- campaign v4.1 Monte Carlo on the checker's own laws with the checker's own driver (xccamp).
Usage: python -I -B xc3_campaign.py [names ...]   (2 worker processes; default = the 65 scenarios, headline first)
Writes out/camp/<scenario>.json (summary) and out/camp/<scenario>.npz (per-trial outcome arrays, no IDs)."""
import hashlib
import json
import os
import sys
import time

sys.dont_write_bytecode = True
HERE = "/Users/topamini/code/양자연구/research/r9_robustness/crosstalk_check"
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402
import xccamp as CP  # noqa: E402
import xccirc as XC  # noqa: E402
import xcscen as S  # noqa: E402

OUT = os.path.join(HERE, "out", "camp")
TRIALS = {"base_Kmedian": 10000, "base_x1.5": 10000, "base_x2": 10000}
HEADLINE = ["base_Kmedian", "base_x1.5", "base_x1.75", "base_x2", "zz_20kHz", "zz_25kHz", "zz_30kHz", "zz_m30kHz",
            "zz_40kHz", "md_0.05", "md_0.1", "spill_0.3", "spill_0.5", "spill_1", "drive_0.005", "drive_0.01",
            "bundle_plausible_Kmedian", "bundle_plausible_x1.5", "bundle_plausible_x2", "bundle_pessimistic_Kmedian",
            "bundle_pessimistic_x1.5", "bundle_stress_Kmedian"]
_C = None


def trials(name):
    if name in TRIALS:
        return TRIALS[name]
    return 6000 if name.startswith("bundle_") else 4000


def job(name):
    global _C
    path = os.path.join(OUT, name + ".json")
    if os.path.exists(path):
        return name, 0.0, "cached"
    if _C is None:
        c, _ = XC.campaign()
        rs, KG = CP.load_rules(c)
        _C = (c, rs, KG)
    c, rs, KG = _C
    z = np.load(os.path.join(HERE, "out", "laws", name + ".npz"))
    L = {k: z[k] / z[k].sum() for k in z.files}
    T = trials(name)
    seed = int(hashlib.sha256(("r9-crosstalk-checker:" + name).encode()).hexdigest()[:15], 16)
    t = time.time()
    r = CP.run(c, rs, KG, L, T, seed)
    summ = CP.summarize(r)
    summ.update(scenario=name, seed=seed, seconds=time.time() - t)
    np.savez_compressed(os.path.join(OUT, name + ".npz"), **{k: r[k] for k in ("run_b", "valid", "n_ok", "n_false",
                                                                                "success", "raw_false")})
    with open(path + ".tmp", "w") as fh:
        json.dump(summ, fh, indent=1, default=float)
    os.replace(path + ".tmp", path)
    return name, time.time() - t, "done"


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    names = sys.argv[1:] or (HEADLINE + [n for n in S.SC if n not in HEADLINE])
    from multiprocessing import Pool
    with Pool(2) as pool:
        for name, dt, st in pool.imap_unordered(job, names):
            print(f"{name:34s} {st} {dt:7.1f}s", flush=True)
