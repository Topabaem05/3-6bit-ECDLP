"""s4_cells.py -- choose the worst-case cells for the factorised estimate (kf_gap / stress).

Reads out/s2_margins_fine.npz.  A 'danger' eps is one where some target d not in {2, 3} has a wrong f-maximiser while
both KAT keys keep theirs (only there no analytic bound applies).  For every (setting, variant) with a danger window the
score  min(N_T * g_wrong_max, N_T * min_k g_KAT(k)) / ln(1/alpha1)  measures how close BOTH the wrong key and the two
KATs are to certifiable at N_T (g = expected weakest-pair log-growth at the best theta).  We take every window whose
maximum score is >= SCORE_MIN, and in each window up to 4 points: start, middle, end, arg-max score; every
other window contributes its arg-max-score point.  We also add every
eps of the main grid that lies in a danger window of a setting that s3 simulates.
Output: out/s4_cells.json (list of {setting, variant, eps, score, why}).
Run: /Users/topamini/code/양자연구/.venv/bin/python -I -B s4_cells.py [score_min]
"""
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402
import stresslib as S  # noqa: E402

SIM_SETTINGS = ["K-median", "K-layered"]


def main():
    smin = float(sys.argv[1]) if len(sys.argv) > 1 else 0.1
    z = np.load(os.path.join(S.OUT, "s2_margins_fine.npz"))
    thr = S.rule().thr1
    names = sorted({"|".join(k.split("|")[:2]) for k in z.files})
    cells, windows = [], []
    for nm in names:
        st, v = nm.split("|")
        eps, fmax = z[nm + "|eps"], z[nm + "|fmax"]
        gf, gt = z[nm + "|growth_fmax"], z[nm + "|growth_true"]
        pts = []
        for i, e in enumerate(eps):
            wrong = [d for d in S.KEYS if fmax[i][d - 1] != d and d not in S.KAT_KEYS]
            if not wrong or fmax[i][1] != 2 or fmax[i][2] != 3:
                continue
            gw = max(S.N_T * gf[i][d - 1] for d in wrong)
            gk = min(S.N_T * gt[i][k - 1] for k in S.KAT_KEYS)
            pts.append((float(e), min(gw, gk) / thr))
        if not pts:
            continue
        es = [p[0] for p in pts]
        best = max(pts, key=lambda p: p[1])
        windows.append(dict(setting=st, variant=v, window=[min(es), max(es)], n_points=len(es), max_score=best[1],
                            argmax_eps=best[0]))
        chosen = {best[0]: best[1]}                       # every window: its arg-max-score point
        if best[1] >= smin:
            for e in (es[0], es[len(es) // 2], es[-1], best[0]):
                chosen[e] = dict(pts)[e]
        if st in SIM_SETTINGS:
            for e in S.EPS_GRID:
                if any(abs(e - x) < 1e-9 for x in es):
                    chosen[e] = dict(pts)[min(es, key=lambda x: abs(x - e))]
        for e, sc in sorted(chosen.items()):
            cells.append(dict(setting=st, variant=v, eps=e, score=sc,
                              why="grid point in danger window" if e in S.EPS_GRID else "danger window point"))
    windows.sort(key=lambda w: -w["max_score"])
    S.dumpj(cells, os.path.join(S.OUT, "s4_cells.json"))
    S.dumpj(dict(score_min=smin, n_windows=len(windows), windows=windows), os.path.join(S.OUT, "s4_windows.json"))
    print(len(windows), "danger windows;", len(cells), "cells; top windows:")
    for w in windows[:15]:
        print(" ", w)


if __name__ == "__main__":
    main()
