"""t4: laws of ERRONEOUS compiled circuits (own mini-compiler + own simulator), indexed by error label and KEY only.
  swap        : compiler fed (G, Q) swapped (a-stages from Q, b-stages from G)                       [E1]
  bsign       : b-register phase corrections with the wrong sign                                      [E6]
  stage|s|m   : stage s (0-3 a, 4-7 b) uses the constant [m]P instead of [2^(3-s%4)]P, m in 1..10 \\ {correct}
                (72 labels; 'one wrong stage constant')
  correct     : correct compile (control; must equal the delivered laws)
For every (label, key): noiseless law + K-median, K-good, K-layered laws.  Writes out/error_laws.npz and
out/t4_error_laws.json.  Usage: python -I t4_error_laws.py [workers]"""
import json
import os
import sys
import time
from multiprocessing import Pool

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h8lib as H  # noqa: E402

SETS = ["noiseless", "K-median", "K-good", "K-layered"]


def labels():
    L = ["correct", "swap", "bsign"]
    for s in range(8):
        corr = 2 ** (3 - s % 4)
        for m in range(1, 11):
            if m != corr:
                L.append(f"stage|{s}|{m}")
    return L


_MC = None


def build(label, k):
    global _MC
    if _MC is None:
        _MC = H.MiniCompiler()
    G = H.G_PT
    Q = H.ec_mul(k, G)
    ca = [H.ec_mul(2 ** (3 - s), G) for s in range(4)]
    cb = [H.ec_mul(2 ** (3 - s), Q) for s in range(4)]
    sign = 1.0
    if label == "swap":
        ca, cb = [H.ec_mul(2 ** (3 - s), Q) for s in range(4)], [H.ec_mul(2 ** (3 - s), G) for s in range(4)]
    elif label == "bsign":
        sign = -1.0
    elif label.startswith("stage|"):
        _, s, m = label.split("|")
        s, m = int(s), int(m)
        if s < 4:
            ca[s] = H.ec_mul(m, G)
        else:
            cb[s - 4] = H.ec_mul(m, Q)
    ops, info = _MC.compile_points(ca, cb, b_phase_sign=sign)
    return ops, info


def task(args):
    label, k = args
    ops, info = build(label, k)
    out = []
    for s in SETS:
        P, _ = H.law_of_ops(ops, s)
        out.append(P)
    cz = sum(1 for o in ops if o[0] == "cz")
    return label, k, np.array(out), cz, info["placement"]


if __name__ == "__main__":
    t0 = time.time()
    nw = int(sys.argv[1]) if len(sys.argv) > 1 else 6
    L = labels()
    tasks = [(lab, k) for lab in L for k in range(1, 11)]
    laws = np.zeros((len(SETS), len(L), 10, 256))
    cz = np.zeros((len(L), 10), int)
    pl = {}
    with Pool(nw) as pool:
        for lab, k, arr, c, p in pool.imap_unordered(task, tasks, chunksize=4):
            i = L.index(lab)
            laws[:, i, k - 1] = arr
            cz[i, k - 1] = c
            pl[p] = pl.get(p, 0) + 1
    # own audit: noiseless law of the erroneous circuit vs the ideal law of the INTENDED key k
    ideal = np.array([H.ideal_law(k) for k in range(1, 11)])
    tv_int = np.abs(laws[0] - ideal[None]).sum(-1) / 2                     # (labels, 10)
    tv_any = np.array([[min(H.tvd(laws[0, i, k], ideal[j]) for j in range(10)) for k in range(10)] for i in range(len(L))])
    # the correct compile must reproduce the delivered laws (by key, from t0)
    LK = np.load(os.path.join(H.HERE, "out", "laws_by_key.npz"))
    dmax = max(float(np.abs(laws[SETS.index(s), 0] - LK[f"target_by_key|{s}"]).sum(-1).max() / 2)
               for s in ("K-median", "K-good", "K-layered"))
    np.savez_compressed(os.path.join(H.HERE, "out", "error_laws.npz"), laws=laws, labels=np.array(L), sets=np.array(SETS),
                        cz=cz, tvd_noiseless_vs_intended=tv_int, tvd_noiseless_vs_nearest_ideal=tv_any)
    st = [i for i, lab in enumerate(L) if lab.startswith("stage|")]
    summ = dict(n_labels=len(L), n_circuits=len(tasks), placements=pl, correct_vs_delivered_max_tvd=dmax,
                swap_noiseless_tvd_to_kinv_max=float(max(H.tvd(laws[0, 1, k - 1], H.ideal_law(H.inv_mod(k)))
                                                         for k in range(1, 11))),
                bsign_noiseless_tvd_to_nearest_ideal=[float(x) for x in tv_any[2]],
                stage_circuits=len(st) * 10,
                stage_audit_alarms=int((tv_int[st] > 1e-9).sum()),
                stage_law_identical_to_intended=int((tv_int[st] <= 1e-9).sum()),
                stage_law_identical_labels=sorted({L[i] for i in st for k in range(10) if tv_int[i, k] <= 1e-9}),
                stage_implementing_another_ideal_law_exactly=int(sum(1 for i in st for k in range(10)
                                                                     if tv_int[i, k] > 1e-9 and tv_any[i, k] <= 1e-9)),
                min_tvd_vs_intended_among_alarms=float(tv_int[st][tv_int[st] > 1e-9].min()),
                seconds=time.time() - t0)
    json.dump(summ, open(os.path.join(H.HERE, "out", "t4_error_laws.json"), "w"), indent=1)
    print(json.dumps(summ, indent=1))
