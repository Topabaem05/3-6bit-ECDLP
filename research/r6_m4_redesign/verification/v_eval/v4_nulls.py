"""v4_nulls.py -- criteria D and F (empirical part), V-eval's own Monte Carlo with the delivered W2 decoder (rule R),
on distributions from V-eval's OWN exact simulator of the delivered QASM3 files (out/v2_exact.npz).

Nulls (every certification counts as false unless the data come from a key's own circuit):
  U   uniform over the 256 (u, v) cells, N = 2,048 ... 32,768
  PM  product of the marginals of each key's noisy (K-median) distribution
  XK  data from the noisy circuit of key j: certifying any key != j is false (K-median, K-layered, x2, x2.5);
      the same tables give P(certified correct) for criterion D.
Decoder cross-check: the first 400 tables of every task are also decoded by vdec.py (own re-implementation).
Output: out/v4_nulls.json
Run: /Users/topamini/code/양자연구/.venv/bin/python -I v4_nulls.py [workers]
"""
import json
import os
import sys
import time
from multiprocessing import Pool

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import numpy as np  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, "/Users/topamini/code/양자연구/research/r6_m4_redesign/w2_decoder")
import vlib as V  # noqa: E402
import vdec  # noqa: E402
import decoder as D  # noqa: E402

EX = np.load(os.path.join(HERE, "out", "v2_exact.npz"))
PC = vdec.models(4, 4, V.fejer_joint)


def dist(label):
    if label == "uniform":
        return np.full((16, 16), 1 / 256)
    kind, rest = label.split(":", 1)
    Q = EX[rest]
    if kind == "PM":
        return np.outer(Q.sum(1), Q.sum(0))
    return Q


def task(t):
    label, true_key, N, trials, seed = t
    Q = dist(label)
    q = np.maximum(Q.ravel(), 0)
    q /= q.sum()
    rng = np.random.default_rng(seed)
    done = 0
    cnt = dict(cert_R_true=0, cert_R_false=0, cert_M_false=0, ml_true=0)
    cmp = dict(n=0, dhat_diff=0, certR_diff=0, certM_diff=0, max_rel_gap_diff=0.0, max_z_diff_certzone=0.0)
    while done < trials:
        b = min(2500, trials - done)
        c = rng.multinomial(N, q, size=b).reshape(b, 16, 16)
        r = D.decode_batch(c, 4, 4)
        right = (r["d_hat"] == true_key) if true_key is not None else np.zeros(b, bool)
        cnt["cert_R_true"] += int((r["certified_R"] & right).sum())
        cnt["cert_R_false"] += int((r["certified_R"] & ~right).sum())
        cnt["cert_M_false"] += int((r["certified_M"] & ~right).sum())
        cnt["ml_true"] += int(right.sum())
        if done == 0:
            k = min(b, 400)
            o = vdec.decode_rect(c[:k], PC)
            cmp["n"] = k
            cmp["dhat_diff"] = int((o["d_hat"] != r["d_hat"][:k]).sum())
            cmp["certR_diff"] = int((o["cert_R"] != r["certified_R"][:k]).sum())
            cmp["certM_diff"] = int((o["cert_M"] != r["certified_M"][:k]).sum())
            g = np.abs(o["gap"] - r["gap"][:k]) / np.maximum(1.0, np.abs(r["gap"][:k]))
            cmp["max_rel_gap_diff"] = float(g.max())
            zone = np.isfinite(r["z_min"][:k]) & (np.abs(r["z_min"][:k]) < 50)
            if zone.any():
                cmp["max_z_diff_certzone"] = float(np.abs(o["z_min"][:k][zone] - r["z_min"][:k][zone]).max())
        done += b
    return dict(label=label, true_key=true_key, N=N, trials=trials, seed=seed, **cnt, decoder_xcheck=cmp)


def tasks():
    T = []
    s = 1000
    for N, tr in ((2048, 100_000), (4096, 100_000), (8192, 20_000), (16384, 20_000), (32768, 20_000)):
        T.append(("uniform", None, N, tr, s))
        s += 1
    for d in range(1, 11):
        for N, tr in ((2048, 10_000), (4096, 10_000), (16384, 10_000)):
            T.append((f"PM:H-direct|T5|4,4|{d}|K-median", None, N, tr, s))
            s += 1
        for N, tr in ((2048, 20_000), (4096, 20_000), (8192, 10_000)):
            T.append((f"XK:H-direct|T5|4,4|{d}|K-median", d, N, tr, s))
            s += 1
        for N, tr in ((4096, 10_000), (8192, 10_000)):
            T.append((f"XK:H-direct|T5|4,4|{d}|K-layered", d, N, tr, s))
            s += 1
        for N, tr in ((16384, 5_000), (32768, 5_000)):
            T.append((f"XK:H-direct|T5|4,4|{d}|K-median-x2", d, N, tr, s))
            s += 1
        T.append((f"XK:H-direct|T5|4,4|{d}|K-median-x2.5", d, 32768, 5_000, s))
        s += 1
        T.append((f"XK:L-merged|T5|4,4|{d}|K-median", d, 4096, 5_000, s))
        s += 1
        T.append((f"XK:L-direct|T5|4,4|{d}|K-median", d, 4096, 5_000, s))
        s += 1
        T.append((f"XK:L-direct|T5|4,4|{d}|K-median", d, 8192, 5_000, s))
        s += 1
    return T


if __name__ == "__main__":
    W = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    t0 = time.time()
    TT = tasks()
    TT.sort(key=lambda t: -t[2] * t[3])
    with Pool(W) as pool:
        res = []
        for i, r in enumerate(pool.imap_unordered(task, TT)):
            res.append(r)
            if i % 10 == 0:
                print(i, len(TT), f"{time.time() - t0:.0f}s", flush=True)
    res.sort(key=lambda r: (r["label"], r["N"]))

    def agg(pred):
        rr = [r for r in res if pred(r)]
        n = sum(r["trials"] for r in rr)
        f = sum(r["cert_R_false"] for r in rr)
        return dict(trials=n, false_R=f, wilson95=D.wilson_upper(f, n), false_M=sum(r["cert_M_false"] for r in rr))

    summ = dict(
        uniform=agg(lambda r: r["label"] == "uniform"),
        product_of_marginals=agg(lambda r: r["label"].startswith("PM:")),
        cross_key_Hdirect=agg(lambda r: r["label"].startswith("XK:H-direct")),
        cross_key_all=agg(lambda r: r["label"].startswith("XK:")),
        decoder_xcheck=dict(n=sum(r["decoder_xcheck"]["n"] for r in res),
                            dhat_diff=sum(r["decoder_xcheck"]["dhat_diff"] for r in res),
                            certR_diff=sum(r["decoder_xcheck"]["certR_diff"] for r in res),
                            certM_diff=sum(r["decoder_xcheck"]["certM_diff"] for r in res),
                            max_rel_gap_diff=max(r["decoder_xcheck"]["max_rel_gap_diff"] for r in res),
                            max_z_diff=max(r["decoder_xcheck"]["max_z_diff_certzone"] for r in res)),
        seconds=time.time() - t0)
    # criterion D: P(certified correct) per key (K-median, N = 2048 / 4096)
    pc = {}
    for r in res:
        if r["label"].startswith("XK:"):
            pc.setdefault(r["label"][3:].rsplit("|", 2)[0] + "|" + r["label"].rsplit("|", 1)[1], {}).setdefault(
                str(r["N"]), {})[r["true_key"]] = r["cert_R_true"] / r["trials"]
    summ["p_cert_correct"] = {k: {N: dict(min=min(v.values()), argmin=min(v, key=v.get), per_key=v) for N, v in vv.items()}
                              for k, vv in pc.items()}
    json.dump(dict(summary=summ, rows=res), open(os.path.join(HERE, "out", "v4_nulls.json"), "w"), indent=1)
    print(json.dumps({k: v for k, v in summ.items() if k != "p_cert_correct"}, indent=1))
    for k, v in summ["p_cert_correct"].items():
        print(k, {N: (round(x["min"], 4), x["argmin"]) for N, x in v.items()})
