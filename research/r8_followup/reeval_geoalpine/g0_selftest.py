"""G0 - self-test of geo_lib before any upstream data are analysed by g4/g5.

Usage: python -I g0_selftest.py <out_json>

Checks: (1) exact laws are normalised and differ between keys (incl. d vs n-d);
(2) S2 index-ratio on the noiseless law concentrates on {d, n-d};
(3) rule-S-style decision certifies the correct key on samples from the noiseless law
    (correct case) and certifies nothing on uniform samples (incorrect case);
(4) re-implemented upstream S1 on a noiseless sample gives the minimum p (positive control).
"""
import json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import geo_lib as L

out = {}
n, t = 7, 6
M = 1 << t
keys = list(range(1, n))
A = {d: L.exact_law_uvr(n, t, d) for d in keys}
out["law_sums"] = {d: float(A[d].sum()) for d in keys}
Puv = np.array([A[d].sum(2).ravel() for d in keys])
tv = {f"{a}-{b}": float(0.5 * np.abs(Puv[a-1] - Puv[b-1]).sum()) for a in keys for b in keys if a < b}
out["min_TV_between_keys"] = min(tv.values())
out["TV_6_vs_1"] = tv["1-6"]
# marginals key independent?
ma = Puv.reshape(6, M, M).sum(2)
out["u_marginal_max_dev_across_keys"] = float(np.abs(ma - ma.mean(0)).max())
# S2 on exact law: d-class probability
sj = L.s2_index(np.arange(M), n, t)
T = np.zeros((n, n))
P6 = Puv[5].reshape(M, M)
for a in range(M):
    for b in range(M):
        T[sj[a], sj[b]] += P6[a, b]
out["S2_dclass_prob_noiseless_d6"] = float(L.s2_table_frac(T, n, (6, 1)))
out["S2_dclass_prob_uniform"] = 2 / 7
# rule S on samples
rs = L.RuleSGeo(Puv, keys, M, M, 1e-7, 1e-7)
rng = np.random.default_rng(1)
res_ok, res_unif = [], []
for rep in range(20):
    cells = rng.choice(M * M, size=256, p=Puv[5])
    dec, _, _ = rs.decide(cells, 100 + rep)
    res_ok.append((dec["certified"], dec["certified_key"]))
    cells = rng.integers(0, M * M, size=4096)
    dec, _, _ = rs.decide(cells, 200 + rep)
    res_unif.append((dec["certified"], dec["certified_key"]))
out["noiseless_d6_N256_certified_correct"] = sum(1 for c, k in res_ok if c and k == 6)
out["noiseless_d6_N256_certified_wrong"] = sum(1 for c, k in res_ok if c and k != 6)
out["uniform_N4096_certified_any"] = sum(1 for c, k in res_unif if c)
# 40%-visibility mixture, N = 1024
mix = 0.4 * Puv[2] + 0.6 / (M * M)
cnt = 0
for rep in range(10):
    cells = rng.choice(M * M, size=1024, p=mix)
    dec, _, _ = rs.decide(cells, 300 + rep)
    cnt += int(dec["certified"] and dec["certified_key"] == 3)
out["eta0.4_d3_N1024_certified_correct_of10"] = cnt
# S1 positive control on noiseless sample of 4096
cells = rng.choice(M * M, size=4096, p=Puv[5])
u, v = cells // M, cells % M
Rsq, Rnll = L.s1_residual_tables(n, t)
jr, kr = u % n, v % n
obs = L.s1_stat_from_tables(L.table(jr, kr, n, n), Rnll, (6, 1))
rng2 = np.random.default_rng(5)
null = np.concatenate([L.s1_stat_from_tables(T, Rnll, (6, 1)) for T in L.perm_tables(jr, kr, n, n, 999, rng2)])
out["S1_LR_noiseless_N4096_p"] = (1 + int((null <= obs).sum())) / 1000
json.dump(out, open(sys.argv[1], "w"), indent=1)
print(json.dumps(out, indent=1))
