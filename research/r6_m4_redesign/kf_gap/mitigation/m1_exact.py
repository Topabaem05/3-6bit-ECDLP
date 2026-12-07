"""m1_exact.py -- exact (population-level) analysis of key-free common-mode stress families in the r = 11 H-direct
design (no Monte Carlo).  For every family and eps on a grid it computes, from the exact laws:

  * the f-maximiser label set of every circuit (key e = 1..10) under the frozen rule-S statistic;
  * per key: eps_flip (first grid eps where the true key is no longer a strict f-maximiser) and the label that takes over;
  * frame condition NCW (THEOREM_FRAME.md): W(d, c) = {m(d) != d and m(c d) = c m(d)} with m = unique f-maximiser;
    P_c(W) for c uniform on {2..10}; and whether every circuit's maximiser lies in {own key, lambda} (label-constant);
  * 2-frame JOINT statistic (sum over frames, equal shots): joint maximiser argmax_j g_d(j) + g_{cd}(c j); fraction of
    (d, c) where it is a wrong key (the joint test is then not protected by frames);
  * register-order frame (inversion): W_inv(d) = {m(d) != d and m'(d^-1) = m(d)^-1} with m' = maximiser of the
    swapped-order circuit (b register measured first: the mechanism then acts as u <- pi(v));
  * KAT exposure proxy: the largest wrong-label margin of any target while BOTH KATs (2, 3) still have their own key
    as strict maximiser (and the same for candidate KAT sets);
  * KF: mutual information of the stressed KF law and its f-maximiser.

Usage: python -I -B m1_exact.py out/m1_exact.json
"""
from __future__ import annotations

import sys
import os
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mlib as M  # noqa: E402

EPS = np.round(np.arange(0.0, 0.5001, 0.005), 3)


def families():
    fams = ["N1", "N2", "N1bit"]
    for a in range(16):
        for b in range(16):
            if (a, b) in ((1, 0), (15, 0)):
                continue                       # = N1, N2
            fams.append(f"map:{a},{b}")
    return fams


def analyse(rs, fam, setting="K-median"):
    T = {e: M.target_law(e, setting) for e in M.KEYS}
    G = {}          # eps -> (10 circuits, 10 labels) E f
    Gs = {}         # swapped-order circuits (mechanism acts as u <- pi(v))
    if fam == "N1bit":
        for eps in EPS:
            G[eps] = np.array([M.Ef(rs, M.stress(T[e], fam, eps)) for e in M.KEYS])
    else:
        pi = M.family_pi(fam)
        K = M.map_kernel(pi)
        Ks = np.zeros((256, 256))
        for x in range(256):
            v = x % 16
            Ks[x, 16 * int(pi[v]) + v] = 1.0
        E0 = np.array([rs.f @ T[e] for e in M.KEYS])
        E1 = np.array([rs.f @ (T[e] @ K) for e in M.KEYS])
        E1s = np.array([rs.f @ (T[e] @ Ks) for e in M.KEYS])
        for eps in EPS:
            G[eps] = (1 - eps) * E0 + eps * E1
            Gs[eps] = (1 - eps) * E0 + eps * E1s
    res = dict(family=fam)
    # unique maximiser per circuit (0 = tie)
    def umax(g):
        o = np.argsort(-g)
        return int(o[0] + 1) if g[o[0]] - g[o[1]] > 1e-12 * max(1, abs(g[o[0]])) else 0

    flip = {}
    for d in M.KEYS:
        fe, lab = None, None
        for eps in EPS:
            g = G[eps][d - 1]
            if umax(g) != d:
                fe = float(eps)
                lab = umax(g)
                break
        flip[d] = (fe, lab)
    res["eps_flip"] = {str(d): flip[d][0] for d in M.KEYS}
    res["label_at_flip"] = {str(d): flip[d][1] for d in M.KEYS}
    lam_inf = [umax(M.Ef(rs, M.stress(T[e], fam, 1.0))) for e in M.KEYS]
    res["lambda_eps1"] = lam_inf
    # frames
    pW_max, label_const, joint_wrong, n_cases, inv_W = 0.0, True, 0, 0, 0
    worst = None
    for eps in EPS:
        m = [umax(G[eps][e - 1]) for e in M.KEYS]
        lamset = set(x for x in lam_inf if x)
        for e in M.KEYS:
            if m[e - 1] not in (e, 0) and m[e - 1] not in lamset:
                label_const = False
        for d in M.KEYS:
            if m[d - 1] in (d, 0):
                continue
            w = 0
            for c in range(2, 11):
                cd = (c * d) % 11
                if m[cd - 1] == (c * m[d - 1]) % 11:
                    w += 1
            p = w / 9
            if p > pW_max:
                pW_max, worst = p, dict(eps=float(eps), d=d, m_d=m[d - 1], n_c=w)
            if fam != "N1bit":
                ms = umax(Gs[eps][M.INV[d] - 1])          # swapped-order circuit for Q: law of key d^-1 circuit
                if ms != 0 and ms == M.INV[m[d - 1]]:
                    inv_W += 1
        for d in M.KEYS:
            for c in range(2, 11):
                cd = (c * d) % 11
                Sj = G[eps][d - 1] + G[eps][cd - 1][[(c * j) % 11 - 1 for j in M.KEYS]]
                n_cases += 1
                if umax(Sj) not in (d, 0):
                    joint_wrong += 1
    res["frames_pW_max"] = pW_max
    res["frames_pW_worst_case"] = worst
    res["label_constant"] = label_const
    res["joint2_wrong_fraction"] = joint_wrong / n_cases
    res["inversion_W_cases"] = inv_W
    # KAT exposure proxy: max over eps of (max wrong margin among targets) subject to KATs strict-correct
    def margins(eps):
        g = G[eps]
        own = np.array([g[e - 1][e - 1] - np.max(np.delete(g[e - 1], e - 1)) for e in M.KEYS])   # >0 correct
        wrong = np.array([np.max(np.delete(g[e - 1], e - 1)) - g[e - 1][e - 1] for e in M.KEYS])  # >0 wrong max
        return own, wrong
    expo = {}
    for kats in ((2, 3), (2, 3, 7), (2, 3, 4), (2, 3, 4, 7), (2, 3, 5, 7)):
        best = (0.0, None)
        for eps in EPS:
            own, wrong = margins(eps)
            kat_min = min(own[k - 1] for k in kats)
            if kat_min <= 0:
                continue
            tw = max((wrong[d - 1], d) for d in M.KEYS if d not in kats)
            score = min(tw[0], kat_min)
            if score > best[0]:
                best = (float(score), dict(eps=float(eps), target=tw[1], target_wrong_margin=float(tw[0]),
                                           kat_min_own_margin=float(kat_min)))
        expo[",".join(map(str, kats))] = dict(score=best[0], at=best[1])
    res["kat_exposure"] = expo
    # KF
    kf = M.kf_law(setting)
    res["kf_mi_nats"] = {f"{e:.2f}": M.mutual_info(M.stress(kf, fam, e)) for e in (0.05, 0.1, 0.2, 0.3)}
    return res


def main(out):
    t0 = time.time()
    S, rs = M.load_rule()
    rows = []
    for i, fam in enumerate(families()):
        rows.append(analyse(rs, fam))
        if i % 25 == 0:
            print(i, fam, round(time.time() - t0, 1), flush=True)
    summ = dict(
        n_families=len(rows),
        n_label_constant=sum(r["label_constant"] for r in rows),
        frames_pW_max_over_families=max(r["frames_pW_max"] for r in rows),
        families_with_pW_gt0=[(r["family"], r["frames_pW_max"], r["frames_pW_worst_case"]) for r in rows
                              if r["frames_pW_max"] > 0],
        joint2_wrong_fraction_max=max(r["joint2_wrong_fraction"] for r in rows),
        joint2_wrong_fraction_N1N2=[r["joint2_wrong_fraction"] for r in rows[:2]],
        inversion_W_N1N2=[r["inversion_W_cases"] for r in rows[:2]],
        kat_exposure_top=sorted(([r["family"], r["kat_exposure"]["2,3"]["score"], r["kat_exposure"]["2,3"]["at"]]
                                 for r in rows), key=lambda x: -x[1])[:15],
    )
    for kats in rows[0]["kat_exposure"]:
        summ[f"kat_exposure_max_{kats}"] = max(r["kat_exposure"][kats]["score"] for r in rows)
        summ[f"kat_exposure_n_pos_{kats}"] = sum(r["kat_exposure"][kats]["score"] > 0 for r in rows)
    M.dumpj(dict(eps_grid=EPS.tolist(), setting="K-median", summary=summ, rows=rows,
                 seconds=round(time.time() - t0, 1)), out)
    print(summ, flush=True)


if __name__ == "__main__":
    main(sys.argv[1])
