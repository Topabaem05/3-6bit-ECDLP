"""t6_e2e.py -- end-to-end error-injection matrix: simulated SamplerV2 results -> export -> analyze -> referee (track X3).

Every trial runs the whole registered job graph of a synthetic v4 campaign (A -> B, or A -> A2 -> B2 if the gate asks for
the second attempt), with exact stand-in laws (W4 H-direct / T5 / (4,4) dmsim laws; KF = product of marginals; CAL =
independent bit flips).  The key metric per error type is P(outcome = failure-false-certification), i.e. a false
certification REPORTED in a valid job with no alarm and no invalidation.  Errors (all jobs unless "_Bonly"):
  none                         correct pipeline (sanity baseline; NOT the H3 performance figure, which is X4's job)
  rows_sorted / rows_sorted_by_u / rows_block_sorted_4 / _16   row order broken by outcome (order guard)
  transpose / msb_first_each / joined_reversed / one_register_reversed   record-mapping errors (canary, KATs)
  misaligned_rows              cb rows shifted by one against ca rows (joint destroyed)
  gq_swap                      compile-time G<->Q swap of every circuit (law of d^-1)
  b_sign                       sign error of the b-register phase corrections (v -> -v)
  wrong_key_compile            one target implements another key (law level, no delivery audit)
  wrong_key_compile+audit      the same, with the referee delivery audit before submission (tests/t7 result)
  mispaired                    target PUB results paired with the wrong IDs, circuit metadata present (export check)
  mispaired_no_metadata        the same without circuit metadata (honest negative: only the referee sees it)
  truncated                    one target PUB of job B cut short (max_execution_time)
  kf_dependent / kf_is_target  key-free u-v dependence in KF / KF wired to a target circuit
  transpose_Bonly, joined_reversed_Bonly, rows_sorted_Bonly, gq_swap_Bonly   error appears only in the target job
Output: out/t6_e2e.json (aggregates only)
Run: OMP_NUM_THREADS=1 /Users/topamini/code/양자연구/.venv/bin/python -I tests/t6_e2e.py [trials] [workers]
"""
import json
import os
import shutil
import sys
import tempfile
import time
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
W10 = os.path.dirname(HERE)
sys.path.insert(0, W10)

SCEN = ["K-median", "K-good", "K-layered", "K-mcm5"]
ERRORS = ["none", "rows_sorted", "rows_sorted_by_u", "rows_block_sorted_4", "rows_block_sorted_16", "transpose",
          "msb_first_each", "joined_reversed", "one_register_reversed", "misaligned_rows", "gq_swap", "b_sign",
          "wrong_key_compile", "wrong_key_compile+audit", "mispaired", "mispaired_no_metadata", "truncated",
          "kf_dependent", "kf_is_target", "transpose_Bonly", "joined_reversed_Bonly", "rows_sorted_Bonly", "gq_swap_Bonly"]


def task(args):
    scen, err, trials, seed = args
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    import numpy as np
    import w10lib as W
    tmp = tempfile.mkdtemp(prefix="x3_t6_")
    try:
        fx = W.build_fixture(os.path.join(tmp, "fx"), seed)
        tg = sorted(fx["targets"])
        fx["wrong_target"] = tg[0]
        fx["wrong_key"] = (fx["targets"][tg[0]] % 10) + 1
        fx["trunc_target"] = tg[1]
        work = os.path.join(tmp, "work")
        os.makedirs(work)
        rng = np.random.default_rng(seed)
        base_err, jobs = err, ("A", "B", "A2", "B2")
        if err.endswith("_Bonly"):
            base_err, jobs = err[:-6], ("B", "B2")
        audit_alarm = None
        if err == "wrong_key_compile+audit":
            t7 = json.load(open(os.path.join(W10, "out", "t7_circuit_audit.json")))
            audit_alarm = t7["c_fixture_audit"]["c1_target_compiled_for_other_key"]["verdict"]
        agg = dict(outcomes={}, alarms={}, n_false_reported_trials=0, n_false_reported_total=0, n_false_raw_total=0,
                   n_correct_sum=0, paths={})
        for _ in range(trials):
            if audit_alarm == "CIRCUIT_KEY_MISMATCH":
                r = dict(outcome="no-conclusion", n_false_reported=0, n_false_raw=0, n_correct=0, jobs=[],
                         alarms=["CIRCUIT_KEY_MISMATCH (delivery audit, before submission)"])
            else:
                e2 = "wrong_key_compile" if err == "wrong_key_compile+audit" else base_err
                r = W.run_campaign(fx, scen, e2, rng, work, err_jobs=jobs)
            agg["outcomes"][r["outcome"]] = agg["outcomes"].get(r["outcome"], 0) + 1
            for a in r["alarms"]:
                agg["alarms"][a] = agg["alarms"].get(a, 0) + 1
            if r.get("export_refused"):
                agg["alarms"]["EXPORT_REFUSED"] = agg["alarms"].get("EXPORT_REFUSED", 0) + 1
            agg["n_false_reported_trials"] += int(r["n_false_reported"] > 0)
            agg["n_false_reported_total"] += r["n_false_reported"]
            agg["n_false_raw_total"] += r["n_false_raw"]
            agg["n_correct_sum"] += r["n_correct"]
            pth = "->".join(r["jobs"]) or "-"
            agg["paths"][pth] = agg["paths"].get(pth, 0) + 1
        agg.update(scenario=scen, error=err, trials=trials,
                   p_silent_false_certification=agg["outcomes"].get("failure-false-certification", 0) / trials)
        return agg
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    import w10lib as W
    trials = int(sys.argv[1]) if len(sys.argv) > 1 else 200
    workers = int(sys.argv[2]) if len(sys.argv) > 2 else 6
    t0 = time.time()
    tasks = [(s, e, trials, W.seed_of(f"t6|{s}|{e}")) for s in SCEN for e in ERRORS]
    with Pool(workers) as pool:
        rows = pool.map(task, tasks, chunksize=1)
    table = {}
    for r in rows:
        table.setdefault(r["error"], {})[r["scenario"]] = r
    expected_silent = {"wrong_key_compile", "mispaired_no_metadata"}      # honest negatives (no guard inside the data path)
    silent = {e: {s: table[e][s]["outcomes"].get("failure-false-certification", 0) for s in SCEN} for e in ERRORS}
    others_silent = sum(v for e, d in silent.items() if e not in expected_silent for v in d.values())
    res = dict(trials_per_cell=trials, scenarios=SCEN, errors=ERRORS, table=table,
               silent_false_certifications=silent,
               silent_false_certifications_outside_expected=others_silent,
               expected_silent_without_extra_guard=sorted(expected_silent),
               guards_that_close_them=dict(wrong_key_compile="referee delivery audit before submission (t7): "
                                                             "wrong_key_compile+audit row",
                                           mispaired_no_metadata="circuit metadata {'id': ID} + export check "
                                                                 "(mispaired row); IBM Runtime metadata echo not verified"),
               success_rate_none={s: table["none"][s]["outcomes"].get("success", 0) / trials for s in SCEN},
               runs=len(rows) * trials, sec=round(time.time() - t0, 1),
               note="stand-in laws (W4 H-direct); KF stand-in product law; CAL independent flips; not the X1 v4 laws")
    res["all_ok"] = bool(others_silent == 0 and all(table["wrong_key_compile+audit"][s]["outcomes"].get("no-conclusion", 0) == trials
                                                    for s in SCEN) and
                         all(table["mispaired"][s]["outcomes"].get("no-conclusion", 0) == trials for s in SCEN))
    W.dumpj(res, os.path.join(W10, "out", "t6_e2e.json"))
    print(f"{'error':28s}" + "".join(f"{s:>22s}" for s in SCEN))
    for e in ERRORS:
        cells = []
        for s in SCEN:
            o = table[e][s]["outcomes"]
            cells.append(f"S{o.get('success', 0)}/P{o.get('partial', 0)}/N{o.get('no-conclusion', 0)}/F{o.get('failure-false-certification', 0)}")
        print(f"{e:28s}" + "".join(f"{c:>22s}" for c in cells))
    print("silent false certifications outside the two expected negatives:", others_silent, "ALL_OK", res["all_ok"],
          "sec", res["sec"])
