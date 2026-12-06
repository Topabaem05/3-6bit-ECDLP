"""v9_compare.py -- MILESTONE G: compare the qiskit-aer re-simulation (v3_aer.py, NOT dmsim) with W4.

Per Aer job (density_matrix, 120,000 shots, K-median):
  * TVD(Aer empirical, W4 dmsim exact) against the multinomial null (300 draws of the same size from the W4 exact law)
    and a G-test p-value (cells with expected count >= 5);
  * eta: (i) W4's diagnostic eta_uniform (fit eta P_d + (1-eta) U, own ML fit), (ii) W2 projection eta_star of the true key;
    both on the Aer empirical law vs on the W4 exact law; the sampling spread of each from 50 multinomial resamples;
  * P(certified correct), rule R, at N = 1,024 / 1,369 / 2,048 / 4,096 (4,000 trials, common random numbers) on the
    Aer empirical law vs (a) the W4 exact law (same seeds) and (b) W4's reported grid values; plus the spread of the same
    difference when the 'Aer' law is replaced by a multinomial resample of the W4 law (what finite Aer shots alone do);
  * N90 of the Aer empirical law (W2 n90, 2,000 trials).
Statevector-trajectory chunks (SV_T01_*.npz, 1.4 M shots in shot order): P(certified correct) from DISJOINT consecutive
  tables of the Aer data itself (no resampling), N = 1,024 / 1,369 / 2,048 / 4,096, with Wilson intervals.
Extra: the pessimistic measurement-relaxation variant (v2, own simulator) for the primary design.
Output: out/v9_compare.json
Run: /Users/topamini/code/양자연구/.venv/bin/python -I v9_compare.py [workers]
"""
import glob
import json
import os
import sys
import time
from multiprocessing import Pool

os.environ.setdefault("OMP_NUM_THREADS", "1")
import numpy as np  # noqa: E402
from scipy.optimize import minimize_scalar  # noqa: E402
from scipy.stats import chi2  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
R6 = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(R6, "w2_decoder"))
import vlib as V  # noqa: E402
import decoder as D  # noqa: E402

sealed = json.load(open(os.path.join(R6, "w5_campaign/referee_sealed/sealed_manifest.json")))
W4N = np.load(os.path.join(R6, "w4_eval/out/s2_noise.npz"))
W4D = json.load(open(os.path.join(R6, "w4_eval/out/s3_decode.json")))
W4S = json.load(open(os.path.join(R6, "w4_eval/out/s2_noise.json")))
EX = np.load(os.path.join(HERE, "out", "v2_exact.npz"))
NS = (1024, 1369, 2048, 4096)
TR = 4000


def w4_grid(pol, d):
    for r in W4D["rows"]:
        if (r["policy"], r["layout"], r["ma"], r["mb"], r["d"], r["setting"]) == (pol, "T5", 4, 4, d, "K-median"):
            return r
    return None


def w4_eta_uniform(pol, d):
    for r in W4S["rows"]:
        if (r["policy"], r["layout"], r["ma"], r["mb"], r["d"], r["setting"]) == (pol, "T5", 4, 4, d, "K-median"):
            return r["eta_uniform"]
    return None


def eta_uniform(Q, d):
    q = np.asarray(Q, float).ravel()
    q = q / q.sum()
    p = V.fejer_joint(d, 4, 4).ravel()

    def f(e):
        m = e * p + (1 - e) / 256
        return -float((q * np.log(m)).sum())
    return float(minimize_scalar(f, bounds=(0, 1), method="bounded", options=dict(xatol=1e-10)).x)


def job_info(fn):
    b = os.path.basename(fn)[:-4]
    kind, rest = b.split("_", 1)
    rest = rest.split("_r")[0]  # replicate runs: <job>_r<n>
    if kind in ("P", "K"):
        d = sealed["files"][f"primary_m44/{rest}"]["key"]
        return "H-direct", d
    if kind == "LM":
        return "L-merged", int(rest)
    if kind == "LD":
        return "L-direct", int(rest)
    return None, None


def compare(fn):
    t0 = time.time()
    z = np.load(fn)
    pol, d = job_info(fn)
    p = z["p256"]
    S = int(p.sum())
    Paer = V.rec_to_uv(p, 4, 4, tol=0.5) / S
    Pw4 = W4N[f"{pol}|T5|4,4|{d}|K-median"]
    Pw4 = Pw4 / Pw4.sum()
    rng = np.random.default_rng(d * 7 + len(pol))
    tv = V.tvd(Paer, Pw4)
    null = [V.tvd(rng.multinomial(S, Pw4.ravel()) / S, Pw4.ravel()) for _ in range(300)]
    e = S * Pw4.ravel()
    o = Paer.ravel() * S
    m = e >= 5
    G = 2 * float((o[m & (o > 0)] * np.log(o[m & (o > 0)] / e[m & (o > 0)])).sum() - (o[m] - e[m]).sum())
    gp = float(chi2.sf(G, int(m.sum()) - 1))
    # eta
    eu_aer, eu_w4 = eta_uniform(Paer, d), eta_uniform(Pw4, d)
    es_aer = D.projection(Paer, 4, 4)["eta_star"][d]
    es_w4 = D.projection(Pw4, 4, 4)["eta_star"][d]
    rs = [rng.multinomial(S, Pw4.ravel()).reshape(16, 16) / S for _ in range(50)]
    eu_sd = float(np.std([eta_uniform(x, d) for x in rs]))
    es_sd = float(np.std([D.projection(x, 4, 4)["eta_star"][d] for x in rs]))
    # P(cert)
    pc = {}
    for N in NS:
        a = D.evaluate(Paer, d, 4, 4, N, trials=TR, rng=np.random.default_rng(N))["p_cert"]
        w = D.evaluate(Pw4, d, 4, 4, N, trials=TR, rng=np.random.default_rng(N))["p_cert"]
        # spread from finite Aer shots alone: replace the Aer law by multinomial resamples of the W4 law
        spread = [D.evaluate(rs[j], d, 4, 4, N, trials=TR, rng=np.random.default_rng(N))["p_cert"] - w for j in range(5)]
        g = w4_grid(pol, d)
        rep = g["grid"].get(str(N), {}).get("p_cert") if g else None
        pc[str(N)] = dict(p_cert_aer=a, p_cert_w4_exact=w, diff=a - w, w4_reported=rep,
                          diff_vs_reported=(a - rep) if rep is not None else None,
                          finite_shot_spread_maxabs=float(np.max(np.abs(spread))))
    n90a = D.n90(Paer, d, 4, 4, trials=2000, rng=np.random.default_rng(99))["n90"]
    g = w4_grid(pol, d)
    return dict(job=os.path.basename(fn), method=str(z["method"]), shots=S, design=f"{pol}|T5|4,4", d=d,
                sha256=str(z["sha256"]), aer_seconds=float(z["seconds"]),
                tvd_aer_w4=tv, tvd_null_mean=float(np.mean(null)), tvd_null_q95=float(np.quantile(null, 0.95)),
                tvd_null_q99=float(np.quantile(null, 0.99)), gtest_p=gp,
                eta_uniform=dict(aer=eu_aer, w4_exact=eu_w4, w4_reported=w4_eta_uniform(pol, d), sampling_sd=eu_sd),
                eta_star=dict(aer=es_aer, w4_exact=es_w4, sampling_sd=es_sd),
                p_cert=pc, n90_aer=n90a, n90_w4_reported=g["n90"] if g else None, seconds=time.time() - t0)


def sv_direct(pattern="SV_T01_*.npz", pol="H-direct", d=None, Ns=NS):
    fs = sorted(glob.glob(os.path.join(HERE, "out", "aer", pattern)))
    if not fs:
        return None
    recs = np.concatenate([np.load(f)["recs"] for f in fs]).astype(np.int64)
    if d is None:
        d = sealed["files"]["primary_m44/T01"]["key"]
    u, v = recs & 15, recs >> 4
    cells = u * 16 + v
    out = dict(shots=int(len(recs)), design=pol, d=d, files=[os.path.basename(f) for f in fs])
    g = w4_grid(pol, d)
    Pw4 = W4N[f"{pol}|T5|4,4|{d}|K-median"]
    for N in Ns:
        T = len(cells) // N
        tabs = np.stack([np.bincount(cells[i * N:(i + 1) * N], minlength=256).reshape(16, 16) for i in range(T)])
        r = D.decode_batch(tabs, 4, 4)
        k = int((r["certified_R"] & (r["d_hat"] == d)).sum())
        f = int((r["certified_R"] & (r["d_hat"] != d)).sum())
        ref = D.evaluate(Pw4, d, 4, 4, N, trials=TR, rng=np.random.default_rng(N + 1))["p_cert"]
        lo = 1 - D.wilson_upper(T - k, T)
        out[str(N)] = dict(tables=T, p_cert_direct=k / T, wilson95=[lo, D.wilson_upper(k, T)], false_cert=f,
                           p_cert_w4_exact=ref, w4_reported=g["grid"].get(str(N), {}).get("p_cert") if g else None,
                           diff=k / T - ref)
    pa = np.bincount(cells, minlength=256).reshape(16, 16) / len(cells)
    out["tvd_vs_w4"] = V.tvd(pa, Pw4)
    out["eta_uniform_aer"] = eta_uniform(pa, d)
    out["eta_uniform_w4_exact"] = eta_uniform(Pw4, d)
    out["eta_star_aer"] = D.projection(pa, 4, 4)["eta_star"][d]
    out["eta_star_w4_exact"] = D.projection(Pw4, 4, 4)["eta_star"][d]
    rng0 = np.random.default_rng(11)
    out["eta_uniform_sampling_sd"] = float(np.std([eta_uniform(rng0.multinomial(len(cells), Pw4.ravel() / Pw4.sum()).reshape(16, 16), d)
                                                   for _ in range(30)]))
    rng = np.random.default_rng(5)
    out["tvd_null_q95"] = float(np.quantile([V.tvd(rng.multinomial(len(cells), Pw4.ravel()) / len(cells), Pw4.ravel())
                                             for _ in range(100)], 0.95))
    return out


def aer_crosskey():
    """False certification on the Aer (non-dmsim) laws: data of key j certifying any key != j (rule R)."""
    out = {}
    tot = 0
    fc = 0
    for fn in sorted(glob.glob(os.path.join(HERE, "out", "aer", "P_*.npz"))):
        pol, d = job_info(fn)
        z = np.load(fn)
        Paer = V.rec_to_uv(z["p256"], 4, 4, tol=0.5)
        for N, T in ((2048, 10000), (4096, 10000)):
            e = D.evaluate(Paer, d, 4, 4, N, trials=T, rng=np.random.default_rng(N + d))
            out[f"{d}|{N}"] = dict(p_cert=e["p_cert"], n_false=e["n_false_cert"])
            tot += T
            fc += e["n_false_cert"]
    return dict(rows=out, trials=tot, false=fc, wilson95=D.wilson_upper(fc, tot))


def kat_logic():
    """W5 KAT verdicts when the KAT data come from the k^-1 law (what a G<->Q / ca<->cb swap produces), 4,096 shots."""
    out = {}
    for kid in ("K01", "K02"):
        k = sealed["kats"][kid]["k"]
        kinv = sealed["kats"][kid]["k_inverse"]
        rng = np.random.default_rng(k)
        for src, dd in (("own law k", k), ("swapped law k^-1", kinv)):
            Q = EX[f"H-direct|T5|4,4|{dd}|K-median"]
            c = rng.multinomial(4096, (Q / Q.sum()).ravel(), size=2000).reshape(2000, 16, 16)
            r = D.decode_batch(c, 4, 4)
            cert = r["certified_R"]
            verdict = np.where(cert & (r["d_hat"] == k), "PASS", np.where(cert & (r["d_hat"] == kinv), "SWAP_ALARM",
                               np.where(cert, "PIPELINE_ERROR", "NOT_CERTIFIED")))
            out[f"{kid}(k={k})|{src}"] = {v: int((verdict == v).sum()) for v in np.unique(verdict)}
    return out


def measrelax():
    rows = {}
    for d in range(1, 11):
        Q0 = EX[f"H-direct|T5|4,4|{d}|K-median"]
        Q1 = EX[f"H-direct|T5|4,4|{d}|K-median-measrelax"]
        rows[d] = dict(tvd=V.tvd(Q0, Q1), eta_star=D.projection(Q1, 4, 4)["eta_star"][d],
                       p_cert_2048=D.evaluate(Q1, d, 4, 4, 2048, trials=TR, rng=np.random.default_rng(3))["p_cert"],
                       p_cert_1369=D.evaluate(Q1, d, 4, 4, 1369, trials=TR, rng=np.random.default_rng(3))["p_cert"])
    return rows


if __name__ == "__main__":
    W = int(sys.argv[1]) if len(sys.argv) > 1 else 4
    t0 = time.time()
    fs = sorted(f for f in glob.glob(os.path.join(HERE, "out", "aer", "*.npz")) if not os.path.basename(f).startswith("SV_"))
    with Pool(W) as pool:
        rows = pool.map(compare, fs)
    for r in rows:
        print(r["job"], r["d"], f"tvd {r['tvd_aer_w4']:.4f} (q95 {r['tvd_null_q95']:.4f}) G p {r['gtest_p']:.3f}",
              f"eta_u {r['eta_uniform']['aer']:.4f}/{r['eta_uniform']['w4_exact']:.4f}",
              {N: round(v['diff'], 4) for N, v in r['p_cert'].items()}, r["n90_aer"], r["n90_w4_reported"], flush=True)
    sv = sv_direct()
    svld = sv_direct("SVLD_4_*.npz", "L-direct", 4, (2048, 4096, 8192))
    print("SVLD", json.dumps(svld, indent=1) if svld else None, flush=True)
    print("SV", json.dumps(sv, indent=1) if sv else None, flush=True)
    mr = measrelax()
    xk = aer_crosskey()
    kl = kat_logic()
    print("aer cross-key", xk["trials"], xk["false"], "kat", kl, flush=True)
    hd = [r for r in rows if r["design"].startswith("H-direct")]
    other = [r for r in rows if not r["design"].startswith("H-direct")]
    summ = dict(
        n_jobs=len(rows),
        max_abs_dp_vs_w4_exact=max(abs(v["diff"]) for r in rows for v in r["p_cert"].values()),
        max_abs_dp_vs_w4_reported=max(abs(v["diff_vs_reported"]) for r in rows for v in r["p_cert"].values()
                                      if v["diff_vs_reported"] is not None),
        max_abs_deta_uniform=max(abs(r["eta_uniform"]["aer"] - r["eta_uniform"]["w4_exact"]) for r in rows),
        max_abs_deta_star=max(abs(r["eta_star"]["aer"] - r["eta_star"]["w4_exact"]) for r in rows),
        n_tvd_above_q99=sum(r["tvd_aer_w4"] > r["tvd_null_q99"] for r in rows),
        min_gtest_p=min(r["gtest_p"] for r in rows),
        hdirect_min_p_cert_2048_aer=min(r["p_cert"]["2048"]["p_cert_aer"] for r in hd) if hd else None,
        hdirect_worst_n90_aer=max(r["n90_aer"] for r in hd) if hd else None,
        aer_crosskey_false=f"{xk['false']}/{xk['trials']}",
        sv_direct_max_abs_diff=max(abs(sv[str(N)]["diff"]) for N in NS) if sv else None,
        G_pass=all(abs(v["diff"]) <= 0.05 for r in hd for v in r["p_cert"].values()) and
        (sv is None or all(abs(sv[str(N)]["diff"]) <= 0.05 for N in NS)),
        hdirect_max_abs_dp=max(abs(v["diff"]) for r in hd for v in r["p_cert"].values()),
        hdirect_max_abs_dp_reported=max(abs(v["diff_vs_reported"]) for r in hd for v in r["p_cert"].values()
                                        if v["diff_vs_reported"] is not None),
        hdirect_max_abs_deta_uniform=max(abs(r["eta_uniform"]["aer"] - r["eta_uniform"]["w4_exact"]) for r in hd),
        other_designs={r["job"]: dict(deta_uniform=r["eta_uniform"]["aer"] - r["eta_uniform"]["w4_exact"],
                                      eta_sd=r["eta_uniform"]["sampling_sd"],
                                      dp={N: v["diff"] for N, v in r["p_cert"].items()}, n90=(r["n90_aer"], r["n90_w4_reported"]))
                       for r in other},
        seconds=time.time() - t0)
    json.dump(dict(summary=summ, rows=rows, sv_direct=sv, sv_direct_ld4=svld, measrelax_variant=mr, aer_crosskey=xk, kat_logic=kl),
              open(os.path.join(HERE, "out", "v9_compare.json"), "w"), indent=1, default=float)
    print(json.dumps(summ, indent=1))
    print("measrelax", {d: (round(v["tvd"], 4), round(v["eta_star"], 4), v["p_cert_1369"], v["p_cert_2048"]) for d, v in mr.items()})
