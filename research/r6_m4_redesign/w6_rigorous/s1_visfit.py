"""s1_visfit.py -- pre-registration input (SIMULATION ONLY): per-stage visibility vectors of the candidate-law model
m^vis_j (rule_s.vis_models) for the two designs, fitted to the exact dmsim laws of W4 (K-median, all 10 keys).

For every key d the fit minimises KL(Q_d || eta m^vis_d(Va, Vb) + (1 - eta) B_Q), B_Q = product of the true marginals
(simulation knows d; this only fixes a NOISE-MODEL parameter, which is then used identically for every candidate key).
The design vector is the mean over the 10 keys.  Also reports the model misfit (KL) of the ideal eta-model and of the
fixed-vector vis model for every setting (diagnostic).
Output: out/s1_visfit.json
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s1_visfit.py
"""
import json
import os
import sys

import numpy as np
from scipy.optimize import minimize, minimize_scalar

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rule_s as S  # noqa: E402

W4NPZ = "/Users/topamini/code/양자연구/research/r6_m4_redesign/w4_eval/out/s2_noise.npz"
SETTINGS = ["K-median", "K-layered", "K-good", "K-slow", "K-mcm3", "K-mcm5"]
DESIGNS = {"L-direct/T5/(4,4)": "L-direct|T5|4,4", "H-direct/T5/(4,4)": "H-direct|T5|4,4"}


def fit_one(Q, d):
    B = np.outer(Q.sum(1), Q.sum(0)).ravel()
    q = Q.ravel()

    def unpack(x):
        return 1 / (1 + np.exp(-x[0:4])), 1 / (1 + np.exp(-x[4:8])), 1 / (1 + np.exp(-x[8]))

    def f(x):
        Va, Vb, e = unpack(x)
        m = S.vis_models(Va, Vb)[d - 1]
        mix = np.clip(e * m + (1 - e) * B, 1e-300, None)
        return float((q * np.log(q / mix)).sum())

    res = minimize(f, np.r_[np.full(8, 1.0), 0.0], method="L-BFGS-B")
    Va, Vb, e = unpack(res.x)
    return res.fun, Va, Vb, e


def kl_eta(Q, m):
    B = np.outer(Q.sum(1), Q.sum(0)).ravel()
    q = Q.ravel()
    r = minimize_scalar(lambda e: float((q * np.log(q / (e * m + (1 - e) * B))).sum()), bounds=(0, 1), method="bounded")
    return float(r.fun), float(r.x)


def main():
    z = np.load(W4NPZ)
    out = {"source": W4NPZ, "designs": {}}
    Pid = S.ideal_models()
    for name, pre in DESIGNS.items():
        fits = []
        for d in range(1, 11):
            kl, Va, Vb, e = fit_one(z[f"{pre}|{d}|K-median"], d)
            fits.append(dict(d=d, kl=kl, Va=Va.tolist(), Vb=Vb.tolist(), eta=e))
        Va = np.mean([f["Va"] for f in fits], axis=0)
        Vb = np.mean([f["Vb"] for f in fits], axis=0)
        Va, Vb = np.round(Va, 4), np.round(Vb, 4)
        Pv = S.vis_models(Va, Vb)
        diag = {}
        for st in SETTINGS:
            rows = []
            for d in range(1, 11):
                Q = z[f"{pre}|{d}|{st}"]
                B = np.outer(Q.sum(1), Q.sum(0))
                mi = float((Q * np.log(Q / B)).sum())
                rows.append(dict(d=d, MI=mi, kl_ideal_eta=kl_eta(Q, Pid[d - 1])[0], kl_vis_eta=kl_eta(Q, Pv[d - 1])[0]))
            diag[st] = dict(MI_min=min(r["MI"] for r in rows), kl_ideal_eta_max=max(r["kl_ideal_eta"] for r in rows),
                            kl_vis_eta_max=max(r["kl_vis_eta"] for r in rows), rows=rows)
        out["designs"][name] = dict(Va=Va.tolist(), Vb=Vb.tolist(), per_key_fits=fits, misfit=diag)
        print(name, "Va", Va, "Vb", Vb)
        for st in SETTINGS:
            print("  ", st, {k: round(v, 5) for k, v in diag[st].items() if k != "rows"})
    with open(os.path.join(HERE, "out", "s1_visfit.json"), "w") as fh:
        json.dump(out, fh, indent=1)


if __name__ == "__main__":
    main()
