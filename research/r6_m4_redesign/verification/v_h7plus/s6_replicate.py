"""s6_replicate -- independent replication of the configs with the smallest TVD / chi2 p-values in s2 (fresh Aer seed
family 3, same circuit construction): if an Aer-vs-dmsim difference were real it should reappear; if it was chance,
the replicate p-values are uniform.  Also the replicate Delta P at the config's steep points (CRN tables vs the dmsim
law, delta-method SD, and direct tables).
Usage: python -I s6_replicate.py M chunk setting:label[,setting:label...]
"""
import glob
import json
import math
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hplib as L  # noqa: E402

H = L.H


def main():
    M, chunk = int(float(sys.argv[1])), int(float(sys.argv[2]))
    cfgs = [tuple(x.split(":")) for x in sys.argv[3].split(",")]
    allc = L.config_list()
    pts = json.load(open(os.path.join(L.OUT, "points.json")))["points"]
    res = {}
    t0 = time.time()
    from scipy.stats import chi2 as C2, fisher_exact, norm
    for s, lab in cfgs:
        i = allc.index((s, lab))
        d = os.path.join(L.OUT, "aer_rep", s, lab)
        os.makedirs(d, exist_ok=True)
        files = sorted(glob.glob(os.path.join(d, "c[0-9]*.npy")))
        have = int(sum(np.load(f).sum() for f in files))
        k = len(files)
        prm = L.SETTINGS[s]
        ev, _ = H.schedule(L.by_label()[lab]["ops"], prm)
        qc = H.aer_circuit(ev, prm, readout="coin")
        while have < M:
            n = min(chunk, M - have)
            cnt = L.run_aer_counts(qc, n, L.aer_seed(i, k, family=3), threads=1)
            np.save(os.path.join(d, f"c{k:04d}.tmp.npy"), cnt)
            os.replace(os.path.join(d, f"c{k:04d}.tmp.npy"), os.path.join(d, f"c{k:04d}.npy"))
            have += n
            k += 1
            print(s, lab, "chunk", k, have, round(time.time() - t0), "s", flush=True)
        C = np.sum([L.rec_counts_to_cells(np.load(f)) for f in sorted(glob.glob(os.path.join(d, "c[0-9]*.npy")))],
                   axis=0)
        Mr = int(C.sum())
        law = L.dmsim_law(lab, s)
        rng = np.random.default_rng(L.seed_of(f"s6|{s}|{lab}"))
        obs = H.tvd(C / Mr, law)
        null = np.array([H.tvd(rng.multinomial(Mr, law) / Mr, law) for _ in range(400)])
        m = law > 0
        chi = float((((C - Mr * law) ** 2)[m] / (Mr * law[m])).sum())
        r = dict(aer_shots=Mr, seed_family=3, tvd=obs, tvd_null_q99=float(np.quantile(null, 0.99)),
                 tvd_ratio=obs / float(np.quantile(null, 0.99)), p_null=(1 + int((null >= obs).sum())) / 401,
                 chi2=chi, p_chi2=float(C2.sf(chi, m.sum() - 1)))
        # pooled with the s2 counts: is the s2 deviation in the same direction?  (cell-wise correlation of residuals)
        C1 = np.sum([L.rec_counts_to_cells(np.load(f)) for f in
                     sorted(glob.glob(os.path.join(L.OUT, "aer", s, lab, "c[0-9]*.npy")))], axis=0)
        M1 = int(C1.sum())
        z1 = (C1 - M1 * law)[m] / np.sqrt(M1 * law[m])
        z2 = (C - Mr * law)[m] / np.sqrt(Mr * law[m])
        r["residual_correlation_with_s2_run"] = float(np.corrcoef(z1, z2)[0, 1])
        key = L.by_label()[lab]["key"]
        r["points"] = {}
        for p in pts:
            if p["setting"] != s or p["label"] != lab:
                continue
            N = int(p["N"])
            T = 20000
            dec = L.crn_decisions([law, C / Mr], N, T, L.seed_of(f"s2crn|{s}|{lab}|{N}"), key=key, infl=True)
            okL, okE = dec[0]["ok"], dec[1]["ok"]
            PL = float(okL.mean())
            sd = L.delta_sd(law, dec[0]["infl_A"], dec[0]["infl_B"], T, Mr, N, PL)[0]
            se = math.sqrt(sd ** 2 + L.paired_se(okE, okL) ** 2)
            dP = float(okE.mean()) - PL
            nt = min(T, Mr // N)
            perm = L.expand_perm(C, np.random.default_rng(L.seed_of(f"s6perm|{s}|{lab}|{N}")))
            dd = L.direct_decisions(perm, N, nt, key=key)
            ka, kd = int(dd["ok"].sum()), int(okL.sum())
            r["points"][str(N)] = dict(P_dmsim=PL, dP_rs=dP, se_total=se, ci95=[dP - 1.96 * se, dP + 1.96 * se],
                                       z=dP / se, p=float(2 * norm.sf(abs(dP) / se)), T_direct=nt,
                                       dP_direct=ka / nt - PL, newcombe95=list(L.newcombe_diff(ka, nt, kd, T)),
                                       fisher_p=float(fisher_exact([[ka, nt - ka], [kd, T - kd]])[1]))
        res[f"{s}|{lab}"] = r
        print(json.dumps(r, indent=0), flush=True)
    L.dumpj(dict(replicates=res, seconds=time.time() - t0), os.path.join(L.OUT, "s6_replicate.json"))


if __name__ == "__main__":
    main()
