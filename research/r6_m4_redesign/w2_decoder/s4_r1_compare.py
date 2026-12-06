"""s4_r1_compare: W2 blind decoder vs R1's decoders on R1's saved gate-level noisy distributions.

Input: ../../r1_qasm_audit/data_noise_P256.npz (96 exact branch-density-matrix distributions of the actual package
QASM, key d* = 7, (m_a, m_b) = (4, 4); assumption-based noise grid) -- read only.
Decoders compared on IDENTICAL multinomial samples (8,192 shots, 2,000 trials per setting):
  R1-ideal : eta = 1 candidate models (R1 'dec_ideal'), tau = 16.118   -> the one that mis-certified in R1
  R1-eta   : eta fitted on the TRUE key's distribution (oracle, non-blind; R1 'dec_eta'), tau = 16.118
  R1-eta x4: same but eta overestimated 4x (what a mis-calibrated plug-in does; cf. R2)
  W2_R     : blind profile GLRT, gap >= max(16.118, 0.001 N) AND robust z_min >= 5.2 (default rule)
  W2_M     : blind profile GLRT, gap >= max(16.118, 0.001 N) (model-based rule)
  W2_M_nofloor: W2_M without the misspecification floor
plus uniform data, larger shot counts (1e5, 1e6, 1e7; 500 trials) and the semi-analytic certificate.
Writes out/s4_r1_compare.json.
"""
import json
import os
import sys
import time
import zlib
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402
import decoder as D  # noqa: E402
import proxies  # noqa: E402,F401  (puts r1 on sys.path)
import r1lib as L  # noqa: E402

NPZ = "/Users/topamini/code/양자연구/research/r1_qasm_audit/data_noise_P256.npz"
Z = np.load(NPZ)
SHOTS = 8192
TRIALS = int(os.environ.get("W2_TRIALS", 2000))
BIG = [100000, 1000000, 10000000]
BIG_TRIALS = 500
P7 = D.ideal_joint(7, 4, 4)
LOGM1 = np.log(D.models(4, 4))


def fixed_eta_decoder(c, eta):
    M = eta * D.models(4, 4) + (1 - eta) / 256.0
    LL = c.reshape(c.shape[0], -1) @ np.log(M).T
    s = np.sort(LL, 1)
    return np.argmax(LL, 1) + 1, s[:, -1] - s[:, -2]


def stats(dh, cert, d=7):
    ok = dh == d
    return dict(p_ml=float(ok.mean()), p_cert=float((ok & cert).mean()), p_false_cert=float((~ok & cert).mean()),
                n_false_cert=int((~ok & cert).sum()))


def analyse(key):
    Q = D.records_to_uv(Z[key], 4, 4) if key != "UNIFORM" else np.full((16, 16), 1 / 256)
    Q = Q / Q.sum()
    rng = np.random.default_rng(zlib.crc32(key.encode()))
    eta_or = L.fit_eta(Q, P7) if key != "UNIFORM" else 0.007
    c = D.sample_counts(Q, SHOTS, TRIALS, rng)
    out = dict(key=key, eta_oracle_R1=eta_or)
    dh, g = fixed_eta_decoder(c, 1.0)
    out["R1_ideal"] = stats(dh, g >= D.TAU)
    dh, g = fixed_eta_decoder(c, max(eta_or, 1e-12))
    out["R1_eta_oracle"] = stats(dh, g >= D.TAU)
    dh, g = fixed_eta_decoder(c, min(1.0, 4 * eta_or))
    out["R1_eta_x4"] = stats(dh, g >= D.TAU)
    res = D.decode_batch(c, 4, 4)
    out["W2_R"] = stats(res["d_hat"], res["certified_R"])
    out["W2_M"] = stats(res["d_hat"], res["certified_M"])
    out["W2_M_nofloor"] = stats(res["d_hat"], res["gap"] >= D.TAU)
    out["W2_eta_hat_median"] = float(np.median(res["eta"][np.arange(TRIALS), res["d_hat"] - 1]))
    if key != "UNIFORM":
        pr = D.projection(Q, 4, 4)
        out["projection"] = dict(eta_star=pr["eta_star"][7], limit_decision=pr["limit_decision"],
                                 margin_per_shot=pr["margin_per_shot"], runner_up=pr["runner_up"])
        out["certificate_R"] = D.misspec_certificate(Q, 7, 4, 4, rule="R")
        out["certificate_M"] = D.misspec_certificate(Q, 7, 4, 4, rule="M")
        out["certificate_M_nofloor"] = D.misspec_certificate(Q, 7, 4, 4, g_min=0.0, rule="M")
        out["n90_clt_M_nofloor"] = D.n90_clt(Q, 7, 4, 4, g_min=0.0, rule="M")["n90_clt"]
        out["n90_clt_R"] = D.n90_clt(Q, 7, 4, 4, rule="R")["n90_clt"]
    big = {}
    for N in BIG:
        cb = D.sample_counts(Q, N, BIG_TRIALS, rng)
        rb = D.decode_batch(cb, 4, 4)
        dh, g = fixed_eta_decoder(cb, 1.0)
        dh4, g4 = fixed_eta_decoder(cb, min(1.0, 4 * eta_or))
        big[str(N)] = dict(W2_R=stats(rb["d_hat"], rb["certified_R"]), W2_M=stats(rb["d_hat"], rb["certified_M"]),
                           W2_M_nofloor=stats(rb["d_hat"], rb["gap"] >= D.TAU),
                           R1_ideal=stats(dh, g >= D.TAU), R1_eta_x4=stats(dh4, g4 >= D.TAU))
    out["big"] = big
    return out


if __name__ == "__main__":
    t0 = time.time()
    keys = sorted(Z.files) + ["UNIFORM"]
    with Pool(int(os.environ.get("W2_WORKERS", 6))) as pool:
        rows = pool.map(analyse, keys, chunksize=1)
    real = [r for r in rows if r["key"] != "UNIFORM"]
    summ = {}
    for dec in ("R1_ideal", "R1_eta_oracle", "R1_eta_x4", "W2_R", "W2_M", "W2_M_nofloor"):
        fc = [r[dec]["p_false_cert"] for r in real]
        pc = [r[dec]["p_cert"] for r in real]
        pm = [r[dec]["p_ml"] for r in real]
        summ[dec] = dict(false_cert_min=min(fc), false_cert_max=max(fc), total_false_cert=sum(r[dec]["n_false_cert"] for r in real),
                         p_cert_max=max(pc), p_ml_min=min(pm), p_ml_max=max(pm),
                         uniform=[r for r in rows if r["key"] == "UNIFORM"][0][dec])
    bigs = {}
    for N in BIG:
        bigs[str(N)] = {dec: dict(total_false_cert=sum(r["big"][str(N)][dec]["n_false_cert"] for r in real),
                                  max_false_rate=max(r["big"][str(N)][dec]["p_false_cert"] for r in real),
                                  max_p_cert=max(r["big"][str(N)][dec]["p_cert"] for r in real))
                        for dec in ("W2_R", "W2_M", "W2_M_nofloor", "R1_ideal", "R1_eta_x4")}
    summ["big_N"] = bigs
    summ["limit_decision_wrong"] = sum(r["projection"]["limit_decision"] != 7 for r in real)
    summ["max_margin_per_shot"] = max(r["projection"]["margin_per_shot"] for r in real)
    for c in ("certificate_R", "certificate_M", "certificate_M_nofloor"):
        summ[c + "_max"] = max(r[c]["p_false_cert_max"] for r in real)
    summ["n90_clt_M_nofloor_min"] = min(r["n90_clt_M_nofloor"] for r in real)
    summ["n90_clt_R_min"] = min(r["n90_clt_R"] for r in real)
    print(json.dumps(summ, indent=1, default=float))
    json.dump(dict(source=NPZ, shots=SHOTS, trials=TRIALS, big_trials=BIG_TRIALS, rows=rows, summary=summ,
                   seconds=time.time() - t0), open(os.path.join(HERE, "out", "s4_r1_compare.json"), "w"), indent=1, default=float)
    print(f"done {time.time() - t0:.0f}s")
