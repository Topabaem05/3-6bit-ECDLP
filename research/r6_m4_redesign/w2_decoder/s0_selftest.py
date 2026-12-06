"""s0_selftest: unit tests + negative controls for decoder.py / proxies.py.  Writes out/s0_selftest.json."""
import json
import math
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402
import decoder as D  # noqa: E402
import proxies as PX  # noqa: E402
import r1lib as L  # noqa: E402  (via proxies sys.path)
import dmsim  # noqa: E402

os.makedirs(os.path.join(HERE, "out"), exist_ok=True)
res = {}
t0 = time.time()
ok_all = True


def check(name, cond, val):
    global ok_all
    res[name] = dict(pass_=bool(cond), value=val)
    ok_all &= bool(cond)
    print(f"[{'PASS' if cond else 'FAIL'}] {name}: {val}", flush=True)


# 1 ideal_joint vs R1
dev = max(float(np.abs(D.ideal_joint(d, 4, 4) - L.ideal_dist(d)).max()) for d in range(1, 11))
check("ideal_joint_vs_r1lib_(4,4)", dev < 1e-14, dev)

# 2 record conversion vs dmsim for (4,4)
rng = np.random.default_rng(0)
p = rng.random(256)
dev = float(np.abs(D.records_to_uv(p, 4, 4) - dmsim.record_to_uv(p)).max())
check("records_to_uv_vs_dmsim_(4,4)", dev < 1e-15, dev)
P256 = np.load("/Users/topamini/code/양자연구/research/r1_qasm_audit/data_noiseless_P256.npy")
tv = L.tvd(D.records_to_uv(P256, 4, 4), D.ideal_joint(7, 4, 4))
check("R1_package_noiseless_records_vs_ideal_d7", tv < 1e-12, tv)
try:
    D.records_to_uv(D.uv_to_records(np.ones((8, 8)) / 64) * 0 + np.eye(1, 256, 8).ravel(), 3, 3)
    check("strict_rejects_bit3_for_ma3", False, "no exception")
except ValueError as e:
    check("strict_rejects_bit3_for_ma3", True, str(e))

# 3 noiseless dynamic circuit (exact EC permutations, BranchDM) and per-k textbook model vs ideal, all configs/keys
mx_dyn = mx_k = mx_sw = mx_tr = mx_marg = 0.0
for ma, mb in D.CONFIGS:
    Pa0, Pb0 = D.ideal_marginals(ma, mb)
    for d in D.KEYS:
        P = D.ideal_joint(d, ma, mb)
        Pdyn = PX.dynamic_proxy(d, ma, mb, 0.0, "noiseless")
        mx_dyn = max(mx_dyn, L.tvd(Pdyn, P))
        mx_k = max(mx_k, L.tvd(PX.semiclassical_k_model(d, ma, mb), P))
        dinv = D.inverse_mod(d)
        Psw = PX.dynamic_proxy(d, ma, mb, 0.0, "noiseless", swap=True)
        mx_sw = max(mx_sw, L.tvd(Psw, D.ideal_joint(dinv, ma, mb)))
        mx_tr = max(mx_tr, float(np.abs(P.T - D.ideal_joint(dinv, mb, ma)).max()))
        mx_marg = max(mx_marg, float(np.abs(P.sum(1) - Pa0).max()), float(np.abs(P.sum(0) - Pb0).max()))
check("dynamic_noiseless_vs_ideal_all_configs_keys(max TVD)", mx_dyn < 1e-12, mx_dyn)
check("per_k_textbook_model_vs_ideal(max TVD)", mx_k < 1e-12, mx_k)
check("compile_swap_GQ_equals_ideal_dinv_same_config(max TVD)", mx_sw < 1e-12, mx_sw)
check("transpose_identity_P_d(ma,mb)^T == P_dinv(mb,ma)", mx_tr < 1e-15, mx_tr)
check("marginals_independent_of_d", mx_marg < 1e-15, mx_marg)
# MSB-first reading must NOT reproduce the ideal distribution (negative control of the bit order)
P256 = PX.dynamic_proxy(5, 3, 4, 0.0, "noiseless", return_records=True)[1]
rev = np.zeros((8, 16))
for rec in range(256):
    a, b = rec & 7, (rec >> 4) & 15
    rev[int(f"{a:03b}"[::-1], 2), int(f"{b:04b}"[::-1], 2)] += P256[rec]
tv_rev = min(L.tvd(rev, D.ideal_joint(e, 3, 4)) for e in D.KEYS)
check("negative_control_MSB_first_reading_matches_no_key(min TVD)", tv_rev > 0.05, tv_rev)

# 4 profile solver vs brute force (scipy bounded scalar) on random sparse/dense data
from scipy.optimize import minimize_scalar  # noqa: E402
mx = 0.0
for trial in range(40):
    ma, mb = D.CONFIGS[trial % 7]
    N = [3, 10, 50, 500, 5000][trial % 5]
    Q = D.gd_proxy(1 + trial % 10, ma, mb, [0.0, 0.05, 0.3, 1.0][trial % 4])
    c = D.sample_counts(Q, N, 1, rng)
    res_b = D.decode_batch(c, ma, mb)
    n = c.ravel().astype(float)
    B = D.background_product(c)[0]
    for d in D.KEYS:
        Pd = D.ideal_joint(d, ma, mb).ravel()
        f = lambda e: -float((n[n > 0] * np.log(B[n > 0] + e * (Pd[n > 0] - B[n > 0]))).sum())
        o = minimize_scalar(f, bounds=(0, 1), method="bounded", options=dict(xatol=1e-12))
        best = min(-o.fun, -f(0.0), -f(1.0))
        best = max(-o.fun, -f(0.0), -f(1.0))
        L0 = -f(0.0)
        mx = max(mx, abs((best - L0) - res_b["lam"][0, d - 1]))
check("profile_solver_vs_scipy(max |dLam|)", mx < 1e-6, mx)

# 5 decoding ideal data: correct and certified at modest N; uniform data: not certified
for (ma, mb) in [(4, 4), (3, 3)]:
    e = D.evaluate(D.ideal_joint(7, ma, mb), 7, ma, mb, 200, 300, rng=rng)
    check(f"ideal_data_200shots_({ma},{mb})_d7_certified", e["p_cert"] > 0.95 and e["n_false_cert"] == 0,
          dict(p_cert=e["p_cert"], p_false=e["p_false_cert"]))
e = D.evaluate(np.full((16, 16), 1 / 256), None, 4, 4, 8192, 2000, rng=rng)
check("uniform_data_8192_no_certification", e["n_false_cert"] == 0, dict(p_false=e["p_false_cert"], hist=e["winner_hist"]))

# 6 bitflip channel sanity: p01=p10=0 identity, stochastic
Q = D.ideal_joint(3, 3, 4)
check("bitflip_identity", float(np.abs(D.bitflip_channel(Q, 3, 4, 0, 0) - Q).max()) < 1e-15, 0)
check("t1_proxy_normalised", abs(D.t1_proxy(3, 3, 4, 0.2).sum() - 1) < 1e-12, float(D.t1_proxy(3, 3, 4, 0.2).sum()))

res["all_pass"] = ok_all
res["seconds"] = time.time() - t0
json.dump(res, open(os.path.join(HERE, "out", "s0_selftest.json"), "w"), indent=1, default=float)
print("ALL PASS" if ok_all else "SOME FAILED", f"{res['seconds']:.1f}s")
