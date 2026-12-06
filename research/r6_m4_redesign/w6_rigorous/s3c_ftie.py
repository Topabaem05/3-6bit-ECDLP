"""s3c_ftie.py -- rule S at its OWN tie boundary (loose alpha), and rule R on the same laws (informative).

s3_validity.py part (c) used swap-symmetrised laws, which are exact KL ties for W2's rule R but NOT ties of the frozen
rule-S statistic (the visibility model has Va != Vb), so rule S legitimately certifies their strict f-maximiser there.
Here the tie is made exact for rule S: for every key d and its weakest competitor j (L-direct and H-direct T5 (4,4),
K-median), the mixture Q_t = t Q_d + (1 - t) Q_j of the two noisy circuit laws with E_{Q_t}[f_d - f_j] = 0 exactly.
Theorem: P(certify d) <= alpha1 and P(certify j) <= alpha1 (each needs the test (d, j) resp. (j, d), whose null holds
with equality).  Monte Carlo at alpha in {0.1, 0.01}, N in {1024, 4096, 16384}, 20,000 trials, Wilson 95 % intervals.
Output: out/s3c_ftie.json
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s3c_ftie.py [workers]
"""
import hashlib
import json
import math
import os
import sys
import time
from multiprocessing import Pool

import numpy as np
from scipy.optimize import brentq
from scipy.stats import norm

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rule_s as S  # noqa: E402
from s3_validity import loose_rule, wil  # noqa: E402

D = S.D
W4NPZ = "/Users/topamini/code/양자연구/research/r6_m4_redesign/w4_eval/out/s2_noise.npz"
TRIALS = 20000


def seed(s):
    return int(hashlib.sha256(s.encode()).hexdigest()[:12], 16)


def tie_law(design, d):
    pol = design.split("/")[0]
    z = np.load(W4NPZ)
    Qs = {k: z[f"{pol}|T5|4,4|{k}|K-median"].ravel() / z[f"{pol}|T5|4,4|{k}|K-median"].sum() for k in range(1, 11)}
    rs = S.RuleS(design=design)
    _, j = rs.margins(Qs[d], d)
    g = lambda t: float(rs.f[d - 1] @ (t * Qs[d] + (1 - t) * Qs[j]) - rs.f[j - 1] @ (t * Qs[d] + (1 - t) * Qs[j]))  # noqa
    t = brentq(g, 0.0, 1.0)
    Q = t * Qs[d] + (1 - t) * Qs[j]
    Ef = rs.f @ Q
    top = sorted(range(1, 11), key=lambda k: -Ef[k - 1])[:3]
    return Q, j, t, top, float(Ef[d - 1] - Ef[j - 1])


def job(args):
    design, d, alpha, N = args
    Q, j, t, top, gap = tie_law(design, d)
    pr = json.load(open(S.PREREG_PATH))
    pr["rule"]["alpha1"] = pr["rule"]["alpha2"] = alpha
    rs = S.RuleS(pr, design=design)
    tau = math.log(10.0 / alpha)
    zv = float(norm.isf(alpha / 9))
    rng = np.random.default_rng(seed(f"s3c|{design}|{d}|{alpha}|{N}"))
    cd = cj = co = rR_d = rR_j = rR_o = 0
    for a in range(0, TRIALS, 2000):
        m = min(2000, TRIALS - a)
        full, d0, d1 = S.sample_split(Q, N, m, rng, rs.split_num, rs.split_den)
        r = rs.decide_batch(full, d0, d1, return_pairs=False)
        ck = r["cert_key"]
        cd += int((ck == d).sum())
        cj += int((ck == j).sum())
        co += int(((ck > 0) & (ck != d) & (ck != j)).sum())
        dec = D.decode_batch(full.reshape(m, 16, 16), 4, 4, tau=tau, z_v=zv, rule="R")
        kR = np.where(np.asarray(dec["certified"]), np.asarray(dec["d_hat"]), 0)
        rR_d += int((kR == d).sum())
        rR_j += int((kR == j).sum())
        rR_o += int(((kR > 0) & (kR != d) & (kR != j)).sum())
    return dict(design=design, d=d, j=j, t=t, f_gap=gap, top3_keys_by_Ef=top, alpha=alpha, N=N,
                ruleS_cert_d=wil(cd, TRIALS), ruleS_cert_j=wil(cj, TRIALS), ruleS_cert_other=wil(co, TRIALS),
                ruleR_cert_d=wil(rR_d, TRIALS), ruleR_cert_j=wil(rR_j, TRIALS), ruleR_cert_other=wil(rR_o, TRIALS))


def main():
    nw = int(sys.argv[1]) if len(sys.argv) > 1 else 8
    t0 = time.time()
    tasks = [(ds, d, a, N) for ds in ("L-direct/T5/(4,4)", "H-direct/T5/(4,4)") for d in range(1, 11)
             for a in (0.1, 0.01) for N in (1024, 4096, 16384)]
    with Pool(nw) as pool:
        rows = pool.map(job, tasks, chunksize=1)
    summ = {}
    for a in (0.1, 0.01):
        rr = [r for r in rows if r["alpha"] == a]
        summ[str(a)] = dict(
            ruleS_max_cert_d=max(r["ruleS_cert_d"]["rate"] for r in rr),
            ruleS_max_cert_j=max(r["ruleS_cert_j"]["rate"] for r in rr),
            ruleS_any_lower_CI_above_alpha=any(max(r["ruleS_cert_d"]["lo"], r["ruleS_cert_j"]["lo"]) > a for r in rr),
            ruleR_max_cert_d_or_j=max(max(r["ruleR_cert_d"]["rate"], r["ruleR_cert_j"]["rate"]) for r in rr),
            ruleR_any_lower_CI_above_alpha=any(max(r["ruleR_cert_d"]["lo"], r["ruleR_cert_j"]["lo"]) > a for r in rr),
            ruleR_max_cert_other=max(r["ruleR_cert_other"]["rate"] for r in rr),
            ruleS_max_cert_other=max(r["ruleS_cert_other"]["rate"] for r in rr),
            tie_keys_are_top2=all(set(r["top3_keys_by_Ef"][:2]) == {r["d"], r["j"]} for r in rr))
    out = dict(prereg_sha256=S.file_sha256(S.PREREG_PATH), trials=TRIALS, rows=rows, summary=summ,
               sec=time.time() - t0)
    with open(os.path.join(HERE, "out", "s3c_ftie.json"), "w") as fh:
        json.dump(out, fh, indent=1, default=float)
    print(json.dumps(summ, indent=1))
    worst = sorted(rows, key=lambda r: -max(r["ruleR_cert_d"]["rate"], r["ruleR_cert_j"]["rate"]))[:5]
    for r in worst:
        print("ruleR worst", r["design"], r["d"], r["j"], r["alpha"], r["N"], r["ruleR_cert_d"]["rate"],
              r["ruleR_cert_j"]["rate"], "| S", r["ruleS_cert_d"]["rate"], r["ruleS_cert_j"]["rate"])
    print("sec", round(time.time() - t0, 1))


if __name__ == "__main__":
    main()
