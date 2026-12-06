"""s3c_aer_check.py -- MILESTONE G input under rule S: P(certified) computed from W6b's qiskit-aer density_matrix +
if_else count tables (NOT dmsim; w6_ldirect/out/aer_counts.npz) versus the exact dmsim laws of the same files.

For every delivered target file: Aer empirical law (K-median 1e7 shots; K-layered 1e6 shots) -> i.i.d. N-shot tables
(index split) -> frozen rule S; the same with the dmsim law, common random numbers (same seed).  N in the protocol's
N_T region: K-median 4,096 / 6,144 / 8,192; K-layered 16,384 / 24,576 / 32,768.  2,000 trials per file and N.
Also W2 eta_hat (known key) of the full Aer table vs dmsim eta* (W2 projection).  The verifier (V-eval) judges G.
Output: out/s3c_aer_check.json
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s3c_aer_check.py [workers]
"""
import os
import sys
import time
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402
import w7lib as L  # noqa: E402

S, D = L.S, L.D
T = 2000
PLAN = {"K-median": ("K-median|1e7", (4096, 6144, 8192)), "K-layered": ("K-layered", (16384, 24576, 32768))}


def job(args):
    cid, sc, N = args
    rs = L.rule_s()
    truth = L.sim_truth()
    d = truth[cid]
    z = np.load(os.path.join(L.W6B, "out", "aer_counts.npz"))
    C = np.asarray(z[f"{cid}|{PLAN[sc][0]}"], float).ravel()
    qa = C / C.sum()
    qd = L.laws(sc)[cid]
    out = {}
    for name, q in (("aer", qa), ("dmsim", qd)):
        rng = np.random.default_rng(L.seed_of(f"s3c|{cid}|{sc}|{N}"))        # common random numbers
        full, d0, d1 = S.sample_split(q, N, T, rng, rs.split_num, rs.split_den)
        r = rs.decide_batch(full, d0, d1, return_pairs=False)
        out[name] = dict(p_cert=float((r["cert_key"] == d).mean()),
                         false=int(((r["cert_key"] > 0) & (r["cert_key"] != d)).sum()))
    return dict(id=cid, key=d, scenario=sc, N=N, trials=T, aer_shots=int(C.sum()), p_aer=out["aer"]["p_cert"],
                p_dmsim=out["dmsim"]["p_cert"], dP=out["aer"]["p_cert"] - out["dmsim"]["p_cert"],
                false_aer=out["aer"]["false"], false_dmsim=out["dmsim"]["false"],
                margin_aer=rs.margins(qa, d)[0], margin_dmsim=rs.margins(qd, d)[0])


def main():
    nw = int(sys.argv[1]) if len(sys.argv) > 1 else 12
    t0 = time.time()
    targets, kats = L.delivered_ids()
    jobs = [(c, sc, N) for sc, (_, Ns) in PLAN.items() for N in Ns for c in targets + kats]
    with Pool(nw) as pool:
        rows = pool.map(job, jobs, chunksize=1)
    truth = L.sim_truth()
    z = np.load(os.path.join(L.W6B, "out", "aer_counts.npz"))
    eta = []
    for sc, (key, _) in PLAN.items():
        for c in targets + kats:
            C = np.asarray(z[f"{c}|{key}"]).reshape(1, 16, 16)
            e, _ = L.eta_hat_batch(C, [truth[c]])
            pr = D.projection(L.laws(sc)[c].reshape(16, 16), 4, 4)
            eta.append(dict(id=c, scenario=sc, eta_hat_aer=float(e[0]), eta_star_dmsim=float(pr["eta_star"][truth[c]])))
    summ = {}
    for sc in PLAN:
        rr = [r for r in rows if r["scenario"] == sc]
        summ[sc] = dict(max_abs_dP=max(abs(r["dP"]) for r in rr),
                        by_N={str(N): dict(min_p_aer=min(r["p_aer"] for r in rr if r["N"] == N and r["id"] in targets),
                                           min_p_dmsim=min(r["p_dmsim"] for r in rr if r["N"] == N and r["id"] in targets),
                                           max_abs_dP=max(abs(r["dP"]) for r in rr if r["N"] == N))
                              for N in PLAN[sc][1]},
                        false_aer=sum(r["false_aer"] for r in rr), min_margin_aer=min(r["margin_aer"] for r in rr),
                        max_abs_deta=max(abs(e["eta_hat_aer"] - e["eta_star_dmsim"]) for e in eta if e["scenario"] == sc))
    out = dict(rows=rows, eta=eta, summary=summ, tolerance="|dP_cert| <= 0.05 (MILESTONE G)", sec=time.time() - t0,
               note="Aer tables: W6b 'anc' readout channel + shot branching (validated by W6b against dmsim and the "
                    "V-eval per-shot NoiseModel path on one file).  Resampling from a finite Aer table adds its own "
                    "sampling noise (1e7 shots: TVD ~0.002; 1e6: ~0.007).")
    L.dumpj(out, os.path.join(L.OUT, "s3c_aer_check.json"))
    for k, v in summ.items():
        print(k, v)
    print("sec", round(out["sec"], 1))


if __name__ == "__main__":
    main()
