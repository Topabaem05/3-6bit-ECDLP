"""s6_aer_check.py -- rule-S P(cert) on X1's Aer counts vs the dmsim laws (MILESTONE_H H7 input; task item 7).

Simulation only.  X1 re-simulated the 13 delivered circuits with qiskit-aer (density matrix, explicit noise
instructions, ancilla-coin readout; not dmsim): 10^6 shots per circuit in K-median, K-layered, K-median x1.5
(w8_hdirect/out/aer_counts.npz).  Here, per circuit and setting:
  * eta*: W2 projection (product background) of the Aer empirical law vs the dmsim law; |delta eta| (H7: <= 0.005);
  * rule S v3 (pinned) P(certify the true key) at the campaign N = 8,192 and on an N grid; the "steep region" is every
    grid N where the dmsim P lies in [0.2, 0.9]; |delta P| (H7: <= 0.05).  Tables are drawn per shot with COMMON random
    numbers (the same uniforms through the two inverse CDFs), T tables per point;
  * KF: P(KF alarm) at 8,192 for both laws;
  * campaign level: the frozen protocol (w11sim) with the 13 circuits' Aer empirical laws (CAL laws from dmsim, X1 ran
    no Aer CAL) vs the dmsim laws, same seeds: P(success).
Note: the Aer law is a 10^6-shot empirical histogram (bootstrap); its own sampling error is included in delta P.
Output: out/s6_aer_check.json (role/key-indexed aggregates; no file IDs)
Run: OMP_NUM_THREADS=1 /Users/topamini/code/양자연구/.venv/bin/python -I s6_aer_check.py [workers] [T] [T_campaign]
"""
import os
import sys
import time
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402
import w11lib as L  # noqa: E402
import w11sim as WS  # noqa: E402

SETS = ["K-median", "K-layered", "K-median-x1.5"]
NGRID = [256, 384, 512, 640, 768, 896, 1024, 1280, 1536, 1792, 2048, 2560, 3072, 4096, 6144, 8192]
_CTX = {}


def ctx():
    if not _CTX:
        c, sha = WS.load_campaign()
        _CTX.update(c=c, sha=sha, laws=WS.Laws("x1"), rs=L.rule()[1],
                    aer=np.load(os.path.join(L.W8, "out", "aer_counts.npz")))
    return _CTX


def aer_law(cid, setting):
    a = np.asarray(ctx()["aer"][f"{cid}|{setting}"], float).ravel()
    return a / a.sum(), int(a.sum())


def pcert(rs, P1, P2, N, T, seed, target_key):
    """P(certify target_key) [or P(KF alarm) if target_key is None] for two laws with common random numbers."""
    rng = np.random.default_rng(seed)
    hits = [0, 0]
    m0 = (np.arange(N) % rs.split_den) < rs.split_num
    cdfs = []
    for P in (P1, P2):
        cdf = np.cumsum(P)
        cdfs.append(cdf / cdf[-1])
    done = 0
    while done < T:
        t = min(500, T - done)
        u = rng.random((t, N))
        for i, cdf in enumerate(cdfs):
            cells = np.minimum(np.searchsorted(cdf, u, side="right"), 255)
            full = WS.counts_rows(cells)
            d0 = WS.counts_rows(cells[:, m0])
            r = rs.decide_batch(full, d0, full - d0, return_pairs=False)
            if target_key is None:
                hits[i] += int((r["certified"] | r["indep_reject"]).sum())
            else:
                hits[i] += int((r["cert_key"] == target_key).sum())
        done += t
    return [h / T for h in hits]


def task_file(args):
    cid, setting, T = args
    X = ctx()
    tr = X["laws"].truth[cid]
    role, key = tr["role"], tr["key"]
    Pd = X["laws"].get(cid, role, setting)
    Pa, n_aer = aer_law(cid, setting)
    sys.path.insert(0, os.path.join(L.R6, "w2_decoder"))
    import decoder as D
    rows = []
    if role == "kf":
        pa, pd = pcert(X["rs"], Pa, Pd, 8192, T, L.seed_of(f"s6|kf|{setting}"), None)
        return dict(role=role, key=None, setting=setting, n_aer=n_aer, kf_alarm_aer=pa, kf_alarm_dmsim=pd,
                    tvd=0.5 * float(np.abs(Pa - Pd).sum()))
    ea = D.projection(Pa.reshape(16, 16), 4, 4)["eta_star"][key]
    ed = D.projection(Pd.reshape(16, 16), 4, 4)["eta_star"][key]
    for N in NGRID:
        pa, pd = pcert(X["rs"], Pa, Pd, N, T, L.seed_of(f"s6|{role}|{key}|{setting}|{N}"), key)
        rows.append(dict(N=N, p_aer=pa, p_dmsim=pd, delta=pa - pd))
    steep = [r for r in rows if 0.2 <= r["p_dmsim"] <= 0.9]
    return dict(role=role, key=key, setting=setting, n_aer=n_aer, eta_aer=ea, eta_dmsim=ed, delta_eta=ea - ed,
                tvd=0.5 * float(np.abs(Pa - Pd).sum()), grid=rows, steep_points=len(steep),
                max_abs_delta_steep=max([abs(r["delta"]) for r in steep], default=None),
                delta_at_8192=next(r["delta"] for r in rows if r["N"] == 8192),
                p_dmsim_at_8192=next(r["p_dmsim"] for r in rows if r["N"] == 8192))


def task_campaign(args):
    setting, T, which = args
    X = ctx()
    law_fn = None
    if which == "aer":
        def law_fn(cid, role, job, s):
            return aer_law(cid, s)[0] if role in ("target", "kat", "kf") else None
    b = WS.run_batch(X["c"], X["laws"], setting, T, f"s6camp|{X['sha'][:16]}|{setting}", X["rs"], law_fn=law_fn)
    return setting, which, int((b["outcome"] == "success").sum()), T, int(b["n_false_raw"].sum()), int((~b["run_b"]).sum())


def main():
    nw = int(sys.argv[1]) if len(sys.argv) > 1 else 8
    T = int(sys.argv[2]) if len(sys.argv) > 2 else 2000
    TC = int(sys.argv[3]) if len(sys.argv) > 3 else 2000
    t0 = time.time()
    X = ctx()
    ids = sorted(X["laws"].truth)
    jobs = [(cid, s, T) for cid in ids for s in SETS]
    with Pool(nw) as pool:
        rows = pool.map(task_file, jobs, chunksize=1)
        camp = pool.map(task_campaign, [(s, TC, w) for s in SETS for w in ("aer", "dmsim")])
    # aggregate in KEY order (no IDs)
    per = {}
    for s in SETS:
        tg = sorted([r for r in rows if r["setting"] == s and r["role"] == "target"], key=lambda r: r["key"])
        kt = sorted([r for r in rows if r["setting"] == s and r["role"] == "kat"], key=lambda r: r["key"])
        kf = [r for r in rows if r["setting"] == s and r["role"] == "kf"][0]
        allr = tg + kt
        per[s] = dict(
            targets_in_key_order=[dict(key=r["key"], delta_eta=r["delta_eta"], eta_dmsim=r["eta_dmsim"],
                                       delta_at_8192=r["delta_at_8192"], p_dmsim_at_8192=r["p_dmsim_at_8192"],
                                       steep_points=r["steep_points"], max_abs_delta_steep=r["max_abs_delta_steep"],
                                       tvd=r["tvd"], grid=r["grid"]) for r in tg],
            kats_in_key_order=[dict(key=r["key"], delta_eta=r["delta_eta"], delta_at_8192=r["delta_at_8192"],
                                    max_abs_delta_steep=r["max_abs_delta_steep"], steep_points=r["steep_points"])
                               for r in kt],
            max_abs_delta_eta=max(abs(r["delta_eta"]) for r in allr),
            max_abs_delta_p_at_8192=max(abs(r["delta_at_8192"]) for r in allr),
            max_abs_delta_p_steep=max(r["max_abs_delta_steep"] for r in allr if r["max_abs_delta_steep"] is not None),
            n_steep_points=sum(r["steep_points"] for r in allr),
            kf=dict(alarm_aer=kf["kf_alarm_aer"], alarm_dmsim=kf["kf_alarm_dmsim"], tvd=kf["tvd"]),
            campaign={w: dict(success=succ, trials=tt, false_raw=fr, stop_at_A=sa)
                      for (ss, w, succ, tt, fr, sa) in camp if ss == s})
        print(s, "max|deta|", round(per[s]["max_abs_delta_eta"], 5), "max|dP| 8192", per[s]["max_abs_delta_p_at_8192"],
              "max|dP| steep", round(per[s]["max_abs_delta_p_steep"], 4), "pts", per[s]["n_steep_points"], "KF", per[s]["kf"],
              "campaign", per[s]["campaign"], flush=True)
    out = dict(campaign_sha256=X["sha"], settings=SETS, N_grid=NGRID, tables_per_point=T, campaign_trials=TC,
               per_setting=per,
               h7_like=dict(max_abs_delta_eta=max(v["max_abs_delta_eta"] for v in per.values()),
                            max_abs_delta_p_at_8192=max(v["max_abs_delta_p_at_8192"] for v in per.values()),
                            max_abs_delta_p_steep=max(v["max_abs_delta_p_steep"] for v in per.values()),
                            thresholds=dict(eta=0.005, p=0.05)),
               note=("Aer = X1's qiskit-aer counts (10^6 shots, same noise-model definition, different simulator); delta "
                     "includes the bootstrap error of the 10^6-shot histogram.  This is an input to H7, which an "
                     "independent verifier must re-run with its own Aer circuits."),
               sec=round(time.time() - t0, 1))
    L.dumpj(out, os.path.join(L.OUT, "s6_aer_check.json"))
    print("H7-like", out["h7_like"], "| sec", out["sec"])


if __name__ == "__main__":
    main()
