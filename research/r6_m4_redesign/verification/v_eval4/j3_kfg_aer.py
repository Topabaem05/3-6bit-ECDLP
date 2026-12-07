"""J3 (judge V-eval4): H7 carry-over for the one v4.1 element that consumes a circuit law: KF-G on the KF table.

H7 (rev 1) re-simulated the delivered KF with a non-dmsim path (qiskit-aer, V-eval3 own circuit, 10^6 shots per setting).
v4.1 adds KF-G, which reads the KF table.  This check runs the PINNED KF-G module (sha256 checked, compiled from the
hashed bytes) on tables drawn from
  (a) the Aer empirical KF law of V-eval3 (verification/v_eval3/out/e8_aer_counts.npz, 3 settings), and
  (b) V-eval3's own exact density-matrix KF law (verification/v_eval3/out/e3_laws.npz, same 3 settings),
with i.i.d. rows (D0 = 2,048 rows, D1 = 6,144 rows, the registered split of N_T = 8,192).
The Aer empirical law is MORE dependent than the true law (plug-in sampling bias), so (a) is conservative.
Output: alarm counts, max log E, mutual information.  KF only: no target, no file ID, no key.
"""
import hashlib
import json
import math
import os
import sys
import time
import types

import numpy as np

ROOT = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
REG = os.path.join(ROOT, "w13_campaign_v4_1/campaign_v4_1.json")
AER = os.path.join(ROOT, "verification/v_eval3/out/e8_aer_counts.npz")
DM = os.path.join(ROOT, "verification/v_eval3/out/e3_laws.npz")
OUT = os.path.join(ROOT, "verification/v_eval4/out/j3_kfg_aer.json")
SETTINGS = ["K-median", "K-layered", "K-median-x1.5"]
T = 100_000
CHUNK = 10_000
SEED = 20261207_4


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def load_pinned_kfg(reg):
    path = os.path.join(ROOT, reg["kf_g"]["module_file"])
    raw = open(path, "rb").read()
    h = hashlib.sha256(raw).hexdigest()
    if h != reg["kf_g"]["module_sha256"] or h != reg["pins"]["w13_campaign_v4_1/protocol/kfg_v41.py"]:
        raise SystemExit("kfg_v41.py is not the pinned file")
    mod = types.ModuleType("kfg_v41_pinned")
    exec(compile(raw, path, "exec"), mod.__dict__)
    return mod, h


def mi(p):
    p = np.asarray(p, float).reshape(16, 16)
    p = p / p.sum()
    a, b = p.sum(1), p.sum(0)
    m = p > 0
    return float((p[m] * (np.log(p[m]) - np.log(np.outer(a, b)[m]))).sum())


def run(kfg, p, rng):
    p = np.asarray(p, float).ravel()
    p = np.clip(p, 0, None)
    p = p / p.sum()
    n0, n1 = 2048, 6144
    alarms, mx, s, s2 = 0, -np.inf, 0.0, 0.0
    for _ in range(T // CHUNK):
        d0 = rng.multinomial(n0, p, size=CHUNK).astype(float)
        d1 = rng.multinomial(n1, p, size=CHUNK).astype(float)
        le = kfg.kfg_log_e(d0, d1)
        alarms += int((le >= kfg.threshold()).sum())
        mx = max(mx, float(le.max()))
        s += float(le.sum())
        s2 += float((le ** 2).sum())
    mean = s / T
    return dict(tables=T, alarms=alarms, max_logE=mx, mean_logE=mean,
                sd_logE=math.sqrt(max(s2 / T - mean ** 2, 0.0)))


def wilson_upper(k, n, z=1.959963984540054):
    ph = k / n
    den = 1 + z * z / n
    c = ph + z * z / (2 * n)
    r = z * math.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n))
    return (c + r) / den


def main():
    t0 = time.time()
    reg_sha0 = sha(REG)
    reg = json.load(open(REG))
    kfg, kh = load_pinned_kfg(reg)
    aer, dm = np.load(AER), np.load(DM)
    rng = np.random.default_rng(SEED)
    res = {"time_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "registration_sha256": reg_sha0,
           "kfg_module_sha256": kh, "inputs_sha256": {"e8_aer_counts.npz": sha(AER), "e3_laws.npz": sha(DM)},
           "threshold_logE": kfg.threshold(), "rows": {"D0": 2048, "D1": 6144}, "seed": SEED, "settings": {}}
    tot_a, tot_n = 0, 0
    for s in SETTINGS:
        c = aer["kf|" + s].astype(float)
        p_aer = c / c.sum()
        p_dm = dm["kf|" + s]
        tvd = 0.5 * float(np.abs(p_aer - p_dm).sum())
        ra = run(kfg, p_aer, rng)
        rd = run(kfg, p_dm, rng)
        tot_a += ra["alarms"] + rd["alarms"]
        tot_n += ra["tables"] + rd["tables"]
        res["settings"][s] = {"aer_shots": int(c.sum()), "tvd_aer_vs_dm": tvd, "mi_aer_empirical": mi(p_aer),
                              "mi_dm_exact": mi(p_dm), "mi_plugin_bias_expected": 225 / (2 * c.sum()),
                              "aer": ra, "dm": rd}
        print(s, json.dumps(res["settings"][s]))
    res["total"] = {"tables": tot_n, "alarms": tot_a, "wilson95_upper_per_table": wilson_upper(tot_a, tot_n)}
    res["registration_sha256_end"] = sha(REG)
    res["seconds"] = time.time() - t0
    json.dump(res, open(OUT, "w"), indent=1)
    print(json.dumps(res["total"]), res["seconds"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
