"""s2_noise_shots.py -- noise re-simulation of the FINAL campaign files and shot allocation (MILESTONE D input).

The ops are re-imported from the exported QASM text (qiskit.qasm3.loads -> own converter), so every number below is
for exactly the files in qasm/.  Noise: R1 dmsim.BranchDM (exact branch density matrix, additive model) with the
SPEC settings (K-good, K-median, K-layered, K-slow, K-mcm5) and W5 degradation scenarios K-median-xf (all error
channels x f, T1/T2 / f; f = 1.5, 2, 2.5, 3; ASSUMPTION standing in for unmodelled error).
Decoder: W2 rule R (blind; counts + (m_a, m_b) only).
Per (set, key, scenario): P[u,v], duration, W2 projection (limit decision, margin/shot, eta*), dispersion phi,
misspec certificate; N90 and N99 (Monte Carlo log-bisection); P(cert) at N in NGRID (10,000 trials for K-median and
K-layered, 2,000 otherwise); false certifications of a DIFFERENT key on the same samples (cross-key null).
Output: out/s2_noise_shots.json, out/s2_dists.npz
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s2_noise_shots.py [workers]
"""
import hashlib
import json
import os
import sys
import time
from multiprocessing import Pool

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
import w5lib as V  # noqa: E402

OUT = os.path.join(V.HERE, "out")
SEALED = json.load(open(os.path.join(V.HERE, "referee_sealed", "sealed_manifest.json")))
NGRID = [1024, 2048, 4096, 8192, 16384, 32768, 65536]
SETS = {"primary_m44": (4, 4, V.SCEN_ORDER), "backup_m43": (4, 3, ["K-median", "K-layered", "K-median-x2", "K-median-x3"])}
MAIN = ("K-median", "K-layered")


def seed(s):
    return int(hashlib.sha256(s.encode()).hexdigest()[:12], 16)


def key_files(sname):
    """(key, file) for the 10 targets of a set (referee side: d from the sealed manifest)."""
    return [(v["d"], os.path.join(V.HERE, "qasm", sname, f"{cid}.qasm")) for cid, v in SEALED["targets"].items()]


def dist_job(args):
    import qiskit.qasm3
    sname, d, path, scen, ma, mb = args
    qc = qiskit.qasm3.loads(open(path).read())
    ops = V.qiskit_to_ops(qc, V.T5_PHYS)
    Q, T = V.noisy_uv(ops, ma, mb, scen)
    pr = V.D.projection(Q, ma, mb)
    ds = V.D.dispersion(Q, d, ma, mb)
    mc = V.D.misspec_certificate(Q, d, ma, mb, rule="R")
    row = dict(set=sname, d=d, scenario=scen, duration_us=T * 1e6, limit_decision=int(pr["limit_decision"]),
               limit_ok=int(pr["limit_decision"]) == d, margin_per_shot=float(pr["margin_per_shot"]),
               eta_star=float(pr["eta_star"][d]), phi=float(ds["phi"]), misspec_max=float(mc["p_false_cert_max"]),
               tvd_ideal=V.tvd(Q, V.D.ideal_joint(d, ma, mb)))
    return row, Q


def mc_job(args):
    kind, sname, d, scen, ma, mb, x, trials, Q = args
    rng = np.random.default_rng(seed(f"{kind}|{sname}|{d}|{scen}|{x}"))
    if kind == "pc":
        e = V.D.evaluate(Q, d, ma, mb, int(x), trials=trials, rng=rng)
        return dict(kind=kind, set=sname, d=d, scenario=scen, N=int(x), trials=trials, p_cert=e["p_cert"],
                    p_ml=e["p_ml"], n_false_cert_crosskey=e["n_false_cert"], p_cert_M=e["p_cert_M"])
    r = V.D.n90(Q, d, ma, mb, target=x, trials=trials, rng=rng, n_max=4e6)
    return dict(kind=kind, set=sname, d=d, scenario=scen, target=x, trials=trials, n=r["n90"])


def main():
    nw = int(sys.argv[1]) if len(sys.argv) > 1 else 12
    t0 = time.time()
    tasks = []
    for sname, (ma, mb, scens) in SETS.items():
        for d, f in key_files(sname):
            for sc in scens:
                tasks.append((sname, d, f, sc, ma, mb))
    with Pool(nw) as pool:
        res = pool.map(dist_job, tasks)
    rows = [r for r, _ in res]
    dists = {f"{r['set']}|{r['d']}|{r['scenario']}": Q for r, Q in res}
    np.savez_compressed(os.path.join(OUT, "s2_dists.npz"), **dists)
    print("dists", len(rows), round(time.time() - t0, 1), flush=True)
    mct = []
    for sname, (ma, mb, scens) in SETS.items():
        for d in range(1, 11):
            for sc in scens:
                Q = dists[f"{sname}|{d}|{sc}"]
                main = sname == "primary_m44" and sc in MAIN
                ngrid = NGRID if sname == "primary_m44" else [4096, 16384, 65536]
                for N in ngrid:
                    mct.append(("pc", sname, d, sc, ma, mb, N, 10000 if main else 2000, Q))
                for tgt in ((0.9, 0.99) if main or sname == "backup_m43" else (0.99,)):
                    mct.append(("n", sname, d, sc, ma, mb, tgt, 2000 if main else 1000, Q))
    mct.sort(key=lambda t: -t[6] if t[0] == "pc" else -1e9)
    with Pool(nw) as pool:
        mres = pool.map(mc_job, mct, chunksize=1)
    print("mc", len(mres), round(time.time() - t0, 1), flush=True)
    # ---- summaries
    pc = {(r["set"], r["d"], r["scenario"], r["N"]): r for r in mres if r["kind"] == "pc"}
    nn = {(r["set"], r["d"], r["scenario"], r["target"]): r["n"] for r in mres if r["kind"] == "n"}
    summ = {}
    for sname, (ma, mb, scens) in SETS.items():
        ngrid = NGRID if sname == "primary_m44" else [4096, 16384, 65536]
        for sc in scens:
            rr = [r for r in rows if r["set"] == sname and r["scenario"] == sc]
            s = dict(eta_star_min=min(r["eta_star"] for r in rr), eta_star_max=max(r["eta_star"] for r in rr),
                     margin_min=min(r["margin_per_shot"] for r in rr), all_limit_ok=all(r["limit_ok"] for r in rr),
                     phi_max=max(r["phi"] for r in rr), misspec_max=max(r["misspec_max"] for r in rr),
                     duration_us=[min(r["duration_us"] for r in rr), max(r["duration_us"] for r in rr)])
            for tgt in (0.9, 0.99):
                v = [nn.get((sname, d, sc, tgt)) for d in range(1, 11)]
                if all(x is not None for x in v):
                    s[f"N{int(round(tgt * 100))}_by_key"] = {d: v[d - 1] for d in range(1, 11)}
                    s[f"N{int(round(tgt * 100))}_worst"] = max(v)
            for N in ngrid:
                p = [pc[(sname, d, sc, N)]["p_cert"] for d in range(1, 11)]
                s[f"Pcert_N{N}"] = dict(min=min(p), all10=float(np.prod(p)), by_key={d: p[d - 1] for d in range(1, 11)},
                                        trials_per_key=pc[(sname, 1, sc, N)]["trials"],
                                        crosskey_false=sum(pc[(sname, d, sc, N)]["n_false_cert_crosskey"] for d in range(1, 11)))
            summ[f"{sname}|{sc}"] = s
    out = dict(ngrid=NGRID, sets={k: [v[0], v[1], v[2]] for k, v in SETS.items()}, rows=rows, mc=mres, summary=summ,
               sec=time.time() - t0)
    V.dumpj(out, os.path.join(OUT, "s2_noise_shots.json"))
    for k, s in summ.items():
        print(k, {kk: vv for kk, vv in s.items() if not kk.startswith("Pcert") and not kk.endswith("by_key")},
              {kk: (round(vv["min"], 4), round(vv["all10"], 4)) for kk, vv in s.items() if kk.startswith("Pcert")})
    print("sec", time.time() - t0)


if __name__ == "__main__":
    main()
