"""s2b_rule_R_recheck: robust rule R on the s2 null cases.

Rule R certifies a SUBSET of what rule M certifies (R = M AND z_min >= Z_V), so every s2 case with zero false
certifications under M has zero under R.  This script re-runs, with the IDENTICAL seeds / batch sizes as
s2_null_calibration.run_case (same samples), every case in which M produced >= 1 false certification and counts
both rules (the M count must reproduce s2 exactly: reproducibility check).
Writes out/s2b_rule_R_recheck.json.
"""
import json
import os
import sys
import time
import zlib
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402
import decoder as D  # noqa: E402
import s2_null_calibration as S2  # noqa: E402


def job(row):
    ma, mb, kind, d0, N, trials = row["ma"], row["mb"], row["kind"], row["d0"], row["N"], row["trials"]
    Q = S2.null_Q(kind, ma, mb) if d0 is None else S2.keyed_Q(kind, ma, mb, d0)
    rng = np.random.default_rng(zlib.crc32(f"{ma},{mb},{kind},{d0},{N}".encode()))
    fm = fr = 0
    zs = []
    done = 0
    while done < trials:
        t = min(2500, trials - done)
        res = D.decode_batch(D.sample_counts(Q, N, t, rng), ma, mb)
        wrong = res["d_hat"] != d0 if d0 is not None else np.ones(t, bool)
        fm += int((wrong & res["certified_M"]).sum())
        fr += int((wrong & res["certified_R"]).sum())
        zs.extend(res["z_min"][wrong & res["certified_M"]].tolist())
        done += t
    return dict(ma=ma, mb=mb, kind=kind, d0=d0, N=N, trials=trials, false_cert_M_s2=row["false_cert"],
                false_cert_M=fm, false_cert_R=fr, z_of_M_false_certs=zs)


if __name__ == "__main__":
    t0 = time.time()
    s2 = json.load(open(os.path.join(HERE, "out", "s2_null_calibration.json")))
    todo = [r for r in s2["rows"] if r["false_cert"] > 0]
    with Pool(int(os.environ.get("W2_WORKERS", 6))) as pool:
        rows = pool.map(job, todo, chunksize=1)
    for r in rows:
        print(r["ma"], r["mb"], r["kind"], r["d0"], r["N"], "M(s2)", r["false_cert_M_s2"], "M", r["false_cert_M"], "R", r["false_cert_R"],
              "z of M false certs", [round(z, 2) for z in r["z_of_M_false_certs"]], flush=True)
    tot_trials = sum(r["trials"] for r in s2["rows"])
    res = dict(rows=rows, reproduced=all(r["false_cert_M"] == r["false_cert_M_s2"] for r in rows),
               total_false_cert_R_all_s2_cases=sum(r["false_cert_R"] for r in rows),
               total_false_cert_M_all_s2_cases=sum(r["false_cert"] for r in s2["rows"]),
               total_trials_all_s2_cases=tot_trials, z_v=D.Z_V, seconds=time.time() - t0)
    print({k: v for k, v in res.items() if k != "rows"})
    json.dump(res, open(os.path.join(HERE, "out", "s2b_rule_R_recheck.json"), "w"), indent=1, default=float)
