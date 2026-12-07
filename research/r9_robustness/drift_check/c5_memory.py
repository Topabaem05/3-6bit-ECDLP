"""c5_memory.py -- reset-failure memory (ASSUMED model, as stated by the producer): a qubit that ended the previous shot
in |1> starts the next shot in |1> with prob r (independently per qubit), else |0>.  For every previous final basis
state h (32) the conditional law of the next shot is q(. | h) = sum_s w_r(s | h) P(. | init s).  Class-(ii) margins
of q(. | h) (min over h and keys) at r = 0.01, 0.05, 0.2, 0.5, 0.8, 1; and the single-initial-state margins.
Own simulator (initial basis state supported natively).
Run: OMP_NUM_THREADS=1 python -I -B c5_memory.py KM|x2"""
import os
import sys
import time

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402

import chklib as C  # noqa: E402


def run(tag):
    prm = C.KM if tag == "KM" else C.scaled(2)
    t0 = time.time()
    L = np.zeros((10, 32, 256))
    for d in C.KEYS:
        ops = C.target_ops(d)
        for s in range(32):
            L[d - 1, s] = C.law(ops, prm, init_index=s)
    single = []
    for d in C.KEYS:
        for s in range(32):
            single.append((C.margin(L[d - 1, s], d)[0], d, s))
    smin = min(single)
    out = dict(single_state_min=dict(margin=smin[0], key=smin[1], init_state=smin[2]),
               n_single_negative=int(sum(1 for m in single if m[0] < 0)))
    byr = {}
    for r in (0.01, 0.05, 0.2, 0.5, 0.8, 1.0):
        worst = (np.inf, None, None)
        for h in range(32):
            w = np.ones(32)
            for s in range(32):
                for q in range(5):
                    hb, sb = (h >> q) & 1, (s >> q) & 1
                    if hb == 0:
                        w[s] *= 1.0 if sb == 0 else 0.0
                    else:
                        w[s] *= r if sb == 1 else (1 - r)
            for d in C.KEYS:
                q_ = np.tensordot(w, L[d - 1], axes=(0, 0))
                m = C.margin(q_, d)[0]
                if m < worst[0]:
                    worst = (m, d, h)
        byr[str(r)] = dict(min_margin=worst[0], key=worst[1], prev_state=worst[2])
        print(tag, r, worst, flush=True)
    out["conditional_min_by_r"] = byr
    # probability that the control ends the shot in |1> (fresh shot from |00000>): diagonal of the final state
    out["seconds"] = time.time() - t0
    return out


if __name__ == "__main__":
    tag = sys.argv[1]
    res = run(tag)
    C.dumpj(res, os.path.join(C.OUT, f"c5_memory_{tag}.json"))
    print(res)
