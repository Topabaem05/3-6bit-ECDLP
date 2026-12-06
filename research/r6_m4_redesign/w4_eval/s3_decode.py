"""s3_decode.py -- W2 blind decoder (DEFAULT rule R) on every noisy distribution from s2 (configs != (2,2)):
Monte-Carlo P(ML), P(cert), P(false cert) at N in {1024, 2048, 4096, 8192} (2,000 trials each) and N90 by
log-bisection (2,000 trials per point, >= the 1,000 required).  Data are sampled from the simulated distribution of the
true key's circuit; the decoder sees counts, r = 11 and (m_a, m_b) only.
Output: out/s3_decode.json
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s3_decode.py [workers]
"""
import hashlib
import os
import sys
import time
from multiprocessing import Pool

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
import w4lib as W  # noqa: E402

OUT = os.path.join(W.HERE, "out")
NGRID = [1024, 2048, 4096, 8192]
TRIALS = 2000
_Z = None


def seed_of(s):
    return int(hashlib.sha256(s.encode()).hexdigest()[:12], 16)


def job(key):
    global _Z
    if _Z is None:
        _Z = np.load(os.path.join(OUT, "s2_noise.npz"))
    pol, lay, cfg, d, st = key.split("|")
    ma, mb = map(int, cfg.split(","))
    d = int(d)
    Q = _Z[key]
    rng = np.random.default_rng(seed_of(key))
    r = dict(key=key, policy=pol, layout=lay, ma=ma, mb=mb, d=d, setting=st)
    r["n90_clt"] = float(W.D.n90_clt(Q, d, ma, mb)["n90_clt"])
    n = W.D.n90(Q, d, ma, mb, trials=TRIALS, rng=rng, n_max=2e7)
    r["n90"] = n["n90"]
    r["n90_history"] = n["history"]
    r["grid"] = {}
    for N in NGRID:
        e = W.D.evaluate(Q, d, ma, mb, N, trials=TRIALS, rng=rng)
        r["grid"][N] = dict(p_ml=e["p_ml"], p_cert=e["p_cert"], p_false_cert=e["p_false_cert"],
                            n_false_cert=e["n_false_cert"], p_cert_M=e["p_cert_M"], p_false_cert_M=e["p_false_cert_M"])
    return r


if __name__ == "__main__":
    nw = int(sys.argv[1]) if len(sys.argv) > 1 else 12
    t0 = time.time()
    keys = [k for k in np.load(os.path.join(OUT, "s2_noise.npz")).files if "|2,2|" not in k]
    keys.sort()
    rows = []
    with Pool(nw) as pool:
        for i, r in enumerate(pool.imap_unordered(job, keys, chunksize=4)):
            rows.append(r)
            if i % 200 == 0:
                print(i, len(keys), round(time.time() - t0, 1), flush=True)
    W.dumpj(dict(rows=rows, trials=TRIALS, ngrid=NGRID, rule=W.D.RULE, sec=time.time() - t0), os.path.join(OUT, "s3_decode.json"))
    print("done", len(rows), time.time() - t0)
