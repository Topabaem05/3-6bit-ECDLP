"""p0_pilot -- choose the Aer shot count M: finite-M error of the resampled P(cert) estimator, measured WITHOUT Aer.
For a few sensitive steep points, 'pseudo-Aer' laws = empirical laws of M multinomial draws from the dmsim law are
evaluated with T = 20,000 tables of common random numbers (same uniforms as the dmsim-law tables).  The spread of
P(pseudo) - P(dmsim) is the shot-noise error of the resampled estimator; its mean is the finite-M bias.
Usage: python -I p0_pilot.py T R M1,M2,...
"""
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hplib as L  # noqa: E402

POINTS = [("K-layered", "target_k8", 1024), ("K-layered", "kat_k2", 1536), ("K-median-x1.5", "target_k10", 3072),
          ("K-median", "kat_k2", 768)]


def main():
    T, R = int(sys.argv[1]), int(sys.argv[2])
    Ms = [int(float(x)) for x in sys.argv[3].split(",")]
    t0 = time.time()
    L.delivered()
    out = []
    for s, lab, N in POINTS:
        law = L.dmsim_law(lab, s)
        key = L.by_label()[lab]["key"]
        rng = np.random.default_rng(L.seed_of(f"p0|pseudo|{s}|{lab}|{N}"))
        laws = [law]
        tags = [("dmsim", 0)]
        for M in Ms:
            for r in range(R):
                laws.append(rng.multinomial(M, law) / M)
                tags.append((M, r))
        dec = L.crn_decisions(laws, N, T, L.seed_of(f"p0|crn|{s}|{lab}|{N}"), key=key)
        P0 = float(dec[0]["ok"].mean())
        row = dict(setting=s, label=lab, N=N, T=T, P_dmsim=P0, by_M={})
        for M in Ms:
            dps = [float(d["ok"].mean()) - P0 for d, tg in zip(dec, tags) if tg[0] == M]
            disc = [float((d["ok"] != dec[0]["ok"]).mean()) for d, tg in zip(dec, tags) if tg[0] == M]
            row["by_M"][str(M)] = dict(dP=dps, mean=float(np.mean(dps)), sd=float(np.std(dps, ddof=1)),
                                       discordant_frac_mean=float(np.mean(disc)))
        out.append(row)
        print(s, lab, N, round(P0, 4), {M: (round(v["mean"], 4), round(v["sd"], 4), round(v["discordant_frac_mean"], 4))
                                       for M, v in row["by_M"].items()}, round(time.time() - t0), "s", flush=True)
    L.dumpj(dict(points=out, Ms=Ms, R=R, T=T, seconds=time.time() - t0), os.path.join(L.OUT, "p0_pilot.json"))


if __name__ == "__main__":
    main()
