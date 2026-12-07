"""s6a_proxy_calib.py -- calibration of the PROXY circuit model (fc_sim.proxy_circuit) against the exact laws of the
real R6 circuits (W4 H-direct / L-direct, T5, (4,4), r = 11).

Proxy = ideal controlled permutation (noise-free) + kappa * n_cz identity CZ pairs worth of noise per stage (W4 padding
recipe) + 2.2 * kappa * n_cz one-qubit gate noise ops; n_cz = the real per-stage CZ counts of each circuit.
kappa = 1 under-estimates the noise of real blocks (errors inside a Toffoli network spread to several qubits and real
blocks are longer); kappa is fitted so that the rule S growth rate of the weakest true-key pair test of the proxy law
equals that of the real law, per design and setting, on the worst keys.  The fitted kappa ("error-propagation
factor") is then used for the r > 11 sweep (ASSUMPTION: the same factor holds for 5-bit blocks).
The same frozen rule S (fc_rules.RuleSg with the prereg visibilities, alpha 1e-7) is applied to proxy and real laws.

Output: out/s6a_proxy_calib.json
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s6a_proxy_calib.py
"""
import os

for _v in ("OMP_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "OPENBLAS_NUM_THREADS", "RAYON_NUM_THREADS"):
    os.environ[_v] = "1"
import json  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402

import numpy as np  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fc_lib as F  # noqa: E402
import fc_rules as R  # noqa: E402
import fc_sim as S  # noqa: E402

W4 = "/Users/topamini/code/양자연구/research/r6_m4_redesign/w4_eval"
PRE = json.load(open("/Users/topamini/code/양자연구/research/r6_m4_redesign/w6_rigorous/prereg_rule_s.json"))["rule"]
DES = {"H-direct": "H-direct/T5/(4,4)", "L-direct": "L-direct/T5/(4,4)"}
KEYS = [4, 7, 2]
LAY = dict(n=5, edges=[(0, 1), (1, 2), (1, 3), (3, 4)], ctrl=1, reg=[0, 2, 3, 4])
ONEQ_PER_CZ = 2.2


def stage_counts(des, d):
    js = json.load(open(f"{W4}/circuits/ops/{des}_T5_m44_d{d}.json"))
    return [s["cz"] for s in js["stages"]]


def main():
    z = np.load(f"{W4}/out/s2_noise.npz")
    C = F.Curve(7, 2, 6, (1, 3))

    def pk(k):
        return np.concatenate([C.perm(C.mul(k)), np.arange(11, 16)])

    out = dict(oneq_per_cz=ONEQ_PER_CZ, rows=[], fitted={})
    t0 = time.time()
    for des, dname in DES.items():
        V = PRE["designs"][dname]
        rule = R.RuleSg(11, 4, 4, V["Va"], V["Vb"], alpha1=1e-7)
        for st in ("K-median", "K-good"):
            kap_list = []
            for d in KEYS:
                Qa = np.asarray(z[f"{des}|T5|4,4|{d}|{st}"], float).ravel()
                ga = rule.growth(Qa, d)[0]
                sc = stage_counts(des, d)

                def g_of(kappa):
                    ops = S.proxy_circuit(11, 4, 4, d, [kappa * c for c in sc], [ONEQ_PER_CZ * kappa * c for c in sc],
                                          LAY, pk)
                    Q, dur = S.simulate(ops, S.SETTINGS[st], 5, 4, 4)
                    return rule.growth(Q.ravel(), d)[0], Q, dur

                lo, hi = 0.8, 4.0
                glo = g_of(lo)[0]
                ghi = g_of(hi)[0]
                for _ in range(14):
                    mid = 0.5 * (lo + hi)
                    gm = g_of(mid)[0]
                    if gm > ga:
                        lo = mid
                    else:
                        hi = mid
                kap = 0.5 * (lo + hi)
                g1, Q1, dur1 = g_of(1.0)
                gk, Qk, durk = g_of(kap)
                B = np.outer(Qa.reshape(16, 16).sum(1), Qa.reshape(16, 16).sum(0)).ravel()
                mi = lambda Q: float((Q * np.log(Q / np.outer(Q.reshape(16, 16).sum(1), Q.reshape(16, 16).sum(0)).ravel())).sum())
                row = dict(design=des, setting=st, d=d, stage_cz=sc, growth_real=ga, growth_proxy_k1=g1,
                           kappa_fit=kap, growth_proxy_kfit=gk, MI_real=mi(Qa), MI_proxy_k1=mi(Q1.ravel()),
                           MI_proxy_kfit=mi(Qk.ravel()), tvd_real_vs_proxy_kfit=0.5 * float(np.abs(Qa - Qk.ravel()).sum()),
                           dur_proxy_k1_us=dur1 * 1e6, dur_proxy_kfit_us=durk * 1e6)
                # N90 check at the fitted kappa (MC) for the first key
                if d == KEYS[0] or d == KEYS[1]:
                    row["n90_real"] = R.n_quantile(rule, Qa, d, 0.9, trials=500, tag=f"cal|{des}|{st}|{d}|real")[0]
                    row["n90_proxy_kfit"] = R.n_quantile(rule, Qk.ravel(), d, 0.9, trials=500,
                                                         tag=f"cal|{des}|{st}|{d}|prox")[0]
                out["rows"].append(row)
                kap_list.append(kap)
                print(des, st, d, f"kappa={kap:.3f} g_real={ga:.5f} g_k1={g1:.5f} MI {row['MI_real']:.4f}/{row['MI_proxy_kfit']:.4f}"
                      f" N90 {row.get('n90_real')}/{row.get('n90_proxy_kfit')} {time.time() - t0:.0f}s", flush=True)
            out["fitted"][f"{des}|{st}"] = dict(kappa_mean=float(np.mean(kap_list)), kappa_min=float(min(kap_list)),
                                               kappa_max=float(max(kap_list)))
    with open(os.path.join(HERE, "out", "s6a_proxy_calib.json"), "w") as fh:
        json.dump(out, fh, indent=1, default=float)
    print(json.dumps(out["fitted"], indent=1))


if __name__ == "__main__":
    main()
