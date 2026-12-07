"""e8_h7_aer.py -- V-eval3 H7: independent re-simulation with OWN Aer circuits (v3aer.py, ancilla readout) vs the own
exact density-matrix laws (e3_laws.npz; these equal dmsim to 1e-15, so this compares Aer with the registered model).
Phase 1: Aer counts, SHOTS per circuit, for all 13 delivered circuits under K-median, K-layered, K-median-x1.5.
Phase 2: (a) TVD vs exact law against the multinomial 99 % quantile, (b) eta (own KL projection onto
         eta P_d + (1 - eta) (product of the law's marginals)), (c) P(certify true key) with own rule S v3 at the
         N grid, common random numbers, M tables per point; steep region = exact-law P in [0.2, 0.9]; N = 8,192.
         KF: alarm rate (certification or independence reject) at N = 8,192 and mutual information.
Outputs are keyed by role/key (never by file ID).
Usage: python -I e8_h7_aer.py n_workers shots M
"""
import os
import sys
import time
from multiprocessing import Pool

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import v3lib as L
import v3aer as VA

SETS = ["K-median", "K-layered", "K-median-x1.5"]
NGRID = [256, 384, 512, 768, 1024, 1536, 2048, 3072, 4096, 6144, 8192]
_RULE = None


def labels_in_memory():
    man = L.loadj(os.path.join(L.W8, "qasm", "manifest.json"))
    out = []
    for c in man["circuits"]:
        ops = L.qasm_ops(open(os.path.join(L.W8, c["file"])).read())
        if c["role"] == "kf":
            out.append(("kf", c["file"]))
            continue
        P0 = L.sv_law(ops)
        d = int(np.argmin([L.tvd(P0, L.IDEAL[k]) for k in L.KEYS])) + 1
        out.append((f"{c['role']}_k{d}", c["file"]))
    return out


def aer_job(arg):
    lab, f, s, shots = arg
    ops = L.qasm_ops(open(os.path.join(L.W8, f)).read())
    qc = VA.build(ops, L.SETTINGS[s])
    t = time.time()
    C = VA.run_counts(qc, shots, L.seed_of(f"aer|{lab}|{s}") % (2 ** 31))
    return lab, s, C, time.time() - t


def eta_proj(P, d):
    P = np.asarray(P, float)
    P = P / P.sum()
    B = np.outer(P.sum(1), P.sum(0))
    I = L.IDEAL[d]
    m = P > 0
    lo, hi = 0.0, 1.0

    def g(e):
        return float((P[m] * (I[m] - B[m]) / (e * I[m] + (1 - e) * B[m])).sum())
    if g(0.0) <= 0:
        return 0.0
    if g(1.0) >= 0:
        return 1.0
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        if g(mid) > 0:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def metric_job(arg):
    global _RULE
    lab, s, C, M = arg
    if _RULE is None:
        _RULE = L.MyRuleS(os.path.join(L.W9, "prereg_rule_s_v3.json"))
    z = np.load(os.path.join(L.V3, "out", "e3_laws.npz"))
    Pex = z[f"{lab}|{s}"]
    Pex = Pex / Pex.sum()
    Paer = C / C.sum()
    shots = int(C.sum())
    rng = np.random.default_rng(L.seed_of(f"h7ref|{lab}|{s}"))
    ref = [L.tvd(rng.multinomial(shots, L.cell_law(Pex)).reshape(16, 16) / shots, Pex) for _ in range(200)]
    out = dict(label=lab, setting=s, shots=shots, tvd=L.tvd(Paer, Pex), tvd_ref_q99=float(np.quantile(ref, 0.99)),
               tvd_ref_mean=float(np.mean(ref)), mi_exact=L.mutual_info(Pex), mi_aer=L.mutual_info(Paer))
    pa, pe = L.cell_law(Paer), L.cell_law(Pex)
    if lab == "kf":
        N = 8192
        rngc = np.random.default_rng(L.seed_of(f"h7kf|{s}"))
        U = rngc.random((M, N))
        res = {}
        for nm, p in (("aer", pa), ("exact", pe)):
            cdf = np.cumsum(p)
            cdf[-1] = 1
            rows = np.minimum(np.searchsorted(cdf, U, side="right"), 255).astype(np.uint8)
            full, d0, d1 = L.split_counts(rows)
            dec = _RULE.decide(full, d0, d1)
            res[nm] = dict(alarm=int(((dec["cert_key"] != 0) | dec["indep"]).sum()), max_logEI=float(dec["LI"].max()))
        out["kf_N8192"] = res
        return out
    d = int(lab.split("_k")[1])
    out["eta_exact"] = eta_proj(Pex, d)
    out["eta_aer"] = eta_proj(Paer, d)
    out["d_eta"] = out["eta_aer"] - out["eta_exact"]
    curve = []
    for N in NGRID:
        rngc = np.random.default_rng(L.seed_of(f"h7crn|{lab}|{s}|{N}"))
        U = rngc.random((M, N))
        Pc = {}
        for nm, p in (("aer", pa), ("exact", pe)):
            cdf = np.cumsum(p)
            cdf[-1] = 1
            rows = np.minimum(np.searchsorted(cdf, U, side="right"), 255).astype(np.uint8)
            full, d0, d1 = L.split_counts(rows)
            dec = _RULE.decide(full, d0, d1)
            Pc[nm] = float((dec["cert_key"] == d).mean())
            Pc[nm + "_false"] = int(((dec["cert_key"] != 0) & (dec["cert_key"] != d)).sum())
        curve.append(dict(N=N, P_exact=Pc["exact"], P_aer=Pc["aer"], dP=Pc["aer"] - Pc["exact"],
                          false_exact=Pc["exact_false"], false_aer=Pc["aer_false"]))
    out["curve"] = curve
    steep = [c for c in curve if 0.2 <= c["P_exact"] <= 0.9]
    out["n_steep"] = len(steep)
    out["max_abs_dP_steep"] = max([abs(c["dP"]) for c in steep], default=0.0)
    out["abs_dP_N8192"] = abs(curve[-1]["dP"])
    return out


def main():
    nw, shots, M = int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])
    t0 = time.time()
    labs = labels_in_memory()
    tasks = [(lab, f, s, shots) for s in SETS for lab, f in labs]
    counts = {}
    aer_time = []
    with Pool(nw) as pool:
        for lab, s, C, dt in pool.imap_unordered(aer_job, tasks):
            counts[f"{lab}|{s}"] = C
            aer_time.append(dt)
            print("aer", lab, s, f"{dt:.1f}s", flush=True)
    np.savez(os.path.join(L.V3, "out", "e8_aer_counts.npz"), **counts)
    print(f"phase 1 done {time.time()-t0:.0f}s", flush=True)
    mt = [(k.split("|")[0], k.split("|")[1], C, M) for k, C in counts.items()]
    res = []
    with Pool(nw) as pool:
        for r in pool.imap_unordered(metric_job, mt):
            res.append(r)
            print("metric", r["label"], r["setting"], r.get("d_eta"), r.get("max_abs_dP_steep"), flush=True)
    res.sort(key=lambda r: (SETS.index(r["setting"]), r["label"]))
    shor = [r for r in res if r["label"] != "kf"]
    summ = dict(shots_per_run=shots, runs=len(res), tables_per_point=M, N_grid=NGRID,
                max_abs_d_eta=max(abs(r["d_eta"]) for r in shor),
                max_abs_dP_N8192=max(r["abs_dP_N8192"] for r in shor),
                max_abs_dP_steep=max(r["max_abs_dP_steep"] for r in shor),
                n_steep_points=sum(r["n_steep"] for r in shor),
                runs_tvd_above_multinomial_q99=sum(int(r["tvd"] > r["tvd_ref_q99"]) for r in res),
                max_tvd_ratio_to_q99=max(r["tvd"] / r["tvd_ref_q99"] for r in res),
                kf=[dict(setting=r["setting"], mi_exact=r["mi_exact"], mi_aer=r["mi_aer"], **r["kf_N8192"])
                    for r in res if r["label"] == "kf"],
                false_cert_in_curves=sum(c["false_exact"] + c["false_aer"] for r in shor for c in r["curve"]),
                aer_sim_seconds_total=float(sum(aer_time)), wall_s=time.time() - t0)
    L.dumpj(dict(summary=summ, runs=res), os.path.join(L.V3, "out", "e8_h7_aer.json"))
    print(summ)


if __name__ == "__main__":
    main()
