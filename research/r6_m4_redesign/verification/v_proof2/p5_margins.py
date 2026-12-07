"""p5_margins.py -- V-proof2: independent recomputation of class-(ii) margins min_{j!=d} E_Q[f_d - f_j] (H-direct, frozen
H visibilities) with vp2lib's own statistic f, on the key-indexed laws (W4 SPEC settings, X2 K-median x1.25..x6), and
the KF laws of X1 (E[f_j] structure, near-product check).  Output: out/p5_margins.json (per setting: min over keys,
number of negative keys; per-key values listed in KEY order only).
usage: python -I p5_margins.py
"""
import json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vp2lib as V

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    KL = V.load_key_laws()
    KF = V.load_kf_laws()
    out = {}
    for tag, des in [("H", V.DESIGN_H), ("L", V.DESIGN_L)]:
        r = V.Rule(des)
        rec = {}
        for (t, s), A in sorted(KL.items()):
            if t != tag:
                continue
            E = A @ r.f.T
            m = [float(min(E[d, d] - E[d, j] for j in range(10) if j != d)) for d in range(10)]
            rec[s] = dict(min_margin=min(m), argmin_key=int(np.argmin(m)) + 1, negative_keys=int(sum(x < 0 for x in m)),
                          margins_key_order=m)
        out[des] = rec
    r = V.Rule(V.DESIGN_H)
    kf = {}
    for nm, q in sorted(KF.items()):
        Ef = r.f @ q
        mir = float(np.max(np.abs(Ef - Ef[::-1])))           # E[f_j] - E[f_{11-j}]
        Q = q.reshape(16, 16)
        P = np.outer(Q.sum(1), Q.sum(0))
        msk = Q > 0
        I = float(np.sum(Q[msk] * np.log(Q[msk] / P[msk])))
        top = np.sort(Ef)[::-1]
        kf[nm] = dict(max_abs_Ef_j_minus_Ef_11mj=mir, f_top_margin=float(top[0] - top[1]), I_uv=I,
                      tvd_to_marginal_product=float(0.5 * np.abs(Q - P).sum()))
    out["KF_laws_H_statistic"] = kf
    # Qhat invariants of the v3 numerator (own implementation): sum = 1, min > 0, on natural + tie tables
    inv = {}
    for tag, des in [("H", V.DESIGN_H), ("L", V.DESIGN_L)]:
        r = V.Rule(des)
        rng = V.rng_of(f"p5|qhat|{tag}")
        smax, qmin, ntab = 0.0, 1.0, 0
        for s_ in ["K-median", "K-median-x2"]:
            for d in range(10):
                for N in [8, 256, 8192]:
                    full, d0, d1 = V.sample_tables(KL[(tag, s_)][d], N, 20, rng)
                    for fit in r.fit_d0(d0):
                        Q = np.exp(fit["logQ"])
                        smax = max(smax, float(np.max(np.abs(Q.sum(1) - 1.0))))
                        qmin = min(qmin, float(Q.min()))
                    ntab += 20
        inv[des] = dict(tables=ntab, max_abs_sum_minus_1=smax, min_qhat=qmin, floor=0.01 / 256)
    out["qhat_invariants"] = inv
    json.dump(out, open(os.path.join(HERE, "out", "p5_margins.json"), "w"), indent=1)
    for des in (V.DESIGN_H, V.DESIGN_L):
        print(des, {s: (round(v["min_margin"], 6), v["negative_keys"]) for s, v in out[des].items()})
    for nm, v in kf.items():
        print(nm, v)
    print(out["qhat_invariants"])


if __name__ == "__main__":
    main()
