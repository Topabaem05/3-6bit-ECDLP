"""s8_prejob_replicate -- fresh-seed replication (seed family 4) of the pre-job config with the smallest TVD p in s3.
Usage: python -I s8_prejob_replicate.py M chunk mech setting circuit
"""
import json
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hplib as L  # noqa: E402
import prejob_aer as PA  # noqa: E402
import s3_prejob as S3  # noqa: E402

H = L.H


def main():
    M, chunk = int(float(sys.argv[1])), int(float(sys.argv[2]))
    mech, s, cid = sys.argv[3], sys.argv[4], sys.argv[5]
    t0 = time.time()
    _, camp = S3.prejob_module()
    circ = S3.circuits(camp)
    i = [(m, ss, c) for m, ss, c, _ in S3.configs()].index((mech, s, cid))
    qc, info = PA.aer_circuit_phys(circ[cid]["ops"], L.SETTINGS[s], S3.MECHS[mech])
    C = np.zeros(256, np.int64)
    k = 0
    while C.sum() < M:
        n = min(chunk, M - int(C.sum()))
        C += L.rec_counts_to_cells(L.run_aer_counts(qc, n, L.aer_seed(i, k, family=4), threads=1))
        k += 1
    P, _ = S3.physlib()
    import w8lib as W8L
    law = P.law(W8L.load_qasm_ops(circ[cid]["path"])[0], s, P.PhysExtra(**S3.MECHS[mech])).ravel()
    law = law / law.sum()
    rng = np.random.default_rng(L.seed_of(f"s8|{mech}|{s}|{cid}"))
    obs = H.tvd(C / M, law)
    null = np.array([H.tvd(rng.multinomial(M, law) / M, law) for _ in range(400)])
    from scipy.stats import chi2 as C2
    Ex = M * law
    m = Ex >= 5
    Ob, Eb = np.r_[C[m], C[~m].sum()], np.r_[Ex[m], Ex[~m].sum()]
    keep = Eb > 0
    chi = float((((Ob - Eb) ** 2)[keep] / Eb[keep]).sum())
    rules = camp["calibration_prejob"]["rules"]
    PJ, _ = S3.prejob_module()
    rr = {}
    for r, rv in rules.items():
        if rv["circuit"] != cid:
            continue
        h = np.asarray(PJ.STATS[r](), np.int64)
        pa, pe = S3.h_pmf(C / M, h), S3.h_pmf(law, h)
        ma, me = float((np.arange(len(pa)) * pa).sum()), float((np.arange(len(pe)) * pe).sum())
        va = float(((np.arange(len(pa)) - ma) ** 2 * pa).sum())
        rr[r] = dict(per_shot_mean_aer=ma, per_shot_mean_exact=me, z_mean=(ma - me) / np.sqrt(va / M),
                     P_exceed_aer=S3.p_exceed(pa, int(rv["count_threshold"])),
                     P_exceed_exact=S3.p_exceed(pe, int(rv["count_threshold"])))
    out = dict(config=f"{mech}|{s}|{cid}", seed_family=4, aer_shots=int(C.sum()), tvd=obs,
               tvd_ratio_to_q99=obs / float(np.quantile(null, 0.99)), tvd_p_null=(1 + int((null >= obs).sum())) / 401,
               chi2=chi, df=int(keep.sum() - 1), p_chi2=float(C2.sf(chi, keep.sum() - 1)), rules=rr,
               seconds=round(time.time() - t0, 1))
    L.dumpj(out, os.path.join(L.OUT, "s8_prejob_replicate.json"))
    print(json.dumps(out, indent=0))


if __name__ == "__main__":
    main()
