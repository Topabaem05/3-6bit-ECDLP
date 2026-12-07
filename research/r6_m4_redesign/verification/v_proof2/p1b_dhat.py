"""p1b_dhat.py -- V-proof2 task 2 follow-up: the 6 'frozen' mismatches of p1_compare are in d_hat only.

d_hat (THEOREM.md section 0: "d_hat = argmax_j min_i log E^{ji}_N, ties -> smallest key", report-only) is taken by
numpy argmax on floating-point values in rule_s_v3.py and in vp2lib.  When two keys tie EXACTLY in exact arithmetic
(symmetric tables at tiny N), the floating-point tie-break is implementation-dependent.
This script (1) reproduces the p1 mismatches on fresh small-N tables, (2) checks that every d_hat mismatch is an exact
tie (gap <= 1e-9 relative in both implementations), (3) checks that certification is never affected (a tie at the top
means both keys pass or both fail, so n_pass != 1 or no pass), (4) counts how often each implementation's d_hat differs
from the THEOREM.md rule applied with a tolerance (smallest key within 1e-9 relative of the max).
usage: python -I p1b_dhat.py      Output: out/p1b_dhat.json
"""
import importlib.util
import json
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vp2lib as V

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("rule_s_v3", os.path.join(V.ROOT, "w9_rules3", "rule_s_v3.py"))
S = importlib.util.module_from_spec(spec)
spec.loader.exec_module(S)


def spec_dhat(Lm, rel=1e-9):
    m = Lm.max(1, keepdims=True)
    tied = Lm >= m - rel * np.maximum(1.0, np.abs(m))
    return np.argmax(tied, 1) + 1, tied.sum(1)


def main():
    t0 = time.time()
    out = {}
    KL = V.load_key_laws()
    for des, tag in [(V.DESIGN_H, "H"), (V.DESIGN_L, "L")]:
        mine, theirs = V.Rule(des), S.RuleS(design=des)
        rng = V.rng_of(f"p1b|{tag}")
        laws = [KL[(tag, "K-median")][d] for d in range(10)] + [np.full(256, 1 / 256)]
        mu, mv = V.mirror_u_index(), V.mirror_v_index()
        rec = dict(tables=0, dhat_mismatch=0, cert_mismatch=0, mismatch_all_exact_ties=True, mismatch_certified=0,
                   max_gap_rel_at_mismatch=0.0, theirs_not_smallest_on_tie=0, mine_not_smallest_on_tie=0,
                   theirs_vs_spec=0, mine_vs_spec=0, tie_tables=0, tie_tables_certified=0, by_N={})
        for N in [1, 2, 3, 4, 5, 6, 7, 8, 9, 12, 16, 64, 8192]:
            fulls, d0s, d1s = [], [], []
            for q in laws:
                f, a, b = V.sample_tables(q, N, 400 if N <= 64 else 40, rng)
                fulls.append(f); d0s.append(a); d1s.append(b)
                # symmetric versions: full table invariant under u -> -u (exact ties j / 11-j in min pair log E)
                if N <= 64:
                    fs = a + b
                    sym = fs + fs[:, mu]
                    n0, n1 = V.split_sizes(2 * N)
                    # split the symmetrised table by drawing D0 inside it (any D0 of the right size is a valid table)
                    d0s_ = np.zeros_like(sym)
                    for t in range(sym.shape[0]):
                        cells = np.repeat(np.arange(256), sym[t])
                        pick = rng.choice(cells.size, n0, replace=False)
                        d0s_[t] = np.bincount(cells[pick], minlength=256)
                    fulls.append(sym); d0s.append(d0s_); d1s.append(sym - d0s_)
            # group by N (rule_s_v3.decide_batch needs one N per batch)
            allf, all0, all1 = (np.concatenate(x) for x in (fulls, d0s, d1s))
            Ns = allf.sum(1)
            for n in np.unique(Ns):
                idx = Ns == n
                f, a, b = allf[idx], all0[idx], all1[idx]
                rm = mine.decide(f, a, b)
                rt = theirs.decide_batch(f, a, b)
                Lm_m, Lm_t = rm["Lm"], rt["pair_min_log_e"]
                mm = rm["d_hat"] != rt["d_hat"]
                cm = (rm["certified"] != rt["certified"]) | (rm["cert_key"] != rt["cert_key"])
                sd, ts = spec_dhat(Lm_m)
                rec["tables"] += int(idx.sum())
                rec["dhat_mismatch"] += int(mm.sum())
                rec["cert_mismatch"] += int(cm.sum())
                rec["tie_tables"] += int((ts >= 2).sum())
                rec["tie_tables_certified"] += int(((ts >= 2) & (rt["certified"] | rm["certified"])).sum())
                rec["theirs_vs_spec"] += int((rt["d_hat"] != sd).sum())
                rec["mine_vs_spec"] += int((rm["d_hat"] != sd).sum())
                for t in np.where(mm)[0]:
                    a_, b_ = rm["d_hat"][t] - 1, rt["d_hat"][t] - 1
                    g1 = abs(Lm_m[t, a_] - Lm_m[t, b_]) / max(1.0, abs(Lm_m[t, a_]))
                    g2 = abs(Lm_t[t, a_] - Lm_t[t, b_]) / max(1.0, abs(Lm_t[t, a_]))
                    rec["max_gap_rel_at_mismatch"] = max(rec["max_gap_rel_at_mismatch"], float(max(g1, g2)))
                    if max(g1, g2) > 1e-9:
                        rec["mismatch_all_exact_ties"] = False
                    rec["mismatch_certified"] += int(rm["certified"][t] or rt["certified"][t])
                    rec["theirs_not_smallest_on_tie"] += int(rt["d_hat"][t] != min(rm["d_hat"][t], rt["d_hat"][t]))
                    rec["mine_not_smallest_on_tie"] += int(rm["d_hat"][t] != min(rm["d_hat"][t], rt["d_hat"][t]))
                    rec["by_N"][str(int(n))] = rec["by_N"].get(str(int(n)), 0) + 1
        out[des] = rec
    out["seconds"] = round(time.time() - t0, 1)
    json.dump(out, open(os.path.join(HERE, "out", "p1b_dhat.json"), "w"), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
