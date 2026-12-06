"""vp3_margins.py -- class-(ii) membership of the "other-key noisy circuit" null: margins min_j E_Q[f_e - f_j] of the
FROZEN statistic (own implementation vp_rule.py) on exact laws of the milestone design L-direct / T5 / (4,4).

Law sources
  (a) W4 out/s2_noise.npz  (dmsim; 10 keys x 6 SPEC settings)
  (b) W6b out/laws_dmsim.npz (dmsim; 12 delivered files x 9 settings).  The file -> key map is derived WITHOUT the
      sealed manifest: each file's K-median law is matched to the W4 K-median laws (identical ops => identical law).
  (c) W6a out/s4_ldirect_laws.npz (dmsim; K-median x1.5 .. x4)
  (d) OWN recomputation of selected laws with V-eval's independent exact density-matrix code (vlib.dm_branches, NOT dmsim)
      from the delivered QASM3 files, for the degradation scenarios (definition: every error x f, T1, T2 / f, e_ro capped 0.5).
Also: margins of the SPEC default g (ideal posterior), the f-maximiser of product-of-marginals laws (informational,
class (i) covers them), and the a/b swap (law Q_d o s vs Q_{d^-1}).
Run: /Users/topamini/code/양자연구/.venv/bin/python -I vp3_margins.py [workers]
"""
import json
import os
import sys
import time
from multiprocessing import Pool

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import vp_rule as V  # noqa: E402

BASE = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
W4 = f"{BASE}/w4_eval/out/s2_noise.npz"
W6B = f"{BASE}/w6_ldirect/out/laws_dmsim.npz"
W6A = f"{BASE}/w6_rigorous/out/s4_ldirect_laws.npz"
SETS6 = ["K-median", "K-layered", "K-good", "K-slow", "K-mcm3", "K-mcm5"]
SCEN = {"K-median-x1.5": 1.5, "K-median-x2": 2.0, "K-median-x2.5": 2.5, "K-median-x3": 3.0, "K-median-x4": 4.0}


def inv(d):
    return pow(d, -1, 11)


def own_dm(args):
    fid, sc = args
    sys.path.insert(0, f"{BASE}/verification/v_eval")
    import vlib  # V-eval's own exact DM (not dmsim)
    ops, phys, _ = vlib.load_qasm(f"{BASE}/w6_ldirect/qasm/{fid}.qasm")
    prm = dict(vlib.SETTINGS["K-median"])
    f = SCEN.get(sc, 1.0)
    if f != 1.0:
        prm.update(e1=prm["e1"] * f, e2=prm["e2"] * f, e_ro=min(0.5, prm["e_ro"] * f), T1=prm["T1"] / f, T2=prm["T2"] / f)
    p256, dur = vlib.dm_branches(ops, prm)
    return fid, sc, vlib.rec_to_uv(p256, 4, 4), dur


def main():
    nw = int(sys.argv[1]) if len(sys.argv) > 1 else 8
    t0 = time.time()
    rs = V.MyRuleS()
    z4 = np.load(W4)
    z6b = np.load(W6B)
    z6a = np.load(W6A)
    out = dict(note=__doc__, rows=[], summary={})
    # ---- file -> key map from W4 equality (no sealed manifest)
    fids = sorted({k.split("|")[0] for k in z6b.keys()})
    fmap = {}
    for fid in fids:
        q = z6b[f"{fid}|K-median"]
        hits = [d for d in range(1, 11) if np.abs(q - z4[f"L-direct|T5|4,4|{d}|K-median"]).max() < 1e-14]
        assert len(hits) == 1, (fid, hits)
        fmap[fid] = hits[0]
    out["file_key_map_from_W4_equality"] = fmap
    # equality of W6b laws with W4 laws on the 6 shared settings
    out["max_diff_W6b_vs_W4"] = max(float(np.abs(z6b[f"{fid}|{st}"] - z4[f"L-direct|T5|4,4|{fmap[fid]}|{st}"]).max())
                                    for fid in fids for st in SETS6)
    out["max_diff_W6b_vs_W6a_x"] = max(float(np.abs(z6b[f"{fid}|{sc}"] - z6a[f"L-direct|T5|4,4|{fmap[fid]}|{sc}"]).max())
                                       for fid in fids for sc in ["K-median-x1.5", "K-median-x2", "K-median-x2.5"])

    def rec(src, name, d, Q):
        mn, arg, mm = rs.margins(Q, d)
        rng_f = float(np.ptp(rs.f))  # statistic range (normaliser used for 'normalised' margins)
        # SPEC default g margins for comparison
        P = rs.ideal
        g = P / P.sum(0, keepdims=True)
        e = g @ Q.ravel()
        gm = np.array([e[d - 1] - e[j] for j in range(10)])
        gm[d - 1] = np.inf
        Qm = Q.reshape(16, 16)
        mi = float(np.sum(np.where(Qm > 0, Qm * np.log(Qm / np.outer(Qm.sum(1), Qm.sum(0))), 0.0)))
        out["rows"].append(dict(src=src, law=name, key=d, margin_min=mn, argmin_j=arg, margin_norm=mn / rng_f,
                                n_neg=int((mm < 0).sum()), g_margin_min=float(gm.min()), g_n_neg=int((gm < 0).sum()),
                                mutual_info=mi))

    for d in range(1, 11):
        for st in SETS6:
            rec("W4", st, d, z4[f"L-direct|T5|4,4|{d}|{st}"])
        for sc in SCEN:
            rec("W6a", sc, d, z6a[f"L-direct|T5|4,4|{d}|{sc}"])
    for fid in fids:
        for st in SETS6 + ["K-median-x1.5", "K-median-x2", "K-median-x2.5"]:
            rec("W6b:" + fid, st, fmap[fid], z6b[f"{fid}|{st}"])
    # ---- own recomputation with V-eval's independent DM
    jobs = [(fid, sc) for fid in fids if fid.startswith("L") and not fid.startswith("LK") for sc in
            ["K-median", "K-median-x2", "K-median-x3", "K-median-x4"]]
    with Pool(nw) as pool:
        res = pool.map(own_dm, jobs)
    own = {}
    dmax = {}
    for fid, sc, Q, dur in res:
        d = fmap[fid]
        own[(d, sc)] = Q
        ref = z4[f"L-direct|T5|4,4|{d}|K-median"] if sc == "K-median" else z6a[f"L-direct|T5|4,4|{d}|{sc}"]
        dmax[sc] = max(dmax.get(sc, 0.0), float(np.abs(Q - ref).max()))
        rec("own-vlibDM:" + fid, sc, d, Q)
    out["own_dm_max_diff_vs_dmsim"] = dmax
    # ---- informational: f-maximiser of product-of-marginals laws and uniform
    info = []
    for d in range(1, 11):
        Q = z4[f"L-direct|T5|4,4|{d}|K-median"]
        P = np.outer(Q.sum(1), Q.sum(0))
        e = rs.f @ P.ravel()
        info.append(dict(key_marginals=d, fmax_key=int(e.argmax() + 1), spread=float(e.max() - e.min())))
    e = rs.f @ np.full(256, 1 / 256)
    out["uniform_E_f_spread"] = float(e.max() - e.min())
    out["product_of_marginals_fmax"] = info
    # ---- a/b swap
    sw = []
    for d in range(1, 11):
        Q = z4[f"L-direct|T5|4,4|{d}|K-median"]
        Qs = Q.T
        mn, arg, mm = rs.margins(Qs, inv(d))
        e = rs.f @ Qs.ravel()
        sw.append(dict(d=d, d_inv=inv(d), fmax_of_swapped=int(e.argmax() + 1), margin_dinv_on_swapped=mn,
                       tvd_swapped_vs_honest_dinv=float(0.5 * np.abs(Qs - z4[f"L-direct|T5|4,4|{inv(d)}|K-median"]).sum()),
                       kl_swapped_vs_honest_dinv=float(np.sum(Qs * np.log(Qs / z4[f"L-direct|T5|4,4|{inv(d)}|K-median"]))),
                       tvd_ideal_swap=float(0.5 * np.abs(V.ideal(d).T - V.ideal(inv(d))).sum())))
    out["swap"] = sw
    # ---- summary per (source, law)
    summ = {}
    for r in out["rows"]:
        k = r["src"].split(":")[0] + "|" + r["law"]
        s = summ.setdefault(k, dict(min_margin=np.inf, keys_neg=0, min_g_margin=np.inf, g_keys_neg=0, min_mi=np.inf,
                                    worst_key=None))
        if r["margin_min"] < s["min_margin"]:
            s["min_margin"] = r["margin_min"]
            s["worst_key"] = r["key"]
        s["keys_neg"] += int(r["margin_min"] < 0)
        s["min_g_margin"] = min(s["min_g_margin"], r["g_margin_min"])
        s["g_keys_neg"] += int(r["g_margin_min"] < 0)
        s["min_mi"] = min(s["min_mi"], r["mutual_info"])
    out["summary"] = summ
    out["sec"] = time.time() - t0
    with open(os.path.join(HERE, "out", "vp3_margins.json"), "w") as fh:
        json.dump(out, fh, indent=1, default=float)
    for k, s in summ.items():
        print(f"{k:32s} min margin {s['min_margin']:+.5f} (key {s['worst_key']}) neg keys {s['keys_neg']:2d} | "
              f"g min {s['min_g_margin']:+.5f} g neg {s['g_keys_neg']:2d} | min MI {s['min_mi']:.2e}")
    print("own DM vs dmsim:", dmax, "W6b vs W4:", out["max_diff_W6b_vs_W4"], "W6b vs W6a:", out["max_diff_W6b_vs_W6a_x"])
    print("map", fmap)
    print("uniform spread", out["uniform_E_f_spread"])
    print("prod fmax", [(r["key_marginals"], r["fmax_key"]) for r in info])
    for r in sw:
        print(r)
    print("sec", out["sec"])


if __name__ == "__main__":
    main()
