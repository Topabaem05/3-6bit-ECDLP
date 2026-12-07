"""s5_controls.py -- V-eval4 / H5: positive controls OUTSIDE assumption (C_tau) through the own v4.1 path.

Not part of the H5 nulls.  Purpose: (a) show that the own decision path (s3_chain.own_path, checked equal to the
pinned analyst_v41 + referee_v41 chain on 112 campaigns) does report false certifications when the target data carry
another key, so the 0 of s4 is not an artefact of the counting; (b) measure how the v4.1 additions behave on
key-free target-only dependence, which THEOREM_v4 section 6 lists as NOT covered.
Families (targets only unless stated; sealed keys 1..10 in memory):
  W        data of key d % 10 + 1 (pipeline error: wrong key)
  Ce       honest key-d law with a u -> v copy on a fraction e of the target shots (v <- u), e in {0.1, 0.2, 0.3}
  Call0.3  the same copy (e = 0.3) on EVERY Job A / Job B PUB (KATs, KF, CAL, targets)
Writes out/s5_controls.json.
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402

import h5lib as H  # noqa: E402
import s3_chain as S3  # noqa: E402


def main():
    t0 = time.time()
    reg, rsha = H.load_registration()
    pre, _ = H.load_prereg(reg)
    C = H.Campaign(reg, pre)
    L = H.load_laws()
    jobs = {j["name"]: j for j in reg["jobs"]}
    kat_ids = [p["id"] for p in jobs["A"]["pubs"] if p["role"] == "kat"]
    tgt_ids = [p["id"] for p in jobs["B"]["pubs"] if p["role"] == "target"]
    rng = np.random.default_rng(H.seed_of("s5"))
    n_per = 100
    out = dict(task="V-eval4 H5 s5_controls", registration_sha256=rsha, n_campaigns_per_cell=n_per, cells={})
    for s in ("K-median", "K-layered"):
        cdf = {k.split("|")[0]: H.cdf_of(v) for k, v in L.items() if k.endswith("|" + s)}
        for fam in ("W", "C0.1", "C0.2", "C0.3", "Call0.3"):
            a = dict(n_campaigns=0, run_b=0, valid=0, raw_false_cert=0, reported_false_cert=0,
                     campaigns_with_reported_false=0, reported_correct=0)
            for t in range(n_per):
                keyof = dict(zip(kat_ids, list(rng.permutation(C.kat_keys))))
                keyof.update(dict(zip(tgt_ids, [int(k) for k in rng.permutation(10) + 1])))
                cells = {"A": {}, "B": {}}
                for jn in ("A", "B"):
                    for p in jobs[jn]["pubs"]:
                        role = p["role"]
                        law = p["id"] if role == "cal" else "KF" if role == "kf" else f"key{keyof[p['id']]}"
                        if role == "target" and fam == "W":
                            law = f"key{keyof[p['id']] % 10 + 1}"
                        x = H.draw(cdf[law], 1, int(p["shots"]), rng)
                        if fam.startswith("C") and (role == "target" or fam.startswith("Call")):
                            x = S3.copy_dep(x, float(fam.split("l")[-1].lstrip("C")), rng)
                        cells[jn][p["id"]] = x[0]
                own = S3.own_path(C, jobs, cells, keyof, True, {"A": True, "B": True})
                raw = 0
                for cid in tgt_ids:
                    d = C.analyse_rule(cells["B"][cid][None, :])
                    raw += int(d["cert"][0] and d["dhat"][0] != keyof[cid])
                fr = sum(int(k != keyof[c]) for c, k in own["reported"].items())
                a["n_campaigns"] += 1
                a["run_b"] += int(own["gate"] == "RUN_B")
                a["valid"] += int(own["gate"] == "RUN_B" and own["valid"])
                a["raw_false_cert"] += raw
                a["reported_false_cert"] += fr
                a["campaigns_with_reported_false"] += int(fr > 0)
                a["reported_correct"] += sum(int(k == keyof[c]) for c, k in own["reported"].items())
            out["cells"][f"{s}|{fam}"] = a
            print(s, fam, a, flush=True)
    out["seconds"] = round(time.time() - t0, 1)
    with open(os.path.join(H.OUT, "s5_controls.json"), "w") as fh:
        json.dump(out, fh, indent=1)


if __name__ == "__main__":
    main()
