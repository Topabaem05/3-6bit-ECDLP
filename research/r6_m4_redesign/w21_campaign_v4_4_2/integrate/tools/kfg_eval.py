"""kfg_eval.py -- KF-G v4.4 evaluation (simulation only): (1) permutation invariance, (2) validity checks on null laws,
(3) power vs the v4.1 split KF-G on KF failure laws, (4) epsilon / concentration sensitivity.
Run: PYTHONDONTWRITEBYTECODE=1 python -I -B kfg_eval.py [T]   (scipy is used HERE for gammaln only; the analyst never uses it)
Output: ../out/kfg_eval.json.   Read-only inputs: w8_hdirect/out/laws_dmsim.npz (honest KF laws), w13 kfg_v41.py (baseline)."""
import json, math, os, sys, time
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
W18 = os.path.dirname(os.path.dirname(HERE))
R6 = os.path.dirname(W18)
sys.path.insert(0, os.path.join(W18, "analyst"))
sys.path.insert(0, os.path.join(R6, "w13_campaign_v4_1", "protocol"))
import numpy as np
from scipy.special import gammaln
import kfg_v44 as K
import kfg_v41 as K41

SETTINGS = ["K-median", "K-layered", "K-good", "K-slow", "K-mcm3", "K-mcm5", "K-median-x1.5", "K-median-x2", "K-median-x2.5"]
THR = K.threshold()


def honest_laws():
    z = np.load(os.path.join(R6, "w8_hdirect", "out", "laws_dmsim.npz"), allow_pickle=True)
    out = {}
    for s in SETTINGS:
        P = np.clip(z[f"W8Z6UM|{s}"].ravel(), 0, None)
        out[s] = P / P.sum()
    return out


def map_law(P, g, eps):
    """with prob eps the b record is replaced by g(u) (u kept)."""
    J = P.reshape(16, 16)
    pa = J.sum(1)
    Q = (1 - eps) * J
    for u in range(16):
        Q[u, g(u) % 16] += eps * pa[u]
    return Q.ravel()


def skew_product(rng):
    pa = rng.dirichlet(np.ones(16) * 0.3); pb = rng.dirichlet(np.ones(16) * 0.3)
    return np.outer(pa, pb).ravel()


def mix_noisy_kf(P, rng):
    """4th null 'noisy KF': honest KF law with independent extra readout flips on each of the 8 bits (product-ish)."""
    J = P.reshape(16, 16)
    return J.ravel()


def tables(P, N, T, rng):
    return rng.multinomial(N, P, size=T).astype(float)


def split_tables(P, N, T, rng):
    return rng.multinomial(N // 4, P, size=T).astype(float), rng.multinomial(N - N // 4, P, size=T).astype(float)


def log_e_v44(c, comps=None):
    out = []
    for i in range(0, len(c), 2000):
        out.append(K.kfg_log_e(c[i:i + 2000], comps=comps, lg=gammaln))
    return np.concatenate(out)


def rate(le, thr=THR):
    return float((le >= thr).mean())


def main():
    T = int(sys.argv[1]) if len(sys.argv) > 1 else 2000
    N = 8192
    t0 = time.time()
    rng = np.random.default_rng(20261208)
    res = dict(N=N, T=T, thr=THR, eps_ref=K.EPS_REF, s_conc=K.S_CONC, partitions=list(K.PARTITION_NAMES))
    # (1) permutation invariance over 120 tables with random laws: exact float equality of log E
    H = honest_laws()
    inv = dict(n=0, max_abs_diff=0.0)
    for i in range(120):
        P = list(H.values())[i % 9] if i % 2 == 0 else skew_product(rng)
        x = rng.choice(256, size=int(rng.choice([512, 2048, 8192])), p=P / P.sum())
        base = K.kfg_table(x)["log_E"]
        for y in (x[::-1], np.sort(x), rng.permutation(x)):
            inv["max_abs_diff"] = max(inv["max_abs_diff"], abs(K.kfg_table(y)["log_E"] - base)); inv["n"] += 1
    res["permutation_invariance"] = inv
    # module (math.lgamma) vs scipy gammaln
    c = tables(H["K-median"], N, 50, rng)
    res["lgamma_vs_scipy_max_abs"] = float(np.abs(K.kfg_log_e(c) - K.kfg_log_e(c, lg=gammaln)).max())
    # (2) nulls
    nulls = {s: P for s, P in H.items()}
    nulls["uniform"] = np.full(256, 1 / 256)
    nulls["skewed_product_1"] = skew_product(rng)
    nulls["skewed_product_2"] = skew_product(rng)
    res["nulls"] = {}
    for name, P in nulls.items():
        le = log_e_v44(tables(P, N, T, rng))
        res["nulls"][name] = dict(alarm_rate=rate(le), logE_max=float(le.max()), logE_median=float(np.median(le)))
    print("nulls done", round(time.time() - t0, 1), flush=True)
    # (3) power: failure laws (map families; rev-1 weak points eps 0.10 .. 0.4725) vs the v4.1 split KF-G
    fails = {"copy_id": lambda u: u, "copy_neg": lambda u: -u, "copy_mul10": lambda u: 10 * u, "map_2_8": lambda u: 2 * u + 8}
    res["power"] = {}
    for base in ("K-median", "K-layered", "K-good"):
        for fname, g in fails.items():
            for eps in (0.1, 0.2, 0.3, 0.3725, 0.45, 0.4725):
                Q = map_law(H[base], g, eps)
                le44 = log_e_v44(tables(Q, N, T, rng))
                d0, d1 = split_tables(Q, N, T, rng)
                le41 = K41.kfg_log_e(d0, d1)
                res["power"][f"{base}|{fname}|{eps}"] = dict(v44=rate(le44), v41=rate(le41),
                                                           v44_logE_median=float(np.median(le44)),
                                                           v41_logE_median=float(np.median(le41)))
    print("power done", round(time.time() - t0, 1), flush=True)
    # (4) sensitivity of the reference smoothing eps and the concentration s (mixture over all 36 partition pairs)
    sens = {}
    probes = {"K-median|copy_id|0.2": map_law(H["K-median"], fails["copy_id"], 0.2),
              "K-median|map_2_8|0.2": map_law(H["K-median"], fails["map_2_8"], 0.2),
              "K-median|copy_mul10|0.3": map_law(H["K-median"], fails["copy_mul10"], 0.3),
              "K-layered|copy_neg|0.2": map_law(H["K-layered"], fails["copy_neg"], 0.2)}
    cnts = {k: tables(Q, N, T, rng) for k, Q in probes.items()}
    nullc = tables(H["K-median"], N, T, rng)
    for e in (0.05, 0.10, 0.15, 0.20):
        for s_ in (4.0, 16.0, 64.0, 256.0):
            cm = K.components(eps=e, s=s_)
            ln = log_e_v44(nullc, cm)
            sens[f"eps={e},s={s_}"] = dict(null_median=float(np.median(ln)), null_max=float(ln.max()),
                                           null_alarm=rate(ln), **{k: rate(log_e_v44(c, cm)) for k, c in cnts.items()})
    res["sensitivity"] = sens
    res["seconds"] = time.time() - t0
    os.makedirs(os.path.join(os.path.dirname(HERE), "out"), exist_ok=True)
    with open(os.path.join(os.path.dirname(HERE), "out", "kfg_eval.json"), "w") as fh:
        json.dump(res, fh, indent=1, sort_keys=True)
    print(json.dumps({k: res[k] for k in ("permutation_invariance", "lgamma_vs_scipy_max_abs")}, indent=1))
    print({k: (v["alarm_rate"], round(v["logE_max"], 1)) for k, v in res["nulls"].items()})
    for k, v in res["power"].items():
        print(k, v["v44"], v["v41"])
    for k, v in sens.items():
        print(k, {a: (round(b, 3) if isinstance(b, float) else b) for a, b in v.items()})


if __name__ == "__main__":
    main()
