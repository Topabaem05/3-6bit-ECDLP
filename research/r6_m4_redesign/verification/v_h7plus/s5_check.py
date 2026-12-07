"""s5_check -- validation of the shot-noise error model used for the resampled (CRN) Delta P estimates in s2.
For a few steep points: R pseudo-Aer laws E_r = multinomial(M, dmsim law) / M (M = the config's Aer shot count),
each evaluated against the dmsim law with its OWN independent uniforms U_r (T tables, CRN only within the pair).
Then Var_r(P_T(E_r; U_r) - P_T(L; U_r)) should equal SD_delta^2 + E[paired table variance] (law of total variance),
and mean_r should equal the finite-M bias (+ noise).  Also reports the CRN-conditional spread of the first s2 run
(out/s2/point_v1_crn_pseudo) for comparison.
Usage: python -I s5_check.py R T [tag] [setting:label:N,...]  (tag -> out/s5_check<tag>.json, new seeds)
"""
import json
import math
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hplib as L  # noqa: E402

POINTS = [("K-median", "kat_k2", 768), ("K-layered", "target_k8", 1024)]


def main():
    R, T = int(sys.argv[1]), int(sys.argv[2])
    tag = sys.argv[3] if len(sys.argv) > 3 else ""
    pts = POINTS
    if len(sys.argv) > 4:
        pts = [(a.split(":")[0], a.split(":")[1], int(a.split(":")[2])) for a in sys.argv[4].split(",")]
    t0 = time.time()
    out = []
    from scipy.stats import chi2
    for s, lab, N in pts:
        key = L.by_label()[lab]["key"]
        law = L.dmsim_law(lab, s)
        import glob
        M = int(sum(np.load(f).sum() for f in glob.glob(os.path.join(L.OUT, "aer", s, lab, "c[0-9]*.npy"))))
        rng = np.random.default_rng(L.seed_of(f"s5{tag}|{s}|{lab}|{N}"))
        d, pv, sds, b2s, PLs = [], [], [], [], []
        for r in range(R):
            E = rng.multinomial(M, law) / M
            dec = L.crn_decisions([law, E], N, T, L.seed_of(f"s5crn{tag}|{s}|{lab}|{N}|{r}"), key=key, infl=True)
            okL, okE = dec[0]["ok"], dec[1]["ok"]
            PL = float(okL.mean())
            d.append(float(okE.mean()) - PL)
            pv.append(L.paired_se(okE, okL) ** 2)
            sds.append(L.delta_sd(law, dec[0]["infl_A"], dec[0]["infl_B"], T, M, N, PL)[0])
            b2s.append(L.delta_bias2(law, dec[0]["infl_A"], dec[0]["infl_B"], T, M, N, PL))
            PLs.append(PL)
            print(s, lab, N, r, round(d[-1], 4), round(time.time() - t0), "s", flush=True)
        d = np.array(d)
        pred_var = float(np.mean(np.square(sds)) + np.mean(pv))
        obs_var = float(d.var(ddof=1))
        stat = (R - 1) * obs_var / pred_var
        out.append(dict(setting=s, label=lab, N=N, M=M, R=R, T=T, P_dmsim_mean=float(np.mean(PLs)), dP=d.tolist(),
                        mean_dP=float(d.mean()), se_mean=float(d.std(ddof=1) / math.sqrt(R)),
                        bias2_mean=float(np.mean(b2s)), sd_delta_mean=float(np.mean(sds)),
                        paired_sd_rms=float(math.sqrt(np.mean(pv))), observed_sd=float(math.sqrt(obs_var)),
                        predicted_sd=math.sqrt(pred_var), ratio_obs_to_pred=math.sqrt(obs_var / pred_var),
                        chi2_stat=stat, chi2_df=R - 1,
                        p_two_sided=float(2 * min(chi2.cdf(stat, R - 1), chi2.sf(stat, R - 1)))))
        v1 = os.path.join(L.OUT, "s2", "point_v1_crn_pseudo", f"{s}__{lab}__{N}.json")
        if os.path.exists(v1):
            j = json.load(open(v1))["resampled"]
            if "pseudo_sd" in j:
                out[-1]["crn_conditional_pseudo_sd_first_run"] = j["pseudo_sd"]
                out[-1]["crn_conditional_pseudo_R_first_run"] = j["pseudo_R"]
        print(json.dumps(out[-1], indent=0), flush=True)
    L.dumpj(dict(points=out, seconds=time.time() - t0), os.path.join(L.OUT, f"s5_check{tag}.json"))


if __name__ == "__main__":
    main()
