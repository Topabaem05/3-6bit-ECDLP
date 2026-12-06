"""e4_laws.py -- own exact laws for the 12 delivered files (+ CALA/CALB) under the SPEC settings and W5 degradations.
Path: own QASM3 walker -> own ASAP schedule (ev2lib.sched) -> exact branch density matrices (V-eval vlib.DM, not dmsim).
Compared with W6b out/laws_dmsim.npz (dmsim) and W4 out/s2_noise.npz.  Also: circuit durations (base K-median and a
pessimistic schedule), class-(ii) margins of the frozen statistic (own rule-S code), W2 eta* (projection).
Output: out/e4_laws.npz (key '<ID>|<setting>' -> 16x16 [u,v]), out/e4_laws.json"""
import json
import os
import sys
import time
from multiprocessing import Pool

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ev2lib as L  # noqa: E402

SETTINGS = ["K-median", "K-layered", "K-good", "K-slow", "K-mcm3", "K-mcm5", "K-median-x1.5", "K-median-x2", "K-median-x2.5"]


def prm_of(s):
    if s.startswith("K-median-x"):
        return L.degraded(float(s.split("x")[-1]))
    return L.SET[s]


def job(args):
    fid, s = args
    path = (L.ROOT + f"/w6_ldirect/qasm/{fid}.qasm") if not fid.startswith("CAL") else (L.ROOT + f"/w7_campaign/circuits/{fid}.qasm")
    ops, _ = L.load_qasm2(path)
    p, dur = L.dm_law(ops, prm_of(s))
    _, dur_p = L.sched(ops, L.SET["K-slow"], pess=True)
    _, dur_pm = L.sched(ops, L.SET["K-median"], pess=True)
    return fid, s, p, dur, dur_p, dur_pm


def main():
    t0 = time.time()
    jobs = [(f, s) for f in L.IDS for s in SETTINGS] + [(c, s) for c in ("CALA", "CALB") for s in ("K-median", "K-layered", "K-good", "K-mcm5")]
    with Pool(12) as pool:
        out = pool.map(job, jobs)
    w6b = np.load(L.ROOT + "/w6_ldirect/out/laws_dmsim.npz")
    w4 = np.load(L.ROOT + "/w4_eval/out/s2_noise.npz")
    e3 = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "e3_C.json")))
    key = e3["summary"]["id_to_key"]
    rs = L.MyRuleS()
    sys.path.insert(0, L.ROOT + "/w2_decoder")
    import decoder as D
    laws, info = {}, {}
    cal = {}
    for fid, s, p, dur, dur_p, dur_pm in out:
        if fid.startswith("CAL"):
            cal[f"{fid}|{s}"] = dict(p256=p.tolist(), duration_us=dur * 1e6, duration_pess_us=dur_p * 1e6,
                                     modal_record=int(np.argmax(p)), p_modal=float(p.max()))
            continue
        P = L.uv_from_rec(p)
        laws[f"{fid}|{s}"] = P
        d = key[fid]
        k4 = f"L-direct|T5|4,4|{d}|{s}"
        mg, arg = rs.margins(P, d)
        pr = D.projection(P, 4, 4)
        info[f"{fid}|{s}"] = dict(key=d, diff_w6b=float(np.abs(P - w6b[f"{fid}|{s}"]).max()),
                                  diff_w4=(float(np.abs(P - w4[k4]).max()) if k4 in w4.files else None),
                                  total=float(P.sum()), duration_us=dur * 1e6, duration_pess_kslow_us=dur_p * 1e6,
                                  duration_pess_kmedian_us=dur_pm * 1e6, margin=mg, margin_argmin=arg,
                                  eta_star=float(pr["eta_star"][d]), limit_decision=int(pr["limit_decision"]))
    np.savez_compressed(os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "e4_laws.npz"), **laws)
    summ = {}
    for s in SETTINGS:
        rows = [info[f"{f}|{s}"] for f in L.IDS]
        summ[s] = dict(max_diff_w6b=max(r["diff_w6b"] for r in rows),
                       max_diff_w4=max((r["diff_w4"] for r in rows if r["diff_w4"] is not None), default=None),
                       min_margin=min(r["margin"] for r in rows), min_margin_file=min(L.IDS, key=lambda f: info[f"{f}|{s}"]["margin"]),
                       eta_star_range=[min(r["eta_star"] for r in rows), max(r["eta_star"] for r in rows)],
                       limit_decision_correct=all(r["limit_decision"] == r["key"] for r in rows),
                       duration_us_range=[min(r["duration_us"] for r in rows), max(r["duration_us"] for r in rows)])
    dur_base = [info[f"{f}|K-median"]["duration_us"] for f in L.IDS]
    dur_pess = [info[f"{f}|K-median"]["duration_pess_kslow_us"] for f in L.IDS]
    res = dict(per_law=info, by_setting=summ, calibration=cal,
               durations=dict(base_kmedian_us=[min(dur_base), max(dur_base)], pess_kslow_barrier_oldff_us=[min(dur_pess), max(dur_pess)],
                              cal_base_us={c: cal[f"{c}|K-median"]["duration_us"] for c in ("CALA", "CALB")},
                              cal_pess_us={c: cal[f"{c}|K-median"]["duration_pess_us"] for c in ("CALA", "CALB")}),
               seconds=time.time() - t0)
    L.dump(res, os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "e4_laws.json"))
    for s in SETTINGS:
        print(s, summ[s])
    print(res["durations"])
    print({k: (v["modal_record"], round(v["p_modal"], 4)) for k, v in cal.items()})


if __name__ == "__main__":
    main()
