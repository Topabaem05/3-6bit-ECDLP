"""s1_configs_ideal: identifiability and ideal (noiseless) performance of every (m_a, m_b) config, r = 11, all keys.

Per config: dark keys (exactly uniform joint), aliasing classes (identical joints), KL_min / closest competitor,
TVD_min, symmetry relations (d <-> -d, transpose <-> d^-1), ideal N90 of the W2 blind decoder (Monte Carlo; rule R = default robust, rule M = model-based)
and, for reference, N90 of a decoder that KNOWS the exact noiseless model (R1/R2-style tau rule; not blind-safe).
Writes out/s1_configs_ideal.json.
"""
import json
import math
import os
import sys
import time
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402
import decoder as D  # noqa: E402

TRIALS = int(os.environ.get("W2_TRIALS", 2000))


def known_model_n90(d, ma, mb, trials, seed):
    """Reference: candidate models known exactly (eta = 1), certify if LL_best - LL_second >= TAU."""
    rng = np.random.default_rng(seed)
    P = D.models(ma, mb)
    logP = np.log(P)
    Q = D.ideal_joint(d, ma, mb)

    def pc(N):
        c = D.sample_counts(Q, N, trials, rng).reshape(trials, -1)
        LL = c @ logP.T
        s = np.sort(LL, 1)
        return float(np.mean((np.argmax(LL, 1) + 1 == d) & (s[:, -1] - s[:, -2] >= D.TAU)))
    N = 1
    while pc(N) < 0.9:
        N = int(math.ceil(N * 1.25)) if N > 4 else N + 1
        if N > 10 ** 6:
            return float("inf")
    lo = max(1, int(N / 1.25))
    for M in range(lo, N + 1):
        if pc(M) >= 0.9:
            return M
    return N


def job(args):
    ma, mb, d = args
    seed = 1000 * ma + 100 * mb + d
    kl, arg = D.kl_min_ideal(d, ma, mb)
    P = D.ideal_joint(d, ma, mb)
    tvd_min = min(0.5 * float(np.abs(P - D.ideal_joint(e, ma, mb)).sum()) for e in D.KEYS if e != d)
    tvd_unif = 0.5 * float(np.abs(P - 1.0 / P.size).sum())
    out = dict(ma=ma, mb=mb, d=d, kl_min=kl, closest=arg, tvd_min=tvd_min, tvd_uniform=tvd_unif,
               n_cert_expected=(D.TAU / kl if kl > 0 else float("inf")))
    if kl > 1e-12:
        r = D.n90(P, d, ma, mb, trials=TRIALS, rng=np.random.default_rng(seed), rel_tol=0.0, rule="R")
        out["n90_w2"] = r["n90"]
        out["n90_w2_M"] = D.n90(P, d, ma, mb, trials=TRIALS, rng=np.random.default_rng(seed + 1), rel_tol=0.0, rule="M")["n90"]
        out["n90_known_model"] = known_model_n90(d, ma, mb, TRIALS, seed + 7)
        out["n90_clt"] = D.n90_clt(P, d, ma, mb)["n90_clt"]
    else:
        out["n90_w2"] = out["n90_w2_M"] = out["n90_known_model"] = out["n90_clt"] = float("inf")
    return out


def config_structure(ma, mb):
    Ps = {d: D.ideal_joint(d, ma, mb) for d in D.KEYS}
    U = 1.0 / Ps[1].size
    dark = [d for d in D.KEYS if float(np.abs(Ps[d] - U).max()) < 1e-12]
    classes = []
    for d in D.KEYS:
        for c in classes:
            if float(np.abs(Ps[c[0]] - Ps[d]).max()) < 1e-12:
                c.append(d)
                break
        else:
            classes.append([d])
    Mb = 1 << mb
    neg = max(float(np.abs(Ps[(-d) % 11] - Ps[d][:, (-np.arange(Mb)) % Mb]).max()) for d in D.KEYS)
    tr = max(float(np.abs(Ps[d].T - D.ideal_joint(D.inverse_mod(d), mb, ma)).max()) for d in D.KEYS)
    pa, pb = D.ideal_marginals(ma, mb)
    # R2 theorem 2 prediction of dark keys: d dark iff d not in {-l/l' mod r : 0<|l|<Ma, 0<|l'|<Mb}
    Ma = 1 << ma
    lit = set()
    for l in range(1, Ma):
        for lp in range(1, Mb):
            for s1 in (1, -1):
                for s2 in (1, -1):
                    if (s2 * lp) % 11:
                        lit.add((-s1 * l * pow(s2 * lp, -1, 11)) % 11)
    pred_dark = [d for d in D.KEYS if d not in lit]
    return dict(dark_keys=dark, dark_keys_predicted_R2_thm2=pred_dark, classes=classes,
                n_classes=len(classes), max_dev_neg_symmetry=neg, max_dev_transpose_inverse=tr,
                marginal_a=pa.tolist(), marginal_b=pb.tolist(),
                tvd_marginal_a_uniform=0.5 * float(np.abs(pa - 1 / pa.size).sum()),
                tvd_marginal_b_uniform=0.5 * float(np.abs(pb - 1 / pb.size).sum()))


if __name__ == "__main__":
    t0 = time.time()
    jobs = [(ma, mb, d) for ma, mb in D.CONFIGS for d in D.KEYS]
    with Pool(int(os.environ.get("W2_WORKERS", 6))) as pool:
        rows = pool.map(job, jobs)
    res = dict(trials=TRIALS, tau=D.TAU, rows=rows, structure={f"{ma},{mb}": config_structure(ma, mb) for ma, mb in D.CONFIGS})
    summ = {}
    for ma, mb in D.CONFIGS:
        rr = [r for r in rows if r["ma"] == ma and r["mb"] == mb]
        summ[f"{ma},{mb}"] = dict(kl_min_worst=min(r["kl_min"] for r in rr), kl_min_best=max(r["kl_min"] for r in rr),
                                  worst_keys=[r["d"] for r in rr if abs(r["kl_min"] - min(x["kl_min"] for x in rr)) < 1e-9],
                                  n90_w2_max=max(r["n90_w2"] for r in rr), n90_w2_min=min(r["n90_w2"] for r in rr),
                                  n90_w2_M_max=max(r["n90_w2_M"] for r in rr),
                                  n90_known_max=max(r["n90_known_model"] for r in rr),
                                  n90_w2_d7=[r["n90_w2"] for r in rr if r["d"] == 7][0])
        s = res["structure"][f"{ma},{mb}"]
        print(f"({ma},{mb}) KLmin {summ[f'{ma},{mb}']['kl_min_worst']:.4f}..{summ[f'{ma},{mb}']['kl_min_best']:.4f} worst={summ[f'{ma},{mb}']['worst_keys']} "
              f"N90 W2-R {summ[f'{ma},{mb}']['n90_w2_min']}..{summ[f'{ma},{mb}']['n90_w2_max']} M {summ[f'{ma},{mb}']['n90_w2_M_max']} known {summ[f'{ma},{mb}']['n90_known_max']} "
              f"dark={s['dark_keys']} classes={s['n_classes']} neg={s['max_dev_neg_symmetry']:.1e} tr={s['max_dev_transpose_inverse']:.1e}", flush=True)
    res["summary"] = summ
    res["seconds"] = time.time() - t0
    os.makedirs(os.path.join(HERE, "out"), exist_ok=True)
    json.dump(res, open(os.path.join(HERE, "out", "s1_configs_ideal.json"), "w"), indent=1, default=float)
    print(f"done {res['seconds']:.0f}s")
