"""s6_nulls.py -- default-alpha (alpha1 = alpha2 = 1e-7) null runs of the FROZEN rule S at the recommended N.

Nulls (>= 1e5 trials each):
  uniform; product of the marginals of every noisy key law (L-direct T5 (4,4), K-median and K-layered);
  other-key noisy circuits: data from the exact law of key e (L-direct, K-median and K-layered) -- any certification
  of a key != e is false.  Also the "closest approach": the largest log E_I seen on key-free nulls and the largest
  min_i log E_ji of any wrong key j (both compared with the threshold 16.118).
Note: 1e5 trials resolve rates down to ~3e-5 (Wilson upper bound with 0 events); they test the implementation, not
the 1e-7 level, which only the proofs in THEOREM.md give.
Output: out/s6_nulls.json
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s6_nulls.py N [workers] [trials]
"""
import hashlib
import json
import os
import sys
import time
from multiprocessing import Pool

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rule_s as S  # noqa: E402

LNPZ = os.path.join(HERE, "out", "s4_ldirect_laws.npz")
DESIGN = "L-direct/T5/(4,4)"


def seed(s):
    return int(hashlib.sha256(s.encode()).hexdigest()[:12], 16)


def job(args):
    kind, name, Q, e, N, trials = args
    rs = S.RuleS(design=DESIGN)
    rng = np.random.default_rng(seed(f"s6|{kind}|{name}|{N}"))
    false = 0
    max_LI = -np.inf
    max_wrong = -np.inf
    n_indep = 0
    n_wrong_pass = 0
    done = 0
    while done < trials:
        m = min(2500, trials - done)
        full, d0, d1 = S.sample_split(Q, N, m, rng, rs.split_num, rs.split_den)
        r = rs.decide_batch(full, d0, d1, return_pairs=False)
        Lm = r["pair_min_log_e"]
        if e is None:
            false += int(r["certified"].sum())
            wrong = Lm.max(1)
            n_wrong_pass += int(r["passes"].any(1).sum())
        else:
            false += int(((r["cert_key"] > 0) & (r["cert_key"] != e)).sum())
            wrong = np.delete(Lm, e - 1, axis=1).max(1)
            n_wrong_pass += int((np.delete(r["passes"], e - 1, axis=1)).any(1).sum())
        n_indep += int(r["indep_reject"].sum())
        max_LI = max(max_LI, float(r["log_EI"].max()))
        max_wrong = max(max_wrong, float(wrong.max()))
        done += m
    lo, hi = S.wilson(false, trials)
    return dict(kind=kind, law=name, true_key=e, N=N, trials=trials, false_cert=false, wilson95=[lo, hi],
                indep_reject=n_indep, wrong_key_all_pairs_pass=n_wrong_pass, max_log_EI=max_LI,
                max_wrong_key_min_log_e=max_wrong, threshold=rs.thr1)


def main():
    N = int(sys.argv[1])
    nw = int(sys.argv[2]) if len(sys.argv) > 2 else 12
    trials = int(sys.argv[3]) if len(sys.argv) > 3 else 100000
    t0 = time.time()
    z = np.load(LNPZ)
    tasks = [("uniform", "uniform", np.full(256, 1 / 256), None, N, trials)]
    for st in ("K-median", "K-layered"):
        for e in range(1, 11):
            Q = z[f"L-direct|T5|4,4|{e}|{st}"]
            Q = Q / Q.sum()
            tasks.append(("product_of_marginals", f"{st}|{e}", np.outer(Q.sum(1), Q.sum(0)).ravel(), None, N, trials))
            tasks.append(("other_key_circuit", f"{st}|{e}", Q.ravel(), e, N, trials))
    with Pool(nw) as pool:
        rows = pool.map(job, tasks, chunksize=1)
    summ = {}
    for kind in ("uniform", "product_of_marginals", "other_key_circuit"):
        rr = [r for r in rows if r["kind"] == kind]
        tot = sum(r["trials"] for r in rr)
        f = sum(r["false_cert"] for r in rr)
        summ[kind] = dict(trials=tot, false_cert=f, wilson95_upper=S.wilson(f, tot)[1],
                          max_log_EI=max(r["max_log_EI"] for r in rr),
                          max_wrong_key_min_log_e=max(r["max_wrong_key_min_log_e"] for r in rr))
    out = dict(prereg_sha256=S.file_sha256(S.PREREG_PATH), design=DESIGN, N=N, rows=rows, summary=summ,
               sec=time.time() - t0)
    with open(os.path.join(HERE, "out", f"s6_nulls_N{N}.json"), "w") as fh:
        json.dump(out, fh, indent=1, default=float)
    print(json.dumps(summ, indent=1, default=float))
    print("sec", round(time.time() - t0, 1))


if __name__ == "__main__":
    main()
