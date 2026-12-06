"""s5b_margins.py -- exact class-(ii) margins along a degradation path, frozen statistic vs the SPEC section 9 default
g (ideal posterior, uncentred) and the round-1 winner (uncentred vis_llr_0.5).  Also the mutual information I(u;v)
of each law (what the independence test can detect).
Laws: K-median x f (W5 definition), f in {1, 1.5, 2, 2.5, 3, 4, 6}, rebuilt with W4's assembler and dmsim for both
designs (L-direct and H-direct T5 (4,4)).
Margins are reported raw (in the units of each statistic) and normalised by the range of the statistic (max - min of
f over keys and cells) so that families can be compared.
Output: out/s5b_margins.json
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s5b_margins.py [workers]
"""
import json
import os
import sys
import time
from multiprocessing import Pool

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, "/Users/topamini/code/양자연구/research/r6_m4_redesign/w4_eval")
import rule_s as S  # noqa: E402
import w4lib as W  # noqa: E402

FS = [1.0, 1.5, 2.0, 2.5, 3.0, 4.0, 6.0]
POL = {"L-direct/T5/(4,4)": "L-direct", "H-direct/T5/(4,4)": "H-direct"}


def override(f):
    s = W.SETTINGS["K-median"]
    if f == 1.0:
        return {}
    return dict(e1=s["e1"] * f, e2=s["e2"] * f, e_ro=min(0.5, s["e_ro"] * f), T1=s["T1"] / f, T2=s["T2"] / f)


def job(args):
    pol, d, f = args
    b = W.build(pol, "T5", d, 4, 4)
    Q, _, _ = W.noisy(b["ops"], 4, 4, "K-median", **override(f))
    return pol, d, f, Q.ravel() / Q.sum()


def main():
    nw = int(sys.argv[1]) if len(sys.argv) > 1 else 8
    t0 = time.time()
    with Pool(nw) as pool:
        res = pool.map(job, [(p, d, f) for p in POL.values() for d in range(1, 11) for f in FS])
    laws = {(p, d, f): Q for p, d, f, Q in res}
    pre = json.load(open(S.PREREG_PATH))
    out = {}
    for dsg, pol in POL.items():
        V = pre["rule"]["designs"][dsg]
        fams = {"frozen": S.RuleS(design=dsg).f,
                "SPEC_default_g": S.family_matrix(dict(family="posterior", model="ideal")),
                "round1_vis_llr_0.5_uncentred": S.family_matrix(dict(family="llr_etamix", eta0=0.5, model="vis",
                                                                     Va=V["Va"], Vb=V["Vb"]))}
        rows = []
        for f in FS:
            row = dict(f=f)
            mis = []
            for d in range(1, 11):
                Q = laws[(pol, d, f)]
                Qm = Q.reshape(16, 16)
                B = np.outer(Qm.sum(1), Qm.sum(0)).ravel()
                mis.append(float((Q * np.log(Q / B)).sum()))
            row["MI_min"] = min(mis)
            row["MI_max"] = max(mis)
            for name, F in fams.items():
                rng = float(F.max() - F.min())
                m = []
                for d in range(1, 11):
                    Ef = F @ laws[(pol, d, f)]
                    m.append(min((float(Ef[d - 1] - Ef[j]), j + 1) for j in range(10) if j != d - 1) + (d,))
                worst = min(m)
                row[name] = dict(margin_min=worst[0], argmin_competitor=worst[1], key=worst[2],
                                 margin_min_normalised=worst[0] / rng, n_keys_negative=sum(x[0] < 0 for x in m))
            rows.append(row)
        out[dsg] = rows
        print(dsg)
        for r in rows:
            print(f"  x{r['f']:<4} MI_min {r['MI_min']:.2e}  " + "  ".join(
                f"{k}: {r[k]['margin_min_normalised']:+.5f} (neg keys {r[k]['n_keys_negative']})" for k in fams))
    with open(os.path.join(HERE, "out", "s5b_margins.json"), "w") as fh:
        json.dump(dict(factors=FS, designs=out, sec=time.time() - t0), fh, indent=1)


if __name__ == "__main__":
    main()
