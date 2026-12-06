"""s5_hdirect.py -- ALTERNATIVE PLAN (reported, NOT the milestone design): H-direct / T5 / (4,4), W5's delivered files
(w5_campaign/qasm/primary_m44, a-stages = SPEC 8 R-variant), certified with the SAME frozen rule S using its
pre-registered H-direct visibilities (prereg_rule_s.json "designs" -> "H-direct/T5/(4,4)").

Laws: W5 out/s2_dists.npz 'primary_m44|<d>|<scenario>' (exact dmsim of W5's final files; referee-side, keyed by d) and,
for K-mcm3 (not in W5), W4 out/s2_noise.npz 'H-direct|T5|4,4|<d>|K-mcm3' (W5: the final files' ops == W4 ops).
Fixed N per target (no eta_hat -> N table exists for H-direct; W6a built one for L-direct only): N in {2,048, 3,072,
4,096, 8,192}, 2,000 trials per key and scenario.  Class-(ii) margins of every law.  Budget of the analogous plan
(probes + Job A with the H-direct KATs and CALA/CALB + one Job B at fixed N_H), R5 model, same four variants
(durations: W5 K-median ASAP 41.9-42.7 us; pessimistic 86.2 us = W4 s7 K-slow 'both').
Output: out/s5_hdirect.json
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s5_hdirect.py [workers]
"""
import json
import os
import sys
import time
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402
import w7lib as L  # noqa: E402

S, D = L.S, L.D
DESIGN_H = "H-direct/T5/(4,4)"
SCEN = ["K-median", "K-layered", "K-good", "K-slow", "K-mcm3", "K-mcm5", "K-median-x1.5", "K-median-x2", "K-median-x2.5"]
NS = [2048, 3072, 4096, 8192]
T = 2000


def law(d, sc):
    if sc == "K-mcm3":
        z = np.load(os.path.join(L.W4, "out", "s2_noise.npz"))
        Q = z[f"H-direct|T5|4,4|{d}|K-mcm3"]
    else:
        z = np.load(os.path.join(L.W5, "out", "s2_dists.npz"))
        Q = z[f"primary_m44|{d}|{sc}"]
    Q = np.asarray(Q, float).ravel()
    return Q / Q.sum()


def job(args):
    sc, N = args
    rs = S.RuleS(L.PREREG_PATH, 4, 4, design=DESIGN_H)
    rng = np.random.default_rng(L.seed_of(f"s5h|{sc}|{N}"))
    ok = np.ones(T, bool)
    pk, false = {}, 0
    for d in range(1, 11):
        full, d0, d1 = S.sample_split(law(d, sc), N, T, rng, rs.split_num, rs.split_den)
        r = rs.decide_batch(full, d0, d1, return_pairs=False)
        g = r["cert_key"] == d
        pk[str(d)] = float(g.mean())
        ok &= g
        false += int(((r["cert_key"] > 0) & (r["cert_key"] != d)).sum())
    out = dict(scenario=sc, N=N, trials=T, p_all10=float(ok.mean()), min_p_key=min(pk.values()), p_by_key=pk, false_cert=false)
    print(f"H {sc:14s} N {N:5d} all10 {out['p_all10']:.4f} min {out['min_p_key']:.4f} false {false}", flush=True)
    return out


def main():
    nw = int(sys.argv[1]) if len(sys.argv) > 1 else 12
    t0 = time.time()
    if L.sha256_file(L.PREREG_PATH) != L.PREREG_SHA256:
        raise RuntimeError("prereg changed")
    rs = S.RuleS(L.PREREG_PATH, 4, 4, design=DESIGN_H)
    margins = {}
    for sc in SCEN:
        m = [(rs.margins(law(d, sc), d)[0], d) for d in range(1, 11)]
        margins[sc] = dict(min=min(m)[0], at_key=min(m)[1], all_class_ii=all(x > 0 for x, _ in m))
    with Pool(nw) as pool:
        rows = pool.map(job, [(sc, N) for sc in SCEN for N in NS], chunksize=1)
    # budget of the analogous fixed-N plan (H-direct durations; W5 s2_noise_shots.json K-median ASAP)
    s2 = json.load(open(os.path.join(L.W5, "out", "s2_noise_shots.json")))
    durH = max(r["duration_us"] for r in s2["rows"] if r["set"] == "primary_m44" and r["scenario"] == "K-median") * 1e-6
    durP = 86.2e-6
    db, dp = L.durations()
    ids_t = [f"T{i:02d}" for i in range(1, 11)]
    ids_k = ["K01", "K02"]
    dB = {**{c: durH for c in ids_t + ids_k}, **{c: db[c] for c in L.CAL_IDS}}
    dP = {**{c: durP for c in ids_t + ids_k}, **{c: dp[c] for c in L.CAL_IDS}}
    budget = {}
    for N in (2048, 4096, 8192):
        jobs = L.jobs_for_path(N, False, targets=ids_t, kats=ids_k)
        jobs = [dict(j, pubs=[(c, (4096 if (j["name"].startswith("A ") and c in ids_k) else s)) for c, s in j["pubs"]])
                for j in jobs]                                        # Job A: KATs x 4,096 (W5 N_A)
        budget[str(N)] = dict(shots=L.n_shots(jobs),
                              base_one=L.path_cost(jobs, L.BASE, False, dB, dP), base_per_pub=L.path_cost(jobs, L.BASE, True, dB, dP),
                              pess_one=L.path_cost(jobs, L.PESS, False, dB, dP), pess_per_pub=L.path_cost(jobs, L.PESS, True, dB, dP))
    out = dict(design=DESIGN_H, status="alternative plan, reported only (MILESTONE decision: L-direct is the judged design)",
               prereg_sha256=L.sha256_file(L.PREREG_PATH), class_ii_margins=margins, rows=rows,
               false_cert_total=sum(r["false_cert"] for r in rows), tables_total=sum(T * 10 for _ in rows),
               budget_fixed_N=budget, durations_us=dict(base=durH * 1e6, pess=durP * 1e6), sec=time.time() - t0)
    L.dumpj(out, os.path.join(L.OUT, "s5_hdirect.json"))
    print("margins", {k: round(v["min"], 4) for k, v in margins.items()})
    print("budget", budget)
    print("false total", out["false_cert_total"], "of", out["tables_total"], "sec", round(out["sec"], 1))


if __name__ == "__main__":
    main()
