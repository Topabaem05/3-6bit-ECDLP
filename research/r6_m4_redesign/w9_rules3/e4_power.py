"""e4_power.py -- R6 / X2: power preview of rule S v3 for H-direct / T5 / (4,4) at fixed N = 8,192 (campaign v4 skeleton).

PREVIEW for X4 only.  Laws: W4 (6 SPEC settings) and W5 primary_m44 (K-median x1.5 / x2 / x2.5 / x3) exact dmsim laws of the
EXISTING W4/W5 H-direct circuits (ASSUMED noise model).  X1 will deliver the final v4 circuits and laws; KF and canary
behaviour is not simulated here.
Per setting and trial (independent multinomial tables, N = 8,192 each, D0/D1 by the registered index split):
  Job A gate: KAT k = 2 and k = 3 -> PASS (certifies k) / SWAP_ALARM (certifies k^-1) / PIPELINE_ERROR (other key) /
              NOT_CERTIFIED;  gate passes iff both PASS (KF and canary not modelled here).
  Job B: targets d = 1..10 (one table each) and KAT replicas k = 2, 3.  Invalidation iff a replica certifies a wrong key.
  preview success = gate passes and all 10 targets CERTIFIED_CORRECT and no false certification and no invalidation.
Every table is decided by v3 AND by frozen v2; decision mismatches are counted (extra equivalence evidence).
Output: out/e4_power.json (per-key results in key order 1..10; aggregates).  No file IDs exist here.
Run: OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 /Users/topamini/code/양자연구/.venv/bin/python -I e4_power.py [trials] [workers]
"""
import json
import os
import sys
import time
from multiprocessing import Pool

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import x2lib as X  # noqa: E402

N = 8192
CHUNK = 1000
SETTINGS = X.SPEC6 + X.DEGR_W5
INV = {2: 6, 3: 4}
ROLES = [("gateKAT", 2), ("gateKAT", 3)] + [("target", d) for d in range(1, 11)] + [("replicaKAT", 2), ("replicaKAT", 3)]


def run_setting(args):
    setting, trials = args
    S2 = X.import_v2()
    S3 = X.import_v3()
    rs3 = S3.RuleS(design=X.HD)
    rs2 = S2.RuleS(design=X.HD)
    t0 = time.time()
    ck = {}
    mism = 0
    LImin = {}
    for role, k in ROLES:
        Q = X.h_law(setting, k)
        keys = []
        for c in range(0, trials, CHUNK):
            T = min(CHUNK, trials - c)
            rng = np.random.default_rng(X.seed(f"e4 {setting} {role} {k} chunk{c}"))
            f, a, b = S3.sample_split(Q, N, T, rng, rs3.split_num, rs3.split_den)
            r3 = rs3.decide_batch(f, a, b, return_pairs=False)
            r2 = rs2.decide_batch(f, a, b, return_pairs=False)
            mism += int(np.sum((r3["cert_key"] != r2["cert_key"]) | (r3["certified"] != r2["certified"])
                               | (r3["n_pass"] != r2["n_pass"]) | (r3["indep_reject"] != r2["indep_reject"])))
            keys.append(r3["cert_key"])
            LImin[(role, k)] = min(LImin.get((role, k), np.inf), float(r3["indep_margin"].min()))
        ck[(role, k)] = np.concatenate(keys)
    gate = {}
    for k in (2, 3):
        x = ck[("gateKAT", k)]
        gate[k] = dict(PASS=x == k, SWAP=x == INV[k], PIPE=(x != 0) & (x != k) & (x != INV[k]), NOT=x == 0)
    gate_pass = gate[2]["PASS"] & gate[3]["PASS"]
    tgt_ok = np.ones(trials, bool)
    tgt_false = np.zeros(trials, int)
    per_key = []
    for d in range(1, 11):
        x = ck[("target", d)]
        ok = x == d
        fl = (x != 0) & (x != d)
        tgt_ok &= ok
        tgt_false += fl
        lo, hi = S3.wilson(int(ok.sum()), trials)
        per_key.append(dict(key=d, P_cert=float(ok.mean()), wilson95=[lo, hi], n_false=int(fl.sum())))
    rep_wrong = np.zeros(trials, bool)
    rep_not = np.zeros(trials, bool)
    for k in (2, 3):
        x = ck[("replicaKAT", k)]
        rep_wrong |= (x != 0) & (x != k)
        rep_not |= x == 0
    success = gate_pass & tgt_ok & (tgt_false == 0) & ~rep_wrong
    worst = min(per_key, key=lambda r: r["P_cert"])
    kat_false = int(sum(int((gate[k]["SWAP"] | gate[k]["PIPE"]).sum()) for k in (2, 3))
                    + int(rep_wrong.sum()))
    res = dict(setting=setting, N=N, trials=trials,
               per_key_in_key_order=per_key,
               min_P_cert=worst["P_cert"], min_P_cert_key=worst["key"], min_P_cert_wilson95=worst["wilson95"],
               P_all10_targets_correct=float(tgt_ok.mean()), P_all10_wilson95=list(S3.wilson(int(tgt_ok.sum()), trials)),
               P_gate_pass=float(gate_pass.mean()),
               gate_KAT2={k: float(v.mean()) for k, v in gate[2].items()},
               gate_KAT3={k: float(v.mean()) for k, v in gate[3].items()},
               P_replica_wrong_key_invalidation=float(rep_wrong.mean()), P_replica_not_certified=float(rep_not.mean()),
               P_preview_success=float(success.mean()),
               P_preview_success_wilson95=list(S3.wilson(int(success.sum()), trials)),
               n_false_cert_targets=int(tgt_false.sum()), n_wrong_key_KAT=kat_false,
               min_indep_margin_by_role={f"{r}|{k}": v for (r, k), v in LImin.items()},
               v2_v3_decision_mismatches=mism, n_tables=trials * len(ROLES), seconds=time.time() - t0)
    return res


def main():
    trials = int(sys.argv[1]) if len(sys.argv) > 1 else 4000
    nw = int(sys.argv[2]) if len(sys.argv) > 2 else 5
    t0 = time.time()
    with Pool(nw) as pool:
        res = pool.map(run_setting, [(s, trials) for s in SETTINGS])
    out = dict(design=X.HD, N=N, trials_per_role=trials, roles=[f"{r}|{k}" for r, k in ROLES],
               laws="W4 s2_noise.npz (6 SPEC settings) + W5 s2_dists.npz primary_m44 (x1.5..x3); existing W4/W5 H-direct "
                    "circuits; ASSUMED noise model; X1 delivers the final v4 laws",
               not_modelled=["KF circuit gate", "canary / CAL circuits", "budget caps", "drift between jobs"],
               settings={r["setting"]: r for r in res}, total_tables=sum(r["n_tables"] for r in res),
               total_v2_v3_decision_mismatches=sum(r["v2_v3_decision_mismatches"] for r in res),
               total_false_cert_targets=sum(r["n_false_cert_targets"] for r in res),
               total_wrong_key_KAT=sum(r["n_wrong_key_KAT"] for r in res), seconds=time.time() - t0)
    with open(os.path.join(X.HERE, "out", "e4_power.json"), "w") as fh:
        json.dump(out, fh, indent=1, sort_keys=True)
    print(f"{'setting':16s} {'minP':>7s} {'key':>3s} {'P(all10)':>9s} {'P(gate)':>8s} {'P(succ)':>8s} {'succ lo95':>9s} "
          f"{'false':>5s} {'mism':>5s}")
    for r in res:
        print(f"{r['setting']:16s} {r['min_P_cert']:7.4f} {r['min_P_cert_key']:3d} {r['P_all10_targets_correct']:9.4f} "
              f"{r['P_gate_pass']:8.4f} {r['P_preview_success']:8.4f} {r['P_preview_success_wilson95'][0]:9.4f} "
              f"{r['n_false_cert_targets'] + r['n_wrong_key_KAT']:5d} {r['v2_v3_decision_mismatches']:5d}")
    print(f"total tables {out['total_tables']}, mismatches {out['total_v2_v3_decision_mismatches']}, "
          f"{out['seconds']:.0f} s")


if __name__ == "__main__":
    main()
