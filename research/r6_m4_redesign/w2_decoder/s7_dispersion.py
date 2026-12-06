"""s7_dispersion: variance-to-drift ratio phi = Var[X]/(2 E[X]) (true key vs runner-up, population projections)
for GD, T1, dynamic proxies and R1's gate-level distributions; plus the empirical KAT estimate phi_hat at N99
for a few proxies.  phi ~ 1: eta-family adequate; phi >> 1: structured misspecification (rule M unsafe).
Writes out/s7_dispersion.json."""
import json
import os
import sys
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402
import decoder as D  # noqa: E402

DYN = np.load(os.path.join(HERE, "out", "dyn_proxies.npz"))
R1Z = np.load("/Users/topamini/code/양자연구/research/r1_qasm_audit/data_noise_P256.npz")
ALIASED = lambda ma, mb, d: (ma, mb) == (2, 2) and d in (2, 5, 6, 9)
rows = []
for ma, mb in D.CONFIGS:
    for d in D.KEYS:
        if ALIASED(ma, mb, d):
            continue
        for lam in (1.0, 0.3, 0.1, 0.03, 0.01):
            rows.append(dict(src="GD", ma=ma, mb=mb, d=d, lam=lam, **D.dispersion(D.gd_proxy(d, ma, mb, lam), d, ma, mb)))
            rows.append(dict(src="T1", ma=ma, mb=mb, d=d, lam=lam, **D.dispersion(D.t1_proxy(d, ma, mb, lam), d, ma, mb)))
for k in DYN.files:
    cfg, d, cz, var, st = k.split("|")
    ma, mb = map(int, cfg.split(","))
    d = int(d)
    if ALIASED(ma, mb, d):
        continue
    pr = D.projection(DYN[k], ma, mb)
    rows.append(dict(src="dyn", key=k, ma=ma, mb=mb, d=d, cz=int(cz), eta_star=pr["eta_star"][d], **D.dispersion(DYN[k], d, ma, mb)))
for k in R1Z.files:
    Q = D.records_to_uv(R1Z[k], 4, 4)
    pr = D.projection(Q, 4, 4)
    rows.append(dict(src="R1", key=k, ma=4, mb=4, d=7, eta_star=pr["eta_star"][7], **D.dispersion(Q, 7, 4, 4)))
summ = {}
for src in ("GD", "T1", "dyn", "R1"):
    ph = np.array([r["phi"] for r in rows if r["src"] == src])
    pos = ph[ph > 0]
    summ[src] = dict(n=len(ph), n_negative=int((ph <= 0).sum()), phi_min=float(pos.min()), phi_median=float(np.median(pos)),
                     phi_q99=float(np.quantile(pos, 0.99)), phi_max=float(pos.max()))
    print(src, summ[src])
dyn = [r for r in rows if r["src"] == "dyn" and r["phi"] > 0]
bins = []
for lo, hi in ((0.3, 1.01), (0.1, 0.3), (0.05, 0.1), (0.0, 0.05)):
    ph = [r["phi"] for r in dyn if lo <= r["eta_star"] < hi]
    if ph:
        bins.append(dict(eta_lo=lo, eta_hi=hi, n=len(ph), phi_median=float(np.median(ph)), phi_max=float(max(ph))))
        print("dyn eta bin", bins[-1])
# empirical KAT phi_hat at N99-like shot counts (rule R KAT numbers from s5)
kat = []
s5 = json.load(open(os.path.join(HERE, "out", "s5_swap_kat.json")))
rng = np.random.default_rng(7)
for r in s5["KAT"]:
    if not np.isfinite(r["n99"]) or (r["ma"], r["mb"]) not in ((4, 4), (3, 4), (3, 3)):
        continue
    ma, mb, k = r["ma"], r["mb"], r["kat_key"]
    src = r["source"]
    if src[0] == "GD":
        Q = D.gd_proxy(k, ma, mb, src[1])
    else:
        Q = DYN[f"{ma},{mb}|{k}|{src[1][0]}|local|{src[1][1]}"]
    ph = [D.kat_dispersion(D.sample_counts(Q, int(r["n99"]), 1, rng)[0], k, ma, mb)["phi_hat"] for _ in range(200)]
    kat.append(dict(ma=ma, mb=mb, k=k, source=src, n99=r["n99"], phi_pop=D.dispersion(Q, k, ma, mb)["phi"],
                    phi_hat_median=float(np.median(ph)), phi_hat_q10=float(np.quantile(ph, 0.1)), phi_hat_q90=float(np.quantile(ph, 0.9))))
    print("KAT", kat[-1])
json.dump(dict(rows=rows, summary=summ, dyn_by_eta=bins, kat_phi_hat=kat), open(os.path.join(HERE, "out", "s7_dispersion.json"), "w"), indent=1, default=float)
