"""s3_identify.py -- FR-C step 3: identifiability of the key from the ideal joint law (W2 formula, SPEC.md header)
for every r in the set and (m_a, m_b) in {2..6}^2.  The ideal law depends only on (r, d, m_a, m_b), not on the curve.

Per (r, m_a, m_b): aliased key pairs (TVD < 1e-9), min pairwise TVD, min Hellinger^2, min D2 = n * sum (P_d - P_j)^2
(per-shot information scale for a weak signal on a uniform background) and the arg pairs.  Cross-check of the
implementation against W2 decoder.ideal_joint for r = 11 (read-only import) and the known (2,2) aliases {2,9}, {5,6}.

Output: out/s3_identify.json
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s3_identify.py
"""
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fc_lib as F  # noqa: E402

RSET = [11, 13, 17, 19, 23, 29, 31]
MS = [2, 3, 4, 5, 6]


def main():
    out = dict(rset=RSET, m_range=MS, table={}, check={})
    # cross-check vs W2
    sys.path.insert(0, "/Users/topamini/code/양자연구/research/r6_m4_redesign/w2_decoder")
    import decoder as D  # noqa: E402
    dev = 0.0
    for d in range(1, 11):
        for (ma, mb) in [(2, 2), (3, 4), (4, 4)]:
            dev = max(dev, float(np.abs(F.ideal_joint(d, ma, mb, 11) - D.ideal_joint(d, ma, mb, 11)).max()))
    out["check"]["max_abs_dev_vs_W2_ideal_joint_r11"] = dev
    for r in RSET:
        rows = {}
        for ma in MS:
            for mb in MS:
                P = F.ideal_models(r, ma, mb)
                K = P.shape[0]
                tv = 0.5 * np.abs(P[:, None, :] - P[None, :, :]).sum(2)
                alias = [(i + 1, j + 1) for i in range(K) for j in range(i + 1, K) if tv[i, j] < 1e-9]
                pm = F.pair_metrics(P)
                rows[f"{ma},{mb}"] = dict(
                    ma=ma, mb=mb, cells=(1 << ma) * (1 << mb), stages=ma + mb, identifiable=(len(alias) == 0),
                    n_alias_pairs=len(alias), alias_pairs=alias[:20], min_tvd=pm["tvd"][0], min_tvd_pair=pm["tvd"][1],
                    min_hel2=pm["hel2"][0], min_d2=pm["d2"][0], min_d2_pair=pm["d2"][1],
                    marg_d_indep=float(max(np.abs(P.reshape(K, 1 << ma, 1 << mb).sum(2) - P[0].reshape(1 << ma, 1 << mb).sum(1)).max(),
                                           np.abs(P.reshape(K, 1 << ma, 1 << mb).sum(1) - P[0].reshape(1 << ma, 1 << mb).sum(0)).max())))
        m = math.ceil(math.log2(r))
        smallest = None
        for tot in range(4, 13):
            cands = [v for v in rows.values() if v["stages"] == tot and v["identifiable"]]
            if cands:
                smallest = dict(stages=tot, configs=[f"{v['ma']},{v['mb']}" for v in cands])
                break
        out["table"][str(r)] = dict(m_default=m, default=rows[f"{m},{m}"], smallest_identifiable=smallest, rows=rows)
    r11 = out["table"]["11"]["rows"]["2,2"]
    out["check"]["r11_22_aliases"] = r11["alias_pairs"]
    with open(os.path.join(HERE, "out", "s3_identify.json"), "w") as fh:
        json.dump(out, fh, indent=1)
    print("W2 dev", dev, "r11 (2,2) aliases", r11["alias_pairs"])
    for r in RSET:
        t = out["table"][str(r)]
        print(f"r={r} m={t['m_default']} smallest identifiable {t['smallest_identifiable']}")
        for key in ["3,3", "3,4", "4,4", "4,5", "5,5", "6,6"]:
            v = t["rows"][key]
            print(f"   ({key}) ident={v['identifiable']} alias={v['n_alias_pairs']} minTVD={v['min_tvd']:.4f} "
                  f"minHel2={v['min_hel2']:.4f} minD2={v['min_d2']:.4f} pair={v['min_d2_pair']}")


if __name__ == "__main__":
    main()
