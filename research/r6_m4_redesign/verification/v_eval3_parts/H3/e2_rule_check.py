"""e2_rule_check.py -- H3: own rule S v3 (h3lib.RuleS3) vs the pinned producer module rule_s_v3.py (comparison only).

Tables: i.i.d. samples from own exact laws (targets by key, KATs, KF, CAL), uniform, product of marginals, and mixtures
that sit near the decision thresholds, at N in {16, 64, 512, 2048, 4096, 8192, 16384}; plus row-ordered samples to check the
D0 split.  Reports max |diff| of pair min log E, log E_I, decision and D0-key mismatches.  Output out/e2_rule_check.json.
"""
import hashlib
import importlib.util
import json
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import h3lib as H  # noqa: E402

R6 = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
PREREG = os.path.join(R6, "w9_rules3", "prereg_rule_s_v3.json")
MOD = os.path.join(R6, "w9_rules3", "rule_s_v3.py")


def main():
    t0 = time.time()
    assert hashlib.sha256(open(MOD, "rb").read()).hexdigest() == \
        "b1f699dd1fc60b7bbaa7f4c7d4dc9dab6710a6f695962893c754b7a385672fc9"
    spec = importlib.util.spec_from_file_location("rule_s_v3_cmp", MOD)
    S = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(S)
    prod = S.RuleS(PREREG, design="H-direct/T5/(4,4)",
                   expected_sha256="f579e5e86a787014c5846b6491b0872a82f5faac54503eede167866f5a7d297d")
    own = H.RuleS3(json.load(open(PREREG)))
    Z = np.load(os.path.join(HERE, "out", "e1_laws_bykey.npz"))
    rng = np.random.default_rng(777)
    laws = []
    for si in range(len(Z["scenarios"])):
        for d in range(10):
            laws.append(Z["target"][si, d])
        laws += [Z["kat"][si, 0], Z["kat"][si, 1], Z["kf"][si]]
        for c in range(4):
            laws.append(Z["cal"][si, c])
    base = list(laws)
    laws.append(np.full(256, 1 / 256))
    for L in base[:40]:
        P = L.reshape(16, 16)
        laws.append(np.outer(P.sum(1), P.sum(0)).ravel())
    # weak mixtures (near thresholds): eta * target + (1 - eta) * product of its marginals
    for L in base[:30]:
        P = L.reshape(16, 16)
        pr = np.outer(P.sum(1), P.sum(0)).ravel()
        for w in (0.15, 0.3, 0.5):
            laws.append(w * L + (1 - w) * pr)
    Ns = [16, 64, 512, 2048, 4096, 8192, 16384]
    res = dict(n_laws=len(laws), Ns=Ns)
    mx_pair, mx_li, mism_cert, mism_d0, ntab = 0.0, 0.0, 0, 0, 0
    near = 0
    for N in Ns:
        reps = 6 if N <= 2048 else 3
        F, D = [], []
        m0 = own.d0_mask(N)
        for L in laws:
            cdf = np.cumsum(L)
            cdf /= cdf[-1]
            cells = np.minimum(np.searchsorted(cdf, rng.random((reps, N)), side="right"), 255)
            for r in range(reps):
                full = np.bincount(cells[r], minlength=256)
                d0 = np.bincount(cells[r][m0], minlength=256)
                F.append(full)
                D.append(d0)
                # also check the producer's own splitter agrees with the row rule
                if r == 0 and N == 2048:
                    f2, a0, a1 = prod.counts_from_cells(cells[r])
                    assert np.array_equal(f2, full) and np.array_equal(a0, d0)
        F = np.array(F, float)
        D = np.array(D, float)
        for b0 in range(0, len(F), 1500):
            f, d = F[b0:b0 + 1500], D[b0:b0 + 1500]
            o = own.decide(f, d)
            p = prod.decide_batch(f, d, f - d)
            mx_pair = max(mx_pair, float(np.abs(o["Lm"] - p["pair_min_log_e"]).max()))
            mx_li = max(mx_li, float(np.abs(o["LI"] - p["log_EI"]).max()))
            mism_cert += int((o["key"] != p["cert_key"]).sum())
            near += int(((np.abs(o["LI"] - own.thr2) < 2) | (np.abs(o["pmin"] - own.thr1) < 2)).sum())
            # d0 key of each component (own)
            T = f.shape[0]
            own_keys = []
            for comp in own.comps:
                B = own.background(comp, d)
                eta, L = own.profile(d, B, own.m)
                own_keys.append(own.tie_pick(L) + 1)
            own_keys = np.stack(own_keys, 1)
            mism_d0 += int((own_keys != p["d0_key"]).any(1).sum())
            ntab += T
    res.update(tables=ntab, max_abs_diff_pair_min_logE=mx_pair, max_abs_diff_logEI=mx_li,
               cert_key_mismatches=mism_cert, d0_key_mismatches=mism_d0, tables_within_2_nats_of_a_threshold=near)
    # theta grid / thresholds
    res["own_theta"] = own.theta.tolist()
    res["thr1"] = own.thr1
    res["elapsed_s"] = time.time() - t0
    json.dump(res, open(os.path.join(HERE, "out", "e2_rule_check.json"), "w"), indent=1)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
