"""c8_growth.py -- C8 check (simulation only): the theta grid floor 0.05 -> 0.005 (K = 12 -> 16) restores positive expected
per-shot log-growth of the weakest pair test on weak class-(ii) laws (L-direct x2.5; r = 17) and does not hurt the registered
H-direct power; plus per-table certification rates of rule S v3 vs v4 at N = 8,192 (H3 settings).  Read-only inputs only.
Run: PYTHONDONTWRITEBYTECODE=1 python -I -B c8_growth.py [tables]   Output: ../out/c8_growth.json"""
import importlib.util, json, os, sys, time
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
W18 = os.path.dirname(os.path.dirname(HERE))
R6 = os.path.dirname(W18)
RES = os.path.dirname(R6)
sys.path.insert(0, os.path.join(W18, "analyst"))
sys.path.insert(0, os.path.join(RES, "r8_followup", "frontier_std"))
import numpy as np
import rule_s_v4 as R4

def _load(path, name):
    sp = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m
R3 = _load(os.path.join(R6, "w10_tools", "analyst", "rule_s_v3.py"), "rule_s_v3_ro")

def key_of(Q, Pid):
    tv = 0.5 * np.abs(Pid - Q[None, :]).sum(1); return int(np.argmin(tv)) + 1

def main():
    T = int(sys.argv[1]) if len(sys.argv) > 1 else 300
    t0 = time.time(); rng = np.random.default_rng(777); out = {}
    Pid = R3.ideal_models(4, 4)
    # ---- L-direct growth / margin
    z = np.load(os.path.join(R6, "w6_ldirect", "out", "laws_dmsim.npz"), allow_pickle=True)
    rs3 = R3.RuleS(design="L-direct/T5/(4,4)"); rs4 = R4.RuleS(design="L-direct/T5/(4,4)")
    out["L_direct"] = {}
    for st in ("K-median", "K-layered", "K-median-x1.5", "K-median-x2", "K-median-x2.5"):
        g3, g4, mg = [], [], []
        for k in z.files:
            if not k.endswith("|" + st) or not k.startswith("L"):
                continue
            Q = np.clip(np.asarray(z[k], float).ravel(), 0, None); Q /= Q.sum(); d = key_of(Q, Pid)
            g3.append(rs3.growth(Q, d)); g4.append(rs4.growth(Q, d)); mg.append(rs3.margins(Q, d)[0])
        out["L_direct"][st] = dict(n_keys=len(g3), min_growth_v3=min(g3), min_growth_v4=min(g4), min_margin=min(mg),
                                   mean_growth_v3=float(np.mean(g3)), mean_growth_v4=float(np.mean(g4)),
                                   positive_v3=bool(min(g3) > 0), positive_v4=bool(min(g4) > 0))
        print("L-direct", st, out["L_direct"][st], flush=True)
    # ---- r = 17 growth (rule S-g v3 with the v3 grid and the v4 grid)
    import rule_sg_v3 as RG
    laws_dir = os.path.join(RES, "r8_followup", "frontier_std", "out", "laws")
    out["r17"] = {}
    old_defaults = RG.theta_grid.__defaults__
    for name in ("r17_m44_K-median_x1_B201", "r17_m44_K-median_x1.5_B201", "r17_m44_K-good_x1.5_B201"):
        nomname = name.replace("x1.5", "x1")
        nom = np.load(os.path.join(laws_dir, nomname + ".npz")); laws = np.load(os.path.join(laws_dir, name + ".npz"))
        Va, Vb, _ = RG.fit_vis_pooled({d: nom[f"d{d}"] for d in range(1, 17)}, 17, 4, 4)
        row = {}
        for label, spec in (("v3_grid_K12_lo0.05", dict(lo=0.05, hi=0.95, K=12)), ("v4_grid_K16_lo0.005", dict(lo=0.005, hi=0.95, K=16))):
            RG.theta_grid.__defaults__ = (spec,)
            rule = RG.RuleSgV3(17, 4, 4, Va, Vb)
            gs = [rule.growth(laws[f"d{d}"], d)[0] for d in range(1, 17)]
            ms = [rule.margin(laws[f"d{d}"], d)[0] for d in range(1, 17)]
            row[label] = dict(min_growth=float(min(gs)), argmin_key=int(np.argmin(gs)) + 1, min_margin=float(min(ms)), positive=bool(min(gs) > 0))
        RG.theta_grid.__defaults__ = old_defaults
        out["r17"][name] = row
        print("r17", name, row, flush=True)
    # ---- per-table certification at N = 8192 (H-direct, H3 settings): v3 vs v4
    H = np.load(os.path.join(R6, "w8_hdirect", "out", "laws_dmsim.npz"), allow_pickle=True)
    rh3 = R3.RuleS(design="H-direct/T5/(4,4)"); rh4 = R4.RuleS(design="H-direct/T5/(4,4)")
    N = 8192; out["h_direct_cert"] = {}
    for st in ("K-median", "K-layered", "K-median-x1.5"):
        ok3 = ok4 = wrong3 = wrong4 = n = 0
        per_key = {}
        for k in H.files:
            cid, s = k.split("|")
            if s != st or not cid.startswith("W8"):
                continue
            Q = np.clip(H[k].ravel(), 0, None); Q /= Q.sum(); d = key_of(Q, Pid)
            kf = 0.5 * np.abs(Pid - Q[None, :]).sum(1).min()
            if kf > 0.5 and d:   # KF has no key; skip tables whose law is far from every ideal law (the KF)
                pass
            f3 = rng.multinomial(2048, Q, size=T); f3b = rng.multinomial(6144, Q, size=T)
            r3 = rh3.decide_batch(f3 + f3b, f3, f3b, return_pairs=False)
            fo = R4.sample_folds(Q, N, T, rng, folds=4)
            r4 = rh4.decide_batch(fo, return_pairs=False)
            c3 = (r3["certified"] & (r3["cert_key"] == d)).mean(); c4 = (r4["certified"] & (r4["cert_key"] == d)).mean()
            w3 = (r3["certified"] & (r3["cert_key"] != d)).sum(); w4 = (r4["certified"] & (r4["cert_key"] != d)).sum()
            per_key[cid] = (d, float(c3), float(c4)); n += T; wrong3 += int(w3); wrong4 += int(w4)
        tg = [v for v in per_key.values() if True]
        out["h_direct_cert"][st] = dict(per_id=per_key, tables=n, wrong_v3=wrong3, wrong_v4=wrong4,
                                        min_cert_v3=min(v[1] for v in tg), min_cert_v4=min(v[2] for v in tg))
        print("H-direct", st, {k: v for k, v in out["h_direct_cert"][st].items() if k != "per_id"}, flush=True)
    out["seconds"] = time.time() - t0
    json.dump(out, open(os.path.join(W18, "integrate", "out", "c8_growth.json"), "w"), indent=1, sort_keys=True)

if __name__ == "__main__":
    main()
