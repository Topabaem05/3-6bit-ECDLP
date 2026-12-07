"""t7_equivalence.py -- identical decisions of the hardened chain and the frozen rev-1 chain on law-level campaigns.

For each (setting, data error) cell, `trials` full campaigns with a fresh synthetic fixture per worker task:
frozen chain (export_shots with require_metadata_id=True -> analyst.analyze -> referee_v4) and hardened chain
(export_hw -> preflight/run_analyst -> referee_hw) get the SAME simulated SamplerV2 results.  Data errors are not
tampering: the hardened chain must not refuse, and its decision signature (outcome, gate/validity trail with reasons,
per-target outcome or raw outcome) must equal the frozen one.  Shot files and decode commitments must be identical.
Errors: none, rows_sorted, transpose, one_register_reversed, gq_swap, truncated (one target of B cut), kf_dependent,
huge_readout (canary), wrong_key_compile (one target compiled for another key; no audit here), and B-only variants.
Output: out/t7_equivalence.json (aggregates only)
Run: OMP_NUM_THREADS=1 /Users/topamini/code/양자연구/.venv/bin/python -I -B tests/t7_equivalence.py [trials] [workers]
"""
import json
import os
import shutil
import sys
import tempfile
import time
from multiprocessing import Pool

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

SETTINGS = ["K-median", "K-layered", "K-mcm5"]
ERRORS = ["none", "rows_sorted", "transpose", "one_register_reversed", "gq_swap", "truncated", "kf_dependent",
          "huge_readout", "wrong_key_compile", "kat_uniform_Bonly", "huge_readout_Bonly", "transpose_Bonly"]


def task(args):
    setting, err, trials, seed = args
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    import numpy as np
    import hwlib as H
    tmp = tempfile.mkdtemp(prefix="w12_t7_")
    agg = dict(setting=setting, error=err, trials=trials, identical=0, hardened_refused=0, shot_identical=0,
               commit_identical=0, outcomes={}, n_false_reported=0)
    try:
        fx = H.build_fixture(os.path.join(tmp, "fx"), seed)
        tg = sorted(fx["targets"])
        fx["wrong_target"], fx["trunc_target"] = tg[0], tg[1]
        fx["wrong_key"] = (fx["targets"][tg[0]] % 10) + 1
        J = H.jobs_of(fx)
        for t in range(trials):
            cache = {}

            def g(name, t=t):
                if name not in cache:
                    cache[name] = H.simulate_job(fx, J[name], setting, err,
                                                 np.random.default_rng(seed * 31 + t * 7 + ord(name[0])))
                return cache[name]
            w = os.path.join(tmp, f"w{t}")
            f = H.run_frozen_chain(fx, g, os.path.join(w, "f"), require_metadata_id=True)
            h = H.run_hardened_chain(fx, g, os.path.join(w, "h"))
            if h["refused"]:
                agg["hardened_refused"] += 1
            else:
                same, _, _ = H.same_decisions(f["verdict"], h["verdict"])
                agg["identical"] += int(same)
                agg["shot_identical"] += int(all(H.sha(f["shots"][j]) == H.sha(h["shots"][j]) for j in f["shots"]))
                agg["commit_identical"] += int(all(
                    f["decodes"][j]["commitment_sha256"] == json.load(open(h["decodes"][j]))["commitment_sha256"]
                    for j in f["decodes"]))
                o = h["verdict"]["outcome"]
                agg["outcomes"][o] = agg["outcomes"].get(o, 0) + 1
                agg["n_false_reported"] += int(h["verdict"].get("n_false_reported", 0))
            shutil.rmtree(w, ignore_errors=True)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return agg


if __name__ == "__main__":
    import hwlib as H
    trials = int(sys.argv[1]) if len(sys.argv) > 1 else 6
    workers = int(sys.argv[2]) if len(sys.argv) > 2 else 6
    t0 = time.time()
    tasks = [(s, e, trials, H.seed_of(f"t7|{s}|{e}") % 2**31) for s in SETTINGS for e in ERRORS]
    with Pool(workers) as pool:
        rows = pool.map(task, tasks, chunksize=1)
    total = sum(r["trials"] for r in rows)
    res = dict(trials_per_cell=trials, settings=SETTINGS, errors=ERRORS, cells=rows, total_campaigns=total,
               identical=sum(r["identical"] for r in rows), hardened_refused=sum(r["hardened_refused"] for r in rows),
               shot_files_identical=sum(r["shot_identical"] for r in rows),
               commitments_identical=sum(r["commit_identical"] for r in rows),
               outcomes_by_error={e: {} for e in ERRORS}, sec=None)
    for r in rows:
        for o, n in r["outcomes"].items():
            res["outcomes_by_error"][r["error"]][o] = res["outcomes_by_error"][r["error"]].get(o, 0) + n
    res["all_ok"] = bool(res["identical"] == total and res["hardened_refused"] == 0 and
                         res["shot_files_identical"] == total and res["commitments_identical"] == total)
    res["sec"] = round(time.time() - t0, 1)
    H.dumpj(res, os.path.join(H.OUT, "t7_equivalence.json"))
    for e in ERRORS:
        print(f"{e:22s}", res["outcomes_by_error"][e])
    print("campaigns", total, "identical", res["identical"], "refused", res["hardened_refused"], "ALL_OK", res["all_ok"],
          "sec", res["sec"])
