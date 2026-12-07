"""s2_laws.py -- exact noisy laws (R1 dmsim.BranchDM, SPEC section 6 model, 9 settings) of the per-KEY circuits of
both designs and of the key-free controls, KEY-indexed; multiset check against the delivered law files (in memory);
population diagnostics (eta*, rule S v3 class-(ii) margin and growth with the design's visibilities, KF dependence).

Files written (operator/referee side; KEY-indexed, no file IDs):
  out/laws_ldirect_by_key.npz   'd<key>|<setting>' (key 1..10), 'KF|<setting>' (KF-L), 'KF0|<setting>' (KF0-L)
  out/laws_hdirect_by_key.npz   'd<key>|<setting>', 'KF|<setting>' (the delivered H-direct KF, rebuilt by kf_build)
  out/s2_laws.json              aggregates / KEY order
Run: OMP_NUM_THREADS=2 /Users/topamini/code/양자연구/.venv/bin/python -I -B s2_laws.py
"""
import sys

sys.dont_write_bytecode = True
import os  # noqa: E402
import time  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402

import ldlib as LD  # noqa: E402

L8, KB = LD.L8, LD.KB
DEC_SHA = "55ac402a61a0b7f0be34cde0ab0d1beeab1404d94a107c193f313069505dad96"
D = LD.load_mod(os.path.join(LD.R6, "w2_decoder", "decoder.py"), "w2_decoder_r9", DEC_SHA)
N_T = 8192


def multiset_check(mine, delivered):
    """mine, delivered: lists of 256-vectors (unlabelled).  Returns (max over delivered of min over mine of max|diff|,
    bijective match by greedy nearest)."""
    mine = [np.asarray(m, float).ravel() for m in mine]
    left = list(range(len(mine)))
    worst = 0.0
    for P in delivered:
        P = np.asarray(P, float).ravel()
        diffs = [float(np.abs(P - mine[i]).max()) for i in left]
        j = int(np.argmin(diffs))
        worst = max(worst, diffs[j])
        left.pop(j)
    return worst, len(left) == 0


def main():
    t0 = time.time()
    circ = LD.loadj(os.path.join(LD.OUT, "circuits_by_key.json"))
    kfo = LD.loadj(os.path.join(LD.OUT, "kf_ldirect_ops.json"))
    kfH, _ = KB.build_kf()
    res = dict(note="KEY order d = 1..10; no file IDs", designs={})
    for des in ("L", "H"):
        name = LD.DESIGNS[des]
        rs = LD.WL.rule(name)[1]
        ops = {f"d{d}": L8.to_ops(circ[des][f"d{d}"]) for d in LD.KEYS}
        if des == "L":
            ops["KF"] = L8.to_ops(kfo["kf_l"])
            ops["KF0"] = L8.to_ops(kfo["kf0_l"])
        else:
            ops["KF"] = kfH
        laws, dur = {}, {}
        for s in LD.SETTINGS:
            for k, o in ops.items():
                P, du = L8.dm_law(o, s)
                assert abs(P.sum() - 1) < 1e-9 and P.min() > -1e-12
                laws[f"{k}|{s}"] = P
                dur[f"{k}|{s}"] = du * 1e6
            print(name, s, "laws done", round(time.time() - t0, 1), flush=True)
        np.savez_compressed(LD.LAWS_FILE[des], **laws)
        # multiset check against the delivered laws (in memory; no ID handled with a key)
        if des == "L":
            z = np.load(os.path.join(LD.W8, "out", "ldirect_laws_dmsim.npz"))
            ms = {}
            for s in LD.SETTINGS:
                deliv = [z[f] for f in z.files if f.endswith("|" + s)]
                mine = [laws[f"d{d}|{s}"] for d in LD.KEYS] + [laws[f"d{k}|{s}"] for k in LD.KAT_KEYS]
                ms[s] = multiset_check(mine, deliv) + (len(deliv),)
        else:
            z = np.load(os.path.join(LD.W8, "out", "laws_dmsim.npz"))
            ms = {}
            for s in LD.SETTINGS:
                deliv = [z[f] for f in z.files if f.endswith("|" + s) and not f.startswith("CAL")]
                mine = [laws[f"d{d}|{s}"] for d in LD.KEYS] + [laws[f"d{k}|{s}"] for k in LD.KAT_KEYS] + \
                       [laws[f"KF|{s}"]]
                ms[s] = multiset_check(mine, deliv) + (len(deliv),)
        rows = {}
        for s in LD.SETTINGS:
            eta, mar, marj, gro, lim = [], [], [], [], []
            for d in LD.KEYS:
                P = laws[f"d{d}|{s}"]
                pr = D.projection(P, 4, 4)
                eta.append(float(pr["eta_star"][d]))
                lim.append(int(pr["limit_decision"]) == d)
                m, j = rs.margins(P.ravel(), d)
                mar.append(m)
                marj.append(j)
                gro.append(rs.growth(P.ravel(), d))
            Pk = laws[f"KF|{s}"]
            Ef = rs.f @ Pk.ravel()
            advs = [min(float(Ef[j] - Ef[i]) for i in range(10) if i != j) for j in range(10)]
            gk = [rs.growth(Pk.ravel(), d) for d in LD.KEYS]
            mi = L8.mutual_information(Pk)
            row = dict(eta_star_by_key=eta, eta_star_min=min(eta), eta_star_max=max(eta),
                       w2_limit_decision_correct=sum(lim),
                       rule_s_v3_margin_by_key=mar, rule_s_v3_margin_argmin_by_key=marj,
                       rule_s_v3_margin_min=min(mar), class_ii_all_keys=bool(min(mar) > 0),
                       rule_s_v3_growth_by_key=gro, rule_s_v3_growth_min=min(gro),
                       naive_N_threshold_alpha1_over_growth=(float(rs.thr1 / min(gro)) if min(gro) > 0 else None),
                       kf_mi_nats_per_shot=mi, kf_tvd_to_product=L8.product_tvd(Pk), kf_N_times_mi_8192=N_T * mi,
                       kf_max_key_pair_advantage=max(advs), kf_max_key_pair_advantage_key=int(np.argmax(advs)) + 1,
                       kf_max_growth_any_key=max(gk),
                       duration_us_targets=[min(dur[f"d{d}|{s}"] for d in LD.KEYS), max(dur[f"d{d}|{s}"] for d in LD.KEYS)],
                       duration_us_kf=dur[f"KF|{s}"],
                       delivered_multiset_max_abs_diff=ms[s][0], delivered_multiset_bijective=bool(ms[s][1]),
                       delivered_n=ms[s][2])
            if des == "L":
                P0 = laws[f"KF0|{s}"]
                pl = float(P0.ravel() @ LD.KG.np.asarray(
                    ((np.arange(256) >> 4)[:, None] == np.array([8, 12, 14, 15])[None, :]).any(1)
                    & ((np.arange(256) & 15) == 15), float))
                row.update(kf0_mi_nats_per_shot=L8.mutual_information(P0), kf0_p00=float(P0.ravel()[0]),
                           kf0_s_leak_prob_per_shot=pl)
            rows[s] = row
            print(name, s, "eta*", round(min(eta), 4), "-", round(max(eta), 4), "margin min", round(min(mar), 5),
                  "growth min", round(min(gro), 6), "KF MI", f"{mi:.2e}", "KF adv", f"{max(advs):.2e}",
                  "multiset", f"{ms[s][0]:.1e}", ms[s][1], flush=True)
        res["designs"][name] = dict(settings=rows, n_laws=len(laws),
                                    laws_file=os.path.relpath(LD.LAWS_FILE[des], HERE))
    res["sec"] = round(time.time() - t0, 1)
    LD.dumpj(res, os.path.join(LD.OUT, "s2_laws.json"))
    print("done", res["sec"], "s")


if __name__ == "__main__":
    main()
